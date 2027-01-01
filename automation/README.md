# `@soosang.mag` 실시간 댓글 → 자동 DM 데몬 (토큰 0원 · S20 전용)

ManyChat 무료 플랜(월 25명 제한) 대신 **S20 공기계 푸시 알림 + 고정 스크립트**로 댓글 `'공모전'`을 실시간(약 3~10초 내) 감지해 `dm_template.txt`를 보내는 설계입니다. LLM을 호출하지 않으므로 **회차당·건당 토큰 0**.

## 아키텍처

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

## 핵심 안전장치
1. **계정 화이트리스트**: `soosang.mag` 외 다른 계정 알림은 즉시 무시.
2. **화면 충돌 방지**: `screen_lease` 사용 중이면 덮어쓰지 않고 큐에 쌓아 해제 후 순차 처리.
3. **중복 발송 방지**: `(episode_id, username)` PRIMARY KEY로 같은 회차에 두 번 발송하지 않음.
4. **스팸/차단 예방**:
   - 건당 랜덤 딜레이 `25~40초`
   - 시간당 최대 `15건`, 일 최대 `80건` 하드캡 (초과하면 기다렸다가 이어서 발송. 대기자는 DB에 남아 재시작해도 이어짐)
   - `DM 불가 / 차단 / 제한` 경고 문구 감지 시 **즉시 워커 일시정지** 및 유빈님 알림
5. **드라이런 기본값**: 실제 UI 액션 연결 전까지는 `DRY_RUN=1`로 알림 파싱·큐·중복 로직만 검증.

## 회차 바꾸기
`python3 engine/build.py 2027-01-02`가 `episodes/2027-01-02/dm_template.txt`를 만든다. 내용을 확인한 뒤 회차를 지정해 다시 실행한다.

```bash
IG_EPISODE_ID=2027-01-02 python3 automation/insta_dm_worker.py
```

## 주의·한계
- 푸시 알림에는 어느 게시물의 댓글인지 나오지 않는다. 지난 게시물에 단 댓글에도 **지금 지정한 회차**의 문구가 나간다.
- 발송 중 오류가 난 사람에게는 자동으로 다시 보내지 않는다(중복 방지). 그 사람이 다시 댓글을 달면 다시 시도한다.
- S20의 Instagram **댓글 푸시 알림**이 반드시 켜져 있어야 하며, 배터리 최적화(절전)에서 제외해야 합니다.
- 인스타 앱 업데이트로 접근성 트리 리소스/텍스트가 바뀌면 UI 셀렉터를 갱신해야 합니다.
- 본 데몬은 **상시 프로세스**이므로 오라클 서버(또는 PC/Termux)에서 실행하고, 그 전까지는 임시로 30분 주기 S20 점검 루틴이 백업으로 동작합니다.
