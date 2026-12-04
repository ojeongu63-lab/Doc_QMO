"""검토의견서 틀 초안('가', opinion/rows.py) — 문서마다 구역, 체크마다 한 행, 마이너·의견 없음 행"""
import pytest

from qmo import sample
from qmo.agent.docview import DocView
from qmo.checks import CHECKS
from qmo.opinion.rows import build, full_message, full_title, kind_of, load_sentences, minor_line, targets_of, template_line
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


def ds_rows(rv, S, items, folds=(), summary=True):
    return build(rv[0], items, rv[1], INTRO, S, folds, summary=summary)[1]["rows"]


def test_kind_of():
    assert kind_of("이름 다름 — 목록 'A' vs 본문 'B'") == "이름 다름"
    assert kind_of("명칭 불일치: 부록 A 'x' vs 목록 'y'") == "명칭 불일치"
    assert kind_of("TBD 2곳 — 입력, 출력") == kind_of("TBD 3곳 — 입력") == "TBD N곳"
    assert kind_of("판 번호가 다름") == "판 번호가 다름" and kind_of("") == ""
    assert kind_of("파일 이름 v1.3 vs 개정이력 최신 v1.2") == kind_of("파일 이름 v2.0 vs 개정이력 최신 v1.9")
    assert kind_of("표지 2026.04.09. vs 개정이력 2026. 07. 10 (4행)") == kind_of("표지 2025.01.02. vs 개정이력 2025. 03. 04 (12행)")
    assert kind_of("목록 '가' vs 본문 '나'") == kind_of("목록 '다' vs 본문 '라'")          # 따옴표 안 값은 종류가 아니다
    assert kind_of("표기 차이: 'ID:' 없음") == "표기 차이" and kind_of("'ID:' 표기 없음") == "표기 없음"


def test_kind_of_ignores_brackets_and_id_codes():
    """괄호·대괄호 안의 세부, 식별자의 코드는 종류를 가르지 않는다(독립 검토 I4) — 괄호 안의 ' — ' 에서 잘리지도 않는다"""
    assert kind_of("형식과 다름 (3곳)") == kind_of("형식과 다름") == "형식과 다름"
    assert kind_of("파란 글씨 2곳(TBD 2)") == kind_of("파란 글씨 5곳(양식 안내 글 5)") == "파란 글씨 N곳"
    assert kind_of("목차(미갱신 — 본문 절은 있음)에 없음") != kind_of("목차(미갱신 — 본문 절은 있음)·추적성 표에 없음")
    assert kind_of("목록 표에 RQ-FR-RS-BK-001 가 2번") == kind_of("목록 표에 DS-SED-RS-BK-004 가 3번") == "목록 표에 ID 가 N번"
    assert kind_of("[ID: …] 표기가 깨짐 — 식별자를 읽을 수 없음") == "표기가 깨짐"


