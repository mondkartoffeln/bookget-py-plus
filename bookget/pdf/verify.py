"""Post-build verification with PyMuPDF (optional dependency).

Checks that every page image is embedded byte-identical and in order, and
that no page came out blank (a LaTeX layout failure mode)."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)


def verify_pdf(
    pdf_path,
    image_files: List[Path],
    *,
    expected_outline: Optional[List[Tuple[int, str, int]]] = None,
    expected_page_labels: Optional[List[str]] = None,
    expected_title: Optional[str] = None,
    image_page_offset: int = 0,
) -> Optional[Tuple[bool, str, int, int]]:
    """(ok, message, page_count, image_pages) or None when PyMuPDF is not installed."""
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf      # older package name
        except ImportError:
            return None
    with pymupdf.open(str(pdf_path)) as d:
        img_pages = [i for i in range(d.page_count) if d[i].get_images()]
        blank = [
            i + 1 for i in range(d.page_count)
            if not d[i].get_images() and len(d[i].get_text().strip()) < 5
        ]
        if blank:
            return False, f"blank pages {blank}", d.page_count, len(img_pages)
        n = len(image_files)
        # The native engine's sheet pages are rasterised JPEGs too: they may follow
        # the content pages, but the content pages must all be there, in order.
        leading = img_pages[:n]
        contiguous = bool(leading) and leading == list(range(leading[0], leading[0] + n))
        if len(img_pages) < n or not contiguous:
            return (
                False,
                f"{len(img_pages)} image pages, expected {n} leading content pages",
                d.page_count,
                len(img_pages),
            )
        for i, f in zip(img_pages[:n], image_files):
            xref = d[i].get_images(full=True)[0][0]
            if hashlib.md5(d.xref_stream_raw(xref)).hexdigest() != hashlib.md5(Path(f).read_bytes()).hexdigest():
                return False, f"page {i + 1} image differs from {Path(f).name}", d.page_count, len(img_pages)
        if expected_page_labels is not None:
            actual_labels = [d[image_page_offset + i].get_label() for i in range(n)]
            if actual_labels != list(expected_page_labels):
                return (
                    False,
                    f"page labels differ: got {actual_labels[:5]!r}, expected {list(expected_page_labels)[:5]!r}",
                    d.page_count,
                    len(img_pages),
                )
        if expected_outline is not None:
            actual_toc = [(int(level), str(title), int(page)) for level, title, page in d.get_toc(simple=True)]
            expected_toc = [(int(level), str(title), int(page)) for level, title, page in expected_outline]
            if actual_toc != expected_toc:
                shown = next(
                    ((i, a, e) for i, (a, e) in enumerate(zip(actual_toc, expected_toc)) if a != e),
                    (min(len(actual_toc), len(expected_toc)), None, None),
                )
                return (
                    False,
                    f"bookmarks differ at index {shown[0]}: got {shown[1]!r}, expected {shown[2]!r} "
                    f"({len(actual_toc)} vs {len(expected_toc)})",
                    d.page_count,
                    len(img_pages),
                )
            # A bookmark page number is only trustworthy if that actual page is
            # part of the verified content images (or an explicit later sheet).
            for _, title, page in actual_toc:
                if page < 1 or page > d.page_count:
                    return False, f"bookmark {title!r} points outside the PDF (page {page})", d.page_count, len(img_pages)
        if expected_title is not None and (d.metadata or {}).get("title", "") != expected_title:
            return False, "PDF metadata title differs", d.page_count, len(img_pages)
        return True, "OK", d.page_count, len(img_pages)
