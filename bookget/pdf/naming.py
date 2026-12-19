"""Friendly PDF filenames for the GUI's one-click archive workflow.

The default is ``<year>.<book-folder>.<main-title>`` (for example
``1483.阿方索天体运动表.Alfontii regis castelle illustrissimi caelestium motuum tabule.pdf``),
built from metadata.json. Subtitles after ``:`` are dropped first because
Latin bibliographic titles are often extremely long; a hard 180-byte cap with
word-boundary truncation is the final safety net.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Mapping

DEFAULT_TEMPLATE = "{year}.{name}.{title}"
MAX_STEM_BYTES = 180
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_TRAILING = " .,;:，。；：、"


def extract_year(metadata: Mapping[str, Any]) -> str:
    for key in ("date_normalized", "date"):
        match = re.search(r"(?<!\d)(\d{4})(?!\d)", str(metadata.get(key) or ""))
        if match:
            return match.group(1)
    return ""


def main_title(title: str) -> str:
    """Drop the long subtitle at the first colon, then tidy whitespace."""
    text = re.sub(r"\s+", " ", str(title or "")).strip()
    for separator in (" : ", ": ", "：", ":"):
        if separator in text:
            text = text.split(separator, 1)[0]
            break
    return text.strip(_TRAILING)


def _clean_component(value: Any) -> str:
    text = unicodedata.normalize("NFC", str(value or ""))
    text = _INVALID.sub("_", text)
    return re.sub(r"\s+", " ", text).strip().rstrip(" .")


def _truncate_bytes(text: str, limit: int) -> str:
    data = text.encode("utf-8")
    if len(data) <= limit:
        return text
    # Use an ellipsis so a reader can tell the title was shortened.
    budget = max(0, limit - len("…".encode("utf-8")))
    candidate = data[:budget].decode("utf-8", errors="ignore")
    if " " in candidate:
        candidate = candidate.rsplit(" ", 1)[0]
    return candidate.rstrip(_TRAILING + "…") + "…"


def pdf_file_name(
    metadata: Mapping[str, Any], folder_name: str, template: str | None = None,
    book_name: str | None = None,
) -> str:
    """Return the PDF filename for *metadata* stored in a book folder."""
    year = extract_year(metadata)
    name = (_clean_component(book_name) or _clean_component(folder_name)
            or _clean_component(metadata.get("source_id") or "book"))
    raw_title = re.sub(r"\s+", " ", str(metadata.get("title") or "")).strip()
    title = _clean_component(main_title(raw_title)) or name
    fields = {
        "year": year,
        "name": name,
        "title": title,
        "full_title": _clean_component(raw_title) or title,
        "id": _clean_component(metadata.get("source_id") or ""),
        "site": _clean_component(metadata.get("source_site") or ""),
    }
    chosen = (template if template is not None else os.environ.get("GUJI_PDF_NAME_TEMPLATE") or DEFAULT_TEMPLATE).strip()
    if not chosen or chosen == DEFAULT_TEMPLATE:
        parts: list[str] = []
        for part in (year, name, title):
            if part and all(part.casefold() != seen.casefold() for seen in parts):
                parts.append(part)
        stem = ".".join(parts)
    else:
        try:
            stem = chosen.format_map(fields)
        except (KeyError, ValueError) as exc:
            raise ValueError("PDF 命名模板只能使用 {year} {name} {title} {full_title} {id} {site}") from exc
        stem = re.sub(r"\.{2,}", ".", _clean_component(stem)).strip(" .")
    stem = _truncate_bytes(stem or name, MAX_STEM_BYTES).rstrip(" .")
    return (stem or "book") + ".pdf"


def pdf_output_path(book_dir: Path, template: str | None = None, book_name: str | None = None) -> Path:
    book_dir = Path(book_dir)
    metadata_path = book_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
    return book_dir / "pdf" / pdf_file_name(
        metadata, book_dir.name, template=template, book_name=book_name)
