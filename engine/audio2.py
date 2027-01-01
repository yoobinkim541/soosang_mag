# -*- coding: utf-8 -*-
"""Final soundtrack: AI-generated instrumental bed (music tool) cut to its own beat grid
(100 BPM, beat = 0.6 s, first beat at 0.266 s, bar downbeats at beat k ≡ 1 mod 4) plus
original synthesized SFX (risers, impacts, UI blips) placed exactly on the scene cuts.

Bed is cut from abs 3.266 s (= bar downbeat k=5) for 30.967 s:
  video cut (s):  0      2.4     7.2     12.0    16.8    21.6    26.4    30.967
  abs beat k:     5      9       17      25      33      41      49      56.6
  scenes:         cover  #05     #04     #03     #02     #01     CTA
The bed's drop (bar k=17) lands exactly on the cut into #04 (video 7.2 s) and the
outro (k=49) starts exactly on the CTA (video 26.4 s).
"""
import numpy as np, wave, os
from pathlib import Path
import audio as A

ROOT = str(Path(__file__).resolve().parent.parent)

SR = 44100
DUR = 929.0 / 30.0          # 30.9667 s (929 frames)
N = int(round(SR * DUR))
A.N = N
OFFSET = 3.266              # abs time of bar downbeat k=5 in gen_bgm.wav
GEN = f"{ROOT}/audio/gen_bgm.wav"
OUT = f"{ROOT}/audio/bgm_final.wav"
CUTS = [2.4, 7.2, 12.0, 16.8, 21.6, 26.4]
DROP_CUT = 7.2              # cut where the bed drops — biggest impact

def load_gen():
    w = wave.open(GEN)
    sr = w.getframerate()
    assert sr == SR
    x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768.0
    i0 = int(round(OFFSET * SR))
    seg = x[i0:i0 + N].astype(np.float64)
    if len(seg) < N:
        seg = np.vstack([seg, np.zeros((N - len(seg), 2))])
    f = int(0.002 * SR)
    seg[:f] *= np.linspace(0, 1, f)[:, None]
    fo = int(0.45 * SR)
    seg[-fo:] *= (np.linspace(1, 0, fo) ** 1.4)[:, None]
    return seg

def make_sfx():
    buf = np.zeros((N, 2))
    # opening punch on the first downbeat
    A.place(buf, A.impact(60, 0.42), 0.0, gain=0.20)
    # scene cuts: riser into the beat + impact on it
    for i, c in enumerate(CUTS):
        g_imp = 0.24 if abs(c - DROP_CUT) < 1e-6 else 0.15
        g_wh = 0.11 if abs(c - DROP_CUT) < 1e-6 else 0.085
        dur = 0.66 if abs(c - DROP_CUT) < 1e-6 else 0.56
        A.place(buf, A.whoosh(dur, 420, 6000, seed=20 + i), c - dur + 0.06, gain=g_wh, pan=-0.3 + 0.12 * i)
        A.place(buf, A.impact(64 if abs(c - DROP_CUT) < 1e-6 else 60, 0.46), c, gain=g_imp)
    # UI accents (pill / counter start / deadline pop) inside each contest card
    for s in CUTS[0:5]:
        A.place(buf, A.blip(880.0, 0.18, 0.05), s + 0.26, gain=0.048, pan=-0.25)
        A.place(buf, A.blip(1174.7, 0.18, 0.05), s + 0.86, gain=0.044, pan=0.25)
        A.place(buf, A.blip(1318.5, 0.22, 0.06), s + 1.46, gain=0.048, pan=-0.1)
        A.place(buf, A.blip(1568.0, 0.20, 0.055), s + 1.60, gain=0.034, pan=0.2)
    # cover counter start / finish
    A.place(buf, A.blip(880.0, 0.18, 0.05), 0.12, gain=0.042, pan=-0.2)
    A.place(buf, A.blip(1174.7, 0.22, 0.065), 0.80, gain=0.052, pan=0.2)
    # CTA sticker pop + airy chime
    cta = CUTS[-1]
    A.place(buf, A.blip(1318.5, 0.25, 0.07), cta + 0.58, gain=0.068, pan=0.0)
    A.place(buf, A.blip(1568.0, 0.30, 0.09), cta + 0.60, gain=0.046, pan=-0.15)
    A.place(buf, A.blip(2093.0, 0.35, 0.12), cta + 1.30, gain=0.028, pan=0.2)
    return buf

def main():
    gen = load_gen()
    gr = np.sqrt(np.mean(gen ** 2))
    gen = gen * (10 ** (-15.5 / 20) / gr)
    sfx = make_sfx()
    mix = gen + sfx * 0.95
    rms0 = np.sqrt(np.mean(mix ** 2))
    mix = mix * (10 ** (-14.5 / 20) / rms0)
    mix = np.tanh(mix * 1.08) / np.tanh(1.08)
    mix = mix / np.max(np.abs(mix)) * 0.885
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with wave.open(OUT, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", OUT, "dur", round(N / SR, 4), "peak", round(float(np.max(np.abs(mix))), 3),
          "rms_dBFS", round(20 * np.log10(np.sqrt(np.mean(mix ** 2))), 2),
          "bed_rms", round(20 * np.log10(np.sqrt(np.mean(gen ** 2))), 2))

if __name__ == "__main__":
    main()
