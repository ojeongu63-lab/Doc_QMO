"""회사 이름(.qmo.env 의 QMO_REVIEW_ORG)과 회사 양식의 안내 문장은 코드·문서에 옮겨 적지 않는다 — 양식 파일(templates/)에만 둔다"""
import subprocess
from pathlib import Path

import pytest
from dotenv import dotenv_values

from qmo.opinion import excel

ROOT = Path(__file__).resolve().parents[1]


def secrets():
    out = []
    env = ROOT / ".qmo.env"
    if env.exists():                                     # 서버(qmo.config.load_env)와 같게 python-dotenv 로 읽는다
        v = (dotenv_values(env, encoding="utf-8-sig").get("QMO_REVIEW_ORG") or "").strip()
        if v:
            out.append(v)
    if excel.FORM.exists():
        out += [x.strip() for x in excel.minor_intro().split("\n") if len(x.strip()) >= 15]
    return out


def test_company_texts_not_in_repo():
    words = secrets()
    if not words:
        pytest.skip(".qmo.env·양식이 없어 볼 것이 없음")
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    hits = []
    for f in filter(None, files):
        p = ROOT / f
        try:
            t = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        hits += [f"{f} ({len(w)}자 글)" for w in words if w in t]
    assert not hits, hits


def test_secrets_reads_org_like_the_server(tmp_path, monkeypatch):
    """회사 이름을 서버(python-dotenv)와 똑같이 읽는다 — 따옴표·export·줄 끝 메모·첫 줄 BOM 이 있어도 이름 그대로 찾는다"""
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    (tmp_path / ".qmo.env").write_bytes('﻿export QMO_REVIEW_ORG="가나회사" # 메모\r\n'.encode("utf-8"))
    assert "가나회사" in secrets()
