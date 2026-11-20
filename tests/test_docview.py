"""문서 보기(agent/docview.py) — 에이전트 도구·대조·의견서 틀 줄이 함께 쓰는 읽기·찾기"""
from qmo.agent import docview
from qmo.agent.docview import DocView


def test_outline_and_section_label(ds):
    v = DocView(ds[0]["blocks"], ds[1])
    assert "4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]" in v.outline()
    assert v.section_label("s0/p24/tbl0/r4c1") == "4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]"
    assert v.section_label("s0/p31") == "6.1 데이터 모델링(TBD)"          # 제목 문단 자신
    assert v.section_label("s0/p0") == ""                                 # 첫 장절 앞
    assert v.section_label(None) == "" and v.section_label("s9/p99") == ""
    assert (v.kind, v.docno, v.title) == ("DS", "XYZ-DS-001", "가상 예약 기능")
    assert v.file.endswith(".hwpx")


def test_read_cell_gives_row(ds):
    v = DocView(ds[0]["blocks"], ds[1])
    r = v.read("s0/p24/tbl0/r4c1")
    assert "출처" in r and "TBD" in r and "제목" in r                    # 이 행 + 0행(머리)
    assert v.text_at("s0/p24/tbl0/r4c1") == "TBD"
    assert v.text_at("s0/p31") == v.read("s0/p31") and "데이터 모델링" in v.read("s0/p31")
    assert v.read("s9/p99") is None and v.text_at("s9/p99") is None
    assert "출처" in v.read("s0/p24/tbl0")                                 # 표 전체(앞 몇 행)


def test_find_id_and_search(an):
    v = DocView(an[0]["blocks"], an[1])
    hits = v.find_id("RQ-FR-RS-BK-003")
    assert hits and all("RQ-FR-RS-BK-003" in h["excerpt"].replace(" ", "") for h in hits)
    assert all(h["loc"] and "section" in h for h in hits)
    assert v.find_id("RQ - FR-RS-BK-003")                                 # 공백 차이 허용
    assert v.find_id("RQ-FR-RS-BK-999") == []
    top = v.search("예약 현황", 5)
    assert top and top[0]["score"] >= top[-1]["score"] and len(top) <= 5
    assert "예약" in top[0]["excerpt"]


def test_has_ignores_spaces(ds):
    v = DocView(ds[0]["blocks"], ds[1])
    assert v.has("예약요청 흐름") and v.has("TBD") and not v.has("없는 글자 묶음") and not v.has("")


def test_load_caches_by_mtime(pair):
    a = docview.load(pair[1])
    assert a is docview.load(pair[1]) and a.kind == "DS"
