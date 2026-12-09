"""Image quality analysis — every value is computed from real pixel data.

No-reference statistics (always available)
    * Average brightness  — mean BT.601 luma, 0–255
    * RMS contrast        — standard deviation of luma
    * Dynamic range       — 99th minus 1st luma percentile
    * Entropy             — Shannon entropy of the luma histogram (bits)
    * Dark-pixel ratio    — share of pixels with luma < 50

Distribution comparison (original vs enhanced)
    * Histogram correlation  (1 = identical shape)
    * Bhattacharyya distance (0 = identical)

Full-reference metrics (only when a ground-truth reference image is given)
    * PSNR  — 10·log10(255² / MSE) over all colour channels, in dB
    * SSIM  — Wang et al. (2004), Gaussian window σ = 1.5, on luma
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .algorithms import luminance

DARK_THRESHOLD = 50


@dataclass
class ImageStats:
    brightness: float
    contrast: float
    dynamic_range: float
    entropy: float
    dark_ratio: float
    min_val: int
    max_val: int


@dataclass
class HistogramComparison:
    correlation: float
    bhattacharyya: float


@dataclass
class ReferenceMetrics:
    psnr: float  # dB, inf when identical
    ssim: float
    resized: bool  # reference had to be resized to match


def histogram(img: np.ndarray, channel: str = "luma") -> np.ndarray:
    """256-bin histogram (counts). ``channel`` in {luma, b, g, r}."""
    if channel == "luma":
        data = luminance(img)
    else:
        data = img[:, :, {"b": 0, "g": 1, "r": 2}[channel]]
    return cv2.calcHist([data], [0], None, [256], [0, 256]).ravel()


def cdf(hist: np.ndarray) -> np.ndarray:
    c = np.cumsum(hist).astype(np.float64)
    return c / c[-1] if c[-1] > 0 else c


def compute_stats(img: np.ndarray) -> ImageStats:
    y = luminance(img)
    hist = cv2.calcHist([y], [0], None, [256], [0, 256]).ravel()
    p = hist / max(hist.sum(), 1)
    nz = p[p > 0]
    entropy = float(-(nz * np.log2(nz)).sum())
    lo, hi = np.percentile(y, [1, 99])
    return ImageStats(
        brightness=float(y.mean()),
        contrast=float(y.std()),
        dynamic_range=float(hi - lo),
        entropy=entropy,
        dark_ratio=float((y < DARK_THRESHOLD).mean()),
        min_val=int(y.min()),
        max_val=int(y.max()),
    )


def compare_histograms(a: np.ndarray, b: np.ndarray) -> HistogramComparison:
    ha = histogram(a).astype(np.float32)
    hb = histogram(b).astype(np.float32)
    ha /= max(float(ha.sum()), 1.0)
    hb /= max(float(hb.sum()), 1.0)
    return HistogramComparison(
        correlation=float(cv2.compareHist(ha, hb, cv2.HISTCMP_CORREL)),
        bhattacharyya=float(cv2.compareHist(ha, hb, cv2.HISTCMP_BHATTACHARYYA)),
    )


def psnr(test: np.ndarray, reference: np.ndarray) -> float:
    if test.shape != reference.shape:
        raise ValueError("PSNR requires images of identical size.")
    mse = np.mean((test.astype(np.float64) - reference.astype(np.float64)) ** 2)
    if mse == 0:
        return float("inf")
    return float(10.0 * np.log10(255.0 ** 2 / mse))


def ssim(test: np.ndarray, reference: np.ndarray) -> float:
    """Mean SSIM on luma using an 11×11 Gaussian window (σ = 1.5)."""
    if test.shape[:2] != reference.shape[:2]:
        raise ValueError("SSIM requires images of identical size.")
    x = luminance(test).astype(np.float64)
    y = luminance(reference).astype(np.float64)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2

    def blur(z):
        return cv2.GaussianBlur(z, (11, 11), 1.5, borderType=cv2.BORDER_REFLECT)

    mu_x, mu_y = blur(x), blur(y)
    mu_x2, mu_y2, mu_xy = mu_x * mu_x, mu_y * mu_y, mu_x * mu_y
    sigma_x2 = blur(x * x) - mu_x2
    sigma_y2 = blur(y * y) - mu_y2
    sigma_xy = blur(x * y) - mu_xy
    num = (2 * mu_xy + c1) * (2 * sigma_xy + c2)
    den = (mu_x2 + mu_y2 + c1) * (sigma_x2 + sigma_y2 + c2)
    ssim_map = num / den
    # Ignore the border where the window extends outside the image.
    pad = 5
    if ssim_map.shape[0] > 2 * pad and ssim_map.shape[1] > 2 * pad:
        ssim_map = ssim_map[pad:-pad, pad:-pad]
    return float(ssim_map.mean())


def match_reference(reference: np.ndarray, shape: tuple) -> tuple[np.ndarray, bool]:
    """Resize ``reference`` to ``shape`` if needed (returns flag)."""
    h, w = shape[:2]
    if reference.shape[:2] == (h, w):
        return reference, False
    return cv2.resize(reference, (w, h), interpolation=cv2.INTER_AREA), True


def reference_metrics(test: np.ndarray, reference: np.ndarray) -> ReferenceMetrics:
    ref, resized = match_reference(reference, test.shape)
    return ReferenceMetrics(psnr=psnr(test, ref), ssim=ssim(test, ref), resized=resized)


def format_psnr(value: float) -> str:
    return "∞ dB" if np.isinf(value) else f"{value:.2f} dB"
