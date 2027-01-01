# 수상각 v2 고도화 로드맵 — 구현 명세

> 2027-01-01 유빈님 추가 요청을 Claude Code / Claude Code Cloud 세션이 바로 구현할 수 있도록 구체화한 명세서입니다.
> 함께 보는 문서: `CLAUDE.md`(현재 아키텍처·불변식), `brand/style_guide.md`(디자인 시스템), `CLAUDE_CLOUD_PROMPT.md`(붙여넣기용 실행 프롬프트).
> 기본 원칙: **EP.01은 계속 재현 가능해야 한다**(기존 결과·빌드 경로를 깨지 않고 확장). 각 트랙은 독립 커밋/브랜치로 진행하고, 끝날 때마다 `stills`/슬라이드 PNG로 눈 검수를 남긴다.

> **상태(2027-01-01): 트랙 0·1·3·4 구현 완료, 트랙 2는 구현 완료·EP.01 포스터는 5곳 중 3곳 확보.** 아래는 당시 명세이며, 현재 동작은 `CLAUDE.md`가 기준이다. 구현하면서 바뀐 점:
> - 유빈님 피드백("정보량이 너무 많다", "더 깔끔하게")으로 `magazine` 템플릿을 없애고 `editorial` 계열 하나로 통일했다. `template`·`tag`·`host`·`point`·`prize.note`·`poster_focus` 필드도 없앴다.
> - "AI 슬롭 느낌이 강하다"는 피드백으로 글로우·그라데이션·3D 숫자·세로 바·배지·진행 바·긴급 펄스·듀오톤을 없앴다. 지금은 단색 지면 + 평평한 공식 포스터 + 큰 활자다. 패럴랙스는 포스터 창 안에서만 일어난다.
> - `urgent_threshold_days`는 `audio` 블록이 아니라 최상위에 둔다. CTA는 8비트로 늘어 총 936프레임이다.

---

## 트랙 0 — 듀얼 포맷 출력 (필수 · 최우선)

**유빈님 지시**: "각 장들은 사진으로 게시물로 올리게 하자" — 매 에피소드는 **`data.json` 하나**로 아래 두 세트를 동시에 생성한다.

| 출력 | 대상 | 규격 | 파일 |
|---|---|---|---|
| **릴스 mp4** | 인스타그램 릴스/숏폼 | 1080×1920 (9:16) · 30fps · h264+aac · 비트 싱크 모션그래픽 + 공모전 포스터 배경 | `out/<ep>/contest_mag_<ep>.mp4` |
| **피드 캐러셀 PNG 세트** | 인스타그램 피드 캐러셀 게시물(장당 1슬라이드) | 기본 **1080×1350 (4:5)** — 옵션 `1080×1440` · 장당 PNG 7장 | `episodes/<ep>/slides/01_cover.png`, `02_no05.png`, `03_no04.png`, `04_no03.png`, `05_no02.png`, `06_no01.png`, `07_cta.png` |

### 0-1. 구조
- `python3 engine/build.py episodes/<ep>/data.json` → 검증 → 타임라인 계획 → **릴스 렌더(mp4)** → **슬라이드 렌더(7 PNG)** → 표지/미리보기 → `verify_sync.py`. 플래그: `--reel`, `--slides`, `--stills t...`, `--slide-size 1080x1350|1080x1440`.
- 슬라이드는 릴스와 **같은 템플릿·데이터·브랜드 시스템**을 공유한다: 같은 팔레트·Pretendard·헤더 크롬(진행바 7분할, 현재 슬라이드까지 채움)·상단 중앙 워터마크·`template`(`magazine`|`editorial`)·포스터 배경·스크림·좌측 세로 바·D-day 배지·상금 표기. 별도 문구/숫자 하드코딩 금지 — `episode.py`의 `Episode` 객체를 렌더러(릴스 scenes + slide 템플릿)가 함께 소비.
- 슬라이드 파일명은 위 7개 고정(에피소드 id와 무관하게 `episodes/<ep>/slides/` 안에서 동일 규칙). 표지=CoverScene 정착 상태, 카드 5장=ITEMS 순서(05→01), 마지막=CTA(라이트 테마).
- 슬라이드는 **정지 상태의 완성 구도**(모든 텍스트·수치·배지·포스터 켄번즈의 대표 프레임)로 렌더하고, 릴스의 모션 요소(스태거·마스크 리빌·펄스)는 슬라이드에서 정착 값으로 표현한다.

