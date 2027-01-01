# -*- coding: utf-8 -*-
"""장면 템플릿. 각 장면의 render(t)는 장면 로컬 시간 t만의 순수 함수다.

문구·수치는 Episode, 좌표는 layout(릴스/슬라이드), 등장 시각은 timeline.json의 events에서 받는다.
배경(core.Backgrounds) 위에 공식 포스터(없으면 제목을 담은 강조색 판)와 활자만 놓는다. 색·구도는 데이터에서 자동으로 정해진다.
"""
from PIL import Image, ImageDraw
from core import *
from episode import fit_size, fmt_prize
from layout import M
from motion import NumberRoll, TextReveal
from visuals import Poster, empty_slot

PAD = 56                                    # 강조색 판의 위아래 여백
LEAD = 1.06                                 # 제목 행간(글자 크기 배수)


def fitted(text, weight, size, color, maxw, minsize=24):
    return text_sprite(text, weight, fit_size(text, weight, size, maxw, minsize), color)


def flush(text, weight, size):
    """획이 정확히 왼쪽 기준선 M에서 시작하는 x. 큰 글자일수록 글꼴의 왼쪽 여백이 눈에 띈다."""
    return M - font(weight, size).getbbox(text, anchor="ls")[0]


class Scene:
    theme, ink, accent = "dark", OFF, LIME   # 배경 / 글자색 / 강조색

    def __init__(self, name, plan, bg, lay):
        self.name, self.bg, self.lay = name, bg, lay
        self.dur, self.ev = plan["dur_s"], plan["events"]

    def canvas(self, t):
        if self.theme == "light":
            return self.bg.light_canvas(t)
        return self.bg.dark_canvas(t, "orange" if self.accent == ORANGE else "lime")

    def rise(self, c, sp, x, y, t, t0):
        paste(c, sp, x, y, alpha=anim(t, t0, 0.2), dy=(1 - anim(t, t0, 0.4, ease_out_quart)) * 24)


class EditorialScene(Scene):
    """표지와 카드가 함께 쓰는 지면. 포스터가 있으면 사진 아래에 제목을 놓는다.
    없으면 표지는 제목이 지면을 채우고, 카드는 포스터 자리에 강조색 판을 깔아 제목을 그 안에 크게 넣는다."""
    instant = False                         # True면 첫 프레임부터 소개·제목이 보인다(표지 썸네일용)
    panel = 0                               # 강조색 판의 높이(포스터 없는 카드만)

    def setup(self, poster, sub, title, prize, title_inks=None):
        L = self.lay
        maxw = L.right - M
        self.panel = 0 if poster or title_inks else L.photo_h
        self.poster = Poster(empty_slot(poster) if isinstance(poster, str) else Image.open(poster).convert("RGB"), L) if poster else None
        self.sub = fitted(sub, "SemiBold", L.sub, self.ink, maxw)
        ps = fit_size(prize, "ExtraBold", L.prize_photo if poster else L.prize, maxw)
        self.y_foot = L.bottom
        self.y_prize = self.y_foot - L.foot - 36
        self.y_sub = L.top + (self.poster.h if self.poster else self.panel or 20) + 40 + L.sub
        # 제목은 폭에 맞추고, 그래도 상금과 부딪히면 높이에 맞춰 더 줄인다
        ts = min(fit_size(s, "ExtraBold", L.title_photo if poster else L.title, maxw, 56) for s in title)
        room = self.panel - 2 * PAD if self.panel else self.y_prize - round(ps * 0.74) - 24 - self.y_sub - 28
        while ts > 40 and ts * (0.88 + LEAD * (len(title) - 1) + 0.24) > room:
            ts -= 2
        self.title = [TextReveal(text_sprite(s, "ExtraBold", ts, col), s, "ExtraBold", ts, col, by="word", stagger=0.05)
                      for s, col in zip(title, title_inks or [BG if self.panel else self.ink] * len(title))]
        self.lead = round(ts * LEAD)
        self.title_x = [flush(s, "ExtraBold", ts) for s in title]
        self.prize_x = flush(prize, "ExtraBold", ps)
        self.prize = NumberRoll(prize, "ExtraBold", ps, self.ink if title_inks else self.accent)
        self.y_title = self.y_sub + 28 + round(ts * 0.88)
        if self.panel:                      # 제목은 판의 아래쪽에 붙인다
            self.y_title = L.top + self.panel - PAD - round(ts * 0.12) - (len(title) - 1) * self.lead

    def draw_body(self, t):
        L, ev = self.lay, self.ev
        c = self.canvas(t)
        if self.poster:
            self.poster.draw(c, L.top, 1 if L.still else clamp(t / self.dur),
                             1 if L.still or self.instant else anim(t + 1 / FPS, 0, 0.5, ease_out_quart))
        if self.panel:
            h = round(self.panel * (1 if L.still else anim(t + 1 / FPS, 0, 0.5, ease_out_quart)))
            ImageDraw.Draw(c).rectangle((0, L.top, L.w, L.top + h - 1), fill=self.accent)
        s0 = -9 if self.instant else ev["sub_in"]
        h0 = -9 if self.instant else ev["title_in"]
        self.rise(c, self.sub, M, self.y_sub, t, s0)
        for i, tr in enumerate(self.title):
            tr.draw(c, self.title_x[i], self.y_title + i * self.lead, t - h0 - i * 0.08)
        self.prize.draw(c, self.prize_x, self.y_prize, t, ev["counter_start"], ev["counter_end"])
        return c


