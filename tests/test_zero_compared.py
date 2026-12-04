"""견줄 대상이 0개면 '적합'이 아니라 '미수행'(12-04 사용자 결정 2-A) — 가짜 견본의 문서 지도를 비워서 확인한다(실제 회사 문서는 쓰지 않음).

0개를 '적합'으로 두면 '검사해서 문제가 없음'과 '검사할 것이 없었음'을 가를 수 없다(실제 문서: 출처가 모두 TBD 인 상세설계서의 추적-01).
"""
import copy

import pytest

from qmo.checks import CHECKS
from qmo.checks.base import ZERO_WHY, finding, result


def test_zero_compared_is_not_performed():
    r = result("추적-01", summary="인용한 요구사항 0개", compared=0)
    assert r["verdict"] == "미수행"
    assert r["skipped"] == [ZERO_WHY]
    assert r["summary"] == "인용한 요구사항 0개"            # 몇 개를 봤는지는 요약 그대로


def test_findings_still_win_when_zero_compared():
    r = result("상세-05", [finding("컴포넌트 목록", "관련 요구사항 또는 본문 출처가 TBD·빈칸 1개: x")], compared=0)
    assert r["verdict"] == "부적합" and r["skipped"] == []


def test_some_compared_stays_pass():
    assert result("추적-01", compared=3)["verdict"] == "적합"
    assert result("추적-01")["verdict"] == "적합"            # 비교 수를 알리지 않는 체크는 예전 그대로


def no_body_tables(an, ds):
    """기본설계서 요구사항마다 본문 항목 표가 없는 꼴"""
    an = copy.deepcopy(an)
    for it in an["items"].values():
        it["table"] = None
    return an, ds


def no_sources(an, ds):
    """상세설계서 설계 항목 표에 출처 칸이 없는 꼴"""
    ds = copy.deepcopy(ds)
    for it in ds["items"].values():
        it["source"] = None
    return an, ds


def no_citations(an, ds):
    """상세설계서가 요구사항을 하나도 인용하지 않은 꼴(실제 문서: 출처·관련 요구사항이 모두 TBD)"""
    ds = copy.deepcopy(ds)
    for it in ds["items"].values():
        if it.get("source"):
            it["source"]["rq_ids"] = []
    for rows in ds["lists"].values():
        for r in rows:
            r["rq_ids"] = []
    for o in ds.get("other_tables", []):
        for r in o["rows"]:
            r["rq_ids"] = []
    return an, ds


def no_requirements(an, ds):
    """기본설계서에서 요구사항을 하나도 읽지 못한 꼴"""
    an = copy.deepcopy(an)
    an["items"] = {}
    for k in an["lists"]:
        an["lists"][k] = []
    return an, ds


def no_design_items(an, ds):
    """상세설계서에 설계 항목이 하나도 없는 꼴"""
    ds = copy.deepcopy(ds)
    ds["items"] = {i: it for i, it in ds["items"].items() if not i.startswith("DS-")}
    return an, ds


def no_appendix_names(an, ds):
    """부록 A 에 요구사항 이름을 적은 행이 없는 꼴"""
    ds = copy.deepcopy(ds)
    for r in ds["lists"]["ds_appendix"]:
        r["rq_name"] = ""
    return an, ds


CASES = [("기본-03", no_body_tables), ("기본-04", no_body_tables),
         ("상세-04", no_sources), ("상세-05", no_sources), ("상세-06", no_sources),
         ("추적-01", no_citations), ("추적-02", no_requirements), ("추적-03", no_design_items), ("추적-05", no_appendix_names)]


@pytest.mark.parametrize("cid,empty", CASES, ids=[c for c, _ in CASES])
def test_check_with_nothing_to_compare_is_not_performed(an, ds, cid, empty):
    a, d = empty(an[1], ds[1])
    spec = CHECKS[cid]
    r = spec["fn"](a, d) if spec["target"] == "pair" else spec["fn"](a if spec["target"] == "AN" else d)
    assert r["findings"] == [], r["findings"]
    assert r["verdict"] == "미수행", r["summary"]
    assert ZERO_WHY in r["skipped"]


@pytest.mark.parametrize("cid", [c for c, _ in CASES])
def test_same_checks_still_pass_on_full_sample(an, ds, cid):
    """견본 그대로면(견줄 것이 있으면) 판정은 예전과 같다 — 미수행이 되지 않는다"""
    spec = CHECKS[cid]
    r = spec["fn"](an[1], ds[1]) if spec["target"] == "pair" else spec["fn"](an[1] if spec["target"] == "AN" else ds[1])
    assert r["verdict"] != "미수행", r["summary"]
