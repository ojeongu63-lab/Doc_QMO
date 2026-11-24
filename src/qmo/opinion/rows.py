"""검토의견서 틀 초안('가') — 선별 결과로 양식의 구역·행을 만든다.

LLM 없이 늘 만든다. 사내 LLM 이 꺼졌거나 에이전트('나')가 실패·대조에 걸린 줄의 보험이다(사용자 결정 11-20).

    build(docs, items, views, intro, sentences, folds=()) → [구역 {title, docno, kind, rows}]
    template_line(item, views, home) → '- ‘장절’ 자리 — 문구( — 메모)'     검토사항O 지적 줄
    minor_line(item, views, name, fix) → "- ‘장절’ 이름 ('수정 전' → '수정 후')"   자체수정 줄(고칠 자리 하나)

- 구역: 묶음의 문서마다 하나, 기본설계서 → 상세설계서 → 그 밖.
- 검토사항O: 결정이 저장된 문서의 구역(추적 체크는 상세설계서), 체크 하나 = 한 행(사용자 결정).
- 자체수정: 고칠 자리마다 한 줄(item 의 fixes — 11-23), 그 자리가 있는 문서 구역의 첫 행(마이너 수정 사항).
  쌍 체크라도 고칠 자리가 기본설계서면 기본설계서 구역. 예전 꼴 item(before·after·loc·loc_doc)도 한 줄로 읽는다.
- 포함(folds): '포함'으로 고른 지적은 items 에 없고 folds [{doc, check, check_name, into_doc, into_check}] 로 온다.
  대표 행(into_doc 구역의 into_check 행)에 together 한 문장 — 같은 자리에서 함께 검출된 체크들. 대표 행이 없으면 조용히 지나간다.
- 넣을 것이 없는 구역: '검토 결과 별도 의견 없습니다.' 한 행, 상태 닫힘(사용자 결정).
item·line·row 꼴은 docs/superpowers/plans/2026-11-20-검토의견서.md '함께 쓰는 꼴'.
"""
import tomllib
from collections import OrderedDict, defaultdict
from pathlib import Path

from qmo.checks import CHECKS

SENTENCES = Path(__file__).with_name("sentences.toml")
KIND_NAME = {"AN": "기본설계서", "DS": "상세설계서"}
KIND_RANK = {"AN": 0, "DS": 1}


def load_sentences(path=None):
    with open(path or SENTENCES, "rb") as f:
        s = tomllib.load(f)
    s.setdefault("checks", {})
    return s


def _fill(text, n, name):
    return (text or "").replace("{n}", str(n)).replace("{name}", name or "")


def _view(views, file, fallback):
    if file:
        v = next((x for x in views if x and x.file == file), None)
        if v:
            return v
    return fallback


def _first_place(item):
    ps = item.get("places") or []
    return next((p for p in ps if p.get("bad") and p.get("loc")), None) or next((p for p in ps if p.get("loc")), None)


def template_line(item, views, home):
    """검토사항O 지적 하나 → 틀 줄. home = 그 줄이 들어가는 구역의 문서 차례"""
    hv = views[home] if 0 <= home < len(views) else None
    p = _first_place(item)
    v = _view(views, p.get("doc"), views[item["doc"]]) if p else None
    label = v.section_label(p["loc"]) if (p and v) else ""
    msg = item.get("message") or ""
    if label:
        pre = (KIND_NAME.get(v.kind, "") + " ") if (hv and v.file != hv.file and v.kind in KIND_NAME) else ""
        where = (p.get("where") or "").strip()
        w = f" {where}" if where and where not in msg and where != label else ""
        s = f"- {pre}‘{label}’{w} — {msg}"
    else:
        s = f"- {item.get('title') or ''} — {msg}"
    note = (item.get("note") or "").strip()
    return s + (f" — {note}" if note else "")


def fixes_of(item):
    """자체수정 item 의 고칠 자리들 [{loc, doc, before, after}] — fixes, 없으면 예전 꼴(before·after·loc·loc_doc) 한 줄"""
    fs = item.get("fixes")
    if isinstance(fs, list):
        return [{"loc": f.get("loc"), "doc": f.get("doc"), "before": f.get("before") or "", "after": f.get("after") or ""}
                for f in fs if isinstance(f, dict)]
    if item.get("before") or item.get("after") or item.get("loc"):
        return [{"loc": item.get("loc"), "doc": item.get("loc_doc"), "before": item.get("before") or "", "after": item.get("after") or ""}]
    return []


def minor_line(item, views, name, fix=None):
    """자체수정의 고칠 자리 하나 → 마이너 줄. 수정 전·후는 검토자가 선별에서 적은 값 그대로. fix 가 없으면 예전 꼴의 첫 자리"""
    if fix is None:
        fix = (fixes_of(item) or [{}])[0]
    v = _view(views, fix.get("doc"), views[item["doc"]])
    label = v.section_label(fix.get("loc")) if (v and fix.get("loc")) else ""
    head = f"‘{label}’" if label else (item.get("title") or "")
    b, a = fix.get("before") or "", fix.get("after") or ""
    tail = f"('{b}' → '{a}')" if (b or a) else "(수정 내용 미기재)"
    return f"- {head} {name} {tail}"


