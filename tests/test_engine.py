"""Unit tests for the GUI-independent processing engine.

Run with:  python -m pytest -q
"""

import os
import sys
import tempfile

import cv2
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lowlight_studio.core import algorithms as alg  # noqa: E402
from lowlight_studio.core import analysis as an  # noqa: E402
from lowlight_studio.core.engine import ALGORITHMS, EnhancementEngine, EnhancementParams  # noqa: E402
from lowlight_studio.core.image_io import ImageLoadError, load_image, save_image  # noqa: E402


def dark_image(h=120, w=160, seed=0):
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 1, w)[None, :, None]
    y = np.linspace(0, 1, h)[:, None, None]
    base = 0.25 * (0.5 * x + 0.5 * y) * np.array([1.0, 0.8, 0.6])
    noise = rng.normal(0, 0.01, (h, w, 3))
    return np.clip((base + noise) * 255, 0, 255).astype(np.uint8)


def test_gamma_lut_identity_and_brightening():
    assert np.array_equal(alg.gamma_lut(1.0), np.arange(256, dtype=np.uint8))
    lut = alg.gamma_lut(0.5)
    assert lut[0] == 0 and lut[255] == 255
    assert lut[64] == round(255 * (64 / 255) ** 0.5)


def test_gamma_brightens_dark_image():
    img = dark_image()
    out = alg.gamma_correction(img, 0.4)
    assert an.compute_stats(out).brightness > an.compute_stats(img).brightness + 20


def test_estimate_gamma_moves_mean_to_mid_gray():
    img = dark_image()
    g = alg.estimate_gamma(img)
    assert g < 1
    out = alg.gamma_correction(img, g, "rgb")
    assert abs(an.luminance(out).mean() - 127.5) < 25


def test_histogram_equalization_spreads_range():
    img = dark_image()
    out = alg.histogram_equalization(img)
    s_in, s_out = an.compute_stats(img), an.compute_stats(out)
    assert s_out.dynamic_range > s_in.dynamic_range
    assert s_out.contrast > s_in.contrast


def test_clahe_increases_local_contrast():
    img = dark_image()
    out = alg.clahe(img, 3.0, 8)
    assert an.compute_stats(out).contrast > an.compute_stats(img).contrast


def test_luminance_mode_preserves_chroma():
    img = dark_image()
    out = alg.clahe(img, 2.0, 8, "luminance")
    lab_in = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    lab_out = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
    # a*/b* channels should stay close (rounding through RGB adds small error)
    assert np.abs(lab_in[:, :, 1:].astype(int) - lab_out[:, :, 1:].astype(int)).mean() < 3


@pytest.mark.parametrize("method", list(alg.DENOISE_METHODS))
def test_denoise_reduces_noise(method):
    rng = np.random.default_rng(1)
    clean = np.full((80, 80, 3), 128, np.uint8)
    noisy = np.clip(clean + rng.normal(0, 15, clean.shape), 0, 255).astype(np.uint8)
    out = alg.denoise(noisy, method, 10)
    assert out.std() < noisy.std()


@pytest.mark.parametrize("algorithm", list(ALGORITHMS))
def test_engine_never_modifies_input(algorithm):
    img = dark_image()
    before = img.copy()
    res = EnhancementEngine().process(img, EnhancementParams(algorithm=algorithm, denoise=True))
    assert np.array_equal(img, before)
    assert res.image.shape == img.shape and res.image.dtype == np.uint8
    assert not np.array_equal(res.image, img)


def test_params_roundtrip_and_validation():
    p = EnhancementParams(algorithm="hybrid", gamma=99, tile_grid=1)
    p.validate()
    assert p.gamma == alg.GAMMA_RANGE[1] and p.tile_grid == alg.TILE_GRID_RANGE[0]
    q = EnhancementParams.from_dict(p.to_dict() | {"unknown": 1})
    assert q == p


def test_psnr_and_ssim_basic():
    img = dark_image()
    assert np.isinf(an.psnr(img, img))
    assert an.ssim(img, img) == pytest.approx(1.0)
    noisy = np.clip(img.astype(int) + 10, 0, 255).astype(np.uint8)
    assert 20 < an.psnr(noisy, img) < 40


def test_ssim_matches_scikit_image():
    skm = pytest.importorskip("skimage.metrics")
    rng = np.random.default_rng(3)
    a = (rng.random((96, 128)) * 255).astype(np.uint8)
    a = cv2.GaussianBlur(a, (5, 5), 2)
    b = np.clip(a.astype(int) + rng.normal(0, 12, a.shape), 0, 255).astype(np.uint8)
    ours = an.ssim(cv2.cvtColor(a, cv2.COLOR_GRAY2BGR), cv2.cvtColor(b, cv2.COLOR_GRAY2BGR))
    ref = skm.structural_similarity(a, b, gaussian_weights=True, sigma=1.5,
                                    use_sample_covariance=False, data_range=255)
    assert ours == pytest.approx(ref, abs=0.02)


def test_histogram_comparison():
    img = dark_image()
    same = an.compare_histograms(img, img)
    assert same.correlation == pytest.approx(1.0) and same.bhattacharyya == pytest.approx(0, abs=1e-6)
    diff = an.compare_histograms(img, alg.histogram_equalization(img))
    assert diff.correlation < 0.9


def test_io_roundtrip_unicode_path_and_errors():
    img = dark_image()
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "صورة مظلمة.png")
        save_image(img, path)
        loaded, info = load_image(path)
        assert np.array_equal(loaded, img)
        assert info.width == 160 and info.height == 120

        bad = os.path.join(d, "broken.jpg")
        with open(bad, "wb") as fh:
            fh.write(b"not an image")
        with pytest.raises(ImageLoadError):
            load_image(bad)
        with pytest.raises(ImageLoadError):
            load_image(os.path.join(d, "missing.png"))
        txt = os.path.join(d, "notes.txt")
        open(txt, "w").close()
        with pytest.raises(ImageLoadError):
            load_image(txt)


def test_grayscale_and_alpha_are_normalised():
    with tempfile.TemporaryDirectory() as d:
        g = os.path.join(d, "g.png")
        cv2.imencode(".png", np.full((32, 32), 40, np.uint8))[1].tofile(g)
        img, info = load_image(g)
        assert img.shape == (32, 32, 3) and info.channels_in_file == 1
        a = os.path.join(d, "a.png")
        rgba = np.zeros((32, 32, 4), np.uint8)
        cv2.imencode(".png", rgba)[1].tofile(a)
        img, info = load_image(a)
        assert img.shape == (32, 32, 3) and info.channels_in_file == 4
