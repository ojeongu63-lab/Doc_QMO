"""CI 에서 '건너뜀이면 실패' — 환경 변수 QMO_CI_STRICT=1 일 때만.

화면 시험은 Chrome, JS 시험은 node 가 없으면 건너뛴다. 평소에는 괜찮지만 CI 에서 건너뛰면
일부만 확인했는데도 ✓ 가 뜬다. 그래서 CI(.github/workflows/test.yml)는 이 값을 켜고, 건너뛴 시험이 있으면 실패로 끝낸다.
tests/conftest.py 가 이 훅을 가져와 등록한다.
"""
import os


def pytest_sessionfinish(session, exitstatus):
    if os.environ.get("QMO_CI_STRICT") != "1" or session.exitstatus != 0:
        return
    tr = session.config.pluginmanager.get_plugin("terminalreporter")
    n = len(tr.stats.get("skipped", [])) if tr else 0
    if n:
        session.exitstatus = 1
        msg = f"[CI] 건너뛴 시험 {n}개 — CI 에서는 모든 시험이 돌아야 합니다(Chrome·node 를 확인하세요)"
        if tr:
            tr.write_line(msg, red=True)
        else:
            print(msg)
