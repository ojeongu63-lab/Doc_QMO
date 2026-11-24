"""추적-01~05 — 문서 쌍(기본설계서 ↔ 그 짝 상세설계서)에 한 번 돈다: fn(기본설계서 지도, 상세설계서 지도).

로직은 reference/09_체크별_로직.md 3장. 두 문서의 코드가 달라도 ID 를 그대로 견준다(보정 없음).
지적 자리(place)에는 어느 문서의 자리인지 doc(파일 이름)을 적는다 — 뷰어가 기본·상세 두 칸에 나눠 칠한다.
근거 표도 칸마다 어느 문서인지 evidence['docs'] 에 적는다.

기본설계서에 있는 요구사항(an_defined): 목록·장절 제목·본문 표·추적성 표 가운데 한 곳에라도 있는 RQ.
상세설계서가 인용한 곳(citations): 설계 항목 표 출처(다른 기본설계서를 문서번호로 인용한 것은 뺌),
    시퀀스·인터페이스·테이블 목록과 컴포넌트 목록의 관련 요구사항, 부록 A 의 기본설계서 식별자,
    그 밖에 '관련 요구사항' 칸이 있는 표(화면 목록 등).
"""
from collections import Counter, OrderedDict

from .. import ids as iu
from .base import K, align_of, check, clip, cut, ev_row, evidence, finding, form_diff, is_tbd, place, result
from .detail import SUB_LISTS, appendix_map, blank_tbd, dedup, ids_text, read_source, real
from .places import collect, own_id_locs, table_label, unavailable

GROUP = "추적성"
BODY = "본문 출처"


def docname(m):
    return m["file"]["name"]


def an_defined(an):
    """기본설계서에 있는 요구사항 → {RQ: dict(name, loc)}. 목차는 뺀다. 이름은 먼저 나온 위치의 것(목록 → 장절 제목 → 본문 표 → 추적성 표)"""
    places, _, _ = collect(an)
    out = OrderedDict()
    for p in places:
        if p["name"] == "목차":
            continue
        for i in p["seq"]:
            e = out.setdefault(i, dict(name="", loc=p["id_locs"][i]))
            if not e["name"]:
                e["name"] = real(p["names"][i])
    return out


def citations(ds, an):
    """상세설계서가 요구사항을 인용한 곳 → ({RQ: [dict(where, who, loc, text)]}, 다른 기본설계서를 문서번호로 인용한 RQ 집합)"""
    docno = an["file"].get("docno")
    out, other = OrderedDict(), set()

    def add(q, where, who, loc, text):
        out.setdefault(q, []).append(dict(where=where, who=who, loc=loc, text=text or ""))
    for i, it in ds["items"].items():
        s = it.get("source")
        if s is None or not i.startswith("DS-"):
            continue
        oth = set()
        for c in read_source(s["text"])["cites"]:
            if c["no"] and docno and c["no"] != docno:
                oth |= set(c["ids"])
        other |= oth
        for q in dict.fromkeys(s["rq_ids"]):
            if q not in oth:
                add(q, BODY, i, s["loc"], s["text"])

    def rows(key, label, who):
        for r in ds["lists"].get(key, []):
            if "group" in r:
                continue
            for q in dict.fromkeys(r.get("rq_ids", [])):
                add(q, label, who(r), r["locs"].get("rq"), r.get("rq"))
    for key, (_, label) in SUB_LISTS.items():
        rows(key, label, lambda r: next((x for x in r.get("id_ids", []) if x.startswith("DS-")), f"{r['row']}행"))
    rows("ds_components", "컴포넌트 목록", lambda r: clip(r.get("name"), 30) or f"{r['row']}행")
    rows("ds_appendix", "부록 A", lambda r: next((x for x in r.get("ds_ids", []) if x.startswith("DS-")), f"{r['row']}행"))
    for o in ds.get("other_tables", []):
        label = clip(o.get("name") or f"{o.get('section') or ''}장 표", 20)
        for r in o["rows"]:
            for q in dict.fromkeys(r.get("rq_ids", [])):
                add(q, label, f"{r['row']}행", r["locs"].get("rq"), r.get("rq"))
    return out, other


