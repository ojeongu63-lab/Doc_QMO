"""검토의견서 엑셀 읽기(opinion/merge.py) — 종합에 넣은 엑셀을 구역·행으로. 엑셀은 excel.write 로 만들어 쓴다"""
import io

import pytest

from qmo.opinion import excel, merge
from qmo.opinion.excel import FORM, write

needs_form = pytest.mark.skipif(not FORM.exists(), reason="양식 없음 — templates/ 에 검토의견서_양식.xlsx (scripts/make_form.py)")
NAME = "검토의견서_XYZ-AN-001_XYZ-DS-001_20261201.xlsx"
TEXT = "(20261201, 갑)\n머리 '따옴표' | 막대\n- 줄  "


def sec(title, rows, **meta):
    return dict(title=title, rows=rows, **meta)


def pair_book(meta=True, reviewee=""):
    m = lambda d, k, p: dict(docno=d, kind=k, pair=p) if meta else {}     # noqa: E731
    return write({"org": "", "reviewee": reviewee, "sections": [
        sec("1. 가 기본설계서 검토 의견", [{"no": "1-1", "text": "(20261201, 갑)\n검토 결과 별도 의견 없습니다.", "state": "닫힘"}],
            **m("XYZ-AN-001", "AN", "XYZ-AN-001")),
        sec("2. 가 상세설계서 검토 의견", [{"no": "2-1", "text": TEXT, "state": "열림"}, {"no": "2-2", "text": "둘째", "state": "열림"}],
            **m("XYZ-DS-001", "DS", "XYZ-AN-001"))]})


def resave(b, fn):
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(b))
    fn(wb)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def meta(r):
    return [(s["docno"], s["kind"], s["pair"]) for s in r["sections"]]


@needs_form
def test_round_trip_keeps_text():
    r = merge.read(pair_book(), "아무 이름.xlsx")
    assert r["file"] == "아무 이름.xlsx"
    assert [s["title"] for s in r["sections"]] == ["1. 가 기본설계서 검토 의견", "2. 가 상세설계서 검토 의견"]
    assert [(x["no"], x["text"], x["state"]) for x in r["sections"][1]["rows"]] == [("2-1", TEXT, "열림"), ("2-2", "둘째", "열림")]
    assert r["sections"][1]["rows"][0]["answer"] == "" and r["sections"][1]["rows"][0]["confirm"] == ""
    assert meta(r) == [("XYZ-AN-001", "AN", "XYZ-AN-001"), ("XYZ-DS-001", "DS", "XYZ-AN-001")]


@needs_form
def test_numbers_from_file_name():
    """속성이 없는 엑셀(전에 받은 것)은 파일 이름에서 — 브라우저가 붙인 ' (1)' 꼬리가 있어도. 개수가 다르면 번호 없음"""
    r = merge.read(pair_book(meta=False), "검토의견서_XYZ-AN-002_XYZ-DS-002_20261201 (1).xlsx")
    assert meta(r) == [("XYZ-AN-002", "AN", "XYZ-AN-002"), ("XYZ-DS-002", "DS", "XYZ-AN-002")]
    r = merge.read(pair_book(meta=False), "검토의견서_XYZ-AN-002_20261201.xlsx")
    assert meta(r) == [("", "AN", ""), ("", "DS", "")]


@needs_form
def test_kind_from_title_words_not_number():
    """종류는 제목 낱말로 — 번호의 AN 은 보지 않는다(분석서도 AN). 두 낱말이 다 있으면 뒤의 것"""
    one = lambda t: write({"org": "", "reviewee": "", "sections": [sec(t, [{"no": "1-1", "text": "x", "state": "열림"}])]})  # noqa: E731
    assert meta(merge.read(one("1. 운영 개념 검토 의견"), "검토의견서_XYZ-AN-003_20261201.xlsx")) == [("XYZ-AN-003", "", "")]
    assert meta(merge.read(one("1. 가 상세설계서 검토 의견"), "검토의견서_XYZ-DS-003_20261201.xlsx")) == [("XYZ-DS-003", "DS", "")]
    assert meta(merge.read(one("1. 기본설계서 비교 상세설계서 검토 의견"), "x.xlsx")) == [("", "DS", "")]


@needs_form
def test_ds_pair_needs_one_an():
    b = write({"org": "", "reviewee": "", "sections": [
        sec("1. 가 기본설계서 검토 의견", []), sec("2. 나 기본설계서 검토 의견", []), sec("3. 가 상세설계서 검토 의견", [])]})
    r = merge.read(b, "검토의견서_XYZ-AN-001_XYZ-AN-002_XYZ-DS-001_20261201.xlsx")
    assert meta(r) == [("XYZ-AN-001", "AN", "XYZ-AN-001"), ("XYZ-AN-002", "AN", "XYZ-AN-002"), ("XYZ-DS-001", "DS", "")]


