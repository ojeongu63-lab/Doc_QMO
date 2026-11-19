"""공통-01~04 — 기본설계서·상세설계서 각각에 돈다(공통-05~17 은 다음에).

로직은 reference/09_체크별_로직.md 4장.
    공통-01 문서번호: 파일 이름 ↔ 표지
    공통-02 버전: 파일 이름 ↔ 개정이력 최신(버전이 적힌 마지막 행)
    공통-03 제정·개정일자: 표지 ↔ 개정이력(날짜가 적힌 첫 행·마지막 행)
    공통-04 번호 순서 및 결번: ID 일련번호, 목록 차례, 장절 단계, (기본설계서) 참고문헌 번호
파일 이름은 문서 밖이라 칠할 자리가 없다(자리 loc 없음 — 목록에만 보인다).
"""
import re
from collections import OrderedDict

from .. import ids as iu
from ..config import CFG
from .base import K, check, ev_row, evidence, finding, place, result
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
