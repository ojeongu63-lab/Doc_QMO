"""상세설계서 내 체크 상세-01 ~ 상세-06 — 상세설계서에만 돌린다.

로직은 기존 검토 로직(docs/체크별_로직.md 2장, 옛 도구 checks/detail.py)을 따른다. 코드는 새로 짰다.
상세-01·02 는 기본-01·02 와 같은 위치 다섯 곳(places.py)을 쓰고, 넷째 위치가 부록 A 다.
상세-01 에만 있는 규칙 두 가지:
- 테이블(SBD): 이름을 영문·국문 '이름 짝'으로 본다. 짝은 항목 표와 테이블 목록에서 얻는다.
- 함수(SCD): 그 함수가 속한 컴포넌트의 이름은 기준으로 삼지 않고, 어느 위치에 적혔으면 그렇다고 덧붙인다.
상세-03·05 는 컴포넌트 목록과 본문 컴포넌트 절의 짝(components.py)을 쓴다.
상세-05 의 컴포넌트 목록은 행마다 견준다 — 목록 행의 관련 요구사항 = 그 행 함수들의 본문 출처를 모은 것(11-18 사용자 결정).
"""
import re
from collections import Counter, OrderedDict

from .. import ids as iu
from ..config import CFG
from .base import K, check, clip, ev_row, evidence, finding, form_diff, is_tbd, name_parts, out_of_order, place, result
from .components import component_map, func_of
from .places import judge_names, names_check, presence_check, table_label, unavailable

GROUP = "상세설계서 내"
SUB_LISTS = OrderedDict([("ds_sequences", ("SED", "시퀀스 목록")), ("ds_interfaces", ("SID", "인터페이스 목록")),
                         ("ds_tables", ("SBD", "테이블 목록"))])


def real(x):
    """TBD 는 이름이 아니다(공통-06 이 본다)"""
    x = (x or "").strip()
    return "" if is_tbd(x) else x


def field(it, labels):
    """항목 표에서 라벨이 맞는 칸 → {text, loc} 또는 None (라벨은 공백 무시)"""
    want = {K(w) for w in labels}
    return next((f for lab, f in it["fields"].items() if K(lab) in want), None)


def blank_tbd(x):
    return not (x or "").strip() or iu.has_tbd(x)


def rq_set(x):
    return set(iu.rq_list(x))


def ids_text(ids, n=6):
    """ID 목록 글 — n 개 넘으면 '외 k개'. n=None 이면 모두"""
    ids = sorted(ids)
    if n is None:
        return ", ".join(ids)
    return ", ".join(ids[:n]) + (f" 외 {len(ids) - n}개" if len(ids) > n else "")


def diff_text(a_label, a, b_label, b):
    """두 요구사항 묶음의 차이 — 어느 쪽에만 있는 것을 모두 적는다(줄이지 않음)"""
    parts = []
    if a - b:
        parts.append(f"{a_label}에만 {ids_text(a - b, None)}")
    if b - a:
        parts.append(f"{b_label}에만 {ids_text(b - a, None)}")
    return "; ".join(parts)


def dedup(places):
    """같은 자리(합친 칸)를 여러 번 칠하지 않게"""
    seen, out = set(), []
    for p in places:
        key = (p["loc"], p["where"])
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def sec_text(m, n):
    s = next((x for x in m["sections"] if x["number"] == n), None)
    return f"{n} {s['name'] or s['title']}" if s else n


# ---------------------------------------------------------------- 상세-01 ID별 명칭 일치
def comp_names(m, cm=None):
    """함수 ID → 그 함수가 속한 컴포넌트 이름들(공백 지움).
    본문: 함수 절 바로 위 장절(컴포넌트 절)의 이름. 목록: 컴포넌트 목록에서 함수 칸에 그 함수가 적힌 컴포넌트의 이름."""
    cm = cm or component_map(m)
    out = {i: ({K(it["parent_name"])} if it.get("parent_name") else set())
           for i, it in m["items"].items() if it["kind"] == "SCD"}
    for c in cm["list"]:
        names = {K(c["name"]), *name_parts(c["name"])} - {""}
        for f in c["funcs"]:
            for h in f["hits"]:
                out[h] |= names
    return out


def sbd_judge(i, vals, it, row):
    """테이블 항목 — 위치마다 적은 이름이 이름 짝(영문, 국문) 안에 있나.
    국문만·영문만·'국문 (영문)' 가운데 어느 꼴로 적었는지는 보지 않는다."""
    out = []
    en_f = field(it, CFG["items"]["name_en_labels"]["SBD"]) if it else None
    ko_from_label = it and (it.get("name_how") or "").startswith("'")   # '테이블명(국문)' 칸에서 읽은 이름일 때만 국문으로 본다(못 읽었으면 None)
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


# ---------------------------------------------------------------- 상세-02 ID 존재·순서
@check("상세-02", GROUP, "구조", "ID 존재·순서", "DS")
def d02(m):
    return presence_check("상세-02", m)


