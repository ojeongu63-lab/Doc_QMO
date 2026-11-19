from qmo.docmap import build_map
from qmo.hwpx import convert


def test_basic_kind_and_roles(an):
    _, m = an
    assert m["kind"] == "AN" and m["target"] is True
    assert set(m["tables"]) == {"revision", "priority_def", "item_list", "an_trace"}
    assert [x["role"] for x in m["missing"]] == ["kind_codes", "comp_codes", "class_codes"]     # 견본에는 코드표가 없음


def test_basic_requirement_list_rows(an):
    _, m = an
    rows = m["lists"]["item_list"]
    assert rows[0] == {"row": 2, "group": "기능 요구사항(FR)", "loc": "s0/p14/tbl0/r1c0"}   # 구분행은 칸 자리도(공통-10)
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
    assert set(m["tables"]) == {"revision", "item_list", "ds_components", "ds_sequences", "ds_interfaces",
                                "ds_tables", "ds_appendix"}
    assert m["tables"]["ds_sequences"]["how"].startswith("앞 장절 '시퀀스 설계 목록'의 낱말 '시퀀스 목록'")
    assert m["tables"]["ds_appendix"]["cols"] == {"ds": 0, "ds_name": 1, "rq": 2, "rq_name": 3}
    assert [x["role"] for x in m["missing"]] == ["kind_codes", "comp_codes", "class_codes"]     # 견본에는 코드표가 없음


def test_detail_item_sources(ds):
    _, m = ds
    a = m["items"]["DS-SCD-RS-BK-001"]
    assert a["table_name"] == "예약 요청 수신"
    assert a["source"]["rq_ids"] == ["RQ-FR-RS-BK-001"] and a["source"]["state"] == "있음"
    assert m["items"]["DS-SED-RS-BK-001"]["source"]["state"] == "TBD"
    assert m["summary"]["source_states"] == {"있음": 5, "TBD": 1}


def test_detail_lists(ds):
    _, m = ds
    comp = m["lists"]["ds_components"][0]
    assert comp["rq_ids"] == ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"]
    ap = m["lists"]["ds_appendix"]
    assert [r["rq_ids"] for r in ap][:3] == [["RQ-FR-RS-BK-001"], ["RQ-FR-RS-BK-002"], []]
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


# ---------------------------------------------------------------- 문서 정보
def test_file_title():
    from qmo.ids import file_info
    assert file_info("ABC-DS-010_ISO-8601_날짜_표기_적용_상세설계서_v2.0.hwpx")["title"] == "ISO-8601 날짜 표기 적용"
    assert file_info("ABC-AN-017_ISO-8601 날짜 표기 적용_기본설계서_v1.4.hwpx")["title"] == "ISO-8601 날짜 표기 적용"
    assert file_info("ABC-AN-001_운영개념기술서_v1.3.hwpx")["title"] == "운영개념기술서"


def test_parse_date_and_version():
    from qmo.ids import parse_date, parse_version
    assert parse_date("2026. 09. 18") == parse_date("2026.09.18.") == parse_date("26-9-18") == "2026-09-18"
    assert parse_version("v1.2") == parse_version("v.1.2") == parse_version("1.2") == "1.2"
    assert parse_date("미정") is None and parse_version("초안") is None


def test_cover_values(an, ds):
    _, m = an
    assert m["file"]["title"] == "가상 예약 기능"
    assert m["cover"]["문서번호"]["docno"] == "XYZ-AN-001"
    assert m["cover"]["제정일자"]["date"] == "2025-10-29"
    assert m["cover"]["개정일자"] == {"text": "2026. 09. 18", "loc": m["cover"]["개정일자"]["loc"], "date": "2026-09-18"}
    assert any("표지의 개정일자 → 2026-09-18" == x["text"] for x in m["labels"][m["cover"]["개정일자"]["loc"]])


