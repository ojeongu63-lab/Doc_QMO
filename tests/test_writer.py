"""의견서 줄 에이전트(agent/writer.py) — 짜인 답을 내는 가짜 LLM 으로 도구 고리·한도·기억·실패 처리를 본다"""
import json

import pytest

from qmo import typos
from qmo.agent import writer
from qmo.agent.docview import DocView
from qmo.agent.writer import run

FACT = {"key": "상세-04|SED 출처 — 빈칸·TBD|빈칸·TBD 1개: DS-SED-RS-BK-001", "doc": 1, "check": "상세-04",
        "check_name": "출처 기입 양식", "choice": "검토사항O", "note": "",
        "title": "SED 출처 — 빈칸·TBD", "message": "빈칸·TBD 1개: DS-SED-RS-BK-001",
        "places": [{"where": "DS-SED-RS-BK-001", "loc": "s0/p24/tbl0/r4c1", "text": "TBD", "bad": True}],
        "template": "- ‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ — 빈칸·TBD 1개: DS-SED-RS-BK-001",
        "head": "설계 항목의 출처가 비어 있거나 TBD 이거나 정해진 꼴과 다르게 적힌 곳이 2건 있습니다."}
FACT2 = dict(FACT, key="상세-04|SCD 출처 — 꼴 혼용|…", title="SCD 출처 — 꼴 혼용", message="꼴 혼용 1개: DS-SCD-RS-BK-001",
             places=[{"where": "DS-SCD-RS-BK-001", "loc": "s0/p17/tbl0/r4c1", "text": "", "bad": True}],
             template="- ‘3.1.1.1 예약 요청 수신 [ID: DS-SCD-RS-BK-001]’ — 꼴 혼용 1개: DS-SCD-RS-BK-001")


@pytest.fixture(scope="module")
def views(an, ds):
    return [DocView(an[0]["blocks"], an[1]), DocView(ds[0]["blocks"], ds[1])]


@pytest.fixture(autouse=True)
def fresh_cache():
    writer.clear_cache()
    yield
    writer.clear_cache()


class script:
    """assistant message 를 차례로 돌려주는 가짜 LLM. 부를 때마다 받은 messages 를 기록한다"""
    model = "가짜-모델"

    def __init__(self, *answers):
        self.answers, self.messages, self.calls = list(answers), [], 0

    def __call__(self, messages, tools):
        self.messages.append(json.loads(json.dumps(messages, ensure_ascii=False)))
        self.calls += 1
        return self.answers.pop(0) if self.answers else text_only("끝")


def raw_tool(name, raw):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c-{name}", "type": "function", "function": {"name": name, "arguments": raw}}]}


def tool(name, **args):
    return raw_tool(name, json.dumps(args, ensure_ascii=False))


def text_only(t):
    return {"role": "assistant", "content": t}


def test_submit_after_reading(views):
    fake = script(tool("read", doc="DS", loc="s0/p24/tbl0/r4c1"),
                  tool("submit", line="‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ 표의 출처 칸이 'TBD' 로 남아 있습니다.",
                       quotes=[{"doc": "DS", "loc": "s0/p24/tbl0/r4c1", "quote": "TBD"}]))
    out = run([FACT], views, chat_fn=fake)[FACT["key"]]
    assert out["source"] == "agent" and out["text"].startswith("- ‘4.2") and out["reason"] == ""
    assert out["template"] == FACT["template"] and out["key"] == FACT["key"] and out["note"] == ""
    assert any(x.startswith("읽기 상세설계서") for x in out["looked"])
    assert "출처" in fake.messages[1][-1]["content"]                       # 도구 결과가 다음 차례에 들어감
    assert "TBD" in json.dumps(fake.messages[0], ensure_ascii=False)     # 지적의 사실이 처음에 들어감


def test_progress_called_per_line(views):
    got = []
    run([FACT], views, chat_fn=script(tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[])),
        progress=lambda k, line: got.append((k, line["source"])))
    assert got == [(FACT["key"], "agent")]


def test_limit_reached_falls_back(views):
    out = run([FACT], views, chat_fn=script(*[tool("search", words="예약")] * 7))[FACT["key"]]
    assert out["source"] == "template" and out["text"] == FACT["template"] and "한도" in out["reason"]
    assert len(out["looked"]) == 6                                          # 찾아본 곳은 실패해도 보인다


def test_bad_tool_calls_fall_back(views):
    for bad, word in ((raw_tool("read", "{깨진"), "JSON"), (tool("delete_all"), "delete_all"), (text_only("그냥 글"), "도구")):
        out = run([FACT], views, chat_fn=script(bad))[FACT["key"]]
        assert out["source"] == "template" and word in out["reason"], out