# ---------------------------------------------------------------- 상세-03 종류코드별 목록 ↔ 본문 제목 ↔ 표 이름
C3 = ("목록", "본문", "본문 표 이름·소속 함수", "짝지은 근거")


def sub_list_unavailable(m, key, cols=()):
    """하위 목록을 못 쓰면 (까닭, 쓸 수 있나). 테이블 목록은 없어도 되는 표라 테이블 항목도 없으면 까닭 없이 건너뛴다."""
    kd = SUB_LISTS[key][0]
    if m["tables"].get(key) is None and key in CFG["expected"]["optional"] \
            and not any(it["kind"] == kd for it in m["items"].values()):
        return None, False
    why = unavailable(m, key, cols)
    return why, why is None


def comp_places(c, bad=False, where="목록"):
    return dedup([place(where, r["locs"].get("name"), r.get("name", ""), bad) for r in c["rows"]])


def component_part(m, cm):
    """컴포넌트 목록 ↔ 본문 컴포넌트 절 → (지적, 참고, 근거 줄)"""
    items, body = m["items"], cm["body"]
    L, B, F, H = C3
    fs, notes, ev = [], [], []
    listed = {h for c in cm["list"] for f in c["funcs"] for h in f["hits"]}

    def fsec(h, bad=True):
        return place("함수 절", items[h]["section_loc"], f"{h} {items[h]['name']}", bad)

    for c in cm["list"]:
        nm, n, nf = clip(c["name"], 40), c["pair"], len(c["funcs"])
        key = f"컴포넌트 '{nm}'"
        lp = comp_places(c)
        lloc = {L: lp[0]["loc"]} if lp else {}
        if n is None:
            if c["reference"]:
                notes.append(f"{key}: 함수 칸이 '참조' 뿐 — 본문 절 없음(다른 문서에서 설계)")
                ev.append(ev_row(key, {L: nm, B: "—", F: "—", H: "—"}, lloc, "비교 안 함 — 함수 칸이 참조 뿐"))
            else:
                fs.append(finding(key, "목록에만 있음 — 본문에 이 컴포넌트 절이 없고, 함수 이름으로도 찾지 못함",
                                  comp_places(c, True)))
                ev.append(ev_row(key, {L: nm, B: "(없음)", F: f"목록 함수 {nf}개 — 본문에서 못 찾음", H: "짝 못 지음"},
                                 lloc, "목록에만 있음", [B]))
            continue
        b = body[n]
        st = f"{n} {b['title']}"
        if b["owner"] is not c:
            hits = list(dict.fromkeys(f["hits"][0] for f in c["funcs"] if f["hits"]))
            fs.append(finding(key, f"본문에 컴포넌트 절 없음 — 소속 함수 {len(hits)}개가 '{clip(st, 50)}' 절 아래에 있음",
                              comp_places(c, True) + [place("본문 절", b["loc"], st)] + [fsec(h, False) for h in hits[:20]]))
            ev.append(ev_row(key, {L: nm, B: f"(없음 — 함수가 '{clip(st, 40)}' 아래)",
                                   F: f"목록 함수 {nf}개 · 본문에서 찾음 {len(hits)}개",
                                   H: f"{c['how']} — 이 절은 '{clip(b['owner']['name'], 30)}' 의 짝"},
                             {**lloc, B: b["loc"]}, "본문에 컴포넌트 절 없음", [B]))
            continue
        diff = K(c["name"]) != K(b["title"])
        space = not diff and form_diff(c["name"], b["title"])
        pl = comp_places(c, diff or space) + [place("본문 절", b["loc"], st, diff or space)]
        if diff:
            fs.append(finding(key, f"이름 다름 — 목록 '{nm}' vs 본문 '{clip(st, 50)}'", pl))
        elif space:
            fs.append(finding(key, f"표기 차이(공백): 목록 '{nm}' / 본문 '{clip(b['title'], 40)}'", pl, view="형식"))
        bad = OrderedDict()                      # 종류 → [(글, 자리들)]
        for f in c["funcs"]:
            fp = place("목록 함수", f["row"]["locs"].get("func"), f["name"], True)
            if not f["hits"]:
                bad.setdefault("목록에만 있는 함수", []).append((f["name"], [fp]))
            elif all(cm["sec_of"][h] != n for h in f["hits"]):
                h = f["hits"][0]
                bad.setdefault("소속이 다른 함수", []).append(
                    (f"{f['name']} (본문 '{sec_text(m, cm['sec_of'][h])}' 아래)", [fp, fsec(h)]))
        for h in b["funcs"]:
            if h not in listed:
                bad.setdefault("본문에만 있는 함수", []).append((f"{h} {items[h]['name']}", [fsec(h)]))
        if bad:
            msg = "; ".join(f"{k_} {len(xs)}개: {', '.join(clip(x, 40) for x, _ in xs)}" for k_, xs in bad.items())
            fs.append(finding(f"{key} 함수", "함수가 맞지 않음 — " + msg, dedup([p for xs in bad.values() for _, ps in xs for p in ps])))
        verdict = " · ".join(["이름 다름"] * diff + ["표기 차이"] * space + [f"{k_} {len(xs)}" for k_, xs in bad.items()]) or "같음"
        hit_n = sum(1 for f in c["funcs"] if f["hits"])
        ev.append(ev_row(key, {L: nm, B: st, F: f"목록 함수 {nf}개 · 본문 절 아래 함수 {len(b['funcs'])}개",
                               H: c["how"] + (f" (목록 함수 중 {hit_n}개가 본문 함수와 같은 이름)" if c["how"] == "함수 이름" else "")},
                         {**lloc, B: b["loc"]}, verdict, ([L, B] if diff or space else []) + ([F] if bad else [])))
    for n, b in body.items():
        if b["owner"] is None:
            st = f"{n} {b['title']}"
            fs.append(finding(st, f"본문에만 있는 컴포넌트 절 — 목록에 없음 (함수 {len(b['funcs'])}개)",
                              [place("본문 절", b["loc"], st, True)]))
            ev.append(ev_row(st, {L: "(없음)", B: st, F: f"본문 절 아래 함수 {len(b['funcs'])}개", H: "목록에 짝이 없음"},
                             {B: b["loc"]}, "본문에만 있음", [L]))
    seq_list = list(dict.fromkeys(c["pair"] for c in cm["list"] if c["pair"] and body[c["pair"]]["owner"] is c))
    seq_body = [n for n in body if n in set(seq_list)]
    out = out_of_order(seq_list, seq_body)
    if out:
        fs.append(finding("컴포넌트 목록 ↔ 본문", f"차례가 다름 — 본문 컴포넌트 절 {len(out)}개가 목록 차례를 벗어남: "
                          + ", ".join(sec_text(m, n) for n in out),
                          [place("본문 절", body[n]["loc"], f"{n} {body[n]['title']}", True) for n in out]))
    return fs, notes, ev


