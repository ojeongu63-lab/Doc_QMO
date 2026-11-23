"""기본-01~04 — 가짜 기본설계서로 판정을 확인한다(실제 회사 문서는 쓰지 않음)."""
from qmo.checks import run_checks
from qmo.checks.base import form_diff, is_tbd, out_of_order
from qmo.docmap import build_map
from qmo.hwpx import convert
from qmo.sample import L, build_hwpx

RQ = ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-003"]
NAME = {"RQ-FR-RS-BK-001": "예약 요청 접수", "RQ-FR-RS-BK-002": "예약 취소", "RQ-FR-RS-BK-003": "예약 현황 조회"}


def an_doc(tmp_path, *, list_names=None, table_names=None, trace_names=None, trace_rows=None, sources=None,
           trace_sources=None, prio=None, prio_table=True, trace=True, list_order=None, trace_head=None):
    """요구사항 3개짜리 가짜 기본설계서. 위치마다 이름·출처·우선순위를 바꿔 넣을 수 있다."""
    ln = {**NAME, **(list_names or {})}
    tn = {**NAME, **(table_names or {})}
    rn = {**NAME, **(trace_names or {})}
    src = {i: "운영개념기술서 3장" for i in RQ} | (sources or {})
    tsrc = {i: "운영개념기술서 3장" for i in RQ} | (trace_sources or {})
    pr = {i: "상" for i in RQ} | (prio or {})
    els = [("h", 1, "요구사항"), ("h", 2, "요구사항 목록"),
           ("t", [[L("식별자(ID)"), L("요구사항 제목")], *[[i, ln[i]] for i in (list_order or RQ)]])]
    if prio_table:
        els += [("h", 2, "요구사항의 우선순위 및 중요성"),
                ("t", [[L("우선순위"), L("설명")], ["상", "꼭"], ["중", "가능하면"], ["하", "여유 있으면"]])]
    els += [("h", 2, "기능 요구사항 (FR)")]
    for i in RQ:
        els += [("h", 3, f"{NAME[i]} [ID: {i}]"),
                ("t", [[L("요구사항 ID"), i, L("우선순위"), pr[i]], [L("제목"), {"text": tn[i], "cs": 3}],
                       [L("출처"), {"text": src[i], "cs": 3}]])]
    if trace:
        rows = trace_rows or [[tsrc[i], i, rn[i]] for i in RQ]
        head = [L(x) for x in (trace_head or ["출처", "기본설계서 식별자", "식별자 명"])]
        els += [("h", 1, "요구사항 추적성"), ("t", [head, *rows])]
    p = build_hwpx(tmp_path / "가짜_기본설계서.hwpx", els)
    return {r["id"]: r for r in run_checks(build_map(convert(p), p.name)) if r["id"].startswith("기본-")}


def test_all_pass_when_consistent(tmp_path):
    rs = an_doc(tmp_path)
    assert [(k, r["verdict"]) for k, r in rs.items()] == [
        ("기본-01", "적합"), ("기본-02", "적합"), ("기본-03", "적합"), ("기본-04", "적합")]
    assert rs["기본-01"]["summary"].startswith("목록·장절 제목·본문 표·추적성 표 에서")   # 목차 없음 → 참고
    assert rs["기본-01"]["notes"] == ["목차 없음 — 목차는 비교에서 뺌"]


def test_b01_name_mismatch_and_spacing(tmp_path):
    rs = an_doc(tmp_path, table_names={"RQ-FR-RS-BK-001": "예약 요청 받기"},
                trace_names={"RQ-FR-RS-BK-002": "예약취소", "RQ-FR-RS-BK-003": "TBD"})
    r = rs["기본-01"]
    assert r["verdict"] == "부적합"
    f1, f2 = r["findings"]
    assert f1["title"] == "RQ-FR-RS-BK-001 — 본문 표" and f1["message"].startswith("명칭 불일치: 본문 표 '예약 요청 받기' vs 목록·장절 제목·추적성 표")
    assert [p["where"] for p in f1["places"] if p["bad"]] == ["본문 표"] and all(p["loc"] for p in f1["places"])
    assert f2["title"] == "RQ-FR-RS-BK-002 — 추적성 표" and f2["view"] == "형식" and f2["message"].startswith("표기 차이(공백)")
    ev = {x["key"]: x for x in r["evidence"]["rows"]}
    assert ev["RQ-FR-RS-BK-003"]["verdict"] == "같음"                    # TBD 이름은 비교에서 빠진다
    assert ev["RQ-FR-RS-BK-001"]["bad"] == ["본문 표"]


def test_b02_missing_and_order(tmp_path):
    rows = [["운영개념기술서 3장", "RQ-FR-RS-BK-002", NAME["RQ-FR-RS-BK-002"]],
            ["운영개념기술서 3장", "RQ-FR-RS-BK-001", NAME["RQ-FR-RS-BK-001"]]]
    r = an_doc(tmp_path, trace_rows=rows)["기본-02"]
    assert r["verdict"] == "부적합"
    miss = next(f for f in r["findings"] if f["title"] == "RQ-FR-RS-BK-003")
    assert miss["message"].startswith("추적성 표에 없음 — 있는 곳: 목록, 장절 제목, 본문 표")
    assert [p["loc"] for p in miss["places"] if p["bad"]] == [None]          # 없는 자리는 칠할 곳 없음
    order = next(f for f in r["findings"] if "↔" in f["title"])
    assert order["title"] == "목록 ↔ 추적성 표" and "RQ-FR-RS-BK-001" in order["message"]


