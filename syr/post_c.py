#!/usr/bin/env python3
"""Збирає кадри Blender у 1080x1920 30 fps: апскейл, титри розділів, великі субтитри по слову з виділенням
ключових слів, підписи-факти, затемнення, фінальне питання; кольорокорекція, зерно, віньєтка, звук.

    python3 syr/post_c.py syr/out/frames syr/voice/words.json syr/out/mix.wav syr/cheese-30-days.mp4 [--preview 300,900]
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
TOTAL = 2130
RENDERED = 2010
BOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
if not Path(BOLD).exists():
    BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
YEL = (255, 206, 40)
ORANGE = (255, 140, 40)
WHITE = (255, 255, 255)
KEY = {"cheese", "half", "kilogram", "thirty", "days", "protein", "fat", "calories", "salt", "bloating", "constipation",
       "lactose", "fiber", "weight", "gaining", "blood", "pressure", "water", "retention", "everyone", "cottage",
       "cheddar", "everything", "grams", "five", "hundred", "high-sodium", "digestive", "massive", "calorie",
       "body", "burn", "try", "interesting", "type"}

_fonts = {}


def font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def clean(w):
    return re.sub(r"[^\w'-]", "", w).lower()


def chunks(words):
    """Групи по 2–3 слова; новий рядок після розділових знаків."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) == 3 or w["w"][-1] in ".,?!" or (len(cur) == 2 and len(w["w"]) > 8):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def text_c(d, xy, s, f, fill, stroke=8, anchor="mm", shadow=True):
    if shadow:
        d.text((xy[0], xy[1] + 6), s, font=f, fill=(0, 0, 0, 150), anchor=anchor, stroke_width=stroke,
               stroke_fill=(0, 0, 0, 150))
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def pop(t, t0, dur=0.18):
    """1.15 → 1.0 «удар» масштабу після появи."""
    k = (t - t0) / dur
    if k < 0:
        return 0.0
    if k > 1:
        return 1.0
    return 1.0 + 0.18 * (1 - k) * (1 - k) if k > 0.3 else 0.6 + k * 1.8


def sub_layer(t, groups):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    g = None
    for gr in groups:
        if gr[0]["s"] - 0.05 <= t < gr[-1]["e"] + 0.12:
            g = gr
    if not g:
        return lay
    f = font(BOLD, 84)
    parts = [w["w"].upper().strip() for w in g]
    widths = [d.textlength(p, font=f) + 44 for p in parts]
    total = sum(widths) - 44
    lines = [list(range(len(g)))]
    if total > W - 120:
        lines = [list(range(len(g) - 1)), [len(g) - 1]]
    y0 = int(H * 0.64) - (len(lines) - 1) * 55
    for li, idx in enumerate(lines):
        lw = sum(widths[i] for i in idx) - 44
        x = (W - lw) / 2
        for i in idx:
            w = g[i]
            active = w["s"] - 0.03 <= t < w["e"] + 0.05
            col = YEL if clean(w["w"]) in KEY else WHITE
            if active and col == WHITE:
                col = (255, 255, 255)
            sc = pop(t, w["s"]) if active else 1.0
            fz = font(BOLD, int(84 * (1.08 if active else 1.0) * max(0.9, min(1.15, sc))))
            cx = x + (widths[i] - 44) / 2
            a = 255 if t >= w["s"] - 0.03 else 110
            text_c(d, (cx, y0 + li * 110), parts[i], fz, (*col, a), stroke=9)
            x += widths[i]
    return lay


def title_big(d, t, t0, t1, lines, col=WHITE, y=H * 0.42, size=150):
    if not (t0 <= t < t1):
        return
    k = pop(t, t0, 0.25)
    a = int(255 * min(1, (t1 - t) / 0.2))
    for i, (s, c) in enumerate(lines):
        f = font(BOLD, int(size * k))
        text_c(d, (W / 2, y + i * size * 1.05), s, f, (*c, a), stroke=10)


def tag(d, t, t0, t1, s, y=170):
    if not (t0 <= t < t1):
        return
    k = ease((t - t0) / 0.3)
    a = int(255 * k * min(1, (t1 - t) / 0.25))
    f = font(BOLD, 54)
    tw = d.textlength(s, font=f)
    x0 = W / 2 - tw / 2 - 34
    d.rounded_rectangle((x0, y - 46, W / 2 + tw / 2 + 34, y + 46), radius=46, fill=(255, 206, 40, int(a * 0.95)))
    d.text((W / 2, y), s, font=f, fill=(15, 15, 15, a), anchor="mm")


def caption(d, t, t0, t1, s, xy, size=52, col=WHITE):
    if not (t0 <= t < t1):
        return
    k = ease((t - t0) / 0.25)
    a = int(255 * k * min(1, (t1 - t) / 0.2))
    f = font(BOLD, size)
    text_c(d, (xy[0], xy[1] + (1 - k) * 20), s, f, (*col, a), stroke=7)


