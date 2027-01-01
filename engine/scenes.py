# -*- coding: utf-8 -*-
"""장면 템플릿. 각 장면의 render(t)는 장면 로컬 시간 t만의 순수 함수다.

문구·수치는 Episode, 좌표는 layout(릴스/슬라이드), 등장 시각은 ev(이벤트 이름 -> 로컬 초)에서 받는다.
"""
import math
from PIL import Image, ImageDraw
from core import *
from episode import fit_size, fmt_prize
from layout import M, CW, RIGHT


def fitted(text, weight, size, color, maxw=CW, minsize=40):
    return text_sprite(text, weight, fit_size(text, weight, size, maxw, minsize), color)


class Scene:
    theme = "dark"

    def __init__(self, name, dur, ev, bg, lay):
        self.name, self.dur, self.ev, self.bg, self.lay = name, dur, ev, bg, lay


class CoverScene(Scene):
    def __init__(self, ep, dur, ev, bg, lay):
        super().__init__("cover", dur, ev, bg, lay)
        L, cv = lay.cover, ep.cover
        self.L = L
        self.total = cv["total_usd"]
        self.kicker = text_sprite(ep.kicker, "ExtraBold", L.kicker_fs, LIME, tracking=3.5)
        self.head = [fitted(s, "ExtraBold", L.head_fs, OFF) for s in cv["headline"]]
        self.punch = fitted(cv["punch"], "Black", L.punch_fs, LIME, L.punch_w)
        self.label = text_sprite(cv["total_label"], "ExtraBold", L.label_fs, (156, 160, 168), tracking=3.5)
        self.plus = fitted(cv["total_krw_line"], "Black", L.plus_fs, LIME)
        self.sub = fitted(cv["fx_note"], "SemiBold", L.sub_fs, (176, 180, 188), minsize=26)
        self.chip_txt = text_sprite(cv["urgent_chip"], "ExtraBold", L.chip_fs, BG)
        self.chip_w = int(self.chip_txt.width + 2 * L.chip_pad)
        self.chip = rounded_sprite(self.chip_w, L.chip_h, L.chip_h // 2, fill=ORANGE + (255,))

    def render(self, t):
        L, ev = self.L, self.ev
        c = self.bg.dark_canvas(t, "lime")
        d = ImageDraw.Draw(c)
        # kicker (already on at frame 0 so the first frame works as a cover)
        sq = int(self.lay.sq * clamp(anim(t, 0.0, 0.22, ease_out_back), 0.2, 1.0))
        d.rectangle((M, L.sq_y, M + sq, L.sq_y + sq), fill=LIME)
        paste(c, self.kicker, self.lay.kicker_x, L.kicker_y, dy=(1 - anim(t, 0.0, 0.3, ease_out_quart)) * 16)
        # urgency chip top-right
        t0 = ev["chip_pop"]
        ca = anim(t, t0, 0.22); cs = 0.5 + 0.5 * anim(t, t0, 0.34, ease_out_back)
        if ca > 0:
            img = self.chip if abs(cs - 1) < 0.001 else self.chip.resize(
                (max(1, int(self.chip_w * cs)), max(1, int(L.chip_h * cs))), Image.LANCZOS)
            img = rgba_img(img, ca)
            c.paste(img, (RIGHT - self.chip_w, L.chip_y + (L.chip_h - img.height) // 2), img)
            paste(c, self.chip_txt, RIGHT - L.chip_pad, L.chip_base, alpha=ca, anchor="r", scale=cs)
        # headline stack
        for i, sp in enumerate(self.head):
            paste(c, sp, 68, L.head_y[i], dy=(1 - anim(t, 0.02 * i, 0.32, ease_out_quart)) * 30)
        # punch-in
        sc = 0.90 + 0.10 * anim(t, 0.0, 0.42, ease_out_back)
        fl = 6 * math.sin((t - 0.55) * 1.6) if t > 0.55 and not self.lay.still else 0
        paste(c, self.punch, L.punch_x, L.punch_y + fl, scale=sc)
        # hairline
        lw = int(CW * anim(t, 0.08, 0.28, ease_out_quart))
        if lw > 0:
            d.rectangle((M, L.rule, M + lw, L.rule + 1), fill=(70, 74, 82))
        paste(c, self.label, M, L.label_y, alpha=anim(t, 0.10, 0.24), dy=(1 - anim(t, 0.10, 0.30)) * 14)
        # counter
        t0, t1 = ev["counter_start"], ev["counter_end"]
        val = int(round(self.total * ease_out_cubic(seg(t, t0, t1))))
        pop = 1.0 + 0.035 * math.sin(math.pi * seg(t, t1, t1 + 0.2))
        sp = text_sprite(fmt_prize("usd", val), "Black", L.cnt_fs, OFF, cache=False)
        paste(c, sp, L.cnt_x, L.cnt_y, alpha=anim(t, t0, 0.14), scale=pop)
        t0 = ev["plus_in"]
        paste(c, self.plus, L.plus_x, L.plus_y, alpha=anim(t, t0, 0.25),
              dy=(1 - anim(t, t0, 0.34, ease_out_quart)) * 30)
        t0 = ev["sub_in"]
        paste(c, self.sub, M, L.sub_y, alpha=anim(t, t0, 0.25), dy=(1 - anim(t, t0, 0.34)) * 18)
        return c


class ItemScene(Scene):
    def __init__(self, ep, item, dur, ev, bg, lay):
        super().__init__("item" + item.rank, dur, ev, bg, lay)
        L = lay.item
        self.L, self.it = L, item
        urgent = item.urgent
        self.glow = "orange" if urgent else "lime"
        self.pill_txt = text_sprite(item.tag, "ExtraBold", L.pill_fs, BG, tracking=2.5)
        self.pill = rounded_sprite(int(self.pill_txt.width + 2 * L.pill_pad), L.pill_h, L.pill_h // 2,
                                   fill=LIME + (255,))
        self.no = text_sprite(f"NO.{item.rank} / {len(ep.items):02d}", "SemiBold", L.pill_fs, (146, 150, 158),
                              tracking=2.5)
        self.rank = text_sprite(item.rank, "Black", L.rank_fs, LIME)
        self.host = [fitted(s, "Medium", L.host_fs[0], (176, 180, 188), *L.host_fs[1:]) for s in item.host]
        ts = min(fit_size(s, "ExtraBold", L.title_fs, CW, L.title_min) for s in item.title)
        self.title = [text_sprite(s, "ExtraBold", ts, OFF) for s in item.title]
        self.label = text_sprite("PRIZE POOL", "ExtraBold", L.label_fs, LIME, tracking=3.5)
        self.pnote = fitted(item.prize_note, "Medium", L.note_fs[0], (168, 172, 180), CW, L.note_fs[1])
        # deadline band
        self.band = rounded_sprite(CW, L.band_h, L.band_r,
                                   fill=ORANGE + (255,) if urgent else OFF + (14,),
                                   border=None if urgent else OFF + (58,), bw=0 if urgent else 2)
        self.dl_label = fitted(item.dl_label, "SemiBold", L.dl_fs[0], (24, 24, 24) if urgent else (196, 200, 208),
                               560, L.dl_fs[1])
        self.dl_date = text_sprite(item.dl_date, "Bold", L.date_fs, BG if urgent else OFF)
        self.dday = text_sprite(item.dday, "Black", L.dday_fs, BG if urgent else LIME)
        self.ref = text_sprite(ep.dday_note, "Regular", L.ref_fs, (128, 132, 140))
        self.plabel = text_sprite("POINT", "ExtraBold", L.label_fs, LIME, tracking=3.5)
        self.point = [fitted(s, "Regular", L.pt_fs[0], (232, 230, 224), CW, L.pt_fs[1]) for s in item.point]

    def render(self, t):
        L, ev, it = self.L, self.ev, self.it
        c = self.bg.dark_canvas(t, self.glow)
        d = ImageDraw.Draw(c)
        # pill / number
        p0 = ev["pill_in"]
        a = anim(t, p0, 0.32); dx = -(1 - anim(t, p0, 0.45, ease_out_quart)) * 46
        if a > 0:
            pill = rgba_img(self.pill, a)
            c.paste(pill, (M + int(dx), L.pill_y), pill)
            paste(c, self.pill_txt, M + L.pill_pad, L.pill_base, alpha=a, dx=dx)
        paste(c, self.no, RIGHT, L.pill_base, anchor="r", alpha=anim(t, p0 + 0.08, 0.3),
              dy=(1 - anim(t, p0 + 0.08, 0.4)) * 14)
        # rank numeral
        rdy = 7 * math.sin((t - 0.9) * 1.25) if t > 0.9 and not self.lay.still else 0
        paste(c, self.rank, L.rank_x, L.rank_y + rdy, alpha=anim(t, p0, 0.26),
              scale=0.78 + 0.22 * anim(t, p0, 0.52, ease_out_back))
        for i, sp in enumerate(self.host):
            t0 = p0 + 0.14 + i * 0.07
            paste(c, sp, RIGHT, L.host_y + i * L.host_step, anchor="r", alpha=anim(t, t0, 0.3),
                  dy=(1 - anim(t, t0, 0.42, ease_out_quart)) * 20)
        # headline
        for i, sp in enumerate(self.title):
            t0 = ev["title_in"] + i * 0.08
            paste(c, sp, L.title_x, L.title_y + i * L.title_step, alpha=anim(t, t0, 0.34),
                  dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        lw = int(CW * anim(t, ev["title_in"] + 0.26, 0.36, ease_out_quart))
        if lw > 0:
            d.rectangle((M, L.rule, M + lw, L.rule + 1), fill=(70, 74, 82))
        # prize
        c0, c1 = ev["counter_start"], ev["counter_end"]
        paste(c, self.label, M, L.label_y, alpha=anim(t, c0 - 0.04, 0.28), dy=(1 - anim(t, c0 - 0.04, 0.4)) * 14)
        val = round(it.prize_value * ease_out_cubic(seg(t, c0, c1)))
        pop = 1.0 + 0.03 * math.sin(math.pi * seg(t, c1, c1 + 0.28))
        sp = text_sprite(fmt_prize(it.prize_kind, val), "Black", int(it.prize_size * L.prize_scale), OFF, cache=False)
        paste(c, sp, 66, L.prize_y, alpha=anim(t, c0, 0.16), scale=pop)
        paste(c, self.pnote, M, L.note_y, alpha=anim(t, c0 + 0.46, 0.3), dy=(1 - anim(t, c0 + 0.46, 0.42)) * 20)
        # deadline band
        b0, q0 = ev["band_in"], ev["dday_pop"]
        ba = anim(t, b0, 0.3)
        if ba > 0:
            by = int(L.band_y + (1 - anim(t, b0, 0.46, ease_out_quart)) * 40)
            band = rgba_img(self.band, ba)
            c.paste(band, (M, by), band)
            paste(c, self.dl_label, M + L.band_pad, by + L.dl_dy, alpha=ba)
            paste(c, self.dl_date, M + L.band_pad, by + L.date_dy, alpha=ba)
            paste(c, self.dday, RIGHT - L.dday_pad, by + L.dday_dy, alpha=anim(t, q0, 0.2),
                  scale=0.6 + 0.4 * anim(t, q0, 0.38, ease_out_back), anchor="r")
        paste(c, self.ref, RIGHT, L.ref_y, anchor="r", alpha=anim(t, q0 + 0.22, 0.3))
        # point
        t0 = ev["point_in"][0] - 0.06
        paste(c, self.plabel, M, L.pl_y, alpha=anim(t, t0, 0.28), dy=(1 - anim(t, t0, 0.4)) * 14)
        for i, sp in enumerate(self.point):
            t0 = ev["point_in"][i]
            paste(c, sp, M, L.pt_y + i * L.pt_step, alpha=anim(t, t0, 0.32),
                  dy=(1 - anim(t, t0, 0.46, ease_out_quart)) * 28)
        return c


class CTAScene(Scene):
    theme = "light"

    def __init__(self, ep, dur, ev, bg, lay):
        super().__init__("cta", dur, ev, bg, lay)
        L = lay.cta
        self.L = L
        l1, word, l2, dm1, dm2 = ep.cta["lines"]
        self.kicker = text_sprite(ep.cta["kicker"], "ExtraBold", L.kicker_fs, BG, tracking=4)
        self.l1 = fitted(l1, "Black", L.l1_fs, BG)
        self.l2 = fitted(l2, "Black", L.l1_fs, BG)
        # composite sticker: lime rounded plate + word centred by ink bbox
        wsp = fitted(word, "Black", L.word_fs, BG, L.word_w)
        ww = int(wsp.width + L.word_pad)
        self.sticker = rounded_sprite(ww, L.word_h, L.word_r, fill=LIME + (255,))
        ink = wsp.img.crop(wsp.img.getchannel("A").getbbox())
        self.sticker.alpha_composite(ink, ((ww - ink.width) // 2, (L.word_h - ink.height) // 2))
        self.dm = [fitted(s, "Bold", L.dm_fs, BG) for s in (dm1, dm2)]
        self.notes = [fitted(ep.cta["notes"][0], "SemiBold", L.n_fs[0], (34, 36, 40)),
                      fitted(ep.cta["notes"][1], "Medium", L.n_fs[1], (96, 97, 98), minsize=36)]
        self.foot = text_sprite(ep.cta["foot"], "SemiBold", L.foot_fs, (120, 120, 116), tracking=3)

    def render(self, t):
        L, ev = self.L, self.ev
        c = self.bg.light_canvas(t)
        d = ImageDraw.Draw(c)
        k0 = ev["kicker_in"]
        sq = int(self.lay.sq * clamp(anim(t, k0, 0.32, ease_out_back), 0.2, 1.0))
        d.rectangle((M, L.sq_y, M + sq, L.sq_y + sq), fill=BG)
        paste(c, self.kicker, self.lay.kicker_x, L.kicker_y, alpha=anim(t, k0, 0.32),
              dy=(1 - anim(t, k0, 0.42)) * 20)
        t0 = k0 + 0.12
        paste(c, self.l1, 68, L.l1_y, alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        # sticker pop (plate + word move as one)
        t0 = ev["sticker_pop"]
        sa = anim(t, t0, 0.2)
        if sa > 0:
            e = anim(t, t0, 0.46, ease_out_back)
            ss, rot = 0.72 + 0.28 * e, -5 * (1 - e)
            simg = self.sticker
            cx, cy = M + simg.width / 2, L.word_y + L.word_h / 2
            if abs(ss - 1.0) > 0.002:
                simg = simg.resize((max(1, int(simg.width * ss)), max(1, int(simg.height * ss))), Image.LANCZOS)
            if abs(rot) > 0.05:
                simg = simg.rotate(rot, resample=Image.BICUBIC, expand=True)
            simg = rgba_img(simg, sa)
            c.paste(simg, (int(round(cx - simg.width / 2)), int(round(cy - simg.height / 2))), simg)
        t0 = ev["l2_in"]
        paste(c, self.l2, 68, L.l2_y, alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        for i, sp in enumerate(self.dm):
            t0 = ev["dm_in"][i]
            paste(c, sp, L.dm_x, L.dm_y[i], alpha=anim(t, t0, 0.34),
                  dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 44)
        lw = int(CW * anim(t, ev["dm_in"][1] + 0.14, 0.36, ease_out_quart))
        if lw > 0:
            d.rectangle((M, L.rule, M + lw, L.rule + 1), fill=(196, 193, 184))
        for i, sp in enumerate(self.notes):
            t0 = ev["note_in"][i]
            paste(c, sp, M, L.n_y[i], alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.46)) * 24)
        paste(c, self.foot, M, L.foot_y, alpha=anim(t, ev["foot_in"], 0.3))
        return c


def build_scenes(ep, plan, bg, lay):
    """plan: 장면별 {"dur_s", "events"} 목록(표지, 항목…, CTA 순서)."""
    out = [CoverScene(ep, plan[0]["dur_s"], plan[0]["events"], bg, lay)]
    for it, p in zip(ep.items, plan[1:-1]):
        out.append(ItemScene(ep, it, p["dur_s"], p["events"], bg, lay))
    out.append(CTAScene(ep, plan[-1]["dur_s"], plan[-1]["events"], bg, lay))
    return out
