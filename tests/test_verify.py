"""에이전트 줄 대조(agent/verify.py) — 인용·따옴표 안 값·ID·장절 번호·건수가 사실·원문과 맞나, 틀 줄의 ID 가 빠지지 않았나"""
import pytest

from qmo.agent.docview import DocView
from qmo.agent.verify import check

FACT = {"key": "상세-04|SED 출처 — 빈칸·TBD|빈칸·TBD 1개: DS-SED-RS-BK-001", "check": "상세-04", "check_name": "출처 기입 양식",
        "title": "SED 출처 — 빈칸·TBD", "message": "빈칸·TBD 1개: DS-SED-RS-BK-001", "note": "",
        "places": [{"where": "DS-SED-RS-BK-001", "loc": "s0/p24/tbl0/r4c1", "text": "TBD", "bad": True}]}


@pytest.fixture(scope="module")
def views(an, ds):
    return [DocView(an[0]["blocks"], an[1]), DocView(ds[0]["blocks"], ds[1])]


def ok(text, views, quotes=(), fact=FACT):
    return check(text, list(quotes), fact, views, 300)


def test_quote_found_ignoring_spaces_and_brackets(views):
    assert ok("4.2 절 출처 칸이 비어 있습니다.", views, [{"doc": "DS", "loc": "[s0/p24/tbl0/r4c1]", "quote": "T B D"}]) == ""


def test_quote_from_the_row_the_read_tool_showed(views):
    """읽기 도구는 칸 자리에 그 행 전체('칸 | 칸')를 보여 준다 — 그 행에서 따온 인용은 통과(실제 문서 실측 11-20)"""
    assert ok("출처가 비어 있습니다.", views, [{"doc": "DS", "loc": "s0/p24/tbl0/r4c1", "quote": "출처 | TBD"}]) == ""
    assert ok("출처가 비어 있습니다.", views, [{"doc": "DS", "loc": "s0/p24/tbl0/r4c1", "quote": "출처"}]) == ""
    assert "인용" in ok("출처가 비어 있습니다.", views, [{"doc": "DS", "loc": "s0/p24/tbl0/r4c1", "quote": "출처 | 제목"}])


def test_quote_missing_fails(views):
    assert "인용" in ok("출처가 비어 있습니다.", views, [{"doc": "DS", "loc": "s0/p24/tbl0/r4c1", "quote": "RQ-FR"}])
    assert "s9/p9" in ok("출처가 비어 있습니다.", views, [{"doc": "DS", "loc": "s9/p9", "quote": "TBD"}])


def test_made_up_id_fails_real_id_passes(views):
    assert "RQ-FR-RS-BK-009" in ok("출처를 RQ-FR-RS-BK-009 로 적어야 합니다.", views)
    assert ok("기본설계서의 RQ-FR-RS-BK-003 을 출처로 적어 주시기 바랍니다.", views) == ""


def test_section_number_must_exist(views):
    assert ok("4.2 절 표의 출처가 비어 있습니다.", views) == ""
    assert "9.9" in ok("9.9 절 표의 출처가 비어 있습니다.", views)
    assert "12장" in ok("12장 표의 출처가 비어 있습니다.", views)


def test_versions_dates_rows_not_numbers(views):
    assert ok("v0.3 문서(2026.04.08.) 4.2 절 표 4행의 출처가 비어 있습니다.", views) == ""


def test_count_must_be_in_facts(views):
    assert ok("빈칸이 1개 있습니다.", views) == ""
    assert "3건" in ok("빈칸이 3건 있습니다.", views)


def test_quoted_value_from_outline_or_doc(views):
    assert ok("‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ 의 출처가 'TBD' 입니다.", views) == ""
    assert ok("‘4.2 예약 요청 흐름’ 표의 출처가 비어 있습니다.", views) == ""
    assert "없는 장절" in ok("‘없는 장절’ 의 출처가 비어 있습니다.", views)


def test_note_counts_as_fact(views):
    line = "출처를 '정식 꼴' 로 통일해 주시기 바랍니다."
    assert "정식 꼴" in ok(line, views)                                   # 문서에도 사실에도 없는 값
    assert ok(line, views, fact=dict(FACT, note="출처를 '정식 꼴' 로 통일")) == ""


