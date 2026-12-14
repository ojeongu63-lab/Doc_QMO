"""공통-01~13, 15~18 — 가짜 기본설계서로 판정을 확인한다(실제 회사 문서는 쓰지 않음)."""
from qmo.checks import run_checks
from qmo.checks.base import cut, place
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
                             ("t", [[L("테이블"), L("설명")], [B("TB_MEMBERS"), B("회원 기본정보")], [B("TB_STORES"), "TBD"]]),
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
    assert [(p["where"], p["text"]) for p in f[1]["places"]] == [("표 전체 · 양식 예시 표", "TB_MEMBERS 회원 기본정보 TB_STORES")]  # 표 하나로 셈
    # 파란 글씨가 TBD 뿐인 표는 예시가 아니라 안 채운 칸 — 칸마다 TBD. 파란 라벨 칸은 '라벨 칸'
    assert [(p["where"], p["text"]) for p in f[2]["places"]] == [("라벨 칸 · 그 밖", "출처"), ("출처 · TBD", "TBD"), ("표 · TBD", "(TBD)")]  # 행 첫 칸이 비면 '표'
    # 공통-06: 본문 칸이 파란 글씨(와 TBD)뿐인 표는 '양식 그대로'. 첫 표는 검은 글('입력'·'출력')이 있어 아님
    assert [(x["title"], x["message"]) for x in rs["공통-06"]["findings"]] == [
        ("1.1 데이터", "미작성 2곳(TBD 1, 양식 그대로 1) — 입력, 양식 안내 글"),
        ("1.2 테이블", "미작성 2곳(TBD 1, 양식 그대로 1) — TB_STORES, 양식 예시 표"),
        ("1.3 안 채운 표", "TBD 2곳 — 출처, 표")]


def run(tmp_path, els, name="ABC-AN-100_가짜_기본설계서_v1.0.hwpx"):
    p = build_hwpx(tmp_path / name, els)
    return {r["id"]: r for r in run_checks(build_map(convert(p), p.name)) if r["id"].startswith("공통-")}


def test_c10_group_rows_and_item_places(tmp_path):
    rs = run(tmp_path, [
        ("h", 1, "개요"), ("h", 1, "요구사항 목록"),
        ("t", [[L("요구사항 ID"), L("요구사항명")], [{"text": "기능 요구사항 (FR)", "cs": 2}], ["RQ-FR-RS-BK-001", "가"], ["RQ-FR-RS-BK-003", "다"],
               [{"text": "성능 요구사항 (PR)", "cs": 2}], ["RQ-PR-RS-BK-001", "라"], ["RQ-PR-RS-BK-002", "마"],
               [{"text": "통신 요구사항 (CR)", "cs": 2}]]),
        ("h", 1, "기능 요구사항 (FR)"), ("h", 2, "가 [ID: RQ-FR-RS-BK-001]"), ("h", 2, "라 [ID: RQ-PR-RS-BK-001]"),   # PR 항목이 FR 장 아래
        ("h", 1, "성능 기준 (PR)"), ("h", 2, "마 [ID: RQ-PR-RS-BK-002]"),                                        # 구분행과 제목이 다름
        ("h", 1, "다 [ID: RQ-FR-RS-BK-003]")])                                                                  # FR 장 밖, 묶음 단계
    r = rs["공통-10"]
    assert r["verdict"] == "부적합"
    assert r["summary"] == "구분행 3개(같음 1, 제목 불일치 1, 장 없음 1) · 항목 4개 가운데 맞는 칸을 벗어난 것 2개"
    assert [(x["title"], x["message"]) for x in r["findings"]] == [
        ("목록 구분행 '성능 요구사항 (PR)'", "제목 불일치 — 본문 '4 성능 기준 (PR)'"),
        ("목록 구분행 '통신 요구사항 (CR)'", "대응하는 장이 없음"),
        ("RQ-PR-RS-BK-001", "맞는 칸: '3 기능 요구사항 (FR)' 아래에 PR 항목; PR 항목이 '4 성능 기준 (PR)' 밖에 있음"),
        ("RQ-FR-RS-BK-003", "맞는 칸: FR 항목이 '3 기능 요구사항 (FR)' 밖에 있음; 항목 제목이 묶음 단계(1단계)에 있음 — 이 종류는 보통 2단계")]
    assert r["findings"][1]["places"][0]["loc"]                                          # 구분행 칸 자리를 칠한다
    assert run(tmp_path, [("h", 1, "개요"), ("h", 2, "가 [ID: RQ-FR-RS-BK-001]")])["공통-10"]["verdict"] == "미수행"   # 목록 표 없음


