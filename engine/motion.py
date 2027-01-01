# -*- coding: utf-8 -*-
"""모션 컴포넌트: 스프링, 글자/단어 스태거 리빌, 오도미터 카운터, 장면 전환."""
import math
from PIL import Image, ImageDraw, ImageFilter
from core import *


def spring(u, damping=8.0, freq=0.8):
    """감쇠 진동 0→1. 중간에 1을 넘었다가 u=1에서 정확히 1로 끝난다."""
    u = clamp(u)
    return 1 - math.exp(-damping * u) * math.cos(2 * math.pi * freq * u) * (1 - u)


class TextReveal:
    """글자 또는 단어 단위 스태거 등장. 다 끝나면 원래 한 줄 스프라이트를 그대로 그린다."""

    def __init__(self, sprite, text, weight, size, color, by="char", stagger=0.022, dur=0.5):
        self.sp, self.stagger, self.dur = sprite, stagger, dur
        f = font(weight, size)
        parts = list(text) if by == "char" else [w + " " for w in text.split(" ")]
        self.units, done = [], ""
        for p in parts:
            if p.strip():
                self.units.append((f.getlength(done), text_sprite(p.rstrip(), weight, size, color)))
            done += p
        self.total = dur + stagger * (len(self.units) - 1)

    def draw(self, c, x, y, t, mask=True, rise=None):
        if t <= 0:
            return
        if t >= self.total:
            paste(c, self.sp, x, y)
            return
        for i, (dx, sp) in enumerate(self.units):
            u = (t - i * self.stagger) / self.dur
            if u <= 0:
                continue
            e = spring(u)
            if mask:                                  # 글줄 아래 경계 밖은 잘라 낸다
                off = int(round((1 - e) * sp.baseline * (rise or 0.9)))
                h = sp.height - max(0, off)
                part = Sprite(sp.img.crop((0, 0, sp.img.width, h)), sp.baseline, sp.width, sp.padx)
                paste(c, part, x + dx, y + off)
            else:
                paste(c, sp, x + dx, y, alpha=clamp(u * 3), dy=(1 - e) * (rise or 28),
                      rot=-2 * (1 - e) if u < 1 else None)


class NumberRoll:
    """자릿수별 오도미터. 자리는 최종 숫자 위치에 고정되고 t=end에서 정확히 멈춘다."""

    def __init__(self, text, weight, size, color):
        self.final = text_sprite(text, weight, size, color)
        f = font(weight, size)
        self.cell = int(size * 1.02)
        self.cap = int(size * 0.76)                   # 기준선 위로 보이는 창 높이
        self.slot = int(max(f.getlength(str(n)) for n in range(10))) + 4
        strip = Image.new("RGBA", (self.slot, self.cell * 11 + self.cell), (0, 0, 0, 0))
        d = ImageDraw.Draw(strip)
        for n in range(12):
            d.text((self.slot / 2, self.cap + n * self.cell), str(n % 10), font=f, fill=color + (255,), anchor="ms")
        self.strip = strip
        self.static, self.digits = [], []
        for i, ch in enumerate(text):
            x0 = f.getlength(text[:i])
            if ch.isdigit():
                self.digits.append((x0 + f.getlength(ch) / 2, int(ch)))
            elif ch.strip():
                self.static.append((x0, text_sprite(ch, weight, size, color)))

    def draw(self, c, x, y, t, start, end):
        if t < start:
            return
        if t >= end:
            paste(c, self.final, x, y)
            return
        a = anim(t, start, 0.12)
        for dx, sp in self.static:
            paste(c, sp, x + dx, y, alpha=a)
        n = len(self.digits)
        for i, (cx, digit) in enumerate(self.digits):
            # 왼쪽 자리부터 멈추고 마지막 자리가 end에 멈춘다
            stop = start + (end - start) * (0.62 + 0.38 * (i + 1) / n)
            pos = (digit + 10 * (1 + i // 2)) * ease_out_cubic(seg(t, start, stop))
            top = int((pos % 10) * self.cell)
            win = self.strip.crop((0, top, self.slot, top + self.cap + 4))
            win = rgba_img(win, a)
            c.paste(win, (int(round(x + cx - self.slot / 2)), int(round(y - self.cap))), win)


# ---------------------------------------------------------------- transitions
def _blur(img, radius):
    """1/4 해상도에서 흐려 속도를 확보한 가우시안 블러"""
    if radius < 0.5:
        return img
    small = img.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(radius / 4))
    return small.resize((W, H), Image.BICUBIC)


def slide_up(prev, cur, e):
    """다음 지면이 아래에서 올라와 덮고, 이전 지면은 절반 속도로 밀려난다."""
    out = Image.new("RGB", (W, H))
    off = int(round((1 - e) * H))
    out.paste(prev, (0, (off - H) // 2))
    out.paste(cur, (0, off))
    return out


def wipe_left(prev, cur, e):
    """다음 지면이 왼쪽에서 오른쪽으로 펼쳐진다."""
    out = prev.copy()
    edge = int(round(e * W))
    if edge:
        out.paste(cur.crop((0, 0, edge, H)), (0, 0))
    return out


def iris(prev, cur, e, center=(W // 2, 640)):
    """원형으로 열린다."""
    out = prev.copy()
    cx, cy = center
    r = e * (math.hypot(max(cx, W - cx), max(cy, H - cy)) + 20)
    m = Image.new("L", (W // 2, H // 2), 0)
    ImageDraw.Draw(m).ellipse([v / 2 for v in (cx - r, cy - r, cx + r, cy + r)], fill=255)
    out.paste(cur, (0, 0), m.resize((W, H), Image.BILINEAR))
    return out


def blur(prev, cur, e, radius=36):
    return Image.blend(_blur(prev, radius * e), _blur(cur, radius * (1 - e)), e)


TRANSITIONS = {"slide_up": (slide_up, 0.46), "wipe_left": (wipe_left, 0.42), "blur": (blur, 0.40), "iris": (iris, 0.48)}
