# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller wrapper for the one-click Bookget PY+ Windows installer."""
from pathlib import Path

ROOT = Path(SPECPATH).parent
DIST = ROOT / 'dist'

a = Analysis(
    [str(ROOT / 'packaging' / 'windows_setup.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(DIST / 'bookget-ui.exe'), 'payload'),
        (str(DIST / 'bookget-cli.exe'), 'payload'),
        (str(ROOT / 'assets' / 'bookget-pyplus.ico'), 'payload'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'PyQt5', 'wx'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='BookgetPYPlus-Setup',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / 'assets' / 'bookget-pyplus.ico'),
)
