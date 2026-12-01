"""설정값 읽기 — src/qmo/config.toml(검토 규칙)과 저장소 맨 위의 .qmo.env(서버 설정)"""
import os
import tomllib
from pathlib import Path

from dotenv import dotenv_values

CONFIG_PATH = Path(__file__).with_name("config.toml")
ENV_PATH = Path(__file__).resolve().parents[2] / ".qmo.env"      # 저장소 맨 위 — 어느 폴더에서 켜든 같은 파일


def load(path=None):
    with open(path or CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


def load_env(path=None):
    """.qmo.env 의 'KEY=값' 을 환경 변수로 넣는다 → 넣은 이름 목록(파일이 없으면 []).
    읽기는 python-dotenv(주석·export·따옴표·줄 끝 메모·윈도우 메모장 꼴). 이미 있는 이름은 그대로 둔다 — 켤 때 준 값이 먼저."""
    p = Path(path or ENV_PATH)
    if not p.is_file():
        return []
    try:
        values = dotenv_values(p, encoding="utf-8-sig")
    except UnicodeDecodeError:                  # 예전 윈도우 메모장의 'ANSI'(한글은 CP949) 등 — 값은 알리지 않는다
        raise SystemExit(f"{p.name} 를 UTF-8 로 저장해 주세요(메모장: 다른 이름으로 저장 → 인코딩 'UTF-8')") from None
    done = []
    for key, value in values.items():
        if value is None or key in os.environ:
            continue
        os.environ[key] = value
        done.append(key)
    return done


def server_port(port=None):
    """서버 포트 — 켤 때 준 --port, 없으면 환경 변수(.qmo.env 포함) QMO_PORT, 없으면 8600"""
    if port:
        return int(port)
    v = (os.environ.get("QMO_PORT") or "").strip()
    if not v:
        return 8600
    if not v.isdigit():
        raise SystemExit(f"QMO_PORT 는 숫자여야 합니다: {v!r} (.qmo.env 를 고치세요)")
    return int(v)


CFG = load()
