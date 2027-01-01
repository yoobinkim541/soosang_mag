# -*- coding: utf-8 -*-
"""자체 합성 대체 베드(외부 샘플 0) + 재사용 SFX 생성기(whoosh/impact/blip).

AI 베드(audio/gen_bgm.wav)가 없을 때 쓰는 audio/synth_bed.wav를 만든다. 비트 구조는 EP.01 원본 베드의
문서화된 값과 같다: 100 BPM, 첫 비트 0.266 s, 다운비트 k%4==1, 드롭 k=17, 아웃트로 k=49.
"""
import numpy as np, wave, os
from pathlib import Path
from scipy.signal import butter, sosfilt, sawtooth

ROOT = str(Path(__file__).resolve().parent.parent)

SR = 44100
BPM = 100.0
BEAT = 60.0 / BPM          # 0.6 s
FIRST_BEAT = 0.266
DROP_K, OUTRO_K, END_K = 17, 49, 57
DUR = FIRST_BEAT + END_K * BEAT + 1.2
N = int(round(SR * DUR))
rng = np.random.default_rng(20270101)

def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)

def tgrid(n):
    return np.arange(n, dtype=np.float64) / SR

def place(buf, sig, t0, gain=1.0, pan=0.0):
    """Add mono sig into stereo buf at time t0 with constant-power pan (-1..1)."""
    i0 = int(round(t0 * SR))
    if i0 >= N:
        return
    n = min(len(sig), N - i0)
    ang = (pan + 1) * 0.25 * np.pi
    gl, gr = np.cos(ang) * gain, np.sin(ang) * gain
    buf[i0:i0 + n, 0] += sig[:n] * gl * 1.414
    buf[i0:i0 + n, 1] += sig[:n] * gr * 1.414

def lp(sig, fc, order=2):
    sos = butter(order, fc / (SR / 2), btype="low", output="sos")
    return sosfilt(sos, sig)

def hp(sig, fc, order=2):
    sos = butter(order, fc / (SR / 2), btype="high", output="sos")
    return sosfilt(sos, sig)

def bp(sig, f1, f2, order=2):
    sos = butter(order, [f1 / (SR / 2), f2 / (SR / 2)], btype="band", output="sos")
    return sosfilt(sos, sig)

def fade_edges(sig, a=0.01, r=0.02):
    n = len(sig); na = int(a * SR); nr = int(r * SR)
    out = sig.copy()
    if na > 0:
        out[:na] *= np.linspace(0, 1, na) ** 2
    if nr > 0:
        out[-nr:] *= np.linspace(1, 0, nr) ** 2
    return out

# ------------------------------------------------------------------ harmony
# (시작 비트, 끝 비트, bass_midi, pad_midis)
_CHORDS = [
    (1, 5, 33, [57, 60, 64, 67, 71]),     # Am9   lead-in
    (5, 9, 33, [57, 60, 64, 67, 71]),     # Am9   cover
    (9, 17, 29, [53, 57, 60, 64, 67]),    # Fmaj9 05
    (17, 25, 36, [60, 64, 67, 71, 74]),   # Cmaj9 04 (drop)
    (25, 33, 38, [50, 53, 57, 60, 64]),   # Dm9   03
    (33, 41, 29, [53, 57, 60, 64, 67]),   # Fmaj9 02
    (41, 49, 31, [55, 59, 62, 64, 69]),   # G6/9  01
    (49, 57, 36, [60, 64, 67, 71, 74]),   # Cmaj9 CTA
]
SECTIONS = [(FIRST_BEAT + k0 * BEAT, FIRST_BEAT + k1 * BEAT, b, n) for k0, k1, b, n in _CHORDS]

# ------------------------------------------------------------------ pad
def make_pad():
    buf = np.zeros((N, 2))
    for (t0, t1, bass, notes) in SECTIONS:
        dur = t1 - t0 + 0.55
        n = int(dur * SR)
        t = tgrid(n)
        L = np.zeros(n); R = np.zeros(n)
        for i, m in enumerate(notes):
            f = midi_hz(m)
            det = 0.0035
            # two slightly detuned saws per side, filtered later
            L += sawtooth(2 * np.pi * f * (1 - det) * t + i * 0.7) * 0.6
            L += np.sin(2 * np.pi * f * (1 + det * 0.4) * t + i * 1.3) * 0.5
            R += sawtooth(2 * np.pi * f * (1 + det) * t + i * 1.1) * 0.6
            R += np.sin(2 * np.pi * f * (1 - det * 0.4) * t + i * 0.3) * 0.5
        L = lp(L, 1300, 2); R = lp(R, 1300, 2)
        env = np.ones(n)
        na = int(0.38 * SR); nr = int(0.62 * SR)
        env[:na] = np.linspace(0, 1, na) ** 1.5
        env[-nr:] = np.linspace(1, 0, nr) ** 1.6
        trem = 1 + 0.06 * np.sin(2 * np.pi * 0.23 * t + t0)
        env = env * trem
        place(buf, (L * env).astype(np.float32), t0, gain=0.085)
        place(buf, (R * env).astype(np.float32), t0, gain=0.085)
    return buf

