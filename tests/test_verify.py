"""에이전트 줄 대조(agent/verify.py) — 인용·따옴표 안 값·ID·장절 번호·건수가 사실·원문과 맞나"""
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
