#!/usr/bin/env python3
"""THE HUMAN EXPERIMENT ep.1 — монтаж (на основі syr/post_c.py). Збирає кадри Blender у 1080x1920 30 fps: апскейл, титри розділів, великі субтитри по слову з виділенням
ключових слів, підписи-факти, затемнення, фінальне питання; кольорокорекція, зерно, віньєтка, звук.

    kokoro-venv/bin/python nox/ep01/post.py nox/ep01/out/frames nox/ep01/voice/words.json nox/ep01/out/mix.wav nox/ep01/dr-nox-ep01-cheese.mp4
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
TOTAL = 2070
RENDERED = 2070
CYAN = (110, 220, 245)
BOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
if not Path(BOLD).exists():
    BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
YEL = (255, 206, 40)
ORANGE = (255, 140, 40)
WHITE = (255, 255, 255)
KEY = {"cheese", "thirty", "days", "protein", "fat", "calories", "salt", "constipation", "lactose", "fiber", "weight",
       "blood", "pressure", "water", "cottage", "cheddar", "grams", "five", "hundred", "sodium", "twist", "experiment",
       "human", "body", "stomach", "heavy", "saturated", "lactose-sensitive", "gain", "wisely", "thousand"}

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


def small(d, t, t0, t1, s, y, size=28, col=(210, 220, 225)):
    if not (t0 <= t < t1):
        return
    a = int(200 * min(1, (t - t0) / 0.3) * min(1, (t1 - t) / 0.3))
    d.text((W / 2, y), s, font=font(SEMI, size), fill=(*col, a), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, a))


def overlay(t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    tag(d, t, 3.5, 8.1, "THE HUMAN EXPERIMENT")
    tag(d, t, 8.2, 18.4, "THE SUBJECT")
    tag(d, t, 18.45, 43.2, "INSIDE THE BODY")
    tag(d, t, 43.4, 57.4, "THE TWIST")
    tag(d, t, 57.5, 66.0, "THE VERDICT")
    title_big(d, t, 0.33, 3.45, [("500 g", YEL), ("EVERY DAY", WHITE), ("30 DAYS", WHITE)], y=H * 0.2, size=130)
    caption(d, t, 8.6, 13.3, "500 g CHEDDAR", (W / 2, H * 0.17), 62)
    caption(d, t, 9.1, 13.3, "≈ 2,000 kcal", (W / 2, H * 0.215), 84, ORANGE)
    caption(d, t, 13.5, 18.3, "~120 g PROTEIN", (W / 2, H * 0.17), 62, CYAN)
    caption(d, t, 15.6, 18.3, "~95 g SATURATED FAT", (W / 2, H * 0.215), 58, YEL)
    caption(d, t, 18.6, 21.9, "SLOWER STOMACH EMPTYING", (W / 2, H * 0.17), 50)
    caption(d, t, 22.2, 27.5, "FIBER: 0 g", (W / 2, H * 0.17), 74, ORANGE)
    caption(d, t, 28.0, 33.7, "SODIUM ≈ 3,300 mg", (W / 2, H * 0.17), 64, YEL)
    caption(d, t, 30.6, 33.7, "WHO: < 2,000 mg / day", (W / 2, H * 0.215), 52, CYAN)
    caption(d, t, 34.0, 38.1, "BLOOD PRESSURE ↑", (W / 2, H * 0.17), 66, (255, 90, 80))
    caption(d, t, 34.6, 38.1, "in salt-sensitive people", (W / 2, H * 0.21), 44)
    caption(d, t, 38.4, 42.8, "CALORIES IN > OUT", (W / 2, H * 0.17), 64)
    caption(d, t, 39.6, 42.8, "→ WEIGHT GAIN", (W / 2, H * 0.215), 64, ORANGE)
    caption(d, t, 45.0, 51.6, "LACTOSE in 500 g", (W / 2, H * 0.155), 56)
    caption(d, t, 45.6, 51.6, "CHEDDAR  ≈ 0.5 g", (W / 2, H * 0.2), 54, ORANGE)
    caption(d, t, 47.0, 51.6, "COTTAGE  ≈ 15 g", (W / 2, H * 0.24), 54, CYAN)
    caption(d, t, 51.9, 57.1, "COTTAGE 500 g ≈ 450 kcal", (W / 2, H * 0.17), 54, CYAN)
    caption(d, t, 52.5, 57.1, "CHEDDAR 500 g ≈ 2,000 kcal", (W / 2, H * 0.215), 54, ORANGE)
    small(d, t, 8.2, 57.1, "Approx. values · USDA FoodData Central · WHO", H * 0.965, 26)
    title_big(d, t, 66.1, 69.0, [("CHEDDAR", ORANGE), ("OR COTTAGE?", CYAN)], y=H * 0.4, size=120)
    small(d, t, 66.4, 69.0, "THE HUMAN EXPERIMENT  ·  not medical advice", H * 0.93, 30)
    return lay


def brightness(t):
    if t >= 66.0:
        return 1 - 0.55 * ease((t - 66.0) / 0.6)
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
        if 3.45 <= t < 66.1:
            im.alpha_composite(sub_layer(t, groups))
        return im.convert("RGB")

    if preview:
        for i in preview:
            frame(i).save(Path(out).with_name(f"prev_{i:04d}.png"))
        return
    vf = ("colorbalance=rs=0.02:bs=-0.02:rh=0.03:bh=-0.03,eq=contrast=1.08:saturation=1.15,"
          "noise=alls=5:allf=t,vignette=angle=0.45")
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
