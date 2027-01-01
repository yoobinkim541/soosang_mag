# -*- coding: utf-8 -*-
"""Timeline + frame pipeline for Contest Magazine Ep.01."""
import os, sys, time, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance
from core import *
from scenes import CoverScene, ItemScene, CTAScene, ITEMS

ROOT = str(Path(__file__).resolve().parent.parent)

class Chrome:
    def __init__(self):
        self.left = {
            "dark": text_sprite("CONTEST MAGAZINE", "ExtraBold", 28, OFF, tracking=5),
            "light": text_sprite("CONTEST MAGAZINE", "ExtraBold", 28, BG, tracking=5),
        }
        self.right = {
            "dark": text_sprite("EP.01 — 2027.01", "SemiBold", 26, (140, 144, 152), tracking=2.5),
            "light": text_sprite("EP.01 — 2027.01", "SemiBold", 26, (110, 110, 106), tracking=2.5),
        }
        self.sq = {"dark": LIME, "light": BG}
        self.rule = {"dark": (52, 55, 62), "light": (198, 195, 186)}
        self.track = {"dark": (44, 46, 53), "light": (219, 216, 208)}
        self.fill = {"dark": LIME, "light": BG}

    def draw(self, c, theme, idx, local, dur, n=7):
        d = ImageDraw.Draw(c)
        sqc = self.sq[theme]
        d.rounded_rectangle((72, 176, 88, 192), radius=3, fill=sqc)
        paste(c, self.left[theme], 100, 194)
        paste(c, self.right[theme], 1008, 194, anchor="r")
        d.rectangle((72, 218, 1008, 219), fill=self.rule[theme])
        # progress
        x0, x1, gap, py, ph = 72, 1008, 10, 236, 8
        sw = (x1 - x0 - gap * (n - 1)) / n
        for i in range(n):
            sx0 = int(round(x0 + i * (sw + gap)))
            sx1 = int(round(sx0 + sw))
            d.rounded_rectangle((sx0, py, sx1, py + ph), radius=4, fill=self.track[theme])
            if i < idx:
                f = 1.0
            elif i == idx:
                f = clamp(local / dur)
            else:
                f = 0.0
            if f > 0.002:
                fx1 = int(round(sx0 + max(sw * f, 8)))
                if fx1 > sx1:
                    fx1 = sx1
                d.rounded_rectangle((sx0, py, fx1, py + ph), radius=4, fill=self.fill[theme])

class Timeline:
    def __init__(self, bg):
        self.bg = bg
        self.scenes = [CoverScene(bg)] + [ItemScene(bg, it) for it in ITEMS] + [CTAScene(bg)]
        self.starts = []
        acc = 0.0
        for s in self.scenes:
            self.starts.append(acc)
            acc += s.dur
        self.total = acc
        self.chrome = Chrome()
        self.mask = rounded_top_mask()
        self.final_cache = {}
        self.TRANS = 0.46

    def scene_at(self, t):
        for i in range(len(self.scenes) - 1, -1, -1):
            if t >= self.starts[i]:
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
        local = t - self.starts[idx]
        theme = s.theme
        if idx > 0 and local < self.TRANS:
            prev = self.scenes[idx - 1]
            e = ease_out_quart(local / self.TRANS)
            prev_img = self.final_frame(idx - 1)
            # darken previous
            prev_img = ImageEnhance.Brightness(prev_img).enhance(1 - 0.52 * e)
            cur = s.render(local)
            off = int(round((1 - e) * H * 0.72))
            out = prev_img.copy()
            if off < H:
                out.paste(cur, (0, off), self.mask if off else None)
            if theme != prev.theme and local < 0.20:
                theme = prev.theme
            res = out
        else:
            res = s.render(local)
        self.chrome.draw(res, theme, idx, local, s.dur)
        return res

_TL = None
def _worker_init():
    global _TL
    _TL = Timeline(Backgrounds())

def _worker_frame(i):
    return _TL.frame(i / FPS).tobytes()

def main():
    bg = Backgrounds()
    tl = Timeline(bg)
    print("total", tl.total, "frames", int(round(tl.total * FPS)))
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(f"{ROOT}/frames", exist_ok=True)
        for arg in sys.argv[2:]:
            t = float(arg)
            t0 = time.time()
            img = tl.frame(t)
            p = f"{ROOT}/frames/t_{t:05.2f}.png"
            img.save(p)
            print(f"{p}  ({time.time()-t0:.2f}s)")
    elif mode == "video":
        out = sys.argv[2] if len(sys.argv) > 2 else f"{ROOT}/out/video_only.mp4"
        n = int(round(tl.total * FPS))
        cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-an",
               "-c:v", "libx264", "-preset", "medium", "-crf", "17",
               "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
               "-x264-params", "keyint=60:min-keyint=30",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
               "-movflags", "+faststart", out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        t0 = time.time()
        import multiprocessing as mp
        ctx = mp.get_context("fork")
        with ctx.Pool(processes=4, initializer=_worker_init) as pool:
            for i, raw in enumerate(pool.imap(_worker_frame, range(n), chunksize=2)):
                proc.stdin.write(raw)
                if i % 60 == 0:
                    el = time.time() - t0
                    print(f"frame {i}/{n}  {el:.1f}s  ({el/(i+1):.2f}s/f)", flush=True)
        proc.stdin.close()
        err = proc.stderr.read().decode()[-800:]
        rc = proc.wait()
        print("ffmpeg rc", rc, err[-400:])

if __name__ == "__main__":
    main()