@needs_form
def test_saved_in_excel_shape():
    """엑셀에서 열어 저장한 꼴 — 순번이 숫자, 끝에 모양만 있는 빈 행: 값은 글로, 빈 행은 건너뛴다"""
    def edit(wb):
        ws = wb[excel.SHEET]
        ws["A3"].value = 1
        end = ws.max_row
        for r in (end + 1, end + 2):
            ws.cell(r, 1).number_format = "@"
            ws.cell(r, 2).number_format = "@"
    r = merge.read(resave(pair_book(), edit), NAME)
    assert r["sections"][0]["rows"][0]["no"] == "1"
    assert [len(s["rows"]) for s in r["sections"]] == [1, 2]


@needs_form
def test_reviewee_from_header(tmp_path):
    assert merge.read(pair_book(reviewee="피검토 갑"), NAME)["reviewee"] == "피검토 갑"
    assert merge.read(pair_book(), NAME)["reviewee"] == ""
    assert merge.read(pair_book(reviewee="피검토 갑"), NAME, form=tmp_path / "없음.xlsx")["reviewee"] == ""


def test_refuses_non_opinion():
    from openpyxl import Workbook

    def book(title, rows, merged=()):
        wb = Workbook()
        ws = wb.active
        ws.title = title
        for row in rows:
            ws.append(row)
        for m in merged:
            ws.merge_cells(m)
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    with pytest.raises(merge.NotOpinion, match="엑셀 파일"):
        merge.read(b"not a zip", "a.xlsx")
    with pytest.raises(merge.NotOpinion, match="시트"):
        merge.read(book("Sheet", [["순번", "질의"]]), "a.xlsx")
    with pytest.raises(merge.NotOpinion, match="구역 줄"):
        merge.read(book(excel.SHEET, [["순번", "질의"], ["1-1", "글"]]), "a.xlsx")
    with pytest.raises(merge.NotOpinion, match="구역 줄"):
        merge.read(book(excel.SHEET, [["순번", "질의"], ["1-1", "글"], ["1. 가 검토 의견"]], merged=["A3:E3"]), "a.xlsx")


# ---------------------------------------------------------------- 긴 행을 나눈 '번호(이어서)' 행
LONG = "(20261204, 갑)\n머리\n" + "\n".join(f"- 줄 {i}" for i in range(60)) + "\n요청"


def long_book():
    return write({"org": "", "reviewee": "", "sections": [sec("1. 가 상세설계서 검토 의견", [
        {"no": "1-1", "text": LONG, "state": "열림", "answer": "답"}, {"no": "1-2", "text": "둘째", "state": "닫힘"}])]})


@needs_form
def test_read_joins_continued_rows_back_into_one():
    """쓸 때 나눈 행은 읽을 때 앞 행에 붙여 한 행 — 종합이 새 번호를 매기고 다시 쓸 때 필요한 만큼 다시 나눈다"""
    rows = merge.read(long_book(), NAME)["sections"][0]["rows"]
    assert [(x["no"], x["text"], x["answer"], x["state"]) for x in rows] == [("1-1", LONG, "답", "열림"), ("1-2", "둘째", "", "닫힘")]


@needs_form
def test_answer_written_on_a_continued_row_is_kept():
    """받은 기관이 이어서 행에 답을 적었으면 앞 행의 답 뒤에 붙인다 — 버리지 않는다"""
    b = resave(long_book(), lambda wb: wb[excel.SHEET].cell(4, 3, "이어서 쓴 답"))
    rows = merge.read(b, NAME)["sections"][0]["rows"]
    assert rows[0]["answer"] == "답\n이어서 쓴 답" and len(rows) == 2


@needs_form
def test_continued_row_without_its_head_stays_a_row():
    """앞 행이 그 번호가 아니면(사람이 지웠거나 옮김) 붙이지 않는다 — 다른 행 글에 섞이지 않게"""
    b = write({"org": "", "reviewee": "", "sections": [sec("1. 가 상세설계서 검토 의견", [
        {"no": "1-1", "text": "첫째", "state": "열림"}, {"no": "1-9(이어서)", "text": "홀로 남은 줄", "state": "열림"}])]})
    rows = merge.read(b, NAME)["sections"][0]["rows"]
    assert [(x["no"], x["text"]) for x in rows] == [("1-1", "첫째"), ("1-9(이어서)", "홀로 남은 줄")]
