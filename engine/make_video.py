# -*- coding: utf-8 -*-
"""공통 크롬 + Timeline + 릴스 프레임 파이프라인."""
import functools, os, subprocess, time
import multiprocessing as mp
from PIL import Image
from core import *
from layout import M, REEL
from motion import TRANSITIONS
from scenes import build_scenes


@functools.lru_cache
def watermark(color, mark, logo_px, fs):
    """워터마크: 로고 심볼 + SOOSANG.MAG. color=글자·S 색, mark=각(角) 마크 색"""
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
    """전 장면 공통 머리글: 왼쪽 워터마크, 오른쪽 쪽번호"""

    def __init__(self, lay, n):
        self.lay, self.n = lay, n

    def draw(self, c, scene, idx):
        mark = LIME if scene.theme == "dark" else scene.ink
        paste(c, watermark(scene.ink, mark, 34, 28), M, self.lay.head)
        paste(c, text_sprite(f"{idx + 1}/{self.n}", "SemiBold", 30, scene.ink), self.lay.right, self.lay.head, anchor="r")
        return c


class Timeline:
    def __init__(self, ep, plan):
        self.scenes = build_scenes(ep, plan["scenes"], Backgrounds(), REEL)
        self.starts = [p["start_s"] for p in plan["scenes"]]
        self.chrome = Chrome(REEL, len(self.scenes))
        self.trans = [TRANSITIONS[name][0] for name, _ in ep.transitions]
        self.trans_dur = [dur for _, dur in ep.transitions]
        self.final_cache = {}

    def scene_at(self, t):
        for i in range(len(self.scenes) - 1, -1, -1):
            if t >= self.starts[i] - 0.5 / FPS:          # 컷에 가장 가까운 프레임부터 새 장면
                return i
        return 0

    def page(self, i, local):
        """머리글까지 인쇄된 한 장. 전환 때 머리글도 지면과 함께 넘어간다."""
        return self.chrome.draw(self.scenes[i].render(local), self.scenes[i], i)

    def final_frame(self, i):
        if i not in self.final_cache:
            self.final_cache[i] = self.page(i, self.scenes[i].dur - 0.001)
        return self.final_cache[i]

    def frame(self, t):
        idx = self.scene_at(t)
        local = max(0.0, t - self.starts[idx])
        res = self.page(idx, local)
        dur = self.trans_dur[idx]
        if idx > 0 and local < dur:
            # 컷 프레임에서 이미 움직임이 보이도록 한 프레임 앞선 진행률을 쓴다
            res = self.trans[idx](self.final_frame(idx - 1), res, ease_out_quart((local + 1 / FPS) / dur))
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
           "-vf", "scale=out_color_matrix=bt709:out_range=tv",       # 태그와 같은 행렬로 변환해야 단색 지면의 브랜드 색이 맞는다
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