TOC = "<제목 차례>\n1. 개요\t3\n1.1. 목 적\t3\n1.3. 범위\t4\n2. 요구사항\t3\n3. 없는 장\t5"


def test_c11_c12_toc_against_body(tmp_path):
    body = [("h", 1, "개요"), ("h", 2, "목적"), ("h", 2, "범위"), ("h", 1, "요구사항"), ("h", 3, "깊은 장절 [ID: RQ-FR-RS-BK-001]")]
    rs = run(tmp_path, [("t", [[""], [L("목     차")], [TOC]]), *body])
    r11, r12 = rs["공통-11"], rs["공통-12"]
    assert r11["summary"] == "목차 5줄(깊이 2단계) — 본문에 없음 1, 표기 차이 1"
    assert [(x["title"], x["message"], x["view"]) for x in r11["findings"]] == [
        ("목차 '1.1 목 적'", "표기 차이 — 본문 '목적'", "형식"), ("목차 '3 없는 장'", "본문에 같은 제목의 장절이 없음", "구조")]
    assert r12["summary"] == "장절 단계 건너뜀 1곳 · 목차 번호 어긋남 1묶음 · 쪽 번호 줄어듦 1곳"
    assert [(x["title"], x["message"]) for x in r12["findings"]] == [
        ("2.0.1 깊은 장절 [ID: RQ-FR-RS-BK-001]", "장절 단계 건너뜀: 1단계 다음에 3단계"),
        ("목차 '1.3 범위'", "목차 번호와 본문 번호가 다름 — 여기서부터 1줄 (목차 1.3 / 본문 1.2)"),
        ("목차 '2 요구사항'", "쪽 번호가 줄어듦: 4 → 3")]
    rs = run(tmp_path, body)                                                              # 목차 없음
    assert rs["공통-11"]["verdict"] == "미수행"
    assert rs["공통-12"]["verdict"] == "부적합" and rs["공통-12"]["skipped"] == ["목차 없음 — 목차 번호·쪽 번호는 못 봄"]


def test_c13_candidates_need_review(tmp_path):
    rs = run(tmp_path, [("h", 1, "개요"), ("p", "Data Input 처리와 DataInput 모듈, Retry 와 RETRY"), ("p", "DataInput 하나 더 — API G/W 와 API Gateway"),
                        ("t", [[L("항목"), L("값")], ["지연", "300ms 이내"], ["주기", "500 ms"]])])
    r = rs["공통-13"]
    assert r["verdict"] == "확인 필요"                                                    # 지적이 아니라 후보
    assert r["summary"] == "후보 3묶음(표기 변형 1, 동의어 1, 숫자 단위 띄어쓰기 1) — 하나로 맞출지 검토자가 고름"
    assert [(x["title"], x["message"], x["candidate"]) for x in r["findings"]] == [
        ("Data Input / DataInput", "표기 변형 — 'Data Input' 1곳, 'DataInput' 2곳", True),     # Retry/RETRY 는 대소문자만 달라 뺌
        ("API G/W / API Gateway", "동의어 — 'API G/W' 1곳, 'API Gateway' 1곳", True),
        ("숫자 + ms", "숫자 단위 띄어쓰기 — 붙여 씀 1곳(예: 300ms), 띄어 씀 1곳(예: 500 ms)", True)]
    assert [(p["text"], p["bad"]) for p in r["findings"][0]["places"]] == [("Data Input", True), ("DataInput", False), ("DataInput", False)]  # 적게 쓴 쪽을 칠함
    assert run(tmp_path, [("h", 1, "개요"), ("p", "표기가 하나뿐인 DataInput")])["공통-13"]["verdict"] == "적합"


