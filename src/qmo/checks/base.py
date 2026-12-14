"""체크 결과의 꼴과 공통 도구.

체크 하나 = 함수 하나. @check 로 등록하고, 문서 지도(map)를 받아 result() 를 돌려준다.
체크는 HWPX 를 직접 보지 않고 문서 지도의 값만 본다.

결과 하나 (JSON 으로 그대로 뷰어에 간다)
    id · group · view · name · target   체크 정보 (예: 기본-01 · 기본설계서 내 · 구조 · ID별 명칭 일치 · AN)
    verdict    적합 / 부적합 / 확인 필요 / 미수행 / 오류
               부적합 = 지적이 하나라도 있음, 미수행 = 검사한 부분이 하나도 없음(표·칸 없음),
               확인 필요 = 지적은 없고 후보만 냄(공통-13·14), 오류 = 체크 코드가 멈춤(고쳐야 할 버그)
    summary    무엇을 몇 개 견줬나
    skipped    못 한 부분과 까닭(일부만 못 했으면 판정은 남은 부분으로)
    notes      판정에 영향 없는 참고
    findings   지적들 [{title, message, view, places: [{where, loc, text, bad, (doc)}], (candidate), (fix), (align), (spots), (overlap)}]
               spots = places 를 잘라 실었을 때 가리킨 자리 전체 [[doc, loc], …], overlap = 같은 자리를 가리킨 다른 체크(overlap.py)
               candidate = 지적이 아니라 후보(공통-13·14), fix = 공통-14 의 {before, after} — 선별 '자체수정'에 미리 채움
               align = 이름·표기 지적(기본-01·03, 상세-01(테이블 SBD 지적은 빼고), 추적-05)의 맞출 글 {ref, options, places: [{loc, doc, text}]} — align_of
               loc 이 None 이면 문서에 없는 자리('목차에 없음' 같은) — 칠할 곳 없이 목록에만 보인다
               doc = 그 자리가 있는 문서의 파일 이름(쌍 체크 추적-01~05 만) — 뷰어가 기본·상세 칸을 고른다
    evidence   근거 표 {how, cols, rows: [{key, values: {칸: 글}, locs: {칸: 자리}, verdict, bad: [칸…]}]}
               적합인 체크도 어디서 무엇을 읽고 판정했는지 남긴다. 쌍 체크는 docs = {칸: 그 칸 자리가 있는 문서의 파일 이름}
"""
import re
from collections import OrderedDict

from .. import ids as iu
from .overlap import attach

K = iu.k
CHECKS = OrderedDict()          # 체크 ID → {id, group, view, name, target, fn}
ZERO_WHY = "견줄 대상이 0개라 검사하지 못함 — 문제가 없다는 뜻이 아님"   # 비교한 수가 0 인 체크의 못 한 부분(12-04 사용자 결정)


def check(cid, group, view, name, target):
    """체크 등록. target: 'AN'(기본설계서) / 'DS'(상세설계서) / 'both'(둘 다 — 공통) / 'pair'(문서 쌍 — fn(기본설계서 지도, 상세설계서 지도))"""
    def deco(fn):
        CHECKS[cid] = dict(id=cid, group=group, view=view, name=name, target=target, fn=fn)
        return fn
    return deco


def clip(x, n=80):
    """화면에 보일 글 — 공백을 한 칸으로, 길면 줄임"""
    x = " ".join(str(x or "").split())
    return x if len(x) <= n else x[:n] + "…"


def place(where, loc, text="", bad=False, doc=None):
    p = OrderedDict(where=where, loc=loc, text=clip(text), bad=bool(bad))
    if doc:
        p["doc"] = doc
    return p


# JavaScript 정규식 \s 와 같은 글자들 — 파이썬 str.split() 은 \x1c~\x1f·\x85 도 공백으로 보고 \ufeff 는 안 봐서 따로 적는다
JS_SPACE = re.compile("[\t\n\x0b\x0c\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+")


def spaced_form(text):
    """공백(줄바꿈·여러 칸)을 한 칸으로 정리한 꼴 — 맞출 글의 갈래를 견줄 때. 선별 계산(select_core.js S.form)과 같은 규칙
    (tests/test_select_core.py 가 두 쪽을 견준다)"""
    return JS_SPACE.sub(" ", str(text or "")).strip(" ")