def sub_list_part(m, key, kd, label):
    """시퀀스·인터페이스·테이블 목록 ↔ 본문(장절 제목·항목 표)의 그 종류 → (지적, 근거 줄)"""
    items = m["items"]
    title_of = {s["loc"]: s["title"] for s in m["sections"]}
    L, B, F, H = C3
    rows = [r for r in m["lists"].get(key, []) if "group" not in r]
    fs, ev = [], []
    noid = [r for r in rows if not [i for i in r.get("id_ids", []) if i.startswith("DS-")]]
    if noid:
        fs.append(finding(label, f"ID 가 없는 행(TBD·빈칸 등) {len(noid)}개 — 본문과 대응할 수 없음",
                          [place(f"{label} {r['row']}행", r["locs"].get("id"), r.get("id") or "(빈칸)", True) for r in noid]))
        for r in noid:
            ev.append(ev_row(f"{label} {r['row']}행", {L: f"ID '{r.get('id') or '(빈칸)'}'", B: "—", F: "—", H: "ID 가 없어 짝 못 지음"},
                             {L: r["locs"].get("id")}, "ID 가 TBD·빈칸", [L]))
    lid = OrderedDict()
    for r in rows:
        for i in r.get("id_ids", []):
            if i.startswith("DS-"):
                lid.setdefault(i, r)
    for i, r in lid.items():
        if i not in items:
            fs.append(finding(i, f"{label}에만 있음 — 본문에 장절·항목 표가 없음",
                              [place(label, r["locs"].get("id"), f"{i} {r.get('name') or r.get('name_ko') or ''}", True)]))
            ev.append(ev_row(i, {L: r.get("name") or r.get("name_ko") or i, B: "(없음)", F: "(없음)", H: "ID"},
                             {L: r["locs"].get("id")}, f"{label}에만 있음", [B, F]))
    for i, it in items.items():
        if it["kind"] == kd and i.startswith("DS-") and i not in lid:
            fs.append(finding(i, f"본문에만 있음 — {label}에 없음", [place("장절 제목", it["section_loc"], it["name"], True)]))
            ev.append(ev_row(i, {L: "(없음)", B: it["name"] or "(이름 없음)", F: it.get("table_name") or "—", H: "ID"},
                             {B: it["section_loc"]}, "본문에만 있음", [L]))
    for i, r in lid.items():
        it = items.get(i)
        if not it:
            continue
        st = iu.title_name(title_of.get(it["section_loc"], ""))
        if kd == "SBD":
            # 영문명 = 항목 표 '테이블명(영문)', 장절 제목 = 목록 이름 짝의 한쪽이거나 '국문 (영문)'
            en, ko, en_t = real(r.get("name_en")), real(r.get("name_ko")), real(it.get("table_name_en"))
            msg, pl = [], []
            if en and en_t and K(en) != K(en_t):
                msg.append(f"영문명: 목록 '{clip(en)}' vs 항목 표 '{clip(en_t)}'")
                pl += [place("목록 (영문)", r["locs"].get("name_en"), en, True),
                       place("본문 표 (영문)", (field(it, CFG["items"]["name_en_labels"]["SBD"]) or {}).get("loc"), en_t, True)]
            pair = {K(x) for x in (en, ko) if x}
            if real(st) and pair and not set(name_parts(st)) <= pair:
                msg.append(f"장절 제목 '{clip(st)}' 이 목록 이름 짝(영문 '{clip(en)}', 국문 '{clip(ko)}') 밖")
                pl += [place("목록 (국문)", r["locs"].get("name_ko"), ko, True), place("장절 제목", it["section_loc"], st, True)]
            if msg:
                fs.append(finding(i, "이름 다름 — " + "; ".join(msg), pl))
            ev.append(ev_row(i, {L: f"영문 '{en}' / 국문 '{ko}'", B: st or "(이름 없음)", F: en_t or "—", H: "ID (테이블은 이름 짝)"},
                             {L: r["locs"].get("name_en") or r["locs"].get("id"), B: it["section_loc"]},
                             "이름 다름" if msg else "같음", [L, B] if msg else []))
            continue
        vals = [(p, v, w) for p, v, w in (("목록", r.get("name", ""), r["locs"].get("name")), ("장절 제목", st, it["section_loc"]),
                                           ("본문 표", it.get("table_name") or "", it.get("table_name_loc"))) if real(v)]
        got = judge_names(vals) if len(vals) > 1 else []
        for g in got:
            if g["kind"] == "표기 차이":
                fs.append(finding(i, "표기 차이(공백): " + g["desc"], g["places"], view="형식"))
            else:
                fs.append(finding(i, "이름 다름 — " + g["desc"], g["places"]))
        col = {"목록": L, "장절 제목": B, "본문 표": F}
        ev.append(ev_row(i, {L: r.get("name") or "(이름 없음)", B: st or "(이름 없음)", F: it.get("table_name") or "—", H: "ID"},
                         {L: r["locs"].get("name"), B: it["section_loc"], F: it.get("table_name_loc")},
                         " · ".join(dict.fromkeys("이름 다름" if g["kind"] != "표기 차이" else "표기 차이" for g in got)) or "같음",
                         [col[p] for g in got for p in g["bad"]]))
    return fs, ev


