"""CI 작업 설정(.github/workflows/test.yml) — GitHub 의 우분투 컴퓨터에서, 읽기 권한만으로, 엄격하게 돈다"""
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "test.yml"


def test_ci_runs_on_push_and_pull_request():
    t = WF.read_text(encoding="utf-8")
    assert "push:" in t and "branches: [main]" in t and "pull_request:" in t
    assert "pull_request_target" not in t                # 남의 PR 에 쓰기 권한·비밀 값을 주는 방식은 쓰지 않는다


def test_ci_runs_on_github_machine_with_read_only_token():
    t = WF.read_text(encoding="utf-8")
    assert "runs-on: ubuntu-latest" in t and "self-hosted" not in t   # 내 컴퓨터에서 남의 코드가 돌지 않게
    assert "permissions:\n  contents: read" in t


def test_ci_is_strict():
    t = WF.read_text(encoding="utf-8")
    assert 'QMO_CI_STRICT: "1"' in t                     # 건너뛴 시험이 있으면 실패(tests/strict_skips.py)


def test_ci_stops_when_lockfile_is_stale():
    """uv.lock 이 pyproject.toml 과 어긋나면 설치에서 멈춘다 — --frozen 은 잠금 파일을 보지 않고 그대로 깔아
    uv.lock 을 빠뜨린 커밋도 통과시킨다"""
    t = WF.read_text(encoding="utf-8")
    assert "uv sync --locked" in t and "--frozen" not in t
