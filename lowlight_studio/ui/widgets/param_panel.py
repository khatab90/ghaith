"""Enhancement recipe editor shared by the Studio and Batch pages."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QVBoxLayout, QWidget

from ...core import algorithms as alg
from ...core.engine import ALGORITHMS, EnhancementParams
from .common import LabeledSlider, button, label

ALGO_HINTS = {
    "gamma": "Power-law transform; γ < 1 brightens dark tones.",
    "he": "Global equalization — no parameters. Stretches overall contrast.",
    "clahe": "Local, contrast-limited equalization for dark regions.",
    "hybrid": "Gamma lifts brightness, then CLAHE restores local contrast.",
}


class ParameterPanel(QWidget):
    paramsChanged = Signal(object)

    def __init__(self, image_provider=None, compact: bool = False):
        super().__init__()
        self._image_provider = image_provider
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6 if compact else 7)

        lay.addWidget(label("ALGORITHM", "section"))
        self.algo = QComboBox()
        for key, name in ALGORITHMS.items():
            self.algo.addItem(name, key)
        lay.addWidget(self.algo)
        self.hint = label("", "faint", wrap=True)
        lay.addWidget(self.hint)
        self.hint.setVisible(not compact)

        lay.addSpacing(2)
        self.params_title = label("PARAMETERS", "section")
        lay.addWidget(self.params_title)

        self.gamma_box = QWidget()
        g = QVBoxLayout(self.gamma_box)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(4)
        gr = QHBoxLayout()
        gr.setSpacing(6)
        self.gamma = LabeledSlider("Gamma (γ)", *alg.GAMMA_RANGE, 0.01, 0.5, 2,
                                   tooltip="s = 255·(r/255)^γ — values below 1 brighten")
        gr.addWidget(self.gamma, 1)
        self.auto_btn = button("Auto", "wand", size="small",
                               tooltip="Estimate γ that maps mean brightness to mid-grey")
        gr.addWidget(self.auto_btn)
        g.addLayout(gr)
        lay.addWidget(self.gamma_box)

        self.clip = LabeledSlider("Clip limit", *alg.CLIP_LIMIT_RANGE, 0.1, 2.0, 1,
                                  tooltip="Higher = stronger local contrast (and more noise)")
        lay.addWidget(self.clip)
        self.tiles = LabeledSlider("Tile grid size", *alg.TILE_GRID_RANGE, 1, 8, 0,
                                   tooltip="Number of tiles per side (N × N regions)")
        lay.addWidget(self.tiles)
        self.no_params = label("This algorithm has no adjustable parameters.", "faint", wrap=True)
        lay.addWidget(self.no_params)

        self.color = QComboBox()
        self.color.addItem("Colour: preserve (luminance L*)", "luminance")
        self.color.addItem("Colour: per RGB channel", "rgb")
        self.color.setToolTip("Luminance mode processes only L* in L*a*b* so hues are preserved.")
        lay.addWidget(self.color)

        lay.addSpacing(2)
        lay.addWidget(label("NOISE REDUCTION", "section"))
        self.denoise = QCheckBox("Reduce amplified noise")
        lay.addWidget(self.denoise)
        self.denoise_method = QComboBox()
        for key, name in alg.DENOISE_METHODS.items():
            self.denoise_method.addItem(name, key)
        lay.addWidget(self.denoise_method)
        self.strength = LabeledSlider("Strength", *alg.DENOISE_STRENGTH_RANGE, 1, 5, 0)
        lay.addWidget(self.strength)

        self.algo.currentIndexChanged.connect(self._algo_changed)
        for w in (self.gamma, self.clip, self.tiles, self.strength):
            w.valueChanged.connect(self._emit)
        self.color.currentIndexChanged.connect(self._emit)
        self.denoise.toggled.connect(self._denoise_toggled)
        self.denoise_method.currentIndexChanged.connect(self._emit)
        self.auto_btn.clicked.connect(self._auto_gamma)
        self.set_params(EnhancementParams())

    # ------------------------------------------------------------------
    def set_image_provider(self, fn) -> None:
        self._image_provider = fn

    def params(self) -> EnhancementParams:
        p = EnhancementParams(
            algorithm=self.algo.currentData(),
            gamma=self.gamma.value(),
            clip_limit=self.clip.value(),
            tile_grid=int(self.tiles.value()),
            color_mode=self.color.currentData(),
            denoise=self.denoise.isChecked(),
            denoise_method=self.denoise_method.currentData(),
            denoise_strength=int(self.strength.value()),
        )
        p.validate()
        return p

    def set_params(self, p: EnhancementParams) -> None:
        self._loading = True
        self.algo.setCurrentIndex(max(0, self.algo.findData(p.algorithm)))
        self.gamma.setValue(p.gamma)
        self.clip.setValue(p.clip_limit)
        self.tiles.setValue(p.tile_grid)
        self.color.setCurrentIndex(max(0, self.color.findData(p.color_mode)))
        self.denoise.setChecked(p.denoise)
        self.denoise_method.setCurrentIndex(max(0, self.denoise_method.findData(p.denoise_method)))
        self.strength.setValue(p.denoise_strength)
        self._loading = False
        self._update_visibility()

    def _update_visibility(self) -> None:
        a = self.algo.currentData()
        self.hint.setText(ALGO_HINTS.get(a, ""))
        self.gamma_box.setVisible(a in ("gamma", "hybrid"))
        self.clip.setVisible(a in ("clahe", "hybrid"))
        self.tiles.setVisible(a in ("clahe", "hybrid"))
        self.no_params.setVisible(a == "he")
        on = self.denoise.isChecked()
        self.denoise_method.setEnabled(on)
        self.strength.setEnabled(on)

    def _algo_changed(self, _):
        self._update_visibility()
        self._emit()

    def _denoise_toggled(self, _):
        self._update_visibility()
        self._emit()

    def _emit(self, *_):
        if not self._loading:
            self.paramsChanged.emit(self.params())

    def _auto_gamma(self):
        img = self._image_provider() if self._image_provider else None
        if img is None:
            return
        self.gamma.setValue(alg.estimate_gamma(img))
        self._emit()
