"""GUI settings: persist the default save directory without changing env precedence."""

import json

import pytest
from aiohttp.test_utils import TestClient, TestServer

from bookget.config import Config, load_user_storage_root, user_config_path
from bookget.server.app import create_app


@pytest.mark.asyncio
async def test_default_save_directory_can_be_changed_and_persisted(tmp_path, monkeypatch):
    monkeypatch.delenv("GUJI_OUTPUT_DIR", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    app = create_app(Config())
    new_dir = tmp_path / "我的 书库" / "raw"
    async with TestClient(TestServer(app)) as client:
        response = await client.post("/api/config", json={"defaultOutputDir": str(new_dir)})
        assert response.status == 200
        data = await response.json()
        assert data["ok"] is True and data["defaultOutputDir"] == str(new_dir)
        again = await (await client.get("/api/config")).json()
        assert again["defaultOutputDir"] == str(new_dir)
        assert again["envOverride"] is False
        assert again["configPath"] == str(user_config_path())
    assert app["config"].storage.output_root == new_dir
    saved = json.loads(user_config_path().read_text(encoding="utf-8"))
    assert saved["storage"]["output_root"] == str(new_dir)
    assert saved["download_dir"] == str(new_dir)
    assert saved["version"] == 1
    loaded = Config()
    assert load_user_storage_root(loaded) is True
    assert loaded.storage.output_root == new_dir


@pytest.mark.asyncio
async def test_relative_and_env_overridden_save_paths_are_rejected(tmp_path, monkeypatch):
    monkeypatch.delenv("GUJI_OUTPUT_DIR", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    app = create_app(Config())
    async with TestClient(TestServer(app)) as client:
        response = await client.post("/api/config", json={"defaultOutputDir": "relative/dl"})
        assert response.status == 400
        monkeypatch.setenv("GUJI_OUTPUT_DIR", str(tmp_path / "from-env"))
        response = await client.post("/api/config", json={"defaultOutputDir": str(tmp_path / "other")})
        assert response.status == 409
        assert (await (await client.get("/api/config")).json())["envOverride"] is True


def test_go_download_dir_choice_is_shared_with_python(tmp_path, monkeypatch):
    monkeypatch.delenv("GUJI_OUTPUT_DIR", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    target = tmp_path / "中华古籍"
    user_config_path().parent.mkdir(parents=True)
    user_config_path().write_text(json.dumps({
        "version": 1,
        "download_dir": str(target),
        "storage": {"output_root": str(tmp_path / "stale")},
    }), encoding="utf-8")
    config = Config()
    assert load_user_storage_root(config) is True
    assert config.storage.output_root == target
