"""검토의견서 틀 초안('가') — 선별 결과로 양식의 구역·행을 만든다.

LLM 없이 늘 만든다. 사내 LLM 이 꺼졌거나 에이전트('나')가 실패·대조에 걸린 줄의 보험이다(사용자 결정 11-20).

    build(docs, items, views, intro, sentences, folds=()) → [구역 {title, docno, kind, rows}]
    template_line(item, views, home) → '- ‘장절’ 자리 — 문구( — 메모)'     검토사항O 지적 줄
    minor_line(item, views, name, fix) → "- ‘장절’ 이름 ('수정 전' → '수정 후')"   자체수정 줄(고칠 자리 하나)

- 구역: 묶음의 문서마다 하나, 기본설계서 → 상세설계서 → 그 밖.
- 검토사항O: 결정이 저장된 문서의 구역(추적 체크는 상세설계서). 행 = 체크 + 문제 종류(사용자 결정 11-25 — 수기 의견서가 기준).
  문제 종류(kind_of) = 지적 문구의 첫 마디. 종류의 낱말을 미리 정해 두지 않는다 — 처음 보는 체크·문구도 첫 마디가 같으면 한 묶음.
  한 체크에서 종류가 같은 지적이 2건 이상이면 그 종류가 한 행, 1건뿐인 종류들은 한 행에 모은다(모음 행). 행 차례 = 첫 지적 차례.
  같은 종류가 full_max(config.toml [opinion], 3)건을 넘으면 요약 행: lines 는 예시(첫 지적) 한 줄, targets 는 '(대상) 목록'(targets_of),
  findings 는 모두. 모음 행은 몇 건이든 줄마다 문장 — 서로 다른 문제를 예시 하나로 뭉뚱그리지 않는다.
  요약은 안전할 때만(_listed): 지적마다 서로 다른 대상이 하나씩 있고, 나가지 않는 문구들의 식별자가 대상·예시 줄에 보일 때.
  아니면 줄마다 문장 — 틀리게 요약하느니 길게 적는다. 그리고 화면이 청할 때만(build 의 summary).
  제목이 대상(함수·목록 행)이고 문구에는 견준 값만 든 종류(config [opinion] titled_kinds — 상세-05 '관련 요구사항 불일치' 등)는
  틀 줄에 그 제목을 넣고, full_max 건을 넘으면 예시 examples 줄('대상 — 값') + targets '(그 밖 n건) 대상 이름'(_examples, 12-04 사용자 결정 —
  값이 든 문구라 위 요약이 막혀 엑셀에서 잘리던 행).
  행에 더하는 칸: group(체크가 여러 행으로 나뉘었을 때의 종류, 아니면 '' — kind 는 행의 갈래 opinion·minor·none), count(지적 수),
  targets(요약 행만, 아니면 '').
  행 열쇠: 체크가 한 행이면 '문서번호|opinion|체크'(예전 그대로), 여러 행이면 '…|체크|종류'(모음 행은 종류가 빈 글).
- 자체수정: 고칠 자리마다 한 줄(item 의 fixes — 11-23), 그 자리가 있는 문서 구역의 첫 행(마이너 수정 사항).
  같은 체크의 같은 고침이 full_max 곳을 넘으면 한 줄로 묶고 대상을 모두 적는다(minor_lines — 11-25).
  쌍 체크라도 고칠 자리가 기본설계서면 기본설계서 구역. 예전 꼴 item(before·after·loc·loc_doc)도 한 줄로 읽는다.
- 포함(folds): '포함'으로 고른 지적은 items 에 없고 folds [{doc, check, check_name, into_doc, into_check}] 로 온다.
  대표 행(into_doc 구역의 into_check 행)에 together 한 문장 — 같은 자리에서 함께 검출된 체크들. 대표 행이 없으면 조용히 지나간다.
  체크가 여러 행으로 나뉘면 그 체크의 첫 행에만 붙는다.
- 넣을 것이 없는 구역: '검토 결과 별도 의견 없습니다.' 한 행, 상태 닫힘(사용자 결정).
item(지적 하나)은 화면이 만들어 보낸다 — viewer/ui/opinion_core.js 의 request. 줄(line)의 칸은 아래 _line(에이전트가 쓴 줄은 agent/writer.py 의 _line).
"""
import difflib
import hashlib
import re
import tomllib
from collections import OrderedDict, defaultdict
from pathlib import Path

