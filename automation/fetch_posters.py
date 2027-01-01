#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""회차 data.json의 공식 URL에서 대표 이미지(og:image / twitter:image)를 받아 posters/에 넣는다.

  python3 automation/fetch_posters.py --date 2027-01-02
  python3 automation/fetch_posters.py --date 2027-01-02 --only 3 --force --dry-run

- 공식 페이지 한 곳당 HTML 1회 요청 → 대표 이미지 URL 1회 요청(리다이렉트 추적, 타임아웃 10초).
- 일반 브라우저 User-Agent를 쓰고 호스트별 robots.txt를 확인한다. 같은 호스트 사이에는 쉰다.
- 긴 변이 1000px 미만이거나 열리지 않는 이미지는 버린다. 403·타임아웃·차단은 실패로 죽지 않고 건너뛴다
  (포스터가 없으면 엔진이 강조색 판으로 그린다).
- 받은 이미지는 episodes/<날짜>/posters/NN.jpg (NN = data.json 항목 순번)와 posters/SOURCES.md에 남긴다.
종료 코드: 0 정상(건너뜀 포함), 1 입력 오류.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
ROOT = Path(__file__).resolve().parent.parent
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
HTML_MAX = 900_000          # HTML은 앞부분만 읽는다
IMG_MAX = 12_000_000        # 이미지 최대 크기
META_KEYS = ("og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src")

