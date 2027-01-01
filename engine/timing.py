# -*- coding: utf-8 -*-
"""타이밍 엔진: 베드의 비트 그리드·드롭을 검출하고, 컷과 이벤트를 그 그리드 위에만 배치한다.

  python3 engine/timing.py analyze audio/gen_bgm.wav --out episodes/ep01/timing.json
"""
import argparse, json
import numpy as np
from scipy.signal import find_peaks, stft

from audio2 import SR, load_bed
from core import FPS

HOP = 64                                    # 1.45 ms — onset 측정 해상도
WIN = 1024

# 장면 안 이벤트 시각(비트 단위, 반 박 격자)
EVENT_BEATS = {
    "cover": {"counter_start": 0, "plus_in": 1, "sub_in": 1.5, "counter_end": 2, "chip_pop": 2.5},
    "item": {"pill_in": 0.5, "title_in": 1, "counter_start": 1.5, "band_in": 2, "counter_end": 3,
             "dday_pop": 3.5, "point_in": [4, 4.5]},
    "cta": {"kicker_in": 0.5, "sticker_pop": 1, "l2_in": 1.5, "dm_in": [2, 2.5], "note_in": [3, 3.5], "foot_in": 4},
}


class TimingError(Exception):
    pass


# ---------------------------------------------------------------- onset
def flux_envelope(y, fmax=None):
    """(시각, spectral flux). 창 중심 기준이라 타격음의 시작 시각에서 피크가 난다."""
    f, t, Z = stft(y, SR, nperseg=WIN, noverlap=WIN - HOP, boundary="zeros", padded=True)
    mag = np.abs(Z)
    if fmax:
        mag = mag[f <= fmax]
    flux = np.maximum(np.diff(mag, axis=1, prepend=mag[:, :1]), 0).sum(0)
    return t, flux / (flux.max() + 1e-12)


def _comb(env_t, env, period):
    """주기 period에서 포락선 합이 최대인 위상과 그 점수"""
    ph = np.arange(0, period, 0.002)
    k = np.arange(int((env_t[-1] - period) / period))
    score = np.interp(ph[:, None] + k * period, env_t, env).mean(1)
    i = int(np.argmax(score))
    return ph[i], score[i]


def _tempo_librosa(y):
    import librosa
    tempo, _ = librosa.beat.beat_track(y=y.astype(np.float32), sr=SR, tightness=100)
    return float(np.atleast_1d(tempo)[0])


def _tempo_flux(env):
    """포락선 자기상관의 최대 피크(60~180 BPM, 120 부근 가중)"""
    e = env - env.mean()
    ac = np.fft.irfft(np.abs(np.fft.rfft(e, 2 * len(e))) ** 2)[:len(e)]
    lags = np.arange(int(60 / 180 * SR / HOP), int(60 / 60 * SR / HOP))
    bpm = 60 * SR / HOP / lags
    peaks, _ = find_peaks(ac[lags] * np.exp(-0.5 * (np.log2(bpm / 120) / 0.9) ** 2))
    if not len(peaks):
        raise TimingError("베드에서 템포를 찾지 못했습니다.")
    w = ac[lags] * np.exp(-0.5 * (np.log2(bpm / 120) / 0.9) ** 2)
    return float(bpm[peaks[np.argmax(w[peaks])]])


