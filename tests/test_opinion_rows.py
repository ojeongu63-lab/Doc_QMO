"""검토의견서 틀 초안('가', opinion/rows.py) — 문서마다 구역, 체크마다 한 행, 마이너·의견 없음 행"""
import pytest

from qmo import sample
from qmo.agent.docview import DocView
from qmo.checks import CHECKS
from qmo.opinion.rows import build, kind_of, load_sentences, minor_line, targets_of, template_line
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


# ---------------------------------------------------------------- 문제 종류로 행 나누기 · 요약 행 (11-25)
def fake(title, message, check="상세-03", doc=1):
    """지어낸 검토사항O item — 자리가 없어 틀 줄은 '- 제목 — 문구'"""
    return {"key": f"{check}|{title}|{message}", "doc": doc, "check": check, "check_name": "목록 대 본문", "choice": "검토사항O",
            "note": "", "loc": None, "title": title, "message": message, "places": []}


def ds_rows(rv, S, items, folds=()):
    return build(rv[0], items, rv[1], INTRO, S, folds)[1]["rows"]


def test_kind_of():
    assert kind_of("이름 다름 — 목록 'A' vs 본문 'B'") == "이름 다름"
    assert kind_of("명칭 불일치: 부록 A 'x' vs 목록 'y'") == "명칭 불일치"
    assert kind_of("TBD 2곳 — 입력, 출력") == kind_of("TBD 3곳 — 입력") == "TBD N곳"
    assert kind_of("판 번호가 다름") == "판 번호가 다름" and kind_of("") == ""
    assert kind_of("파일 이름 v1.3 vs 개정이력 최신 v1.2") == kind_of("파일 이름 v2.0 vs 개정이력 최신 v1.9")
    assert kind_of("표지 2026.04.09. vs 개정이력 2026. 07. 10 (4행)") == kind_of("표지 2025.01.02. vs 개정이력 2025. 03. 04 (12행)")
    assert kind_of("목록 '가' vs 본문 '나'") == kind_of("목록 '다' vs 본문 '라'")          # 따옴표 안 값은 종류가 아니다
    assert kind_of("표기 차이: 'ID:' 없음") == "표기 차이" and kind_of("'ID:' 표기 없음") == "표기 없음"


