#!/usr/bin/env python3
"""Звук для «500 g of cheese every day»: оброблений голос (глибше, щільніше, легка кімната), темна кінематографічна
музика з пульсом, свуші на склейках, удари на титрах, бурчання шлунка, бульбашки, серцебиття, краплі, біп вагів.
Музика пригинається під голос. Підсумок −14 LUFS.

    python3 syr/sound_c.py syr/voice/voice.wav syr/out/mix.wav
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "navushnyky" / "audio"))
import dsp as D  # noqa: E402
import instruments as I  # noqa: E402

TOTAL = 71.0
N = D.ns(TOTAL)
R = D.rng(21)
CUTS = [0, 48, 96, 150, 246, 330, 417, 495, 558, 645, 726, 789, 870, 960, 1083, 1170, 1269, 1383, 1455, 1569, 1707,
        1785, 1860, 1935, 2010]
HITS = [0.05, 16.5, 18.6, 29.0, 42.3, 56.9, 67.0]          # титри / розділи


def m(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def voice(path):
    x, sr = D.read_wav(str(path))
    x = x[0]
    x = D.hp(x, 70)
    x = D.shelf(x, 160, 3.5, "low")
    x = D.peq(x, 3200, 2.0, 0.8)
    x = D.shelf(x, 9000, -2.0, "high")
    # проста компресія за RMS-обвідною
    env = np.sqrt(np.maximum(D.lp(x ** 2, 12), 0) + 1e-9)
    g = np.minimum(1.0, (env / 0.08) ** -0.45)
    x = x * g
    x = np.pad(x, (0, max(0, N - len(x))))[:N]
    wet = D.convolve_st(x, D.make_ir(0.45, 3, hf=1.6))
    return D.st(x) + wet * 0.12, np.sqrt(np.maximum(D.lp(x ** 2, 6), 0))


def music():
    buf = np.zeros((2, N))
    # дрон і пад (ре мінор → сі-бемоль → фа → до), кожні 8 с
    chords = [[50, 57, 62, 65], [46, 53, 58, 62], [53, 57, 60, 65], [48, 55, 60, 64]]
    t = 0.0
    k = 0
    while t < 66:
        D.place(buf, I.pad([m(n) for n in chords[k % 4]], 8.0, 0.18, R, att=1.5, rel=2.0, warm=700), t, 0.6)
        D.place(buf, D.st(np.sin(2 * np.pi * m(chords[k % 4][0] - 12) * D.tt(8.5)) * 0.18 *
                          np.minimum(1, D.tt(8.5) / 1.0) * np.minimum(1, (8.5 - D.tt(8.5)) / 1.5)), t)
        t += 8.0
        k += 1
    # пульс: приглушені удари 1/8 на 100 BPM, вимикаємо на «день 30» і перед фіналом
    q = 60 / 100 / 2
    for i, tt0 in enumerate(np.arange(0.0, 66.0, q)):
        if 52.3 < tt0 < 58.5:
            continue
        v = 0.5 if i % 2 == 0 else 0.25
        tk = D.tt(0.12)
        click = D.bp(R.standard_normal(len(tk)), 1800, 6000) * np.exp(-tk / 0.012) * v * 0.25
        D.place(buf, D.pan(click, 0.25 if i % 2 else -0.25), tt0)
        if i % 4 == 0:
            D.place(buf, D.st(I.timpani(m(38), 0.35, R, 0.6)), tt0, 0.5)
    return buf


def sfx():
    buf = np.zeros((2, N))

    def whoosh(t0, dur=0.5, vol=0.35, lo=500, hi=5000):
        tw = D.tt(dur)
        y = D.bp(R.standard_normal(len(tw)), lo, hi) * np.sin(np.pi * tw / dur) ** 3 * vol
        D.place(buf, D.widen(y, R), t0 - dur * 0.55)

    def boom(t0, vol=0.9):
        D.place(buf, D.st(I.timpani(m(26), 1.0, R, 3.0)), t0, vol)
        tb = D.tt(2.5)
        D.place(buf, D.st(D.lp(R.standard_normal(len(tb)), 160) * np.exp(-tb / 0.6) * 0.9), t0, vol)
        D.place(buf, D.st(I.brass(m(38), 1.4, 0.7, R, "soft")), t0, 0.25 * vol)

    def riser(t_end, dur=1.6, vol=0.3):
        tr = D.tt(dur)
        f = 300 + 3000 * (tr / dur) ** 2
        y = D.bp(R.standard_normal(len(tr)), 400, 7000) * (tr / dur) ** 2 * vol
        y += np.sin(2 * np.pi * np.cumsum(f) / D.SR) * 0.03 * (tr / dur)
        D.place(buf, D.widen(y, R), t_end - dur)

    for f in CUTS[1:-1]:
        whoosh(f / 30, 0.45, 0.22)
    for i, h in enumerate(HITS):
        if i:
            riser(h, 1.4, 0.22)
        boom(h, 0.9 if i in (0, 1, 6) else 0.65)
    # хапання шматка сиру (м'який «чвак»)
    ts = D.tt(0.25)
    D.place(buf, D.st(D.bp(R.standard_normal(len(ts)), 200, 1500) * np.exp(-ts / 0.05) * 0.5), 2.45)
    # шматочки падають у шлунок: глухі «плюх»
    for k in range(4):
        D.place(buf, D.st(D.modal(0.4, [(140, 1, 0.12), (230, 0.5, 0.08)], R) * 0.5), (150 + 10 + k * 16 + 40) / 30)
    for k in range(7):
        y = D.lp(R.standard_normal(D.ns(0.5)), 500) * np.exp(-D.tt(0.5) / 0.1) * 0.6
        D.place(buf, D.pan(y, R.uniform(-0.5, 0.5)), (246 + k * 9 + 22) / 30)
    # бурчання шлунка + бульбашки (s05, s09)
    for a, b in ((8.2, 11.0), (18.6, 21.6)):
        n = D.ns(b - a)
        g = D.bp(R.standard_normal(n), 60, 260) * (0.5 + 0.5 * D.smooth_noise(n, R, 3.0)) * 0.5
        D.place(buf, D.st(g * np.sin(np.pi * np.arange(n) / n)), a)
        for t0 in np.arange(a + 0.2, b, 0.23):
            tb = D.tt(0.08)
            f0 = R.uniform(300, 900)
            pop = np.sin(2 * np.pi * (f0 + 3000 * tb) * tb) * np.exp(-tb / 0.02) * 0.15
            D.place(buf, D.pan(pop, R.uniform(-0.6, 0.6)), t0 + R.uniform(0, 0.1))
    # кристали солі: дзвінкі «тінь»
    for t0 in np.arange(13.95, 16.4, 0.18):
        D.place(buf, D.pan(I.glock(m(R.integers(84, 96)), 0.2, R, 0.6), R.uniform(-0.7, 0.7)), t0, 0.35)
    # біп вагів
    tb = D.tt(0.12)
    D.place(buf, D.st(np.sin(2 * np.pi * 2400 * tb) * np.minimum(1, (0.12 - tb) * 50) * 0.18), 16.6)
    # серцебиття (судина + тиск), прискорюється
    t0, per = 36.1, 0.85
    while t0 < 42.3:
        for dt, v in ((0, 0.8), (0.18, 0.55)):
            D.place(buf, D.st(I.timpani(m(31), v, R, 0.5)), t0 + dt, 0.7)
        t0 += per
        per = max(0.62, per - 0.03)
    # краплі води
    for t0 in np.arange(39.2, 42.2, 0.37):
        td = D.tt(0.15)
        f0 = R.uniform(900, 1500)
        drop = np.sin(2 * np.pi * (f0 + 2500 * td) * td) * np.exp(-td / 0.03) * 0.12
        D.place(buf, D.pan(drop, R.uniform(-0.5, 0.5)), t0)
    # дзеркало → голограма: мерехтливий дзвін
    for i, n in enumerate((81, 86, 88, 93)):
        D.place(buf, D.pan(I.glock(m(n), 0.35, R, 1.8), -0.4 + i * 0.25), 46.3 + i * 0.12, 0.5)
    # три сценарії
    for t0 in (48.6, 50.0, 51.4):
        D.place(buf, D.st(I.timpani(m(33), 0.5, R, 1.0)), t0, 0.6)
    # фінальний світловий промінь
    whoosh(62.0, 1.2, 0.25, 300, 3000)
    return buf


def main():
    vpath, out = Path(sys.argv[1]), Path(sys.argv[2])
    v, venv = voice(vpath)
    v = D.norm_to(v, -16, "integrated")
    mus = D.norm_to(music(), -24, "integrated")
    fx = D.norm_to(sfx(), -22, "integrated")
    # пригинання музики під голос
    duck = 1.0 - 0.45 * np.clip(venv / (venv.max() * 0.25), 0, 1)
    duck = D.lp(duck, 4)
    mix = v + mus * duck[None, :] * D.dbg(1) + fx * D.dbg(1)
    # фінальна тиша з хвостом
    fade = np.ones(N)
    a = D.ns(69.5)
    fade[a:] = np.linspace(1, 0, N - a)
    mix *= fade[None, :]
    mix = D.norm_to(mix, -14, "integrated")
    mix = np.tanh(mix * 1.05) / 1.05
    D.write_wav(str(out), mix, bits=16)
    print(f"Звук: {out}  {D.integrated(mix):.1f} LUFS, пік {D.true_peak(mix):.1f} dBTP")


if __name__ == "__main__":
    main()
