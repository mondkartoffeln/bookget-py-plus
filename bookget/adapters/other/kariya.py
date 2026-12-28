# 刈谷市中央図書館 古典籍データベース (Kariya City Central Library)
# https://kotenseki.city.kariya.lg.jp/
#
# No IIIF or API: each catalogue page has one /shiryo/image?id= page per
# fascicle, and each viewer page contains every page image in data-src order.
#
#   Catalogue: https://kotenseki.city.kariya.lg.jp/shiryo/detail?id=10495
#   Fascicle:  https://kotenseki.city.kariya.lg.jp/shiryo/image?id=234761
#   Image:     https://kotenseki.city.kariya.lg.jp/images/shiryo/W/W6203_001/
#              W6203_001_000001.jpg
#
# The catalogue page names each fascicle (1冊目（113） etc.); we keep that
# order and use a global four-digit prefix in the filenames so the PDF pages
# and auto-generated outline stay in reading order across all 120 fascicles.

import asyncio
import html as html_lib
import re
from typing import List, Optional
from urllib.parse import parse_qs, urljoin, urlparse

import aiohttp

from ..base import BaseSiteAdapter
from ..registry import AdapterRegistry
from ...exceptions import MetadataExtractionError
from ...models.book import BookMetadata, Creator, Resource, ResourceType

BASE = "https://kotenseki.city.kariya.lg.jp"
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)
_VOLUME_LINK_RE = re.compile(
    r'href=["\'][^"\']*?/shiryo/image\?id=(\d+)[^"\']*["\'][^>]*>(.*?)</a>',
    re.I | re.S,
)
_IMAGE_SRC_RE = re.compile(r'data-src=["\']([^"\']+)["\']', re.I)
_PAGE_COUNT_RE = re.compile(r"[（(](\d+)[）)]\s*$")


