"""공통-01~09, 18 — 가짜 기본설계서로 판정을 확인한다(실제 회사 문서는 쓰지 않음)."""
from qmo.checks import run_checks
from qmo.docmap import build_map
from qmo.hwpx import convert
from qmo.sample import B, L, _p, build_hwpx

RQ = ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-004"]       # 003 이 빠짐 → 결번


def id_rules(fmt="RQ-종류코드-구성코드-분류코드-일련번호(3자리)", kinds=("FR",)):
    """식별자 부여규칙 — 식별자 형식 표와 코드표 셋"""
    return [("h", 2, "요구사항 식별자 부여규칙"), ("t", [[L("식별자 형식"), fmt], [L("식별자 사례"), "RQ-FR-RS-BK-001"]]),
            ("h", 3, "식별자 부여 시 종류코드"), ("t", [[L("종류구분"), L("코드"), L("영문명")], *[["기능", k, "Function"] for k in kinds]]),
            ("h", 3, "식별자 부여 시 구성코드"), ("t", [[L("구성"), L("코드"), L("영문명")], ["예약", "RS", "Reservation"]]),
            ("h", 3, "식별자 부여 시 분류코드"), ("t", [[L("분류명"), L("코드"), L("영문명")], ["예약", "BK", "Booking"]])]


def doc(tmp_path, name="ABC-AN-100_가짜_기본설계서_v1.2.hwpx", docno="ABC-AN-100", made="2025.01.02.", revised="2025.03.04.",
        rev=(("2025.01.02.", "v1.0"), ("2025.03.04.", "v1.2")), list_ids=RQ, refs=("[01] 첫 참고", "[02] 둘째 참고"), skip_level=False,
        rules=(), body=(), titles=None):
    els = [("p", f"문서번호: {docno}"), ("p", f"제정일자: {made}"), ("p", f"개정일자: {revised}"),
           ("t", [[L("날짜"), L("버전"), L("내용")], *[[d, v, "-"] for d, v in rev]]),
           ("h", 1, "개요"), *[("p", x) for x in refs], *rules, *body,
           ("h", 1, "요구사항 목록"), ("t", [[L("요구사항 ID"), L("요구사항명")], *[[i, f"이름 {i[-3:]}"] for i in list_ids]]),
           ("h", 1, "기능 요구사항 (FR)")]
    if skip_level:
        els += [("h", 3, "두 단계 깊은 장절")]
    for i in RQ:
        els += [("h", 2, (titles or {}).get(i, f"이름 {i[-3:]} [ID: {i}]")), ("t", [[L("요구사항 ID"), i], [L("제목"), f"이름 {i[-3:]}"], [L("출처"), "운영개념기술서"]])]
    p = build_hwpx(tmp_path / name, els)
    return {r["id"]: r for r in run_checks(build_map(convert(p), p.name)) if r["id"].startswith("공통-")}


def test_c01_to_c03_pass_and_c04_finds_gap(tmp_path):
    rs = doc(tmp_path)
    assert [(k, r["verdict"]) for k, r in rs.items()][:4] == [("공통-01", "적합"), ("공통-02", "적합"), ("공통-03", "적합"), ("공통-04", "부적합")]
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


def test_c05_duplicate_ids(tmp_path):
    rs = doc(tmp_path, list_ids=["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-004"],
             titles={"RQ-FR-RS-BK-004": "이름 004 [ID: RQ-FR-RS-BK-002]"})
    msgs = [x["message"] for x in rs["공통-05"]["findings"]]
    assert msgs == ["요구사항 목록에 RQ-FR-RS-BK-001 가 2번", "장절 제목에 RQ-FR-RS-BK-002 가 2번"]


def test_c06_tbd_and_template_marks_by_section(tmp_path):
    rs = doc(tmp_path, body=[("h", 2, "데이터 (TBD)"), ("p", "제출시 삭제 — 여기에 작성"),
                             ("t", [[L("필드"), L("값")], ["입력", "TBD"], ["출력", "미정"]])])
    f = rs["공통-06"]["findings"]
    assert [(x["title"], x["message"]) for x in f] == [("1.1 데이터 (TBD)", "미작성 4곳(TBD 3, 양식 그대로 1) — 장절 제목, 입력, 출력, 양식 안내 글")]


def test_c07_c09_with_id_rules(tmp_path):
    rs = doc(tmp_path, rules=id_rules(), body=[("p", "참고: xRQ-FR-RS-BK-001, RQ-FR-RS-BK-01, 문서번호 ABC-DS-006")])
    assert rs["공통-07"]["summary"].startswith("형식 'RQ-종류코드-구성코드-분류코드-일련번호(3자리)' → RQ-[A-Z]{2}-[A-Z]{2}-[A-Z]{2}-[0-9]{3}")
    assert [(x["title"], x["message"]) for x in rs["공통-07"]["findings"]] == [
        ("RQ-FR-RS-BK-01", "형식과 다름"), ("xRQ-FR-RS-BK-001", "식별자 앞에 글자가 붙음")]       # 문서번호 ABC-DS-006 은 식별자로 보지 않음
    assert rs["공통-09"]["verdict"] == "적합"
    rs = doc(tmp_path, rules=id_rules(kinds=("NR",)))
    assert rs["공통-09"]["findings"][0]["message"].startswith("종류코드표에 없는 코드를 씀: FR — 그 코드를 쓴 식별자 3개")
    assert rs["공통-09"]["notes"] == ["종류코드: 정의됐으나 이 문서에서 안 쓰는 코드 NR"]


