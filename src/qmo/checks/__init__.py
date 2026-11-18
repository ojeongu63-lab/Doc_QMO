"""검토 체크 — 문서 지도를 보고 판정한다.

    from qmo.checks import run_checks
    results = run_checks(문서_지도)      # 그 문서 종류의 체크를 모두 돌린 결과 목록
"""
from . import basic, detail  # noqa: F401  — 체크 등록
from .base import CHECKS, run_checks

__all__ = ["CHECKS", "run_checks"]
