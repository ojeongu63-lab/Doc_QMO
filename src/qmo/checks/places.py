"""위치 다섯 곳 — 기본-01·02(나중에 상세-01·02, 추적-05)가 함께 쓴다.

한 요구사항(설계 항목)의 ID 와 이름이 문서 안 여러 자리에 적힌다. 그 자리들을 '위치'라 부른다.

    목록        요구사항 목록 표(상세: 상세설계 목록)의 ID 칸·이름 칸
    장절 제목    '이름 [ID: …]' 꼴 장절 제목
    본문 표      항목 표의 이름 칸(기본설계서는 '제목')
    추적성 표    기본설계서 요구사항 추적성 표의 식별자·식별자명 (상세설계서는 부록 A — 상세 체크 때 더함)
    목차        목차 깊이가 항목 제목 단계 이상일 때만. 얕으면 빼고 참고 한 줄

- 표가 없거나 ID 칸이 없는 위치는 빼고 남은 곳으로 견준다(못 쓴 까닭은 skipped).
- 이름 칸이 없는 위치(AN-009 추적성 표 등)는 이름 비교(기본-01)에서만 뺀다(no_name).
- 한 위치에서 같은 ID 가 또 나오면 처음 것만 쓴다.
"""
from collections import Counter, OrderedDict

from .. import ids as iu
from ..config import CFG

LAST = {"AN": ("an_trace", "rq", "rq_name", "추적성 표")}


def own(m):
    return CFG["kind"]["own_prefix"][m["kind"]] + "-"


def table_label(m, role):
    lab = CFG["tables"][role]["label"]
    return lab.get(m["kind"], next(iter(lab.values())))


def item_level(m):
    """항목 제목이 보통 놓이는 단계(가장 흔한 단계)"""
    lv = {s["loc"]: s["level"] for s in m["sections"]}
    c = Counter(lv[it["section_loc"]] for i, it in m["items"].items() if i.startswith(own(m)))
    return c.most_common(1)[0][0] if c else None


def toc_place(m):
    """목차를 위치로 넣을지 → (넣나, 넣지 않을 때 참고 글).
    목차 깊이는 목차 줄의 가장 깊은 단계로 본다(옛 도구는 목차 필드의 설정 깊이를 읽었다)."""
    what = CFG["kind"]["item_name"][m["kind"]]
    if not m.get("toc") or not m["toc"]["entries"]:
        return False, "목차 없음 — 목차는 비교에서 뺌"
    lv, depth = item_level(m), m["toc"]["depth"]
    if lv and depth < lv:
        return False, f"목차가 {depth}단계까지라 {what} 제목({lv}단계)이 목차에 없음 — 목차는 비교에서 뺌"
    return True, ""


def new_place(name):
    return OrderedDict(name=name, seq=[], names={}, name_locs={}, id_locs={}, no_name=False, skip_kinds=[])


def add(p, pfx, i, name, name_loc, id_loc):
    if i and i.startswith(pfx) and i not in p["id_locs"]:
        p["seq"].append(i)
        p["names"][i] = (name or "").strip()
        p["name_locs"][i] = name_loc or id_loc
        p["id_locs"][i] = id_loc or name_loc


def collect(m):
    """→ (위치 목록, 못 쓴 위치와 까닭, 참고)"""
    pfx = own(m)
    places, skipped, notes = [], [], []
    title_of = {s["loc"]: s["title"] for s in m["sections"]}

    # 1 목록 — 칸에 ID 가 하나만 든 줄만(옛 로직: 칸 글 전체가 ID 일 때)
    t = m["tables"].get("item_list")
    if t is None:
        skipped.append(f"표 없음: {table_label(m, 'item_list')} — 목록 위치를 뺌")
    else:
        p = new_place("목록")
        places.append(p)
        for r in m["lists"]["item_list"]:
            if "group" in r:
                continue
            ids = [i for i in r.get("id_ids", []) if i.startswith(pfx)]
            if len(ids) == 1 and iu.k(r["id"]) == ids[0]:
                add(p, pfx, ids[0], r.get("name", ""), r["locs"].get("name"), r["locs"].get("id"))

    # 2 장절 제목 — '이름 [ID: …]' 꼴이 아니면 이름은 빈칸(ID 만 셈)
    p = new_place("장절 제목")
    places.append(p)
    for i, it in m["items"].items():
        add(p, pfx, i, iu.title_name(title_of.get(it["section_loc"], "")), it["section_loc"], it["section_loc"])

    # 3 본문 표 — 항목 표를 하나도 알아보지 못한 종류는 이 위치에서 그 종류를 뺀다
    p = new_place("본문 표")
    places.append(p)
    mine = [it for i, it in m["items"].items() if i.startswith(pfx)]
    for it in mine:
        if it["table"]:
            add(p, pfx, it["id"], it["table_name"] or "", it.get("table_name_loc"), it["table"])
    have = {it["kind"] for it in mine if it["table"]}
    for kd in sorted({it["kind"] for it in mine} - have):
        p["skip_kinds"].append(kd)
        skipped.append(f"항목 표를 알아보지 못함: {kd} — 그 종류는 본문 표 위치를 뺌")

    # 4 추적성 표
    role, c_id, c_name, label = LAST[m["kind"]]
    t = m["tables"].get(role)
    if t is None or c_id not in t["cols"]:
        why = f"표 없음: {table_label(m, role)}" if t is None else f"칸 없음: {table_label(m, role)}의 식별자 칸"
        skipped.append(f"{why} — {label} 위치를 뺌")
    else:
        p = new_place(label)
        places.append(p)
        p["no_name"] = c_name not in t["cols"]
        for r in m["lists"][role]:
            if "group" in r:
                continue
            for i in sorted(r.get(c_id + "_ids", [])):
                add(p, pfx, i, r.get(c_name, ""), r["locs"].get(c_name), r["locs"].get(c_id))

    # 5 목차
    use, why = toc_place(m)
    if use:
        p = new_place("목차")
        places.append(p)
        for e in m["toc"]["entries"]:
            _, i = iu.read_title(e["title"])
            add(p, pfx, i, iu.title_name(e["title"]), e["loc"], e["loc"])
    else:
        notes.append(why)
    return places, skipped, notes
