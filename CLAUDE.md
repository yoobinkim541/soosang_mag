# CLAUDE.md — 수상각 (SOOSANG.MAG) 레포 가이드

Claude Code가 이 저장소를 열자마자 구조를 파악하고 템플릿·모션그래픽을 바로 보완할 수 있도록 쓴 문서입니다.
작업 전에 이 파일과 `brand/style_guide.md`, `README.md`를 먼저 읽으세요.

---

## 1. 이 레포가 하는 일

인스타그램 매거진 계정 **수상각 (`@soosang.mag`)** 의 9:16 세로 릴스(1080×1920 · 30fps · 약 31초)를
**코드로 렌더링**하는 파이프라인입니다.

- 표지 → 공모전/해커톤 카드 5장(순위 05→01) → 댓글 CTA, 총 7개 장면
- **듀얼 포맷 출력**: 같은 7장면을 ① 릴스용 mp4(1080×1920, 9:16, 모션)와 ② 피드 캐러셀 게시물용 개별 PNG 7장(1080×1350, 4:5 — 옵션 1080×1440)으로 낸다. 최종 목표(v2)는 **`episodes/<ep>/data.json` 하나로 두 세트를 동시에 빌드**하는 것(현재는 `scenes.py` 데이터를 릴스와 `slides.py`가 각각 읽는 임시 구조).
- 배경·타이포·모션·카운터·글로우·그레인까지 전부 절차적 렌더(PIL + numpy). 외부 영상 소재/템플릿 없음.
- 사운드트랙은 100 BPM 비트 그리드에 컷 전환·SFX를 맞춘 별도 합성 스크립트.
- EP.01(2027년 1월 AI·해커톤 TOP 5)이 현재 기준 구현체이며, `episodes/ep01/`에 결과물(캡션·표지·미리보기·슬라이드 7장)이 있습니다.
- v2 고도화(듀얼 포맷 통합·타이밍 엔진±10ms·포스터 패럴랙스·모션·JSON 분리)의 상세 명세는 **`docs/roadmap.md`**, Claude Code Cloud에 붙여넣을 프롬프트는 **`CLAUDE_CLOUD_PROMPT.md`**, 포스터 슬롯은 `episodes/ep01/posters/README.md`에 있습니다.

```
데이터(scenes.py ITEMS) ─┬─► make_video.py ─► out/video_only.mp4 ─┐
core.py(팔레트/스프라이트)│                                          ├─► ffmpeg mux ─► out/contest_mag_ep1.mp4  (릴스 1080×1920)
                         └─► slides.py ───► episodes/ep01/slides/*.png (피드 캐러셀 1080×1350, 7장)
audio2.py (audio.py의 SFX 함수 재사용) ─► audio/bgm_final.wav ─────┘
make_assets.py ─► episodes/ep01/cover_ep1.png, preview_grid.png
```

## 2. 빠른 실행

의존성: `python3`(3.10+), `pip install pillow numpy scipy`, `ffmpeg`(PATH에), Pretendard OTF는 `fonts/`에 포함.

```bash
# 스틸 1장 미리보기 (t초, 여러 개 가능) -> frames/t_XX.XX.png
python3 engine/make_video.py stills 0.40 1.20 4.70 29.50

# 전체 빌드 (오디오 베드 audio/gen_bgm.wav 필요 — audio/README.md 참고)
bash engine/build_ep01.sh

# 피드 캐러셀 슬라이드 7장 (1080×1350, 4:5) -> episodes/ep01/slides/01_cover.png ... 07_cta.png
python3 engine/slides.py
```

개별 단계:

```bash
python3 engine/make_video.py video out/video_only.mp4   # 무음 영상 렌더(멀티프로세스 4, libx264 crf17)
python3 engine/audio2.py                                # audio/gen_bgm.wav → audio/bgm_final.wav (비트 싱크+SFX)
ffmpeg -y -i out/video_only.mp4 -i audio/bgm_final.wav -c:v copy -c:a aac -b:a 200k -shortest out/contest_mag_ep1.mp4
python3 engine/make_assets.py                           # 표지 + 미리보기 그리드 → episodes/ep01/
python3 engine/audio.py                                 # (대체) 외부 샘플 없는 자체 합성 BGM 32.4s → audio/bgm.wav
```

