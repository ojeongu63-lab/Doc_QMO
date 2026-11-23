"""위치 다섯 곳과 그 위치들로 하는 두 체크 — 기본-01·02, 상세-01·02 가 함께 쓴다(나중에 추적-05 도).

한 요구사항(설계 항목)의 ID 와 이름이 문서 안 여러 자리에 적힌다. 그 자리들을 '위치'라 부른다.

    목록        요구사항 목록 표(상세: 상세설계 목록)의 ID 칸·이름 칸
    장절 제목    '이름 [ID: …]' 꼴 장절 제목
    본문 표      항목 표의 이름 칸(기본설계서는 '제목')
    추적성 표    기본설계서: 요구사항 추적성 표의 식별자·식별자명
    부록 A       상세설계서: 부록 A 의 상세설계 식별자·식별자명
    목차        목차 깊이가 항목 제목 단계 이상일 때만. 얕으면 빼고 참고 한 줄

- 표가 없거나 ID 칸이 없는 위치는 빼고 남은 곳으로 견준다(못 쓴 까닭은 skipped).
- 이름 칸이 없는 위치(AN-009 추적성 표 등)는 이름 비교(기본-01)에서만 뺀다(no_name).
- 한 위치에서 같은 ID 가 또 나오면 처음 것만 쓴다.

names_check    ID별 명칭 일치(기본-01·상세-01) — 위치마다 읽은 이름을 견준다
presence_check ID 존재·순서(기본-02·상세-02) — 위치마다 ID 가 있는지, 차례가 목록과 같은지
"""
from collections import Counter, OrderedDict

from .. import ids as iu
from ..config import CFG
from .base import K, align_of, clip, ev_row, evidence, finding, form_diff, is_tbd, out_of_order, place, result

LAST = {"AN": ("an_trace", "rq", "rq_name", "추적성 표"), "DS": ("ds_appendix", "ds", "ds_name", "부록 A")}


def own(m):
    return CFG["kind"]["own_prefix"][m["kind"]] + "-"


def table_label(m, role):
    lab = CFG["tables"][role]["label"]
    return lab.get(m["kind"], next(iter(lab.values())))


def unavailable(m, role, cols=()):
    """그 표·칸을 쓸 수 없으면 까닭, 쓸 수 있으면 None"""
    t, lab = m["tables"].get(role), table_label(m, role)
    if t is None:
        return f"표 없음: {lab}"
    if not [r for r in m["lists"].get(role, []) if "group" not in r]:
        return f"내용 행 없음: {lab}"
    cn = CFG["column_names"]
    for c in cols:
        if c not in t["cols"]:
            unk = [x["header"] for x in t.get("unknown_cols", [])]
            return f"칸 없음: {lab}의 '{cn.get(c, c)}' 칸" + (f" (모르는 칸: {', '.join(unk)})" if unk else "")
    return None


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


def own_id_locs(m):
    """그 문서가 부여한 ID(기본 RQ, 상세 DS) → 처음 나온 자리. 위치 다섯 곳(목록·장절 제목·본문 표·추적성 표/부록 A·목차)과
    역할 표의 행들(시퀀스·인터페이스·테이블 목록 등, 범위는 펼침)에서 모은다.
    옛 로직은 문서 전체 글에서 모았다 — 문서 지도에는 전체 글이 없어 이것으로 대신한다(그 문서의 ID 는 거의 다 여기 있다)."""
    pfx = own(m)
    places, _, _ = collect(m)
    seen = OrderedDict()
    for p in places:
        for i in p["seq"]:
            seen.setdefault(i, p["id_locs"][i])
    for rows in m["lists"].values():
        for r in rows:
            for key, v in r.items():
                if key.endswith("_ids"):
                    for i in v:
                        if i.startswith(pfx):
                            seen.setdefault(i, r["locs"].get(key[:-4]))
    return seen


def what(m):
    return CFG["kind"]["item_name"][m["kind"]]


