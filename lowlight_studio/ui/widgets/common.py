"""Small reusable building blocks shared by every page."""

from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import (QEasingCurve, QPoint, QPropertyAnimation, QSize, Qt, QTimer,
                            Signal)
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout,
                               QLabel, QPushButton, QSizePolicy, QSlider, QVBoxLayout,
                               QWidget)

from .. import icons
from ..theme import TEXT, TEXT_MUTED, Theme


# ---------------------------------------------------------------- imaging
def to_qimage(img: np.ndarray) -> QImage:
    """BGR uint8 ndarray → QImage (deep copy, safe to keep)."""
    if img.ndim == 2:
        h, w = img.shape
        return QImage(np.ascontiguousarray(img).data, w, h, w, QImage.Format_Grayscale8).copy()
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()


def to_pixmap(img: np.ndarray, max_w: int | None = None, max_h: int | None = None) -> QPixmap:
    if max_w and max_h:
        h, w = img.shape[:2]
        s = min(max_w / w, max_h / h, 1.0)
        if s < 1.0:
            img = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))),
                             interpolation=cv2.INTER_AREA)
    return QPixmap.fromImage(to_qimage(img))


# ---------------------------------------------------------------- labels
def label(text: str = "", role: str | None = None, wrap: bool = False,
          align=None) -> QLabel:
    lb = QLabel(text)
    if role:
        lb.setProperty("role", role)
    lb.setWordWrap(wrap)
    if align is not None:
        lb.setAlignment(align)
    return lb


def set_role(widget: QWidget, role: str) -> None:
    widget.setProperty("role", role)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def button(text: str = "", icon_name: str | None = None, variant: str | None = None,
           size: str | None = None, tooltip: str = "", icon_only: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    if variant:
        b.setProperty("variant", variant)
    if size:
        b.setProperty("size", size)
    if icon_only:
        b.setProperty("icononly", "true")
    if icon_name:
        color = "#FFFFFF" if variant == "primary" else TEXT
        b.setIcon(icons.icon(icon_name, color, 16))
        b.setIconSize(QSize(16, 16))
    if tooltip:
        b.setToolTip(tooltip)
    return b


class Card(QFrame):
    def __init__(self, name: str = "Card", margins=(16, 14, 16, 14), spacing: int = 8,
                 horizontal: bool = False):
        super().__init__()
        self.setObjectName(name)
        lay = QHBoxLayout(self) if horizontal else QVBoxLayout(self)
        lay.setContentsMargins(*margins)
        lay.setSpacing(spacing)
        self.lay = lay


class Divider(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("Divider")
        self.setFrameShape(QFrame.NoFrame)


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = ""):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(label(title, "pageTitle"))
        self.subtitle = label(subtitle, "pageSubtitle")
        if subtitle:
            col.addWidget(self.subtitle)
        lay.addLayout(col)
        lay.addStretch(1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        lay.addLayout(self.actions)

    def add_action(self, w: QWidget) -> QWidget:
        self.actions.addWidget(w)
        return w


class LabeledSlider(QWidget):
    """Slider mapping an int range to floats, with name + live value label."""

    valueChanged = Signal(float)

    def __init__(self, title: str, minimum: float, maximum: float, step: float,
                 value: float, decimals: int = 2, suffix: str = "", tooltip: str = ""):
        super().__init__()
        self._min, self._step, self._dec, self._suffix = minimum, step, decimals, suffix
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        row = QHBoxLayout()
        self.title = label(title)
        self.value_label = label("", "accent")
        row.addWidget(self.title)
        row.addStretch(1)
        row.addWidget(self.value_label)
        lay.addLayout(row)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, int(round((maximum - minimum) / step)))
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.setFixedHeight(20)
        lay.addWidget(self.slider)
        if tooltip:
            self.setToolTip(tooltip)
        self.slider.valueChanged.connect(self._changed)
        self.setValue(value)

    def _changed(self, _):
        self._update_label()
        self.valueChanged.emit(self.value())

    def _update_label(self):
        v = self.value()
        txt = f"{v:.{self._dec}f}" if self._dec else f"{int(round(v))}"
        self.value_label.setText(txt + self._suffix)

    def value(self) -> float:
        v = self._min + self.slider.value() * self._step
        return round(v, self._dec) if self._dec else float(int(round(v)))

    def setValue(self, v: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(int(round((v - self._min) / self._step)))
        self.slider.blockSignals(False)
        self._update_label()


class SegmentedControl(QFrame):
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], icon_names: dict | None = None):
        super().__init__()
        self.setObjectName("Segmented")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            b = QPushButton(text)
            b.setObjectName("SegButton")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            if icon_names and key in icon_names:
                b.setIcon(icons.icon(icon_names[key], TEXT_MUTED, 15, Theme.accent))
                b.setIconSize(QSize(15, 15))
            self.group.addButton(b)
            lay.addWidget(b)
            self.buttons[key] = b
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
        if options:
            self.buttons[options[0][0]].setChecked(True)

    def value(self) -> str:
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return ""

    def setValue(self, key: str) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)