`ROOT`는 각 스크립트에서 `Path(__file__).resolve().parent.parent`(= 레포 루트)로 계산하므로 어디서 실행해도 됩니다.

## 3. 아키텍처 (파일별 역할과 핵심 심볼)

### `engine/core.py` — 렌더 기반
- `ROOT`, `W, H, FPS = 1080, 1920, 30`
- 팔레트 상수: `BG #0E0F12`, `OFF #F6F4EF`, `LIME #C8FF2E`, `COBALT #3B82F6`, `ORANGE #FF5C2E`, `MUTED`
- `font(weight, size)` → `fonts/Pretendard-{weight}.otf` 로드(캐시). 웨이트: Thin/Light/Regular/Medium/SemiBold/Bold/ExtraBold/Black.
- 이징: `clamp, seg, ease_out_cubic, ease_out_quart, ease_out_expo, ease_in_out_cubic, ease_in_out_sine, ease_out_back, lerp`
- `anim(t, t0, dur, fn)` = 구간 진행률을 이징해 반환.
- 텍스트: `text_sprite(text, weight, size, color, tracking=)` → RGBA `Sprite`(baseline·width 기록, 캐시), `stroke_sprite`, `paste(canvas, sprite, x, y_base, alpha, dx, dy, scale, anchor="l|c|r", rot)`.
- 도형: `rounded_sprite(w,h,radius,fill,border,bw)`(3× 슈퍼샘플), `rgba_img(img, alpha)`.
- 배경: `make_background_dark/light` (그리드 108px, 비네트, 그레인 시드 고정), `_make_glow`, `Backgrounds.dark_canvas(t, theme_glow="lime"|"orange")` / `light_canvas(t)` (글로우가 사인파로 떠다님), `rounded_top_mask()` (전환용 상단 60px 라운드 마스크).

### `engine/scenes.py` — 장면과 에피소드 데이터
- `ITEMS`: **EP.01 데이터가 하드코딩된 리스트**. `rank, tag, host[], title[], prize_kind("krw"|"usd"), prize_value, prize_size, prize_note, dl_label, dl_date, dday, urgent, point[]`(+선택 `dur`). 표시 순서 = 05→01.
- `fit_size(text, weight, size, maxw, minsize)` — 최대폭에 맞춰 폰트 크기 자동 축소. `fmt_prize(kind, v)` — `$150,000` / `600만 원`.
- `Scene`(name, dur, theme) 베이스. 각 장면은 **`render(t)`가 로컬 시간 t만의 순수 함수** — 결정적이며 t=dur 직전 프레임이 전환 크로스페이드 소스로 재사용됨(`Timeline.final_frame`).
- `CoverScene` (2.4s, dark, lime glow): kicker → `놓치면 아까운` / `AI·해커톤` / 라임 `TOP 5`(펀치인+미세 플로팅) → 헤어라인 → `TOTAL PRIZE — 총상금` → 카운터 `$252,500` → `+ 600만 원` → 환율·무료 주석 → 우상단 오렌지 `최단 마감 D-3` 칩.
- `ItemScene` (기본 4.8s, dark): pill 태그 → `NO.xx / 05` → 라임 대형 순위 숫자 → 주최 2줄(우측 정렬) → 제목 2줄 → 헤어라인 → `PRIZE POOL` 라벨 + 상금 카운터 + 비고 → 마감 밴드(라벨·날짜·D-day, `urgent`면 오렌지 채움/검정 글자, 아니면 반투명 OFF 채움) → `D-day는 2027.01.01 기준` 주석 → `POINT` 2줄. 긴급 카드만 `glow="orange"`.
- `CTAScene` (4.56s, light): `COMMENT EVENT` → `댓글에` → 라임 스티커 `'공모전'`(기울며 팝) → `남기면` → `링크 + 마감 요약을` / `DM으로 바로 보내드려요` → 헤어라인 → 저장/공유 안내 2줄 → 푸터.

