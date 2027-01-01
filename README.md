# MorphoVision — Neon Lab

Salt & pepper noise removal with a neon Gen Z frontend. Drag the
before/after slider (or use arrow keys), crank the noise, and watch
median and morphology fight for your pixels.

![Stack](https://img.shields.io/badge/stack-Python%20%7C%20Streamlit%20%7C%20numpy-a3e635)
![Tests](https://img.shields.io/badge/tests-pytest-22d3ee)

## Features

- **Accessible before/after slider** — pointer, touch, and full keyboard
  control (arrows, Shift+arrows, Page Up/Down, Home/End) with ARIA slider
  semantics, visible focus, and reduced-motion support.
- **Three filters** — median, morphological open-close, and hybrid,
  with kernel size 3–9 and plain-language guidance.
- **Seeded synthetic noise** (0–40%) on generated samples or your upload,
  so experiments are repeatable.
- **Honest PSNR + SSIM** — shown only when a true original is known
  (synthetic noise). For your own already-noisy photo no score is
  invented; you judge by the slider.
- **Upload guards** — JPG/PNG only, 15 MB max, corrupt/truncated files
  rejected with a friendly message, EXIF orientation respected.
- **PNG download** of noisy and cleaned results.
- **CPU-light** — numpy + Pillow core, no OpenCV. Runs fine on integrated
  graphics laptops.

> **Grayscale note:** images are converted to grayscale for cleaning,
> because these filters work per channel. Colour is not preserved.

## How it works

Salt & pepper noise flips random pixels to pure white or black. A median
filter replaces each pixel with the middle value of its neighbours, so
specks get outvoted. Morphological opening/closing erases bright then
dark specks. The hybrid chains both. PSNR (dB, higher is better) and
SSIM (0–1, near 1 is nearly identical) are measured against the known
original in synthetic mode. The app explains all of this in plain
language under "What do these filters and scores mean?".

## Run in VS Code (Windows)

1. Clone/open this repo folder in VS Code.
2. Terminal: `py -m venv .venv` then `.venv\Scripts\Activate.ps1`
3. `pip install -r requirements.txt`
4. `streamlit run app.py`
5. Open the local URL Streamlit prints (usually http://localhost:8501).
   Hard-refresh with Ctrl+Shift+R after pulling updates.

## Tests

```powershell
pip install pytest
python -m pytest -q
```

## Project layout

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI (Neon Lab theme) |
| `denoise.py` | Denoising + metrics core (numpy/Pillow) |
| `test_denoise.py` | Core test suite |
| `pk_antigravity.py` | Legacy original app, kept for reference |
| `CHANGELOG.md` | Version history |

See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.
