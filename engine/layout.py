# -*- coding: utf-8 -*-
"""포맷별 좌표·크기. 같은 장면 클래스가 릴스와 피드 슬라이드를 모두 그린다.

본문은 bottom(마지막 줄 기준선)에서 위로 쌓고, 그 위 빈 공간을 히어로(3D 숫자·포스터)가 쓴다."""
from types import SimpleNamespace as NS

M, CW, RIGHT = 72, 936, 1008                # 좌우 여백 72 / 콘텐츠 폭 936 / 우측 기준선 1008
TX = M + 38                                 # 세로 바 오른쪽 본문 기준선

REEL = NS(w=1080, h=1920, still=False, wm=172, bar=206,
          bottom=1660, right=960,           # 릴스 UI가 덮는 하단 200px·우측 120px을 비운다
          sub=38, title=128, lead=134, prize=150, foot=38,
          hero_y=600, hero_fs=640, card_h=650, scrim=(0.34, 0.52),
          cta_y=560)


def slide_layout(h):
    extra = h - 1350
    return NS(w=1080, h=h, still=True, wm=100, bar=130,
              bottom=h - 126, right=RIGHT,
              sub=34, title=112, lead=118, prize=136, foot=36,
              hero_y=372 + extra // 2, hero_fs=370 + extra // 2, card_h=360 + extra, scrim=(0.24, 0.44),
              cta_y=390 + extra // 3)