### 0-2. 피드(4:5·4:6) 레이아웃 규칙
- 캔버스 1080×1350(또는 1080×1440). 좌우 여백 72px(콘텐츠 936px), 상단 60px·하단 100px은 인스타 UI 안전영역으로 비워 둔다(핵심 텍스트 금지).
- 헤더 크롬: 상단 y≈96~200(라임 사각형 + `CONTEST MAGAZINE` + `EP.xx — YYYY.MM` + 헤어라인 + 7분할 진행바).
- 카드 슬라이드 권장 세로 리듬(1080×1350 기준, 현재 `engine/slides.py` 구현): pill 태그 y≈202 → 순위 숫자(Black 244) → 제목 2줄(ExtraBold 104) → 헤어라인 → `PRIZE POOL` + 상금 카운터 → 마감 밴드 → `POINT` 2줄 → 하단 여백 ≥150px. 1080×1440은 하단에 90px 여유를 더 주거나 요소 간격을 균등 확대.
- 텍스트 잘림·겹침 금지: 모든 텍스트는 `fit_size`로 936px 안에 맞추고, 렌더 후 **대비 검사**(스크림 위 텍스트 휘도 대비 ≥ 4.5:1)와 안전영역 검사(핵심 텍스트 bbox가 좌우 72·상단 60·하단 100 안)를 자동 실행.
- 포스터가 있으면 슬라이드 배경도 포스터(4:5 크롭, `poster_focus`) + 하단 스크림 + 상단 중앙 워터마크를 사용(릴스와 동일한 `visuals.py` 함수 재사용).

### 0-3. 현재 상태와 이관
- EP.01은 이미 `engine/slides.py`로 1080×1350 슬라이드 7장을 뽑아 `episodes/ep01/slides/`에 포함해 두었다(임시 구현 — 포스터·워터마크 없음, `scenes.py` ITEMS를 직접 읽음).
- v2에서는 이 임시 `slides.py`를 `data.json` + 공통 템플릿 기반으로 흡수하고, EP.01 슬라이드 7장을 새 엔진으로 **재생성해 기존과 동등 이상 품질**로 유지한다(포스터/워터마크 적용 시 새 버전으로 교체).

### 트랙 0 완료 기준 (DoD)
- `python3 engine/build.py episodes/ep01/data.json` 한 번으로 `out/ep01/contest_mag_ep01.mp4`와 `episodes/ep01/slides/01_cover.png … 07_cta.png`(7장, 정확히 1080×1350)가 모두 생성된다.
- `--slide-size 1080x1440`으로도 7장이 생성되고 안전영역·대비 검사를 통과한다.
- 새 `episodes/ep02/data.json`만 바꿔도 릴스+슬라이드가 함께 빌드된다.
- 슬라이드 7장을 실제로 열어 육안 확인(잘림·겹침·오타 없음)하고 검수 결과를 보고에 남긴다.

---

## 트랙 1 — 음악 타이밍 정밀화 (타이밍 엔진)

**목표**: 곡의 BPM·비트 그리드·다운비트·드롭·브레이크를 오디오에서 자동 검출하고, 모든 컷 전환·자막(포인트 라인) 팝·카운터 완료·SFX가 **다운비트에 ±10ms 이내**로 맞물리게 파라미터화한다. 지금은 `audio2.py`의 `OFFSET=3.266`, `CUTS=[2.4, …]`, `DUR=929/30`이 수동 상수다.

### 새 파일
- `engine/timing.py` — 분석·스냅·타임라인 계획
- `engine/verify_sync.py` — 정렬 검증(실패 시 exit 1)
- `episodes/<ep>/timing.json` — 베드 분석 결과(추적 O, 작은 JSON)
- `episodes/<ep>/timeline.json` — 장면별 컷·이벤트 시각 계획(추적 O)
- `out/timing_report.json` — 실측 오차 리포트(빌드 산출물, 비추적)

### 1-1. 베드 분석 `analyze_bed(path) -> dict`
의존성: `librosa`(+`soundfile`) 권장. 설치 불가 환경을 위해 spectral-flux 폴백 구현을 둔다(아래).

1. `y, sr = librosa.load(path, sr=44100, mono=True)`.
2. **템포**: `tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, units="frames", tightness=100)` → `beat_times = librosa.frames_to_time(beat_frames, sr=sr)`. `tempo`를 소수 1자리로 반올림(`100.0`). `beat_s = 60 / tempo`(0.6 s).
3. **그리드 정밀화**: 각 비트에서 가장 가까운 onset(`librosa.onset.onset_detect(..., backtrack=False)` 또는 onset 강도 피크)을 찾아 ±25ms 안이면 스냅하고, 전체 비트 시각에 선형회귀 `t_k ≈ t0 + k·beat_s`를 적합해 `t0`(첫 비트 절대시각)·`beat_s`를 재추정. 적합 잔차 RMS를 `grid_fit_rms_ms`로 기록(목표 ≤5ms).
4. **다운비트 위상**: 4비트 주기(4/4 가정) 중 저역(≤150Hz) 에너지·킥 onset 강도가 가장 강한 위상을 `downbeat_phase ∈ {0,1,2,3}`로 검출. `downbeats = [t0 + (phase + 4j)·beat_s ...]`.
5. **드롭/브레이크/아웃트로**:
   - `rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]` → 비트 구간별 평균 에너지 시계열 `E_k`.
   - **드롭**: `E`가 직전 4비트 평균 대비 +35% 이상 상승해 이후 8비트 유지되는 첫 다운비트(없으면 최대 상승 지점).
   - **브레이크**: `E`가 직전 8비트 평균 대비 −40% 이하로 떨어지는 4비트 이상 구간(들)의 시작 다운비트(없으면 빈 리스트).
   - **아웃트로/테일**: 마지막 8비트 중 에너지가 완만히 감소하기 시작하는 다운비트(보조 지표).
   - 결과: `{"bpm": 100.0, "beat_s": 0.6, "first_beat_s": 0.266, "downbeat_phase": 1, "downbeats": [...], "beats": [...], "drop_s": 7.2, "breaks_s": [...], "outro_s": 26.4, "duration_s": 34.0, "grid_fit_rms_ms": 2.1, "method": "librosa"}`