META_RE = re.compile(r"<meta\b[^>]*>", re.I)
ATTR_RE = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""")
LINK_RE = re.compile(r"<link\b[^>]*>", re.I)


def _attrs(tag: str) -> dict:
    out = {}
    for m in ATTR_RE.finditer(tag):
        val = m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else m.group(5))
        out[m.group(1).lower()] = html.unescape(val or "")
    return out


def find_og_image(page: str, base_url: str) -> tuple[str | None, str]:
    """메타 태그에서 대표 이미지 URL을 찾는다 -> (절대 URL, 근거 태그).

    <head> 안에 있는 것이 보통이지만, 일부 사이트는 </head> 뒤에 메타를 두므로 문서 앞부분 전체를 본다."""
    head = page[:200000]
    found = {}
    for tag in META_RE.findall(head):
        a = _attrs(tag)
        key = (a.get("property") or a.get("name") or a.get("itemprop") or "").strip().lower()
        if key in META_KEYS and a.get("content"):
            found.setdefault(key, a["content"].strip())
    for tag in LINK_RE.findall(head):
        a = _attrs(tag)
        if (a.get("rel") or "").lower() in ("image_src", "preload") and a.get("href") and (
                "image_src" in (a.get("rel") or "").lower() or (a.get("as") or "").lower() == "image"):
            found.setdefault("link:image_src", a["href"].strip())
    for k in (*META_KEYS, "link:image_src"):
        if k in found and found[k]:
            u = urllib.parse.urljoin(base_url, found[k].strip())
            if u.lower().startswith(("http://", "https://")):
                return u, k
    return None, ""


class Fetcher:
    def __init__(self, timeout: float, use_robots: bool, delay: float):
        self.timeout = timeout
        self.use_robots = use_robots
        self.delay = delay
        self.last_host_t = 0.0
        self.last_host = ""
        self.robots: dict = {}

    def _wait(self, host: str):
        if host == self.last_host and self.delay > 0:
            gap = time.time() - self.last_host_t
            if gap < self.delay:
                time.sleep(self.delay - gap)
        self.last_host, self.last_host_t = host, time.time()

    def robots_ok(self, url: str) -> tuple[bool, str]:
        if not self.use_robots:
            return True, "robots off"
        p = urllib.parse.urlparse(url)
        host = f"{p.scheme}://{p.netloc}"
        if host not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                req = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": UA, "Accept": "*/*"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    rp.parse(r.read(200_000).decode("utf-8", "ignore").splitlines())
                self.robots[host] = rp
            except urllib.error.HTTPError as e:
                self.robots[host] = None if e.code in (401, 403, 404) else None
            except Exception:
                self.robots[host] = None
        rp = self.robots[host]
        if rp is None:
            return True, "robots 없음/판단 불가"
        try:
            return bool(rp.can_fetch(UA, url)), "robots.txt"
        except Exception:
            return True, "robots 오류"

    def get(self, url: str, accept: str, referer: str | None = None, limit: int = IMG_MAX) -> tuple[bytes, str]:
        p = urllib.parse.urlparse(url)
        self._wait(p.netloc)
        headers = {"User-Agent": UA, "Accept": accept, "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
                   "Accept-Encoding": "identity"}
        if referer:
            headers["Referer"] = referer
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = r.read(limit + 1)
            if len(data) > limit:
                raise ValueError(f"응답이 너무 큽니다(>{limit // 1000}KB)")
            return data, r.headers.get("Content-Type", "")


def fetch_one(f: Fetcher, page_url: str, min_side: int, max_side: int) -> dict:
    """공식 페이지 -> 대표 이미지 -> (검증·축소) -> bytes, 정보."""
    out = {"ok": False, "page_url": page_url, "img_url": "", "meta": "", "reason": ""}
    ok, why = f.robots_ok(page_url)
    if not ok:
        out["reason"] = f"robots.txt가 페이지 수집을 막음({why})"
        return out
    try:
        raw, ctype = f.get(page_url, accept="text/html,application/xhtml+xml;q=0.9,*/*;q=0.8", limit=HTML_MAX)
    except urllib.error.HTTPError as e:
        out["reason"] = f"페이지 HTTP {e.code}"
        return out
    except Exception as e:
        out["reason"] = f"페이지 요청 실패: {type(e).__name__} {str(e)[:80]}"
        return out
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I)
    if m:
        charset = m.group(1)
    page = raw.decode(charset, "ignore")
    img_url, meta = find_og_image(page, page_url)
    if not img_url:
        out["reason"] = "대표 이미지 메타(og:image·twitter:image) 없음"
        return out
    out["img_url"], out["meta"] = img_url, meta
    ok, why = f.robots_ok(img_url)
    if not ok:
        out["reason"] = f"robots.txt가 이미지 수집을 막음({why})"
        return out
    try:
        ib, itype = f.get(img_url, accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.8", referer=page_url)
    except urllib.error.HTTPError as e:
        out["reason"] = f"이미지 HTTP {e.code}"
        return out
    except Exception as e:
        out["reason"] = f"이미지 요청 실패: {type(e).__name__} {str(e)[:80]}"
        return out
    if itype and not itype.lower().startswith("image/") and "octet-stream" not in itype.lower():
        out["reason"] = f"이미지가 아님(Content-Type {itype[:40]})"
        return out
    try:
        from PIL import Image
        with Image.open(io.BytesIO(ib)) as probe:
            probe.verify()                      # 손상 검사
        with Image.open(io.BytesIO(ib)) as im:
            im.load()
            w, h = im.size
            out["src_size"] = f"{w}x{h}"
            if max(w, h) < min_side:
                out["reason"] = f"해상도 낮음({w}x{h}, 긴 변 {min_side}px 이상 필요)"
                return out
            if im.mode not in ("RGB", "L"):
                bg = Image.new("RGB", im.size, (0, 0, 0))
                if im.mode in ("RGBA", "LA", "P"):
                    rgba = im.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    im = bg
                else:
                    im = im.convert("RGB")
            else:
                im = im.convert("RGB")
            if max(w, h) > max_side:
                k = max_side / max(w, h)
                im = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=85, optimize=True, progressive=True)
            if buf.tell() > 1_400_000:          # 너무 크면 품질을 낮춰 한 번 더
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=72, optimize=True, progressive=True)
            out["data"] = buf.getvalue()
            out["out_size"] = f"{im.width}x{im.height}"
            out["ok"] = True
            return out
    except Exception as e:
        out["reason"] = f"이미지 열기/변환 실패: {type(e).__name__} {str(e)[:60]}"
        return out


def write_sources_md(path: Path, day: str, rows: list):
    lines = [f"# episodes/{day}/posters/ — 자동 수집한 공식 대표 이미지", "",
             "`automation/fetch_posters.py`가 각 공모전 **공식 페이지의 `og:image`/`twitter:image`** 를 받아",
             "`NN.jpg`(NN = `data.json` 항목 순번)로 저장한 것입니다. 이미지 저작권은 각 주최 측에 있으며,",
             "공모전 정보 매거진의 **보도·소개 목적 인용**(출처 표기)으로만 씁니다. 주최 측 요청 시 즉시 교체·삭제합니다.", "",
             "| # | 공모전 | 파일 | 원본 해상도 | 크기 | 이미지 URL | 페이지 URL | 수집 시각 |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r.get("ok"):
            lines.append(f"| {r['idx']:02d} | {r['name']} | `{r['file']}` | {r.get('src_size') or '—'} | "
                         f"{r.get('kb') or 0}KB | {r.get('img_url') or '—'} | {r.get('page_url') or '—'} | {r.get('at', '')} |")
    skipped = [r for r in rows if not r.get("ok")]
    if skipped:
        lines += ["", "## 받지 못한 항목(엔진이 강조색 판으로 대체)", "",
                  "| # | 공모전 | 사유 | 페이지 URL |", "|---|---|---|---|"]
        for r in skipped:
            lines.append(f"| {r['idx']:02d} | {r['name']} | {r.get('reason', '')} | {r.get('page_url', '')} |")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def merge_sources(pdir: Path, rows: list) -> list:
    """지난번 sources.json의 기록을 유지하면서 이번 수집 결과로 덮어쓴다(이미 있는 파일은 메타가 비어 온다)."""
    prev = {}
    sp = pdir / "sources.json"
    if sp.exists():
        try:
            for r in json.loads(sp.read_text(encoding="utf-8")):
                prev[int(r["idx"])] = r
        except Exception:
            prev = {}
    merged = []
    for r in rows:
        old = prev.get(r["idx"], {})
        if r.get("reason") == "이미 있음(유지)" and old.get("ok"):
            rec = {**old, "kb": r.get("kb", old.get("kb"))}
        else:
            rec = {**old, **r}
            if rec.get("ok") and not rec.get("img_url") and old.get("img_url"):
                rec["img_url"] = old["img_url"]
        merged.append(rec)
    sp.write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return merged


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True, help="회차 날짜 YYYY-MM-DD (episodes/<날짜>/data.json)")
    ap.add_argument("--timeout", type=float, default=10.0, help="요청 타임아웃 초(기본 10)")
    ap.add_argument("--min-side", type=int, default=1000, help="긴 변 최소 px(기본 1000)")
    ap.add_argument("--max-side", type=int, default=1600, help="저장할 긴 변 최대 px(기본 1600)")
    ap.add_argument("--only", type=int, nargs="*", help="이 순번(1부터)만 받는다")
    ap.add_argument("--force", action="store_true", help="이미 있는 파일도 다시 받는다")
    ap.add_argument("--dry-run", action="store_true", help="저장하지 않고 결과만 출력")
    ap.add_argument("--no-robots", action="store_true", help="robots.txt 확인을 건너뛴다")
    ap.add_argument("--delay", type=float, default=1.5, help="같은 호스트 연속 요청 사이 대기(초)")
    a = ap.parse_args(argv)

    ep_dir = ROOT / "episodes" / a.date
    data_path = ep_dir / "data.json"
    if not data_path.exists():
        print(f"[오류] {data_path} 가 없습니다. 먼저 select_daily.py를 실행하세요.")
        return 1
    data = json.loads(data_path.read_text(encoding="utf-8"))
    items = data.get("items", [])
    report_path = ep_dir / "selection_report.json"
    alts = {}
    if report_path.exists():
        try:
            rep = json.loads(report_path.read_text(encoding="utf-8"))
            for s in rep.get("selected", []):
                alts[s.get("position")] = [u for u in (s.get("url_source"),) if u]
        except Exception:
            pass

    pdir = ep_dir / "posters"
    pdir.mkdir(parents=True, exist_ok=True)
    f = Fetcher(a.timeout, not a.no_robots, a.delay)
    rows = []
    print(f"=== 대표 이미지 수집 {a.date} · {len(items)}건 · 타임아웃 {a.timeout:g}s ===")
    for idx, it in enumerate(items, 1):
        name = " ".join(it.get("title", []))
        target = pdir / f"{idx:02d}.jpg"
        rec = {"idx": idx, "name": name, "file": target.name, "page_url": it.get("url", ""),
               "at": datetime.now(KST).strftime("%Y-%m-%d %H:%M")}
        if a.only and idx not in a.only:
            continue
        if not it.get("url"):
            rec["reason"] = "data.json에 URL 없음"
            rows.append(rec); print(f"[{idx:02d}] 건너뜀 — {name} · {rec['reason']}"); continue
        if target.exists() and not a.force:
            rec.update({"ok": True, "kb": target.stat().st_size // 1024, "reason": "이미 있음(유지)"})
            rows.append(rec); print(f"[{idx:02d}] 유지 — {target.name} ({rec['kb']}KB)"); continue

        res = fetch_one(f, it["url"], a.min_side, a.max_side)
        rec.update({k: res[k] for k in ("ok", "img_url", "meta", "reason", "src_size", "out_size") if k in res})
        if not res["ok"]:
            # 공식 페이지에서 못 찾으면 트래커의 원문 공고(url_source)로 한 번 더
            for alt in alts.get(idx, []):
                if alt and alt != it["url"]:
                    r2 = fetch_one(f, alt, a.min_side, a.max_side)
                    if r2["ok"]:
                        rec.update({"ok": True, "img_url": r2["img_url"], "meta": r2["meta"],
                                    "src_size": r2.get("src_size"), "out_size": r2.get("out_size"),
                                    "page_url": f"{it['url']} (대체: {alt})", "reason": ""})
                        res = r2
                        break
                    rec["reason"] = f"{rec.get('reason', '')} / 대체 URL({alt}): {r2.get('reason', '')}"
        rows.append(rec)
        if res["ok"]:
            data_bytes = res["data"]
            if a.dry_run:
                rec["kb"] = len(data_bytes) // 1024
                print(f"[{idx:02d}] 받음(dry-run) — {name} · {rec.get('src_size')} → {rec.get('out_size')} "
                      f"{rec['kb']}KB · {rec['img_url'][:90]}")
            else:
                target.write_bytes(data_bytes)
                rec["kb"] = len(data_bytes) // 1024
                print(f"[{idx:02d}] 저장 — {target} ({rec['kb']}KB) · {rec.get('src_size')} → {rec.get('out_size')} "
                      f"· {rec['img_url'][:90]}")
        else:
            print(f"[{idx:02d}] 건너뜀 — {name} · {rec['reason']}")

    ok_n = sum(1 for r in rows if r.get("ok") and r.get("reason") != "이미 있음(유지)")
    have = sum(1 for r in rows if r.get("ok"))
    if not a.dry_run:
        merged = merge_sources(pdir, rows)
        write_sources_md(pdir / "SOURCES.md", a.date, merged)
        print(f"\n완료: {have}/{len(items)}건 포스터 있음(새로 받음 {ok_n}건) → {pdir}")
    else:
        print(f"\n[dry-run] {len(rows)}건 확인 — 파일을 쓰지 않았습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
