# -*- coding: utf-8 -*-
"""Scenes for Contest Magazine Ep.01."""
import math
from PIL import Image, ImageDraw
from core import *

# ------------------------------------------------------------------ data
ITEMS = [
    dict(  # shown first = rank 05
        rank="05", tag="HACKATHON · SEOUL",
        host=["서울대 학습과학연구소", "AI기반교육연구센터"],
        title=["학습과학", "해커톤 2027"],
        prize_kind="krw", prize_value=600, prize_size=190,
        prize_note="1등 300만 · 2등 200만 · 3등 100만 + 숙식",
        dl_label="접수 마감 · 시각 미표기",
        dl_date="2027.01.04 (월)",
        dday="D-3", urgent=True,
        point=["AI로 '배움의 앱' 만들기 — 무료,", "관악캠퍼스 2박 3일 숙식 제공"],
    ),
    dict(
        rank="04", tag="HARDWARE · ARDUINO",
        host=["Hackster × Arduino", "× Renesas"],
        title=["Emotion", "in Motion"],
        prize_kind="usd", prize_value=14500, prize_size=168,
        prize_note="1등 $5,000 · 7개 작품 시상 + 보드 500개",
        dl_label="무료 UNO R4 WiFi 보드 신청 마감",
        dl_date="2027.01.11 (월) 16:59",
        dday="D-10", urgent=False,
        point=["UNO R4 WiFi로 만드는 감정·모션 로봇", "만 18세 이상 누구나, 참가 무료"],
    ),
    dict(
        rank="03", tag="ANIMATION · GLOBAL",
        host=["Global Original", "Animation Challenge"],
        title=["KlingAI ×", "OpenArt"],
        prize_kind="usd", prize_value=28000, prize_size=168,
        prize_note="Grand Jury Prize $5,000 · 16개 시상",
        dl_label="작품 접수 마감",
        dl_date="2027.01.15 (금) 16:59",
        dday="D-14", urgent=False,
        point=["Kling 4.5로 45초~3분 애니메이션", "SNS 공개 게시가 필수 조건"],
    ),
    dict(
        rank="02", tag="AI ANIMATION · GLOBAL",
        host=["TapNow × Kling AI", "Original Animation Contest"],
        title=["TapNow ×", "Kling AI Film"],
        prize_kind="usd", prize_value=60000, prize_size=168,
        prize_note="1등 $20,000 · 파이널리스트 100편 각 $100",
        dl_label="시리즈 첫 화 제출 마감",
        dl_date="2027.01.16 (토) 00:59",
        dday="D-15", urgent=False,
        point=["Kling 4.5로 2~10분 애니 '첫 화'", "5인 이하 팀 · 참가 무료"],
    ),
    dict(
        rank="01", tag="KAGGLE · QUANTUM",
        host=["Google Quantum AI", "Kaggle Competition"],
        title=["Google", "Quantum AI"],
        prize_kind="usd", prize_value=150000, prize_size=168,
        prize_note="1등 $50,000 · 2위 $25,000 · 3위 $10,000",
        dl_label="참가(규칙 동의) 마감 · 최종 제출 1.21",
        dl_date="2027.01.14 (목) 08:59",
        dday="D-13", urgent=False,
        point=["양자 회로의 Toffoli·큐비트 최소화", "양자물리 배경 없이 도전 · AI 환영"],
    ),
]

def fit_size(text, weight, size, maxw, minsize=40):
    s = size
    while s > minsize and font(weight, s).getlength(text) > maxw:
        s -= 2
    return s

def fmt_prize(kind, v):
    if kind == "usd":
        return f"${int(v):,}"
    return f"{int(v)}만 원"

# ------------------------------------------------------------------ base
class Scene:
    theme = "dark"
    def __init__(self, name, dur):
        self.name = name
        self.dur = dur

