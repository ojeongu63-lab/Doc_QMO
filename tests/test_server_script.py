"""scripts/server.sh 는 .qmo.env 를 bash 로 읽지 않고(서버가 스스로 읽음) 포트만 본다 — 켤 때 준 QMO_PORT → .qmo.env 의 QMO_PORT → 8600"""
import os
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "server.sh"


def port(tmp_path, env_text=None, given=None):
    """스크립트를 tmp 저장소로 복사하고 .qmo.env 를 써서 'server.sh port' → (찍은 글, 오류 글)"""
    (tmp_path / "scripts").mkdir(exist_ok=True)
    shutil.copy(SCRIPT, tmp_path / "scripts" / "server.sh")
    f = tmp_path / ".qmo.env"
    if env_text is None:
        f.unlink(missing_ok=True)
    else:
        f.write_bytes(env_text.encode("utf-8"))
    env = {k: v for k, v in os.environ.items() if k != "QMO_PORT"}
    if given is not None:
        env["QMO_PORT"] = given
    r = subprocess.run(["bash", str(tmp_path / "scripts" / "server.sh"), "port"], env=env, capture_output=True, text=True, timeout=30)
    return r.stdout.strip(), r.stderr.strip()


def test_port_from_env_file(tmp_path):
    assert port(tmp_path)[0] == "8600"                                  # 설정 파일 없음
    assert port(tmp_path, "QMO_PORT=\n")[0] == "8600"
    assert port(tmp_path, "QMO_PORT=8601\r\n")[0] == "8601"              # 윈도우 메모장 줄 끝
    assert port(tmp_path, 'export QMO_PORT="8602"\n')[0] == "8602"


def test_port_given_at_start_wins(tmp_path):
    """켤 때 준 QMO_PORT 가 먼저 — 예전에는 설정 파일의 빈 'QMO_PORT=' 줄이 덮어썼다"""
    assert port(tmp_path, "QMO_PORT=\n", given="8700")[0] == "8700"
    assert port(tmp_path, "QMO_PORT=8601\n", given="8700")[0] == "8700"


def test_script_does_not_run_env_file_as_shell(tmp_path):
    """값에 띄어쓰기가 있어도 오류가 없다 — 예전에는 bash 가 '다라'를 명령으로 돌리려 했다"""
    out, err = port(tmp_path, "QMO_REVIEW_ORG=가나 다라\n")
    assert out == "8600" and err == ""


def test_port_line_reads_like_the_server(tmp_path):
    """스크립트가 QMO_PORT 줄을 서버(python-dotenv)와 똑같이 읽는다 — 줄 끝 메모, 따옴표 + 메모, 첫 줄 BOM"""
    assert port(tmp_path, "QMO_PORT=8601 # 다른 포트\n")[0] == "8601"
    assert port(tmp_path, 'QMO_PORT="8601" # memo\n')[0] == "8601"
    assert port(tmp_path, "﻿QMO_PORT=8601\r\n")[0] == "8601"
