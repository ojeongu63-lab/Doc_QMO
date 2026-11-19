"""공통-01~09, 18 — 기본설계서·상세설계서 각각에 돈다(공통-10~17 은 다음에).

로직은 reference/09_체크별_로직.md 4장.
    공통-01 문서번호: 파일 이름 ↔ 표지
    공통-02 버전: 파일 이름 ↔ 개정이력 최신(버전이 적힌 마지막 행)
    공통-03 제정·개정일자: 표지 ↔ 개정이력(날짜가 적힌 첫 행·마지막 행)
    공통-04 번호 순서 및 결번: ID 일련번호, 목록 차례, 장절 단계, (기본설계서) 참고문헌 번호
    공통-05 고유성: 목록·장절 제목·추적성 표(부록 A 짝)의 ID 중복, (상세) 같은 종류 안 이름 중복
    공통-06 TBD·미작성: 문서 지도가 훑어 둔 TBD 자리·양식 안내 글귀·예시 표를 장절마다
    공통-07 식별자 형식 준수: 식별자 형식 표의 형식(자릿수) ↔ 문서의 식별자처럼 보이는 글
    공통-08 장절 제목 ID 표기 형식: '이름 [ID: 식별자]'
    공통-09 코드 정의 ↔ 사용: 코드표 셋 ↔ 그 문서가 부여한 ID 의 코드
    공통-18 양식 글자색(파란 글씨) 남음: 옛 체크리스트에 없는 항목(사용자 결정, 2026-11-19). 양식의 파란 글씨는
            '채우거나 바꾸라'는 안내 색이라 제출 문서에서는 모두 검은색이어야 한다
파일 이름은 문서 밖이라 칠할 자리가 없다(자리 loc 없음 — 목록에만 보인다).
"""
import re
from collections import Counter, OrderedDict

from .. import ids as iu
from ..config import CFG
from .base import K, check, clip, ev_row, evidence, finding, is_tbd, place, result
from .places import own_id_locs, table_label, unavailable

GROUP = "공통사항"
FILE = "파일 이름(문서 밖)"


def runs(nums):
    """번호들 → '003, 007~009' (이어진 번호는 묶음)"""
    out, nums = [], sorted(nums)
    i = 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(f"{nums[i]:03d}" if i == j else f"{nums[i]:03d}~{nums[j]:03d}")
        i = j + 1
    return ", ".join(out)


# ---------------------------------------------------------------- 공통-01 문서번호
@check("공통-01", GROUP, "형식", "문서번호: 파일명 ↔ 표지", "both")
def c01(m):
    f = m["file"].get("docno")
    cv = m["cover"].get("문서번호")
    A, B = "파일 이름", "표지 문서번호"
    how = "파일 이름 앞의 문서번호(예: ABC-AN-008, 앞의 '(…)' 는 무시)와 표지의 '문서번호:' 값에서 뽑은 문서번호를 견줌"

    def ev(verdict, bad=()):
        return evidence((A, B), [ev_row(f or "(파일 이름에 없음)", {A: f or "(없음)", B: cv["text"] if cv else "(없음)"},
                                        {B: cv["loc"]} if cv else {}, verdict, bad)], how)
    if not f:
        return result("공통-01", summary="파일 이름에서 문서번호를 읽지 못함", skipped=["파일 이름에서 문서번호를 읽지 못함"],
                      performed=False, evidence=ev("비교 안 함 — 파일 이름에 문서번호 없음", [A]))
    if not cv:
        return result("공통-01", [finding("표지", "표지에 문서번호가 없음", [place(B, None, "표지에서 '문서번호:' 를 찾지 못함", True)])],
                      summary=f"파일 이름 {f}, 표지 문서번호 없음", evidence=ev("표지에 없음", [B]))
    if cv.get("docno") != f:
        fs = [finding("표지 문서번호", f"파일 이름 {f} vs 표지 {cv['text']}",
                      [place(FILE, None, f, True), place(B, cv["loc"], cv["text"], True)])]
        return result("공통-01", fs, summary=f"파일 이름 {f} · 표지 {cv['text']}", evidence=ev("다름", [A, B]))
    return result("공통-01", summary=f"{f} 같음", evidence=ev("같음"))


