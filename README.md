# 수상각 (SOOSANG.MAG) — 공모전·해커톤 매거진 릴스 템플릿

인스타그램 매거진 계정 **수상각 (`@soosang.mag`)** 의 9:16 릴스/카드뉴스를 코드로 렌더링하는 파이프라인입니다.
표지 → 공모전·해커톤 카드 5장(순위 05 → 01) → 댓글 CTA, 1080×1920 · 30fps · 약 31초, Pretendard 전용, 100 BPM 비트 싱크 사운드트랙.

**듀얼 포맷**: 같은 에피소드를 ① 릴스 mp4(1080×1920)와 ② 피드 캐러셀 게시물용 개별 PNG 7장(1080×1350, 4:5)으로 낼 수 있습니다. (v2 목표: `episodes/<ep>/data.json` 하나로 두 세트를 동시에 빌드 — `docs/roadmap.md`)

- 현재 구현: **EP.01 — 2027년 1월, 놓치면 아까운 AI·해커톤 TOP 5** (`episodes/ep01/`, 슬라이드 7장 `episodes/ep01/slides/` 포함)
- 처음 열었다면 **`CLAUDE.md`** (아키텍처·불변식·개선 과제) → **`brand/style_guide.md`** (디자인 시스템) → **`docs/roadmap.md`** (v2 고도화 명세) 순서로 읽으세요.

## 폴더 구조

```
soosang-mag/
├── CLAUDE.md                 # Claude Code용 아키텍처 가이드 + 개선 과제 + v2 요약
├── CLAUDE_CLOUD_PROMPT.md    # Claude Code Cloud 세션에 붙여넣는 v2 고도화 실행 프롬프트
├── README.md
├── .gitignore                # *.mp4, *.wav, *.mp3, frames/, out/, __pycache__, .env ...
├── docs/
│   └── roadmap.md            # v2 상세 명세: 듀얼 포맷(릴스+캐러셀), 타이밍엔진±10ms, 포스터 패럴랙스, 모션, JSON 분리
├── brand/
│   ├── soosang_profile.png   # @soosang.mag 프로필 로고 (1024×1024, 다크 차콜 + 흰 S + 라임 각)
│   └── style_guide.md        # 팔레트·타이포·레이아웃·톤, @ido.economy / @daebuk._.e 레퍼런스 메모, 계정 바이오·콘셉트
├── engine/                   # 모션그래픽·오디오·렌더 스크립트 전체
│   ├── core.py               # 팔레트, Pretendard 로더, 이징, 텍스트 스프라이트, 절차적 배경/글로우
│   ├── scenes.py             # EP.01 데이터(ITEMS) + CoverScene / ItemScene / CTAScene (릴스 1080×1920)
│   ├── make_video.py         # 공통 크롬(헤더·7분할 진행바), Timeline, stills/video 렌더 → ffmpeg libx264
│   ├── slides.py             # 피드 캐러셀 슬라이드 7장 (1080×1350, 4:5) → episodes/ep01/slides/
│   ├── audio.py              # 100 BPM 자체 합성 BGM(대체용) + 재사용 SFX 생성기(whoosh/impact/blip)
│   ├── audio2.py             # EP.01 최종 사운드트랙: AI 베드를 비트 그리드에 잘라 컷·SFX 정렬 → audio/bgm_final.wav
│   ├── make_assets.py        # 표지 cover_ep1.png + 6컷 미리보기 preview_grid.png 생성
│   └── build_ep01.sh         # EP.01 원샷 빌드
├── fonts/                    # Pretendard OTF 9웨이트 (SIL OFL 1.1)
├── episodes/
│   └── ep01/
│       ├── caption.txt       # 인스타 캡션 + 해시태그 원문
│       ├── cover_ep1.png     # 릴스 표지 (1080×1920)
│       ├── preview_grid.png  # 릴스 주요 6컷 미리보기 (1204×1694)
│       ├── slides/           # 피드 캐러셀용 장별 PNG 7장 (1080×1350, 4:5)
│       │   ├── 01_cover.png
│       │   ├── 02_no05.png … 06_no01.png
│       │   └── 07_cta.png
│       └── posters/README.md # v2 포스터 슬롯·출처 표 양식 (공식 포스터 수집 전)
├── audio/                    # 로컬 전용 (gitignore) — audio/README.md 참고
└── out/, frames/             # 빌드 산출물 (gitignore)
```

