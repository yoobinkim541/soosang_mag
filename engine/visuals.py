# -*- coding: utf-8 -*-
"""공식 포스터. 지면 폭을 꽉 채운 창 안에서 사진만 천천히 움직인다. 모두 t만의 순수 함수."""
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d
from core import *
from layout import M

ZOOM = 1.10                                 # 가로 포스터의 시작 배율. 1.0(온전한 포스터)으로 끝난다
TALLEST = 1.8                               # 이보다 긴 세로 이미지(웹 상세 페이지 등)는 윗부분만 쓴다


def empty_slot(name):
    """--guide에서 포스터가 들어갈 자리를 보여 주는 안내 그림(16:9). 게시용 결과물에는 나오지 않는다"""
    w, h = 1080, 608
    img = Image.new("RGB", (w, h), (32, 34, 41))
    d = ImageDraw.Draw(img)
    for x, sx in ((M, 1), (w - M, -1)):                     # 네 모서리 재단선
        for y, sy in ((M, 1), (h - M, -1)):
            d.line((x, y, x + 56 * sx, y), fill=MUTED, width=3)
            d.line((x, y, x, y + 56 * sy), fill=MUTED, width=3)
    for text, weight, size, color, y in (("공모전 포스터", "ExtraBold", 72, OFF, 292), (name, "SemiBold", 36, LIME, 356),
                                         ("가로·세로 모두 가능, 긴 변 1000px 이상", "Medium", 30, MUTED, 408)):
        while font(weight, size).getlength(text) > w - 4 * M:
            size -= 2
        d.text((w / 2, y), text, font=font(weight, size), fill=color, anchor="ms")
    return img


class Poster:
    """가로 포스터는 폭을 꽉 채우고, 세로·정사각 포스터는 통째로 세우고 양옆을 가장자리 색으로 채운다.

    릴스에서 세로 포스터는 폭을 채운 윗부분(제목)에서 시작해 전체가 보이도록 빠진다.
    어떤 비율이든 슬라이드와 같은 온전한 구도에서 멈추므로 마지막엔 글자가 잘리지 않는다."""

    def __init__(self, img, lay):
        w = self.w = lay.w
        full = min(round(w * img.height / img.width), round(w * TALLEST))
        photo = img.crop((0, 0, img.width, full * img.width / w)).resize((w, full), Image.LANCZOS)
        self.h = min(full, lay.photo_h)
        self.tall = full > lay.photo_h * 1.1                # 10%까지는 아래를 조금 잘라 폭을 채운다
        if self.tall:
            self.zoom = full / self.h
            # 양옆은 좌우 가장자리 색을 높이마다 이어 칠한다(세로로만 부드럽게 섞어 줄무늬를 없앤다)
            px = np.asarray(photo, np.float32)[:, 4:-4]      # 스캔본 가장자리의 얇은 선은 버린다
            side = (round(w * self.zoom) - px.shape[1]) // 2
            bands = [np.repeat(gaussian_filter1d(np.median(e, axis=1), full * 0.02, axis=0, mode="nearest")[:, None], side, axis=1)
                     for e in (px[:, :8], px[:, -8:])]
            self.view = Image.fromarray(np.hstack([bands[0], px, bands[1]]).round().astype(np.uint8))
        else:
            self.zoom, self.view = ZOOM, photo.crop((0, 0, w, self.h))

    def draw(self, c, y, u, enter):
        """u: 장면 진행률 0~1, enter: 등장 0→1. 창이 열리는 동안 사진은 더 느리게 따라온다(패럴랙스)."""
        h = round(self.h * enter)
        if h < 1:
            return
        # 세로 포스터는 장면의 60%에서 전체 구도에 도착해 읽을 시간을 준다
        left = 1 - ease_in_out_sine(clamp(u / 0.6) if self.tall else u)
        vw, vh = self.view.size
        k = 1 / lerp(1, self.zoom, left)                    # 보이는 범위(1이면 전체)
        x0 = vw * (1 - k) / 2
        y0 = (0 if self.tall else vh * (1 - k) / 2) + (self.h - h) * 0.4 * k * vh / self.h
        # 소수 좌표 상자를 리샘플해 느린 이동이 떨리거나 작은 글자가 깨지지 않게 한다
        box = (x0, y0, x0 + vw * k, min(vh, y0 + vh * k * h / self.h))
        c.paste(self.view.resize((self.w, h), Image.LANCZOS, box=box), (0, y))
