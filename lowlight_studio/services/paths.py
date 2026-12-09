"""Filesystem locations (works from source and from a PyInstaller bundle)."""

from __future__ import annotations

import os
import sys

from .. import APP_ORG


def base_dir() -> str:
    """Folder that contains ``assets/`` and ``samples/``."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def resource_path(*parts: str) -> str:
    return os.path.join(base_dir(), *parts)


def samples_dir() -> str:
    return resource_path("samples")


def app_data_dir() -> str:
    """Per-user writable folder for settings and history."""
    override = os.environ.get("LOWLIGHT_DATA_DIR")
    if override:
        path = override
    elif sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(root, APP_ORG)
    elif sys.platform == "darwin":
        path = os.path.expanduser(f"~/Library/Application Support/{APP_ORG}")
    else:
        root = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        path = os.path.join(root, APP_ORG)
    os.makedirs(path, exist_ok=True)
    return path


def default_export_dir() -> str:
    pics = os.path.join(os.path.expanduser("~"), "Pictures")
    target = os.path.join(pics if os.path.isdir(pics) else os.path.expanduser("~"),
                          "LowLight Studio")
    return target
