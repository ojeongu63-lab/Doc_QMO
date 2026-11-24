"""검토의견서 틀 초안('가', opinion/rows.py) — 문서마다 구역, 체크마다 한 행, 마이너·의견 없음 행"""
import pytest

from qmo import sample
from qmo.agent.docview import DocView
from qmo.checks import CHECKS
from qmo.opinion.rows import build, load_sentences, minor_line, template_line
from qmo.server import review

INTRO = "마이너 안내(시험)"


@pytest.fixture(scope="module")
def rv(tmp_path_factory):
    """견본 쌍을 서버처럼 검토한 결과 → (요청 docs, DocView 들, 검토 결과 docs)"""
    root = tmp_path_factory.mktemp("op")
    sample.make_pair(root / "샘플")
    ds = review(root, [f"샘플/{sample.AN_NAME}", f"샘플/{sample.DS_NAME}"])["docs"]
    meta = [{"path": d["path"], "file": d["map"]["file"]["name"], "docno": d["map"]["file"]["docno"],
             "title": d["map"]["file"]["title"], "kind": d["map"]["kind"], "name": d["name"]} for d in ds]
    return meta, [DocView(d["blocks"], d["map"]) for d in ds], ds


@pytest.fixture(scope="module")
def S():
    return load_sentences()


def it(rv, doc_i, check, fi, choice, note="", before="", after="", loc=None, loc_doc=None):
    """검토 결과의 지적 하나 → 브라우저가 보내는 item"""
    r = next(x for x in rv[2][doc_i]["checks"] if x["id"] == check)
    f = r["findings"][fi]
    first = next((p for p in f["places"] if p["bad"] and p["loc"]), None) or next((p for p in f["places"] if p["loc"]), None)
    return {"key": f"{check}|{f['title']}|{f['message']}|{fi}", "doc": doc_i, "check": check, "check_name": r["name"],
            "choice": choice, "note": note, "before": before, "after": after,
            "loc": loc if loc is not None else (first["loc"] if first else None), "loc_doc": loc_doc,
            "title": f["title"], "message": f["message"], "places": f["places"]}


def test_sections_an_first_and_none_row(rv, S):
    secs = build(rv[0], [it(rv, 1, "상세-04", 0, "검토사항O")], rv[1], INTRO, S)
    assert [s["title"] for s in secs] == ["1. 가상 예약 기능 기본설계서 검토 의견", "2. 가상 예약 기능 상세설계서 검토 의견"]
    assert [s["docno"] for s in secs] == ["XYZ-AN-001", "XYZ-DS-001"]
    none = secs[0]["rows"]
    assert len(none) == 1 and none[0]["kind"] == "none" and none[0]["no"] == "1-1"
    assert none[0]["head"] == "검토 결과 별도 의견 없습니다." and none[0]["state"] == "닫힘" and none[0]["lines"] == []
    assert none[0]["key"] == "XYZ-AN-001|none|"


def test_sections_follow_kind_not_request_order(rv, S):
    meta, views = list(reversed(rv[0])), list(reversed(rv[1]))
    secs = build(meta, [], views, INTRO, S)
    assert [s["docno"] for s in secs] == ["XYZ-AN-001", "XYZ-DS-001"]


def test_one_row_per_check_with_count(rv, S):
    secs = build(rv[0], [it(rv, 1, "상세-04", 0, "검토사항O"), it(rv, 1, "상세-04", 1, "검토사항O")], rv[1], INTRO, S)
    r = secs[1]["rows"]
    assert len(r) == 1 and r[0]["no"] == "2-1" and "2건" in r[0]["head"] and len(r[0]["lines"]) == 2
    assert r[0]["key"] == "XYZ-DS-001|opinion|상세-04" and r[0]["state"] == "열림" and r[0]["request"]
    assert r[0]["check"] == "상세-04" and r[0]["check_name"] == "출처 기입 양식"
    assert [f["doc"] for f in r[0]["findings"]] == [1, 1]
    ln = r[0]["lines"][0]
    assert ln["source"] == "template" and ln["text"] == ln["template"] and ln["reason"] == "" and ln["looked"] == []


