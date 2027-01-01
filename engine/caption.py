# -*- coding: utf-8 -*-
"""data.json -> caption.txt·dm_template.txt 초안. 이미 있으면 손으로 고친 것으로 보고 건드리지 않는다."""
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


def draft_dm(ep):
    """댓글 단 사람에게 보낼 링크 모음. 며칠 뒤에 나가도 틀리지 않게 D-day는 쓰지 않는다."""
    out = [f"수상각 {ep.label} 공모전 링크와 마감일이에요.", ""]
    for it in ep.items:
        out += [f"{int(it.rank)}{'위' if it.ranked else '.'} {' '.join(it.title)} ({fmt_prize(it.prize_kind, it.prize_value)})",
                f"· {it.deadline}", *([f"· {it.url}"] if it.url else []), ""]
    return "\n".join(out + ["상금과 마감은 바뀔 수 있으니 지원 전 공식 페이지에서 꼭 확인해 주세요.", ""])


def write_texts(ep):
    for name, make in (("caption.txt", draft), ("dm_template.txt", draft_dm)):
        path = ep.dir / name
        if path.exists():
            print(f"{path} (이미 있어 그대로 둠. 새로 만들려면 지우고 다시 빌드)")
            continue
        path.write_text(make(ep), encoding="utf-8")
        print("초안", path)
        missing = [" ".join(it.title) for it in ep.items if not it.url]
        if missing and make is draft_dm:
            print(f"[경고] url이 없어 DM에 링크가 빠졌습니다: {', '.join(missing)}")
