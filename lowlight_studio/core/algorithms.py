"""Conventional low-light enhancement algorithms (OpenCV + NumPy).

Every function takes an 8-bit BGR image and returns a *new* 8-bit BGR image;
inputs are never modified in place.

Colour handling
---------------
``color_mode="luminance"`` (default) converts the image to CIE L*a*b*,
processes only the lightness channel L* and recombines it with the untouched
chroma channels a*/b*. Brightness and contrast change while hue and
saturation are preserved. ``color_mode="rgb"`` processes the B, G and R
channels independently, which is simpler but can shift colours.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

COLOR_MODES = {
    "luminance": "Luminance only (L*a*b*) — preserves colour",
    "rgb": "Each RGB channel independently",
}

DENOISE_METHODS = {
    "nlm": "Non-Local Means",
    "bilateral": "Bilateral filter",
    "gaussian": "Gaussian blur",
    "median": "Median filter",
}

GAMMA_RANGE = (0.10, 3.00)
CLIP_LIMIT_RANGE = (0.5, 10.0)
TILE_GRID_RANGE = (2, 16)
DENOISE_STRENGTH_RANGE = (1, 20)


# --------------------------------------------------------------------------
# Colour-space helpers
# --------------------------------------------------------------------------

def _apply_on_channels(img: np.ndarray, fn, color_mode: str) -> np.ndarray:
    """Run ``fn(channel_uint8) -> channel_uint8`` on the luminance or RGB channels."""
    if color_mode == "rgb":
        channels = cv2.split(img)
        return cv2.merge([fn(c) for c in channels])
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    l_new = fn(l_chan)
    return cv2.cvtColor(cv2.merge([l_new, a_chan, b_chan]), cv2.COLOR_LAB2BGR)


def luminance(img: np.ndarray) -> np.ndarray:
    """ITU-R BT.601 luma (0–255, uint8) used for statistics and histograms."""
    if img.ndim == 2:
        return img
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


# --------------------------------------------------------------------------
# A. Gamma correction  —  s = 255 · (r / 255) ^ γ
# --------------------------------------------------------------------------

def gamma_lut(gamma: float) -> np.ndarray:
    """256-entry look-up table for the power-law transform."""
    gamma = float(np.clip(gamma, 0.01, 10.0))
    r = np.arange(256, dtype=np.float64) / 255.0
    return np.clip(np.round(255.0 * np.power(r, gamma)), 0, 255).astype(np.uint8)


def gamma_correction(img: np.ndarray, gamma: float,
                     color_mode: str = "luminance") -> np.ndarray:
    """Power-law (gamma) transform.

    γ < 1 expands dark tones (brightens), γ = 1 is identity, γ > 1 darkens.
    Implemented with a look-up table so it is O(1) per pixel.
    """
    lut = gamma_lut(gamma)
    return _apply_on_channels(img, lambda c: cv2.LUT(c, lut), color_mode)


def estimate_gamma(img: np.ndarray, target_mean: float = 0.5) -> float:
    """Gamma that maps the image's mean luminance to ``target_mean``.

    Solves  mean^γ = target  →  γ = ln(target) / ln(mean).
    """
    mean = float(luminance(img).mean()) / 255.0
    mean = min(max(mean, 1e-3), 0.999)
    g = math.log(target_mean) / math.log(mean)
    return float(np.clip(g, *GAMMA_RANGE))


# --------------------------------------------------------------------------
# B. Global histogram equalization
# --------------------------------------------------------------------------

def histogram_equalization(img: np.ndarray, color_mode: str = "luminance") -> np.ndarray:
    """Spread intensities so the cumulative histogram becomes ~linear."""
    return _apply_on_channels(img, cv2.equalizeHist, color_mode)


# --------------------------------------------------------------------------
# C. CLAHE — Contrast Limited Adaptive Histogram Equalization
# --------------------------------------------------------------------------

def clahe(img: np.ndarray, clip_limit: float = 2.0, tile_grid: int = 8,
          color_mode: str = "luminance") -> np.ndarray:
    """Tile-based equalization with a contrast (clip) limit.

    The image is divided into ``tile_grid × tile_grid`` regions; each region's
    histogram is clipped at ``clip_limit`` (relative to the uniform bin height)
    before equalization, which limits noise amplification. Tiles are blended
    with bilinear interpolation to avoid block artefacts.
    """
    clip_limit = float(np.clip(clip_limit, 0.1, 40.0))
    tile_grid = int(np.clip(tile_grid, 1, 64))
    op = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_grid, tile_grid))
    return _apply_on_channels(img, op.apply, color_mode)


# --------------------------------------------------------------------------
# Hybrid pipeline (Gamma → CLAHE)
# --------------------------------------------------------------------------

def hybrid(img: np.ndarray, gamma: float, clip_limit: float, tile_grid: int,
           color_mode: str = "luminance") -> np.ndarray:
    """Gamma lifts global brightness, then CLAHE restores local contrast."""
    return clahe(gamma_correction(img, gamma, color_mode), clip_limit, tile_grid, color_mode)


# --------------------------------------------------------------------------
# Optional noise reduction
# --------------------------------------------------------------------------

def denoise(img: np.ndarray, method: str = "nlm", strength: int = 5) -> np.ndarray:
    """Reduce noise amplified by brightening.

    ``strength`` (1–20) is mapped to each filter's own parameter:

    * nlm       — Non-Local Means, h = strength (best detail preservation, slowest)
    * bilateral — edge-preserving, σ_color = 8·strength, σ_space = 3 + strength/2
    * gaussian  — σ = 0.25·strength (fast, blurs edges)
    * median    — kernel 3/5/7 (good for salt-and-pepper noise)
    """
    s = int(np.clip(strength, *DENOISE_STRENGTH_RANGE))
    if method == "nlm":
        return cv2.fastNlMeansDenoisingColored(img, None, h=float(s), hColor=float(s),
                                               templateWindowSize=7, searchWindowSize=21)
    if method == "bilateral":
        return cv2.bilateralFilter(img, d=9, sigmaColor=8.0 * s, sigmaSpace=3.0 + s / 2.0)
    if method == "gaussian":
        return cv2.GaussianBlur(img, (0, 0), sigmaX=0.25 * s)
    if method == "median":
        k = 3 if s <= 7 else 5 if s <= 14 else 7
        return cv2.medianBlur(img, k)
    raise ValueError(f"Unknown denoise method: {method}")
