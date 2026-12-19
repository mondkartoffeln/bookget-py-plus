"""Offline end-to-end tests for the e-rara adapter using a local fake IIIF server."""

import io
from pathlib import Path
import pytest
from aiohttp import web
from PIL import Image

from bookget.adapters.iiif.erara import ERaraAdapter
from bookget.config import Config
from bookget.core import resource_manager as rm_module
from bookget.core.resource_manager import ResourceManager
from bookget.models.book import Resource, ResourceType
from bookget.outline import load_structure


def _jpeg(tag: int) -> bytes:
    # Noise gives a valid JPEG well above the default 1024-byte minimum.
    image = Image.effect_noise((180, 220), 70 + tag).convert("RGB")
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=80)
    return buf.getvalue()


class _FakeERara:
    def __init__(self):
        self.image_bytes = {"1": _jpeg(1), "2": _jpeg(2), "bad": b"not-a-jpeg" * 200}
        self.image_requests: dict[str, int] = {}
        self.runner = None
        self.base = ""
        self.manifest = {}
        self.zoom_html = (
            Path(__file__).parent / "fixtures" / "erara_zoom_22444848.html"
        ).read_text(encoding="utf-8")

    async def __aenter__(self):
        app = web.Application()
        app.router.add_get("/i3f/v20/22444847/manifest", self._manifest)
        app.router.add_get("/img/{key}/full/max/0/default.jpg", self._image)
        app.router.add_get("/bad.jpg", self._bad)
        app.router.add_get("/sbs/content/zoom/22444848", self._zoom)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        self.manifest = self._make_manifest()
        return self

    async def __aexit__(self, *exc):
        await self.runner.cleanup()

    async def _manifest(self, request):
        return web.json_response(self.manifest)

    async def _image(self, request):
        key = request.match_info["key"]
        self.image_requests[key] = self.image_requests.get(key, 0) + 1
        return web.Response(body=self.image_bytes[key], content_type="image/jpeg")

    async def _bad(self, request):
        return web.Response(body=self.image_bytes["bad"], content_type="image/jpeg")

    async def _zoom(self, request):
        return web.Response(text=self.zoom_html, content_type="text/html")

    def _make_manifest(self):
        base = self.base
        canvases = []
        for i, label in ((1, "1r"), (2, "1v")):
            canvases.append({
                "id": f"{base}/canvas/{i}", "type": "Canvas", "label": {"none": [label]},
                "width": 180, "height": 220,
                "items": [{"id": f"{base}/page/{i}", "type": "AnnotationPage", "items": [{
                    "id": f"{base}/anno/{i}", "type": "Annotation", "motivation": "painting",
                    "body": {
                        "id": f"{base}/img/{i}/full/max/0/default.jpg", "type": "Image",
                        "format": "image/jpeg",
                        "service": [{"id": f"{base}/img/{i}", "type": "ImageService3", "profile": "level2"}],
                    },
                }]}]})
        return {
            "@context": "http://iiif.io/api/presentation/3/context.json",
            "id": f"{base}/i3f/v20/22444847/manifest",
            "type": "Manifest", "label": {"none": ["Testbuch: mit Struktur"]},
            "metadata": [
                {"label": "Titel", "value": "Testbuch: mit Struktur"},
                {"label": "Autor, Beteiligte", "value": "Autor A ; Autor B"},
                {"label": "Impressum", "value": "Zürich : Testverlag, 1543"},
                {"label": "Umfang", "value": "2 Bl."},
                {"label": "Besitzende Institution", "value": "Zentralbibliothek"},
                {"label": "DOI", "value": "10.3931/e-rara-1"},
                {"label": "Unbekanntes Feld", "value": "原样保留"},
            ],
            "items": canvases,
            "structures": [
                {"id": f"{base}/range/top", "type": "Range", "label": "Table of Contents",
                 "viewingHint": "top", "items": [{"id": f"{base}/range/v1"}, {"id": f"{base}/range/v2"}]},
                {"id": f"{base}/range/v1", "type": "Range", "label": "Liber primus",
                 "items": [f"{base}/canvas/1"]},
                {"id": f"{base}/range/v2", "type": "Range", "label": "Liber secundus",
                 "items": [f"{base}/canvas/2"]},
            ],
        }


def _config() -> Config:
    config = Config()
    config.download.request_delay = 0
    config.download.retry_attempts = 1
    config.download.retry_delay = 0
    config.download.timeout = 5
    return config


