# -*- coding: utf-8 -*-
"""data.json -> caption.txt 초안. 이미 있으면 손으로 고친 것으로 보고 건드리지 않는다."""
from episode import fmt_prize

TAGS = "#공모전 #공모전정보 #대외활동 #공모전추천"


def draft(ep):
    cv = ep.cover
    out = [f"🎬 {' '.join([*cv['headline'], cv['punch']])}", f"{ep.kicker} · {cv['foot']} {cv['total']}"
           if not cv["foot"].startswith("+") else f"{ep.kicker} · 총상금 {cv['total']} {cv['foot'].rsplit(',', 1)[0]}", ""]
    for it in ep.items:
        out += [f"{int(it.rank)}{'위' if it.ranked else '.'} {' '.join(it.title)}", f"· {it.sub}",
                f"· {'혜택' if it.prize_kind == 'text' else '상금'} {fmt_prize(it.prize_kind, it.prize_value)}",
                f"· {it.deadline} ({it.dday})", *([f"· {it.url}"] if it.url else []), ""]
    return "\n".join(out + [
        "📌 상금과 마감은 바뀔 수 있으니 지원 전 공식 페이지에서 꼭 확인해 주세요.",
        f"💬 {' '.join(ep.cta['lines'])}", "🔖 저장해 두고 마감 전에 다시 확인하세요.", "", TAGS, ""])


def write_caption(ep):
    path = ep.dir / "caption.txt"
    if path.exists():
        print(f"캡션 {path} (이미 있어 그대로 둠. 새로 만들려면 지우고 다시 빌드)")
    else:
        path.write_text(draft(ep), encoding="utf-8")
        print("캡션 초안", path)
