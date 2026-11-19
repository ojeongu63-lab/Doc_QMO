"""공통-01~04 — 가짜 기본설계서로 판정을 확인한다(실제 회사 문서는 쓰지 않음)."""
from qmo.checks import run_checks
from qmo.docmap import build_map
from qmo.hwpx import convert
from qmo.sample import L, build_hwpx

RQ = ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-004"]       # 003 이 빠짐 → 결번


def doc(tmp_path, name="ABC-AN-100_가짜_기본설계서_v1.2.hwpx", docno="ABC-AN-100", made="2025.01.02.", revised="2025.03.04.",
        rev=(("2025.01.02.", "v1.0"), ("2025.03.04.", "v1.2")), list_ids=RQ, refs=("[01] 첫 참고", "[02] 둘째 참고"), skip_level=False):
    els = [("p", f"문서번호: {docno}"), ("p", f"제정일자: {made}"), ("p", f"개정일자: {revised}"),
           ("t", [[L("날짜"), L("버전"), L("내용")], *[[d, v, "-"] for d, v in rev]]),
           ("h", 1, "개요"), *[("p", x) for x in refs],
           ("h", 1, "요구사항 목록"), ("t", [[L("요구사항 ID"), L("요구사항명")], *[[i, f"이름 {i[-3:]}"] for i in list_ids]]),
           ("h", 1, "기능 요구사항 (FR)")]
    if skip_level:
        els += [("h", 3, "두 단계 깊은 장절")]
    for i in RQ:
        els += [("h", 2, f"이름 {i[-3:]} [ID: {i}]"), ("t", [[L("요구사항 ID"), i], [L("제목"), f"이름 {i[-3:]}"], [L("출처"), "운영개념기술서"]])]
    p = build_hwpx(tmp_path / name, els)
    return {r["id"]: r for r in run_checks(build_map(convert(p), p.name)) if r["id"].startswith("공통-")}


def test_c01_to_c03_pass_and_c04_finds_gap(tmp_path):
    rs = doc(tmp_path)
    assert [(k, r["verdict"]) for k, r in rs.items()] == [("공통-01", "적합"), ("공통-02", "적합"), ("공통-03", "적합"), ("공통-04", "부적합")]
    f = rs["공통-04"]["findings"]
    assert [(x["title"], x["message"]) for x in f] == [("RQ-FR-RS-BK-…", "일련번호 결번: 003 (001~004 가운데 1개)")]
    assert [p["text"] for p in f[0]["places"]] == ["RQ-FR-RS-BK-002", "RQ-FR-RS-BK-004"]       # 결번 양옆을 칠함


def test_c01_c02_c03_mismatch(tmp_path):
    rs = doc(tmp_path, docno="ABC-AN-101", made="2025.01.03.", rev=(("2025.01.02.", "v1.0"), ("2025.03.04.", "v1.1")))
    assert rs["공통-01"]["verdict"] == "부적합" and rs["공통-01"]["findings"][0]["message"] == "파일 이름 ABC-AN-100 vs 표지 ABC-AN-101"
    assert rs["공통-01"]["findings"][0]["places"][0]["loc"] is None                         # 파일 이름은 문서 밖
    assert rs["공통-02"]["findings"][0]["message"] == "파일 이름 v1.2 vs 개정이력 최신 v1.1"
    assert [x["title"] for x in rs["공통-03"]["findings"]] == ["표지 제정일자"]


def test_c04_list_order_level_skip_and_refs(tmp_path):
    rs = doc(tmp_path, list_ids=["RQ-FR-RS-BK-002", "RQ-FR-RS-BK-001", "RQ-FR-RS-BK-004"], refs=("[01] 첫", "[03] 셋째"), skip_level=True)
    msgs = [x["message"] for x in rs["공통-04"]["findings"]]
    assert "목록 차례 이상 1곳: RQ-FR-RS-BK-002 다음에 RQ-FR-RS-BK-001" in msgs
    assert "장절 단계 건너뜀: 1단계 다음에 3단계" in msgs
    assert "참고문헌 번호가 [01]부터 이어지지 않음: [01], [03]" in msgs


def test_c02_c03_not_performed_without_revision(tmp_path):
    p = build_hwpx(tmp_path / "ABC-AN-100_가짜_v1.0.hwpx", [("p", "문서번호: ABC-AN-100"), ("h", 1, "개요"),
                                                             ("h", 2, "이름 [ID: RQ-FR-RS-BK-001]")])
    rs = {r["id"]: r for r in run_checks(build_map(convert(p), p.name))}
    assert rs["공통-02"]["verdict"] == "미수행" and rs["공통-02"]["skipped"] == ["표 없음: 개정이력"]
    assert rs["공통-03"]["verdict"] == "미수행"
