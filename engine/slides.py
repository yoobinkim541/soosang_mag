# -*- coding: utf-8 -*-
"""Feed carousel slides for Contest Magazine Ep.01 (1080x1350, 4:5).

Renders one settled PNG per scene (same design system as the reel) so the same
episode can be posted as an Instagram carousel:
  episodes/ep01/slides/01_cover.png, 02_no05.png ... 06_no01.png, 07_cta.png
"""
import os, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

import core
from core import (BG, OFF, LIME, COBALT, ORANGE, MUTED, font, clamp,
                  text_sprite, rounded_sprite, paste, rgba_img, _make_glow, _grain)
from scenes import ITEMS, fit_size, fmt_prize

ROOT = str(Path(__file__).resolve().parent.parent)
EP_DIR = f"{ROOT}/episodes/ep01"
OUT_DIR = f"{EP_DIR}/slides"
SW, SH = 1080, 1350
M = 72                      # side margin
CW = SW - 2 * M             # 936 content width
RIGHT = SW - M              # 1008 right baseline


# ---------------------------------------------------------------- backgrounds
def make_dark_bg():
    yy = np.linspace(0.0, 1.0, SH, dtype=np.float32)[:, None, None]
    xx = np.linspace(0.0, 1.0, SW, dtype=np.float32)[None, :, None]
    top = np.array([21, 23, 29], np.float32)
    bot = np.array([9, 10, 13], np.float32)
    arr = top * (1 - yy) + bot * yy
    arr = np.broadcast_to(arr, (SH, SW, 3)).copy()
    arr += (np.clip(1 - yy * 1.5, 0, 1) * np.clip(1 - xx * 0.9, 0, 1)) * np.array([7, 8, 10], np.float32)
    grid = np.zeros((SH, SW, 1), np.float32)
    for gx in range(0, SW + 1, 108):
        grid[:, gx:gx + 1, :] += 1.0
    for gy in range(0, SH + 1, 108):
        grid[gy:gy + 1, :, :] += 1.0
    arr += grid * np.array([9, 9, 10], np.float32)
    vy = (np.abs(yy[..., 0] - 0.5) * 2) ** 2
    vx = (np.abs(np.linspace(-1, 1, SW, dtype=np.float32))[None, :]) ** 2
    arr *= (1 - 0.28 * np.clip(vy * 0.9 + vx * 0.55 - 0.25, 0, 1))[..., None]
    arr += _grain((SH, SW, 1), 2.6, 7)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def make_light_bg():
    base = np.array(OFF, np.float32)
    xx = np.linspace(-1, 1, SW, dtype=np.float32)[None, :]
    yy = np.linspace(0, 1, SH, dtype=np.float32)[:, None]
    arr = np.zeros((SH, SW, 3), np.float32) + base
    arr -= (yy * 9)[..., None]
    arr -= (np.abs(xx) ** 2 * 4)[..., None]
    grid = np.zeros((SH, SW, 1), np.float32)
    for gx in range(0, SW + 1, 108):
        grid[:, gx:gx + 1, :] += 1.0
    for gy in range(0, SH + 1, 108):
        grid[gy:gy + 1, :, :] += 1.0
    arr -= grid * np.array([6, 6, 7], np.float32)
    arr += _grain((SH, SW, 1), 2.2, 11)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


class Backdrop:
    def __init__(self):
        self.dark = make_dark_bg()
        self.light = make_light_bg()
        self.glow_lime = _make_glow(LIME, 1400, 0.20, 0.34)
        self.glow_cobalt = _make_glow(COBALT, 1500, 0.16, 0.36)
        self.glow_orange = _make_glow(ORANGE, 1200, 0.15, 0.34)
        self.glow_lime_light = _make_glow(LIME, 1400, 0.62, 0.33)

    @staticmethod
    def _blob(canvas, blob, cx, cy, alpha=1.0):
        rgb, a = blob
        if alpha < 0.997:
            a = a.point(lambda v: int(v * alpha))
        canvas.paste(rgb, (int(cx - rgb.width / 2), int(cy - rgb.height / 2)), a)

    def dark_canvas(self, glow="lime"):
        c = self.dark.copy()
        self._blob(c, self.glow_cobalt, 120, 1220, 0.9)
        if glow == "lime":
            self._blob(c, self.glow_lime, 830, 250, 1.0)
        else:
            self._blob(c, self.glow_orange, 830, 250, 1.0)
            self._blob(c, self.glow_lime, 220, 1080, 0.5)
        return c

    def light_canvas(self):
        c = self.light.copy()
        self._blob(c, self.glow_lime_light, 860, 220, 1.0)
        return c


# ---------------------------------------------------------------- chrome
CH_LEFT = {"dark": text_sprite("CONTEST MAGAZINE", "ExtraBold", 26, OFF, tracking=5),
           "light": text_sprite("CONTEST MAGAZINE", "ExtraBold", 26, BG, tracking=5)}
CH_RIGHT = {"dark": text_sprite("EP.01 — 2027.01", "SemiBold", 24, (140, 144, 152), tracking=2.5),
            "light": text_sprite("EP.01 — 2027.01", "SemiBold", 24, (110, 110, 106), tracking=2.5)}