from qmo import ids as iu
from qmo.checks import CHECKS
from qmo.config import CFG

SENTENCES = Path(__file__).with_name("sentences.toml")
KIND_NAME = {"AN": "기본설계서", "DS": "상세설계서"}
KIND_RANK = {"AN": 0, "DS": 1}


RE_QUOTED = re.compile(r"‘[^’]*’|'[^']*'|\"[^\"]*\"|“[^”]*”")
RE_BRACKET = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
RE_NUMBER = re.compile(r"\d+(?:[.\s]+\d+)*\.?")


def kind_of(message):
    """지적 문구 → 문제 종류: 첫 ' — ' 앞, 그 안의 첫 ':' 앞. 값만 다른 문구는 같은 종류가 되게 —
    따옴표 안 값과 괄호·대괄호 안의 세부는 빼고(그 안의 ' — '·':' 에서 잘리지 않게 먼저 뺀다), 식별자는 'ID', 숫자는 'N' 으로 본다"""
    s = RE_QUOTED.sub(" ", message or "")
    for _ in range(3):                                  # 겹친 괄호는 안쪽부터
        s, n = RE_BRACKET.subn(" ", s)
        if not n:
            break
    for i in iu.ids_in(s):
        s = s.replace(i, "ID")
    s = re.split(r"[:：]", s.split(" — ")[0])[0]
    return " ".join(RE_NUMBER.sub("N", s).split())


def _target(title):
    """지적 제목 → 대상 하나. 제목에 식별자가 하나, 그것도 낱말 전체로 있으면 그 식별자. 아니면 제목 그대로 —
    꼴이 틀린 식별자('…-0051')의 앞부분을 다른 식별자('…-005')로 읽지 않는다"""
    t = " ".join(str(title or "").split())
    found = iu.ids_in(t)
    if len(found) == 1 and found[0][-3:].isdigit() and re.search(r"(?<![\w-])" + re.escape(found[0]) + r"(?![\w-])", t):
        return found[0], True
    return t, False


def targets_of(titles):
    """지적 제목들 → 대상 목록 글. 제목에 식별자가 하나면 식별자만(앞부분이 같은 것끼리 번호 순, 셋 이상 이어지면 '001 ~ 004'),
    없거나 둘 이상이면 제목 그대로(식별자 뒤에, 나온 차례대로). 같은 것은 한 번 — 빠지는 제목은 없다"""
    groups, texts = OrderedDict(), []
    for title in titles:
        t, is_id = _target(title)
        if is_id:
            groups.setdefault(t[:-3], set()).add(int(t[-3:]))
        elif t and t not in texts:
            texts.append(t)
    out = []
    for head in sorted(groups):
        runs = []
        for n in sorted(groups[head]):
            if runs and n == runs[-1][1] + 1:
                runs[-1][1] = n
            else:
                runs.append([n, n])
        parts = []
        for a, b in runs:
            parts += [f"{a:03d} ~ {b:03d}"] if b - a >= 2 else [f"{x:03d}" for x in range(a, b + 1)]
        out.append(head + ", ".join(parts))
    return ", ".join(out + texts)


def _listed(g, example_line, titles):
    """한 종류의 지적들을 요약해도 되면 대상 목록 글, 안 되면 '' — 요약하느라 대상이 엑셀에서 빠지면 안 된다(독립 검토 C1).
    (가) 지적마다 서로 다른 대상이 하나씩 있다(제목이 같거나 비면 안 됨 — 머리 문장의 건수와 대상 수가 같아진다).
    (나) 예시 말고는 문구가 나가지 않으므로, 그 문구들의 식별자가 대상이나 예시 줄에 보인다(제목은 갈래이고 항목은 문구에 든 지적을 막는다)."""
    ts = [_target(t)[0] for t in titles]
    if not all(ts) or len(set(ts)) != len(ts):
        return ""
    seen = set(iu.ids_in(" ".join(ts))) | set(iu.ids_in(example_line))
    if any(i not in seen for it in g[1:] for i in iu.ids_in(it.get("message") or "")):
        return ""
    return targets_of(titles)


def _titled(item):
    """제목이 대상(함수·목록 행)이고 문구에는 견준 값만 든 종류인가 — config [opinion] titled_kinds 의 '체크|종류'"""
    kinds = (CFG.get("opinion") or {}).get("titled_kinds") or []
    return f"{item.get('check')}|{kind_of(item.get('message') or '')}" in kinds


