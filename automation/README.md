# automation/ — 수상각 일간 회차 파이프라인 · 댓글 DM 워커

## 1. 일간 회차 파이프라인 (한 줄 실행)

```bash
./automation/run_daily.sh 2027-01-02        # 날짜 폴더 = 게시일. 날짜를 빼면 오늘(Asia/Seoul)
MODE=top5 ./automation/run_daily.sh 2027-01-05     # 편성 강제 (auto|top5|deepdive|theme|weekly)
THEME=ai-film ./automation/run_daily.sh 2027-01-02 # 토요일 테마 강제
SKIP_POSTERS=1 ./automation/run_daily.sh 2027-01-02  # 포스터 수집 건너뜀
SKIP_BUILD=1  ./automation/run_daily.sh 2027-01-02  # 선별 + 포스터까지만
```

순서: **`select_daily.py` → `fetch_posters.py` → `engine/build.py <날짜>` → 산출물 점검**.
`run_daily.sh`는 S20 업로드·인스타 게시를 하지 않는다(게시는 별도 단계). 하나라도 실패하면 0이 아닌 코드로 끝난다.

| 단계 | 파일 | 하는 일 |
|---|---|---|
| 1 | `select_daily.py` | 후보 수집 → 제외 필터 → 요일 편성으로 1~5건 선정 → `data.json` · `dm_template.txt` · `selection_report.json` 저장 → `engine/episode.py` 스키마 검증 |
| 2 | `fetch_posters.py` | 각 항목의 공식 URL에서 `og:image`/`twitter:image`를 받아 `posters/NN.jpg`(NN=항목 순번)와 `posters/SOURCES.md`·`sources.json` 저장 |
| 3 | `engine/build.py` | 릴스 mp4 · 캐러셀 슬라이드 · 표지/미리보기 · 싱크 검증(실패 시 exit 1) |
| 4 | `run_daily.sh` | `out/<날짜>/contest_mag_<날짜>.mp4`, `timing_report.json`, 슬라이드 장수, 포스터 수, `싱크 검증: PASS` 확인 |

바로 쓸 수 있는 개별 명령:

```bash
python3 automation/select_daily.py --date 2027-01-02 --dry-run     # 쓰지 않고 선정 결과만
python3 automation/select_daily.py --date 2027-01-02 --offline     # gh api 없이 로컬 클론
python3 automation/select_daily.py --date 2027-01-02 --sources notion   # 노션 트래커만으로
python3 automation/fetch_posters.py --date 2027-01-02 --only 3 --force --dry-run
```

### 입력 소스 (있는 것만 쓴다)

| 소스 | 경로 | 쓰는 법 |
|---|---|---|
| `NL-Hackerton/Hackertons` README | `gh api repos/NL-Hackerton/Hackertons/contents/README.md` → 실패하면 로컬 클론 `work/Hackertons/README.md` 등 | 표(대회명·분야·마감·상금/특전·상태·링크) 130행. `--hackertons-file`로 파일 지정 가능 |
| 레이더 JSON (보강) | 클론의 `data/contest-radar-<날짜>.json` (날짜 이하 최신) | 주최·자격·비고·공식 접수 URL(`url_apply`)·원문(`url_source`) |
| 노션 트래커 요약 | `memory/topics/notion-contest-tracker/docs/in-progress-2027.md` | '가까운 마감·일정' 일정, '보류·미검증·제외' 문맥. Hackertons을 못 읽으면 **이것만으로** 후보를 만든다(마감만 있고 상금·URL 없음) |
| 지난 회차 | `episodes/*/data.json`, `episodes/*/dm_template.txt` | 이미 소개한 공모전 중복 제외 |

### 요일별 편성 (`--mode auto`)

| 요일 | 편성 | 건수 | 방식 |
|---|---|---|---|
| 월·수·금 | `top5` | 5 | 점수 상위 5 |
| 화·목 | `deepdive` | 1 | 점수 최고 1건 집중 |
| 토 | `theme` | 3~5 | 테마 4종을 **주 단위로 순환**(2027-01-02 = `ai-film` → `global-hackathon` → `physical-ai` → `ai-data`). 그 주 테마 후보가 3건 미만이면 점수 높은 테마로 대체 |
| 일 | `weekly` | 1~5 | 앞으로 7일 안에 마감하는 건을 마감 순으로 |

점수 = 마감 임박도(`max(0, 14−D) × 2.5`) + 상금 규모(`6 × log10(만 원 환산 상금)`, 달러는 1,400원 기준) + 트래커 상태(신규·참가미정 +3, 후보 −2) + 테마 일치 +8.
금액 환산은 **순위 판단에만** 쓰고 표시 숫자는 원문 통화를 그대로 적는다.

### 제외·중복 규칙 (적용 순서)