def chrome(c, theme, idx, n=7):
    d = ImageDraw.Draw(c)
    sqc = LIME if theme == "dark" else BG
    d.rounded_rectangle((M, 96, M + 16, 112), radius=3, fill=sqc)
    paste(c, CH_LEFT[theme], M + 28, 113)
    paste(c, CH_RIGHT[theme], RIGHT, 113, anchor="r")
    rule = (52, 55, 62) if theme == "dark" else (198, 195, 186)
    d.rectangle((M, 137, RIGHT, 138), fill=rule)
    # 7-segment progress bar: everything up to and including current slide is full
    x0, x1, gap, py, ph = M, RIGHT, 10, 155, 8
    sw = (x1 - x0 - gap * (n - 1)) / n
    track = (44, 46, 53) if theme == "dark" else (219, 216, 208)
    fill = LIME if theme == "dark" else BG
    for i in range(n):
        sx0 = int(round(x0 + i * (sw + gap)))
        sx1 = int(round(sx0 + sw))
        d.rounded_rectangle((sx0, py, sx1, py + ph), radius=4, fill=track)
        if i <= idx:
            d.rounded_rectangle((sx0, py, sx1, py + ph), radius=4, fill=fill)


# ---------------------------------------------------------------- slides
def slide_cover(bg):
    c = bg.dark_canvas("lime")
    d = ImageDraw.Draw(c)
    kicker = text_sprite("2027 JANUARY · AI & HACKATHON", "ExtraBold", 26, LIME, tracking=3.5)
    d.rectangle((M, 232, M + 15, 247), fill=LIME)
    paste(c, kicker, M + 27, 246)
    # urgency chip
    chip_txt = text_sprite("최단 마감 D-3", "ExtraBold", 28, BG)
    cw = int(chip_txt.width + 52)
    chip = rounded_sprite(cw, 56, 28, fill=ORANGE + (255,))
    c.paste(chip, (RIGHT - cw, 204), chip)
    paste(c, chip_txt, RIGHT - 26, 240, anchor="r")
    # headline
    t1 = text_sprite("놓치면 아까운", "ExtraBold", fit_size("놓치면 아까운", "ExtraBold", 124, CW), OFF)
    t2 = text_sprite("AI·해커톤", "ExtraBold", fit_size("AI·해커톤", "ExtraBold", 124, CW), OFF)
    paste(c, t1, 68, 416)
    paste(c, t2, 68, 548)
    t3 = text_sprite("TOP 5", "Black", fit_size("TOP 5", "Black", 318, CW + 8), LIME)
    paste(c, t3, 60, 838)
    d.rectangle((M, 884, RIGHT, 885), fill=(70, 74, 82))
    lab = text_sprite("TOTAL PRIZE — 총상금", "ExtraBold", 24, (156, 160, 168), tracking=3.5)
    paste(c, lab, M, 924)
    cnt = text_sprite("$252,500", "Black", fit_size("$252,500", "Black", 152, CW), OFF)
    paste(c, cnt, 66, 1064)
    plus = text_sprite("+ 600만 원", "Black", fit_size("+ 600만 원", "Black", 102, CW), LIME)
    paste(c, plus, 64, 1180)
    note = text_sprite("≈ 약 3억 6천만 원 (환율 1,400원 기준) · 5곳 모두 무료", "SemiBold", 32, (176, 180, 188))
    paste(c, note, M, 1244)
    chrome(c, "dark", 0)
    return c