class CoverScene(Scene):
    theme = "dark"
    glow = "lime"
    def __init__(self, bg):
        super().__init__("cover", 2.4)
        self.bg = bg
        self.kicker = text_sprite("2027 JANUARY · AI & HACKATHON", "ExtraBold", 28, LIME, tracking=3.5)
        self.t1 = text_sprite("놓치면 아까운", "ExtraBold", fit_size("놓치면 아까운", "ExtraBold", 140, 936), OFF)
        self.t2 = text_sprite("AI·해커톤", "ExtraBold", fit_size("AI·해커톤", "ExtraBold", 140, 936), OFF)
        self.t3 = text_sprite("TOP 5", "Black", fit_size("TOP 5", "Black", 340, 940), LIME)
        self.label = text_sprite("TOTAL PRIZE — 총상금", "ExtraBold", 26, (156, 160, 168), tracking=3.5)
        self.plus = text_sprite("+ 600만 원", "Black", fit_size("+ 600만 원", "Black", 110, 936), LIME)
        self.sub = text_sprite("≈ 약 3억 6천만 원 (환율 1,400원 기준) · 5곳 모두 무료", "SemiBold", 38, (176, 180, 188))
        self.chip_txt = text_sprite("최단 마감 D-3", "ExtraBold", 30, BG)
        cw = int(self.chip_txt.width + 56)
        self.chip = rounded_sprite(cw, 60, 30, fill=ORANGE + (255,))
        self.chip_w = cw

    def render(self, t):
        c = self.bg.dark_canvas(t, self.glow)
        d = ImageDraw.Draw(c)
        # kicker (already on at frame 0 so the first frame works as a cover)
        sq = int(16 * s_clamp(anim(t, 0.0, 0.22, ease_out_back), 0.2, 1.0))
        d.rectangle((72, 336, 72 + sq, 336 + sq), fill=LIME)
        paste(c, self.kicker, 100, 352, alpha=1.0, dy=(1 - anim(t, 0.0, 0.3, ease_out_quart)) * 16)
        # urgency chip top-right
        ca = anim(t, 0.78, 0.22); cs = 0.5 + 0.5 * anim(t, 0.78, 0.34, ease_out_back)
        if ca > 0:
            img = self.chip if cs >= 0.999 else self.chip.resize((max(1, int(self.chip_w * cs)), max(1, int(60 * cs))), Image.LANCZOS)
            x = 1008 - self.chip_w
            y = 322 + (60 - img.height) // 2
            c.paste(rgba_img(img, ca), (x, y), rgba_img(img, ca))
            paste(c, self.chip_txt, 1008 - 28, 352, alpha=ca, anchor="r", scale=cs)
        # headline stack
        for sp, y, t0, dly in ((self.t1, 520, 0.0, 30), (self.t2, 678, 0.02, 30)):
            dy = (1 - anim(t, t0, 0.32, ease_out_quart)) * dly
            paste(c, sp, 68, y, alpha=1.0, dy=dy)
        # TOP 5 punch-in
        sc = 0.90 + 0.10 * anim(t, 0.0, 0.42, ease_out_back)
        fl = 6 * math.sin((t - 0.55) * 1.6) if t > 0.55 else 0
        paste(c, self.t3, 62, 1012 + fl, alpha=1.0, scale=sc)
        # hairline
        lw = int(936 * anim(t, 0.08, 0.28, ease_out_quart))
        if lw > 0:
            d.rectangle((72, 1068, 72 + lw, 1069), fill=(70, 74, 82))
        # total prize label
        paste(c, self.label, 72, 1122, alpha=anim(t, 0.10, 0.24), dy=(1 - anim(t, 0.10, 0.30)) * 14)
        # counter
        cnt_t = seg(t, 0.12, 0.80)
        val = int(round(252500 * ease_out_cubic(cnt_t)))
        ps = 152
        a = anim(t, 0.12, 0.14)
        pop = 1.0 + 0.035 * math.sin(math.pi * seg(t, 0.80, 1.0)) if t > 0.80 else 1.0
        sp = text_sprite(fmt_prize("usd", val), "Black", ps, OFF, cache=False)
        paste(c, sp, 68, 1294, alpha=a, scale=pop)
        # + 600만 원
        a2 = anim(t, 0.45, 0.25); dy2 = (1 - anim(t, 0.45, 0.34, ease_out_quart)) * 30
        paste(c, self.plus, 66, 1440, alpha=a2, dy=dy2)
        # sub line
        a3 = anim(t, 0.62, 0.25); dy3 = (1 - anim(t, 0.62, 0.34)) * 18
        paste(c, self.sub, 72, 1506, alpha=a3, dy=dy3)
        return c