def said(cs):
    """인용한 곳 글 — '본문 출처 DS-…, DS-…; 부록 A DS-…'"""
    by = OrderedDict()
    for c in cs:
        by.setdefault(c["where"], set()).add(c["who"])
    return "; ".join(f"{w} {ids_text(ws, None)}" for w, ws in by.items())


# ---------------------------------------------------------------- 추적-01 인용 ID 실존
@check("추적-01", GROUP, "추적성", "인용 ID 실존", "pair")
def t01(an, ds):
    defined = an_defined(an)
    cites, other = citations(ds, an)
    A, B = "상세설계서에서 인용한 곳", "기본설계서"
    lst = an["tables"].get("item_list")
    fs, ev = [], []
    for q in sorted(cites):
        cs, e = cites[q], defined.get(q)
        where = said(cs)
        if e is None:
            pl = [place(f"{c['where']} {c['who']}", c["loc"], c["text"], True, docname(ds)) for c in cs]
            pl, spots = cut(dedup(pl), 20)
            if lst:
                pl.append(place(f"{table_label(an, 'item_list')} — 이 ID 없음", lst["loc"], "", False, docname(an)))
            fs.append(finding(q, f"기본설계서에 없는 요구사항 — 인용한 곳: {where}", pl, spots=spots))
        ev.append(ev_row(q, {A: where, B: (f"있음 — {e['name']}" if e["name"] else "있음") if e else "(없음)"},
                         {A: cs[0]["loc"], B: e["loc"] if e else None},
                         "있음" if e else "기본설계서에 없음", [] if e else [B]))
    summary = f"인용한 요구사항 {len(cites)}개, 기본설계서에 있는 요구사항 {len(defined)}개"
    if other:
        summary += f", 다른 기본설계서를 문서번호로 인용한 {len(other)}개는 뺌"
    # ⚠ 인용이 0개여도 적합(옛 로직 그대로 — 알려진 약점)
    return result("추적-01", fs, summary=summary,
                  evidence=evidence((A, B), ev, "상세설계서가 요구사항을 인용한 곳(본문 출처·하위 목록·컴포넌트 목록·부록 A·"
                                                "관련 요구사항 칸이 있는 표)을 모아, 인용한 요구사항마다 기본설계서"
                                                "(목록·장절 제목·본문 표·추적성 표)에 있는지 봄",
                                    docs={A: docname(ds), B: docname(an)}))


# ---------------------------------------------------------------- 추적-02 정방향 커버리지
@check("추적-02", GROUP, "추적성", "정방향 커버리지 (기본 → 상세)", "pair")
def t02(an, ds):
    defined = an_defined(an)
    cites, _ = citations(ds, an)
    A, B, C = "기본설계서 요구사항", "반영한 설계 항목(본문 출처)", "본문 출처 밖 인용"
    miss, ev = [], []
    for q, e in defined.items():
        cs = cites.get(q, [])
        body = [c for c in cs if c["where"] == BODY]
        out = [c for c in cs if c["where"] != BODY]
        by = sorted({c["who"] for c in body})
        ev.append(ev_row(q, {A: e["name"] or "(이름 없음)", B: ", ".join(by) or "(없음)",
                             C: "; ".join(dict.fromkeys(f"{c['where']} {c['who']}" for c in out)) or "—"},
                         {A: e["loc"], B: body[0]["loc"] if body else None, C: out[0]["loc"] if out else None},
                         "반영" if by else "미반영", [] if by else [B]))
        if not by:
            miss.append((q, e, out))
    fs = []
    if miss:
        kinds = Counter(iu.kind_of(q) for q, _, _ in miss)
        pl = []
        for q, e, out in miss:
            tail = f" — {'·'.join(dict.fromkeys(c['where'] for c in out))}에만 있음" if out else ""
            pl.append(place(f"{q} 어느 설계 항목의 본문 출처에도 없음{tail}", e["loc"], e["name"], True, docname(an)))
            pl += [place(f"{q} — {c['where']} {c['who']}", c["loc"], c["text"], False, docname(ds)) for c in out[:5]]
        fs.append(finding("기본설계서 요구사항",
                          f"미반영 {len(miss)}개 / {len(defined)}개 — "
                          + ", ".join(f"{kd} {n}" for kd, n in sorted(kinds.items()))
                          + f" (사유 기재 요청): {ids_text([q for q, _, _ in miss], 8)}", dedup(pl)))
    n_in = len(defined) - len(miss)
    rate = f"{n_in / len(defined) * 100:.0f}%" if defined else "-"
    return result("추적-02", fs, summary=f"반영률 {n_in}/{len(defined)} ({rate})",
                  evidence=evidence((A, B, C), ev, "기본설계서 요구사항마다, 상세설계서 설계 항목 표의 출처 칸에 적혀 있으면 반영. "
                                                   "컴포넌트 목록·부록 A 같은 요약표에만 있으면 미반영으로 보고 그곳을 적음",
                                    docs={A: docname(an), B: docname(ds), C: docname(ds)}))


