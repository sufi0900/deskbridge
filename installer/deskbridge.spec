# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec building DeskBridge.exe (tray GUI) + DeskBridgeNativeHost.exe (stdio)."""
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ICON = ROOT / 'assets' / 'deskbridge.ico'
VERSION_FILE = ROOT / 'installer' / 'version_info.txt'

hiddenimports = [
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.loops.asyncio',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.http.h11_impl',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.protocols.websockets.websockets_impl',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    'websockets',
    'pystray._win32',
    'PIL._tkinter_finder',
    'pycaw',
    'comtypes',
    'comtypes.stream',
    'companion.app',
    'companion.audio_control',
    'companion.browser_voice',
    'companion.context_bridge',
    'companion.extension_bridge',
    'companion.input_control',
    'companion.install_extension',
    'companion.native_host',
    'companion.paths',
    'companion.pc_tools',
    'companion.preflight',
    'companion.tray',
]

datas = [
    (str(ROOT / 'apps' / 'web' / 'out'), 'apps/web/out'),
    (str(ROOT / 'apps' / 'web' / 'public' / 'icon-192.png'), 'apps/web/public'),
    (str(ROOT / 'assets' / 'deskbridge.ico'), 'assets'),
]

tray_a = Analysis(
    [str(ROOT / 'companion' / 'tray.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'tkinter.test'],
    noarchive=False,
)

native_a = Analysis(
    [str(ROOT / 'companion' / 'native_host_main.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[],
    hiddenimports=['companion.native_host', 'companion.install_extension', 'companion.paths'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'tkinter', 'playwright', 'fastapi', 'uvicorn', 'PIL', 'pystray'],
    noarchive=False,
)

MERGE(
    (tray_a, 'DeskBridge', 'DeskBridge'),
    (native_a, 'DeskBridgeNativeHost', 'DeskBridgeNativeHost'),
)

tray_pyz = PYZ(tray_a.pure)
tray_exe = EXE(
    tray_pyz,
    tray_a.scripts,
    [],
    exclude_binaries=True,
    name='DeskBridge',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ICON) if ICON.is_file() else None,
    version=str(VERSION_FILE) if VERSION_FILE.is_file() else None,
)

native_pyz = PYZ(native_a.pure)
native_exe = EXE(
    native_pyz,
    native_a.scripts,
    [],
    exclude_binaries=True,
    name='DeskBridgeNativeHost',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=str(ICON) if ICON.is_file() else None,
    version=str(VERSION_FILE) if VERSION_FILE.is_file() else None,
)

coll = COLLECT(
    tray_exe,
    tray_a.binaries,
    tray_a.datas,
    native_exe,
    native_a.binaries,
    native_a.datas,
    strip=False,
    upx=False,
    name='DeskBridge',
)
