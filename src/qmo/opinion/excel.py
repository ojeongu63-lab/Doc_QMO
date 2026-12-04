"""검토의견서 엑셀 — 검토의견서 양식을 열어 구역·행을 채운다(openpyxl).

    minor_intro(path) → 마이너 행의 안내 글(양식 B3 그대로 — 코드·문서에 옮겨 적지 않는다)
    write(payload, path) → xlsx bytes. payload = {org, reviewee, sections: [{title, (docno, kind, pair), rows: [{no, text, state, (answer, confirm)}]}]}

양식은 저장소의 templates/ 에 있다(빈 양식 — {{ }} 자리 표시뿐, 회사 이름·문서 내용은 없다). 없으면 FormMissing.
- 머리(1행)의 {{피검토기관명}} · {{검토기관명}} 은 값이 있을 때만 바꾼다.
- 견본 행(2~6)과 작성 안내 행(8~11)을 지우고, 견본 2행(회색 구역 줄, A~E 병합)·4행(의견 행, 줄바꿈) 모양으로 차례대로 쓴다.
- 질의(B)·상태(D)를 쓴다. 답변(C)·확인 의견(E)은 상대 기관과 나중의 우리가 채운다 — 행에 answer·confirm 이 있으면(종합으로 옮긴 행) 그대로 쓴다.
  상태는 행에 state 칸이 있으면 빈 글이라도 그대로, 없을 때만 '열림'.
- 구역에 docno 가 있으면 파일 정보에 구역마다 속성 qmo.section.<n> = '번호|종류|짝'(12-03 종합 — opinion/merge.py 가 읽는다).
  번호·짝은 문서번호 꼴(ids.RE_DOCNO)일 때만, 종류는 AN·DS 일 때만 — 아니면 그 칸은 빈 글. 표에는 보이지 않는다.
- 엑셀은 행 높이를 저절로 맞추지 않으므로 줄 수(셀 안 줄바꿈 + B 열 너비로 넘친 줄)로 어림한다.
- 행 글이 높이 한계(MAX_PT 409pt, 27줄쯤)를 넘으면 줄 경계에서 나눠 다음 행에 이어 쓴다 — 순번 '번호(이어서)'(CONT), 상태는 같게,
  답변·확인 의견은 첫 행에만(12-04 사용자 결정 — 한 행에 몰면 넘친 줄이 엑셀에서 가려진다). 한 줄이 혼자 넘치면 그 줄만 글자 수로.
글은 화면에서 검토자가 본 그대로 — 여기서는 채우기만 한다.
"""
import io
import math
from copy import copy
from pathlib import Path

from qmo import ids as iu

FORM = Path(__file__).resolve().parents[3] / "templates" / "검토의견서_양식.xlsx"
SHEET = "검토의견"
LINE_PT = 15
MAX_PT = 409            # 엑셀 행 높이의 최대값
CONT = "(이어서)"       # 높이 한계를 넘어 다음 행에 이어 쓴 행의 순번 꼬리 — '1-3(이어서)'(12-04 사용자 결정). merge.read 가 앞 행에 붙인다
SECTION_PROP = "qmo.section."     # 구역마다 문서 번호·종류·짝을 적는 파일 속성 이름의 앞(뒤에 1부터 구역 차례)


class FormMissing(Exception):
    """양식 파일이 없음"""


def _open(path):
    p = Path(path)
    if not p.exists():
        raise FormMissing(f"양식 파일이 없습니다 — templates/{p.name} 를 넣으세요")
    from openpyxl import load_workbook
    return load_workbook(p)


def minor_intro(path=FORM):
    """양식 B3(마이너한 수정 사항 견본)에서 첫 줄 '(YYYYMMDD, …)' 과 '- {{…}}' 견본 줄을 뺀 안내 글"""
    lines = str(_open(path)[SHEET]["B3"].value or "").split("\n")
    if lines and lines[0].startswith("(") and "YYYYMMDD" in lines[0]:
        lines = lines[1:]
    return "\n".join(x for x in lines if not x.strip().startswith("- {{")).strip()


def _style(ws, r):
    cells = []
    for c in range(1, 6):
        x = ws.cell(r, c)
        cells.append({k: copy(getattr(x, k)) for k in ("font", "fill", "border", "alignment", "number_format", "protection")})
    return cells, ws.row_dimensions[r].height


def _apply(ws, r, style):
    for c, st in enumerate(style, 1):
        x = ws.cell(r, c)
        for k, v in st.items():
            setattr(x, k, copy(v))


