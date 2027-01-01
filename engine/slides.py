# -*- coding: utf-8 -*-
"""피드 캐러셀 PNG. 릴스와 같은 장면 클래스를 슬라이드 레이아웃으로, 모든 모션이 끝난 상태로 그린다."""
import os
from pathlib import Path
import core
from core import Backgrounds
from episode import EpisodeError
from layout import slide_layout
from make_video import Chrome
from scenes import build_scenes


def slide_names(ep):
    n = len(ep.items)
    return (["01_cover.png"] + [f"{i + 2:02d}_no{it.rank}.png" for i, it in enumerate(ep.items)]
            + [f"{n + 2:02d}_cta.png"])


def check(name, h):
    """core.AUDIT에 쌓인 글자들의 대비(4.5:1)·안전영역(좌우 72·상단 60·하단 100)·겹침을 검사한다."""
    bad = []
    for text, ratio, (x0, y0, x1, y1) in core.AUDIT:
        if ratio < 4.5:
            bad.append(f"대비 {ratio:.1f}:1 {text!r}")
        if x0 < 66 or x1 > 1014 or y0 < 60 or y1 > h - 100:      # 좌우는 글자 사이드베어링 6px 허용
            bad.append(f"안전영역 밖 {text!r} ({x0},{y0})-({x1},{y1})")
    for i, (a, _, p) in enumerate(core.AUDIT):
        bad += [f"글자 겹침 {a!r} / {b!r}" for b, _, q in core.AUDIT[i + 1:]
                if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]]
    print(f"  검사 {name}: 글자 {len(core.AUDIT)}개, 최소 대비 {min(r for _, r, _ in core.AUDIT):.1f}:1")
    return [f"{name}: {b}" for b in bad]


def render_slides(ep, plan, size, out_dir=None):
    lay = slide_layout(size[1])
    scenes = build_scenes(ep, plan["scenes"], Backgrounds(size[1]), lay)
    chrome = Chrome(lay, len(scenes))
    out_dir = Path(out_dir or ep.dir / "slides")
    os.makedirs(out_dir, exist_ok=True)
    bad = []
    for i, (s, name) in enumerate(zip(scenes, slide_names(ep))):
        core.AUDIT = []
        img = s.render(s.dur - 0.001)
        chrome.draw(img, s, i)
        bad += check(name, size[1])
        img.save(out_dir / name)
        print("slide", out_dir / name, img.size)
    core.AUDIT = None
    if bad:
        raise EpisodeError("슬라이드 검사 실패\n  " + "\n  ".join(bad))
