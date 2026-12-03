"""서버의 검토의견서 요청 — 틀 초안 · 에이전트 일 · 엑셀 (test_server 의 서버 기구를 같이 쓴다)"""
import json
import time
import urllib.error
import urllib.request

import pytest

from qmo import sample, server, typos
from qmo.agent import writer
from qmo.opinion import excel

from test_server import base  # noqa: F401 — 서버 시험 기구

DOCS = [{"path": f"샘플/{sample.AN_NAME}", "file": sample.AN_NAME, "docno": "XYZ-AN-001", "title": "가상 예약 기능",
         "kind": "AN", "name": sample.AN_NAME[:-5]},
        {"path": f"샘플/{sample.DS_NAME}", "file": sample.DS_NAME, "docno": "XYZ-DS-001", "title": "가상 예약 기능",
         "kind": "DS", "name": sample.DS_NAME[:-5]}]
ITEM = {"key": "상세-04|SED 출처 — 빈칸·TBD|빈칸·TBD 1개: DS-SED-RS-BK-001", "doc": 1, "check": "상세-04",
        "check_name": "출처 기입 양식", "choice": "검토사항O", "note": "", "before": "", "after": "",
        "loc": "s0/p24/tbl0/r4c1", "loc_doc": None, "title": "SED 출처 — 빈칸·TBD", "message": "빈칸·TBD 1개: DS-SED-RS-BK-001",
        "places": [{"where": "DS-SED-RS-BK-001", "loc": "s0/p24/tbl0/r4c1", "text": "TBD", "bad": True}]}
FACT = dict(ITEM, template="- ‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ — 빈칸·TBD 1개: DS-SED-RS-BK-001", head="머리")


