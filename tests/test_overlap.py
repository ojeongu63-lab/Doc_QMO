"""겹침 계산 — 지적마다 같은 자리를 가리키는 다른 체크(overlap)와 잘린 자리의 전체(spots)"""
import pytest

from qmo import sample
from qmo.checks import run_checks, run_pair_checks
from qmo.checks.base import finding, place
from qmo.checks.overlap import attach
from qmo.config import CFG
from qmo.server import review

OWNER = {"doc": sample.DS_NAME, "check": "공통-06"}


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    """견본 쌍을 서버처럼 검토한 결과 docs (0 = 기본설계서, 1 = 상세설계서)"""
    root = tmp_path_factory.mktemp("ov")
    sample.make_pair(root / "샘플")
    return review(root, [f"샘플/{sample.AN_NAME}", f"샘플/{sample.DS_NAME}"])["docs"]


def checks_of(docs, i, check):
    return next(r for r in docs[i]["checks"] if r["id"] == check)


def F(docs, i, check, fi):
    return checks_of(docs, i, check)["findings"][fi]


def res(check, *findings):
    return {"id": check, "findings": list(findings)}


def fd(locs, spots=None, candidate=False, doc=None):
    """bad 자리 locs 를 가진 지적(doc = 다른 문서 자리면 그 파일 이름)"""
    return finding("t", "m", [place("w", x, "", True, doc) for x in locs], candidate=candidate, spots=spots)


def test_sample_strong_into_owner(docs):
    """견본 상세설계서: 시퀀스 항목 하나의 출처가 TBD — 그 칸만 가리킨 지적은 모두 공통-06 에 포함될 후보"""
    for check in ("상세-04", "상세-05", "상세-06", "추적-03"):
        assert F(docs, 1, check, 0)["overlap"]["into"] == OWNER, check
    assert F(docs, 1, "상세-05", 0)["overlap"]["total"] == 2
    assert "overlap" not in F(docs, 1, "상세-04", 1)          # 'SCD 출처 — 꼴 혼용' 은 TBD 칸이 아님
    assert "overlap" not in F(docs, 1, "추적-02", 0)          # 자리가 기본설계서 요구사항 줄 — 겹치는 지적 없음
    assert all("overlap" not in f for f in checks_of(docs, 0, "공통-17")["findings"])   # 자리 없는 지적


def test_sample_near_lists(docs):
    f = F(docs, 1, "공통-06", 1)                              # 4.2 … 의 출처 TBD 칸
    assert f["overlap"]["into"] is None                       # owner 자신은 대표 쪽
    assert [(x["check"], x["fi"], x["shared"]) for x in f["overlap"]["near"]] == [
        ("상세-04", 0, 1), ("상세-05", 0, 1), ("상세-06", 0, 1), ("추적-03", 0, 1)]
    assert all(x["doc"] == sample.DS_NAME for x in f["overlap"]["near"]) and f["overlap"]["more"] == 0
    assert "overlap" not in F(docs, 1, "공통-06", 2)          # 6.1 … (TBD) — 다른 체크가 안 가리킴


def test_sample_same_lists_every_finding_at_the_place(docs):
    """same — 같은 자리를 함께 가리킨 다른 체크의 지적 전체(문서·체크마다 지적 차례). '대표가 있다'를 자리로 가리는 데 쓴다(최종 검토)"""
    DS = sample.DS_NAME
    assert F(docs, 1, "상세-04", 0)["overlap"]["same"] == [            # 문서 연 차례 → 그 문서 결과의 체크 차례
        {"doc": DS, "check": "상세-05", "fis": [0]}, {"doc": DS, "check": "상세-06", "fis": [0]},
        {"doc": DS, "check": "공통-06", "fis": [1]}, {"doc": DS, "check": "추적-03", "fis": [0]}]
    assert {"doc": DS, "check": "공통-06", "fis": [0, 1]} in F(docs, 1, "상세-05", 0)["overlap"]["same"]   # 한 체크의 여러 지적은 한 묶음, 차례대로
    for d in docs:                                            # near 가 있으면 same 도 있고, near 는 same 의 일부(잘리지 않았으면 같음)
        for r in d["checks"]:
            for f in r["findings"]:
                o = f.get("overlap")
                if not o:
                    continue
                near = {(x["doc"], x["check"], x["fi"]) for x in o["near"]}
                same = {(g["doc"], g["check"], fi) for g in o["same"] for fi in g["fis"]}
                assert bool(near) == bool(same) and near <= same and len(same) == len(near) + o["more"]


def test_attach_does_not_change_checks(docs):
    """겹침 칸을 떼면 체크만 돌린 결과와 똑같다 — 판정·요약·지적 제목·문구·자리"""
    maps = [d["map"] for d in docs]
    plain = [run_checks(maps[0]), run_checks(maps[1]) + run_pair_checks(maps[0], maps[1])]
    strip = lambda rs: [(r["id"], r["verdict"], r["summary"], [(f["title"], f["message"], f["places"]) for f in r["findings"]]) for r in rs]
    assert [strip(d["checks"]) for d in docs] == [strip(rs) for rs in plain]