# ---------------------------------------------------------------- 공통-02 버전
@check("공통-02", GROUP, "형식", "버전: 파일명 ↔ 개정이력 최신", "both")
def c02(m):
    why = unavailable(m, "revision", ("version",))
    if why:
        return result("공통-02", skipped=[why], performed=False, summary="개정이력을 읽지 못해 견주지 못함")
    fv = iu.parse_version(m["file"].get("version") or "")
    if not fv:
        return result("공통-02", skipped=["파일 이름에서 버전을 읽지 못함"], performed=False, summary="파일 이름에 버전 없음")
    rows = [r for r in m["lists"]["revision"] if "group" not in r and (r.get("version") or "").strip()]
    A, B = "파일 이름 버전", "개정이력 최신 버전"
    how = "파일 이름 끝의 버전(_v1.2)과, 개정이력 표에서 버전이 적힌 마지막 행의 버전을 견줌(숫자.숫자만 봄)"
    tn = table_label(m, "revision")
    if not rows:
        return result("공통-02", [finding(tn, "개정이력에 버전이 없음", [place(tn, m["tables"]["revision"]["loc"], "", True)])],
                      summary=f"파일 이름 v{fv}, 개정이력 버전 없음",
                      evidence=evidence((A, B), [ev_row(f"v{fv}", {A: f"v{fv}", B: "(없음)"}, {}, "개정이력에 버전 없음", [B])], how))
    last = rows[-1]
    lv = iu.parse_version(last["version"])
    lval = f"{last['version']} ({last['row']}행 — 버전이 적힌 마지막 행)"
    same = lv == fv
    ev = evidence((A, B), [ev_row(f"v{fv}", {A: f"v{fv}", B: lval}, {B: last["locs"].get("version")},
                                  "같음" if same else "다름", [] if same else [A, B])], how)
    if not same:
        fs = [finding(f"{tn} {last['row']}행", f"파일 이름 v{fv} vs 개정이력 최신 {last['version']}",
                      [place(FILE, None, f"v{fv}", True), place(f"{tn} {last['row']}행 버전", last["locs"].get("version"), last["version"], True)])]
        return result("공통-02", fs, summary=f"파일 이름 v{fv} · 개정이력 {last['version']}", evidence=ev)
    return result("공통-02", summary=f"v{fv} 같음", evidence=ev)


# ---------------------------------------------------------------- 공통-03 제정·개정일자
@check("공통-03", GROUP, "형식", "제정·개정일자 ↔ 개정이력", "both")
def c03(m):
    why = unavailable(m, "revision", ("date",))
    if why:
        return result("공통-03", skipped=[why], performed=False, summary="개정이력을 읽지 못해 견주지 못함")
    rv = m["revision"] or {}
    tn = table_label(m, "revision")
    A, B = "표지", "개정이력"
    how = "표지의 제정일자는 개정이력에서 날짜가 적힌 첫 행, 개정일자는 마지막 행의 날짜와 견줌(날짜 꼴 차이는 무시)"
    if not rv.get("first_date"):
        return result("공통-03", [finding(tn, "개정이력에 날짜가 없음", [place(tn, m["tables"]["revision"]["loc"], "", True)])],
                      summary="개정이력 날짜 없음",
                      evidence=evidence((A, B), [ev_row("개정이력", {A: "—", B: "(날짜 없음)"}, {}, "개정이력에 날짜 없음", [B])], how))
    rows = {r["row"]: r for r in m["lists"]["revision"] if "group" not in r}
    fs, ev, said = [], [], []
    for label, want, ref in (("제정일자", rv["first_date"], "최초"), ("개정일자", rv["last_date"], "최신")):
        wloc = rows[want["row"]]["locs"].get("date") if want["row"] in rows else None
        wval = f"{want['text']} ({want['row']}행 — {ref})"
        cv = m["cover"].get(label)
        if not cv:
            fs.append(finding("표지", f"표지에 {label}가 없음", [place(f"표지 {label}", None, "표지에서 찾지 못함", True),
                                                               place(f"{tn} {want['row']}행", wloc, want["text"])]))
            ev.append(ev_row(label, {A: "(없음)", B: wval}, {B: wloc}, "표지에 없음", [A]))
            said.append(f"{label} 표지에 없음")
            continue
        same = cv.get("date") is not None and cv["date"] == want["value"]
        if not same:
            fs.append(finding(f"표지 {label}", f"표지 {cv['text']} vs 개정이력 {ref} {want['text']} ({want['row']}행)",
                              [place(f"표지 {label}", cv["loc"], cv["text"], True), place(f"{tn} {want['row']}행 날짜", wloc, want["text"], True)]))
        ev.append(ev_row(label, {A: cv["text"], B: wval}, {A: cv["loc"], B: wloc}, "같음" if same else "다름", [] if same else [A, B]))
        said.append(f"{label} {'같음' if same else '다름'}")
    return result("공통-03", fs, summary=", ".join(said), evidence=evidence((A, B), ev, how))


# ---------------------------------------------------------------- 공통-04 번호 순서 및 결번
LIST_KEYS = {"AN": ["item_list"], "DS": ["item_list", "ds_sequences", "ds_interfaces", "ds_tables"]}
RE_FULL_ID = re.compile(iu.ID_BODY)
RE_APPENDIX_TITLE = re.compile(r"^\s*부록")


def list_seq(m, key):
    """목록 표 ID 칸의 차례 → [(행, ID, 자리)]. 칸 글 전체가 ID 하나인 행만, 합친 칸(위 행과 같은 자리)은 한 번만"""
    out, last = [], None
    for r in m["lists"].get(key, []):
        if "group" in r:
            continue
        loc, v = r["locs"].get("id"), K(r.get("id"))
        if loc is not None and loc == last:
            continue
        last = loc
        if RE_FULL_ID.fullmatch(v):
            out.append((r["row"], v, loc))
    return out