def _examples(g, titles, views):
    """제목이 대상인 종류(_titled)의 요약 — 예시 examples 줄('대상 — 값') + 나머지 대상 목록 '(그 밖 n건) …'(12-04 사용자 결정).
    예시 말고는 값(견준 요구사항 ID)이 빠지지만 대상은 이름으로 모두 남는다. 지적마다 서로 다른 대상이 하나씩 있어야 하고
    (_listed 의 (가) — 아니면 나머지를 가를 수 없다), 예시 수보다 많아야 한다. 아니면 None"""
    n = int((CFG.get("opinion") or {}).get("examples", 3))
    ts = [_target(t)[0] for t in titles]
    if not all(ts) or len(set(ts)) != len(ts) or len(g) <= n:
        return None
    lines = [_line(it, "- " + example_of(ts[k], full_message(it, views))) for k, it in enumerate(g[:n])]
    return lines, f"(그 밖 {len(g) - n}건) {targets_of(titles[n:])}"


def example_of(target, message):
    """요약 행의 예시 한 줄 — '대상 — 값'(수기 의견서의 '(예: A vs B)' 꼴). 문구가 '종류: 값'이면 종류는 머리 문장에 있으니 값만,
    아니면 문구 그대로. 에이전트가 쓰지 않는다 — 지적의 값을 그대로 옮긴다"""
    msg = " ".join(str(message or "").split())
    head = RE_QUOTED.sub(lambda m: "\x00" * len(m.group(0)), msg).split(" — ")[0]
    m = re.search(r"[:：]", head)
    rest = msg[m.end():].strip() if m else msg
    return " — ".join(x for x in (target, rest or msg) if x)


def _packs(items):
    """한 체크의 지적들 → [(종류, 지적들, 모음 행인가)] — 같은 종류 2건 이상은 그 종류끼리, 1건뿐인 종류와 문구가 빈 것은 모음 행. 첫 지적 차례"""
    by, loose, at = OrderedDict(), [], {id(it): n for n, it in enumerate(items)}
    for it in items:
        by.setdefault(kind_of(it.get("message") or ""), []).append(it)
    packs = []
    for kind, g in by.items():
        if kind and len(g) > 1:
            packs.append((kind, g, False))
        else:
            loose += g
    if loose:
        packs.append(("", sorted(loose, key=lambda it: at[id(it)]), True))
    return sorted(packs, key=lambda p: at[id(p[1][0])])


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


def _place_label(item, views):
    """지적의 첫 자리 → (자리, 그 문서의 DocView, 장절 이름) — 자리가 없으면 (None, None, '')"""
    p = _first_place(item)
    v = _view(views, p.get("doc"), views[item["doc"]]) if p else None
    return p, v, (v.section_label(p["loc"]) if (p and v) else "")


def full_title(title, label):
    """체크가 긴 장절 제목을 잘라 지적 제목으로 쓴 경우 그 자리의 장절 이름(label)으로 되살린다 — 잘린 제목에서는 식별자를 읽지 못한다.
    제목이 장절 이름의 앞부분일 때만. 아니면 제목 그대로"""
    t, lab = " ".join(str(title or "").split()), " ".join(str(label or "").split())
    cut = t.rstrip("… ").rstrip(".")
    return lab if (cut and len(lab) > len(cut) and lab.startswith(cut)) else t


RE_MORE = re.compile(r"외 (\d+)(개|곳|가지)")


def full_message(item, views):
    """지적 문구 — 체크가 화면에 맞춰 '외 n개'로 줄인 것은 가려진 식별자를 되찾아 '외 n개(목록)'으로. 받는 기관은 가려진 것을 알 수 없다
    (실제 실행 세 번 모두 추적-02 에서 나옴, 11-25 사용자 결정). 가려진 것 = 지적이 가리킨 자리(bad)의 식별자 가운데 문구에 없는 것 —
    자리 이름(where)에서, 없으면 그 자리의 장절 이름에서 읽는다. 가려진 수와 딱 맞게 찾았을 때만 적는다 — 아니면 문구 그대로(지어내지 않는다)"""
    msg = item.get("message") or ""
    m = RE_MORE.search(msg)
    if not m:
        return msg
    shown, hidden = set(iu.ids_in(msg)), []
    for p in item.get("places") or []:
        if not p.get("bad"):
            continue
        ids = iu.ids_in(p.get("where") or "")
        if not ids and p.get("loc"):
            v = _view(views, p.get("doc"), views[item["doc"]] if 0 <= item.get("doc", -1) < len(views) else None)
            ids = iu.ids_in((v.section_label(p["loc"]) if v else "") or "")
        for i in ids[:1]:
            if i not in shown and i not in hidden:
                hidden.append(i)
    if len(hidden) != int(m.group(1)):
        return msg
    return f"{msg[:m.end()]}({targets_of(hidden)}){msg[m.end():]}"


