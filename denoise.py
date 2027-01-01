"""Salt & pepper denoising core. Numpy + Pillow only, CPU-light."""
from __future__ import annotations
import io, math
import numpy as np
from PIL import Image, ImageDraw

def to_gray(img: Image.Image, max_side=1200) -> np.ndarray:
    img = img.convert("L")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    return np.asarray(img, dtype=np.uint8)

def add_noise(image, density, seed=42):
    """density = fraction of pixels corrupted, half salt (255), half pepper (0)."""
    if not 0 <= density <= 0.9: raise ValueError("density must be 0..0.9")
    rng = np.random.default_rng(int(seed))
    r = rng.random(image.shape)
    out = image.copy()
    out[r < density/2] = 255
    out[(r >= density/2) & (r < density)] = 0
    return out

def _windows(image, k):
    pad = k//2
    p = np.pad(image, pad, mode="edge")
    s = p.strides
    return np.lib.stride_tricks.as_strided(p, shape=(image.shape[0], image.shape[1], k, k), strides=(s[0], s[1], s[0], s[1]))

def median_filter(image, k=3):
    if k % 2 == 0 or k < 3: raise ValueError("kernel must be odd and >=3")
    return np.median(_windows(image, k).reshape(*image.shape, k*k), axis=2).astype(np.uint8)

def _erode(image, k): return _windows(image, k).reshape(*image.shape, k*k).min(axis=2).astype(np.uint8)
def _dilate(image, k): return _windows(image, k).reshape(*image.shape, k*k).max(axis=2).astype(np.uint8)

def morph_open_close(image, k=3):
    if k % 2 == 0 or k < 3: raise ValueError("kernel must be odd and >=3")
    opened = _dilate(_erode(image, k), k)      # removes salt specks
    return _erode(_dilate(opened, k), k)        # removes pepper specks

def denoise(image, method="median", k=3):
    if method == "median": return median_filter(image, k)
    if method == "morph": return morph_open_close(image, k)
    if method == "hybrid": return morph_open_close(median_filter(image, k), k)
    raise ValueError(f"unknown method {method}")

def psnr(a, b):
    """dB vs ground truth. Identical images -> inf (shown as 'perfect', never a fake number)."""
    mse = np.mean((a.astype(np.float64)-b.astype(np.float64))**2)
    return math.inf if mse == 0 else float(10*math.log10(255.0**2/mse))

def _box(x, k=11):
    pad = k//2
    p = np.pad(x, pad, mode="edge")
    c = p.cumsum(0).cumsum(1)
    c = np.pad(c, ((1,0),(1,0)))
    return (c[k:,k:]-c[:-k,k:]-c[k:,:-k]+c[:-k,:-k])/(k*k)

def ssim(a, b):
    """Windowed SSIM (11x11 box window). 1.0 = identical structure."""
    a, b = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01*255)**2, (0.03*255)**2
    ma, mb = _box(a), _box(b)
    va, vb = _box(a*a)-ma*ma, _box(b*b)-mb*mb
    cov = _box(a*b)-ma*mb
    return float((((2*ma*mb+c1)*(2*cov+c2))/((ma*ma+mb*mb+c1)*(va+vb+c2))).mean())

def restored_percent(original, noisy, cleaned, tol=12):
    bad = noisy != original
    if not bad.any(): return None
    err = np.abs(cleaned.astype(np.int16)-original.astype(np.int16))
    return float((err[bad] <= tol).mean()*100)

def make_sample(kind="shapes", size=512):
    """Generated sample images so the app works with zero uploads."""
    img = Image.new("L", (size, size), 200); d = ImageDraw.Draw(img)
    if kind == "shapes":
        for y in range(size): d.line([(0,y),(size,y)], fill=int(90+120*y/size))
        d.ellipse([70,70,300,300], fill=240, outline=30, width=6)
        d.rectangle([280,260,460,450], fill=60, outline=245, width=6)
        d.polygon([(90,450),(210,300),(330,450)], fill=150, outline=20)
        d.ellipse([150,150,220,220], fill=40)
    elif kind == "rings":
        for r in range(250, 10, -28):
            v = 240 if (r//28) % 2 else 50
            d.ellipse([size//2-r, size//2-r, size//2+r, size//2+r], fill=v)
    elif kind == "checker":
        n = 8; s = size//n
        for i in range(n):
            for j in range(n):
                d.rectangle([i*s, j*s, (i+1)*s, (j+1)*s], fill=235 if (i+j)%2 else 35)
        d.ellipse([size//2-90, size//2-90, size//2+90, size//2+90], fill=140, outline=255, width=5)
    else: raise ValueError(kind)
    return np.asarray(img, dtype=np.uint8)

def png_bytes(image) -> bytes:
    buf = io.BytesIO(); Image.fromarray(image).save(buf, format="PNG"); return buf.getvalue()
