# CLAUDE.md — 수상각 (SOOSANG.MAG) 레포 가이드

Claude Code가 이 저장소를 열자마자 구조를 파악하고 템플릿·모션그래픽을 바로 보완할 수 있도록 쓴 문서입니다.
작업 전에 이 파일과 `brand/style_guide.md`를 먼저 읽으세요.

---

## 1. 이 레포가 하는 일

**결과물은 재사용 가능한 템플릿이다.** EP.01은 예시 회차이며, 특정 회차를 예쁘게 만들기 위한 코드는 넣지 않는다.

인스타그램 매거진 계정 **수상각 (`@soosang.mag`)** 의 콘텐츠를 **코드로 렌더링**한다.
`episodes/<ep>/data.json` 하나로 두 세트를 함께 만든다.

| 출력 | 규격 | 파일 |
|---|---|---|
| 릴스 | 1080×1920 · 30fps · h264+aac · 비트 싱크 | `out/<ep>/contest_mag_<ep>.mp4` (비추적) |
| 피드 캐러셀 | 1080×1350(기본) 또는 1080×1440 PNG | `episodes/<ep>/slides/01_cover.png … 07_cta.png` |

장면은 표지 → 항목(순위 내림차순) → 댓글 CTA 순서. EP.01은 7장면 · 52비트 · 936프레임(31.2s)이다.

```
data.json ─► episode.py(검증·D-day) ─┬─► scenes.py + layout.py ─┬─ REEL  ─► make_video.py ─┐
posters/ ─► visuals.py(포스터 창) ───┘                          └─ SLIDE ─► slides.py       ├─► mp4 ─► verify_sync.py
베드 wav ─► timing.py ─► timing.json · timeline.json ─► audio2.py(컷·이벤트에 SFX) ─────────┘
```

## 2. 빠른 실행

의존성: `python3` 3.10+, `pip install pillow numpy scipy`, `ffmpeg`. `librosa`는 선택(없으면 flux 방식으로 검출).

```bash
python3 engine/build.py ep01                                  # 전체 + 싱크 검증(실패하면 exit 1)
python3 engine/build.py ep01 --stills 1.9 6.2 11 30           # 릴스 스틸 -> frames/ep01/
python3 engine/build.py ep01 --slides                         # 슬라이드만
python3 engine/build.py ep01 --slides --slide-size 1080x1440  # 3:4 변형(같은 slides/에 덮어씀)
python3 engine/build.py ep01 --guide                          # 포스터 넣을 자리 표시 -> out/ep01/guide/
python3 engine/check_template.py                              # 템플릿 점검(까다로운 가짜 회차, 약 8초)
```

`audio/gen_bgm.wav`(비추적)가 없으면 자체 합성 베드 `audio/synth_bed.wav`를 만들어 쓴다. 베드를 넣고 다시 빌드하면 비트·드롭을 새로 검출한다.
**매일 회차**는 `docs/sample_daily.json`을 `episodes/YYYY-MM-DD/data.json`으로 복사해 시작한다(폴더 이름 = 게시일, `items`만 적음, 순위 없음, PNG는 비추적). 순위 특집은 `docs/sample_ep02.json`을 `episodes/ep02/data.json`으로 복사해 시작한다(필드 설명은 README "새 회차 만들기"). 렌더 프로세스 수는 `RENDER_WORKERS`(기본 4).

## 3. 아키텍처

