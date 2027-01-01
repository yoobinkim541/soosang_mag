#!/usr/bin/env python3
"""@soosang.mag real-time Instagram comment webhook worker (0-token skeleton).

- Receives push-notification events from S20 (Tasker / MacroDroid / NotificationListener).
- Filters by account whitelist + trigger keyword (e.g. "공모전").
- Deduplicates (episode_id, username) in SQLite.
- Enforces human-paced random delay and hourly/daily caps.
- Actual SecondPhone UI sending hook is pluggable via `send_dm_via_s20()`.
"""

from __future__ import annotations

import json
import os
import random
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from queue import Queue

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("IG_DM_DB", REPO_ROOT / "automation" / "sent_dms.sqlite"))
EPISODE_ID = os.environ.get("IG_EPISODE_ID", "ep01")
KEYWORDS = tuple(k.strip() for k in os.environ.get("IG_KEYWORDS", "공모전").split(",") if k.strip())
ALLOWED_ACCOUNTS = {"soosang.mag"}
WEBHOOK_TOKEN = os.environ.get("IG_WEBHOOK_TOKEN", "")

MIN_DELAY_S = int(os.environ.get("IG_MIN_DELAY_S", "25"))
MAX_DELAY_S = int(os.environ.get("IG_MAX_DELAY_S", "40"))
MAX_PER_HOUR = int(os.environ.get("IG_MAX_PER_HOUR", "15"))
MAX_PER_DAY = int(os.environ.get("IG_MAX_PER_DAY", "80"))
DRY_RUN = os.environ.get("IG_DRY_RUN", "1") != "0"

# 실제 발송으로 바꿨을 때 드라이런 기록 때문에 건너뛰지 않도록, 그때는 sent만 완료로 본다
DONE = ("sent", "dry_run") if DRY_RUN else ("sent", "sent")

job_queue: Queue[dict] = Queue()
db_lock = threading.Lock()


def template_path(episode_id: str) -> Path:
    return REPO_ROOT / "episodes" / episode_id / "dm_template.txt"


def init_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sent_dms (
            episode_id TEXT NOT NULL,
            username   TEXT NOT NULL,
            comment    TEXT,
            status     TEXT NOT NULL,
            created_at REAL NOT NULL,
            PRIMARY KEY (episode_id, username)
        )
        """
    )
    conn.commit()
    return conn


def save(conn: sqlite3.Connection, job: dict, status: str) -> bool:
    """상태를 기록한다. 이미 발송을 마친 사람이면 아무것도 바꾸지 않고 False."""
    with db_lock:
        cur = conn.execute(
            """
            INSERT INTO sent_dms VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (episode_id, username) DO UPDATE
            SET comment = excluded.comment, status = excluded.status, created_at = excluded.created_at
            WHERE sent_dms.status NOT IN (?, ?)
            """,
            (job["episode"], job["username"], job["text"], status, time.time(), *DONE),
        )
        conn.commit()
        return cur.rowcount > 0


def within_rate_limits(conn: sqlite3.Connection) -> bool:
    now = time.time()
    hour_cnt = conn.execute(
        "SELECT COUNT(*) FROM sent_dms WHERE status IN (?, ?) AND created_at >= ?",
        (*DONE, now - 3600),
    ).fetchone()[0]
    day_cnt = conn.execute(
        "SELECT COUNT(*) FROM sent_dms WHERE status IN (?, ?) AND created_at >= ?",
        (*DONE, now - 86400),
    ).fetchone()[0]
    return hour_cnt < MAX_PER_HOUR and day_cnt < MAX_PER_DAY


def already_processed(conn: sqlite3.Connection, episode_id: str, username: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sent_dms WHERE episode_id = ? AND username = ? AND status IN (?, ?)",
        (episode_id, username, *DONE),
    ).fetchone()
    return row is not None


def send_dm_via_s20(username: str, message: str) -> None:
    """Plug SecondPhone UI automation (acquire lease -> DM -> reply -> release lease)."""
    if DRY_RUN:
        print(f"[DRY_RUN] would DM @{username} ({len(message)} chars) + comment reply")
        return
    raise NotImplementedError("Attach SecondPhone lease + Instagram DM/reply recipe here.")


def worker_loop(conn: sqlite3.Connection) -> None:
    while True:
        job = job_queue.get()
        username = job["username"]
        try:
            if already_processed(conn, job["episode"], username):
                continue
            while not within_rate_limits(conn):      # 한도가 풀릴 때까지 기다렸다가 보낸다
                print(f"[RATE_LIMIT] waiting, next @{username}")
                time.sleep(60)
            message = template_path(job["episode"]).read_text(encoding="utf-8").strip()
            send_dm_via_s20(username, message)
            save(conn, job, "dry_run" if DRY_RUN else "sent")
            time.sleep(random.uniform(MIN_DELAY_S, MAX_DELAY_S))
        except Exception as exc:  # noqa: BLE001
            # 자동 재시도는 하지 않는다(중복 발송 방지). 같은 사람이 다시 댓글을 달면 다시 시도한다
            print(f"[ERROR] @{username}: {exc}")
            save(conn, job, f"error:{exc}"[:120])
        finally:
            job_queue.task_done()


class HookHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/hook/ig-comment":
            self.send_response(404)
            self.end_headers()
            return
        if WEBHOOK_TOKEN and self.headers.get("X-Webhook-Token") != WEBHOOK_TOKEN:
            self.send_response(403)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self.send_response(400)
            self.end_headers()
            return
        account = str(payload.get("account", "")).lstrip("@").strip()
        username = str(payload.get("user", "")).lstrip("@").strip()
        text = str(payload.get("text", "")).strip()
        if account in ALLOWED_ACCOUNTS and username and any(k in text for k in KEYWORDS):
            job = {"episode": EPISODE_ID, "username": username, "text": text}
            queued = save(self.server.db, job, "queued")
            if queued:
                job_queue.put(job)
            resp = {"ok": True, "queued": queued, "user": username}
        else:
            resp = {"ok": True, "queued": False}
        body = json.dumps(resp, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:  # noqa: A002
        print(f"[HOOK] {fmt % args}")


def main() -> None:
    if not template_path(EPISODE_ID).exists():
        raise SystemExit(f"DM 문구가 없습니다: {template_path(EPISODE_ID)} (python3 engine/build.py {EPISODE_ID} 로 생성)")
    conn = init_db()
    # 지난 실행에서 못 보낸 사람부터 이어서 처리한다
    for episode, username, text in conn.execute(
        "SELECT episode_id, username, comment FROM sent_dms WHERE status IN ('queued','deferred') ORDER BY created_at"
    ).fetchall():
        job_queue.put({"episode": episode, "username": username, "text": text})
    threading.Thread(target=worker_loop, args=(conn,), daemon=True).start()
    host = os.environ.get("IG_HOOK_HOST", "127.0.0.1")
    port = int(os.environ.get("IG_HOOK_PORT", "8787"))
    print(f"listening http://{host}:{port}/hook/ig-comment (episode={EPISODE_ID}, dry_run={DRY_RUN})")
    server = HTTPServer((host, port), HookHandler)
    server.db = conn
    server.serve_forever()


if __name__ == "__main__":
    main()