def test_targets_of_compresses_ids():
    assert targets_of(["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-003", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-005", "RQ-ER-RS-BK-001"]) \
        == "RQ-ER-RS-BK-001, RQ-FR-RS-BK-001 ~ 003, 005"
    assert targets_of(["DS-SED-RS-BK-004", "DS-SED-RS-BK-005"]) == "DS-SED-RS-BK-004, 005"          # 둘만 이어지면 범위로 적지 않는다


def test_targets_of_keeps_every_title():
    """제목에 식별자가 하나면 식별자만, 없거나 둘 이상이면 제목 그대로 — 빠지는 것이 없다. 같은 것은 한 번"""
    got = targets_of(["4.1.4 DS-SED-RS-BK-004", "MapView · f()", "DS-SED-RS-BK-001 과 DS-SED-RS-BK-002", "MapView · f()", ""])
    assert got == "DS-SED-RS-BK-004, MapView · f(), DS-SED-RS-BK-001 과 DS-SED-RS-BK-002"
    assert targets_of([]) == "" and targets_of(["", " "]) == ""


def test_rows_split_by_kind_in_order_of_first_finding(rv, S):
    gap = [fake(f"DS-SCD-RS-BK-00{n}", f"갑 — 값 {n}") for n in (1, 2, 3, 4)]
    eul = [fake("을 하나", "을: 가"), fake("을 둘", "을: 나")]
    items = [gap[0], eul[0], fake("병 제목", "병 — a"), gap[1], gap[2], eul[1], fake("정 제목", "정 — b"), gap[3]]
    r = ds_rows(rv, S, items)
    assert [x["no"] for x in r] == ["2-1", "2-2", "2-3"]
    assert [x["key"] for x in r] == ["XYZ-DS-001|opinion|상세-03|갑", "XYZ-DS-001|opinion|상세-03|을", "XYZ-DS-001|opinion|상세-03|"]
    assert [(x["group"], x["count"]) for x in r] == [("갑", 4), ("을", 2), ("", 2)]
    assert ["4건" in r[0]["head"], "2건" in r[1]["head"], "2건" in r[2]["head"]] == [True, True, True]
    assert all(x["check"] == "상세-03" and x["request"] and x["state"] == "열림" for x in r)
    # 갑: 4건이라 요약 — 예시는 첫 지적 한 줄, 대상에 넷 모두, 근거 지적도 넷 모두
    assert [l["key"] for l in r[0]["lines"]] == [gap[0]["key"]] and r[0]["targets"] == "(대상) DS-SCD-RS-BK-001 ~ 004"
    assert [f["key"] for f in r[0]["findings"]] == [x["key"] for x in gap]
    # 을(2건)·모음 행(1건짜리 종류 둘)은 줄마다 문장
    assert [len(x["lines"]) for x in r[1:]] == [2, 2] and [x["targets"] for x in r[1:]] == ["", ""]
    assert [l["key"] for l in r[2]["lines"]] == [items[2]["key"], items[6]["key"]]


def test_full_max_boundary(rv, S):
    three = ds_rows(rv, S, [fake(f"DS-SCD-RS-BK-00{n}", f"갑 — {n}") for n in (1, 2, 3)])
    assert len(three) == 1 and len(three[0]["lines"]) == 3 and three[0]["targets"] == ""
    four = ds_rows(rv, S, [fake(f"DS-SCD-RS-BK-00{n}", f"갑 — {n}") for n in (1, 2, 3, 4)])
    assert len(four) == 1 and len(four[0]["lines"]) == 1 and four[0]["targets"].startswith("(대상) ") and four[0]["count"] == 4
    assert four[0]["key"] == "XYZ-DS-001|opinion|상세-03" and four[0]["group"] == ""          # 종류가 하나뿐이면 열쇠는 예전 그대로


def test_unlike_findings_stay_as_full_lines(rv, S):
    """서로 다른 종류(1건씩)뿐인 체크 — 한 행, 예전 열쇠, 몇 건이든 요약하지 않는다(다른 문제를 예시 하나로 뭉뚱그리지 않게)"""
    items = [fake(f"제목 {n}", f"{k} — 값") for n, k in enumerate("가나다라마")]
    r = ds_rows(rv, S, items)
    assert len(r) == 1 and r[0]["key"] == "XYZ-DS-001|opinion|상세-03" and r[0]["group"] == ""
    assert len(r[0]["lines"]) == 5 and r[0]["targets"] == "" and r[0]["count"] == 5 and "5건" in r[0]["head"]


def test_findings_without_message_or_title_do_not_break(rv, S):
    """문구가 빈 지적은 종류를 가르지 않고 모음 행으로. 제목이 모두 비어 대상을 적을 수 없으면 요약하지 않는다"""
    r = ds_rows(rv, S, [fake(f"제목 {n}", "") for n in range(4)])
    assert len(r) == 1 and len(r[0]["lines"]) == 4 and r[0]["targets"] == ""
    blank = [dict(fake("", f"갑 — {n}"), key=f"k{n}") for n in range(4)]
    r = ds_rows(rv, S, blank)
    assert len(r) == 1 and len(r[0]["lines"]) == 4 and r[0]["targets"] == ""


def test_together_only_on_first_row_of_the_check(rv, S):
    items = [fake(f"DS-SCD-RS-BK-00{n}", f"갑 — {n}") for n in (1, 2)] + [fake(f"을 {n}", f"을 — {n}") for n in (1, 2)]
    folds = [{"doc": 1, "check": "상세-04", "check_name": "출처 기입 양식", "into_doc": 1, "into_check": "상세-03"}]
    r = ds_rows(rv, S, items, folds)
    assert len(r) == 2 and "출처 기입 양식" in r[0]["together"] and r[1]["together"] == ""
