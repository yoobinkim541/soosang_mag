# -*- coding: utf-8 -*-
"""싱크 검증. 하나라도 허용 오차를 넘으면 exit 1.

  python3 engine/verify_sync.py episodes/ep01/timing.json episodes/ep01/timeline.json out/ep01/contest_mag_ep01.mp4
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

from audio2 import SR
from timing import flux_envelope, save_json


def nearest_ms(t, grid):
    return float(min((t - g for g in grid), key=abs) * 1000)


def decode_audio(mp4):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, "<f4").astype(np.float64)


def probe(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries",
                          "stream=codec_type,codec_name,width,height,r_frame_rate,nb_read_packets,duration",
                          "-of", "json", mp4], check=True, capture_output=True, text=True).stdout
    return {s["codec_type"]: s for s in json.loads(out)["streams"]}


def verify(timing, plan, mp4, report_path):
    tol, off, fps = plan["tolerance_ms"], plan["audio_slice"]["start_s"], plan["fps"]
    half = plan["beat_s"] / 2
    halves = np.array(timing["beats"])[0] + half * np.arange(2 * len(timing["beats"]))
    rows = []

    def row(kind, name, t, err, limit=tol):
        rows.append({"check": kind, "name": name, "t_s": round(t, 4), "err_ms": round(err, 2),
                     "limit_ms": round(limit, 2), "pass": bool(abs(err) <= limit)})

    env_t, env = flux_envelope(decode_audio(mp4))
    for s in plan["scenes"][1:]:
        t, name = s["start_s"], s["name"]
        row("컷↔다운비트", name, t, nearest_ms(off + t, timing["downbeats"]))
        m = np.abs(env_t - t) <= 0.08
        row("컷↔mp4 실측 onset", name, t, (env_t[m][np.argmax(env[m])] - t) * 1000)
        row("컷↔영상 프레임", name, t, (round(t * fps) / fps - t) * 1000, max(tol, 500 / fps))
    for s in plan["scenes"]:
        for ev, v in s["events"].items():
            for i, x in enumerate(v if isinstance(v, list) else [v]):
                t = s["start_s"] + x
                row("이벤트↔반박 그리드", f"{s['name']}.{ev}" + (f"[{i}]" if isinstance(v, list) else ""), t,
                    nearest_ms(off + t, halves))
                if ev == "counter_end":
                    row("카운터 완료↔비트", s["name"], t, nearest_ms(off + t, timing["beats"]))

    st = probe(mp4)
    v, a = st["video"], st["audio"]
    n = plan["total_frames"]
    spec = {"프레임 수": (int(v["nb_read_packets"]), n), "fps": (v["r_frame_rate"], f"{fps}/1"),
            "해상도": (f"{v['width']}x{v['height']}", "1080x1920"),
            "코덱": (f"{v['codec_name']}+{a['codec_name']}", "h264+aac")}
    spec = {k: {"actual": x, "expected": y, "pass": x == y} for k, (x, y) in spec.items()}
    dv = float(a["duration"]) - n / fps
    spec["오디오 길이 차(±1프레임)"] = {"actual": round(dv, 4), "expected": 0, "pass": abs(dv) <= 1 / fps}
    ok = all(r["pass"] for r in rows) and all(s["pass"] for s in spec.values())

    print(f"{'검사':<16}{'대상':<10}{'시각(s)':>9}{'오차(ms)':>10}  결과")
    for r in rows:
        if r["check"].startswith("컷") or r["check"].startswith("카운터") or not r["pass"]:
            print(f"{r['check']:<16}{r['name']:<10}{r['t_s']:>9.3f}{r['err_ms']:>+10.2f}  {'PASS' if r['pass'] else 'FAIL'}")
    evs = [r for r in rows if r["check"].startswith("이벤트")]
    print(f"이벤트 {len(evs)}개: 최대 오차 {max(abs(r['err_ms']) for r in evs):.2f}ms")
    for k, s in spec.items():
        print(f"{k}: {s['actual']} (기대 {s['expected']})  {'PASS' if s['pass'] else 'FAIL'}")
    print(f"싱크 검증: {'PASS' if ok else 'FAIL'} (허용 ±{tol}ms) -> {report_path}")
    save_json({"pass": ok, "bed": timing.get("bed"), "tolerance_ms": tol, "rows": rows, "spec": spec}, report_path)
    return ok


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    t, p = (json.loads(Path(x).read_text(encoding="utf-8")) for x in sys.argv[1:3])
    sys.exit(0 if verify(t, p, sys.argv[3], Path(sys.argv[3]).parent / "timing_report.json") else 1)