def test_revision_summary(an, ds):
    _, m = an
    rv = m["revision"]
    assert rv["rows"] == 2
    assert rv["first_date"] == {"row": 2, "text": "2025. 10. 29.", "value": "2025-10-29"}
    assert rv["last_version"] == {"row": 3, "text": "v.1.0", "value": "1.0"}
    assert ds[1]["revision"]["last_version"]["value"] == "0.3"


def _doc(tmp_path, name, elements):
    from qmo.sample import build_hwpx
    p = build_hwpx(tmp_path / name, elements)
    return build_map(convert(p), name)


def test_kind_rules(tmp_path):
    plain = [("p", "문서번호: XYZ-AN-002"), ("h", 1, "개요"), ("p", "분석 내용")]
    a = _doc(tmp_path, "XYZ-AN-002_운영개념기술서_v1.0.hwpx", plain)
    assert a["kind"] is None and a["target"] is False and a["missing"] == []
    assert "검토 대상 아님" in a["kind_how"]
    b = _doc(tmp_path, "XYZ-AN-009_새 기능_기본설계서_v0.1.hwpx", plain)
    assert b["kind"] == "AN" and b["kind_how"] == "파일 이름에 '기본설계서'"
    c = _doc(tmp_path, "이름만.hwpx", [("p", "새 기능 상세 설계서"), ("h", 1, "개요")])
    assert c["kind"] == "DS" and c["kind_how"] == "표지에 '상세설계서'"


def test_link_pairs(an, ds, tmp_path):
    import copy
    from qmo.docmap import link_pairs
    a, d = copy.deepcopy(an[1]), copy.deepcopy(ds[1])
    link_pairs([a, d])
    assert a["pair"]["name"] == d["file"]["name"] and d["pair"]["docno"] == "XYZ-AN-001"
    assert a["pair"]["how"] == "파일 이름의 문서명 '가상 예약 기능'이 같음 · 상세설계서가 인용한 요구사항 2개 중 2개가 기본설계서에 있음"
    d["file"]["title"] = "다른 이름"                     # 문서명이 달라도 인용한 요구사항이 겹치면 짝
    link_pairs([a, d])
    assert a["pair"]["how"] == "상세설계서가 인용한 요구사항 2개 중 2개가 기본설계서에 있음"
    link_pairs([a])                                       # 혼자면 짝 없음
    assert a["pair"] is None


# ---------------------------------------------------------------- 장절 목록
def test_sections_parent_group_appendix(an, ds):
    _, a = an
    sec = {s["number"]: s for s in a["sections"]}
    assert sec["2.3"]["group"] == "FR" and sec["2.3.1.1"]["parent"] == "2.3.1"
    assert not any(s["appendix"] for s in a["sections"])
    it = a["items"]["RQ-FR-RS-BK-001"]
    assert (it["parent"], it["parent_name"]) == ("2.3.1", "기능 요구사항 정의")
    _, d = ds
    it = d["items"]["DS-SCD-RS-BK-001"]
    assert it["parent_name"] == "ReservationController"
    app = [s["number"] for s in d["sections"] if s["appendix"]]
    assert app == [next(s["number"] for s in d["sections"] if s["title"].startswith("부록"))]
    assert next(s for s in d["sections"] if "(TBD)" in s["title"])["group"] is None   # '(TBD)' 는 종류 코드가 아님


def test_kind_sections(an, ds):
    fr = an[1]["kind_sections"]["FR"]
    assert (fr["number"], fr["how"], fr["count"], fr["outside"]) == ("2.3", "제목 끝의 '(FR)'", 3, [])
    scd = ds[1]["kind_sections"]["SCD"]
    assert (scd["number"], scd["name"], scd["how"]) == ("3", "컴포넌트 설계", "그 종류 항목이 든 장 (2개 중 2개)")


