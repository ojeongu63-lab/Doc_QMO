"""겹친 지적 — 한 문제를 여러 체크가 같은 자리로 가리킬 때, 지적마다 '같은 자리를 가리킨 다른 지적'과
'TBD 체크(설정 [overlap] owner)에 통째로 들어갈 후보'를 붙인다. 체크의 판정·지적·자리는 건드리지 않고 칸(overlap)만 덧붙인다.

가리킨 자리 = spots(자리를 잘라 실은 지적의 전체)가 있으면 그것, 없으면 places 가운데 bad 이고 loc 이 있는 것.
(문서 파일 이름, loc) 쌍으로 견준다 — doc 이 비면 그 결과가 붙은 문서. 후보(candidate)·자리 없는 지적에는 붙이지 않는다.
설정 [overlap] weak_only 의 체크(공통-18)는 owner 에 통째로 들어가도 into 를 붙이지 않는다 — 같은 자리의 다른 지적으로만 보인다.
overlap = {total, into, near, more, same}. near 는 화면용(함께 가리킨 자리 수 차례, near_max 개까지), same 은 자르지 않은 전체를
문서·체크마다 지적 차례로 — 선별 화면이 '대표가 있다'를 같은 자리의 대표 지적으로 가린다(select_core.js S.loose).
base.py 가 run_all 끝에서 부르므로 base 를 가져오지 않는다.
"""
from collections import OrderedDict

from ..config import CFG


def spots_of(f, home):
    """지적 f 가 가리킨 자리 [(문서 파일 이름, loc), …] — 차례 그대로, 겹침 없이. home = 그 결과가 붙은 문서의 파일 이름"""
    if f.get("spots") is not None:
        raw = [(d, loc) for d, loc in f["spots"]]
    else:
        raw = [(p.get("doc"), p["loc"]) for p in f["places"] if p["bad"] and p["loc"]]
    return list(OrderedDict.fromkeys((d or home, loc) for d, loc in raw))


def attach(results, names):
    """results = 문서마다의 체크 결과 목록(run_all 의 출력), names = 같은 차례의 파일 이름 → 지적에 overlap 을 덧붙인다(제자리)"""
    cfg = CFG.get("overlap", {})
    owner, near_max = cfg.get("owner", "공통-06"), cfg.get("near_max", 8)
    weak = set(cfg.get("weak_only", []))         # 이 체크의 지적은 강한 후보로 치지 않는다(into 없음) — 같은 자리 정보는 그대로
    rows = []                                    # (문서 차례, 체크 차례, 지적 차례, 체크 ID, 지적, 가리킨 자리 집합)
    for di, rs in enumerate(results):
        for ci, r in enumerate(rs):
            for fi, f in enumerate(r.get("findings", [])):
                sp = spots_of(f, names[di]) if not f.get("candidate") else []
                if sp:
                    rows.append((di, ci, fi, r["id"], f, set(sp), sp))
    cover = {}                                   # 문서 차례 → 그 문서 owner 체크가 가리킨 자리 전체
    for di, _, _, cid, _, ss, _ in rows:
        if cid == owner:
            cover.setdefault(di, set()).update(ss)
    for di, ci, fi, cid, f, ss, sp in rows:
        into = None
        if cid != owner and cid not in weak:
            for dj in [di] + [d for d in range(len(results)) if d != di]:
                if ss <= cover.get(dj, set()):
                    into = OrderedDict(doc=names[dj], check=owner)
                    break
        near = [(-len(ss & ss2), dj, cj, fj, cid2) for dj, cj, fj, cid2, _, ss2, _ in rows if cid2 != cid and ss & ss2]
        if not into and not near:
            continue
        near.sort()
        same = OrderedDict()                     # (문서 차례, 체크 차례) → {doc, check, fis} — 문서 연 차례 → 체크 차례 → 지적 차례
        for _, dj, cj, fj, cid2 in sorted(near, key=lambda x: x[1:4]):
            same.setdefault((dj, cj), OrderedDict(doc=names[dj], check=cid2, fis=[]))["fis"].append(fj)
        f["overlap"] = OrderedDict(
            total=len(sp), into=into,
            near=[OrderedDict(doc=names[dj], check=cid2, fi=fj, shared=-neg) for neg, dj, _, fj, cid2 in near[:near_max]],
            more=max(0, len(near) - near_max),
            same=list(same.values()))
