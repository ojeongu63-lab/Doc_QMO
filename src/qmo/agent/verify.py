"""에이전트 줄 대조 — 에이전트가 쓴 의견서 줄이 사실·원문과 맞나. 하나라도 어긋나면 그 줄은 틀 줄로 되돌린다.

    check(text, quotes, fact, views, line_max) → '' (통과) 또는 까닭 한 줄

사실 = 지적의 제목·문구·자리(이름·글)·검토자 메모. 원문 = 묶음 문서들(DocView). 공백은 모두 지우고 견준다
(실측: 모델이 '1~60초'를 '1~60 초'로 바꿔 인용함). 문장의 질은 재지 않는다 — 질은 검토자가 화면에서 본다.

1. 인용(submit 의 quotes): 그 문서·그 자리(앞뒤 괄호 뗌)의 원문에 들어 있다. 칸 자리면 읽기 도구가 보여 준 그 행('칸 | 칸')도 된다.
   자리 없이 글로만 온 인용은 묶음 문서 어딘가에 있어야 한다.
2. 따옴표 안 값(‘…’ '…' "…" “…”): 사실, 문서 어딘가, 또는 목차의 '번호 제목'에 있다.
3. ID: 사실 또는 문서 어딘가에 있다.
4. 장절 번호(4.2 · 4.1.2 · 3장): 묶음 어느 문서의 목차에 있다(쌍 체크 줄은 두 문서를 말한다). v0.3 같은 버전, 연도로 시작하는 날짜,
   점으로 끝나는 날짜(2026.04.08.)는 장절 번호로 보지 않는다.
5. 건수(숫자 + 건·개·곳): 사실의 건수에 같은 수로 있다('12개' 안의 '2개' 는 아님). '표 4행' 같은 자리 표시는 건수가 아니다.
   장절 번호·건수는 따옴표 밖에서만 본다 — 따옴표 안 값은 2 에서 원문과 대조했다.
6. 빈 줄, 너무 긴 줄, 자리 코드(s0/p24 …)가 들어간 줄은 실패 — 의견서는 상대 기관이 읽는다.
7. 빠뜨림: 틀 줄(fact 의 template)에 있던 ID 는 줄에도 모두 있다 — 범위(~)는 펼쳐 견준다. 여러 개 가운데 일부만 쓰면 받는 기관이
   쓴 것만 고친다(옛 판 vts-qmo 의 '빠진 ID' 대조에서 가져옴, 11-25 사용자 결정). 틀 줄 없이 부르면 보지 않는다.
   ID 말고 값·장절이 빠진 것은 보지 않는다 — 지적 하나가 줄 하나라 지적이 통째로 빠질 일은 없다.
"""
import re

from .. import ids as iu
from .docview import clean_loc

K = iu.k
RE_QUOTED = re.compile(r"‘([^’]+)’|'([^']+)'|\"([^\"]+)\"|“([^”]+)”")
# 장절 번호 — 앞뒤로 영숫자만 막는다(한글 조사·접미가 붙은 '9.9절'·'9.9의'·'제9장' 도 잡게. 파이썬 \w 는 한글도 포함)
RE_SEC = re.compile(r"(?<![0-9A-Za-z.])(\d+(?:\.\d+)+)(?![0-9A-Za-z]|\.\d)")
RE_CHAPTER = re.compile(r"(?<![0-9A-Za-z.])(\d+)\s*장(?!절)")
RE_COUNT = re.compile(r"(\d+)\s*(건|개|곳)")
RE_LOC = re.compile(r"(?<![\w/])s\d+/p\d+")                  # 자리 코드(s0/p24…) — 상대 기관이 읽을 수 없다


def _fact_text(fact):
    parts = [fact.get("title"), fact.get("message"), fact.get("note"), fact.get("check_name")]
    for p in fact.get("places") or []:
        parts += [p.get("where"), p.get("text")]
    return K(" ".join(str(x) for x in parts if x))


def _counts(text):
    return {m.group(1) + m.group(2) for m in RE_COUNT.finditer(text or "")}


def _fact_counts(fact):
    parts = [fact.get("title"), fact.get("message"), fact.get("note")]
    for p in fact.get("places") or []:
        parts += [p.get("where"), p.get("text")]
    return _counts(" ".join(str(x) for x in parts if x))


def _in_row(v, loc, quote):
    """칸 자리면 읽기 도구가 보여 준 그 행('칸 | 칸', 머리 행 따로)에 있나 — 모델은 도구가 보여 준 꼴 그대로 인용한다"""
    shown = v.read(loc) or ""
    return any(K(quote) in K(re.sub(r"^(머리|이 행):\s*", "", line)) for line in shown.split("\n"))


def lost_ids(text, fact):
    """틀 줄(fact 의 template)에 있던 ID 가운데 줄에 없는 것 — 범위(~)는 펼쳐 견준다"""
    kept = set(iu.ids_in(text))
    return [i for i in iu.ids_in(fact.get("template") or "") if i not in kept]


def _view(views, doc):
    return next((v for v in views if v and (v.kind == doc or v.file == doc)), None)