@check("상세-03", GROUP, "구조", "종류코드별 목록 ↔ 본문 제목 ↔ 표 이름", "DS")
def d03(m):
    fs, notes, skipped, ev, done = [], [], [], [], []
    cm = component_map(m)
    why = unavailable(m, "ds_components", ("func",))
    if why:
        skipped.append(f"{why} — 컴포넌트 목록 부분")
    else:
        done.append(f"컴포넌트 목록 {len(cm['list'])}개 ↔ 본문 컴포넌트 절 {len(cm['body'])}개 "
                    f"(짝 {sum(1 for c in cm['list'] if c['pair'])}개)")
        f, n, e = component_part(m, cm)
        fs, notes, ev = fs + f, notes + n, ev + e
    for key, (kd, label) in SUB_LISTS.items():
        why, ok = sub_list_unavailable(m, key)
        if why:
            skipped.append(f"{why} — {label} 부분")
        if ok:
            done.append(f"{label} {sum(1 for r in m['lists'][key] if 'group' not in r)}행")
            f, e = sub_list_part(m, key, kd, label)
            fs, ev = fs + f, ev + e
    return result("상세-03", fs, summary=" · ".join(done) or "견줄 목록 없음", skipped=skipped, notes=notes, performed=bool(done),
                  evidence=evidence(C3, ev, "컴포넌트 목록은 컴포넌트마다 본문 컴포넌트 절과 짝짓고(함수 이름 먼저 — 여러 절에 같은 "
                                            "이름이 있으면 근거로 안 씀 → 컴포넌트 이름 → 포함) 이름·소속 함수를 견줌. "
                                            "시퀀스·인터페이스·테이블 목록은 ID 로 짝짓고 목록·장절 제목·본문 표 이름을 견줌"))


# ---------------------------------------------------------------- 상세-04 출처 기입 양식
V_ORDER = ["빈칸·TBD", "문서번호 누락", "순서 역전", "다른 문서명", "범위 오류", "꼴 혼용"]
RE_DOCNAME = re.compile(r"[^\n]*?(?:기본|상세)\s*설계서")
RE_NO_HEAD = re.compile(iu.RE_DOCNO.pattern + r"\s*_\s*")
RE_LEAD = re.compile(r"^[\s*●•·\-–:]+")


def read_source(text):
    """출처 글 → dict(cites=[{form, no, name, ids}], ids_only)
    문서명(…기본설계서/…상세설계서)을 기준점으로 앞뒤를 본다.
      정식          '문서번호_문서명' 뒤에 요구사항 ID
      문서번호 누락  문서명 뒤에 ID 가 있는데 앞에 '문서번호_' 가 없음
      순서 역전     ID 가 문서명 앞에만 있음
    문서명이 없는 줄의 요구사항 ID 는 'ID 만 적은 꼴'(ids_only)."""
    cites, loose = [], False
    for line in (text or "").split("\n"):
        ms = list(RE_DOCNAME.finditer(line))
        if not ms:
            loose = loose or bool(iu.rq_list(line))
            continue
        for n, mt in enumerate(ms):
            end = ms[n + 1].start() if n + 1 < len(ms) else len(line)
            name = mt.group(0)
            ids_here = list(iu.RE_ID.finditer(name))
            cut = ids_here[-1].end() if ids_here else 0
            before, name = iu.rq_list(name[:cut]), name[cut:]
            heads = list(RE_NO_HEAD.finditer(name))
            no = heads[-1].group(0).split("_")[0].strip() if heads else None
            name = RE_LEAD.sub("", name[heads[-1].end():] if heads else name).strip()
            after = iu.rq_list(line[mt.end():end])
            form = ("정식" if no else "문서번호 누락") if after else "순서 역전" if before else "문서명만"
            cites.append(dict(form=form, no=no, name=name, ids=after or before))
    return dict(cites=cites, ids_only=loose)


