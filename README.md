# 수상각 (SOOSANG.MAG) — 공모전·해커톤 매거진 릴스 템플릿

인스타그램 매거진 계정 **수상각 (`@soosang.mag`)** 의 9:16 릴스/카드뉴스를 코드로 렌더링하는 파이프라인입니다.
`episodes/<ep>/data.json` 하나로 **릴스 mp4(1080×1920)** 와 **피드 캐러셀 PNG(1080×1350)** 를 함께 만듭니다.

- 현재 회차: **EP.01 — 2027년 1월, 놓치면 아까운 AI·해커톤 TOP 5** (`episodes/ep01/`)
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
**포스터**: `episodes/<ep>/posters/`에 넣으면 지면 폭을 꽉 채워 들어가고, 없으면 제목이 크게 지면을 채웁니다. 비율은 자유입니다.

## 에피소드 제작 체크리스트

1. **소재 수집** — 공모전·해커톤 후보를 모으고, 공식 페이지에서 상금·마감(날짜·시각 KST)·참가 자격·팀 규모를 직접 확인한다. 시각이 없으면 "시각 미표기"로 적는다.
2. **선정·순위** — 마감 임박·상금·접근성을 기준으로 5건을 고르고 05→01 순으로 배열. 총상금은 USD/KRW 합계와 환율 기준일을 명시, 비현금 혜택(포인트·보드·숙식)은 합계에서 제외하고 별도 표기.
3. **데이터 입력** — `docs/sample_ep02.json`을 `episodes/epNN/data.json`으로 복사해 채운다. D-day·긴급 여부·마감 문구는 자동 계산된다.
4. **카피 검수** — `brand/style_guide.md`의 톤 규칙(사실 위주, 과장 금지, 면책 문구)에 맞게 소개 1줄·제목·캡션을 다듬는다. 카드에 안 들어가는 시상 내역·조건은 캡션에 쓴다.
5. **스틸 QA** — `python3 engine/build.py epNN --stills 1.9 6.2 11 30`으로 확인(넘침·겹침·오타).
6. **오디오** — `audio/gen_bgm.wav`를 넣는다. 드롭에 맞출 카드는 `audio.drop_item_rank`로 정한다.
7. **최종 빌드** — `python3 engine/build.py epNN` → `싱크 검증: PASS`와 경고 목록 확인.
8. **캐러셀 슬라이드** — 7번에서 함께 나온 `slides/` PNG를 장 순서대로 업로드.
9. **캡션 작성** — `episodes/ep01/caption.txt` 형식(훅 첫 줄 → 5건 요약 → 총상금 → 공식 페이지 확인 안내 → 댓글 `공모전` CTA → 저장·공유 → 해시태그).
10. **게시** — 릴스는 `@soosang.mag`에 영상 업로드(표지 선택) / 피드 캐러셀은 슬라이드 7장 업로드 + 같은 캡션. 게시 후 계정 작업 도구에서 결과 확인.
11. **아카이브** — `episodes/epNN/`에 `caption.txt`·표지·미리보기 그리드·`slides/`를 커밋(mp4/wav는 제외). 다음 회차 개선 사항은 `CLAUDE.md` 5번에 추가.

## 라이선스·출처

- 폰트: Pretendard — SIL Open Font License 1.1 (https://github.com/orioncactus/pretendard)
- 배경·모션·SFX: 전부 코드로 절차적 생성(외부 샘플 없음). AI 음악 베드는 별도 생성 파일(비추적).
- 공모전 정보·상금·마감은 주최 측 사정으로 바뀔 수 있으므로 게시 전 공식 페이지에서 최종 확인하세요.
