# -*- coding: utf-8 -*-
"""episodes/<ep>/data.json 로더·검증. 렌더러·오디오는 여기서 만든 Episode만 받는다."""
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core import ROOT, font
from motion import TRANSITIONS

KST = ZoneInfo("Asia/Seoul")
WEEKDAYS = "월화수목금토일"
CW = 936                                   # 콘텐츠 폭(좌우 72px)


class EpisodeError(Exception):
    """data.json이 잘못됐을 때. 메시지는 그대로 사용자에게 보여 준다."""


@dataclass
class Item:
    rank: str
    tag: str
    host: list
    title: list
    prize_kind: str
    prize_value: int
    prize_size: int
    prize_note: str
    dl_label: str
    dl_date: str
    point: list
    days_left: int
    dday: str
    urgent: bool
    raw: dict


@dataclass
class Episode:
    id: str
    dir: Path
    ep_label: str
    brand: str
    kicker: str
    cover: dict
    items: list
    cta: dict
    transitions: list          # 장면별 (이름, 길이). 첫 장면 값은 쓰이지 않는다
    dday_note: str
    slide_size: tuple
    raw: dict
    warnings: list


def fit_size(text, weight, size, maxw, minsize=40):
    s = size
    while s > minsize and font(weight, s).getlength(text) > maxw:
        s -= 2
    return s


def fmt_prize(kind, v):
    return f"${int(v):,}" if kind == "usd" else f"{int(v):,}만 원"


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


def _transition(d, where):
    tr = d.get("transition", {"type": "slide_up"})
    name = tr.get("type")
    if name not in TRANSITIONS:
        raise EpisodeError(f"{where}.transition.type은 {' / '.join(TRANSITIONS)} 중 하나여야 합니다: {name!r}")
    return name, tr.get("dur_s", TRANSITIONS[name][1])


def _item(r, where, published, threshold):
    prize = _get(r, "prize", where, dict)
    dl = _get(r, "deadline", where, dict)
    kind = _get(prize, "kind", f"{where}.prize")
    if kind not in ("usd", "krw"):
        raise EpisodeError(f"{where}.prize.kind는 usd 또는 krw여야 합니다: {kind!r}")
    at = _kst(_get(dl, "at", f"{where}.deadline", str), f"{where}.deadline.at")
    display = _get(dl, "display", f"{where}.deadline", str)
    expect = f"{at:%Y.%m.%d} ({WEEKDAYS[at.weekday()]})" + (f" {at:%H:%M}" if dl.get("time_known", True) else "")
    if display != expect:
        raise EpisodeError(f"{where}.deadline: display {display!r}가 at({expect})과 다릅니다.")
    days = (at.date() - published.date()).days
    if at < published:
        raise EpisodeError(f"{where}: 게시 시점에 이미 마감된 항목입니다({display}).")
    item = Item(
        rank=_get(r, "rank", where, str), tag=_get(r, "tag", where, str),
        host=_lines(r, "host", where, 2), title=_lines(r, "title", where, 2),
        prize_kind=kind, prize_value=_get(prize, "value", f"{where}.prize", int),
        prize_size=prize.get("size", 168), prize_note=_get(prize, "note", f"{where}.prize", str),
        dl_label=_get(dl, "label", f"{where}.deadline", str), dl_date=display,
        point=_lines(r, "point", where, 2),
        days_left=days, dday="D-DAY" if days == 0 else f"D-{days}", urgent=days <= threshold, raw=r)
    for text, weight, size, maxw in (
            [(s, "Medium", 24, 520) for s in item.host]
            + [(s, "ExtraBold", 56, CW) for s in item.title]
            + [(s, "Regular", 30, CW) for s in item.point]
            + [(item.prize_note, "Medium", 26, CW), (item.dl_label, "SemiBold", 18, 560),
               (fmt_prize(kind, item.prize_value), "Black", item.prize_size, CW)]):
        _check_width(text, weight, size, maxw, where)
    return item


def load_episode(path):
    path = Path(path).resolve()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise EpisodeError(f"파일이 없습니다: {path}") from None
    except json.JSONDecodeError as e:
        raise EpisodeError(f"JSON 문법 오류 {path}:{e.lineno} — {e.msg}") from None
    published = _kst(_get(raw, "published_at", "data", str), "published_at")
    threshold = raw.get("urgent_threshold_days", 3)
    ritems = _get(raw, "items", "data", list)
    if not 1 <= len(ritems) <= 5:
        raise EpisodeError(f"items는 1~5개여야 합니다: {len(ritems)}개")
    items = [_item(r, f"items[{i}]", published, threshold) for i, r in enumerate(ritems)]
    ranks = [it.rank for it in items]
    if len(set(ranks)) != len(ranks):
        raise EpisodeError(f"순위가 중복됩니다: {ranks}")

    warnings = []
    cover = dict(_get(raw, "cover", "data", dict))
    _lines(cover, "headline", "cover", 2)
    soonest = min(items, key=lambda it: it.days_left)
    for key in ("punch", "total_label", "total_krw_line", "fx_note", "urgent_chip"):
        _get(cover, key, "cover", str)
    cover["urgent_chip"] = cover["urgent_chip"].replace("{min_dday}", soonest.dday)
    usd = sum(it.prize_value for it in items if it.prize_kind == "usd")
    if _get(cover, "total_usd", "cover", int) != usd:
        warnings.append(f"cover.total_usd({cover['total_usd']:,})가 항목 USD 합계({usd:,})와 다릅니다.")
    for s in cover["headline"]:
        _check_width(s, "ExtraBold", 40, CW, "cover.headline")
    _check_width(cover["fx_note"], "SemiBold", 26, CW, "cover.fx_note")
    cta = _get(raw, "cta", "data", dict)
    if len(_lines(cta, "lines", "cta", 5)) != 5 or len(_lines(cta, "notes", "cta", 2)) != 2:
        raise EpisodeError("cta.lines는 5줄, cta.notes는 2줄이어야 합니다.")
    return Episode(
        id=_get(raw, "id", "data", str), dir=path.parent,
        ep_label=_get(raw, "ep_label", "data", str), brand=_get(raw, "brand", "data", str),
        kicker=_get(raw, "kicker", "data", str), cover=cover, items=items, cta=cta,
        transitions=[_transition(cover, "cover"), *(_transition(r, f"items[{i}]") for i, r in enumerate(ritems)),
                     _transition(cta, "cta")],
        dday_note=f"D-day는 {published:%Y.%m.%d} 기준",
        slide_size=parse_size(raw.get("slides", {}).get("size", "1080x1350")), raw=raw, warnings=warnings)