### `engine/make_video.py` — 타임라인·프레임 파이프라인
- `Chrome.draw(c, theme, idx, local, dur, n=7)`: 공통 헤더(라임 사각형 + `CONTEST MAGAZINE` / `EP.01 — 2027.01` / 헤어라인 / **7분할 진행 바** — `n=7`은 장면 수와 1:1).
- `Timeline`: `scenes = [Cover] + [Item×5] + [CTA]`, `starts` 누적, `total = 30.96s`, `TRANS = 0.46s` (이전 장면 52% 어둡게 + 다음 장면 아래→위 슬라이드, 테마 전환 시 크롬 색은 0.2s 유지).
- `frame(t)` → RGB `Image`. `main()` 모드: `stills <t...>` → `frames/t_XX.XX.png`, `video [out]` → `out/video_only.mp4`(기본). 렌더는 `multiprocessing` fork Pool(4) → ffmpeg rawvideo stdin → libx264(high 4.2, crf17, keyint 60, bt709, faststart). 929프레임 ≈ 20초 내외.
- 주의: fork 기반이라 Linux/macOS 전용(Windows는 spawn으로 바꿔야 함).

### `engine/audio.py` — 오디오 툴킷 + 대체 BGM
- 44.1kHz/16bit/stereo, `DUR=32.4`, `BPM=100`(비트 0.6s). `midi_hz, place(buf, sig, t0, gain, pan)`, 필터 `lp/hp/bp`, `fade_edges`.
- BGM 신스: `make_pad`(Am9–Fmaj9–Cmaj9–Dm9–Fmaj9–G6/9–Cmaj9), `make_bass`, `make_arp`(핑퐁 딜레이), `make_drums`(킥·햇·림), `make_sfx`.
- **재사용 SFX 생성기**: `whoosh(dur, f_start, f_end, seed, rise)`, `impact(f, dur)`, `blip(f, dur, tau)` — `audio2.py`가 import 해서 씀.
- 실행 시 `audio/bgm.wav` 생성(외부 샘플 0, AI 베드 없을 때의 대체 트랙).

### `engine/audio2.py` — EP.01 최종 사운드트랙(비트 싱크)
- `DUR = 929/30`(정확히는 `929.0/30.0` = 30.9667s), `SR=44100`, `OFFSET=3.266`(AI 베드 `audio/gen_bgm.wav`에서 잘라 쓰기 시작하는 절대 시각 = 100 BPM 바 다운비트 k=5), `CUTS=[2.4, 7.2, 12.0, 16.8, 21.6, 26.4]`, `DROP_CUT=7.2`.
- `load_gen()`: 베드 슬라이스 + 페이드 → `make_sfx()`: 컷마다 라이저(whoosh)+임팩트(드롭 컷 7.2s는 더 크게), 카드 내 UI 블립(880/1174.7/1318.5/1568 Hz), 표지 카운터 블립, CTA 스티커 팝+차임 → 정규화(-14.5 dBFS RMS 목표) → `audio/bgm_final.wav`.
- 컷 타임은 `Timeline.starts`와 **수동 동기화** 상태(아래 개선 과제 ④).

### `engine/make_assets.py` — 표지·미리보기
- `EP_DIR = episodes/ep01`. `make_cover()`: CoverScene을 t=1.6에서 렌더 + 헤더 크롬 → `episodes/ep01/cover_ep1.png`(1080×1920).
- `make_grid()`: 최종 mp4 `out/contest_mag_ep1.mp4`에서 ffmpeg로 6컷(1.20/4.70/9.50/14.20/24.60/29.50s) 추출 → 3×2 그리드 + 타임코드·라벨 → `episodes/ep01/preview_grid.png`(1204×1694). 셀 라벨은 EP.01 하드코딩.

