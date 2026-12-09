"""Persistent application settings stored as JSON in the user data folder."""

from __future__ import annotations

import json
import os

from PySide6.QtCore import QObject, Signal

from .paths import app_data_dir, default_export_dir

DEFAULTS = {
    # Appearance
    "accent": "Ocean Blue",
    "animations": True,
    "compare_mode": "slider",  # slider | side | original | enhanced
    "start_maximized": True,
    # Export
    "export_format": "PNG",
    "jpeg_quality": 95,
    "png_compression": 3,
    "filename_suffix": "_enhanced",
    "export_dir": "",
    "remember_last_dir": True,
    # Processing
    "live_preview": True,
    "default_params": None,
    # History
    "history_limit": 40,
}


class SettingsManager(QObject):
    changed = Signal(str)  # key

    def __init__(self, path: str | None = None):
        super().__init__()
        self.path = path or os.path.join(app_data_dir(), "settings.json")
        self._data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                stored = json.load(fh)
            if isinstance(stored, dict):
                for k, v in stored.items():
                    if k in DEFAULTS:
                        self._data[k] = v
        except (OSError, ValueError):
            pass

    def save(self) -> None:
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def get(self, key: str):
        return self._data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        if self._data.get(key) == value:
            return
        self._data[key] = value
        self.save()
        self.changed.emit(key)

    def export_dir(self) -> str:
        d = self.get("export_dir")
        return d if d and os.path.isdir(d) else default_export_dir()

    def reset(self) -> None:
        self._data = dict(DEFAULTS)
        self.save()
        for k in DEFAULTS:
            self.changed.emit(k)
