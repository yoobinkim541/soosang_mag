# -*- coding: utf-8 -*-
"""최종 사운드트랙: 베드를 timeline의 다운비트에서 잘라 쓰고, SFX를 컷·이벤트 시각에 샘플 단위로 얹는다."""
import numpy as np
from scipy.io import wavfile
import audio as A

SR = A.SR


def load_bed(path):
    """(N, 2) float64. 리샘플은 하지 않는다."""
    sr, x = wavfile.read(path)
    if sr != SR:
        raise ValueError(f"베드는 44.1kHz WAV여야 합니다: {path} ({sr}Hz)")
    x = x / np.iinfo(x.dtype).max if x.dtype.kind == "i" else x.astype(np.float64)
    return np.column_stack([x, x]) if x.ndim == 1 else x[:, :2]


def cut_bed(path, start_s, n):
    i0 = int(round(start_s * SR))
    seg = load_bed(path)[i0:i0 + n].copy()
    f = int(0.002 * SR)
    seg[:f] *= np.linspace(0, 1, f)[:, None]
    fo = int(0.45 * SR)
    seg[-fo:] *= (np.linspace(1, 0, fo) ** 1.4)[:, None]
    return np.vstack([seg, np.zeros((n - len(seg), 2))])


def make_sfx(plan, n):
    A.N = n
    buf = np.zeros((n, 2))
    # opening punch on the first downbeat
    A.place(buf, A.impact(60, 0.42), 0.0, gain=0.20)
    # scene cuts: riser into the beat + impact on it
    for i, c in enumerate(plan["cuts_s"]):
        drop = c == plan["drop_cut_s"]
        dur = 0.66 if drop else 0.56
        A.place(buf, A.whoosh(dur, 420, 6000, seed=20 + i), c - dur, gain=0.11 if drop else 0.085, pan=-0.3 + 0.12 * i)
        A.place(buf, A.impact(64 if drop else 60, 0.46), c, gain=0.24 if drop else 0.15)

    def blip(t, f, dur, tau, gain, pan):
        A.place(buf, A.blip(f, dur, tau), t, gain=gain, pan=pan)

    cover, *cards, cta = plan["scenes"]
    ev = cover["events"]
    blip(ev["counter_start"], 880.0, 0.18, 0.05, 0.042, -0.2)
    blip(ev["counter_end"], 1174.7, 0.22, 0.065, 0.052, 0.2)
    for s in cards:
        t0, ev = s["start_s"], s["events"]
        blip(t0 + ev["pill_in"], 880.0, 0.18, 0.05, 0.048, -0.25)
        blip(t0 + ev["counter_start"], 1174.7, 0.18, 0.05, 0.044, 0.25)
        blip(t0 + ev["counter_end"], 1760.0, 0.22, 0.06, 0.044, 0.1)
        blip(t0 + ev["dday_pop"], 1318.5, 0.22, 0.06, 0.048, -0.1)
        for t in ev["point_in"]:
            blip(t0 + t, 1568.0, 0.20, 0.055, 0.030, 0.2)
    t0, ev = cta["start_s"], cta["events"]
    blip(t0 + ev["sticker_pop"], 1318.5, 0.25, 0.07, 0.068, 0.0)
    blip(t0 + ev["sticker_pop"], 1568.0, 0.30, 0.09, 0.046, -0.15)
    blip(t0 + ev["note_in"][0], 2093.0, 0.35, 0.12, 0.028, 0.2)
    return buf


def rms_to(x, db):
    return x * (10 ** (db / 20) / np.sqrt(np.mean(x ** 2)))


def build_soundtrack(plan, bed_path, out):
    n = int(round(SR * plan["total_frames"] / plan["fps"]))
    bed = rms_to(cut_bed(bed_path, plan["audio_slice"]["start_s"], n), -15.5)
    mix = rms_to(bed + make_sfx(plan, n) * 0.95, -14.5)
    mix = np.tanh(mix * 1.08) / np.tanh(1.08)
    mix = mix / np.max(np.abs(mix)) * 0.885
    A.write_wav(out, mix)
    print(f"audio {out}  {n / SR:.4f}s  rms {20 * np.log10(np.sqrt(np.mean(mix ** 2))):.1f} dBFS")