def slide_item(bg, item, idx):
    urgent = item["urgent"]
    c = bg.dark_canvas("orange" if urgent else "lime")
    d = ImageDraw.Draw(c)
    # pill tag
    pill_txt = text_sprite(item["tag"], "ExtraBold", 24, BG, tracking=2.5)
    pw = int(pill_txt.width + 48)
    pill = rounded_sprite(pw, 50, 25, fill=LIME + (255,))
    c.paste(pill, (M, 202), pill)
    paste(c, pill_txt, M + 24, 236)
    no = text_sprite(f"NO.{item['rank']} / 05", "SemiBold", 24, (146, 150, 158), tracking=2.5)
    paste(c, no, RIGHT, 236, anchor="r")
    # rank numeral
    rank = text_sprite(item["rank"], "Black", 244, LIME)
    paste(c, rank, 58, 452)
    # host right column
    for i, line in enumerate(item["host"]):
        sp = text_sprite(line, "Medium", fit_size(line, "Medium", 30, 480, 22), (176, 180, 188))
        paste(c, sp, RIGHT, 372 + i * 42, anchor="r")
    # title
    ts = min(fit_size(l, "ExtraBold", 104, CW, 54) for l in item["title"])
    for i, line in enumerate(item["title"]):
        paste(c, text_sprite(line, "ExtraBold", ts, OFF), 68, 566 + i * 98)
    d.rectangle((M, 704, RIGHT, 705), fill=(70, 74, 82))
    # prize
    paste(c, text_sprite("PRIZE POOL", "ExtraBold", 22, LIME, tracking=3.5), M, 740)
    psize = int(item["prize_size"] * 0.80)
    cnt = text_sprite(fmt_prize(item["prize_kind"], item["prize_value"]), "Black", psize, OFF)
    paste(c, cnt, 66, 874)
    pnote = text_sprite(item["prize_note"], "Medium", fit_size(item["prize_note"], "Medium", 32, CW, 22), (168, 172, 180))
    paste(c, pnote, M, 930)
    # deadline band
    by = 954
    band = rounded_sprite(CW, 108, 26, fill=(OFF + (14,)) if not urgent else (ORANGE + (255,)),
                          border=None if urgent else (OFF + (58,)), bw=0 if urgent else 2)
    c.paste(band, (M, by), band)
    lab_col = (24, 24, 24) if urgent else (196, 200, 208)
    date_col = BG if urgent else OFF
    dday_col = BG if urgent else LIME
    dl_label = text_sprite(item["dl_label"], "SemiBold", fit_size(item["dl_label"], "SemiBold", 22, 560, 16), lab_col)
    dl_date = text_sprite(item["dl_date"], "Bold", 42, date_col)
    dday = text_sprite(item["dday"], "Black", 72, dday_col)
    paste(c, dl_label, M + 32, by + 40)
    paste(c, dl_date, M + 32, by + 90)
    paste(c, dday, RIGHT - 32, by + 84, anchor="r")
    dnote = text_sprite("D-day는 2027.01.01 기준", "Regular", 21, (128, 132, 140))
    paste(c, dnote, RIGHT, by + 136, anchor="r")
    # point
    paste(c, text_sprite("POINT", "ExtraBold", 22, LIME, tracking=3.5), M, by + 136)
    for i, line in enumerate(item["point"]):
        sp = text_sprite(line, "Regular", fit_size(line, "Regular", 40, CW, 26), (232, 230, 224))
        paste(c, sp, M, by + 192 + i * 52)
    chrome(c, "dark", idx)
    return c


def slide_cta(bg):
    c = bg.light_canvas()
    d = ImageDraw.Draw(c)
    kicker = text_sprite("COMMENT EVENT", "ExtraBold", 28, BG, tracking=4)
    d.rounded_rectangle((M, 232, M + 15, 247), radius=3, fill=BG)
    paste(c, kicker, M + 27, 246)
    l1 = text_sprite("댓글에", "Black", fit_size("댓글에", "Black", 124, CW), BG)
    paste(c, l1, 68, 432)
    # lime sticker: rounded plate + ink-centred word
    word = text_sprite("'공모전'", "Black", fit_size("'공모전'", "Black", 130, 700), BG)
    ww = int(word.width + 88)
    hh = 176
    plate = rounded_sprite(ww, hh, 38, fill=LIME + (255,))
    comp = Image.new("RGBA", (ww, hh), (0, 0, 0, 0))
    comp.alpha_composite(plate)
    bbox = word.img.getchannel("A").getbbox()
    wc = word.img.crop(bbox)
    comp.alpha_composite(wc, ((ww - wc.width) // 2, (hh - wc.height) // 2))
    c.paste(comp, (M, 492), comp)
    l2 = text_sprite("남기면", "Black", fit_size("남기면", "Black", 124, CW), BG)
    paste(c, l2, 68, 800)
    l3 = text_sprite("링크 + 마감 요약을", "Bold", fit_size("링크 + 마감 요약을", "Bold", 72, CW), BG)
    l4 = text_sprite("DM으로 바로 보내드려요", "Bold", fit_size("DM으로 바로 보내드려요", "Bold", 72, CW), BG)
    paste(c, l3, M, 902)
    paste(c, l4, M, 988)
    d.rectangle((M, 1036, RIGHT, 1037), fill=(196, 193, 184))
    s1 = text_sprite("저장해 두고 마감 전에 다시 보기", "SemiBold", fit_size("저장해 두고 마감 전에 다시 보기", "SemiBold", 42, CW), (34, 36, 40))
    s2 = text_sprite("친구에게 공유하면 같이 준비할 수 있어요", "Medium", fit_size("친구에게 공유하면 같이 준비할 수 있어요", "Medium", 40, CW), (96, 97, 98))
    paste(c, s1, M, 1096)
    paste(c, s2, M, 1154)
    foot = text_sprite("CONTEST MAGAZINE — EP.01 · 2027.01", "SemiBold", 22, (120, 120, 116), tracking=3)
    paste(c, foot, M, 1240)
    chrome(c, "light", 6)
    return c


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bg = Backdrop()
    out = []

    def save(img, name):
        p = f"{OUT_DIR}/{name}"
        img.save(p)
        out.append(p)
        print("saved", p, img.size)

    save(slide_cover(bg), "01_cover.png")
    for i, it in enumerate(ITEMS):
        save(slide_item(bg, it, 1 + i), f"{2 + i:02d}_no{it['rank']}.png")
    save(slide_cta(bg), "07_cta.png")
    print(f"done: {len(out)} slides -> {OUT_DIR}")


if __name__ == "__main__":
    main()
