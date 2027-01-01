# -*- coding: utf-8 -*-
"""공통 크롬 + Timeline + 릴스 프레임 파이프라인."""
import math, os, subprocess, time
import multiprocessing as mp
from PIL import Image, ImageDraw
from core import *
from layout import M, RIGHT, REEL
from motion import TRANSITIONS
from scenes import build_scenes


def watermark(color, mark, logo_px, fs):
    """상단 중앙 워터마크: 로고 심볼 + SOOSANG.MAG. color=글자·S 색, mark=각(角) 마크 색"""
    src = Image.open(f"{ROOT}/brand/soosang_profile.png").convert("RGB").crop((240, 240, 784, 784))
    r, _, b = src.split()
    mask = r.point(lambda v: clamp((v - 40) * 2, 0, 255)).resize((logo_px, logo_px), Image.LANCZOS)
    white = b.point(lambda v: 255 if v > 128 else 0).resize((logo_px, logo_px), Image.LANCZOS)
    logo = Image.composite(Image.new("RGB", mask.size, color), Image.new("RGB", mask.size, mark), white).convert("RGBA")
    logo.putalpha(mask)
    txt = text_sprite("SOOSANG.MAG", "ExtraBold", fs, color, tracking=4)
    gap = 10
    w = int(logo_px + gap + txt.width)
    img = Image.new("RGBA", (w + txt.padx, txt.height), (0, 0, 0, 0))
    img.alpha_composite(txt.img, (logo_px + gap - txt.padx, 0))
    img.alpha_composite(logo, (0, int(txt.baseline - fs * 0.36 - logo_px / 2)))
    return Sprite(img, txt.baseline, w, label=("SOOSANG.MAG", color))


class Chrome:
    """전 장면 공통: 상단 중앙 워터마크 + 가는 진행 바"""
    TRACK = {"dark": (62, 65, 73), "light": (212, 209, 201)}
    FILL = {"dark": OFF, "light": BG}

    def __init__(self, lay):
        self.lay = lay
        self.mark = {k: watermark(col, m, 30, 26) for k, col, m in (("dark", OFF, LIME), ("light", BG, BG))}

    def draw(self, c, theme, idx, frac, n, wm_scale=1.0):
        """idx번째 칸을 frac(0~1)만큼 채운 n분할 진행 바"""
        d = ImageDraw.Draw(c)
        paste(c, self.mark[theme], (M + RIGHT) / 2, self.lay.wm, anchor="c", scale=wm_scale)
        gap, y = 8, self.lay.bar
        sw = (RIGHT - M - gap * (n - 1)) / n
        for i in range(n):
            x0 = int(round(M + i * (sw + gap)))
            d.rectangle((x0, y, int(round(x0 + sw)), y + 3), fill=self.TRACK[theme])
            f = 1.0 if i < idx else clamp(frac) if i == idx else 0.0
            if f > 0:
                d.rectangle((x0, y, int(round(x0 + sw * f)), y + 3), fill=self.FILL[theme])


class Timeline:
    def __init__(self, ep, plan):
        self.scenes = build_scenes(ep, plan["scenes"], Backgrounds(), REEL)
        self.starts = [p["start_s"] for p in plan["scenes"]]
        self.total_frames = plan["total_frames"]
        self.chrome = Chrome(REEL)
        self.trans = [TRANSITIONS[name][0] for name, _ in ep.transitions]
        self.trans_dur = [dur for _, dur in ep.transitions]
        self.final_cache = {}

    def scene_at(self, t):
        for i in range(len(self.scenes) - 1, -1, -1):
            if t >= self.starts[i] - 0.5 / FPS:          # 컷에 가장 가까운 프레임부터 새 장면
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
        dur = self.trans_dur[idx]
        if idx > 0 and local < dur:
            # 컷 프레임에서 이미 움직임이 보이도록 한 프레임 앞선 진행률을 쓴다
            e = ease_out_quart((local + 1 / FPS) / dur)
            res = self.trans[idx](self.final_frame(idx - 1), res, e)
            if e < 0.5:
                theme = self.scenes[idx - 1].theme
        wm = 1 + 0.04 * math.sin(math.pi * seg(local, 0, 0.5)) if idx else 1.0
        self.chrome.draw(res, theme, idx, local / s.dur, len(self.scenes), wm)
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