def _line(item, text, key=None):
    return OrderedDict(key=key or item["key"], note=item.get("note") or "", text=text, template=text,
                       source="template", reason="", looked=[])


def _home(docs, item, file):
    """고칠 자리의 문서 차례 — 그 파일 이름의 문서, 없으면 결정이 저장된 문서"""
    if file:
        for i, d in enumerate(docs):
            if d.get("file") == file:
                return i
    return item["doc"]


def _together(docs, folds, i, cid, sentences):
    """대표 행(문서 i, 체크 cid)을 가리킨 포함들 → '함께 검출' 문장, 없으면 ''. 체크 차례로, 같은 체크는 한 번.
    체크 번호는 적지 않고 이름만(받는 기관은 번호를 모른다). 포함된 지적이 다른 문서 구역 것이면 문서 종류를 앞에 붙인다"""
    ids = list(CHECKS)
    got = {}
    for f in folds:
        if f.get("into_doc") != i or f.get("into_check") != cid:
            continue
        j, c = f.get("doc"), f.get("check")
        kind = docs[j].get("kind") if isinstance(j, int) and 0 <= j < len(docs) else None
        pre = (KIND_NAME[kind] + " ") if (j != i and kind in KIND_NAME) else ""
        got.setdefault((j, c), f"{pre}{f.get('check_name') or c}")
    if not got:
        return ""
    order = sorted(got, key=lambda k: (ids.index(k[1]) if k[1] in ids else len(ids), k[1], k[0] if isinstance(k[0], int) else -1))
    return (sentences.get("together") or "").replace("{checks}", "·".join(got[k] for k in order))


def build(docs, items, views, intro, sentences, folds=()):
    """선별 결과 → 구역 목록. docs[i]·views[i] 는 같은 문서, item['doc'] 는 결정이 저장된 문서의 차례"""
    minors, groups = defaultdict(list), defaultdict(OrderedDict)
    for it in items:
        if it.get("choice") == "자체수정":
            fs = fixes_of(it)
            if not fs:
                minors[it["doc"]].append((it, {}))
            for f in fs:
                minors[_home(docs, it, f.get("doc"))].append((it, f))
        elif it.get("choice") == "검토사항O":
            groups[it["doc"]].setdefault(it["check"], []).append(it)
    checks, default = sentences.get("checks", {}), sentences.get("default", {})
    order = sorted(range(len(docs)), key=lambda i: (KIND_RANK.get(docs[i].get("kind"), 2), i))
    out = []
    for n, i in enumerate(order, 1):
        d = docs[i]
        docno = d.get("docno") or d.get("name") or ""
        rows = []
        if minors[i]:
            name = lambda it: checks.get(it["check"], {}).get("minor") or it.get("check_name") or it["check"]   # noqa: E731
            lines = [_line(it, minor_line(it, views, name(it), f), f"{it['key']}@{f.get('loc') or ''}@{f.get('doc') or ''}")
                     for it, f in minors[i]]
            seen = list(OrderedDict.fromkeys((it["doc"], it["key"]) for it, _ in minors[i]))
            rows.append(OrderedDict(key=f"{docno}|minor|", kind="minor", check="", check_name="마이너한 수정 사항",
                                    head=intro, together="", request="", state="열림", lines=lines,
                                    findings=[{"doc": d, "key": k} for d, k in seen]))
        for cid, its in groups[i].items():
            s, name = checks.get(cid, {}), its[0].get("check_name") or cid
            rows.append(OrderedDict(key=f"{docno}|opinion|{cid}", kind="opinion", check=cid, check_name=name,
                                    head=_fill(s.get("head") or default.get("head"), len(its), name),
                                    together=_together(docs, folds, i, cid, sentences),
                                    request=_fill(s.get("request") or default.get("request"), len(its), name),
                                    state="열림", lines=[_line(it, template_line(it, views, i)) for it in its],
                                    findings=[{"doc": it["doc"], "key": it["key"]} for it in its]))
        if not rows:
            rows.append(OrderedDict(key=f"{docno}|none|", kind="none", check="", check_name="의견 없음",
                                    head=sentences.get("none", ""), together="", request="", state="닫힘", lines=[], findings=[]))
        for k, r in enumerate(rows, 1):
            r["no"] = f"{n}-{k}"
        title = " ".join(f"{n}. {d.get('title') or d.get('name') or ''} {KIND_NAME.get(d.get('kind'), '')} 검토 의견".split())
        out.append(OrderedDict(title=title, docno=docno, kind=d.get("kind"), rows=rows))
    return out