# ------------------------------------------------------------------ bass
def make_bass():
    buf = np.zeros((N, 2))
    for (t0, t1, bass, notes) in SECTIONS:
        n = int((t1 - t0) * SR)
        t = tgrid(n)
        f = midi_hz(bass)
        sig = (np.sin(2 * np.pi * f * t) * 0.55
               + np.sin(2 * np.pi * 2 * f * t) * 0.45
               + np.sin(2 * np.pi * 3 * f * t) * 0.16)
        # gentle pulsing envelope at 8th notes
        env = np.ones(n)
        na = int(0.03 * SR); nr = int(0.08 * SR)
        env[:na] = np.linspace(0, 1, na); env[-nr:] = np.linspace(1, 0, nr)
        pulse = 0.80 + 0.20 * np.exp(-((t % (BEAT / 2)) / 0.09))
        sig = lp(sig, 420, 2) * env * pulse
        place(buf, sig.astype(np.float32), t0, gain=0.25)
    return buf

# ------------------------------------------------------------------ arp / pluck
def pluck(freq, dur=0.9, bright=1.0):
    n = int(dur * SR)
    t = tgrid(n)
    env = np.exp(-t / 0.17) * (1 - np.exp(-t / 0.004))
    sig = (np.sin(2 * np.pi * freq * t) * 1.0
           + np.sin(2 * np.pi * 2 * freq * t) * 0.38 * bright
           + np.sin(2 * np.pi * 3 * freq * t) * 0.14 * bright)
    return fade_edges((sig * env).astype(np.float32), 0.001, 0.05)

def make_arp():
    buf = np.zeros((N, 2))
    # pattern per 8th-note step (16 steps per 4.8s section); cover is 12 steps
    pat = [0, None, 2, 1, None, 3, 2, None, 4, 2, None, 1, 3, None, 2, None]
    for si, (t0, t1, bass, notes) in enumerate(SECTIONS):
        steps = int(round((t1 - t0) / (BEAT / 2)))
        arp_notes = [midi_hz(m + 12) for m in notes]
        for k in range(steps):
            idx = pat[k % len(pat)]
            if idx is None:
                continue
            f = arp_notes[idx % len(arp_notes)]
            g = 0.240 if k % 4 == 0 else 0.185
            pan = -0.55 if k % 2 == 0 else 0.55
            place(buf, pluck(f), t0 + k * BEAT / 2, gain=g, pan=pan)
            # ping-pong delay (dotted 8th = 0.45 s)
            place(buf, pluck(f), t0 + k * BEAT / 2 + 0.45, gain=g * 0.30, pan=-pan)
            place(buf, pluck(f), t0 + k * BEAT / 2 + 0.90, gain=g * 0.12, pan=pan)
    # light lowpass + width
    buf[:, 0] = lp(buf[:, 0], 5200, 1)
    buf[:, 1] = lp(buf[:, 1], 5200, 1)
    return buf

# ------------------------------------------------------------------ drums
def kick(strength=1.0):
    n = int(0.32 * SR)
    t = tgrid(n)
    f = 112 * np.exp(-t / 0.035) + 46
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t / 0.12)
    sig = np.sin(ph) * env
    sig += 0.12 * hp(rng.normal(0, 1, n), 1800) * np.exp(-t / 0.006)
    return fade_edges((sig * strength).astype(np.float32), 0.001, 0.04)

def hat(open_=False, seed=0):
    r = np.random.default_rng(seed)
    n = int((0.14 if open_ else 0.06) * SR)
    t = tgrid(n)
    sig = hp(r.normal(0, 1, n), 7000, 2) * np.exp(-t / (0.05 if open_ else 0.016))
    return fade_edges(sig.astype(np.float32), 0.0005, 0.01)