6. **폴백(numpy/scipy만)**: STFT magnitude → spectral flux onset envelope → `scipy.signal.find_peaks` → 비트 간격 히스토그램 모드로 BPM 추정 → 피크에서 위상 적합. `"method": "flux_fallback"` 표기.
7. 실행: `python3 engine/timing.py analyze audio/gen_bgm.wav --out episodes/ep01/timing.json` (`audio/gen_bgm.wav`가 없으면 `audio.py`로 만든 `audio/bgm.wav` 또는 동봉 테스트 톤으로 동작 확인).

### 1-2. 타임라인 계획 `plan_timeline(timing, data) -> dict`
- `data.json`의 `audio` 블록(트랙 4 스키마)에서 `bpm`, `bed_start_beat`(베드에서 잘라 쓰기 시작할 다운비트 인덱스), `sections`(장면별 길이를 **비트 수**로: 예 `cover: 4, items: 8, cta: 8`), `drop_section`, `tolerance_ms`(기본 10)을 읽는다.
- 컷 시각은 **항상 다운비트**에서만 고른다: `cut_i = downbeat[(bed_start_index + Σ beats_so_far)] - downbeat[bed_start_index]` (비디오 시간 0 = 잘라낸 베드의 첫 다운비트). 즉 장면 길이는 4비트(2.4s) 또는 8비트(4.8s) 배수 → EP.01은 `cover 4 + item 4×8 + cta 7.6` 대신 **정수 비트**로 재계획(예: `cover 4, items 8, cta 8` = 52비트 = 31.2s, 또는 `cta 6` = 50비트 = 30.0s — 드롭이문 아웃트로에 자연스럽게 붙는 쪽 선택).
- `drop_section`(예: NO.04 진입 컷)은 검출된 `drop_s` 다운비트와 일치해야 한다. 불일치 시 빌드 경고 + 가장 가까운 다운비트로 스냅한 뒤 리포트.
- 각 장면 안의 이벤트 시각을 비트 그리드에 스냅해 `timeline.json`에 기록:
  - `counter_start`, `counter_end`(카운터 완료 프레임 = 비트), `pill_in`, `title_in`, `deadline_band_in`, `point_lines_in[]`, `dday_pop`, `cta_sticker_pop` 등 — 모두 `snap(scene_start + 원래 오프셋, grid, "beat"|"half"|"quarter")`.
  - 반환: `{"fps":30, "total_frames":N, "total_s":N/30, "cuts_s":[...], "scenes":[{"name","start_s","dur_s","beats","events":{...}}], "drop_cut_s":..., "audio_slice":{"start_s":3.266,"dur_s":...}}`
- 검증 규칙: ① 모든 컷·비트 스냅 이벤트가 다운비트/비트와 `tolerance_ms` 이내. ② `total_frames = round(total_s*FPS)`가 오디오 슬라이스 길이와 ±1프레임 이내. ③ 컷 시각 = `Timeline.starts`와 완전 일치.

### 1-3. 렌더러·오디오 연결
- `make_video.Timeline`은 `timeline.json`의 `scenes[].dur_s`·`events`를 받아 쓴다(하드코딩된 `dur`, `0.26/0.86/1.46…` 오프셋을 이벤트 시각으로 교체).
- `audio2.py`는 `timeline.json`에서 `CUTS`·`dur`·`audio_slice`를 읽는다. SFX 배치 규칙: 임팩트는 컷 정확히(0ms), 라이저(whoosh)는 컷 −dur+0.06s에 끝나게, UI 블립은 해당 이벤트 시각 정확히, 드롭 컷 임팩트는 게인 ×1.6. 베드 슬라이스는 `librosa`/`soundfile` 또는 `wave`로 무손실 자르기(리샘플 금지).
- **샘플 정밀도**: 오디오 이벤트 샘플 인덱스 = `round(t*44100)`, 영상 프레임 = `round(t*30)`. 프레임 양자화(±16.7ms)와 별개로 오디오는 샘플 단위 정렬.

