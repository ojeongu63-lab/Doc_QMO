"""의견서 화면 계산(viewer/ui/opinion_core.js)을 node 로 시험한다 — 시험 내용은 tests/js/opinion_core.test.js"""
import shutil
import subprocess
from pathlib import Path

import pytest

TEST = Path(__file__).with_name("js") / "opinion_core.test.js"


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음")
def test_opinion_core():
    r = subprocess.run(["node", str(TEST)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
