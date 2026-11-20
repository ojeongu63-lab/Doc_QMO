"""검토의견서 엑셀 — 검토의견서 양식을 열어 구역·행을 채운다(openpyxl).

    minor_intro(path) → 마이너 행의 안내 글(양식 B3 그대로 — 코드·git 에 옮겨 적지 않는다)
    write(payload, path) → xlsx bytes. payload = {org, reviewee, sections: [{title, rows: [{no, text, state}]}]}

양식은 저장소의 templates/ (git 에 올리지 않음 — vts-qmo/tool/templates/ 에서 복사해 둔다). 없으면 FormMissing.
- 머리(1행)의 {{피검토기관명}} · {{검토기관명}} 은 값이 있을 때만 바꾼다.
- 견본 행(2~6)과 작성 안내 행(8~11)을 지우고, 견본 2행(회색 구역 줄, A~E 병합)·4행(의견 행, 줄바꿈) 모양으로 차례대로 쓴다.
- 질의(B)·상태(D)만 쓴다. 답변(C)·확인 의견(E)은 상대 기관과 나중의 우리가 채운다.
- 엑셀은 행 높이를 저절로 맞추지 않으므로 줄 수(셀 안 줄바꿈 + B 열 너비로 넘친 줄)로 어림한다.
글은 화면에서 검토자가 본 그대로 — 여기서는 채우기만 한다.
"""
import io
import math
from copy import copy
from pathlib import Path

FORM = Path(__file__).resolve().parents[3] / "templates" / "검토의견서_양식.xlsx"
SHEET = "검토의견"
LINE_PT = 15
MAX_PT = 409            # 엑셀 행 높이의 최대값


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
            _apply(ws, r, row_style)
            ws.cell(r, 1).value = row.get("no") or ""
            ws.cell(r, 2).value = row.get("text") or ""
            ws.cell(r, 4).value = row.get("state") or "열림"
            ws.row_dimensions[r].height = min(max(_height(row.get("text"), width_b), 2 * LINE_PT), MAX_PT)
            r += 1
    for dv in ws.data_validations.dataValidation:
        if any(str(x).startswith("D") for x in dv.sqref.ranges):
            dv.sqref = MultiCellRange(f"D2:D{max(r - 1, 500)}")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