# ---------------------------------------------------------------- 추적-03 역방향 출처 존재
MISSING = ("없음(빈칸)", "TBD", "출처 칸 없음")


@check("추적-03", GROUP, "추적성", "역방향 출처 존재 (상세 → 기본)", "pair")
def t03(an, ds):
    ap = appendix_map(ds)
    has_ap = ds["tables"].get("ds_appendix") is not None
    A, B = BODY, "부록 A 기본설계서 식별자 (참고)"
    bad, ev, cnt, n = [], [], Counter(), 0
    for i, it in ds["items"].items():
        if not i.startswith("DS-"):
            continue
        n += 1
        s = it.get("source")
        if it.get("table") is None:
            have = "항목 표 없음"
        elif s is None:
            have = "출처 칸 없음"
        else:
            have = {"빈칸": "없음(빈칸)", "TBD": "TBD"}.get(s["state"], "있음")
        e = ap.get(i)
        ap_txt = "" if e is None else ("TBD" if e["tbd"] and not e["rq"] else ", ".join(sorted(e["rq"])))
        if e is None:
            same = "부록 A 에 없음" if has_ap else "부록 A 없음"
        elif s is None:
            same = "-"
        else:
            ta, tb = e["tbd"] or not e["rq"], blank_tbd(s["text"])
            same = ("둘 다 TBD·빈칸" if ta and tb else "불일치" if ta or tb
                    else "일치" if e["rq"] == set(s["rq_ids"]) else "불일치")
        cnt[same] += 1
        loc = s["loc"] if s else it.get("table") or it["section_loc"]
        text = s["text"] if s else ""
        ev.append(ev_row(i, {A: text if text.strip() else f"({have})", B: f"{ap_txt or '(빈칸)'} — {same}" if e else f"({same})"},
                         {A: loc, B: e["loc"] if e else None}, f"출처 {have}", [A] if have in MISSING else []))
        if have in MISSING:
            bad.append((i, have, place(f"{i} 출처 {have}", loc, text, True, docname(ds))))
    fs = []
    if bad:
        fs.append(finding("설계 항목 출처", f"출처가 없거나 TBD 인 설계 항목 {len(bad)}개: "
                          + ", ".join(f"{i}({h})" for i, h, _ in bad[:8]) + (f" 외 {len(bad) - 8}개" if len(bad) > 8 else ""),
                          [p for _, _, p in bad]))
    no_table = sum(1 for r in ev if r["verdict"] == "출처 항목 표 없음")
    summary = f"설계 항목 {n}개, 출처 없음·TBD {len(bad)}개" + (f", 항목 표 없음 {no_table}개(지적 안 함)" if no_table else "") \
        + " · 본문-부록 A(참고) " + ", ".join(f"{x} {c}" for x, c in cnt.most_common())
    return result("추적-03", fs, summary=summary,
                  evidence=evidence((A, B), ev, "상세설계서 설계 항목마다 항목 표의 출처 칸에 요구사항이 적혀 있는지(빈칸·TBD·칸 없음은 지적, "
                                                "항목 표가 없는 항목은 지적 안 함). 부록 A 와의 일치는 참고로만 적음(판정은 상세-06)",
                                    docs={A: docname(ds), B: docname(ds)}))


