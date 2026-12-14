"""올라가는 파일(git ls-files)에 넣지 않는 것 — 검토기관 이름(.qmo.env 의 QMO_REVIEW_ORG), 양식의 안내 문장(templates/ 에만 둔다),
숨길 낱말(.private_words — 한 줄에 하나, git 에 올리지 않는 파일), 사설 IP 주소(사내 서버 주소 같은 것)"""
import re
import subprocess
from pathlib import Path

import pytest
from dotenv import dotenv_values

from qmo.opinion import excel

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "documents", "out", ".pytest_cache", "__pycache__"}
FORM_SOURCE = "scripts/make_form.py"            # 견본 양식의 글이 있는 곳
SELF = "tests/test_privacy.py"
PRIVATE_IP = re.compile(r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}(?![\d.])")


def repo_files():
    """올라가는 파일 — git 저장소면 git ls-files, 아직 아니면(git init 전) 폴더를 훑는다(SKIP_DIRS 빼고)"""
    r = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
    files = [f for f in r.stdout.split("\n") if f] if r.returncode == 0 else []
    if not files:
        files = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
                 if p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts) and p.name != ".private_words"]
    out = []
    for f in files:
        try:
            out.append((f, (ROOT / f).read_text(encoding="utf-8")))
        except (UnicodeDecodeError, OSError):
            continue
    return out


def secrets():
    out = []
    env = ROOT / ".qmo.env"
    if env.exists():                                     # 서버(qmo.config.load_env)와 같게 python-dotenv 로 읽는다
        v = (dotenv_values(env, encoding="utf-8-sig").get("QMO_REVIEW_ORG") or "").strip()
        if v:
            out.append(v)
    words = ROOT / ".private_words"
    if words.exists():
        out += [x.strip() for x in words.read_text(encoding="utf-8-sig").split("\n") if x.strip() and not x.startswith("#")]
    return out + form_lines()


def form_lines():
    """양식(B3)의 안내 문장 — 견본 양식을 만드는 scripts/make_form.py 에만 있어야 한다"""
    return [x.strip() for x in excel.minor_intro().split("\n") if len(x.strip()) >= 15] if excel.FORM.exists() else []


def test_company_texts_not_in_repo():
    words, form = secrets(), set(form_lines())
    if not words:
        pytest.skip(".qmo.env·.private_words·양식이 없어 볼 것이 없음")
    hits = [f"{f} ({len(w)}자 글)" for f, t in repo_files() for w in words
            if w in t and not (f == FORM_SOURCE and w in form)]          # 낱말 자체는 찍지 않는다
    assert not hits, hits


def test_no_private_ip_in_repo():
    hits = [f"{f}:{t[:m.start()].count(chr(10)) + 1}" for f, t in repo_files() if f != SELF
            for m in PRIVATE_IP.finditer(t)]                              # 이 파일은 패턴 시험의 예시 주소가 있어 뺀다
    assert not hits, hits


def test_private_ip_pattern():
    found = PRIVATE_IP.findall("10.1.2.3 · 192.168.0.1 · 172.20.5.6 · 172.32.0.1 · 8.8.8.8 · v1.10.2.3.4 · 3.10.0.1")
    assert found == ["10.1.2.3", "192.168.0.1", "172.20.5.6"]


def test_secrets_reads_org_like_the_server(tmp_path, monkeypatch):
    """검토기관 이름을 서버(python-dotenv)와 똑같이 읽는다 — 따옴표·export·줄 끝 메모·첫 줄 BOM 이 있어도 이름 그대로 찾는다"""
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    (tmp_path / ".qmo.env").write_bytes('﻿export QMO_REVIEW_ORG="가나회사" # 메모\r\n'.encode("utf-8"))
    assert "가나회사" in secrets()


def test_secrets_reads_private_words(tmp_path, monkeypatch):
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    (tmp_path / ".private_words").write_text("# 메모 줄\n가나다\n\n라마 바사\n", encoding="utf-8")
    assert {"가나다", "라마 바사"} <= set(secrets()) and "# 메모 줄" not in secrets()