def align_of(entries):
    """이름·표기 지적의 맞출 글 — 선별 '자체수정'이 수정 전·후를 미리 채우는 바탕(LLM 없이).
    entries = [(자리, 문서 파일 이름 또는 None, 그 자리에서 읽은 원래 글, 다른 쪽인가)]. 자리가 겹치면 처음 것만, 자리·글이 빈 것은 뺀다.
    → {ref: '같음' 쪽 자리 글이 모두 같으면 그 글 아니면 None, options: 글 갈래(많이 쓴 차례, 같으면 먼저 나온 차례),
       places: [{loc, doc, text}]}. 갈래가 둘보다 적으면 None.
    갈래·기준은 공백을 한 칸으로 정리한 꼴로 본다 — 칸 안 줄바꿈·두 칸 띄움은 표기 차이가 아니므로(form_diff 와 같게).
    수정 전으로 쓰는 places 의 text 는 원래 글 그대로.
    text 는 줄이지 않은 원래 글이다 — 자리 글(place 의 text)은 화면용으로 공백을 한 칸으로 줄여서 수정 전으로 쓸 수 없다."""
    seen, places, good = set(), [], []
    for loc, doc, text, bad in entries:
        if not loc or not (text or "").strip() or (loc, doc) in seen:
            continue
        seen.add((loc, doc))
        places.append(OrderedDict(loc=loc, doc=doc, text=text))
        if not bad:
            good.append(text)
    count = OrderedDict()
    for p in places:
        f = spaced_form(p["text"])
        count[f] = count.get(f, 0) + 1
    if len(count) < 2:
        return None
    order = list(count)
    options = sorted(order, key=lambda t: (-count[t], order.index(t)))
    forms = {spaced_form(t) for t in good}
    ref = forms.pop() if len(forms) == 1 else None
    return OrderedDict(ref=ref, options=options, places=places)


def cut(places, n):
    """화면에 실을 자리 places[:n] 과, 잘렸을 때(len(places) > n) 그 지적이 가리킨 자리 전체 [[doc, loc], …](차례 그대로·겹침 없이).
    안 잘렸으면 spots 는 None. 잘린 뒤에 가려진 자리까지 '같은 자리' 로 견주려고(overlap.py) — 가리킨 자리는 bad 이고 loc 이 있는 것"""
    places = list(places)
    if len(places) <= n:
        return places, None
    seen = OrderedDict()
    for p in places:
        if p["bad"] and p["loc"]:
            seen.setdefault((p.get("doc"), p["loc"]), None)
    return places[:n], [[d, loc] for d, loc in seen]


def finding(title, message, places=(), view=None, candidate=False, spots=None):
    """지적 하나. candidate=True 면 지적이 아니라 후보(반자동 체크 — 검토자가 맞는지 고른다).
    spots = places 를 잘라 실었을 때 가리킨 자리 전체(cut)"""
    f = OrderedDict(title=title, message=message, view=view, places=list(places))
    if candidate:
        f["candidate"] = True
    if spots is not None:
        f["spots"] = spots
    return f


def ev_row(key, values, locs, verdict, bad=()):
    bad = [c for c in values if c in bad] + [c for c in dict.fromkeys(bad) if c not in values]
    return OrderedDict(key=key, values=OrderedDict((c, clip(v, 200)) for c, v in values.items()),
                       locs=OrderedDict(locs), verdict=verdict, bad=bad)


def evidence(cols, rows, how, docs=None):
    ev = OrderedDict(how=how, cols=list(cols), rows=list(rows))
    if docs:
        ev["docs"] = OrderedDict(docs)
    return ev


def result(cid, findings=(), summary="", skipped=(), notes=(), performed=True, evidence=None, compared=None):
    """판정: 지적이 하나라도 있으면 부적합, 후보뿐이면 확인 필요, 검사한 부분이 없으면 미수행, 그 밖은 적합.
    compared = 실제로 견준 대상 수(알리는 체크만). 0 이면 표·칸이 있어도 검사한 것이 없으므로 미수행 — 못 한 부분에 ZERO_WHY
    (12-04 사용자 결정: 0개를 '적합'으로 두면 '문제 없음'과 '볼 것이 없었음'을 가를 수 없다)"""
    spec = CHECKS[cid]
    findings = list(findings)
    skipped = list(skipped)
    if compared == 0 and not findings:
        performed = False
        skipped.append(ZERO_WHY)
    for f in findings:
        f["view"] = f["view"] or spec["view"]
    if any(not f.get("candidate") for f in findings):
        verdict = "부적합"
    elif findings:
        verdict = "확인 필요"
    elif not performed:
        verdict = "미수행"
    else:
        verdict = "적합"
    out = OrderedDict((k, spec[k]) for k in ("id", "group", "view", "name", "target"))
    out.update(verdict=verdict, summary=summary, skipped=list(skipped), notes=list(notes), findings=findings)
    if evidence is not None:
        out["evidence"] = evidence
    return out