def test_verify_failure_falls_back(views):
    out = run([FACT], views, chat_fn=script(tool("submit", line="RQ-FR-RS-BK-009 가 없습니다.", quotes=[])))[FACT["key"]]
    assert out["source"] == "template" and "RQ-FR-RS-BK-009" in out["reason"]


def test_connection_failure_marks_all(views):
    def down(messages, tools):
        raise typos.LLMError("연결 안 됨")
    out = run([FACT, FACT2], views, chat_fn=down)
    assert len(out) == 2 and all(x["source"] == "template" and "연결" in x["reason"] for x in out.values())


def test_no_llm_address_marks_all(views, monkeypatch):
    monkeypatch.delenv("QMO_LLM_URL", raising=False)
    out = run([FACT], views)
    assert out[FACT["key"]]["source"] == "template" and "QMO_LLM_URL" in out[FACT["key"]]["reason"]


def test_cache_and_fresh(views):
    fake = script(tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[]), tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[]))
    run([FACT], views, chat_fn=fake)
    run([FACT], views, chat_fn=fake)
    assert fake.calls == 1
    run([FACT], views, chat_fn=fake, fresh=[FACT["key"]])
    assert fake.calls == 2


def test_failure_not_cached(views):
    fake = script(text_only("글"), text_only("다듬기도 못 함"), tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[]))
    assert run([FACT], views, chat_fn=fake)[FACT["key"]]["source"] == "template"          # 에이전트 실패 + 다듬기 실패 → 틀 줄, 기억하지 않는다
    assert run([FACT], views, chat_fn=fake)[FACT["key"]]["source"] == "agent"


def test_note_reaches_prompt(views):
    fake = script(tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[]))
    out = run([dict(FACT, note="RQ ID 로 적어 달라")], views, chat_fn=fake)[FACT["key"]]
    assert "RQ ID 로 적어 달라" in json.dumps(fake.messages[0], ensure_ascii=False) and out["note"] == "RQ ID 로 적어 달라"


def test_prompt_tells_line_limit(views):
    """실제 문서에서 한도(300자)를 넘긴 줄이 나와 — 한도를 미리 알려 준다"""
    fake = script(tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[]))
    run([FACT], views, chat_fn=fake)
    assert "300자" in fake.messages[0][0]["content"]


def test_prompt_forbids_loc_codes(views):
    fake = script(tool("submit", line="DS-SED-RS-BK-001 의 출처 칸이 비어 있습니다.", quotes=[]))
    run([FACT], views, chat_fn=fake)
    assert "자리 코드" in fake.messages[0][0]["content"]


# ---------------------------------------------------------------- 다듬기 (11-25) — 에이전트가 못 쓴 줄은 틀 줄을 문장으로 다듬어 본다
GOOD = "‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ 항목에 출처가 빈칸이거나 TBD 인 곳이 1개 있습니다(DS-SED-RS-BK-001)."


def test_polish_after_limit(views):
    """읽기 한도에 닿으면 — 원문을 읽지 않고 틀 줄만 문장으로 다듬는다. 다듬은 줄은 틀 줄의 식별자·값·숫자를 그대로 가져야 쓴다"""
    fake = script(*[tool("search", words="예약")] * 7, text_only(GOOD))
    out = run([FACT], views, chat_fn=fake)[FACT["key"]]
    assert out["source"] == "agent" and out["text"] == "- " + GOOD and out["reason"] == ""
    assert len(out["looked"]) == 7 and "다듬기" in out["looked"][-1] and "한도" in out["looked"][-1]
    asked = fake.messages[-1]                                                  # 마지막 부름 = 다듬기: 도구 없이 틀 줄만 준다
    assert asked[-1]["role"] == "user" and FACT["template"].lstrip("- ") in asked[-1]["content"] and len(asked) == 2


def test_polish_after_verify_failure_and_rejected_polish_stays_template(views):
    bad = tool("submit", line="RQ-FR-RS-BK-009 가 없습니다.", quotes=[])
    out = run([FACT], views, chat_fn=script(bad, text_only(GOOD)))[FACT["key"]]
    assert out["source"] == "agent" and out["text"] == "- " + GOOD
    out = run([FACT], views, chat_fn=script(bad, text_only(GOOD.replace("1개", "3개"))), fresh=[FACT["key"]])[FACT["key"]]
    assert out["source"] == "template" and out["text"] == FACT["template"]
    assert "RQ-FR-RS-BK-009" in out["reason"] and "다듬기" in out["reason"] and "숫자" in out["reason"]


def test_polish_can_be_turned_off(views, monkeypatch):
    from qmo.config import CFG
    monkeypatch.setitem(CFG["opinion"], "polish", False)
    fake = script(*[tool("search", words="예약")] * 7, text_only(GOOD))
    out = run([FACT], views, chat_fn=fake, fresh=[FACT["key"]])[FACT["key"]]
    assert out["source"] == "template" and fake.calls == 7