## 실행 방법

**준비물**: `python3` 3.10+, `pip install pillow numpy scipy`, `ffmpeg`(PATH), Pretendard OTF는 `fonts/`에 포함되어 있음.

```bash
# 1) 스틸 미리보기 — 원하는 시각(초)을 나열
python3 engine/make_video.py stills 0.40 1.20 4.70 9.50 24.60 29.50
#    -> frames/t_00.40.png ... (1080×1920)

# 2) 전체 빌드 (영상 → 오디오 → 먹싱 → 표지/미리보기)
bash engine/build_ep01.sh
#    -> out/contest_mag_ep1.mp4 (최종), out/video_only.mp4, audio/bgm_final.wav,
#       episodes/ep01/cover_ep1.png, episodes/ep01/preview_grid.png

# 3) 피드 캐러셀 슬라이드 7장 (1080×1350, 4:5)
python3 engine/slides.py
#    -> episodes/ep01/slides/01_cover.png, 02_no05.png … 06_no01.png, 07_cta.png
```

> v2에서 `engine/build.py episodes/ep01/data.json` 하나로 릴스 mp4와 슬라이드 PNG 세트가 함께 빌드되도록 통합됩니다(`docs/roadmap.md` 트랙 0).

**오디오 베드 준비**: `audio2.py`는 AI 음악 도구로 만든 인스트루멘탈 베드 `audio/gen_bgm.wav`(44.1kHz 16-bit stereo)를 3.266초부터 잘라 씁니다. 베드는 용량·저작권 관리상 git에 넣지 않으므로 로컬에 직접 둡니다(`audio/README.md`). 베드 없이 임시로 보고 싶으면 `python3 engine/audio.py`로 자체 합성 트랙(`audio/bgm.wav`, 32.4s)을 만들어 먹싱하면 됩니다(비트 정렬은 안 됨).

**수동 단계별 실행**

```bash
python3 engine/make_video.py video out/video_only.mp4
python3 engine/audio2.py
ffmpeg -y -i out/video_only.mp4 -i audio/bgm_final.wav -c:v copy -c:a aac -b:a 200k -ar 44100 -shortest -movflags +faststart out/contest_mag_ep1.mp4
python3 engine/make_assets.py
```

## EP.01 요약

| 항목 | 값 |
|---|---|
| 규격 | 1080×1920 · 30fps · 929 frames · 30.97s · H.264 High + AAC 44.1k stereo |
| 구성 | Cover 2.4s + NO.05~01 각 4.8s + CTA 4.56s (7장면) |
| 컷 타임 | 2.4 / 7.2 / 12.0 / 16.8 / 21.6 / 26.4 s — 100 BPM 다운비트, 드롭 컷 7.2s, 아웃트로 26.4s |
| 수록 | ⑤ 학습과학 해커톤(D-3, 600만 원) → ④ Emotion in Motion(1/11, $14,500) → ③ KlingAI×OpenArt(1/15, $28,000) → ② TapNow×Kling(1/16, $60,000) → ① Google Quantum AI(1/14, $150,000) |
| 총상금 표기 | `$252,500 + 600만 원` ≈ 약 3억 6천만 원 (환율 1,400원 기준) · 5곳 모두 무료 |
| CTA | 댓글에 `공모전` → 5곳 링크 + 마감 요약 DM |
| 캡션 | `episodes/ep01/caption.txt` |
| 캐러셀 | `episodes/ep01/slides/01_cover.png` ~ `07_cta.png` (1080×1350, 7장 — 릴스와 같은 장면 순서: 표지 → NO.05~01 → CTA) |