@check("상세-04", GROUP, "형식", "출처 기입 양식", "DS")
def d04(m):
    an = m.get("pair") or {}
    an_no, an_title = an.get("docno"), an.get("title")
    viol = OrderedDict()                    # (위반, 종류코드) → {ID: 설명}
    forms = {"정식": set(), "ID만": set()}
    got_form = {}

    def add(typ, i, desc):
        viol.setdefault((typ, iu.kind_of(i)), OrderedDict()).setdefault(i, desc)
    srcs = [(i, it["source"]) for i, it in sorted(m["items"].items()) if i.startswith("DS-") and it.get("source")]
    for i, src in srcs:
        if src["state"] in ("빈칸", "TBD"):
            add("빈칸·TBD", i, "출처가 비었음" if src["state"] == "빈칸" else "출처가 TBD")
            got_form[i] = [src["state"]]
            continue
        rs = read_source(src["text"])
        got_form[i] = [c["form"] for c in rs["cites"]] + (["요구사항 ID 만"] if rs["ids_only"] else [])
        for c in rs["cites"]:
            if c["form"] == "문서번호 누락":
                add("문서번호 누락", i, f"'{clip(c['name'], 40)}' 앞에 '문서번호_' 가 없음")
            elif c["form"] == "순서 역전":
                add("순서 역전", i, f"요구사항 ID 가 '{clip(c['name'], 40)}' 앞에 옴")
            elif c["form"] == "정식":
                forms["정식"].add(i)
                # 문서명 띄어쓰기·밑줄('가상 예약 기능_기본설계서')과 '기본설계서' 낱말은 보지 않는다(파일 이름의 문서명과 같은 꼴로)
                if an_no and c["no"] == an_no and an_title and \
                        K(iu.RE_KIND_WORD.sub("", c["name"]).replace("_", " ")) != K(an_title):
                    add("다른 문서명", i, f"'{clip(c['name'], 40)}' vs 짝 기본설계서 문서명 '{clip(an_title, 40)}'")
        if rs["ids_only"]:
            forms["ID만"].add(i)
        errs = [e for _, e in iu.ranges(src["text"]) if e]
        if errs:
            add("범위 오류", i, ", ".join(errs))
    a, b = forms["정식"], forms["ID만"]
    if a and b:
        minor, label = (a, "정식 꼴") if len(a) < len(b) else (b, "요구사항 ID 만 적은 꼴")
        for i in sorted(minor):
            add("꼴 혼용", i, f"문서 안에 정식 꼴 {len(a)}개와 ID 만 {len(b)}개가 섞임 — 적은 쪽({label})")
    src_of = dict(srcs)
    fs = []
    for (typ, kd), lst in sorted(viol.items(), key=lambda x: (V_ORDER.index(x[0][0]), x[0][1])):
        shown = "; ".join(f"{i} {d}" if typ not in ("빈칸·TBD", "꼴 혼용") else i for i, d in list(lst.items())[:6])
        more = f" 외 {len(lst) - 6}개" if len(lst) > 6 else ""
        tail = f" — {next(iter(lst.values()))}" if typ == "꼴 혼용" else ""
        fs.append(finding(f"{kd} 출처 — {typ}", f"{typ} {len(lst)}개: {shown}{more}{tail}",
                          [place(i, src_of[i]["loc"], src_of[i]["text"] or "(빈칸)", True) for i in lst]))
    bad_of = {}
    for (typ, _), lst in viol.items():
        for i in lst:
            bad_of.setdefault(i, []).append(typ)
    A, B = "출처 칸", "판별한 꼴"
    ev = [ev_row(i, {A: src["text"] or "(빈칸)", B: ", ".join(dict.fromkeys(got_form[i])) or "(인용 없음)"}, {A: src["loc"]},
                 " · ".join(sorted(set(bad_of[i]), key=V_ORDER.index)) if i in bad_of else "맞음", [A, B] if i in bad_of else [])
          for i, src in srcs]
    tally = Counter(f for i, _ in srcs for f in dict.fromkeys(got_form[i]))
    skipped = (["짝 기본설계서 없음 — 다른 문서명 확인을 뺌"] if not an_no else
               ["짝 기본설계서 파일 이름에서 문서명을 읽지 못함 — 다른 문서명 확인을 뺌"] if not an_title else [])
    return result("상세-04", fs, summary=f"출처 칸 {len(srcs)}개 — " + (", ".join(f"{x} {n}" for x, n in tally.most_common()) or "없음"),
                  skipped=skipped, compared=len(srcs),
                  evidence=evidence((A, B), ev, "설계 항목 표의 출처 칸마다 꼴을 판별 — 요구사항 ID 만 / '문서번호_문서명 요구사항ID' "
                                                "정식 꼴은 맞음. 문서번호 누락·순서 역전·다른 문서명(짝 기본설계서 파일 이름의 문서명과 견줌)·"
                                                "범위 오류·빈칸·TBD, 한 문서 안 꼴 혼용(적은 쪽)은 지적"))


