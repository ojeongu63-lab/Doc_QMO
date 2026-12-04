"""검토의견서 엑셀(opinion/excel.py) — 회사 양식을 열어 채운다. 양식(templates/)이 없으면 건너뛴다"""
import io

import pytest

from qmo.opinion import excel
from qmo.opinion.excel import FORM, FormMissing, minor_intro, write

needs_form = pytest.mark.skipif(not FORM.exists(), reason="양식 없음 — templates/ 에 검토의견서_양식.xlsx")


def sheet(b):
    from openpyxl import load_workbook
    return load_workbook(io.BytesIO(b))["검토의견"]


@needs_form
def test_minor_intro_from_form():
    t = minor_intro()
    b3 = str(sheet(FORM.read_bytes())["B3"].value).split("\n")       # 양식의 견본 글(양식 문장을 시험에 옮겨 적지 않음)
    assert t.split("\n")[0] == b3[1] and len(t.split("\n")) == len(b3) - 2
    assert "{{" not in t and "YYYYMMDD" not in t and not t.startswith("\n") and not t.endswith("\n")


@needs_form
def test_write_fills_rows():
    ws = sheet(write({"org": "검토사", "reviewee": "피검토사", "sections": [
        {"title": "1. 가 기본설계서 검토 의견", "rows": [{"no": "1-1", "text": "(20261120, 검토사)\n검토 결과 별도 의견 없습니다.", "state": "닫힘"}]},
        {"title": "2. 가 상세설계서 검토 의견", "rows": [
            {"no": "2-1", "text": "(20261120, 검토사)\n머리\n- 줄\n요청", "state": "열림"},
            {"no": "2-2", "text": "(20261120, 검토사)\n" + "아주 긴 줄 " * 40, "state": "열림"}]}]}))
    assert "피검토사" in ws["C1"].value and "검토사" in ws["E1"].value and "{{" not in ws["C1"].value + ws["E1"].value
    merged = {str(r) for r in ws.merged_cells.ranges}
    assert ws["A2"].value == "1. 가 기본설계서 검토 의견" and "A2:E2" in merged
    assert (ws["A3"].value, ws["D3"].value) == ("1-1", "닫힘") and ws["B3"].value.endswith("의견 없습니다.")
    assert ws["A4"].value == "2. 가 상세설계서 검토 의견" and "A4:E4" in merged
    assert ws["B5"].value.endswith("요청") and ws["B5"].alignment.wrap_text and ws["C5"].value is None and ws["E5"].value is None
    assert ws.row_dimensions[6].height > ws.row_dimensions[5].height >= 15 * 4    # 줄 수만큼 높게
    assert ws["A2"].fill.fgColor.rgb == ws["A4"].fill.fgColor.rgb                  # 구역 줄 모양은 양식 그대로
    assert ws.max_row == 6                                                          # 견본 행·작성 안내 행 없음
    assert not any("작성 안내" in str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert any("D2:D500" in str(dv.sqref) for dv in ws.data_validations.dataValidation)


@needs_form
def test_placeholders_kept_without_names():
    ws = sheet(write({"org": "", "reviewee": "", "sections": []}))
    assert "{{피검토기관명}}" in ws["C1"].value and "{{검토기관명}}" in ws["E1"].value and ws.max_row == 1


def test_missing_form(tmp_path):
    with pytest.raises(FormMissing):
        minor_intro(tmp_path / "없음.xlsx")
    with pytest.raises(FormMissing):
        write({"org": "", "reviewee": "", "sections": []}, tmp_path / "없음.xlsx")
    assert excel.FORM.name == "검토의견서_양식.xlsx"


LONG = "(20261204, 갑)\n머리\n" + "\n".join(f"- 줄 {i}" for i in range(60)) + "\n요청"


def cells(ws):
    return [tuple(ws.cell(r, c).value for c in range(1, 6)) for r in range(3, ws.max_row + 1)]


@needs_form
def test_long_row_continues_on_next_rows():
    """행 높이 한계(409pt, 27줄쯤)를 넘는 행은 넘치는 줄부터 다음 행에 '번호(이어서)'로 — 한 행에 몰아 잘리지 않게(12-04 사용자 결정)"""
    ws = sheet(write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "rows": [
        {"no": "1-3", "text": LONG, "state": "열림", "answer": "답", "confirm": "확인"},
        {"no": "1-4", "text": "짧은 행", "state": "닫힘"}]}]}))
    rows, width = cells(ws), ws.column_dimensions["B"].width
    assert rows[0][0] == "1-3" and rows[-1][0] == "1-4" and len(rows) >= 4
    assert all(x[0] == "1-3(이어서)" for x in rows[1:-1])
    assert "\n".join(x[1] for x in rows[:-1]) == LONG                                 # 줄 경계에서만 나눈다 — 이으면 원래 글
    assert all(excel._height(x[1], width) <= excel.MAX_PT for x in rows)
    assert all(ws.row_dimensions[r].height <= excel.MAX_PT for r in range(3, ws.max_row + 1))
    assert rows[0][2:] == ("답", "열림", "확인")                                       # 답변·확인 의견은 첫 행에만, 상태는 같게
    assert all(x[2] is None and x[3] == "열림" and x[4] is None for x in rows[1:-1])
    assert rows[-1][1:4] == ("짧은 행", None, "닫힘")