def level_skips(m):
    """개요 단계가 바로 앞 장절보다 두 단계 이상 깊어진 장절(제목이 '부록'으로 시작하는 장절은 건너뛰고 그 단계부터 다시)"""
    out, prev = [], 0
    for s in m["sections"]:
        if RE_APPENDIX_TITLE.match(s["title"]):
            prev = s["level"]
            continue
        if s["level"] > prev + 1:
            out.append((s, prev))
        prev = s["level"]
    return out


@check("공통-04", GROUP, "구조", "번호 순서 및 결번", "both")
def c04(m):
    fs, ev, notes, skipped, done = [], [], [], [], []
    A, B = "읽은 것", "판별"

    # 1 ID 일련번호 — 같은 종류·구성·분류 묶음마다 1부터 최댓값 사이에 빠진 번호
    locs = own_id_locs(m)
    groups = OrderedDict()
    for i in locs:
        pre, n = i.rsplit("-", 1)
        groups.setdefault(pre, {})[int(n)] = i
    for pre in sorted(groups):
        got = groups[pre]
        top = max(got)
        miss = [n for n in range(1, top + 1) if n not in got]
        seen = f"{pre}-001 ~ {pre}-{top:03d} 가운데 {len(got)}개"
        if miss:
            near = sorted({x for n in miss for x in (max((y for y in got if y < n), default=None),
                                                     min((y for y in got if y > n), default=None)) if x is not None})
            pl = [place(f"결번 옆 {got[n]}", locs[got[n]], got[n], True) for n in near]
            fs.append(finding(f"{pre}-…", f"일련번호 결번: {runs(miss)} (001~{top:03d} 가운데 {len(miss)}개)", pl))
            ev.append(ev_row(f"ID 일련번호 {pre}", {A: seen, B: f"결번 {runs(miss)}"}, {A: pl[0]["loc"] if pl else None},
                             f"결번 {len(miss)}개", [B]))
        else:
            ev.append(ev_row(f"ID 일련번호 {pre}", {A: seen, B: "001부터 빠짐없이 이어짐"}, {A: locs[got[min(got)]]}, "이어짐"))
    if groups:
        done.append(f"ID 묶음 {len(groups)}개")

    # 2 목록 차례 — 이웃한 두 행의 접두가 같은데 번호가 같거나 줄면
    need = set(CFG["expected"].get(m["kind"], [])) - set(CFG["expected"]["optional"])
    for key in LIST_KEYS.get(m["kind"], []):
        tn = table_label(m, key)
        if m["tables"].get(key) is None:
            if key in need:
                skipped.append(f"표 없음: {tn} — 목록 차례 부분을 뺌")
            continue
        seq = list_seq(m, key)
        bad = []
        for (_, a, la), (_, b, lb) in zip(seq, seq[1:]):
            if a.rsplit("-", 1)[0] == b.rsplit("-", 1)[0] and int(b[-3:]) <= int(a[-3:]):
                bad.append((f"{a} 다음에 {b}" if a != b else f"{b} 가 연달아 두 번",
                            [place(f"{tn} 앞 행", la, a), place(f"{tn} 다음 행", lb, b, True)]))
        if bad:
            fs.append(finding(tn, f"목록 차례 이상 {len(bad)}곳: " + "; ".join(x for x, _ in bad[:6])
                              + (f" 외 {len(bad) - 6}곳" if len(bad) > 6 else ""), [p for _, ps in bad for p in ps]))
        ev.append(ev_row(f"목록 차례 {tn}", {A: f"ID {len(seq)}행", B: "; ".join(x for x, _ in bad[:6]) or "같은 접두끼리 번호가 커지는 차례"},
                         {A: bad[0][1][1]["loc"] if bad else (seq[0][2] if seq else m["tables"][key]["loc"])},
                         f"차례 이상 {len(bad)}곳" if bad else "차례 맞음", [B] if bad else []))
        done.append(tn)

    # 3 장절 단계 — 두 단계 이상 깊어진 곳(공통-12 와 겹쳐도 됨)
    skips = level_skips(m)
    for s, prev in skips:
        fs.append(finding(f"{s['number']} {s['title']}", f"장절 단계 건너뜀: {prev}단계 다음에 {s['level']}단계",
                          [place("장절 제목", s["loc"], s["title"], True)]))
    ev.append(ev_row("장절 단계", {A: f"장절 {len(m['sections'])}개",
                                   B: ", ".join(f"{s['number']} {s['title']}" for s, _ in skips[:5]) or "두 단계 이상 깊어진 곳 없음"},
                     {A: skips[0][0]["loc"]} if skips else {}, f"건너뜀 {len(skips)}곳" if skips else "건너뜀 없음", [B] if skips else []))
    done.append("장절 단계")

    # 4 참고문헌 번호 (기본설계서만) — 문단 첫머리 [nn] 이 [01]부터 이어지는지
    if m["kind"] == "AN":
        refs = m.get("refs") or []
        if refs:
            got = [x["num"] for x in refs]
            off = [x for k_, x in enumerate(refs, 1) if x["num"] != k_]
            shown = ", ".join(f"[{n:02d}]" for n in got)
            if off:
                fs.append(finding("참고문헌", f"참고문헌 번호가 [01]부터 이어지지 않음: {shown}",
                                  [place(f"{k_}번째 참고문헌", x["loc"], x["text"], x["num"] != k_) for k_, x in enumerate(refs, 1)
                                   if x["num"] != k_ or k_ == 1]))
            ev.append(ev_row("참고문헌", {A: shown, B: "[01]부터 이어짐" if not off else "[01]부터 이어지지 않음"},
                             {A: (off[0] if off else refs[0])["loc"]}, "어긋남" if off else "이어짐", [B] if off else []))
            done.append("참고문헌")
        else:
            notes.append("참고문헌 번호([01] 꼴 문단) 없음 — 참고문헌 부분은 건너뜀")
    return result("공통-04", fs, summary="본 것: " + ", ".join(done), skipped=skipped, notes=notes,
                  evidence=evidence((A, B), ev, "ID 일련번호는 같은 종류·구성·분류 묶음마다 001부터 빠짐없이 이어지는지, 목록 표는 같은 접두끼리 "
                                                "번호가 커지는 차례인지, 장절은 두 단계 이상 깊어진 곳이 있는지, (기본설계서) 참고문헌 [nn] 번호가 "
                                                "[01]부터 이어지는지"))


