"""검토 체크 — 문서 지도를 보고 판정한다.

    from qmo.checks import run_checks, run_all
    results = run_checks(문서_지도)      # 그 문서 종류의 체크를 모두 돌린 결과 목록
    per_doc = run_all(문서_지도들)        # 문서마다 결과 목록 — 상세설계서에는 짝과의 쌍 체크(추적-01~05)도 붙음
"""
from . import basic, detail, trace  # noqa: F401  — 체크 등록
from .base import CHECKS, run_all, run_checks, run_pair_checks

__all__ = ["CHECKS", "run_all", "run_checks", "run_pair_checks"]
