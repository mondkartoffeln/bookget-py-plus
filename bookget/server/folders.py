"""In-page directory chooser backend, matching the Bookget GO+ rules."""

from __future__ import annotations

import os
from pathlib import Path

_BAD_NAME_CHARS = set('<>:"/\\|?*')


def _display_name(path: Path) -> str:
    if path.parent == path:
        if os.name == "nt" and len(path.drive) == 2:
            return path.drive[0].upper() + " 盘"
        return "根目录"
    return path.name


def _abs(path: str) -> Path:
    return Path(os.path.abspath(os.path.expanduser(path)))


def _parent(path: Path) -> str:
    parent = path.parent
    return "" if parent == path else str(parent)


def _places() -> list[dict]:
    places = [{"name": "此电脑", "path": ""}]
    home = Path.home()
    for name, child in (
        ("个人目录", home),
        ("下载", home / "Downloads"),
        ("桌面", home / "Desktop"),
        ("文档", home / "Documents"),
    ):
        if child.is_dir():
            places.append({"name": name, "path": str(child)})
    return places


def _roots() -> list[dict]:
    if os.name != "nt":
        return [{"name": "根目录", "path": "/"}]
    roots = []
    for code in range(ord("A"), ord("Z") + 1):
        root = Path(f"{chr(code)}:\\")
        try:
            if root.is_dir():
                roots.append({"name": f"{chr(code)} 盘", "path": str(root)})
        except OSError:
            pass
    return roots


def _hidden(name: str, entry: os.DirEntry) -> bool:
    if name.startswith("."):
        return True
    if os.name == "nt":
        try:
            attrs = int(entry.stat(follow_symlinks=False).st_file_attributes)
            return bool(attrs & (0x2 | 0x4))
        except (OSError, AttributeError):
            return False
    return False


def list_folders(raw_path: str) -> dict:
    raw_path = (raw_path or "").strip()
    listing = {"path": "", "parent": "", "entries": [], "crumbs": [], "places": _places()}
    if not raw_path:
        listing["crumbs"] = [{"name": "此电脑", "path": ""}]
        roots = _roots()
        if not roots:
            raise ValueError("找不到可访问的磁盘")
        listing["entries"] = roots
        return listing

    path = _abs(raw_path)
    try:
        if not path.exists():
            raise ValueError("找不到这个文件夹，请换一个位置")
        if not path.is_dir():
            raise ValueError("这个位置不是文件夹")
    except PermissionError as exc:
        raise ValueError("没有权限查看这个文件夹") from exc
    entries = []
    try:
        with os.scandir(path) as items:
            for entry in items:
                try:
                    if entry.is_dir() and not _hidden(entry.name, entry):
                        entries.append({"name": entry.name, "path": str(path / entry.name)})
                except OSError:
                    continue
    except PermissionError as exc:
        raise ValueError("没有权限读取这个文件夹") from exc
    except OSError as exc:
        raise ValueError(f"无法读取这个文件夹：{exc}") from exc
    entries.sort(key=lambda item: item["name"].lower())
    crumbs = []
    current = path
    while True:
        crumbs.append({"name": _display_name(current), "path": str(current)})
        parent = current.parent
        if parent == current:
            break
        current = parent
    crumbs.reverse()
    listing.update(path=str(path), parent=_parent(path), entries=entries, crumbs=crumbs)
    return listing


def create_folder(parent: str, name: str) -> dict:
    parent = (parent or "").strip()
    if not parent:
        raise ValueError("请先进入一个磁盘或文件夹")
    name = (name or "").strip()
    if not name:
        raise ValueError("请输入新文件夹名称")
    if name in (".", "..") or any(ch in _BAD_NAME_CHARS for ch in name) or name.endswith("."):
        raise ValueError("文件夹名称包含不能使用的字符")
    directory = _abs(parent)
    if not directory.is_dir():
        raise ValueError("当前文件夹不存在，请重新选择")
    target = directory / name
    if target.exists():
        raise ValueError("这里已经有同名文件夹")
    try:
        target.mkdir()
    except OSError as exc:
        raise ValueError(f"新建文件夹失败：{exc}") from exc
    return {"path": str(target)}