def overlay(t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    tag(d, t, 8.25, 18.5, "WEEK 1")
    tag(d, t, 18.65, 28.9, "WEEK 2")
    tag(d, t, 29.05, 42.2, "WEEK 3")
    tag(d, t, 42.35, 56.6, "DAY 30")
    title_big(d, t, 16.5, 18.6, [("500 GRAMS", YEL), ("EVERY DAY", WHITE)], y=H * 0.36)
    caption(d, t, 26.4, 29.0, "LOW FIBER", (W / 2, H * 0.145), 60, ORANGE)
    caption(d, t, 26.8, 29.0, "HIGH FIBER", (W / 2, H * 0.92), 64, (120, 230, 120))
    caption(d, t, 29.4, 32.0, "500 g of cheddar", (W / 2, H * 0.27), 56)
    caption(d, t, 29.8, 32.0, "≈ 2,000 kcal", (W / 2, H * 0.32), 80, ORANGE)
    caption(d, t, 32.3, 36.1, "IF CALORIES IN", (W / 2, H * 0.22), 64)
    caption(d, t, 32.6, 36.1, "> CALORIES OUT", (W / 2, H * 0.27), 64, YEL)
    caption(d, t, 36.3, 39.0, "SODIUM", (W / 2, H * 0.25), 70, YEL)
    caption(d, t, 39.1, 42.3, "BLOOD PRESSURE ↑", (W / 2, H * 0.24), 70, (255, 90, 80))
    caption(d, t, 39.8, 42.3, "WATER RETENTION", (W / 2, H * 0.29), 56, (120, 200, 255))
    caption(d, t, 48.6, 52.3, "WEIGHT", (W * 0.2, H * 0.17), 46, ORANGE)
    caption(d, t, 48.6, 52.3, "GAIN", (W * 0.2, H * 0.2), 46, ORANGE)
    caption(d, t, 50.0, 52.3, "DIGESTIVE", (W * 0.5, H * 0.17), 46, (255, 110, 100))
    caption(d, t, 50.0, 52.3, "ISSUES", (W * 0.5, H * 0.2), 46, (255, 110, 100))
    caption(d, t, 51.4, 52.3, "NO MAJOR", (W * 0.8, H * 0.17), 46, (120, 240, 150))
    caption(d, t, 51.4, 52.3, "CHANGE", (W * 0.8, H * 0.2), 46, (120, 240, 150))
    caption(d, t, 59.6, 62.0, "COTTAGE CHEESE", (W / 2, H * 0.17), 66)
    caption(d, t, 59.9, 62.0, "500 g ≈ 400–500 kcal", (W / 2, H * 0.215), 52, (150, 230, 255))
    caption(d, t, 62.1, 64.5, "CHEDDAR", (W / 2, H * 0.17), 66)
    caption(d, t, 62.4, 64.5, "500 g ≈ 2,000 kcal", (W / 2, H * 0.215), 52, ORANGE)
    title_big(d, t, 67.05, 71.0, [("WOULD YOU", WHITE), ("TRY IT?", YEL)], y=H * 0.45, size=140)
    return lay


def brightness(t):
    """Затемнення: кінець «дня 30» у чорне, перед фінальним питанням — у чорне."""
    if 55.4 <= t < 56.9:
        return 1 - ease((t - 55.4) / 1.5)
    if 56.9 <= t < 57.4:
        return ease((t - 56.9) / 0.5)
    if 66.2 <= t < 67.0:
        return 1 - ease((t - 66.2) / 0.8)
    if t >= 67.0:
        return 0.0
    return 1.0


def main():
    frames, words_p, audio, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
    preview = None
    if "--preview" in sys.argv:
        preview = [int(x) for x in sys.argv[sys.argv.index("--preview") + 1].split(",")]
    words = json.load(open(words_p))
    groups = chunks(words)
    black = Image.new("RGB", (W, H), (0, 0, 0))
    last = None

    def frame(i):
        nonlocal last
        t = i / FPS
        p = frames / f"f_{i:04d}.png"
        if i < RENDERED and p.exists():
            im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
            last = im
        elif i < RENDERED and last is not None:
            im = last
        else:
            im = black.copy()
        b = brightness(t)
        if b < 1:
            im = Image.blend(black, im, b)
        im = im.convert("RGBA")
        im.alpha_composite(overlay(t))
        if t < 67.0:
            im.alpha_composite(sub_layer(t, groups))
        return im.convert("RGB")

    if preview:
        for i in preview:
            frame(i).save(Path(out).with_name(f"prev_{i:04d}.png"))
        return
    vf = ("colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.02,eq=contrast=1.05:saturation=1.1,"
          "noise=alls=4:allf=t,vignette=angle=0.5")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", audio, "-map", "0:v", "-map", "1:a", "-vf", vf, "-c:v", "libx264", "-preset", "medium",
           "-crf", "21", "-tune", "film", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(TOTAL):
        pr.stdin.write(frame(i).tobytes())
    pr.stdin.close()
    pr.wait()
    print("Готово:", out)


if __name__ == "__main__":
    main()
