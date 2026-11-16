from qmo.hwpx import convert


def test_reads_headings_with_outline_numbers(pair):
    d = convert(pair[0])
    heads = [(b["number"], b["text"]) for b in d["blocks"] if b["type"] == "heading"]
    assert ("2.1", "요구사항 목록") in heads
    assert ("3.1", "예약 요청 접수 [ID: RQ-FR-RS-BK-001]") in heads


def test_label_cells_have_background(pair):
    d = convert(pair[0])
    t = next(b for b in d["blocks"] if b["type"] == "table")
    assert t["cells"][0]["text"] == "식별자(ID)" and t["cells"][0]["bg"] == "#D9D9D9"


def test_seq_is_unique_and_increasing(pair):
    d = convert(pair[1])
    seqs = [b["seq"] for b in d["blocks"]]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