def test_attach_uses_spots_over_cut_places():
    own = fd(["p1"], spots=[[None, "p1"], [None, "p2"], [None, "p3"]])      # 화면 자리는 1곳, 전체는 3곳
    a, b = fd(["p3"]), fd(["p3", "p9"])
    attach([[res("공통-06", own), res("상세-04", a), res("상세-05", b)]], ["D.hwpx"])
    assert a["overlap"]["into"] == {"doc": "D.hwpx", "check": "공통-06"}
    assert b["overlap"]["into"] is None and [x["check"] for x in b["overlap"]["near"]] == ["공통-06", "상세-04"]


def test_candidates_and_placeless_get_nothing():
    own, cand, none = fd(["p1"]), fd(["p1"], candidate=True), fd([])
    attach([[res("공통-06", own), res("공통-13", cand), res("공통-17", none)]], ["D.hwpx"])
    assert "overlap" not in cand and "overlap" not in none and "overlap" not in own      # 후보는 견주는 쪽에도 안 낀다


def test_candidates_not_in_same():
    """후보(공통-13·14)는 near 처럼 same 에도 안 낀다"""
    own, cand, other = fd(["p1"]), fd(["p1"], candidate=True), fd(["p1"])
    attach([[res("공통-06", own), res("공통-13", cand), res("상세-04", other)]], ["D.hwpx"])
    assert own["overlap"]["same"] == [{"doc": "D.hwpx", "check": "상세-04", "fis": [0]}]
    assert other["overlap"]["same"] == [{"doc": "D.hwpx", "check": "공통-06", "fis": [0]}]
    assert "overlap" not in cand


def test_weak_only_checks_are_never_strong():
    """설정 weak_only 의 체크(공통-18)는 공통-06 이 자리를 모두 가리켜도 into 가 없다 — 같은 자리 정보는 그대로(사용자 결정 11-24)"""
    own, blue, other = fd(["p1"]), fd(["p1"]), fd(["p1"])
    attach([[res("공통-06", own), res("공통-18", blue), res("상세-04", other)]], ["D.hwpx"])
    assert blue["overlap"]["into"] is None
    assert [x["check"] for x in blue["overlap"]["near"]] == ["공통-06", "상세-04"]
    assert other["overlap"]["into"] == {"doc": "D.hwpx", "check": "공통-06"}                 # 다른 체크는 그대로 강한 후보
    assert "공통-18" in [x["check"] for x in own["overlap"]["near"]]                          # 대표 쪽에서도 여전히 보인다


def test_weak_only_absent_in_old_config(monkeypatch):
    """설정에 weak_only 가 없으면(옛 설정) 모든 체크가 전처럼 강한 후보가 될 수 있다"""
    monkeypatch.setitem(CFG, "overlap", {"owner": "공통-06"})
    own, blue = fd(["p1"]), fd(["p1"])
    attach([[res("공통-06", own), res("공통-18", blue)]], ["D.hwpx"])
    assert blue["overlap"]["into"] == {"doc": "D.hwpx", "check": "공통-06"}


def test_strong_prefers_home_doc_then_others():
    """쌍 체크 지적이 기본설계서 칸을 가리키면 대표는 기본설계서의 공통-06"""
    an_own, ds_own = fd(["p5"]), fd(["p7"])
    f = fd(["p5"], doc="AN.hwpx")                                           # 상세설계서 결과에 붙었지만 자리는 기본설계서
    attach([[res("공통-06", an_own)], [res("공통-06", ds_own), res("추적-05", f)]], ["AN.hwpx", "DS.hwpx"])
    assert f["overlap"]["into"] == {"doc": "AN.hwpx", "check": "공통-06"}
    assert f["overlap"]["same"] == [{"doc": "AN.hwpx", "check": "공통-06", "fis": [0]}]   # same 의 doc 도 파일 이름


def test_same_groups_by_doc_then_check():
    """same 차례 — 문서 연 차례, 그 문서 결과의 체크 차례. 한 체크의 지적은 한 묶음(지적 차례 오름)"""
    a = fd(["p1"])
    t3, t5a, t5b = (fd(["p1"], doc="AN.hwpx") for _ in range(3))           # 상세설계서 결과에 붙었지만 자리는 기본설계서의 p1
    attach([[res("공통-06", a)], [res("추적-05", t5a, t5b), res("추적-03", t3)]], ["AN.hwpx", "DS.hwpx"])
    assert a["overlap"]["same"] == [{"doc": "DS.hwpx", "check": "추적-05", "fis": [0, 1]}, {"doc": "DS.hwpx", "check": "추적-03", "fis": [0]}]
    assert t3["overlap"]["same"] == [{"doc": "AN.hwpx", "check": "공통-06", "fis": [0]}, {"doc": "DS.hwpx", "check": "추적-05", "fis": [0, 1]}]


def test_near_is_capped_and_sorted():
    f = fd(["p1", "p2"])
    others = [res(f"상세-0{i}", fd(["p1"])) for i in range(1, 7)] + [res("추적-03", fd(["p1", "p2"])), res("추적-04", fd(["p2"])), res("추적-05", fd(["p2"]))]
    attach([[res("공통-08", f)] + others], ["D.hwpx"])
    o = f["overlap"]
    assert len(o["near"]) == 8 and o["more"] == 1 and (o["near"][0]["check"], o["near"][0]["shared"]) == ("추적-03", 2)
    assert o["same"] == [{"doc": "D.hwpx", "check": r["id"], "fis": [0]} for r in others]     # same 은 자르지 않는다 — 아홉 모두, 체크 차례