### `engine/slides.py` — 피드 캐러셀 슬라이드(1080×1350, 4:5)
- 릴스와 같은 팔레트·Pretendard·헤더 크롬(진행바 7분할, 현재 슬라이드까지 채움)을 쓰는 **정지 컷** 렌더러. 자체 `Backdrop`(1350 높이 다크/라이트 배경 + 글로우)을 가짐.
- `slide_cover`(01), `slide_item`(각 ITEM → 02_no05 … 06_no01), `slide_cta`(07, 라이트 테마). `main()` → `episodes/ep01/slides/`에 PNG 7장 저장.
- 현재는 EP.01 값이 하드코딩(scenes.py ITEMS·"EP.01 — 2027.01"·"최단 마감 D-3"·"$252,500"·"+ 600만 원"·"D-day는 2027.01.01 기준") — v2 트랙 0/4에서 `data.json` + 공통 템플릿 기반으로 통합 예정.
- 슬라이드 파일명 규칙(고정): `01_cover.png`, `02_no05.png`, `03_no04.png`, `04_no03.png`, `05_no02.png`, `06_no01.png`, `07_cta.png`.

### `engine/build_ep01.sh`
영상 렌더 → `audio2.py` → ffmpeg 먹싱 → `make_assets.py` 순서의 원샷 스크립트(슬라이드는 현재 별도 `slides.py` — v2에서 `build.py`로 통합).

## 4. 불변식·주의점 (깨지면 결과가 어긋남)

- **프레임 수 = 929** (`round(total*FPS)`), 최종 영상 1080×1920·30fps·30.967s·h264+aac 44.1k stereo. 장면 `dur` 합(현재 2.4 + 4.8×5 + 4.56 = 30.96)을 바꾸면 `audio2.py`의 `DUR`·`CUTS`·`OFFSET`을 **반드시** 같이 맞춘다.
- **슬라이드 7장 = 1080×1350 PNG**, 피드 안전영역: 좌우 72px(콘텐츠 936px)·상단 60px·하단 100px 안에 핵심 텍스트 금지(현재 구현은 하단 여백 ≈150px). 슬라이드 문구·수치·디자인은 릴스와 어긋나면 안 된다(둘은 한 세트).
- `Chrome`의 진행 바 분할 수 `n` = 장면 수(현재 7).
- 컷 타임 변경 시 `audio2.CUTS`와 `make_assets.make_grid`의 셀 타임코드/라벨도 갱신.
- 좌우 여백 72px, 콘텐츠 폭 936px, 우측 기준선 1008px — 새 요소도 이 그리드 안에 둘 것(인스타 UI에 가리지 않는 안전영역).
- 폰트는 Pretendard만. 새 웨이트가 필요하면 `fonts/`에 OTF 추가.
- 큰 산출물(`*.mp4`, `*.wav`, `out/`, `frames/`, `audio/gen_bgm.*`)은 `.gitignore` 대상 — 커밋 금지. `episodes/ep01/`의 PNG·캡션·문서만 버전 관리.
- 비밀값·토큰·개인정보(연락처, 이메일, 계정 비번 등)를 코드·문서·커밋에 절대 넣지 않는다. 계정 작업은 별도 도구에서 처리.

## 5. 개선 과제 (우선순위 순 — 이어서 작업할 것)

> 유빈님 지시: "템플릿이랑 모션그래픽을 클로드코드로 보완", "각 장들은 사진으로 게시물로 올리게 하자".
> **전체 상세 명세는 `docs/roadmap.md`** (트랙 0 듀얼 포맷 · 트랙 1 타이밍 엔진 · 트랙 2 포스터/패럴랙스 · 트랙 3 모션 · 트랙 4 JSON 분리).
> Claude Code Cloud 세션에 붙여넣을 실행 프롬프트는 `CLAUDE_CLOUD_PROMPT.md`. 아래는 요약이며, 각 과제는 `episodes/ep01` 결과를 깨지 않으면서(빌드 재현 가능) 진행하고, 끝나면 `stills`·슬라이드 PNG로 전후를 비교한다.

