# -*- coding: utf-8 -*-
"""공식 포스터. 지면 폭을 꽉 채운 창 안에서 사진만 천천히 움직인다. 모두 t만의 순수 함수."""
from core import *

ZOOM = 1.10                                 # 켄번즈 시작 배율. 1.0(온전한 포스터)으로 끝난다
TRAVEL = 160                                # 세로 포스터가 흐르는 거리(px). 윗부분에서 끝난다


class Poster:
    """가로 포스터는 통째로, 세로 포스터는 제목이 있는 윗부분을 보여 준다.

    릴스의 움직임은 슬라이드와 같은 구도에서 멈춘다. 그래서 어떤 비율이 와도 마지막엔 글자가 잘리지 않는다."""

    def __init__(self, img, lay):
        self.w = lay.w
        full = round(lay.w * img.height / img.width)
        self.h = min(full, lay.photo_h)
        self.spare = full - self.h
        self.photo = img.resize((lay.w, full), Image.LANCZOS)

    def draw(self, c, y, u, enter):
        """u: 장면 진행률 0~1, enter: 등장 0→1. 창이 열리는 동안 사진은 더 느리게 따라온다(패럴랙스)."""
        h = round(self.h * enter)
        if h < 1:
            return
        left = 1 - ease_in_out_sine(u)
        if self.spare > TRAVEL:
            k, sy = 1, TRAVEL * left
        else:
            k, sy = 1 / lerp(1, ZOOM, left), 0
        sx, sy = self.w * (1 - k) / 2, sy + self.h * (1 - k) / 2 + (self.h - h) * 0.4 * k
        # 소수 픽셀까지 보간해 느린 이동이 떨리지 않게 한다
        c.paste(self.photo.transform((self.w, h), Image.AFFINE, (k, 0, sx, 0, k, sy), Image.BICUBIC), (0, y))