### 1-4. 검증 `verify_sync.py`
- `python3 engine/verify_sync.py episodes/ep01/timing.json episodes/ep01/timeline.json out/contest_mag_ep01.mp4`
- 검사: ① 각 컷이 다운비트 ±10ms ② 각 비트 스냅 이벤트가 비트/다운비트 ±10ms ③ mp4에서 오디오를 디코딩해 컷 시점 ±80ms 창에서 onset 강도 피크가 컷과 ±10ms 이내(임팩트 SFX 실측) ④ 프레임 수·fps·길이 일치.
- 결과를 표로 출력하고 `out/timing_report.json`에 저장. 하나라도 실패하면 exit 1 (빌드 스크립트에서 `set -e`로 차단).

### 트랙 1 완료 기준 (DoD)
- `bash engine/build.sh episodes/ep01/data.json` 실행 시 `timing.json`·`timeline.json`이 자동 생성/갱신되고, `verify_sync.py`가 전 항목 PASS(±10ms).
- 임의의 새 베드(`audio/gen_bgm.wav` 교체)를 넣어도 BPM·드롭·컷이 자동으로 다시 계획된다.
- `out/timing_report.json`에 컷별 오차(ms) 표가 남는다.

---

## 트랙 2 — 공모전 실제 포스터·배경 사진 연동

**목표**: 단색 절차적 배경 대신 각 공모전의 **공식 포스터/공고 이미지**를 배경 비주얼로 쓰고, 정지 이미지를 켄번즈 줌·3D 패럴랙스·블러 전환·듀오톤 그레이딩으로 움직이게 만든다. 가독성은 `@ido.economy`식 **하단 다크 그라데이션 스크림 + 좌측 세로 바 + 2줄 헤드라인**으로 보장한다.

### 2-1. 에셋 규칙
```
episodes/<ep>/posters/
├── README.md            # 아래 표 양식(출처·수집일·사용 근거)
├── cover.jpg            # (선택) 표지 배경
├── 01_google-quantum.jpg
├── 02_tapnow-kling.jpg
├── 03_kling-openart.jpg
├── 04_emotion-in-motion.jpg
└── 05_learning-science.jpg
```
- 파일명 = `<rank>_<slug>.jpg|png`, 최소 1200×1200(세로 크롭 여유), 9:16 크롭 기준점은 데이터의 `poster_focus: [x, y]`(0~1, 기본 `[0.5, 0.42]`).
- 출처: 공모전 공식 공고 페이지의 OG 이미지/포스터/주최 측 배포 이미지. `posters/README.md`에 **출처 URL, 수집일, 이미지 설명, 사용 근거(공식 홍보물 인용·보도 목적), 삭제 요청 시 교체** 를 반드시 기록. 저작권 불확실 이미지는 쓰지 않는다(대안: 주최 로고 + 절차적 그래픽 배경).
- 이 환경에는 아직 포스터 파일이 없다 → Claude Cloud 세션에서 공식 페이지를 조사해 내려받고, 못 구한 항목은 **절차적 포스터**(브랜드 팔레트 + 주최명 타이포 + 그리드/글로우) 폴백을 생성해 `poster_fallback: true`로 표시. 파일이 없어도 빌드는 성공해야 한다.
- EP.01의 기존 `posters/README.md`에 5개 항목 슬롯과 출처 표 양식을 미리 만들어 둠.

### 2-2. 새 모듈 `engine/visuals.py`
```python
def cover_crop(img, W, H, focus=(0.5, 0.42), zoom=1.0) -> Image  # 9:16 크롭 + LANCZOS 리사이즈
class KenBurns:      # t∈[0,1] → zoom 1.04→1.16, focus를 사인 곡선으로 미세 이동, ease_in_out_sine
class Parallax3D:    # 레이어(배경 사진 / 중경 그래픽 셰이프·라임 각 마크 / 전경 텍스트)에 depth(0.2/0.5/1.0)별 시차 이동
                     # + 원근감: 레이어별 scale(1+depth*0.04*sin) · 미세 회전(±0.8°) · PIL/numpy affine warp
def duotone(img, shadow=BG, highlight=OFF, mix=0.65) -> Image   # 휘도→2색 램프, mix로 원본과 블렌드
def bottom_scrim(canvas, top_ratio=0.48, max_alpha=0.94, color=BG)  # 하단으로 갈수록 짙어지는 세로 그라데이션
def blur_blend(prev_img, cur_img, e, max_radius=18) -> Image    # 블러 전환: prev는 blur↑+fade out, cur는 blur↓+fade in
def grain_overlay(img, amp=2.4, seed=7) -> Image                # 기존 core 그레인 재사용
```
- 모든 효과는 `t`만의 순수 함수로 유지(결정적, 시드 고정). 성능: 프레임당 목표 ≤45ms(현재 20ms/f → 4프로세스 929프레임 ≈ 40~60s 허용).

