"""이름·표기 지적의 맞출 글(align) — 자체수정을 누르면 수정 전·후를 미리 채우는 바탕(설계: 2026-11-20-자체수정-미리채움-design.md)"""
import copy

from qmo.checks import CHECKS
from qmo.checks.base import align_of
from qmo.docmap import link_pairs

from test_checks_basic import an_doc


def test_align_of_ref_options_and_dedup():
    a = align_of([("s0/p1", None, "가 나", True), ("s0/p2", None, "가나", False), ("s0/p3", None, "가나", False),
                  ("s0/p1", None, "가 나", True)])
    assert a["ref"] == "가나" and a["options"] == ["가나", "가 나"]
    assert a["places"] == [{"loc": "s0/p1", "doc": None, "text": "가 나"}, {"loc": "s0/p2", "doc": None, "text": "가나"},
                           {"loc": "s0/p3", "doc": None, "text": "가나"}]


def test_align_of_no_ref_when_tie_or_no_good():
    assert align_of([("a", None, "x", True), ("b", None, "y", True)])["ref"] is None
    assert align_of([("a", None, "x", True), ("b", None, "y", False), ("c", None, "z", False)])["ref"] is None
    assert align_of([("a", None, "x", True), ("b", None, "x", False)]) is None              # 갈래 하나
    assert align_of([("a", None, "", True), ("b", None, "x", False)]) is None               # 빈 글 빼면 하나
    assert align_of([(None, None, "x", True), ("b", None, "y", False)]) is None              # 자리 없는 글은 뺌


def test_b01_align(tmp_path):
    f1, f2 = an_doc(tmp_path, table_names={"RQ-FR-RS-BK-001": "예약 요청 받기"},
                    trace_names={"RQ-FR-RS-BK-002": "예약취소"})["기본-01"]["findings"]
    assert f1["align"]["ref"] == "예약 요청 접수" and "예약 요청 받기" in f1["align"]["options"]
    assert [p["text"] for p in f1["align"]["places"] if p["text"] != "예약 요청 접수"] == ["예약 요청 받기"]
    assert f2["align"]["ref"] == "예약 취소" and f2["align"]["options"] == ["예약 취소", "예약취소"]


def test_align_keeps_raw_text(tmp_path):
    f = an_doc(tmp_path, table_names={"RQ-FR-RS-BK-001": "예약  요청 받기"})["기본-01"]["findings"][0]   # 두 칸 띄움이 든 다른 이름
    assert [p["text"] for p in f["places"] if p["bad"]] == ["예약 요청 받기"]         # 자리 글(화면용)은 한 칸으로 줄어든다
    assert "예약  요청 받기" in [p["text"] for p in f["align"]["places"]]          # align 은 원래 글 — 수정 전으로 원문에서 찾힌다


def test_b03_align(tmp_path):
    f = an_doc(tmp_path, sources={"RQ-FR-RS-BK-002": "운영개념기술서 3 장"})["기본-03"]["findings"][0]
    assert f["align"]["ref"] is None and f["align"]["options"] == ["운영개념기술서 3 장", "운영개념기술서 3장"]
    merged = [[{"text": "운영개념기술서 4장", "rs": 2}, "RQ-FR-RS-BK-001", "예약 요청 접수"],
              [None, "RQ-FR-RS-BK-002", "예약 취소"], ["운영개념기술서 3장", "RQ-FR-RS-BK-003", "예약 현황 조회"]]
    g = an_doc(tmp_path, trace_rows=merged)["기본-03"]["findings"]
    assert g and all("align" not in x for x in g)                                # 합친 칸은 원래 글을 알 수 없음


def test_t05_align(an, ds):
    """견본 쌍 지도를 메모리에서 바꿔 본다(가짜 상세설계서 파일은 만들지 않음)"""
    a, d = copy.deepcopy(an[1]), copy.deepcopy(ds[1])
    link_pairs([a, d])
    row = next(r for r in d["lists"]["ds_appendix"] if "group" not in r and r.get("rq_name") and len(r.get("rq_ids", [])) == 1)
    orig = row["rq_name"]
    row["rq_name"] = orig + " 기능"
    f = next(x for x in CHECKS["추적-05"]["fn"](a, d)["findings"] if x["message"].startswith("명칭 불일치"))
    assert f["align"]["ref"] == orig and orig + " 기능" in f["align"]["options"]
    assert {p["doc"] for p in f["align"]["places"]} == {a["file"]["name"], d["file"]["name"]}


def test_align_groups_by_spacing_form():
    """칸 안 줄바꿈·두 칸 띄움만 다른 글은 같은 글로 본다(form_diff 와 같게) — 기준이 사라지거나 틀린 단추가 나오지 않게. 수정 전은 원래 글(최종 검토)"""
    a = align_of([("a", None, "예약 요청\n접수", False), ("b", None, "예약 요청 접수", False), ("c", None, "예약요청 접수", True)])
    assert a["ref"] == "예약 요청 접수" and a["options"] == ["예약 요청 접수", "예약요청 접수"]
    assert [p["text"] for p in a["places"]] == ["예약 요청\n접수", "예약 요청 접수", "예약요청 접수"]
    assert align_of([("a", None, "가  나", True), ("b", None, "가 나", False)]) is None        # 두 칸 띄움만 다르면 갈래 하나
