# 수상각 (SOOSANG.MAG) — 공모전·해커톤 매거진 릴스 템플릿

인스타그램 매거진 계정 **수상각 (`@soosang.mag`)** 의 9:16 릴스/카드뉴스를 코드로 렌더링하는 파이프라인입니다.
`episodes/<ep>/data.json` 하나로 **릴스 mp4(1080×1920)** 와 **피드 캐러셀 PNG(1080×1350)** 를 함께 만듭니다.

- 현재 회차: **EP.01 — 2027년 1월에 신청할 AI·로봇 공모전 5개** (`episodes/ep01/`)
- 구조·불변식은 **`CLAUDE.md`**, 디자인 규칙은 **`brand/style_guide.md`** 를 보세요.

## 실행

준비물: `python3` 3.10+, `pip install pillow numpy scipy`(선택 `librosa`), `ffmpeg`.

```bash
python3 engine/build.py ep01                         # 릴스 + 슬라이드 7장 + 표지/미리보기 + 싱크 검증
python3 engine/build.py ep01 --stills 1.9 6.2 11     # 릴스 스틸만 -> frames/ep01/
python3 engine/build.py ep01 --slides --slide-size 1080x1440
```

| 산출물 | 위치 |
|---|---|
| 릴스 | `out/ep01/contest_mag_ep01.mp4` |
| 캐러셀 | `episodes/ep01/slides/01_cover.png` … `07_cta.png` |
| 표지·미리보기 | `episodes/ep01/cover_ep01.png`, `preview_grid.png` |
| 싱크 리포트 | `out/ep01/timing_report.json` |

**음악**: `audio/gen_bgm.wav`(44.1kHz WAV)를 넣으면 BPM·비트·드롭을 검출해 컷을 다시 맞춥니다. 없으면 자체 합성 베드를 씁니다.
**포스터**: `episodes/<ep>/posters/`에 순위 번호로 시작하는 이름(`04.jpg`, `04_이름.png`)으로 넣으면 그 순위 카드에 자동으로 들어갑니다. 가로·세로 모두 되고(세로는 잘리지 않고 전체가 보입니다), 긴 변 1000px 이상이어야 합니다. 없으면 같은 자리에 강조색 판을 깔고 제목을 크게 넣습니다. 넣을 자리를 미리 보려면 `python3 engine/build.py <ep> --guide`(결과는 `out/<ep>/guide/`, 게시용 아님).

![가로 포스터 / 세로 포스터 / 포스터 없음 / 넣을 자리 안내](docs/poster_states.png)

## 매일 올리기

그날 올라온 공모전을 1~5개 소개한다. **폴더 이름이 게시일**이고, `data.json`에는 공모전만 적는다.

```bash
./automation/run_daily.sh 2027-01-02        # 선별 → 포스터 → 빌드 → 산출물 점검 (한 줄)
```

`automation/`의 일간 파이프라인이 수집 저장소(`NL-Hackerton/Hackertons`)와 노션 트래커 요약에서 후보를 골라 `data.json`·`dm_template.txt`·`selection_report.json`을 만들고, 공식 페이지의 대표 이미지를 `posters/`에 받은 뒤 빌드까지 돌린다. 요일별 편성(월수금 TOP 5 · 화목 딥다이브 · 토 테마 · 일 주간 마감)과 제외·중복 규칙은 [automation/README.md](automation/README.md) 참고.

손으로 만들 때는:

```bash
mkdir -p episodes/2027-01-02/posters && cp docs/sample_daily.json episodes/2027-01-02/data.json
python3 engine/build.py 2027-01-02
```

- 적는 것: `title`, `sub`, `prize`, `deadline`, `url`(캡션과 DM에 들어감). 포스터는 적은 순서대로 `posters/01.jpg`, `02.jpg`.
- 상금이 없으면 `"prize": {"kind": "text", "value": "인턴십 기회"}`. 마감 시각을 모르면 `"at": "2027-01-20"`처럼 날짜만 적는다.
- 자동: 표지("오늘 올라온 공모전 3"과 날짜), D-day, 총상금, 캡션 초안 `caption.txt`, 댓글 DM 문구 `dm_template.txt`. 이미 있는 파일은 덮어쓰지 않는다.
- 전에 소개한 공모전(제목 또는 `url`이 같음)이면 경고한다.
- 날짜 폴더의 PNG와 타이밍 파일은 커밋하지 않는다. `data.json`, `posters/`, `caption.txt`, `dm_template.txt`, `selection_report.json`만 남긴다.

