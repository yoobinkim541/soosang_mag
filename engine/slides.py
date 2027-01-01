# -*- coding: utf-8 -*-
"""피드 캐러셀 PNG. 릴스와 같은 장면 클래스를 슬라이드 레이아웃으로, 모든 모션이 끝난 상태로 그린다."""
import os
from core import Backgrounds
from layout import slide_layout
from make_video import Chrome
from scenes import build_scenes


def slide_names(ep):
    n = len(ep.items)
    return (["01_cover.png"] + [f"{i + 2:02d}_no{it.rank}.png" for i, it in enumerate(ep.items)]
            + [f"{n + 2:02d}_cta.png"])


def render_slides(ep, plan, size):
    lay = slide_layout(size[1])
    scenes = build_scenes(ep, plan["scenes"], Backgrounds(size[1]), lay)
    chrome = Chrome(ep, lay)
    out_dir = ep.dir / "slides"
    os.makedirs(out_dir, exist_ok=True)
    for i, (s, name) in enumerate(zip(scenes, slide_names(ep))):
        img = s.render(s.dur - 0.001)
        chrome.draw(img, s.theme, i, 1.0, len(scenes))
        img.save(out_dir / name)
        print("slide", out_dir / name, img.size)
