"""브라우저용 JavaScript(src/qmo/viewer/js)와 파이썬이 같은 HWPX 에서 한 글자도 다르지 않은 결과를 내는지.

뷰어에 끌어다 놓은 파일은 JavaScript 가, `qmo map` 은 파이썬이 처리한다. 규칙이 두 벌이므로
어느 한쪽만 고치면 이 시험이 깨진다 — 그때는 다른 쪽도 같이 고친다.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from qmo import sample
from qmo.config import CFG
from qmo.docmap import build_map, link_pairs
from qmo.hwpx import convert
from qmo.sample import B, L, _p, _table, build_hwpx

ROOT = Path(__file__).resolve().parents[1]
JS_DIR = ROOT / "src" / "qmo" / "viewer" / "js"
RUNNER = Path(__file__).with_name("js_runner.js")

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node 없음")


def nested_table_xml():
    inner = _table([["안1", "안2"]])
    tc = ('<hp:tc borderFillIDRef="1"><hp:subList>{}</hp:subList>'
          '<hp:cellAddr colAddr="{}" rowAddr="0"/><hp:cellSpan colSpan="1" rowSpan="1"/></hp:tc>')
    tbl = ('<hp:tbl rowCnt="1" colCnt="2"><hp:tr>' + tc.format(_p("바깥") + inner, 0)
           + tc.format(_p("오른쪽"), 1) + "</hp:tr></hp:tbl>")
    return f'<hp:p paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0">{tbl}</hp:run></hp:p>'


def edge_elements():
    """경계 사례: 줄바꿈·탭·특수 글자, 중첩 표, 세로 합친 칸, 꾸밈 없는 항목 표, 범위, 장절 중복, 관련 요구사항 칸이 있는 표, 합친 칸이 든 추적성 표"""
    return [
        ("t", [[L("문서번호"), "ABC-AN-777"], [L("제정일자"), "미정"]]),
        ("t", [[L("날짜"), L("버전"), L("내용")], ["2026.01.02", "초안", "-"], [{"text": "구분", "cs": 3}], ["", "v2.1", "보완"]]),
        ("h", 1, "개요"),
        ("raw", '<hp:p paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0"><hp:tbl rowCnt="1" colCnt="1"><hp:tr>'
                '<hp:tc borderFillIDRef="1"><hp:subList><hp:p paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0">'
                '<hp:pic xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core"><hc:img binaryItemIDRef="image1"/></hp:pic>'
                '</hp:run></hp:p></hp:subList><hp:cellAddr colAddr="0" rowAddr="0"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
                '</hp:tc></hp:tr></hp:tbl></hp:run></hp:p>'),
        ("raw", '<hp:p paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0"><hp:t>첫 줄<hp:lineBreak/>둘째 줄'
                '<hp:tab/>탭 뒤 &amp; &lt;특수&gt; &#xAC00;</hp:t></hp:run><hp:run charPrIDRef="1"><hp:t> 굵게</hp:t></hp:run></hp:p>'),
        ("raw", nested_table_xml()),
        ("p", "[01] 참고 문서 하나"), ("p", " [03] 번호를 건너뛴 참고 문서"),
        ("p", "예) 작성 — 제출시 삭제. 붙은 xRQ-FR-RS-BK-001, 꼴이 틀린 RQ-FR-RS-BK-01, 문서번호 ABC-DS-006"),
        ("p", "이어진 RQ-FR-RS-BK-001RQ-FR-RS-BK-002 와 범위 끝 뒤 RQ-FR-RS-BK-001~003RQ-FR-RS-BK-009, 셋 DS-SCD-RS-BK-001DS-SCD-RS-BK-002DS-SCD-RS-BK-003"),
        ("t", [[L("테이블"), L("설명")], ["Users", "TBD"], ["Orders", "-"]]),
        ("h", 1, "기능 요구사항"),
        ("h", 2, "합친 칸 [ID: RQ-FR-RS-BK-009]"),
        ("t", [[L("구분"), L("값")], [{"text": "세로\n합침", "rs": 2}, "가"], [None, "나"]]),
        ("h", 2, "꾸밈 없음 [ID: RQ-FR-RS-BK-010]"),
        ("t", [["출처", "RQ-FR-RS-BK-001~003, TBD"], ["설명", "꾸밈 없는 항목 표"]]),
        ("h", 2, "중복 [ID: RQ-FR-RS-BK-010]"),
        ("h", 1, "화면 목록"),
        ("t", [[L("화면 ID"), L("관련 요구사항")], ["SCR-01", "RQ-FR-RS-BK-001"], ["SCR-02", ""]]),
        ("h", 1, "요구사항 목록"),
        ("t", [[L("요구사항 ID"), L("요구사항명")], [{"text": "기능 요구사항 (FR)", "cs": 2}], ["RQ-FR-RS-BK-009", "합친 칸"], ["RQ-FR-RS-BK-009", "같은 ID 다른 이름"]]),
        ("p", "Data Input·DataInput·data-input, Retry/RETRY, API G/W 와 API Gateway 와 API G/W, 300ms·500 ms·1.5 km·2km·10%·3 일반, S-100 S100"),
        ("h", 1, "요구사항 추적성"),
        ("t", [[L("식별자"), L("식별자명"), L("출처"), L("비고"), L("검토 담당 부서와 확인 날짜를 적는 메모 칸")],
               ["RQ-FR-RS-BK-009", "합친 칸", {"text": "운영개념기술서 3장", "rs": 2}, "-", {"text": "1팀", "rs": 2}],
               ["RQ-FR-RS-BK-010", "꾸밈 없음", None, "", None]]),
        ("h", 1, "요구사항 목록 둘째"),
        ("t", [[L("요구사항 ID"), L("요구사항명")], ["RQ-FR-RS-BK-010", "꾸밈 없음"]]),
        ("raw", '<hp:p paraPrIDRef="1" styleIDRef="1"><hp:run charPrIDRef="2"><hp:t> 파란 장절 </hp:t></hp:run></hp:p>'),
        ("raw", '<hp:p paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="2"><hp:t>  </hp:t></hp:run><hp:run charPrIDRef="0">'
                '<hp:t>앞 </hp:t></hp:run><hp:run charPrIDRef="2"><hp:t>TBD<hp:tab/>파란</hp:t></hp:run><hp:run charPrIDRef="2"><hp:t> 이어짐 </hp:t></hp:run></hp:p>'),
        ("raw", _p("작성 예시: 파란 안내", blue=True)),
        ("t", [[L("테이블"), L("설명")], [B("TB_EXAMPLE"), B("예시\n설명")], ["", "TBD"]]),
        ("t", [[L("항목"), L("값")], ["출처", B("2026. 05. 15. 출처 보완")], ["비고", "검은 글"]]),
        ("t", [[L("항목"), L("값")], [{"text": "출처", "label": True, "blue": True}, B("(TBD)")], ["", B("TBD")]]),
    ]


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("parity")
    an, ds = sample.make_pair(d)
    edge = build_hwpx(d / "(사본) ABC-AN-777_경계 사례_v2_1.hwpx", edge_elements())
    unknown = build_hwpx(d / "이름없는문서.hwpx", [("h", 1, "개요"), ("t", [["가", "나"], ["다", "라"]])])
    return [Path(an), Path(ds), edge, unknown]


def first_diff(a, b, path="$"):
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return f"{path}: {type(a).__name__} {a!r:.80} ≠ {type(b).__name__} {b!r:.80}"
    if isinstance(a, dict):
        for k in list(a) + [k for k in b if k not in a]:
            if k not in a or k not in b:
                return f"{path}.{k}: 한쪽에만 있음 (파이썬 {'있음' if k in a else '없음'}, JS {'있음' if k in b else '없음'})"
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: 길이 {len(a)} ≠ {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    return None if a == b else f"{path}: {a!r:.120} ≠ {b!r:.120}"


def test_python_and_javascript_agree(files, tmp_path):
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps(CFG, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", str(RUNNER), str(JS_DIR), str(cfg), *map(str, files)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)
    trees = [convert(f) for f in files]
    maps = link_pairs([build_map(t, f.name) for t, f in zip(trees, files)])
    for f, tree, m, j in zip(files, trees, maps, js):
        py = json.loads(json.dumps({"tree": {"blocks": tree["blocks"]}, "map": m}, ensure_ascii=False))
        jj = {"tree": {"blocks": j["tree"]["blocks"]}, "map": j["map"]}
        d = first_diff(py, jj)
        assert d is None, f"{f.name}: {d}"


def test_edge_document_is_really_edgy(files):
    """경계 사례 문서가 의도한 경우를 실제로 담고 있는지(시험이 헛돌지 않게)"""
    tree = convert(files[2])
    m = build_map(tree, files[2].name)
    para = next(b for b in tree["blocks"] if b["type"] == "paragraph")
    assert "\n" in para["text"] and "\t" in para["text"] and "&" in para["text"] and "가" in para["text"]
    assert any(c["children"] for b in tree["blocks"] if b["type"] == "table" for c in b["cells"])
    assert m["items"]["RQ-FR-RS-BK-010"]["dup"] == 2
    assert m["items"]["RQ-FR-RS-BK-010"]["source"]["rq_ids"] == ["RQ-FR-RS-BK-001", "RQ-FR-RS-BK-002", "RQ-FR-RS-BK-003"]
    assert m["other_tables"] and m["file"] == {"name": files[2].name, "docno": "ABC-AN-777", "version": "2.1",
                                               "title": "경계 사례"}
    assert any(x["cat"] == "warn" for v in m["labels"].values() for x in v)
    assert m["cover"]["문서번호"]["docno"] == "ABC-AN-777" and m["cover"]["제정일자"]["date"] is None
    assert m["revision"]["last_version"]["value"] == "2.1" and m["revision"]["last_date"]["row"] == 2
    assert any(t["picture_only"] for t in m["unknown_tables"])                      # 그림만 든 표
    assert m["other_tables"][0]["rows"][0]["rq_ids"] == ["RQ-FR-RS-BK-001"]        # 그 밖의 표의 행도 읽는다
    assert any("2~3행 · 출처" in x["text"] for v in m["labels"].values() for x in v)  # 합친 칸 이름표는 한 줄
    assert m["tables"]["an_trace"]["skip_cols"][0]["header"] == "비고"                 # 안 쓰는 칸
    assert m["tables"]["an_trace"]["unknown_cols"][0]["header"].endswith("…")        # 모르는 칸(긴 머리글은 줄임)