# ---------------------------------------------------------------- 공통-05 고유성
def sec_title(m, number):
    s = next((x for x in m["sections"] if x["number"] == number), None)
    return f"{number} {' '.join(s['title'].split())[:50]}" if s else "첫 장절 앞"


@check("공통-05", GROUP, "구조", "고유성 (ID, 설계 항목 이름)", "both")
def c05(m):
    fs, ev = [], []
    A, B = "읽은 것", "판별"

    def dups(cnt):
        return [(i, n) for i, n in sorted(cnt.items()) if n > 1]

    def dup_text(d, unit="번"):
        return ", ".join(f"{i} {n}{unit}" for i, n in d[:8]) + (f" 외 {len(d) - 8}개" if len(d) > 8 else "")

    # 1 목록 ID 열 · 장절 제목 — 같은 ID 가 두 번 이상
    tn = table_label(m, "item_list")
    if m["tables"].get("item_list") is not None:
        seq = list_seq(m, "item_list")
        locs = OrderedDict()
        for _, i, loc in seq:
            locs.setdefault(i, []).append(loc)
        d = dups({i: len(ls) for i, ls in locs.items()})
        for i, n in d:
            fs.append(finding(tn, f"{tn}에 {i} 가 {n}번", [place(f"{tn} {i}", loc, i, True) for loc in locs[i]]))
        ev.append(ev_row(f"{tn} ID", {A: f"ID {len(seq)}행 (서로 다른 ID {len(locs)}개)", B: dup_text(d) or "겹친 ID 없음"},
                         {A: locs[d[0][0]][0]} if d else {}, f"겹침 {len(d)}개" if d else "겹침 없음", [B] if d else []))
    by_id = OrderedDict()
    for s in m["sections"]:
        if s["id"]:
            by_id.setdefault(s["id"], []).append(s)
    d = dups({i: len(ss) for i, ss in by_id.items()})
    for i, n in d:
        fs.append(finding(", ".join(s["number"] for s in by_id[i]), f"장절 제목에 {i} 가 {n}번",
                          [place("장절 제목", s["loc"], s["title"], True) for s in by_id[i]]))
    ev.append(ev_row("장절 제목 ID", {A: f"ID 가 적힌 장절 제목 {sum(len(x) for x in by_id.values())}개", B: dup_text(d) or "겹친 ID 없음"},
                     {A: by_id[d[0][0]][0]["loc"]} if d else {}, f"겹침 {len(d)}개" if d else "겹침 없음", [B] if d else []))

    # 2 기본: 추적성 표에 같은 요구사항이 두 행 이상 / 상세: 부록 A 에 같은 (설계 항목, 요구사항) 짝이 두 번 이상
    def rows_once(key, cols):
        """합친 칸이 줄마다 복사돼 같은 자리를 또 읽는 행은 뺀다"""
        prev = None
        for r in m["lists"].get(key, []):
            if "group" in r:
                continue
            here = tuple(r["locs"].get(c) for c in cols)
            if here == prev:
                continue
            prev = here
            yield r
    if m["kind"] == "AN" and m["tables"].get("an_trace") is not None and "rq" in m["tables"]["an_trace"]["cols"]:
        tt = table_label(m, "an_trace")
        locs = OrderedDict()
        for r in rows_once("an_trace", ("rq",)):
            for i in dict.fromkeys(r.get("rq_ids", [])):
                locs.setdefault(i, []).append(r["locs"].get("rq"))
        d = dups({i: len(ls) for i, ls in locs.items()})
        for i, n in d:
            fs.append(finding(tt, f"{tt}에 {i} 가 {n}행", [place(f"{tt} {i}", loc, i, True) for loc in locs[i]]))
        ev.append(ev_row(f"{tt} ID", {A: f"요구사항 {sum(len(x) for x in locs.values())}행 (서로 다른 요구사항 {len(locs)}개)",
                                      B: dup_text(d, "행") or "겹친 요구사항 없음"},
                         {A: locs[d[0][0]][0]} if d else {}, f"겹침 {len(d)}개" if d else "겹침 없음", [B] if d else []))
    if m["kind"] == "DS" and m["tables"].get("ds_appendix") is not None and {"ds", "rq"} <= set(m["tables"]["ds_appendix"]["cols"]):
        ta = table_label(m, "ds_appendix")
        locs = OrderedDict()
        for r in rows_once("ds_appendix", ("ds", "rq")):
            for x in dict.fromkeys(i for i in r.get("ds_ids", []) if i.startswith("DS-")):
                for q in dict.fromkeys(r.get("rq_ids", [])):
                    locs.setdefault((x, q), []).append(r["locs"].get("ds"))
        d = [(k_, len(ls)) for k_, ls in locs.items() if len(ls) > 1]
        for (x, q), n in d:
            fs.append(finding(ta, f"{ta}에 {x} ↔ {q} 가 {n}번", [place(f"{ta} {x}", loc, f"{x} ↔ {q}", True) for loc in locs[(x, q)]]))
        ev.append(ev_row(f"{ta} 짝", {A: f"(설계 항목, 요구사항) 짝 {sum(len(x) for x in locs.values())}개 (서로 다른 짝 {len(locs)}개)",
                                     B: ", ".join(f"{x}↔{q} {n}번" for (x, q), n in d[:6]) or "겹친 짝 없음"},
                         {A: locs[d[0][0]][0]} if d else {}, f"겹침 {len(d)}개" if d else "겹침 없음", [B] if d else []))

    # 3 상세: 같은 종류 안에서 서로 다른 ID 가 같은 이름(장절 제목 이름·본문 표 이름, 공백·대소문자 무시, TBD 뺌)
    if m["kind"] == "DS":
        items = [it for i, it in m["items"].items() if i.startswith("DS-")]
        for kd in sorted({it["kind"] for it in items}):
            label = "함수명" if kd == "SCD" else f"{kd} 이름"
            groups = OrderedDict()
            mine = [it for it in items if it["kind"] == kd]
            for it in mine:
                for nm in (it.get("table_name") or "", it.get("name") or ""):
                    if K(nm) and not is_tbd(nm):
                        groups.setdefault(K(nm).lower(), [nm, OrderedDict()])[1][it["id"]] = it
            done = []
            for nm, its in sorted(groups.values(), key=lambda g: -len(g[1])):
                ids = set(its)
                if len(ids) < 2 or any(ids <= x for x in done):        # 이미 낸 묶음에 들면 다시 내지 않는다
                    continue
                done.append(ids)
                fs.append(finding(f"{label} '{clip(nm, 40)}'", f"{label}이 같은 서로 다른 ID {len(ids)}개: {', '.join(sorted(ids))}",
                                  [place(i, it["section_loc"], nm, True) for i, it in sorted(its.items())][:20]))
            ev.append(ev_row(f"{kd} 이름", {A: f"{kd} 항목 {len(mine)}개의 장절 제목·본문 표 이름 (서로 다른 이름 {len(groups)}개)",
                                           B: ", ".join(f"'{clip(next(iter(g)), 20)}' {len(g)}개" for g in done[:6]) or "같은 이름 없음"},
                             {}, f"같은 이름 {len(done)}묶음" if done else "같은 이름 없음", [B] if done else []))
    return result("공통-05", fs, summary=f"겹침 {len(fs)}건" if fs else "겹친 ID·이름 없음",
                  evidence=evidence((A, B), ev, "ID 는 목록·장절 제목·추적성 표(상세는 부록 A 의 (설계 항목, 요구사항) 짝)마다 한 번씩만 나오는지, "
                                                "(상세) 설계 항목 이름은 같은 종류 안에서 서로 다른 ID 가 같은 이름을 쓰지 않는지 셈"))


