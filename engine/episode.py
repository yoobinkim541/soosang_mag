# -*- coding: utf-8 -*-
"""episodes/<ep>/data.json 로더·검증. 렌더러·오디오는 여기서 만든 Episode만 받는다."""
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

from core import ROOT, font
from motion import TRANSITIONS

KST = ZoneInfo("Asia/Seoul")
WEEKDAYS = "월화수목금토일"
TEXT_W = 850                               # 세로 바 옆 본문 최대 폭(릴스 기준)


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
    look: dict                  # 포스터 path(없으면 None)·tone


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


def _look(d, where, base, warnings):
    """포스터 관련 필드. 파일이 없거나 너무 작으면 경고하고 path=None(3D 숫자로 대체)."""
    tone = d.get("duotone", "none")
    if tone not in ("none", "lime", "off"):
        raise EpisodeError(f"{where}.duotone은 none / lime / off 중 하나여야 합니다: {tone!r}")
    path = base / d["poster"] if d.get("poster") else None
    if path and not path.exists():
        warnings.append(f"{where}: 포스터 {d['poster']} 없음 → 3D 순위 숫자로 대체")
        path = None
    elif path:
        with Image.open(path) as im:
            if max(im.size) < 1000:
                warnings.append(f"{where}: 포스터가 작습니다({im.width}×{im.height}, 장변 1000px 이상 필요) → 3D 순위 숫자로 대체")
                path = None
    return {"path": path, "tone": tone}


def _item(r, where, published, threshold, look):
    prize = _get(r, "prize", where, dict)
    dl = _get(r, "deadline", where, dict)
    kind = _get(prize, "kind", f"{where}.prize")
    if kind not in ("usd", "krw"):
        raise EpisodeError(f"{where}.prize.kind는 usd 또는 krw여야 합니다: {kind!r}")
    at = _kst(_get(dl, "at", f"{where}.deadline", str), f"{where}.deadline.at")
    days = (at.date() - published.date()).days
    if at < published:
        raise EpisodeError(f"{where}: 게시 시점에 이미 마감된 항목입니다({dl['at']}).")
    label = _get(dl, "label", f"{where}.deadline", str)
    timed = dl.get("time_known", True)
    item = Item(
        rank=_get(r, "rank", where, str), title=_lines(r, "title", where, 2), sub=_get(r, "sub", where, str),
        prize_kind=kind, prize_value=_get(prize, "value", f"{where}.prize", int),
        deadline=f"{at.month}.{at.day} ({WEEKDAYS[at.weekday()]}) " + (f"{at:%H:%M} {label}" if timed else f"{label} · 시각 미표기"),
        days_left=days, dday="D-DAY" if days == 0 else f"D-{days}", urgent=days <= threshold, look=look)
    for text, weight, size, maxw in [(s, "ExtraBold", 56, TEXT_W) for s in item.title] + [
            (f"NO.{item.rank} — {item.sub}", "Medium", 24, TEXT_W), (item.deadline, "Medium", 24, TEXT_W - 190),
            (fmt_prize(kind, item.prize_value), "Black", 40, TEXT_W)]:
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
    warnings = []
    items = [_item(r, f"items[{i}]", published, threshold, _look(r, f"items[{i}]", path.parent, warnings))
             for i, r in enumerate(ritems)]
    ranks = [it.rank for it in items]
    if len(set(ranks)) != len(ranks):
        raise EpisodeError(f"순위가 중복됩니다: {ranks}")

    cover = dict(_get(raw, "cover", "data", dict))
    _lines(cover, "headline", "cover", 2)
    for key in ("punch", "foot"):
        _get(cover, key, "cover", str)
    usd = sum(it.prize_value for it in items if it.prize_kind == "usd")
    if _get(cover, "total_usd", "cover", int) != usd:
        warnings.append(f"cover.total_usd({cover['total_usd']:,})가 항목 USD 합계({usd:,})와 다릅니다.")
    for s in cover["headline"]:
        _check_width(s, "ExtraBold", 56, TEXT_W, "cover.headline")
    _check_width(cover["foot"], "Medium", 24, TEXT_W, "cover.foot")
    cover["look"] = _look(cover, "cover", path.parent, warnings)
    cta = dict(_get(raw, "cta", "data", dict))
    if len(_lines(cta, "lines", "cta", 5)) != 5:
        raise EpisodeError("cta.lines는 5줄이어야 합니다.")
    cta["foot"] = _get(cta, "foot", "cta", str).replace("{base_date}", f"{published:%Y.%m.%d}")
    return Episode(
        id=_get(raw, "id", "data", str), dir=path.parent,
        label=_get(raw, "ep_label", "data", str),
        kicker=_get(raw, "kicker", "data", str), cover=cover, items=items, cta=cta,
        transitions=[_transition(cover, "cover"), *(_transition(r, f"items[{i}]") for i, r in enumerate(ritems)),
                     _transition(cta, "cta")],
        slide_size=parse_size(raw.get("slides", {}).get("size", "1080x1350")), raw=raw, warnings=warnings)