### 2-3. 새 템플릿 `EditorialScene` (scenes.py 또는 templates/)
`@ido.economy` 레퍼런스(스타일 가이드 6-1) 구현. 한 화면 구성:
1. 배경: 포스터 풀블리드(켄번즈 + 3D 패럴라克斯), 필요 시 `duotone(img, BG, LIME, 0.35)` 또는 `duotone(img, BG, OFF, 0.25)`로 브랜드 톤 통일(항목별 `duotone` 필드).
2. 하단 스크림: `bottom_scrim(top_ratio=0.46, max_alpha=0.94)` — 헤드라인 영역 휘도 대비 ≥ 4.5:1 보장(합성 후 평균 휘도 검사 함수 `assert_contrast`).
3. 상단 중앙: `SOOSANG.MAG` 워터마크 고정(트랙 3).
4. 하단 좌측 세로 바: x=72, 폭 8px, 높이 = 헤드라인 블록 높이, 색 LIME(긴급은 ORANGE). 바는 마스크 리빌로 아래→위 성장.
5. 바 오른쪽: 1줄 서브 카피(태그·주최, 28~32px Medium, OFF 85%) + 2줄 굵은 헤드라인(88~104px Bold/ExtraBold, OFF, `fit_size`로 936px 안에 맞춤).
6. 우하단/모서리: 순위 칩(`NO.04`) + 상금 카운터(작게, 64~72px Black, LIME) + D-day 배지(긴급 펄스).
7. 안전영역: 하단 200px·우측 120px(IG 릴스 UI)에 핵심 텍스트 금지.

### 2-4. 적용 범위
- `data.json`의 각 item에 `"poster": "posters/04_emotion-in-motion.jpg" | null`, `"poster_focus": [0.5,0.42]`, `"template": "editorial" | "magazine"`, `"duotone": "none"|"lime"|"off"`, `"transition": {...}`.
- EP.01은 `template: "magazine"`(현재 카드)으로 남겨 재현 유지 + `EditorialScene`은 `template: "editorial"`로 선택 가능(2화 기본값). 표지·CTA도 포스터/패럴랙스 배경 옵션 지원(표지 `cover_poster`, `cover_template`).

### 트랙 2 완료 기준 (DoD)
- 포스터가 있는 항목은 배경이 포스터로 렌더되고, 켄번즈·패럴랙스·듀오톤·스크림이 프레임 시퀀스에서 확인됨(stills 3장: 시작/중간/끝).
- 포스터가 없는 항목은 절차적 폴백으로 빌드 성공.
- `posters/README.md`에 모든 이미지 출처가 기록됨. 헤드라인 대비 검사 통과.

---

## 트랙 3 — 더 역동적이고 눈을 끄는 모션그래픽

**목표**: 스크롤을 멈추게 하는 모션 — 스프링/바운스, 마스크 리빌, 키네틱 타이포 스태거, 상금 카운트업, D-day 긴급 펄스, 스무스 모프/와이프 전환, 상단 중앙 워터마크 고정.

### 3-1. `engine/core.py`에 추가할 이징·컴포넌트
- `spring(t, damping=0.55, freq=2.2)` (damped harmonic oscillator, 0→1 오버슈트 포함), `ease_out_back_strong(t, s=2.4)`, `pulse(t, period, lo=1.0, hi=1.07)`.
- `TextReveal`: 문자열을 단어/글자 단위 스프라이트로 분해(캐시), `stagger_ms`(기본 22ms) 간격으로 각 단어가 `y+28px → 0`, `alpha 0→1`, `rot -2°→0`, `spring` 이징으로 등장. `mask=True`면 단어별 클립 마스크로 아래→위 리빌.
- `mask_reveal(draw_fn, box, dir="up"|"left", e)` — 둥근 사각 마스크를 키워 내용을 드러냄(진행바·pill·세로 바·이미지 리빌 공용).
- `number_roll(text_from, text_to, e)`: 상금 카운터용 — 자릿수별 오도미터 롤(곱셈/덧셈 자리수는 고정폭 숫자 스프라이트 캐시, 콤마 유지). 완료 프레임 = `timeline.events.counter_end`(비트 정확히), 완료 순간 `1.0→1.045→1.0` 팝 + 라임 플레어 1프레임.
- `rounded_wipe_mask(progress, corner=48, dir)` / `whip_pan(src_a, src_b, e)`(가로 이동 + 방향 블러 근사: `ImageFilter.GaussianBlur` 는 면적 방향 대신 모션 스트라이프로 근사).

