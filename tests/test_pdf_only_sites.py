from pathlib import Path

import pytest

from bookget.server import tasks as tasks_module
from bookget.server.sse import EventBus
from bookget.server.tasks import TaskManager


NLC_READ_URL = (
    "http://read.nlc.cn/allSearch/searchDetail?"
    "searchType=10024&showType=1&indexName=data_892&fid=002300722"
)


class _FakeManifest:
    def to_dict(self):
        return {"book_id": "nlc-read-pdf"}


class _FakeManager:
    def __init__(self):
        self.incremental_calls = []
        self.closed = False

    async def download(self, *args, **kwargs):
        raise AssertionError(
            "PDF-only sites must not enter the image downloader/merge path"
        )

    async def download_incremental(self, **kwargs):
        self.incremental_calls.append(kwargs)
        return _FakeManifest()

    async def close(self):
        self.closed = True


def test_nlc_read_cloud_url_is_pdf_only_not_an_image_site():
    assert TaskManager._is_pdf_only_site(NLC_READ_URL) is True
    assert TaskManager._is_pdf_only_site(
        "https://iiif.example.org/iiif/2/book/manifest.json"
    ) is False
    assert TaskManager._is_pdf_only_site(
        "https://archive.org/details/example"
    ) is False


@pytest.mark.asyncio
async def test_one_click_on_pdf_only_site_uses_incremental_pdf_downloader(
    tmp_path, monkeypatch
):
    fake = _FakeManager()
    monkeypatch.setattr(tasks_module, "ResourceManager", lambda _config: fake)
    tasks = TaskManager(object(), EventBus())

    task_id = tasks.start_download(
        url=NLC_READ_URL,
        output_dir=str(tmp_path / "東國名將傳"),
        build_pdf=True,
        outline_tsv="id\tparent\ttitle\tstart_canvas\nv\t\tVolume\t1r\n",
    )
    info = tasks._tasks[task_id]
    await info.asyncio_task

    assert info.status == "completed", info.error
    assert len(fake.incremental_calls) == 1
    assert fake.incremental_calls[0]["url"] == NLC_READ_URL
    assert Path(fake.incremental_calls[0]["output_dir"]) == tmp_path / "東國名將傳"
    assert fake.closed is True


def test_one_click_labels_pdf_only_sites_as_original_pdf_and_shows_real_capabilities():
    dashboard = (
        Path(__file__).resolve().parents[1]
        / "ui/src/components/DownloadDashboard.tsx"
    ).read_text(encoding="utf-8")
    assert "const pdfOnlySite = Boolean(siteInfo && !siteInfo.supports_images && siteInfo.supports_pdf);" in dashboard
    assert "{siteInfo.supports_images && <span className=\"feature-chip\">图片</span>}" in dashboard
    assert "{siteInfo.supports_pdf && <span className=\"feature-chip\">PDF</span>}" in dashboard
    assert "下载原站 PDF" in dashboard
    assert "一键下载原站 PDF" in dashboard
    assert "不会重编码" in dashboard
