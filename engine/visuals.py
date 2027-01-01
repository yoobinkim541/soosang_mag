# -*- coding: utf-8 -*-
"""배경과 히어로: 포스터(켄번즈 + 패럴랙스 + 스크림) 또는 3D 타이포. 모두 t만의 순수 함수."""
import math
from PIL import ImageChops, ImageFilter, ImageOps
from core import *

CAM = 60                                    # depth 1.0 레이어의 최대 시차(px)
FOCAL = 2400


def duotone(img, shadow=BG, highlight=OFF, mix=0.6):
    """휘도를 2색 램프로 바꿔 원본과 섞는다."""
    ramp = ImageOps.colorize(ImageOps.autocontrast(ImageOps.grayscale(img), cutoff=1), shadow, highlight)
    return Image.blend(img, ramp, mix)


def project(img, center, scale=1.0, rot=0.0, yaw=0.0, size=None):
    """이미지를 3D로 기울여(yaw, 도) center에 투영한다 -> (결과, 좌상단 좌표).

    size를 주면 그 크기의 캔버스를 꽉 채우고, 없으면 둘레에 맞춘다. 소수 픽셀까지 보간해 느린 이동도 떨리지 않는다."""
    w, h = img.size
    cr, sr, cy, sy = (f(math.radians(a)) for a in (rot, yaw) for f in (math.cos, math.sin))
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    dst = []
    for u, v in src:
        x, y = (u - w / 2) * scale, (v - h / 2) * scale
        x, y = x * cr - y * sr, x * sr + y * cr
        k = FOCAL / (FOCAL + x * sy)
        dst.append((center[0] + x * cy * k, center[1] + y * k))
    ox = oy = 0
    if size is None:
        ox, oy = math.floor(min(p[0] for p in dst)), math.floor(min(p[1] for p in dst))
        size = math.ceil(max(p[0] for p in dst)) - ox, math.ceil(max(p[1] for p in dst)) - oy
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        x, y = x - ox, y - oy
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        B += [u, v]
    return img.transform(size, Image.PERSPECTIVE, np.linalg.solve(A, B).tolist(), Image.BILINEAR), (ox, oy)


def scrim_mask(w, h, start, full, max_alpha=0.94, top=0.62):
    """start(비율)에서 시작해 full에서 가장 짙어지는 하단 그라데이션. 상단 헤더 뒤에도 옅게 깐다."""
    y = np.linspace(0, 1, h)
    a = np.clip((y - start) / (full - start), 0, 1)
    a = np.maximum(a * a * (3 - 2 * a) * max_alpha, top * np.clip(1 - y * h / 380, 0, 1) ** 0.6)
    return Image.fromarray(np.broadcast_to((a * 255).astype(np.uint8)[:, None], (h, w)).copy(), "L")


def camera(u):
    """장면 진행률 u(0~1)의 카메라 위치(-1~1)"""
    return math.sin(math.pi * (u - 0.5)), 0.6 * math.cos(math.pi * u)


def put(c, img, x, y, depth, cam, **kw):
    """depth만큼 카메라 반대쪽으로 밀어 합성. 가까운(depth가 큰) 층일수록 많이 움직인다."""
    out, pos = project(img, (x - cam[0] * CAM * depth, y - cam[1] * CAM * depth), **kw)
    c.paste(out, pos, out)


class Poster:
    """포스터를 잘라 내지 않고 3D 카드로 띄운다. 뒤에는 같은 이미지를 흐리게 깔아 천천히 확대한다(켄번즈)."""

    def __init__(self, img, lay, tone, accent):
        self.lay = lay
        w, h = lay.w, lay.h
        if tone != "none":
            img = duotone(img, BG, accent if tone == "lime" else OFF)
        photo = ImageOps.fit(img, (int(w * 1.2), int(h * 1.2)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(60))
        self.photo = Image.blend(Image.new("RGB", photo.size, BG), photo, 0.42)
        k = min(880 / img.width, lay.card_h / img.height)
        card = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
        cw, ch = card.size
        self.card = Image.new("RGBA", (cw + 4, ch + 4), (0, 0, 0, 0))            # 가장자리 계단 방지용 여백
        self.card.paste(card, (2, 2), rounded_sprite(cw, ch, 20, fill=(255,) * 4).getchannel("A"))
        pad = 90
        a = Image.new("L", (cw + 2 * pad, ch + 2 * pad), 0)
        ImageDraw.Draw(a).rounded_rectangle((pad, pad, pad + cw, pad + ch), 20, fill=170)
        self.shadow = Image.new("RGBA", a.size, (0, 0, 0, 0))
        self.shadow.putalpha(a.filter(ImageFilter.GaussianBlur(34)))
        self.scrim = scrim_mask(w, h, *lay.scrim)
        self.tint = Image.new("RGB", (w, h), BG)

    def render(self, u, swing):
        """u: 장면 진행률, swing: 등장 직후 1→0으로 줄어드는 회전량"""
        w, h, y = self.lay.w, self.lay.h, self.lay.hero_y
        cam = camera(u)
        zoom = lerp(1.08, 1.20, ease_in_out_sine(u)) / 1.2
        c, _ = project(self.photo, (w / 2 - cam[0] * CAM * 0.2, h / 2 - cam[1] * CAM * 0.2), zoom,
                       rot=0.5 * cam[0], yaw=1.2 * cam[0], size=(w, h))
        c.paste(self.tint, (0, 0), self.scrim)
        pose = dict(scale=1 + 0.03 * u, yaw=10 * cam[0] - 30 * swing)
        put(c, self.shadow, w / 2, y + 26, 0.15, cam, **pose)
        put(c, self.card, w / 2, y, 0.5, cam, **pose)
        return c


class Type3D:
    """포스터가 없을 때의 히어로. 큰 글자 뒤로 외곽선이 깊이별로 늘어서 카메라를 따라 벌어진다."""
    LAYERS = 5

    def __init__(self, text, size, maxw, canvas, lay, accent):
        self.canvas, self.lay = canvas, lay           # canvas(t): 글로우 배경
        while font("Black", size).getlength(text) > maxw:
            size -= 4
        f = font("Black", size)
        x0, y0, x1, y1 = f.getbbox(text, anchor="ls")
        pad = 12
        box = (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)

        def mask(stroke):
            m = Image.new("L", box, 0)
            ImageDraw.Draw(m).text((pad - x0, pad - y0), text, font=f, fill=255, anchor="ls", stroke_width=stroke)
            return m

        solid = mask(0)
        shade = np.linspace(1.0, 0.72, box[1])[:, None, None] * np.array(accent)
        self.solid = Image.fromarray(np.broadcast_to(shade, (box[1], box[0], 3)).astype(np.uint8), "RGB").convert("RGBA")
        self.solid.putalpha(solid)
        edge = ImageChops.subtract(mask(3), solid)
        self.outline = Image.new("RGBA", box, accent + (0,))
        self.outline.putalpha(edge)

    def render(self, t, u, swing):
        c = self.canvas(t)
        cam = camera(u)
        yaw = 9 * cam[0] - 34 * swing
        x, y = self.lay.w / 2, self.lay.hero_y
        for i in range(self.LAYERS, 0, -1):           # 먼 층부터
            k = i / self.LAYERS
            put(c, rgba_img(self.outline, 0.62 * (1 - k) + 0.12), x + 52 * k, y - 46 * k, 0.5 - 0.9 * k, cam,
                scale=1 - 0.05 * k, yaw=yaw)
        put(c, self.solid, x, y, 0.5, cam, scale=1 + 0.03 * u, yaw=yaw)
        return c