def rim(seed=0):
    r = np.random.default_rng(seed)
    n = int(0.16 * SR)
    t = tgrid(n)
    body = np.sin(2 * np.pi * 210 * t) * np.exp(-t / 0.035) * 0.5
    noise = bp(r.normal(0, 1, n), 1300, 4200, 2) * np.exp(-t / 0.05) * 0.8
    return fade_edges((body + noise).astype(np.float32), 0.0005, 0.03)

def make_drums():
    buf = np.zeros((N, 2))
    hseed = 1
    for k in range(END_K):
        t = FIRST_BEAT + k * BEAT
        full = DROP_K <= k < OUTRO_K
        pos = (k - 1) % 4                     # 0 = 다운비트
        if full or pos in (0, 2):
            place(buf, kick(1.0 if pos == 0 else 0.72), t, gain=0.42 if full else 0.26)
        # offbeat open hat on the 'and' + light closed pickup
        g = 1.0 if full else 0.5
        place(buf, hat(open_=(pos == 3), seed=hseed), t + BEAT / 2, gain=0.14 * g, pan=0.15)
        place(buf, hat(False, seed=hseed + 1), t + BEAT * 0.75, gain=0.06 * g, pan=-0.2)
        hseed += 2
        if full and pos % 2 == 1:
            place(buf, rim(seed=100 + k), t, gain=0.13, pan=0.08)
    return buf

# ------------------------------------------------------------------ sfx
def whoosh(dur=0.62, f_start=350, f_end=5200, seed=5, rise=True):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = tgrid(n)
    x = r.normal(0, 1, n)
    # sweep via crossfaded bandpass banks
    out = np.zeros(n)
    bands = 7
    for i in range(bands):
        frac = i / (bands - 1)
        fc = f_start * (f_end / f_start) ** frac
        seg = bp(x, fc * 0.7, fc * 1.45, 2)
        c = frac * (n - 1)
        w = np.clip(1 - np.abs(np.arange(n) - c) / (n / (bands - 1)), 0, 1)
        out += seg * w
    env = (t / dur) ** 2.2 if rise else np.exp(-t / (dur * 0.35))
    return fade_edges((out * env).astype(np.float32), 0.01, 0.02)

def impact(f=64, dur=0.5):
    n = int(dur * SR)
    t = tgrid(n)
    fr = 30 + (f - 30) * np.exp(-t / 0.06)
    ph = 2 * np.pi * np.cumsum(fr) / SR
    sig = np.sin(ph) * np.exp(-t / 0.19)
    sig += 0.20 * bp(rng.normal(0, 1, n), 900, 3500, 2) * np.exp(-t / 0.05)
    return fade_edges(sig.astype(np.float32), 0.001, 0.06)

def blip(f, dur=0.22, tau=0.06):
    n = int(dur * SR)
    t = tgrid(n)
    sig = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t / tau)
    return fade_edges(sig.astype(np.float32), 0.001, 0.02)

# ------------------------------------------------------------------ mix
def synth_bed(out):
    pad, bass, arp, drums = make_pad(), make_bass(), make_arp(), make_drums()
    # sidechain-ish duck of pad & bass on every beat
    duck = np.ones(N)
    for k in range(END_K):
        i0 = int((FIRST_BEAT + k * BEAT) * SR); i1 = min(N, i0 + int(0.28 * SR))
        duck[i0:i1] = 1 - 0.22 * np.exp(-np.arange(i1 - i0) / SR / 0.09)
    # 드롭 전과 아웃트로는 얇게
    t = np.arange(N) / SR
    knots = [0, FIRST_BEAT + DROP_K * BEAT - 0.01, FIRST_BEAT + DROP_K * BEAT,
             FIRST_BEAT + OUTRO_K * BEAT - 0.01, FIRST_BEAT + OUTRO_K * BEAT, DUR]
    level = np.interp(t, knots, [0.55, 0.55, 1.0, 1.0, 0.65, 0.5])
    mix = ((pad + bass) * duck[:, None] + arp) * level[:, None] + drums
    for ch in (0, 1):
        mix[:, ch] = hp(mix[:, ch], 25, 2)
    fo = int(0.7 * SR)
    mix[-fo:] *= (np.linspace(1, 0, fo) ** 1.8)[:, None]
    mix = mix * (10 ** (-15.0 / 20) / np.sqrt(np.mean(mix ** 2)))
    mix = np.tanh(mix * 1.1) / np.tanh(1.1)
    write_wav(out, mix / np.max(np.abs(mix)) * 0.93)

def write_wav(out, x):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())

if __name__ == "__main__":
    synth_bed(f"{ROOT}/audio/synth_bed.wav")
    print("wrote audio/synth_bed.wav")