# ---------------------------------------------------------------- 공통-06 TBD·미작성
@check("공통-06", GROUP, "구조", "TBD·미작성", "both")
def c06(m):
    by = OrderedDict()
    for x in m.get("tbd", []):
        by.setdefault(x["section"], []).append(("TBD", x))
    for x in m.get("template_marks", []):
        by.setdefault(x["section"], []).append(("양식", x))
    fs = []
    for sec, xs in by.items():
        n = Counter(k_ for k_, _ in xs)
        fields = Counter(x["where"] for _, x in xs)
        ftext = ", ".join(f"{f} {c}" if c > 1 else f for f, c in fields.items())
        head = f"TBD {len(xs)}곳" if set(n) == {"TBD"} else f"미작성 {len(xs)}곳(TBD {n['TBD']}, 양식 그대로 {n['양식']})"
        fs.append(finding(sec_title(m, sec), f"{head} — {ftext}",
                          [place(x["where"], x["loc"], x["text"], True) for _, x in xs][:30]))
    A, B = "TBD", "양식 그대로"
    ev = []
    for sec in ([""] if "" in by else []) + [s["number"] for s in m["sections"]]:
        xs = by.get(sec, [])
        t = [x for k_, x in xs if k_ == "TBD"]
        f = [x for k_, x in xs if k_ == "양식"]
        ev.append(ev_row(sec_title(m, sec), {A: f"{len(t)}곳", B: f"{len(f)}곳" + (f" ({', '.join(dict.fromkeys(x['text'] for x in f))})" if f else "")},
                         {**({A: t[0]["loc"]} if t else {}), **({B: f[0]["loc"]} if f else {})},
                         "있음" if xs else "없음", [c for c, w in ((A, t), (B, f)) if w]))
    nt, nf = len(m.get("tbd", [])), len(m.get("template_marks", []))
    return result("공통-06", fs, summary=f"TBD {nt}곳, 양식 그대로 {nf}곳 — 장절 {len(fs)}개",
                  evidence=evidence((A, B), ev, "장절 제목·본문 문단·표 칸(첫 장절 앞 표·목차 표·개정이력은 뺌)의 TBD 표시와, 배포 양식을 그대로 둔 곳"
                                                "(작성 안내 글귀가 남은 문단·표, 예시 낱말이 든 표, 본문 칸이 파란 글씨뿐인 표)을 가장 가까운 앞 장절마다 셈"))