def test_c07_c09_not_performed_without_tables(tmp_path):
    rs = doc(tmp_path)
    assert rs["공통-07"]["verdict"] == "미수행" and rs["공통-07"]["skipped"] == ["표 없음: 식별자 형식 표"]
    assert rs["공통-09"]["verdict"] == "미수행" and len(rs["공통-09"]["skipped"]) == 3


def test_c08_title_forms():
    from qmo.checks.common import read_id_title
    assert read_id_title("예약 [ID: RQ-FR-RS-BK-001]")["diffs"] == []
    assert read_id_title("예약[ID: RQ-FR-RS-BK-001]")["diffs"] == ["'[' 앞 띄어쓰기 없음"]
    assert read_id_title("예약 [RQ-FR-RS-BK-001]")["diffs"] == ["'ID:' 없음"]
    assert read_id_title("예약 [ID :RQ-FR-RS-BK-001 ]")["diffs"] == ["'ID :' 꼴(쌍점 앞 띄어쓰기)", "'ID:' 뒤 띄어쓰기 없음", "대괄호 안쪽 띄어쓰기"]
    assert read_id_title("예약 [ID: RQ-FR-RS-BK-001] 끝")["ok"] is False
    assert read_id_title("요구사항 개요") is None


def test_c18_blue_text_and_c06_blue_only_table(tmp_path):
    assert doc(tmp_path)["공통-18"]["verdict"] == "적합"
    rs = doc(tmp_path, body=[("h", 2, "데이터"),
                             ("t", [[L("필드"), L("값")], ["입력", B("TBD")], ["출력", B("2026. 05. 15. 출처 보완")]]),
                             ("raw", _p("작성 예시: 여기에", blue=True)),
                             ("h", 2, "테이블"),
                             ("t", [[L("테이블"), L("설명")], [B("TB_VESSELS"), B("선박 기본정보")], [B("TB_PORTS"), "TBD"]]),
                             ("h", 2, "안 채운 표"),
                             ("t", [[L("항목"), L("값")], [{"text": "출처", "label": True, "blue": True}, B("TBD")], ["", B("(TBD)")]])])
    r = rs["공통-18"]
    assert r["verdict"] == "부적합" and r["summary"] == "파란 글씨 7곳(TBD 3, 양식 안내 글 1, 양식 예시 표 1, 그 밖 2) — 장절 3개"
    f = r["findings"]
    assert [(x["title"], x["message"]) for x in f] == [("1.1 데이터", "파란 글씨 3곳(TBD 1, 양식 안내 글 1, 그 밖 1)"),
                                                       ("1.2 테이블", "파란 글씨 1곳(양식 예시 표 1)"),
                                                       ("1.3 안 채운 표", "파란 글씨 3곳(TBD 2, 그 밖 1)")]
    assert [(p["where"], p["text"]) for p in f[0]["places"]] == [("입력 · TBD", "TBD"), ("출력 · 그 밖", "2026. 05. 15. 출처 보완"),
                                                                 ("본문 · 양식 안내 글", "작성 예시: 여기에")]
    assert [(p["where"], p["text"]) for p in f[1]["places"]] == [("표 전체 · 양식 예시 표", "TB_VESSELS 선박 기본정보 TB_PORTS")]  # 표 하나로 셈
    # 파란 글씨가 TBD 뿐인 표는 예시가 아니라 안 채운 칸 — 칸마다 TBD. 파란 라벨 칸은 '라벨 칸'
    assert [(p["where"], p["text"]) for p in f[2]["places"]] == [("라벨 칸 · 그 밖", "출처"), ("출처 · TBD", "TBD"), ("표 · TBD", "(TBD)")]  # 행 첫 칸이 비면 '표'
    # 공통-06: 본문 칸이 파란 글씨(와 TBD)뿐인 표는 '양식 그대로'. 첫 표는 검은 글('입력'·'출력')이 있어 아님
    assert [(x["title"], x["message"]) for x in rs["공통-06"]["findings"]] == [
        ("1.1 데이터", "미작성 2곳(TBD 1, 양식 그대로 1) — 입력, 양식 안내 글"),
        ("1.2 테이블", "미작성 2곳(TBD 1, 양식 그대로 1) — TB_PORTS, 양식 예시 표"),
        ("1.3 안 채운 표", "TBD 2곳 — 출처, 표")]
