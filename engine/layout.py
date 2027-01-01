# -*- coding: utf-8 -*-
"""포맷별 좌표·크기. 같은 장면 클래스가 릴스와 피드 슬라이드를 모두 그린다."""
from types import SimpleNamespace as NS

M, CW, RIGHT = 72, 936, 1008                # 좌우 여백 72 / 콘텐츠 폭 936 / 우측 기준선 1008

REEL = NS(
    w=1080, h=1920, still=False,
    chrome=NS(sq=176, base=194, rule=218, bar=236, fs=28, fs_r=26, wm=146, wm_fs=24, logo=28),
    kicker_x=100, sq=16,
    cover=NS(kicker_fs=28, kicker_y=352, sq_y=336, chip_h=60, chip_fs=30, chip_pad=28, chip_y=322, chip_base=363,
             head_fs=140, head_y=(520, 678), punch_fs=340, punch_w=940, punch_x=62, punch_y=1012, rule=1068,
             label_fs=26, label_y=1122, cnt_fs=152, cnt_x=68, cnt_y=1294, plus_fs=110, plus_x=66, plus_y=1440,
             sub_fs=38, sub_y=1506),
    item=NS(pill_fs=26, pill_pad=26, pill_h=54, pill_y=316, pill_base=352, rank_fs=290, rank_x=62, rank_y=630,
            host_fs=(34, 520, 24), host_y=500, host_step=48, title_fs=116, title_min=56, title_x=70, title_y=772,
            title_step=114, rule=944, label_fs=24, label_y=996, prize_scale=1.0, prize_y=1140, note_fs=(38, 26),
            note_y=1230, band_y=1268, band_h=126, band_r=30, band_pad=36, dday_pad=38, dl_fs=(25, 18), dl_dy=45,
            date_fs=50, date_dy=103, dday_fs=84, dday_dy=96, ref_fs=24, ref_y=1436, pl_y=1442, pt_fs=(46, 30),
            pt_y=1502, pt_step=58),
    cta=NS(kicker_fs=28, kicker_y=392, sq_y=376, l1_fs=132, l1_y=560, word_fs=150, word_w=760, word_pad=92,
           word_h=200, word_r=40, word_y=640, l2_y=974, dm_fs=82, dm_x=70, dm_y=(1094, 1190), rule=1244,
           n_fs=(46, 44), n_y=(1306, 1370), foot_fs=24, foot_y=1468),
)

SLIDE = NS(
    w=1080, h=1350, still=True,
    chrome=NS(sq=96, base=113, rule=137, bar=155, fs=26, fs_r=24, wm=76, wm_fs=20, logo=20),
    kicker_x=99, sq=15,
    cover=NS(kicker_fs=26, kicker_y=246, sq_y=232, chip_h=56, chip_fs=28, chip_pad=26, chip_y=204, chip_base=240,
             head_fs=124, head_y=(416, 548), punch_fs=318, punch_w=944, punch_x=60, punch_y=838, rule=884,
             label_fs=24, label_y=924, cnt_fs=152, cnt_x=66, cnt_y=1064, plus_fs=102, plus_x=64, plus_y=1180,
             sub_fs=32, sub_y=1238),
    item=NS(pill_fs=24, pill_pad=24, pill_h=50, pill_y=202, pill_base=236, rank_fs=244, rank_x=58, rank_y=452,
            host_fs=(30, 480, 22), host_y=372, host_step=42, title_fs=104, title_min=54, title_x=68, title_y=566,
            title_step=98, rule=704, label_fs=22, label_y=740, prize_scale=0.80, prize_y=874, note_fs=(32, 22),
            note_y=930, band_y=954, band_h=108, band_r=26, band_pad=32, dday_pad=32, dl_fs=(22, 18), dl_dy=40,
            date_fs=42, date_dy=90, dday_fs=72, dday_dy=84, ref_fs=21, ref_y=1090, pl_y=1090, pt_fs=(40, 26),
            pt_y=1146, pt_step=52),
    cta=NS(kicker_fs=28, kicker_y=246, sq_y=232, l1_fs=124, l1_y=432, word_fs=130, word_w=700, word_pad=88,
           word_h=176, word_r=38, word_y=492, l2_y=800, dm_fs=72, dm_x=72, dm_y=(902, 988), rule=1036,
           n_fs=(42, 40), n_y=(1096, 1154), foot_fs=22, foot_y=1240),
)


def slide_layout(h):
    """SLIDE를 높이 h로 늘린다. 글자 크기는 그대로 두고 요소 사이 간격만 균등하게 넓힌다."""
    extra = h - SLIDE.h
    top, bottom = 200, 1250

    def sy(v):
        return round(v + extra * max(0, v - top) / (bottom - top))

    out = NS(**vars(SLIDE))
    out.h = h
    for name in ("cover", "item", "cta"):
        g = NS(**vars(getattr(SLIDE, name)))
        for k, v in vars(g).items():
            if k == "rule" or k.endswith("_y") or k.endswith("_base"):
                setattr(g, k, tuple(sy(x) for x in v) if isinstance(v, tuple) else sy(v))
        # 같은 줄에 놓인 배경 도형과 글자는 같은 양만큼 움직여야 어긋나지 않는다.
        for plate, text in (("chip_y", "chip_base"), ("pill_y", "pill_base"), ("sq_y", "kicker_y")):
            if hasattr(g, plate):
                src = getattr(SLIDE, name)
                setattr(g, text, getattr(g, plate) + getattr(src, text) - getattr(src, plate))
        setattr(out, name, g)
    return out
