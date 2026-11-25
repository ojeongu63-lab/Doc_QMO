"""검토의견서 지적 줄 에이전트('나') — 검토사항O 지적 하나를 받아, 도구로 원문을 찾아 읽고 의견서에 들어갈 줄 하나를 쓴다.

    run(facts, views, chat_fn=None, progress=None, fresh=()) → {지적 열쇠: line}
    write_line(fact, views, chat_fn, cfg) → {text, quotes, looked}   (실패면 LineFail)

고리: 처음에 지적의 사실을 주고, 모델이 부르는 도구(목차·읽기·ID 찾기·낱말 찾기)를 코드가 돌려 결과를 붙인다.
submit 이 오면 끝. 도구 부름은 지적 하나에 max_calls 번까지(config.toml [opinion]).
모델이 쓴 줄은 verify.check 로 사실·원문과 대조한다. 대조에 걸리거나, 한도에 닿거나, 형식이 깨지면 다듬기(polish_line — 도구 없이
틀 줄만 문장으로 고침, verify.polished 로 틀 줄과 대조)를 한 번 해 보고, 그것도 안 되면 그 줄은 틀 줄('가')로 두고 까닭을 남긴다. 사내 LLM 에 연결할 수 없으면 남은 줄은 묻지 않고 모두 틀 줄로.
찾아본 곳(looked)은 모델이 쓴 것이 아니라 코드가 호출 기록에서 채운다.
머리·요청 문장은 쓰지 않는다(틀 그대로). 판정·선별은 바꾸지 않는다.
기억: 에이전트 줄(성공)만 서버 메모리에 — 열쇠 = (사실, 문서들의 글, 프롬프트 판, 모델, 설정). 디스크에 남기지 않는다.
"""
import json
import socket
import threading
import urllib.error
import urllib.request
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from .. import typos
from ..config import CFG
from . import verify
from .docview import clean_loc

PROMPT_VERSION = "2026-11-25.1"
KIND_NAME = {"AN": "기본설계서", "DS": "상세설계서"}

SYSTEM = (
    "너는 설계서 검토의견서를 쓰는 도우미다. 검토자가 의견서에 넣기로 고른 지적 하나를 받아, 의견서 질의 칸에 들어갈 '지적 줄' 하나를 쓴다.\n"
    "할 일: 도구로 지적 자리의 원문(그 문단, 표의 그 행, 다른 문서의 해당 항목)을 찾아 읽고, 무엇이 어떻게 맞지 않는지 구체적으로 쓴다.\n"
    "줄 꼴: ‘장절 번호 제목’ 자리 — 확인된 문제. 한두 문장, {line_max}자 이내, '~습니다' 체. 줄 앞에 '- ' 는 붙이지 않는다.\n"
    "지킬 것:\n"
    "- 지적의 사실(ID, 값, 장절)을 바꾸거나 빼지 않는다. 문서나 지적에 없는 ID·값·장절 번호·건수를 지어내지 않는다.\n"
    "- 도구가 보여 주는 자리 코드(s0/p24/tbl0/r4c1 같은 것)는 줄에 쓰지 않는다 — 의견서는 상대 기관이 읽는다. 장절 번호·표 이름·몇 행으로 말한다.\n"
    "- 지적이 틀렸다고 쓰지 않는다(판정은 이미 났다). 머리 문장과 요청 문장('~해 주시기 바랍니다')은 쓰지 않는다 — 따로 붙는다.\n"
    "- 검토자 메모가 있으면 그 뜻을 줄에 반드시 담는다.\n"
    "- 원문에서 따온 값은 따옴표로 감싸고, submit 의 quotes 에 그 문서(AN/DS)·자리(loc)·원문 그대로의 구절을 적는다.\n"
    "- 도구는 {max_calls}번까지 부를 수 있다. 충분히 읽었으면 submit 을 부른다. 글로만 답하지 말고 반드시 submit 으로 낸다.")