- **`episode.py`** — `load_episode(path) -> Episode`. 필드·글자 폭·순위 중복·지난 마감·포스터를 검사하고 한국어 오류로 멈춘다. D-day, 긴급 여부(`urgent_threshold_days` 이하), 마감 문구(`1.11 (월) 16:59 보드 신청 마감`)는 `deadline.at`에서 계산한다. 포스터는 `posters/<순위>*.jpg`를 자동으로 찾는다. `{base_date}`·`{count}`는 게시일·항목 수로 치환. 총상금은 `total_prize`가 더한다. 오디오·CTA 기본값 `AUDIO`·`CTA`도 여기 있고 `data.json`에는 바꿀 것만 적는다.
- **`caption.py`** — `caption.txt`·`dm_template.txt` 초안(이미 있으면 건드리지 않음).
- **`core.py`** — 팔레트, `font`, 이징, `text_sprite`/`paste`, 초안 배경 `Backgrounds`(바꾸지 않는다). `AUDIT`에 목록을 넣으면 `paste`가 글자별 대비·위치를 기록한다.
- **`motion.py`** — `spring`, `TextReveal`(단어 스태거), `NumberRoll`(자릿수 카운터), 전환 4종 `TRANSITIONS`(`slide_up`·`wipe_left`·`blur`·`iris`). EP.01은 `slide_up`·`wipe_left`만 쓴다.
- **`visuals.py`** — `Poster`. 폭을 꽉 채운 창 안에서 사진만 움직이고(가로는 줌, 세로는 윗부분→전체로 빠지며 양옆은 가장자리 색), 장면 끝에는 슬라이드와 같은 온전한 구도로 멈춘다.
- **`layout.py`** — `REEL`, `slide_layout(h)`. 포맷 차이는 전부 여기 있다.
- **`scenes.py`** — `EditorialScene`(표지·카드 공용) → `CoverScene`, `ItemScene` / `CTAScene`. 포스터가 있으면 사진 아래 제목, 없으면 카드는 포스터 자리에 강조색 판 + 큰 제목(표지는 제목만). 강조색(긴급 오렌지 / 나머지 라임)과 제목 크기는 데이터에서 자동으로 정해진다. `render(t)`는 로컬 시각 t만의 순수 함수.
- **`make_video.py`** — `Chrome`(워터마크 + 쪽번호), `Timeline`(전환), 멀티프로세스 렌더(fork라 Linux/macOS 전용).
- **`slides.py`** — 같은 장면을 정착 상태로 렌더하고 대비 4.5:1·안전영역·글자 겹침을 검사한다(실패하면 exit 1).
- **`timing.py`** — `analyze_bed`(BPM·비트·다운비트·드롭), `plan_timeline`(컷은 다운비트, 이벤트는 반 박 격자 `EVENT_BEATS`).
- **`audio2.py`** — 베드를 자르고 SFX를 샘플 단위로 얹는다. **`audio.py`** — 대체 베드 합성 + SFX 생성기.
- **`verify_sync.py`** — 그리드 대조와 mp4 실측 onset을 ±`tolerance_ms`로 검사 → `out/<ep>/timing_report.json`.
- **`make_assets.py`** — `cover_<ep>.png`, `preview_grid.png`.

## 4. 불변식·주의점

- 장면 길이는 **비트 수**(`audio.sections_beats`)로만 정한다. 표지·카드는 4의 배수여야 컷이 다운비트에 놓인다. 초 단위 상수를 코드에 넣지 않는다.
- 시각을 바꾸려면 `EVENT_BEATS`만 고친다. 영상과 SFX가 함께 따라간다.
- `auto_detect: true`면 `drop_item_rank` 카드의 컷이 베드 드롭에 오도록 시작점을 정한다. 검출이 틀린 베드는 `false`로 두고 `bpm`·`bed_start_beat`를 직접 지정한다.
- 30fps에서 한 프레임은 33.3ms다. 100 BPM은 반 박이 정확히 9프레임이라 영상 오차가 0이지만, 다른 BPM에서는 영상 쪽에 최대 ±16.7ms 양자화가 남는다(오디오는 샘플 단위).
- **한 화면의 정보는 네 가지까지**: 소개 1줄 · 제목 · 상금 · 마감. 더 넣고 싶은 내용은 캡션에 쓴다.
- **회차 전용 좌표·색을 코드에 넣지 않는다.** 회차마다 바뀌는 것은 `data.json`과 `posters/`뿐이다. 템플릿을 고쳤으면 `python3 engine/check_template.py`가 PASS인지 본다(긴/한 줄 제목, 포스터 비율·없음, 원화만, 상금 없음, 매일 회차, 1·3·5개, 릴스와 두 슬라이드 크기).
- 좌우 72px. 릴스 본문은 x≤960·y≤1720(IG UI), 슬라이드는 상단 60·하단 100px을 비운다.
- 폰트는 Pretendard만. `*.mp4`, `*.wav`, `out/`, `frames/`는 커밋 금지.
- 비밀값·토큰·개인정보를 코드·문서·커밋에 넣지 않는다. 게시·로그인 기능도 넣지 않는다.

## 5. 남은 과제

- EP.01 포스터 2곳(04 Hackster, 01 Kaggle) 미확보: 사유는 `episodes/ep01/posters/README.md` 표. 파일만 넣으면 카드가 바뀐다.
- 실제 AI 베드(`audio/gen_bgm.wav`)로 재빌드해 검출 결과 확인(지금 커밋된 `timing.json`은 합성 베드 기준).

## 6. 작업 규칙

- 렌더 결과는 반드시 눈으로 검수: `python3 engine/build.py <ep> --stills <t>` → `frames/<ep>/`, `--slides` → `episodes/<ep>/slides/`를 Read로 열어 확인.
- 변경 후 전체 빌드(`python3 engine/build.py ep01`)가 `싱크 검증: PASS`로 끝나는지 확인.
- 커밋 메시지는 `feat: ...`, `fix: ...`, `docs: ...` 형태로 작게. 산출물(mp4/wav)은 커밋하지 않는다.
- 문서·주석·카피는 한국어. 디자인 규칙은 `brand/style_guide.md`가 단일 진실 소스 — 규칙을 바꾸면 문서도 같이 수정.