@needs_form
def test_short_row_stays_one_row():
    ws = sheet(write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "rows": [
        {"no": "1-1", "text": "\n".join(f"- 줄 {i}" for i in range(20)), "state": "열림"}]}]}))
    assert [x[0] for x in cells(ws)] == ["1-1"]


@needs_form
def test_one_line_longer_than_a_row_is_cut_by_length():
    """한 줄이 혼자 한계를 넘는 드문 경우 — 그 줄은 글자 수로 나눈다(이으면 원래 줄)"""
    line = "가" * 1500
    ws = sheet(write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "rows": [{"no": "1-1", "text": line}]}]}))
    rows, width = cells(ws), ws.column_dimensions["B"].width
    assert len(rows) > 1 and "".join(x[1] for x in rows) == line
    assert all(excel._height(x[1], width) <= excel.MAX_PT for x in rows)


def props(b):
    from openpyxl import load_workbook
    return [(p.name, p.value) for p in load_workbook(io.BytesIO(b)).custom_doc_props]


@needs_form
def test_write_section_props():
    """구역마다 문서 번호·종류·짝을 파일 속성 qmo.section.<n> 에 — 꼴이 아닌 번호·종류는 빈 칸(종합 12-03)"""
    b = write({"org": "", "reviewee": "", "sections": [
        {"title": "1. 가 기본설계서 검토 의견", "docno": "XYZ-AN-001", "kind": "AN", "pair": "XYZ-AN-001", "rows": []},
        {"title": "2. 가 상세설계서 검토 의견", "docno": "XYZ-DS-001", "kind": "DS", "pair": "XYZ-AN-001", "rows": []},
        {"title": "3. 나 검토 의견", "docno": "가짜_파일이름", "kind": "", "pair": "", "rows": []}]})
    assert props(b) == [("qmo.section.1", "XYZ-AN-001|AN|XYZ-AN-001"), ("qmo.section.2", "XYZ-DS-001|DS|XYZ-AN-001"),
                        ("qmo.section.3", "||")]


@needs_form
def test_write_no_props_without_docno():
    b = write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "rows": []}]})
    assert props(b) == []


@needs_form
def test_write_answer_confirm_and_state_kept():
    """옮긴 행은 답변·확인 의견도 C·E 에, 빈 상태는 빈 채로 — '열림'은 state 칸이 없을 때만"""
    ws = sheet(write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "rows": [
        {"no": "1-1", "text": "질의", "state": "", "answer": "답", "confirm": "확인"},
        {"no": "1-2", "text": "질의2"}]}]}))
    assert (ws["B3"].value, ws["C3"].value, ws["E3"].value) == ("질의", "답", "확인")
    assert ws["D3"].value in (None, "") and ws["D4"].value == "열림"


@needs_form
def test_write_replaces_old_section_props(tmp_path):
    """양식(이나 종합으로 다시 쓰는 파일)에 이미 qmo.section.* 가 있으면 지우고 새로 적는다"""
    from openpyxl import load_workbook
    from openpyxl.packaging.custom import StringProperty
    wb = load_workbook(FORM)
    for n in (1, 2, 3):
        wb.custom_doc_props.append(StringProperty(name=f"qmo.section.{n}", value="OLD|AN|OLD"))
    wb.custom_doc_props.append(StringProperty(name="다른 속성", value="그대로"))
    form = tmp_path / "양식.xlsx"
    wb.save(form)
    b = write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "docno": "XYZ-DS-001", "kind": "DS", "pair": "", "rows": []}]},
              form)
    assert props(b) == [("다른 속성", "그대로"), ("qmo.section.1", "XYZ-DS-001|DS|")]
