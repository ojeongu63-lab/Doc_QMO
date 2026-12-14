"""견본 검토의견서 양식(templates/검토의견서_양식.xlsx)을 만든다 — `uv run python scripts/make_form.py`

QMO 가 채우는 양식의 꼴만 갖춘 견본이다(실제 기관 양식이 아님). 코드가 기대하는 것:
- 시트 '검토의견', 1행 머리(C1 에 {{피검토기관명}}, E1 에 {{검토기관명}})
- 2행 = 구역 줄 모양(A~E 병합), 4행 = 의견 행 모양, B3 = 바로 고칠 사항 행의 견본(첫 줄 '(YYYYMMDD, …)', '- {{…}}' 견본 줄)
- 견본 행(2~6)과 작성 안내 행(8~11)은 내려받을 때 지워진다. D열 상태는 '열림,닫힘' 고르기 목록
다른 기관 양식을 쓰려면 같은 자리만 맞추면 된다(opinion/excel.py).
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

OUT = Path(__file__).resolve().parents[1] / "templates" / "검토의견서_양식.xlsx"
FONT = "맑은 고딕"
LINE = Side(style="thin", color="8EA9C1")
BOX = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)

HEAD = ["순번", "질의", "답변\n({{피검토기관명}})", "상태", "확인 의견\n({{검토기관명}})"]
MINOR = ("(YYYYMMDD, {{검토기관명}})\n"
         "문서의 표기·형식에서 바로 고칠 수 있는 사항을 아래에 모았습니다. 확인 후 반영 바랍니다.\n"
         "\n"
         "(바로 고칠 사항)\n"
         "- {{수정 내용}} (예: 수정 전 → 수정 후)")
ASK = "(YYYYMMDD, {{검토기관명}})\n{{검토 의견}}"
GUIDE = ["※ 작성 안내",
         "· 대상 문서마다 구역 줄을 하나 두고, 그 아래 행 번호는 '구역 번호-차례'(1-1, 1-2 …)로 매긴다.",
         "· 질의와 확인 의견은 검토기관이, 답변은 피검토기관이 쓰고 맨 앞에 '(날짜, 기관명)'을 붙인다.",
         "· D열 상태는 '열림'·'닫힘' 가운데 고른다."]


def cell(ws, ref, value, bold=False, fill=None, h=None, v="top", wrap=True):
    x = ws[ref]
    x.value = value
    x.font = Font(name=FONT, size=10, bold=bold)
    x.alignment = Alignment(horizontal=h, vertical=v, wrap_text=wrap)
    x.border = BOX
    if fill:
        x.fill = PatternFill("solid", fgColor=fill)


def section(ws, r, title):
    for c in "ABCDE":
        cell(ws, f"{c}{r}", None, bold=True, fill="E3EEF8", h="left", v="center", wrap=False)
    ws[f"A{r}"].value = title
    ws.merge_cells(f"A{r}:E{r}")
    ws.row_dimensions[r].height = 22


def row(ws, r, no, ask, answer=None, confirm=None, height=48):
    cell(ws, f"A{r}", no, h="center", v="center")
    cell(ws, f"B{r}", ask)
    cell(ws, f"C{r}", answer)
    cell(ws, f"D{r}", "열림", bold=True, h="center", v="center")
    cell(ws, f"E{r}", confirm)
    ws.row_dimensions[r].height = height


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "검토의견"
    for c, text in zip("ABCDE", HEAD):
        cell(ws, f"{c}1", text, bold=True, fill="BDD7EE", h="center", v="center")
    ws.row_dimensions[1].height = 32
    section(ws, 2, "1. {{대상 문서명}} 검토 의견")
    row(ws, 3, "1-1", MINOR, height=105)
    row(ws, 4, "1-2", ASK, "(YYYYMMDD, {{피검토기관명}})\n{{답변}}", "(YYYYMMDD, {{검토기관명}})\n{{확인 의견}}")
    section(ws, 5, "2. {{대상 문서명}} 검토 의견")
    row(ws, 6, "2-1", ASK)
    for i, text in enumerate(GUIDE, 8):
        ws[f"A{i}"].value = text
        ws[f"A{i}"].font = Font(name=FONT, size=9, bold=(i == 8), color="595959")
    for c, w in zip("ABCDE", (8, 48, 42, 9, 40)):        # B 너비는 행 높이 어림(excel._height)에 쓰인다
        ws.column_dimensions[c].width = w
    dv = DataValidation(type="list", formula1='"열림,닫힘"', allow_blank=True)
    dv.add("D2:D500")
    ws.add_data_validation(dv)
    ws.freeze_panes = "A2"
    ws.print_title_rows = "1:1"
    ws.page_setup.orientation = "landscape"
    wb.properties.creator = "QMO"
    wb.properties.title = "검토의견서 양식(견본)"
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print("만듦:", OUT)


if __name__ == "__main__":
    main()
