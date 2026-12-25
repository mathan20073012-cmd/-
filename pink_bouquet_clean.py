#!/usr/bin/env python3
"""Pink Bouquet — Interactive 3D ASCII/Dot-Matrix Wrapped Gift Bouquet.
Install: pip install numpy pillow
Run:     python pink_bouquet_clean.py
Optional MP4 export (requires ffmpeg): python pink_bouquet_clean.py --export
"""

import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ===========================================================================
# CUSTOMIZE YOUR GIFT BOUQUET HERE — edit the values below, save, and run!
# ===========================================================================
RECIPIENT_NAME = "for you"                          # text on the hanging gift tag (lowercase, no colon)
OPENING_TEXT   = "Real flowers die. These don't."   # line shown at the top after zoom-out ("" to hide)
CLOSING_TEXT   = "Yours, forever."                  # line typed below the bow at the end ("" to hide)
ACCENT_THEME   = "pink"                             # color theme: "pink", "red", or "white"
# ===========================================================================

DURATION = 15.0
FPS = 30

THEMES = {
    "pink": {
        "shadow":   np.array([124.0, 6.0, 56.0], dtype=np.float32),
        "core":     np.array([255.0, 30.0, 112.0], dtype=np.float32),   # #FF1E70
        "mid":      np.array([255.0, 126.0, 179.0], dtype=np.float32),  # #FF7EB3
        "outer":    np.array([255.0, 209.0, 227.0], dtype=np.float32),  # #FFD1E3
        "aura":     np.array([255.0, 38.0, 126.0], dtype=np.float32),
        "rim":      np.array([[1.0, 0.22, 0.56]], dtype=np.float32),
        "petal_bg": np.array([1.00, 0.44, 0.70], dtype=np.float32),
        "wrap_hi":  np.array([248.0, 220.0, 214.0], dtype=np.float32),
        "wrap_lo":  np.array([192.0, 150.0, 150.0], dtype=np.float32),
        "heart":    (255, 42, 126),
        "text":     (255, 214, 232),
    },
    "red": {
        "shadow":   np.array([76.0, 4.0, 18.0], dtype=np.float32),
        "core":     np.array([216.0, 14.0, 46.0], dtype=np.float32),
        "mid":      np.array([244.0, 52.0, 84.0], dtype=np.float32),
        "outer":    np.array([255.0, 160.0, 182.0], dtype=np.float32),
        "aura":     np.array([228.0, 24.0, 62.0], dtype=np.float32),
        "rim":      np.array([[1.0, 0.24, 0.36]], dtype=np.float32),
        "petal_bg": np.array([1.00, 0.34, 0.46], dtype=np.float32),
        "wrap_hi":  np.array([244.0, 232.0, 218.0], dtype=np.float32),
        "wrap_lo":  np.array([186.0, 168.0, 152.0], dtype=np.float32),
        "heart":    (240, 38, 74),
        "text":     (252, 222, 226),
    },
    "white": {
        "shadow":   np.array([124.0, 114.0, 122.0], dtype=np.float32),
        "core":     np.array([224.0, 210.0, 218.0], dtype=np.float32),
        "mid":      np.array([246.0, 238.0, 242.0], dtype=np.float32),
        "outer":    np.array([255.0, 250.0, 252.0], dtype=np.float32),
        "aura":     np.array([236.0, 218.0, 230.0], dtype=np.float32),
        "rim":      np.array([[1.0, 0.94, 0.97]], dtype=np.float32),
        "petal_bg": np.array([0.92, 0.86, 0.90], dtype=np.float32),
        "wrap_hi":  np.array([236.0, 222.0, 214.0], dtype=np.float32),
        "wrap_lo":  np.array([178.0, 162.0, 156.0], dtype=np.float32),
        "heart":    (246, 224, 234),
        "text":     (248, 244, 246),
    },
}

THEME = THEMES.get(ACCENT_THEME.lower(), THEMES["pink"])
PETAL_SHADOW, PETAL_CORE, PETAL_MID, PETAL_OUTER = THEME["shadow"], THEME["core"], THEME["mid"], THEME["outer"]
AURA_RGB, RIM_TINT, PETAL_BG_TINT = THEME["aura"], THEME["rim"], THEME["petal_bg"]
WRAP_HI, WRAP_LO = THEME["wrap_hi"], THEME["wrap_lo"]

RIBBON_CREAM = np.array([255.0, 243.0, 232.0], dtype=np.float32)  # #FFF3E8
RIBBON_SHADE = np.array([188.0, 166.0, 156.0], dtype=np.float32)
STEM_DARK    = np.array([45.0, 90.0, 67.0], dtype=np.float32)     # #2D5A43
STEM_LIGHT   = np.array([76.0, 140.0, 104.0], dtype=np.float32)   # #4C8C68

TOKENS = list("abcdefghijklmnopqrstuvwxyz") + ["·", ":", "*"]
TOK_IDX = {tok: i for i, tok in enumerate(TOKENS)}
ALPHA_LEVELS = [0.18, 0.34, 0.52, 0.72, 0.88, 0.98]

KEY_LIGHT = np.array([-0.42, 0.64, 0.64], dtype=np.float32)
KEY_LIGHT /= np.linalg.norm(KEY_LIGHT)
FILL_LIGHT = np.array([0.66, 0.24, 0.71], dtype=np.float32)
FILL_LIGHT /= np.linalg.norm(FILL_LIGHT)
RIM_LIGHT = np.array([0.16, 0.74, -0.65], dtype=np.float32)
RIM_LIGHT /= np.linalg.norm(RIM_LIGHT)

BOUQUET_PIVOT = np.array([0.0, -210.0, 0.0], dtype=np.float32)
BOUQUET_BASE_TILT = -0.072
TAG_W, TAG_H = 148.0, 70.0

FLOWER_SPECS = [
    (0.0,    128.0, 118.0,  0.03, 0.68, 1.12, -10.0),  # Center macro hero
    (-114.0, 214.0,  52.0, -0.26, 0.56, 0.95, 3.05),   # Upper-Left
    (118.0,  210.0,  54.0,  0.28, 0.56, 0.96, 4.10),   # Upper-Right
    (-168.0,  86.0,  76.0, -0.36, 0.64, 0.92, 5.15),   # Mid-Left
    (170.0,   82.0,  74.0,  0.36, 0.64, 0.92, 6.20),   # Mid-Right
    (2.0,    270.0,   4.0, -0.03, 0.48, 0.90, 7.25),   # Top Crown
    (-2.0,    14.0, 144.0,  0.02, 0.72, 0.92, 8.25),   # Front Lower Tuck
]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def ease_out_cubic(t):
    t = np.clip(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t, s=0.55):
    t = np.clip(t, 0.0, 1.0)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float32)


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float32)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)


def stream_tokens(n, phrase, offset=0, dot_ratio=0.0, rng=None):
    clean = [ch for ch in phrase.lower() if ch in TOK_IDX]
    m = len(clean)
    ids = np.array([TOK_IDX[clean[(i + offset) % m]] for i in range(n)], dtype=np.int32)
    if rng is not None and dot_ratio > 0.0:
        dm = rng.random(n) < dot_ratio
        if np.any(dm):
            ids[dm] = rng.choice([TOK_IDX["·"], TOK_IDX[":"]], size=int(np.sum(dm)), p=[0.74, 0.26])
    return ids