### 3-2. 전환 세트 (`timeline.json`의 `transition`으로 선택, 시작 시각은 비트)
| type | 설명 | 기본 dur |
|---|---|---|
| `slide_up` | 현재 구현(60px 라운드 상단 마스크 + 이전 장면 52% 다크) | 0.46s |
| `wipe_left` | 이전 프레임 위로 다음 장면이 왼→오 라운드 마스크로 쓸어 들어옴 + 8px 라임 엣지 라인 | 0.42s |
| `blur` | `blur_blend` — 이전 블러↑ 페이드아웃, 다음 블러↓ 페이드인 | 0.40s |
| `iris` | 원형/라운드 사각형 확장 마스크(상금 카운터 중심에서) | 0.48s |
- 컷 종류별 권장: 표지→NO.05 `slide_up`, 카드 간 `wipe_left`, 드롭 컷(NO.04) `iris`+임팩트, CTA `blur`(다크→라이트 반전).

### 3-3. 장면별 모션 업그레이드
- **표지**: `TOP 5` 키네틱 스태거(글자별 바운스 인) + 배경 포스터 패럴랙스, 총상금 카운터 완료 비트 팝, `최단 마감 D-3` 칩은 스프링 팝 후 은은한 호흡(2비트 주기).
- **카드(Editorial)**: 포스터 켄번즈 1.04→1.16, 서브카피 → 헤드라인 2줄 마스크 리빌(단어 스태거), 세로 바 성장, 상금 카운터 롤(비트 완료), D-day 배지 스프링 팝 + **긴급이면 1.06배 펄스(2비트 주기)+오렌지 글로우 링**, 포인트 2줄 스태거.
- **CTA**: 스티커 스프링 팝(회전 −6°→0), `'공모전'` 주변 라임 링 펄스, DM 문구 단어 스태거, 워터마크 색 반전.
- **워터마크**: `brand/soosang_profile.png`에서 S 심볼을 알파 추출(또는 코드로 벡터 드로잉)해 26px + `SOOSANG.MAG`(ExtraBold 24, tracking 4) 상단 중앙(y≈150) 고정. 장면 전환 시 1.04배 펄스, 다크 테마 OFF / 라이트 테마 BG. IG 상단 UI와 겹치지 않게 y 140~170 확인.
- 성능 예산: 새 효과 포함 929프레임 렌더 ≤ 90s(4 workers).

### 트랙 3 완료 기준 (DoD)
- 표지·카드·CTA 스틸과 짧은 프리뷰(mp4)에서 스태거·마스크 리빌·카운터 팝·긴급 펄스·워터마크가 모두 확인됨.
- 전환 4종이 `data.json`에서 골라져 실제로 다르게 렌더됨. 렌더 시간 예산 충족.

---

## 트랙 4 — JSON 기반 템플릿 분리 (`episodes/<ep>/data.json`)

**목표**: 데이터만 바꾸면 새 회차가 자동 빌드된다. `scenes.py`의 `ITEMS`, `make_video.py`의 크롬 문구, `make_assets.py`의 라벨·타임코드, `audio2.py`의 컷·오프셋을 모두 JSON에서 읽는다.

### 4-1. 파일 레이아웃
```
episodes/ep01/
├── data.json          # 에피소드 데이터 (신규 — scenes.py ITEMS 이관)
├── timing.json        # 트랙 1 분석 결과
├── timeline.json      # 트랙 1 계획 결과
├── posters/           # 트랙 2 이미지 + README.md (출처 기록)
├── slides/            # 트랙 0 피드 캐러셀 PNG 7장 (01_cover.png ~ 07_cta.png)
├── caption.txt
├── cover_ep1.png
└── preview_grid.png
```
- 빌드: `python3 engine/build.py episodes/ep02/data.json` (또는 `python3 engine/build.py ep02`).
- 산출물: `out/<ep>/video_only.mp4`, `out/<ep>/contest_mag_<ep>.mp4`, `episodes/<ep>/slides/01_cover.png … 07_cta.png`, `episodes/<ep>/cover_<ep>.png`, `preview_grid.png`, `out/<ep>/timing_report.json`.