# ---------------------------------------------------------------- 추적-04 문서 간 구성·분류코드 일치
def main_code(seen, pos):
    """pos 자리 코드(2 구성, 3 분류)의 최빈값(같으면 먼저 나온 것), 개수, 그 코드를 쓴 첫 ID"""
    codes = [i.split("-")[pos] for i in seen]
    if not codes:
        return None, Counter(), None
    cnt, order = Counter(codes), list(dict.fromkeys(codes))
    top = max(cnt, key=lambda c: (cnt[c], -order.index(c)))
    return top, cnt, next(i for i in seen if i.split("-")[pos] == top)


@check("추적-04", GROUP, "형식", "문서 간 구성·분류코드 일치", "pair")
def t04(an, ds):
    A, B = "기본설계서", "상세설계서"
    sa, sd = own_id_locs(an), own_id_locs(ds)
    fs, ev, done = [], [], []
    for pos, label in ((2, "구성코드"), (3, "분류코드")):
        a, ca, ia = main_code(sa, pos)
        d, cd, id_ = main_code(sd, pos)
        if not a or not d:
            continue
        done.append(f"{label} {a}/{d}")
        av = f"주 {a} — " + ", ".join(f"{c} {k}개" for c, k in ca.most_common())
        dv = f"주 {d} — " + ", ".join(f"{c} {k}개" for c, k in cd.most_common())
        ev.append(ev_row(label, {A: av, B: dv}, {A: sa[ia], B: sd[id_]}, "같음" if a == d else "다름", [] if a == d else [A, B]))
        if a != d:
            fs.append(finding(label, f"{label} 기본설계서 {a} vs 상세설계서 {d}",
                              [place(f"기본설계서 주 {label} {a} (예: {ia})", sa[ia], av, True, docname(an)),
                               place(f"상세설계서 주 {label} {d} (예: {id_})", sd[id_], dv, True, docname(ds))]))
    if not done:
        return result("추적-04", skipped=["그 문서가 부여한 식별자가 없음"], performed=False, summary="견줄 식별자가 없음")
    return result("추적-04", fs, summary="주 코드(기본/상세) " + ", ".join(done),
                  evidence=evidence((A, B), ev, "두 문서가 각자 부여한 식별자(기본 RQ, 상세 DS)를 위치 다섯 곳과 역할 표의 행들에서 모아 "
                                                "구성코드(셋째 자리)·분류코드(넷째 자리)별로 세고, 가장 많은 코드(주 코드)끼리 견줌. "
                                                "종류코드는 견주지 않음",
                                    docs={A: docname(an), B: docname(ds)}))


