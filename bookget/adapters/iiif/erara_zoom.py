"""Offline parser for the relation carried by an e-rara zoom page.

The page itself exposes the whole-publication ID in the hidden
``publicationID`` variable, and its "Title" tab links to
``/content/titleinfo/{publicationID}``.  These are independent of the scan's
own VLID in ``/content/zoom/{scanVLID}``; never subtract IDs to guess.

This module only parses supplied HTML.  Network fetching lives in the adapter
and must follow the site's access policy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import List, Optional, Tuple

_TITLEINFO = re.compile(r"/content/titleinfo/([0-9]+)(?:$|[/?#])", re.I)
_PUBLICATION_ID = "publicationid"
_TITLEINFO_TAB_ID = "tab-content-titleinfo"
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


class ZoomRelationError(ValueError):
    """The supplied page did not establish one unambiguous whole-book ID."""


@dataclass(frozen=True)
class ZoomRelation:
    """Whole-publication relation found in one saved zoom page."""

    book_id: str
    evidence: str
    publication_ids: Tuple[str, ...] = ()
    titleinfo_ids: Tuple[str, ...] = ()


def zoom_page_id(url: str) -> Optional[str]:
    """Return the scan/page VLID from a content/zoom URL, never as a book ID."""
    match = re.search(r"/content/zoom/([0-9]+)(?:$|[/?#])", url, re.I)
    return match.group(1) if match else None


def _unique(values: List[str]) -> Tuple[str, ...]:
    return tuple(dict.fromkeys(values))


class _ZoomHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.publication_ids: List[str] = []
        self.titleinfo_ids: List[str] = []
        self.nav_titleinfo_ids: List[str] = []
        self._stack: List[Tuple[str, str]] = []

    def _observe(self, tag: str, attrs) -> Tuple[str, str]:
        attr = {str(k).lower(): (v or "") for k, v in attrs if k}
        ident = attr.get("id", "")
        if tag == "var" and ident.casefold() == _PUBLICATION_ID:
            value = attr.get("value", "").strip()
            if re.fullmatch(r"[0-9]+", value):
                self.publication_ids.append(value)
        if tag == "a":
            match = _TITLEINFO.search(attr.get("href", ""))
            if match:
                self.titleinfo_ids.append(match.group(1))
                in_title_tab = any(
                    anc_id.casefold() == _TITLEINFO_TAB_ID for _, anc_id in self._stack
                )
                if in_title_tab:
                    self.nav_titleinfo_ids.append(match.group(1))
        return ident, attr.get("value", "")

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        ident, _ = self._observe(tag, attrs)
        if tag not in _VOID_TAGS:
            self._stack.append((tag, ident))

    def handle_startendtag(self, tag, attrs):
        self._observe(tag.lower(), attrs)

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                return


def parse_zoom_relation(html: str) -> ZoomRelation:
    """Extract ``publicationID`` or the Title-tab link from saved HTML/DOM.

    ``publicationID`` is preferred.  A sole titleinfo target is the offline
    fallback.  Multiple contradictory candidates are an error, not a guess.
    """
    parser = _ZoomHTMLParser()
    parser.feed(html or "")
    parser.close()
    publications = _unique(parser.publication_ids)
    titleinfo = _unique(parser.titleinfo_ids)
    nav_titleinfo = _unique(parser.nav_titleinfo_ids)

    if len(publications) > 1:
        raise ZoomRelationError(
            f"zoom 页面出现多个 publicationID: {', '.join(publications)}；未猜测整书"
        )
    if publications:
        book_id = publications[0]
        if len(titleinfo) == 1 and titleinfo[0] != book_id:
            raise ZoomRelationError(
                f"publicationID={book_id} 与唯一 titleinfo 链接 {titleinfo[0]} 冲突"
            )
        if len(nav_titleinfo) == 1 and nav_titleinfo[0] != book_id:
            raise ZoomRelationError(
                f"publicationID={book_id} 与标题标签链接 {nav_titleinfo[0]} 冲突"
            )
        if book_id in titleinfo or book_id in nav_titleinfo:
            evidence = "publicationID+titleinfo"
        else:
            evidence = "publicationID"
        return ZoomRelation(book_id, evidence, publications, titleinfo)

    if len(nav_titleinfo) == 1:
        return ZoomRelation(nav_titleinfo[0], "titleinfo-tab", (), titleinfo)
    if len(titleinfo) == 1:
        return ZoomRelation(titleinfo[0], "titleinfo-link", (), titleinfo)
    if not titleinfo:
        raise ZoomRelationError(
            "zoom 页面里没有 publicationID，也没有 /content/titleinfo/ 链接；"
            "无法从这份 HTML 确认整书，未按页号推算"
        )
    raise ZoomRelationError(
        "zoom 页面里出现多个不同 titleinfo 链接，且没有 publicationID；"
        f"候选为 {', '.join(titleinfo)}，未猜测整书"
    )