def _adapter_for(server: _FakeERara, config: Config) -> ERaraAdapter:
    adapter = ERaraAdapter(config)
    adapter.extract_book_id("https://www.e-rara.ch/id/22444847")
    adapter._manifest_url_override = f"{server.base}/i3f/v20/22444847/manifest"
    return adapter


@pytest.mark.asyncio
async def test_erara_download_metadata_structure_atomic_resume(tmp_path, monkeypatch):
    async with _FakeERara() as server:
        config = _config()
        book_url = "https://www.e-rara.ch/id/22444847"
        book_dir = tmp_path / "book"

        async def download_once():
            adapter = _adapter_for(server, config)
            monkeypatch.setattr(
                rm_module, "get_adapter",
                lambda url, cfg=None, _adapter=adapter: _adapter,
            )
            manager = ResourceManager(config)
            try:
                return await manager.download(book_url, output_dir=book_dir)
            finally:
                await manager.close()

        task = await download_once()
        assert task.downloaded_count == 2 and task.failed_count == 0
        assert task.metadata.title == "Testbuch: mit Struktur"
        assert [c.name for c in task.metadata.creators] == ["Autor A", "Autor B"]
        assert task.metadata.publisher == "Zürich : Testverlag, 1543"
        assert task.metadata.date == "1543"
        assert task.metadata.collection_unit == "Zentralbibliothek"
        assert task.metadata.doi == "10.3931/e-rara-1"
        assert any("Unbekanntes Feld: 原样保留" == note for note in task.metadata.notes)
        assert (book_dir / "raw.erara.json").is_file()
        structure = load_structure(book_dir)
        assert structure is not None and structure.semantic
        assert [node.title for node in structure.nodes] == ["Liber primus", "Liber secundus"]
        assert (book_dir / "images" / "0001.jpg").read_bytes() == server.image_bytes["1"]
        assert (book_dir / "images" / "0002.jpg").read_bytes() == server.image_bytes["2"]
        assert not list((book_dir / "images").glob("*.part"))
        assert not (book_dir / ".download_state.json").exists()

        # A truncated/corrupt final file is not skipped just because it is big.
        corrupt = book_dir / "images" / "0002.jpg"
        corrupt.write_bytes(b"corrupt" * 300)
        server.image_requests.clear()
        second_task = await download_once()
        assert second_task.downloaded_count == 2 and second_task.failed_count == 0
        assert server.image_requests == {"2": 1}, server.image_requests
        assert corrupt.read_bytes() == server.image_bytes["2"]


@pytest.mark.asyncio
async def test_erara_bad_jpeg_never_becomes_final_file(tmp_path):
    async with _FakeERara() as server:
        config = _config()
        adapter = _adapter_for(server, config)
        out = tmp_path / "bad.jpg"
        resource = Resource(url=server.base + "/bad.jpg", resource_type=ResourceType.IMAGE)
        ok = await adapter.fetch_resource(resource, out)
        await adapter.close()
        assert ok is False
        assert not out.exists() and not out.with_name("bad.jpg.part").exists()


@pytest.mark.asyncio
async def test_erara_v3_original_image_urls_and_metadata(tmp_path):
    async with _FakeERara() as server:
        adapter = _adapter_for(server, _config())
        metadata = await adapter.get_metadata("22444847")
        assert metadata.title == "Testbuch: mit Struktur"
        assert metadata.raw_metadata == server.manifest
        resources = await adapter.get_image_list("22444847")
        await adapter.close()
        assert [r.page for r in resources] == ["1r", "1v"]
        assert resources[0].url == f"{server.base}/img/1/full/max/0/default.jpg"
        assert resources[1].filename == ""  # default filename is 0002.jpg
        assert resources[1].get_filename() == "0002.jpg"


@pytest.mark.asyncio
async def test_zoom_entry_resolves_publication_id_before_task_and_output_dir(tmp_path, monkeypatch):
    async with _FakeERara() as server:
        config = _config()
        config.storage.output_root = tmp_path / "downloads"
        adapter = _adapter_for(server, config)
        zoom_url = server.base + "/sbs/content/zoom/22444848"
        monkeypatch.setattr(
            rm_module, "get_adapter",
            lambda url, cfg=None, _adapter=adapter: _adapter,
        )
        manager = ResourceManager(config)
        try:
            task = await manager.download(zoom_url)
        finally:
            await manager.close()
        assert task.book_id == "22444847"
        assert task.metadata.source_id == "22444847"
        assert Path(task.output_dir).name == "22444847"
        assert task.downloaded_count == 2 and task.failed_count == 0
        assert adapter._zoom_relation is not None
        assert adapter._zoom_relation.book_id == "22444847"
        assert "publicationID" in adapter._zoom_relation.evidence
        assert (Path(task.output_dir) / "structure.json").exists()


