"""서버 설정 파일(.qmo.env) 읽기와 포트 — 서버(qmo serve)가 켜질 때 스스로 읽는다(어느 운영체제·폴더든).
읽기는 python-dotenv 가 하고, 여기서는 우리가 기대하는 꼴을 모두 그대로 읽는지 확인한다."""
import os

import pytest

from qmo.config import load_env

NAMES = ["QMO_T_URL", "QMO_T_ORG", "QMO_T_QUOTE", "QMO_T_EMPTY", "QMO_T_SHELL", "QMO_PORT"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """시험이 넣은 환경 변수를 시험마다 지운다"""
    for k in NAMES:
        monkeypatch.setenv(k, "")
        monkeypatch.delenv(k)
    yield
    for k in NAMES:
        os.environ.pop(k, None)


def env_file(tmp_path, text):
    p = tmp_path / ".qmo.env"
    p.write_text(text, encoding="utf-8", newline="")
    return p


def test_reads_values_and_skips_comments(tmp_path):
    p = env_file(tmp_path, "# 주석\n\nQMO_T_URL=http://llm.invalid/v1\nexport QMO_T_ORG = 검토 기관\n"
                           'QMO_T_QUOTE="따옴표 값"\nQMO_T_EMPTY=\n잘못된 줄\n')
    assert load_env(p) == ["QMO_T_URL", "QMO_T_ORG", "QMO_T_QUOTE", "QMO_T_EMPTY"]
    assert os.environ["QMO_T_URL"] == "http://llm.invalid/v1"
    assert os.environ["QMO_T_ORG"] == "검토 기관"                 # 띄어쓰기 그대로
    assert os.environ["QMO_T_QUOTE"] == "따옴표 값"
    assert os.environ["QMO_T_EMPTY"] == ""                       # 빈 값은 빈 글(QMO 코드는 '설정 안 함'으로 다룸)


def test_value_with_equals_and_trailing_memo(tmp_path):
    p = env_file(tmp_path, 'QMO_T_URL=http://x/v1?a=b # 메모\nQMO_T_QUOTE="가 # 나"\n')
    load_env(p)
    assert os.environ["QMO_T_URL"] == "http://x/v1?a=b"
    assert os.environ["QMO_T_QUOTE"] == "가 # 나"


def test_value_given_at_start_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("QMO_T_SHELL", "켤 때 준 값")
    assert load_env(env_file(tmp_path, "QMO_T_SHELL=파일 값\n")) == []
    assert os.environ["QMO_T_SHELL"] == "켤 때 준 값"


def test_empty_value_given_at_start_is_kept(tmp_path, monkeypatch):
    """켤 때 일부러 비운 값은 그대로 둔다(python-dotenv 방식)"""
    monkeypatch.setenv("QMO_T_URL", "")
    load_env(env_file(tmp_path, "QMO_T_URL=http://llm.invalid/v1\n"))
    assert os.environ["QMO_T_URL"] == ""


def test_missing_file_does_nothing(tmp_path):
    assert load_env(tmp_path / "없음.env") == []


def test_reads_notepad_file(tmp_path):
    """윈도우 메모장 — 맨 앞 BOM, 줄 끝 CR"""
    p = tmp_path / ".qmo.env"
    p.write_bytes("\ufeffQMO_T_URL=http://llm.invalid/v1\r\nQMO_T_ORG=기관\r\n".encode("utf-8"))
    assert load_env(p) == ["QMO_T_URL", "QMO_T_ORG"]
    assert os.environ["QMO_T_URL"] == "http://llm.invalid/v1" and os.environ["QMO_T_ORG"] == "기관"


# ---------------------------------------------------------------- 포트와 켤 때 알림
def test_server_port(tmp_path):
    from qmo.config import server_port
    assert server_port() == 8600                                  # 아무것도 없으면 8600
    load_env(env_file(tmp_path, "QMO_PORT=8601\n"))
    assert server_port() == 8601                                  # .qmo.env 의 QMO_PORT
    assert server_port(8700) == 8700                              # 켤 때 준 --port 가 먼저
    os.environ["QMO_PORT"] = "팔천"
    with pytest.raises(SystemExit):
        server_port()


def start_with(monkeypatch, tmp_path, text, capsys):
    """설정 파일을 tmp 로 바꾸고 server.start 를 부른다(진짜 서버는 켜지 않음) → (찍힌 글, serve 가 받은 인자)"""
    from qmo import config, server
    p = env_file(tmp_path, text)
    monkeypatch.setattr(config, "ENV_PATH", p)
    monkeypatch.setattr(server, "ENV_PATH", p)
    for k in ("QMO_LLM_URL", "QMO_LLM_MODEL", "QMO_REVIEW_ORG"):
        monkeypatch.delenv(k, raising=False)
    got = []
    monkeypatch.setattr(server, "serve", lambda *a: got.append(a))
    server.start("127.0.0.1")
    for k in ("QMO_LLM_URL", "QMO_LLM_MODEL", "QMO_REVIEW_ORG"):
        os.environ.pop(k, None)
    return capsys.readouterr().out, got


def test_start_reads_env_and_tells_names_only(monkeypatch, tmp_path, capsys):
    out, got = start_with(monkeypatch, tmp_path, "QMO_LLM_URL=http://비밀.invalid/v1\nQMO_REVIEW_ORG=기관명비밀\n", capsys)
    assert "설정된 것: QMO_LLM_URL, QMO_REVIEW_ORG" in out
    assert "비밀" not in out                                       # 값은 찍지 않는다
    assert got == [("127.0.0.1", 8600, None)]


def test_start_warns_without_llm_url(monkeypatch, tmp_path, capsys):
    out, _ = start_with(monkeypatch, tmp_path, "", capsys)
    assert "사내 LLM 주소(QMO_LLM_URL)가 없어 오탈자 검사와 의견서 '에이전트로 쓰기'는 쓸 수 없음" in out


def test_non_utf8_file_stops_with_clear_message(tmp_path):
    """예전 윈도우 메모장의 'ANSI'(한글은 CP949)로 저장하면 알아들을 수 있는 말로 멈춘다(값은 찍지 않음)"""
    p = tmp_path / ".qmo.env"
    p.write_bytes("QMO_T_ORG=가나기관\r\n".encode("cp949"))
    with pytest.raises(SystemExit) as e:
        load_env(p)
    assert "UTF-8" in str(e.value) and "가나" not in str(e.value)