1. **마감 지남/임박** — 게시일 18:00 KST(그날 게시 시각) 이전에 마감하는 건. (`--cutoff-hour`로 변경)
2. **미검증 후보** — 트래커 상태가 '미검증'.
3. **이미 제출·참가·중단** — 상태에 제출완료·참가신청 완료·중단 등.
4. **FMsongX2 전용 제외** — 이름·비고·상태에 `FMsongX2` 또는 `양하정`.
5. **연령 제한(미성년·청소년)** — '청소년 전용', '중등부·고등부', '초·중·고', '13~18세 전용' 등. '만 18세 이상', '18세 미만은 보호자 동의' 같은 문구는 성인도 참가 가능하므로 제외하지 않는다.
6. **출품료 과다** — 출품료·참가비·심사비·출품권 등이 3만 원 이상이거나('참가비 33,333원'), 금액을 모르지만 유료 문구('출품권=참가비 결제 필요')면 제외. '무료·면제·해당 없음'이 같은 문장에 있으면 통과.
7. **노션 트래커 보류·제외** — 노션 요약의 보류·미검증·제외 문맥에 이름이 걸리는 건.
8. **기출품 중복(지난 회차)** — `episodes/*/data.json`의 제목·URL과 `episodes/*/dm_template.txt`의 URL·제목줄을 정규화해 대조(URL 같음 / 제목 포함 / 핵심 토큰 60% 이상 겹침 / 기존 제목 토큰이 모두 포함).
9. **같은 주최 중복** — 한 편에 같은 주최(예: Picsart)는 점수가 높은 1건만.

제외한 모든 후보와 사유는 `selection_report.json`의 `excluded`에 남는다(`순위 밖`은 그 편성의 후보였지만 점수가 낮은 건).

### 문구(제목·소개·DM 요약)

`automation/editorial.json`에 직접 다듬은 값이 있으면 그것을 쓰고(URL 또는 이름 일부로 찾음), 없으면 이름·분야에서 자동으로 만든다.
- 카드 제목: 이름에서 꼬리 괄호를 떼고 `—`/`:` 앞뒤로 1~2줄. **Pretendard ExtraBold 56px에서 888px 안**이어야 하며(엔진 검증), 넘치면 줄이거나 말줄임. 한자·가나는 걷어 낸다.
- 소개 1줄: `주최 · 분야` (SemiBold 24px 888px 안). editorial에 `sub`가 있으면 그 문구.
- DM 요약: `dm_note`(editorial) 또는 자격·비고에서 자동 추출. `dm_name`을 주면 DM 제목줄에 그 이름을 쓴다.
- 마감 문구 기본값은 `접수 마감` — `deadline_label`로 바꾼다(예: `출품 마감`).

### 실패 시 fallback

| 상황 | 동작 |
|---|---|
| `gh api` 실패·오프라인·`gh` 없음 | 로컬 클론 `work/Hackertons/README.md` → `work/hackertons/README.md` → `work/Hackertons_README.md` 순으로 대체 |
| Hackertons을 전혀 못 읽음 | 노션 트래커 요약만으로 후보 생성(마감 일정 기반, 상금 `상금 공고 확인 필요`, URL 없음). 개수·사유는 `selection_report.json`의 `notes`에 기록 |
| 레이더 JSON 없음 | README 표만으로 동작(자격·공식 접수 URL은 README 링크 사용) |
| 포스터 403·타임아웃·`og:image` 없음·긴 변 1000px 미만·손상 | 그 항목만 건너뛰고 **exit 0**. 엔진이 강조색 판으로 그린다. 사유는 `posters/SOURCES.md`에 남는다 |
| 포스터가 하나도 없음 | 빌드는 그대로 성공(전부 강조색 판) |
| `dm_template.txt` 대체 URL(원문 공고)까지 실패 | 위와 같음. 이미 받은 `posters/*.jpg`는 `--force` 없이는 다시 요청하지 않는다 |
| `engine/episode.py` 스키마 검증 실패 | `select_daily.py`가 exit 2 — `data.json`을 고치기 전에는 파이프라인이 멈춘다 |
| `싱크 검증: FAIL` / 슬라이드 글자 겹침·대비 실패 | `engine/build.py`가 exit 1 → `run_daily.sh`도 실패로 끝남(게시 금지) |

### 산출물 (`episodes/<날짜>/`에 커밋하는 것)

- `data.json` — 엔진 입력(내용만). 표지 문구·kicker는 모드에 따라 `select_daily.py`가 넣는다.
- `dm_template.txt` — 댓글 `'공모전'` 자동 DM 문구(공식 URL·마감 KST·핵심 요약).
- `caption.txt` — 캡션. 엔진이 없을 때만 초안을 쓰고, 손으로 다듬은 파일은 덮어쓰지 않는다.
- `selection_report.json` — 선정 점수·근거, 테마 점수, 제외 목록(사유·상세).
- `posters/NN.jpg`, `posters/SOURCES.md`, `posters/sources.json` — 대표 이미지와 출처(페이지 URL·이미지 URL·해상도·수집 시각).

커밋하지 않는 것(`.gitignore`): `out/`, `frames/`, `*.mp4`, `*.wav`, `episodes/20*/slides/`, `episodes/20*/*.png`, `episodes/20*/timing.json`, `episodes/20*/timeline.json`.

