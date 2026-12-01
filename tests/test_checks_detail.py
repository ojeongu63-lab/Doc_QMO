"""상세설계서 내 체크(checks/detail.py) — 상세-01~06 은 실제 문서로 확인해 왔고(11-18 결정), 여기에는 고친 버그를 다시 막는 시험만 둔다"""
import copy

import pytest

from qmo.checks import CHECKS
from qmo.checks.base import _run


@pytest.mark.parametrize("has_table", [False, True])
def test_d01_table_item_without_readable_name_does_not_stop(ds, has_table):
    """테이블(SBD) 항목의 이름을 표에서 읽지 못하면(표가 없거나 이름 칸을 못 찾음 — name_how 가 None)
    상세-01 이 멈춰 '오류'가 되지 않고, 남은 위치로 견준다"""
    m = copy.deepcopy(ds[1])
    sbd = [it for it in m["items"].values() if it["kind"] == "SBD"]
    assert sbd, "견본 상세설계서에 테이블 항목이 있어야 한다"
    for it in sbd:
        it.update(table_name=None, table_name_loc=None, name_how=None)
        if not has_table:
            it["table"] = None
    r = _run(CHECKS["상세-01"], m)
    assert r["verdict"] != "오류", r["summary"]
