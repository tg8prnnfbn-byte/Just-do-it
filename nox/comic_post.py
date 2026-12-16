"""Пост-обробка під мальовану ілюстрацію: фон-градієнт з «лампою», контраст/насиченість, теплий тон, зерно паперу, віньєтка.
    kokoro-venv/bin/python nox/comic_post.py in.png out.png [preset]
"""
import sys, numpy as np
from PIL import Image, ImageEnhance, ImageFilter
PRESETS = {"lab": ((0.95, 0.45, 0.12), (0.03, 0.10, 0.12)), "night": ((0.35, 0.2, 0.5), (0.02, 0.03, 0.08))}


def comic(fg, preset="lab", seed=1):
    fg = fg.convert("RGBA"); W, H = fg.size
    a, b = [np.array(c) for c in PRESETS[preset]]
    yy, xx = np.mgrid[0:H, 0:W] / max(W, H)
    cx, cy = 0.62 * W / max(W, H), 0.28 * H / max(W, H)
    r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    glow = np.clip(1 - r / 0.75, 0, 1) ** 1.6
    # «намальовані» смуги світла
    bands = (np.floor(glow * 5) / 5)[..., None]
    bg = b + (a - b) * bands * 0.85
    bgi = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")
    im = Image.alpha_composite(bgi, fg).convert("RGB")
    im = ImageEnhance.Contrast(im).enhance(1.15); im = ImageEnhance.Color(im).enhance(1.25)
    x = np.asarray(im).astype(np.float32) / 255
    x = x * np.array([1.04, 1.0, 0.94])                     # теплий тон
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 0.018, (H, W, 1)).astype(np.float32)
    g = np.asarray(Image.fromarray(((g[..., 0] + 0.5) * 255).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.4))) / 255 - 0.5
    x = x + g[..., None] * 0.6
    v = 1 - 0.35 * np.clip((np.sqrt((np.mgrid[0:H, 0:W][1] / W - 0.5) ** 2 + (np.mgrid[0:H, 0:W][0] / H - 0.5) ** 2) - 0.3) / 0.45, 0, 1)
    x = x * v[..., None]
    return Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8))


if __name__ == "__main__":
    comic(Image.open(sys.argv[1]), sys.argv[3] if len(sys.argv) > 3 else "lab").save(sys.argv[2])
