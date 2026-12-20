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


def _explorer_title_matches(title: str, folder: str) -> bool:
    title = (title or "").strip().casefold()
    folder = (folder or "").strip().casefold()
    if not title or not folder:
        return False
    return title == folder or title.startswith(folder + " - ")


def _show_explorer_window(folder: str) -> None:
    """Port of GO+'s showExplorerWindow: bring the matching Explorer to front.

    ``os.startfile(folder)`` may only flash a taskbar button when the browser
    is in the foreground.  Poll briefly for the new CabinetWClass window and
    re-activate it with the same AttachThreadInput + SetForegroundWindow
    sequence used by GO+.
    """
    if sys.platform != "win32" or not (folder or "").strip():
        return
    import ctypes
    from ctypes import wintypes

    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows.argtypes = [enum_proc_type, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.IsWindowVisible.restype = wintypes.BOOL
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowTextW.restype = ctypes.c_int
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.ShowWindow.restype = wintypes.BOOL
        user32.BringWindowToTop.argtypes = [wintypes.HWND]
        user32.BringWindowToTop.restype = wintypes.BOOL
        user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        user32.SetForegroundWindow.restype = wintypes.BOOL
        user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
        user32.AttachThreadInput.restype = wintypes.BOOL
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        def find_explorer() -> int:
            found: list[int] = []

            def visit(hwnd, _lparam):
                if not user32.IsWindowVisible(hwnd):
                    return True
                class_name = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, class_name, len(class_name))
                if class_name.value not in ("CabinetWClass", "ExploreWClass"):
                    return True
                title = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(hwnd, title, len(title))
                if _explorer_title_matches(title.value, folder):
                    found.append(hwnd)
                    return False
                return True

            callback = enum_proc_type(visit)
            user32.EnumWindows(callback, 0)
            return found[0] if found else 0

        def bring_to_front(hwnd: int) -> None:
            foreground = user32.GetForegroundWindow()
            if foreground == hwnd:
                return
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            else:
                user32.ShowWindow(hwnd, 5)  # SW_SHOW
            current_thread = kernel32.GetCurrentThreadId()
            foreground_thread = user32.GetWindowThreadProcessId(foreground, None)
            attached = False
            if foreground_thread and foreground_thread != current_thread:
                attached = bool(user32.AttachThreadInput(foreground_thread, current_thread, True))
            try:
                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)
            finally:
                if attached:
                    user32.AttachThreadInput(foreground_thread, current_thread, False)

        deadline = time.monotonic() + 1.5
        while True:
            hwnd = find_explorer()
            if hwnd:
                bring_to_front(hwnd)
                return
            if time.monotonic() >= deadline:
                return
            time.sleep(0.05)
    except Exception:
        # Opening the folder already succeeded; foreground activation is a
        # best-effort UX enhancement and must never turn it into an error.
        return


def open_library_item(root: str | os.PathLike, name: str = "") -> None:
    """Open the library root or one top-level item in the system file manager."""
    root_path = Path(root).expanduser()
    target = root_path
    if name:
        if name in {".", ".."} or Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError("无效的文件或文件夹名")
        target = root_path / name
        if not target.exists():
            raise FileNotFoundError("这个文件或文件夹不存在，可能已被移动")
    if sys.platform == "win32":
        # Files open in their default application (PDFs in the PDF reader);
        # folders open in Explorer and are then brought to the foreground.
        os.startfile(str(target))  # type: ignore[attr-defined]
        if not target.is_file():
            _show_explorer_window(target.name)
        return
    command = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([command, str(target)])
