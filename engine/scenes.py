# -*- coding: utf-8 -*-
"""장면 템플릿. 각 장면의 render(t)는 장면 로컬 시간 t만의 순수 함수다.

문구·수치는 Episode, 좌표는 layout(릴스/슬라이드), 등장 시각은 timeline.json의 events에서 받는다.
한 화면에는 히어로 1개 + 한 줄 소개 + 제목 + 숫자 + 마무리 한 줄만 둔다.
"""
from PIL import Image, ImageDraw, ImageFilter
from core import *
from episode import fit_size, fmt_prize
from layout import M, CW, TX
from motion import NumberRoll, TextReveal, pulse, reveal_crop, spring
from visuals import Poster, Type3D

SOFT = (206, 208, 212)                      # 보조 문장
RING_PAD = 40


def fitted(text, weight, size, color, maxw=CW, minsize=40):
    return text_sprite(text, weight, fit_size(text, weight, size, maxw, minsize), color)


def revealed(text, weight, size, color, maxw=CW, minsize=40, **kw):
    size = fit_size(text, weight, size, maxw, minsize)
    return TextReveal(text_sprite(text, weight, size, color), text, weight, size, color, **kw)


def paste_scaled(c, img, cx, cy, scale):
    if abs(scale - 1) > 0.001:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    c.paste(img, (int(round(cx - img.width / 2)), int(round(cy - img.height / 2))), img)


class Scene:
    theme = "dark"

    def __init__(self, name, plan, bg, lay):
        self.name, self.bg, self.lay = name, bg, lay
        self.dur, self.ev = plan["dur_s"], plan["events"]
        self.beat = self.dur / plan["beats"]

    def beat_pulse(self, t, t0):
        """t0 이후 2비트 주기로 뛰는 0~1 값(정지 컷에서는 0)"""
        return 0.0 if self.lay.still else pulse(t, 2 * self.beat) * seg(t, t0 + 0.4, t0 + 0.7)


class EditorialScene(Scene):
    """히어로(3D 숫자 또는 포스터) + 하단 좌측 세로 바 옆 정보(style_guide 6-1). 표지와 카드가 함께 쓴다."""
    instant = False                         # True면 첫 프레임부터 소개·제목이 보인다(표지 썸네일용)

    def setup(self, look, hero, sub, title, prize, accent):
        L = self.lay
        self.accent = accent
        glow = "orange" if accent == ORANGE else "lime"
        if look["path"]:
            self.hero = None
            self.poster = Poster(Image.open(look["path"]).convert("RGB"), L, look["tone"], accent)
        else:
            self.hero = Type3D(hero, L.hero_fs, CW - 130, lambda t: self.bg.dark_canvas(t, glow), L, accent)
        maxw = L.right - TX
        self.sub = fitted(sub, "Medium", L.sub, SOFT, maxw, 24)
        ts = min(fit_size(s, "ExtraBold", L.title, maxw, 56) for s in title)
        self.title = [revealed(s, "ExtraBold", ts, OFF) for s in title]
        self.prize = NumberRoll(prize, "Black", fit_size(prize, "Black", L.prize, maxw), accent, OFF)
        # 바닥에서 위로 쌓은 기준선
        self.y_foot = L.bottom
        self.y_prize = self.y_foot - 106
        self.y_title = self.y_prize - int(L.prize * 0.72) - 74 - L.lead * (len(title) - 1)
        self.y_sub = self.y_title - int(ts * 0.74) - 40
        bar_top = self.y_sub - int(L.sub * 0.8)
        self.bar_y = bar_top
        self.bar = Image.new("RGBA", (8, self.y_title + L.lead * (len(title) - 1) - bar_top + 4), accent + (255,))

    def draw_body(self, t):
        L, ev = self.lay, self.ev
        u = 0.5 if L.still else clamp(t / self.dur)   # 슬라이드는 켄번즈 중간 프레임을 대표 컷으로
        swing = 0 if L.still else (1 - spring(t / 0.9)) * (0.45 if self.instant else 1)
        c = self.hero.render(t, u, swing) if self.hero else self.poster.render(u, swing)
        s0 = -9 if self.instant else ev["sub_in"]
        h0 = -9 if self.instant else ev["title_in"]
        bar = reveal_crop(self.bar, anim(t, s0, 0.5, ease_out_quart), up=True)
        c.paste(bar, (M, self.bar_y), bar)
        paste(c, self.sub, TX, self.y_sub, alpha=anim(t, s0, 0.3), dy=(1 - anim(t, s0, 0.42)) * 20)
        for i, tr in enumerate(self.title):
            tr.draw(c, TX - 4, self.y_title + i * L.lead, t - h0 - i * 0.08)
        self.prize.draw(c, TX - 4, self.y_prize, t, ev["counter_start"], ev["counter_end"], L.still)
        return c


class CoverScene(EditorialScene):
    instant = True

    def __init__(self, ep, plan, bg, lay):
        super().__init__("cover", plan, bg, lay)
        cv = ep.cover
        self.setup(cv["look"], cv["punch"], ep.kicker, cv["headline"], fmt_prize("usd", cv["total_usd"]), LIME)
        self.foot = fitted(cv["foot"], "Medium", lay.foot, SOFT, lay.right - TX, 24)

    def render(self, t):
        c = self.draw_body(t)
        t0 = self.ev["foot_in"]
        paste(c, self.foot, TX, self.y_foot, alpha=anim(t, t0, 0.3), dy=(1 - anim(t, t0, 0.42)) * 20)
        return c