def send(url, obj=None, raw=None):
    """POST → (상태, 본문 bytes, 내용 꼴)"""
    data = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data, {"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers.get("Content-Type", "")


def post(url, obj):
    code, body, _ = send(url, obj)
    assert code == 200, body.decode("utf-8")
    return json.loads(body.decode("utf-8"))


def get(url):
    try:
        with urllib.request.urlopen(url) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def poll(base, job):  # noqa: F811
    for _ in range(100):
        code, snap = get(base + "/api/opinion/agent?job=" + job)
        assert code == 200, snap
        if snap["state"] != "running":
            return snap
        time.sleep(0.05)
    raise AssertionError("에이전트 일이 끝나지 않음")


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setattr(excel, "minor_intro", lambda *a: "안내")
    writer.clear_cache()
    server.OPN_JOBS.clear()
    yield
    server.OPN_JOBS.clear()


def test_rows_endpoint(base, monkeypatch):  # noqa: F811
    monkeypatch.delenv("QMO_REVIEW_ORG", raising=False)
    r = post(base + "/api/opinion", {"docs": DOCS, "items": [ITEM]})
    assert [s["title"] for s in r["sections"]] == ["1. 가상 예약 기능 기본설계서 검토 의견", "2. 가상 예약 기능 상세설계서 검토 의견"]
    assert [x["kind"] for x in r["sections"][1]["rows"]] == ["opinion"] and r["sections"][0]["rows"][0]["kind"] == "none"
    assert r["sections"][1]["rows"][0]["lines"][0]["text"] == FACT["template"]
    assert r["org"] == ""                                                       # 설정 없으면 빈 값 — 화면이 {{검토기관명}} 으로


def test_draft_passes_folds(base):  # noqa: F811
    """folds 를 실어 보내면 대표 행의 together 가 채워지고, 없으면 빈 글"""
    folds = [{"doc": 1, "check": "추적-03", "check_name": "역방향 출처 존재", "into_doc": 1, "into_check": "상세-04"}]
    row = post(base + "/api/opinion", {"docs": DOCS, "items": [ITEM], "folds": folds})["sections"][1]["rows"][0]
    assert "역방향 출처 존재" in row["together"] and "추적-03" not in row["together"]
    assert post(base + "/api/opinion", {"docs": DOCS, "items": [ITEM]})["sections"][1]["rows"][0]["together"] == ""


def test_draft_summarises_only_when_the_screen_asks(base):  # noqa: F811
    """요약 행은 요청에 summary 가 있을 때만 — 옛 화면(대상 줄을 엑셀에 싣지 못함)에는 줄마다 문장으로 준다"""
    four = [dict(ITEM, key=f"k{n}", title=f"DS-SCD-RS-BK-00{n}", message=f"갑 — {n}", places=[]) for n in (1, 2, 3, 4)]
    old = post(base + "/api/opinion", {"docs": DOCS, "items": four})["sections"][1]["rows"][0]
    assert len(old["lines"]) == 4 and old["targets"] == "" and old["count"] == 4
    new = post(base + "/api/opinion", {"docs": DOCS, "items": four, "summary": 1})["sections"][1]["rows"][0]
    assert len(new["lines"]) == 1 and new["targets"] == "(대상) DS-SCD-RS-BK-001 ~ 004" and len(new["findings"]) == 4


def test_org_from_env(base, monkeypatch):  # noqa: F811
    monkeypatch.setenv("QMO_REVIEW_ORG", "검토사")
    assert post(base + "/api/opinion", {"docs": DOCS, "items": []})["org"] == "검토사"


def test_rows_without_form(base, monkeypatch):  # noqa: F811
    def missing(*a):
        raise excel.FormMissing("양식 파일이 없습니다 — templates/검토의견서_양식.xlsx 를 넣으세요")
    monkeypatch.setattr(excel, "minor_intro", missing)
    code, body, _ = send(base + "/api/opinion", {"docs": DOCS, "items": []})
    assert code == 409 and json.loads(body)["error"].startswith("양식 파일이 없습니다")


def test_agent_job_runs(base, monkeypatch):  # noqa: F811
    monkeypatch.setattr(writer, "run", lambda facts, views, progress=None, fresh=(), **k:
                        {f["key"]: dict(key=f["key"], text="- 에이전트 줄", source="agent", reason="", looked=[]) for f in facts})
    job = post(base + "/api/opinion/agent", {"docs": DOCS, "facts": [FACT], "fresh": []})["job"]
    snap = poll(base, job)
    assert snap["state"] == "done" and snap["done"] == snap["total"] == 1
    assert snap["lines"][FACT["key"]]["source"] == "agent"


def test_agent_job_with_fake_llm_reports_lines_as_they_finish(base, monkeypatch):  # noqa: F811
    monkeypatch.setattr(typos, "settings", lambda: ("http://llm.invalid/v1", "가짜-모델"))
    monkeypatch.setattr(writer, "chat", lambda url, model, msgs, tools, timeout: {"role": "assistant", "content": "", "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "submit", "arguments": json.dumps({"line": "DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", "quotes": []})}}]})
    job = post(base + "/api/opinion/agent", {"docs": DOCS, "facts": [FACT], "fresh": []})["job"]
    snap = poll(base, job)
    assert snap["lines"][FACT["key"]]["text"] == "- DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다." and snap["lines"][FACT["key"]]["source"] == "agent"


def test_unknown_job_404(base):  # noqa: F811
    code, snap = get(base + "/api/opinion/agent?job=nosuchjob")
    assert code == 404 and "다시" in snap["error"]


@pytest.mark.skipif(not excel.FORM.exists(), reason="양식 없음")
def test_xlsx_endpoint(base):  # noqa: F811
    code, body, ctype = send(base + "/api/opinion/xlsx", {"org": "", "reviewee": "", "sections": [
        {"title": "1. 가 기본설계서 검토 의견", "rows": [{"no": "1-1", "text": "(20261120, 검토사)\n검토 결과 별도 의견 없습니다.", "state": "닫힘"}]}]})
    assert code == 200 and body[:2] == b"PK" and "spreadsheetml" in ctype


def test_post_refuses_outside_files_bad_json_and_big_body(base):  # noqa: F811
    code, body, _ = send(base + "/api/opinion", {"docs": [dict(DOCS[0], path="../x.hwpx")], "items": []})
    assert code == 400 and "문서 폴더" in json.loads(body)["error"]
    assert send(base + "/api/opinion", raw=b"{not json")[0] == 400
    assert send(base + "/api/opinion", raw=b"x" * (6 * 1024 * 1024))[0] == 413
    assert send(base + "/api/nothing", {})[0] == 404


@pytest.mark.skipif(not excel.FORM.exists(), reason="양식 없음")
def test_read_endpoint(base, monkeypatch, tmp_path):
    """종합(12-03) — 넣은 엑셀을 읽어 구역·행을 돌려주고 아무것도 남기지 않는다. 못 읽으면 400 + 파일 이름"""
    from urllib.parse import quote
    from test_opinion_merge import NAME, pair_book
    monkeypatch.setenv("QMO_REVIEW_ORG", " 갑 ")
    before = sorted(p.name for p in (tmp_path / "docs").rglob("*"))
    code, body, _ = send(base + "/api/opinion/read?name=" + quote(NAME), raw=pair_book())
    j = json.loads(body.decode("utf-8"))
    assert code == 200 and j["file"] == NAME and j["org"] == "갑" and len(j["sections"]) == 2
    code, body, _ = send(base + "/api/opinion/read?name=" + quote("나쁜.xlsx"), raw=b"x")
    assert code == 400 and json.loads(body.decode("utf-8"))["error"].startswith("나쁜.xlsx: ")
    assert sorted(p.name for p in (tmp_path / "docs").rglob("*")) == before


def test_read_endpoint_too_big(base, monkeypatch):
    """읽기 요청도 의견서 요청의 한도(MAX_BODY) 안에서만"""
    monkeypatch.setattr(server, "MAX_BODY", 1000)
    code, body, _ = send(base + "/api/opinion/read?name=a.xlsx", raw=b"x" * 2000)
    assert code == 413 and "너무 큽니다" in json.loads(body.decode("utf-8"))["error"]
