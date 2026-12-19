"""e-rara.ch — IIIF metadata, original JPEGs and canonical outline.

This is deliberately a thin site adapter.  Manifest parsing and PDF outline
generation stay in their generic modules; only e-rara's entry URLs and German
metadata fields live here.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

from ..registry import AdapterRegistry
from ...config import DownloadConfig
from ...downloaders.base import request_url
from ...downloaders.validation import jpeg_complete, jpeg_file_valid
from ...exceptions import MetadataExtractionError, RateLimitError, ResourceNotFoundError
from ...logger import logger
from ...models.book import BookMetadata, Creator, Resource
from .base_iiif import BaseIIIFAdapter
from .erara_zoom import ZoomRelation, ZoomRelationError, parse_zoom_relation, zoom_page_id


@AdapterRegistry.register
class ERaraAdapter(BaseIIIFAdapter):
    site_name = "e-rara"
    site_id = "erara"
    site_domains = ["e-rara.ch"]
    supports_images = True
    supports_text = False
    supports_pdf = True
    persist_raw_metadata = True
    DEFAULT_IIIF_SIZE = "full"
    manifest_url_template = "https://www.e-rara.ch/i3f/v20/{book_id}/manifest"

    _id_patterns = (
        re.compile(r"/i3f/v\d+/(\d+)/manifest(?:\.json)?(?:$|[/?#])", re.I),
        re.compile(r"/id/(\d+)(?:$|[/?#])", re.I),
        re.compile(r"/content/titleinfo/(\d+)(?:$|[/?#])", re.I),
    )
    def __init__(self, config=None):
        super().__init__(config)
        self._manifest_url_override = ""
        self._manifest_cache: Optional[dict] = None
        self._pending_zoom_url = ""
        self._zoom_relation: Optional[ZoomRelation] = None

    @classmethod
    def can_handle(cls, url: str) -> bool:
        try:
            host = (urlparse(url).hostname or "").lower()
        except ValueError:
            return False
        return host == "e-rara.ch" or host.endswith(".e-rara.ch")

    def extract_book_id(self, url: str) -> str:
        for pattern in self._id_patterns:
            match = pattern.search(url)
            if match:
                if "/i3f/" in url.lower():
                    self._manifest_url_override = url
                return match.group(1)
        page_id = zoom_page_id(url)
        if page_id:
            # Async HTML resolution happens before task/output-dir creation.
            self._pending_zoom_url = url
            return f"zoom:{page_id}"
        raise MetadataExtractionError(
            "无法从 e-rara 地址取得整书编号；请给馆藏页 /id/{编号}、"
            "/content/titleinfo/{编号}、/i3f/v20/{编号}/manifest 或 /content/zoom/{编号}"
        )

    async def _fetch_zoom_html(self, url: str) -> str:
        session = await self.get_session()
        async with session.get(request_url(url), headers=self.get_headers(url)) as response:
            if response.status == 404:
                raise ResourceNotFoundError(url)
            if response.status == 429:
                retry_after = response.headers.get("Retry-After")
                raise RateLimitError(url, int(retry_after) if retry_after else None)
            response.raise_for_status()
            return await response.text(errors="replace")

    async def resolve_book_id(self, url: str, book_id: str) -> str:
        """Resolve a zoom page through its own publicationID/titleinfo relation.

        Network fetching is deliberate and separate from :func:`parse_zoom_relation`.
        A zoom placeholder never becomes a download or output-directory ID.
        """
        if not book_id.startswith("zoom:"):
            return book_id
        page_id = zoom_page_id(url) or book_id.partition(":")[2]
        try:
            html = await self._fetch_zoom_html(url)
            relation = parse_zoom_relation(html)
        except ZoomRelationError as exc:
            raise MetadataExtractionError(
                f"e-rara zoom 页 {url} 未能确认整书（单页 {page_id}）：{exc}"
            ) from exc
        except (MetadataExtractionError, ResourceNotFoundError, RateLimitError):
            raise
        except Exception as exc:
            raise MetadataExtractionError(
                f"读取 e-rara zoom 页失败，未猜测整书：{url}: {exc}"
            ) from exc
        self._zoom_relation = relation
        logger.info(
            "e-rara zoom 单页 %s → 整书 %s（依据：%s）",
            page_id, relation.book_id, relation.evidence,
        )
        return relation.book_id

    def get_manifest_url(self, book_id: str) -> str:
        if self._manifest_url_override and (
            book_id in self._manifest_url_override or book_id in urlparse(self._manifest_url_override).path
        ):
            return self._manifest_url_override
        return self.manifest_url_template.format(book_id=book_id)

    async def get_metadata(self, book_id: str, index_id: str = "") -> BookMetadata:
        if book_id.startswith("zoom:"):
            if not self._pending_zoom_url:
                raise MetadataExtractionError(
                    "zoom 单页编号不是整书编号；请先把原始 zoom URL 交给 resolve_book_id 解析"
                )
            book_id = await self.resolve_book_id(self._pending_zoom_url, book_id)
        manifest = await self.get_iiif_manifest(book_id)
        if not isinstance(manifest, dict):
            raise MetadataExtractionError(f"e-rara 返回了无效的 IIIF 清单: {book_id}")
        self._manifest_cache = manifest
        return self._parse_erara_metadata(manifest, book_id)

    def _parse_erara_metadata(self, manifest: dict, book_id: str) -> BookMetadata:
        metadata = self._parse_manifest_metadata(manifest, book_id)
        metadata.raw_metadata = manifest
        metadata.source_id = book_id
        metadata.iiif_manifest_url = self.get_manifest_url(book_id)
        metadata.title = self._extract_label(manifest.get("label", "")) or metadata.title

        for item in manifest.get("metadata", []):
            if not isinstance(item, dict):
                continue
            label = self._extract_label(item.get("label", "")).strip()
            value = self._extract_label(item.get("value", "")).strip()
            if not value:
                continue
            lowered = label.casefold()
            if lowered in {"titel", "title"}:
                metadata.title = value
            elif lowered in {"autor, beteiligte", "autor", "autor/in", "beteiligte", "creator"}:
                for part in re.split(r"\s*;\s*", value):
                    if part.strip():
                        metadata.creators.append(Creator(name=part.strip()))
            elif lowered in {"impressum", "publisher"}:
                metadata.publisher = value
                year = re.search(r"(?<!\d)(\d{4})(?!\d)", value)
                if year:
                    metadata.date = year.group(1)
            elif lowered in {"umfang", "extent"}:
                metadata.volume_info = value
            elif lowered in {"besitzende institution", "holding institution"}:
                metadata.collection_unit = value
            elif lowered == "doi":
                metadata.doi = value
            elif lowered in {"online seit", "online"}:
                metadata.notes.append(f"{label}: {value}")
            elif lowered in {"sprache", "language"}:
                metadata.language = value
            elif lowered in {"rechte", "rechtehinweis", "lizenz", "rights", "license"}:
                metadata.rights = value
                metadata.license = value
            else:
                metadata.notes.append(f"{label}: {value}")
        return metadata

    async def get_image_list(self, book_id: str) -> List[Resource]:
        manifest = self._manifest_cache
        if manifest is None:
            manifest = await self.get_iiif_manifest(book_id)
            self._manifest_cache = manifest
        if not isinstance(manifest, dict):
            raise MetadataExtractionError(f"e-rara 返回了无效的 IIIF 清单: {book_id}")
        return self._parse_manifest_images(manifest)

    def validate_resource(self, resource: Resource, output_path: Path) -> bool:
        return jpeg_file_valid(output_path)

    async def fetch_resource(self, resource: Resource, output_path: Path) -> bool:
        """Download one original JPEG atomically: .part → verify → final."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        part_path = output_path.with_name(output_path.name + ".part")
        cfg = self.config.download if self.config else DownloadConfig()
        attempts = max(1, cfg.retry_attempts)
        session = await self.get_session()
        headers = self.get_headers()
        for attempt in range(attempts):
            try:
                async with session.get(request_url(resource.url), headers=headers) as response:
                    if response.status == 404:
                        raise ResourceNotFoundError(resource.url)
                    if response.status == 429:
                        retry_after = response.headers.get("Retry-After")
                        raise RateLimitError(resource.url, int(retry_after) if retry_after else None)
                    response.raise_for_status()
                    data = await response.read()
                if len(data) < (cfg.min_image_size if self.config else 1024):
                    raise ValueError("JPEG 太小")
                ok, reason = jpeg_complete(data)
                if not ok:
                    raise ValueError(reason)
                # No final filename is touched until the bytes passed checks.
                part_path.write_bytes(data)
                part_path.replace(output_path)
                return True
            except asyncio.CancelledError:
                raise
            except RateLimitError as exc:
                wait = exc.retry_after or (cfg.retry_delay * (attempt + 1))
                logger.warning("e-rara 请求受限，等待 %ss 后重试", wait)
                await asyncio.sleep(wait)
            except Exception as exc:
                logger.warning(
                    "e-rara 页面下载失败（%s/%s）%s: %s",
                    attempt + 1, attempts, resource.url, exc,
                )
                if attempt + 1 < attempts:
                    await asyncio.sleep(cfg.retry_delay * (attempt + 1))
        if part_path.exists():
            part_path.unlink(missing_ok=True)
        return False