def test_c15_c16_c17(tmp_path):
    rs = doc(tmp_path, rules=id_rules(), body=[("h", 2, "참고"), ("p", "RQ-FR-RS-BK-001RQ-FR-RS-BK-002, 범위 RQ-FR-RS-BK-001~002RQ-FR-RS-BK-004"),
                                               ("h", 2, "다른 분류 [ID: RQ-FR-RS-XX-001]")])
    assert [(x["title"], x["message"]) for x in rs["공통-15"]["findings"]] == [
        ("1.2 참고", "RQ-FR-RS-BK-001 + RQ-FR-RS-BK-002 — 원문 'RQ-FR-RS-BK-001RQ-FR-RS-BK-002'"),
        ("1.2 참고", "RQ-FR-RS-BK-001~002 + RQ-FR-RS-BK-004 — 원문 'RQ-FR-RS-BK-001~002RQ-FR-RS-BK-004'")]
    r16 = rs["공통-16"]
    assert r16["summary"] == "주 분류코드 BK · 다른 분류코드 XX"
    assert [(x["title"], x["message"]) for x in r16["findings"]] == [("분류코드 XX", "분류코드가 XX인 식별자 1개 — 주 분류코드는 BK: RQ-FR-RS-XX-001")]
    # 공통-17: 식별자 형식 표·코드표는 있음. 견본 기본설계서에는 우선순위 정의표·추적성 표가 없음
    r17 = rs["공통-17"]
    assert r17["summary"] == "필수 표 8개 가운데 없거나 빈 표 2개"
    assert [x["title"] for x in r17["findings"]] == ["우선순위 정의표", "요구사항 추적성 표"]
    assert r17["findings"][0]["message"].startswith("표 없음 — 앞 장절 제목에")
    r17 = doc(tmp_path, list_ids=[])["공통-17"]                                         # 머리글만 있는 목록 표, 식별자 형식 표 없음
    assert [(x["title"], x["message"]) for x in r17["findings"]][:2] == [
        ("식별자 형식 표", "표 없음 — '식별자 부여' 장절 아래에 '식별자 형식' 칸이 있는 표를 찾지 못함"),
        ("종류코드 표", "표 없음 — 앞 장절 제목에 '종류 코드'의 낱말이 차례대로 들어 있고 머리글에 '코드', '코드 이름' 칸이 있는 표를 찾지 못함")]
    assert ("요구사항 목록", "내용 행 없음: 요구사항 목록") in [(x["title"], x["message"]) for x in r17["findings"]]
    assert doc(tmp_path, body=[("p", "식별자 없음")], list_ids=[])["공통-15"]["verdict"] == "적합"


def test_cut_helper():
    pl = [place("가", f"s0/p{i}", "TBD", True) for i in range(3)] + [place("나", "s0/p9", "", False)]
    assert cut(pl, 4) == (pl, None)                                          # 안 잘림
    shown, spots = cut(pl, 2)
    assert shown == pl[:2] and spots == [[None, "s0/p0"], [None, "s0/p1"], [None, "s0/p2"]]   # 다른 쪽 자리 전체


def test_c06_keeps_all_spots_when_cut(tmp_path):
    rows = [[L("필드"), L("값")]] + [[f"항목{i}", "TBD"] for i in range(31)]
    f = doc(tmp_path, body=[("h", 2, "데이터"), ("t", rows)])["공통-06"]["findings"][0]
    assert f["message"].startswith("TBD 31곳") and len(f["places"]) == 30 and len(f["spots"]) == 31