class ItemScene(EditorialScene):
    def __init__(self, ep, item, plan, bg, lay):
        super().__init__("item" + item.rank, plan, bg, lay)
        accent = ORANGE if item.urgent else LIME
        # 포스터가 히어로 자리를 쓰면 순위는 소개 줄 앞에 적는다
        sub = f"NO.{item.rank} — {item.sub}" if item.look["path"] else item.sub
        self.setup(item.look, item.rank, sub, item.title, fmt_prize(item.prize_kind, item.prize_value), accent)
        self.dday = text_sprite(item.dday, "Black", lay.foot + 2, BG)
        self.badge = rounded_sprite(int(self.dday.width + 44), 62, 18, fill=accent + (255,))
        self.ring = None
        if item.urgent:                     # 긴급 배지 둘레 글로우
            w, h = self.badge.size
            a = Image.new("L", (w + 2 * RING_PAD, h + 2 * RING_PAD), 0)
            ImageDraw.Draw(a).rounded_rectangle((RING_PAD - 5, RING_PAD - 5, RING_PAD + w + 5, RING_PAD + h + 5), 22, fill=230)
            self.ring = Image.new("RGBA", a.size, ORANGE + (0,))
            self.ring.putalpha(a.filter(ImageFilter.GaussianBlur(14)))
        self.deadline = fitted(item.deadline, "Medium", lay.foot, SOFT, lay.right - TX - self.badge.width - 24, 24)

    def render(self, t):
        c = self.draw_body(t)
        t0 = self.ev["dday_pop"]
        if t >= t0:
            beat = self.beat_pulse(t, t0) if self.ring else 0
            ds = 0.6 + 0.4 * spring((t - t0) / 0.5) + 0.06 * beat
            cap = self.lay.foot * 0.36
            cx, cy = TX + self.badge.width / 2, self.y_foot - cap
            if self.ring:
                glow = rgba_img(self.ring, 0.55 * anim(t, t0, 0.3) + 0.45 * beat)
                paste_scaled(c, glow, cx, cy, 1)
            paste_scaled(c, self.badge, cx, cy, ds)
            paste(c, self.dday, cx, cy + cap * ds, scale=ds, anchor="c")
        paste(c, self.deadline, TX + self.badge.width + 24, self.y_foot, alpha=anim(t, t0 + 0.06, 0.3),
              dx=-(1 - anim(t, t0 + 0.06, 0.42, ease_out_quart)) * 24)
        return c


class CTAScene(Scene):
    theme = "light"

    def __init__(self, ep, plan, bg, lay):
        super().__init__("cta", plan, bg, lay)
        l1, word, l2, dm1, dm2 = ep.cta["lines"]
        self.l1 = fitted(l1, "Black", 136, BG)
        self.l2 = fitted(l2, "Black", 136, BG)
        # composite sticker: lime rounded plate + word centred by ink bbox
        wsp = fitted(word, "Black", 168, BG, 800)
        ww, wh = int(wsp.width + 96), 216
        self.sticker = rounded_sprite(ww, wh, 44, fill=LIME + (255,))
        ink = wsp.img.crop(wsp.img.getchannel("A").getbbox())
        self.sticker.alpha_composite(ink, ((ww - ink.width) // 2, (wh - ink.height) // 2))
        self.ring = rounded_sprite(ww, wh, 44, border=(150, 205, 0, 255), bw=5)
        self.dm = [revealed(s, "SemiBold", 62, BG, by="word", stagger=0.07) for s in (dm1, dm2)]
        self.foot = fitted(ep.cta["foot"], "Medium", 32, (84, 85, 88), minsize=24)

    def render(self, t):
        ev, y = self.ev, self.lay.cta_y
        c = self.bg.light_canvas(t)
        t0 = ev["l1_in"]
        paste(c, self.l1, M - 4, y, alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        # sticker pop (plate + word move as one)
        t0 = ev["sticker_pop"]
        sa = anim(t, t0, 0.2)
        if sa > 0:
            e = spring((t - t0) / 0.6)
            cx, cy = M + self.sticker.width / 2, y + 166
            # 2비트마다 퍼져 나가는 링
            u = ((t - t0) % (2 * self.beat)) / 0.7
            if not self.lay.still and t > t0 + 0.5 and u < 1:
                grow = 40 * ease_out_cubic(u)
                ring = self.ring.resize((int(self.ring.width + grow), int(self.ring.height + grow)), Image.BILINEAR)
                paste_scaled(c, rgba_img(ring, (1 - u) * 0.9), cx, cy, 1)
            simg = self.sticker
            if t < t0 + 0.6:
                simg = simg.rotate(-6 * (1 - e), resample=Image.BICUBIC, expand=True)
            paste_scaled(c, rgba_img(simg, sa), cx, cy, 0.72 + 0.28 * e)
        t0 = ev["l2_in"]
        paste(c, self.l2, M - 4, y + 420, alpha=anim(t, t0, 0.34), dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        for i, tr in enumerate(self.dm):
            tr.draw(c, M, y + 556 + i * 80, t - ev["dm_in"][i], mask=False)
        paste(c, self.foot, M, self.lay.bottom, alpha=anim(t, ev["foot_in"], 0.3))
        return c


def build_scenes(ep, plan, bg, lay):
    """plan: timeline.json의 scenes(표지, 항목…, CTA 순서)"""
    return ([CoverScene(ep, plan[0], bg, lay)]
            + [ItemScene(ep, it, p, bg, lay) for it, p in zip(ep.items, plan[1:-1])]
            + [CTAScene(ep, plan[-1], bg, lay)])
