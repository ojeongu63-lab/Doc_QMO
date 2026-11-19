"""공통-14 오탈자 — 사내 LLM 에게 문서 글을 묶어 보내 오탈자 제안을 받고, 규칙으로 걸러 후보로 만든다.

로직은 reference/09_체크별_로직.md 4장 공통-14.
1. 고르기: 장절 제목·본문 문단·표 칸 글 가운데 4글자 미만, 첫 장절 앞 표(표지·작성 현황·개정이력·목차), 글자 사이를 띄운 표제(`구 분`),
   한글 없는 글(식별자·숫자·날짜·코드 조각뿐), TBD 표시뿐인 글을 뺀다. 같은 글은 한 번만 보낸다.
2. 묻기: 번호를 붙여 batch_chars 글자씩 묶고 여러 묶음을 동시에(workers) 보낸다. JSON(번호, 갈래, 원문, 교정, 까닭)으로 받는다.
3. 거르기(why_drop): 원문에 없는 글, 식별자·대문자 약어, 문체 제안, 대소문자만 다름, 영문 뒤 조사만 바꿈, 단수→복수,
   붙여 쓴 말을 띄우라는 제안(의존명사·보조용언 앞만 받음), 띄어 쓴 말을 붙이라는 제안(조사·어미 앞이나 한 글자 조각만 받음).
4. 기억: (모델, 지시문 판, 묶음 글) → 답을 서버 메모리에만 둔다(디스크에 문서 글을 남기지 않음). 실패한 묶음은 기억하지 않는다.

LLM 서버 주소는 저장소에 넣지 않는다 — 서버 환경 변수 QMO_LLM_URL(예: http://<주소>:<포트>/v1), 모델은 QMO_LLM_MODEL(없으면 서버의 첫 모델).
판정은 하지 않는다 — 이 결과를 문서 지도 m["typos"] 에 붙이면 공통-14 체크가 후보로 낸다.
"""
import json
import os
import re
import threading
import urllib.request
from collections import Counter, OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import ids as iu
from .config import CFG
from .docmap.build import cell_loc, cell_text

PROMPT_VERSION = "2026-11-19.1"
SYSTEM = (
    "너는 한국어 기술 문서(설계서)의 오탈자 검사기다. 각 줄은 '[번호] 글' 꼴이다. 확실한 오류만 찾는다: "
    "맞춤법 오류, 잘못 친 글자(오타), 의존명사·보조용언 앞 띄어쓰기 오류, 조사·어미를 띄어 쓴 오류.\n"
    "빼야 할 것: 식별자(RQ-…, DS-…)·약어·영문 용어·코드 이름, 문서의 고유 용어, 붙여 쓴 합성 명사(예: 복구데이터, 운항제약 — 허용됨), "
    "문체·표현·일관성 제안, 문장 다듬기.\n"
    "n 에는 줄 번호, wrong 에는 원문에 있는 그대로의 틀린 부분(앞뒤 몇 글자 포함 가능), right 에는 고친 것, "
    "kind 에는 '맞춤법'·'오타'·'띄어쓰기' 가운데 하나, why 에는 짧은 까닭을 적는다. 오류가 없으면 items 를 빈 배열로 둔다.")
SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["n", "wrong", "right"],
    "properties": {"n": {"type": "integer"}, "kind": {"type": "string"}, "wrong": {"type": "string"},
                   "right": {"type": "string"}, "why": {"type": "string"}}}}}}

RE_HANGUL = re.compile(r"[가-힣]")
RE_SPACED_TITLE = re.compile(r"[가-힣](?: [가-힣])+")                      # '구 분' 처럼 글자 사이를 띄운 표제
RE_TBD_ONLY = re.compile(r"(?:TBD|TODO|미정|추후\s*작성|[-\s.,()])*")
RE_ABBR = re.compile(r"[A-Z0-9_\-./]+")                                   # 대문자 약어·코드
RE_LATIN_PARTICLE = re.compile(r"([A-Za-z0-9]+)([가-힣]{1,2})")           # 영문 이름 뒤 조사 'API를'

_CACHE, _CACHE_MAX, _LOCK = OrderedDict(), 2000, threading.Lock()
_MODEL = {}