# 다듬기 — 에이전트가 줄을 못 썼을 때(읽기 한도·대조 걸림) 원문을 읽지 않고 틀 줄만 문장으로 고친다. 도구 없이 한 번 묻는다
POLISH = (
    "너는 설계서 검토의견서의 지적 줄을 다듬는 도우미다. 검토 도구가 만든 끊어 쓴 줄 하나를 받아, 의견서를 받는 기관이 읽기 쉬운 문장으로 다시 쓴다.\n"
    "지킬 것:\n"
    "- 한두 문장, '~습니다' 체, 한 줄. 줄 앞에 '- ' 는 붙이지 않는다. 요청 문장('~해 주시기 바랍니다')은 쓰지 않는다 — 따로 붙는다.\n"
    "- 식별자(RQ-…, DS-…), 따옴표 안의 값, 숫자, 장절 번호와 제목은 하나도 바꾸거나 빼거나 더하지 않는다. 줄에 없는 사실을 더하지 않는다.\n"
    "- 뜻을 바꾸지 않는다. 줄에 없는 '모두', '일부', '정확하지 않다' 같은 판단의 말을 더하지 않는다. 줄이 말한 것만 문장으로 잇는다.\n"
    "- ' — ', ':', 'vs', '/' 로 끊어 쓴 것을 문장으로 잇는다. 예: \"A — 이름 다름 — 목록 'x' vs 본문 'y'\" → \"A 의 이름이 목록에는 'x', 본문에는 'y' 로 서로 다릅니다.\"\n"
    "- 검토 도구의 낱말은 받는 기관이 아는 말로 푼다: '본문 표' → '해당 항목 절의 표', '추적성 표' → '요구사항 추적성 표'. "
    "목록·부록 A·목차·장절 제목은 그대로 쓴다.\n"
    "- 다듬은 줄만 답한다. 설명이나 머리말을 붙이지 않는다.")

_DOC = {"type": "string", "enum": ["AN", "DS"], "description": "AN = 기본설계서, DS = 상세설계서"}
TOOLS = [
    {"type": "function", "function": {"name": "outline", "description": "문서의 장절 목차(번호 제목)",
                                      "parameters": {"type": "object", "properties": {"doc": _DOC}, "required": ["doc"]}}},
    {"type": "function", "function": {"name": "read", "description": "자리(loc)의 글. 표 칸이면 그 행 전체와 머리 행",
                                      "parameters": {"type": "object", "properties": {"doc": _DOC, "loc": {"type": "string"}},
                                                     "required": ["doc", "loc"]}}},
    {"type": "function", "function": {"name": "find_id", "description": "식별자(ID)가 나오는 곳 모두. doc 를 빼면 두 문서 다",
                                      "parameters": {"type": "object", "properties": {"id": {"type": "string"}, "doc": _DOC},
                                                     "required": ["id"]}}},
    {"type": "function", "function": {"name": "search", "description": "낱말(공백으로 가름)로 찾기 — 문단·제목·표 칸. doc 를 빼면 두 문서 다",
                                      "parameters": {"type": "object", "properties": {"words": {"type": "string"}, "doc": _DOC},
                                                     "required": ["words"]}}},
    {"type": "function", "function": {"name": "submit", "description": "지적 줄 제출. 부르면 끝난다",
                                      "parameters": {"type": "object", "properties": {
                                          "line": {"type": "string"},
                                          "quotes": {"type": "array", "items": {"type": "object", "properties": {
                                              "doc": _DOC, "loc": {"type": "string"}, "quote": {"type": "string"}},
                                              "required": ["doc", "loc", "quote"]}}},
                                          "required": ["line", "quotes"]}}},
]


class LineFail(Exception):
    """이 줄은 에이전트가 못 씀 — 틀 줄로. looked = 그때까지 찾아본 곳"""

    def __init__(self, reason, looked=()):
        super().__init__(reason)
        self.looked = list(looked)


def _cfg():
    return dict(CFG.get("opinion") or {})


# ---------------------------------------------------------------- LLM 부르기
def chat(url, model, messages, tools, timeout):
    """OpenAI 호환 chat/completions 한 번 → assistant message. 연결이 안 되면 typos.LLMError, 그 밖의 실패는 LineFail"""
    body = {"model": model, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}, "messages": messages}
    if tools:                                            # 다듬기는 도구 없이 묻는다
        body.update(tools=tools, tool_choice="auto")
    req = urllib.request.Request(url + "/chat/completions", json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)["choices"][0]["message"]
    except urllib.error.HTTPError as e:
        raise LineFail(f"LLM 응답 오류 HTTP {e.code}")
    except (TimeoutError, socket.timeout):
        raise LineFail("LLM 응답 시간 초과")
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            raise LineFail("LLM 응답 시간 초과")
        raise typos.LLMError(f"사내 LLM 에 연결할 수 없어요: {e.reason}")
    except (ValueError, KeyError, IndexError):
        raise LineFail("LLM 응답 형식 오류")
    except OSError as e:
        raise typos.LLMError(f"사내 LLM 에 연결할 수 없어요: {e}")


# ---------------------------------------------------------------- 도구
def _views_for(views, doc):
    vs = [v for v in views if v]
    return [v for v in vs if v.kind == doc] if doc else vs


def _cut(text, n):
    return text if len(text) <= n else text[:n] + "\n…(잘림)"


