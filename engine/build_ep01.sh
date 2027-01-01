#!/usr/bin/env bash
# 수상각 EP.01 전체 빌드
#   1) 무음 영상 렌더  -> out/video_only.mp4  (1080x1920, 30fps, 929 frames)
#   2) 비트 싱크 오디오 -> audio/bgm_final.wav (100 BPM, 컷 전환에 SFX 정렬)
#   3) mp4 먹싱        -> out/contest_mag_ep1.mp4
#   4) 표지/미리보기    -> episodes/ep01/cover_ep1.png, preview_grid.png
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python3}"
mkdir -p "$ROOT/out" "$ROOT/frames" "$ROOT/audio"

# 1) video only
"$PY" "$ROOT/engine/make_video.py" video "$ROOT/out/video_only.mp4"

# 2) soundtrack (needs the AI-generated instrumental bed at audio/gen_bgm.wav)
if [ ! -f "$ROOT/audio/gen_bgm.wav" ]; then
  echo "[build_ep01] audio/gen_bgm.wav 가 없습니다. README.md의 '오디오 베드 준비'를 참고하세요." >&2
  exit 1
fi
"$PY" "$ROOT/engine/audio2.py"

# 3) mux
ffmpeg -y -v error -i "$ROOT/out/video_only.mp4" -i "$ROOT/audio/bgm_final.wav" \
  -c:v copy -c:a aac -b:a 200k -ar 44100 -shortest -movflags +faststart \
  "$ROOT/out/contest_mag_ep1.mp4"

# 4) cover + preview grid
"$PY" "$ROOT/engine/make_assets.py"

echo "[build_ep01] done -> $ROOT/out/contest_mag_ep1.mp4"
