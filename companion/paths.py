"""Portable path helpers supporting both source checkouts and PyInstaller bundles."""
import os
from pathlib import Path
import sys

APP_VERSION = '1.1.2'
GITHUB_REPO = 'sufi0900/deskbridge'


def is_frozen() -> bool:
    return bool(getattr(sys, 'frozen', False))


def default_data_dir() -> Path:
    configured = os.getenv('PC_ASSISTANT_DATA')
    if configured:
        return Path(configured)
    local_app_data = os.getenv('LOCALAPPDATA')
    if local_app_data:
        return Path(local_app_data) / 'PC-Assistant-Data'
    return Path.home() / 'PC-Assistant-Data'


def install_root() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_root() -> Path:
    if is_frozen():
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            candidate = Path(meipass)
            if (candidate / 'apps' / 'web' / 'out').exists():
                return candidate
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def ensure_data_dir(data_dir=None) -> Path:
    root = Path(data_dir) if data_dir else default_data_dir()
    root.mkdir(parents=True, exist_ok=True)
    return root