### 4-2. `data.json` 스키마 (EP.01 값을 전부 이관)
```json
{
  "id": "ep01",
  "ep_label": "EP.01 — 2027.01",
  "brand": "CONTEST MAGAZINE",
  "published_at": "2027-01-01T09:00:00+09:00",
  "kicker": "2027 JANUARY · AI & HACKATHON",
  "cover": {
    "template": "magazine",
    "poster": null,
    "poster_focus": [0.5, 0.42],
    "headline": ["놓치면 아까운", "AI·해커톤"],
    "punch": "TOP 5",
    "total_usd": 252500,
    "total_krw_line": "+ 600만 원",
    "fx_note": "≈ 약 3억 6천만 원 (환율 1,400원 기준) · 5곳 모두 무료",
    "urgent_chip": "최단 마감 D-3",
    "transition": {"type": "slide_up", "dur_s": 0.46}
  },
  "items": [
    {
      "rank": "05",
      "tag": "HACKATHON · SEOUL",
      "host": ["서울대 학습과학연구소", "AI기반교육연구센터"],
      "title": ["학습과학", "해커톤 2027"],
      "prize": {"kind": "krw", "value": 600, "size": 190, "note": "1등 300만 · 2등 200만 · 3등 100만 + 숙식"},
      "deadline": {"label": "접수 마감 · 시각 미표기", "display": "2027.01.04 (월)", "at": "2027-01-04T23:59:00+09:00", "time_known": false},
      "point": ["AI로 '배움의 앱' 만들기 — 무료,", "관악캠퍼스 2박 3일 숙식 제공"],
      "template": "magazine",
      "poster": "posters/05_learning-science.jpg",
      "poster_focus": [0.5, 0.42],
      "duotone": "none",
      "transition": {"type": "wipe_left", "dur_s": 0.42}
    }
  ],
  "cta": {
    "poster": null,
    "kicker": "COMMENT EVENT",
    "lines": ["댓글에", "'공모전'", "남기면", "링크 + 마감 요약을", "DM으로 바로 보내드려요"],
    "notes": ["저장해 두고 마감 전에 다시 보기", "친구에게 공유하면 같이 준비할 수 있어요"],
    "foot": "CONTEST MAGAZINE — EP.01 · 2027.01",
    "transition": {"type": "blur", "dur_s": 0.40}
  },
  "audio": {
    "bed": "audio/gen_bgm.wav",
    "auto_detect": true,
    "bpm": 100.0,
    "bed_start_beat": 5,
    "sections_beats": {"cover": 4, "item": 8, "cta": 8},
    "drop_item_rank": "04",
    "tolerance_ms": 10,
    "urgent_threshold_days": 3
  },
  "caption_file": "caption.txt",
  "slides": {"size": "1080x1350", "auto": true}
}
```
- 규칙: `items`는 **표시 순서(05→01)**, 표시 순서·순위 문자열 그대로 렌더. `prize.kind`는 `usd`(`, ` 콤마 + `$`) / `krw`(`…만 원`). `deadline.at`은 필수(정렬·D-day 계산용, 시각 미표기면 23:59 KST로 두고 `time_known:false`). `caption_file`은 `episodes/<ep>/` 기준.

### 4-3. 로더·검증 `engine/episode.py`
- `load_episode(path) -> Episode` (dataclass): 필드 존재·타입 검증, `deadline.at` 파싱(`zoneinfo.ZoneInfo("Asia/Seoul")`), **D-day 자동 계산**(`published_at` 날짜와 `deadline.at` 날짜의 일수 차이: 0=`D-DAY`, n>0=`D-n`, n≤`urgent_threshold_days`면 `urgent=True`), 기준일 주석 `D-day는 YYYY.MM.DD 기준` 자동 생성, 이미 마감(음수)은 빌드 오류 또는 제외 경고.
- `validate(ep)`: 항목 5개(또는 `max_items` ≤ 5) · 순위 중복 없음 · 제목 2줄 이하 · `fit_size`로 모든 텍스트가 936px 안에 들어가는지 사전 검사 · poster 경로 존재 시 해상도 ≥ 1000px 확인(없으면 폴백 + 경고).
- 렌더러(`scenes.py`/`templates/*`, `make_video.py`, `make_assets.py`, `audio2.py`)는 `Episode` 객체만 받는다. `scenes.py`의 하드코딩 `ITEMS`와 `"EP.01 — 2027.01"`, `"D-day는 2027.01.01 기준"`, `252500`, `+ 600만 원`은 제거(또는 샘플 데이터로만 남김).

### 4-4. 마이그레이션 체크리스트 (EP.01 동치성)
1. `episodes/ep01/data.json` 작성(위 ITEMS 값 그대로 + `caption.txt`는 그대로).
2. `scenes.py`의 Cover/Item/CTA의 하드코딩 문자열·숫자·`dur`·이벤트 오프셋을 `Episode`/`timeline.json` 참조로 교체.
3. `Chrome`의 `EP.01 — 2027.01` → `ep.ep_label`, `CONTEST MAGAZINE` → `ep.brand`.
4. `make_assets.py`의 `EP_DIR`, 그리드 셀(타임코드·라벨 6개)을 `timeline.json` + `ep`에서 생성(라벨은 `ep_label`·각 item의 `rank`/`title`/`dday`).
5. `audio2.py`의 `DUR`/`CUTS`/`OFFSET`/`DROP_CUT` → `timeline.json`에서 읽기.
6. 새 회차 테스트: `episodes/ep02/data.json`을 복사해 문구만 바꿔 `python3 engine/build.py ep02 --stills 1.2 4.7`가 동작하는지 확인(샘플 데이터는 커밋 전 삭제 또는 `docs/sample_ep02.json`) — **릴스와 슬라이드 7장이 함께 생성되는지** 확인.
7. EP.01 최종 프레임이 기존과 시각적으로 동일(전환·이징 변경이 없는 범위에서 해시 또는 육안 비교).

