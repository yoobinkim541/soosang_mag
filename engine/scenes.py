# -*- coding: utf-8 -*-
"""장면 템플릿. 각 장면의 render(t)는 장면 로컬 시간 t만의 순수 함수다.

문구·수치는 Episode, 좌표는 layout(릴스/슬라이드), 등장 시각은 ev(이벤트 이름 -> 로컬 초)에서 받는다.
"""
import math
from PIL import Image, ImageDraw, ImageFilter
from core import *
from episode import fit_size, fmt_prize
from layout import M, CW, RIGHT
from motion import NumberRoll, TextReveal, pulse, reveal_crop, spring


def fitted(text, weight, size, color, maxw=CW, minsize=40):
    return text_sprite(text, weight, fit_size(text, weight, size, maxw, minsize), color)


def revealed(text, weight, size, color, maxw=CW, minsize=40, **kw):
    size = fit_size(text, weight, size, maxw, minsize)
    return TextReveal(text_sprite(text, weight, size, color), text, weight, size, color, **kw)


RING_PAD = 40


def glow_ring(w, h, r):
    """긴급 마감 밴드 둘레의 오렌지 글로우"""
    img = Image.new("RGBA", (w + 2 * RING_PAD, h + 2 * RING_PAD), ORANGE + (0,))
    a = Image.new("L", img.size, 0)
    ImageDraw.Draw(a).rounded_rectangle((RING_PAD - 6, RING_PAD - 6, RING_PAD + w + 6, RING_PAD + h + 6), r + 6, fill=230)
    img.putalpha(a.filter(ImageFilter.GaussianBlur(14)))
    return img


class Scene:
    theme = "dark"

    def __init__(self, name, plan, bg, lay):
        self.name, self.bg, self.lay = name, bg, lay
        self.dur, self.ev = plan["dur_s"], plan["events"]
        self.beat = self.dur / plan["beats"]

    def beat_pulse(self, t, t0):
        """t0 이후 2비트 주기로 뛰는 0~1 값(정지 컷에서는 0)"""
        return 0.0 if self.lay.still else pulse(t, 2 * self.beat) * seg(t, t0 + 0.4, t0 + 0.7)


class CoverScene(Scene):
    def __init__(self, ep, plan, bg, lay):
        super().__init__("cover", plan, bg, lay)
        L, cv = lay.cover, ep.cover
        self.L = L
        self.total = NumberRoll(fmt_prize("usd", cv["total_usd"]), "Black", L.cnt_fs, OFF, LIME)
        self.kicker = text_sprite(ep.kicker, "ExtraBold", L.kicker_fs, LIME, tracking=3.5)
        self.head = [fitted(s, "ExtraBold", L.head_fs, OFF) for s in cv["headline"]]
        self.punch = revealed(cv["punch"], "Black", L.punch_fs, LIME, L.punch_w)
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
        ca = anim(t, t0, 0.12)
        cs = 0.5 + 0.5 * spring((t - t0) / 0.5) + 0.03 * self.beat_pulse(t, t0)
        if ca > 0:
            img = self.chip if abs(cs - 1) < 0.001 else self.chip.resize(
                (max(1, int(self.chip_w * cs)), max(1, int(L.chip_h * cs))), Image.LANCZOS)
            img = rgba_img(img, ca)
            cx, cy = RIGHT - self.chip_w / 2, L.chip_y + L.chip_h / 2
            c.paste(img, (int(round(cx - img.width / 2)), int(round(cy - img.height / 2))), img)
            paste(c, self.chip_txt, cx, cy + (L.chip_base - cy) * cs, alpha=ca, anchor="c", scale=cs)
        # headline stack
        for i, sp in enumerate(self.head):
            paste(c, sp, 68, L.head_y[i], dy=(1 - anim(t, 0.02 * i, 0.32, ease_out_quart)) * 30)
        # punch-in: 글자별 바운스. 첫 프레임도 표지로 읽히도록 처음부터 보인다.
        fl = 6 * math.sin((t - 0.55) * 1.6) if t > 0.55 and not self.lay.still else 0
        for i, (dx, sp) in enumerate(self.punch.units):
            e = spring((t - 0.05 * i) / 0.6)
            paste(c, sp, L.punch_x + dx, L.punch_y + fl + (1 - e) * 70)
        # hairline
        lw = int(CW * anim(t, 0.08, 0.28, ease_out_quart))
        if lw > 0:
            d.rectangle((M, L.rule, M + lw, L.rule + 1), fill=(70, 74, 82))
        paste(c, self.label, M, L.label_y, alpha=anim(t, 0.10, 0.24), dy=(1 - anim(t, 0.10, 0.30)) * 14)
        # counter
        self.total.draw(c, L.cnt_x, L.cnt_y, t, ev["counter_start"], ev["counter_end"], self.lay.still)
        t0 = ev["plus_in"]
        paste(c, self.plus, L.plus_x, L.plus_y, alpha=anim(t, t0, 0.25),
              dy=(1 - anim(t, t0, 0.34, ease_out_quart)) * 30)
        t0 = ev["sub_in"]
        paste(c, self.sub, M, L.sub_y, alpha=anim(t, t0, 0.25), dy=(1 - anim(t, t0, 0.34)) * 18)
        return c