# ---------------------------------------------------------------- 상세-05 하위 목록 관련요구사항 ↔ 본문 출처
L5, B5 = "목록 관련 요구사항", "본문 출처"


def components_05(m, cm, tbd, fs, ev, notes):
    """컴포넌트 목록 — 행마다 '그 행의 관련 요구사항 = 그 행 함수칸 함수들의 본문 출처를 모은 것'.
    - 합친 관련 요구사항 칸은 지도가 줄마다 같은 값으로 복사해 둔다. 행마다 함수가 하나면 곧 '함수마다 같은 값'
      (11-18 사용자 원칙 — 소속 함수 모두가 그 요구사항들을 출처로 함)
    - 한 행 함수칸에 함수가 여럿이면 그 함수들 출처의 합 (11-18 사용자 결정)
    함수 이름으로 한 함수도 찾지 못한 컴포넌트는, 짝지은 절이 있으면 그 절 아래 함수 출처의 합과 견준다(옛 방식)."""
    items = m["items"]
    unknown = []

    def src_of(h):
        return (h, items[h]["source"]) if items[h].get("source") else None
    for c in cm["list"]:
        nm = clip(c["name"], 40)
        if c["reference"]:
            for r in c["rows"]:
                ev.append(ev_row(f"{nm} {r['row']}행", {L5: r.get("rq", ""), B5: ""}, {L5: r["locs"].get("rq")},
                                 "비교 안 함 — 다른 문서 참조 행"))
            continue
        pairs = [(f, func_of(cm, c, f)) for f in c["funcs"]]
        if not any(h for _, h in pairs):
            srcs = [x for x in map(src_of, cm["body"][c["pair"]]["funcs"] if c["pair"] else []) if x]
            if not srcs:
                unknown.append(nm)
                for r in c["rows"]:
                    ev.append(ev_row(f"{nm} {r['row']}행", {L5: r.get("rq", ""), B5: "(소속 함수를 찾지 못함)"},
                                     {L5: r["locs"].get("rq")}, "비교 안 함 — 소속 함수를 찾지 못함(상세-03 이 봄)"))
                continue
            text = "\n".join(dict.fromkeys(r.get("rq", "") for r in c["rows"]))
            lp = dedup([place(L5, r["locs"].get("rq"), r.get("rq", "")) for r in c["rows"]])
            compare(f"컴포넌트 '{nm}'", "컴포넌트 목록", text, lp, srcs,
                    f"짝지은 절 아래 함수 {len(srcs)}개 출처 합 — 함수 이름으로 못 찾음", tbd, fs, ev)
            continue
        for r in c["rows"]:
            row = [(f, h) for f, h in pairs if f["row"] is r]
            if not row:
                continue
            lp = [place(L5, r["locs"].get("rq"), r.get("rq", ""))]
            key = f"{nm} · {clip(row[0][0]['name'], 40)}" if len(row) == 1 else f"{nm} {r['row']}행 (함수 {len(row)}개)"
            lost = [f["name"] for f, h in row if h is None]
            srcs = [x for x in (src_of(h) for _, h in row if h) if x]
            if not srcs:
                why = "본문에 같은 이름 함수 없음(상세-03 이 봄)" if len(lost) == len(row) else "본문 출처 칸 없음"
                ev.append(ev_row(key, {L5: r.get("rq", ""), B5: f"({why})"}, {L5: lp[0]["loc"]}, f"비교 안 함 — {why}"))
                continue
            how = (f"{r['row']}행 함수 → {srcs[0][0]}" if len(row) == 1 else f"{r['row']}행 함수 {len(srcs)}개 출처 합")
            if lost:
                how += f", 본문에서 못 찾은 함수 {len(lost)}개 뺌: {', '.join(clip(x, 30) for x in lost)}"
            compare(key, "컴포넌트 목록", r.get("rq", ""), lp, srcs, how, tbd, fs, ev)
    if unknown:
        notes.append(f"소속 함수를 찾지 못해 견주지 못한 컴포넌트 {len(unknown)}개: {', '.join(unknown)} (상세-03 이 봄)")


