"""Salt & pepper denoising core.

Pure numpy + Pillow, CPU-light, no OpenCV. All functions work on 2-D
grayscale ``uint8`` arrays. Colour uploads are converted to grayscale by
:func:`to_gray` (disclosed in the UI) because salt & pepper noise and the
median/morphology filters here are defined per single channel.

Honesty rule: PSNR/SSIM are only meaningful against a known original.
The app therefore shows them only for synthetic (seeded) noise.
"""
from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image, ImageDraw, ImageOps

__version__ = "2.1.0"
__all__ = [
    "to_gray", "add_noise", "median_filter", "morph_open_close", "denoise",
    "psnr", "ssim", "restored_percent", "make_sample", "png_bytes",
]

MAX_DENSITY = 0.9
SAMPLE_KINDS = ("shapes", "rings", "checker")
METHODS = ("median", "morph", "hybrid")


def _check_image(image, name="image"):
    """Validate a 2-D grayscale array; return it unchanged."""
    arr = np.asarray(image)
    if arr.ndim != 2:
        raise ValueError(f"{name} must be a 2-D grayscale array, got shape {arr.shape}")
    if arr.size == 0:
        raise ValueError(f"{name} must not be empty")
    return arr


def _check_pair(a, b):
    a, b = _check_image(a, "first image"), _check_image(b, "second image")
    if a.shape != b.shape:
        raise ValueError(f"image shapes must match, got {a.shape} and {b.shape}")
    return a, b


def _check_kernel(k):
    if not isinstance(k, (int, np.integer)) or isinstance(k, bool):
        raise ValueError("kernel size must be an odd integer >= 3")
    if k < 3 or k % 2 == 0:
        raise ValueError("kernel size must be an odd integer >= 3")
    return int(k)


def to_gray(img: Image.Image, max_side=1200) -> np.ndarray:
    """Convert a PIL image to a grayscale array, capped at ``max_side`` px.

    EXIF orientation is applied first so phone photos are not sideways.
    Colour information is discarded; the UI tells the user this.
    """
    if not isinstance(img, Image.Image):
        raise TypeError("to_gray expects a PIL Image")
    if max_side < 16:
        raise ValueError("max_side must be at least 16")
    img = ImageOps.exif_transpose(img).convert("L")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    return np.asarray(img, dtype=np.uint8)


def add_noise(image, density, seed=42):
    """Return a copy corrupted by salt & pepper noise.

    ``density`` is the fraction of pixels corrupted (0..0.9), half set to
    white (salt, 255) and half to black (pepper, 0). Seeded, so the same
    seed always produces the same noisy image.
    """
    image = _check_image(image)
    if not 0 <= density <= MAX_DENSITY:
        raise ValueError(f"density must be between 0 and {MAX_DENSITY}")
    rng = np.random.default_rng(int(seed))
    r = rng.random(image.shape)
    out = image.copy()
    out[r < density / 2] = 255
    out[(r >= density / 2) & (r < density)] = 0
    return out


def _windows(image, k):
    pad = k // 2
    p = np.pad(image, pad, mode="edge")
    s = p.strides
    return np.lib.stride_tricks.as_strided(
        p, shape=(image.shape[0], image.shape[1], k, k),
        strides=(s[0], s[1], s[0], s[1]))


def median_filter(image, k=3):
    """Replace each pixel with the median of its k x k neighbourhood.

    Best all-round choice for salt & pepper: isolated black/white specks
    are outvoted by their neighbours while edges mostly survive.
    """
    image, k = _check_image(image), _check_kernel(k)
    return np.median(_windows(image, k).reshape(*image.shape, k * k), axis=2).astype(np.uint8)


def _erode(image, k):
    return _windows(image, k).reshape(*image.shape, k * k).min(axis=2).astype(np.uint8)


def _dilate(image, k):
    return _windows(image, k).reshape(*image.shape, k * k).max(axis=2).astype(np.uint8)


def morph_open_close(image, k=3):
    """Morphological opening then closing with a k x k structuring element.

    Opening removes bright specks, closing removes dark specks. Strong on
    flat areas, but can soften thin lines and small details.
    """
    image, k = _check_image(image), _check_kernel(k)
    opened = _dilate(_erode(image, k), k)      # removes salt specks
    return _erode(_dilate(opened, k), k)        # removes pepper specks


