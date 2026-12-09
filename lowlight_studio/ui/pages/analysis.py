"""Page 4 — Image Analysis (objective quality evaluation)."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QGridLayout, QHBoxLayout, QStackedWidget,
                               QVBoxLayout, QWidget)

from ...core import analysis as an
from ...core.image_io import ImageLoadError, file_filter, load_image
from ..theme import DANGER, SUCCESS, TEXT_FAINT
from ..widgets.common import Card, EmptyState, ImageThumb, button, label
from ..widgets.plots import PlotCanvas
from ..workers import FunctionWorker
from .base import Page

STAT_ROWS = [
    ("brightness", "Average brightness", "Mean luma (0–255)", "{:.1f}"),
    ("contrast", "RMS contrast", "Std. deviation of luma", "{:.1f}"),
    ("dynamic_range", "Dynamic range", "P99 − P1 of luma", "{:.0f}"),
    ("entropy", "Entropy", "Information content (bits)", "{:.2f}"),
    ("dark_ratio", "Dark pixels", "Share of luma < 50", "{:.1%}"),
]


def run_analysis(original, enhanced, reference):
    out = {"orig": an.compute_stats(original), "h_orig": an.histogram(original)}
    if enhanced is not None:
        out["enh"] = an.compute_stats(enhanced)
        out["h_enh"] = an.histogram(enhanced)
        out["cmp"] = an.compare_histograms(original, enhanced)
    if reference is not None:
        out["ref_orig"] = an.reference_metrics(original, reference)
        out["h_ref"] = an.histogram(an.match_reference(reference, original.shape)[0])
        if enhanced is not None:
            out["ref_enh"] = an.reference_metrics(enhanced, reference)
    return out


class AnalysisPage(Page):
    key = "analysis"
    title = "Image Analysis"
    subtitle = "Objective measurements calculated from the actual pixel data"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.ref_btn = self.header.add_action(button("Load Reference Image", "reference"))
        self.clear_ref_btn = self.header.add_action(button("Clear Reference", "close", "ghost"))

        self.stack = QStackedWidget()
        imp = button("Import Image", "import", "primary")
        smp = button("Open Sample", "sample")
        imp.clicked.connect(lambda: ctx.import_image())
        smp.clicked.connect(lambda: ctx.open_sample())
        self.stack.addWidget(EmptyState("analysis", "Nothing to analyse yet",
                                        "Import an image and apply an enhancement to compare "
                                        "brightness, contrast, histograms, PSNR and SSIM.",
                                        imp, smp))
        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(12)

        # ---------------- row 1: metrics ----------------
        row = QHBoxLayout()
        row.setSpacing(12)

        stats_card = Card(margins=(16, 12, 16, 12), spacing=6)
        h = QHBoxLayout()
        h.addWidget(label("No-reference statistics", "cardTitle"))
        h.addStretch(1)
        h.addWidget(label("OBJECTIVE", "chipAccent"))
        stats_card.lay.addLayout(h)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(5)
        for c, t in enumerate(("Metric", "Original", "Enhanced", "Change")):
            lb = label(t.upper(), "section")
            if c:
                lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(lb, 0, c)
        self.cells = {}
        for r, (key, name, tip, _fmt) in enumerate(STAT_ROWS, start=1):
            n = label(name)
            n.setToolTip(tip)
            grid.addWidget(n, r, 0)
            for c in range(1, 4):
                v = label("—", "valueSmall" if c < 3 else None)
                v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                grid.addWidget(v, r, c)
                self.cells[(key, c)] = v
        grid.setColumnStretch(0, 1)
        stats_card.lay.addLayout(grid)
        self.stats_note = label("", "faint", wrap=True)
        stats_card.lay.addWidget(self.stats_note)
        row.addWidget(stats_card, 5)

        dist = Card(margins=(16, 12, 16, 12), spacing=6)
        dist.lay.addWidget(label("Histogram comparison", "cardTitle"))
        dist.lay.addWidget(label("Original vs enhanced distributions", "faint"))
        dist.lay.addSpacing(4)
        self.corr = label("—", "value")
        self.bhat = label("—", "value")
        dist.lay.addWidget(label("CORRELATION", "section"))
        dist.lay.addWidget(self.corr)
        dist.lay.addWidget(label("1 = same shape · lower = redistributed", "faint"))
        dist.lay.addSpacing(4)
        dist.lay.addWidget(label("BHATTACHARYYA DISTANCE", "section"))
        dist.lay.addWidget(self.bhat)
        dist.lay.addWidget(label("0 = identical · 1 = no overlap", "faint"))
        dist.lay.addStretch(1)
        row.addWidget(dist, 3)

        ref = Card(margins=(16, 12, 16, 12), spacing=6)
        h = QHBoxLayout()
        h.addWidget(label("Full-reference metrics", "cardTitle"))
        h.addStretch(1)
        h.addWidget(label("PSNR · SSIM", "chip"))
        ref.lay.addLayout(h)
        self.ref_stack = QStackedWidget()
        na = QWidget()
        nl = QVBoxLayout(na)
        nl.setContentsMargins(0, 4, 0, 0)
        nl.setSpacing(8)
        nl.addWidget(label("Reference data unavailable — PSNR and SSIM are not computed.",
                           "notice", wrap=True))
        nl.addWidget(label(
            "These are full-reference metrics: they compare an image with a ground-truth, "
            "well-exposed image of the same scene. Load such a reference to evaluate the "
            "enhancement objectively. Without one, use the statistics, histograms and visual "
            "comparison on this page.", "faint", wrap=True))
        nl.addStretch(1)
        self.ref_stack.addWidget(na)
        av = QWidget()
        al = QVBoxLayout(av)
        al.setContentsMargins(0, 2, 0, 0)
        al.setSpacing(6)
        top = QHBoxLayout()
        self.ref_thumb = ImageThumb(76, 52, "")
        top.addWidget(self.ref_thumb)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.ref_name = label("", None)
        self.ref_name.setStyleSheet("font-weight:600;")
        self.ref_note = label("", "faint", wrap=True)
        names.addWidget(self.ref_name)
        names.addWidget(self.ref_note)
        top.addLayout(names, 1)
        al.addLayout(top)
        rg = QGridLayout()
        rg.setHorizontalSpacing(12)
        rg.setVerticalSpacing(4)
        for c, t in enumerate(("", "Original", "Enhanced")):
            lb = label(t.upper(), "section")
            lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            rg.addWidget(lb, 0, c)
        self.ref_cells = {}
        for r, (key, name) in enumerate((("psnr", "PSNR"), ("ssim", "SSIM")), start=1):
            rg.addWidget(label(name), r, 0)
            for c in (1, 2):
                v = label("—", "valueSmall")
                v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                rg.addWidget(v, r, c)
                self.ref_cells[(key, c)] = v
        rg.setColumnStretch(0, 1)
        al.addLayout(rg)
        self.ref_verdict = label("", "faint", wrap=True)
        al.addWidget(self.ref_verdict)
        al.addStretch(1)
        self.ref_stack.addWidget(av)
        ref.lay.addWidget(self.ref_stack, 1)
        row.addWidget(ref, 4)
        cl.addLayout(row)

        # ---------------- row 2: visual + plots ----------------
        row2 = QHBoxLayout()
        row2.setSpacing(12)
        vis = Card(margins=(14, 12, 14, 12), spacing=6)
        vis.setFixedWidth(220)
        h = QHBoxLayout()
        h.addWidget(label("Visual comparison", "cardTitle"))
        vis.lay.addLayout(h)
        vis.lay.addWidget(label("SUBJECTIVE — VISUAL ONLY", "section"))
        self.t_orig = ImageThumb(190, 104, "")
        self.t_enh = ImageThumb(190, 104, "Not enhanced yet")
        vis.lay.addWidget(label("Original", "faint"))
        vis.lay.addWidget(self.t_orig)
        vis.lay.addWidget(label("Enhanced", "faint"))
        vis.lay.addWidget(self.t_enh)
        vis.lay.addStretch(1)
        row2.addWidget(vis)
        pc = Card(margins=(10, 8, 10, 6), spacing=0)
        self.plot = PlotCanvas()
        pc.lay.addWidget(self.plot)
        row2.addWidget(pc, 1)
        cl.addLayout(row2, 1)

        self.stack.addWidget(content)
        self.root.addWidget(self.stack, 1)

        self._dirty = True
        self._worker = None
        self.ref_btn.clicked.connect(self.load_reference)
        self.clear_ref_btn.clicked.connect(lambda: self.state.clear_reference())
        for sig in (self.state.imageChanged, self.state.enhancedChanged,
                    self.state.referenceChanged):
            sig.connect(self._mark_dirty)
        self._update_ref_buttons()

    # ------------------------------------------------------------------
    def _mark_dirty(self) -> None:
        self._dirty = True
        self._update_ref_buttons()
        if self.isVisible():
            self.on_show()

    def _update_ref_buttons(self) -> None:
        self.ref_btn.setEnabled(self.state.has_image)
        self.clear_ref_btn.setVisible(self.state.reference is not None)

    def load_reference(self) -> None:
        start = os.path.dirname(self.state.info.path) if self.state.info else ""
        path, _ = QFileDialog.getOpenFileName(self, "Select reference (ground-truth) image",
                                              start, file_filter())
        if not path:
            return
        try:
            img, _ = load_image(path)
        except ImageLoadError as exc:
            self.ctx.error("Could not load reference image", str(exc))
            return
        self.state.set_reference(img, path)
        self.ctx.toast("Reference image loaded — PSNR and SSIM computed.")

    def on_show(self) -> None:
        s = self.state
        self.stack.setCurrentIndex(1 if s.has_image else 0)
        if not s.has_image or not self._dirty:
            return
        if self._worker is not None:
            return  # will re-run on completion
        self._dirty = False
        self.stats_note.setText("Calculating…")
        self._worker = FunctionWorker(run_analysis, s.original, s.enhanced, s.reference)
        self._worker.succeeded.connect(self._show)
        self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._worker_done)
        self._worker.start()

    def _worker_done(self) -> None:
        self._worker.deleteLater()
        self._worker = None
        if self._dirty and self.isVisible():
            self.on_show()

    def _failed(self, msg: str) -> None:
        self.ctx.error("Analysis failed", msg)

    def _show(self, r: dict) -> None:
        if self._dirty:
            return  # stale result; a newer run follows
        s = self.state
        o, e = r["orig"], r.get("enh")
        for key, _name, _tip, fmt in STAT_ROWS:
            ov = getattr(o, key)
            self.cells[(key, 1)].setText(fmt.format(ov))
            if e is None:
                self.cells[(key, 2)].setText("—")
                self.cells[(key, 3)].setText("")
                continue
            ev = getattr(e, key)
            self.cells[(key, 2)].setText(fmt.format(ev))
            d = ev - ov
            if key == "dark_ratio":
                txt = f"{d * 100:+.1f} pp"
                good = d < 0
            else:
                txt = f"{d:+.2f}" if key == "entropy" else f"{d:+.1f}"
                good = d > 0
            cell = self.cells[(key, 3)]
            cell.setText(txt)
            color = TEXT_FAINT if abs(d) < 1e-9 else (SUCCESS if good else DANGER)
            cell.setStyleSheet(f"color:{color}; font-weight:600;")
        self.stats_note.setText(
            "Enhanced column is empty — apply an enhancement in the Studio to compare."
            if e is None else f"Intensity range: original {o.min_val}–{o.max_val}, "
                              f"enhanced {e.min_val}–{e.max_val}.")

        cmp_ = r.get("cmp")
        self.corr.setText(f"{cmp_.correlation:.3f}" if cmp_ else "—")
        self.bhat.setText(f"{cmp_.bhattacharyya:.3f}" if cmp_ else "—")

        if s.reference is None:
            self.ref_stack.setCurrentIndex(0)
        else:
            self.ref_stack.setCurrentIndex(1)
            self.ref_thumb.set_image(s.reference)
            name = os.path.basename(s.reference_path)
            self.ref_name.setText(self.ref_name.fontMetrics().elidedText(name, Qt.ElideMiddle, 200))
            notes = []
            if s.reference_auto:
                notes.append("Ground truth bundled with this sample")
            ro = r["ref_orig"]
            if ro.resized:
                notes.append("resized to match the image size")
            self.ref_note.setText(" · ".join(notes) if notes else "User-selected reference")
            self.ref_cells[("psnr", 1)].setText(an.format_psnr(ro.psnr))
            self.ref_cells[("ssim", 1)].setText(f"{ro.ssim:.4f}")
            re_ = r.get("ref_enh")
            if re_:
                self.ref_cells[("psnr", 2)].setText(an.format_psnr(re_.psnr))
                self.ref_cells[("ssim", 2)].setText(f"{re_.ssim:.4f}")
                better = (re_.psnr > ro.psnr) + (re_.ssim > ro.ssim)
                verdict = {2: "Enhanced image is closer to the reference on both metrics.",
                           1: "Mixed result: one metric improved, the other did not.",
                           0: "Enhanced image is not closer to the reference — try other "
                              "parameters."}[better]
                self.ref_verdict.setText(verdict + " Higher PSNR (dB) and SSIM (max 1) = better.")
            else:
                for c in ("psnr", "ssim"):
                    self.ref_cells[(c, 2)].setText("—")
                self.ref_verdict.setText("Apply an enhancement to compare it with the reference.")

        self.t_orig.set_image(s.original)
        if s.enhanced is not None:
            self.t_enh.set_image(s.enhanced)
        else:
            self.t_enh.clear()
            self.t_enh.setText("Not enhanced yet")
        self.plot.plot_before_after(r["h_orig"], r.get("h_enh"), cdf=True,
                                    h_ref=r.get("h_ref") if r.get("h_enh") is not None else None)

    def refresh_theme(self) -> None:
        self._dirty = True