def test_targets_of_compresses_ids():
    assert targets_of(["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-003", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-005", "RQ-ER-RS-BK-001"]) \
        == "RQ-ER-RS-BK-001, RQ-FR-RS-BK-001 ~ 003, 005"
    assert targets_of(["DS-SED-RS-BK-004", "DS-SED-RS-BK-005"]) == "DS-SED-RS-BK-004, 005"          # 둘만 이어지면 범위로 적지 않는다


def test_targets_of_keeps_every_title():
    """제목에 식별자가 하나면 식별자만, 없거나 둘 이상이면 제목 그대로 — 빠지는 것이 없다. 같은 것은 한 번"""
    got = targets_of(["4.1.4 DS-SED-RS-BK-004", "MapView · f()", "DS-SED-RS-BK-001 과 DS-SED-RS-BK-002", "MapView · f()", ""])
    assert got == "DS-SED-RS-BK-004, MapView · f(), DS-SED-RS-BK-001 과 DS-SED-RS-BK-002"
    assert targets_of([]) == "" and targets_of(["", " "]) == ""


def test_targets_of_does_not_shorten_malformed_ids():
    """꼴이 틀린 식별자(끝 번호가 4자리 등)를 제목으로 쓴 지적 — 다른 식별자로 줄이지 않고 제목 그대로(독립 검토 I5)"""
    assert targets_of(["RQ-FR-RS-BK-0051", "RQ-FR-RS-BK-0052"]) == "RQ-FR-RS-BK-0051, RQ-FR-RS-BK-0052"
    assert targets_of(["RQ-FR-RS-BK-005", "RQ-FR-RS-BK-0051", "RQ-FR-RS-BK-006", "RQ-FR-RS-BK-007"]) \
        == "RQ-FR-RS-BK-005 ~ 007, RQ-FR-RS-BK-0051"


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


# ---------------------------------------------------------------- 요약해도 되는 묶음만 요약한다 (독립 검토 C1·I1)
def test_no_summary_unless_asked(rv, S):
    """요약은 화면이 청할 때만(summary=True) — 다시 켠 서버에 옛 화면(대상 줄을 모름)이 붙어도 지적이 엑셀에서 빠지지 않게"""
    items = [fake(f"DS-SCD-RS-BK-00{n}", f"갑 — {n}") for n in (1, 2, 3, 4)]
    old = ds_rows(rv, S, items, summary=False)
    assert len(old) == 1 and len(old[0]["lines"]) == 4 and old[0]["targets"] == "" and old[0]["count"] == 4
    assert build(rv[0], items, rv[1], INTRO, S)[1]["rows"][0]["targets"] == ""            # 기본값도 요약하지 않음
    assert ds_rows(rv, S, items)[0]["targets"] == "(대상) DS-SCD-RS-BK-001 ~ 004"


def test_no_summary_when_titles_do_not_tell_findings_apart(rv, S):
    """제목이 같거나 비어 지적마다 대상 하나를 적을 수 없으면 요약하지 않는다 — 대상이 엑셀에서 빠진다"""
    same = [dict(fake("목록 표", f"목록 표에 RQ-FR-RS-BK-00{n} 가 2번"), key=f"k{n}") for n in (1, 2, 3, 4)]
    r = ds_rows(rv, S, same)
    assert len(r) == 1 and len(r[0]["lines"]) == 4 and r[0]["targets"] == ""
    one_blank = [fake("DS-SCD-RS-BK-001", "갑 — 1"), dict(fake("", "갑 — 2"), key="b"), fake("DS-SCD-RS-BK-003", "갑 — 3"), fake("DS-SCD-RS-BK-004", "갑 — 4")]
    r = ds_rows(rv, S, one_blank)
    assert len(r[0]["lines"]) == 4 and r[0]["targets"] == ""
    twice = [fake("4.1 DS-SCD-RS-BK-001", "갑 — 1"), fake("부록 A DS-SCD-RS-BK-001", "갑 — 2"), fake("DS-SCD-RS-BK-003", "갑 — 3"), fake("DS-SCD-RS-BK-004", "갑 — 4")]
    assert ds_rows(rv, S, twice)[0]["targets"] == ""                                      # 제목은 달라도 같은 대상으로 줄어든다


def test_no_summary_when_messages_carry_ids_the_row_would_not_show(rv, S):
    """문구에만 있는 식별자가 예시 줄에도 대상에도 없게 되면 요약하지 않는다(상세-04 처럼 제목은 갈래, 항목은 문구에)"""
    hidden = [fake(f"{c} 출처", f"빈칸 1개: DS-{c}-RS-BK-001") for c in ("SCD", "SED", "SID", "SBD")]
    r = ds_rows(rv, S, hidden)
    assert len(r) == 1 and len(r[0]["lines"]) == 4 and r[0]["targets"] == ""
    # 문구의 식별자가 제 대상이거나(공통-08 꼴) 예시 줄에 보이는 것뿐이면 요약한다
    own = [fake(f"DS-SED-RS-BK-00{n}", f"표기 차이: 'ID:' 없음 — 기준 '[ID: DS-SED-RS-BK-00{n}]'") for n in (1, 2, 3, 4)]
    assert ds_rows(rv, S, own)[0]["targets"] == "(대상) DS-SED-RS-BK-001 ~ 004"
    first = [fake("DS-SED-RS-BK-001", "갑 — RQ-FR-RS-BK-003 과 다름")] + [fake(f"DS-SED-RS-BK-00{n}", "갑 — 다름") for n in (2, 3, 4)]
    assert ds_rows(rv, S, first)[0]["targets"] == "(대상) DS-SED-RS-BK-001 ~ 004"


def unfold(targets):
    """'(대상) A-001 ~ 003, 005, 제목' → 풀어 쓴 대상들 — 대상 줄을 받는 사람이 읽는 대로 거꾸로 푼다"""
    out, head = [], None
    for tok in targets[len("(대상) "):].split(", "):
        a, _, b = tok.partition(" ~ ")
        if len(a) > 3 and a[-3:].isdigit() and a[-4] == "-":
            head, a = a[:-3], a[-3:]
        elif not (len(a) == 3 and a.isdigit() and head):
            out.append(tok)
            head = None
            continue
        out += [f"{head}{n:03d}" for n in range(int(a), int(b or a) + 1)]
    return out


def test_every_finding_is_in_the_lines_or_the_targets(rv, S):
    """요약 행이든 아니든 — 고른 지적은 줄(문장)에 있거나 대상 목록에 있고, 요약 행의 대상 수는 머리 문장의 건수와 같다"""
    items = ([fake(f"DS-SCD-RS-BK-00{n}", f"갑 — {n}") for n in (1, 2, 3, 5, 7, 8, 9)] + [fake(f"을 {n}", f"을 — {n}") for n in range(5)]
             + [fake("병", "병 — 1"), fake("정", "정 — 1")])
    rows = ds_rows(rv, S, items)
    assert [bool(r["targets"]) for r in rows] == [True, True, False]
    assert rows[0]["targets"] == "(대상) DS-SCD-RS-BK-001 ~ 003, 005, 007 ~ 009"
    for r in rows:
        shown = {l["key"] for l in r["lines"]}
        listed = unfold(r["targets"]) if r["targets"] else []
        assert not listed or (len(listed) == r["count"] and f"{r['count']}건" in r["head"])
        for f in r["findings"]:
            title = next(x["title"] for x in items if x["key"] == f["key"])
            assert f["key"] in shown or title in listed, (r["key"], title)
    assert sum(len(r["findings"]) for r in rows) == len(items)


def test_full_max_comes_from_config(rv, S, monkeypatch):
    from qmo.config import CFG
    items = [fake(f"DS-SCD-RS-BK-00{n}", f"갑 — {n}") for n in (1, 2, 3, 4)]
    monkeypatch.setitem(CFG["opinion"], "full_max", 4)
    assert ds_rows(rv, S, items)[0]["targets"] == "" and len(ds_rows(rv, S, items)[0]["lines"]) == 4
    monkeypatch.setitem(CFG["opinion"], "full_max", 1)
    assert ds_rows(rv, S, items[:2])[0]["targets"] == "(대상) DS-SCD-RS-BK-001, 002"


def test_full_title_restores_a_title_the_check_cut_short():
    """체크가 긴 장절 제목을 잘라 지적 제목으로 쓴 경우(실제 실행 11-25: '… [ID: DS' 에서 잘림) — 그 자리의 장절 이름으로 되살려 식별자를 읽는다"""
    label = "3.2.7.11 receiveRealtimeData [ID: DS-SCD-RS-BK-039]"
    assert full_title("3.2.7.11 receiveRealtimeData [ID: DS", label) == label
    assert full_title("3.2.7.11 receiveRealtime…", label) == label
    assert targets_of([full_title("3.2.7.11 receiveRealtimeData [ID: DS", label)]) == "DS-SCD-RS-BK-039"
    assert full_title("MapView · f()", "3.2 컴포넌트 목록") == "MapView · f()"          # 장절 이름의 앞부분이 아니면 제목 그대로
    assert full_title("", label) == "" and full_title("제목", "") == "제목" and full_title(label, label) == label


# ---------------------------------------------------------------- 자체수정 줄 묶기 (11-25 사용자 결정: 묶어서 적되 대상이 분명히 드러나게)
def fix(n, before=None, after=None, title=None, check="공통-08"):
    """지어낸 자체수정 item — 고칠 자리 하나. 자리(loc)가 없어 줄 머리는 제목"""
    b = f"이름 {n}[ID: DS-SED-RS-BK-00{n}]" if before is None else before
    a = f"이름 {n} [ID: DS-SED-RS-BK-00{n}]" if after is None else after
    x = fake(title or f"4.1.{n} DS-SED-RS-BK-00{n}", "표기 차이", check=check)
    return dict(x, key=f"{check}|fix{n}", choice="자체수정", fixes=[{"loc": None, "doc": None, "before": b, "after": a}])


def minor_row(rv, S, items):
    rows = build(rv[0], items, rv[1], INTRO, S)[1]["rows"]
    assert rows[0]["kind"] == "minor"
    return rows[0]


def test_minor_same_edit_at_many_places_becomes_one_line(rv, S):
    """같은 고침(지운 글·넣은 글이 같음)이 3곳을 넘으면 한 줄 — 몇 곳인지, 예시 하나, 그리고 대상을 모두 적는다"""
    name = S["checks"].get("공통-08", {}).get("minor") or "목록 대 본문"
    row = minor_row(rv, S, [fix(n) for n in (1, 2, 3, 4, 5)])
    assert [l["text"] for l in row["lines"]] == [
        f"- {name} 5곳을 수정하였습니다. (예: 4.1.1 DS-SED-RS-BK-001 '이름 1[ID: DS-SED-RS-BK-001]' → '이름 1 [ID: DS-SED-RS-BK-001]')\n"
        "(대상) DS-SED-RS-BK-001 ~ 005"]
    assert len(row["findings"]) == 5 and row["head"] == INTRO
    three = minor_row(rv, S, [fix(n) for n in (1, 2, 3)])
    assert len(three["lines"]) == 3 and all("(대상)" not in l["text"] for l in three["lines"])


def test_minor_group_key_changes_with_its_members(rv, S):
    """묶은 줄의 열쇠는 묶인 자리들이 바뀌면 달라진다 — 화면이 예전에 고친 글을 그대로 잇지 않게"""
    a = minor_row(rv, S, [fix(n) for n in (1, 2, 3, 4)])["lines"][0]["key"]
    b = minor_row(rv, S, [fix(n) for n in (1, 2, 3, 4, 5)])["lines"][0]["key"]
    assert a != b and a == minor_row(rv, S, [fix(n) for n in (1, 2, 3, 4)])["lines"][0]["key"]


def test_minor_different_edits_are_not_grouped(rv, S):
    """고침이 서로 다르면(오탈자처럼 낱말마다 다름) 묶지 않는다 — 예시 하나로는 무엇을 고쳤는지 알 수 없다"""
    words = [("데이타", "데이터"), ("시스탬", "시스템"), ("인터패이스", "인터페이스"), ("메세지", "메시지")]
    row = minor_row(rv, S, [fix(n, b, a) for n, (b, a) in enumerate(words, 1)])
    assert len(row["lines"]) == 4 and all("(대상)" not in l["text"] for l in row["lines"])
    mixed = minor_row(rv, S, [fix(1), fix(2), fix(9, "데이타", "데이터"), fix(3), fix(4)])
    assert len(mixed["lines"]) == 2 and "4곳" in mixed["lines"][0]["text"] and "(대상) DS-SED-RS-BK-001 ~ 004" in mixed["lines"][0]["text"]
    assert "'데이타' → '데이터'" in mixed["lines"][1]["text"]                    # 묶은 줄은 첫 자리 차례에, 나머지는 제 차례에


def test_minor_not_grouped_when_targets_are_unclear(rv, S):
    """자리마다 대상을 하나씩 적을 수 없으면(제목이 같음) 묶지 않는다. 수정 전·후를 안 적은 것도 묶지 않는다"""
    same = minor_row(rv, S, [fix(n, title="표 제목") for n in (1, 2, 3, 4)])
    assert len(same["lines"]) == 4
    blank = minor_row(rv, S, [fix(n, "", "") for n in (1, 2, 3, 4)])
    assert len(blank["lines"]) == 4 and all("수정 내용 미기재" in l["text"] for l in blank["lines"])
    other_checks = minor_row(rv, S, [fix(1), fix(2), fix(3, check="공통-07"), fix(4, check="공통-07")])
    assert len(other_checks["lines"]) == 4                                         # 체크가 다르면 수정 내용 이름이 다르다


def test_summary_example_is_target_and_values_made_by_code(rv, S):
    """요약 행의 예시 — '대상 — 값' 한 줄을 코드가 만든다(수기 의견서의 '(예: A vs B)' 꼴). '종류: 값' 문구는 값만"""
    from qmo.opinion.rows import example_of
    assert example_of("RQ-PS-RS-BK-002", "명칭 불일치: 부록 A '가' vs 기본설계서 목록 '나'") == "RQ-PS-RS-BK-002 — 부록 A '가' vs 기본설계서 목록 '나'"
    assert example_of("DS-SED-RS-BK-004", "표기 차이: 'ID:' 없음 — 기준 '[ID: DS-SED-RS-BK-004]'") == "DS-SED-RS-BK-004 — 'ID:' 없음 — 기준 '[ID: DS-SED-RS-BK-004]'"
    assert example_of("RQ-FR-RS-BK-001", "TBD 2곳 — 입력, 출력") == "RQ-FR-RS-BK-001 — TBD 2곳 — 입력, 출력"       # ':' 가 없으면 문구 그대로
    assert example_of("", "갑 — 1") == "갑 — 1" and example_of("X", "") == "X"
    row = ds_rows(rv, S, [fake(f"DS-SCD-RS-BK-00{n}", f"이름 다름: 목록 '가{n}' vs 본문 '나{n}'") for n in (1, 2, 3, 4)])[0]
    assert [l["text"] for l in row["lines"]] == ["- DS-SCD-RS-BK-001 — 목록 '가1' vs 본문 '나1'"]


# ---------------------------------------------------------------- '외 n개'로 가려진 식별자를 의견서에는 모두 적는다 (11-25 사용자 결정)
def cut_item(n_places, message=None, bad=True):
    """체크가 문구를 '외 3개'로 줄인 지적 — 가리킨 자리(places)에는 항목이 모두 있다"""
    msg = "미반영 5개 / 9개 (사유 기재 요청): RQ-FR-RS-BK-001, RQ-FR-RS-BK-002 외 3개" if message is None else message
    places = [{"where": f"RQ-FR-RS-BK-00{n} 어느 설계 항목의 본문 출처에도 없음", "loc": None, "text": "", "bad": bad} for n in range(1, n_places + 1)]
    return dict(fake("기본설계서 요구사항", msg, check="추적-02"), places=places)


def test_full_message_spells_out_what_the_check_cut(rv):
    """체크는 화면에 맞춰 문구를 '외 n개'로 줄인다 — 받는 기관은 가려진 것을 알 수 없으므로, 의견서에는 자리에서 되찾아 모두 적는다"""
    assert full_message(cut_item(5), rv[1]) == "미반영 5개 / 9개 (사유 기재 요청): RQ-FR-RS-BK-001, RQ-FR-RS-BK-002 외 3개(RQ-FR-RS-BK-003 ~ 005)"
    assert full_message(cut_item(5, "출처 없음 5개: RQ-FR-RS-BK-001, RQ-FR-RS-BK-002 외 3개 — 사유 기재"), rv[1]) \
        == "출처 없음 5개: RQ-FR-RS-BK-001, RQ-FR-RS-BK-002 외 3개(RQ-FR-RS-BK-003 ~ 005) — 사유 기재"


def test_full_message_leaves_the_message_when_it_cannot_recover_exactly(rv):
    """가려진 수와 되찾은 수가 딱 맞을 때만 적는다 — 어긋나면(자리도 잘렸거나 자리에 식별자가 없으면) 문구 그대로. 지어내지 않는다"""
    msg = "미반영 5개 / 9개 (사유 기재 요청): RQ-FR-RS-BK-001, RQ-FR-RS-BK-002 외 3개"
    assert full_message(cut_item(4), rv[1]) == msg                       # 자리가 하나 모자람
    assert full_message(cut_item(6), rv[1]) == msg                       # 하나 남음
    assert full_message(cut_item(5, bad=False), rv[1]) == msg            # 가리킨 자리(bad)가 아님
    assert full_message(cut_item(5, "미반영 2개: RQ-FR-RS-BK-001, RQ-FR-RS-BK-002"), rv[1]) == "미반영 2개: RQ-FR-RS-BK-001, RQ-FR-RS-BK-002"
    assert full_message(dict(fake("제목", "")), rv[1]) == ""


def test_opinion_line_carries_the_full_list(rv, S):
    row = ds_rows(rv, S, [cut_item(5)])[0]
    assert row["lines"][0]["text"].endswith("외 3개(RQ-FR-RS-BK-003 ~ 005)") and row["lines"][0]["template"] == row["lines"][0]["text"]


# ---------------------------------------------------------------- 제목이 대상인 종류 — 줄에 대상 이름, 많으면 예시 몇 줄 + 나머지 대상 (12-04 사용자 결정)
MISMATCH = "관련 요구사항 불일치 — 목록에만 RQ-FR-RS-BK-00{a}; 본문 출처에만 RQ-FR-RS-BK-00{b}"


def mismatch(rv, n, title=None):
    """상세-05 '관련 요구사항 불일치' 지적 — 제목은 컴포넌트 · 함수(대상), 문구에는 견준 요구사항 ID(값). 자리는 견본 상세-05 지적의 것"""
    base = it(rv, 1, "상세-05", 0, "검토사항O")
    return dict(base, key=f"상세-05|m{n}", title=title or f"MapView · fn{n}()", message=MISMATCH.format(a=n, b=n + 1))


def test_titled_line_names_the_target(rv):
    """장절 이름만으로는 어느 함수의 지적인지 모른다 — 줄마다 제목(컴포넌트 · 함수)이 보인다(실제 문서: 두 줄이 글자까지 같았음)"""
    assert template_line(mismatch(rv, 1), rv[1], 1) == "- ‘4.1 시퀀스 설계 목록’ MapView · fn1() — " + MISMATCH.format(a=1, b=2)
    assert "MapView · fn2()" in template_line(mismatch(rv, 2), rv[1], 1)
    plain = it(rv, 1, "상세-05", 0, "검토사항O")                       # 항목이 문구에 든 종류(TBD·빈칸 N개)는 예전 그대로
    assert template_line(plain, rv[1], 1).startswith("- ‘4.1 시퀀스 설계 목록’ 목록 관련 요구사항 — 관련 요구사항 또는 본문 출처가 TBD")


def test_titled_kind_up_to_full_max_stays_full_lines(rv, S):
    r = ds_rows(rv, S, [mismatch(rv, n) for n in (1, 2, 3)])[0]
    assert len(r["lines"]) == 3 and r["targets"] == ""
    assert "MapView · fn3()" in r["lines"][2]["text"]


def test_titled_kind_over_full_max_shows_examples_then_the_rest(rv, S):
    """3건을 넘으면 예시 3줄('대상 — 값') + 나머지는 대상 이름만 — 요약하면 값이 빠져 막히던 행(실제 문서 14건 44줄)"""
    items = [mismatch(rv, n) for n in range(1, 7)]
    r = ds_rows(rv, S, items)
    assert len(r) == 1 and r[0]["count"] == 6 and "6건" in r[0]["head"]
    assert [l["text"] for l in r[0]["lines"]] == [f"- MapView · fn{n}() — " + MISMATCH.format(a=n, b=n + 1) for n in (1, 2, 3)]
    assert r[0]["targets"] == "(그 밖 3건) MapView · fn4(), MapView · fn5(), MapView · fn6()"
    assert [f["key"] for f in r[0]["findings"]] == [x["key"] for x in items]       # 지적은 모두 그 행에
    old = ds_rows(rv, S, items, summary=False)[0]                                     # 대상 줄을 모르는 옛 화면 — 줄마다 문장
    assert len(old["lines"]) == 6 and old["targets"] == ""


def test_titled_examples_need_a_distinct_target_per_finding(rv, S):
    """제목이 같으면 나머지를 이름으로 가를 수 없다 — 줄마다 문장"""
    r = ds_rows(rv, S, [mismatch(rv, n, title="MapView · fn()") for n in range(1, 6)])[0]
    assert len(r["lines"]) == 5 and r["targets"] == ""


def test_examples_and_titled_kinds_come_from_config(rv, S, monkeypatch):
    from qmo.config import CFG
    items = [mismatch(rv, n) for n in range(1, 7)]
    monkeypatch.setitem(CFG["opinion"], "examples", 4)
    r = ds_rows(rv, S, items)[0]
    assert len(r["lines"]) == 4 and r["targets"] == "(그 밖 2건) MapView · fn5(), MapView · fn6()"
    monkeypatch.setitem(CFG["opinion"], "titled_kinds", [])
    r = ds_rows(rv, S, items)[0]
    assert len(r["lines"]) == 6 and r["targets"] == ""                              # 목록에서 빼면 예전처럼 줄마다 문장
    assert "MapView" not in r["lines"][0]["text"]