class LLMError(Exception):
    """LLM 서버에 묻지 못함(주소 없음, 연결 실패, 모든 묶음 실패)"""


# ---------------------------------------------------------------- 1 고르기
def useful(text):
    spec = CFG["typos"]
    if len(text) < spec["min_len"] or RE_SPACED_TITLE.fullmatch(text) or RE_TBD_ONLY.fullmatch(text):
        return False
    return bool(RE_HANGUL.search(iu.RE_DATE.sub("", text)))               # 한글 없는 글·날짜뿐인 글은 뺀다


def pick_units(doc, m):
    """보낼 글 단위 [{n, text, loc, section, where, locs}] — text 는 공백을 한 칸으로. 같은 글은 처음 자리 하나로(locs 에 5곳까지)"""
    out, seen, st = [], {}, {"sec": "", "front": True}

    def add(text, loc, where):
        t = " ".join((text or "").split())
        if not useful(t):
            return
        if t in seen:
            if len(seen[t]["locs"]) < 5:
                seen[t]["locs"].append(loc)
            return
        u = OrderedDict(n=len(out) + 1, text=t, loc=loc, section=st["sec"], where=where, locs=[loc])
        out.append(u)
        seen[t] = u

    def table(t):
        for x in t["cells"]:
            lab = " ".join((cell_text(t, x["r"], 0) if x["c"] > 0 else cell_text(t, 0, x["c"])).split())[:20] or "표"
            add(x["text"], cell_loc(t, x), lab)
            for ch in x["children"]:
                if ch["type"] == "table":
                    table(ch)
    skip = {m["tables"]["revision"]["loc"]} if "revision" in m["tables"] else set()
    if m.get("toc"):
        skip.add(m["toc"]["loc"])
    for b in doc["blocks"]:
        if b["type"] == "heading":
            st["sec"], st["front"] = b["number"], False
            add(b["text"], b["loc"], "장절 제목")
        elif b["type"] == "paragraph":
            add(b["text"], b["loc"], "본문")
        elif b["type"] == "table" and not st["front"] and b["loc"] not in skip:
            table(b)
    return out


def make_batches(units, size=None):
    size = size or CFG["typos"]["batch_chars"]
    out, cur, n = [], [], 0
    for u in units:
        line = f"[{u['n']}] {u['text']}"
        if cur and n + len(line) > size:
            out.append(cur)
            cur, n = [], 0
        cur.append(u)
        n += len(line) + 1
    return out + ([cur] if cur else [])


# ---------------------------------------------------------------- 2 묻기
def settings():
    url = (os.environ.get("QMO_LLM_URL") or "").rstrip("/")
    if not url:
        raise LLMError("LLM 서버 주소(QMO_LLM_URL)가 서버에 설정되지 않았습니다")
    model = os.environ.get("QMO_LLM_MODEL") or _MODEL.get(url)
    if not model:
        try:
            with urllib.request.urlopen(url + "/models", timeout=15) as r:
                model = json.load(r)["data"][0]["id"]
        except Exception as e:
            raise LLMError(f"LLM 서버에 연결하지 못했습니다: {type(e).__name__}: {e}")
        _MODEL[url] = model
    return url, model


def ask(url, model, batch):
    """묶음 하나 → LLM 제안 [{n, kind, wrong, right, why}]. 같은 묶음은 메모리에 기억한 답을 쓴다"""
    content = "\n".join(f"[{u['n']}] {u['text']}" for u in batch)
    key = (model, PROMPT_VERSION, content)
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]
    body = {"model": model, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "typos", "schema": SCHEMA}},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]}
    req = urllib.request.Request(url + "/chat/completions", json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=CFG["typos"]["timeout"]) as r:
        items = json.loads(json.load(r)["choices"][0]["message"]["content"]).get("items", [])
    with _LOCK:
        _CACHE[key] = items
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return items


