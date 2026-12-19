"""REST API route handlers."""
import asyncio
import json
import os
from aiohttp import web

from .sse import sse_stream
from .folders import create_folder, list_folders
from .library import open_library_item, scan_library
from ..config import save_user_storage_root, user_config_path
from .. import __version__


def setup_routes(app: web.Application):
    app.router.add_get("/api/search", handle_search)
    app.router.add_get("/api/match", handle_match)
    app.router.add_get("/api/config", handle_config)
    app.router.add_post("/api/config", handle_save_config)
    app.router.add_get("/api/folders", handle_list_folders)
    app.router.add_post("/api/folders/create", handle_create_folder)
    app.router.add_get("/api/library", handle_library)
    app.router.add_post("/api/library/open", handle_library_open)
    app.router.add_post("/api/shutdown", handle_shutdown)
    app.router.add_get("/api/sites", handle_sites)
    app.router.add_get("/api/sites/check", handle_check_url)
    app.router.add_post("/api/discover", handle_discover)
    app.router.add_post("/api/expand", handle_expand)
    app.router.add_post("/api/download", handle_start_download)
    app.router.add_delete("/api/download/{task_id}", handle_cancel_download)
    app.router.add_get("/api/tasks", handle_list_tasks)
    app.router.add_get("/api/tasks/{task_id}", handle_get_task)
    app.router.add_delete("/api/nodes", handle_delete_nodes)
    app.router.add_get("/api/events", handle_events)
    app.router.add_get("/api/events/{task_id}", handle_events_task)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _json(data, status=200):
    return web.Response(
        status=status,
        content_type="application/json",
        text=json.dumps(data, ensure_ascii=False),
    )


def _err(message: str, status=400):
    return _json({"error": message}, status=status)


async def _body(request: web.Request) -> dict:
    try:
        return await request.json()
    except Exception:
        return {}


# ── Handlers ─────────────────────────────────────────────────────────────────

async def handle_search(request: web.Request):
    site = request.rel_url.query.get("site", "")
    q = request.rel_url.query.get("q", "")
    if not (site and q):
        return _err("site and q parameters required")
    limit = int(request.rel_url.query.get("limit", "20"))
    offset = int(request.rel_url.query.get("offset", "0"))
    tm = request.app["task_manager"]
    try:
        result = await tm.search(site, q, limit, offset)
        return _json(result)
    except Exception as e:
        return _err(str(e), status=500)


async def handle_match(request: web.Request):
    """Exact title (+ optional authors) match, as `bookget match` does."""
    site = request.rel_url.query.get("site", "")
    title = request.rel_url.query.get("title", "")
    if not (site and title):
        return _err("site and title parameters required")
    authors_raw = request.rel_url.query.get("authors", "")
    authors = [a.strip() for a in authors_raw.replace("，", ",").split(",") if a.strip()]
    tm = request.app["task_manager"]
    try:
        result = await tm.match_book(site, title, authors)
        return _json(result)
    except Exception as e:
        return _err(str(e), status=500)


async def handle_config(request: web.Request):
    """Expose server-side defaults, notably the ABSOLUTE output directory.

    The UI used to show the literal "./downloads", which resolves against the
    server process's working directory — so users could not tell where their
    files had actually gone (double-clicking the exe makes the CWD wherever
    Explorer happened to start it).
    """
    from pathlib import Path as _Path

    config = request.app["config"]
    try:
        output_root = str(_Path(config.storage.output_root).resolve())
    except Exception:
        output_root = str(config.storage.output_root)
    return _json({
        "defaultOutputDir": output_root,
        "envOverride": bool(os.environ.get("GUJI_OUTPUT_DIR")),
        "configPath": str(user_config_path()),
        "version": __version__,
    })


async def handle_save_config(request: web.Request):
    """Persist the GUI default save directory into the per-user config file."""
    if os.environ.get("GUJI_OUTPUT_DIR"):
        return _err("环境变量 GUJI_OUTPUT_DIR 正在覆盖界面设置，请先取消该变量后再修改。", 409)
    body = await _body(request)
    raw = str(body.get("defaultOutputDir") or "").strip()
    if not raw:
        return _err("请填写默认保存位置。")
    from pathlib import Path
    target = Path(raw).expanduser()
    if not target.is_absolute():
        return _err("请填写绝对路径，例如 D:\\中华古籍。")
    try:
        target = target.resolve()
        if target.exists() and not target.is_dir():
            return _err("这个路径是一个文件，请选择文件夹。")
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".bookget-write-test"
        try:
            probe.write_text("ok", encoding="utf-8")
        finally:
            probe.unlink(missing_ok=True)
        save_user_storage_root(target)
        request.app["config"].storage.output_root = target
        return _json({"ok": True, "defaultOutputDir": str(target), "configPath": str(user_config_path())})
    except OSError as exc:
        return _err(f"无法使用这个目录：{exc}")


async def handle_list_folders(request: web.Request):
    try:
        return _json(list_folders(request.rel_url.query.get("path", "")))
    except ValueError as exc:
        return _err(str(exc))
    except OSError as exc:
        return _err(f"无法读取这个文件夹：{exc}", 500)


async def handle_create_folder(request: web.Request):
    body = await _body(request)
    try:
        return _json(create_folder(str(body.get("parent") or ""), str(body.get("name") or "")), 201)
    except ValueError as exc:
        return _err(str(exc))
    except OSError as exc:
        return _err(f"新建文件夹失败：{exc}", 500)