# ---------------------------------------------------------------- 추적-05 인용 요구사항 명칭 일치
@check("추적-05", GROUP, "추적성", "인용 요구사항 명칭 일치", "pair")
def t05(an, ds):
    """부록 A 의 '기본설계서 식별자명'이 기본설계서에 적힌 그 요구사항 이름과 같은지.
    기본설계서 안에서 이름이 여럿이면(기본-01 이 볼 일) 그 가운데 하나와 같으면 된다. 뜻이 다르면 불일치, 공백만 다르면 표기 차이."""
    why = unavailable(ds, "ds_appendix", ("rq", "rq_name"))
    if why:
        return result("추적-05", skipped=[why], performed=False, summary="부록 A 를 읽지 못해 견주지 못함")
    places, _, _ = collect(an)
    an_names = OrderedDict()                     # RQ → [(위치, 이름, 자리)]
    for p in places:
        for i, nm in p["names"].items():
            if nm and not is_tbd(nm):
                an_names.setdefault(i, []).append((p["name"], nm, p["name_locs"][i]))
    seen, multi = OrderedDict(), 0               # RQ → {부록 A 이름: [자리]}
    for r in ds["lists"]["ds_appendix"]:
        if "group" in r:
            continue
        qs = list(dict.fromkeys(r.get("rq_ids", [])))
        name = (r.get("rq_name") or "").strip()
        if not qs or not name or is_tbd(name):
            continue
        if len(qs) > 1:                          # 한 칸에 요구사항 여럿 — 이름을 짝지을 수 없다
            multi += 1
            continue
        if qs[0] in an_names:
            seen.setdefault(qs[0], OrderedDict()).setdefault(name, []).append(r["locs"].get("rq_name"))
    A, B = "부록 A 이름", "기본설계서 이름"
    fs, ev = [], []
    for q, names in seen.items():
        ref = an_names[q]
        keys = {K(n) for _, n, _ in ref}
        mp, mn, ml = next((x for x in ref if x[0] == "목록"), ref[0])
        bad = [n for n in names if K(n) not in keys]
        spaced = [n for n in names if K(n) in keys and all(form_diff(n, x) for _, x, _ in ref if K(x) == K(n))]
        b_val = f"{mn} ({mp})" + (f" 외 {len(keys) - 1}가지" if len(keys) > 1 else "")
        if bad:
            pl = [place(f"부록 A {q} 이름", loc, n, True, docname(ds)) for n in bad for loc in names[n]]
            pl.append(place(f"기본설계서 {mp}", ml, mn, False, docname(an)))
            f = finding(q, "명칭 불일치: 부록 A " + ", ".join(f"'{clip(n, 40)}'" for n in bad)
                        + f" vs 기본설계서 {mp} '{clip(mn, 40)}'", dedup(pl))
            al = align_of([(loc, docname(ds), n, True) for n in bad for loc in names[n]] + [(ml, docname(an), mn, False)])
            if al:
                f["align"] = al
            fs.append(f)
        if spaced:
            n = spaced[0]
            _, same, sl = next(x for x in ref if K(x[1]) == K(n))
            pl = [place(f"부록 A {q} 이름", loc, n, True, docname(ds)) for loc in names[n]]
            pl.append(place("기본설계서", sl, same, False, docname(an)))
            f = finding(q, f"표기 차이(공백): 부록 A '{clip(n, 40)}' / 기본설계서 '{clip(same, 40)}'", dedup(pl), view="형식")
            al = align_of([(loc, docname(ds), n, True) for loc in names[n]] + [(sl, docname(an), same, False)])
            if al:
                f["align"] = al
            fs.append(f)
        verdict = " · ".join(x for x, on in (("명칭 불일치", bad), ("표기 차이", spaced)) if on) or "같음"
        ev.append(ev_row(q, {A: " / ".join(names), B: b_val}, {A: next(iter(names.values()))[0], B: ml},
                         verdict, [] if verdict == "같음" else [A, B]))
    summary = f"부록 A 에 이름을 적은 요구사항 {len(seen)}개 비교"
    if multi:
        summary += f", 한 칸에 요구사항을 여럿 적어 이름을 짝지을 수 없는 행 {multi}개는 뺌"
    # ⚠ 비교한 요구사항이 0개여도 적합(옛 로직 그대로 — 알려진 약점)
    return result("추적-05", fs, summary=summary,
                  evidence=evidence((A, B), ev, "부록 A 에 이름을 적은 요구사항마다, 그 이름이 기본설계서(목록·장절 제목·본문 표·추적성 표·목차)에 "
                                                "적힌 이름 가운데 하나와 같은지(공백 무시). 공백만 다르면 표기 차이",
                                    docs={A: docname(ds), B: docname(an)}))