def find_mono_font():
    for p in (
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/Monaco.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        if os.path.exists(p):
            return p
    return None


def find_bold_mono_font():
    for p, idx in (
        ("/System/Library/Fonts/Menlo.ttc", 1),
        ("C:/Windows/Fonts/consolab.ttf", 0),
        ("C:/Windows/Fonts/courbd.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 0),
    ):
        if os.path.exists(p):
            return p, idx
    return find_mono_font(), 0


def load_font(path, size, index=0):
    if path:
        try:
            return ImageFont.truetype(path, size, index=index)
        except Exception:
            pass
    return ImageFont.load_default()


def perspective_coeffs(dst_pts, src_pts):
    m, r = [], []
    for (xd, yd), (xs, ys) in zip(dst_pts, src_pts):
        m.append([xd, yd, 1.0, 0.0, 0.0, 0.0, -xs * xd, -xs * yd])
        r.append(xs)
        m.append([0.0, 0.0, 0.0, xd, yd, 1.0, -ys * xd, -ys * yd])
        r.append(ys)
    return np.linalg.solve(np.array(m, dtype=np.float64), np.array(r, dtype=np.float64)).tolist()


def apply_lighting(base_rgb, norms, emissive, ao, rim_tint=None, shimmer=0.0, velvet_wrap=0.36, sat_boost=1.0):
    nd_k = np.maximum(0.0, (np.sum(norms * KEY_LIGHT, axis=-1) + velvet_wrap) / (1.0 + velvet_wrap))
    nd_f = np.maximum(0.0, (np.sum(norms * FILL_LIGHT, axis=-1) + velvet_wrap) / (1.0 + velvet_wrap))
    rim = (np.clip(1.0 - np.abs(norms[:, 2]), 0.0, 1.0) ** 2.0) * np.maximum(0.18, np.sum(norms * RIM_LIGHT, axis=-1) + 0.44)
    if rim_tint is None:
        rim_tint = RIM_TINT
    shade = (0.30 + 0.78 * nd_k + 0.22 * nd_f) * ao + 0.28 * rim * ao + 0.30 * emissive + shimmer
    out = base_rgb * shade[:, None] + (rim * ao * 24.0)[:, None] * rim_tint
    if sat_boost > 1.0:
        luma = 0.299 * out[:, 0] + 0.587 * out[:, 1] + 0.114 * out[:, 2]
        out = np.maximum(luma[:, None] + (out - luma[:, None]) * sat_boost, 0.0)
    peak = np.maximum(np.max(out, axis=-1, keepdims=True), 255.0)
    return np.clip(out * (255.0 / peak), 0.0, 255.0)


def eval_petal(pet, open_u, grow_u, wind_phase):
    uu, vv, lt = pet["u"], pet["v"], pet["layer_t"]
    scallop = 0.040 * np.sin(vv * pet["rfreq"] * math.pi + pet["rphase"]) * (uu ** 1.6)
    s = uu * (1.0 - 0.15 * (np.abs(vv) ** 2.3) + scallop) * (0.24 + 0.76 * grow_u)
    tilt = pet["t_closed"] + (pet["t_open"] - pet["t_closed"]) * open_u
    rec = pet["recurve"] * (0.08 + 0.92 * (open_u ** 1.15))
    theta = pet["phi"] + vv * pet["tspan"] * (0.30 + 0.70 * (uu ** 0.44)) * (1.0 - 0.10 * (uu ** 3.0))
    L = pet["length"] * (0.28 + 0.72 * grow_u)
    cup = 0.32 * (1.0 - 0.30 * lt) * np.sin(uu * math.pi) * (1.0 - 0.35 * (vv ** 2))
    lip = (np.maximum(0.0, uu - 0.56) / 0.44) ** 2.1 * (0.58 + 0.62 * (vv ** 2))
    ruf = pet["ramp"] * L * (uu ** 1.6) * np.sin(pet["rfreq"] * vv + pet["rphase"] + wind_phase * 0.35)
    r = pet["r_base"] * (0.42 + 0.58 * grow_u) + L * (np.sin(tilt) * (s ** 1.05) + cup + rec * lip * 0.34) + ruf
    h = pet["y_lift"] * grow_u + L * (np.cos(tilt) * (s ** 0.88) - 0.28 * rec * (np.maximum(0.0, uu - 0.62) / 0.38) ** 2.1 * (0.56 + 0.64 * (vv ** 2))) + ruf * 0.30
    P = np.stack([r * np.cos(theta), h, r * np.sin(theta)], axis=-1)
    N = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-6
    ref = np.stack([np.cos(theta), np.full_like(theta, 0.56), np.sin(theta)], axis=-1)
    N = np.where(np.sum(N * ref, axis=-1, keepdims=True) < 0.0, -N, N)
    return P.reshape(-1, 3).astype(np.float32), N.reshape(-1, 3).astype(np.float32)


def draw_heart(draw, cx, cy, scale, rgba):
    pts = []
    for k in range(32):
        th = (k / 32.0) * 2.0 * math.pi
        hx = 16.0 * (math.sin(th) ** 3)
        hy = -(13.0 * math.cos(th) - 5.0 * math.cos(2.0 * th) - 2.0 * math.cos(3.0 * th) - math.cos(4.0 * th))
        pts.append((cx + hx * scale, cy + hy * scale))
    draw.polygon(pts, fill=rgba)


class BouquetScene:
    """Self-contained full-screen 3D ASCII/dot-matrix wrapped bouquet renderer."""

    def __init__(self, width=540, height=960, high_density=False, seed=42):
        self.W = width
        self.H = height
        self.CX = width * 0.5
        self.CY = height * 0.495
        self.CAM_Z = 980.0
        self.scale_k = min(width / 1080.0, height / 1380.0)
        self.FOCAL = 1085.0 * self.scale_k * 1.18
        self.font_sizes = [max(6, int(round(s * self.scale_k * 1.18))) for s in (7, 8, 9, 10, 11, 13, 15, 18, 22)]
        self.font_sizes = sorted(set(self.font_sizes))
        self.high_density = high_density

        rng = np.random.default_rng(seed)
        self.font_path = find_mono_font()
        self.bold_path, self.bold_idx = find_bold_mono_font()
        self.atlas, self.bg_atlas = self._build_atlas(self.bold_path, self.bold_idx)
        self.paper = self._gen_paper(rng)
        self.ribbon = self._gen_ribbon(rng)
        self.flowers = self._gen_flowers(rng)
        self.foliage = self._gen_foliage(rng)
        self.tag_tex = self._build_tag_tex()
        self.drifting = self._gen_drifting(rng)
        self.auras = self._build_auras()
        self.caption_font = self._fit_caption_font(OPENING_TEXT, CLOSING_TEXT, max(20, int(round(36 * self.scale_k))))

    def _fit_caption_font(self, text_a, text_b, base_size):
        max_w = self.W * 0.90
        size = base_size
        while size > 13:
            f = load_font(self.font_path, size)
            wa = f.getlength(text_a) + 1.4 * self.scale_k * max(0, len(text_a) - 1) if text_a else 0.0
            wb = f.getlength(text_b) + 1.6 * self.scale_k * max(0, len(text_b) - 1) + 32.0 * self.scale_k if text_b else 0.0
            if max(wa, wb) <= max_w:
                return f
            size -= 1
        return load_font(self.font_path, size)

    def _build_atlas(self, font_path, font_index):
        atlas, bg_atlas = {}, {}
        for si, fsize in enumerate(self.font_sizes):
            font = load_font(font_path, fsize, index=font_index)
            ddraw = ImageDraw.Draw(Image.new("L", (1, 1), 0))
            cw, ch = max(5, int(round(fsize * 0.74))), max(6, int(round(fsize * 1.06)))
            yy, xx = np.mgrid[0:ch, 0:cw]
            rx, ry = ((xx + 0.5) / cw - 0.5) * 2.0, ((yy + 0.5) / ch - 0.5) * 2.0
            cell = np.clip(1.28 - 0.58 * np.hypot(rx, ry), 0.0, 1.0)
            for ai, alpha in enumerate(ALPHA_LEVELS):
                bg_arr = np.clip(cell * (alpha ** 1.45) * 0.88 * 255.0, 0, 255).astype(np.uint8)
                bg_atlas[(si, ai)] = (Image.fromarray(bg_arr), cw // 2, ch // 2)
            for ti, tok in enumerate(TOKENS):
                bb = ddraw.textbbox((0, 0), tok, font=font)
                tw, th = max(1, bb[2] - bb[0] + 2), max(1, bb[3] - bb[1] + 2)
                bm = Image.new("L", (tw, th), 0)
                ImageDraw.Draw(bm).text((-bb[0] + 1, -bb[1] + 1), tok, font=font, fill=255)
                ba = np.asarray(bm, dtype=np.float32)
                for ai, alpha in enumerate(ALPHA_LEVELS):
                    atlas[(ti, si, ai)] = (Image.fromarray(np.clip(ba * alpha, 0, 255).astype(np.uint8)), tw // 2, th // 2)
        return atlas, bg_atlas

    def _gen_paper(self, rng):
        d = 1.0 if self.high_density else 0.72
        pts, norms, cols, tids, sizes, emiss, birth, ao = [], [], [], [], [], [], [], []
        nu, nt = int(78 * d), int(72 * d)
        uu, tt = np.meshgrid(np.linspace(0, 1, nu, dtype=np.float32), np.linspace(0, 2 * math.pi, nt, endpoint=False, dtype=np.float32), indexing="ij")
        uu, tt = np.clip(uu.ravel() + rng.uniform(-0.004, 0.004, nu * nt), 0, 1), tt.ravel() + rng.uniform(-0.012, 0.012, nu * nt)
        y = -398.0 + uu * ((42.0 - 94.0 * (np.maximum(0.0, np.sin(tt)) ** 1.45)) + 398.0)
        r_b = np.where(uu < 0.46, 74.0 - 31.0 * smoothstep(0.0, 0.46, uu), 43.0 + 186.0 * (smoothstep(0.46, 1.0, uu) ** 1.20))
        fw = np.sin(8.0 * tt + 0.9 * uu) + 0.40 * np.cos(14.0 * tt - 1.3 * uu)
        r = r_b * (1.0 + 0.068 * fw)
        df = 8.0 * np.cos(8.0 * tt + 0.9 * uu) - 5.6 * np.sin(14.0 * tt - 1.3 * uu)
        nv = np.stack([np.cos(tt) + 0.026 * df * np.sin(tt), np.where(uu < 0.46, -0.15, -0.32), np.sin(tt) - 0.026 * df * np.cos(tt)], axis=-1)
        nv /= np.linalg.norm(nv, axis=-1, keepdims=True) + 1e-6
        rim_hi = smoothstep(0.90, 1.0, uu)
        col = WRAP_LO[None, :] + (WRAP_HI - WRAP_LO)[None, :] * np.clip(0.35 + 0.55 * uu + 0.25 * rim_hi, 0, 1)[:, None] + rng.uniform(-4, 4, (len(uu), 3))
        pts.append(np.stack([r * np.cos(tt), y, r * np.sin(tt)], axis=-1))
        norms.append(nv); cols.append(np.clip(col, 0, 255))
        tids.append(stream_tokens(len(uu), "paperwrapgiftsoft", 0, 0.20, rng))
        sizes.append(rng.uniform(0.84, 0.96, len(uu))); emiss.append(0.02 + 0.10 * rim_hi)
        birth.append(np.clip((y + 398.0) / 720.0, 0, 1))
        ao.append((0.50 + 0.50 * np.clip(0.5 + 0.36 * fw, 0, 1)) * (1.0 - 0.30 * np.exp(-((y + 196.0) / 34.0) ** 2)) * np.where(np.sin(tt) < -0.15, 0.66, 1.0))

        for si, (tilt, xo, yp, wt, zb) in enumerate([(-0.44, -108.0, 310.0, 186.0, -126.0), (0.0, 0.0, 344.0, 206.0, -148.0), (0.44, 108.0, 310.0, 186.0, -126.0)]):
            ns, nv_s = int(36 * d), int(28 * d)
            us, vs = np.meshgrid(np.linspace(0, 1, ns, dtype=np.float32), np.linspace(-1, 1, nv_s, dtype=np.float32), indexing="ij")
            us, vs = us.ravel(), vs.ravel()
            hw = (40.0 + wt * np.sin(us * math.pi * 0.74)) * (1.0 - 0.14 * us)
            p_l = np.stack([vs * hw, -182.0 + us * (yp + 182.0) - 34.0 * np.abs(vs) * us, zb + 40.0 * (vs ** 2) - 22.0 * np.abs(vs) + 28.0 * (1.0 - us)], axis=-1)
            Rt = rot_z(-tilt * 0.60) @ rot_y(tilt * 0.38)
            pr = np.einsum("ni,ji->nj", p_l, Rt) + np.array([xo * 0.44, 0.0, 0.0])
            nl = np.stack([-0.42 * np.sign(vs) - 0.32 * vs, np.full_like(vs, 0.18), np.ones_like(vs)], axis=-1)
            nl /= np.linalg.norm(nl, axis=-1, keepdims=True)
            eh = np.clip(smoothstep(0.80, 1.0, np.abs(vs)) + smoothstep(0.86, 1.0, us), 0, 1)
            cs = WRAP_LO[None, :] + (WRAP_HI - WRAP_LO)[None, :] * np.clip(0.45 + 0.45 * us + 0.25 * eh, 0, 1)[:, None]
            pts.append(pr); norms.append(np.einsum("ni,ji->nj", nl, Rt)); cols.append(np.clip(cs, 0, 255))
            tids.append(stream_tokens(len(us), "wrapgiftpaper", si * 3, 0.22, rng))
            sizes.append(rng.uniform(0.82, 0.96, len(us))); emiss.append(0.02 + 0.10 * eh)
            birth.append(np.clip((pr[:, 1] + 398.0) / 720.0, 0, 1))
            ao.append((0.58 + 0.42 * smoothstep(0.0, 0.42, np.abs(vs))) * (0.48 + 0.52 * smoothstep(0.18, 0.85, us)))

        for side in (-1.0, 1.0):
            uf, vf = np.meshgrid(np.linspace(0, 1, int(22 * d), dtype=np.float32), np.linspace(0, 1, int(26 * d), dtype=np.float32), indexing="ij")
            uf, vf = uf.ravel(), vf.ravel()
            ang = side * (0.10 + 1.12 * vf) + (0.12 if side > 0 else -0.06)
            cr = np.sin(5.5 * vf)
            rf = 52.0 + 166.0 * (uf ** 1.14) + 9.0 * cr
            yf = -192.0 + uf * (130.0 + 64.0 * vf) - 30.0 * (1.0 - vf) * uf
            nf = np.stack([np.sin(ang) + 0.22 * np.cos(5.5 * vf), np.full_like(ang, -0.18), np.cos(ang)], axis=-1)
            nf /= np.linalg.norm(nf, axis=-1, keepdims=True)
            hem = smoothstep(0.85, 1.0, uf)
            cf = WRAP_LO[None, :] + (WRAP_HI - WRAP_LO)[None, :] * np.clip(0.55 + 0.35 * uf + 0.20 * hem, 0, 1)[:, None]
            pts.append(np.stack([rf * np.sin(ang), yf, rf * np.cos(ang) + (10.0 if side > 0 else 2.0)], axis=-1))
            norms.append(nf); cols.append(np.clip(cf, 0, 255))
            tids.append(stream_tokens(len(uf), "softwrappaper", 2, 0.18, rng))
            sizes.append(rng.uniform(0.84, 0.96, len(uf))); emiss.append(0.03 + 0.12 * hem)
            birth.append(np.clip((yf + 398.0) / 720.0, 0, 1))
            ao.append(((0.54 + 0.46 * smoothstep(0.0, 0.35, vf)) if side < 0 else (0.78 + 0.22 * smoothstep(0.0, 0.25, vf))) * (0.64 + 0.36 * (0.5 + 0.5 * cr)))

        return {k: np.concatenate(v, axis=0).astype(np.int32 if k == "tid" else np.float32) for k, v in
                zip(("pos", "norm", "col", "tid", "size", "emiss", "birth", "ao"), (pts, norms, cols, tids, sizes, emiss, birth, ao))}

    def _gen_ribbon(self, rng):
        d = 1.0 if self.high_density else 0.78
        pts, norms, cols, tids, sizes, emiss, phase, ao = [], [], [], [], [], [], [], []
        wy = -196.0
        th, hh = np.meshgrid(np.linspace(-math.pi, math.pi, int(80 * d), endpoint=False, dtype=np.float32), np.linspace(-1, 1, 8, dtype=np.float32), indexing="ij")
        th, hh = th.ravel(), hh.ravel()
        rb = 50.0 + 3.2 * np.sin(8.0 * th + 0.4) + 2.2 * (1.0 - hh ** 2)
        nb = np.stack([np.cos(th), 0.34 * hh, np.sin(th)], axis=-1); nb /= np.linalg.norm(nb, axis=-1, keepdims=True)
        sh = 0.60 + 0.40 * (1.0 - hh ** 2)
        pts.append(np.stack([rb * np.cos(th), wy + hh * 14.0 + 2.0 * np.sin(2.0 * th), rb * np.sin(th)], axis=-1))
        norms.append(nb); cols.append(RIBBON_SHADE + (RIBBON_CREAM - RIBBON_SHADE) * sh[:, None])
        tids.append(stream_tokens(len(th), "silkribbonbow", 0, 0.12, rng))
        sizes.append(rng.uniform(0.84, 0.98, len(th))); emiss.append(0.10 + 0.24 * (np.abs(hh) ** 2.4) + 0.14 * (1.0 - hh ** 2))
        phase.append(0.38 * np.abs(np.arctan2(np.sin(th + math.pi * 0.5), np.cos(th + math.pi * 0.5))) / math.pi); ao.append(0.76 + 0.24 * (1.0 - hh ** 2))

        uk, vk = np.meshgrid(np.linspace(0, math.pi, 16, dtype=np.float32), np.linspace(-1, 1, 10, dtype=np.float32), indexing="ij")
        uk, vk = uk.ravel(), vk.ravel()
        xk, yk, zk = 19.0 * np.cos(uk) * np.sqrt(1.0 - 0.55 * vk ** 2), wy + 16.0 * vk, 56.0 + 16.0 * np.sin(uk) * np.sqrt(1.0 - 0.45 * vk ** 2)
        nk = np.stack([xk / 22.0, 0.65 * vk, np.full_like(uk, 0.95)], axis=-1); nk /= np.linalg.norm(nk, axis=-1, keepdims=True)
        ks = 0.62 + 0.38 * np.sin(uk) * (1.0 - 0.45 * vk ** 2)
        pts.append(np.stack([xk, yk, zk], axis=-1)); norms.append(nk); cols.append(RIBBON_SHADE + (RIBBON_CREAM - RIBBON_SHADE) * ks[:, None])
        tids.append(stream_tokens(len(uk), "ribbonknot", 2, 0.12, rng)); sizes.append(rng.uniform(0.86, 0.98, len(uk)))
        emiss.append(0.12 + 0.22 * np.sin(uk)); phase.append(np.full(len(uk), 0.44)); ao.append(0.80 + 0.20 * np.sin(uk))

        for side in (-1.0, 1.0):
            ss, ww = np.meshgrid(np.linspace(0, 1, int(72 * d), dtype=np.float32), np.linspace(-1, 1, 7, dtype=np.float32), indexing="ij")
            ss, ww = ss.ravel(), ww.ravel()
            u_lp = ss * 2.0 * math.pi
            sh_p = np.maximum(0.0, np.sin(u_lp * 0.5))
            bw = 5.0 + 13.0 * (sh_p ** 1.1)
            lx = side * (10.0 + 124.0 * (sh_p ** 0.80)) + side * 2.0 * ww
            ly = wy + 30.0 * np.sin(u_lp) * (0.20 + 0.80 * sh_p) + 10.0 * (sh_p ** 1.2) + bw * ww * (0.35 + 0.65 * np.abs(np.cos(u_lp * 0.5)))
            lz = 74.0 + 32.0 * sh_p + 10.0 * np.cos(u_lp) + bw * ww * 0.40 * sh_p
            nl = np.stack([side * 0.28 * np.cos(u_lp * 0.5), 0.56 * np.cos(u_lp) + 0.28 * ww, np.full_like(ss, 0.86)], axis=-1)
            nl /= np.linalg.norm(nl, axis=-1, keepdims=True)
            gl = np.clip(0.56 + 0.44 * (sh_p ** 0.78) * (1.0 - 0.45 * ww ** 2), 0, 1)
            pts.append(np.stack([lx, ly, lz], axis=-1)); norms.append(nl); cols.append(RIBBON_SHADE + (RIBBON_CREAM - RIBBON_SHADE) * gl[:, None])
            tids.append(stream_tokens(len(ss), "silkribbonbow", 4, 0.12, rng)); sizes.append(rng.uniform(0.84, 0.98, len(ss)))
            emiss.append(0.10 + 0.26 * (np.abs(ww) ** 2.2) * sh_p + 0.14 * (1.0 - ww ** 2) * sh_p)
            phase.append(0.50 + 0.28 * sh_p); ao.append(np.where(np.sin(u_lp) < 0, 0.58 + 0.30 * sh_p, 0.76 + 0.24 * sh_p))

            st, wt = np.meshgrid(np.linspace(0, 1, int(52 * d), dtype=np.float32), np.linspace(-1, 1, 7, dtype=np.float32), indexing="ij")
            st, wt = st.ravel(), wt.ravel()
            tx = side * (14.0 + 62.0 * (st ** 1.06) + 11.0 * np.sin(3.4 * st)) + wt * 10.5
            ty = wy - 12.0 - 196.0 * st
            tz = 88.0 + 30.0 * st + 10.0 * np.sin(4.0 * st + (0.6 if side > 0 else 0.0)) + wt * 2.2
            ntv = np.stack([side * 0.22 + 0.28 * np.cos(3.4 * st), np.full_like(st, 0.14), np.ones_like(st)], axis=-1)
            ntv /= np.linalg.norm(ntv, axis=-1, keepdims=True)
            ws = 0.5 + 0.5 * np.cos(4.0 * st)
            gl = np.clip(0.56 + 0.44 * ws * (1.0 - 0.38 * wt ** 2), 0, 1)
            pts.append(np.stack([tx, ty, tz], axis=-1)); norms.append(ntv); cols.append(RIBBON_SHADE + (RIBBON_CREAM - RIBBON_SHADE) * gl[:, None])
            tids.append(stream_tokens(len(st), "silktail", 1, 0.12, rng)); sizes.append(rng.uniform(0.84, 0.96, len(st)))
            emiss.append(0.10 + 0.22 * (np.abs(wt) ** 2.2) + 0.12 * ws); phase.append(0.66 + 0.34 * st); ao.append(0.66 + 0.34 * smoothstep(0.0, 0.18, st))

        return {k: np.concatenate(v, axis=0).astype(np.int32 if k == "tid" else np.float32) for k, v in
                zip(("pos", "norm", "col", "tid", "size", "emiss", "phase", "ao"), (pts, norms, cols, tids, sizes, emiss, phase, ao))}

    def _gen_flowers(self, rng):
        ga = 2.399963229728653
        centers_arr = np.array([fs[:3] for fs in FLOWER_SPECS], dtype=np.float32)
        flowers = []
        for fi, (cx, cy, cz, yaw, pitch, sc, t0) in enumerate(FLOWER_SPECS):
            center = np.array([cx, cy, cz], dtype=np.float32)
            R_fl = (rot_y(yaw) @ rot_x(pitch)).astype(np.float32)
            is_hero = fi == 0
            n_pet = (34 if self.high_density else 26) if is_hero else (26 if self.high_density else 18)
            petals = []
            for k in range(n_pet):
                lt = k / float(n_pet - 1)
                phi_k = k * ga + fi * 0.85 + rng.uniform(-0.028, 0.028)
                if is_hero:
                    nu, nv = ((17, 19) if k < n_pet * 0.3 else (21, 24) if k < n_pet * 0.65 else (25, 28)) if self.high_density else ((13, 14) if k < n_pet * 0.4 else (16, 18))
                else:
                    nu, nv = ((12, 13) if k < n_pet * 0.3 else (14, 16) if k < n_pet * 0.65 else (16, 18)) if self.high_density else ((9, 10) if k < n_pet * 0.4 else (11, 12))
                uu, vv = np.meshgrid(np.linspace(0.06, 1.0, nu, dtype=np.float32), np.linspace(-1.0, 1.0, nv, dtype=np.float32), indexing="ij")
                t_mid, t_out = smoothstep(0.22, 0.68, lt), smoothstep(0.62, 0.98, lt)
                u_body, u_rim = smoothstep(0.12, 0.72, uu), smoothstep(0.74, 0.99, uu)
                u_edge = smoothstep(0.88, 1.0, uu) * (0.60 + 0.40 * (vv ** 2))
                base_c = PETAL_SHADOW + (PETAL_CORE - PETAL_SHADOW) * np.clip(0.34 + 0.66 * u_body + 0.18 * t_mid, 0, 1)[:, :, None]
                base_c = base_c + (PETAL_MID - base_c) * np.clip(0.82 * t_mid * (0.28 + 0.72 * u_body) + 0.40 * u_rim * (1.0 - 0.4 * t_mid), 0, 0.92)[:, :, None]
                base_c = base_c + (PETAL_OUTER - base_c) * np.clip(0.36 * t_out * smoothstep(0.45, 0.94, uu) + 0.56 * u_edge * (0.25 + 0.75 * t_mid), 0, 0.66)[:, :, None]
                base_c = np.clip(base_c * rng.uniform(0.96, 1.04) + rng.uniform(-1.8, 1.8, (nu, nv, 3)), 0, 255)
                p_ao = np.clip((0.28 + 0.72 * smoothstep(0.12, 0.76, uu)) * (0.54 + 0.46 * smoothstep(0.0, 0.54, lt)) * (1.0 + 0.22 * u_edge - 0.08 * (1.0 - uu) * (vv ** 2)), 0.24, 1.14)
                pet = {
                    "layer_t": float(lt), "phi": float(phi_k), "u": uu, "v": vv,
                    "r_base": float((4.0 + 22.0 * (lt ** 1.12)) * sc),
                    "length": float((44.0 + 52.0 * (lt ** 0.76) + rng.uniform(-2, 2)) * sc),
                    "y_lift": float((15.0 * (1.0 - lt ** 1.08) - 18.0 * (lt ** 1.40)) * sc),
                    "tspan": float((1.48 * (1.0 - lt ** 0.65) + 0.72 * (lt ** 0.65)) * rng.uniform(0.95, 1.05)),
                    "t_closed": float(0.05 + 0.22 * (lt ** 1.05)),
                    "t_open": float(0.10 + 1.12 * (lt ** 1.00) + rng.uniform(-0.025, 0.025)),
                    "recurve": float((0.12 + 0.52 * (lt ** 0.90)) * rng.uniform(0.93, 1.07)),
                    "rfreq": float(2.6 + 1.6 * (1.0 - lt)), "ramp": float((0.034 - 0.010 * lt) * rng.uniform(0.90, 1.10)),
                    "rphase": float(rng.uniform(0.0, 2.0 * math.pi)),
                }
                p_open, _ = eval_petal(pet, 1.0, 1.0, 0.0)
                w_open = center[None, :] + np.einsum("ni,ji->nj", p_open, R_fl)
                inter_ao = np.ones(len(w_open), dtype=np.float32)
                if not is_hero:
                    for oi in range(len(FLOWER_SPECS)):
                        if oi != fi and centers_arr[oi][2] >= float(w_open[:, 2].mean()) - 18.0:
                            dxy = np.hypot(w_open[:, 0] - centers_arr[oi][0], w_open[:, 1] - centers_arr[oi][1])
                            orad = 84.0 * FLOWER_SPECS[oi][5]
                            inter_ao = np.minimum(inter_ao, 0.46 + 0.54 * smoothstep(orad * 0.52, orad * 1.12, dxy))
                n_pts = nu * nv
                pet.update({
                    "col": base_c.reshape(-1, 3).astype(np.float32),
                    "ao": np.clip(p_ao.reshape(-1) * inter_ao, 0.22, 1.15).astype(np.float32),
                    "emiss": (0.08 + 0.20 * (1.0 - t_mid) * u_rim + 0.34 * u_edge * (0.35 + 0.65 * t_out)).reshape(-1).astype(np.float32),
                    "tid": stream_tokens(n_pts, "peonyroseblushbloomsoft", fi * 7 + k * 3),
                    "size": rng.uniform(0.84, 0.98, n_pts).astype(np.float32),
                })
                petals.append(pet)
            flowers.append({"f_idx": fi, "is_hero": is_hero, "center": center, "rot": R_fl, "t0": float(t0), "petals": petals})
        return flowers

    def _gen_foliage(self, rng):
        d = 1.0 if self.high_density else 0.72
        pts, norms, cols, tids, sizes, emiss, grow_s, ao = [], [], [], [], [], [], [], []
        waist = np.array([0.0, -196.0, 0.0], dtype=np.float32)
        for fi, (cx, cy, cz, _, _, _, _) in enumerate(FLOWER_SPECS):
            target = np.array([cx, cy - 18.0, cz - 26.0], dtype=np.float32)
            ctrl = np.array([cx * 0.42, (waist[1] + cy) * 0.46, cz * 0.34 - 14.0], dtype=np.float32)
            ns = int(60 * d)
            ts = np.linspace(0, 0.96, ns, dtype=np.float32)
            cp = ((1 - ts)[:, None] ** 2) * waist + (2 * (1 - ts) * ts)[:, None] * ctrl + (ts[:, None] ** 2) * target
            for ar in (0.0, 1.57, 3.14, 4.71):
                p = cp + np.array([4.6 * math.cos(ar), 0.0, 4.6 * math.sin(ar)], dtype=np.float32)[None, :]
                nv = np.tile(np.array([[math.cos(ar), 0.15, math.sin(ar) + 0.55]], dtype=np.float32), (ns, 1))
                nv /= np.linalg.norm(nv, axis=-1, keepdims=True)
                pts.append(p); norms.append(nv); cols.append(STEM_DARK + (STEM_LIGHT - STEM_DARK) * (0.28 + 0.56 * ts)[:, None])
                tids.append(stream_tokens(ns, "stemsage", fi * 3, 0.15, rng)); sizes.append(rng.uniform(0.78, 0.90, ns))
                emiss.append(np.full(ns, 0.01)); grow_s.append(0.18 + 0.52 * ts); ao.append(0.60 + 0.40 * ts)
            bot = np.array([-cx * 0.18 + (fi - 3) * 7.0, -412.0, -cz * 0.12 + 8.0 * math.sin(fi * 1.1)], dtype=np.float32)
            nb = int(30 * d)
            tb = np.linspace(0, 1, nb, dtype=np.float32)
            pts.append(waist * (1 - tb[:, None]) + bot * tb[:, None] + rng.normal(0, 1.6, (nb, 3)).astype(np.float32))
            norms.append(np.tile(np.array([[0.15, -0.1, 0.95]], dtype=np.float32), (nb, 1)))
            cols.append(STEM_DARK + (STEM_LIGHT - STEM_DARK) * (0.25 + 0.35 * (1 - tb))[:, None])
            tids.append(stream_tokens(nb, "stemsage", fi * 5, 0.16, rng)); sizes.append(rng.uniform(0.76, 0.88, nb))
            emiss.append(np.full(nb, 0.01)); grow_s.append(0.14 * (1 - tb)); ao.append(0.62 + 0.34 * tb)

        sprigs = [(-242, 165, 22), (-238, 28, 62), (-188, -46, 98), (-192, 272, -16), (-86, 336, -40), (92, 332, -38),
                  (196, 268, -14), (244, 160, 20), (240, 24, 58), (190, -48, 96), (-118, -32, 118), (120, -34, 116)]
        for si, (tx, ty, tz) in enumerate(sprigs):
            tip, base = np.array([tx, ty, tz], dtype=np.float32), np.array([tx * 0.32, -135.0, tz * 0.35], dtype=np.float32)
            tang = tip - base; tang /= np.linalg.norm(tang) + 1e-6
            sv = np.cross(tang, np.array([0, 0, 1], dtype=np.float32))
            if np.linalg.norm(sv) < 0.15:
                sv = np.cross(tang, np.array([1, 0, 0], dtype=np.float32))
            sv /= np.linalg.norm(sv); uv = np.cross(sv, tang)
            for pi in range(3):
                tp = 0.54 + 0.21 * pi
                pc = base * (1 - tp) + tip * tp
                lr = (36.0 - 3.0 * pi) * rng.uniform(0.90, 1.12)
                for sgn in (-1.0, 1.0):
                    lug, lvg = np.meshgrid(np.linspace(0.08, 0.97, 7 if self.high_density else 5, dtype=np.float32),
                                           np.linspace(-0.85, 0.85, 5 if self.high_density else 4, dtype=np.float32), indexing="ij")
                    lu, lv = lug.ravel(), lvg.ravel()
                    kp = ~((lu > 0.86) & (np.abs(lv) > 0.25))
                    lu, lv = lu[kp], lv[kp]; nl = len(lu)
                    lw = (np.sin(lu * math.pi) ** 0.70) * (1.0 - 0.18 * lu)
                    lp = pc + (sgn * (5.0 + lu * lr))[:, None] * sv + (lv * lw * lr * 0.58)[:, None] * tang + (5.5 * np.sin(lu * math.pi) * (1.0 - 0.4 * lv ** 2))[:, None] * uv
                    ln = 0.52 * uv + (0.32 * sgn) * sv + (0.26 * lv)[:, None] * tang + np.array([[0, 0.18, 0.66]], dtype=np.float32)
                    ln /= np.linalg.norm(ln, axis=-1, keepdims=True)
                    gt = np.clip(0.24 + 0.64 * lu + np.exp(-(lv ** 2) * 8.0) * 0.30, 0, 1.05)
                    pts.append(lp); norms.append(ln); cols.append(np.clip(STEM_DARK + (STEM_LIGHT - STEM_DARK) * gt[:, None], 0, 255))
                    tids.append(stream_tokens(nl, "leafsageflora", si * 3 + pi, 0.16, rng)); sizes.append(rng.uniform(0.78, 0.92, nl))
                    emiss.append(np.full(nl, 0.01)); grow_s.append(np.full(nl, 0.42 + 0.48 * tp)); ao.append(0.56 + 0.44 * lu)

        return {k: np.concatenate(v, axis=0).astype(np.int32 if k == "tid" else np.float32) for k, v in
                zip(("pos", "norm", "col", "tid", "size", "emiss", "grow_s", "ao"), (pts, norms, cols, tids, sizes, emiss, grow_s, ao))}

    def _build_tag_tex(self):
        tw, th, pad = 360, 172, 16
        img = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([pad, pad, tw - pad, th - pad], radius=18, fill=(24, 15, 21, 228), outline=(255, 243, 232, 248), width=4)
        d.rounded_rectangle([pad + 10, pad + 10, tw - pad - 10, th - pad - 10], radius=11, outline=(255, 209, 227, 150), width=2)
        ex, ey = pad + 30, th // 2
        d.ellipse([ex - 9, ey - 9, ex + 9, ey + 9], fill=(0, 0, 0, 255), outline=(255, 243, 232, 242), width=3)
        label = RECIPIENT_NAME.strip()
        fsize = 44 if len(label) <= 8 else max(22, int(round(44 * (8.0 / len(label)))))
        tfont = load_font(self.bold_path, fsize, index=self.bold_idx)
        bb = d.textbbox((0, 0), label, font=tfont)
        tx = (ex + 18) + ((tw - pad - 16) - (ex + 18) - (bb[2] - bb[0])) * 0.5 - bb[0]
        ty = (th - (bb[3] - bb[1])) * 0.5 - bb[1] - 1
        d.text((tx, ty), label, font=tfont, fill=(255, 245, 238, 255))
        halo = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        hd.rounded_rectangle([pad - 2, pad - 2, tw - pad + 2, th - pad + 2], radius=20, fill=(255, 209, 227, 60), outline=(255, 243, 232, 255), width=7)
        hd.text((tx, ty), label, font=tfont, fill=(255, 236, 242, 220))
        return {"base": img, "halo": halo.filter(ImageFilter.GaussianBlur(radius=6.5)), "w": tw, "h": th}

    def _make_3d_petal(self, rng, sw, sl, tier, off):
        ug, vg = np.meshgrid(np.linspace(0.06, 0.98, 8, dtype=np.float32), np.linspace(-1, 1, 7, dtype=np.float32), indexing="ij")
        uu, vv = ug.ravel(), vg.ravel(); n = len(uu)
        env = (np.sin(uu * math.pi) ** 0.56) * (0.46 + 0.54 * uu)
        ln = np.stack([-0.32 * vv, 0.24 * (uu - 0.5), np.ones(n, dtype=np.float32)], axis=-1)
        ln /= np.linalg.norm(ln, axis=-1, keepdims=True)
        c0, c1 = PETAL_CORE * (1 - tier) + PETAL_MID * tier, PETAL_MID * (1 - tier) + PETAL_OUTER * tier
        col = np.clip(c0 + (c1 - c0) * smoothstep(0.18, 0.92, uu)[:, None], 0, 255).astype(np.float32)
        return {
            "pos": np.stack([vv * env * sw, (uu - 0.5) * sl, 7.0 * np.sin(uu * math.pi) * (1.0 - 0.45 * vv ** 2) - 4.4 * (uu ** 2) * (vv ** 2)], axis=-1).astype(np.float32),
            "norm": ln.astype(np.float32), "col": col, "tid": stream_tokens(n, "peonyblushsoft", off, 0.16, rng),
            "size": rng.uniform(0.80, 0.94, n).astype(np.float32), "ao": (0.82 + 0.22 * uu).astype(np.float32),
        }

    def _gen_drifting(self, rng):
        wind, shed, gust = [], [], []
        for i in range(10):
            m = self._make_3d_petal(rng, float(rng.uniform(15, 22)), float(rng.uniform(26, 38)), float(rng.uniform(0.35, 0.92)), i * 4)
            m.update({"cycles": 1 if i % 2 == 0 else 2, "phase0": float((i / 10.0 + rng.uniform(-0.03, 0.03)) % 1.0),
                      "y_base": float(rng.uniform(-220, 310)), "y_slope": float(rng.uniform(100, 195)), "curve_amp": float(rng.uniform(44, 88)),
                      "z_base": float(rng.uniform(-140, 175)), "z_amp": float(rng.uniform(32, 70)),
                      "spin_k": np.array([rng.choice([-2, -1, 1, 2]), rng.choice([-2, -1, 1, 2]), rng.choice([-1, 1])], dtype=np.float32),
                      "rot0": rng.uniform(0, 2 * math.pi, 3).astype(np.float32)})
            wind.append(m)
        for i in range(9):
            fs = FLOWER_SPECS[i % len(FLOWER_SPECS)]
            m = self._make_3d_petal(rng, float(rng.uniform(14, 20)), float(rng.uniform(25, 36)), float(rng.uniform(0.45, 0.95)), 28 + i * 3)
            m.update({"t0": float(3.1 + i * 1.1), "life": float(rng.uniform(3.2, 4.3)),
                      "start": np.array([fs[0] + rng.uniform(-35, 35), fs[1] + rng.uniform(-20, 45), fs[2] + 35.0], dtype=np.float32),
                      "vx": float(rng.uniform(62, 125)), "vy": float(rng.uniform(24, 74)), "sway_amp": float(rng.uniform(24, 52)),
                      "sway_freq": float(rng.uniform(1.1, 1.8)), "phase": float(rng.uniform(0, 2 * math.pi)), "spin": rng.uniform(-1.3, 1.3, 3).astype(np.float32)})
            shed.append(m)
        for i in range(8):
            m = self._make_3d_petal(rng, float(rng.uniform(16, 23)), float(rng.uniform(29, 40)), float(rng.uniform(0.52, 0.98)), 64 + i * 5)
            m.update({"t_launch": float(13.72 + (i / 8.0) * 0.94), "life": float(rng.uniform(2.55, 3.25)),
                      "start": np.array([rng.uniform(-190, 165), rng.uniform(20, 220), rng.uniform(35, 150)], dtype=np.float32),
                      "vx": float(rng.uniform(92, 178)), "vy": float(rng.uniform(122, 200)), "sway_amp": float(rng.uniform(30, 58)),
                      "sway_freq": float(rng.uniform(1.4, 2.1)), "phase": float(rng.uniform(0, 2 * math.pi)), "spin": rng.uniform(-1.6, 1.6, 3).astype(np.float32)})
            gust.append(m)
        n_sp = 60
        is_sak = rng.random(n_sp) < 0.70
        sp = {
            "u0": rng.uniform(0, 1, n_sp).astype(np.float32), "cycles": rng.choice([1, 2], size=n_sp, p=[0.78, 0.22]).astype(np.float32),
            "y0": rng.uniform(-420, 420, n_sp).astype(np.float32), "y_rise": rng.uniform(110, 250, n_sp).astype(np.float32),
            "z0": rng.uniform(-160, 190, n_sp).astype(np.float32), "sway_amp": rng.uniform(22, 58, n_sp).astype(np.float32),
            "sway_k": rng.choice([1, 2], size=n_sp).astype(np.float32), "twinkle_k": rng.choice([2, 3, 4], size=n_sp).astype(np.float32),
            "phase": rng.uniform(0, 2 * math.pi, n_sp).astype(np.float32),
            "col": np.where(is_sak[:, None], PETAL_OUTER[None, :], PETAL_MID[None, :]).astype(np.float32),
            "tid": rng.choice([TOK_IDX["·"], TOK_IDX["*"]], size=n_sp, p=[0.78, 0.22]).astype(np.int32),
            "size": rng.uniform(0.64, 0.88, n_sp).astype(np.float32), "peak_a": rng.uniform(0.30, 0.62, n_sp).astype(np.float32),
        }
        return {"wind": wind, "shed": shed, "gust": gust, "sparkles": sp}

    def _build_auras(self):
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        bf = smoothstep(0.0, self.H * 0.07, yy) * (1.0 - smoothstep(self.H * 0.90, self.H, yy))
        bouq_y = self.CY - 135.0 * (self.FOCAL / 900.0)
        dx_b, dy_b = (xx - self.CX) / (self.W * 0.44), (yy - bouq_y) / (self.W * 0.44)
        r2_b = dx_b * dx_b + dy_b * dy_b
        dx_m, dy_m = (xx - self.CX) / (self.W * 0.50), (yy - self.CY) / (self.W * 0.50)
        r2_m = dx_m * dx_m + dy_m * dy_m
        ab = (0.58 * np.exp(-r2_b * 1.95) + 0.42 * np.exp(-r2_b * 0.62)) * bf
        am = (0.55 * np.exp(-r2_m * 1.55) + 0.45 * np.exp(-r2_m * 0.50)) * bf
        return {"bouquet": (ab[:, :, None] * AURA_RGB).astype(np.float32), "macro": (am[:, :, None] * AURA_RGB).astype(np.float32)}

    def render_image(self, elapsed_t):
        t = float(elapsed_t) % DURATION
        omega = 2.0 * math.pi / DURATION
        pull_u = float(smootherstep(0.0, 3.05, t))
        macro_w = 1.0 - pull_u
        cam_zoom = 1.0 + 1.92 * (macro_w ** 1.15)

        R_cam = (rot_x((0.008 * macro_w + 0.015 * pull_u) * math.sin(omega * t * 2.0)) @
                 rot_y((0.018 * macro_w + 0.048 * pull_u) * math.sin(omega * t))).astype(np.float32)
        payoff_w = float(smootherstep(10.80, 11.55, t))
        pulse = 0.5 + 0.5 * math.sin((t - 11.0) * 2.15)
        breathe = 1.0 + 0.014 * payoff_w * math.sin((t - 11.0) * 1.85)
        p_glow = 0.14 * payoff_w * (0.45 + 0.55 * pulse)
        gust_w = float(smoothstep(13.80, 14.70, t))
        R_bq = (rot_z(BOUQUET_BASE_TILT * pull_u + (0.020 + 0.012 * gust_w) * math.sin(omega * t * 2.0 + 0.3) * pull_u) @
                rot_x(0.012 * math.sin(omega * t + 0.7) * pull_u)).astype(np.float32)

        def xform(pts, nrms=None):
            op = BOUQUET_PIVOT[None, :] + np.einsum("ni,ji->nj", (pts - BOUQUET_PIVOT[None, :]) * breathe, R_bq)
            return op if nrms is None else (op, np.einsum("ni,ji->nj", nrms, R_bq))

        hero_cam = np.einsum("i,ji->j", xform(np.array([[0.0, 138.0, 130.0]], dtype=np.float32))[0], R_cam)
        pan_x, pan_y = float(hero_cam[0]) * macro_w, float(hero_cam[1]) * macro_w

        def project(pcam):
            d = self.CAM_Z - pcam[:, 2]
            inv = (self.FOCAL * cam_zoom) / d
            return self.CX + (pcam[:, 0] - pan_x) * inv, self.CY - (pcam[:, 1] - pan_y) * inv, d, inv

        P_l, C_l, T_l, S_l, A_l, E_l, B_l = [], [], [], [], [], [], []

        if t >= 0.38:
            pap = self.paper
            pr = np.clip((t - (0.42 + 1.38 * pap["birth"])) / 0.65, 0, 1)
            vis = pr > 0.01
            if np.any(vis):
                inv = 1.0 - ease_out_cubic(pr[vis])
                bp = pap["pos"][vis].copy()
                ca, sa = np.cos((inv ** 2) * 0.72), np.sin((inv ** 2) * 0.72)
                re = 1.0 + 0.16 * (inv ** 2)
                wp, wn = xform(np.stack([(bp[:, 0] * ca - bp[:, 2] * sa) * re, bp[:, 1] - 28.0 * (inv ** 2), (bp[:, 0] * sa + bp[:, 2] * ca) * re], axis=-1), pap["norm"][vis])
                P_l.append(wp); C_l.append(apply_lighting(pap["col"][vis], wn, pap["emiss"][vis] + 0.08 * (inv ** 1.6), pap["ao"][vis], np.array([[1.0, 0.92, 0.88]], dtype=np.float32), velvet_wrap=0.28))
                T_l.append(pap["tid"][vis]); S_l.append(pap["size"][vis]); A_l.append(smoothstep(0, 0.30, pr[vis]) * 0.95)
                E_l.append(pap["emiss"][vis] + 0.08 * (inv ** 1.5)); B_l.append((pr[vis] > 0.40).astype(np.uint8))

        if t >= 0.52:
            fol = self.foliage
            pr = np.clip((t - (0.56 + 1.36 * fol["grow_s"])) / 0.64, 0, 1)
            vis = pr > 0.01
            if np.any(vis):
                pf = ease_out_cubic(pr[vis])
                w_pt = np.array([[0.0, -196.0, 0.0]], dtype=np.float32)
                fp, fn = xform(w_pt + (fol["pos"][vis] - w_pt) * (0.28 + 0.72 * pf[:, None]), fol["norm"][vis])
                P_l.append(fp); C_l.append(apply_lighting(fol["col"][vis], fn, fol["emiss"][vis], fol["ao"][vis], np.array([[0.58, 0.86, 0.68]], dtype=np.float32), velvet_wrap=0.24))
                T_l.append(fol["tid"][vis]); S_l.append(fol["size"][vis]); A_l.append(smoothstep(0, 0.30, pr[vis]) * 0.95)
                E_l.append(fol["emiss"][vis]); B_l.append((pr[vis] > 0.38).astype(np.uint8))

        if t >= 1.20:
            rib = self.ribbon
            pr = np.clip((t - (1.24 + 0.92 * rib["phase"])) / 0.54, 0, 1)
            vis = pr > 0.01
            if np.any(vis):
                rp = np.array([[0.0, -196.0, 56.0]], dtype=np.float32) + (rib["pos"][vis] - np.array([[0.0, -196.0, 56.0]], dtype=np.float32)) * (0.35 + 0.65 * ease_out_back(pr[vis], 0.48)[:, None])
                tm = rp[:, 1] < -212.0
                if np.any(tm):
                    drp = (-212.0 - rp[tm, 1]) / 190.0
                    rp[tm, 0] += 4.5 * (drp ** 1.4) * np.sin(omega * t * 2.0 + drp * 2.8)
                wrp, wrn = xform(rp, rib["norm"][vis])
                P_l.append(wrp); C_l.append(apply_lighting(rib["col"][vis], wrn, rib["emiss"][vis] + 0.14 * payoff_w * (0.5 + 0.5 * pulse), rib["ao"][vis], np.array([[1.0, 0.95, 0.91]], dtype=np.float32), velvet_wrap=0.32))
                T_l.append(rib["tid"][vis]); S_l.append(rib["size"][vis]); A_l.append(smoothstep(0, 0.28, pr[vis]) * 0.97)
                E_l.append(rib["emiss"][vis] + 0.22 * payoff_w * (0.5 + 0.5 * pulse)); B_l.append((pr[vis] > 0.38).astype(np.uint8))

        for fl in self.flowers:
            is_h = fl["is_hero"]
            if (not is_h) and (t < fl["t0"] - 0.02):
                continue
            for pet in fl["petals"]:
                lt = pet["layer_t"]
                if is_h:
                    gu = 1.0
                    ou = float(np.clip(0.86 + 0.14 * smootherstep(0.0, 2.8, t) + 0.02 * math.sin(t * 1.4 - lt * 2.0) * macro_w + 0.018 * payoff_w * math.sin((t - 11.0) * 1.65 - lt * 2.2), 0.0, 1.03))
                else:
                    tg0 = fl["t0"] + 1.25 * (lt ** 1.04)
                    gu = float(ease_out_cubic(np.clip((t - tg0) / 0.96, 0, 1)))
                    if gu <= 0.01:
                        continue
                    to0, od = tg0 + 0.16, 1.48 + 0.32 * lt
                    op = 0.50 * float(smootherstep(to0, to0 + od, t)) + 0.50 * float(ease_out_cubic(np.clip((t - to0) / od, 0, 1)))
                    ou = float(np.clip(op + 0.018 * payoff_w * math.sin((t - 11.0) * 1.65 - lt * 2.2 + fl["f_idx"]), 0.0, 1.03))
                pl, nl = eval_petal(pet, ou, gu, t + fl["f_idx"] * 0.6)
                if gu < 0.98:
                    Rw = rot_y(((1.0 - gu) ** 1.85) * 1.15)
                    pl, nl = np.einsum("ni,ji->nj", pl, Rw), np.einsum("ni,ji->nj", nl, Rw)
                pw, nw = xform(fl["center"][None, :] + np.einsum("ni,ji->nj", pl, fl["rot"]), np.einsum("ni,ji->nj", nl, fl["rot"]))
                mg = 0.18 * macro_w * (1.0 - 0.45 * lt) if is_h else 0.0
                P_l.append(pw); C_l.append(apply_lighting(pet["col"], nw, pet["emiss"] + mg + p_glow * (0.45 + 0.55 * lt), pet["ao"], RIM_TINT, 0.055 * payoff_w * (0.5 + 0.5 * math.sin((t - 11.0) * 2.1 + lt * 2.5 + fl["f_idx"])), 0.42, 1.22))
                T_l.append(pet["tid"]); S_l.append(pet["size"]); A_l.append(np.full(len(pw), float(smoothstep(0, 0.30, gu)) * 0.84, dtype=np.float32))
                E_l.append(pet["emiss"] + mg + 0.28 * payoff_w * (0.45 + 0.55 * pulse) * (0.35 + 0.65 * lt)); B_l.append(np.full(len(pw), 2 if gu > 0.30 else 0, dtype=np.uint8))

        def add_dp(mesh, cpos, Rf, alp, em=0.32):
            if alp <= 0.05:
                return
            pw = cpos[None, :] + np.einsum("ni,ji->nj", mesh["pos"], Rf)
            nw = np.einsum("ni,ji->nj", mesh["norm"], Rf)
            nw = np.where(nw[:, 2:3] < 0, -nw, nw)
            P_l.append(pw); C_l.append(apply_lighting(mesh["col"], nw, np.full(len(pw), em, dtype=np.float32), mesh["ao"], RIM_TINT, velvet_wrap=0.46, sat_boost=1.22))
            T_l.append(mesh["tid"]); S_l.append(mesh["size"]); A_l.append(np.full(len(pw), alp * 0.86, dtype=np.float32))
            E_l.append(np.full(len(pw), em, dtype=np.float32)); B_l.append(np.full(len(pw), 2, dtype=np.uint8))

        for wp in self.drifting["wind"]:
            u = (wp["phase0"] + (t / DURATION) * wp["cycles"]) % 1.0
            ang = wp["rot0"] + omega * t * wp["spin_k"]
            add_dp(wp, np.array([-580.0 + 1160.0 * u, wp["y_base"] + wp["y_slope"] * (u - 0.5) + wp["curve_amp"] * math.sin(u * 2 * math.pi + wp["rot0"][0]), wp["z_base"] + wp["z_amp"] * math.cos(u * 2 * math.pi + wp["rot0"][1])], dtype=np.float32),
                   (rot_y(float(ang[1])) @ rot_x(float(ang[0])) @ rot_z(float(ang[2]))).astype(np.float32), float(smoothstep(0, 0.14, u) * (1 - smoothstep(0.86, 1, u))) * 0.90)
        for sp_p in self.drifting["shed"]:
            dt = t - sp_p["t0"]
            if 0.0 < dt < sp_p["life"]:
                ul = dt / sp_p["life"]
                add_dp(sp_p, np.array([sp_p["start"][0] + sp_p["vx"] * (dt ** 1.04) + sp_p["sway_amp"] * math.sin(dt * sp_p["sway_freq"] + sp_p["phase"]),
                                       sp_p["start"][1] + sp_p["vy"] * dt + 30.0 * math.cos(dt * sp_p["sway_freq"] * 0.75 + sp_p["phase"]),
                                       sp_p["start"][2] + 24.0 * math.sin(dt * sp_p["sway_freq"] * 0.9 + sp_p["phase"])], dtype=np.float32),
                       (rot_y(float(sp_p["spin"][1]) * dt + sp_p["phase"]) @ rot_x(float(sp_p["spin"][0]) * dt) @ rot_z(float(sp_p["spin"][2]) * dt)).astype(np.float32),
                       float(smoothstep(0, 0.18, ul) * (1 - smoothstep(0.72, 1, ul))) * 0.94, 0.34)
        for gp in self.drifting["gust"]:
            dt = (t - gp["t_launch"]) % DURATION
            if 0.0 < dt < gp["life"]:
                ul = dt / gp["life"]
                add_dp(gp, np.array([gp["start"][0] + gp["vx"] * (dt ** 1.06) + gp["sway_amp"] * math.sin(dt * gp["sway_freq"] + gp["phase"]),
                                     gp["start"][1] + gp["vy"] * (dt ** 1.08),
                                     gp["start"][2] + 32.0 * math.cos(dt * gp["sway_freq"] * 0.8 + gp["phase"])], dtype=np.float32),
                       (rot_y(float(gp["spin"][1]) * dt + gp["phase"]) @ rot_x(float(gp["spin"][0]) * dt) @ rot_z(float(gp["spin"][2]) * dt)).astype(np.float32),
                       float(smoothstep(0, 0.16, ul) * (1 - smoothstep(0.72, 1, ul))) * 0.95, 0.38)

        sp = self.drifting["sparkles"]
        usp = (sp["u0"] + (t / DURATION) * sp["cycles"]) % 1.0
        sa = np.clip(sp["peak_a"] * smoothstep(0, 0.14, usp) * (1 - smoothstep(0.86, 1, usp)) * (0.42 + 0.58 * (0.5 + 0.5 * np.sin(omega * t * sp["twinkle_k"] + sp["phase"] * 2.0))), 0, 0.80)
        ks = sa > 0.08
        if np.any(ks):
            P_l.append(np.stack([-560.0 + 1120.0 * usp[ks], sp["y0"][ks] + sp["y_rise"][ks] * (usp[ks] - 0.5) + sp["sway_amp"][ks] * np.sin(usp[ks] * 2 * math.pi * sp["sway_k"][ks] + sp["phase"][ks]), sp["z0"][ks]], axis=-1).astype(np.float32))
            C_l.append(sp["col"][ks]); T_l.append(sp["tid"][ks]); S_l.append(sp["size"][ks]); A_l.append(sa[ks].astype(np.float32))
            E_l.append(np.full(int(np.sum(ks)), 0.72, dtype=np.float32)); B_l.append(np.zeros(int(np.sum(ks)), dtype=np.uint8))

        bg = np.clip(self.auras["macro"] * (0.30 * macro_w) + self.auras["bouquet"] * ((0.14 + 0.22 * float(smootherstep(2.6, 10.8, t)) + 0.10 * payoff_w * (0.45 + 0.55 * pulse)) * pull_u), 0, 255).astype(np.uint8)
        top_img = Image.fromarray(bg)
        glow_img = Image.new("RGB", (self.W // 2, self.H // 2), (0, 0, 0))

        if P_l:
            ap, ac, at, asz, aa, ae, ab = [np.concatenate(x, axis=0) for x in (P_l, C_l, T_l, S_l, A_l, E_l, B_l)]
            pc = np.einsum("ni,ji->nj", ap, R_cam)
            val = (self.CAM_Z - pc[:, 2]) > 180.0
            pc, ac, at, asz, aa, ae, ab = pc[val], ac[val], at[val], asz[val], aa[val], ae[val], ab[val]
            sx, sy, depth, inv_d = project(pc)
            ib = (sx > -40) & (sx < self.W + 40) & (sy > -40) & (sy < self.H + 40)
            sx, sy, depth, inv_d, ac, at, asz, aa, ae, ab = sx[ib], sy[ib], depth[ib], inv_d[ib], ac[ib], at[ib], asz[ib], aa[ib], ae[ib], ab[ib]
            ds = np.clip(1.15 - 0.24 * ((depth - 740.0) / 480.0), 0.62, 1.15)
            cl = np.clip(ac * ds[:, None], 0, 255).astype(np.uint8)
            cbg = np.where((ab == 2)[:, None], np.clip(ac * ds[:, None] * 0.46 * PETAL_BG_TINT[None, :], 0, 255).astype(np.uint8), (cl.astype(np.uint16) * 52 >> 8).astype(np.uint8))
            sidx = np.clip(np.searchsorted(self.font_sizes, asz * inv_d * 8.1), 0, len(self.font_sizes) - 1)
            aidx = np.clip(np.searchsorted(ALPHA_LEVELS, aa), 0, len(ALPHA_LEVELS) - 1)
            ord_i = np.argsort(-depth)
            sxi, syi, to, so, ao_l, bo, eo = sx[ord_i].astype(np.int32).tolist(), sy[ord_i].astype(np.int32).tolist(), at[ord_i].tolist(), sidx[ord_i].tolist(), aidx[ord_i].tolist(), ab[ord_i].tolist(), ae[ord_i].tolist()
            co, bgo = cl[ord_i], cbg[ord_i]
            ro, go, blo = co[:, 0].tolist(), co[:, 1].tolist(), co[:, 2].tolist()
            bro, bgg, bbo = bgo[:, 0].tolist(), bgo[:, 1].tolist(), bgo[:, 2].tolist()
            pt, pg = top_img.paste, glow_img.paste
            for i in range(len(ord_i)):
                si, ai, xc, yc = so[i], ao_l[i], sxi[i], syi[i]
                if bo[i]:
                    bm, bx, by = self.bg_atlas[(si, ai)]
                    pt((bro[i], bgg[i], bbo[i]), (xc - bx, yc - by), bm)
                m, ox, oy = self.atlas[(to[i], si, ai)]
                ct = (ro[i], go[i], blo[i])
                pt(ct, (xc - ox, yc - oy), m)
                if eo[i] > 0.34:
                    pg(ct, ((xc >> 1) - ox, (yc >> 1) - oy), m)

        gs = glow_img.resize((self.W // 4, self.H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(radius=4.0))
        gw = gs.resize((self.W // 8, self.H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(radius=7.0))
        bs, bw = np.asarray(gs.resize((self.W, self.H), Image.BILINEAR), dtype=np.float32), np.asarray(gw.resize((self.W, self.H), Image.BILINEAR), dtype=np.float32)
        bgain = 1.0 + 0.28 * macro_w + 0.42 * payoff_w * (0.45 + 0.55 * pulse)
        tnp = np.asarray(top_img, dtype=np.float32)
        top_rgba = Image.fromarray(np.clip(tnp + bgain * (0.30 * bs + 0.18 * bw) * (1.0 - 0.56 * (tnp / 255.0)), 0, 255).astype(np.uint8)).convert("RGBA")

        if t >= 1.72:
            tin, talp = float(ease_out_back(np.clip((t - 1.75) / 0.85, 0, 1), 0.42)), float(smoothstep(1.72, 2.22, t))
            if talp > 0.02:
                sw_a = -0.28 + 0.055 * math.sin(omega * t * 2.0 - 0.5) + 0.03 * gust_w * math.sin(t * 4.5)
                kb, ceb = np.array([12.0, -206.0, 86.0], dtype=np.float32), np.array([86.0 + 8.0 * math.sin(sw_a), -268.0, 118.0], dtype=np.float32)
                csx, csy, _, _ = project(np.einsum("ni,ji->nj", xform(np.stack([kb, ceb], axis=0)), R_cam))
                p0, p1 = (float(csx[0]), float(csy[0])), (float(csx[1]), float(csy[1]))
                cl_img = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
                mid = ((p0[0] + p1[0]) * 0.5 - 5.0 * self.scale_k, (p0[1] + p1[1]) * 0.5 + 10.0 * self.scale_k)
                cpts = [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * mid[0] + u ** 2 * p1[0], (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * mid[1] + u ** 2 * p1[1]) for u in np.linspace(0, 1, 13)]
                ImageDraw.Draw(cl_img).line(cpts, fill=(255, 243, 232, int(round(195 * talp))), width=max(1, int(round(2 * self.scale_k))))
                top_rgba.alpha_composite(cl_img)
                tws, ths = TAG_W * tin, TAG_H * tin
                Rt = (rot_z(sw_a) @ rot_y(-0.18 + 0.06 * math.sin(omega * t * 2.0))).astype(np.float32)
                lc = np.array([[-12, ths * 0.5, 0], [tws - 12, ths * 0.5, 0], [tws - 12, -ths * 0.5, 0], [-12, -ths * 0.5, 0]], dtype=np.float32)
                tsx, tsy, _, _ = project(np.einsum("ni,ji->nj", xform(ceb[None, :] + np.einsum("ni,ji->nj", lc, Rt)), R_cam))
                coeffs = perspective_coeffs([(float(tsx[j]), float(tsy[j])) for j in range(4)], [(0, 0), (float(self.tag_tex["w"]), 0), (float(self.tag_tex["w"]), float(self.tag_tex["h"])), (0, float(self.tag_tex["h"]))])
                hs = (0.34 + 0.78 * payoff_w * (0.55 + 0.45 * pulse)) * talp
                hw_img = self.tag_tex["halo"].transform((self.W, self.H), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BILINEAR)
                r_h, g_h, b_h, a_h = hw_img.split()
                top_rgba.alpha_composite(Image.merge("RGBA", (r_h, g_h, b_h, a_h.point(lambda v: int(min(255, v * hs))))))
                bw_img = self.tag_tex["base"].transform((self.W, self.H), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
                if talp < 0.99:
                    r_b, g_b, b_b, a_b = bw_img.split()
                    bw_img = Image.merge("RGBA", (r_b, g_b, b_b, a_b.point(lambda v: int(v * talp))))
                top_rgba.alpha_composite(bw_img)

        tr, tg, tb = THEME["text"]
        ui_layer = None
        ui_draw = None

        def get_ui():
            nonlocal ui_layer, ui_draw
            if ui_layer is None:
                ui_layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
                ui_draw = ImageDraw.Draw(ui_layer)
            return ui_draw

        if 1.75 <= t <= 4.35 and OPENING_TEXT:
            oi, oo = float(smoothstep(1.80, 2.85, t)), 1.0 - float(smoothstep(3.30, 4.25, t))
            if oi * oo > 0.02:
                od = get_ui()
                ws = [self.caption_font.getlength(c) for c in OPENING_TEXT]
                tk_s = 1.4 * self.scale_k
                ox = (self.W - (sum(ws) + tk_s * max(0, len(OPENING_TEXT) - 1))) * 0.5
                oy = max(36.0 * self.scale_k, self.CY - 448.0 * (self.FOCAL / 920.0)) - 6.0 * (1.0 - oi)
                for ch, cw in zip(OPENING_TEXT, ws):
                    od.text((ox, oy), ch, font=self.caption_font, fill=(tr, tg, tb, int(round(244 * oi * oo))))
                    ox += cw + tk_s

        if t >= 11.05 and CLOSING_TEXT:
            td = 1.75
            nc = int(math.floor(np.clip((t - 11.10) / td, 0, 1) * len(CLOSING_TEXT) + 1e-6))
            ef = 1.0 - float(smoothstep(14.70, 14.98, t))
            if ef > 0.02:
                cd = get_ui()
                ws = [self.caption_font.getlength(c) for c in CLOSING_TEXT]
                tk_s = 1.6 * self.scale_k
                tw_t = sum(ws) + tk_s * max(0, len(CLOSING_TEXT) - 1)
                cx = (self.W - (tw_t + 26.0 * self.scale_k)) * 0.5
                cy = min(self.H - 64.0 * self.scale_k, self.CY + 448.0 * (self.FOCAL / 880.0))
                cur_x = cx
                for ci in range(nc):
                    cd.text((cur_x, cy), CLOSING_TEXT[ci], font=self.caption_font, fill=(tr, tg, tb, int(round(248 * ef * (0.92 + 0.08 * pulse)))))
                    cur_x += ws[ci] + tk_s
                t_done = 11.10 + td
                co = 1.0 - float(smoothstep(t_done + 0.10, t_done + 0.40, t))
                if co > 0.05 and ((nc < len(CLOSING_TEXT)) or (math.sin((t - 11.10) * 9.0) > -0.15)):
                    cd.rectangle([cur_x + 3.0 * self.scale_k, cy + 4.0 * self.scale_k, cur_x + 6.0 * self.scale_k, cy + 32.0 * self.scale_k], fill=(255, 243, 232, int(round(225 * co * ef))))
                hi = float(smootherstep(t_done + 0.16, t_done + 0.58, t))
                if hi > 0.02:
                    bt = 0.5 + 0.5 * math.sin((t - t_done) * 4.4)
                    hs = (0.58 + 0.09 * (bt ** 1.4)) * hi * self.scale_k
                    hr, hg, hb = THEME["heart"]
                    hx, hy = cx + tw_t + 20.0 * self.scale_k, cy + 20.0 * self.scale_k
                    pad_h = max(24, int(round(36 * self.scale_k)))
                    hb_img = Image.new("RGBA", (pad_h * 2, pad_h * 2), (0, 0, 0, 0))
                    draw_heart(ImageDraw.Draw(hb_img), pad_h, pad_h, hs * 1.35, (hr, hg, hb, int(round(135 * hi * ef))))
                    hb_img = hb_img.filter(ImageFilter.GaussianBlur(radius=3.5 * self.scale_k))
                    top_rgba.alpha_composite(hb_img, (int(round(hx - pad_h)), int(round(hy - pad_h))))
                    draw_heart(cd, hx, hy, hs, (hr, hg, hb, int(round(250 * hi * ef))))

        if ui_layer is not None:
            top_rgba.alpha_composite(ui_layer)

        return top_rgba.convert("RGB")


def export_mp4(out_name="output.mp4"):
    ffmpeg = shutil.which("ffmpeg") or next((p for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg") if os.path.exists(p)), None)
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found. Install FFmpeg to use --export, or run without flags for live playback.")
    scene = BouquetScene(width=1080, height=1920, high_density=True)
    total = int(FPS * DURATION)
    out_path = (Path(__file__).resolve().parent / out_name).resolve()
    cmd = [ffmpeg, "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(total):
        proc.stdin.write(scene.render_image(i / float(FPS)).tobytes())
        if (i + 1) % 45 == 0 or i + 1 == total:
            print(f"Exported frame {i + 1}/{total}")
    proc.stdin.close(); proc.wait()
    print(f"Saved {out_path}")


def run_live_window():
    import tkinter as tk
    try:
        from PIL import ImageTk
    except Exception:
        ImageTk = None

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")
    root = tk.Tk()
    is_legacy_tk = tk.TkVersion < 8.6
    use_ppm = is_legacy_tk or (ImageTk is None)

    # Compute a clean 9:16 vertical window (up to 540x960) fitted smoothly to the user's screen height
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    max_h = min(960, max(560, int(screen_h * 0.86)))
    H = (max_h // 2) * 2
    W = (int(round(H * 9.0 / 16.0)) // 2) * 2
    if W > int(screen_w * 0.90):
        W = (int(screen_w * 0.90) // 2) * 2
        H = (int(round(W * 16.0 / 9.0)) // 2) * 2

    # Render at full native 2x Retina / HiDPI resolution and downsample cleanly with Image.LANCZOS
    # (never upscaling a low-res canvas) so ASCII petals, 'for you' tag, and text stay razor-sharp!
    try:
        tk_scale = float(root.tk.call("tk", "scaling"))
    except Exception:
        tk_scale = 1.0
    render_scale = 2 if (sys.platform == "darwin" or tk_scale > 1.35) else 2
    RW, RH = min(1080, W * render_scale), min(1920, H * render_scale)
    scene = BouquetScene(width=RW, height=RH, high_density=False)

    root.title("Pink Bouquet")
    root.configure(bg="#000000")
    pos_x = max(0, (screen_w - W) // 2)
    pos_y = max(0, (screen_h - H) // 2)
    root.geometry(f"{W}x{H}+{pos_x}+{pos_y}")

    canvas = tk.Canvas(root, width=W, height=H, bg="#000000", bd=0, highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    ppm_header = f"P6 {W} {H} 255\n".encode("ascii")

    def render_display_frame(t_sec):
        hi_img = scene.render_image(t_sec)
        if hi_img.width != W or hi_img.height != H:
            return hi_img.resize((W, H), Image.Resampling.LANCZOS)
        return hi_img

    def to_photo(pil_img):
        if pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")
        if use_ppm:
            return tk.PhotoImage(data=ppm_header + pil_img.tobytes(), format="PPM")
        return ImageTk.PhotoImage(pil_img)

    # Render and blit Frame 0 centered on the canvas before entering mainloop
    first_photo = to_photo(render_display_frame(0.0))
    img_id = canvas.create_image(W // 2, H // 2, anchor="center", image=first_photo)
    canvas.image = first_photo
    state = {"t0": time.perf_counter(), "photo": first_photo}

    # Bring window forward and force macOS Aqua / legacy Tk 8.5 initial paint
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)
    root.update_idletasks()
    root.update()
    if sys.platform == "darwin" and is_legacy_tk:
        root.geometry(f"{W + 1}x{H}+{pos_x}+{pos_y}")
        root.update_idletasks()
        root.geometry(f"{W}x{H}+{pos_x}+{pos_y}")
        root.update()
    else:
        root.resizable(False, False)

    def release_topmost():
        try:
            root.attributes("-topmost", False)
            if sys.platform == "darwin" and is_legacy_tk:
                root.geometry(f"{W + 1}x{H}+{pos_x}+{pos_y}")
                root.update_idletasks()
                root.geometry(f"{W}x{H}+{pos_x}+{pos_y}")
        except tk.TclError:
            pass

    def replay(_e=None):
        state["t0"] = time.perf_counter()

    root.bind("<Escape>", lambda _e: root.destroy())
    root.bind("r", replay); root.bind("R", replay); canvas.bind("<Button-1>", replay)

    frame_ms = int(round(1000.0 / FPS))

    def tick():
        try:
            t_start = time.perf_counter()
            photo = to_photo(render_display_frame(t_start - state["t0"]))
            canvas.itemconfig(img_id, image=photo)
            canvas.image = photo
            state["photo"] = photo
            if is_legacy_tk:
                canvas.update_idletasks()
            delay = max(4, frame_ms - int((time.perf_counter() - t_start) * 1000))
            root.after(delay, tick)
        except tk.TclError:
            pass

    state["t0"] = time.perf_counter()
    root.after(80, release_topmost)
    root.after(frame_ms, tick)
    root.mainloop()


def main():
    if "--export" in sys.argv:
        export_mp4()
    elif "--preview" in sys.argv:
        out_dir = Path(sys.argv[sys.argv.index("--preview") + 1] if len(sys.argv) > sys.argv.index("--preview") + 1 else "clean_previews")
        out_dir.mkdir(parents=True, exist_ok=True)
        # Render at 2x native Retina (1080x1920) and downsample via Image.LANCZOS to 540x960 preview!
        scene = BouquetScene(width=1080, height=1920, high_density=False)
        for pt in (0.0, 2.9, 13.6):
            hi = scene.render_image(pt)
            hi.resize((540, 960), Image.Resampling.LANCZOS).save(out_dir / f"clean_retina_540x960_t{pt:04.1f}.png")
            if pt == 13.6:
                hi.save(out_dir / "clean_native_1080x1920_t13.6.png")
        print(f"Saved crisp Retina previews in {out_dir}")
    else:
        run_live_window()


if __name__ == "__main__":
    main()
