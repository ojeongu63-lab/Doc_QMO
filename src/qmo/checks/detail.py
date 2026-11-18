"""상세설계서 내 체크 — 상세설계서에만 돌린다. 지금은 상세-01·02.

로직은 기존 검토 로직(reference/09_체크별_로직.md 2장, reference/detail.py)을 따른다. 코드는 새로 짰다.
상세-01·02 는 기본-01·02 와 같은 위치 다섯 곳(places.py)을 쓰고, 넷째 위치가 부록 A 다.
상세-01 에만 있는 규칙 두 가지:
- 테이블(SBD): 이름을 영문·국문 '이름 짝'으로 본다. 짝은 항목 표와 테이블 목록에서 얻는다.
- 함수(SCD): 그 함수가 속한 컴포넌트의 이름은 기준으로 삼지 않고, 어느 위치에 적혔으면 그렇다고 덧붙인다.
"""
import re

from ..config import CFG
from .base import K, check, clip, is_tbd, place
from .places import judge_names, names_check, presence_check

GROUP = "상세설계서 내"
RE_PAIR = re.compile(r"^(?P<a>.+?)\s*\(\s*(?P<b>[^()]+?)\s*\)\s*$")      # '국문 (영문)' / '영문 (국문)'


def name_parts(x):
    """이름 하나 → 견줄 조각들(공백 지움). '국문 (영문)' 꼴이면 두 조각, 아니면 한 조각."""
    m = RE_PAIR.match(" ".join((x or "").split()))
    return [K(m.group("a")), K(m.group("b"))] if m else [K(x)]


def real(x):
    """TBD 는 이름이 아니다(공통-06 이 본다)"""
    x = (x or "").strip()
    return "" if is_tbd(x) else x


def field(it, labels):
    """항목 표에서 라벨이 맞는 칸 → {text, loc} 또는 None (라벨은 공백 무시)"""
    want = {K(w) for w in labels}
    return next((f for lab, f in it["fields"].items() if K(lab) in want), None)


# ---------------------------------------------------------------- 함수(SCD) — 소속 컴포넌트 이름
def comp_names(m):
    """함수 ID → 그 함수가 속한 컴포넌트 이름들(공백 지움).
    본문: 함수 절 바로 위 장절(컴포넌트 절)의 이름. 목록: 컴포넌트 목록에서 그 함수 이름이 함수 칸에 적힌 줄의 컴포넌트 이름."""
    out = {}
    by_name = {}
    for i, it in m["items"].items():
        if it["kind"] != "SCD":
            continue
        s = out.setdefault(i, set())
        if it.get("parent_name"):
            s.add(K(it["parent_name"]))
        for n in (it.get("table_name"), it.get("name")):
            if K(n):
                by_name.setdefault(K(n), set()).add(i)
    for r in m["lists"].get("ds_components", []):
        if "group" in r or not K(r.get("name")):
            continue
        names = {K(r["name"]), *name_parts(r["name"])}
        for line in re.split(r"[\n,]", r.get("func") or ""):
            for i in by_name.get(K(line), ()):
                out[i] |= names
    return out


# ---------------------------------------------------------------- 테이블(SBD) — 이름 짝
def sbd_judge(i, vals, it, row):
    """테이블 항목 — 위치마다 적은 이름이 이름 짝(영문, 국문) 안에 있나.
    국문만·영문만·'국문 (영문)' 가운데 어느 꼴로 적었는지는 보지 않는다."""
    out = []
    en_f = field(it, CFG["items"]["name_en_labels"]["SBD"]) if it else None
    ko_from_label = it and it.get("name_how", "").startswith("'")   # '테이블명(국문)' 칸에서 읽은 이름일 때만 국문으로 본다
    pt = (real(en_f["text"]) if en_f else "", real(it["table_name"]) if ko_from_label else "")
    pt_loc = (en_f["loc"] if en_f else None, it.get("table_name_loc") if it else None)
    pl = (real(row.get("name_en")), real(row.get("name_ko"))) if row else ("", "")
    pl_loc = (row["locs"].get("name_en"), row["locs"].get("name_ko")) if row else (None, None)
    if all(pt) and all(pl) and (K(pt[0]) != K(pl[0]) or K(pt[1]) != K(pl[1])):
        de, dk = K(pt[0]) != K(pl[0]), K(pt[1]) != K(pl[1])
        desc = (f"항목 표 (영문 '{clip(pt[0])}', 국문 '{clip(pt[1])}') vs "
                f"테이블 목록 (영문 '{clip(pl[0])}', 국문 '{clip(pl[1])}')")
        out.append(dict(kind="불일치", label="이름 짝 불일치", bad=["본문 표", "테이블 목록"], desc=desc,
                        places=[place("본문 표 (영문)", pt_loc[0], pt[0], de), place("본문 표 (국문)", pt_loc[1], pt[1], dk),
                                place("테이블 목록 (영문)", pl_loc[0], pl[0], de), place("테이블 목록 (국문)", pl_loc[1], pl[1], dk)]))
    en = {K(x) for x in (pt[0], pl[0]) if x}
    ko = {K(x) for x in (pt[1], pl[1]) if x}
    if en or ko:
        bad = []
        for v in vals:
            for part in name_parts(v[1]):
                pool = ko if re.search(r"[가-힣]", part) else en
                if pool and part not in pool:
                    bad.append(v)
                    break
        if bad:
            pair = f"영문 '{clip(pt[0] or pl[0])}', 국문 '{clip(pt[1] or pl[1])}'"
            desc = "; ".join(f"{v[0]} '{clip(v[1])}'" for v in bad) + f" — 이름 짝({pair}) 밖의 이름"
            out.append(dict(kind="불일치", bad=[v[0] for v in bad], desc=desc,
                            places=[place(v[0], v[2], v[1], v in bad) for v in vals]))
        return out
    # 짝을 모름 — 남은 위치끼리. '국문 (영문)' 은 두 이름 모두로 본다. 이름 조각이 가장 많이 겹치는 위치가 기준
    sets = [(v, set(name_parts(v[1]))) for v in vals]
    ref = max(sets, key=lambda s: sum(1 for o in sets if o[1] & s[1]))
    bad = [v for v, s in sets if not (s & ref[1])]
    if bad:
        desc = "; ".join(f"{v[0]} '{clip(v[1])}'" for v in bad) + f" vs {ref[0][0]} '{clip(ref[0][1])}'"
        out.append(dict(kind="불일치", bad=[v[0] for v in bad], desc=desc,
                        places=[place(v[0], v[2], v[1], v in bad) for v in vals]))
    return out


# ---------------------------------------------------------------- 상세-01·02
@check("상세-01", GROUP, "구조", "ID별 명칭 일치", "DS")
def d01(m):
    cn = comp_names(m)
    tl = {r["id"]: r for r in m["lists"].get("ds_tables", []) if "group" not in r and r.get("id")}

    def judge(i, vals):
        it = m["items"].get(i)
        kd = it["kind"] if it else i.split("-")[1]
        if kd == "SBD":
            return sbd_judge(i, vals, it, tl.get(i))
        comp = cn.get(i, set()) if kd == "SCD" else set()
        got = judge_names(vals, not_ref=comp)
        for g in got:
            if g["kind"] != "불일치":
                continue
            at = [p for k_, ps in g["groups"].items() if k_ in comp for p in ps]
            if at:
                g["desc"] += f" — {'·'.join(at)}에 함수명 대신 컴포넌트명을 적음"
        return got
    return names_check("상세-01", m, judge)


@check("상세-02", GROUP, "구조", "ID 존재·순서", "DS")
def d02(m):
    return presence_check("상세-02", m)