### 트랙 0 — `data.json` 하나로 릴스 mp4 + 피드 캐러셀 PNG 세트 동시 생성 (최우선)
- **목표**: `episodes/<ep>/data.json` 하나로 ① 릴스 `out/<ep>/contest_mag_<ep>.mp4`(1080×1920)와 ② 피드 캐러셀 `episodes/<ep>/slides/01_cover.png … 07_cta.png`(기본 1080×1350 4:5, 옵션 1080×1440)를 함께 빌드하는 `engine/build.py` CLI. 슬라이드는 릴스와 같은 템플릿·데이터·브랜드 시스템을 공유(현재 `slides.py`의 중복 하드코딩을 `Episode` 객체로 흡수). 피드 안전영역(좌우 72·상단 60·하단 100px)과 텍스트 대비 ≥4.5:1 자동 검사.
- **현재**: `engine/slides.py`가 EP.01 슬라이드 7장을 생성해 `episodes/ep01/slides/`에 포함되어 있음(임시). v2에서 `data.json` 기반으로 재생성.
- **완료 기준**: `python3 engine/build.py episodes/ep01/data.json` 한 번으로 mp4와 슬라이드 7장이 모두 생성되고, `--slide-size 1080x1440`도 동작. 새 ep02 data.json만으로 두 세트 빌드.

### ① `@soosang.mag` 워터마크 추가
- **목표**: 모든 장면 상단 중앙(또는 헤더 라인)에 작은 `SOOSANG.MAG` 워터마크를 넣어 레퍼런스(`@ido.economy`)처럼 매체 정체성을 고정.
- **힌트**: `make_video.Chrome`에 워터마크 스프라이트를 추가하고 `draw()`에서 테마별 색(다크: OFF 또는 LIME 점 + OFF 텍스트 / 라이트: BG)으로 합성. 로고 심볼은 `brand/soosang_profile.png`를 축소·알파 처리해 써도 좋음(모서리 안전영역 확인). 현재 좌상단 `CONTEST MAGAZINE` 문구와 겹치지 않게 중앙 배치·작은 크기(≈22–26px, tracking 3~4). IG 상단 UI(프로필·릴스 상단 여백)에 가리지 않도록 y≥140.
- **완료 기준**: 표지·카드·CTA 스틸 모두에서 워터마크가 읽히되 헤드라인 가독성을 해치지 않음.

### ② `@ido.economy` 하단 좌측 세로 바 변형 템플릿
- **목표**: 사진/비주얼 위 하단 좌측에 얇은 세로 바(`|`) + 1줄 작은 서브 카피 + 2줄 굵은 헤드라인, 하단 다크 그라데이션 스크림을 얹는 에디토리얼 변형 장면(또는 `ItemScene`의 `layout="ido"` 옵션)을 추가. 2화부터 적용할 후보.
- **힌트**: `scenes.py`에 `EditorialScene(Scene)` 클래스로 분리(기존 장면은 그대로 두어 EP.01 재현 유지). 세로 바는 라임 또는 OFF 6~8px 폭, 바 높이 = 헤드라인 블록 높이. 스크림은 `Image.linear_gradient`/numpy 세로 알파 램프를 배경 하단 45%에 합성. 서브 카피 28~32px Medium, 헤드라인 84~104px Bold(최대 2줄, `fit_size` 사용). 워터마크(①)와 세트로 동작하도록.
- **완료 기준**: `stills` 결과가 `brand/style_guide.md` 6-1의 레이아웃과 일치하고, 헤드라인 2줄이 936px 안에 들어감.

