"""Generate the bundled low-light test images and their ground-truth references.

Well-exposed source photos come from scikit-image's public-domain / CC0 data set.
Each is converted to approximately linear light, under-exposed, corrupted with
signal-dependent shot noise plus read noise (a simple camera-sensor model) and
re-encoded with the sRGB-like gamma — producing realistic dark, noisy images.

    samples/low_light/<name>.png   input to enhance
    samples/reference/<name>.png   original well-exposed image (for PSNR / SSIM)

Usage:  python tools/make_samples.py      (requires scikit-image)
"""

import os

import cv2
import numpy as np
from skimage import data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "samples")

SOURCES = {
    # name: (loader, exposure, photons at full-scale)
    "night_cafe_coffee": (data.coffee, 0.035, 2500),
    "dim_room_cat": (data.chelsea, 0.03, 2000),
    "dusk_astronaut": (data.astronaut, 0.04, 2500),
    "evening_rocket": (data.rocket, 0.06, 2000),
}


def simulate_low_light(rgb: np.ndarray, exposure: float, photons: float,
                       rng: np.random.Generator) -> np.ndarray:
    x = rgb.astype(np.float64) / 255.0
    linear = np.power(x, 2.2) * exposure
    shot = rng.poisson(linear * photons) / photons
    read = rng.normal(0.0, 0.0025, linear.shape)
    noisy = np.clip(shot + read, 0, 1)
    return np.clip(np.round(np.power(noisy, 1 / 2.2) * 255), 0, 255).astype(np.uint8)


def main() -> None:
    rng = np.random.default_rng(2026)
    for sub in ("low_light", "reference"):
        os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    for name, (loader, exposure, photons) in SOURCES.items():
        rgb = loader()
        if rgb.ndim == 2:
            rgb = np.stack([rgb] * 3, axis=-1)
        rgb = rgb[:, :, :3]
        dark = simulate_low_light(rgb, exposure, photons, rng)
        cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))[1].tofile(
            os.path.join(OUT, "reference", f"{name}.png"))
        cv2.imencode(".png", cv2.cvtColor(dark, cv2.COLOR_RGB2BGR))[1].tofile(
            os.path.join(OUT, "low_light", f"{name}.png"))
        print(f"{name}: mean {rgb.mean():.1f} -> {dark.mean():.1f}")


if __name__ == "__main__":
    main()
