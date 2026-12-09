"""Zoomable before/after image viewer.

Modes
    slider    — interactive split: original on the left, enhanced on the right
    side      — original and enhanced side by side with synchronised zoom/pan
    original  — original only
    enhanced  — enhanced only

Mouse: wheel zooms around the cursor, left-drag pans, dragging the round
handle moves the split, double-click fits the image to the workspace.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..theme import CANVAS, TEXT_FAINT, Theme
from .common import to_qimage

PAD = 12
GAP = 10
HANDLE_R = 17


class CompareView(QWidget):
    zoomChanged = Signal(float)  # percent (100 = one image pixel per screen pixel)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setMinimumSize(300, 200)
        self._before: QPixmap | None = None
        self._after: QPixmap | None = None
        self._mode = "slider"
        self._scale = 1.0
        self._center = QPointF(0, 0)
        self._fit = True
        self._split = 0.5
        self._drag = None  # "split" | "pan"
        self._last = QPointF()
        self.labels = ("Original", "Enhanced")
        self.placeholder = "No image loaded"
        self.after_placeholder = "Not enhanced yet"

    # ---------------------------------------------------------------- API
    def set_images(self, before: np.ndarray | None, after: np.ndarray | None,
                   reset_view: bool = False) -> None:
        old_size = self._img_size()
        self._before = QPixmap.fromImage(to_qimage(before)) if before is not None else None
        self._after = QPixmap.fromImage(to_qimage(after)) if after is not None else None
        if reset_view or self._img_size() != old_size:
            self.fit()
        else:
            self.update()

    def set_after(self, after: np.ndarray | None) -> None:
        self._after = QPixmap.fromImage(to_qimage(after)) if after is not None else None
        self.update()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        if self._fit:
            self._apply_fit()
        self.update()

    def mode(self) -> str:
        return self._mode

    def fit(self) -> None:
        self._fit = True
        self._apply_fit()
        self.update()

    def actual_size(self) -> None:
        self._set_scale(1.0 / self.devicePixelRatioF(), None)

    def zoom_in(self) -> None:
        self._zoom_by(1.25, None)

    def zoom_out(self) -> None:
        self._zoom_by(1 / 1.25, None)

    def zoom_percent(self) -> float:
        return self._scale * self.devicePixelRatioF() * 100.0

    # ----------------------------------------------------------- geometry
    def _img_size(self):
        px = self._before or self._after
        if px is None:
            return None
        return px.width(), px.height()

    def _panes(self) -> list[QRectF]:
        r = QRectF(self.rect()).adjusted(PAD, PAD, -PAD, -PAD)
        if self._mode == "side":
            w = (r.width() - GAP) / 2
            return [QRectF(r.left(), r.top(), w, r.height()),
                    QRectF(r.left() + w + GAP, r.top(), w, r.height())]
        return [r]

    def _fit_scale(self) -> float:
        size = self._img_size()
        if not size:
            return 1.0
        pane = self._panes()[0]
        return max(1e-3, min(pane.width() / size[0], pane.height() / size[1]))

    def _apply_fit(self) -> None:
        size = self._img_size()
        if not size:
            return
        self._scale = self._fit_scale()
        self._center = QPointF(size[0] / 2, size[1] / 2)
        self.zoomChanged.emit(self.zoom_percent())

    def _set_scale(self, scale: float, anchor: QPointF | None) -> None:
        size = self._img_size()
        if not size:
            return
        fit = self._fit_scale()
        scale = max(min(fit, 1.0) * 0.5, min(scale, 32.0))
        pane = self._pane_at(anchor) if anchor is not None else self._panes()[0]
        if anchor is None:
            anchor = pane.center()
        # keep the image point under the anchor fixed
        img_pt = self._center + (anchor - pane.center()) / self._scale
        self._scale = scale
        self._center = img_pt - (anchor - pane.center()) / self._scale
        self._fit = abs(scale - fit) < 1e-6
        self._clamp_center()
        self.zoomChanged.emit(self.zoom_percent())
        self.update()

    def _zoom_by(self, factor: float, anchor: QPointF | None) -> None:
        self._set_scale(self._scale * factor, anchor)

    def _pane_at(self, pos: QPointF) -> QRectF:
        for p in self._panes():
            if p.contains(pos):
                return p
        return self._panes()[0]

    def _clamp_center(self) -> None:
        size = self._img_size()
        if not size:
            return
        self._center.setX(min(max(self._center.x(), 0), size[0]))
        self._center.setY(min(max(self._center.y(), 0), size[1]))

    def _image_rect(self, pane: QRectF) -> QRectF:
        w, h = self._img_size()
        tl = pane.center() - self._center * self._scale
        return QRectF(tl.x(), tl.y(), w * self._scale, h * self._scale)

    def _split_x(self) -> float:
        pane = self._panes()[0]
        img = self._image_rect(pane).intersected(pane)
        if img.isEmpty():
            img = pane
        return img.left() + self._split * img.width()

    # ------------------------------------------------------------ drawing
    def _draw_pixmap(self, p: QPainter, px: QPixmap, pane: QRectF, clip: QRectF) -> None:
        target = self._image_rect(pane)
        visible = target.intersected(clip)
        if visible.isEmpty():
            return
        sx = px.width() / target.width()
        sy = px.height() / target.height()
        source = QRectF((visible.left() - target.left()) * sx, (visible.top() - target.top()) * sy,
                        visible.width() * sx, visible.height() * sy)
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.zoom_percent() < 200)
        p.drawPixmap(visible, px, source)

    def _chip(self, p: QPainter, text: str, anchor: QPointF, right: bool = False,
              accent: bool = False) -> None:
        f = QFont(self.font())
        f.setPointSizeF(8.0)
        f.setBold(True)
        p.setFont(f)
        fm = p.fontMetrics()
        w = fm.horizontalAdvance(text) + 18
        h = fm.height() + 8
        x = anchor.x() - w if right else anchor.x()
        r = QRectF(x, anchor.y(), w, h)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(Theme.accent) if accent else QColor(31, 41, 51, 190))
        p.drawRoundedRect(r, h / 2, h / 2)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignCenter, text)

    def _placeholder_text(self, p: QPainter, pane: QRectF, text: str) -> None:
        p.setPen(QColor(TEXT_FAINT))
        f = QFont(self.font())
        f.setPointSizeF(10)
        p.setFont(f)
        p.drawText(pane, Qt.AlignCenter, text)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(CANVAS))
        panes = self._panes()
        if self._img_size() is None:
            self._placeholder_text(p, panes[0], self.placeholder)
            return

        before, after = self._before, self._after
        if self._mode == "side":
            for i, (pane, px) in enumerate(zip(panes, (before, after))):
                p.save()
                p.setClipRect(pane)
                p.fillRect(pane, QColor("#DDE3EA"))
                if px is not None:
                    self._draw_pixmap(p, px, pane, pane)
                else:
                    self._placeholder_text(p, pane, self.after_placeholder)
                p.restore()
                self._chip(p, self.labels[i], pane.topLeft() + QPointF(10, 10), accent=(i == 1))
        elif self._mode in ("original", "enhanced") or after is None or before is None:
            pane = panes[0]
            show_after = self._mode == "enhanced" and after is not None
            px = after if show_after else (before or after)
            p.save()
            p.setClipRect(pane)
            self._draw_pixmap(p, px, pane, pane)
            p.restore()
            if self._mode == "enhanced" and after is None:
                self._chip(p, f"{self.labels[0]} · {self.after_placeholder}",
                           pane.topLeft() + QPointF(10, 10))
            else:
                self._chip(p, self.labels[1] if show_after else self.labels[0],
                           pane.topLeft() + QPointF(10, 10), accent=show_after)
        else:  # slider
            pane = panes[0]
            sx = self._split_x()
            left = QRectF(pane.left(), pane.top(), sx - pane.left(), pane.height())
            right = QRectF(sx, pane.top(), pane.right() - sx, pane.height())
            p.save()
            p.setClipRect(pane)
            self._draw_pixmap(p, before, pane, left)
            self._draw_pixmap(p, after, pane, right)
            p.restore()
            img = self._image_rect(pane).intersected(pane)
            # divider line
            p.setPen(QPen(QColor(0, 0, 0, 60), 4))
            p.drawLine(QPointF(sx, img.top()), QPointF(sx, img.bottom()))
            p.setPen(QPen(QColor("white"), 2))
            p.drawLine(QPointF(sx, img.top()), QPointF(sx, img.bottom()))
            # handle
            c = QPointF(sx, img.center().y())
            p.setPen(QPen(QColor(0, 0, 0, 40), 4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, HANDLE_R + 1, HANDLE_R + 1)
            p.setPen(QPen(QColor(Theme.accent), 2))
            p.setBrush(QColor("white"))
            p.drawEllipse(c, HANDLE_R, HANDLE_R)
            path = QPainterPath()
            for d in (-1, 1):
                path.moveTo(c + QPointF(d * 4, -5))
                path.lineTo(c + QPointF(d * 9, 0))
                path.lineTo(c + QPointF(d * 4, 5))
            p.setPen(QPen(QColor(Theme.accent), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            self._chip(p, self.labels[0], pane.topLeft() + QPointF(10, 10))
            self._chip(p, self.labels[1], pane.topRight() + QPointF(-10, 10), right=True,
                       accent=True)

    # ------------------------------------------------------------- events
    def _near_handle(self, pos: QPointF) -> bool:
        if self._mode != "slider" or self._after is None or self._before is None:
            return False
        return abs(pos.x() - self._split_x()) <= HANDLE_R + 4

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.LeftButton or self._img_size() is None:
            return
        pos = e.position()
        self._drag = "split" if self._near_handle(pos) else "pan"
        self._last = pos
        self.setCursor(Qt.SplitHCursor if self._drag == "split" else Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e) -> None:
        pos = e.position()
        if self._drag == "split":
            pane = self._panes()[0]
            img = self._image_rect(pane).intersected(pane)
            if img.width() > 0:
                self._split = min(max((pos.x() - img.left()) / img.width(), 0.0), 1.0)
            self.update()
        elif self._drag == "pan":
            delta = pos - self._last
            self._last = pos
            self._center -= delta / self._scale
            self._fit = False
            self._clamp_center()
            self.update()
        else:
            if self._img_size() is None:
                self.unsetCursor()
            elif self._near_handle(pos):
                self.setCursor(Qt.SplitHCursor)
            else:
                self.setCursor(Qt.OpenHandCursor)

    def mouseReleaseEvent(self, e) -> None:
        self._drag = None
        self.mouseMoveEvent(e)

    def mouseDoubleClickEvent(self, e) -> None:
        if not self._near_handle(e.position()):
            self.fit()

    def wheelEvent(self, e) -> None:
        if self._img_size() is None:
            return
        steps = e.angleDelta().y() / 120.0
        if steps:
            self._zoom_by(1.18 ** steps, e.position())

    def resizeEvent(self, e) -> None:
        if self._fit:
            self._apply_fit()
        super().resizeEvent(e)