def test_kind_sections_outside(tmp_path):
    m = _doc(tmp_path, "XYZ-AN-003_새 기능_기본설계서_v0.1.hwpx", [
        ("h", 1, "요구사항"), ("h", 2, "기능 요구사항 (FR)"), ("h", 3, "가 [ID: RQ-FR-AA-BB-001]"),
        ("h", 2, "통신 요구사항 (CR)"), ("h", 3, "나 [ID: RQ-FR-AA-BB-002]")])
    assert m["kind_sections"]["FR"]["outside"] == ["RQ-FR-AA-BB-002"]
    assert m["kind_sections"]["CR"]["count"] == 0
    m = _doc(tmp_path, "XYZ-DS-003_새 기능_상세설계서_v0.1.hwpx", [
        ("h", 1, "컴포넌트"), ("h", 2, "가 [ID: DS-SCD-AA-BB-001]"), ("h", 2, "나 [ID: DS-SCD-AA-BB-002]"),
        ("h", 1, "시퀀스"), ("h", 2, "다 [ID: DS-SCD-AA-BB-003]")])
    k = m["kind_sections"]["SCD"]
    assert (k["number"], k["how"], k["outside"]) == ("1", "그 종류 항목이 든 장 (3개 중 2개)", ["DS-SCD-AA-BB-003"])


def test_toc(an):
    _, m = an
    toc = m["toc"]
    heads = [s for s in m["sections"]]
    assert len(toc["entries"]) == len(heads) and toc["depth"] == 4
    e = toc["entries"][0]
    assert (e["number"], e["level"], e["title"], e["page"]) == ("1", 1, "개요", 3)
    assert [x["title"] for x in toc["entries"]] == [s["title"] for s in heads]
    assert any("목차 표 — 제목 줄" in x["text"] for x in m["labels"][toc["loc"]])


def test_toc_skips_table_and_figure_lists(tmp_path):
    from qmo.sample import L
    lines = "<제목 차례>\n1. 개요\t3\n1.1. 목적 ........ 4\n<표 차례>\n1. 표 하나\t5"
    m = _doc(tmp_path, "XYZ-AN-004_목차_기본설계서_v0.1.hwpx", [("t", [[L("목 차")], [lines]]), ("h", 1, "개요")])
    assert [(e["number"], e["title"], e["page"]) for e in m["toc"]["entries"]] == [("1", "개요", 3), ("1.1", "목적", 4)]


# ---------------------------------------------------------------- 이외 표
def test_unknown_tables(an):
    _, m = an
    u = [t for t in m["unknown_tables"]]
    assert [(t["section"], t["section_name"], t["header"], t["picture_only"]) for t in u] == [
        ("1.1", "구성", ["모듈명", "역할"], False)]


# ---------------------------------------------------------------- 항목 사전
def test_item_names_by_kind(an, ds):
    items = ds[1]["items"]
    got = {i: (x["table_name"], x["table_name_en"], x["name_how"]) for i, x in items.items()}
    assert got["DS-SCD-RS-BK-001"] == ("예약 요청 수신", None, "'함수명' 칸")
    assert got["DS-SED-RS-BK-001"] == ("예약 요청 흐름", None, "'제목' 칸")
    assert got["DS-SID-RS-BK-001"] == ("예약 연계 인터페이스", None, "'제목' 칸")        # 첫 라벨이 합친 칸이어도
    assert got["DS-SBD-RS-BK-001"] == ("예약", "TB_RESERVATION", "'테이블명 (국문)' 칸")
    assert got["DS-SUD-RS-BK-001"] == ("예약 화면", None, "'화면 명' 칸")               # 첫 칸이 'ID' 여도
    assert an[1]["items"]["RQ-FR-RS-BK-001"]["name_how"] == "'요구사항명' 칸"


def test_item_name_fallback(tmp_path):
    from qmo.sample import L
    m = _doc(tmp_path, "XYZ-DS-009_새 기능_상세설계서_v0.1.hwpx", [
        ("h", 1, "새 항목 [ID: DS-SXX-AA-BB-001]"),
        ("t", [[{"text": "이름표", "label": True, "cs": 2}, "새 이름", L("ID"), "DS-SXX-AA-BB-001"], [L("출처"), "TBD"]])])
    it = m["items"]["DS-SXX-AA-BB-001"]
    assert (it["table_name"], it["name_how"]) == ("새 이름", "첫 라벨 옆 칸")