def denoise(image, method="median", k=3):
    """Clean ``image`` with ``method`` in {"median", "morph", "hybrid"}.

    Hybrid runs median first, then morphology: strongest cleanup, slight
    extra smoothing. Larger kernels clean heavier noise but blur detail.
    """
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}; choose one of {METHODS}")
    if method == "median":
        return median_filter(image, k)
    if method == "morph":
        return morph_open_close(image, k)
    return morph_open_close(median_filter(image, k), k)


def psnr(a, b):
    """Peak signal-to-noise ratio in dB against a known original.

    Higher is closer to the original; roughly, >30 dB looks very close and
    <20 dB is visibly different. Identical images return ``inf`` (the UI
    shows "perfect", never an invented number).
    """
    a, b = _check_pair(a, b)
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return math.inf if mse == 0 else float(10 * math.log10(255.0 ** 2 / mse))


def _box(x, k=11):
    pad = k // 2
    p = np.pad(x, pad, mode="edge")
    c = p.cumsum(0).cumsum(1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def ssim(a, b):
    """Structural similarity (11x11 window), 1.0 = identical structure.

    Values near 1 mean shapes/edges survived; below ~0.8 the damage is
    usually obvious. Only meaningful against a known original.
    """
    a, b = _check_pair(a, b)
    a, b = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = _box(a), _box(b)
    va, vb = _box(a * a) - ma * ma, _box(b * b) - mb * mb
    cov = _box(a * b) - ma * mb
    return float((((2 * ma * mb + c1) * (2 * cov + c2)) /
                  ((ma * ma + mb * mb + c1) * (va + vb + c2))).mean())


def restored_percent(original, noisy, cleaned, tol=12):
    """% of corrupted pixels brought back within ``tol`` grey levels.

    Returns ``None`` when nothing was corrupted (nothing to restore).
    """
    original, noisy = _check_pair(original, noisy)
    _, cleaned = _check_pair(original, cleaned)
    bad = noisy != original
    if not bad.any():
        return None
    err = np.abs(cleaned.astype(np.int16) - original.astype(np.int16))
    return float((err[bad] <= tol).mean() * 100)


def make_sample(kind="shapes", size=512):
    """Generated sample images so the app works with zero uploads."""
    if kind not in SAMPLE_KINDS:
        raise ValueError(f"unknown sample {kind!r}; choose one of {SAMPLE_KINDS}")
    if size < 32:
        raise ValueError("sample size must be at least 32")
    img = Image.new("L", (size, size), 200)
    d = ImageDraw.Draw(img)
    if kind == "shapes":
        for y in range(size):
            d.line([(0, y), (size, y)], fill=int(90 + 120 * y / size))
        d.ellipse([70, 70, 300, 300], fill=240, outline=30, width=6)
        d.rectangle([280, 260, 460, 450], fill=60, outline=245, width=6)
        d.polygon([(90, 450), (210, 300), (330, 450)], fill=150, outline=20)
        d.ellipse([150, 150, 220, 220], fill=40)
    elif kind == "rings":
        for r in range(250, 10, -28):
            v = 240 if (r // 28) % 2 else 50
            d.ellipse([size // 2 - r, size // 2 - r, size // 2 + r, size // 2 + r], fill=v)
    else:  # checker
        n = 8
        s = size // n
        for i in range(n):
            for j in range(n):
                d.rectangle([i * s, j * s, (i + 1) * s, (j + 1) * s],
                            fill=235 if (i + j) % 2 else 35)
        d.ellipse([size // 2 - 90, size // 2 - 90, size // 2 + 90, size // 2 + 90],
                  fill=140, outline=255, width=5)
    return np.asarray(img, dtype=np.uint8)


def png_bytes(image) -> bytes:
    """Encode a grayscale array as PNG bytes for display/download."""
    image = _check_image(image)
    buf = io.BytesIO()
    Image.fromarray(image.astype(np.uint8)).save(buf, format="PNG")
    return buf.getvalue()
