"""컴포넌트 짝 — 상세-03·05 가 함께 쓴다(상세-01 의 '함수 자리의 컴포넌트 이름'도).

컴포넌트는 ID 가 없다. 그래서 먼저 컴포넌트 목록의 컴포넌트와 본문 컴포넌트 절을 짝짓는다.
옛 도구는 문서 지도가 짝을 지었다. 여기서는 체크가 문서 지도의 값으로 짓는다.

    목록 컴포넌트     컴포넌트 목록에서 이름이 같은 행이 이어지면 한 컴포넌트(합친 칸은 지도가 줄마다 복사해 둠)
    본문 컴포넌트 절  함수(SCD) 장절의 바로 위 장절, 그리고 같은 위 장절 아래의 식별자 없는 장절

짝 짓기 (reference/09_체크별_로직.md 2장 상세-03)
1. 함수 이름으로: 목록 함수 칸의 함수 → 같은 이름의 본문 함수 절 → 그 절의 위 장절.
   여러 컴포넌트 절에 같은 이름으로 있는 함수는 근거로 쓰지 않는다. 가장 많은 함수가 가리키는 절이 짝(같으면 앞 절).
2. 함수로 못 이으면 컴포넌트 이름으로: 같은 이름 → 한쪽이 다른 쪽을 품는 이름(4글자 이상).
3. 한 본문 절에 목록 컴포넌트 여럿이 짝지어지면 그 절의 주인은 하나 — 이름이 같은 것 → 이름을 품는 것 →
   함수가 가장 많이 맞는 것(같으면 앞). 나머지는 '본문에 절 없음'.

함수 이름은 앞 기호('●', '-', '1.')와 빈 괄호 '()' 를 떼고 공백·대소문자를 무시해 견준다.
본문 함수는 장절 제목의 이름, 항목 표의 함수명, '국문(영문)' 꼴이면 두 조각 가운데 하나만 맞아도 같은 함수로 본다.
"""
import re
from collections import Counter, OrderedDict

from .base import K, name_parts

RE_BULLET = re.compile(r"^\s*(?:[●•·▪◦○■□◆◇▶►※\-–*]+|\d+[.)])\s*")


def func_lines(text):
    """함수 칸 → 함수 이름들(줄·쉼표로 나누고 앞 기호를 뗌)"""
    out = []
    for ln in re.split(r"[\n,]", text or ""):
        x = RE_BULLET.sub("", ln).strip()
        if x:
            out.append(x)
    return out


def fkey(x):
    """함수 이름 견줄 꼴 — 앞 기호·빈 괄호·공백을 지우고 소문자"""
    return K(re.sub(r"\(\s*\)", "", RE_BULLET.sub("", x or ""))).lower()


def body_keys(it):
    ks = {fkey(it.get("name")), fkey(it.get("table_name"))} | {fkey(p) for p in name_parts(it.get("name"))}
    ks.discard("")
    return ks


def name_keys(x):
    ks = {K(x).lower()} | {p.lower() for p in name_parts(x)}
    ks.discard("")
    return ks


def name_hit(a, b):
    """한쪽 이름이 다른 쪽을 품나(4글자 이상)"""
    return any(len(x) >= 4 and len(y) >= 4 and (x in y or y in x) for x in name_keys(a) for y in name_keys(b))


def component_map(m):
    """→ dict(list=[목록 컴포넌트], body={절 번호: 본문 컴포넌트 절}, sec_of={함수 ID: 절 번호})

    목록 컴포넌트: name, rows(목록 행들), funcs([{name, row, hits: [함수 ID]}]), reference(함수 칸이 '참조' 뿐),
                  pair(짝지은 절 번호 또는 None), how(짝지은 근거)
    본문 컴포넌트 절: sec, title, loc, funcs([함수 ID]), owner(그 절의 주인 목록 컴포넌트 또는 None)"""
    items = m["items"]
    secs = OrderedDict((s["number"], s) for s in m["sections"] if s.get("number"))
    scd = [i for i, it in items.items() if it["kind"] == "SCD"]
    sec_of = {i: items[i].get("parent") for i in scd}
    parents = set(sec_of.values())
    ups = {secs[n]["parent"] for n in parents if n in secs} - {None}
    body = OrderedDict()
    for n, s in secs.items():
        if n in parents or (s["parent"] in ups and not s.get("id")):
            body[n] = dict(sec=n, title=s["name"] or s["title"], loc=s["loc"],
                           funcs=[i for i in scd if sec_of[i] == n], owner=None)

    comps, prev = [], None
    for r in m["lists"].get("ds_components", []):
        if "group" in r:
            prev = None
            continue
        nm = r.get("name") or ""
        if prev is not None and (K(nm) == K(prev["name"]) or not K(nm)):
            c = prev
        else:
            c = prev = dict(name=nm, rows=[], funcs=[], reference=False, pair=None, how="")
            comps.append(c)
        c["rows"].append(r)
        c["funcs"] += [dict(name=f, row=r, hits=[]) for f in func_lines(r.get("func"))]

    keys = {i: body_keys(items[i]) for i in scd}
    order = {n: k for k, n in enumerate(body)}
    for c in comps:
        votes = Counter()
        for f in c["funcs"]:
            fk = fkey(f["name"])
            f["hits"] = [i for i in scd if fk in keys[i]]
            ss = {sec_of[h] for h in f["hits"]}
            if len(ss) == 1 and next(iter(ss)) in body:
                votes[next(iter(ss))] += 1
        c["reference"] = bool(c["funcs"]) and all("참조" in f["name"] for f in c["funcs"])
        if votes:
            c["pair"], c["how"] = max(votes, key=lambda n: (votes[n], -order[n])), "함수 이름"
            continue
        same = next((n for n, b in body.items() if name_keys(c["name"]) & name_keys(b["title"])), None)
        part = same or next((n for n, b in body.items() if name_hit(c["name"], b["title"])), None)
        if part:
            c["pair"], c["how"] = part, "컴포넌트 이름"

    for n, b in body.items():
        cs = [c for c in comps if c["pair"] == n]
        if not cs:
            continue

        def hits_in(c):
            return sum(1 for f in c["funcs"] if any(sec_of[h] == n for h in f["hits"]))
        b["owner"] = (next((c for c in cs if K(c["name"]).lower() == K(b["title"]).lower()), None)
                      or next((c for c in cs if name_hit(c["name"], b["title"])), None)
                      or max(cs, key=lambda c: (hits_in(c), -comps.index(c))))
    return dict(list=comps, body=body, sec_of=sec_of)


def func_of(cm, c, f):
    """목록 함수 하나 → 견줄 본문 함수 ID(짝지은 절 아래 것을 먼저) 또는 None"""
    if not f["hits"]:
        return None
    return next((h for h in f["hits"] if cm["sec_of"][h] == c["pair"]), f["hits"][0])
