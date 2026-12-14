"""CI 작업 설정(.gitea/workflows/test.yml) — 공개 저장소라 남의 합치기 요청(PR)으로는 돌지 않고, 이 컴퓨터의 실행기에서 엄격하게 돈다"""
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".gitea" / "workflows" / "test.yml"


def test_ci_runs_only_on_push_to_main():
    t = WF.read_text(encoding="utf-8")
    assert "push:" in t and "branches: [main]" in t
    assert "pull_request" not in t                       # 남의 코드가 이 컴퓨터에서 실행되지 않게


def test_ci_runs_on_this_computer_strictly():
    t = WF.read_text(encoding="utf-8")
    assert "runs-on: self-hosted" in t and 'QMO_CI_STRICT: "1"' in t
    assert "uses:" not in t                              # actions/checkout 등은 node 20 이 필요 — 이 컴퓨터는 node 10


def test_ci_stops_when_lockfile_is_stale():
    """uv.lock 이 pyproject.toml 과 어긋나면 설치에서 멈춘다 — --frozen 은 잠금 파일을 보지 않고 그대로 깔아
    uv.lock 을 빠뜨린 커밋도 통과시킨다(12-14 설명서 대조에서 찾음)"""
    t = WF.read_text(encoding="utf-8")
    assert "uv sync --locked" in t and "--frozen" not in t