## 에피소드 제작 체크리스트

1. **소재 수집** — 공모전·해커톤 후보를 모으고, 공식 페이지에서 상금·마감(날짜·시각 KST)·참가 자격·팀 규모를 직접 확인한다. 시각이 없으면 "시각 미표기"로 적는다.
2. **선정·순위** — 마감 임박·상금·접근성을 기준으로 5건을 고르고 05→01 순으로 배열. 총상금은 USD/KRW 합계와 환율 기준일을 명시, 비현금 혜택(포인트·보드·숙식)은 합계에서 제외하고 별도 표기.
3. **데이터 입력** — `engine/scenes.py`의 `ITEMS`(현재) 또는 `episodes/epNN/episode.json`(개선 ③ 이후)에 값을 채운다. D-day·긴급 여부·`EP.xx — YYYY.MM` 문구·기준일 주석 확인.
4. **카피 검수** — `brand/style_guide.md`의 톤 규칙(사실 위주, 과장 금지, 면책 문구)에 맞게 제목·포인트 2줄·캡션을 다듬는다.
5. **스틸 QA** — `python3 engine/make_video.py stills 1.20 4.70 9.50 14.20 24.60 29.50`로 표지·카드·CTA를 눈으로 확인(넘침·겹침·오타).
6. **오디오** — 새 회차 컷 타임에 맞춰 베드 오프셋/컷/BPM을 맞추고 `audio2.py` 실행. 컷과 다운비트가 맞는지 확인.
7. **최종 빌드** — `bash engine/build_ep01.sh` → `ffprobe`로 30.967s·1080×1920·30fps·h264+aac 확인 → 표지·미리보기 그리드 확인.
8. **캐러셀 슬라이드** — `python3 engine/slides.py` → `episodes/ep01/slides/` 7장 확인(1080×1350, 잘림·겹침·오타). 피드 게시용은 이 PNG 세트를 장 순서대로 업로드.
9. **캡션 작성** — `episodes/ep01/caption.txt` 형식(훅 첫 줄 → 5건 요약 → 총상금 → 공식 페이지 확인 안내 → 댓글 `공모전` CTA → 저장·공유 → 해시태그).
10. **게시** — 릴스는 `@soosang.mag`에 영상 업로드(표지 선택) / 피드 캐러셀은 슬라이드 7장 업로드 + 같은 캡션. 게시 후 계정 작업 도구에서 결과 확인.
11. **아카이브** — `episodes/epNN/`에 `caption.txt`·표지·미리보기 그리드·`slides/`를 커밋(mp4/wav는 제외). 다음 회차 개선 사항은 `docs/roadmap.md`/`CLAUDE.md` 5번에 추가.

## 라이선스·출처

- 폰트: Pretendard — SIL Open Font License 1.1 (https://github.com/orioncactus/pretendard)
- 배경·모션·SFX: 전부 코드로 절차적 생성(외부 샘플 없음). AI 음악 베드는 별도 생성 파일(비추적).
- 공모전 정보·상금·마감은 주최 측 사정으로 바뀔 수 있으므로 게시 전 공식 페이지에서 최종 확인하세요.

## v2 고도화 (예정)

`docs/roadmap.md` 참고: ① 듀얼 포맷 통합(`data.json` → 릴스 mp4 + 캐러셀 PNG 7장, 1080×1440 옵션) ② 타이밍 엔진(비트·드롭 자동 검출, 컷·자막·카운터 ±10ms) ③ 공모전 공식 포스터 배경 + 켄번즈/패럴랙스/듀오톤/스크림 ④ 스프링·마스크 리빌·키네틱 타이포·긴급 펄스·다중 전환·상단 중앙 워터마크 ⑤ JSON 템플릿 분리·D-day 자동 계산. 실행 프롬프트는 `CLAUDE_CLOUD_PROMPT.md`.