def compare(key, label, a, ap, srcs, how, tbd, fs, ev):
    """목록 관련 요구사항 a ↔ 본문 출처들 srcs [(ID, 출처)] 의 합.
    불일치는 지적, TBD·빈칸은 tbd[label] 에 모으고, 근거 줄을 남긴다. 펼치면 같은데 한쪽만 범위(~)면 표기 차이."""
    ta = blank_tbd(a)
    tb = all(blank_tbd(s["text"]) for _, s in srcs)
    sa = rq_set(a)
    sets = [(h, s, rq_set(s["text"])) for h, s in srcs]
    sb = set().union(*(x for _, _, x in sets))
    bad = not (ta or tb) and sa != sb
    b_text = "\n".join(s["text"] for _, s in srcs)
    rng = (not (ta or tb or bad) and len(srcs) == 1 and len(sa) > 1
           and bool(iu.ranges(a)) != bool(iu.ranges(b_text)))
    one = len(srcs) == 1

    def b_bad(s, x):
        if ta or tb:
            return blank_tbd(s["text"]) and tb
        return rng or (bad and (one or bool(x - sa)))
    pl = [place(p["where"], p["loc"], p["text"] or "(빈칸)", ta or rng or (bad and bool(sa - sb or one))) for p in ap] + \
         [place(f"{B5} ({h})", s["loc"], s["text"] or "(빈칸)", b_bad(s, x)) for h, s, x in sets]
    verdict = ("TBD·빈칸 — " + ("둘 다" if ta and tb else "목록" if ta else "본문 출처") if ta or tb
               else "불일치" if bad else "표기 차이(범위 표기)" if rng else "같음")
    ev.append(ev_row(key, {L5: a or "(빈칸)", B5: (b_text or "(빈칸)") + f"  ← {how}"},
                     {L5: ap[0]["loc"] if ap else None, B5: srcs[0][1]["loc"]}, verdict,
                     [x for x, on in ((L5, ta or bad or rng), (B5, tb or bad or rng)) if on]))
    if ta or tb:
        tbd.setdefault(label, []).append((key, verdict.split(" — ")[1], pl))
    elif bad:
        extra = [h for h, _, x in sets if x - sa]
        tail = "" if one else f" ({how}" + (f" — 목록 밖 요구사항이 적힌 함수: {', '.join(extra)}" if extra else "") + ")"
        fs.append(finding(key, f"관련 요구사항 불일치 — {diff_text('목록', sa, '본문 출처', sb)}{tail}", pl))
    elif rng:
        fs.append(finding(key, f"표기 차이: {'목록' if iu.ranges(a) else '본문 출처'}은 범위 표기, 다른 쪽은 낱개", pl, view="형식"))


@check("상세-05", GROUP, "추적성", "하위 목록 관련요구사항 ↔ 본문 출처", "DS")
def d05(m):
    fs, skipped, notes, ev, done = [], [], [], [], []
    tbd = OrderedDict()                     # 목록 이름 → [(항목, 어느 쪽, 자리들)]
    why = unavailable(m, "ds_components", ("rq", "func"))
    if why:
        skipped.append(f"{why} — 컴포넌트 목록 부분")
    else:
        done.append("컴포넌트 목록")
        components_05(m, component_map(m), tbd, fs, ev, notes)
    for key, (kd, label) in SUB_LISTS.items():
        why, ok = sub_list_unavailable(m, key, ("rq",))
        if why:
            skipped.append(f"{why} — {label} 부분")
        if not ok:
            continue
        done.append(label)
        for r in m["lists"][key]:
            if "group" in r:
                continue
            ids = [i for i in r.get("id_ids", []) if i.startswith("DS-")]
            i = ids[0] if ids else f"{label} {r['row']}행"
            lp = [place(L5, r["locs"].get("rq"), r.get("rq", ""))]
            it = m["items"].get(i)
            if it is None:
                # 짝 지을 본문이 없어도(상세-03 몫) 목록 쪽 관련 요구사항이 비었거나 TBD 면 그것만으로 지적
                if blank_tbd(r.get("rq")):
                    tbd.setdefault(label, []).append((i, "목록(본문 항목 없음)", [place(L5, lp[0]["loc"], r.get("rq") or "(빈칸)", True)]))
                ev.append(ev_row(i, {L5: r.get("rq") or "(빈칸)", B5: "(본문 항목 없음)"}, {L5: lp[0]["loc"]},
                                 "TBD·빈칸 — 목록(본문 항목 없음)" if blank_tbd(r.get("rq")) else "비교 안 함 — 본문 항목 없음(상세-03 이 봄)",
                                 [L5] if blank_tbd(r.get("rq")) else []))
                continue
            if it.get("source") is None:
                ev.append(ev_row(i, {L5: r.get("rq") or "(빈칸)", B5: "(항목 표에 출처 칸 없음)"}, {L5: lp[0]["loc"]},
                                 "비교 안 함 — 본문 출처 칸 없음"))
                continue
            compare(i, label, r.get("rq", ""), lp, [(i, it["source"])], "같은 ID 항목 표", tbd, fs, ev)
    for label, xs in tbd.items():
        fs.append(finding(label, f"관련 요구사항 또는 본문 출처가 TBD·빈칸 {len(xs)}개: "
                          + ", ".join(f"{k_}({w})" for k_, w, _ in xs[:8]) + (f" 외 {len(xs) - 8}개" if len(xs) > 8 else ""),
                          dedup([p for _, _, ps in xs for p in ps])))
    return result("상세-05", fs, summary="견준 목록: " + (", ".join(done) or "없음"), skipped=skipped, notes=notes,
                  performed=bool(done), compared=sum(1 for x in ev if not x["verdict"].startswith("비교 안 함")),
                  evidence=evidence([L5, B5], ev, "컴포넌트 목록은 행마다 그 행 함수칸 함수들의 본문 출처를 모은 것과, "
                                                  "시퀀스·인터페이스·테이블 목록은 같은 ID 항목 표의 출처와 요구사항 ID 묶음으로 견줌(범위는 펼침)"))