# ---------------------------------------------------------------- ID별 명칭 일치 (기본-01·상세-01)
def judge_names(vals, not_ref=()):
    """위치별 이름 [(위치, 글, 자리)] → 지적거리들.
    뜻(공백을 모두 지운 글)이 갈리면 '불일치' — 기준은 가장 많은 위치가 쓴 이름(같으면 목록이 든 쪽, 그다음 먼저 나온 쪽).
    not_ref: 기준으로 삼지 않을 뜻(상세-01 함수 자리의 컴포넌트 이름). 같은 뜻 안에서 공백 모양만 다르면 '표기 차이'(형식)."""
    out = []
    groups = OrderedDict()
    for v in vals:
        groups.setdefault(K(v[1]), []).append(v)
    if len(groups) > 1:
        order = list(groups)
        cand = [g for g in order if g not in not_ref] or order
        ref = max(cand, key=lambda g: (len(groups[g]), any(v[0] == "목록" for v in groups[g]), -order.index(g)))
        others = [g for g in order if g != ref]
        rv = groups[ref]
        desc = "; ".join(f"{'·'.join(v[0] for v in groups[g])} '{clip(groups[g][0][1])}'" for g in others) \
            + f" vs {'·'.join(v[0] for v in rv)} '{clip(rv[0][1])}'"
        bad = [v for g in others for v in groups[g]]
        out.append(dict(kind="불일치", bad=[v[0] for v in bad], desc=desc,
                        groups={g: [v[0] for v in groups[g]] for g in others},
                        places=[place(v[0], v[2], v[1], True) for v in bad] + [place(v[0], v[2], v[1]) for v in rv],
                        align=align_of([(v[2], None, v[1], True) for v in bad] + [(v[2], None, v[1], False) for v in rv])))
    for g, vs in groups.items():
        clusters = []
        for v in vs:
            c = next((c for c in clusters if not form_diff(c[0][1], v[1])), None)
            (c.append(v) if c is not None else clusters.append([v]))
        if len(clusters) > 1:
            desc = " / ".join(f"{'·'.join(v[0] for v in c)} '{clip(c[0][1])}'" for c in clusters)
            bad = [v for c in clusters[1:] for v in c]
            out.append(dict(kind="표기 차이", bad=[v[0] for v in bad], desc=desc,
                            places=[place(v[0], v[2], v[1], v in bad) for c in clusters for v in c],
                            align=align_of([(v[2], None, v[1], v in bad) for c in clusters for v in c])))
    return out


def names_check(cid, m, judge=None):
    """기본-01·상세-01. judge(i, vals) → judge_names 꼴의 목록(상세설계서 테이블 이름 짝 등). 없으면 judge_names.
    지적거리의 kind: '표기 차이' 는 형식 관점, 그 밖은 label(없으면 '명칭 불일치')로 낸다."""
    places, skipped, notes = collect(m)
    for p in places:
        if p["no_name"]:
            skipped.append(f"{p['name']}에 이름 칸이 없음 — 이름 비교에서 뺌")
    use = [p for p in places if not p["no_name"]]
    cols = [p["name"] for p in use]
    ids = list(OrderedDict.fromkeys(i for p in use for i in p["seq"]))
    fs, ev, n = [], [], 0
    for i in ids:
        vals = [(p["name"], p["names"][i], p["name_locs"][i]) for p in use
                if p["names"].get(i) and not is_tbd(p["names"][i])]   # TBD 는 다른 이름이 아니라 안 쓴 것(공통-06 몫)
        seen = OrderedDict((p["name"], (p["names"].get(i) or "(이름 없음)") if i in p["id_locs"] else "(없음)") for p in use)
        at = OrderedDict((p["name"], p["name_locs"][i]) for p in use if i in p["id_locs"])
        if len(vals) < 2:
            ev.append(ev_row(i, seen, at, "비교 안 함 — 이름이 한 곳에만" if vals else "비교 안 함 — 이름 없음·TBD"))
            continue
        n += 1
        got = judge(i, vals) if judge else judge_names(vals)
        for g in got:
            if g["kind"] == "표기 차이":
                f = finding(f"{i} — {'·'.join(g['bad'])}", "표기 차이(공백): " + g["desc"], g["places"], view="형식")
            else:
                f = finding(f"{i} — {'·'.join(g['bad'])}", f"{g.get('label', '명칭 불일치')}: {g['desc']}", g["places"])
            if g.get("align"):
                f["align"] = g["align"]
            fs.append(f)
        verdict = " · ".join(dict.fromkeys(g.get("label", "명칭 불일치") if g["kind"] != "표기 차이" else "표기 차이"
                                           for g in got)) or "같음"
        ev.append(ev_row(i, seen, at, verdict, [c for g in got for c in g["bad"]]))
    used = "·".join(cols)
    return result(cid, fs, summary=f"{used} 에서 이름이 둘 이상 있는 {what(m)} {n}개 비교",
                  skipped=skipped, notes=notes, performed=bool(use),
                  evidence=evidence(cols, ev, f"{what(m)} ID 마다 {used} 에서 읽은 이름을 견줌 — 공백을 모두 지우고 같으면 같은 이름, "
                                              "공백 모양만 다르면 표기 차이"))


