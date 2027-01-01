# -*- coding: utf-8 -*-
"""템플릿 점검: 까다로운 가짜 회차를 만들어 릴스·슬라이드 전 장면의 대비·안전영역·글자 겹침을 검사한다.

  python3 engine/check_template.py            # 레이아웃·배경·글자 크기를 고친 뒤 실행
"""
import json, sys, tempfile
from pathlib import Path

import core
from PIL import Image
from episode import EpisodeError, load_episode
from layout import REEL, slide_layout
from make_video import Chrome
from scenes import build_scenes
from slides import check
from timing import EVENT_BEATS

POSTERS = {"tall": (900, 1600), "square": (1200, 1200), "wide": (1600, 500), "small": (600, 400)}
TITLES = [["데이터톤"], ["대한민국 청소년 인공지능", "소프트웨어 창작 경진대회"], ["International Generative", "Filmmaking Competition"],
          ["제12회 전국 대학생", "사회문제 해결 아이디어"], ["Emotion", "in Motion"]]
# 이름: [(상금 종류, 금액, 마감일, 포스터)…], 표지 포스터
CASES = {
    "달러+원화 5개": ([("krw", 600, 1, "tall"), ("usd", 14500, 4, None), ("usd", 1250000, 10, "square"),
                   ("usd", 60000, 15, "wide"), ("usd", 150000, 20, "small")], None),
    "원화만 3개": ([("krw", 300, 2, None), ("krw", 5000, 12, "wide"), ("krw", 15000, 28, "tall")], "square"),
    "1개": ([("usd", 500, 1, "square")], None),
    "매일 3개": ([("text", "인턴십 기회와 수료증", 5, None), ("krw", 600, 2, "tall"), ("usd", 500, 20, None)], None),
    "매일 1개, 상금 없음": ([("text", "상장", 9, "wide")], None),
}


def make(folder, rows, cover, daily):
    if daily:                               # 날짜 폴더 + items만 적은 data.json
        folder = folder / "2027-01-01"
        folder.mkdir()
    for name, size in POSTERS.items():
        Image.new("RGB", size, (90, 120, 200)).save(folder / f"{name}.jpg")
    n = len(rows)
    data = {"id": "check", "ep_label": "점검", "published_at": "2027-01-01T09:00:00+09:00", "kicker": "점검용 회차",
            "cover": {"headline": ["1월에", "신청할"], "punch": f"공모전 {n}", "poster": cover and f"{cover}.jpg"},
            "items": [{"rank": f"{n - i:02d}", "title": TITLES[i], "sub": "무엇을 만드는지 한 줄로 쓰는 자리",
                       "prize": {"kind": kind, "value": value}, "poster": poster and f"{poster}.jpg",
                       "deadline": {"label": "참가 신청 마감", "at": f"2027-01-{day:02d}T23:59:00+09:00"}}
                      for i, (kind, value, day, poster) in enumerate(rows)]}
    if daily:
        data = {"items": [{k: v for k, v in it.items() if k != "rank"} for it in data["items"]]}
    path = folder / "data.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return load_episode(path)


def main():
    bad = []
    for case, (rows, cover) in CASES.items():
        with tempfile.TemporaryDirectory() as tmp:
            ep = make(Path(tmp), rows, cover, case.startswith("매일"))
            # 정착 상태만 보므로 이벤트 시각은 0으로 둔다
            plan = [{"dur_s": 5, "beats": 8, "events": {k: [0] * len(v) if isinstance(v, list) else 0 for k, v in EVENT_BEATS[kind].items()}}
                    for kind in ["cover"] + ["item"] * len(rows) + ["cta"]]
            for fmt, lay in (("릴스", REEL), ("4:5", slide_layout(1350)), ("3:4", slide_layout(1440))):
                scenes = build_scenes(ep, plan, core.Backgrounds(lay.h), lay)
                for i, s in enumerate(scenes):
                    core.AUDIT = []
                    Chrome(lay, len(scenes)).draw(s.render(4.999), s, i)
                    bad += check(f"{case} {fmt} {s.name}", lay.h)
                    if not lay.still:           # 릴스는 IG UI가 덮는 오른쪽·아래도 비어야 한다
                        bad += [f"{case} 릴스 {s.name}: IG UI 영역 {t!r}" for t, _, b in core.AUDIT if b[2] > 966 or b[3] > 1720]
    print("\n".join(bad) or "템플릿 점검: PASS")
    return bool(bad)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except EpisodeError as e:
        sys.exit(f"[오류] {e}")
