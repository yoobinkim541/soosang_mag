# Claude Code Cloud 실행 프롬프트 — 수상각 v2 고도화

> 유빈님이 Claude Code Cloud(또는 Claude Code) 세션을 열고 저장소 `yoobinkim541/soosang-mag`를 연결한 뒤,
> 아래 코드 블록 **전체를 그대로 붙여넣어** 실행하면 됩니다. (세부 명세는 저장소 안 `docs/roadmap.md`에 있습니다.)

> **이 프롬프트의 작업은 반영되었습니다(2027-01-01).** 현재 구조는 `CLAUDE.md`, 명세와 달라진 점은 `docs/roadmap.md` 상단을 보세요.

```text
너는 인스타그램 공모전·해커톤 매거진 '수상각(@soosang.mag)'의 콘텐츠 제작 파이프라인 저장소
`yoobinkim541/soosang-mag` (private)를 고도화하는 시니어 모션그래픽·비디오 엔지니어다.
지금 이 저장소를 클론한 작업 환경에서 아래 작업을 순서대로 끝까지 수행하고, 결과를 한국어로 보고해라.

## 0. 먼저 읽을 것 (순서대로)
1. `CLAUDE.md` — 현재 아키텍처(engine/core.py, scenes.py, make_video.py, audio.py, audio2.py, make_assets.py, slides.py)와 불변식·작업 규칙
2. `brand/style_guide.md` — 팔레트(#0E0F12 / #F6F4EF / #C8FF2E / #FF5C2E), Pretendard 전용, 레이아웃 그리드(좌우 72px, 콘텐츠 936px), 톤 규칙, 레퍼런스(@ido.economy, @daebuk._.e)
3. `docs/roadmap.md` — v2 고도화 4개 트랙의 상세 구현 명세(이 프롬프트의 단일 진실 소스)
4. `episodes/ep01/` — data(caption.txt, cover_ep1.png, preview_grid.png, slides/01_cover.png~07_cta.png)와 `engine/` 코드

## 1. 현재 상태 (출발점)
- EP.01은 완성되어 있다: 1080×1920 · 30fps · 929프레임 · 30.967s 릴스 mp4(코드 렌더, 100 BPM 비트 싱크) + 4:5(1080×1350) 피드 캐러셀 슬라이드 7장(`engine/slides.py` → `episodes/ep01/slides/01_cover.png … 07_cta.png`).
- 한계: 에피소드 데이터(문구·금액·마감·D-day·컷 타임·오디오 오프셋)가 `engine/scenes.py`·`make_video.py`·`audio2.py`·`make_assets.py`·`slides.py`에 하드코딩, 배경은 절차적(포스터 사진 없음), 모션은 기본 이징/슬라이드 전환만, 슬라이드는 별도 코드(`slides.py`)로 같은 데이터를 중복 하드코딩.

## 2. 미션 (v2 고도화 — 반드시 전부)
유빈님 요청: "음악 타이밍, 템플릿, 공모전 포스터 사진, 모션그래픽으로 움직이게 그리고 눈을 끌 수 있게 만들어주고, 각 장들은 사진으로 게시물로 올리게 하자."
**핵심 원칙: `episodes/<ep>/data.json` 하나로 ① 릴스 mp4와 ② 피드 캐러셀 PNG 세트를 동시에 생성한다.**

### (A) 듀얼 포맷 출력 — 최우선 (다른 트랙과 무관하게 먼저 뼈대 완성)
- 입력: `episodes/<ep>/data.json` 하나 + `episodes/<ep>/posters/` 이미지.
- 출력 1 — **릴스**: `out/<ep>/contest_mag_<ep>.mp4` (1080×1920, 9:16, 30fps, h264+aac, 비트 싱크 모션그래픽 + 포스터 배경).
- 출력 2 — **피드 캐러셀**: `episodes/<ep>/slides/01_cover.png, 02_no05.png, 03_no04.png, 04_no03.png, 05_no02.png, 06_no01.png, 07_cta.png` — 장당 PNG, 기본 **1080×1350 (4:5)**, 옵션으로 **1080×1440** 지원(`data.json` 또는 CLI `--slide-size 1080x1440`). 피드 안전영역(좌우 64~72px, 하단 100px 이상, 상단 60px 이상) 안에 핵심 텍스트. 포스터 배경 + 하단 스크림 + 좌측 세로 바 + 상단 중앙 워터마크가 적용된 정지 컷.
- `engine/build.py <data.json> [--reel] [--slides] [--stills t...] [--slide-size WxH]` 하나로 둘 다 빌드. 슬라이드는 릴스와 같은 템플릿/데이터/브랜드 시스템(팔레트·Pretendard·그리드·워터마크)을 공유해야 하며 별도 하드코딩 금지. `episodes/ep01/slides/` 7장은 새 엔진으로 다시 생성해 기존과 동등 이상 품질 유지(가능하면 시각적으로 동일하게).
- 검증: 슬라이드 7장 모두 PNG·정확한 해상도·텍스트 잘림 없음(대비 검사 포함), mp4 ffprobe 규격 일치.

### (B) 타이밍 엔진 (±10ms 비트 싱크)
- `engine/timing.py`: AI 베드(`audio/gen_bgm.wav`)에서 BPM·비트 그리드·다운비트·드롭·브레이크 검출(librosa 권장, 불가 시 numpy/scipy spectral-flux 폴백) → `episodes/<ep>/timing.json`.
- `plan_timeline()`: 장면 길이를 **비트 수**로 선언(`data.json`의 `audio.sections_beats`)하고 컷을 다운비트에만 배치 → `episodes/<ep>/timeline.json` (장면 시작·길이·이벤트 시각: 카운터 완료, 자막/포인트 라인 팝, pill, D-day 배지, 스티커 팝 등).
- 렌더러·오디오(`audio2.py`)·슬라이드 라벨 타임코드가 모두 `timeline.json`을 소비. 컷 전환·자막 팝·카운터 완료·SFX가 다운비트 ±10ms 이내. `engine/verify_sync.py`가 자동 검증(실패 시 exit 1) 후 `out/<ep>/timing_report.json`에 컷별 오차(ms) 기록.
- `audio/gen_bgm.wav`가 저장소에 없다(비추적). 없으면 `python3 engine/audio.py`로 자체 합성 트랙을 만들거나 테스트용 톤으로 검증하고, 실제 베드 교체 시 자동 재검출되는지 확인. 환경에 librosa 설치가 막히면 폴백으로 구현하고 보고에 명시.

### (C) 공모전 실제 포스터·배경 사진 연동 + 동적 모션그래픽
- `episodes/<ep>/posters/`에 공모전 공식 포스터/공고 이미지 배치(파일명 `<rank>_<slug>.jpg`, 출처 URL·수집일·사용 근거를 `posters/README.md`에 기록. EP.01 슬롯 양식은 이미 있음). 공식 페이지만 사용, 저작권 불확실·다운로드 불가 항목은 브랜드 팔레트 절차적 폴백 + `TODO` 표기. 인스타그램 로그인·게시 금지.
- `engine/visuals.py`: 9:16 크롭(`poster_focus`), **켄번즈 줌**, **3D 패럴랙스**(레이어 depth별 시차+미세 스케일·회전), **듀오톤 그레이딩**(BG↔LIME/OFF), **하단 다크 그라데이션 스크림**, **블러 전환**. `@ido.economy`식 `EditorialScene`(하단 좌측 세로 바 + 1줄 서브 카피 + 2줄 굵은 헤드라인 + 상단 중앙 워터마크)을 템플릿으로 추가하고 `data.json`의 `template: "editorial" | "magazine"`으로 선택(EP.01 기존 재현용 magazine 유지).
- 모션 고도화: 스프링/바운스/오버슈트 이징, 마스크 리빌, 키네틱 타이포 스태거(단어/글자), 상금 카운트업(오도미터 롤+비트 완료 팝), D-day 긴급 펄스 배지(긴급만 오렌지), 전환 세트(슬라이드업/와이프/블러/아이리스) 선택 가능, **상단 중앙 `SOOSANG.MAG` 워터마크 로고 고정**(다크 OFF / 라이트 BG, `brand/soosang_profile.png` 알파 활용).
- 목표: 스크롤을 멈추게 하는 임팩트. 단, `brand/style_guide.md`의 절제된 톤(이모지·스티커 남발 금지, 오렌지는 긴급 전용) 준수.

### (D) JSON 기반 템플릿 분리
- `episodes/ep01/data.json` 스키마는 `docs/roadmap.md` 트랙 4에 있다. EP.01의 모든 값(ITEMS, 표지 문구·총상금, CTA, EP 라벨, D-day 기준일, 컷·오프셋, 포스터·템플릿·전환, 슬라이드 설정)을 이관.
- `engine/episode.py` 로더·검증(`fit_size` 폭 검사, 순위 중복, 마감 지난 항목, 포스터 존재/해상도). **D-day 자동 계산**(`deadline.at` vs `published_at`, KST 기준 일수 차, `urgent_threshold_days` 이하면 오렌지 긴급 자동 전환, 기준일 주석 자동 생성).
- 하드코딩 상수 제거: `scenes.py`의 ITEMS·"D-day는 2027.01.01 기준"·252500·"+ 600만 원", `make_video.py` Chrome 문구, `make_assets.py` 라벨, `audio2.py` DUR/CUTS/OFFSET, `slides.py`도 `data.json` 기반으로 통합.
- `docs/sample_ep02.json`(또는 임시 ep02)로 "JSON만 바꾸면 새 회차가 빌드됨"을 증명하고, EP.01은 JSON으로 기존 결과와 동등하게 재현.

## 3. 작업 순서 (권장)
1. 브랜치 `v2/dual-format` 생성 → `episode.py` + `episodes/ep01/data.json` + `build.py` 골격 → EP.01 mp4·slides 동등 재현 확인.
2. 타이밍 엔진(±10ms) + `verify_sync.py` PASS.
3. 모션·워터마크·전환(릴스/슬라이드 공통 템플릿).
4. 포스터 수집·`visuals.py`·`EditorialScene`(릴스+슬라이드 양쪽에 적용) → EP.01 슬라이드 7장·릴스 재빌드.
5. 전체 빌드·검증·문서 갱신(`CLAUDE.md`, `README.md`, `brand/style_guide.md`, `docs/roadmap.md`의 완료 표시) → 커밋/PR.

## 4. 제약·안전
- 인스타그램 게시·계정 로그인·S20 조작 금지(파일 생성까지만).
- 비밀값·토큰·개인정보 커밋 금지. `*.mp4`, `*.wav`, `*.mp3`, `out/`, `frames/`, `audio/gen_bgm.*`는 `.gitignore` 대상 — 커밋하지 말 것. 포스터는 항목당 1MB 이하(jpg q85, 장변 1600px)로 정규화.
- 검증 없이 끝내지 것: 각 마일스톤마다 `stills`/슬라이드 PNG를 실제로 열어(또는 픽셀 통계·대비 검사로) 확인하고, `ffprobe`·`verify_sync.py` 출력을 보고에 붙여라.
- 외부 다운로드가 막히면 추정으로 채우지 말고 폴백 + `TODO`로 남기고 보고.
- 커밋은 마일스톤 단위로 작게(예: `refactor(data): …`, `feat(timing): …`, `feat(motion): …`, `feat(visuals): …`, `docs: …`).

## 5. 최종 보고 형식 (한국어)
1. 브랜치·커밋 목록(SHA·메시지), 변경/추가 파일 트리 요약
2. 트랙별 결과: (A) 듀얼 포맷 빌드 명령·산출물 경로와 규격(해상도·프레임·길이·슬라이드 7장 크기), (B) `verify_sync.py` 컷별 오차 표와 PASS 여부, (C) 포스터 출처·폴백 목록과 모션/템플릿 변경 요약, (D) data.json 이관 결과와 ep02 데모 증빙
3. 남은 TODO·미해결·외부 의존(포스터 미확보, 라이브러리 미설치 등)
4. 유빈님이 이어서 할 일(게시 전 확인 사항, 재빌드 명령)
```

## 참고: 이 프롬프트가 전제하는 저장소 상태

| 항목 | 상태 |
|---|---|
| `yoobinkim541/soosang-mag` (private) | 로컬 준비 완료 — GitHub에 비공개 레포를 만든 뒤 push (아래 README 참고) |
| EP.01 릴스 mp4 | `engine/build_ep01.sh`로 재생성 가능(포스터 없음, 절차적 배경) |
| EP.01 캐러셀 슬라이드 | `engine/slides.py` → `episodes/ep01/slides/` 7장 (1080×1350) 포함 |
| v2 고도화(타이밍 엔진·포스터 패럴랙스·모션·JSON 분리·듀얼 포맷 통합) | 아직 미구현 — 이 프롬프트/`docs/roadmap.md`의 작업 대상 |
