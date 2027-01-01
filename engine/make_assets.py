# -*- coding: utf-8 -*-
"""릴스 표지(cover_<ep>.png)와 6컷 미리보기(preview_grid.png)."""
import os, subprocess
from PIL import Image, ImageDraw
from core import *
from make_video import Timeline


def make_cover(ep, plan):
    out = ep.dir / f"cover_{ep.id}.png"
    Timeline(ep, plan).frame(plan["scenes"][0]["dur_s"] - 1 / FPS).save(out)
    print("saved", out)


def grab(mp4, t, path):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", mp4, "-frames:v", "1", path], check=True)


def make_grid(ep, plan, mp4):
    grid_dir = f"{ROOT}/frames/{ep.id}/grid"
    os.makedirs(grid_dir, exist_ok=True)
    sc = plan["scenes"]
    picks = [(sc[0], "COVER · 표지 훅")]
    items = list(zip(ep.items, sc[1:-1]))
    for it, s in items[:3] + items[3:][-1:]:          # 앞 3장 + 마지막(1위)
        picks.append((s, f"{f'NO.{it.rank} ' if it.ranked else ''}{' '.join(it.title)} · {it.dday}"))
    picks.append((sc[-1], f"CTA · 댓글 {ep.cta['lines'][1]}"))
    paths = []
    for i, (s, label) in enumerate(picks):
        t = s["start_s"] + s["dur_s"] * 0.8
        p = f"{grid_dir}/g{i}.png"
        grab(mp4, t, p)
        paths.append((p, f"{int(t // 60):02d}:{t % 60:04.1f}", label))
    cw, chh, gap = 360, 640, 26
    mx, top, label_h = 36, 150, 104
    cols, rows = 3, 2
    GW = mx * 2 + cols * cw + (cols - 1) * gap
    GH = top + rows * (chh + label_h) + (rows - 1) * gap + 30
    canvas = Image.new("RGB", (GW, GH), (14, 15, 18))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((mx, 46, mx + 18, 64), radius=4, fill=LIME)
    t1 = text_sprite(f"SOOSANG.MAG  {ep.label}", "ExtraBold", 34, OFF, tracking=4)
    t2 = text_sprite(f"{W}×{H} · {FPS}fps · {plan['total_s']:.2f}s", "Medium", 26, (150, 154, 162), tracking=1.5)
    paste(canvas, t1, mx + 32, 74)
    paste(canvas, t2, GW - mx, 74, anchor="r")
    d.rectangle((mx, 104, GW - mx, 105), fill=(52, 55, 62))
    for i, (p, tc, label) in enumerate(paths):
        r, c = divmod(i, cols)
        x = mx + c * (cw + gap)
        y = top + r * (chh + label_h + gap)
        im = Image.open(p).convert("RGB").resize((cw, chh), Image.LANCZOS)
        # rounded corners via mask
        mask = Image.new("L", (cw, chh), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, chh - 1), radius=14, fill=255)
        canvas.paste(im, (x, y), mask)
        sp_tc = text_sprite(tc, "Bold", 24, LIME, tracking=1.0)
        ls = 26
        while ls > 18 and font("SemiBold", ls).getlength(label) > cw - 6:
            ls -= 1
        sp_lb = text_sprite(label, "SemiBold", ls, OFF)
        paste(canvas, sp_tc, x + 2, y + chh + 38)
        paste(canvas, sp_lb, x + 2, y + chh + 76)
    out = ep.dir / "preview_grid.png"
    canvas.save(out)
    print("saved", out)