### 트랙 4 완료 기준 (DoD)
- `episodes/ep01/data.json`만으로 EP.01이 빌드되고, JSON의 문구·수치·deadline을 바꾸면 렌더 결과가 따라 바뀐다.
- 하드코딩된 에피소드 상수(문구·날짜·금액·컷·D-day)가 엔진 코드에 남아 있지 않다.
- `python3 engine/build.py <data.json> --stills ...`가 검증 실패 시 명확한 한국어 메시지로 exit 1.

---

## 마일스톤

| 마일스톤 | 내용 | 선행 | 산출물 |
|---|---|---|---|
| M0 (트랙 0 + 4) | `engine/episode.py` 로더 + `episodes/ep01/data.json` + `engine/build.py` CLI 골격 — **mp4 + 슬라이드 7장 동시 생성**으로 EP.01 동등 재현(기존 `slides.py` 흡수) | — | JSON 1개 → 릴스 mp4 + 4:5 슬라이드 7장 |
| M1 (트랙 1) | `timing.py`(librosa+폴백) · `verify_sync.py` · `timeline.json` 연동 · 컷/이벤트 비트 스냅 | M0 | ±10ms PASS 리포트 |
| M2 (트랙 3) | 이징·TextReveal·카운터 롤·긴급 펄스·전환 4종·워터마크 (릴스+슬라이드 공통 템플릿) | M0, M1(이벤트 시각) | 모션 업그레이드 프리뷰 |
| M3 (트랙 2) | `visuals.py` · `EditorialScene` · 포스터 수집/폴백 · 스크림·대비 검사 (릴스+슬라이드 양쪽) | M0, M2 | 포스터+패럴랙스 렌더 |
| M4 (마감) | 전체 빌드·검증·문서 갱신(`CLAUDE.md`·`style_guide.md`·README·roadmap 체크)·최종 mp4·슬라이드 7장 | M0~M3 | 릴리스 후보 영상 + 슬라이드 + 리포트 |

의존성 메모: 트랙 3의 모션이 트랙 1이 만든 `timeline.events` 시각을 쓰므로 **M0 → M1 → M2 → M3** 순서를 권장(다만 M2/M3의 비주얼 함수는 병렬 개발 가능).

## 공통 검증 명령

```bash
pip install librosa soundfile            # 트랙 1 (없으면 flux 폴백)
python3 engine/timing.py analyze audio/gen_bgm.wav --out episodes/ep01/timing.json
python3 engine/build.py episodes/ep01/data.json                       # 전체 빌드(릴스 mp4 + 슬라이드 7 PNG) + 자동 검증
python3 engine/build.py episodes/ep01/data.json --slide-size 1080x1440 # 4:6 슬라이드 변형
python3 engine/verify_sync.py episodes/ep01/timing.json episodes/ep01/timeline.json out/ep01/contest_mag_ep01.mp4
python3 engine/build.py episodes/ep01/data.json --stills 1.2 4.7 9.5 14.2 24.6 29.5   # QA 스틸
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact out/ep01/contest_mag_ep01.mp4
ls episodes/ep01/slides/    # 01_cover.png 02_no05.png 03_no04.png 04_no03.png 05_no02.png 06_no01.png 07_cta.png
```

## 작업 규약 (Claude Code용)

- 마일스톤마다 커밋(`feat(timing): …`, `feat(motion): …`, `feat(visuals): …`, `refactor(data): …`, `docs: …`). 큰 변경은 브랜치 `v2/<track>` 후 PR.
- 산출물(`*.mp4`, `*.wav`, `out/`, `frames/`)·비밀값·개인정보는 커밋 금지. 포스터 이미지는 출처가 기록된 것만, 용량은 항목당 1MB 이하로 정규화(jpg q85, 장변 1600px).
- 시각 변경은 반드시 `stills` 프레임과 **슬라이드 7장 PNG**를 Read로 열어 확인하고, 무엇을 바꿨는지 커밋 메시지·PR 본문에 요약.
- `brand/style_guide.md`의 팔레트·Pretendard·안전영역 규칙 준수. 새 디자인 규칙이 생기면 `style_guide.md`도 함께 수정.
- 인스타그램 게시·계정 조작은 하지 않는다(영상·표지·캡션 파일 생성까지만).
- 막히면(예: 외부 네트워크로 포스터 다운로드 불가) 추정으로 채우지 말고 폴백 + `TODO` 표시를 남기고 보고.
