"""Image loading, validation and export.

OpenCV's ``imread``/``imwrite`` cannot handle non-ASCII paths on Windows
(e.g. Arabic folder names), so files are read/written as raw bytes through
NumPy and decoded/encoded in memory with ``imdecode``/``imencode``.

All images inside the application are 8-bit, 3-channel BGR ``numpy.ndarray``
objects (OpenCV convention).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import cv2
import numpy as np

SUPPORTED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
EXPORT_FORMATS = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "BMP": ".bmp",
    "TIFF": ".tif",
}

MIN_SIDE = 16
MAX_SIDE = 16000
MAX_PIXELS = 120_000_000  # ~120 MP guards against memory exhaustion
MAX_FILE_BYTES = 300 * 1024 * 1024


class ImageLoadError(Exception):
    """Raised when an image cannot be loaded or fails validation."""


class ImageSaveError(Exception):
    """Raised when an image cannot be written to disk."""


@dataclass
class ImageInfo:
    path: str
    width: int
    height: int
    channels_in_file: int
    bit_depth: int
    file_size: int

    @property
    def filename(self) -> str:
        return os.path.basename(self.path)

    @property
    def megapixels(self) -> float:
        return self.width * self.height / 1e6


def file_filter() -> str:
    """Qt file-dialog filter string for supported images."""
    patterns = " ".join(f"*{e}" for e in SUPPORTED_EXTENSIONS)
    return f"Images ({patterns});;All files (*.*)"


def is_supported(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_EXTENSIONS


def _to_bgr8(img: np.ndarray) -> tuple[np.ndarray, int, int]:
    """Normalise any decoded image to 8-bit, 3-channel BGR."""
    if img.dtype == np.uint16:
        bit_depth = 16
        img = (img / 257.0).round().astype(np.uint8)
    elif img.dtype in (np.float32, np.float64):
        bit_depth = 32
        img = np.clip(img * (255.0 if img.max() <= 1.0 else 1.0), 0, 255).astype(np.uint8)
    elif img.dtype == np.uint8:
        bit_depth = 8
    else:
        raise ImageLoadError(f"Unsupported pixel type: {img.dtype}")

    if img.ndim == 2:
        channels = 1
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.ndim == 3 and img.shape[2] == 4:
        channels = 4
        # Composite transparent areas over white so they do not turn black.
        alpha = img[:, :, 3:4].astype(np.float32) / 255.0
        rgb = img[:, :, :3].astype(np.float32)
        img = (rgb * alpha + 255.0 * (1.0 - alpha)).round().astype(np.uint8)
    elif img.ndim == 3 and img.shape[2] == 3:
        channels = 3
    elif img.ndim == 3 and img.shape[2] == 1:
        channels = 1
        img = cv2.cvtColor(img[:, :, 0], cv2.COLOR_GRAY2BGR)
    else:
        raise ImageLoadError(f"Unsupported channel layout: {img.shape}")
    return np.ascontiguousarray(img), channels, bit_depth


def validate_dimensions(img: np.ndarray) -> None:
    h, w = img.shape[:2]
    if h < MIN_SIDE or w < MIN_SIDE:
        raise ImageLoadError(
            f"Image is too small ({w}×{h}). Minimum size is {MIN_SIDE}×{MIN_SIDE} pixels."
        )
    if h > MAX_SIDE or w > MAX_SIDE or h * w > MAX_PIXELS:
        raise ImageLoadError(
            f"Image is too large ({w}×{h}). Maximum side is {MAX_SIDE} px "
            f"and maximum area is {MAX_PIXELS // 1_000_000} MP."
        )


def load_image(path: str) -> tuple[np.ndarray, ImageInfo]:
    """Load an image from disk as 8-bit BGR and return it with metadata."""
    if not path or not os.path.isfile(path):
        raise ImageLoadError("The selected file does not exist.")
    if not is_supported(path):
        ext = os.path.splitext(path)[1] or "(none)"
        raise ImageLoadError(
            f"Unsupported file type {ext}. Supported: "
            + ", ".join(e.upper().lstrip(".") for e in SUPPORTED_EXTENSIONS)
        )
    size = os.path.getsize(path)
    if size == 0:
        raise ImageLoadError("The file is empty.")
    if size > MAX_FILE_BYTES:
        raise ImageLoadError("The file is too large to open (over 300 MB).")

    try:
        raw = np.fromfile(path, dtype=np.uint8)
    except OSError as exc:
        raise ImageLoadError(f"Could not read the file: {exc}") from exc

    img = cv2.imdecode(raw, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ImageLoadError(
            "The file could not be decoded. It may be corrupted or not a real image."
        )
    img, channels, depth = _to_bgr8(img)
    validate_dimensions(img)
    info = ImageInfo(
        path=os.path.abspath(path),
        width=img.shape[1],
        height=img.shape[0],
        channels_in_file=channels,
        bit_depth=depth,
        file_size=size,
    )
    return img, info


def encode_image(img: np.ndarray, ext: str, jpeg_quality: int = 95,
                 png_compression: int = 3) -> bytes:
    ext = ext.lower()
    if not ext.startswith("."):
        ext = "." + ext
    params: list[int] = []
    if ext in (".jpg", ".jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, int(np.clip(jpeg_quality, 1, 100))]
    elif ext == ".png":
        params = [cv2.IMWRITE_PNG_COMPRESSION, int(np.clip(png_compression, 0, 9))]
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise ImageSaveError(f"Could not encode image as {ext}.")
    return buf.tobytes()


def save_image(img: np.ndarray, path: str, jpeg_quality: int = 95,
               png_compression: int = 3) -> str:
    """Write ``img`` to ``path``. The format is chosen from the extension."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"):
        path = path + ".png"
        ext = ".png"
    data = encode_image(img, ext, jpeg_quality, png_compression)
    folder = os.path.dirname(os.path.abspath(path))
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError as exc:
        raise ImageSaveError(f"Could not write the file: {exc}") from exc
    return path


def make_thumbnail(img: np.ndarray, max_side: int = 256) -> np.ndarray:
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale >= 1:
        return img.copy()
    return cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))),
                      interpolation=cv2.INTER_AREA)