def _height(text, width):
    """셀 안 줄 수 어림 — 한글·전각은 2칸, 그 밖 1칸으로 세어 열 너비를 넘치면 줄이 늘어난다"""
    n = 0
    for line in str(text or "").split("\n"):
        w = sum(2 if ord(ch) > 0x2E80 else 1 for ch in line)
        n += max(1, math.ceil(w / max(width, 1)))
    return n * LINE_PT


def _cut_line(line, width):
    """한 줄이 혼자 높이 한계를 넘으면 글자 수로 나눈 조각들(''.join 하면 그 줄), 아니면 [줄]"""
    room = (MAX_PT // LINE_PT) * max(width, 1)          # 한 행에 들어가는 칸 수
    if _height(line, width) <= MAX_PT:
        return [line]
    parts, cur, w = [], "", 0
    for ch in line:
        cw = 2 if ord(ch) > 0x2E80 else 1
        if w + cw > room:
            parts.append(cur)
            cur, w = "", 0
        cur, w = cur + ch, w + cw
    return parts + [cur]


def _pieces(text, width):
    """행 글 → 한 행 높이 한계(MAX_PT) 안에 드는 조각들. 줄 경계에서 나누고(이으면 '\\n'.join), 한 줄이 혼자 넘치면 그 줄만 글자 수로.
    지적 줄 하나가 두 행에 갈라지지 않는다 — 받는 기관이 줄 단위로 읽는다"""
    out, cur = [], []
    for line in str(text or "").split("\n"):
        for part in _cut_line(line, width):
            if cur and _height("\n".join(cur + [part]), width) > MAX_PT:
                out.append("\n".join(cur))
                cur = []
            cur.append(part)
    return out + ["\n".join(cur)]


def _section_props(wb, sections):
    """구역마다 속성 qmo.section.<n> = '번호|종류|짝' — 구역 가운데 하나라도 docno 칸이 있을 때만. 양식에 있던 같은 속성은 먼저 지운다"""
    from openpyxl.packaging.custom import StringProperty
    props = wb.custom_doc_props
    for p in [p for p in props if str(p.name).startswith(SECTION_PROP)]:
        props.props.remove(p)
    if not any("docno" in s for s in sections):
        return
    no = lambda x: x if iu.RE_DOCNO.fullmatch(x or "") else ""        # noqa: E731
    for n, s in enumerate(sections, 1):
        kind = s.get("kind") if s.get("kind") in ("AN", "DS") else ""
        props.append(StringProperty(name=f"{SECTION_PROP}{n}", value=f"{no(s.get('docno'))}|{kind}|{no(s.get('pair'))}"))


def write(payload, path=FORM):
    from openpyxl.worksheet.cell_range import MultiCellRange
    wb = _open(path)
    ws = wb[SHEET]
    sec_style, sec_h = _style(ws, 2)
    row_style, _ = _style(ws, 4)
    width_b = ws.column_dimensions["B"].width or 48
    for rng in list(ws.merged_cells.ranges):
        if rng.min_row >= 2:
            ws.unmerge_cells(str(rng))
    if ws.max_row >= 2:
        ws.delete_rows(2, ws.max_row - 1)
    for k in [k for k in ws.row_dimensions if k >= 2]:
        del ws.row_dimensions[k]

    org, reviewee = (payload.get("org") or "").strip(), (payload.get("reviewee") or "").strip()
    if reviewee and ws["C1"].value:
        ws["C1"].value = ws["C1"].value.replace("{{피검토기관명}}", reviewee)
    if org and ws["E1"].value:
        ws["E1"].value = ws["E1"].value.replace("{{검토기관명}}", org)

    r = 2
    for sec in payload.get("sections") or []:
        _apply(ws, r, sec_style)
        ws.cell(r, 1).value = sec.get("title") or ""
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
        ws.row_dimensions[r].height = sec_h
        r += 1
        for row in sec.get("rows") or []:
            no, state = row.get("no") or "", (row.get("state") or "") if "state" in row else "열림"
            for k, piece in enumerate(_pieces(row.get("text") or "", width_b)):   # 넘치면 다음 행에 '번호(이어서)'
                _apply(ws, r, row_style)
                ws.cell(r, 1).value = no if k == 0 else no + CONT
                ws.cell(r, 2).value = piece
                ws.cell(r, 4).value = state
                for c, key in ((3, "answer"), (5, "confirm")):
                    if k == 0 and row.get(key):
                        ws.cell(r, c).value = row[key]
                ws.row_dimensions[r].height = min(max(_height(piece, width_b), 2 * LINE_PT), MAX_PT)
                r += 1
    for dv in ws.data_validations.dataValidation:
        if any(str(x).startswith("D") for x in dv.sqref.ranges):
            dv.sqref = MultiCellRange(f"D2:D{max(r - 1, 500)}")
    _section_props(wb, payload.get("sections") or [])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