def run_tool(name, args, views, n):
    """도구 하나 → (모델에게 줄 글, 찾아본 곳 한 줄)"""
    doc = args.get("doc")
    if doc and doc not in KIND_NAME:
        return "(그런 문서가 없습니다 — AN 또는 DS)", f"{name} {doc}(없는 문서)"
    vs = _views_for(views, doc)
    if not vs:
        return "(그 문서가 이 묶음에 없습니다)", f"{name} {KIND_NAME.get(doc, doc)}(없음)"
    if name == "outline":
        return _cut("\n".join(vs[0].outline()) or "(목차 없음)", n), f"목차 {KIND_NAME.get(vs[0].kind, '')}"
    if name == "read":
        loc = clean_loc(args.get("loc"))
        t = vs[0].read(loc)
        label = vs[0].section_label(loc)
        what = f"읽기 {KIND_NAME.get(vs[0].kind, '')}" + (f" ‘{label}’" if label else "") + f" ({loc})"
        return _cut(t if t is not None else "(그 자리가 없습니다)", n), what
    if name == "find_id":
        hits = [(v, h) for v in vs for h in v.find_id(args.get("id") or "")]
        lines = [f"{KIND_NAME.get(v.kind, '')} {h['loc']} ‘{h['section']}’: {h['excerpt']}" for v, h in hits]
        return _cut("\n".join(lines) or "(찾지 못함)", n), f"찾기 '{args.get('id') or ''}'"
    if name == "search":
        hits = [(v, h) for v in vs for h in v.search(args.get("words") or "")]
        hits.sort(key=lambda x: -x[1]["score"])
        lines = [f"{KIND_NAME.get(v.kind, '')} {h['loc']} ‘{h['section']}’: {h['excerpt']}" for v, h in hits]
        return _cut("\n".join(lines) or "(찾지 못함)", n), f"낱말 '{args.get('words') or ''}'"
    raise LineFail(f"없는 도구 '{name}'")


TOOL_NAMES = {"outline", "read", "find_id", "search"}


def _user(fact, views):
    home = views[fact["doc"]] if 0 <= fact.get("doc", -1) < len(views) and views[fact["doc"]] else None

    def kind_of(p):
        f = p.get("doc")
        v = next((x for x in views if x and f and x.file == f), None) or home
        return v.kind if v else None
    return json.dumps(OrderedDict([
        ("체크", f"{fact.get('check', '')} {fact.get('check_name', '')}".strip()),
        ("지적이 나온 문서", home.kind if home else None),
        ("지적 제목", fact.get("title") or ""),
        ("지적 문구", fact.get("message") or ""),
        ("자리", [{"문서": kind_of(p), "loc": p.get("loc"), "이름": p.get("where") or "", "글": p.get("text") or ""}
                for p in fact.get("places") or [] if p.get("loc")]),
        ("검토자 메모", fact.get("note") or "(없음)"),
        ("틀 줄(참고)", fact.get("template") or ""),
        ("이 줄이 들어갈 행의 머리 문장", fact.get("head") or ""),
        ("묶음 문서", {v.kind: f"{v.title} {KIND_NAME.get(v.kind, '')}".strip() for v in views if v and v.kind}),
    ]), ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- 줄 하나
def write_line(fact, views, chat_fn, cfg):
    limit = int(cfg.get("max_calls", 6))
    msgs = [{"role": "system", "content": SYSTEM.replace("{max_calls}", str(limit)).replace("{line_max}", str(cfg.get("line_max", 300)))},
            {"role": "user", "content": _user(fact, views)}]
    looked, calls = [], 0
    for _ in range(limit + 1):
        msg = chat_fn(msgs, TOOLS)
        tcs = msg.get("tool_calls") or []
        if not tcs:
            raise LineFail("도구를 부르지 않고 글만 돌려줌", looked)
        msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tcs})
        for tc in tcs:
            fn = tc.get("function") or {}
            name, raw = fn.get("name") or "", fn.get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else dict(raw)
                if not isinstance(args, dict):
                    raise ValueError
            except (ValueError, TypeError):
                raise LineFail(f"도구 '{name}' 의 인자가 JSON 이 아님", looked)
            if name == "submit":
                return {"text": str(args.get("line") or ""), "quotes": list(args.get("quotes") or []), "looked": looked}
            if name not in TOOL_NAMES:
                raise LineFail(f"없는 도구 '{name}'", looked)
            calls += 1
            if calls > limit:
                raise LineFail(f"도구 부름 한도({limit}번)에 닿음", looked)
            out, what = run_tool(name, args, views, int(cfg.get("tool_chars", 3000)))
            looked.append(what)
            msgs.append({"role": "tool", "tool_call_id": tc.get("id") or name, "content": out})
    raise LineFail(f"도구 부름 한도({limit}번)에 닿음", looked)