class IconBadge(QLabel):
    """Rounded square with an icon — used on tiles and headers."""

    def __init__(self, icon_name: str, size: int = 40, icon_px: int = 20):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignCenter)
        self.icon_name, self.icon_px = icon_name, icon_px
        self.refresh()

    def refresh(self):
        self.setPixmap(icons.pixmap(self.icon_name, Theme.accent, self.icon_px))
        self.setStyleSheet(f"background:{Theme.accent_soft_strong()}; border-radius:10px;")


class ImageThumb(QLabel):
    """Fixed-size label that shows a numpy image letter-boxed."""

    def __init__(self, w: int, h: int, placeholder: str = "No image"):
        super().__init__(placeholder)
        self._w, self._h = w, h
        self.setFixedSize(w, h)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(f"background:#E9EDF2; border-radius:6px; color:{TEXT_MUTED};"
                           "font-size:8.5pt;")

    def set_image(self, img: np.ndarray | None) -> None:
        if img is None:
            self.clear()
            return
        self.setPixmap(to_pixmap(img, self._w, self._h))

    def set_pixmap_file(self, path: str) -> None:
        px = QPixmap(path)
        if px.isNull():
            return
        self.setPixmap(px.scaled(self._w, self._h, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class EmptyState(QWidget):
    def __init__(self, icon_name: str, title: str, text: str,
                 action: QPushButton | None = None, extra: QPushButton | None = None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(8)
        badge = IconBadge(icon_name, 56, 28)
        lay.addWidget(badge, 0, Qt.AlignHCenter)
        lay.addSpacing(4)
        lay.addWidget(label(title, "cardTitle", align=Qt.AlignCenter))
        t = label(text, "muted", wrap=True, align=Qt.AlignCenter)
        t.setMaximumWidth(380)
        lay.addWidget(t, 0, Qt.AlignHCenter)
        if action or extra:
            row = QHBoxLayout()
            row.setAlignment(Qt.AlignCenter)
            for b in (action, extra):
                if b:
                    row.addWidget(b)
            lay.addSpacing(6)
            lay.addLayout(row)


class Toast(QFrame):
    """Transient notification in the bottom-right corner of its parent."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 16, 10)
        lay.setSpacing(10)
        self.icon = QLabel()
        self.text = QLabel()
        self.text.setMaximumWidth(460)
        self.text.setWordWrap(True)
        lay.addWidget(self.icon)
        lay.addWidget(self.text)
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.anim = QPropertyAnimation(self.effect, b"opacity", self)
        self.anim.setDuration(220)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self._fade_out)
        self._hiding = False
        self.anim.finished.connect(self._anim_done)
        self.hide()

    def show_message(self, text: str, kind: str = "success", ms: int = 3200) -> None:
        name = {"success": "check", "error": "close", "info": "info"}.get(kind, "info")
        color = {"success": "#4ADE80", "error": "#FB923C", "info": "#93C5FD"}.get(kind, "#93C5FD")
        self.icon.setPixmap(icons.pixmap(name, color, 16))
        self.text.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        self.move(QPoint((p.width() - self.width()) // 2 + 106, p.height() - self.height() - 44))
        self.raise_()
        self.show()
        self.anim.stop()
        self.anim.setStartValue(self.effect.opacity() if self.isVisible() else 0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self._hiding = False
        self.anim.start()
        self.timer.start(ms)

    def _fade_out(self):
        self.anim.stop()
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self._hiding = True
        self.anim.start()

    def _anim_done(self):
        if self._hiding:
            self.hide()


def hspacer() -> QWidget:
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return w
