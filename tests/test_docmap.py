from qmo.docmap import build_map
from qmo.hwpx import convert


def test_basic_kind_and_roles(an):
    _, m = an
    assert m["kind"] == "AN"
    assert set(m["tables"]) == {"item_list", "an_trace"}
    assert m["missing"] == []


def test_basic_requirement_list_rows(an):
    _, m = an
    rows = m["lists"]["item_list"]
    assert rows[0] == {"row": 2, "group": "기능 요구사항(FR)"}
    assert [r["id"] for r in rows[1:]] == ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-003"]


def test_basic_items(an):
    _, m = an
    it = m["items"]["RQ-FR-RS-BK-002"]
    assert it["name"] == "예약 취소" and it["table_name"] == "예약 취소"
    assert it["fields"]["우선순위"]["text"] == "상"
    assert it["source"]["state"] == "있음" and it["source"]["rq_ids"] == []


def test_basic_trace_table(an):
    _, m = an
    rows = m["lists"]["an_trace"]
    assert [r["rq_ids"] for r in rows] == [["RQ-FR-RS-BK-001"], ["RQ-FR-RS-BK-002"], ["RQ-FR-RS-BK-003"]]
    assert rows[0]["source"] == "운영개념기술서 3장" and rows[0]["rq_name"] == "예약 요청 접수"


def test_detail_kind_roles_and_missing(ds):
    _, m = ds
    assert m["kind"] == "DS"
    assert set(m["tables"]) == {"item_list", "ds_components", "ds_sequences", "ds_appendix"}
    assert m["tables"]["ds_sequences"]["how"].startswith("앞 장절 '시퀀스 설계 목록'의 낱말 '시퀀스 목록'")
    assert m["tables"]["ds_appendix"]["cols"] == {"ds": 0, "rq": 2, "rq_name": 3}
    missing = {x["role"]: x["optional"] for x in m["missing"]}
    assert missing == {"ds_interfaces": False, "ds_tables": True}


def test_detail_item_sources(ds):
    _, m = ds
    a = m["items"]["DS-SCD-RS-BK-001"]
    assert a["table_name"] == "예약 요청 수신"
    assert a["source"]["rq_ids"] == ["RQ-FR-RS-BK-001"] and a["source"]["state"] == "있음"
    assert m["items"]["DS-SED-RS-BK-001"]["source"]["state"] == "TBD"
    assert m["summary"]["source_states"] == {"있음": 2, "TBD": 1}


def test_detail_lists(ds):
    _, m = ds
    comp = m["lists"]["ds_components"][0]
    assert comp["rq_ids"] == ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"]
    ap = m["lists"]["ds_appendix"]
    assert [r["rq_ids"] for r in ap] == [["RQ-FR-RS-BK-001"], ["RQ-FR-RS-BK-002"], []]
    assert ap[2]["rq_tbd"] is True
    assert m["lists"]["ds_sequences"][0]["rq_tbd"] is True


def test_labels_point_at_cells(ds):
    _, m = ds
    src = m["items"]["DS-SCD-RS-BK-001"]["source"]["loc"]
    assert any("DS-SCD-RS-BK-001 의 출처" in x["text"] for x in m["labels"][src])
    t = m["tables"]["ds_appendix"]["loc"]
    assert m["labels"][t][0]["text"] == "표 역할: 부록 A"


def test_unknown_kind_does_not_crash(tmp_path):
    from qmo.sample import build_hwpx
    p = build_hwpx(tmp_path / "아무문서.hwpx", [("h", 1, "개요"), ("t", [["가", "나"], ["다", "라"]])])
    m = build_map(convert(p), "아무문서.hwpx")
    assert m["kind"] is None and m["tables"] == {}
    assert any(x["text"] == "알아본 역할 없음" for v in m["labels"].values() for x in v)


def test_section_words_allow_words_in_between():
    from qmo.docmap.build import words_hit
    assert words_hit("시퀀스 목록", "시퀀스설계목록") and words_hit("시퀀스 목록", "시퀀스목록")
    assert not words_hit("시퀀스 목록", "목록시퀀스") and not words_hit("상세설계 목록", "시퀀스설계목록")
    assert words_hit("부록 A", "부록A.요구사항추적성")
