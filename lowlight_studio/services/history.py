"""Processing history persisted between sessions.

Layout inside the user data folder::

    history/
        history.json           list of entries (newest first)
        <id>/original.<ext>    byte-exact copy of the imported file
        <id>/enhanced.png      lossless enhanced result
        <id>/thumb_orig.jpg    small previews for the UI
        <id>/thumb_enh.jpg
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime

import numpy as np
from PySide6.QtCore import QObject, Signal

from ..core.image_io import load_image, make_thumbnail, save_image
from .paths import app_data_dir


@dataclass
class HistoryEntry:
    id: str
    filename: str
    source_path: str
    created: str  # ISO timestamp
    params: dict
    description: str
    algorithm_name: str
    width: int
    height: int
    original_file: str
    enhanced_file: str
    thumb_original: str
    thumb_enhanced: str
    extra: dict = field(default_factory=dict)

    @property
    def created_display(self) -> str:
        try:
            return datetime.fromisoformat(self.created).strftime("%d %b %Y, %H:%M")
        except ValueError:
            return self.created


class HistoryManager(QObject):
    changed = Signal()

    def __init__(self, root: str | None = None, limit: int = 40):
        super().__init__()
        self.root = root or os.path.join(app_data_dir(), "history")
        os.makedirs(self.root, exist_ok=True)
        self.index_path = os.path.join(self.root, "history.json")
        self.limit = limit
        self._entries: list[HistoryEntry] = []
        self._load()

    # ------------------------------------------------------------------ io
    def _load(self) -> None:
        self._entries = []
        try:
            with open(self.index_path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            return
        names = set(HistoryEntry.__dataclass_fields__)
        for item in raw if isinstance(raw, list) else []:
            try:
                e = HistoryEntry(**{k: v for k, v in item.items() if k in names})
            except TypeError:
                continue
            if os.path.isfile(self._abs(e.enhanced_file)):
                self._entries.append(e)

    def _save(self) -> None:
        tmp = self.index_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump([asdict(e) for e in self._entries], fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self.index_path)

    def _abs(self, rel: str) -> str:
        return os.path.join(self.root, rel)

    # ------------------------------------------------------------- queries
    def entries(self) -> list[HistoryEntry]:
        return list(self._entries)

    def get(self, entry_id: str) -> HistoryEntry | None:
        return next((e for e in self._entries if e.id == entry_id), None)

    def path_of(self, entry: HistoryEntry, which: str) -> str:
        return self._abs(getattr(entry, which))

    def load_images(self, entry: HistoryEntry) -> tuple[np.ndarray, np.ndarray]:
        original, _ = load_image(self._abs(entry.original_file))
        enhanced, _ = load_image(self._abs(entry.enhanced_file))
        return original, enhanced

    # ------------------------------------------------------------- updates
    def add(self, original: np.ndarray, enhanced: np.ndarray, filename: str,
            source_path: str, params: dict, description: str,
            algorithm_name: str) -> HistoryEntry:
        entry_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        folder = self._abs(entry_id)
        os.makedirs(folder, exist_ok=True)

        ext = os.path.splitext(source_path)[1].lower() if source_path else ""
        orig_rel = os.path.join(entry_id, "original" + (ext or ".png"))
        if source_path and os.path.isfile(source_path) and ext:
            shutil.copyfile(source_path, self._abs(orig_rel))
        else:
            orig_rel = os.path.join(entry_id, "original.png")
            save_image(original, self._abs(orig_rel))

        enh_rel = os.path.join(entry_id, "enhanced.png")
        save_image(enhanced, self._abs(enh_rel), png_compression=4)
        t_o = os.path.join(entry_id, "thumb_orig.jpg")
        t_e = os.path.join(entry_id, "thumb_enh.jpg")
        save_image(make_thumbnail(original, 320), self._abs(t_o), jpeg_quality=88)
        save_image(make_thumbnail(enhanced, 320), self._abs(t_e), jpeg_quality=88)

        entry = HistoryEntry(
            id=entry_id, filename=filename, source_path=source_path or "",
            created=datetime.now().isoformat(timespec="seconds"), params=params,
            description=description, algorithm_name=algorithm_name,
            width=int(original.shape[1]), height=int(original.shape[0]),
            original_file=orig_rel, enhanced_file=enh_rel,
            thumb_original=t_o, thumb_enhanced=t_e,
        )
        self._entries.insert(0, entry)
        self._trim()
        self._save()
        self.changed.emit()
        return entry

    def set_limit(self, limit: int) -> None:
        self.limit = max(1, int(limit))
        if self._trim():
            self._save()
            self.changed.emit()

    def _trim(self) -> bool:
        removed = False
        while len(self._entries) > self.limit:
            e = self._entries.pop()
            shutil.rmtree(self._abs(e.id), ignore_errors=True)
            removed = True
        return removed

    def remove(self, entry_id: str) -> None:
        e = self.get(entry_id)
        if not e:
            return
        self._entries.remove(e)
        shutil.rmtree(self._abs(e.id), ignore_errors=True)
        self._save()
        self.changed.emit()

    def clear(self) -> None:
        for e in self._entries:
            shutil.rmtree(self._abs(e.id), ignore_errors=True)
        self._entries = []
        self._save()
        self.changed.emit()
