#!/usr/bin/env bash
# 수상각 일간 파이프라인 한 줄 실행.
#
#   ./automation/run_daily.sh 2027-01-02
#   ./automation/run_daily.sh                # 오늘(Asia/Seoul)
#   MODE=theme THEME=ai-film ./automation/run_daily.sh 2027-01-02
#   SKIP_POSTERS=1 ./automation/run_daily.sh 2027-01-02     # 포스터 수집 건너뜀
#   SKIP_BUILD=1  ./automation/run_daily.sh 2027-01-02     # 선별+포스터까지만
#
# 순서: select_daily.py → fetch_posters.py → engine/build.py → 산출물 점검.
# 환경 변수: MODE, THEME(선별에 넘김), SKIP_POSTERS, SKIP_BUILD, PYTHON, BUILD_ARGS.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-python3}"

if [[ "${1:-}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
  DATE="$1"; shift
else
  DATE="$(TZ=Asia/Seoul date +%F)"
fi

SEL_ARGS=()
[[ -n "${MODE:-}" ]] && SEL_ARGS+=(--mode "$MODE")
[[ -n "${THEME:-}" ]] && SEL_ARGS+=(--theme "$THEME")
SEL_ARGS+=("$@")

echo "=============================================================="
echo " 수상각 일간 파이프라인 · $DATE"
echo "=============================================================="

echo
echo "== [1/4] 선별 — automation/select_daily.py"
"$PY" automation/select_daily.py --date "$DATE" "${SEL_ARGS[@]}"

if [[ "${SKIP_POSTERS:-0}" == "1" ]]; then
  echo
  echo "== [2/4] 포스터 — SKIP_POSTERS=1 로 건너뜀"
else
  echo
  echo "== [2/4] 포스터 — automation/fetch_posters.py (실패·차단은 건너뜀)"
  "$PY" automation/fetch_posters.py --date "$DATE" ${POSTER_ARGS:-} || echo "[경고] 포스터 수집 단계에서 오류 — 포스터 없이 계속합니다"
fi

if [[ "${SKIP_BUILD:-0}" == "1" ]]; then
  echo
  echo "== [3/4] 빌드 — SKIP_BUILD=1 로 건너뜀"
  echo "== [4/4] 점검 — 건너뜀"
  exit 0
fi

echo
echo "== [3/4] 빌드 — engine/build.py $DATE (릴스 + 캐러셀 + 캡션 + 싱크 검증)"
# shellcheck disable=SC2086
"$PY" engine/build.py "$DATE" ${BUILD_ARGS:-}

echo
echo "== [4/4] 산출물 점검"
EP="$ROOT/episodes/$DATE"
OUT="$ROOT/out/$DATE"
miss=0
check() { # 이름 경로
  if [[ -e "$2" ]]; then printf '  [OK]   %-28s %s\n' "$1" "${2#$ROOT/}"; else printf '  [MISS] %-28s %s\n' "$1" "${2#$ROOT/}"; miss=$((miss+1)); fi
}
check "data.json"        "$EP/data.json"
check "dm_template.txt"  "$EP/dm_template.txt"
check "caption.txt"      "$EP/caption.txt"
check "릴스 mp4"          "$OUT/contest_mag_$DATE.mp4"
check "싱크 리포트"        "$OUT/timing_report.json"
check "표지"             "$EP/cover_$DATE.png"
check "미리보기"          "$EP/preview_grid.png"

"$PY" - "$EP" "$OUT" "$DATE" <<'PYEOF'
import json, sys
from pathlib import Path
ep, out, date = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
data = json.loads((ep / "data.json").read_text(encoding="utf-8"))
n = len(data["items"])
slides = sorted((ep / "slides").glob("*.png"))
print(f"  항목 {n}건 · 슬라이드 {len(slides)}장 (기대 {n + 2}장: 표지+카드{n}+CTA)"
      + ("" if len(slides) == n + 2 else "  ← 장수 불일치"))
posters = sorted((ep / "posters").glob("*.jpg")) + sorted((ep / "posters").glob("*.png"))
print(f"  포스터 {len(posters)}/{n}장: " + ", ".join(p.name for p in posters))
rep = json.loads((out / "timing_report.json").read_text(encoding="utf-8"))
bad = [r for r in rep["rows"] if not r["pass"]] + [k for k, v in rep["spec"].items() if not v["pass"]]
errs = [abs(r["err_ms"]) for r in rep["rows"]]
print(f"  싱크 검증: {'PASS' if rep['pass'] else 'FAIL'} · 검사 {len(rep['rows'])}항목 · 최대 오차 {max(errs):.1f}ms "
      f"(허용 ±{rep['tolerance_ms']}ms) · 실패 {len(bad)}건")
print(f"  mp4 크기: {(out / f'contest_mag_{date}.mp4').stat().st_size / 1048576:.1f}MB")
if not rep["pass"] or len(slides) != n + 2:
    sys.exit(3)
PYEOF
rc=$?
if [[ $miss -gt 0 || $rc -ne 0 ]]; then
  echo "점검 실패: 빠진 산출물 ${miss}건"
  exit 1
fi
echo
echo "완료 — 게시 전 확인: $EP/slides/01_cover.png, $EP/caption.txt, $EP/dm_template.txt"
echo "  (게시는 별도 단계입니다. 이 스크립트는 S20 업로드·인스타 게시를 하지 않습니다.)"