def _run(spec, *maps):
    try:
        return spec["fn"](*maps)
    except Exception as e:                        # 버그 — 화면에 그대로 보여 고친다
        r = OrderedDict((k, spec[k]) for k in ("id", "group", "view", "name", "target"))
        r.update(verdict="오류", summary=f"체크가 멈춤: {type(e).__name__}: {e}", skipped=[], notes=[], findings=[])
        return r


def run_checks(m):
    """문서 지도 하나에 그 문서 종류의 체크를 모두 돌린다. 체크가 멈추면 '오류' 결과로 남기고 다음 체크로 간다."""
    if not m.get("target"):
        return []
    return [_run(spec, m) for spec in CHECKS.values() if spec["target"] in (m["kind"], "both")]


def run_pair_checks(an, ds):
    """기본설계서 ↔ 그 짝 상세설계서에 쌍 체크(추적-01~05)를 모두 돌린다."""
    return [_run(spec, an, ds) for spec in CHECKS.values() if spec["target"] == "pair"]


def run_all(maps):
    """함께 연 문서 지도들(짝은 link_pairs 로 이미 이어 둠) → 문서마다 체크 결과 목록.
    상세설계서는 자기 체크 뒤에, 짝 기본설계서가 함께 열려 있으면 쌍 체크(추적-01~05)를 붙인다."""
    by_name = {m["file"]["name"]: m for m in maps if m.get("kind") == "AN"}
    out = []
    for m in maps:
        rs = run_checks(m)
        an = by_name.get((m.get("pair") or {}).get("name")) if m.get("kind") == "DS" and m.get("target") else None
        if an is not None:
            rs += run_pair_checks(an, m)
        out.append(rs)
    attach(out, [m["file"]["name"] for m in maps])
    return out


# ---------------------------------------------------------------- 글 견주기
def _forms(s):
    """표 칸 안 줄바꿈은 표기 차이가 아니다 — 줄바꿈을 지운 꼴과 공백으로 바꾼 꼴 둘 다"""
    s = (s or "").strip()
    a = re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "", s))
    b = re.sub(r"\s+", " ", s)
    return {a, b}


def form_diff(a, b):
    """뜻(공백을 모두 지운 글)은 같은데 공백 모양이 다른가 — 표기 차이. 칸 안 줄바꿈 차이는 빼고 본다"""
    return K(a) == K(b) and not (_forms(a) & _forms(b))


RE_PAIR = re.compile(r"^(?P<a>.+?)\s*\(\s*(?P<b>[^()]+?)\s*\)\s*$")      # '국문 (영문)' / '영문 (국문)'


def name_parts(x):
    """이름 하나 → 견줄 조각들(공백 지움). '국문 (영문)' 꼴이면 두 조각, 아니면 한 조각."""
    m = RE_PAIR.match(" ".join((x or "").split()))
    return [K(m.group("a")), K(m.group("b"))] if m else [K(x)]


def is_tbd(text):
    """글 전체가 TBD·TODO·미정·추후 작성인가 (이름 비교에서 빼는 값)"""
    return bool(re.fullmatch(r"\s*(TBD|TODO|미정|추후\s*작성)\s*\.?\s*", text or "", re.I))


def out_of_order(ref, seq):
    """ref 와 seq 에 함께 있는 것 가운데 ref 차례를 벗어난 seq 의 원소들(최장 공통 부분열 밖). 겹치면 첫 번째만"""
    common = set(ref) & set(seq)
    a = list(dict.fromkeys(x for x in ref if x in common))
    b = list(dict.fromkeys(x for x in seq if x in common))
    n, m_ = len(a), len(b)
    L = [[0] * (m_ + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m_ - 1, -1, -1):
            L[i][j] = L[i + 1][j + 1] + 1 if a[i] == b[j] else max(L[i + 1][j], L[i][j + 1])
    keep, i, j = set(), 0, 0
    while i < n and j < m_:
        if a[i] == b[j]:
            keep.add(b[j])
            i, j = i + 1, j + 1
        elif L[i + 1][j] >= L[i][j + 1]:
            i += 1
        else:
            j += 1
    return [x for x in b if x not in keep]
