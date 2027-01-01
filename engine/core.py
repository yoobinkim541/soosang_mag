# -*- coding: utf-8 -*-
"""Core render helpers (reel 1080x1920 30fps + feed slides 1080x1350/1440)."""
import os, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

# Repository root (one level above engine/)
ROOT = str(Path(__file__).resolve().parent.parent)
W, H, FPS = 1080, 1920, 30

# palette
BG = (14, 15, 18)        # #0E0F12
OFF = (246, 244, 239)    # #F6F4EF
LIME = (200, 255, 46)    # #C8FF2E
COBALT = (59, 130, 246)  # #3B82F6
ORANGE = (255, 92, 46)   # urgency accent
MUTED = (150, 154, 162)

_fonts = {}

def font(weight, size):
    key = (weight, int(size))
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(f"{ROOT}/fonts/Pretendard-{weight}.otf", int(size))
    return _fonts[key]

# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def seg(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t0 else 0.0
    return clamp((t - t0) / (t1 - t0))

def ease_out_cubic(t):
    t = clamp(t); return 1 - (1 - t) ** 3

def ease_out_quart(t):
    t = clamp(t); return 1 - (1 - t) ** 4

def ease_out_expo(t):
    t = clamp(t)
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)

def ease_in_out_cubic(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2

def ease_in_out_sine(t):
    t = clamp(t); return -(math.cos(math.pi * t) - 1) / 2

def ease_out_back(t, s=1.70158):
    t = clamp(t); t -= 1
    return t * t * ((s + 1) * t + s) + 1

def lerp(a, b, t):
    return a + (b - a) * t

def anim(t, t0, dur, fn=ease_out_cubic):
    return fn(seg(t, t0, t0 + dur))

# ---------------------------------------------------------------- sprites
class Sprite:
    __slots__ = ("img", "baseline", "width", "height", "padx", "label")
    def __init__(self, img, baseline, width, padx=0, label=None):
        self.label = label          # (text, color) — 자동 검사용
        self.img = img
        self.baseline = baseline
        self.width = width
        self.height = img.height
        self.padx = padx

_sprite_cache = {}

def text_sprite(text, weight, size, color, pad=None, tracking=0.0, cache=True):
    """RGBA sprite of single-line text, drawn with anchor left-baseline.
    Returned Sprite records the baseline y inside the image."""
    if tracking == 0.0 and cache:
        key = ("t", text, weight, int(size), color)
        if key in _sprite_cache:
            return _sprite_cache[key]
    f = font(weight, size)
    asc, desc = f.getmetrics()
    if tracking == 0.0:
        w = f.getlength(text)
    else:
        w = sum(f.getlength(ch) for ch in text) + tracking * max(0, len(text) - 1)
    pad = int(size * 0.28) if pad is None else pad
    iw = int(math.ceil(w + 2 * pad))
    ih = int(math.ceil(asc + desc + 2 * pad))
    img = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = pad + asc
    if tracking == 0.0:
        d.text((pad, base), text, font=f, fill=color + (255,), anchor="ls")
    else:
        x = pad
        for ch in text:
            d.text((x, base), ch, font=f, fill=color + (255,), anchor="ls")
            x += f.getlength(ch) + tracking
    sp = Sprite(img, base, w, pad, (text, color))
    if tracking == 0.0 and cache:
        _sprite_cache[key] = sp
    return sp

def stroke_sprite(text, weight, size, fill_rgba, stroke_rgba, stroke_width):
    f = font(weight, size)
    asc, desc = f.getmetrics()
    w = f.getlength(text)
    pad = int(size * 0.28) + stroke_width
    iw = int(math.ceil(w + 2 * pad)); ih = int(math.ceil(asc + desc + 2 * pad))
    img = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = pad + asc
    d.text((pad, base), text, font=f, fill=fill_rgba, anchor="ls",
           stroke_width=stroke_width, stroke_fill=stroke_rgba)
    return Sprite(img, base, w, pad)

AUDIT = None        # 목록을 넣어 두면 paste가 글자별 (문구, 대비, bbox)를 기록한다(slides.py)

def luminance(rgb):
    c = np.asarray(rgb, np.float64) / 255
    return np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) @ [0.2126, 0.7152, 0.0722]

def _audit(canvas, img, px, py, label):
    """글자가 놓일 자리의 배경과 글자색의 WCAG 대비. 배경은 글자색에 가까운 쪽 5% 지점을 쓴다."""
    x0, y0, x1, y1 = img.getchannel("A").getbbox()
    box = (px + x0, py + y0, px + x1, py + y1)
    bg, fg = luminance(np.asarray(canvas.crop(box).convert("RGB")).reshape(-1, 3)), float(luminance(label[1]))
    worst = np.percentile(bg, 95 if fg > bg.mean() else 5)
    hi, lo = max(fg, worst), min(fg, worst)
    AUDIT.append((label[0], (hi + 0.05) / (lo + 0.05), box))

def paste(canvas, sp, x, y_base, alpha=1.0, dx=0.0, dy=0.0, scale=1.0,
          anchor="l", rot=None):
    """Paste a sprite on an RGB or RGBA canvas. x/y_base is the baseline anchor."""
    if alpha <= 0.003:
        return
    img = sp.img
    bl = sp.baseline
    w = sp.width
    padx = sp.padx
    if scale != 1.0:
        nw = max(1, int(img.width * scale)); nh = max(1, int(img.height * scale))
        img = img.resize((nw, nh), Image.LANCZOS)
        bl *= scale; w *= scale; padx *= scale
    if anchor == "r":
        x = x - w
    elif anchor == "c":
        x = x - w / 2
    px = int(round(x - padx + dx)); py = int(round(y_base + dy - bl))
    if rot is not None:
        # rotate RGBA sprite around its own centre
        r = img.rotate(rot, resample=Image.BICUBIC, expand=True)
        cx = px + img.width / 2; cy = py + img.height / 2
        px = int(round(cx - r.width / 2)); py = int(round(cy - r.height / 2))
        img = r
    if AUDIT is not None and sp.label:
        _audit(canvas, img, px, py, sp.label)
    if alpha >= 0.997:
        canvas.paste(img, (px, py), img)
    else:
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        canvas.paste(img, (px, py), a)