def template_line(item, views, home):
    """검토사항O 지적 하나 → 틀 줄. home = 그 줄이 들어가는 구역의 문서 차례"""
    hv = views[home] if 0 <= home < len(views) else None
    p, v, label = _place_label(item, views)
    msg = full_message(item, views)
    if label:
        pre = (KIND_NAME.get(v.kind, "") + " ") if (hv and v.file != hv.file and v.kind in KIND_NAME) else ""
        where = (p.get("where") or "").strip()
        w = f" {where}" if where and where not in msg and where != label else ""
        title = " ".join(str(item.get("title") or "").split())
        if title and _titled(item):              # 장절 이름만으로는 어느 함수·행의 지적인지 모른다 — 칸 이름 대신 대상(12-04)
            w = f" {title}"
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


def _minor_parts(item, views, fix):
    """자체수정의 고칠 자리 하나 → (자리 이름 — 장절 이름, 없으면 지적 제목 · 줄에 쓰는 머리 · ('수정 전' → '수정 후'))"""
    v = _view(views, fix.get("doc"), views[item["doc"]])
    label = v.section_label(fix.get("loc")) if (v and fix.get("loc")) else ""
    b, a = fix.get("before") or "", fix.get("after") or ""
    return (label or item.get("title") or ""), (f"‘{label}’" if label else (item.get("title") or "")), \
        (f"('{b}' → '{a}')" if (b or a) else "(수정 내용 미기재)")


def minor_line(item, views, name, fix=None):
    """자체수정의 고칠 자리 하나 → 마이너 줄. 수정 전·후는 검토자가 선별에서 적은 값 그대로. fix 가 없으면 예전 꼴의 첫 자리"""
    if fix is None:
        fix = (fixes_of(item) or [{}])[0]
    _, head, tail = _minor_parts(item, views, fix)
    return f"- {head} {name} {tail}"


def _edit(before, after):
    """수정 전 → 후에서 지운 글·넣은 글의 묶음 — 같은 고침을 여러 곳에 한 것인지 견주는 데 쓴다. 적지 않았거나 같으면 None"""
    if not (before or after) or before == after:
        return None
    ops = difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes()
    return tuple((before[i1:i2], after[j1:j2]) for tag, i1, i2, j1, j2 in ops if tag != "equal")


def minor_lines(pairs, views, name_of, full_max):
    """자체수정의 고칠 자리들 [(item, fix)] → 마이너 줄들. 같은 체크에서 같은 고침(_edit)이 full_max 곳을 넘고 자리마다 대상이
    하나씩 다르면 한 줄로 묶는다 — '- 이름 n곳을 수정하였습니다. (예: 자리 전 → 후)' 다음 줄에 '(대상) 목록'(사용자 결정 11-25: 묶어서 적되 대상이
    분명히 드러나게). 고침이 다르거나(오탈자처럼) 대상을 가를 수 없으면 자리마다 한 줄 그대로. 묶은 줄은 첫 자리 차례에 놓는다"""
    packs = OrderedDict()
    for n, (it, f) in enumerate(pairs):
        e = _edit(f.get("before") or "", f.get("after") or "")
        packs.setdefault((it["check"], e) if e is not None else (None, n), []).append(n)
    out = {}
    for (check, _), ns in packs.items():
        parts = [_minor_parts(pairs[n][0], views, pairs[n][1]) for n in ns]
        ts = [_target(p[0])[0] for p in parts]
        if check is not None and len(ns) > full_max and all(ts) and len(set(ts)) == len(ts):
            it, f = pairs[ns[0]]
            keys = [f"{pairs[n][0]['key']}@{pairs[n][1].get('loc') or ''}@{pairs[n][1].get('doc') or ''}" for n in ns]
            digest = hashlib.sha1("\n".join(keys).encode("utf-8")).hexdigest()[:8]
            text = (f"- {name_of(it)} {len(ns)}곳을 수정하였습니다. (예: {parts[0][1]} {parts[0][2].strip('()')})\n"
                    f"(대상) {targets_of([p[0] for p in parts])}")
            out[ns[0]] = _line(it, text, f"{keys[0]}+{len(ns)}:{digest}")
        else:
            for n in ns:
                it, f = pairs[n]
                out[n] = _line(it, minor_line(it, views, name_of(it), f), f"{it['key']}@{f.get('loc') or ''}@{f.get('doc') or ''}")
    return [out[n] for n in sorted(out)]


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


