"""One-click installer for the windowed Bookget PY+ app (Windows).

The PyInstaller wrapper embeds the built bookget-ui.exe, the CLI and the icon
under ``payload/``. This script copies them to the current user's Programs
directory, creates desktop/Start Menu shortcuts, and opens the UI.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP_NAME = "Bookget PY+"
SILENT = "--silent" in sys.argv
INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / "BookgetPYPlus"
PAYLOAD_FILES = {
    "bookget-ui.exe": "bookget-ui.exe",
    "bookget-cli.exe": "bookget.exe",
    "bookget-pyplus.ico": "bookget-pyplus.ico",
}


def message(text: str, error: bool = False) -> None:
    if SILENT:
        return
    try:
        ctypes.windll.user32.MessageBoxW(0, text, APP_NAME, 0x10 if error else 0x40)
    except Exception:
        pass


def known_folder(csidl: int) -> Path:
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
    return Path(buf.value)


def port_open(port: int = 8765) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def stop_running_ui() -> bool:
    """Give a previously installed UI a chance to stop before replacing files."""
    if not port_open():
        return True
    try:
        request = urllib.request.Request(
            "http://127.0.0.1:8765/api/shutdown",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=1.5):
            pass
    except Exception:
        pass
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if not port_open():
            # The port closes just before the windowed Python process finishes
            # unwinding; wait until its exe is no longer locked for replacement.
            try:
                existing = INSTALL_DIR / "bookget-ui.exe"
                if existing.exists():
                    with open(existing, "ab"):
                        pass
                return True
            except PermissionError:
                pass
        time.sleep(0.25)
    return False


def payload_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "payload"
    return Path(__file__).resolve().parent.parent / "dist"


def create_shortcut(link: Path, target: Path, workdir: Path, icon: Path) -> None:
    """Create a .lnk using Windows Script Host (no extra Python package)."""
    link.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "BGPY_LINK": str(link),
        "BGPY_TARGET": str(target),
        "BGPY_WORKDIR": str(workdir),
        "BGPY_ICON": str(icon) + ",0",
        "BGPY_DESC": "Bookget PY+ 古籍数字资源下载图形界面",
    })
    script = (
        "$w = New-Object -ComObject WScript.Shell; "
        "$s = $w.CreateShortcut($env:BGPY_LINK); "
        "$s.TargetPath = $env:BGPY_TARGET; "
        "$s.WorkingDirectory = $env:BGPY_WORKDIR; "
        "$s.IconLocation = $env:BGPY_ICON; "
        "$s.Description = $env:BGPY_DESC; "
        "$s.WindowStyle = 1; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-Command", script],
        env=env,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main() -> int:
    if sys.platform != "win32":
        return 1
    source = payload_dir()
    missing = [name for name in PAYLOAD_FILES if not (source / name).is_file()]
    if missing:
        message("安装包缺少文件：" + "、".join(missing), error=True)
        return 1

    if not stop_running_ui():
        message(
            "Bookget PY+ 界面仍在运行。\n"
            "请先在界面左下角点“退出界面服务”，再重新运行安装器。",
            error=True,
        )
        return 1

    try:
        INSTALL_DIR.mkdir(parents=True, exist_ok=True)
        for source_name, installed_name in PAYLOAD_FILES.items():
            shutil.copy2(source / source_name, INSTALL_DIR / installed_name)
        ui = INSTALL_DIR / "bookget-ui.exe"
        icon = INSTALL_DIR / "bookget-pyplus.ico"
        desktop = known_folder(0x10)  # CSIDL_DESKTOPDIRECTORY
        programs = known_folder(0x02)  # CSIDL_PROGRAMS
        links = [desktop / f"{APP_NAME}.lnk", programs / f"{APP_NAME}.lnk"]
        for link in links:
            create_shortcut(link, ui, INSTALL_DIR, icon)
        # The icon file keeps the same path across upgrades; make Explorer
        # refresh its cached desktop/Start Menu icon immediately.
        try:
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
        except Exception:
            pass
        # Start the freshly installed UI. It runs the local server and opens
        # the default browser; the shortcut therefore needs no console window.
        if "--no-launch" not in sys.argv:
            subprocess.Popen([str(ui)], cwd=str(INSTALL_DIR), close_fds=True)
    except PermissionError:
        message(
            "无法替换正在使用的程序文件。\n"
            "请先后退旧的 Bookget PY+ 界面服务（界面左下角“退出界面服务”），再重试。",
            error=True,
        )
        return 1
    except Exception as exc:
        message(f"安装没有完成：{exc}", error=True)
        return 1

    message(
        "Bookget PY+ 已安装。\n\n"
        "桌面和开始菜单已有「Bookget PY+」快捷方式，双击会在默认浏览器打开。\n"
        "右键快捷方式 →“固定到任务栏”，即可从任务栏启动。\n\n"
        f"程序位置：{INSTALL_DIR}\n"
        "默认下载到：Downloads\\bookget"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