### 포스터 수집 예절 (`fetch_posters.py`)

- 페이지당 HTML 1회 요청 → 대표 이미지 1회 요청. 타임아웃 10초, 일반 브라우저 User-Agent, `Accept-Encoding: identity`.
- 호스트별 `robots.txt`를 먼저 보고 막혀 있으면 건너뛴다(`--no-robots`로 끔). 같은 호스트 연속 요청은 1.5초 쉰다(`--delay`).
- 긴 변 1000px 미만·손상 이미지는 버리고, 저장은 JPEG 품질 85·긴 변 1600px 이하로 줄인다. 파일이 이미 있으면 다시 받지 않는다(`--force`).
- 공식 페이지에서 못 찾으면 `selection_report.json`의 `url_source`(원문 공고)를 한 번 더 본다.
- 로그인·우회·캡차·대량 요청은 하지 않는다. 출처는 `posters/SOURCES.md`에 남기고, 주최 측 요청 시 교체·삭제한다.

---

## 2. 댓글 → 자동 DM 데몬 (`insta_dm_worker.py`, 토큰 0원 · S20 전용)

ManyChat 무료 플랜(월 25명 제한) 대신 **S20 공기계 푸시 알림 + 고정 스크립트**로 댓글 `'공모전'`을 실시간(약 3~10초 내) 감지해 `dm_template.txt`를 보내는 설계입니다. LLM을 호출하지 않으므로 **회차당·건당 토큰 0**.

### 아키텍처

```
[Instagram 푸시 알림] (S20, @soosang.mag 전용 알림 ON)
        │  ex: "username님이 회원님의 릴스에 댓글을 남겼습니다: 공모전"
        ▼
[알림 리스너] (Tasker / MacroDroid / SecondPhone NotificationListenerService)
        │  POST http://<oracle-or-local>:8787/hook/ig-comment
        │  {"account":"soosang.mag","user":"<username>","text":"공모전","ts":...}
        ▼
[automation/insta_dm_worker.py] (큐 + 중복 방지 SQLite + 속도 제한)
        │  1) 키워드 매칭 ("공모전" 등)
        │  2) (episode, username) 중복 여부 확인 (1인 1회)
        │  3) S20 화면 lease 획득 → 충돌 시 큐 대기(재시도)
        │  4) SecondPhone UI 스크립트로 DM 1건 발송 + 공개 대댓글 등록
        │  5) 건당 최소 25~40초 간격 유지 → lease 해제
        ▼
[상태 DB: automation/sent_dms.sqlite] (대기·발송·실패 기록, 커밋 제외)
```

### 핵심 안전장치
1. **계정 화이트리스트**: `soosang.mag` 외 다른 계정 알림은 즉시 무시.
2. **화면 충돌 방지**: `screen_lease` 사용 중이면 덮어쓰지 않고 큐에 쌓아 해제 후 순차 처리.
3. **중복 발송 방지**: `(episode_id, username)` PRIMARY KEY로 같은 회차에 두 번 발송하지 않음.
4. **스팸/차단 예방**: 건당 랜덤 딜레이 `25~40초`, 시간당 최대 `15건`, 일 최대 `80건` 하드캡(초과하면 기다렸다가 이어서 발송. 대기자는 DB에 남아 재시작해도 이어짐). `DM 불가 / 차단 / 제한` 경고 문구 감지 시 **즉시 워커 일시정지** 및 유빈님 알림.
5. **드라이런 기본값**: 실제 UI 액션 연결 전까지는 `DRY_RUN=1`로 알림 파싱·큐·중복 로직만 검증.

### 회차 바꾸기
`python3 engine/build.py 2027-01-02`가 `episodes/2027-01-02/dm_template.txt`를 만든다. 내용을 확인한 뒤 회차를 지정해 다시 실행한다.

```bash
IG_EPISODE_ID=2027-01-02 python3 automation/insta_dm_worker.py
```

### 주의·한계
- 푸시 알림에는 어느 게시물의 댓글인지 나오지 않는다. 지난 게시물에 단 댓글에도 **지금 지정한 회차**의 문구가 나간다.
- 발송 중 오류가 난 사람에게는 자동으로 다시 보내지 않는다(중복 방지). 그 사람이 다시 댓글을 달면 다시 시도한다.
- S20의 Instagram **댓글 푸시 알림**이 반드시 켜져 있어야 하며, 배터리 최적화(절전)에서 제외해야 합니다.
- 인스타 앱 업데이트로 접근성 트리 리소스/텍스트가 바뀌면 UI 셀렉터를 갱신해야 합니다.
- `IG_EPISODE_ID`가 가리키는 `episodes/<회차>/dm_template.txt`를 읽는다 — 매일 회차면 `IG_EPISODE_ID=2027-01-02`처럼 날짜 폴더 이름을 넣는다.
- 본 데몬은 **상시 프로세스**이므로 오라클 서버(또는 PC/Termux)에서 실행하고, 그 전까지는 임시로 30분 주기 S20 점검 루틴이 백업으로 동작합니다.