def s_clamp(x, a, b):
    return max(a, min(b, x))

# ------------------------------------------------------------------ item
class ItemScene(Scene):
    theme = "dark"
    def __init__(self, bg, item):
        super().__init__("item" + item["rank"], item.get("dur", 4.8))
        self.bg = bg
        self.it = item
        self.glow = "orange" if item["urgent"] else "lime"
        # pill
        self.pill_txt = text_sprite(item["tag"], "ExtraBold", 26, BG, tracking=2.5)
        pw = int(self.pill_txt.width + 52)
        self.pill = rounded_sprite(pw, 54, 27, fill=LIME + (255,))
        self.pill_w = pw
        self.no = text_sprite(f"NO.{item['rank']} / 05", "SemiBold", 26, (146, 150, 158), tracking=2.5)
        # rank numeral
        self.rank = text_sprite(item["rank"], "Black", 290, LIME)
        # host
        self.host = [text_sprite(line, "Medium", fit_size(line, "Medium", 34, 520, 24), (176, 180, 188)) for line in item["host"]]
        # title
        ts = min(fit_size(l, "ExtraBold", 116, 936, 56) for l in item["title"])
        self.title = [text_sprite(l, "ExtraBold", ts, OFF) for l in item["title"]]
        self.label = text_sprite("PRIZE POOL", "ExtraBold", 24, LIME, tracking=3.5)
        self.pnote = text_sprite(item["prize_note"], "Medium", fit_size(item["prize_note"], "Medium", 38, 936, 26), (168, 172, 180))
        # band
        self.band = rounded_sprite(936, 126, 30, fill=(OFF + (14,)) if not item["urgent"] else (ORANGE + (255,)),
                                   border=None if item["urgent"] else (OFF + (58,)), bw=0 if item["urgent"] else 2)
        lab_col = (24, 24, 24) if item["urgent"] else (196, 200, 208)
        date_col = BG if item["urgent"] else OFF
        dday_col = BG if item["urgent"] else LIME
        self.dl_label = text_sprite(item["dl_label"], "SemiBold", fit_size(item["dl_label"], "SemiBold", 25, 560, 18), lab_col)
        self.dl_date = text_sprite(item["dl_date"], "Bold", 50, date_col)
        self.dday = text_sprite(item["dday"], "Black", 84, dday_col)
        self.dday_note = text_sprite("D-day는 2027.01.01 기준", "Regular", 24, (128, 132, 140))
        self.plabel = text_sprite("POINT", "ExtraBold", 24, LIME, tracking=3.5)
        self.point = [text_sprite(l, "Regular", fit_size(l, "Regular", 46, 936, 30), (232, 230, 224)) for l in item["point"]]

    def render(self, t):
        c = self.bg.dark_canvas(t, self.glow)
        d = ImageDraw.Draw(c)
        it = self.it
        # pill
        a = anim(t, 0.26, 0.32); dx = -(1 - anim(t, 0.26, 0.45, ease_out_quart)) * 46
        if a > 0:
            c.paste(rgba_img(self.pill, a), (72 + int(dx), 316), rgba_img(self.pill, a))
            paste(c, self.pill_txt, 72 + 26, 352, alpha=a, dx=dx)
        paste(c, self.no, 1008, 352, anchor="r", alpha=anim(t, 0.34, 0.3), dy=(1 - anim(t, 0.34, 0.4)) * 14)
        # rank numeral
        ra = anim(t, 0.26, 0.26)
        rs = 0.78 + 0.22 * anim(t, 0.26, 0.52, ease_out_back)
        rdy = 0
        if t > 0.9:
            rdy = 7 * math.sin((t - 0.9) * 1.25)
        paste(c, self.rank, 62, 630 + rdy, alpha=ra, scale=rs)
        # host right column
        for i, sp in enumerate(self.host):
            t0 = 0.40 + i * 0.07
            paste(c, sp, 1008, 500 + i * 48, anchor="r", alpha=anim(t, t0, 0.3),
                  dy=(1 - anim(t, t0, 0.42, ease_out_quart)) * 20)
        # headline
        for i, sp in enumerate(self.title):
            t0 = 0.46 + i * 0.08
            paste(c, sp, 70, 772 + i * 114, alpha=anim(t, t0, 0.34),
                  dy=(1 - anim(t, t0, 0.5, ease_out_quart)) * 54)
        # hairline
        lw = int(936 * anim(t, 0.72, 0.36, ease_out_quart))
        if lw > 0:
            d.rectangle((72, 944, 72 + lw, 945), fill=(70, 74, 82))
        # prize
        paste(c, self.label, 72, 996, alpha=anim(t, 0.82, 0.28), dy=(1 - anim(t, 0.82, 0.4)) * 14)
        ct0 = 0.86
        cnt_t = seg(t, ct0, ct0 + 0.72)
        val = it["prize_value"] * ease_out_cubic(cnt_t)
        pa = anim(t, ct0, 0.16)
        pop = 1.0 + (0.03 * math.sin(math.pi * seg(t, ct0 + 0.72, ct0 + 1.0)) if t > ct0 + 0.72 else 0.0)
        disp = fmt_prize(it["prize_kind"], round(val))
        sp = text_sprite(disp, "Black", it["prize_size"], OFF, cache=False)
        paste(c, sp, 66, 1140, alpha=pa, scale=pop)
        # prize note
        paste(c, self.pnote, 72, 1230, alpha=anim(t, 1.32, 0.3), dy=(1 - anim(t, 1.32, 0.42)) * 20)
        # deadline band
        ba = anim(t, 1.12, 0.3); bdy = (1 - anim(t, 1.12, 0.46, ease_out_quart)) * 40
        if ba > 0:
            by = int(1268 + bdy)
            c.paste(rgba_img(self.band, ba), (72, by), rgba_img(self.band, ba))
            paste(c, self.dl_label, 72 + 36, by + 45, alpha=ba)
            paste(c, self.dl_date, 72 + 36, by + 103, alpha=ba)
            da = anim(t, 1.40, 0.2); ds = 0.6 + 0.4 * anim(t, 1.40, 0.38, ease_out_back)
            paste(c, self.dday, 1008 - 38, by + 96, alpha=da, scale=ds, anchor="r")
        paste(c, self.dday_note, 1008, 1436, anchor="r", alpha=anim(t, 1.62, 0.3))
        # point
        paste(c, self.plabel, 72, 1442, alpha=anim(t, 1.42, 0.28), dy=(1 - anim(t, 1.42, 0.4)) * 14)
        for i, sp in enumerate(self.point):
            t0 = 1.48 + i * 0.08
            paste(c, sp, 72, 1502 + i * 58, alpha=anim(t, t0, 0.32),
                  dy=(1 - anim(t, t0, 0.46, ease_out_quart)) * 28)
        return c