# ---------------------------------------------------------------- 3 거르기
def _spaces(a, b):
    """공백만 다른 두 글 → (b 에서 새로 띄운 자리 뒤 낱말들, a 에서 붙인 자리 앞뒤 낱말들)"""
    added, removed = [], []
    i = j = 0
    while i < len(a) or j < len(b):
        if j < len(b) and b[j] == " " and (i >= len(a) or a[i] != " "):
            added.append(b[j + 1:].split(" ")[0])
            j += 1
        elif i < len(a) and a[i] == " " and (j >= len(b) or b[j] != " "):
            removed.append((a[:i].split(" ")[-1], a[i + 1:].split(" ")[0]))
            i += 1
        else:
            i, j = i + 1, j + 1
    return added, removed


def why_drop(item, text):
    """LLM 제안 하나를 뺄 까닭, 받으면 None"""
    spec = CFG["typos"]
    wrong, right = (item.get("wrong") or "").strip(), (item.get("right") or "").strip()
    note = f"{item.get('kind') or ''} {item.get('why') or ''}"
    if not wrong or wrong == right:
        return "고칠 것 없음"
    if wrong not in text:
        return "원문에 없는 글"
    if iu.RE_CAND.search(wrong) or RE_ABBR.fullmatch(wrong):
        return "식별자·약어"
    if any(w in note for w in spec["style_words"]):
        return "문체 제안"
    if wrong.lower() == right.lower():
        return "대소문자만 다름"
    a, b = RE_LATIN_PARTICLE.fullmatch(wrong), RE_LATIN_PARTICLE.fullmatch(right)
    if a and b and a.group(1) == b.group(1):
        return "영문 뒤 조사만 바꿈"
    if iu.k(right) == iu.k(wrong) + "들":
        return "단수→복수"
    if iu.k(wrong) == iu.k(right):
        added, removed = _spaces(wrong, right)
        dep = re.compile(r"(?:" + spec["dep_words"] + r")(?:" + spec["particles"] + r")?")
        aux = re.compile(r"(?:" + spec["aux_words"] + r")[가-힣]{0,3}")
        part = re.compile(r"(?:" + spec["particles"] + r")")
        if added and not all(dep.fullmatch(w) or aux.fullmatch(w) for w in added):
            return "붙여 쓴 말을 띄우라는 제안(허용되는 붙여 쓰기)"
        if removed and not all(part.fullmatch(r) or len(l) == 1 or len(r) == 1 for l, r in removed):
            return "띄어 쓴 말을 붙이라는 제안(허용되는 띄어 쓰기)"
    return None


# ---------------------------------------------------------------- 실행
def run(doc, m, progress=None):
    """문서 하나 → m["typos"] 에 붙일 결과. 모든 묶음이 실패하면 LLMError"""
    url, model = settings()
    units = pick_units(doc, m)
    batches = make_batches(units)
    by_n = {u["n"]: u for u in units}
    items, dropped, errors, done = [], Counter(), [], 0
    seen = set()
    if progress:
        progress(0, len(batches))
    with ThreadPoolExecutor(max_workers=max(1, min(8, CFG["typos"]["workers"]))) as ex:
        futs = {ex.submit(ask, url, model, b): b for b in batches}
        for f in as_completed(futs):
            done += 1
            try:
                got = f.result()
            except Exception as e:
                errors.append(f"{type(e).__name__}: {e}")
                got = None
            for it in got or []:
                u = by_n.get(it.get("n"))
                why = "없는 줄 번호" if u is None else why_drop(it, u["text"])
                if why:
                    dropped[why] += 1
                    continue
                key = (u["n"], it["wrong"].strip(), it["right"].strip())
                if key in seen:
                    continue
                seen.add(key)
                items.append(OrderedDict(n=u["n"], loc=u["loc"], section=u["section"], where=u["where"], text=u["text"],
                                         kind=it.get("kind") or "", wrong=key[1], right=key[2], why=it.get("why") or ""))
            if progress:
                progress(done, len(batches))
    if batches and len(errors) == len(batches):
        raise LLMError(f"LLM 서버에 묻지 못했습니다(묶음 {len(batches)}개 모두 실패): {errors[0]}")
    items.sort(key=lambda x: x["n"])
    return OrderedDict(model=model, prompt=PROMPT_VERSION, units=len(units), batches=len(batches), failed=len(errors),
                       errors=errors[:3], items=items, dropped=OrderedDict(dropped.most_common()))
