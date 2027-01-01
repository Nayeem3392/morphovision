"""Core tests for the salt & pepper denoising engine (denoise.py)."""
import io
import math

import numpy as np
import pytest
from PIL import Image

from denoise import (add_noise, denoise, make_sample, median_filter,
                     morph_open_close, png_bytes, psnr, restored_percent,
                     ssim, to_gray)


# --- noise generation -------------------------------------------------------

def test_noise_density_approx():
    img = make_sample("shapes", 256)
    noisy = add_noise(img, 0.10, seed=1)
    frac = (noisy != img).mean()
    assert 0.07 < frac < 0.13


def test_noise_seeded_repeatable():
    img = make_sample("rings", 128)
    assert np.array_equal(add_noise(img, .1, 7), add_noise(img, .1, 7))
    assert not np.array_equal(add_noise(img, .1, 7), add_noise(img, .1, 8))


def test_noise_zero_density_is_identity():
    img = make_sample("checker", 128)
    assert np.array_equal(add_noise(img, 0.0, 1), img)


def test_noise_only_salt_or_pepper_values():
    img = np.full((64, 64), 128, dtype=np.uint8)
    noisy = add_noise(img, 0.2, seed=5)
    changed = noisy[noisy != img]
    assert set(np.unique(changed)) <= {0, 255}


@pytest.mark.parametrize("density", [-0.1, 0.91, 2])
def test_noise_density_validation(density):
    with pytest.raises(ValueError):
        add_noise(make_sample("shapes", 64), density)


# --- filters ----------------------------------------------------------------

def test_median_improves_psnr_and_ssim():
    img = make_sample("shapes", 256)
    noisy = add_noise(img, 0.08, 3)
    clean = denoise(noisy, "median", 3)
    assert psnr(img, clean) > psnr(img, noisy)
    assert ssim(img, clean) > ssim(img, noisy)


def test_median_removes_isolated_speck():
    img = np.full((9, 9), 100, dtype=np.uint8)
    img[4, 4] = 255
    assert median_filter(img, 3)[4, 4] == 100


def test_morph_and_hybrid_run():
    img = make_sample("checker", 128)
    noisy = add_noise(img, 0.05, 2)
    for m in ("morph", "hybrid"):
        out = denoise(noisy, m, 3)
        assert out.shape == img.shape and out.dtype == np.uint8
        assert psnr(img, out) > psnr(img, noisy)


def test_hybrid_at_least_as_good_as_median_on_heavy_noise():
    img = make_sample("shapes", 256)
    noisy = add_noise(img, 0.25, 11)
    assert psnr(img, denoise(noisy, "hybrid", 3)) >= \
        psnr(img, denoise(noisy, "median", 3)) - 1.0


@pytest.mark.parametrize("k", [0, 1, 2, 4, -3, 3.5, "3"])
def test_kernel_validation(k):
    img = make_sample("shapes", 64)
    with pytest.raises(ValueError):
        median_filter(img, k)
    with pytest.raises(ValueError):
        morph_open_close(img, k)


def test_unknown_method_rejected():
    with pytest.raises(ValueError):
        denoise(make_sample("shapes", 64), "gaussian", 3)


def test_non_2d_image_rejected():
    with pytest.raises(ValueError):
        median_filter(np.zeros((8, 8, 3), dtype=np.uint8), 3)
    with pytest.raises(ValueError):
        add_noise(np.zeros((0, 0), dtype=np.uint8), 0.1)


# --- metrics ----------------------------------------------------------------

def test_metrics_identical():
    img = make_sample("rings", 128)
    assert psnr(img, img) == math.inf
    assert abs(ssim(img, img) - 1.0) < 1e-9
    assert restored_percent(img, img, img) is None


def test_psnr_known_value():
    a = np.zeros((16, 16), dtype=np.uint8)
    b = np.full((16, 16), 255, dtype=np.uint8)
    assert psnr(a, b) == pytest.approx(0.0, abs=1e-9)


def test_ssim_bounds_and_symmetry():
    img = make_sample("shapes", 128)
    noisy = add_noise(img, 0.1, 4)
    value = ssim(img, noisy)
    assert -1.0 <= value <= 1.0
    assert value == pytest.approx(ssim(noisy, img), abs=1e-12)


def test_metric_shape_mismatch_rejected():
    a = make_sample("shapes", 64)
    b = make_sample("shapes", 32)
    for fn in (psnr, ssim):
        with pytest.raises(ValueError):
            fn(a, b)
    with pytest.raises(ValueError):
        restored_percent(a, a, b)


def test_restored_percent_full_and_none():
    img = make_sample("rings", 128)
    noisy = add_noise(img, 0.1, 9)
    assert restored_percent(img, noisy, img) == pytest.approx(100.0)
    assert restored_percent(img, noisy, noisy) < 50.0


# --- samples / IO -----------------------------------------------------------

def test_samples():
    for k in ("shapes", "rings", "checker"):
        s = make_sample(k, 128)
        assert s.shape == (128, 128) and s.dtype == np.uint8


def test_sample_validation():
    with pytest.raises(ValueError):
        make_sample("photo", 128)
    with pytest.raises(ValueError):
        make_sample("shapes", 8)


def test_png_bytes_roundtrip():
    img = make_sample("checker", 64)
    data = png_bytes(img)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    back = np.asarray(Image.open(io.BytesIO(data)))
    assert np.array_equal(back, img)


def test_to_gray_converts_colour_and_caps_size():
    colour = Image.new("RGB", (2000, 1000), (255, 0, 0))
    gray = to_gray(colour, max_side=1200)
    assert gray.ndim == 2 and max(gray.shape) == 1200
    with pytest.raises(TypeError):
        to_gray("not an image")