class CoverScene(EditorialScene):
    instant = True

    def __init__(self, ep, plan, bg, lay):
        super().__init__("cover", plan, bg, lay)
        cv = ep.cover
        self.setup(cv["slot"], ep.kicker, [*cv["headline"], cv["punch"]], cv["total"],
                   [OFF] * len(cv["headline"]) + [LIME])
        self.foot = fitted(cv["foot"], "SemiBold", lay.foot, self.ink, lay.right - M)

    def render(self, t):
        c = self.draw_body(t)
        self.rise(c, self.foot, M, self.y_foot, t, self.ev["foot_in"])
        return c


class ItemScene(EditorialScene):
    """강조색이 곧 정보다: 오렌지 = 마감 임박, 라임 = 나머지."""

    def __init__(self, item, plan, bg, lay):
        super().__init__("item" + item.rank, plan, bg, lay)
        self.accent = ORANGE if item.urgent else LIME
        self.setup(item.poster, item.sub_line, item.title, fmt_prize(item.prize_kind, item.prize_value))
        self.dday = text_sprite(item.dday, "ExtraBold", lay.foot, self.accent)
        self.x_deadline = M + self.dday.width + 22
        self.deadline = fitted(item.deadline, "SemiBold", lay.foot, self.ink, lay.right - self.x_deadline)

    def render(self, t):
        c = self.draw_body(t)
        t0 = self.ev["dday_pop"]
        self.rise(c, self.dday, M, self.y_foot, t, t0)
        self.rise(c, self.deadline, self.x_deadline, self.y_foot, t, t0 + 0.06)
        return c


class CTAScene(Scene):
    theme, ink = "light", BG

    def __init__(self, ep, plan, bg, lay):
        super().__init__("cta", plan, bg, lay)
        l1, word, l2, dm1, dm2 = ep.cta["lines"]
        maxw = lay.right - M
        size = min(fit_size(s, "ExtraBold", 216, maxw, 56) for s in (l1, word, l2))
        self.lead = round(size * LEAD)
        self.big = [(text_sprite(s, "ExtraBold", size, BG), flush(s, "ExtraBold", size), ev) for s, ev in
                    ((l1, "l1_in"), (word, "keyword_in"), (l2, "l2_in"))]
        x0, y0, x1, y1 = font("ExtraBold", size).getbbox(word, anchor="ls")
        self.mark = (0, y0 - 14, M + x1 - x0 + 28, y1 + 14)      # 댓글 키워드에 긋는 라임 형광펜(왼쪽 끝까지)
        self.dm = [fitted(s, "SemiBold", 56, BG, maxw) for s in (dm1, dm2)]
        self.foot = fitted(ep.cta["foot"], "Medium", 34, (84, 85, 88), maxw)

    def render(self, t):
        ev, y = self.ev, self.lay.cta_y
        c = self.canvas(t)
        e = anim(t, ev["keyword_in"], 0.35, ease_out_quart)
        if e > 0:
            x0, y0, x1, y1 = self.mark
            ImageDraw.Draw(c).rectangle((x0, y + self.lead + y0, round(x1 * e), y + self.lead + y1), fill=LIME)
        for i, (sp, x, key) in enumerate(self.big):
            self.rise(c, sp, x, y + i * self.lead, t, ev[key])
        for i, sp in enumerate(self.dm):
            self.rise(c, sp, M, y + 2 * self.lead + 150 + i * 76, t, ev["dm_in"][i])
        self.rise(c, self.foot, M, self.lay.bottom, t, ev["foot_in"])
        return c


def build_scenes(ep, plan, bg, lay):
    """plan: timeline.json의 scenes(표지, 항목…, CTA 순서)"""
    return ([CoverScene(ep, plan[0], bg, lay)]
            + [ItemScene(it, p, bg, lay) for it, p in zip(ep.items, plan[1:-1])]
            + [CTAScene(ep, plan[-1], bg, lay)])
