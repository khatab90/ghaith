"""Page 6 — Settings & About."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QSpinBox, QWidget)

import cv2
import numpy
import PySide6

from ... import APP_FULL_NAME, APP_VERSION, PROJECT_INFO
from ...services.paths import app_data_dir, resource_path
from ..theme import ACCENTS
from ..widgets.common import Card, LabeledSlider, button, label
from .base import Page


def form() -> QFormLayout:
    f = QFormLayout()
    f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    f.setFormAlignment(Qt.AlignTop)
    f.setHorizontalSpacing(16)
    f.setVerticalSpacing(9)
    f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
    return f


def card_head(card: Card, title: str, sub: str) -> None:
    card.lay.addWidget(label(title, "cardTitle"))
    card.lay.addWidget(label(sub, "faint"))
    card.lay.addSpacing(4)


class SettingsPage(Page):
    key = "settings"
    title = "Settings"
    subtitle = "Appearance, export defaults, history and application information"

    def __init__(self, ctx):
        super().__init__(ctx)
        st = ctx.settings
        grid = QGridLayout()
        grid.setSpacing(12)

        # ---------------- appearance ----------------
        ap = Card(margins=(18, 14, 18, 14))
        card_head(ap, "Appearance", "Light theme with a professional blue accent")
        f = form()
        self.accent = QComboBox()
        for name, hexv in ACCENTS.items():
            self.accent.addItem(name, name)
        self.accent.setCurrentIndex(max(0, self.accent.findData(st.get("accent"))))
        f.addRow("Accent colour", self.accent)
        self.compare = QComboBox()
        for k, v in (("slider", "Before/After slider"), ("side", "Side by side"),
                     ("original", "Original only"), ("enhanced", "Enhanced only")):
            self.compare.addItem(v, k)
        self.compare.setCurrentIndex(max(0, self.compare.findData(st.get("compare_mode"))))
        f.addRow("Default comparison", self.compare)
        self.anim = QCheckBox("Smooth page transitions")
        self.anim.setChecked(bool(st.get("animations")))
        f.addRow("", self.anim)
        self.maxim = QCheckBox("Start maximised (F11 toggles full screen)")
        self.maxim.setChecked(bool(st.get("start_maximized")))
        f.addRow("", self.maxim)
        self.live = QCheckBox("Live preview in the Studio")
        self.live.setChecked(bool(st.get("live_preview")))
        f.addRow("", self.live)
        ap.lay.addLayout(f)
        ap.lay.addStretch(1)
        grid.addWidget(ap, 0, 0)

        # ---------------- export ----------------
        ex = Card(margins=(18, 14, 18, 14))
        card_head(ex, "Image Export", "Defaults used by Export and Batch Processing")
        f = form()
        self.fmt = QComboBox()
        for name in ("PNG", "JPEG", "BMP", "TIFF"):
            self.fmt.addItem(name, name)
        self.fmt.setCurrentIndex(max(0, self.fmt.findData(st.get("export_format"))))
        f.addRow("Default format", self.fmt)
        self.jpeg = LabeledSlider("JPEG quality", 50, 100, 1, st.get("jpeg_quality"), 0)
        f.addRow(self.jpeg)
        self.png = LabeledSlider("PNG compression (0 = fastest, 9 = smallest)", 0, 9, 1,
                                 st.get("png_compression"), 0)
        f.addRow(self.png)
        self.suffix = QLineEdit(st.get("filename_suffix"))
        f.addRow("File name suffix", self.suffix)
        drow = QHBoxLayout()
        drow.setSpacing(6)
        self.dir_edit = QLineEdit(st.export_dir())
        self.dir_btn = button("", "folder", icon_only=True, tooltip="Browse")
        drow.addWidget(self.dir_edit, 1)
        drow.addWidget(self.dir_btn)
        w = QWidget()
        w.setLayout(drow)
        drow.setContentsMargins(0, 0, 0, 0)
        f.addRow("Save folder", w)
        self.remember = QCheckBox("Remember the last folder used for export")
        self.remember.setChecked(bool(st.get("remember_last_dir")))
        f.addRow("", self.remember)
        ex.lay.addLayout(f)
        ex.lay.addStretch(1)
        grid.addWidget(ex, 0, 1)

        # ---------------- history ----------------
        hi = Card(margins=(18, 14, 18, 14))
        card_head(hi, "History & Data", "Processing history is stored on this computer")
        f = form()
        self.limit = QSpinBox()
        self.limit.setRange(5, 500)
        self.limit.setValue(int(st.get("history_limit")))
        self.limit.setSuffix(" entries")
        f.addRow("Keep latest", self.limit)
        self.data_label = label(app_data_dir(), "faint", wrap=True)
        self.data_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        f.addRow("Data folder", self.data_label)
        hi.lay.addLayout(f)
        brow = QHBoxLayout()
        self.open_data = button("Open Data Folder", "open")
        self.clear_hist = button("Clear History", "trash", "danger")
        self.reset_btn = button("Restore Defaults", "reset", "ghost")
        brow.addWidget(self.open_data)
        brow.addWidget(self.clear_hist)
        brow.addStretch(1)
        brow.addWidget(self.reset_btn)
        hi.lay.addSpacing(4)
        hi.lay.addLayout(brow)
        hi.lay.addStretch(1)
        grid.addWidget(hi, 1, 0)

        # ---------------- about ----------------
        ab = Card(margins=(18, 14, 18, 14), spacing=6)
        top = QHBoxLayout()
        top.setSpacing(12)
        logo = QLabel()
        px = QPixmap(resource_path("assets", "icon.png"))
        if not px.isNull():
            logo.setPixmap(px.scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        top.addWidget(logo)
        names = QHBoxLayout()
        col = QWidget()
        cl = QFormLayout(col)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setVerticalSpacing(0)
        cl.addRow(label("About LowLight Studio", "cardTitle"))
        cl.addRow(label(f"Version {APP_VERSION}", "accent"))
        names.addWidget(col)
        top.addLayout(names, 1)
        ab.lay.addLayout(top)
        ab.lay.addWidget(label(APP_FULL_NAME, "muted", wrap=True))
        f = form()
        f.setVerticalSpacing(4)
        for k, v in PROJECT_INFO.items():
            f.addRow(label(k, "faint"), label(v, None, wrap=True))
        f.addRow(label("Libraries", "faint"),
                 label(f"PySide6 {PySide6.__version__} · OpenCV {cv2.__version__} · "
                       f"NumPy {numpy.__version__}", None, wrap=True))
        ab.lay.addLayout(f)
        ab.lay.addStretch(1)
        grid.addWidget(ab, 1, 1)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.root.addLayout(grid, 1)

        # ---------------- wiring ----------------
        self.accent.currentIndexChanged.connect(lambda: st.set("accent", self.accent.currentData()))
        self.compare.currentIndexChanged.connect(
            lambda: st.set("compare_mode", self.compare.currentData()))
        self.anim.toggled.connect(lambda v: st.set("animations", v))
        self.maxim.toggled.connect(lambda v: st.set("start_maximized", v))
        self.live.toggled.connect(lambda v: st.set("live_preview", v))
        self.fmt.currentIndexChanged.connect(lambda: st.set("export_format", self.fmt.currentData()))
        self.jpeg.valueChanged.connect(lambda v: st.set("jpeg_quality", int(v)))
        self.png.valueChanged.connect(lambda v: st.set("png_compression", int(v)))
        self.suffix.editingFinished.connect(lambda: st.set("filename_suffix", self.suffix.text()))
        self.dir_edit.editingFinished.connect(self._dir_edited)
        self.dir_btn.clicked.connect(self._browse)
        self.remember.toggled.connect(lambda v: st.set("remember_last_dir", v))
        self.limit.valueChanged.connect(self._limit_changed)
        self.open_data.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(app_data_dir())))
        self.clear_hist.clicked.connect(self._clear_history)
        self.reset_btn.clicked.connect(self._reset)
        st.changed.connect(self._sync)

    # ------------------------------------------------------------------
    def _dir_edited(self) -> None:
        d = self.dir_edit.text().strip()
        if d:
            self.ctx.settings.set("export_dir", d)

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Default save folder", self.dir_edit.text())
        if d:
            self.dir_edit.setText(d)
            self.ctx.settings.set("export_dir", d)

    def _limit_changed(self, v: int) -> None:
        self.ctx.settings.set("history_limit", int(v))
        self.ctx.history.set_limit(int(v))

    def _clear_history(self) -> None:
        if QMessageBox.question(self, "Clear history",
                                "Delete all history entries and stored images?") == QMessageBox.Yes:
            self.ctx.history.clear()
            self.ctx.toast("History cleared.", "info")

    def _reset(self) -> None:
        if QMessageBox.question(self, "Restore defaults",
                                "Restore all settings to their default values?") != QMessageBox.Yes:
            return
        self.ctx.settings.reset()
        self.ctx.toast("Settings restored to defaults.", "info")

    def _sync(self, key: str) -> None:
        st = self.ctx.settings
        widgets = {
            "accent": lambda: self.accent.setCurrentIndex(self.accent.findData(st.get("accent"))),
            "compare_mode": lambda: self.compare.setCurrentIndex(
                self.compare.findData(st.get("compare_mode"))),
            "animations": lambda: self.anim.setChecked(bool(st.get("animations"))),
            "start_maximized": lambda: self.maxim.setChecked(bool(st.get("start_maximized"))),
            "live_preview": lambda: self.live.setChecked(bool(st.get("live_preview"))),
            "export_format": lambda: self.fmt.setCurrentIndex(
                self.fmt.findData(st.get("export_format"))),
            "jpeg_quality": lambda: self.jpeg.setValue(st.get("jpeg_quality")),
            "png_compression": lambda: self.png.setValue(st.get("png_compression")),
            "filename_suffix": lambda: self.suffix.setText(st.get("filename_suffix")),
            "export_dir": lambda: self.dir_edit.setText(st.export_dir()),
            "remember_last_dir": lambda: self.remember.setChecked(bool(st.get("remember_last_dir"))),
            "history_limit": lambda: self.limit.setValue(int(st.get("history_limit"))),
        }
        fn = widgets.get(key)
        if fn:
            for w in (self.accent, self.compare, self.anim, self.maxim, self.live, self.fmt,
                      self.limit, self.remember):
                w.blockSignals(True)
            fn()
            for w in (self.accent, self.compare, self.anim, self.maxim, self.live, self.fmt,
                      self.limit, self.remember):
                w.blockSignals(False)
        if key == "history_limit":
            self.ctx.history.set_limit(int(st.get("history_limit")))
