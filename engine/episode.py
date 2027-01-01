# -*- coding: utf-8 -*-
"""episodes/<ep>/data.json 로더·검증. 렌더러·오디오는 여기서 만든 Episode만 받는다."""
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

from core import ROOT, font
from motion import TRANSITIONS

KST = ZoneInfo("Asia/Seoul")
WEEKDAYS = "월화수목금토일"
TEXT_W = 888                               # 본문 최대 폭(릴스 기준)


COUNTS = ["", "한", "두", "세", "네", "다섯"]
# data.json에 없으면 쓰는 값. 회차 파일에는 내용만 적고, 바꾸고 싶은 항목만 덮어쓴다.
AUDIO = {"bed": "audio/gen_bgm.wav", "auto_detect": True, "tolerance_ms": 10,
         "sections_beats": {"cover": 4, "item": 8, "cta": 8}}
CTA = {"lines": ["댓글에", "'공모전'", "남기면", "{count} 곳 링크와 마감일을", "DM으로 보내드려요"],
       "foot": "D-day는 {base_date} 기준"}


class EpisodeError(Exception):
    """data.json이 잘못됐을 때. 메시지는 그대로 사용자에게 보여 준다."""


@dataclass
class Item:
    rank: str
    title: list
    sub: str                    # 한 줄 소개
    prize_kind: str
    prize_value: int
    deadline: str               # "1.11 (월) 16:59 보드 신청 마감"
    days_left: int
    dday: str
    urgent: bool
    poster: Path                # 없으면 None, --guide면 빈 자리에 적을 이름(str)
    ranked: bool                # False면 순위 없이 소개(매일 회차)
    url: str                    # 공식 페이지(캡션용, 선택)

    @property
    def sub_line(self):
        return f"{int(self.rank)}위  {self.sub}" if self.ranked else self.sub


@dataclass
class Episode:
    id: str
    dir: Path
    label: str
    kicker: str
    cover: dict
    items: list
    cta: dict
    transitions: list           # 장면별 (이름, 길이). 첫 장면 값은 쓰이지 않는다
    slide_size: tuple
    raw: dict
    warnings: list


def fit_size(text, weight, size, maxw, minsize=40):
    s = size
    while s > minsize and font(weight, s).getlength(text) > maxw:
        s -= 2
    return s


def fmt_prize(kind, v):
    """usd는 달러, krw는 만 원 단위 정수, text는 상금 대신 쓸 문구. 1억 원이 넘으면 '1억 5,000만 원'으로 끊는다."""
    if kind == "text":
        return v
    if kind == "usd":
        return f"${v:,}"
    eok, man = divmod(v, 10000)
    return " ".join(([f"{eok:,}억"] if eok else []) + ([f"{man:,}만"] if man or not eok else [])) + " 원"


def total_prize(items):
    """표지의 (큰 숫자, 아래 한 줄). 달러가 있으면 달러를 크게, 원화는 아래 줄에 더한다.
    상금이 걸린 곳이 하나도 없으면 가장 빠른 마감을 보여 준다."""
    paid = [it for it in items if it.prize_kind != "text"]
    if not paid:
        return min(items, key=lambda it: it.days_left).dday, "가장 빠른 마감"
    sums = {k: sum(it.prize_value for it in paid if it.prize_kind == k) for k in ("usd", "krw")}
    kinds = [k for k in sums if sums[k]]
    where = f"{COUNTS[len(paid)]} 곳 총상금" if len(paid) > 1 else "총상금"
    if len(kinds) == 2:
        return fmt_prize("usd", sums["usd"]), f"+ {fmt_prize('krw', sums['krw'])}, {where}"
    return fmt_prize(kinds[0], sums[kinds[0]]), where


def parse_size(s):
    if s not in ("1080x1350", "1080x1440"):
        raise EpisodeError(f"슬라이드 크기는 1080x1350 또는 1080x1440만 지원합니다: {s}")
    return tuple(int(v) for v in s.split("x"))


def resolve(arg):
    """'ep01' 또는 data.json 경로 -> data.json Path"""
    p = Path(arg)
    return p if p.suffix == ".json" else Path(ROOT) / "episodes" / arg / "data.json"


def _get(d, key, where, typ=None):
    if key not in d:
        raise EpisodeError(f"{where}.{key} 값이 없습니다.")
    if typ and not isinstance(d[key], typ):
        raise EpisodeError(f"{where}.{key} 형식이 잘못됐습니다: {d[key]!r}")
    return d[key]


