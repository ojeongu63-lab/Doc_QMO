"""검토의견서 엑셀 읽기 — 종합(12-03): 내려받은 의견서 엑셀 여러 개를 서버 화면에서 한 권으로 모을 때, 한 파일을 구역·행으로 읽는다.

    read(data, name, form) → {file, reviewee, sections: [{title, docno, kind, pair, rows: [{no, text, answer, state, confirm}]}]}
    reviewee_of(c1, form) → 머리 C1 에 적힌 피검토기관명

- 읽는 꼴: 시트 '검토의견'. 1행은 머리. 2행부터 A~E 가 병합된 행은 구역 제목, 그 밖은 의견 행(A 순번 · B 질의 · C 답변 · D 상태 · E 확인 의견).
  A·B 가 모두 빈 행은 건너뛴다(엑셀에서 저장하면 모양만 있는 빈 행이 붙는다). 아니면 NotOpinion.
- '번호(이어서)' 행(excel.write 가 긴 행을 나눈 것, excel.CONT)은 바로 앞 행이 그 번호면 그 행 글 뒤에 줄바꿈으로 붙인다 —
  답변·확인 의견이 적혀 있으면 그것도 뒤에. 앞 행이 그 번호가 아니면 따로 한 행. 다시 쓸 때 excel.write 가 필요한 만큼 다시 나눈다.
- 문서 번호·짝: 파일 속성 qmo.section.<n>(excel.write 가 적음)이 구역 수와 같으면 그것, 아니면 파일 이름 속 문서 번호들이 구역 수와 같을 때 차례대로.
  짝(속성이 없을 때): 기본설계서는 자기 번호, 상세설계서는 그 파일의 기본설계서가 꼭 하나이고 번호가 있으면 그 번호.
- 종류: 속성에 적힌 종류(AN·DS)가 있으면 그것, 비었거나 속성이 없으면 구역 제목의 낱말(config [kind] name) — 파일 이름 속 문서 번호의
  AN·DS 는 보지 않는다(분석서도 AN 이라서). 두 낱말이 다 있으면 뒤의 것.
- 값은 모두 글(빈 칸은 ''). 여기서는 읽기만 한다 — 파일을 남기지 않는다.
"""
import io

from qmo import ids as iu
from qmo.config import CFG
from qmo.opinion import excel

HOLE = "{{피검토기관명}}"


class NotOpinion(Exception):
    """검토의견서 양식이 아닌 파일"""


def _s(v):
    return "" if v is None else str(v)


def reviewee_of(c1, form=excel.FORM):
    """양식 C1 의 {{피검토기관명}} 앞뒤 글이 받은 C1 과 같으면 그 사이 글. 자리 표시 그대로거나 양식이 없으면 ''"""
    try:
        tpl = _s(excel._open(form)[excel.SHEET]["C1"].value)
    except excel.FormMissing:
        return ""
    if HOLE not in tpl:
        return ""
    head, tail = tpl.split(HOLE, 1)
    got = _s(c1)
    if len(got) < len(head) + len(tail) or not got.startswith(head) or not got.endswith(tail):
        return ""
    mid = got[len(head):len(got) - len(tail)].strip()
    return "" if mid == HOLE else mid


def _kind(title):
    names = CFG["kind"]["name"]
    at = {k: title.rfind(w) for k, w in names.items() if k in ("AN", "DS")}
    best = max(at, key=lambda k: at[k])
    return best if at[best] >= 0 else ""


def _no(x):
    return x if iu.RE_DOCNO.fullmatch(x or "") else ""


def _meta(wb, name, sections):
    """구역마다 (docno, kind, pair) — 속성 → 파일 이름 → 없음"""
    kinds = [_kind(s["title"]) for s in sections]
    props = sorted(((int(p.name[len(excel.SECTION_PROP):]), _s(p.value)) for p in wb.custom_doc_props
                    if str(p.name).startswith(excel.SECTION_PROP) and str(p.name)[len(excel.SECTION_PROP):].isdigit()))
    if len(props) == len(sections):
        out = []
        for (_, v), k in zip(props, kinds):
            no, kind, pair = (v.split("|") + ["", "", ""])[:3]
            out.append((_no(no), kind if kind in ("AN", "DS") else k, _no(pair)))
        return out
    found = iu.RE_DOCNO.findall(name or "")
    nos = found if len(found) == len(sections) else [""] * len(sections)
    ans = [n for n, k in zip(nos, kinds) if k == "AN"]
    an = ans[0] if len(ans) == 1 else ""
    return [(n, k, n if k == "AN" else an if k == "DS" else "") for n, k in zip(nos, kinds)]


def read(data, name, form=excel.FORM):
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(data))
    except Exception as e:                      # 압축이 아님·엑셀 꼴이 깨짐 등 — 받은 파일의 문제라 까닭만 알린다
        raise NotOpinion("엑셀 파일(.xlsx)이 아닙니다") from e
    if excel.SHEET not in wb.sheetnames:
        raise NotOpinion(f"검토의견서 양식이 아닙니다 — '{excel.SHEET}' 시트가 없습니다")
    ws = wb[excel.SHEET]
    heads = {m.min_row for m in ws.merged_cells.ranges if m.min_col == 1 and m.max_col >= 5 and m.min_row == m.max_row}
    sections = []
    for r in range(2, ws.max_row + 1):
        a, b = _s(ws.cell(r, 1).value), _s(ws.cell(r, 2).value)
        if r in heads:
            sections.append({"title": a, "rows": []})
            continue
        if not a.strip() and not b.strip():
            continue
        if not sections:
            raise NotOpinion("검토의견서 양식이 아닙니다 — 구역 줄이 없습니다")
        row = {"no": a, "text": b, "answer": _s(ws.cell(r, 3).value), "state": _s(ws.cell(r, 4).value),
               "confirm": _s(ws.cell(r, 5).value)}
        prev = sections[-1]["rows"][-1] if sections[-1]["rows"] else None
        if a.strip().endswith(excel.CONT) and prev and prev["no"].strip() == a.strip()[:-len(excel.CONT)]:
            prev["text"] += "\n" + b                     # 쓸 때 나눈 행(excel.CONT) — 한 행으로. 상태는 앞 행 것
            for k in ("answer", "confirm"):
                if row[k]:
                    prev[k] = f"{prev[k]}\n{row[k]}" if prev[k] else row[k]
            continue
        sections[-1]["rows"].append(row)
    if not sections:
        raise NotOpinion("검토의견서 양식이 아닙니다 — 구역 줄이 없습니다")
    for s, (no, kind, pair) in zip(sections, _meta(wb, name, sections)):
        s.update(docno=no, kind=kind, pair=pair)
    return {"file": name, "reviewee": reviewee_of(ws["C1"].value, form),
            "sections": [{k: s[k] for k in ("title", "docno", "kind", "pair", "rows")} for s in sections]}