def test_b03_source(tmp_path):
    merged = [[{"text": "운영개념기술서 4장", "rs": 2}, "RQ-FR-RS-BK-001", NAME["RQ-FR-RS-BK-001"]],
              [None, "RQ-FR-RS-BK-002", NAME["RQ-FR-RS-BK-002"]],
              ["가\n나", "RQ-FR-RS-BK-003", NAME["RQ-FR-RS-BK-003"]]]
    r = an_doc(tmp_path, trace_rows=merged, sources={"RQ-FR-RS-BK-001": "운영개념기술서 4장",
                                                       "RQ-FR-RS-BK-003": "나\n가"})["기본-03"]
    assert r["verdict"] == "부적합"
    assert [f["title"] for f in r["findings"]] == ["RQ-FR-RS-BK-002"]      # 001 같음, 003 줄 차례만 다름 → 같음
    assert r["findings"][0]["message"].endswith("(추적성 표는 출처 칸을 여러 요구사항 줄에 걸쳐 합쳐 적음)")


UPPER = "상위 문서(운영개념기술서, 현황분석서 등) 항목"


def test_b03_reads_upper_doc_column_as_source(tmp_path):
    """추적성 표의 출처 칸 이름이 '출처'가 아니라 '상위문서 … 항목'이어도 출처로 읽어 견준다(11-24)"""
    r = an_doc(tmp_path, trace_head=[UPPER, "기본설계서 식별자", "식별자 명"],
               trace_sources={"RQ-FR-RS-BK-002": "운영개념기술서 9장"})["기본-03"]
    assert r["verdict"] == "부적합" and r["skipped"] == []
    assert [f["title"] for f in r["findings"]] == ["RQ-FR-RS-BK-002"]


def test_b03_prefers_column_named_source(tmp_path):
    """'출처' 칸과 '상위문서 …' 칸이 함께 있으면 '출처' 칸을 쓴다"""
    rows = [["다른 글", "운영개념기술서 3장", i, NAME[i]] for i in RQ]
    r = an_doc(tmp_path, trace_head=[UPPER, "출처", "기본설계서 식별자", "식별자 명"], trace_rows=rows)["기본-03"]
    assert r["verdict"] == "적합"


def test_b04_priority(tmp_path):
    r = an_doc(tmp_path, prio={"RQ-FR-RS-BK-002": "최상", "RQ-FR-RS-BK-003": ""})["기본-04"]
    assert r["verdict"] == "부적합"
    assert [f["title"] for f in r["findings"]] == ["우선순위 '(빈칸)'", "우선순위 '최상'"]
    assert r["summary"] == "정의 상, 중, 하 / 사용 (빈칸) 1, 상 1, 최상 1"


def test_not_performed_without_tables(tmp_path):
    rs = an_doc(tmp_path, prio_table=False, trace=False)
    assert rs["기본-03"]["verdict"] == "미수행" and rs["기본-03"]["skipped"] == ["표 없음: 요구사항 추적성 표"]
    assert rs["기본-04"]["verdict"] == "미수행" and rs["기본-04"]["skipped"] == ["표 없음: 우선순위 정의표"]
    assert "표 없음: 요구사항 추적성 표 — 추적성 표 위치를 뺌" in rs["기본-01"]["skipped"]
    assert rs["기본-01"]["verdict"] == "적합"                                # 남은 위치로 견줌


def test_checks_only_for_basic_design(an, ds, tmp_path):
    common = [f"공통-{n:02d}" for n in range(1, 19)]                          # 공통은 두 문서에 각각
    assert [r["id"] for r in run_checks(an[1])] == ["기본-01", "기본-02", "기본-03", "기본-04", *common]
    # 가짜 견본에는 식별자 형식 표·코드표가 없음 — 공통-07·09 는 미수행, 공통-17(필수 표)은 그 넷을 지적.
    # 공통-14 오탈자는 LLM 버튼으로만 돌아 미수행. 그 밖은 문제 없음
    assert {r["id"]: r["verdict"] for r in run_checks(an[1]) if r["verdict"] != "적합"} == {
        "공통-07": "미수행", "공통-09": "미수행", "공통-14": "미수행", "공통-17": "부적합"}
    assert [r["id"] for r in run_checks(ds[1])] == [*(f"상세-0{n}" for n in range(1, 7)), *common]   # 상세설계서에는 상세·공통 체크만


def test_helpers():
    assert form_diff("예약취소", "예약 취소") and not form_diff("예약  취소", "예약 취소")   # 공백 여러 칸은 한 칸으로 본다
    assert not form_diff("예약\n취소", "예약 취소") and not form_diff("예약\n취소", "예약취소")  # 칸 안 줄바꿈은 표기 차이 아님 and not form_diff("가", "나")
    assert is_tbd(" TBD. ") and is_tbd("추후 작성") and not is_tbd("TBD 아님")
    assert out_of_order(["a", "b", "c", "d"], ["a", "c", "b", "d"]) in (["c"], ["b"])
    assert out_of_order(["a", "b"], ["b", "x"]) == []
