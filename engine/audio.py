# -*- coding: utf-8 -*-
"""Original synth soundtrack for Contest Magazine Ep.01 (no external samples).
100 BPM, A-minor family, warm pad + pluck arp + soft lo-fi drums + UI whooshes.
Output: audio/bgm.wav  (44.1 kHz, 16-bit, stereo)
"""
import numpy as np, wave, os
from pathlib import Path
from scipy.signal import butter, sosfilt, sawtooth

ROOT = str(Path(__file__).resolve().parent.parent)

SR = 44100
DUR = 32.4
N = int(round(SR * DUR))
BPM = 100.0
BEAT = 60.0 / BPM          # 0.6 s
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
# (start, end, bass_midi, pad_midis)
SECTIONS = [
    (0.0, 3.6, 33, [57, 60, 64, 67, 71]),    # Am9   cover
    (3.6, 8.4, 29, [53, 57, 60, 64, 67]),    # Fmaj9 05
    (8.4, 13.2, 36, [60, 64, 67, 71, 74]),   # Cmaj9 04
    (13.2, 18.0, 38, [50, 53, 57, 60, 64]),  # Dm9   03
    (18.0, 22.8, 29, [53, 57, 60, 64, 67]),  # Fmaj9 02
    (22.8, 27.6, 31, [55, 59, 62, 64, 69]),  # G6/9  01
    (27.6, 32.4, 36, [60, 64, 67, 71, 74]),  # Cmaj9 CTA
]
CUTS = [3.6, 8.4, 13.2, 18.0, 22.8, 27.6]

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
    nbeats = int(np.floor((DUR - 0.05) / BEAT))
    hseed = 1
    for b in range(nbeats):
        t = b * BEAT
        # kick: stronger on 1 & 3 of each bar
        acc = 1.0 if b % 2 == 0 else 0.72
        # lift the kick during the CTA slightly
        place(buf, kick(acc), t, gain=0.42)
        # offbeat open hat on the 'and'
        place(buf, hat(open_=(b % 4 == 3), seed=hseed), t + BEAT / 2, gain=0.14, pan=0.15)
        hseed += 1
        # light closed hat pickups
        place(buf, hat(False, seed=hseed), t + BEAT * 0.75, gain=0.06, pan=-0.2)
        hseed += 1
        # rim on beats 2 & 4 (b odd)
        if b % 2 == 1:
            place(buf, rim(seed=100 + b), t, gain=0.13, pan=0.08)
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

def make_sfx():
    buf = np.zeros((N, 2))
    # opening hit + short riser into the TOP 5 punch-in (0.46)
    place(buf, impact(58, 0.55), 0.02, gain=0.34)
    place(buf, whoosh(0.5, 300, 3800, seed=3), 0.04, gain=0.10, pan=-0.2)
    place(buf, impact(72, 0.4), 0.46, gain=0.22)
    # transitions
    for i, c in enumerate(CUTS):
        place(buf, whoosh(0.62, 400, 5600, seed=10 + i), c - 0.52, gain=0.16, pan=-0.35 + 0.14 * i)
        place(buf, impact(60, 0.5), c, gain=0.26)
    # per-scene UI accents (soft pops on pill / prize / deadline pop)
    for i, (t0, t1, bass, notes) in enumerate(SECTIONS[1:], start=1):
        base = t0
        place(buf, blip(880, 0.18, 0.05), base + 0.26, gain=0.055, pan=-0.25)
        place(buf, blip(1174.7, 0.18, 0.05), base + 0.86, gain=0.050, pan=0.25)
        place(buf, blip(1318.5, 0.22, 0.06), base + 1.46, gain=0.055, pan=-0.1)
        place(buf, blip(1568.0, 0.20, 0.055), base + 1.60, gain=0.040, pan=0.2)
    # cover pops
    place(buf, blip(880, 0.2, 0.05), 1.00, gain=0.05, pan=-0.2)
    place(buf, blip(1174.7, 0.24, 0.07), 1.78, gain=0.06, pan=0.2)
    # CTA sticker pop + chime
    place(buf, blip(1318.5, 0.25, 0.07), 28.18, gain=0.075, pan=0.0)
    place(buf, blip(1568.0, 0.3, 0.09), 28.20, gain=0.05, pan=-0.15)
    return buf * 1.5

# ------------------------------------------------------------------ mix
def main():
    pad = make_pad()
    bass = make_bass()
    arp = make_arp()
    drums = make_drums()
    sfx = make_sfx()
    # sidechain-ish duck of pad & bass on every kick
    duck = np.ones(N)
    nbeats = int(np.floor((DUR - 0.05) / BEAT))
    t = np.arange(N) / SR
    for b in range(nbeats):
        tb = b * BEAT
        i0 = int(tb * SR); i1 = min(N, i0 + int(0.28 * SR))
        tt = (np.arange(i1 - i0) / SR)
        duck[i0:i1] = np.minimum(duck[i0:i1], 1 - 0.22 * np.exp(-tt / 0.09))
    pad *= duck[:, None]
    bass *= duck[:, None]

    mix = pad * 1.0 + bass * 1.0 + arp * 1.0 + drums * 1.0 + sfx * 1.0
    # gentle master: high-pass 25 Hz, soft clip, normalise
    mix[:, 0] = hp(mix[:, 0], 25, 2)
    mix[:, 1] = hp(mix[:, 1], 25, 2)
    # global envelope: fade in / fade out
    env = np.ones(N)
    env[:int(0.03 * SR)] = np.linspace(0, 1, int(0.03 * SR))
    fo = int(0.7 * SR)
    env[-fo:] = np.linspace(1, 0, fo) ** 1.8
    mix *= env[:, None]
    rms0 = np.sqrt(np.mean(mix ** 2))
    mix = mix * (10 ** (-15.0 / 20) / rms0)   # target about -15 dBFS RMS before limiting
    mix = np.tanh(mix * 1.1) / np.tanh(1.1)
    mix = mix / np.max(np.abs(mix)) * 0.93

    out = f"{ROOT}/audio/bgm.wav"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    rms = np.sqrt(np.mean(mix ** 2))
    print("wrote", out, "dur", N / SR, "peak", float(np.max(np.abs(mix))), "rms_dBFS", 20 * np.log10(rms))
    for name, b in (("pad", pad), ("bass", bass), ("arp", arp), ("drums", drums), ("sfx", sfx)):
        print(f"  {name:5s} rms {20*np.log10(np.sqrt(np.mean(b**2))+1e-9):6.1f} dB peak {np.max(np.abs(b)):.3f}")

if __name__ == "__main__":
    main()
