from qmo.hwpx import convert
from qmo.sample import B, L, build_hwpx


def test_reads_headings_with_outline_numbers(pair):
    d = convert(pair[0])
    heads = [(b["number"], b["text"]) for b in d["blocks"] if b["type"] == "heading"]
    assert ("2.1", "요구사항 목록") in heads
    assert ("2.3.1.1", "예약 요청 접수 [ID: RQ-FR-RS-BK-001]") in heads


def test_label_cells_have_background(pair):
    d = convert(pair[0])
    t = next(b for b in d["blocks"] if b["type"] == "table")
    assert t["cells"][0]["text"] == "날짜" and t["cells"][0]["bg"] == "#D9D9D9"


def test_seq_is_unique_and_increasing(pair):
    d = convert(pair[1])
    seqs = [b["seq"] for b in d["blocks"]]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)


def test_text_colors_are_kept_as_pieces(tmp_path):
    run = lambda cp, t: f'<hp:run charPrIDRef="{cp}"><hp:t>{t}</hp:t></hp:run>'   # 2 = 파란 글씨(#0000FF)
    para = '<hp:p paraPrIDRef="0" styleIDRef="0">' + run(2, "  ") + run(0, "앞 ") + run(2, "파란 TBD") + run(0, " ") + run(2, "이어짐  ") + "</hp:p>"
    p = build_hwpx(tmp_path / "색.hwpx", [("raw", para), ("p", "검은 글"), ("t", [[L("항목"), L("값")], ["출처", B("첫 줄\n둘째 줄")]])])
    bs = convert(p)["blocks"]
    assert bs[0]["text"] == "앞 파란 TBD 이어짐"                                      # 앞뒤 공백은 색이 있어도 뗀다
    assert bs[0]["colors"] == [["앞 ", None], ["파란 TBD", "#0000FF"], [" ", None], ["이어짐", "#0000FF"]]
    assert "colors" not in bs[1]                                                      # 검은 글뿐이면 colors 없음
    cells = bs[2]["cells"]
    assert "colors" not in cells[0]
    assert cells[3]["text"] == "첫 줄\n둘째 줄"
    assert cells[3]["colors"] == [["첫 줄", "#0000FF"], ["\n", None], ["둘째 줄", "#0000FF"]]   # 칸 글과 같은 조각(문단 사이 줄바꿈)