def _fit_grid(env_t, env, low, bpm0):
    """bpm0 부근에서 그리드를 정밀 적합 -> (첫 비트 시각, 비트 길이, 잔차 RMS ms)

    위상은 저역 포락선(킥)으로 정한다. 전대역만 보면 오프비트 하이햇에 걸릴 수 있다."""
    periods = 60 / (bpm0 * np.linspace(0.97, 1.03, 241))
    period = max(periods, key=lambda p: _comb(env_t, env, p)[1])
    phase, _ = _comb(env_t, low, period)
    ks, ts = [], []
    for k in range(int((env_t[-1] - phase) / period) + 1):
        m = np.abs(env_t - (phase + k * period)) <= 0.025
        if m.any() and env[m].max() > 0.15:
            ks.append(k); ts.append(env_t[m][np.argmax(env[m])])
    ks, ts = np.array(ks), np.array(ts)
    if len(ks) < 8:
        raise TimingError("비트 onset이 너무 적어 그리드를 적합할 수 없습니다.")
    for _ in range(3):                      # 튀는 onset을 빼며 선형회귀
        b, a = np.polyfit(ks, ts, 1)
        r = ts - (a + b * ks)
        keep = np.abs(r) <= max(0.004, 2.5 * np.median(np.abs(r)))
        ks, ts = ks[keep], ts[keep]
    # 정수 BPM과 사실상 같으면 정수로 고정해 누적 오차를 없앤다
    if abs(60 / b - round(60 / b)) < 0.05:
        b = 60 / round(60 / b)
        a = float(np.mean(ts - b * ks))
    rms = float(np.sqrt(np.mean((ts - (a + b * ks)) ** 2)) * 1000)
    return a % b if a >= 0 else a + b, b, rms


# ---------------------------------------------------------------- analysis
def analyze_bed(path, method="auto"):
    y = load_bed(path).mean(1)
    env_t, env = flux_envelope(y)
    _, low = flux_envelope(y, 150)
    used = "flux_fallback"
    if method in ("auto", "librosa"):
        try:
            tempo, used = _tempo_librosa(y), "librosa"
        except ImportError:
            if method == "librosa":
                raise
    if used == "flux_fallback":
        tempo = _tempo_flux(env)
    while tempo < 70:
        tempo *= 2
    while tempo > 170:
        tempo /= 2
    first, beat, rms_ms = _fit_grid(env_t, env, low, tempo)
    dur = len(y) / SR
    beats = first + beat * np.arange(int((dur - first) / beat))

    # 비트 구간별 에너지·스펙트럼
    idx = (beats * SR).astype(int)
    n = int(beat * SR)
    segs = np.stack([np.pad(y[i:i + n], (0, n - len(y[i:i + n]))) for i in idx])
    E = np.sqrt((segs ** 2).mean(1))
    spec = np.abs(np.fft.rfft(segs * np.hanning(n), axis=1))[:, :int(2000 * n / SR)]
    spec /= np.linalg.norm(spec, axis=1, keepdims=True) + 1e-9

    # 다운비트 위상: 저역 타격 세기 + 화성 변화량이 가장 큰 박
    hit = np.array([low[np.abs(env_t - b) <= 0.03].max() for b in beats])
    change = np.r_[0, 1 - (spec[1:] * spec[:-1]).sum(1)]
    z = [(v - v.mean()) / (v.std() + 1e-9) for v in (hit, change)]
    phase = int(np.argmax([(z[0] + z[1])[p::4].mean() for p in range(4)]))

    downs = range(phase, len(beats), 4)
    cand = [(k, E[k:k + 8].mean() / E[k - 4:k].mean(), E[k:k + 8].min() / E[k - 4:k].mean())
            for k in downs if k >= 4 and k + 8 <= len(beats)]
    if not cand:
        raise TimingError("베드가 너무 짧아 드롭을 찾을 수 없습니다.")
    drop = next((k for k, mean, low_ in cand if mean >= 1.35 and low_ >= 1.1), max(cand, key=lambda c: c[1])[0])
    quiet = [k for k in downs if k >= 8 and k + 4 <= len(beats) and E[k:k + 4].max() <= 0.6 * E[k - 8:k].mean()]
    breaks = [k for k in quiet if k - 4 not in quiet]
    later = [k for k in downs if k > drop and k + 4 <= len(beats)]
    outro = min(later, key=lambda k: E[k:k + 4].mean() / E[k - 4:k].mean(), default=None)

    r = lambda v: round(float(v), 4)
    return {"bpm": round(60 / beat, 3), "beat_s": float(beat), "first_beat_s": r(first), "downbeat_phase": phase,
            "drop_beat": drop, "drop_s": r(beats[drop]), "breaks_s": [r(beats[k]) for k in breaks],
            "outro_s": None if outro is None else r(beats[outro]), "duration_s": r(dur),
            "grid_fit_rms_ms": round(rms_ms, 2), "method": used,
            "beats": [r(b) for b in beats], "downbeats": [r(beats[k]) for k in downs]}