def build(docs, items, views, intro, sentences, folds=(), summary=False):
    """선별 결과 → 구역 목록. docs[i]·views[i] 는 같은 문서, item['doc'] 는 결정이 저장된 문서의 차례.
    summary = 요약 행을 만들어도 되나 — 대상 줄(targets)을 아는 화면이 청할 때만(옛 화면은 그 줄을 엑셀에 싣지 못한다)"""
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
    full_max = int((CFG.get("opinion") or {}).get("full_max", 3))
    order = sorted(range(len(docs)), key=lambda i: (KIND_RANK.get(docs[i].get("kind"), 2), i))
    out = []
    for n, i in enumerate(order, 1):
        d = docs[i]
        docno = d.get("docno") or d.get("name") or ""
        rows = []
        if minors[i]:
            name = lambda it: checks.get(it["check"], {}).get("minor") or it.get("check_name") or it["check"]   # noqa: E731
            lines = minor_lines(minors[i], views, name, full_max)
            seen = list(OrderedDict.fromkeys((it["doc"], it["key"]) for it, _ in minors[i]))
            rows.append(OrderedDict(key=f"{docno}|minor|", kind="minor", check="", check_name="마이너한 수정 사항",
                                    head=intro, together="", request="", state="열림", lines=lines,
                                    findings=[{"doc": d, "key": k} for d, k in seen]))
        for cid, its in groups[i].items():
            s, name = checks.get(cid, {}), its[0].get("check_name") or cid
            packs = _packs(its)
            for k, (kind, g, loose) in enumerate(packs):
                lines = [_line(it, template_line(it, views, i)) for it in g]
                listed, rest = "", ""
                if summary and not loose and len(g) > full_max:
                    titles = [full_title(it.get("title"), _place_label(it, views)[2]) for it in g]
                    ex = _examples(g, titles, views) if _titled(g[0]) else None
                    if ex:                                         # 예시 몇 줄 + 나머지 대상 이름(12-04)
                        lines, rest = ex
                    else:
                        listed = _listed(g, lines[0]["template"], titles)
                    if listed:                                     # 예시는 코드가 '대상 — 값' 한 줄로(사용자 11-25: 수기 의견서처럼)
                        lines[0] = _line(g[0], "- " + example_of(_target(titles[0])[0], full_message(g[0], views)))
                rows.append(OrderedDict(key=f"{docno}|opinion|{cid}" + (f"|{kind}" if len(packs) > 1 else ""),
                                        kind="opinion", check=cid, check_name=name,
                                        head=_fill(s.get("head") or default.get("head"), len(g), name),
                                        together=_together(docs, folds, i, cid, sentences) if k == 0 else "",
                                        request=_fill(s.get("request") or default.get("request"), len(g), name),
                                        state="열림", lines=lines[:1] if listed else lines,   # 요약 행은 예시(첫 지적) 한 줄 — 코드가 만든 줄이라 에이전트에 보내지 않는다(opinion_core.js)
                                        findings=[{"doc": it["doc"], "key": it["key"]} for it in g],
                                        group=kind if len(packs) > 1 else "", count=len(g),
                                        targets=f"(대상) {listed}" if listed else rest))
        if not rows:
            rows.append(OrderedDict(key=f"{docno}|none|", kind="none", check="", check_name="의견 없음",
                                    head=sentences.get("none", ""), together="", request="", state="닫힘", lines=[], findings=[]))
        for k, r in enumerate(rows, 1):
            r["no"] = f"{n}-{k}"
        title = " ".join(f"{n}. {d.get('title') or d.get('name') or ''} {KIND_NAME.get(d.get('kind'), '')} 검토 의견".split())
        out.append(OrderedDict(title=title, docno=docno, kind=d.get("kind"), rows=rows))
    return out
