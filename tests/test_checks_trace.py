"""추적-01~05 — 가짜 견본 한 쌍으로 쌍 체크가 붙는 곳과 자리의 문서 표시를 확인한다(실제 회사 문서는 쓰지 않음)."""
from qmo import sample
from qmo.checks import run_all, run_pair_checks
from qmo.docmap import link_pairs


def test_pair_checks_attach_to_detail_design_only(an, ds):
    maps = link_pairs([an[1], ds[1]])
    a_rs, d_rs = run_all(maps)
    trace = lambda rs: [r["id"] for r in rs if r["id"].startswith("추적-")]
    assert trace(a_rs) == [] and trace(d_rs) == [f"추적-0{n}" for n in range(1, 6)]   # 쌍 체크는 상세설계서 쪽에만
    assert trace(run_all([ds[1]])[0]) == []                                              # 짝 기본설계서가 없으면 쌍 체크 없음


def test_trace_verdicts_on_sample(an, ds):
    link_pairs([an[1], ds[1]])
    rs = {r["id"]: r for r in run_pair_checks(an[1], ds[1])}
    assert {k: r["verdict"] for k, r in rs.items()} == {
        "추적-01": "적합", "추적-02": "부적합", "추적-03": "부적합", "추적-04": "적합", "추적-05": "적합"}
    # 견본 상세설계서의 본문 출처에는 RQ-FR-RS-BK-003 이 없다 → 미반영 1개
    f = rs["추적-02"]["findings"][0]
    assert f["message"].startswith("미반영 1개 / 3개")
    assert {p["doc"] for p in f["places"]} <= {sample.AN_NAME, sample.DS_NAME}
    assert any(p["bad"] and p["doc"] == sample.AN_NAME for p in f["places"])          # 미반영 요구사항은 기본설계서 쪽 자리
    assert rs["추적-02"]["evidence"]["docs"] == {"기본설계서 요구사항": sample.AN_NAME,
                                                 "반영한 설계 항목(본문 출처)": sample.DS_NAME,
                                                 "본문 출처 밖 인용": sample.DS_NAME}
    assert all(p["doc"] == sample.DS_NAME for p in rs["추적-03"]["findings"][0]["places"])
