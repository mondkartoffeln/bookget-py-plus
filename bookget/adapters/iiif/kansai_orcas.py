# 関西大学 KU-ORCAS デジタルアーカイブ (Kansai University, KU-ORCAS)
# https://www.iiif.ku-orcas.kansai-u.ac.jp/
#
# 泊園文庫（漢籍）・増田渉文庫・長谷川コレクション 等。IIIF Presentation 2.0,
# and unusually for a Japanese archive the manifest path is derivable from the
# item URL, so no page scraping is needed:
#   item     https://www.iiif.ku-orcas.kansai-u.ac.jp/books/{id}
#   manifest https://www.iiif.ku-orcas.kansai-u.ac.jp/iiif/books/{id}/manifest.json

import re
from urllib.parse import parse_qs, urlparse

from .base_iiif import BaseIIIFAdapter
from ..registry import AdapterRegistry
from ...exceptions import MetadataExtractionError

_ID_RE = re.compile(r'/(?:iiif/)?books/([A-Za-z0-9_-]+)')
_PATH_ID_RE = re.compile(r'^[A-Za-z0-9_-]+$')


@AdapterRegistry.register
class KansaiOrcasAdapter(BaseIIIFAdapter):
    """Adapter for Kansai University's KU-ORCAS digital archive."""

    site_name = "関西大学 KU-ORCAS (Kansai)"
    site_id = "kansai_orcas"
    site_domains = ["iiif.ku-orcas.kansai-u.ac.jp"]

    BASE = "https://www.iiif.ku-orcas.kansai-u.ac.jp"
    default_headers = {"Referer": "https://www.iiif.ku-orcas.kansai-u.ac.jp/"}

    manifest_url_template = (
        "https://www.iiif.ku-orcas.kansai-u.ac.jp/iiif/books/{book_id}/manifest.json")

    def __init__(self, config=None):
        super().__init__(config)
        self._manifest_url_override = ""

    @staticmethod
    def _direct_manifest(url: str) -> tuple[str, str]:
        """Return ``(book_id, manifest_url)`` for a direct manifest URL.

        Besides the legacy ``/iiif/books/{id}/manifest.json`` layout, KU-ORCAS
        serves collections below their own slug, e.g.
        ``/iiif/hakuen_bunko/002434709/manifest.json``.  The old regex only
        handled the former (and `/books/{id}` item pages), so the site-specific
        adapter took over a valid manifest URL and raised
        ``KU-ORCAS 地址里取不到条目 id``.  In that layout the old
        ``/iiif/books/{id}/manifest.json`` template 404s, so keep the exact
        manifest URL supplied by the user instead of rebuilding it.
        """
        parsed = urlparse((url or "").strip())
        path = (parsed.path or "").rstrip("/")
        lower = path.lower()
        if not (lower.endswith("/manifest") or lower.endswith("/manifest.json")):
            return "", ""
        parts = path.split("/")
        if len(parts) < 3 or not _PATH_ID_RE.fullmatch(parts[-2]):
            return "", ""
        return parts[-2], url.strip()

    def extract_book_id(self, url: str) -> str:
        book_id, manifest_url = self._direct_manifest(url)
        if book_id:
            self._manifest_url_override = manifest_url
            return book_id
        # Some viewers (e.g. Mirador) carry the manifest URL in ?manifest=.
        for value in parse_qs(urlparse(url).query).get("manifest", []):
            book_id, manifest_url = self._direct_manifest(value)
            if book_id:
                self._manifest_url_override = manifest_url
                return book_id
        # Viewer links carry the manifest as a query parameter:
        #   .../iiif-curation-viewer/index.html?manifest=.../books/{id}/manifest.json
        match = _ID_RE.search(url)
        if match:
            return match.group(1)
        raise MetadataExtractionError(
            f"KU-ORCAS 地址里取不到条目 id：{url}\n"
            f"（条目地址形如 /books/002720833，或清单地址 /iiif/<馆藏>/002434709/manifest.json）")

    def get_manifest_url(self, book_id: str) -> str:
        if self._manifest_url_override:
            return self._manifest_url_override
        return self.manifest_url_template.format(book_id=book_id)