# ---------------------------------------------------------------- 상세-06 부록 A ↔ 본문 출처
def appendix_map(m):
    """부록 A → {설계 항목 ID: {rq: 기본설계서 식별자 집합, tbd: TBD 가 적힌 행이 있음, locs: [자리]}}"""
    ap = OrderedDict()
    for r in m["lists"].get("ds_appendix", []):
        if "group" in r:
            continue
        for d in sorted(x for x in r.get("ds_ids", []) if x.startswith("DS-")):
            e = ap.setdefault(d, {"rq": set(), "tbd": False, "texts": [], "loc": r["locs"].get("rq") or r["locs"].get("ds")})
            e["rq"] |= set(r.get("rq_ids", []))
            e["tbd"] |= iu.has_tbd(r.get("rq"))
            if (r.get("rq") or "").strip() and r["rq"] not in e["texts"]:
                e["texts"].append(r["rq"])
    return ap


@check("상세-06", GROUP, "추적성", "부록 A ↔ 본문 출처", "DS")
def d06(m):
    why = unavailable(m, "ds_appendix", ("ds", "rq"))
    if why:
        return result("상세-06", skipped=[why], performed=False, summary="부록 A 를 읽지 못해 견주지 못함")
    tn = table_label(m, "ds_appendix")
    ap = appendix_map(m)
    A6, B6 = "부록 A 기본설계서 식별자", "본문 출처"
    tbd, bad, absent, n, ev = [], [], [], 0, []
    for i, it in m["items"].items():
        src = it.get("source")
        if src is None or not i.startswith("DS-"):
            continue
        b = src["text"]
        if i not in ap:
            absent.append(i)
            ev.append(ev_row(i, {A6: "(없음)", B6: b or "(빈칸)"}, {B6: src["loc"]}, "비교 안 함 — 부록 A 에 없음(상세-02 가 봄)", [A6]))
            continue
        n += 1
        e = ap[i]
        av = (", ".join(sorted(e["rq"])) + (" (TBD 적힌 행 있음)" if e["tbd"] else "")) if e["rq"] or e["tbd"] else "(빈칸)"
        ta, tb = e["tbd"] or not e["rq"], blank_tbd(b)
        sb = rq_set(b)
        off = not (ta or tb) and e["rq"] != sb
        pl = [place(A6, e["loc"], "\n".join(e["texts"]) or "(빈칸)", ta or off), place(B6, src["loc"], b or "(빈칸)", tb or off)]
        verdict = ("TBD·빈칸 — " + ("둘 다" if ta and tb else "부록 A" if ta else "본문 출처")) if ta or tb else "불일치" if off else "같음"
        ev.append(ev_row(i, {A6: av, B6: b or "(빈칸)"}, {A6: e["loc"], B6: src["loc"]}, verdict,
                         [x for x, on in ((A6, ta or off), (B6, tb or off)) if on]))
        if ta or tb:
            tbd.append((i, verdict.split(" — ")[1], pl))
        elif off:
            bad.append((i, diff_text("부록 A", e["rq"], "본문 출처", sb), pl))
    fs = []
    if bad:
        fs.append(finding(tn, f"부록 A 와 본문 출처가 다른 설계 항목 {len(bad)}개: "
                          + "; ".join(f"{i} ({d})" for i, d, _ in bad[:6]) + (f" 외 {len(bad) - 6}개" if len(bad) > 6 else ""),
                          [p for _, _, ps in bad for p in ps]))
    if tbd:
        fs.append(finding(tn, f"부록 A 또는 본문 출처가 TBD·빈칸인 설계 항목 {len(tbd)}개: "
                          + ", ".join(f"{i}({w})" for i, w, _ in tbd[:8]) + (f" 외 {len(tbd) - 8}개" if len(tbd) > 8 else ""),
                          dedup([p for _, _, ps in tbd for p in ps])))
    summary = f"부록 A 와 본문 출처 두 곳에 모두 있는 설계 항목 {n}개 비교" + \
        (f", 부록 A 에 없는 {len(absent)}개는 뺌(상세-02 가 봄)" if absent else "")
    return result("상세-06", fs, summary=summary, compared=n,
                  evidence=evidence([A6, B6], ev, "설계 항목마다 부록 A 의 기본설계서 식별자(여러 행이면 합)와 본문 항목 표의 출처를 "
                                                  "요구사항 ID 묶음으로 견줌(범위는 펼침)"))
