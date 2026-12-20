"""The GO+-style 我的书库 data and folder-opening endpoints."""

import pytest
from aiohttp.test_utils import TestClient, TestServer

from bookget.config import Config
from bookget.server.app import create_app
from bookget.server import library as library_module
from bookget.server.library import scan_library


def test_scan_library_counts_books_files_sizes_and_skips_hidden(tmp_path):
    book = tmp_path / "阿方索天体运动表"
    (book / "images").mkdir(parents=True)
    (book / "pdf").mkdir()
    (book / "images" / "0001.jpg").write_bytes(b"abc")
    (book / "pdf" / "result.pdf").write_bytes(b"123456")
    (tmp_path / ".hidden").write_text("ignored", encoding="utf-8")
    (tmp_path / "cover.png").write_bytes(b"pngdata")
    (tmp_path / "notes.txt").write_text("ignored", encoding="utf-8")
    data = scan_library(tmp_path)
    assert data["root"] == str(tmp_path.resolve())
    assert data["total"] == 2
    by_name = {book["name"]: book for book in data["books"]}
    assert by_name["阿方索天体运动表"]["kind"] == "folder"
    assert by_name["阿方索天体运动表"]["files"] == 2
    assert by_name["阿方索天体运动表"]["size"] == 9
    assert by_name["cover.png"]["kind"] == "file"


def test_open_library_item_opens_files_directly_and_folders_as_folders(tmp_path, monkeypatch):
    photo = tmp_path / "书.pdf"
    photo.write_bytes(b"%PDF-test")
    folder = tmp_path / "一本书"
    folder.mkdir()
    calls: list[str] = []
    shown: list[str] = []
    monkeypatch.setattr(library_module.sys, "platform", "win32")
    monkeypatch.setattr(library_module.os, "startfile", lambda path: calls.append(path), raising=False)
    monkeypatch.setattr(library_module, "_show_explorer_window", shown.append)
    library_module.open_library_item(tmp_path, "书.pdf")
    assert calls == [str(photo)]
    assert shown == []
    library_module.open_library_item(tmp_path, "一本书")
    assert calls[-1] == str(folder)
    assert shown[-1] == "一本书"
    library_module.open_library_item(tmp_path)
    assert calls[-1] == str(tmp_path)
    assert shown[-1] == tmp_path.name


def test_explorer_window_title_matches_folder_without_matching_others():
    assert library_module._explorer_title_matches("古今算學叢書第三", "古今算學叢書第三")
    assert library_module._explorer_title_matches("古今算學叢書第三 - 文件资源管理器", "古今算學叢書第三")
    assert library_module._explorer_title_matches("古今算學叢書第三 - File Explorer", "古今算學叢書第三")
    assert not library_module._explorer_title_matches("另一个文件夹", "古今算學叢書第三")
    assert not library_module._explorer_title_matches("", "古今算學叢書第三")


@pytest.mark.asyncio
async def test_library_endpoints_and_reject_path_escape(tmp_path, monkeypatch):
    from bookget.server import routes

    root = tmp_path / "书库"
    root.mkdir()
    (root / "一本 书").mkdir()
    config = Config()
    config.storage.output_root = root
    opened: list[tuple[str, str]] = []
    real_open = routes.open_library_item
    monkeypatch.setattr(routes, "open_library_item", lambda base, name="": opened.append((str(base), name)))
    async with TestClient(TestServer(create_app(config))) as client:
        listing = await (await client.get("/api/library")).json()
        assert listing["total"] == 1 and listing["books"][0]["name"] == "一本 书"
        opened_resp = await client.post("/api/library/open", json={"name": "一本 书"})
        assert opened_resp.status == 200 and opened[-1][1] == "一本 书"
        root_resp = await client.post("/api/library/open", json={})
        assert root_resp.status == 200 and opened[-1][1] == ""
        monkeypatch.setattr(routes, "open_library_item", real_open)
        escape = await client.post("/api/library/open", json={"name": "../bookget-py-plus"})
        assert escape.status == 400
        missing = await client.post("/api/library/open", json={"name": "不存在"})
        assert missing.status == 404
