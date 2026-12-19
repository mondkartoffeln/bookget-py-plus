"""Scan the download directory for the user's "我的书库" view."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".pdf", ".tif", ".tiff", ".webp"}


def _mod_time(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="seconds")


def scan_library(root: str | os.PathLike) -> dict:
    """Return top-level folders/files, matching the GO+ library shape."""
    started = time.monotonic()
    root_path = Path(root).expanduser()
    books: list[dict] = []
    if root_path.is_dir():
        try:
            entries = list(os.scandir(root_path))
        except OSError:
            entries = []
        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    size = 0
                    files = 0
                    latest = entry.stat().st_mtime
                    for directory, dir_names, file_names in os.walk(entry.path):
                        dir_names[:] = [name for name in dir_names if not name.startswith(".")]
                        for file_name in file_names:
                            try:
                                info = os.stat(os.path.join(directory, file_name))
                            except OSError:
                                continue
                            size += info.st_size
                            files += 1
                            latest = max(latest, info.st_mtime)
                    books.append({
                        "name": entry.name,
                        "kind": "folder",
                        "size": size,
                        "files": files,
                        "modTime": _mod_time(latest),
                    })
                elif Path(entry.name).suffix.lower() in IMAGE_EXTENSIONS:
                    info = entry.stat()
                    books.append({
                        "name": entry.name,
                        "kind": "file",
                        "size": info.st_size,
                        "files": 1,
                        "modTime": _mod_time(info.st_mtime),
                    })
            except OSError:
                continue
    books.sort(key=lambda item: item["name"].lower())
    books.sort(key=lambda item: item["modTime"], reverse=True)
    shown = books[:200]
    return {
        "root": str(root_path.resolve()) if root_path.exists() else str(root_path),
        "books": shown,
        "total": len(books),
        "shown": len(shown),
        "totalSize": sum(item["size"] for item in books),
        "scanMillis": round((time.monotonic() - started) * 1000),
    }


def open_library_item(root: str | os.PathLike, name: str = "") -> None:
    """Open the library root or one top-level item in the system file manager."""
    root_path = Path(root).expanduser()
    target = root_path
    if name:
        if name in {".", ".."} or Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError("无效的文件夹名")
        target = root_path / name
        if not target.exists():
            raise FileNotFoundError("这个文件夹不存在，可能已被移动")
    if sys.platform == "win32":
        if target.is_file():
            subprocess.Popen(["explorer.exe", f"/select,{target}"])
        else:
            os.startfile(str(target))  # type: ignore[attr-defined]
        return
    command = "open" if sys.platform == "darwin" else "xdg-open"
    folder = target.parent if target.is_file() else target
    subprocess.Popen([command, str(folder)])