def _kst(text, where):
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        raise EpisodeError(f"{where}: ISO 날짜가 아닙니다: {text!r}") from None
    if dt.tzinfo is None:
        raise EpisodeError(f"{where}: 시간대가 없습니다(+09:00을 붙이세요): {text!r}")
    return dt.astimezone(KST)


def _lines(d, key, where, n):
    v = _get(d, key, where, list)
    if not 1 <= len(v) <= n or not all(isinstance(s, str) for s in v):
        raise EpisodeError(f"{where}.{key}는 1~{n}줄의 문자열 목록이어야 합니다.")
    return v


def _check_width(text, weight, minsize, maxw, where):
    w = font(weight, minsize).getlength(text)
    if w > maxw:
        raise EpisodeError(f"{where}: 최소 크기({minsize}px)에서도 {maxw}px를 넘습니다({w:.0f}px): {text!r}")


def _transition(d, where, default):
    tr = d.get("transition", {"type": default})
    name = tr.get("type")
    if name not in TRANSITIONS:
        raise EpisodeError(f"{where}.transition.type은 {' / '.join(TRANSITIONS)} 중 하나여야 합니다: {name!r}")
    return name, tr.get("dur_s", TRANSITIONS[name][1])


def _poster(d, name, where, base, warnings, guide, required=True):
    """카드에 넣을 포스터 파일 Path. 없으면 None(포스터 없는 배치), guide면 빈 자리에 적을 파일 이름(str).

    posters/에서 이름이 순위로 시작하는 이미지(04.jpg, 04_아무이름.png)를 찾는다. "poster"에 경로를 적으면 그 파일을,
    null을 적으면 파일이 있어도 쓰지 않는다."""
    if "poster" in d and not d["poster"]:
        return None
    slot = d.get("poster", f"posters/{name}.jpg")
    if "poster" in d:
        found = [base / slot] if (base / slot).exists() else []
    else:
        found = sorted(p for p in (base / "posters").glob(f"{name}*")
                       if re.fullmatch(rf"{re.escape(name)}([_-].*)?\.(jpe?g|png|webp)", p.name, re.I))
    if len(found) > 1:
        raise EpisodeError(f"{where}: 포스터가 여러 장입니다: {', '.join(p.name for p in found)}")
    why = f"포스터 없음({slot})"
    if found:
        with Image.open(found[0]) as im:
            if max(im.size) >= 1000:
                return found[0]
            why = f"포스터가 작음({found[0].name} {im.width}×{im.height}, 긴 변 1000px 이상 필요)"
    elif not required and "poster" not in d:
        return None
    warnings.append(f"{where}: {why} → 포스터 없는 배치로 그립니다.")
    return slot if guide else None


def _already(path, items):
    """다른 회차에서 이미 소개한 공모전이면 경고한다(제목 또는 url이 같은 것)."""
    mine = {k: it for it in items for k in ("".join(it.title).replace(" ", "").lower(), it.url) if k}
    out = []
    for other in sorted(Path(ROOT, "episodes").glob("*/data.json")):
        if other == path:
            continue
        for r in json.loads(other.read_text(encoding="utf-8")).get("items", []):
            hit = mine.get("".join(r["title"]).replace(" ", "").lower()) or mine.get(r.get("url") or None)
            if hit:
                out.append(f"이미 소개한 공모전입니다: {' '.join(hit.title)} ({other.parent.name})")
    return out


def _item(r, i, where, published, threshold, poster):
    prize = _get(r, "prize", where, dict)
    dl = _get(r, "deadline", where, dict)
    kind = _get(prize, "kind", f"{where}.prize")
    if kind not in ("usd", "krw", "text"):
        raise EpisodeError(f"{where}.prize.kind는 usd, krw, text 중 하나여야 합니다: {kind!r}")
    if kind == "text":
        _get(prize, "value", f"{where}.prize", str)
    elif _get(prize, "value", f"{where}.prize", int) <= 0:
        raise EpisodeError(f"{where}.prize.value는 1 이상이어야 합니다(원화는 만 원 단위).")
    at, timed = _get(dl, "at", f"{where}.deadline", str), dl.get("time_known", True)
    if len(at) == 10:                       # 날짜만 적으면 그날까지, 시각 미표기
        at, timed = at + "T23:59:00+09:00", False
    at = _kst(at, f"{where}.deadline.at")
    days = (at.date() - published.date()).days
    if at < published:
        raise EpisodeError(f"{where}: 게시 시점에 이미 마감된 항목입니다({dl['at']}).")
    label = _get(dl, "label", f"{where}.deadline", str)
    item = Item(
        rank=_get(r, "rank", where, str) if "rank" in r else f"{i + 1:02d}", title=_lines(r, "title", where, 2), sub=_get(r, "sub", where, str),
        prize_kind=kind, prize_value=prize["value"],
        deadline=f"{at.month}.{at.day} ({WEEKDAYS[at.weekday()]}) " + (f"{at:%H:%M} {label}" if timed else f"{label} · 시각 미표기"),
        days_left=days, dday="D-DAY" if days == 0 else f"D-{days}", urgent=days <= threshold, poster=poster,
        ranked="rank" in r, url=r.get("url", ""))
    for text, weight, size, maxw in [(s, "ExtraBold", 56, TEXT_W) for s in item.title] + [
            (item.sub_line, "SemiBold", 24, TEXT_W), (item.deadline, "SemiBold", 24, TEXT_W - 190),
            (fmt_prize(kind, item.prize_value), "ExtraBold", 40, TEXT_W)]:
        _check_width(text, weight, size, maxw, where)
    return item