class ItemScene(Scene):
    def __init__(self, ep, item, plan, bg, lay):
        super().__init__("item" + item.rank, plan, bg, lay)
        L = lay.item
        self.L = L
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
        self.title = [revealed(s, "ExtraBold", ts, OFF) for s in item.title]
        self.label = text_sprite("PRIZE POOL", "ExtraBold", L.label_fs, LIME, tracking=3.5)
        self.pnote = fitted(item.prize_note, "Medium", L.note_fs[0], (168, 172, 180), CW, L.note_fs[1])
        self.prize = NumberRoll(fmt_prize(item.prize_kind, item.prize_value), "Black",
                                int(item.prize_size * L.prize_scale), OFF, LIME)
        # deadline band
        self.band = rounded_sprite(CW, L.band_h, L.band_r,
                                   fill=ORANGE + (255,) if urgent else OFF + (14,),
                                   border=None if urgent else OFF + (58,), bw=0 if urgent else 2)
        self.ring = glow_ring(CW, L.band_h, L.band_r) if urgent else None
        self.dl_label = fitted(item.dl_label, "SemiBold", L.dl_fs[0], (24, 24, 24) if urgent else (196, 200, 208),
                               560, L.dl_fs[1])
        self.dl_date = text_sprite(item.dl_date, "Bold", L.date_fs, BG if urgent else OFF)
        self.dday = text_sprite(item.dday, "Black", L.dday_fs, BG if urgent else LIME)
        self.ref = text_sprite(ep.dday_note, "Regular", L.ref_fs, (128, 132, 140))
        self.plabel = text_sprite("POINT", "ExtraBold", L.label_fs, LIME, tracking=3.5)
        self.point = [fitted(s, "Regular", L.pt_fs[0], (232, 230, 224), CW, L.pt_fs[1]) for s in item.point]

    def render(self, t):
        L, ev = self.L, self.ev
        c = self.bg.dark_canvas(t, self.glow)
        d = ImageDraw.Draw(c)
        # pill / number
        p0 = ev["pill_in"]
        a = anim(t, p0, 0.32, ease_out_quart)
        if a > 0:
            pill = self.pill if a >= 1 else reveal_crop(self.pill, a)
            c.paste(pill, (M, L.pill_y), pill)
            paste(c, self.pill_txt, M + L.pill_pad, L.pill_base, alpha=anim(t, p0 + 0.14, 0.2))
        paste(c, self.no, RIGHT, L.pill_base, anchor="r", alpha=anim(t, p0 + 0.08, 0.3),
              dy=(1 - anim(t, p0 + 0.08, 0.4)) * 14)
        # rank numeral
        rdy = 7 * math.sin((t - 0.9) * 1.25) if t > 0.9 and not self.lay.still else 0
        paste(c, self.rank, L.rank_x, L.rank_y + rdy, alpha=anim(t, p0, 0.26),
              scale=0.72 + 0.28 * spring((t - p0) / 0.7))
        for i, sp in enumerate(self.host):
            t0 = p0 + 0.14 + i * 0.07
            paste(c, sp, RIGHT, L.host_y + i * L.host_step, anchor="r", alpha=anim(t, t0, 0.3),
                  dy=(1 - anim(t, t0, 0.42, ease_out_quart)) * 20)
        # headline
        for i, tr in enumerate(self.title):
            tr.draw(c, L.title_x, L.title_y + i * L.title_step, t - ev["title_in"] - i * 0.08)
        lw = int(CW * anim(t, ev["title_in"] + 0.26, 0.36, ease_out_quart))
        if lw > 0:
            d.rectangle((M, L.rule, M + lw, L.rule + 1), fill=(70, 74, 82))
        # prize
        c0, c1 = ev["counter_start"], ev["counter_end"]
        paste(c, self.label, M, L.label_y, alpha=anim(t, c0 - 0.04, 0.28), dy=(1 - anim(t, c0 - 0.04, 0.4)) * 14)
        self.prize.draw(c, 66, L.prize_y, t, c0, c1, self.lay.still)
        paste(c, self.pnote, M, L.note_y, alpha=anim(t, c0 + 0.46, 0.3), dy=(1 - anim(t, c0 + 0.46, 0.42)) * 20)
        # deadline band
        b0, q0 = ev["band_in"], ev["dday_pop"]
        ba = anim(t, b0, 0.3)
        if ba > 0:
            by = int(L.band_y + (1 - anim(t, b0, 0.46, ease_out_quart)) * 40)
            beat = self.beat_pulse(t, q0)
            if self.ring and t >= q0:
                glow = rgba_img(self.ring, 0.55 * anim(t, q0, 0.3) + 0.45 * beat)
                c.paste(glow, (M - RING_PAD, by - RING_PAD), glow)
            band = rgba_img(self.band, ba)
            c.paste(band, (M, by), band)
            paste(c, self.dl_label, M + L.band_pad, by + L.dl_dy, alpha=ba)
            paste(c, self.dl_date, M + L.band_pad, by + L.date_dy, alpha=ba)
            # 오른쪽 여백을 지키면서 배지 중심으로 커지도록 center 기준으로 붙인다
            ds = 0.6 + 0.4 * spring((t - q0) / 0.5) + (0.06 * beat if self.ring else 0)
            lift = (ds - 1) * self.dday.width * 0.18
            paste(c, self.dday, RIGHT - L.dday_pad - self.dday.width / 2, by + L.dday_dy + lift,
                  alpha=anim(t, q0, 0.12), scale=ds, anchor="c")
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

    def __init__(self, ep, plan, bg, lay):
        super().__init__("cta", plan, bg, lay)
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
        self.ring = rounded_sprite(ww, L.word_h, L.word_r, border=(150, 205, 0, 255), bw=5)
        self.dm = [revealed(s, "Bold", L.dm_fs, BG, by="word", stagger=0.07) for s in (dm1, dm2)]
        self.notes = [fitted(ep.cta["notes"][0], "SemiBold", L.n_fs[0], (34, 36, 40)),
                      fitted(ep.cta["notes"][1], "Medium", L.n_fs[1], (96, 97, 98), minsize=36)]
        self.foot = text_sprite(ep.cta["foot"], "SemiBold", L.foot_fs, (104, 104, 100), tracking=3)

    def render(self, t):
        L, ev = self.L, self.ev
        c = self.bg.light_canvas(t)
        d = ImageDraw.Draw(c)
        k0 = ev["kicker_in"]
        sq = int(self.lay.sq * clamp(anim(t, k0, 0.32, ease_out_back), 0.2, 1.0))
        if t >= k0:
            d.rectangle((M, L.sq_y, M + sq, L.sq_y + sq), fill=BG)
        paste(c, self.kicker, self.lay.kicker_x, L.kicker_y, alpha=anim(t, k0, 0.32),
              dy=(1 - anim(t, k0, 0.42)) * 20)
        t0 = k0 + 0.12
        paste(c, self.l1, 68, L.l1_y, alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        # sticker pop (plate + word move as one)
        t0 = ev["sticker_pop"]
        sa = anim(t, t0, 0.2)
        if sa > 0:
            e = spring((t - t0) / 0.6)
            ss, rot = 0.72 + 0.28 * e, -6 * (1 - e)
            simg = self.sticker
            cx, cy = M + simg.width / 2, L.word_y + L.word_h / 2
            # 2비트마다 퍼져 나가는 링
            u = ((t - t0) % (2 * self.beat)) / 0.7
            if not self.lay.still and t > t0 + 0.5 and u < 1:
                k = 1 + 0.10 * ease_out_cubic(u)
                ring = self.ring.resize((int(simg.width * k), int(simg.height * (1 + (k - 1) * 2))), Image.BILINEAR)
                ring = rgba_img(ring, (1 - u) * 0.9)
                c.paste(ring, (int(cx - ring.width / 2), int(cy - ring.height / 2)), ring)
            if abs(ss - 1.0) > 0.002:
                simg = simg.resize((max(1, int(simg.width * ss)), max(1, int(simg.height * ss))), Image.LANCZOS)
            if abs(rot) > 0.05:
                simg = simg.rotate(rot, resample=Image.BICUBIC, expand=True)
            simg = rgba_img(simg, sa)
            c.paste(simg, (int(round(cx - simg.width / 2)), int(round(cy - simg.height / 2))), simg)
        t0 = ev["l2_in"]
        paste(c, self.l2, 68, L.l2_y, alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        for i, tr in enumerate(self.dm):
            tr.draw(c, L.dm_x, L.dm_y[i], t - ev["dm_in"][i], mask=False)
        lw = int(CW * anim(t, ev["dm_in"][1] + 0.14, 0.36, ease_out_quart))
        if lw > 0:
            d.rectangle((M, L.rule, M + lw, L.rule + 1), fill=(196, 193, 184))
        for i, sp in enumerate(self.notes):
            t0 = ev["note_in"][i]
            paste(c, sp, M, L.n_y[i], alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.46)) * 24)
        paste(c, self.foot, M, L.foot_y, alpha=anim(t, ev["foot_in"], 0.3))
        return c


def build_scenes(ep, plan, bg, lay):
    """plan: timeline.json의 scenes(표지, 항목…, CTA 순서)"""
    out = [CoverScene(ep, plan[0], bg, lay)]
    out += [ItemScene(ep, it, p, bg, lay) for it, p in zip(ep.items, plan[1:-1])]
    return out + [CTAScene(ep, plan[-1], bg, lay)]