def test_template_line_format_and_note(rv):
    a = it(rv, 1, "상세-04", 0, "검토사항O")
    b = it(rv, 1, "상세-04", 0, "검토사항O", note="RQ ID 로 적어 달라")
    assert template_line(a, rv[1], 1) == "- ‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ — 빈칸·TBD 1개: DS-SED-RS-BK-001"
    assert template_line(b, rv[1], 1).endswith(" — RQ ID 로 적어 달라")
    c = it(rv, 1, "상세-05", 0, "검토사항O")
    assert template_line(c, rv[1], 1).startswith("- ‘4.1 시퀀스 설계 목록’ 목록 관련 요구사항 — ")
    d = it(rv, 1, "공통-17", 0, "검토사항O")                                     # 자리 없음
    assert template_line(d, rv[1], 1).startswith("- 식별자 형식 표 — 표 없음")


def test_minor_row_first_and_numbering(rv, S):
    fx = it(rv, 1, "공통-06", 2, "자체수정", before="데이터 모델링(TBD)", after="데이터 모델링", loc="s0/p31")
    secs = build(rv[0], [fx, it(rv, 1, "상세-04", 0, "검토사항O")], rv[1], INTRO, S)
    r = secs[1]["rows"]
    assert [x["kind"] for x in r] == ["minor", "opinion"] and [x["no"] for x in r] == ["2-1", "2-2"]
    assert r[0]["head"] == INTRO and r[0]["request"] == "" and r[0]["key"] == "XYZ-DS-001|minor|"
    assert r[0]["lines"][0]["text"] == "- ‘6.1 데이터 모델링(TBD)’ TBD·미작성 ('데이터 모델링(TBD)' → '데이터 모델링')"
    assert minor_line(fx, rv[1], "오탈자").startswith("- ‘6.1 데이터 모델링(TBD)’ 오탈자 (")


def test_minor_without_text(rv, S):
    fx = it(rv, 1, "공통-06", 2, "자체수정", loc="s0/p31")
    assert build(rv[0], [fx], rv[1], INTRO, S)[1]["rows"][0]["lines"][0]["text"].endswith("(수정 내용 미기재)")


def test_pair_fix_goes_to_doc_of_place_and_pair_opinion_to_ds(rv, S):
    an_file = rv[0][0]["file"]
    fx = it(rv, 1, "추적-02", 0, "자체수정", before="a", after="b", loc="s0/p14/tbl0/r4c0", loc_doc=an_file)
    op = it(rv, 1, "추적-02", 0, "검토사항O")
    secs = build(rv[0], [fx, op], rv[1], INTRO, S)
    assert secs[0]["rows"][0]["kind"] == "minor" and "‘2.1 요구사항 목록’" in secs[0]["rows"][0]["lines"][0]["text"]
    assert [x["kind"] for x in secs[1]["rows"]] == ["opinion"]
    assert secs[1]["rows"][0]["lines"][0]["text"].startswith("- 기본설계서 ‘2.1 요구사항 목록’")


def test_ignores_x_and_sentences_cover_all_checks(rv, S):
    assert build(rv[0], [it(rv, 1, "상세-04", 0, "검토사항X")], rv[1], INTRO, S)[1]["rows"][0]["kind"] == "none"
    assert set(S["checks"]) == set(CHECKS)                                         # 33개 모두, 없는 ID 없음
    assert all("{n}" in (v.get("head") or S["default"]["head"]) for v in S["checks"].values())
    assert S["none"] == "검토 결과 별도 의견 없습니다."