def test_empty_or_too_long(views):
    assert ok("", views) and ok("- ", views) and ok("가" * 301, views)


def test_quote_given_as_bare_text(views):
    """모델이 인용을 자리 없이 글로만 보낼 때(실제 문서 실측 11-20) — 묶음 문서 어딘가에 있으면 통과, 없으면 걸림. 오류로 멈추지 않는다"""
    assert ok("출처가 비어 있습니다.", views, ["TBD"]) == ""
    assert "인용" in ok("출처가 비어 있습니다.", views, ["없는 글 묶음"])
    assert "인용" in ok("출처가 비어 있습니다.", views, [{"quote": "없는 글 묶음"}])
    assert ok("출처가 비어 있습니다.", views, [None, 3]) == ""                        # 쓸 수 없는 것은 건너뜀


def test_internal_loc_codes_not_allowed(views):
    """'s0/p24' 같은 자리 코드는 상대 기관이 읽을 수 없다 — 줄에 들어가면 걸림(실제 문서 실측 11-20)"""
    assert "자리 코드" in ok("본문 표(s0/p24/tbl0/r4c1)의 출처가 비어 있습니다.", views)
    assert "자리 코드" in ok("본문 표(s0/p24)의 출처가 비어 있습니다.", views)


def test_section_numbers_glued_to_korean(views):
    """'9.9절'·'9.9의'·'제9장' 처럼 조사·접미가 붙어도 장절 번호로 본다(최종 검토 Critical)"""
    for line in ("9.9절 표의 출처가 비어 있습니다.", "9.9의 표에서 출처가 비어 있습니다.", "제9장 표의 출처가 비어 있습니다.",
                 "출처는 9.9에서 확인됩니다.", "표의 출처는 9.9."):
        assert "9" in ok(line, views), line
    assert ok("4.2절 표의 출처가 비어 있습니다.", views) == ""


def test_count_must_match_whole_number(views):
    """사실의 '12개' 안의 '2개' 처럼 숫자 일부로 맞추지 않는다"""
    fact = dict(FACT, message="빈칸·TBD 12개: DS-SED-RS-BK-001")
    assert "2개" in ok("빈칸이 2개 있습니다.", views, fact=fact)
    assert ok("빈칸이 12개 있습니다.", views, fact=fact) == ""


def test_numbers_inside_quotes_are_doc_text():
    """따옴표 안 값은 원문 대조(규칙 2)를 거치므로 장절 번호·건수로 다시 보지 않는다 — 다른 문서의 '3.7.' 같은 인용"""
    v = DocView([{"loc": "s0/p0", "type": "paragraph", "text": "참조 운영개념 3.7. 항목 2건"}], {"sections": [], "file": {}, "kind": "DS"})
    assert check("출처가 '참조 운영개념 3.7. 항목 2건' 으로 적혀 있습니다.", [], FACT, [v], 300) == ""
    assert "3.7" in check("출처가 3.7절로 적혀 있습니다.", [], FACT, [v], 300)


# ---------------------------------------------------------------- 빠뜨린 ID (11-25 — 옛 판의 '빠진 ID' 대조에서 가져옴)
def _with_template(message, template):
    return dict(FACT, message=message, template=template)


def test_id_of_the_template_line_must_stay(views):
    """틀 줄에 있던 식별자가 에이전트 줄에서 빠지면 틀 줄로 — 실제 실행(11-24)에서 ID 를 절 번호로 바꿔 쓴 줄이 있었다"""
    fact = _with_template("빈칸·TBD 1개: DS-SED-RS-BK-001", "- ‘4.2 예약 요청 흐름’ 출처 — 빈칸·TBD 1개: DS-SED-RS-BK-001")
    assert ok("4.2 절 DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", views, fact=fact) == ""
    why = ok("4.2 절 표의 출처 칸이 비어 있습니다.", views, fact=fact)
    assert "DS-SED-RS-BK-001" in why and "빠짐" in why


