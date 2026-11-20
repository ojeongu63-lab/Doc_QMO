"""공통-14 오탈자 — 사내 LLM 대신 가짜 답으로 고르기·거르기·체크·서버 흐름을 본다(실제 LLM 은 부르지 않음)."""
import json
import time
import urllib.parse
import urllib.request

import pytest

from qmo import sample, server, typos
from qmo.checks import CHECKS
from qmo.checks.base import _run
from qmo.docmap import build_map
from qmo.hwpx import convert
from qmo.sample import L, build_hwpx

from test_server import base  # noqa: F401 — 서버 시험 기구를 같이 쓴다


def doc(tmp_path):
    p = build_hwpx(tmp_path / "ABC-AN-100_가짜_기본설계서_v1.0.hwpx", [
        ("t", [[L("문서번호"), "ABC-AN-100"], [L("작성"), "첫 장절 앞 표는 보내지 않음"]]),
        ("h", 1, "개요"), ("p", "데이타를 저장할수 있다."), ("p", "TBD"), ("p", "RQ-FR-RS-BK-001"), ("p", "2026. 05. 15."),
        ("t", [[L("구 분"), L("내용")], ["입력", "데이타를 저장할수 있다."], ["짧음", "가"]])])
    tree = convert(p)
    return tree, build_map(tree, p.name)


def test_pick_units_skips_front_tables_short_and_non_korean(tmp_path):
    tree, m = doc(tmp_path)
    us = typos.pick_units(tree, m)
    assert [(u["text"], u["where"]) for u in us] == [("데이타를 저장할수 있다.", "본문")]      # 같은 글은 한 번만
    assert us[0]["locs"][1].endswith("r1c1")                                                # 다른 자리도 기억
    assert typos.make_batches(us * 3, size=40) and all(len(b) <= 2 for b in typos.make_batches(us * 3, size=40))


@pytest.mark.parametrize("wrong,right,why,want", [
    ("데이타", "데이터", "", None),                                  # 진짜 오타는 받음
    ("저장할수", "저장할 수", "", None),                              # 의존명사 앞 띄어쓰기는 받음
    ("데이터 를", "데이터를", "", None),                              # 조사를 띄어 쓴 것은 받음
    ("복구데이터", "복구 데이터", "", "붙여 쓴 말을 띄우라는 제안(허용되는 붙여 쓰기)"),
    ("위험 구간", "위험구간", "", "띄어 쓴 말을 붙이라는 제안(허용되는 띄어 쓰기)"),
    ("RQ-FR-RS-BK-001", "RQ-FR-RS-BK-01", "", "식별자·약어"),
    ("API를", "API을", "", "영문 뒤 조사만 바꿈"),
    ("Data", "data", "", "대소문자만 다름"),
    ("데이터", "데이터들", "", "단수→복수"),
    ("데이타", "데이터", "용어 일관성을 위해", "문체 제안"),
    ("없는글", "없는 글", "", "원문에 없는 글"),
])
def test_why_drop(wrong, right, why, want):
    text = "데이타를 저장할수 있다. 데이터 를 복구데이터 위험 구간 RQ-FR-RS-BK-001 API를 Data 데이터"
    assert typos.why_drop({"wrong": wrong, "right": right, "why": why}, text) == want


def fake_llm(monkeypatch, answer):
    monkeypatch.setattr(typos, "settings", lambda: ("http://llm.invalid/v1", "가짜-모델"))
    monkeypatch.setattr(typos, "ask", answer)


def test_run_and_check_gives_candidates(tmp_path, monkeypatch):
    tree, m = doc(tmp_path)
    fake_llm(monkeypatch, lambda url, model, batch: [
        {"n": 1, "kind": "오타", "wrong": "데이타", "right": "데이터", "why": "외래어 표기"},
        {"n": 1, "kind": "띄어쓰기", "wrong": "저장할수", "right": "저장할 수", "why": "의존명사"},
        {"n": 1, "kind": "띄어쓰기", "wrong": "복구데이터", "right": "복구 데이터", "why": ""},           # 원문에 없음
        {"n": 9, "wrong": "가", "right": "나"}])                                                          # 없는 줄
    m["typos"] = typos.run(tree, m)
    assert m["typos"]["dropped"] == {"원문에 없는 글": 1, "없는 줄 번호": 1}
    r = _run(CHECKS["공통-14"], m)
    assert r["verdict"] == "확인 필요" and r["summary"] == "글 1곳을 묶음 1개로 봄 — 후보 2개, 규칙으로 뺀 제안 2개"
    assert [(f["title"], f["message"], f["candidate"]) for f in r["findings"]] == [
        ("1 개요", "'데이타' → '데이터' — 외래어 표기", True), ("1 개요", "'저장할수' → '저장할 수' — 의존명사", True)]
    assert [f["fix"] for f in r["findings"]] == [{"before": "데이타", "after": "데이터"},       # 선별 '자체수정'의 수정 전·후를 미리 채움
                                                 {"before": "저장할수", "after": "저장할 수"}]


def test_not_run_and_all_failed(tmp_path, monkeypatch):
    tree, m = doc(tmp_path)
    assert _run(CHECKS["공통-14"], m)["verdict"] == "미수행"                                 # 버튼을 누르기 전
    monkeypatch.delenv("QMO_LLM_URL", raising=False)
    with pytest.raises(typos.LLMError, match="QMO_LLM_URL"):
        typos.settings()

    def boom(url, model, batch):
        raise OSError("연결 거부")
    fake_llm(monkeypatch, boom)
    with pytest.raises(typos.LLMError, match="모두 실패"):                                # 모두 실패면 결과를 붙이지 않는다(적합이 되지 않게)
        typos.run(tree, m)


def test_server_typos_job(base, monkeypatch):  # noqa: F811
    fake_llm(monkeypatch, lambda url, model, batch: [{"n": batch[0]["n"], "wrong": batch[0]["text"][:2], "right": "고침"}])
    url = base + "/api/typos?f=" + urllib.parse.quote(f"샘플/{sample.AN_NAME}")
    for _ in range(100):
        with urllib.request.urlopen(url) as r:
            d = json.loads(r.read().decode("utf-8"))
        if d["state"] != "running":
            break
        time.sleep(0.05)
    assert d["state"] == "done" and d["check"]["id"] == "공통-14" and d["check"]["verdict"] == "확인 필요"
    server.JOBS.clear()
    monkeypatch.setattr(typos, "settings", lambda: (_ for _ in ()).throw(typos.LLMError("LLM 서버 주소(QMO_LLM_URL)가 서버에 설정되지 않았습니다")))
    for _ in range(100):
        with urllib.request.urlopen(url) as r:
            d = json.loads(r.read().decode("utf-8"))
        if d["state"] != "running":
            break
        time.sleep(0.05)
    assert d == {"state": "error", "done": 0, "total": 0, "error": "LLM 서버 주소(QMO_LLM_URL)가 서버에 설정되지 않았습니다"}
    server.JOBS.clear()
