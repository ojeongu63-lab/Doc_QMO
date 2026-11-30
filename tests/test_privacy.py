"""회사 이름(.qmo.env 의 QMO_REVIEW_ORG)과 회사 양식의 안내 문장은 코드·문서에 옮겨 적지 않는다 — 양식 파일(templates/)에만 둔다"""
import subprocess
from pathlib import Path

import pytest

from qmo.opinion import excel

ROOT = Path(__file__).resolve().parents[1]


def secrets():
    out = []
    env = ROOT / ".qmo.env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("QMO_REVIEW_ORG="):
                v = line.split("=", 1)[1].strip()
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
