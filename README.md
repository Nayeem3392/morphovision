# MorphoVision v2 - Neon Lab

Salt & pepper noise removal with a Gen Z frontend: before/after drag slider,
noise-level control (0-40%, seeded), median / morphological open-close / hybrid
filters, generated sample images, honest PSNR + SSIM, and PNG download.

Honest metrics: PSNR/SSIM are shown only when noise is synthetic (true original
known). For an already-noisy photo there is no ground truth, so no score is invented.

## Run in VS Code (Windows)

1. Clone/open this repo folder in VS Code.
2. Terminal: `py -m venv .venv` then `.venv\Scripts\Activate.ps1`
3. `pip install -r requirements.txt`
4. `streamlit run app.py`  
5. Open the local URL Streamlit prints (usually http://localhost:8501).

## Tests

`pip install pytest && python -m pytest -q`

Core is numpy + Pillow only (no OpenCV), so it runs light on any laptop.