### ③ JSON 기반 에피소드 데이터 분리
- **목표**: `scenes.py`의 `ITEMS`와 표지·크롬의 하드코딩 숫자·문구를 `episodes/ep01/episode.json`으로 분리해 새 회차는 JSON만 쓰면 렌더되게 한다.
- **권장 스키마(예시)**
  ```json
  {
    "id": "ep01",
    "ep_label": "EP.01 — 2027.01",
    "published_at": "2027-01-01T09:00:00+09:00",
    "kicker": "2027 JANUARY · AI & HACKATHON",
    "cover": {
      "headline": ["놓치면 아까운", "AI·해커톤"],
      "punch": "TOP 5",
      "total_usd": 252500,
      "total_krw_line": "+ 600만 원",
      "fx_note": "≈ 약 3억 6천만 원 (환율 1,400원 기준) · 5곳 모두 무료",
      "urgent_chip": "최단 마감 D-3"
    },
    "items": [
      {
        "rank": "05", "tag": "HACKATHON · SEOUL", "host": ["서울대 학습과학연구소", "AI기반교육연구센터"],
        "title": ["학습과학", "해커톤 2027"],
        "prize": {"kind": "krw", "value": 600, "label": "600만 원", "note": "1등 300만 · 2등 200만 · 3등 100만 + 숙식"},
        "deadline": {"label": "접수 마감 · 시각 미표기", "display": "2027.01.04 (월)", "at": "2027-01-04T23:59:00+09:00", "time_known": false},
        "point": ["AI로 '배움의 앱' 만들기 — 무료,", "관악캠퍼스 2박 3일 숙식 제공"]
      }
    ],
    "cta": {"kicker": "COMMENT EVENT", "lines": ["댓글에", "'공모전'", "남기면", "링크 + 마감 요약을", "DM으로 바로 보내드려요"], "foot": "CONTEST MAGAZINE — EP.01 · 2027.01"}
  }
  ```
  (위는 뼈대 예시 — 실제 EP.01 값 전부를 옮길 것. `prize_size` 같은 렌더 힌트는 선택 필드로 두거나 자동 계산.)
- **구현**: `scenes.py`에 `load_episode(path)` → dataclass/dict. `make_video.py`의 `Chrome` 문구(`EP.01 — 2027.01`, `CONTEST MAGAZINE`), `make_assets.py`의 `EP_DIR`·그리드 라벨·타임코드도 JSON/에피소드 id에서 읽게. CLI 인자로 에피소드 경로(`--episode episodes/ep01/episode.json`)를 받도록 `make_video.py`·`make_assets.py`·`audio2.py` 확장.
- **완료 기준**: EP.01 JSON으로 빌드한 결과가 기존과 동일(프레임 diff 없음 수준). 새 폴더 `episodes/ep02/`에 JSON만 복사해 `stills`가 떠야 함.

### ④ 비트 싱크 파라미터화
- **목표**: BPM·베드 오프셋·컷별 비트 인덱스·드롭 컷을 한 곳(예: `episode.json`의 `"audio": {"bpm":100, "bed_offset_s":3.266, "bed_beat_index_at_offset":5, "drop_cut_index":1}` 또는 별도 `sync.json`)에서 관리하고, `Timeline.starts`·`audio2.CUTS/DUR/OFFSET`·`make_assets` 셀 타임이 모두 그 값에서 파생되게 한다.
- **힌트**: 컷 시각 → 비트 인덱스 `round((cut - beat0) / (60/bpm))`이 정수에 가까운지 assert(허용 오차 ±15ms)해서 빌드 스크립트에서 검증. `audio2.py`가 `Timeline` 또는 JSON에서 컷 리스트를 받도록 함수화(`build_soundtrack(cuts, dur, drop_cut, bpm, offset)`).
- **완료 기준**: BPM을 바꾸면 컷 검증이 실패/통과를 정확히 알려주고, 컷 타임 변경 시 오디오·영상이 자동으로 같은 타임라인을 따름.

### ⑤ D-day 자동 계산
- **목표**: 하드코딩된 `dday`·`urgent`·`"D-day는 2027.01.01 기준"` 제거. `deadline.at`(ISO, KST)과 `published_at`의 **날짜 차이**로 D-day를 계산하고, 임박 기준(예: ≤3일)이면 `urgent=True`로 오렌지 강조 자동 전환. 기준일 표기도 `published_at`에서 생성(`D-day는 2027.01.01 기준`).
- **힌트**: `datetime.fromisoformat` + `zoneinfo.ZoneInfo("Asia/Seoul")`. 날짜만 비교할 때는 자정 기준 차이 `(deadline_date - publish_date).days`. `time_known=False`면 시각 미표기 문구 유지. "D-day" 표기 규칙: 0이면 `D-DAY`, 양수면 `D-N`, 지난 마감은 렌더 제외(또는 `마감` 배지 + 빌드 경고).
- **완료 기준**: EP.01에서 05번(1/4, D-3, urgent 오렌지)·04번(D-10) 등 기존 표기와 동일 재현. `published_at`을 12/30으로 바꾸면 D-day·urgent·기준일 주석이 자동으로 따라감.

