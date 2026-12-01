"""CI 의 '건너뜀이면 실패'(tests/strict_skips.py) — QMO_CI_STRICT=1 이면 건너뛴 시험이 하나라도 있을 때 실패로 끝난다.
Chrome·node 가 없어 화면·JS 시험이 건너뛰면 일부만 확인했는데도 ✓ 가 뜨는 것을 막는다."""
import os
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def run(tmp_path, body, strict):
    """임시 폴더의 시험 파일 하나를 strict_skips 를 켠 pytest 로 돌린다 → (끝난 코드, 찍은 글)"""
    (tmp_path / "test_x.py").write_text(body, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(TESTS), "QMO_CI_STRICT": "1" if strict else ""}
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "strict_skips", "-p", "no:cacheprovider", "test_x.py"],
                       cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


SKIP = 'import pytest\n\n\ndef test_a():\n    pytest.skip("없음")\n'


def test_strict_fails_when_something_skipped(tmp_path):
    code, out = run(tmp_path, SKIP, strict=True)
    assert code == 1 and "건너뛴 시험 1개" in out


def test_not_strict_allows_skip(tmp_path):
    assert run(tmp_path, SKIP, strict=False)[0] == 0


def test_strict_passes_when_nothing_skipped(tmp_path):
    assert run(tmp_path, "def test_a():\n    assert True\n", strict=True)[0] == 0


def test_strict_keeps_real_failures(tmp_path):
    body = SKIP + "\n\ndef test_b():\n    assert False\n"
    assert run(tmp_path, body, strict=True)[0] == 1