def _clean_text(fragment: str) -> str:
    """Strip markup from a small HTML fragment (also turns <br> into lines)."""
    text = re.sub(r"<br\s*/?>", "\n", fragment or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return html_lib.unescape(text).strip()


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8", "shift_jis", "euc-jp"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


@AdapterRegistry.register
class KariyaAdapter(BaseSiteAdapter):
    """Adapter for the Kariya City Central Library classical-books database."""

    site_name = "刈谷市中央図書館 古典籍データベース (Kariya)"
    site_id = "kariya"
    site_domains = ["kotenseki.city.kariya.lg.jp"]
    supports_iiif = False
    supports_images = True
    supports_pdf = False
    supports_text = False
    default_headers = {"Referer": BASE + "/"}

    def __init__(self, config=None):
        super().__init__(config)
        self._session: Optional[aiohttp.ClientSession] = None
        self._html_cache: dict[str, str] = {}
        self._volume_cache: dict[str, list[dict]] = {}

    async def get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers=self.get_headers())
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
        self._session = None

    def extract_book_id(self, url: str) -> str:
        parsed = urlparse((url or "").strip())
        ids = parse_qs(parsed.query).get("id", [])
        path = parsed.path.rstrip("/").lower()
        if ids and ids[0].isdigit():
            if path.endswith("/shiryo/detail"):
                return ids[0]
            if path.endswith("/shiryo/image"):
                # A direct viewer link has no parent catalogue id on the page.
                # Treat that single fascicle as its own one-volume download.
                return f"image:{ids[0]}"
        raise MetadataExtractionError(
            f"刈谷市中央図書館地址里取不到书目 id：{url}\n"
            f"（请给书目详情页，形如 {BASE}/shiryo/detail?id=10495）"
        )

    async def _fetch(self, url: str) -> str:
        if url in self._html_cache:
            return self._html_cache[url]
        session = await self.get_session()
        try:
            async with session.get(url, headers=self.get_headers()) as response:
                response.raise_for_status()
                body = _decode(await response.read())
        except Exception as exc:
            raise MetadataExtractionError(
                f"[kariya] 取页面失败：{url}（{exc}）"
            ) from exc
        self._html_cache[url] = body
        return body

    @staticmethod
    def _field(html: str, label: str) -> str:
        match = re.search(
            r"<th[^>]*>\s*" + re.escape(label)
            + r"\s*</th>\s*<td[^>]*>(.*?)</td>",
            html, re.I | re.S,
        )
        return _clean_text(match.group(1)) if match else ""

    @staticmethod
    def _title(html: str) -> str:
        match = _H1_RE.search(html)
        if match:
            title = _clean_text(match.group(1))
            if title:
                return title
        title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        return _clean_text(title.group(1)).split("|")[0].strip() if title else ""

    @staticmethod
    def _parse_volume_links(html: str) -> list[dict]:
        # Only take links from the 書誌を閲覧する cell; the rest of the
        # catalogue page can link related titles (親書誌 etc.).
        match = re.search(
            r"<th[^>]*>\s*書誌を閲覧する\s*</th>\s*<td[^>]*>(.*?)</td>",
            html, re.I | re.S,
        )
        scope = match.group(1) if match else html
        volumes: list[dict] = []
        seen: set[str] = set()
        for volume_id, label_html in _VOLUME_LINK_RE.findall(scope):
            if volume_id in seen:
                continue
            seen.add(volume_id)
            label = _clean_text(label_html)
            count_match = _PAGE_COUNT_RE.search(label)
            volumes.append({
                "id": volume_id,
                "label": label or f"{len(volumes) + 1}冊目",
                "count": int(count_match.group(1)) if count_match else 0,
            })
        return volumes

    async def get_metadata(self, book_id: str, index_id: str = "") -> BookMetadata:
        is_single = book_id.startswith("image:")
        detail_url = (
            f"{BASE}/shiryo/image?id={book_id.partition(':')[2]}"
            if is_single else f"{BASE}/shiryo/detail?id={book_id}"
        )
        html = await self._fetch(detail_url)
        metadata = BookMetadata(
            source_id=book_id,
            source_url=detail_url,
            source_site=self.site_id,
            index_id=index_id,
        )
        metadata.title = self._title(html) or book_id
        metadata.collection_unit = "刈谷市中央図書館"

        if is_single:
            metadata.volumes = 1
            metadata.volume_info = "1 冊"
            metadata.pages = len(_IMAGE_SRC_RE.findall(html))
            return metadata

        metadata.call_number = self._field(html, "資料番号")
        author = self._field(html, "著者")
        if author:
            metadata.creators = [Creator(name=author)]
        metadata.date = self._field(html, "刊行年")
        metadata.publisher = self._field(html, "出版事項")
        metadata.volume_info = self._field(html, "数量")
        metadata.dimensions = self._field(html, "寸法")
        metadata.binding = self._field(html, "刊写")
        metadata.category = self._field(html, "分類")
        notes = self._field(html, "備考")
        metadata.notes = [line.strip() for line in notes.splitlines() if line.strip()]

        volumes = self._parse_volume_links(html)
        self._volume_cache[book_id] = volumes
        metadata.volumes = len(volumes)
        metadata.pages = sum(item["count"] for item in volumes)
        metadata.raw_metadata = {
            "detail_url": detail_url,
            "volumes": volumes,
        }
        return metadata

    async def _fetch_volume(self, volume: dict) -> tuple[dict, list[str]]:
        url = f"{BASE}/shiryo/image?id={volume['id']}"
        page_html = await self._fetch(url)
        images = [urljoin(BASE, src) for src in _IMAGE_SRC_RE.findall(page_html)]
        # Guard against an old thumbnail/logo being picked up as a book page.
        images = [src for src in images if "/images/shiryo/" in src]
        if not images:
            raise MetadataExtractionError(
                f"[kariya] 册 {volume['label']} 的阅览页里没有图片：{url}\n"
                f"（站点页面结构可能已改版）"
            )
        return volume, images

    async def get_image_list(self, book_id: str) -> List[Resource]:
        is_single = book_id.startswith("image:")
        if is_single:
            volume_id = book_id.partition(":")[2]
            page_html = await self._fetch(f"{BASE}/shiryo/image?id={volume_id}")
            images = [urljoin(BASE, src) for src in _IMAGE_SRC_RE.findall(page_html)]
            images = [src for src in images if "/images/shiryo/" in src]
            if not images:
                raise MetadataExtractionError(
                    f"[kariya] 阅览页里没有图片：{BASE}/shiryo/image?id={volume_id}"
                )
            return [
                Resource(
                    url=src,
                    resource_type=ResourceType.IMAGE,
                    order=index,
                    volume="0001",
                    page=str(index),
                    filename=f"{index:04d}_1冊目-{index:03d}.jpg",
                )
                for index, src in enumerate(images, 1)
            ]

        volumes = self._volume_cache.get(book_id)
        if volumes is None:
            html = await self._fetch(f"{BASE}/shiryo/detail?id={book_id}")
            volumes = self._parse_volume_links(html)
            self._volume_cache[book_id] = volumes
        if not volumes:
            raise MetadataExtractionError(
                f"[kariya] 书目页里没有可阅览的册：{BASE}/shiryo/detail?id={book_id}\n"
                f"（可能尚未数字化，或页面结构已改版）"
            )

        semaphore = asyncio.Semaphore(6)

        async def fetch_one(volume: dict):
            async with semaphore:
                return await self._fetch_volume(volume)

        fetched = await asyncio.gather(*(fetch_one(volume) for volume in volumes))
        resources: List[Resource] = []
        for volume_no, (volume, images) in enumerate(fetched, 1):
            for page_no, image_url in enumerate(images, 1):
                order = len(resources) + 1
                resources.append(Resource(
                    url=image_url,
                    resource_type=ResourceType.IMAGE,
                    order=order,
                    volume=f"{volume_no:04d}",
                    page=f"{volume['label']} 第{page_no}頁",
                    filename=f"{order:04d}_{volume_no}冊目-{page_no:03d}.jpg",
                ))
        return resources