def test_cell_tables_in_fields(an):
    f = an[1]["items"]["RQ-FR-RS-BK-001"]["fields"]["입력"]
    assert f["text"] == "1. 예약 요청 데이터" and f["tables"] == [[["구분", "내용", "자료형"], ["날짜", "date", "DATE"]]]
    f = an[1]["items"]["RQ-FR-RS-BK-002"]["fields"]["출력"]
    assert f["text"] == "" and f["tables"] == [[["구분", "내용", "자료형"], ["취소 결과", "result", "BOOLEAN"]]]
    assert "tables" not in an[1]["items"]["RQ-FR-RS-BK-001"]["fields"]["출력"]
    assert any("(+칸 안 표 1개)" in x["text"] for x in an[1]["labels"][f["loc"]])


def test_extra_rows_kept(ds):
    items = ds[1]["items"]
    rows = lambda i: [(e["r"], e["cells"]) for e in items[i]["extra_rows"]]
    assert rows("DS-SCD-RS-BK-001") == [(2, ["매개변수", "선언", "설명"]),
                                        (3, ["매개변수", "request: ReservationRequest", "예약 요청 정보"])]
    assert rows("DS-SED-RS-BK-001") == [(2, ["설명"]), (3, ["1. 사용자가 예약을 요청한다. 2. 예약 관리가 저장소에 저장한다."])]
    assert [r for r, _ in rows("DS-SID-RS-BK-001")] == [2, 3, 4]
    assert [r for r, _ in rows("DS-SBD-RS-BK-001")] == [2, 3, 4]
    assert rows("DS-SUD-RS-BK-001")[0] == (2, ["번호", "기능명", "기능설명"])
    assert items["DS-SCD-RS-BK-002"]["extra_rows"] == []                       # 단순한 표는 남는 줄이 없다
    assert ds[1]["summary"]["items_extra_rows"] == 2 + 2 + 3 + 3 + 2


def test_other_cite_tables_rows(tmp_path):
    """'관련 요구사항' 칸이 있는 그 밖의 표(화면 목록 등)는 행마다 요구사항을 읽어 지도에 담고, 인용으로도 센다"""
    from qmo.sample import L
    from qmo.docmap.build import cited_rq
    m = _doc(tmp_path, "가상_상세설계서.hwpx", [
        ("h", 1, "화면 목록"),
        ("t", [[L("화면 ID"), L("관련 요구사항")],
               ["SCR-01", "RQ-FR-RS-BK-001, RQ-FR-RS-BK-002"], ["SCR-02", "TBD"], ["SCR-03", ""]]),
    ])
    o = m["other_tables"][0]
    assert o["name"] == "화면 목록" and o["section"] == "1"
    assert [r["row"] for r in o["rows"]] == [2, 3, 4]
    assert [r["rq_ids"] for r in o["rows"]] == [["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"], [], []]
    assert [r["rq_tbd"] for r in o["rows"]] == [False, True, False]
    assert {"RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"} <= cited_rq(m)
    assert m["labels"][o["loc"] + "/r1c1"] == [
        {"text": "화면 목록 2행 · 요구사항 → 요구사항 RQ-FR-RS-BK-001, RQ-FR-RS-BK-002", "cat": "cite"}]
    assert m["labels"][o["loc"] + "/r2c1"][0]["text"].endswith("→ TBD")


def test_cite_cells_point_upward(an, ds):
    """'인용(cite)' 이름표는 위 문서를 가리키는 칸에만 — 기본설계서 추적성 표는 '출처' 칸, 상세설계서 목록은 '관련 요구사항' 칸.
    기본설계서 추적성 표의 '식별자' 칸은 자기 요구사항 ID 라 보통 목록 칸."""
    def cats(m, role, key, r=1):
        t = m["tables"][role]
        return [x["cat"] for x in m["labels"][f"{t['loc']}/r{r}c{t['cols'][key]}"]]
    _, a = an
    _, d = ds
    assert cats(a, "an_trace", "source") == ["cite"]
    assert cats(a, "an_trace", "rq") == ["list"]
    for role in ("ds_components", "ds_sequences", "ds_interfaces", "ds_tables", "ds_appendix"):
        assert cats(d, role, "rq") == ["cite"], role
    assert cats(d, "ds_appendix", "ds") == ["list"]