@pytest.mark.asyncio
async def test_zoom_entry_resolves_in_discover_and_saves_outline_inputs(tmp_path, monkeypatch):
    """The GUI uses discover/incremental; zoom must resolve there too."""
    async with _FakeERara() as server:
        config = _config()
        adapter = _adapter_for(server, config)
        monkeypatch.setattr(
            rm_module, "get_adapter",
            lambda url, cfg=None, _adapter=adapter: _adapter,
        )
        manager = ResourceManager(config)
        book_dir = tmp_path / "discovered"
        try:
            manifest = await manager.discover(
                server.base + "/sbs/content/zoom/22444848",
                output_dir=book_dir,
                depth=1,
            )
        finally:
            await manager.close()
        assert manifest.book_id == "22444847"
        assert (book_dir / "raw.erara.json").exists()
        structure = load_structure(book_dir)
        assert structure is not None
        assert [node.title for node in structure.nodes] == ["Liber primus", "Liber secundus"]


@pytest.mark.asyncio
async def test_gui_one_click_downloads_and_builds_pdf_with_manual_tsv(tmp_path, monkeypatch):
    import pymupdf
    from bookget.server.sse import EventBus
    from bookget.server.tasks import TaskManager

    async with _FakeERara() as server:
        config = _config()
        adapter = _adapter_for(server, config)
        monkeypatch.setattr(
            rm_module, "get_adapter",
            lambda url, cfg=None, _adapter=adapter: _adapter,
        )
        tasks = TaskManager(config, EventBus())
        book_dir = tmp_path / "oneclick"
        outline = "id\tparent\ttitle\tstart_canvas\nv\t\tLiber primus\t1r\nc\tv\tCaput primum\t1v\n"
        task_id = tasks.start_download(
            url=server.base + "/sbs/content/zoom/22444848",
            output_dir=str(book_dir),
            build_pdf=True,
            book_name="阿方索天体运动表",
            outline_tsv=outline,
        )
        info = tasks._tasks[task_id]
        await info.asyncio_task
        assert info.status == "completed", info.error
        pdfs = list((book_dir / "pdf").glob("*.pdf"))
        assert len(pdfs) == 1
        assert pdfs[0].name == "1543.阿方索天体运动表.Testbuch.pdf"
        with pymupdf.open(pdfs[0]) as doc:
            toc = doc.get_toc(simple=True)
        assert [1, "Liber primus", 1] in toc
        assert [2, "Caput primum", 2] in toc


@pytest.mark.asyncio
async def test_gui_discover_allocates_a_title_named_book_folder(tmp_path, monkeypatch):
    from bookget.server.sse import EventBus
    from bookget.server.tasks import TaskManager

    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    async with _FakeERara() as server:
        config = _config()
        adapter = _adapter_for(server, config)
        monkeypatch.setattr(
            rm_module, "get_adapter",
            lambda url, cfg=None, _adapter=adapter: _adapter,
        )
        tasks = TaskManager(config, EventBus())
        root = tmp_path / "library"
        manifest = await tasks.discover(server.base + "/sbs/content/zoom/22444848", str(root), depth=1)
        book_dir = Path(manifest["output_dir"])
        assert book_dir.parent == root.resolve()
        assert book_dir.name == "Testbuch_ mit Struktur"
        assert (book_dir / "structure.json").is_file()
        # Recognizing the same book again reuses that folder instead of creating -02.
        second = await tasks.discover(server.base + "/sbs/content/zoom/22444848", str(root), depth=1)
        assert Path(second["output_dir"]) == book_dir


@pytest.mark.asyncio
async def test_gui_discover_accepts_separate_book_and_folder_names(tmp_path, monkeypatch):
    from bookget.server.sse import EventBus
    from bookget.server.tasks import TaskManager

    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    async with _FakeERara() as server:
        config = _config()
        adapter = _adapter_for(server, config)
        monkeypatch.setattr(rm_module, "get_adapter", lambda url, cfg=None, _adapter=adapter: _adapter)
        tasks = TaskManager(config, EventBus())
        data = await tasks.discover(
            server.base + "/sbs/content/zoom/22444848", str(tmp_path / "library"),
            name="阿方索图版", book_name="阿方索天体运动表",
        )
        assert Path(data["output_dir"]).name == "阿方索图版"
        assert data["title"] == "阿方索天体运动表"
