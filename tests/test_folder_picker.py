"""The settings-page directory chooser API and its create-folder rules."""

from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from bookget.config import Config
from bookget.server.app import create_app
from bookget.server.folders import create_folder, list_folders


@pytest.mark.asyncio
async def test_folder_api_lists_places_entries_and_creates_folder(tmp_path):
    (tmp_path / "子目录").mkdir()
    app = create_app(Config())
    async with TestClient(TestServer(app)) as client:
        listing = await (await client.get("/api/folders", params={"path": str(tmp_path)})).json()
        assert listing["path"] == str(tmp_path)
        assert any(item["name"] == "子目录" for item in listing["entries"])
        names = [item["name"] for item in listing["places"]]
        assert names[0] == "此电脑"
        assert "个人目录" in names
        created = await client.post("/api/folders/create", json={"parent": str(tmp_path), "name": "新书库"})
        assert created.status == 201
        assert (tmp_path / "新书库").is_dir()
        duplicate = await client.post("/api/folders/create", json={"parent": str(tmp_path), "name": "新书库"})
        assert duplicate.status == 400
        assert "同名" in (await duplicate.json())["error"]


def test_roots_and_invalid_directory_errors():
    roots = list_folders("")
    assert roots["crumbs"] == [{"name": "此电脑", "path": ""}]
    assert roots["entries"]
    with pytest.raises(ValueError, match="找不到"):
        list_folders(str(Path("__missing_folder_for_picker_test__")))
    with pytest.raises(ValueError, match="不能使用"):
        create_folder("C:\\", "bad/name")
