"""검토의견서 엑셀(opinion/excel.py) — 회사 양식을 열어 채운다. 양식(templates/, git 밖)이 없으면 건너뛴다"""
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


@needs_form
def test_row_height_capped():
    """엑셀 행 높이는 409pt 까지 — 지적이 많은 행도 그 안에서(최종 검토)"""
    ws = sheet(write({"org": "", "reviewee": "", "sections": [{"title": "1. 가", "rows": [
        {"no": "1-1", "text": "\n".join(f"- 줄 {i}" for i in range(60)), "state": "열림"}]}]}))
    assert ws.row_dimensions[3].height == 409