# ---------------------------------------------------------------- shapes
def rounded_sprite(w, h, radius, fill=None, border=None, bw=0, ss=3):
    """Supersampled rounded rectangle RGBA sprite."""
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=radius * ss,
                        fill=fill, outline=border, width=bw * ss)
    return img.resize((w, h), Image.LANCZOS)

def rgba_img(img_rgba, alpha=1.0):
    if alpha >= 0.997:
        return img_rgba
    out = img_rgba.copy()
    a = out.getchannel("A").point(lambda v: int(v * alpha))
    out.putalpha(a)
    return out

# ---------------------------------------------------------------- background
def _make_glow(color, size=1400, power=0.165, sigma=0.36):
    cy, cx = np.mgrid[0:size, 0:size].astype(np.float32)
    r2 = ((cx - size / 2) ** 2 + (cy - size / 2) ** 2) / (size / 2) ** 2
    alpha = np.exp(-r2 / (2 * sigma * sigma))
    a = (alpha * power * 255).clip(0, 255).astype(np.uint8)
    rgb = np.zeros((size, size, 3), np.uint8)
    rgb[:, :, 0] = color[0]; rgb[:, :, 1] = color[1]; rgb[:, :, 2] = color[2]
    return Image.fromarray(rgb, "RGB"), Image.fromarray(a, "L")

def _grain(shape, amp, seed):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amp, shape).astype(np.float32)
    return n

def make_background_dark(seed=7, H=H):
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    xx = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :, None]
    top = np.array([21, 23, 29], np.float32)
    bot = np.array([9, 10, 13], np.float32)
    arr = top * (1 - yy) + bot * yy
    arr = np.broadcast_to(arr, (H, W, 3)).copy()
    # subtle horizontal lift toward upper-left
    arr += (np.clip(1 - yy * 2.2, 0, 1) * np.clip(1 - xx * 0.9, 0, 1)) * np.array([7, 8, 10], np.float32)
    # vignette
    vy = (np.abs(yy[..., 0] - 0.5) * 2) ** 2
    vx = (np.abs(np.linspace(-1, 1, W, dtype=np.float32))[None, :]) ** 2
    vig = 1 - 0.28 * np.clip(vy * 0.9 + vx * 0.55 - 0.25, 0, 1)
    arr *= vig[..., None]
    # grain
    arr += _grain((H, W, 1), 2.6, seed)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")

def make_background_light(seed=11, H=H):
    base = np.array(OFF, np.float32)
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    arr = np.zeros((H, W, 3), np.float32) + base
    arr -= (yy * 10)[..., None]                      # slightly warmer/deeper at bottom
    arr -= (np.abs(xx) ** 2 * 4)[..., None]
    arr += _grain((H, W, 1), 2.2, seed)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")

class Backgrounds:
    def __init__(self, h=H):
        self.h = h
        self.dark = make_background_dark(H=h)
        self.light = make_background_light(H=h)
        self.glow_lime = _make_glow(LIME, 1400, 0.20, 0.34)
        self.glow_cobalt = _make_glow(COBALT, 1500, 0.16, 0.36)
        self.glow_orange = _make_glow(ORANGE, 1200, 0.13, 0.34)
        self.glow_lime_light = _make_glow(LIME, 1400, 0.62, 0.33)

    @staticmethod
    def _blob(canvas, blob, cx, cy, alpha=1.0):
        rgb, a = blob
        if alpha < 0.997:
            a = a.point(lambda v: int(v * alpha))
        x = int(cx - rgb.width / 2); y = int(cy - rgb.height / 2)
        canvas.paste(rgb, (x, y), a)

    def dark_canvas(self, t, theme_glow="lime"):
        c = self.dark.copy()
        if self.h != H:          # 피드 슬라이드: 글로우 고정 위치
            self._blob(c, self.glow_cobalt, 120, self.h - 130, 0.9)
            self._blob(c, self.glow_orange if theme_glow == "orange" else self.glow_lime, 830, 250, 1.0)
            return c
        cx = 830 + 110 * math.sin(t * 0.55 + 0.4)
        cy = 380 + 70 * math.cos(t * 0.42)
        self._blob(c, self.glow_cobalt, 120 + 60 * math.sin(t * 0.33), 1700 + 50 * math.cos(t * 0.5), 0.9)
        if theme_glow == "lime":
            self._blob(c, self.glow_lime, cx, cy, 1.0)
        elif theme_glow == "orange":
            self._blob(c, self.glow_orange, cx, cy, 1.0)
        return c

    def light_canvas(self, t):
        c = self.light.copy()
        if self.h != H:
            self._blob(c, self.glow_lime_light, 860, 220, 1.0)
            return c
        cx = 860 + 80 * math.sin(t * 0.55 + 0.4)
        cy = 300 + 50 * math.cos(t * 0.42)
        self._blob(c, self.glow_lime_light, cx, cy, 1.0)
        return c

def rounded_top_mask():
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, W - 1, H + 160), radius=60, fill=255,
                        corners=(True, True, False, False))
    return m