# ---------------------------------------------------------------- 공통-07 식별자 형식 준수
CODE_TABLES = (("kind_codes", "종류코드"), ("comp_codes", "구성코드"), ("class_codes", "분류코드"))


def codes_of(m, key):
    """코드표 '코드' 칸의 코드(대문자 2~3자) → 행 자리"""
    out = OrderedDict()
    for r in m["lists"].get(key, []):
        if "group" in r:
            continue
        c = K(r.get("code"))
        if re.fullmatch(r"[A-Z]{2,3}", c):
            out.setdefault(c, r["locs"].get("code"))
    return out


def strict_pattern(m):
    """식별자 형식 글 → (엄격 정규식 또는 None, 형식 글). 자릿수는 괄호의 'n자리/n글자', 없으면 그 코드표 코드 길이 가운데 가장 흔한 것"""
    fmt = (m.get("id_format") or {}).get("text", "")
    parts = K(fmt).split("-")
    if len(parts) != 5 or parts[0] not in ("RQ", "DS"):
        return None, fmt
    lens = []
    for n, p in enumerate(parts[1:]):
        mm = re.search(r"(\d+)(?:자리|글자)", p)
        if mm:
            lens.append(int(mm.group(1)))
        elif n < 3 and codes_of(m, CODE_TABLES[n][0]):
            lens.append(Counter(len(c) for c in codes_of(m, CODE_TABLES[n][0])).most_common(1)[0][0])
        else:
            lens.append(None)
    if None in lens:
        return None, fmt
    return re.compile(parts[0] + "".join(f"-[A-Z]{{{n}}}" for n in lens[:3]) + f"-[0-9]{{{lens[3]}}}"), fmt


@check("공통-07", GROUP, "형식", "식별자 형식 준수", "both")
def c07(m):
    if not m.get("id_format"):
        return result("공통-07", skipped=["표 없음: 식별자 형식 표"], performed=False, summary="식별자 형식 표를 찾지 못해 견주지 못함")
    rx, fmt = strict_pattern(m)
    if rx is None:
        return result("공통-07", skipped=[f"식별자 형식 글을 읽지 못함 ('{clip(fmt, 40)}')"], performed=False,
                      summary="식별자 형식 글에서 자릿수를 정하지 못함")
    own = "RQ" if m["kind"] == "AN" else "DS"
    fs, ev, bad = [], [], 0
    A, B = "어느 식별자", "판별"
    for x in m.get("id_marks", []):
        t = x["text"]
        if x["glued"]:
            kind, why = "글자가 붙은 식별자", "식별자 앞에 글자가 붙음"
        elif t.startswith(own):
            kind, why = "이 문서가 부여한 식별자", None if rx.fullmatch(t) else "형식과 다름"
        else:
            kind, why = "다른 문서 식별자(인용)", None if re.fullmatch(iu.ID_BODY, t) else "식별자 꼴이 아님"
        if why:
            bad += 1
            fs.append(finding(t, why + (f" ({x['n']}곳)" if x["n"] > 1 else ""), [place("식별자", x["loc"], t, True)]))
        ev.append(ev_row(t, {A: kind, B: why or ("형식에 맞음" if kind.startswith("이 문서") else "식별자 꼴에 맞음")},
                         {A: x["loc"]}, why or "맞음", [B] if why else []))
    ev.sort(key=lambda r: r["verdict"] == "맞음")
    return result("공통-07", fs, summary=f"형식 '{' '.join(fmt.split())}' → {rx.pattern} · 식별자 {len(ev)}개 가운데 어긋남 {bad}개",
                  evidence=evidence((A, B), ev, f"문서 전체 글(장절 제목·문단·표 칸)에서 식별자처럼 보이는 글을 모두 모아, 이 문서가 부여한 식별자({own}-…)는 "
                                                f"식별자 형식 표의 형식({rx.pattern})에, 다른 문서 식별자는 식별자 꼴에 맞는지 봄. "
                                                "앞에 영문자가 붙은 식별자도 지적"))


