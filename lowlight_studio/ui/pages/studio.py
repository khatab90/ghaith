"""Page 2 — Image Enhancement Studio (main workspace)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)

from ...core.engine import EnhancementParams
from ..widgets.common import Card, Divider, EmptyState, SegmentedControl, button, label, set_role
from ..widgets.compare_view import CompareView
from ..widgets.param_panel import ParameterPanel
from ..workers import EnhanceController
from .base import Page

VIEW_MODES = [("slider", "Slider"), ("side", "Side by side"), ("original", "Original"),
              ("enhanced", "Enhanced")]
VIEW_ICONS = {"slider": "split", "side": "columns", "original": "image", "enhanced": "sun"}


class StudioPage(Page):
    key = "studio"

    def __init__(self, ctx):
        super().__init__(ctx, header=False)
        self.root.setSpacing(10)

        # ---------------- toolbar ----------------
        bar = QHBoxLayout()
        bar.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(label("Enhancement Studio", "pageTitle"))
        self.file_label = label("No image loaded", "pageSubtitle")
        titles.addWidget(self.file_label)
        bar.addLayout(titles)
        bar.addSpacing(10)
        self.import_btn = button("Import", "import", tooltip="Import image (Ctrl+O)")
        bar.addWidget(self.import_btn)
        bar.addStretch(1)
        self.view_mode = SegmentedControl(VIEW_MODES, VIEW_ICONS)
        bar.addWidget(self.view_mode)
        bar.addSpacing(6)
        self.zoom_out = button("", "zoom_out", "ghost", icon_only=True, tooltip="Zoom out")
        self.fit_btn = button("", "fit", "ghost", icon_only=True, tooltip="Fit to workspace (Ctrl+0)")
        self.one_btn = button("1:1", None, "ghost", tooltip="Actual pixels (100%)")
        self.one_btn.setFixedWidth(40)
        self.zoom_in = button("", "zoom_in", "ghost", icon_only=True, tooltip="Zoom in")
        self.zoom_label = label("—", "chip")
        self.zoom_label.setFixedWidth(58)
        self.zoom_label.setAlignment(Qt.AlignCenter)
        for w in (self.zoom_out, self.fit_btn, self.one_btn, self.zoom_in, self.zoom_label):
            bar.addWidget(w)
        self.root.addLayout(bar)

        # ---------------- workspace ----------------
        body = QHBoxLayout()
        body.setSpacing(12)

        viewer_card = Card(margins=(0, 0, 0, 0), spacing=0)
        self.viewer_stack = QStackedWidget()
        self.viewer = CompareView()
        imp = button("Import Image", "import", "primary")
        smp = button("Open Sample", "sample")
        imp.clicked.connect(lambda: ctx.import_image())
        smp.clicked.connect(lambda: ctx.open_sample())
        self.empty = EmptyState("image", "No image loaded",
                                "Import a PNG, JPG, JPEG or BMP photo taken in low light. "
                                "The original file is never modified.", imp, smp)
        self.viewer_stack.addWidget(self.empty)
        self.viewer_stack.addWidget(self.viewer)
        viewer_card.lay.addWidget(self.viewer_stack)
        status = QHBoxLayout()
        status.setContentsMargins(14, 7, 14, 8)
        self.size_label = label("", "faint")
        self.result_label = label("", "faint")
        status.addWidget(self.size_label)
        status.addStretch(1)
        status.addWidget(self.result_label)
        viewer_card.lay.addWidget(Divider())
        viewer_card.lay.addLayout(status)
        body.addWidget(viewer_card, 1)

        # controls
        panel = QWidget()
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(16, 14, 16, 14)
        pl.setSpacing(8)
        self.params = ParameterPanel(lambda: self.state.original)
        pl.addWidget(self.params)
        pl.addSpacing(2)
        pl.addWidget(Divider())
        self.live = QCheckBox("Live preview while adjusting")
        pl.addWidget(self.live)
        pl.addStretch(1)
        self.busy = label("", "faint")
        pl.addWidget(self.busy)
        self.apply_btn = button("Apply Enhancement", "check", "primary", "large",
                                tooltip="Process the image and save the result to History "
                                        "(Ctrl+Enter)")
        pl.addWidget(self.apply_btn)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.reset_btn = button("Reset", "reset", tooltip="Discard the result and restore the "
                                                          "original image and default settings")
        self.export_btn = button("Export", "export", tooltip="Save the enhanced image (Ctrl+S)")
        row.addWidget(self.reset_btn)
        row.addWidget(self.export_btn)
        pl.addLayout(row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(panel)
        side = Card(margins=(0, 0, 0, 0), spacing=0)
        side.setFixedWidth(310)
        side.lay.addWidget(scroll)
        body.addWidget(side)
        self.root.addLayout(body, 1)

        # ---------------- logic ----------------
        self.controller = EnhanceController(self)
        self.debounce = QTimer(self, singleShot=True, interval=160)
        self.debounce.timeout.connect(self._run_preview)

        self.import_btn.clicked.connect(lambda: ctx.import_image())
        self.view_mode.changed.connect(self._set_mode)
        self.zoom_in.clicked.connect(self.viewer.zoom_in)
        self.zoom_out.clicked.connect(self.viewer.zoom_out)
        self.fit_btn.clicked.connect(self.viewer.fit)
        self.one_btn.clicked.connect(self.viewer.actual_size)
        self.viewer.zoomChanged.connect(lambda z: self.zoom_label.setText(f"{z:.0f}%"))
        self.params.paramsChanged.connect(self._params_changed)
        self.live.toggled.connect(self._live_toggled)
        self.apply_btn.clicked.connect(self.apply)
        self.reset_btn.clicked.connect(self.reset)
        self.export_btn.clicked.connect(lambda: ctx.export_current())
        self.controller.started.connect(self._on_started)
        self.controller.finished.connect(self._on_finished)
        self.controller.failed.connect(self._on_failed)
        self.controller.idle.connect(lambda: self._set_busy(False))

        self.state.imageChanged.connect(self._on_image)
        self.state.enhancedChanged.connect(self._on_enhanced)
        self.state.paramsChanged.connect(self._on_state_params)
        ctx.settings.changed.connect(self._settings_changed)

        self.live.setChecked(bool(ctx.settings.get("live_preview")))
        mode = ctx.settings.get("compare_mode") or "slider"
        self.view_mode.setValue(mode)
        self.viewer.set_mode(mode)
        self.params.set_params(self.state.params)
        self._pending_apply = False
        self._update_buttons()

    # ---------------------------------------------------------- state sync
    def _on_image(self) -> None:
        s = self.state
        self.controller.invalidate()
        self.viewer_stack.setCurrentIndex(1 if s.has_image else 0)
        self.viewer.set_images(s.original, s.enhanced, reset_view=True)
        if s.info:
            i = s.info
            self.file_label.setText(i.filename)
            self.size_label.setText(f"{i.width} × {i.height} px · {i.megapixels:.1f} MP · "
                                    f"{i.file_size / 1024:.0f} KB")
        # Deferred so callers that also set a result (History → reopen) win.
        QTimer.singleShot(0, self._auto_preview)
        self._update_buttons()

    def _auto_preview(self) -> None:
        s = self.state
        if s.has_image and self.live.isChecked() and not s.has_result:
            self._run_preview()

    def _on_enhanced(self) -> None:
        s = self.state
        self.viewer.set_after(s.enhanced)
        if s.has_result and s.enhanced_params:
            saved = " · saved to History" if s.committed else ""
            self.result_label.setText(f"{s.enhanced_params.describe()} · "
                                      f"{s.elapsed_ms:.0f} ms{saved}")
        else:
            self.result_label.setText("Showing original — no enhancement applied"
                                      if s.has_image else "")
        self._update_buttons()

    def _on_state_params(self) -> None:
        if self.params.params() != self.state.params:
            self.params.set_params(self.state.params)

    def _update_buttons(self) -> None:
        s = self.state
        self.apply_btn.setEnabled(s.has_image)
        self.reset_btn.setEnabled(s.has_image)
        self.export_btn.setEnabled(s.has_result)
        for w in (self.zoom_in, self.zoom_out, self.fit_btn, self.one_btn):
            w.setEnabled(s.has_image)

    def _set_mode(self, mode: str) -> None:
        self.viewer.set_mode(mode)

    def _settings_changed(self, key: str) -> None:
        if key == "compare_mode":
            mode = self.ctx.settings.get("compare_mode")
            self.view_mode.setValue(mode)
            self.viewer.set_mode(mode)

    # ---------------------------------------------------------- processing
    def _params_changed(self, p: EnhancementParams) -> None:
        self.state.params = p.copy()
        if self.state.has_image and self.live.isChecked():
            self.debounce.start()

    def _live_toggled(self, on: bool) -> None:
        self.ctx.settings.set("live_preview", on)
        if on and self.state.has_image:
            self.debounce.start()

    def _run_preview(self) -> None:
        if self.state.has_image:
            self.controller.request(self.state.original, self.params.params(), "preview")

    def apply(self) -> None:
        s = self.state
        if not s.has_image:
            return
        p = self.params.params()
        if s.has_result and s.enhanced_params == p and not self.controller.running:
            self._commit()
            return
        self.debounce.stop()
        self.controller.request(s.original, p, "apply")

    def _commit(self) -> None:
        if self.state.committed:
            self.ctx.toast("This result is already saved in History.", "info")
            return
        self.ctx.commit_to_history()
        self.ctx.toast("Enhancement applied and saved to History.")

    def reset(self) -> None:
        self.debounce.stop()
        defaults = EnhancementParams.from_dict(self.ctx.settings.get("default_params"))
        self.params.set_params(defaults)
        self.state.params = defaults
        self.controller.invalidate()
        self.state.clear_enhanced()
        if self.state.has_image:
            self.ctx.toast("Original image restored. Parameters reset to defaults.", "info")

    def _set_busy(self, on: bool) -> None:
        self.busy.setText("Processing…" if on else "")
        set_role(self.busy, "accent" if on else "faint")
        self.state.set_busy(on)

    def _on_started(self) -> None:
        self._set_busy(True)

    def _on_finished(self, img, params, ms, tag) -> None:
        self.state.set_enhanced(img, params, ms, committed=False)
        if tag == "apply":
            self._commit()
            self._on_enhanced()

    def _on_failed(self, msg: str) -> None:
        self._set_busy(False)
        self.ctx.error("Enhancement failed", msg)

    # ---------------------------------------------------------- page hooks
    def on_show(self) -> None:
        self._on_state_params()

    def refresh_theme(self) -> None:
        self.viewer.update()
