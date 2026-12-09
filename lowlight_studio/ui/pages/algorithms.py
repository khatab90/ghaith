"""Page 3 — Enhancement Algorithms (explanations + interactive demos)."""

from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from ...core import algorithms as alg
from ...core import analysis as an
from ...core.engine import EnhancementParams
from ..theme import PLOT_ENHANCED, PLOT_ORIGINAL
from ..widgets.common import (Card, Divider, EmptyState, LabeledSlider, SegmentedControl, button,
                              label)
from ..widgets.compare_view import CompareView
from ..widgets.plots import PlotCanvas
from ..workers import EnhanceController
from .base import Page

PREVIEW_MAX_SIDE = 1600

INFO = {
    "gamma": dict(
        title="Gamma Correction", kind="Point operation",
        text="Each pixel is mapped through a power-law curve. Because the curve is steep near "
             "black when γ < 1, dark tones are stretched apart and lifted while highlights are "
             "compressed only slightly — ideal for under-exposed images.",
        formula="s = 255 · ( r / 255 ) ^ γ",
        effect="γ < 1 brightens shadows · γ = 1 leaves the image unchanged · γ > 1 darkens. "
               "‘Auto’ chooses γ so the mean brightness moves to mid-grey: γ = ln 0.5 / ln μ.",
    ),
    "he": dict(
        title="Histogram Equalization", kind="Global transform",
        text="Intensities are remapped through the image's own cumulative distribution "
             "function (CDF), so the output histogram is spread across the full 0–255 range. "
             "This maximises global contrast but treats the whole image the same way and may "
             "over-amplify noise in large dark areas.",
        formula="s = round( 255 · CDF(r) )",
        effect="For colour images only the luminance channel L* (CIE L*a*b*) is equalized, "
               "so hues and saturation are preserved. The dashed CDF becomes nearly linear.",
    ),
    "clahe": dict(
        title="CLAHE", kind="Local adaptive",
        text="Contrast Limited Adaptive Histogram Equalization divides the image into an N × N "
             "grid of tiles and equalizes each tile separately, so detail inside dark regions is "
             "revealed. Each tile's histogram is clipped at the clip limit before equalization, "
             "which caps contrast gain and limits noise amplification; tiles are blended with "
             "bilinear interpolation.",
        formula="clip = limit × (pixels per tile / 256)",
        effect="Higher clip limit → stronger local contrast. More tiles → more local adaptation "
               "(smaller regions). Typical values: clip 2–4, tiles 8 × 8.",
    ),
}