# ---------------------------------------------------------------- 공통-08 장절 제목 ID 표기 형식
RE_ID_TITLE = re.compile(r"^(?P<name>.*?)(?P<sp>\s*)\[(?P<in1>\s*)(?:(?P<idw>[Ii][Dd])(?P<sp2>\s*):(?P<sp3>\s*))?"
                         r"(?P<id>(?:RQ|DS)-\S*?)(?P<in2>\s*)\]\s*$")


def read_id_title(title):
    """식별자가 든 장절 제목 → dict(ok, id, diffs, canonical), 식별자가 없으면 None. 기준 꼴은 '이름 [ID: 식별자]'"""
    if not (iu.RE_CAND.search(title) or "[" in title and re.search(r"\[\s*ID", title, re.I)):
        return None
    mm = RE_ID_TITLE.match(title.strip())
    if not mm:
        found = iu.RE_CAND.search(title)
        return dict(ok=False, id=found.group(1) if found else "", diffs=[], canonical="")
    g = mm.groupdict()
    name = g["name"].strip()
    diffs = []
    if not name:
        diffs.append("이름 없음")
    elif not g["sp"]:
        diffs.append("'[' 앞 띄어쓰기 없음")
    elif len(g["sp"]) > 1:
        diffs.append("'[' 앞 띄어쓰기 2칸 이상")
    if g["idw"] is None:
        diffs.append("'ID:' 없음")
    else:
        if g["idw"] != "ID":
            diffs.append("'ID' 가 대문자가 아님")
        if g["sp2"]:
            diffs.append("'ID :' 꼴(쌍점 앞 띄어쓰기)")
        if not g["sp3"]:
            diffs.append("'ID:' 뒤 띄어쓰기 없음")
        elif len(g["sp3"]) > 1:
            diffs.append("'ID:' 뒤 띄어쓰기 2칸 이상")
    if g["in1"] or g["in2"]:
        diffs.append("대괄호 안쪽 띄어쓰기")
    return dict(ok=True, id=g["id"], diffs=diffs, canonical=f"{name} [ID: {g['id']}]")


@check("공통-08", GROUP, "형식", "장절 제목 ID 표기 형식", "both")
def c08(m):
    fs, ev = [], []
    A, B = "장절 제목", "판별"
    for s in m["sections"]:
        r = read_id_title(s["title"])
        if not r:
            continue
        title = " ".join(s["title"].split())
        key = r["id"] or s["number"]
        if r["ok"] and not r["diffs"]:
            ev.append(ev_row(key, {A: title, B: "'이름 [ID: 식별자]' 꼴에 맞음"}, {A: s["loc"]}, "맞음"))
            continue
        if not r["ok"]:
            fs.append(finding(f"{s['number']} {clip(title, 50)}", "[ID: …] 표기가 깨짐 — 식별자를 읽을 수 없음",
                              [place("장절 제목", s["loc"], title, True)], view="구조"))
            ev.append(ev_row(key, {A: title, B: "[ID: …] 표기가 깨짐"}, {A: s["loc"]}, "깨짐", [A, B]))
            continue
        desc = "표기 차이: " + ", ".join(r["diffs"]) + f" — 기준 '{r['canonical']}'"
        fs.append(finding(f"{s['number']} {r['id']}", desc, [place("장절 제목", s["loc"], title, True)]))
        ev.append(ev_row(key, {A: title, B: desc}, {A: s["loc"]}, "표기 차이", [A, B]))
    ev.sort(key=lambda r: r["verdict"] == "맞음")
    return result("공통-08", fs, summary=f"식별자가 든 장절 제목 {len(ev)}개 가운데 어긋남 {len(fs)}개",
                  evidence=evidence((A, B), ev, "식별자가 든 장절 제목마다 '이름 [ID: 식별자]' 꼴(대괄호·ID:·띄어쓰기)인지 봄"))