# ------------------------------------------------------------------ CTA
class CTAScene(Scene):
    theme = "light"
    def __init__(self, bg):
        super().__init__("cta", 4.56)
        self.bg = bg
        self.kicker = text_sprite("COMMENT EVENT", "ExtraBold", 28, BG, tracking=4)
        self.l1 = text_sprite("댓글에", "Black", fit_size("댓글에", "Black", 132, 936), BG)
        self.word = text_sprite("'공모전'", "Black", fit_size("'공모전'", "Black", 150, 760), BG)
        ww = int(self.word.width + 92)
        self.sticker = rounded_sprite(ww, 200, 40, fill=LIME + (255,))
        self.sticker_w = ww
        # composite sticker: lime rounded plate + word centred by ink bbox
        comp = Image.new("RGBA", (ww, 200), (0, 0, 0, 0))
        comp.alpha_composite(self.sticker)
        wimg = self.word.img
        bbox = wimg.getchannel("A").getbbox()
        wc = wimg.crop(bbox)
        comp.alpha_composite(wc, ((ww - wc.width) // 2, (200 - wc.height) // 2))
        self.sticker_comp = comp
        self.l2 = text_sprite("남기면", "Black", 132, BG)
        self.l3 = text_sprite("링크 + 마감 요약을", "Bold", fit_size("링크 + 마감 요약을", "Bold", 82, 936), BG)
        self.l4 = text_sprite("DM으로 바로 보내드려요", "Bold", fit_size("DM으로 바로 보내드려요", "Bold", 82, 936), BG)
        self.s1 = text_sprite("저장해 두고 마감 전에 다시 보기", "SemiBold", fit_size("저장해 두고 마감 전에 다시 보기", "SemiBold", 46, 936), (34, 36, 40))
        self.s2 = text_sprite("친구에게 공유하면 같이 준비할 수 있어요", "Medium", fit_size("친구에게 공유하면 같이 준비할 수 있어요", "Medium", 44, 936), (96, 97, 98))
        self.foot = text_sprite("CONTEST MAGAZINE — EP.01 · 2027.01", "SemiBold", 24, (120, 120, 116), tracking=3)

    def render(self, t):
        c = self.bg.light_canvas(t)
        d = ImageDraw.Draw(c)
        # kicker
        sq = int(16 * s_clamp(anim(t, 0.22, 0.32, ease_out_back), 0.2, 1.0))
        d.rectangle((72, 376, 72 + sq, 376 + sq), fill=BG)
        paste(c, self.kicker, 100, 392, alpha=anim(t, 0.22, 0.32), dy=(1 - anim(t, 0.22, 0.42)) * 20)
        # l1
        paste(c, self.l1, 68, 560, alpha=anim(t, 0.34, 0.34), dy=(1 - anim(t, 0.34, 0.5, ease_out_quart)) * 54)
        # sticker pop (plate + word move as one)
        sa = anim(t, 0.58, 0.2)
        ss = 0.72 + 0.28 * anim(t, 0.58, 0.46, ease_out_back)
        rot = -5 * (1 - anim(t, 0.58, 0.46, ease_out_back))
        if sa > 0:
            simg = self.sticker_comp
            if abs(ss - 1.0) > 0.002:
                simg = simg.resize((max(1, int(self.sticker_w * ss)), max(1, int(200 * ss))), Image.LANCZOS)
            if abs(rot) > 0.05:
                simg = simg.rotate(rot, resample=Image.BICUBIC, expand=True)
            simg = rgba_img(simg, sa)
            cx = 72 + self.sticker_w / 2; cy = 640 + 100
            c.paste(simg, (int(round(cx - simg.width / 2)), int(round(cy - simg.height / 2))), simg)
        # l2
        paste(c, self.l2, 68, 974, alpha=anim(t, 0.78, 0.34), dy=(1 - anim(t, 0.78, 0.5, ease_out_quart)) * 54)
        # l3 / l4
        paste(c, self.l3, 70, 1094, alpha=anim(t, 0.94, 0.34), dy=(1 - anim(t, 0.94, 0.5, ease_out_quart)) * 44)
        paste(c, self.l4, 70, 1190, alpha=anim(t, 1.04, 0.34), dy=(1 - anim(t, 1.04, 0.5, ease_out_quart)) * 44)
        # hairline
        lw = int(936 * anim(t, 1.18, 0.36, ease_out_quart))
        if lw > 0:
            d.rectangle((72, 1244, 72 + lw, 1245), fill=(196, 193, 184))
        service = anim(t, 1.30, 0.34); dy = (1 - anim(t, 1.30, 0.46)) * 24
        paste(c, self.s1, 72, 1306, alpha=service, dy=dy)
        paste(c, self.s2, 72, 1370, alpha=anim(t, 1.42, 0.34), dy=(1 - anim(t, 1.42, 0.46)) * 24)
        paste(c, self.foot, 72, 1468, alpha=anim(t, 1.60, 0.3))
        return c