class AlgorithmsPage(Page):
    key = "algorithms"
    title = "Enhancement Algorithms"
    subtitle = "How each conventional technique works — try it live on the current image"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.selector = SegmentedControl([("gamma", "Gamma Correction"),
                                          ("he", "Histogram Equalization"), ("clahe", "CLAHE")])
        self.header.add_action(self.selector)

        body = QHBoxLayout()
        body.setSpacing(12)

        # ---------- explanation + controls ----------
        left = Card(margins=(18, 16, 18, 16), spacing=8)
        left.setFixedWidth(340)
        head = QHBoxLayout()
        self.a_title = label("", "cardTitle")
        self.a_title.setStyleSheet("font-size:13pt;")
        self.a_kind = label("", "chipAccent")
        head.addWidget(self.a_title)
        head.addStretch(1)
        head.addWidget(self.a_kind)
        left.lay.addLayout(head)
        self.a_text = label("", "muted", wrap=True)
        left.lay.addWidget(self.a_text)
        self.a_formula = label("", "formula", align=Qt.AlignCenter)
        left.lay.addWidget(self.a_formula)
        self.a_effect = label("", "faint", wrap=True)
        left.lay.addWidget(self.a_effect)
        left.lay.addSpacing(4)
        left.lay.addWidget(Divider())
        left.lay.addSpacing(2)
        left.lay.addWidget(label("TRY IT", "section"))

        gr = QHBoxLayout()
        self.gamma = LabeledSlider("Gamma (γ)", *alg.GAMMA_RANGE, 0.01, 0.5, 2)
        self.auto = button("Auto", "wand", size="small")
        gr.addWidget(self.gamma, 1)
        gr.addWidget(self.auto, 0, Qt.AlignBottom)
        self.gamma_box = QWidget()
        self.gamma_box.setLayout(gr)
        gr.setContentsMargins(0, 0, 0, 0)
        left.lay.addWidget(self.gamma_box)
        self.clip = LabeledSlider("Clip limit", *alg.CLIP_LIMIT_RANGE, 0.1, 2.0, 1)
        self.tiles = LabeledSlider("Tile grid size (N × N)", *alg.TILE_GRID_RANGE, 1, 8, 0)
        left.lay.addWidget(self.clip)
        left.lay.addWidget(self.tiles)
        self.color = QComboBox()
        self.color.addItem("Colour: preserve (luminance L*)", "luminance")
        self.color.addItem("Colour: per RGB channel", "rgb")
        left.lay.addWidget(self.color)
        left.lay.addStretch(1)
        self.stats = label("", "faint", wrap=True)
        left.lay.addWidget(self.stats)
        self.use_btn = button("Use in Enhancement Studio", "arrow_right", "primary")
        left.lay.addWidget(self.use_btn)
        body.addWidget(left)

        # ---------- previews ----------
        self.right_stack = QStackedWidget()
        imp = button("Import Image", "import", "primary")
        smp = button("Open Sample", "sample")
        imp.clicked.connect(lambda: ctx.import_image())
        smp.clicked.connect(lambda: ctx.open_sample())
        self.right_stack.addWidget(EmptyState(
            "algorithms", "Load an image to see the algorithm in action",
            "The original and processed images and their histograms will appear here.", imp, smp))
        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(12)
        vc = Card(margins=(0, 0, 0, 0), spacing=0)
        self.viewer = CompareView()
        self.viewer.set_mode("side")
        self.viewer.labels = ("Original", "Processed")
        vc.lay.addWidget(self.viewer)
        cl.addWidget(vc, 11)
        pc = Card(margins=(10, 8, 10, 6), spacing=0)
        self.plot = PlotCanvas()
        pc.lay.addWidget(self.plot)
        cl.addWidget(pc, 9)
        self.right_stack.addWidget(content)
        body.addWidget(self.right_stack, 1)
        self.root.addLayout(body, 1)

        # ---------- logic ----------
        self.work: np.ndarray | None = None
        self.scaled = False
        self.result: np.ndarray | None = None
        self.controller = EnhanceController(self)
        self.controller.finished.connect(self._on_result)
        self.controller.failed.connect(lambda m: ctx.error("Processing failed", m))
        self.debounce = QTimer(self, singleShot=True, interval=90)
        self.debounce.timeout.connect(self._process)
        self._dirty_image = True

        self.selector.changed.connect(self._select)
        for w in (self.gamma, self.clip, self.tiles):
            w.valueChanged.connect(lambda *_: self.debounce.start())
        self.color.currentIndexChanged.connect(lambda *_: self.debounce.start())
        self.auto.clicked.connect(self._auto_gamma)
        self.use_btn.clicked.connect(self._use_in_studio)
        self.state.imageChanged.connect(self._image_changed)
        self._select("gamma")

    # ------------------------------------------------------------------
    def current(self) -> str:
        return self.selector.value()

    def _select(self, key: str) -> None:
        info = INFO[key]
        self.a_title.setText(info["title"])
        self.a_kind.setText(info["kind"])
        self.a_text.setText(info["text"])
        self.a_formula.setText(info["formula"])
        self.a_effect.setText(info["effect"])
        self.gamma_box.setVisible(key == "gamma")
        self.clip.setVisible(key == "clahe")
        self.tiles.setVisible(key == "clahe")
        self.result = None
        self.debounce.start(0)

    def _image_changed(self) -> None:
        self._dirty_image = True
        if self.isVisible():
            self.on_show()

    def on_show(self) -> None:
        s = self.state
        self.right_stack.setCurrentIndex(1 if s.has_image else 0)
        self.use_btn.setEnabled(s.has_image)
        self.auto.setEnabled(s.has_image)
        if not s.has_image:
            self.stats.setText("")
            return
        if self._dirty_image:
            img = s.original
            h, w = img.shape[:2]
            scale = PREVIEW_MAX_SIDE / max(h, w)
            self.scaled = scale < 1
            self.work = (cv2.resize(img, (int(w * scale), int(h * scale)),
                                    interpolation=cv2.INTER_AREA) if self.scaled else img)
            self.viewer.set_images(self.work, None, reset_view=True)
            self._dirty_image = False
        self._process()

    def params(self) -> EnhancementParams:
        return EnhancementParams(algorithm=self.current(), gamma=self.gamma.value(),
                                 clip_limit=self.clip.value(), tile_grid=int(self.tiles.value()),
                                 color_mode=self.color.currentData(), denoise=False)

    def _process(self) -> None:
        if self.work is None or not self.isVisible():
            return
        self.controller.request(self.work, self.params(), self.current())

    def _on_result(self, img, params, ms, tag) -> None:
        if tag != self.current():
            return
        self.result = img
        self.viewer.set_after(img)
        a, b = an.compute_stats(self.work), an.compute_stats(img)
        note = " · preview at reduced resolution" if self.scaled else ""
        self.stats.setText(f"Mean brightness {a.brightness:.1f} → {b.brightness:.1f}   ·   "
                           f"RMS contrast {a.contrast:.1f} → {b.contrast:.1f}   ·   "
                           f"{ms:.0f} ms{note}")
        self._plot(img)

    def _plot(self, img: np.ndarray) -> None:
        h0 = an.histogram(self.work)
        h1 = an.histogram(img)
        key = self.current()
        if key == "gamma":
            self.plot.fig.clear()
            ax0, ax1 = self.plot.fig.subplots(1, 2, gridspec_kw={"width_ratios": [1, 2]})
            r = np.arange(256)
            g = self.gamma.value()
            ax0.plot(r, r, color="#CBD3DD", linewidth=1, linestyle="--", label="γ = 1")
            ax0.plot(r, alg.gamma_lut(g), color=PLOT_ENHANCED, linewidth=1.8, label=f"γ = {g:.2f}")
            ax0.set_xlim(0, 255)
            ax0.set_ylim(0, 255)
            ax0.set_xticks([0, 128, 255])
            ax0.set_yticks([0, 128, 255])
            ax0.set_title("Transfer curve")
            ax0.set_xlabel("Input r")
            ax0.set_ylabel("Output s")
            ax0.legend(loc="lower right")
            self.plot.histogram_axes(ax1, h0, PLOT_ORIGINAL, "Original")
            self.plot.histogram_axes(ax1, h1, PLOT_ENHANCED, "Gamma corrected")
            ax1.set_title("Luminance histogram — before vs after")
            ax1.set_xlabel("Intensity")
            ax1.set_ylabel("Pixels (%)")
            ax1.legend(loc="upper right")
            self.plot.draw_idle()
        else:
            name = "Equalized" if key == "he" else "CLAHE"
            self.plot.plot_before_after(h0, h1, cdf=True,
                                        titles=("Original histogram", f"{name} histogram"))

    def _auto_gamma(self) -> None:
        if self.state.has_image:
            self.gamma.setValue(alg.estimate_gamma(self.state.original))
            self.debounce.start(0)

    def _use_in_studio(self) -> None:
        p = self.state.params.copy()
        q = self.params()
        p.algorithm = q.algorithm
        p.color_mode = q.color_mode
        if q.algorithm == "gamma":
            p.gamma = q.gamma
        elif q.algorithm == "clahe":
            p.clip_limit, p.tile_grid = q.clip_limit, q.tile_grid
        self.ctx.use_params_in_studio(p)