# ---------------------------------------------------------------- 공통-09 코드 정의 ↔ 사용
@check("공통-09", GROUP, "구조", "코드 정의 ↔ 사용", "both")
def c09(m):
    locs = own_id_locs(m)
    fs, notes, skipped, ev, done = [], [], [], [], 0
    A, B = "코드표", "쓴 식별자"
    for n, (key, label) in enumerate(CODE_TABLES):
        why = unavailable(m, key, ("code",))
        if why:
            skipped.append(why)
            continue
        done += 1
        defined = codes_of(m, key)
        used = OrderedDict()
        for x in locs:
            parts = x.split("-")
            if len(parts) == 5:
                used.setdefault(parts[n + 1], []).append(x)
        undef = sorted(set(used) - set(defined))
        if undef:
            ids = sorted(x for c in undef for x in used[c])
            fs.append(finding(table_label(m, key), f"{label}표에 없는 코드를 씀: {', '.join(undef)} — {ids_count(ids)}",
                              [place("쓴 식별자", locs[x], x, True) for x in ids[:20]] + [place(table_label(m, key), m["tables"][key]["loc"], "")]))
        unused = sorted(set(defined) - set(used))
        if unused:
            notes.append(f"{label}: 정의됐으나 이 문서에서 안 쓰는 코드 {', '.join(unused)}")
        for c in sorted(set(defined) | set(used)):
            xs = sorted(used.get(c, []))
            ev.append(ev_row(f"{label} {c}", {A: "정의됨" if c in defined else "(없음)",
                                              B: f"{len(xs)}개" + (f" — {', '.join(xs[:4])}" + (" …" if len(xs) > 4 else "") if xs else "")},
                             {**({A: defined[c]} if c in defined else {}), **({B: locs[xs[0]]} if xs else {})},
                             "정의·씀" if c in defined and xs else "정의 안 된 코드를 씀" if xs else "정의됐으나 안 씀(참고)",
                             [A] if xs and c not in defined else []))
    return result("공통-09", fs, summary=f"코드표 {done}개 견줌", skipped=skipped, notes=notes, performed=bool(done),
                  evidence=evidence((A, B), ev, "그 문서가 부여한 식별자의 종류·구성·분류코드(둘째~넷째 자리)마다 종류코드·구성코드·분류코드 표의 "
                                                "'코드' 칸에 정의된 코드인지 봄. 정의됐으나 안 쓰는 코드는 참고"))


def ids_count(ids):
    return f"그 코드를 쓴 식별자 {len(ids)}개: " + ", ".join(ids[:6]) + (f" 외 {len(ids) - 6}개" if len(ids) > 6 else "")


# ---------------------------------------------------------------- 공통-18 양식 글자색(파란 글씨) 남음
WHY = (("TBD", "내용을 채운 뒤 검은색으로"), ("양식 안내 글", "안내 글을 지움"),
       ("양식 예시 표", "예시를 지우고 실제 내용을 작성"), ("그 밖", "검은색으로 바꿈"))


@check("공통-18", GROUP, "형식", "양식 글자색(파란 글씨) 남음", "both")
def c18(m):
    by = OrderedDict()
    for x in m.get("color_marks", []):
        by.setdefault(x["section"], []).append(x)

    def counts(xs):
        n = Counter(x["why"] for x in xs)
        return ", ".join(f"{w} {n[w]}" for w, _ in WHY if n[w])
    fs = [finding(sec_title(m, sec), f"파란 글씨 {len(xs)}곳({counts(xs)})",
                  [place(f"{x['where']} · {x['why']}", x["loc"], x["text"], True) for x in xs][:30])
          for sec, xs in by.items()]
    A = "파란 글씨"
    ev = []
    for sec in ([""] if "" in by else []) + [s["number"] for s in m["sections"]]:
        xs = by.get(sec, [])
        ev.append(ev_row(sec_title(m, sec), {A: f"{len(xs)}곳" + (f" ({counts(xs)})" if xs else "")},
                         {A: xs[0]["loc"]} if xs else {}, "있음" if xs else "없음", [A] if xs else []))
    xs = m.get("color_marks", [])
    colors = ", ".join(CFG["scan"]["template_colors"])
    return result("공통-18", fs, summary=f"파란 글씨 {len(xs)}곳({counts(xs)}) — 장절 {len(fs)}개" if xs else "파란 글씨 없음",
                  notes=["고칠 일 — " + " / ".join(f"{w}: {d}" for w, d in WHY)] if xs else [],
                  evidence=evidence((A,), ev, f"글자색이 양식 안내 색({colors})인 글을 문서 전체(표지·목차·개정이력 포함)에서 찾아 "
                                              "가장 가까운 앞 장절마다 셈. 제출 문서에서는 모두 검은색이어야 함. "
                                              "까닭: 파란 글이 TBD 면 'TBD', 작성 안내 글귀면 '양식 안내 글', "
                                              "표 본문 칸(라벨 칸 뺌)이 파란 글씨와 TBD 뿐이면 표 하나를 '양식 예시 표'로, 나머지는 '그 밖'"))
