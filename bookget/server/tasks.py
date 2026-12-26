"""TaskManager — wraps ResourceManager for concurrent HTTP-driven downloads."""
import asyncio
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import Config
from ..core.resource_manager import ResourceManager
from ..models.manifest import DownloadManifest, NodeStatus
from ..adapters.registry import AdapterRegistry
from ..logger import logger
from .sse import EventBus


@dataclass
class TaskInfo:
    task_id: str
    url: str
    output_dir: str
    status: str = "pending"          # pending | running | completed | failed | cancelled
    asyncio_task: Any = field(default=None, repr=False)
    manifest: DownloadManifest | None = None
    error: str | None = None
    book_name: str = ""


class TaskManager:
    """
    Manages active download tasks and exposes methods for the HTTP API.
    All methods are coroutines safe to call from aiohttp handlers.
    """

    def __init__(self, config: Config, bus: EventBus):
        self.config = config
        self.bus = bus
        self._tasks: dict[str, TaskInfo] = {}

    # ── Public API ──────────────────────────────────────────────────────────

    async def search(
        self, site_id: str, query: str, limit: int = 20, offset: int = 0,
    ) -> dict:
        """Search for books on a specific site."""
        manager = ResourceManager(self.config)
        try:
            return await manager.search(site_id, query, limit, offset)
        finally:
            await manager.close()

    async def match_book(
        self, site_id: str, title: str, authors: list[str] | None = None,
    ) -> dict:
        """Match a title (+ authors) against a site's catalog."""
        manager = ResourceManager(self.config)
        try:
            return await manager.match_book(site_id, title, authors or [])
        finally:
            await manager.close()

    async def discover(
        self, url: str, output_dir: str | None, depth: int = 1, index_id: str = "",
        name: str = "", book_name: str = "",
    ) -> dict:
        """Discover book structure inside one stable, human-readable folder.

        ``output_dir`` is the download root, not the final book directory:
        the same title-based folder naming and collision rules as GO+ apply.
        """
        manager = ResourceManager(self.config)
        try:
            metadata = await manager.get_metadata(url, index_id=index_id)
            root = Path(output_dir) if output_dir else self.config.storage.output_root
            book_id = metadata.source_id or metadata.title or url
            key = f"{metadata.source_site or 'book'}:{book_id}"
            from ..bookdir import allocate_folder
            book_dir = await asyncio.to_thread(
                allocate_folder, root, key, name or book_name, metadata.title or str(book_id)
            )
            manifest = await manager.discover(
                url=url,
                output_dir=book_dir,
                depth=depth,
                index_id=index_id,
            )
            if book_name.strip():
                manifest.title = book_name.strip()
                manifest.save(book_dir / "manifest.json")
            data = manifest.to_dict()
            data["output_dir"] = str(book_dir)
            return data
        finally:
            await manager.close()

    async def expand_node(
        self, url: str, output_dir: str, node_id: str
    ) -> dict:
        """Expand a manifest node and return updated manifest as dict."""
        manager = ResourceManager(self.config)
        try:
            manifest = await manager.expand_manifest_node(
                url=url,
                output_dir=Path(output_dir),
                node_id=node_id,
            )
            return manifest.to_dict()
        finally:
            await manager.close()

    def start_download(
        self,
        url: str,
        output_dir: str,
        node_ids: list[str] | None = None,
        concurrency: int = 1,
        index_id: str = "",
        task_id: str | None = None,
        build_pdf: bool = False,
        outline_tsv: str | None = None,
        book_name: str = "",
    ) -> str:
        """
        Start an incremental download task asynchronously.
        Returns task_id immediately; progress is pushed via EventBus.

        `task_id` lets the caller supply its own id. The web UI keys its
        manifests and progress bars by the id it already used for discovery,
        so minting a fresh server-side id made every SSE event arrive under an
        id the UI had never seen: node statuses never refreshed, and each run
        added another progress bar that could not be matched to the old one.
        """
        task_id = task_id or str(uuid.uuid4())[:8]
        info = TaskInfo(task_id=task_id, url=url, output_dir=output_dir, book_name=book_name)
        self._tasks[task_id] = info

        info.asyncio_task = asyncio.create_task(
            self._run_download(task_id, url, output_dir, node_ids, concurrency, index_id,
                               build_pdf=build_pdf, outline_tsv=outline_tsv,
                               book_name=book_name)
        )
        return task_id

    async def cancel(self, task_id: str) -> bool:
        info = self._tasks.get(task_id)
        if not info:
            return False
        if info.asyncio_task and not info.asyncio_task.done():
            info.asyncio_task.cancel()
            info.status = "cancelled"
            self.bus.publish("task_error", {"taskId": task_id, "message": "已取消"})
            return True
        return False

    async def delete_nodes(
        self, task_id: str, node_ids: list[str], output_dir: str | None = None,
    ) -> dict:
        """Delete a node's downloaded files and reset it to PENDING.

        Two things used to be wrong here:
          * it only flipped the manifest status and **deleted no files at all**,
            yet still answered {"deleted": true} — a plain false success;
          * it required a live in-memory task, so deleting right after
            「发现结构」(no download started yet) just 404'd.

        Now the manifest is loaded from disk when the task isn't in memory, the
        files listed in each node's source_data are actually removed, and the
        caller gets the real count back.
        """
        from ..models.manifest import NodeStatus

        info = self._tasks.get(task_id)
        base_dir = Path(output_dir or (info.output_dir if info else "") or ".")

        manifest = info.manifest if info else None
        if manifest is None:
            # Fall back to the manifest on disk so delete works after a plain
            # discover, or after the server was restarted.
            manifest_path = base_dir / "manifest.json"
            if not manifest_path.is_file():
                return {"deleted": False, "error": "manifest not found",
                        "removed_files": 0}
            try:
                manifest = DownloadManifest.from_dict(
                    json.loads(manifest_path.read_text(encoding="utf-8")))
            except Exception as e:
                return {"deleted": False, "error": f"cannot read manifest: {e}",
                        "removed_files": 0}

        manager = ResourceManager(self.config)
        removed = 0
        missing_nodes: list[str] = []
        try:
            path_map = manager._build_node_path_map(manifest.root, base_dir)
            for node_id in node_ids:
                node = manifest.find_node(node_id)
                if node is None:
                    missing_nodes.append(node_id)
                    continue
                # Deleting a parent must also clear everything beneath it,
                # otherwise a volume's pages survive while it claims PENDING.
                for target in self._walk_nodes(node):
                    target_dir, _ = path_map.get(target.id, (base_dir, None))
                    removed += self._remove_node_files(target, Path(target_dir))
                    # DISCOVERED, not PENDING: get_downloadable_nodes() only
                    # picks up {DISCOVERED, FAILED, DOWNLOADING}, so resetting
                    # to PENDING ("children not yet expanded") left the node
                    # permanently un-redownloadable — the UI would report
                    # "0 downloadable" forever after a delete.
                    target.status = NodeStatus.DISCOVERED
                    target.downloaded_items = 0

            manager._save_hierarchical_manifests(manifest, base_dir)
            if info is not None:
                info.manifest = manifest
            # Tell the UI so the tree repaints without a manual re-discover.
            self.bus.publish("manifest_updated", {
                "taskId": task_id,
                "manifest": manifest.to_dict(),
            })
            return {
                "deleted": True,
                "removed_files": removed,
                "missing_nodes": missing_nodes,
            }
        finally:
            await manager.close()

    @staticmethod
    def _walk_nodes(node):
        """Yield `node` and every descendant, deepest first."""
        for child in (getattr(node, "children", None) or []):
            yield from TaskManager._walk_nodes(child)
        yield node

    @staticmethod
    def _remove_node_files(node, node_dir: Path) -> int:
        """Delete the files a node produced. Returns how many were removed."""
        removed = 0
        source = getattr(node, "source_data", None) or {}
        names = [
            item.get("filename")
            for item in (source.get("images") or [])
            if isinstance(item, dict) and item.get("filename")
        ]
        for name in names:
            target = node_dir / name
            try:
                if target.is_file():
                    target.unlink()
                    removed += 1
            except OSError as e:
                logger.warning(f"could not delete {target}: {e}")

        # Non-leaf nodes own a directory; drop it once it's empty.
        try:
            if (node_dir.is_dir() and node_dir.name
                    and not any(node_dir.iterdir())):
                node_dir.rmdir()
        except OSError:
            pass
        return removed

    def get_task(self, task_id: str) -> TaskInfo | None:
        return self._tasks.get(task_id)

    def list_tasks(self) -> list[dict]:
        return [
            {
                "task_id": t.task_id,
                "url": t.url,
                "output_dir": t.output_dir,
                "status": t.status,
                "manifest_progress": t.manifest.get_progress() if t.manifest else None,
                "error": t.error,
            }
            for t in self._tasks.values()
        ]

    def get_supported_sites(self) -> list[dict]:
        return AdapterRegistry.list_adapters()

    def check_url(self, url: str) -> dict:
        adapter = AdapterRegistry.get_for_url(url)
        if adapter:
            return {
                "supported": True,
                "site": {
                    "site_id": adapter.site_id,
                    "site_name": adapter.site_name,
                    "site_domains": list(adapter.site_domains),
                    "supports_text": adapter.supports_text,
                    "supports_images": getattr(adapter, "supports_images", True),
                    "supports_pdf": getattr(adapter, "supports_pdf", False),
                },
            }
        return {"supported": False}

    # ── Internal ─────────────────────────────────────────────────────────────

    @staticmethod
    def _is_pdf_only_site(url: str) -> bool:
        """Sites that deliver a ready-made PDF instead of page images.

        The one-click archive path builds a lossless PDF from images. Passing
        a PDF-only adapter's placeholder ``ResourceType.PDF`` through
        ``ResourceManager.download`` would hand a detail-page URL to the image
        downloader and leave ``images/`` with no pictures. Those sites must
        instead use the adapter's custom ``download_node`` via the incremental
        path (NLC Reader Cloud fetches a short-lived token there; UTokyo
        Shanben has its own PDF downloader too).
        """
        adapter_cls = AdapterRegistry.get_for_url(url)
        return bool(
            adapter_cls is not None
            and getattr(adapter_cls, "supports_pdf", False)
            and not getattr(adapter_cls, "supports_images", True)
        )

    async def _run_download(
        self,
        task_id: str,
        url: str,
        output_dir: str,
        node_ids: list[str] | None,
        concurrency: int,
        index_id: str,
        build_pdf: bool = False,
        outline_tsv: str | None = None,
        book_name: str = "",
    ):
        info = self._tasks[task_id]
        info.status = "running"
        manager = ResourceManager(self.config)

        def progress_cb(completed: int, total: int):
            self.bus.publish("progress", {
                "taskId": task_id,
                "completed": completed,
                "total": total,
                "percent": round(completed * 100 / total) if total > 0 else 0,
            })

        def status_cb(event_type: str, data: dict):
            if event_type not in ("downloading", "downloaded", "expanded"):
                return
            # Prefer the LIVE manifest carried on the event. info.manifest is
            # only assigned after download_incremental() returns, so using it
            # here re-published the stale discovery-time copy and every volume
            # stayed "待下载" in the UI until the user hit 发现结构 again.
            live = data.get("manifest")
            manifest_obj = live if live is not None else info.manifest
            if manifest_obj is None:
                return
            # Keep the task's own copy current too, so /api/tasks reflects
            # in-flight state rather than lagging a whole run behind.
            if live is not None:
                info.manifest = live
            self.bus.publish("manifest_updated", {
                "taskId": task_id,
                "manifest": manifest_obj.to_dict(),
            })

        try:
            manifest = info.manifest
            if build_pdf and not self._is_pdf_only_site(url):
                # One-click archive path: the higher-level download is the
                # same robust path as `bookget download`, so it writes
                # images/, metadata.json, raw manifest and structure.json in
                # the exact layout build_book_pdf expects.
                task = await manager.download(
                    url=url,
                    output_dir=Path(output_dir),
                    index_id=index_id,
                    progress_callback=progress_cb,
                )
                if task.failed_count:
                    raise RuntimeError(
                        f"{task.failed_count} 张图片下载失败，未生成 PDF。重新提交同一地址会跳过已完成文件。"
                    )
                if task.downloaded_count == 0:
                    raise RuntimeError("没有下载到可用于 PDF 的图像。")
                import os
                import tempfile
                tsv_path = None
                try:
                    if outline_tsv and outline_tsv.strip():
                        fd, path = tempfile.mkstemp(prefix="bookget-outline-", suffix=".tsv")
                        with os.fdopen(fd, "w", encoding="utf-8") as handle:
                            handle.write(outline_tsv)
                        tsv_path = path
                    from ..pdf import build_book_pdf
                    from ..pdf.naming import pdf_output_path
                    pdf_path = await asyncio.to_thread(
                        build_book_pdf, Path(output_dir),
                        out_path=pdf_output_path(Path(output_dir), book_name=book_name or None),
                        outline_tsv=tsv_path)
                finally:
                    if tsv_path:
                        Path(tsv_path).unlink(missing_ok=True)
                if manifest is not None:
                    self._mark_manifest_complete(manifest.root)
                    self.bus.publish("manifest_updated", {
                        "taskId": task_id,
                        "manifest": manifest.to_dict(),
                    })
                info.status = "completed"
                self.bus.publish("task_completed", {
                    "taskId": task_id,
                    "pdf": str(pdf_path),
                    **({"manifest": manifest.to_dict()} if manifest is not None else {}),
                })
                return
            manifest = await manager.download_incremental(
                url=url,
                output_dir=Path(output_dir),
                node_ids=node_ids,
                index_id=index_id,
                progress_callback=progress_cb,
                status_callback=status_cb,
                concurrency=max(1, concurrency),
            )
            info.manifest = manifest
            info.status = "completed"
            self.bus.publish("task_completed", {
                "taskId": task_id,
                "manifest": manifest.to_dict(),
            })
        except asyncio.CancelledError:
            info.status = "cancelled"
        except Exception as exc:
            info.status = "failed"
            info.error = str(exc)
            self.bus.publish("task_error", {
                "taskId": task_id,
                "message": str(exc),
            })
        finally:
            await manager.close()

    @staticmethod
    def _mark_manifest_complete(node) -> None:
        for child in getattr(node, "children", []) or []:
            TaskManager._mark_manifest_complete(child)
        node.status = NodeStatus.COMPLETED
        if getattr(node, "total_items", 0):
            node.downloaded_items = node.total_items