def test_every_id_of_the_template_line_is_checked(views):
    """여러 개 가운데 일부만 쓰면 걸린다 — 받는 기관이 쓴 것만 고치게 되므로"""
    fact = _with_template("출처 불일치: DS-SED-RS-BK-001 — RQ-FR-RS-BK-003, RQ-FR-RS-BK-001",
                          "- ‘4.2 예약 요청 흐름’ — 출처 불일치: DS-SED-RS-BK-001 — RQ-FR-RS-BK-003, RQ-FR-RS-BK-001")
    assert ok("4.2 절 DS-SED-RS-BK-001 의 출처가 RQ-FR-RS-BK-003, RQ-FR-RS-BK-001 과 맞지 않습니다.", views, fact=fact) == ""
    why = ok("4.2 절 DS-SED-RS-BK-001 의 출처가 RQ-FR-RS-BK-003 등과 맞지 않습니다.", views, fact=fact)
    assert "RQ-FR-RS-BK-001" in why and "빠짐" in why
    many = ok("4.2 절의 출처가 맞지 않습니다.", views, fact=fact)
    assert "DS-SED-RS-BK-001" in many and "외 2개" in many


def test_id_range_counts_as_its_ids(views):
    """범위(~)로 적은 식별자는 펼쳐서 견준다 — 틀 줄이 범위면 줄도 범위로 써도 된다"""
    fact = _with_template("출처에 없음: RQ-FR-RS-BK-001~003", "- ‘4.2 예약 요청 흐름’ — 출처에 없음: RQ-FR-RS-BK-001~003")
    assert ok("4.2 절 출처에 RQ-FR-RS-BK-001~003 이 없습니다.", views, fact=fact) == ""
    assert "RQ-FR-RS-BK-002" in ok("4.2 절 출처에 RQ-FR-RS-BK-001, RQ-FR-RS-BK-003 이 없습니다.", views, fact=fact)


def test_nothing_to_keep_without_ids_in_the_template_line(views):
    assert ok("4.2 절 출처 칸이 비어 있습니다.", views) == ""                                   # 틀 줄 없이 부르면 보지 않는다
    assert ok("4.2 절 출처 칸이 비어 있습니다.", views, fact=_with_template("판 번호가 다름", "- 개정이력 4행 — 판 번호가 다름")) == ""


# ---------------------------------------------------------------- 다듬은 줄 대조 (11-25 — 에이전트가 못 쓴 줄을 틀 줄에서 문장으로 다듬는다)
from qmo.agent.verify import polished  # noqa: E402

TPL = "- ‘7 부록 A. 요구사항 추적성’ 부록 A RQ-FR-RS-BK-001 이름 — 표기 차이(공백): 부록 A '통항승인 요청' / 기본설계서 '통항 승인 요청' (2행)"


def test_polished_accepts_a_sentence_that_keeps_every_fact():
    good = "‘7 부록 A. 요구사항 추적성’ 표 2행의 RQ-FR-RS-BK-001 명칭이 부록 A에서는 '통항승인 요청'으로, 기본설계서에서는 \"통항 승인 요청\"으로 적혀 공백이 다릅니다."
    assert polished(good, TPL) == ""
    assert polished("- " + good, TPL) == ""                                  # 줄표가 붙어 와도 된다


def test_polished_rejects_any_changed_fact():
    base = "‘7 부록 A. 요구사항 추적성’ 표 2행의 RQ-FR-RS-BK-001 명칭이 부록 A에서는 '통항승인 요청', 기본설계서에서는 '통항 승인 요청'으로 다릅니다."
    assert polished(base, TPL) == ""
    assert "RQ-FR-RS-BK-001" in polished(base.replace("RQ-FR-RS-BK-001 ", ""), TPL)                    # 식별자가 빠짐
    assert "RQ-FR-RS-BK-009" in polished(base.replace("다릅니다", "RQ-FR-RS-BK-009 와 다릅니다"), TPL)   # 없던 식별자
    assert "통항승인 요청" in polished(base.replace("'통항승인 요청'", "'통항승인'"), TPL)                 # 따옴표 안 값이 달라짐
    assert "숫자" in polished(base.replace("2행", "3행"), TPL)                                          # 숫자가 달라짐
    assert "숫자" in polished(base.replace("다릅니다", "3건 다릅니다"), TPL)                              # 없던 숫자
    assert polished("", TPL) and polished("끝", TPL)
    assert "너무 김" in polished(base + " 추가 설명입니다." * 40, TPL)
    assert "자리 코드" in polished(base.replace("표 2행", "표(s0/p24) 2행"), TPL)
    assert "여러 줄" in polished(base + "\n둘째 줄", TPL)