def test_minor_line_per_fix_and_doc(rv, S):
    """자체수정은 고칠 자리마다 한 줄, 그 자리가 있는 문서의 구역에(11-23)"""
    an_file, ds_file = rv[0][0]["file"], rv[0][1]["file"]
    fx = dict(it(rv, 1, "추적-02", 0, "자체수정"), fixes=[
        {"loc": "s0/p31", "doc": ds_file, "before": "데이터 모델링(TBD)", "after": "데이터 모델링"},
        {"loc": "s0/p14/tbl0/r4c0", "doc": an_file, "before": "가", "after": "나"}])
    secs = build(rv[0], [fx], rv[1], INTRO, S)
    an_rows, ds_rows = secs[0]["rows"], secs[1]["rows"]
    assert an_rows[0]["kind"] == "minor" and [l["text"] for l in an_rows[0]["lines"]] == [
        "- ‘2.1 요구사항 목록’ 정방향 커버리지 (기본 → 상세) ('가' → '나')"]
    assert ds_rows[0]["kind"] == "minor" and ds_rows[0]["lines"][0]["text"].startswith("- ‘6.1 데이터 모델링(TBD)’ ")
    keys = [an_rows[0]["lines"][0]["key"], ds_rows[0]["lines"][0]["key"]]
    assert len(set(keys)) == 2 and all(k.startswith(fx["key"] + "@") for k in keys)          # 줄 열쇠는 자리마다
    assert an_rows[0]["findings"] == [{"doc": 1, "key": fx["key"]}]


def test_minor_empty_fixes(rv, S):
    fx = dict(it(rv, 1, "상세-04", 0, "자체수정"), fixes=[])
    line = build(rv[0], [fx], rv[1], INTRO, S)[1]["rows"][0]["lines"][0]["text"]
    assert line == "- SED 출처 — 빈칸·TBD 출처 기입 양식 (수정 내용 미기재)"


def name(cid):
    """의견서에는 체크 번호 없이 이름만 적는다(받는 기관은 번호를 모른다)"""
    return CHECKS[cid]["name"]


def test_folds_add_together_sentence(rv, S):
    items = [it(rv, 1, "공통-06", 1, "검토사항O")]
    folds = [{"doc": 1, "check": c, "check_name": CHECKS[c]["name"], "into_doc": 1, "into_check": "공통-06"} for c in ("추적-03", "상세-04", "상세-04")]
    row = next(r for s in build(rv[0], items, rv[1], INTRO, S, folds) for r in s["rows"] if r["check"] == "공통-06")
    assert row["together"] == f"이 사항은 {name('상세-04')}·{name('추적-03')} 검토에서도 함께 검출되었으며, 위 사항을 조치하면 함께 해결됩니다."
    assert [r["check"] for s in build(rv[0], items, rv[1], INTRO, S, folds) for r in s["rows"] if r["kind"] == "opinion"] == ["공통-06"]


def test_no_folds_no_sentence(rv, S):
    rows = [r for s in build(rv[0], [it(rv, 1, "공통-06", 1, "검토사항O")], rv[1], INTRO, S) for r in s["rows"] if r["kind"] == "opinion"]
    assert rows[0]["together"] == ""


def test_together_names_other_doc(rv, S):
    """포함된 지적이 다른 문서 구역 것이면 문서 종류를 붙인다. 손으로 묶은(자리가 다른) 포함에도 맞는 문장 — '같은 자리에서'로 시작하지 않는다(사용자 결정 11-24)"""
    items = [it(rv, 0, "공통-17", 0, "검토사항O")]
    folds = [{"doc": 1, "check": "추적-03", "check_name": CHECKS["추적-03"]["name"], "into_doc": 0, "into_check": "공통-17"}]
    row = next(r for s in build(rv[0], items, rv[1], INTRO, S, folds) for r in s["rows"] if r["check"] == "공통-17")
    assert row["together"] == f"이 사항은 상세설계서 {name('추적-03')} 검토에서도 함께 검출되었으며, 위 사항을 조치하면 함께 해결됩니다."


def test_fold_without_row_is_ignored(rv, S):
    folds = [{"doc": 1, "check": "상세-04", "check_name": "x", "into_doc": 1, "into_check": "공통-06"}]
    secs = build(rv[0], [], rv[1], INTRO, S, folds)
    assert all(r["kind"] == "none" for s in secs for r in s["rows"])
