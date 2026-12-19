"""Offline zoom→publication relation tests using the captured HTML/DOM."""

import json
from pathlib import Path

import pytest

from bookget.adapters.iiif.erara import ERaraAdapter
from bookget.adapters.iiif.erara_zoom import (
    ZoomRelationError,
    parse_zoom_relation,
    zoom_page_id,
)
from bookget.config import Config
from bookget.exceptions import MetadataExtractionError

FIXTURES = Path(__file__).parent / "fixtures"
ZOOM_URL = "https://www.e-rara.ch/sbs/content/zoom/22444848"
BOOK_ID = "22444847"


@pytest.mark.parametrize("name", [
    "erara_zoom_22444848.html",
    "erara_zoom_22444848_dom.html",
])
def test_real_captured_zoom_page_exposes_publication_id(name):
    relation = parse_zoom_relation((FIXTURES / name).read_text(encoding="utf-8"))
    assert relation.book_id == BOOK_ID
    assert relation.evidence == "publicationID+titleinfo"
    assert relation.publication_ids == (BOOK_ID,)
    assert relation.titleinfo_ids == (BOOK_ID,)
    assert zoom_page_id(ZOOM_URL) == "22444848" != relation.book_id


def test_relation_matches_the_actual_manifest_canvas_id():
    manifest = json.loads(
        (FIXTURES / "erara_copernicus_manifest.json").read_text(encoding="utf-8")
    )
    relation = parse_zoom_relation(
        (FIXTURES / "erara_zoom_22444848.html").read_text(encoding="utf-8")
    )
    first_canvas = manifest["sequences"][0]["canvases"][0]
    assert first_canvas["@id"] == (
        f"https://www.e-rara.ch/i3f/v20/{relation.book_id}/canvas/22444848"
    )
    assert manifest["@id"].endswith(f"/i3f/v20/{relation.book_id}/manifest")


def test_zoom_page_id_is_placeholder_until_async_resolution():
    adapter = ERaraAdapter(Config())
    placeholder = adapter.extract_book_id(ZOOM_URL)
    assert placeholder == "zoom:22444848"
    assert adapter._pending_zoom_url == ZOOM_URL


def test_titleinfo_tab_is_offline_fallback_without_publication_id():
    html = (
        '<ul><li id="tab-content-titleinfo">'
        '<a href="/sbs/content/titleinfo/555">Title</a></li></ul>'
    )
    relation = parse_zoom_relation(html)
    assert relation.book_id == "555"
    assert relation.evidence == "titleinfo-tab"


def test_single_titleinfo_link_fallback():
    relation = parse_zoom_relation('<a href="/x/content/titleinfo/777">Title</a>')
    assert relation.book_id == "777" and relation.evidence == "titleinfo-link"


@pytest.mark.parametrize("html, match", [
    ('<var id="publicationID" value="1"></var><a href="/content/titleinfo/2">t</a>',
     "冲突"),
    ('<a href="/content/titleinfo/1">a</a><a href="/content/titleinfo/2">b</a>',
     "多个不同 titleinfo"),
    ('<html><body>only the scan id 22444848</body></html>',
     "没有 publicationID"),
])
def test_missing_or_conflicting_relation_never_guesses(html, match):
    with pytest.raises(ZoomRelationError, match=match):
        parse_zoom_relation(html)


@pytest.mark.asyncio
async def test_adapter_reports_unresolvable_zoom_page_without_substituting_page_id():
    adapter = ERaraAdapter(Config())

    async def fake_fetch(url):
        return "<html><body>no relation here</body></html>"

    adapter._fetch_zoom_html = fake_fetch
    placeholder = adapter.extract_book_id(ZOOM_URL)
    with pytest.raises(MetadataExtractionError, match="未能确认整书"):
        await adapter.resolve_book_id(ZOOM_URL, placeholder)
