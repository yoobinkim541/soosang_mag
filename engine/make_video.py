# -*- coding: utf-8 -*-
"""공통 크롬 + Timeline + 릴스 프레임 파이프라인."""
import os, subprocess, time
import multiprocessing as mp
from PIL import ImageDraw, ImageEnhance
from core import *
from layout import M, RIGHT, REEL
from scenes import build_scenes


class Chrome:
    RULE = {"dark": (52, 55, 62), "light": (198, 195, 186)}
    TRACK = {"dark": (44, 46, 53), "light": (219, 216, 208)}
    FILL = {"dark": LIME, "light": BG}

    def __init__(self, ep, lay):
        self.L = L = lay.chrome
        self.left = {k: text_sprite(ep.brand, "ExtraBold", L.fs, col, tracking=5)
                     for k, col in (("dark", OFF), ("light", BG))}
        self.right = {k: text_sprite(ep.ep_label, "SemiBold", L.fs_r, col, tracking=2.5)
                      for k, col in (("dark", (140, 144, 152)), ("light", (110, 110, 106)))}

    def draw(self, c, theme, idx, frac, n):
        """idx번째 칸을 frac(0~1)만큼 채운 n분할 진행 바 + 헤더."""
        L = self.L
        d = ImageDraw.Draw(c)
        d.rounded_rectangle((M, L.sq, M + 16, L.sq + 16), radius=3, fill=self.FILL[theme])
        paste(c, self.left[theme], M + 28, L.base)
        paste(c, self.right[theme], RIGHT, L.base, anchor="r")
        d.rectangle((M, L.rule, RIGHT, L.rule + 1), fill=self.RULE[theme])
        gap, ph = 10, 8
        sw = (RIGHT - M - gap * (n - 1)) / n
        for i in range(n):
            sx0 = int(round(M + i * (sw + gap)))
            sx1 = int(round(sx0 + sw))
            d.rounded_rectangle((sx0, L.bar, sx1, L.bar + ph), radius=4, fill=self.TRACK[theme])
            f = 1.0 if i < idx else clamp(frac) if i == idx else 0.0
            if f > 0.002:
                d.rounded_rectangle((sx0, L.bar, min(sx1, int(round(sx0 + max(sw * f, 8)))), L.bar + ph),
                                    radius=4, fill=self.FILL[theme])


class Timeline:
    TRANS = 0.46

    def __init__(self, ep, plan):
        self.scenes = build_scenes(ep, plan["scenes"], Backgrounds(), REEL)
        self.starts = [p["start_s"] for p in plan["scenes"]]
        self.total_frames = plan["total_frames"]
        self.chrome = Chrome(ep, REEL)
        self.mask = rounded_top_mask()
        self.final_cache = {}

    def scene_at(self, t):
        for i in range(len(self.scenes) - 1, -1, -1):
            if t >= self.starts[i] - 1e-6:
                return i
        return 0

    def final_frame(self, i):
        if i not in self.final_cache:
            s = self.scenes[i]
            self.final_cache[i] = s.render(s.dur - 0.001)
        return self.final_cache[i]

    def frame(self, t):
        idx = self.scene_at(t)
        s = self.scenes[idx]
        local = max(0.0, t - self.starts[idx])
        theme = s.theme
        res = s.render(local)
        if idx > 0 and local < self.TRANS:
            e = ease_out_quart(local / self.TRANS)
            out = ImageEnhance.Brightness(self.final_frame(idx - 1)).enhance(1 - 0.52 * e)
            off = int(round((1 - e) * H * 0.72))
            out.paste(res, (0, off), self.mask if off else None)
            prev_theme = self.scenes[idx - 1].theme
            if theme != prev_theme and local < 0.20:
                theme = prev_theme
            res = out
        self.chrome.draw(res, theme, idx, local / s.dur, len(self.scenes))
        return res


def render_stills(ep, plan, times):
    tl = Timeline(ep, plan)
    out_dir = f"{ROOT}/frames/{ep.id}"
    os.makedirs(out_dir, exist_ok=True)
    for t in times:
        p = f"{out_dir}/t_{t:05.2f}.png"
        tl.frame(t).save(p)
        print("still", p)


_TL = None


def _worker_init(ep, plan):
    global _TL
    _TL = Timeline(ep, plan)


def _worker_frame(i):
    return _TL.frame(i / FPS).tobytes()


def render_video(ep, plan, out):
    n = plan["total_frames"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-an",
           "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
           "-x264-params", "keyint=60:min-keyint=30",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-movflags", "+faststart", out]
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.get_context("fork").Pool(int(os.environ.get("RENDER_WORKERS", 4)), _worker_init, (ep, plan)) as pool:
        for i, raw in enumerate(pool.imap(_worker_frame, range(n), chunksize=2)):
            proc.stdin.write(raw)
            if i % 120 == 0:
                print(f"frame {i}/{n}  {time.time() - t0:.1f}s", flush=True)
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg 인코딩 실패")
    print(f"video {out}  {n} frames  {time.time() - t0:.1f}s")
