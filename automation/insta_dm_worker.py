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
TEMPLATE_PATH = REPO_ROOT / "episodes" / EPISODE_ID / "dm_template.txt"
KEYWORDS = tuple(k.strip() for k in os.environ.get("IG_KEYWORDS", "공모전").split(",") if k.strip())
ALLOWED_ACCOUNTS = {"soosang.mag"}
WEBHOOK_TOKEN = os.environ.get("IG_WEBHOOK_TOKEN", "")

MIN_DELAY_S = int(os.environ.get("IG_MIN_DELAY_S", "25"))
MAX_DELAY_S = int(os.environ.get("IG_MAX_DELAY_S", "40"))
MAX_PER_HOUR = int(os.environ.get("IG_MAX_PER_HOUR", "15"))
MAX_PER_DAY = int(os.environ.get("IG_MAX_PER_DAY", "80"))
DRY_RUN = os.environ.get("IG_DRY_RUN", "1") != "0"

job_queue: Queue[dict] = Queue()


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


def within_rate_limits(conn: sqlite3.Connection) -> bool:
    now = time.time()
    hour_cnt = conn.execute(
        "SELECT COUNT(*) FROM sent_dms WHERE status IN ('sent','dry_run') AND created_at >= ?",
        (now - 3600,),
    ).fetchone()[0]
    day_cnt = conn.execute(
        "SELECT COUNT(*) FROM sent_dms WHERE status IN ('sent','dry_run') AND created_at >= ?",
        (now - 86400,),
    ).fetchone()[0]
    return hour_cnt < MAX_PER_HOUR and day_cnt < MAX_PER_DAY


def already_processed(conn: sqlite3.Connection, episode_id: str, username: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sent_dms WHERE episode_id = ? AND username = ?",
        (episode_id, username),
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
        comment = job.get("text", "")
        try:
            if already_processed(conn, EPISODE_ID, username):
                continue
            if not within_rate_limits(conn):
                print(f"[RATE_LIMIT] skipped/deferred @{username}")
                conn.execute(
                    "INSERT OR IGNORE INTO sent_dms VALUES (?, ?, ?, 'deferred', ?)",
                    (EPISODE_ID, username, comment, time.time()),
                )
                conn.commit()
                continue
            message = TEMPLATE_PATH.read_text(encoding="utf-8").strip()
            send_dm_via_s20(username, message)
            status = "dry_run" if DRY_RUN else "sent"
            conn.execute(
                "INSERT OR IGNORE INTO sent_dms VALUES (?, ?, ?, ?, ?)",
                (EPISODE_ID, username, comment, status, time.time()),
            )
            conn.commit()
            time.sleep(random.uniform(MIN_DELAY_S, MAX_DELAY_S))
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] @{username}: {exc}")
            conn.execute(
                "INSERT OR IGNORE INTO sent_dms VALUES (?, ?, ?, ?, ?)",
                (EPISODE_ID, username, comment, f"error:{exc}"[:120], time.time()),
            )
            conn.commit()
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
            job_queue.put({"account": account, "username": username, "text": text})
            resp = {"ok": True, "queued": True, "user": username}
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
    conn = init_db()
    threading.Thread(target=worker_loop, args=(conn,), daemon=True).start()
    host = os.environ.get("IG_HOOK_HOST", "127.0.0.1")
    port = int(os.environ.get("IG_HOOK_PORT", "8787"))
    print(f"listening http://{host}:{port}/hook/ig-comment (episode={EPISODE_ID}, dry_run={DRY_RUN})")
    HTTPServer((host, port), HookHandler).serve_forever()


if __name__ == "__main__":
    main()
