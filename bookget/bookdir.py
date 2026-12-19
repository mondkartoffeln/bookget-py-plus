"""Per-book output folders with the same naming rules as Bookget GO+.

The GUI passes its download root to discovery. This module allocates one
stable, human-readable folder per ``site:book_id``. Names are sanitised for
both Windows and Unix; collisions get ``-02``, ``-03`` ... and existing good
folders are reused through ``folders.json`` next to the user config.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Callable

from .config import user_config_path

MAX_NAME_RUNES = 120
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_lock = threading.RLock()


def folders_path() -> Path:
    return user_config_path().with_name("folders.json")


def _is_reserved_windows_name(name: str) -> bool:
    base = name.split(".", 1)[0].rstrip(" .").upper()
    if base in {"CON", "PRN", "AUX", "NUL"}:
        return True
    return len(base) == 4 and base[:3] in {"COM", "LPT"} and base[3] in "123456789"


def safe_name(value: str, fallback: str = "", *, now_ns: Callable[[], int] = time.time_ns) -> str:
    """Return a folder component valid on both Windows and Unix."""
    def clean(raw: str) -> str:
        text = _INVALID.sub("_", raw.strip())
        return text.rstrip(" .")

    name = clean(value)
    if name in {"", ".", ".."}:
        name = clean(fallback)
    if name in {"", ".", ".."}:
        name = f"book_{now_ns()}"
    if _is_reserved_windows_name(name):
        name = "_" + name
    if len(name) > MAX_NAME_RUNES:
        name = name[:MAX_NAME_RUNES].rstrip(" .")
        if not name:
            name = f"book_{now_ns()}"
    return name


def _load(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {}
    folders = data.get("folders", {})
    return {str(k): str(v) for k, v in folders.items() if isinstance(k, str) and isinstance(v, str) and v}


def _save(path: Path, folders: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(
        json.dumps({"version": 1, "folders": folders}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(temp, path)


def _valid_stored(name: str) -> bool:
    return bool(name) and name not in {".", ".."} and Path(name).name == name and (
        name == name.strip() and not name.endswith((" ", "."))
    )


def _path_for(root: Path, name: str) -> Path:
    if not _valid_stored(name):
        raise ValueError("不安全的文件夹名")
    target = (root / name).resolve()
    root_abs = root.resolve()
    if target.parent != root_abs:
        raise ValueError("文件夹不在下载根目录内")
    return target


def allocate_folder(root: Path, key: str, requested: str = "", fallback: str = "") -> Path:
    """Return the existing mapped folder for *key*, or allocate a unique one.

    The mapping is keyed by stable site+book ID, never by the raw URL, so
    different URL spellings for the same book reuse the same directory.
    """
    root = Path(root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    key = (key or "").strip()
    if not key:
        raise ValueError("书籍映射键为空")
    path = folders_path()
    with _lock:
        folders = _load(path)
        old = folders.get(key)
        if old and _valid_stored(old):
            try:
                target = _path_for(root, old)
                target.mkdir(parents=True, exist_ok=True)
                return target
            except (OSError, ValueError):
                pass
        if old:
            folders.pop(key, None)

        wanted = requested.strip() if requested else ""
        base = safe_name(wanted, fallback)

        def claimed(name: str) -> bool:
            return any(k != key and v == name for k, v in folders.items()) or (root / name).exists()

        name = base
        for number in range(1, 1001):
            if number > 1:
                suffix = f"-{number:02d}"
                name = base[: MAX_NAME_RUNES - len(suffix)].rstrip(" .") + suffix
            if not claimed(name):
                break
        else:
            raise RuntimeError(f"无法为 {wanted or fallback!r} 找到不重名的文件夹名")

        target = _path_for(root, name)
        target.mkdir(parents=True, exist_ok=True)
        folders[key] = name
        try:
            _save(path, folders)
        except Exception:
            folders.pop(key, None)
            raise
        return target
