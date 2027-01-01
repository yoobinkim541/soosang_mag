# -*- coding: utf-8 -*-
"""data.json 하나 -> 릴스 mp4 + 피드 캐러셀 PNG + 캡션 초안.

  python3 engine/build.py ep01                       # 전체(릴스 + 슬라이드 + 표지/미리보기 + 싱크 검증)
  python3 engine/build.py 2027-01-02                 # 매일 회차(폴더 이름 = 게시일)
  python3 engine/build.py ep01 --stills 1.2 4.7      # 릴스 스틸만 -> frames/ep01/
  python3 engine/build.py ep01 --slides --slide-size 1080x1440
  python3 engine/build.py ep01 --guide               # 포스터 넣을 자리 확인용
"""
import argparse, os, subprocess, sys

from core import ROOT
from episode import EpisodeError, load_episode, parse_size, resolve
from timing import TimingError, analyze_bed, plan_timeline, save_json


def prepare_timeline(ep):
    """베드를 분석해 timing.json / timeline.json을 갱신한다. -> (timing, plan, 베드 절대경로)"""
    bed = ep.raw["audio"]["bed"]
    if not os.path.exists(f"{ROOT}/{bed}"):
        ep.warnings.append(f"{bed} 가 없어 자체 합성 베드(audio/synth_bed.wav)를 씁니다.")
        bed = "audio/synth_bed.wav"
        if not os.path.exists(f"{ROOT}/{bed}"):
            from audio import synth_bed
            synth_bed(f"{ROOT}/{bed}")
    timing = {"bed": bed, **analyze_bed(f"{ROOT}/{bed}")}
    plan, warns = plan_timeline(timing, ep)
    ep.warnings += warns
    save_json(timing, ep.dir / "timing.json")
    save_json(plan, ep.dir / "timeline.json")
    return timing, plan, f"{ROOT}/{bed}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", help="ep01 또는 episodes/ep01/data.json")
    ap.add_argument("--reel", action="store_true", help="릴스만")
    ap.add_argument("--slides", action="store_true", help="슬라이드만")
    ap.add_argument("--stills", type=float, nargs="+", metavar="T", help="릴스 스틸만(초)")
    ap.add_argument("--slide-size", help="1080x1350 | 1080x1440 (기본: data.json)")
    ap.add_argument("--guide", action="store_true", help="포스터 넣을 자리를 표시한 슬라이드만 -> out/<ep>/guide/")
    a = ap.parse_args()
    both = not (a.reel or a.slides)

    ep = load_episode(resolve(a.episode), a.guide)
    size = parse_size(a.slide_size) if a.slide_size else ep.slide_size
    timing, plan, bed = prepare_timeline(ep)
    for w in ep.warnings:
        print("[경고]", w)
    print(f"{ep.id}: {plan['bpm']} BPM · {plan['total_frames']}프레임 · 컷 {plan['cuts_s']} · 베드 {timing['bed']}")

    from make_video import render_stills, render_video
    if a.guide:
        from slides import render_slides
        render_slides(ep, plan, size, f"{ROOT}/out/{ep.id}/guide")
        return 0
    if a.stills:
        render_stills(ep, plan, a.stills)
        return 0
    from caption import write_caption
    write_caption(ep)
    if a.slides or both:
        from slides import render_slides
        render_slides(ep, plan, size)
    if a.reel or both:
        from audio2 import build_soundtrack
        from make_assets import make_cover, make_grid
        from verify_sync import verify
        out = f"{ROOT}/out/{ep.id}"
        mp4 = f"{out}/contest_mag_{ep.id}.mp4"
        render_video(ep, plan, f"{out}/video_only.mp4")
        build_soundtrack(plan, bed, f"{out}/soundtrack.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", f"{out}/video_only.mp4", "-i", f"{out}/soundtrack.wav",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "200k", "-shortest", "-movflags", "+faststart", mp4],
                       check=True)
        make_cover(ep, plan)
        make_grid(ep, plan, mp4)
        if not verify(timing, plan, mp4, f"{out}/timing_report.json"):
            return 1
        print("릴스", mp4)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (EpisodeError, TimingError) as e:
        sys.exit(f"[오류] {e}")