def load_episode(path, guide=False):
    path = Path(path).resolve()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise EpisodeError(f"파일이 없습니다: {path}") from None
    except json.JSONDecodeError as e:
        raise EpisodeError(f"JSON 문법 오류 {path}:{e.lineno} — {e.msg}") from None
    # 폴더 이름이 날짜(episodes/2027-01-02)면 매일 회차: items만 적어도 나머지를 채운다
    if re.fullmatch(r"\d{4}-\d\d-\d\d", path.parent.name):
        day = _kst(f"{path.parent.name}T09:00:00+09:00", "폴더 이름")
        n = len(raw.get("items", []))
        raw = {"id": path.parent.name, "ep_label": f"{day:%Y.%m.%d}", "published_at": day.isoformat(),
               "kicker": f"{day.month}월 {day.day}일 {WEEKDAYS[day.weekday()]}요일",
               "cover": {"headline": ["오늘", "올라온"], "punch": f"공모전 {n}" if n > 1 else "공모전"}, **raw}
    published = _kst(_get(raw, "published_at", "data", str), "published_at")
    threshold = raw.get("urgent_threshold_days", 3)
    ritems = _get(raw, "items", "data", list)
    if not 1 <= len(ritems) <= 5:
        raise EpisodeError(f"items는 1~5개여야 합니다: {len(ritems)}개")
    warnings = []
    items = [_item(r, i, f"items[{i}]", published, threshold, _poster(r, str(r.get("rank", f"{i + 1:02d}")), f"items[{i}]", path.parent, warnings, guide))
             for i, r in enumerate(ritems)]
    ranks = [it.rank for it in items]
    if len(set(ranks)) != len(ranks):
        raise EpisodeError(f"순위가 중복됩니다: {ranks}")

    if len({it.ranked for it in items}) > 1:
        raise EpisodeError("rank는 모든 항목에 적거나 모두 빼야 합니다.")
    warnings += _already(path, items)
    cover = dict(_get(raw, "cover", "data", dict))
    _lines(cover, "headline", "cover", 2)
    _get(cover, "punch", "cover", str)
    cover["total"], foot = total_prize(items)
    cover.setdefault("foot", foot)
    for s in [*cover["headline"], cover["punch"]]:
        _check_width(s, "ExtraBold", 56, TEXT_W, "cover.headline")
    _check_width(cover["foot"], "SemiBold", 24, TEXT_W, "cover.foot")
    cover["slot"] = _poster(cover, "cover", "cover", path.parent, warnings, guide, required=False)
    cta = {**CTA, **raw.get("cta", {})}
    if len(_lines(cta, "lines", "cta", 5)) != 5:
        raise EpisodeError("cta.lines는 5줄이어야 합니다.")
    fill = lambda t: t.replace("{base_date}", f"{published:%Y.%m.%d}").replace("{count}", COUNTS[len(items)])
    cta["lines"], cta["foot"] = [fill(t) for t in cta["lines"]], fill(cta["foot"])
    # 드롭은 두 번째 카드에 맞춘다(하나뿐이면 첫 카드)
    raw["audio"] = {**AUDIO, "drop_item_rank": items[min(1, len(items) - 1)].rank, **raw.get("audio", {})}
    return Episode(
        id=_get(raw, "id", "data", str), dir=path.parent,
        label=_get(raw, "ep_label", "data", str),
        kicker=_get(raw, "kicker", "data", str), cover=cover, items=items, cta=cta,
        transitions=[_transition(cover, "cover", "slide_up"),
                     *(_transition(r, f"items[{i}]", "wipe_left" if i else "slide_up") for i, r in enumerate(ritems)),
                     _transition(cta, "cta", "slide_up")],
        slide_size=parse_size(raw.get("slides", {}).get("size", "1080x1350")), raw=raw, warnings=warnings)