def polish_line(fact, chat_fn):
    """틀 줄 → 다듬은 줄(글). 도구 없이 한 번 묻는다. 답이 비면 LineFail"""
    src = (fact.get("template") or "").strip()
    msg = chat_fn([{"role": "system", "content": POLISH}, {"role": "user", "content": src[2:] if src.startswith("- ") else src}], None)
    text = str(msg.get("content") or "").strip()
    if not text:
        raise LineFail("빈 답")
    return text


# ---------------------------------------------------------------- 여러 줄
_CACHE, _LOCK, _MAX = OrderedDict(), threading.Lock(), 500


def clear_cache():
    with _LOCK:
        _CACHE.clear()


def _line(fact, text, source, reason="", looked=()):
    return OrderedDict(key=fact["key"], note=fact.get("note") or "", text=text, template=fact.get("template") or "",
                       source=source, reason=reason, looked=list(looked))


def _as_line(text):
    t = (text or "").strip()
    t = t[1:].strip() if t.startswith("-") else t
    return "- " + t


def run(facts, views, chat_fn=None, progress=None, fresh=()):
    """지적 줄 여러 개를 동시에 쓴다. 줄 하나가 끝날 때마다 progress(열쇠, line)"""
    cfg, fresh, out = _cfg(), set(fresh or ()), OrderedDict()
    down = {}                                          # 연결이 안 되면 {'reason': …} — 남은 줄은 묻지 않음
    if chat_fn is None:
        try:
            url, model = typos.settings()
            chat_fn = lambda m, t: chat(url, model, m, t, cfg.get("timeout", 120))     # noqa: E731
            chat_fn.model = model
        except typos.LLMError as e:
            down["reason"] = str(e)
    model = getattr(chat_fn, "model", "") if chat_fn else ""
    docs_sig = tuple((v.file, v.sig) for v in views if v)

    def one(f):
        ck = (json.dumps(f, ensure_ascii=False, sort_keys=True), docs_sig, PROMPT_VERSION, model,
              json.dumps(cfg, sort_keys=True))
        with _LOCK:
            hit = _CACHE.get(ck) if f["key"] not in fresh else None
        if hit is not None:
            line = OrderedDict(hit)
        elif down:
            line = _line(f, f.get("template") or "", "template", down["reason"])
        else:
            try:
                why, looked, line = "", [], None
                try:
                    r = write_line(f, views, chat_fn, cfg)
                    text, looked = _as_line(r["text"]), r["looked"]
                    why = verify.check(text, r["quotes"], f, views, int(cfg.get("line_max", 300)))
                    if why:
                        why = "대조: " + why
                    else:
                        line = _line(f, text, "agent", "", looked)
                except LineFail as e:
                    why, looked = str(e), e.looked
                if line is None and cfg.get("polish", True) and (f.get("template") or "").strip():
                    # 에이전트가 못 쓴 줄 — 원문을 읽지 않고 틀 줄만 문장으로 다듬어 본다. 틀 줄의 식별자·숫자·값이 그대로일 때만 쓴다
                    try:
                        text = polish_line(f, chat_fn)
                        bad = verify.polished(text, f["template"])
                        if bad:
                            why += " · 다듬기도 대조에 걸림: " + bad
                        else:
                            line = _line(f, _as_line(text), "agent", "", list(looked) + [f"다듬기 — 원문을 읽지 않고 틀 줄을 문장으로 고침({why})"])
                    except LineFail as e:
                        why += f" · 다듬기 실패: {e}"
                if line is None:
                    line = _line(f, f.get("template") or "", "template", why, looked)
                else:
                    with _LOCK:
                        _CACHE[ck] = OrderedDict(line)
                        while len(_CACHE) > _MAX:
                            _CACHE.popitem(last=False)
            except typos.LLMError as e:
                down.setdefault("reason", str(e) if "연결" in str(e) else f"사내 LLM 에 연결할 수 없어요: {e}")
                line = _line(f, f.get("template") or "", "template", down["reason"])
            except Exception as e:                       # 버그 — 줄은 틀 줄로 두고 까닭을 그대로 보인다
                line = _line(f, f.get("template") or "", "template", f"에이전트 오류: {type(e).__name__}: {e}")
        if progress:
            progress(f["key"], line)
        return f["key"], line

    with ThreadPoolExecutor(max_workers=max(1, int(cfg.get("workers", 4)))) as ex:
        for k, line in ex.map(one, facts):
            out[k] = line
    return out
