import math, numpy as np
from denoise import add_noise, denoise, psnr, ssim, make_sample, restored_percent

def test_noise_density_approx():
    img = make_sample("shapes", 256)
    noisy = add_noise(img, 0.10, seed=1)
    frac = (noisy != img).mean()
    assert 0.07 < frac < 0.13

def test_noise_seeded_repeatable():
    img = make_sample("rings", 128)
    assert np.array_equal(add_noise(img, .1, 7), add_noise(img, .1, 7))

def test_median_improves_psnr_and_ssim():
    img = make_sample("shapes", 256); noisy = add_noise(img, 0.08, 3)
    clean = denoise(noisy, "median", 3)
    assert psnr(img, clean) > psnr(img, noisy)
    assert ssim(img, clean) > ssim(img, noisy)

def test_morph_and_hybrid_run():
    img = make_sample("checker", 128); noisy = add_noise(img, 0.05, 2)
    for m in ("morph", "hybrid"):
        out = denoise(noisy, m, 3); assert out.shape == img.shape and out.dtype == np.uint8

def test_metrics_identical():
    img = make_sample("rings", 128)
    assert psnr(img, img) == math.inf
    assert abs(ssim(img, img) - 1.0) < 1e-9
    assert restored_percent(img, img, img) is None

def test_samples():
    for k in ("shapes", "rings", "checker"):
        s = make_sample(k, 128); assert s.shape == (128, 128)