### 추가로 고쳐도 좋은 자잘한 것
- `scenes.py`의 `s_clamp`가 사용(클래스 정의)보다 아래에 있음 → `core.py`의 `clamp`로 통합.
- `make_assets.py`의 셀 라벨이 EP.01 하드코딩 — ③과 함께 데이터화.
- `CoverScene` 총상금 카운터(`252500`)와 `+ 600만 원` 스프라이트 하드코딩 — ③과 함께 데이터화.
- `frames/`·`out/` 경로 생성은 스크립트가 직접 `os.makedirs` 하도록 보강.
- 렌더 속도: `Pool(4)`는 환경 변수로 조절 가능하게(`RENDER_WORKERS`).

## 부록 — v2 고도화 요구사항 요약 (상세는 `docs/roadmap.md`)

| 트랙 | 요구 | 핵심 파일 |
|---|---|---|
| 0 듀얼 포맷 | `data.json` 하나 → 릴스 mp4(1080×1920) + 피드 캐러셀 PNG 7장(1080×1350/1440) | `engine/build.py`, `engine/slides.py` → 슬라이드 템플릿 통합 |
| 1 타이밍 정밀화 | 베드의 BPM·비트·다운비트·드롭·브레이크 자동 검출(`librosa` 또는 spectral-flux 폴백), 컷·자막 팝·카운터 완료·SFX를 다운비트 ±10ms에 정렬, `verify_sync.py` 자동 검증 | `engine/timing.py`, `engine/verify_sync.py`, `episodes/<ep>/timing.json`, `timeline.json` |
| 2 포스터·배경 사진 | `episodes/<ep>/posters/` 공식 포스터를 배경으로, 켄번즈 줌·3D 패럴랙스·블러 전환·듀오톤 그레이딩 + `@ido.economy`식 하단 다크 그라데이션·좌측 세로 바 | `engine/visuals.py`, `EditorialScene`, `posters/README.md` |
| 3 역동적 모션 | 스프링/바운스 이징, 마스크 리빌, 키네틱 타이포 스태거, 상금 카운터 롤, D-day 긴급 펄스 배지, 와이프/블러/아이리스 전환, 상단 중앙 `SOOSANG.MAG` 워터마크 고정 | `engine/core.py`, `engine/scenes.py`, `make_video.py` |
| 4 JSON 분리 | `episodes/ep01/data.json` 스키마·로더·검증, D-day 자동 계산, 하드코딩 상수 제거 | `engine/episode.py`, `episodes/ep01/data.json` |

- 포스터 사용 규칙: 공식 공고 페이지/주최 배포 이미지만, 출처 URL·수집일을 `episodes/<ep>/posters/README.md`에 기록, 불확실·미확보 항목은 브랜드 팔레트 절차적 폴백 + `TODO`.
- 외부 실행(Claude Code Cloud)은 유빈님이 `CLAUDE_CLOUD_PROMPT.md`를 붙여넣어 진행하며, 이 저장소에는 인스타그램 게시용 로그인·게시 기능을 넣지 않는다.

## 6. 작업 규칙

- 렌더 결과는 반드시 눈으로 검수: `python3 engine/make_video.py stills <t>` → `frames/t_XX.XX.png`, 그리고 `python3 engine/slides.py` → `episodes/ep01/slides/*.png`를 Read로 열어 확인.
- 변경 후 전체 빌드(`bash engine/build_ep01.sh`)로 `ffprobe` 길이(30.967s, 1080×1920, 30fps, h264+aac) 확인.
- 커밋 메시지는 `feat: ...`, `fix: ...`, `docs: ...` 형태로 작게. 산출물(mp4/wav)은 커밋하지 않는다.
- 문서·주석·카피는 한국어. 디자인 규칙은 `brand/style_guide.md`가 단일 진실 소스 — 규칙을 바꾸면 문서도 같이 수정.