def check(text, quotes, fact, views, line_max):
    body = re.sub(r"^-\s*", "", (text or "").strip())
    if not body:
        return "빈 줄"
    if len(body) > line_max:
        return f"줄이 너무 김({len(body)}자, 한도 {line_max}자)"
    m = RE_LOC.search(body)
    if m:
        return f"줄에 자리 코드 '{m.group(0)}' 가 들어 있음(상대 기관이 읽을 수 없음)"
    facts = _fact_text(fact)
    views = [v for v in views if v]
    in_docs = lambda s: any(v.has(s) for v in views)
    outline = [K(o) for v in views for o in v.outline()]
    numbers = {o.split(" ", 1)[0] for v in views for o in v.outline()}

    for q in quotes or []:
        if isinstance(q, str):                       # 자리 없이 글로만 온 인용 — 묶음 문서 어딘가에 있어야
            q = {"quote": q}
        if not isinstance(q, dict):
            continue
        quote = str(q.get("quote") or "").strip()
        if not quote:
            continue
        if not q.get("loc"):
            if not in_docs(quote):
                return f"인용 '{quote}' 이 문서에 없음"
            continue
        loc = clean_loc(q.get("loc"))
        v = _view(views, q.get("doc"))
        t = v.text_at(loc) if v else None
        if t is None:
            return f"인용 자리 '{loc}' 가 {q.get('doc') or '?'} 문서에 없음"
        if K(quote) not in K(t) and not _in_row(v, loc, quote):
            return f"인용 '{quote}' 이 그 자리({loc}) 원문에 없음"

    for m in RE_QUOTED.finditer(body):
        val = next(g for g in m.groups() if g is not None).strip()
        kv = K(val)
        if kv and kv not in facts and not in_docs(val) and not any(kv in o for o in outline):
            return f"따옴표 안 값 '{val}' 이 사실·문서·목차에 없음"

    for id_ in iu.ids_in(body):
        if K(id_) not in facts and not in_docs(id_):
            return f"ID '{id_}' 가 문서에 없음"

    bare = RE_QUOTED.sub(" ", body)                  # 따옴표 안 값은 위에서 원문과 대조했다 — 장절 번호·건수는 그 밖에서만
    for m in RE_SEC.finditer(bare):
        n = m.group(1)
        if len(n.split(".")[0]) >= 4:                 # 2026.04 … 연도로 시작하는 날짜
            continue
        if n not in numbers:
            return f"장절 번호 '{n}' 이 목차에 없음"
    for m in RE_CHAPTER.finditer(bare):
        if m.group(1) not in numbers:
            return f"장절 번호 '{m.group(1)}장' 이 목차에 없음"

    have = _fact_counts(fact)
    for c in _counts(bare):
        if c not in have:
            return f"건수 '{c}' 가 사실에 없음"

    lost = lost_ids(body, fact)
    if lost:
        more = f" 외 {len(lost) - 1}개" if len(lost) > 1 else ""
        return f"지적의 ID '{lost[0]}'{more} 가 에이전트 줄에서 빠짐"
    return ""


RE_DIGITS = re.compile(r"\d+")


def polished(text, template):
    """다듬은 줄(원문을 읽지 않고 틀 줄을 문장으로 고친 것)이 틀 줄의 사실을 그대로 가졌나 → '' 또는 까닭.
    틀 줄은 코드가 문서에서 만든 것이라 믿는다 — 다듬으면서 달라지면 안 되는 것만 본다:
    식별자(같은 묶음), 숫자(같은 묶음 — 건수·행·장절 번호·날짜), 따옴표 안 값(틀 줄의 값은 줄에 글자 그대로 있고, 줄의 값은 틀 줄에 있다 —
    여기서는 빈칸도 지우지 않고 견준다: 다듬으면서 빈칸을 고치면 '표기 차이(공백)' 같은 지적의 내용이 사라진다).
    한 줄, 틀 줄보다 너무 길지 않게, 자리 코드 없이."""
    body = re.sub(r"^-\s*", "", (text or "").strip())
    src = re.sub(r"^-\s*", "", (template or "").strip())
    if not body:
        return "빈 줄"
    if "\n" in body:
        return "여러 줄로 답함"
    if len(body) > len(src) * 1.6 + 80:
        return f"줄이 너무 김({len(body)}자, 틀 줄 {len(src)}자)"
    m = RE_LOC.search(body)
    if m:
        return f"줄에 자리 코드 '{m.group(0)}' 가 들어 있음"
    a, b = iu.ids_in(src), iu.ids_in(body)
    for i in a:
        if i not in b:
            return f"식별자 '{i}' 가 빠짐"
    for i in b:
        if i not in a:
            return f"없던 식별자 '{i}'"
    na, nb = set(RE_DIGITS.findall(src)), set(RE_DIGITS.findall(body))
    if na != nb:
        return "숫자가 달라짐(" + ", ".join(sorted(na ^ nb)[:4]) + ")"
    values = lambda t: [next(g for g in m.groups() if g is not None).strip() for m in RE_QUOTED.finditer(t)]   # noqa: E731
    for v in values(src):                              # 글자 그대로 견준다 — 빈칸 하나가 지적의 내용일 수 있다('통항승인' / '통항 승인')
        if v and v not in body:
            return f"따옴표 안 값 '{v}' 이 줄에 없음"
    for v in values(body):
        if v and v not in src:
            return f"따옴표 안 값 '{v}' 이 틀 줄에 없음"
    return ""
