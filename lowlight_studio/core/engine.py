"""Image processing engine — GUI-independent, reusable entry point.

Usage::

    from lowlight_studio.core.engine import EnhancementEngine, EnhancementParams
    from lowlight_studio.core.image_io import load_image, save_image

    img, info = load_image("dark.jpg")
    result = EnhancementEngine().process(img, EnhancementParams(algorithm="clahe"))
    save_image(result.image, "dark_enhanced.png")
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field, fields

import numpy as np

from . import algorithms as alg

ALGORITHMS = {
    "gamma": "Gamma Correction",
    "he": "Histogram Equalization",
    "clahe": "CLAHE",
    "hybrid": "Hybrid (Gamma + CLAHE)",
}


@dataclass
class EnhancementParams:
    algorithm: str = "hybrid"
    gamma: float = 0.45
    clip_limit: float = 2.0
    tile_grid: int = 8
    color_mode: str = "luminance"
    denoise: bool = False
    denoise_method: str = "bilateral"
    denoise_strength: int = 5

    def copy(self) -> "EnhancementParams":
        return EnhancementParams(**asdict(self))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "EnhancementParams":
        if not data:
            return cls()
        names = {f.name for f in fields(cls)}
        p = cls(**{k: v for k, v in data.items() if k in names})
        p.validate()
        return p

    def validate(self) -> None:
        if self.algorithm not in ALGORITHMS:
            self.algorithm = "clahe"
        if self.color_mode not in alg.COLOR_MODES:
            self.color_mode = "luminance"
        if self.denoise_method not in alg.DENOISE_METHODS:
            self.denoise_method = "bilateral"
        self.gamma = float(np.clip(self.gamma, *alg.GAMMA_RANGE))
        self.clip_limit = float(np.clip(self.clip_limit, *alg.CLIP_LIMIT_RANGE))
        self.tile_grid = int(np.clip(self.tile_grid, *alg.TILE_GRID_RANGE))
        self.denoise_strength = int(np.clip(self.denoise_strength, *alg.DENOISE_STRENGTH_RANGE))
        self.denoise = bool(self.denoise)

    @property
    def algorithm_name(self) -> str:
        return ALGORITHMS.get(self.algorithm, self.algorithm)

    def describe(self, short: bool = False) -> str:
        a = self.algorithm
        if a == "gamma":
            core = f"Gamma γ={self.gamma:.2f}"
        elif a == "he":
            core = "Histogram Equalization"
        elif a == "clahe":
            core = f"CLAHE clip={self.clip_limit:.1f}, tiles={self.tile_grid}×{self.tile_grid}"
        else:
            core = (f"Gamma γ={self.gamma:.2f} + CLAHE clip={self.clip_limit:.1f}, "
                    f"tiles={self.tile_grid}×{self.tile_grid}")
        if short:
            core = self.algorithm_name
        if self.color_mode == "rgb" and not short:
            core += " [RGB]"
        if self.denoise:
            core += f" + {alg.DENOISE_METHODS[self.denoise_method]}"
            if not short:
                core += f" ({self.denoise_strength})"
        return core


@dataclass
class EnhancementResult:
    image: np.ndarray
    params: EnhancementParams
    elapsed_ms: float
    stages: list[str] = field(default_factory=list)


class EnhancementEngine:
    """Applies an :class:`EnhancementParams` recipe to an image."""

    def process(self, image: np.ndarray, params: EnhancementParams) -> EnhancementResult:
        if image is None or image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
            raise ValueError("Expected an 8-bit, 3-channel BGR image.")
        p = params.copy()
        p.validate()
        t0 = time.perf_counter()
        stages: list[str] = []

        src = image  # never modified: every algorithm returns a new array
        if p.algorithm == "gamma":
            out = alg.gamma_correction(src, p.gamma, p.color_mode)
        elif p.algorithm == "he":
            out = alg.histogram_equalization(src, p.color_mode)
        elif p.algorithm == "clahe":
            out = alg.clahe(src, p.clip_limit, p.tile_grid, p.color_mode)
        else:
            out = alg.hybrid(src, p.gamma, p.clip_limit, p.tile_grid, p.color_mode)
        stages.append(p.algorithm_name)

        if p.denoise:
            out = alg.denoise(out, p.denoise_method, p.denoise_strength)
            stages.append(alg.DENOISE_METHODS[p.denoise_method])

        elapsed = (time.perf_counter() - t0) * 1000.0
        return EnhancementResult(image=out, params=p, elapsed_ms=elapsed, stages=stages)
