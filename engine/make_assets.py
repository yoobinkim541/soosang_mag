# -*- coding: utf-8 -*-
"""Builds cover_ep1.png and preview_grid.png from the same renderer / final mp4."""
import os, subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from core import *
from make_video import Timeline, Backgrounds

ROOT = str(Path(__file__).resolve().parent.parent)
EP_DIR = f"{ROOT}/episodes/ep01"

def make_cover():
    bg = Backgrounds()
    tl = Timeline(bg)
    img = tl.scenes[0].render(1.6)
    d = ImageDraw.Draw(img)
    ch = tl.chrome
    d.rounded_rectangle((72, 176, 88, 192), radius=3, fill=LIME)
    paste(img, ch.left["dark"], 100, 194)
    paste(img, ch.right["dark"], 1008, 194, anchor="r")
    d.rectangle((72, 218, 1008, 219), fill=(52, 55, 62))
    out = f"{EP_DIR}/cover_ep1.png"
    img.save(out)
    print("saved", out, img.size)

def grab(mp4, t, path):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", mp4, "-frames:v", "1", path], check=True)

def make_grid():
    mp4 = f"{ROOT}/out/contest_mag_ep1.mp4"
    os.makedirs(f"{ROOT}/frames/grid", exist_ok=True)
    cells = [
        (1.20, "00:01.2", "COVER · 표지 훅"),
        (4.70, "00:04.7", "NO.05 학습과학 해커톤 · D-3"),
        (9.50, "00:09.5", "NO.04 Emotion in Motion · D-10"),
        (14.20, "00:14.2", "NO.03 KlingAI × OpenArt · D-14"),
        (24.60, "00:24.6", "NO.01 Google Quantum AI · D-13"),
        (29.50, "00:29.5", "CTA · 댓글 '공모전'"),
    ]
    paths = []
    for i, (t, tc, label) in enumerate(cells):
        p = f"{ROOT}/frames/grid/g{i}.png"
        grab(mp4, t, p)
        paths.append((p, tc, label))
    cw, chh, gap = 360, 640, 26
    mx, top, label_h = 36, 150, 104
    cols, rows = 3, 2
    GW = mx * 2 + cols * cw + (cols - 1) * gap
    GH = top + rows * (chh + label_h) + (rows - 1) * gap + 30
    canvas = Image.new("RGB", (GW, GH), (14, 15, 18))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((mx, 46, mx + 18, 64), radius=4, fill=LIME)
    t1 = text_sprite("CONTEST MAGAZINE — EP.01", "ExtraBold", 34, OFF, tracking=4)
    t2 = text_sprite("2027.01 · 1080×1920 · 30fps · 30.97s", "Medium", 26, (150, 154, 162), tracking=1.5)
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
    out = f"{EP_DIR}/preview_grid.png"
    canvas.save(out)
    print("saved", out, canvas.size)

if __name__ == "__main__":
    make_cover()
    make_grid()
