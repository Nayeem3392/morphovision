"""MorphoVision - salt & pepper noise removal. Run: streamlit run app.py

Professional polish pass: accessible before/after slider (pointer +
keyboard + ARIA), upload validation, plain-language explanations, and
honest metrics (PSNR/SSIM only when a true original is known).
Images are processed in grayscale; the UI discloses this.
"""
import base64
import io
import math

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, UnidentifiedImageError

from denoise import (add_noise, denoise, make_sample, png_bytes, psnr,
                     restored_percent, ssim, to_gray)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024      # 15 MB
MIN_SIDE, MAX_SIDE = 16, 8000            # accepted upload dimensions
ALLOWED_FORMATS = {"JPEG", "PNG"}

st.set_page_config(page_title="MorphoVision", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=Space+Grotesk:wght@400;600;700&display=swap');
.stApp{background:radial-gradient(900px 500px at 85% -10%,#3b0764,transparent),#070312;color:#f5f3ff;font-family:'Space Grotesk',sans-serif}
#MainMenu,footer{display:none}
.hero{padding:28px;border:2px solid #a3e635;border-radius:24px;background:linear-gradient(135deg,#1e1b4b,#581c87);box-shadow:0 0 40px rgba(163,230,53,.25)}
.hero h1{font-family:'Archivo Black',sans-serif;font-size:clamp(2.2rem,6vw,4.5rem);line-height:.95;margin:0;text-transform:uppercase}
.hero p{font-size:1.1rem;max-width:42rem}
.sticker{display:inline-block;padding:6px 14px;border-radius:999px;border:2px solid #a3e635;background:#a3e635;color:#111827;font-weight:700;transform:rotate(-2deg);margin:4px}
.marquee{overflow:hidden;white-space:nowrap;border:2px solid #a3e635;border-radius:12px;background:#22d3ee;color:#111827;font-weight:700;padding:8px;margin:16px 0}
.card{border:2px solid #a3e635;border-radius:18px;padding:18px;background:#150a2e;box-shadow:0 0 40px rgba(163,230,53,.25);text-align:center}
.card b{font-size:2rem;display:block}
.stButton>button,.stDownloadButton>button{border:2px solid #a3e635!important;border-radius:999px!important;font-weight:700!important;background:#a3e635!important;color:#111827!important}
:focus-visible{outline:3px solid #22d3ee!important;outline-offset:3px!important}
@media (prefers-reduced-motion: reduce){
  *,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}
  .sticker{transform:none}
}
</style>""", unsafe_allow_html=True)

st.markdown("""<div class="hero"><span class="sticker">NEON LAB // v2.1</span>
<h1>Noise in.<br>Clean out.</h1><p>Salt and pepper noise, deleted. Drag the slider, crank the noise, watch median and morphology fight for your pixels.</p>
<span class="sticker">before / after slider</span><span class="sticker">honest PSNR + SSIM</span><span class="sticker">download PNG</span></div>
<div class="marquee" aria-hidden="true">SALT ✦ PEPPER ✦ GONE ✦ PSNR ✦ SSIM ✦ DRAG THE SLIDER ✦ SALT ✦ PEPPER ✦ GONE ✦ PSNR ✦ SSIM ✦ DRAG THE SLIDER ✦ SALT ✦ PEPPER ✦ GONE ✦ PSNR ✦ SSIM ✦ DRAG THE SLIDER ✦ </div>""", unsafe_allow_html=True)

with st.sidebar:
    st.header("Controls")
    source = st.radio("Image source", ["Generated sample", "Upload my image"])
    sample = st.selectbox("Sample", ["shapes", "rings", "checker"],
                          disabled=source != "Generated sample")
    uploaded = st.file_uploader("Upload JPG/PNG (max 15 MB)",
                                type=["jpg", "jpeg", "png"],
                                disabled=source != "Upload my image")
    mode = st.radio("Mode", ["Add noise, then clean it (metrics vs original)",
                             "Clean my already-noisy photo (no ground truth)"])
    density = st.slider("Noise level", 0, 40, 8, 1, format="%d%%",
                        help="Share of pixels turned black or white.") / 100
    seed = st.number_input("Noise seed", 0, 99999, 42,
                           help="Same seed = same noise pattern, every time.")
    method = st.selectbox(
        "Filter", ["median", "morph", "hybrid"],
        format_func=lambda m: {"median": "Median (best all-round)",
                               "morph": "Morphological open-close",
                               "hybrid": "Hybrid median + morphology"}[m],
        help="Median is the safest default. Hybrid cleans hardest.")
    k = st.slider("Kernel size", 3, 9, 3, 2,
                  help="Bigger kernel = stronger cleanup, more blur. "
                       "Start at 3; raise it for heavy noise.")
    st.caption("Note: images are converted to **grayscale** for cleaning "
               "(salt & pepper filters work per channel). Colour is not kept.")


def load_upload(file):
    """Validate an uploaded file; return grayscale array or stop with a
    friendly error. Never trusts the file extension alone."""
    if file.size > MAX_UPLOAD_BYTES:
        st.error(f"That file is {file.size / 1e6:.1f} MB. Please upload an "
                 "image under 15 MB.")
        st.stop()
    raw = file.getvalue()
    try:
        probe = Image.open(io.BytesIO(raw))
        probe.verify()                       # catches truncated/corrupt files
        img = Image.open(io.BytesIO(raw))    # reopen after verify()
        img.load()
    except (UnidentifiedImageError, OSError, ValueError):
        st.error("That file could not be read as an image. Please upload a "
                 "valid JPG or PNG.")
        st.stop()
    if img.format not in ALLOWED_FORMATS:
        st.error(f"Unsupported image type ({img.format or 'unknown'}). "
                 "Please upload a JPG or PNG.")
        st.stop()
    w, h = img.size
    if min(w, h) < MIN_SIDE:
        st.error(f"That image is only {w}x{h}px. Please upload one at "
                 f"least {MIN_SIDE}x{MIN_SIDE}px.")
        st.stop()
    if max(w, h) > MAX_SIDE:
        st.error(f"That image is {w}x{h}px, larger than the {MAX_SIDE}px "
                 "limit. Please resize it first.")
        st.stop()
    return to_gray(img)


if source == "Generated sample":
    original = make_sample(sample)
elif uploaded:
    original = load_upload(uploaded)
else:
    st.info("Upload an image in the sidebar, or switch to a generated sample.")
    st.stop()

synthetic = mode.startswith("Add noise")
noisy = add_noise(original, density, int(seed)) if synthetic else original
cleaned = denoise(noisy, method, k)


def uri(img):
    return "data:image/png;base64," + base64.b64encode(png_bytes(img)).decode()


h, w = noisy.shape
height = int(min(640, max(300, 900 * h / w)))
# Accessible comparison slider: pointer drag, touch, and full keyboard
# control (arrows = 2%, Shift+arrows / Page keys = 10%, Home/End = ends).
slider = """
<style>
body{margin:0;font-family:sans-serif}
#w{position:relative;max-width:900px;margin:auto;aspect-ratio:__W__/__H__;
   overflow:hidden;border-radius:18px;border:__SLIDERBORDER__;cursor:ew-resize;touch-action:none}
#w:focus-visible{outline:3px solid #22d3ee;outline-offset:3px}
img{position:absolute;inset:0;width:100%;height:100%}
#top{clip-path:inset(0 50% 0 0)}
#bar{position:absolute;top:0;bottom:0;left:50%;width:4px;background:#a3e635;transform:translateX(-2px)}
#knob{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);
      background:#a3e635;color:#111827;border:2px solid #a3e635;
      border-radius:999px;padding:4px 10px;font-weight:700;user-select:none}
.tag{position:absolute;top:12px;background:#000a;color:#fff;padding:4px 12px;
     border-radius:999px;font-weight:700}
@media (prefers-reduced-motion: reduce){*{transition:none!important;animation:none!important}}
</style>
<div id="w" role="slider" tabindex="0"
     aria-label="Before and after comparison. Use left and right arrow keys to reveal the cleaned image."
     aria-valuemin="0" aria-valuemax="100" aria-valuenow="50"
     aria-valuetext="50 percent noisy, 50 percent cleaned">
<img src="__CLEAN__" alt="Cleaned image">
<img id="top" src="__NOISY__" alt="Noisy image">
<span class="tag" style="left:12px" aria-hidden="true">NOISY</span>
<span class="tag" style="right:12px" aria-hidden="true">CLEAN</span>
<div id="bar" aria-hidden="true"></div><div id="knob" aria-hidden="true">&lt; &gt;</div></div>
<script>
const w=document.getElementById('w'),t=document.getElementById('top'),
      b=document.getElementById('bar'),kn=document.getElementById('knob');
let d=false,x=50;
function set(v){x=Math.max(0,Math.min(100,v));
  t.style.clipPath='inset(0 '+(100-x)+'% 0 0)';
  b.style.left=x+'%';kn.style.left=x+'%';
  w.setAttribute('aria-valuenow',Math.round(x));
  w.setAttribute('aria-valuetext',Math.round(x)+' percent noisy, '+Math.round(100-x)+' percent cleaned');}
function p(e){const r=w.getBoundingClientRect();set((e.clientX-r.left)/r.width*100);}
w.addEventListener('pointerdown',e=>{d=true;w.setPointerCapture(e.pointerId);p(e);});
w.addEventListener('pointermove',e=>{if(d)p(e);});
w.addEventListener('pointerup',()=>d=false);
w.addEventListener('pointercancel',()=>d=false);
w.addEventListener('keydown',e=>{
  const step=e.shiftKey?10:2;let used=true;
  if(e.key==='ArrowLeft'||e.key==='ArrowDown')set(x-step);
  else if(e.key==='ArrowRight'||e.key==='ArrowUp')set(x+step);
  else if(e.key==='PageDown')set(x-10);
  else if(e.key==='PageUp')set(x+10);
  else if(e.key==='Home')set(0);
  else if(e.key==='End')set(100);
  else used=false;
  if(used)e.preventDefault();});
set(50);
</script>"""
slider = (slider.replace("__W__", str(w)).replace("__H__", str(h))
          .replace("__SLIDERBORDER__", "2px solid #a3e635")
          .replace("__CLEAN__", uri(cleaned)).replace("__NOISY__", uri(noisy)))
components.html(slider, height=height + 10)
st.caption("Drag the slider, or click it and use ← → arrow keys "
           "(Shift = bigger steps, Home/End = full noisy/clean). "
           "Left = noisy, right = cleaned. Processing is grayscale.")

c1, c2, c3 = st.columns(3)
c1.image(original, caption="Original" if synthetic else "Your photo (grayscale)",
         use_container_width=True)
c2.image(noisy, caption=f"Noisy ({density * 100:.0f}%)" if synthetic else "Input",
         use_container_width=True)
c3.image(cleaned, caption=f"Cleaned - {method} {k}x{k}", use_container_width=True)

if synthetic:
    p_n, p_c = psnr(original, noisy), psnr(original, cleaned)
    s_n, s_c = ssim(original, noisy), ssim(original, cleaned)
    rest = restored_percent(original, noisy, cleaned)
    fmt = lambda v: "perfect" if math.isinf(v) else f"{v:.2f} dB"
    cols = st.columns(4)
    for col, val, lab in zip(
            cols,
            [fmt(p_c), f"{s_c:.3f}",
             "n/a" if rest is None else f"{rest:.1f}%",
             f"{density * 100:.0f}%"],
            [f"PSNR (noisy was {fmt(p_n)})", f"SSIM (noisy was {s_n:.3f})",
             "Corrupted pixels restored", "Noise added"]):
        col.markdown(f'<div class="card"><b>{val}</b>{lab}</div>',
                     unsafe_allow_html=True)
    st.caption("Honest metrics: measured against the true original, because "
               "the noise here is synthetic and seeded. Higher = closer to "
               "the original.")
else:
    st.warning("No PSNR/SSIM shown: your photo has no ground-truth original, "
               "so a score would be invented. Judge by the slider.")

with st.expander("What do these filters and scores mean? (plain language)"):
    st.markdown("""
- **Salt & pepper noise** = random pixels flipped to pure white (salt) or
  pure black (pepper), like TV static specks.
- **Median filter** replaces each pixel with the middle value of its
  neighbours. Specks get outvoted; edges mostly survive. Best default.
- **Morphological open-close** erases bright specks, then dark specks.
  Great on flat areas, can soften thin lines.
- **Hybrid** does median, then morphology. Strongest cleanup, a little
  extra smoothing.
- **Kernel size** is the neighbourhood size (3x3, 5x5...). Bigger cleans
  heavier noise but blurs fine detail.
- **PSNR** (dB) measures pixel error vs the original. Higher is better:
  above ~30 dB looks very close, below ~20 dB is visibly different.
- **SSIM** (0-1) measures whether shapes and edges survived. Near 1 is
  nearly identical; below ~0.8 damage is usually obvious.
- **Corrupted pixels restored** = share of flipped pixels brought back
  close to their original value.
- Scores need a known original, so they appear only in synthetic-noise
  mode. Your own photo gets no invented score.
- Everything is processed in **grayscale**; colour is converted away.
""")

d1, d2 = st.columns(2)
d1.download_button("Download cleaned PNG", png_bytes(cleaned), "cleaned.png",
                   "image/png", use_container_width=True)
d2.download_button("Download noisy PNG", png_bytes(noisy), "noisy.png",
                   "image/png", use_container_width=True)
st.markdown("---\nMorphoVision v2.1 - numpy + Streamlit, CPU-light. No OpenCV needed.")
