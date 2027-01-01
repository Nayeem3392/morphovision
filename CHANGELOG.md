# Changelog — MorphoVision

## v2.1.0 — Professional polish pass

- Accessible before/after slider: keyboard control (arrows, Shift+arrows,
  Page Up/Down, Home/End), ARIA slider role with live value text,
  visible focus ring, pointer capture, reduced-motion support.
- Upload validation: 15 MB cap, real format check (not just extension),
  corrupt/truncated file handling, dimension limits, EXIF orientation.
- Plain-language explainer for filters, kernel size, PSNR, SSIM, and
  restored-pixels percentage.
- Grayscale processing disclosed in the sidebar, slider caption, and docs.
- Core hardening: input validation (shape, kernel, density, method,
  sample kind/size), documented API, version constant.
- Expanded test suite: validation errors, metric known values, symmetry,
  PNG round-trip, grayscale conversion, speck removal.

## v2.0.0 — Neon Lab rebuild

- New Gen Z frontend: black-violet aurora, lime/cyan, chunky type,
  stickers, marquee, before/after drag slider.
- Fresh numpy + Pillow core (no OpenCV): seeded salt & pepper noise,
  median / morphological open-close / hybrid filters, generated samples.
- Honest PSNR/SSIM: synthetic-noise mode only, never invented for
  user photos. PNG downloads.

## v1 — Original

- `pk_antigravity.py`: original single-file app, kept as legacy reference.