순위를 매기는 특집(TOP 5)은 아래처럼 만든다.

## 새 회차 만들기

```bash
mkdir -p episodes/ep02/posters && cp docs/sample_ep02.json episodes/ep02/data.json
python3 engine/build.py ep02
```

`data.json`에는 **내용만** 쓴다. 항목은 1~5개, 아래 순위부터 1위 순으로 적는다.

| 직접 쓰는 것 | 자동으로 정해지는 것 |
|---|---|
| `id`, `ep_label`, `published_at`, `kicker` | D-day, 마감 임박(3일 이내) 오렌지 강조 |
| `cover.headline`(1~2줄), `cover.punch`(라임색 마지막 줄) | 총상금과 그 아래 문구(달러·원화·혼합) |
| `items[]`: `rank`, `title`(1~2줄), `sub`, `prize`(`krw`는 만 원 단위), `deadline` | 글자 크기, 포스터 유무에 따른 구도, 전환 |
| 포스터 파일(선택): `posters/순위.jpg` | 마지막 장 문구, 비트·컷·효과음 |

- 포스터 파일이 있어도 쓰지 않으려면 그 항목에 `"poster": null`, 다른 이름을 쓰려면 `"poster": "posters/파일명.jpg"`를 적는다. 표지 사진은 `posters/cover.jpg`.
- 마감 시각이 공고에 없으면 `deadline`에 `"time_known": false`를 넣는다("시각 미표기"로 표시).
- 기본값은 `engine/episode.py`의 `AUDIO`·`CTA`에 있다. 회차에서 바꾸려면 `data.json`에 `audio`, `cta`, `cover.foot`, `transition`, `urgent_threshold_days`, `slides.size` 중 필요한 것만 적는다.
- 템플릿 자체(레이아웃·색·글자 크기)를 고쳤으면 `python3 engine/check_template.py`로 점검한다.

## 에피소드 제작 체크리스트

1. **소재 수집** — 공모전·해커톤 후보를 모으고, 공식 페이지에서 상금·마감(날짜·시각 KST)·참가 자격·팀 규모를 직접 확인한다. 시각이 없으면 "시각 미표기"로 적는다.
2. **선정·순위** — 마감 임박·상금·접근성을 기준으로 5건을 고르고 05→01 순으로 배열. 총상금은 USD/KRW 합계와 환율 기준일을 명시, 비현금 혜택(포인트·보드·숙식)은 합계에서 제외하고 별도 표기.
3. **데이터 입력** — 아래 "새 회차 만들기"대로 `data.json`을 채운다.
4. **카피 검수** — `brand/style_guide.md`의 톤 규칙(사실 위주, 과장 금지, 면책 문구)에 맞게 소개 1줄·제목·캡션을 다듬는다. 카드에 안 들어가는 시상 내역·조건은 캡션에 쓴다.
5. **스틸 QA** — `python3 engine/build.py epNN --stills 1.9 6.2 11 30`으로 확인(넘침·겹침·오타).
6. **오디오** — `audio/gen_bgm.wav`를 넣는다. 드롭은 두 번째 카드에 맞춘다(바꾸려면 `audio.drop_item_rank`).
7. **최종 빌드** — `python3 engine/build.py epNN` → `싱크 검증: PASS`와 경고 목록 확인.
8. **캐러셀 슬라이드** — 7번에서 함께 나온 `slides/` PNG를 장 순서대로 업로드.
9. **캡션 작성** — `episodes/ep01/caption.txt` 형식(훅 첫 줄 → 5건 요약 → 총상금 → 공식 페이지 확인 안내 → 댓글 `공모전` CTA → 저장·공유 → 해시태그).
10. **게시** — 릴스는 `@soosang.mag`에 영상 업로드(표지 선택) / 피드 캐러셀은 슬라이드 7장 업로드 + 같은 캡션. 게시 후 계정 작업 도구에서 결과 확인.
11. **아카이브** — `episodes/epNN/`에 `caption.txt`·표지·미리보기 그리드·`slides/`를 커밋(mp4/wav는 제외). 다음 회차 개선 사항은 `CLAUDE.md` 5번에 추가.

## 라이선스·출처

- 폰트: Pretendard — SIL Open Font License 1.1 (https://github.com/orioncactus/pretendard)
- 배경·모션·SFX: 전부 코드로 절차적 생성(외부 샘플 없음). AI 음악 베드는 별도 생성 파일(비추적).
- 공모전 정보·상금·마감은 주최 측 사정으로 바뀔 수 있으므로 게시 전 공식 페이지에서 최종 확인하세요.
