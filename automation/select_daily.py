#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""수상각 일간 회차 자동 선별기.

수집 저장소(NL-Hackerton/Hackertons README·레이더 JSON)와 노션 트래커 요약
(memory/topics/notion-contest-tracker/docs/in-progress-2027.md), 그리고 지난 회차
(episodes/*/data.json · dm_template.txt)를 읽어 요일 편성에 맞는 공모전 1~5건을 고르고
episodes/<날짜>/data.json · dm_template.txt · selection_report.json 을 만든다.

  python3 automation/select_daily.py --date 2027-01-02                  # 요일 자동 편성
  python3 automation/select_daily.py --date 2027-01-02 --mode theme --theme ai-film
  python3 automation/select_daily.py --date 2027-01-03 --dry-run        # 쓰지 않고 결과만
  python3 automation/select_daily.py --date 2027-01-02 --sources notion # 수집소 없이 노션만

종료 코드: 0 성공, 1 사용법/입력 오류, 2 engine/episode.py 스키마 검증 실패.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field as dc_field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engine"
EPISODES = ROOT / "episodes"
EDITORIAL = Path(__file__).resolve().parent / "editorial.json"

# 기본 입력 경로(저장소 밖 워크스페이스)
WORKSPACE = ROOT.parent.parent
NOTION_DOC = WORKSPACE / "memory/topics/notion-contest-tracker/docs/in-progress-2027.md"
HACKERTONS_REPO = "NL-Hackerton/Hackertons"
LOCAL_HACKERTONS = [ROOT.parent / "Hackertons" / "README.md",
                    ROOT.parent / "hackertons" / "README.md",
                    ROOT.parent / "Hackertons_README.md"]

WEEKDAY_KO = "월화수목금토일"
# 요일별 기본 편성 (월=0 … 일=6)
AUTO_BY_WEEKDAY = {0: "top5", 1: "deepdive", 2: "top5", 3: "deepdive", 4: "top5", 5: "theme", 6: "weekly"}
MODES = ("auto", "top5", "deepdive", "theme", "weekly")

USD_KRW = 1400            # 점수 계산용 참고 환율(표시에는 쓰지 않는다)
CUTOFF_HOUR = 18          # 이 시각 이전에 마감하는 건 그날 게시물에서 뺀다
WEEKLY_WINDOW_DAYS = 7
MAX_ITEMS = 5
THEME_MIN_ITEMS = 3
THEME_EPOCH = date(2027, 1, 2)   # 첫 토요일 테마 회차 — 매주 다음 테마로 돌아가며 쓴다

# 요일 테마(토). match 키워드는 분야·이름·플랫폼 글에 부분일치.
THEMES = [
    {"id": "ai-film", "label": "AI 영화·영상",
     "match": ["AI 영상", "AI 영화", "AI 필름", "숏폼", "애니메이션", "뮤직비디오", "숏드라마",
               "영상·광고", "AI 영화제", "영상콘텐츠", "short drama"],
     "not": ["AI 음악", "음악(AI 작곡)"],
     "cover": ["지금 도전할", "AI 영화·영상"], "kicker": "토요일 테마 특집 · AI 영화·영상"},
    {"id": "global-hackathon", "label": "글로벌 해커톤",
     "match": ["해외", "devpost", "dorahacks", "hackster", "kaggle", "devnetwork", "mlh",
               "글로벌", "global"],
     "not": ["AI 영상", "AI 영화"],
     "cover": ["지금 도전할", "글로벌 해커톤"], "kicker": "토요일 테마 특집 · 글로벌 해커톤"},
    {"id": "physical-ai", "label": "피지컬 AI·로보틱스",
     "match": ["로보틱스", "피지컬", "임베디드", "vla", "자율주행", "온디바이스", "하드웨어",
               "tinyml", "메이커톤", "로봇"],
     "not": [],
     "cover": ["지금 도전할", "피지컬 AI"], "kicker": "토요일 테마 특집 · 피지컬 AI·로보틱스"},
    {"id": "ai-data", "label": "AI·데이터 경진대회",
     "match": ["kaggle", "데이콘", "dacon", "데이터 경진", "경진대회", "데이터 대회"],
     "not": ["AI 영상", "AI 영화"],
     "cover": ["지금 도전할", "AI·데이터"], "kicker": "토요일 테마 특집 · AI·데이터 경진대회"},
]

# 이미 소개한 회차와 겹치는지 볼 때 의미 없는 토큰
STOP_TOKENS = {"2026", "2027", "2028", "the", "and", "for", "with", "of", "a", "an",
               "contest", "challenge", "hackathon", "awards", "award", "competition",
               "공모전", "해커톤", "공모", "대회", "제1회", "제2회", "제3회", "제4회",
               "제5회", "제6회", "제7회", "ai", "global", "international"}

EXCLUDE_STATUS = re.compile(
    r"제출\s*완료|제출완료|참가\s*신청\s*완료|참가\s*완료|진행중\s*·\s*참가|룰\s*수락|중단|미제출|탈락|수상\b|기출품")
UNVERIFIED_STATUS = re.compile(r"미검증")
# 미성년·청소년만 대상으로 하는 대회만 걸러 낸다. '총 18세 미만 보호자 동의' 같은 문구는 성인도 참가 가능하므로 제외하지 않는다.
MINOR_RE = re.compile(
    r"청소년\s*(?:전용|한정|대상|만|응모)|청소년만|"
    r"중등부|고등부|초\s*[·ㆍ/]?\s*중\s*[·ㆍ/]?\s*고(?:학)?생|유치(?:부|원)|"
    r"고교생|중학생|초등학생|"
    r"1[0-8]\s*[~\-–]\s*1[0-8]\s*세\s*(?:전용|한정|대상)|만\s*1[0-8]\s*세\s*(?:전용|한정)|18세\s*미만\s*(?:전용|한정)")
FEE_RE = re.compile(r"출품료|참가비|심사비|전형료|출품권|등록비|신청비")
FEE_FREE_RE = re.compile(r"무료|면제|없음|불필요|해당\s*없음|미표기")
FEE_LIMIT_WON = 30000
FM_RE = re.compile(r"FMsongX2|양하정")
URL_RE = re.compile(r"https?://[^\s<>()\[\]\"']+")
CJK_RE = re.compile(r"[\u2e80-\u9fff\u3040-\u30ff\uac00-\ud7af]")  # hangul 포함(판별은 _is_cjk)
NON_HANGUL_CJK = re.compile(r"[\u2e80-\u9fff\u3040-\u30ff\uf900-\ufaff]")


# --------------------------------------------------------------------------- text utils
def strip_md(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("**", "").replace("`", "")).strip()


def strip_cjk(s: str) -> str:
    """Pretendard에 없는 한자·가나를 걷어 낸다(그림 글자에 두부가 생기지 않게)."""
    out = NON_HANGUL_CJK.sub(" ", s)
    out = re.sub(r"\s*\(\s*\)", " ", out)
    return re.sub(r"\s+", " ", out).strip()


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKC", strip_md(s)).lower()
    return re.sub(r"[^0-9a-z가-힣]+", "", s)


def tokens(s: str) -> set:
    s = unicodedata.normalize("NFKC", strip_md(s)).lower()
    toks = set(re.findall(r"[0-9a-z]+|[가-힣]{2,}", s))
    out = set()
    for t in toks:
        if t in STOP_TOKENS or t.isdigit() and len(t) < 2:
            continue
        out.add(t)
    return out


def norm_url(u: str) -> str:
    u = (u or "").strip().lower()
    u = re.sub(r"^https?://", "", u)
    u = re.sub(r"^www\.", "", u)
    return u.rstrip("/")


def url_hostpath(u: str) -> str:
    return norm_url(u).split("?", 1)[0].split("#", 1)[0]


def _rel(p) -> str:
    """보고서에 적을 경로 — 작업공간 기준 상대경로(밖이면 파일 이름만)."""
    if not p or str(p) in ("gh api", "없음", "없음"):
        return str(p or "")
    try:
        return str(Path(p).resolve().relative_to(WORKSPACE.resolve()))
    except Exception:
        return Path(p).name


# --------------------------------------------------------------------------- metric
def _text_width(text: str, weight: str, size: int) -> float:
    """engine.core.font와 같은 폰트로 글자 폭을 잰다. 엔진을 못 읽으면 어림값."""
    try:
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
        from core import font  # type: ignore
        return font(weight, size).getlength(text)
    except Exception:
        w = 0.0
        for ch in text:
            if ord(ch) > 0x2E80:
                w += size * 1.0
            elif ch == " ":
                w += size * 0.3
            else:
                w += size * 0.58
        return w


def fit_text(text: str, weight: str, size: int, maxw: float, minsize: int = 24) -> str:
    """한 줄 글자가 maxw를 넘지 않게 줄이거나 뒤를 잘라 줄인다."""
    if _text_width(text, weight, size) <= maxw:
        return text
    s = size
    while s > minsize:
        s -= 2
        if _text_width(text, weight, s) <= maxw:
            return text
    out = text
    while len(out) > 2 and _text_width(out + "…", weight, size) > maxw:
        out = out[:-1].rstrip()
    return out + "…"


# --------------------------------------------------------------------------- deadline / prize
def parse_deadline(raw: str) -> tuple[datetime | None, bool]:
    """'2027-01-15 16:59' / '2027-01-10' / '2027-01-10 24:00' -> (KST datetime, 시각 표기 여부)."""
    s = strip_md(raw)
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:\s+(\d{2}):(\d{2}))?$", s)
    if not m:
        return None, False
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4) is None:
        return datetime(y, mo, d, 23, 59, tzinfo=KST), False
    hh, mm = int(m.group(4)), int(m.group(5))
    if hh >= 24:                                    # '24:00'은 다음 날 0시
        return datetime(y, mo, d, tzinfo=KST) + timedelta(days=1), True
    return datetime(y, mo, d, hh, mm, tzinfo=KST), True


def _won_amount(num: str, unit: str) -> int:
    v = float(num.replace(",", ""))
    if unit == "억":
        return int(round(v * 10000))
    if unit == "만":
        return int(round(v))
    return int(round(v / 10000))                    # 원 -> 만 원


def parse_prize(prize_raw: str) -> tuple[str, object, str]:
    """상금 글 -> (kind, value, 근거). usd/krw 값은 정수, 아니면 text."""
    s = strip_md(prize_raw)
    # 0) 현금이 아닌 상금은 달러·원 숫자가 있어도 먼저 text로 처리
    if re.search(r"상금\s*없음|현금\s*없음|순위\s*대회\s*아님", s):
        return "text", "상금 없음", "현금 상금 없음"
    if "비현금" in s:
        return "text", "비현금 혜택", "비현금"
    if "미표기" in s and not re.search(r"(?:US\$|\$|CNY|€|¥)\s*[\d,]", s):
        return "text", "상금 미표기", "공고에 금액 없음"
    # 1) 달러 총액 (NT$·HK$·CAD$ 같은 다른 달러화는 제외)
    usd_re = r"(?:US\$|USD\s?|(?<![A-Za-z])\$)"
    m = re.search(r"총[^\d$₩]{0,14}?" + usd_re + r"\s*([\d,]+(?:\.\d+)?)", s)
    if not m:
        usd = [float(x.replace(",", "")) for x in re.findall(usd_re + r"\s*([\d,]+(?:\.\d+)?)", s)]
        if usd:
            m = None
            val = int(max(usd))
            if val > 0:
                return "usd", val, "달러 최고액"
    else:
        val = int(float(m.group(1).replace(",", "")))
        if val > 0:
            return "usd", val, "총 달러액"
    # 2) 원화 총액: '총 5,024만 원', '총 650,000원', '총 1억 5,000만 원'
    m = re.search(r"총\s*(?:상금\s*)?([\d,]+(?:\.\d+)?)\s*(억|만)\s*원", s)
    if m:
        return "krw", _won_amount(m.group(1), m.group(2)), "총 원화액"
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*억\s*(?:([\d,]+)\s*만)?\s*원", s)
    if m:
        v = float(m.group(1).replace(",", "")) * 10000 + float((m.group(2) or "0").replace(",", ""))
        return "krw", int(round(v)), "원화 총액"
    m = re.search(r"총\s*(?:상금\s*)?([\d,]+)\s*원", s)
    if m:
        return "krw", _won_amount(m.group(1), "원"), "총 원화액"
    # 3) 다른 통화 + 원화 환산 병기: 'CNY 1,200,000(약 1.8억 원)'
    m = re.search(r"약\s*([\d.,]+)\s*(억|만)\s*원", s)
    if m and re.search(r"CNY|NT\$|€|¥|HK\$|£|₹|USDT", s):
        return "krw", _won_amount(m.group(1), m.group(2)), "주최 표기 원화 환산(약)"
    # 4) 상금이 없거나 현금이 아닌 경우
    head = re.split(r"\s+—\s+|\s+-\s+|·|;", s)[0].strip()
    head = re.sub(r"^총\s*", "총 ", head)
    head = fit_text(head or s[:30], "ExtraBold", 40, 888)
    return "text", head, "원문 요약"


# --------------------------------------------------------------------------- candidate
@dataclass
class Candidate:
    name: str                      # 표시용 이름(마크다운 제거)
    field: str = ""
    deadline_raw: str = ""
    deadline: datetime | None = None
    time_known: bool = False
    prize_raw: str = ""
    status_raw: str = ""
    url: str = ""
    url_source: str = ""
    host: str = ""
    platform: str = ""
    eligibility: str = ""
    note: str = ""
    source: str = "hackertons"
    prize_kind: str = "text"
    prize_value: object = ""
    prize_basis: str = ""
    flags: list = dc_field(default_factory=list)

    @property
    def text_blob(self) -> str:
        return " ".join([self.name, self.field, self.prize_raw, self.status_raw,
                         self.eligibility, self.note, self.host])

    @property
    def host_key(self) -> str:
        h = strip_md(self.host)
        if not h and self.source == "hackertons":      # 레이더 JSON이 없을 때는 이름 첫 단어로 주최를 어림한다
            words = re.findall(r"[0-9A-Za-z가-힣]{3,}", self.name)
            h = words[0] if words and words[0].lower() not in ("제1회", "제2회", "the", "global") else ""
        if not h:
            return ""
        h = re.split(r"[(（]|·|—|\||/|\s+×", h)[0]
        h = re.sub(r"\(주\)|㈜|주식회사|,?\s*(Inc|Ltd|Co\.?,?\s*Ltd)\.?", "", h, flags=re.I)
        h = re.sub(r"[^0-9A-Za-z가-힣]+", "", h).lower()
        return h


def from_hackertons_row(cells: list, radar: dict | None) -> Candidate | None:
    name = strip_md(cells[0])
    dl, timed = parse_deadline(cells[2])
    links = URL_RE.findall(cells[5])
    url = links[0].rstrip(").,") if links else ""
    c = Candidate(name=name, field=strip_md(cells[1]), deadline_raw=cells[2], deadline=dl, time_known=timed,
                  prize_raw=strip_md(cells[3]), status_raw=strip_md(cells[4]), url=url, source="hackertons")
    if radar:
        c.host = strip_md(radar.get("host", ""))
        c.platform = strip_md(radar.get("platform", ""))
        c.eligibility = strip_md(radar.get("eligibility", ""))
        c.note = strip_md(radar.get("note", ""))
        c.url_source = strip_md(radar.get("url_source", ""))
        apply_url = strip_md(radar.get("url_apply", ""))
        if apply_url.startswith("http"):
            if c.url and url_hostpath(apply_url) != url_hostpath(c.url):
                c.flags.append("url_apply")
            c.url = apply_url
    return c


# --------------------------------------------------------------------------- sources
def parse_hackertons_table(text: str) -> list[list]:
    rows = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) != 6 or cells[0] == "대회명" or set(cells[0]) <= set("-: "):
            continue
        rows.append(cells)
    return rows


def fetch_hackertons_readme(offline: bool) -> tuple[str | None, str]:
    if not offline:
        cmd = ["gh", "api", f"repos/{HACKERTONS_REPO}/contents/README.md",
               "-H", "Accept: application/vnd.github.raw"]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=str(ROOT))
            if r.returncode == 0 and "| 대회명 |" in r.stdout:
                return r.stdout, "gh api"
            err = (r.stderr or r.stdout or "").strip().splitlines()
            print(f"[소스] Hackertons gh api 실패({r.returncode}): {err[0][:160] if err else ''} → 로컬 클론 시도")
        except Exception as e:                                    # gh 없음·타임아웃
            print(f"[소스] Hackertons gh api 실행 불가: {e} → 로컬 클론 시도")
    for p in LOCAL_HACKERTONS:
        if p.exists():
            return p.read_text(encoding="utf-8"), str(p)
    return None, "없음"


def find_radar(hackertons_path: str | None, date_str: str) -> Path | None:
    """Hackertons 클론의 data/contest-radar-*.json 중 날짜 이하 최신 파일."""
    roots = []
    if hackertons_path and hackertons_path not in ("gh api", "없음"):
        roots.append(Path(hackertons_path).parent / "data")
    for p in LOCAL_HACKERTONS:
        roots.append(p.parent / "data")
    for d in roots:
        if not d.is_dir():
            continue
        files = sorted(d.glob("contest-radar-*.json"))
        ok = [f for f in files if re.search(r"(\d{4}-\d{2}-\d{2})", f.name).group(1) <= date_str]
        pick = ok[-1] if ok else (files[-1] if files else None)
        if pick:
            return pick
    return None


def parse_notion_doc(text: str) -> dict:
    """노션 트래커 요약에서 (1) 가까운 마감·일정 (2) 보류·제외 표시를 뽑는다."""
    schedule, holds_ctx = [], []
    if not text:
        return {"schedule": schedule, "hold_windows": holds_ctx}

    # --- 가까운 마감·일정 섹션
    sec = ""
    for chunk in re.split(r"\n(?=## )", text):
        if "가까운 마감" in chunk.split("\n", 1)[0]:
            sec = chunk
            break
    for line in sec.splitlines():
        if not line.strip().startswith("-"):
            continue
        parts = re.split(r"\*\*([^*]+)\*\*:?", line)
        # parts: ['- ', '1/2', ' Hack-mas 16:59.', '1/3', ' CAU 23:30.', ...]
        cur = None
        for i in range(1, len(parts), 2):
            tag, body = parts[i].strip(), parts[i + 1] if i + 1 < len(parts) else ""
            m = re.match(r"^(\d{1,2})/(\d{1,2})(?:\s*~\s*(\d{1,2}))?$", tag)
            if m:
                cur = (int(m.group(1)), int(m.group(2)))
                for item in re.split(r",\s*", body.strip(" .")):
                    add_schedule_item(schedule, item, cur[0], cur[1])
            elif re.match(r"^(\d{1,2})월\s*~?$", tag):
                for item in re.split(r",\s*", body.strip(" .")):
                    mm = re.match(r"^\s*\d{1,2}/(\d{1,2})\s*$", item)
                    add_month_schedule(schedule, item, int(re.match(r"(\d{1,2})", tag).group(1)))

    # --- 보류/제외 문맥(문장 단위로 잘라 둔다)
    for m in re.finditer(r"[^.\n]*?(?:보류|미검증|제외)[^.\n]*", text):
        holds_ctx.append(m.group(0))
    return {"schedule": schedule, "hold_windows": holds_ctx}


SCHEDULE_SKIP = re.compile(r"앵커|\bOT\b|온보딩|설문|수료증|본행사|결과\s*확인|게시\s*URL|제작\s*시작|수상\s*신청|룰\s*수락")


def add_schedule_item(out: list, item: str, month: int, day: int):
    item = strip_md(item).strip(" .")
    if not item or SCHEDULE_SKIP.search(item):
        return
    m = re.match(r"^(.*?)\s*(\d{1,2}):(\d{2})\s*$", item)
    if m:
        name, hh, mm = m.group(1).strip(), int(m.group(2)), int(m.group(3))
    else:
        name, hh, mm = item, 23, 59
    if not name:
        return
    out.append({"name": name, "month": month, "day": day, "hhmm": f"{hh:02d}:{mm:02d}" if m else None})


def add_month_schedule(out: list, item: str, month: int):
    item = strip_md(item).strip(" .")
    m = re.match(r"^(.*?)\s*(\d{1,2})/(\d{1,2})\s*$", item)   # 'BLOOM·Swift 2/8'
    if not m:
        return
    for nm in re.split(r"[·]", m.group(1)):
        nm = nm.strip()
        if nm and not SCHEDULE_SKIP.search(nm):
            out.append({"name": nm, "month": int(m.group(2)), "day": int(m.group(3)), "hhmm": None})
    _ = month


def notion_hold_flag(c: Candidate, doc: dict) -> str:
    """노션 요약에서 보류·미검증·제외로 적힌 후보인지 느슨하게 확인."""
    nk = norm_key(c.name)
    if len(nk) < 4:
        return ""
    frag = nk[:6]
    for clause in doc.get("hold_windows", []):
        if frag and frag in norm_key(clause):
            return clause.strip()[:120]
    return ""


def candidates_from_notion(doc: dict, year: int) -> list[Candidate]:
    """Hackertons을 못 읽을 때 노션 요약만으로 만드는 최소 후보(마감만 확실)."""
    out = []
    for s in doc.get("schedule", []):
        try:
            d = date(year, s["month"], s["day"])
        except ValueError:
            if s["month"] == 2 and s["day"] == 29:
                continue
            continue
        if s.get("hhmm"):
            hh, mm = (int(x) for x in s["hhmm"].split(":"))
            dt, timed = datetime(d.year, d.month, d.day, hh, mm, tzinfo=KST), True
        else:
            dt, timed = datetime(d.year, d.month, d.day, 23, 59, tzinfo=KST), False
        out.append(Candidate(name=strip_md(s["name"]), deadline_raw="", deadline=dt, time_known=timed,
                             prize_raw="", status_raw="노션 일정(요약)", source="notion"))
    return out


# --------------------------------------------------------------------------- already covered
def load_covered(episodes_dir: Path, self_id: str) -> list[dict]:
    covered = []
    if not episodes_dir.is_dir():
        return covered
    for d in sorted(episodes_dir.iterdir()):
        if not d.is_dir() or d.name == self_id:
            continue
        titles, urls = [], set()
        dj = d / "data.json"
        if dj.exists():
            try:
                obj = json.loads(dj.read_text(encoding="utf-8"))
            except Exception:
                obj = {}
            for it in obj.get("items", []):
                t = " ".join(it.get("title", []))
                if t:
                    titles.append(t)
                for k in ("url",):
                    if it.get(k):
                        urls.add(norm_url(it[k]))
        dm = d / "dm_template.txt"
        if dm.exists():
            text = dm.read_text(encoding="utf-8")
            for u in URL_RE.findall(text):
                urls.add(norm_url(u))
            for line in text.splitlines():
                m = re.match(r"^\s*\d+\)\s*(.+?)\s*\(([^()]*)\)\s*$", line)
                if m:
                    titles.append(m.group(1))
        if titles or urls:
            covered.append({"episode": d.name,
                            "titles": [t for t in titles if t],
                            "title_tokens": [tokens(t) for t in titles if tokens(t)],
                            "urls": {u for u in urls if u},
                            "url_hostpaths": {url_hostpath(u) for u in urls if u}})
    return covered


def covered_by(c: Candidate, covered: list[dict]) -> str:
    u = norm_url(c.url)
    hp = url_hostpath(c.url)
    ctoks = tokens(c.name)
    cnk = norm_key(c.name)
    for cov in covered:
        if u and (u in cov["urls"] or (hp and hp in cov["url_hostpaths"])):
            return cov["episode"]
        if u and any(u in x or x in u for x in cov["urls"] if len(x) > 12 and len(u) > 12 and url_hostpath(x) == hp):
            return cov["episode"]
        for i, t in enumerate(cov["titles"]):
            tnk = norm_key(t)
            if len(tnk) >= 8 and len(cnk) >= 8 and (tnk in cnk or cnk in tnk):
                return cov["episode"]
            tt = cov["title_tokens"][i] if i < len(cov["title_tokens"]) else tokens(t)
            if not tt or not ctoks:
                continue
            shared = tt & ctoks
            if len(shared) >= 2 and len(shared) / min(len(tt), len(ctoks)) >= 0.6:
                return cov["episode"]
            if len(tt) <= 2 and tt <= ctoks:
                return cov["episode"]
    return ""


# --------------------------------------------------------------------------- rules & scoring
def age_restricted(c: Candidate) -> bool:
    return bool(MINOR_RE.search(c.text_blob))


def fee_problem(c: Candidate) -> str:
    """참가비·출품료가 있는데 비싼 경우. 없으면 빈 문자열."""
    blob = " ".join([c.prize_raw, c.status_raw, c.eligibility, c.note])
    for m in FEE_RE.finditer(blob):
        a, b = max(0, m.start() - 24), min(len(blob), m.end() + 24)
        win = blob[a:b]
        if FEE_FREE_RE.search(win):
            continue
        # 금액: '참가비 33,333원', '출품료 단편 10만 원' (출품료 뒤 16자 안에서 찾는다)
        after = blob[m.end(): m.end() + 16]
        am = re.search(r"([\d,]+)\s*(만\s*원|원)", after)
        if am:
            num = float(am.group(1).replace(",", ""))
            won = num * 10000 if "만" in am.group(2) else num
            if won >= FEE_LIMIT_WON:
                return f"{m.group(0)} {int(won):,}원"
            continue
        # 금액 미상: 문구 자체가 유료를 뜻하면('출품권=참가비 결제 필요') 제외
        if re.search(r"필요|결제|유료|있음", win):
            return f"{m.group(0)} 유료(금액 미확인)"
    return ""


def theme_match(c: Candidate, theme: dict) -> bool:
    blob = f"{c.name} {c.field} {c.platform} {c.note}".lower()
    if any(k.lower() in blob for k in theme.get("not", [])):
        return False
    return any(k.lower() in blob for k in theme["match"])


def days_left(c: Candidate, day: date) -> int:
    return (c.deadline.date() - day).days


def score_item(c: Candidate, day: date, theme: dict | None) -> tuple[float, dict]:
    d = days_left(c, day)
    urgency = max(0.0, 14 - d) * 2.5
    # 점수용 상금 규모(만 원). 표시값이 아니라 순위 판단에만 쓴다.
    if c.prize_kind == "usd":
        man = float(c.prize_value) * USD_KRW / 10000
    elif c.prize_kind == "krw":
        man = float(c.prize_value)
    else:
        man = 0.0
    import math
    prize_pts = 6.0 * math.log10(max(man, 1.0)) if man else 0.0
    st = c.status_raw
    if re.search(r"노션 미등록|후보", st):
        status_pts = -2.0
    elif re.search(r"참가미정|참가\s*미정|신규", st):
        status_pts = 3.0
    else:
        status_pts = 0.0
    tpts = 8.0 if (theme and theme_match(c, theme)) else 0.0
    total = urgency + prize_pts + status_pts + tpts
    return total, {"days_left": d, "urgency": round(urgency, 1), "prize_manwon": round(man, 1),
                   "prize_pts": round(prize_pts, 1), "status_pts": status_pts, "theme_pts": tpts,
                   "score": round(total, 1)}


def evaluate_all(cands: list[Candidate], day: date, cutoff: datetime, covered: list[dict], notion: dict):
    """후보 전체를 제외 사유와 함께 분류한다 -> (eligible, excluded, dropped)."""
    eligible, excluded = [], []
    for c in cands:
        name = c.name
        if c.deadline is None:
            excluded.append({"name": name, "reason": "마감일 미상", "detail": c.deadline_raw}); continue
        c.prize_kind, c.prize_value, c.prize_basis = parse_prize(c.prize_raw)
        if c.deadline <= cutoff:
            excluded.append({"name": name, "reason": "마감 지남/임박",
                             "detail": f"{c.deadline:%Y-%m-%d %H:%M} KST ≤ 기준 {cutoff:%m-%d %H:%M}"}); continue
        if UNVERIFIED_STATUS.search(c.status_raw):
            excluded.append({"name": name, "reason": "미검증 후보", "detail": c.status_raw[:80]}); continue
        if EXCLUDE_STATUS.search(c.status_raw):
            excluded.append({"name": name, "reason": "이미 제출·참가·중단", "detail": c.status_raw[:80]}); continue
        if FM_RE.search(c.text_blob):
            excluded.append({"name": name, "reason": "FMsongX2 전용 제외", "detail": "양하정 님 명의·전용"}); continue
        if age_restricted(c):
            m = MINOR_RE.search(c.text_blob)
            excluded.append({"name": name, "reason": "연령 제한(미성년·청소년)", "detail": m.group(0) if m else ""}); continue
        fee = fee_problem(c)
        if fee:
            excluded.append({"name": name, "reason": "출품료 과다", "detail": fee}); continue
        hold = notion_hold_flag(c, notion)
        if hold:
            excluded.append({"name": name, "reason": "노션 트래커 보류·제외", "detail": hold}); continue
        ep = covered_by(c, covered)
        if ep:
            excluded.append({"name": name, "reason": "기출품 중복(지난 회차)", "detail": ep}); continue
        eligible.append(c)
    return eligible, excluded


def pick(items: list[Candidate], day: date, theme: dict | None, limit: int, log: list):
    """점수 내림차순으로 고르되 같은 주최는 한 편에 1건만."""
    scored = []
    for c in items:
        sc, bd = score_item(c, day, theme)
        scored.append((sc, bd, c))
    scored.sort(key=lambda x: (-x[0], x[2].deadline, x[2].name))
    chosen, hosts = [], {}
    for sc, bd, c in scored:
        if len(chosen) >= limit:
            break
        hk = c.host_key
        if hk and hk in hosts:
            log.append({"name": c.name, "reason": "같은 주최 중복", "detail": f"{hk} — '{hosts[hk]}' 선정"})
            continue
        if hk:
            hosts[hk] = c.name
        chosen.append((sc, bd, c))
    return chosen, scored


# --------------------------------------------------------------------------- editorial copy
def load_editorial(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[경고] editorial.json 읽기 실패: {e}")
    return {}


def editorial_for(c: Candidate, ed: dict) -> dict:
    """URL 또는 정규화 이름(별칭)으로 직접 쓴 제목·소개를 찾는다."""
    entries = ed.get("items", {})
    u, hp = norm_url(c.url), url_hostpath(c.url)
    nk = norm_key(c.name)
    for key, ent in entries.items():
        urls = [norm_url(x) for x in ent.get("urls", [])]
        if u and (u in urls or hp in {url_hostpath(x) for x in urls}):
            return ent
        kn = norm_key(key)
        if kn and (kn == nk or (len(kn) >= 6 and kn in nk)):
            return ent
        for alias in ent.get("aliases", []):
            an = norm_key(alias)
            if an and (an == nk or (len(an) >= 5 and an in nk)):
                return ent
    return {}


def auto_title(name: str) -> list:
    """이름 -> 카드 제목 1~2줄(ExtraBold 56px·888px 안)."""
    s = strip_cjk(strip_md(name))
    while True:                                  # 뒤에 붙은 괄호 설명은 걷어 낸다
        m = re.search(r"\s*[（(][^()（）]*[)）]\s*$", s)
        if not m:
            break
        s = s[:m.start()].strip()
    s = s or strip_cjk(strip_md(name))
    left, right = None, None
    for sep in (" — ", " – ", " | ", ": "):
        if sep in s:
            a, b = s.split(sep, 1)
            if a.strip() and b.strip():
                left, right = a.strip(), b.strip()
                break
    parts = []
    if left:
        parts = _wrap(left, 2)
        if right:
            rest = _wrap(right, 2 - len(parts) if len(parts) < 2 else 0)
            if rest:
                parts = (parts + rest)[:2]
    if not parts:
        parts = _wrap(s, 2)
    parts = [p for p in parts if p]
    return parts[:2] or ["공모전"]


def _wrap(s: str, max_lines: int) -> list:
    if max_lines <= 0:
        return []
    maxw = 888
    words = s.split()
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if _text_width(cand, "ExtraBold", 56) <= maxw:
            cur = cand
            continue
        if cur:
            lines.append(cur)
            cur = ""
        # 단어 하나가 한 줄을 넘으면 글자 단위로 쪼갠다
        while _text_width(w, "ExtraBold", 56) > maxw:
            k = len(w)
            while k > 1 and _text_width(w[:k], "ExtraBold", 56) > maxw:
                k -= 1
            lines.append(w[:k])
            w = w[k:]
        cur = w
    if cur:
        lines.append(cur)
    if not lines:
        return []
    if len(lines) > max_lines:
        keep = lines[:max_lines]
        last = keep[-1]
        while len(last) > 1 and _text_width(last + "…", "ExtraBold", 56) > maxw:
            last = last[:-1].rstrip()
        keep[-1] = last + "…"
        return keep
    # 한 줄이 너무 길면(56px에서 888 넘음) 줄인다
    return [ln if _text_width(ln, "ExtraBold", 56) <= maxw else _wrap_hard(ln, maxw) for ln in lines]


def _wrap_hard(line: str, maxw: float) -> str:
    out = line
    while len(out) > 1 and _text_width(out + "…", "ExtraBold", 56) > maxw:
        out = out[:-1].rstrip()
    return out + "…"


def auto_sub(c: Candidate) -> str:
    host = strip_md(c.host)
    if host:
        host = re.split(r"[(（]|·|—|\||/|,", host)[0].strip()
        host = re.sub(r"\(주\)|㈜|주식회사|Inc\.?|Ltd\.?|Co\.?", "", host, flags=re.I).strip()
    field = re.split(r"[(（]", strip_md(c.field))[0].strip()
    s = " · ".join(x for x in [host, field] if x)
    if not s:
        s = strip_cjk(strip_md(c.name))
    return fit_text(strip_cjk(s), "SemiBold", 24, 888)


def auto_summary(c: Candidate) -> str:
    """DM용 핵심 요약 한 줄."""
    blob = " ".join([c.eligibility, c.note, c.status_raw])
    bits = []
    if "무료" in blob:
        bits.append("무료")
    m = re.search(r"만\s*\d+\s*세\s*이상", blob)
    if m:
        bits.append(m.group(0))
    src = c.note or c.eligibility or c.status_raw
    first = re.split(r"(?<=[.다])\s|·|;", strip_md(src))[0].strip(" .")
    if first and len(first) > 60:
        first = first[:58].rstrip() + "…"
    if first:
        bits.append(first)
    return " · ".join(bits) if bits else "상세 내용은 공고 확인"


# --------------------------------------------------------------------------- build outputs
def iso(dt: datetime) -> str:
    return dt.astimezone(KST).isoformat(timespec="seconds")


def build_item(c: Candidate, ent: dict, pos: int) -> tuple[dict, dict]:
    title = ent.get("title")
    if title:
        title = [strip_cjk(t) for t in title][:2]
        if any(_text_width(t, "ExtraBold", 56) > 888 for t in title):
            print(f"[경고] editorial 제목이 888px를 넘어 자동 제목으로 대체: {c.name}")
            title = None
    copy_src = "editorial" if title else "auto"
    if not title:
        title = auto_title(c.name)
    sub = ent.get("sub") or auto_sub(c)
    if _text_width(sub, "SemiBold", 24) > 888:
        sub = fit_text(sub, "SemiBold", 24, 888)

    kind, value = c.prize_kind, c.prize_value
    if "prize" in ent:
        kind, value = ent["prize"]["kind"], ent["prize"]["value"]
    label = ent.get("deadline_label") or "접수 마감"

    if c.time_known:
        dl = {"label": label, "at": iso(c.deadline)}
    else:
        dl = {"label": label, "at": f"{c.deadline:%Y-%m-%d}", "time_known": False}
    item = {"title": title, "sub": sub, "prize": {"kind": kind, "value": value}, "deadline": dl}
    if c.url:
        item["url"] = c.url
    meta = {"position": pos, "copy": copy_src, "summary": ent.get("dm_note") or auto_summary(c),
            "name": ent.get("dm_name") or c.name}
    return item, meta


def prize_text(item: dict) -> str:
    k, v = item["prize"]["kind"], item["prize"]["value"]
    if k == "usd":
        return f"${v:,}"
    if k == "krw":
        eok, man = divmod(int(v), 10000)
        return " ".join(([f"{eok:,}억"] if eok else []) + ([f"{man:,}만"] if man or not eok else [])) + " 원"
    return str(v)


def build_dm_template(day: date, mode: str, theme: dict | None, items: list, metas: list) -> str:
    n = len(items)
    if mode == "theme" and theme:
        head = f"수상각 {day:%Y.%m.%d} · {theme['label']} 공모전 {n}선 링크 & 마감 요약입니다 🏆"
    elif mode == "deepdive":
        head = f"수상각 {day:%Y.%m.%d} · 오늘의 집중 공모전 링크 & 마감 요약입니다 🏆"
    elif mode == "weekly":
        head = f"수상각 {day:%Y.%m.%d} · 이번 주 마감 공모전 {n}곳 링크 & 마감 요약입니다 🏆"
    else:
        head = f"수상각 {day:%Y.%m.%d} · 오늘 올라온 공모전 {n}곳 링크 & 마감 요약입니다 🏆"
    lines = [head, "(마감 시각은 주최 측 사정으로 변동될 수 있으니 지원 전 꼭 확인해 주세요!)", ""]
    for i, (it, mt) in enumerate(zip(items, metas), 1):
        d = datetime.fromisoformat(it["deadline"]["at"]).astimezone(KST) if len(it["deadline"]["at"]) > 10 \
            else datetime.fromisoformat(it["deadline"]["at"] + "T23:59:00+09:00")
        when = f"{d:%Y.%m.%d}({WEEKDAY_KO[d.weekday()]}) {d:%H:%M} KST" if it["deadline"].get("time_known", True) \
            else f"{d:%Y.%m.%d}({WEEKDAY_KO[d.weekday()]}) 자정"
        lines.append(f"{i}) {strip_md(mt['name'])} ({prize_text(it)})")
        lines.append(f"· 마감: {when}")
        if it.get("url"):
            lines.append(f"· {it['url']}")
        if mt.get("summary"):
            lines.append(f"· {mt['summary']}")
        lines.append("")
    lines.append("좋은 결과 응원할게요! 궁금한 공모전 있으면 편하게 답장해 주세요 🙌")
    return "\n".join(lines) + "\n"


def theme_scores(eligible: list[Candidate], day: date) -> dict:
    """테마별 후보 수와 점수. 점수는 '현금 상금이 확인되고 아직 이틀 이상 남은' 상위 5건 합."""
    out = {}
    for th in THEMES:
        matched = [c for c in eligible if theme_match(c, th)]
        held = [c for c in matched if c.prize_kind in ("usd", "krw") and days_left(c, day) >= 2]
        scored = sorted((score_item(c, day, th)[0] for c in held), reverse=True)
        out[th["id"]] = {"label": th["label"], "count": len(matched), "counted": len(held),
                         "score": round(sum(scored[:5]), 1)}
    return out


# --------------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="게시일 YYYY-MM-DD (기본: 오늘, Asia/Seoul)")
    ap.add_argument("--mode", choices=MODES, default="auto", help="편성 (기본 auto: 요일별)")
    ap.add_argument("--theme", help="테마 id (theme 모드에서 강제)")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 출력")
    ap.add_argument("--sources", default="hackertons,radar,notion",
                    help="쓸 입력 소스 쉼표 구분 (hackertons,radar,notion)")
    ap.add_argument("--hackertons-file", help="Hackertons README/표 파일 경로(네트워크 대신)")
    ap.add_argument("--radar-file", help="contest-radar-*.json 경로")
    ap.add_argument("--notion-doc", default=str(NOTION_DOC), help="노션 트래커 요약 md 경로")
    ap.add_argument("--editorial", default=str(EDITORIAL), help="직접 쓴 제목·소개 json")
    ap.add_argument("--out-dir", default=str(EPISODES), help="episodes 폴더")
    ap.add_argument("--offline", action="store_true", help="gh api를 쓰지 않는다")
    ap.add_argument("--cutoff-hour", type=int, default=CUTOFF_HOUR, help="이 시각 이전 마감은 제외(기본 18)")
    a = ap.parse_args(argv)

    now = datetime.now(KST)
    day = datetime.strptime(a.date, "%Y-%m-%d").date() if a.date else now.date()
    date_str = day.isoformat()
    cutoff = datetime.combine(day, time(a.cutoff_hour, 0), tzinfo=KST)
    sources = {s.strip() for s in a.sources.split(",") if s.strip()}
    mode = AUTO_BY_WEEKDAY[day.weekday()] if a.mode == "auto" else a.mode
    report = {"date": date_str, "weekday": WEEKDAY_KO[day.weekday()], "mode_requested": a.mode,
              "mode": mode, "cutoff": iso(cutoff), "generated_at": iso(now), "sources": {}, "notes": []}
    if not a.date:
        report["notes"].append("날짜 미지정 → 오늘(Asia/Seoul) 기준")

    # ---- 후보 모으기
    cands: list[Candidate] = []
    hk_path = None
    if "hackertons" in sources:
        text, where = (Path(a.hackertons_file).read_text(encoding="utf-8"), a.hackertons_file) \
            if a.hackertons_file else fetch_hackertons_readme(a.offline)
        if text:
            radar = {}
            rpath = Path(a.radar_file) if a.radar_file else (find_radar(where, date_str) if "radar" in sources else None)
            if rpath and rpath.exists():
                try:
                    rj = json.loads(rpath.read_text(encoding="utf-8"))
                    radar = {strip_md(x.get("name", "")): x for x in rj.get("items", [])}
                    report["sources"]["radar"] = {"file": _rel(rpath), "items": len(radar),
                                                  "generated_at": rj.get("generated_at")}
                except Exception as e:
                    report["notes"].append(f"레이더 JSON 읽기 실패: {e}")
            rows = parse_hackertons_table(text)
            hk_path = where
            report["sources"]["hackertons"] = {"from": _rel(where), "rows": len(rows), "radar_matched": 0}
            for cells in rows:
                r = radar.get(strip_md(cells[0]))
                c = from_hackertons_row(cells, r)
                if c:
                    cands.append(c)
                    if r:
                        report["sources"]["hackertons"]["radar_matched"] += 1
        else:
            report["sources"]["hackertons"] = {"from": "없음"}
            report["notes"].append("Hackertons을 읽지 못해 노션 트래커만으로 선별")

    doc = {"schedule": [], "hold_windows": []}
    if "notion" in sources:
        npth = Path(a.notion_doc)
        if npth.exists():
            doc = parse_notion_doc(npth.read_text(encoding="utf-8"))
            report["sources"]["notion_doc"] = {"file": _rel(npth), "schedule_items": len(doc["schedule"]),
                                               "hold_clauses": len(doc["hold_windows"])}
        else:
            report["sources"]["notion_doc"] = {"file": _rel(npth), "missing": True}
            report["notes"].append(f"노션 트래커 요약이 없습니다: {npth.name}")

    if not cands:                                  # Hackertons 없음 → 노션만으로
        cands = candidates_from_notion(doc, day.year)
        report["notes"].append("후보 출처: 노션 트래커 일정(상금·URL 없음)")
    report["candidate_count"] = len(cands)

    # ---- 제외 규칙
    covered = load_covered(Path(a.out_dir), date_str)
    report["covered_episodes"] = [c["episode"] for c in covered]
    eligible, excluded = evaluate_all(cands, day, cutoff, covered, doc)
    report["eligible_count"] = len(eligible)

    # ---- 테마 고르기
    ts = theme_scores(eligible, day)
    report["theme_scores"] = ts
    theme = None
    if mode == "theme":
        if a.theme:
            theme = next((t for t in THEMES if t["id"] == a.theme), None)
            if not theme:
                print(f"[오류] 알 수 없는 테마: {a.theme} (가능: {', '.join(t['id'] for t in THEMES)})")
                return 1
        else:
            # 토요일마다 테마를 돌아가며 쓴다(2027-01-02 = 0번 ai-film). 후보가 모자라면 점수 높은 테마로 대체.
            idx = ((day - THEME_EPOCH).days // 7) % len(THEMES)
            theme = THEMES[idx]
            report["theme_rotation"] = {"index": idx, "id": theme["id"]}
            if ts.get(theme["id"], {}).get("counted", 0) < THEME_MIN_ITEMS:
                best = max(ts.items(), key=lambda kv: (kv[1]["score"], kv[1]["counted"], kv[1]["count"]))
                if best[1]["counted"] >= THEME_MIN_ITEMS:
                    report["notes"].append(
                        f"이번 주 테마 '{theme['id']}' 후보 부족 → 점수 높은 '{best[0]}'로 대체")
                    theme = next(t for t in THEMES if t["id"] == best[0])
        if ts.get(theme["id"], {}).get("counted", 0) < THEME_MIN_ITEMS:
            report["notes"].append(f"테마 '{theme['id']}' 후보가 {THEME_MIN_ITEMS}건 미만 → top5로 대체")
            mode, theme = "top5", None

    # ---- 선별
    host_log: list = []
    scored_all = []
    if mode == "weekly":
        win_end = datetime.combine(day + timedelta(days=WEEKLY_WINDOW_DAYS), time(23, 59, 59), tzinfo=KST)
        pool = [c for c in eligible if c.deadline <= win_end]
        chosen, scored_all = pick(pool, day, theme, MAX_ITEMS, host_log)
        chosen.sort(key=lambda x: (x[2].deadline, -x[0]))
    elif mode == "deepdive":
        chosen, scored_all = pick(eligible, day, None, 1, host_log)
    elif mode == "theme":
        pool = [c for c in eligible if theme_match(c, theme)]
        chosen, scored_all = pick(pool, day, theme, MAX_ITEMS, host_log)
    else:                                          # top5
        chosen, scored_all = pick(eligible, day, None, MAX_ITEMS, host_log)

    if not chosen:
        print("[오류] 조건을 만족하는 공모전이 없습니다. 기준 시각·소스를 확인하세요.")
        report["excluded"] = excluded
        return 1

    # ---- 문구
    ed = load_editorial(Path(a.editorial)) if a.editorial else {}
    items, metas = [], []
    selected_report = []
    for pos, (sc, bd, c) in enumerate(chosen, 1):
        ent = editorial_for(c, ed)
        it, mt = build_item(c, ent, pos)
        items.append(it)
        metas.append(mt)
        selected_report.append({
            "position": pos, "name": c.name, "title": it["title"], "sub": it["sub"],
            "copy": mt["copy"], "deadline_kst": iso(c.deadline), "time_known": c.time_known,
            "prize": it["prize"], "prize_basis": c.prize_basis, "url": c.url, "url_source": c.url_source,
            "field": c.field, "status": c.status_raw[:120], "score": sc, "breakdown": bd,
            "theme_match": bool(theme and theme_match(c, theme)),
        })
    # 고르지 못한 후보(같은 주최 중복·점수 아래)도 기록
    picked_names = {x[2].name for x in chosen}
    for sc, bd, c in scored_all:
        if c.name not in picked_names:
            host_log.append({"name": c.name, "reason": "순위 밖", "detail": f"점수 {sc:.1f}",
                             "score": sc})
    excluded_all = excluded + host_log

    n = len(items)
    # ep_label은 미리보기 그리드 머리글에 날짜와 같이 찍히므로 짧게 날짜만 쓴다.
    ep_label = f"{day:%Y.%m.%d}"
    if mode == "theme" and theme:
        cover = {"headline": [theme["cover"][0], theme["cover"][1]], "punch": f"공모전 {n}"}
        kicker = theme["kicker"]
    elif mode == "deepdive":
        cover = {"headline": ["오늘 눈여겨볼", "공모전"], "punch": f"{n}곳"}
        kicker = f"{day.month}월 {day.day}일 {WEEKDAY_KO[day.weekday()]}요일 · 화요일 딥다이브"
    elif mode == "weekly":
        cover = {"headline": ["이번 주", "마감하는"], "punch": f"공모전 {n}"}
        kicker = f"{day.month}월 {day.day}일 {WEEKDAY_KO[day.weekday()]}요일 · 7일 안에 마감"
    else:
        cover = {"headline": ["오늘", "올라온"], "punch": f"공모전 {n}" if n > 1 else "공모전"}
        kicker = f"{day.month}월 {day.day}일 {WEEKDAY_KO[day.weekday()]}요일"

    data = {"id": date_str, "ep_label": ep_label, "published_at": f"{date_str}T09:00:00+09:00",
            "kicker": kicker, "cover": cover, "items": items}
    dm = build_dm_template(day, mode, theme, items, metas)

    report.update({
        "mode": mode, "theme": ({"id": theme["id"], "label": theme["label"]} if theme else None),
        "item_count": n, "selected": selected_report,
        "excluded_count": len(excluded_all),
        "excluded_summary": _count_reasons(excluded_all),
        "excluded": excluded_all,
        "scoring_note": ("점수의 상금 항목은 소스 공고의 상금 원문에서 자동으로 읽은 금액 기준(달러는 1,400원 환산)이라 "
                         "editorial.json이 표시 상금을 현금 기준으로 덮어쓴 항목과 다를 수 있다. 순위 판단용이며 표시에는 쓰지 않는다."),
    })

    # ---- 출력
    out_dir = Path(a.out_dir) / date_str
    print(f"\n=== 수상각 일간 선별 {date_str} ({WEEKDAY_KO[day.weekday()]}) · mode={mode}"
          + (f" · theme={theme['label']}" if theme else "") + f" · 기준 {cutoff:%H:%M} KST ===")
    print(f"후보 {len(cands)}건 → 제외 {len(excluded)}건 → 가능 {len(eligible)}건 → 선정 {n}건")
    print(f"{'#':>2} {'점수':>6} {'마감':<18} {'상금':<22} 제목 / 이름")
    for r in selected_report:
        print(f"{r['position']:>2} {r['score']:>6.1f} {r['deadline_kst'][:16].replace('T', ' ')} "
              f"{prize_text({'prize': r['prize']}):<22} {' / '.join(r['title'])}  [{r['copy']}]")
        print(f"   {r['name']}  → {r['url']}")
    if a.dry_run:
        print("\n[dry-run] 파일을 쓰지 않았습니다.")
        print(json.dumps({"selected": selected_report, "theme_scores": ts}, ensure_ascii=False, indent=1)[:4000])
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "dm_template.txt").write_text(dm, encoding="utf-8")
    (out_dir / "selection_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    print(f"\n저장: {out_dir/'data.json'}\n      {out_dir/'dm_template.txt'}\n      {out_dir/'selection_report.json'}")

    # ---- 엔진 스키마 검증 (engine/episode.py가 진실)
    ok = validate_with_engine(out_dir / "data.json")
    if not ok:
        return 2
    return 0


def _count_reasons(excluded: list) -> dict:
    out = {}
    for e in excluded:
        out[e["reason"]] = out.get(e["reason"], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def validate_with_engine(data_path: Path) -> bool:
    try:
        if str(ENGINE) not in sys.path:
            sys.path.insert(0, str(ENGINE))
        from episode import EpisodeError, load_episode          # type: ignore
    except Exception as e:
        print(f"[경고] 엔진 검증을 건너뜁니다(engine import 실패): {e}")
        return True
    try:
        ep = load_episode(data_path)
    except EpisodeError as e:
        print(f"[오류] engine/episode.py 스키마 검증 실패: {e}")
        return False
    warnings = [w for w in ep.warnings if "포스터 없음" not in w]
    for w in warnings:
        print("  [엔진 경고]", w)
    print(f"스키마 검증: PASS — {ep.id} · {len(ep.items)}건 · 표지 \"{' '.join([*ep.cover['headline'], ep.cover['punch']])}\" · "
          f"총상금 {ep.cover['total']} ({ep.cover['foot']})")
    for it in ep.items:
        print(f"  {it.rank} | {' '.join(it.title)} | {it.sub} | {it.deadline} | {it.dday}"
              + (" | 긴급" if it.urgent else ""))
    return True


if __name__ == "__main__":
    sys.exit(main())
