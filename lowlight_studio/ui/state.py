"""Shared application state observed by all pages."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QObject, Signal

from ..core.engine import EnhancementParams
from ..core.image_io import ImageInfo


class AppState(QObject):
    imageChanged = Signal()          # a new original image was loaded
    enhancedChanged = Signal()       # enhanced result updated or cleared
    paramsChanged = Signal()         # current recipe changed
    referenceChanged = Signal()      # reference (ground-truth) image set/cleared
    busyChanged = Signal(bool)

    def __init__(self):
        super().__init__()
        self.original: np.ndarray | None = None
        self.info: ImageInfo | None = None
        self.enhanced: np.ndarray | None = None
        self.enhanced_params: EnhancementParams | None = None
        self.elapsed_ms: float = 0.0
        self.committed = False  # enhanced result stored in history
        self.params = EnhancementParams()
        self.reference: np.ndarray | None = None
        self.reference_path: str = ""
        self.reference_auto = False
        self._busy = False

    # -------------------------------------------------------------- image
    @property
    def has_image(self) -> bool:
        return self.original is not None

    @property
    def has_result(self) -> bool:
        return self.enhanced is not None

    @property
    def filename(self) -> str:
        return self.info.filename if self.info else ""

    def set_image(self, img: np.ndarray, info: ImageInfo) -> None:
        img.setflags(write=False)  # guarantee the original is never modified
        self.original = img
        self.info = info
        self.enhanced = None
        self.enhanced_params = None
        self.committed = False
        self.clear_reference(emit=False)
        self.imageChanged.emit()
        self.enhancedChanged.emit()
        self.referenceChanged.emit()

    def set_enhanced(self, img: np.ndarray | None, params: EnhancementParams | None,
                     elapsed_ms: float = 0.0, committed: bool = False) -> None:
        self.enhanced = img
        self.enhanced_params = params.copy() if params else None
        self.elapsed_ms = elapsed_ms
        self.committed = committed
        self.enhancedChanged.emit()

    def clear_enhanced(self) -> None:
        self.set_enhanced(None, None)

    def set_params(self, params: EnhancementParams) -> None:
        self.params = params.copy()
        self.paramsChanged.emit()

    # ---------------------------------------------------------- reference
    def set_reference(self, img: np.ndarray, path: str, auto: bool = False) -> None:
        self.reference = img
        self.reference_path = path
        self.reference_auto = auto
        self.referenceChanged.emit()

    def clear_reference(self, emit: bool = True) -> None:
        self.reference = None
        self.reference_path = ""
        self.reference_auto = False
        if emit:
            self.referenceChanged.emit()

    # --------------------------------------------------------------- busy
    @property
    def busy(self) -> bool:
        return self._busy

    def set_busy(self, value: bool) -> None:
        if value != self._busy:
            self._busy = value
            self.busyChanged.emit(value)
