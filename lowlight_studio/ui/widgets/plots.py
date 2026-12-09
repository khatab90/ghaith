"""Matplotlib canvases styled for the light theme."""

from __future__ import annotations

import logging
import os

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
os.environ.setdefault("QT_API", "pyside6")

import matplotlib  # noqa: E402

matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtWidgets import QSizePolicy  # noqa: E402

from ..theme import BORDER, PLOT_ENHANCED, PLOT_ORIGINAL, PLOT_REFERENCE, TEXT, TEXT_MUTED  # noqa: E402

matplotlib.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans", "Arial", "sans-serif"],
    "font.size": 8,
    "axes.edgecolor": BORDER,
    "axes.labelcolor": TEXT_MUTED,
    "axes.titlesize": 9,
    "axes.titleweight": "semibold",
    "axes.titlecolor": TEXT,
    "axes.titlelocation": "left",
    "axes.titlepad": 6,
    "xtick.color": TEXT_MUTED,
    "ytick.color": TEXT_MUTED,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "axes.grid": True,
    "grid.color": "#EEF2F6",
    "grid.linewidth": 0.8,
    "legend.fontsize": 7,
    "legend.frameon": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def _hist_norm(h: np.ndarray) -> np.ndarray:
    s = h.sum()
    return h / s * 100.0 if s > 0 else h


class PlotCanvas(FigureCanvasQTAgg):
    def __init__(self, height_px: int | None = None):
        self.fig = Figure(dpi=100, layout="constrained")
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        if height_px:
            self.setMinimumHeight(height_px)
        self.fig.get_layout_engine().set(w_pad=0.06, h_pad=0.06, wspace=0.04, hspace=0.04)

    def clear(self, message: str = "") -> None:
        self.fig.clear()
        if message:
            ax = self.fig.add_subplot(111)
            ax.axis("off")
            ax.text(0.5, 0.5, message, ha="center", va="center", color=TEXT_MUTED, fontsize=9,
                    transform=ax.transAxes)
        self.draw_idle()

    # ----------------------------------------------------------- helpers
    @staticmethod
    def histogram_axes(ax, hist: np.ndarray, color: str, label: str, fill: bool = True,
                       lw: float = 1.2) -> None:
        x = np.arange(256)
        y = _hist_norm(hist)
        if fill:
            ax.fill_between(x, y, color=color, alpha=0.22, linewidth=0)
        ax.plot(x, y, color=color, linewidth=lw, label=label)
        ax.set_xlim(0, 255)
        ax.set_ylim(bottom=0)
        ax.set_xticks([0, 64, 128, 192, 255])

    def plot_before_after(self, h_before: np.ndarray, h_after: np.ndarray | None,
                          cdf: bool = True, titles=("Original histogram", "Enhanced histogram"),
                          h_ref: np.ndarray | None = None) -> None:
        """Two (or three) panels: original, enhanced, overlay with CDFs."""
        self.fig.clear()
        ncols = 3 if h_after is not None else 1
        axes = self.fig.subplots(1, ncols, squeeze=False)[0]
        ax0 = axes[0]
        self.histogram_axes(ax0, h_before, PLOT_ORIGINAL, "Original")
        ax0.set_title(titles[0])
        ax0.set_xlabel("Intensity (luma)")
        ax0.set_ylabel("Pixels (%)")
        if h_after is not None:
            ax1 = axes[1]
            self.histogram_axes(ax1, h_after, PLOT_ENHANCED, "Enhanced")
            ax1.set_title(titles[1])
            ax1.set_xlabel("Intensity (luma)")
            ax2 = axes[2]
            self.histogram_axes(ax2, h_before, PLOT_ORIGINAL, "Original", fill=False)
            self.histogram_axes(ax2, h_after, PLOT_ENHANCED, "Enhanced", fill=False)
            if h_ref is not None:
                self.histogram_axes(ax2, h_ref, PLOT_REFERENCE, "Reference", fill=False, lw=1.0)
            ax2.set_title("Distribution comparison")
            ax2.set_xlabel("Intensity (luma)")
            if cdf:
                tw = ax2.twinx()
                for h, c in ((h_before, PLOT_ORIGINAL), (h_after, PLOT_ENHANCED)):
                    cs = np.cumsum(h)
                    tw.plot(np.arange(256), cs / max(cs[-1], 1), color=c, linestyle="--",
                            linewidth=1.0)
                tw.set_ylim(0, 1.02)
                tw.set_ylabel("CDF (dashed)")
                tw.grid(False)
                tw.spines["right"].set_visible(True)
                tw.spines["top"].set_visible(False)
            ax2.legend(loc="center right")
        self.draw_idle()
