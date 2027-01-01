# -*- coding: utf-8 -*-
"""포맷별 좌표·크기. 같은 장면 클래스가 릴스와 피드 슬라이드를 모두 그린다.

위(머리글)에서 포스터·제목이 내려오고, 아래(bottom)에서 상금·마감이 올라온다. 남는 곳은 비운다."""
from types import SimpleNamespace as NS

M, RIGHT = 72, 1008                         # 좌우 여백 72 / 우측 기준선 1008
CW = RIGHT - M

REEL = NS(w=1080, h=1920, still=False, head=190, top=250,
          bottom=1640, right=960,           # 릴스 UI가 덮는 하단 200px·우측 120px을 비운다
          sub=42, title=240, title_photo=116, prize=170, prize_photo=150, foot=44,
          photo_h=800, cta_y=620)


def slide_layout(h):
    extra = h - 1350
    return NS(w=1080, h=h, still=True, head=104, top=146,
              bottom=h - 120, right=RIGHT,
              sub=38, title=224, title_photo=80, prize=136, prize_photo=108, foot=40,
              photo_h=608 + extra, cta_y=400 + extra // 2)