async def handle_library(request: web.Request):
    root = request.app["config"].storage.output_root
    return _json(scan_library(root))


async def handle_library_open(request: web.Request):
    body = await _body(request)
    root = request.app["config"].storage.output_root
    try:
        open_library_item(root, str(body.get("name") or ""))
        return _json({"ok": True})
    except ValueError as exc:
        return _err(str(exc))
    except FileNotFoundError as exc:
        return _err(str(exc), 404)
    except OSError as exc:
        return _err(f"无法打开目录：{exc}", 500)


async def handle_shutdown(request: web.Request):
    """Stop the local UI service after responding; files already downloaded stay put."""
    event = request.app.get("shutdown_event")
    if event is not None:
        asyncio.get_running_loop().call_later(0.2, event.set)
    return _json({"ok": True})


async def handle_sites(request: web.Request):
    tm = request.app["task_manager"]
    return _json(tm.get_supported_sites())


async def handle_check_url(request: web.Request):
    url = request.rel_url.query.get("url", "")
    if not url:
        return _err("url parameter required")
    tm = request.app["task_manager"]
    return _json(tm.check_url(url))


async def handle_discover(request: web.Request):
    body = await _body(request)
    url = body.get("url", "")
    if not url:
        return _err("url is required")
    output_dir = body.get("outputDir") or body.get("output_dir")
    depth = int(body.get("depth", 1))
    folder_name = str(body.get("name") or "").strip()
    book_name = str(body.get("bookName") or "").strip()
    tm = request.app["task_manager"]
    try:
        manifest_dict = await tm.discover(
            url, output_dir, depth, name=folder_name, book_name=book_name)
        return _json(manifest_dict)
    except Exception as e:
        return _err(str(e), status=500)


async def handle_expand(request: web.Request):
    body = await _body(request)
    url = body.get("url", "")
    output_dir = body.get("outputDir") or body.get("output_dir", "")
    node_id = body.get("nodeId") or body.get("node_id", "")
    if not (url and output_dir and node_id):
        return _err("url, outputDir, nodeId are required")
    tm = request.app["task_manager"]
    try:
        manifest_dict = await tm.expand_node(url, output_dir, node_id)
        return _json(manifest_dict)
    except Exception as e:
        return _err(str(e), status=500)


async def handle_start_download(request: web.Request):
    body = await _body(request)
    url = body.get("url", "")
    output_dir = body.get("outputDir") or body.get("output_dir", "")
    node_ids = body.get("nodeIds") or body.get("node_ids")
    concurrency = int(body.get("concurrency", 1))
    build_pdf = bool(body.get("buildPdf"))
    outline_tsv = body.get("outlineTsv")
    book_name = str(body.get("bookName") or "").strip()
    if outline_tsv is not None and not isinstance(outline_tsv, str):
        return _err("outlineTsv must be text")
    # Honour a client-supplied id so SSE events land on the task the caller is
    # already tracking (the web UI keys everything by its discovery id).
    client_task_id = body.get("taskId") or body.get("task_id") or None
    if not url:
        return _err("url is required")
    tm = request.app["task_manager"]
    task_id = tm.start_download(
        url=url,
        output_dir=output_dir or "./downloads",
        node_ids=node_ids,
        concurrency=concurrency,
        task_id=client_task_id,
        build_pdf=build_pdf,
        outline_tsv=outline_tsv,
        book_name=book_name,
    )
    return _json({"taskId": task_id})


async def handle_cancel_download(request: web.Request):
    task_id = request.match_info["task_id"]
    tm = request.app["task_manager"]
    ok = await tm.cancel(task_id)
    if ok:
        return _json({"cancelled": True})
    return _err("task not found or already done", status=404)


async def handle_list_tasks(request: web.Request):
    tm = request.app["task_manager"]
    return _json(tm.list_tasks())


async def handle_get_task(request: web.Request):
    task_id = request.match_info["task_id"]
    tm = request.app["task_manager"]
    info = tm.get_task(task_id)
    if not info:
        return _err("task not found", status=404)
    result = {
        "task_id": info.task_id,
        "url": info.url,
        "status": info.status,
        "manifest": info.manifest.to_dict() if info.manifest else None,
        "error": info.error,
    }
    return _json(result)


async def handle_delete_nodes(request: web.Request):
    body = await _body(request)
    task_id = body.get("taskId") or body.get("task_id", "")
    node_ids = body.get("nodeIds") or body.get("node_ids", [])
    # Accept the output dir so delete also works when the task isn't in memory
    # (e.g. straight after 发现结构, or after the server restarted).
    output_dir = body.get("outputDir") or body.get("output_dir") or None
    if not (task_id and node_ids):
        return _err("taskId and nodeIds are required")
    tm = request.app["task_manager"]
    result = await tm.delete_nodes(task_id, node_ids, output_dir=output_dir)
    if result.get("deleted"):
        return _json(result)
    return _err(result.get("error", "task not found or no manifest"), status=404)


async def handle_events(request: web.Request):
    bus = request.app["event_bus"]
    return await sse_stream(request, bus)


async def handle_events_task(request: web.Request):
    task_id = request.match_info["task_id"]
    bus = request.app["event_bus"]
    return await sse_stream(request, bus, filter_task_id=task_id)
