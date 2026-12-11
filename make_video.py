#!/usr/bin/env python3
"""Astral Age — pilot video generator.

Makes a 30-second vertical (1080x1920) 80s New Age space-magic fantasy video
from original, procedurally drawn artwork: no borrowed footage, art, music or
characters. Every frame is drawn with Pillow from a fixed seed; the soundtrack
is synthesised with numpy. Output: video.mp4 + keyframes.jpg (the judge sheet).

Run:  python3 make_video.py
Needs: ffmpeg + ffprobe on PATH, Pillow, numpy.
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 24
SCENES = 6
SCENE_LEN = 5.5
XFADE = 0.5
DUR = SCENES * SCENE_LEN - (SCENES - 1) * XFADE  # 30.5 s
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ---------------------------------------------------------------- helpers
def vgrad(w, h, stops):
    """Vertical gradient; stops = [(pos0..1, (r,g,b)), ...]."""
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for c in range(3):
        xs = [s[0] for s in stops]
        vs = [s[1][c] for s in stops]
        arr[:, :, c] = np.interp(ys, xs, vs)[:, None]
    return Image.fromarray(arr, "RGB")


def screen(base, layer):
    """Screen-blend layer (RGB) over base."""
    b = np.asarray(base).astype(np.float32)
    l = np.asarray(layer.convert("RGB")).astype(np.float32)
    out = 255 - (255 - b) * (255 - l) / 255.0
    return Image.fromarray(out.astype(np.uint8), "RGB")


def soft_glow(img, draw_fn, blur=24, color=(255, 255, 255)):
    """Draw bright shapes on a layer, blur, screen-blend back."""
    layer = Image.new("RGB", img.size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    draw_fn(d)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return screen(img, layer)


def starfield(img, seed, n=420, top=0, bottom=None, bright=1.0):
    rnd = random.Random(seed)
    bottom = bottom or img.height
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x = rnd.uniform(0, W)
        y = rnd.uniform(top, bottom)
        r = rnd.choice([0.8, 1.0, 1.2, 1.6, 2.2, 2.8])
        a = int(rnd.uniform(90, 255) * bright)
        warm = rnd.random() < 0.25
        col = (255, 230, 200, a) if warm else (220, 235, 255, a)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r >= 2.2:  # sparkle cross on the brightest stars
            d.line([x - r * 3, y, x + r * 3, y], fill=col[:3] + (a // 2,), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=col[:3] + (a // 2,), width=1)
    return img


def nebula(img, seed, blobs):
    """blobs: list of (x, y, rx, ry, color, alpha). Soft screen-blended clouds."""
    layer = Image.new("RGB", (W // 4, H // 4), (0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    rnd = random.Random(seed)
    for (x, y, rx, ry, col, a) in blobs:
        d.ellipse([x - rx, y - ry, x + rx, y + ry],
                  fill=col + (a,))
    layer = layer.filter(ImageFilter.GaussianBlur(18)).resize((W, H))
    return screen(img, layer)


def dunes(img, base_y, amp, color, seed=0, phase=0.0):
    d = ImageDraw.Draw(img)
    pts = [(0, H), (0, base_y)]
    for x in range(0, W + 40, 40):
        y = base_y + amp * math.sin(x / 260.0 + phase)
        pts.append((x, y))
    pts += [(W, H)]
    d.polygon(pts, fill=color)
    return img


def planet(img, cx, cy, r, c1, c2, ring=True):
    """Banded planet with a ring (back half, disc, front arc)."""
    d = ImageDraw.Draw(img, "RGBA")
    if ring:
        d.ellipse([cx - r * 1.9, cy - r * 0.32, cx + r * 1.9, cy + r * 0.32],
                  outline=(255, 220, 180, 200), width=7)
        d.ellipse([cx - r * 1.7, cy - r * 0.26, cx + r * 1.7, cy + r * 0.26],
                  outline=(200, 160, 255, 130), width=3)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c1)
    # bands clipped to the disc
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    band = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    rnd = random.Random(7)
    for i in range(7):
        y0 = cy - r + i * (2 * r / 7) + rnd.uniform(-6, 6)
        bd.rectangle([cx - r, y0, cx + r, y0 + rnd.uniform(8, 22)],
                     fill=c2 + (rnd.randint(60, 120),))
    img.paste(Image.composite(band, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask),
              (0, 0), Image.composite(band, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask))
    if ring:
        d.arc([cx - r * 1.9, cy - r * 0.32, cx + r * 1.9, cy + r * 0.32],
              start=8, end=172, fill=(255, 225, 190, 220), width=7)
    # terminator shading
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r * 0.55, cy - r, cx + r, cy + r], fill=(0, 0, 10, 70))
    img.paste(Image.composite(sh, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask),
              (0, 0), Image.composite(sh, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask))
    return img


def traveller(img, cx, base_y, s=1.0, rim=(255, 190, 220), staff=True, raise_arm=False):
    """Original hooded traveller silhouette with rim light and a glowing staff orb."""
    d = ImageDraw.Draw(img, "RGBA")
    u = 100 * s  # unit
    # cloak: wide hooded robe, hem flaring to the ground
    cloak = [(cx - 0.52 * u, base_y),
             (cx - 0.34 * u, base_y - 1.55 * u),
             (cx - 0.30 * u, base_y - 2.05 * u),
             (cx - 0.16 * u, base_y - 2.28 * u),
             (cx + 0.16 * u, base_y - 2.28 * u),
             (cx + 0.30 * u, base_y - 2.05 * u),
             (cx + 0.34 * u, base_y - 1.55 * u),
             (cx + 0.52 * u, base_y)]
    # rim light: same cloak shifted a touch toward the light, drawn first
    rim_cloak = [(x + 5, y) for (x, y) in cloak]
    d.polygon(rim_cloak, fill=rim + (255,))
    d.polygon(cloak, fill=(8, 6, 18, 255))
    # hood: pointed hood over the head
    hood = [(cx - 0.20 * u, base_y - 2.22 * u),
            (cx - 0.05 * u, base_y - 2.62 * u),
            (cx + 0.02 * u, base_y - 2.44 * u),
            (cx + 0.20 * u, base_y - 2.22 * u),
            (cx + 0.10 * u, base_y - 2.05 * u),
            (cx - 0.10 * u, base_y - 2.05 * u)]
    d.polygon([(x + 4, y) for (x, y) in hood], fill=rim + (255,))
    d.polygon(hood, fill=(8, 6, 18, 255))
    # face shadow with two faint starlit eyes
    d.ellipse([cx - 0.09 * u, base_y - 2.30 * u, cx + 0.09 * u, base_y - 2.12 * u],
              fill=(2, 2, 8, 255))
    d.ellipse([cx - 0.045 * u, base_y - 2.24 * u, cx - 0.015 * u, base_y - 2.21 * u],
              fill=(190, 230, 255, 255))
    d.ellipse([cx + 0.015 * u, base_y - 2.24 * u, cx + 0.045 * u, base_y - 2.21 * u],
              fill=(190, 230, 255, 255))
    if staff:
        sx = cx + 0.42 * u
        top_y = base_y - (2.9 * u if raise_arm else 2.45 * u)
        d.line([sx, base_y, sx, top_y], fill=(20, 14, 34, 255), width=max(4, int(6 * s)))
        # glowing orb
        img2 = soft_glow(img, lambda dd: dd.ellipse(
            [sx - 0.14 * u, top_y - 0.14 * u, sx + 0.14 * u, top_y + 0.14 * u],
            fill=(255, 240, 200)), blur=18)
        img.paste(img2, (0, 0))
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([sx - 0.09 * u, top_y - 0.09 * u, sx + 0.09 * u, top_y + 0.09 * u],
                  fill=(255, 246, 214, 255))
        if raise_arm:
            d.line([cx + 0.28 * u, base_y - 1.9 * u, sx - 0.05 * u, top_y + 0.25 * u],
                   fill=(8, 6, 18, 255), width=max(5, int(9 * s)))
    return img


def gradient_text(img, text, font, cx, y, top_col, bot_col, glow_col=None):
    """Chrome-gradient title text, optionally glowing."""
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    bbox = md.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = cx - tw // 2
    md.text((x, y), text, font=font, fill=255)
    bx0, by0, bx1, by1 = mask.getbbox()
    grad = np.zeros((img.height, img.width, 3), dtype=np.uint8)
    for c in range(3):
        col = np.linspace(top_col[c], bot_col[c], by1 - by0)
        grad[by0:by1, :, c] = col[:, None]
    gimg = Image.fromarray(grad, "RGB")
    if glow_col is not None:
        glow = Image.new("RGB", img.size, (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.text((x, y), text, font=font, fill=glow_col)
        glow = glow.filter(ImageFilter.GaussianBlur(14))
        img.paste(screen(img, glow), (0, 0))
    img.paste(gimg, (0, 0), mask)
    return img, (x, y, tw, th)


def letterspaced(img, text, font, cx, y, fill, spacing=10):
    d = ImageDraw.Draw(img, "RGBA")
    widths = [d.textlength(ch, font=font) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = cx - total / 2
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=font, fill=fill)
        x += w + spacing
    return img


# ---------------------------------------------------------------- scenes
def scene1():
    img = vgrad(W, H, [(0, (10, 4, 32)), (0.45, (48, 16, 88)),
                        (0.75, (120, 40, 110)), (1, (30, 8, 50))])
    img = nebula(img, 11, [(270, 300, 150, 90, (255, 90, 160), 60),
                            (800, 500, 170, 100, (80, 220, 220), 55),
                            (540, 200, 200, 90, (150, 90, 255), 50)])
    img = starfield(img, 101, 520)
    img = planet(img, 800, 330, 150, (232, 190, 150), (180, 120, 160))
    img = soft_glow(img, lambda d: d.ellipse([760, 290, 840, 370], fill=(255, 220, 180)), blur=30)
    img = dunes(img, 1500, 46, (24, 10, 44), phase=0.6)
    img = dunes(img, 1620, 40, (16, 7, 32), phase=2.2)
    img = traveller(img, 400, 1560, s=1.25)
    f = ImageFont.truetype(FONT_BOLD, 104)
    img, _ = gradient_text(img, "ASTRAL AGE", f, W // 2, 620,
                           (255, 244, 200), (255, 120, 200), glow_col=(255, 90, 180))
    f2 = ImageFont.truetype(FONT_REG, 44)
    img = letterspaced(img, "A  N E W  A G E  B E G I N S", f2, W // 2, 830,
                       (230, 220, 255, 255), spacing=8)
    return img


def scene2():
    img = vgrad(W, H, [(0, (6, 20, 44)), (0.5, (16, 70, 90)),
                        (0.8, (90, 40, 110)), (1, (20, 8, 40))])
    # aurora bands
    for (y0, col, a) in [(420, (80, 255, 200), 46), (560, (120, 220, 255), 40),
                         (700, (255, 120, 220), 34)]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        pts = [(0, y0 + 60)] + [(x, y0 + 46 * math.sin(x / 180.0 + y0)) for x in range(0, W + 60, 60)] + [(W, y0 + 60), (W, y0 + 190), (0, y0 + 190)]
        ld.polygon(pts, fill=col + (a,))
        layer = layer.filter(ImageFilter.GaussianBlur(26))
        img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    img = starfield(img, 202, 480)
    img = soft_glow(img, lambda d: d.line([180, 300, 520, 520], fill=(255, 255, 255), width=4), blur=12)
    d = ImageDraw.Draw(img, "RGBA")
    d.line([180, 300, 520, 520], fill=(255, 255, 255, 230), width=3)
    d.ellipse([495, 495, 525, 525], fill=(255, 255, 255, 255))
    img = dunes(img, 1480, 52, (14, 26, 44), phase=1.4)
    img = dunes(img, 1640, 44, (10, 16, 32), phase=3.1)
    # glowing star-crystals scattered on the dunes
    d = ImageDraw.Draw(img, "RGBA")
    rnd = random.Random(5)
    for _ in range(14):
        x = rnd.uniform(60, W - 60)
        y = rnd.uniform(1500, 1850)
        r = rnd.uniform(4, 9)
        d.polygon([(x, y - r), (x + r * 0.5, y), (x, y + r), (x - r * 0.5, y)],
                  fill=(140, 240, 255, 220))
    img = traveller(img, 540, 1620, s=1.1, rim=(150, 240, 255))
    return img


def scene3():
    img = vgrad(W, H, [(0, (14, 4, 40)), (0.5, (60, 18, 100)),
                        (0.85, (140, 50, 120)), (1, (26, 8, 44))])
    img = nebula(img, 33, [(540, 350, 220, 110, (200, 90, 255), 60),
                            (200, 700, 150, 90, (90, 200, 255), 45)])
    img = starfield(img, 303, 460)
    # portal ring behind the crystal
    img = soft_glow(img, lambda d: d.ellipse([330, 420, 750, 1140], outline=(190, 140, 255), width=14), blur=22)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([330, 420, 750, 1140], outline=(230, 200, 255, 255), width=6)
    # rune ticks around the ring
    for k in range(24):
        a = k * math.pi / 12
        x0 = 540 + 208 * math.cos(a)
        y0 = 780 + 358 * math.sin(a)
        x1 = 540 + 228 * math.cos(a)
        y1 = 780 + 378 * math.sin(a)
        d.line([x0, y0, x1, y1], fill=(200, 170, 255, 220), width=4)
    # crystal monolith: faceted, glowing
    crys = [(540, 560), (660, 900), (620, 1320), (540, 1480), (460, 1320), (420, 900)]
    d.polygon(crys, fill=(120, 60, 200, 255))
    d.polygon([(540, 560), (660, 900), (540, 1480), (540, 900)], fill=(190, 120, 255, 255))
    d.polygon([(540, 560), (420, 900), (540, 1480), (540, 900)], fill=(90, 40, 160, 255))
    d.line([540, 560, 540, 1480], fill=(240, 210, 255, 255), width=4)
    d.line([420, 900, 660, 900], fill=(220, 180, 255, 200), width=3)
    img = soft_glow(img, lambda dd: dd.polygon(crys, fill=(170, 110, 255)), blur=30)
    img = dunes(img, 1560, 40, (18, 8, 38), phase=0.9)
    img = traveller(img, 300, 1620, s=0.85, rim=(200, 160, 255))
    return img


def scene4():
    img = vgrad(W, H, [(0, (8, 6, 40)), (0.45, (70, 30, 120)),
                        (0.8, (150, 60, 130)), (1, (24, 8, 46))])
    img = nebula(img, 44, [(800, 300, 180, 100, (255, 150, 90), 50),
                            (250, 450, 160, 90, (120, 140, 255), 55)])
    img = starfield(img, 404, 560)
    # constellation phoenix: connected bright stars in a rising-bird shape
    pts = [(180, 620), (300, 500), (430, 560), (540, 380), (650, 540),
           (780, 470), (900, 600), (700, 660), (540, 620), (380, 680)]
    d = ImageDraw.Draw(img, "RGBA")
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d.line([x0, y0, x1, y1], fill=(255, 220, 160, 170), width=3)
    for (x, y) in pts:
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 240, 200, 255))
        d.ellipse([x - 14, y - 14, x + 14, y + 14], outline=(255, 220, 160, 160), width=2)
    # beam from the raised staff
    img = soft_glow(img, lambda dd: dd.polygon(
        [(520, 1500), (560, 1500), (640, 300), (600, 300)], fill=(255, 240, 190)), blur=26)
    img = dunes(img, 1540, 44, (20, 9, 42), phase=1.9)
    img = traveller(img, 540, 1600, s=1.15, rim=(255, 220, 170), raise_arm=True)
    return img


def scene5():
    img = vgrad(W, H, [(0, (30, 6, 60)), (0.5, (110, 30, 140)),
                        (0.85, (200, 80, 120)), (1, (40, 10, 50))])
    img = starfield(img, 505, 380)
    # swirling vortex: concentric arcs in violet and gold
    cx, cy = 540, 880
    d = ImageDraw.Draw(img, "RGBA")
    for r in range(620, 80, -46):
        col = (200, 120, 255) if (r // 46) % 2 == 0 else (255, 190, 90)
        d.arc([cx - r, cy - r * 0.86, cx + r, cy + r * 0.86],
              start=200 + r // 4, end=200 + r // 4 + 300, fill=col + (200,), width=16)
    img = soft_glow(img, lambda dd: dd.ellipse([cx - 200, cy - 170, cx + 200, cy + 170],
                                               fill=(255, 220, 160)), blur=40)
    img = soft_glow(img, lambda dd: dd.ellipse([cx - 90, cy - 76, cx + 90, cy + 76],
                                               fill=(255, 255, 255)), blur=24)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx - 70, cy - 60, cx + 70, cy + 60], fill=(255, 250, 235, 255))
    # light rays
    for k in range(12):
        a = k * math.pi / 6
        d.line([cx + 90 * math.cos(a), cy + 78 * math.sin(a),
                cx + 420 * math.cos(a), cy + 360 * math.sin(a)],
               fill=(255, 220, 150, 60), width=10)
    img = dunes(img, 1620, 40, (22, 8, 44), phase=2.6)
    img = traveller(img, 300, 1680, s=0.9, rim=(255, 210, 140))
    return img


def scene6():
    img = vgrad(W, H, [(0, (24, 8, 60)), (0.4, (120, 50, 130)),
                        (0.62, (235, 120, 90)), (0.78, (250, 170, 110)),
                        (1, (40, 12, 50))])
    img = nebula(img, 66, [(250, 300, 190, 100, (255, 140, 120), 55),
                            (850, 420, 170, 90, (255, 190, 120), 50)])
    img = starfield(img, 606, 300, top=0, bottom=900)
    img = planet(img, 810, 420, 130, (240, 200, 160), (190, 130, 170))
    img = dunes(img, 1500, 46, (30, 12, 48), phase=0.3)
    img = dunes(img, 1630, 40, (20, 8, 36), phase=2.8)
    img = traveller(img, 540, 1580, s=1.25, rim=(255, 190, 140))
    f = ImageFont.truetype(FONT_BOLD, 96)
    img, _ = gradient_text(img, "ASTRAL AGE", f, W // 2, 560,
                           (255, 246, 210), (255, 140, 120), glow_col=(255, 150, 90))
    f2 = ImageFont.truetype(FONT_REG, 42)
    img = letterspaced(img, "T H E  S T A R S  R E M E M B E R", f2, W // 2, 760,
                       (255, 235, 220, 255), spacing=7)
    return img


SCENE_FNS = [scene1, scene2, scene3, scene4, scene5, scene6]


# ---------------------------------------------------------------- audio
def make_audio(path, dur=DUR, sr=44100):
    """Original New Age pad + pentatonic arpeggio, synthesised, no samples."""
    t = np.arange(int(dur * sr)) / sr
    chords = [  # (root Hz, chord tones) one per 7.625 s
        (110.0, [1.0, 1.5, 1.7818, 2.0, 2.3784]),   # Am9
        (87.31, [1.0, 1.2599, 1.4983, 1.7818, 2.0]),  # Fmaj7
        (130.81, [1.0, 1.2599, 1.4983, 1.8877, 2.0]),  # Cmaj7
        (98.0, [1.0, 1.2599, 1.4983, 1.7818, 2.3784]),  # Gadd9
    ]
    seg = dur / len(chords)
    pad = np.zeros_like(t)
    for i, (root, ratios) in enumerate(chords):
        m = (t >= i * seg) & (t < (i + 1) * seg)
        tt = t - i * seg
        env = np.minimum(1, tt / 1.5) * np.minimum(1, np.maximum(0, (seg - tt) / 1.5))
        env = np.where(m, env, 0)
        for j, r in enumerate(ratios):
            f = root * r
            pad += env * (0.10 / (j + 1)) * np.sin(2 * np.pi * f * t)
            pad += env * (0.03 / (j + 1)) * np.sin(2 * np.pi * f * 1.003 * t)
    # pentatonic arpeggio plucks, one every 0.475 s
    scale = [220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33]
    arp = np.zeros_like(t)
    step = 0.475
    pat = [0, 2, 4, 7, 5, 3, 1, 4, 6, 4, 2, 0, 3, 5, 7, 5]
    for k, idx in enumerate(pat * 5):
        t0 = k * step
        if t0 > dur - 1:
            break
        f = scale[idx]
        m = t >= t0
        tt = np.where(m, t - t0, 0)
        arp += np.where(m, 0.16 * np.exp(-tt * 2.2) * np.sin(2 * np.pi * f * tt), 0)
    # slow shimmer: high sine cluster, gentle LFO
    shim = 0.02 * np.sin(2 * np.pi * 880 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t))
    shim += 0.012 * np.sin(2 * np.pi * 1320 * t + 1.3) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t))
    mix = pad + arp + shim
    mix *= np.minimum(1, t / 0.8) * np.minimum(1, np.maximum(0, (dur - t) / 1.2))
    mix /= np.max(np.abs(mix)) * 1.15  # peak ~ -1.2 dB
    stereo = np.stack([mix, mix], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- build
def run(cmd, **kw):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def main():
    out = HERE
    os.makedirs(os.path.join(out, "scenes"), exist_ok=True)
    for i, fn in enumerate(SCENE_FNS):
        p = os.path.join(out, "scenes", f"scene{i}.png")
        fn().save(p)
        print("scene", i, "->", p)
    audio = os.path.join(out, "audio.wav")
    make_audio(audio)
    print("audio ->", audio)

    # Per-scene slow zoom (zoompan), then 0.5 s crossfades, then audio.
    inputs, filt = [], []
    for i in range(SCENES):
        inputs += ["-loop", "1", "-t", str(SCENE_LEN),
                   "-i", os.path.join(out, "scenes", f"scene{i}.png")]
    for i in range(SCENES):
        filt.append(
            f"[{i}:v]zoompan=z='min(zoom+0.0009,1.09)':d={int(SCENE_LEN * FPS)}"
            f":s={W}x{H}:fps={FPS},format=yuv420p[v{i}]")
    cur = "v0"
    off = SCENE_LEN
    for i in range(1, SCENES):
        filt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={XFADE}:offset={off - XFADE}[x{i}]")
        cur = f"x{i}"
        off += SCENE_LEN - XFADE
    filt.append(f"[{cur}]format=yuv420p[vout]")
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + [
        "-i", audio,
        "-filter_complex", ";".join(filt),
        "-map", "[vout]", "-map", f"{SCENES}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k",
        "-t", str(DUR), "-movflags", "+faststart",
        os.path.join(out, "video.mp4")]
    run(cmd)

    # Keyframes sheet with the kit's exact commands.
    os.chdir(out)
    d = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", "video.mp4"]).decode().strip()
    print("duration:", d)
    for i in range(8):
        t = (i + 0.5) * float(d) / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", "video.mp4",
             "-frames:v", "1", "-vf",
             "scale=248:441:force_original_aspect_ratio=decrease,"
             "pad=248:441:(ow-iw)/2:(oh-ih)/2:black", f"still-{i}.png"])
    run(["ffmpeg", "-v", "error", "-y", "-i", "still-%d.png",
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
         "-q:v", "3", "keyframes.jpg"])
    for i in range(8):
        os.remove(f"still-{i}.png")
    print("keyframes.jpg:",
          os.path.getsize("keyframes.jpg"), "bytes;",
          subprocess.check_output(
              ["ffprobe", "-v", "error", "-select_streams", "v:0",
               "-show_entries", "stream=width,height", "-of", "csv=p=0",
               "keyframes.jpg"]).decode().strip())
    print("video.mp4:", os.path.getsize("video.mp4"), "bytes")
    print("DONE")


if __name__ == "__main__":
    main()