# ---------------------------------------------------------------- plan
def _events(kind, beats, beat_s):
    out = {}
    for name, b in EVENT_BEATS[kind].items():
        if max(b if isinstance(b, list) else [b]) + 1 > beats:
            raise TimingError(f"{kind} 장면이 {beats}비트라 이벤트 {name}({b}비트)가 들어가지 않습니다.")
        out[name] = [round(x * beat_s, 6) for x in b] if isinstance(b, list) else round(b * beat_s, 6)
    return out


def plan_timeline(timing, ep):
    """(timeline dict, 경고 목록). 영상 시각 0 = 잘라낸 베드의 첫 다운비트."""
    au = ep.raw["audio"]
    warnings = []
    auto = au.get("auto_detect", True)
    beat_s = timing["beat_s"] if auto else 60 / au["bpm"]
    phase, sec = timing["downbeat_phase"], au["sections_beats"]
    kinds = ["cover"] + ["item"] * len(ep.items) + ["cta"]
    beats = [sec[k] for k in kinds]
    if any(b % 4 for b in beats[:-1]):
        raise TimingError(f"표지·카드 길이는 4비트의 배수여야 컷이 다운비트에 놓입니다: {sec}")
    starts = [sum(beats[:i]) for i in range(len(beats))]
    names = ["cover"] + ["item" + it.rank for it in ep.items] + ["cta"]

    drop_name = "item" + au["drop_item_rank"]
    if drop_name not in names:
        raise TimingError(f"audio.drop_item_rank({au['drop_item_rank']})에 해당하는 항목이 없습니다.")
    drop_at = starts[names.index(drop_name)]
    start = timing["drop_beat"] - drop_at if auto else au["bed_start_beat"]
    if start < 0:
        start = phase
        warnings.append(f"베드 드롭({timing['drop_s']}s)이 너무 일러 {drop_name} 컷에 맞출 수 없습니다. 첫 다운비트부터 씁니다.")
    elif start + drop_at != timing["drop_beat"]:
        warnings.append(f"{drop_name} 컷이 검출된 드롭({timing['drop_s']}s)과 다른 다운비트에 놓였습니다.")
    if (start - phase) % 4:
        warnings.append(f"bed_start_beat({start})가 검출된 다운비트 위상({phase})과 다릅니다.")

    total = sum(beats) * beat_s
    slice_start = timing["first_beat_s"] + start * beat_s
    if slice_start + total > timing["duration_s"]:
        warnings.append(f"베드가 {slice_start + total - timing['duration_s']:.2f}s 모자라 끝을 무음으로 채웁니다.")
    r = lambda v: round(v, 6)
    scenes = [{"name": n, "start_s": r(s * beat_s), "dur_s": r(b * beat_s), "beats": b,
               "events": _events(k, b, beat_s)} for n, k, s, b in zip(names, kinds, starts, beats)]
    return {"fps": FPS, "total_frames": round(total * FPS), "total_s": r(total), "bpm": timing["bpm"] if auto else au["bpm"],
            "beat_s": beat_s, "tolerance_ms": au.get("tolerance_ms", 10),
            "cuts_s": [s["start_s"] for s in scenes[1:]], "drop_cut_s": r(drop_at * beat_s), "scenes": scenes,
            "audio_slice": {"start_beat": start, "start_s": r(slice_start), "dur_s": r(total)}}, warnings


def save_json(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="베드 비트 분석")
    ap.add_argument("cmd", choices=["analyze"])
    ap.add_argument("bed")
    ap.add_argument("--out")
    ap.add_argument("--method", choices=["auto", "librosa", "flux"], default="auto")
    a = ap.parse_args()
    res = analyze_bed(a.bed, a.method)
    if a.out:
        save_json(res, a.out)
    print({k: v for k, v in res.items() if k not in ("beats", "downbeats")})