def test_merged_cell_labelled_once(tmp_path):
    """여러 줄을 합친 칸은 값은 줄마다 그대로 담고, 이름표는 'a~b행' 한 줄로 한 번만 붙인다"""
    from qmo.sample import L
    m = _doc(tmp_path, "가상_상세설계서.hwpx", [
        ("h", 1, "컴포넌트 목록"),
        ("t", [[L("컴포넌트 명"), L("함수 목록"), L("관련 요구사항")],
               [{"text": "Planning", "rs": 3}, "checkA()", {"text": "RQ-FR-RS-BK-001, RQ-FR-RS-BK-002", "rs": 3}],
               [None, "checkB()", None],
               [None, "checkC()", None],
               ["Other", "run()", "RQ-FR-RS-BK-003"]]),
    ])
    rows = m["lists"]["ds_components"]
    assert [(r["row"], r["name"], r["rq_ids"]) for r in rows] == [
        (2, "Planning", ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"]), (3, "Planning", ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"]),
        (4, "Planning", ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002"]), (5, "Other", ["RQ-FR-RS-BK-003"])]
    t = m["tables"]["ds_components"]["loc"]
    assert m["labels"][t + "/r1c2"] == [
        {"text": "컴포넌트 목록 2~4행 · 요구사항 → 요구사항 RQ-FR-RS-BK-001, RQ-FR-RS-BK-002", "cat": "cite"}]
    assert m["labels"][t + "/r1c0"] == [{"text": "컴포넌트 목록 2~4행 · 이름", "cat": "list"}]
    assert m["labels"][t + "/r2c1"] == [{"text": "컴포넌트 목록 3행 · 함수", "cat": "list"}]
    assert m["labels"][t + "/r4c2"][0]["text"] == "컴포넌트 목록 5행 · 요구사항 → 요구사항 RQ-FR-RS-BK-003"


def test_unread_columns_skip_or_unknown(tmp_path):
    """역할 표에서 읽지 않는 칸: 설정의 '안 쓰는 칸'(skip)은 회색, 그 밖의 모르는 칸은 경고(확인 필요)"""
    from qmo.sample import L
    m = _doc(tmp_path, "가상_상세설계서.hwpx", [
        ("h", 1, "컴포넌트 목록"),
        ("t", [[L("컴포넌트 명"), L("설명"), L("함수 목록"), L("관련 요구사항"), L("담당 부서")],
               ["Planning", "계획 기능", "checkA()", "RQ-FR-RS-BK-001", "개발1팀"],
               ["Other", "", "run()", "RQ-FR-RS-BK-003", ""]]),
    ])
    t = m["tables"]["ds_components"]
    assert t["skip_cols"] == [{"c": 1, "header": "설명"}]
    assert t["unknown_cols"] == [{"c": 4, "header": "담당 부서"}]
    lab = lambda r, c: m["labels"].get(f"{t['loc']}/r{r}c{c}", [])
    assert lab(0, 1) == [{"text": "컴포넌트 목록의 '설명' 칸 머리글 — 검토에 쓰지 않아 읽지 않음", "cat": "skip"}]
    assert lab(1, 1) == [{"text": "컴포넌트 목록 2행 · '설명' — 검토에 쓰지 않아 읽지 않음", "cat": "skip"}]
    assert lab(2, 1) == []                                                    # 빈 칸에는 붙이지 않는다
    assert lab(0, 4) == [{"text": "컴포넌트 목록의 '담당 부서' 칸 머리글 — 모르는 칸: 읽지 않음, 확인 필요", "cat": "warn"}]
    assert lab(1, 4) == [{"text": "컴포넌트 목록 2행 · '담당 부서' — 모르는 칸: 읽지 않음, 확인 필요", "cat": "warn"}]
