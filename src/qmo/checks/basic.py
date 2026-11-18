"""기본설계서 내 체크 기본-01 ~ 기본-04 — 기본설계서에만 돌린다.

로직은 기존 검토 로직(reference/09_체크별_로직.md 1장, 옛 도구 checks/basic.py·places.py)을 따른다. 코드는 새로 짰다.
"""
from collections import OrderedDict, defaultdict

from ..config import CFG
from .base import K, check, clip, ev_row, evidence, finding, form_diff, place, result
from .places import names_check, presence_check, table_label

GROUP = "기본설계서 내"


# ---------------------------------------------------------------- 기본-01·02 — 위치 다섯 곳(places.py)
@check("기본-01", GROUP, "구조", "ID별 명칭 일치", "AN")
def b01(m):
    return names_check("기본-01", m)


@check("기본-02", GROUP, "구조", "ID 존재·순서", "AN")
def b02(m):
    return presence_check("기본-02", m)


# ---------------------------------------------------------------- 기본-03 본문 표 출처 ↔ 추적성 표 출처
def lines(x):
    return [ln for ln in (x or "").split("\n") if ln.strip()]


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


@check("기본-03", GROUP, "추적성", "본문 표 출처 ↔ 추적성 표 출처", "AN")
def b03(m):
    why = unavailable(m, "an_trace", ("source", "rq"))
    if why:
        return result("기본-03", skipped=[why], performed=False, summary="추적성 표의 출처를 읽지 못해 견주지 못함")
    rows = [r for r in m["lists"]["an_trace"] if "group" not in r]
    share = defaultdict(int)
    for r in rows:
        share[r["locs"].get("source")] += 1
    trace, merged = OrderedDict(), set()
    for r in rows:
        v, loc = r.get("source", ""), r["locs"].get("source")
        for i in sorted(x for x in r.get("rq_ids", []) if x.startswith("RQ-")):
            # 출처 칸을 세로로 합쳐 여러 요구사항에 한 번 적었으면, 덮은 요구사항 각각의 출처로 본다
            if share[loc] > 1:
                merged.add(i)
            e = trace.setdefault(i, {"vals": [], "loc": loc})
            if v.strip() and v not in e["vals"]:
                e["vals"].append(v)
    A, B = "본문 표 출처", "추적성 표 출처"
    body = [i for i, it in m["items"].items() if i.startswith("RQ-") and it["table"]]
    fs, ev, n = [], [], 0
    for i in list(trace) + [x for x in body if x not in trace]:
        it = m["items"].get(i)
        if i not in trace:
            src = it["source"]
            ev.append(ev_row(i, {A: src["text"] if src else "", B: "(없음)"}, {A: src["loc"] if src else it["table"]},
                             "비교 안 함 — 추적성 표에 없음(기본-02 가 봄)", [B]))
            continue
        b, wb = "\n".join(trace[i]["vals"]), trace[i]["loc"]
        if not it or not it["table"]:
            ev.append(ev_row(i, {A: "(없음)", B: b}, {B: wb}, "비교 안 함 — 본문 항목 표 없음(기본-02 가 봄)", [A]))
            continue
        src = it["source"]
        a, wa = (src["text"], src["loc"]) if src else ("", it["table"])
        n += 1
        note = " (추적성 표는 출처 칸을 여러 요구사항 줄에 걸쳐 합쳐 적음)" if i in merged else ""
        same = K(a) == K(b) or sorted(K(x) for x in lines(a)) == sorted(K(x) for x in lines(b))
        spaced = same and K(a) == K(b) and form_diff(a, b)
        pl = [place(A, wa, a or "(빈칸)", not same or spaced), place(B, wb, b or "(빈칸)", not same or spaced)]
        if not same:
            fs.append(finding(i, f"출처 불일치: 본문 표 '{clip(a) or '(빈칸)'}' vs 추적성 표 '{clip(b) or '(빈칸)'}'{note}", pl))
        elif spaced:
            fs.append(finding(i, f"표기 차이(공백): 본문 표 '{clip(a)}' / 추적성 표 '{clip(b)}'{note}", pl, view="형식"))
        verdict = "출처 불일치" if not same else "표기 차이" if spaced else "같음"
        ev.append(ev_row(i, {A: a or "(빈칸)", B: b or "(빈칸)"}, {A: wa, B: wb},
                         verdict + (" — 추적성 표 합친 칸" if note else ""), [] if verdict == "같음" else [A, B]))
    return result("기본-03", fs, summary=f"본문 표와 추적성 표 두 곳에 모두 있는 요구사항 {n}개 비교",
                  evidence=evidence([A, B], ev, "요구사항마다 본문 항목 표의 출처 칸과 요구사항 추적성 표의 출처 칸을 견줌 — "
                                                "공백을 지우고 같거나, 줄로 나눠 차례 없이 같으면 같음"))


# ---------------------------------------------------------------- 기본-04 우선순위 값 정의 ↔ 사용
@check("기본-04", GROUP, "구조", "우선순위 값 정의 ↔ 사용", "AN")
def b04(m):
    why = unavailable(m, "priority_def", ("value",))
    if why:
        return result("기본-04", skipped=[why], performed=False, summary="우선순위 정의표를 읽지 못해 견주지 못함")
    defined, def_at = [], {}
    for r in m["lists"]["priority_def"]:
        v = K(r.get("value", "")) if "group" not in r else ""
        if v and v not in def_at:
            defined.append(v)
            def_at[v] = (r["row"], r["locs"].get("value"))
    used = defaultdict(list)
    for i, it in sorted(m["items"].items()):
        if i.startswith("RQ-") and it["table"]:
            f = it["fields"].get("우선순위")
            used[K(f["text"]) if f else ""].append((i, f["loc"] if f else it["table"]))
    A, B = "본문 표 우선순위", "우선순위 정의표"
    fs, ev = [], []
    for v, its in sorted(used.items()):
        ok = v in def_at
        for i, loc in its:
            ev.append(ev_row(i, {A: v or "(빈칸)", B: f"정의됨 ({def_at[v][0]}행)" if ok else f"정의 안 됨 — 정의는 {', '.join(defined)}"},
                             {A: loc, **({B: def_at[v][1]} if ok else {})}, "정의된 값" if ok else "정의 안 된 값", [] if ok else [A, B]))
        if not ok:
            fs.append(finding(f"우선순위 '{v or '(빈칸)'}'",
                              f"우선순위 정의표({', '.join(defined)})에 없는 값 — 요구사항 {len(its)}개: {', '.join(i for i, _ in its)}",
                              [place(A, loc, f"{i} {v or '(빈칸)'}", True) for i, loc in its]))
    use = ", ".join(f"{v or '(빈칸)'} {len(x)}" for v, x in sorted(used.items()))
    return result("기본-04", fs, summary=f"정의 {', '.join(defined)} / 사용 {use}",
                  evidence=evidence([A, B], ev, "요구사항 항목 표마다 우선순위 칸의 값을 읽어, 우선순위 정의표 첫 칸에 있는 값인지 봄(공백 무시)"))