# ---------------------------------------------------------------- ID 존재·순서 (기본-02·상세-02)
def presence_check(cid, m):
    places, skipped, notes = collect(m)
    cols = [p["name"] for p in places]
    ids = list(OrderedDict.fromkeys(i for p in places if p["name"] != "목차" for i in p["seq"]))
    in_body = next((p for p in places if p["name"] == "장절 제목"), None)

    def got(p, i):
        return p["names"].get(i) or "있음"

    fs, missing, disorder = [], {}, {}
    for i in ids:
        kd = iu.kind_of(i)
        miss = [p for p in places if i not in p["id_locs"] and kd not in p["skip_kinds"]]
        if not miss:
            continue
        missing[i] = [p["name"] for p in miss]
        names = [p["name"] + ("(미갱신 — 본문 절은 있음)" if p["name"] == "목차" and in_body and i in in_body["id_locs"] else "")
                 for p in miss]
        have = [p for p in places if i in p["id_locs"]]
        desc = f"{', '.join(names)}에 없음 — 있는 곳: {', '.join(p['name'] for p in have)}"
        fs.append(finding(i, desc, [place(p["name"], p["id_locs"][i], got(p, i)) for p in have]
                          + [place(p["name"], None, "(없음)", True) for p in miss]))
    ref = next((p for p in places if p["name"] == "목록" and p["seq"]), None) or next((p for p in places if p["seq"]), None)
    if ref:
        for p in places:
            if p is ref:
                continue
            out = out_of_order(ref["seq"], p["seq"])
            for i in out:
                disorder.setdefault(i, []).append(p["name"])
            if out:
                fs.append(finding(f"{ref['name']} ↔ {p['name']}",
                                  f"순서가 다름 — {p['name']}의 {len(out)}개가 {ref['name']} 차례를 벗어남: {', '.join(out)}",
                                  [place(p["name"], p["id_locs"][i], f"{i} {p['names'].get(i, '')}", True) for i in out]))
    ev = []
    for i in ids:
        kd = iu.kind_of(i)
        seen = OrderedDict((p["name"], got(p, i) if i in p["id_locs"]
                            else "(안 봄 — 항목 표를 알아보지 못한 종류)" if kd in p["skip_kinds"] else "(없음)") for p in places)
        parts = ([f"없음: {', '.join(missing[i])}"] if i in missing else []) + \
                ([f"차례 다름: {', '.join(disorder[i])}"] if i in disorder else [])
        ev.append(ev_row(i, seen, OrderedDict((p["name"], p["id_locs"][i]) for p in places if i in p["id_locs"]),
                         " / ".join(parts) or "모두 있음", missing.get(i, []) + disorder.get(i, [])))
    used = " · ".join(f"{p['name']} {len(p['seq'])}" for p in places)
    return result(cid, fs, summary=f"위치별 {what(m)} ID 수: {used} (목차를 뺀 합집합 {len(ids)}개)",
                  skipped=skipped, notes=notes, performed=bool(places),
                  evidence=evidence(cols, ev, f"{what(m)} ID 마다 {'·'.join(cols)} 에 있는지, 차례가 "
                                              f"{ref['name'] if ref else '목록'}과 같은지 봄(차례는 최장 공통 부분열로)"))
