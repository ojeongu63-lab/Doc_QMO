"""선별 계산(viewer/ui/select_core.js)을 node 로 시험한다 — 시험 내용은 tests/js/select_core.test.js"""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

CORE = Path(__file__).parent.parent / "src" / "qmo" / "viewer" / "ui" / "select_core.js"
TEST = Path(__file__).with_name("js") / "select_core.test.js"


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음")
def test_select_core():
    r = subprocess.run(["node", str(TEST)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def keys_from_node(tmp_path, docs):
    """문서(name·map·checks)마다 select_core.js 의 S.items(doc) 열쇠 목록을 node 로 받는다"""
    src = tmp_path / "docs.json"
    src.write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
    js = tmp_path / "keys.js"
    js.write_text(
        "const fs=require('fs'),vm=require('vm');"
        f"vm.runInThisContext(fs.readFileSync({json.dumps(str(CORE))},'utf8'));"
        f"const docs=JSON.parse(fs.readFileSync({json.dumps(str(src))},'utf8'));"
        "console.log(JSON.stringify(docs.map(d=>QMO.sel.items(d).map(x=>x.key))));", encoding="utf-8")
    r = subprocess.run(["node", str(js)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음")
def test_python_keys_match_js(tmp_path):
    """qmo.selkey.items 와 select_core.js 의 S.items 가 견본 쌍에서 같은 열쇠를 낸다"""
    from qmo import sample, selkey
    from qmo.checks import run_all
    from qmo.docmap import build_map, link_pairs
    from qmo.hwpx import convert
    maps = [build_map(convert(p), os.path.basename(p)) for p in sample.make_pair(tmp_path)]
    link_pairs(maps)
    docs = [{"name": m["file"]["name"], "map": m, "checks": rs} for m, rs in zip(maps, run_all(maps))]
    assert sum(len(selkey.items(d["checks"])) for d in docs) > 0
    for d, js_keys in zip(docs, keys_from_node(tmp_path, docs)):
        assert [x["key"] for x in selkey.items(d["checks"])] == js_keys


# 맞출 글의 공백 정리 — 줄바꿈·탭·여러 칸, 한글 문서에 나오는 특수 공백(\xa0·\u3000), 두 언어가 다르게 볼 수 있는 글자까지
FORM_TEXTS = ["", "  가  나 ", "가\n\n나\t다\r\n라", "가\xa0나\u3000다", "가\u2003나\u200a다\u202f라\u205f마",
              "가\u2028나\u2029다", "가\x0b나\x0c다", "가\x1c나\x1d다\x1e라\x1f마", "가\x85나", "가\ufeff나", "\ufeff가 나\ufeff",
              "가\u200b나", "RQ-SCD-001 RQ-SCD-002", "  ' 따옴표 '  "]


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음")
def test_spaced_form_matches_js(tmp_path):
    """checks/base.py spaced_form 과 select_core.js S.form 이 같은 글을 낸다 — 다르면 자체수정 미리 채움이 기준과 같은 글도 '다름'으로 본다
    (12-14 설명서 대조에서 찾음: 두 벌인데 견주는 시험이 없었다)"""
    from qmo.checks.base import spaced_form
    js = tmp_path / "form.js"
    js.write_text(
        "const fs=require('fs'),vm=require('vm');"
        f"vm.runInThisContext(fs.readFileSync({json.dumps(str(CORE))},'utf8'));"
        f"console.log(JSON.stringify({json.dumps(FORM_TEXTS)}.map(QMO.sel.form)));", encoding="utf-8")
    r = subprocess.run(["node", str(js)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    js_forms = json.loads(r.stdout)
    for t, got in zip(FORM_TEXTS, js_forms):
        assert spaced_form(t) == got, repr(t)


def test_items_skips_and_suffixes():
    """미수행·오류 체크는 없고, 같은 열쇠는 ' #2', fix 가 있으면 수정 전→수정 후"""
    from qmo import selkey
    f = {"title": "t", "message": "m"}
    checks = [{"id": "A-01", "verdict": "미수행", "findings": [f]},
              {"id": "A-02", "verdict": "오류", "findings": [f]},
              {"id": "A-03", "verdict": "지적", "findings": [f, f, {"title": "t", "message": "x", "fix": {"before": "a", "after": "b"}}]}]
    assert [(x["key"], x["fi"]) for x in selkey.items(checks)] == [
        ("A-03|t|m", 0), ("A-03|t|m #2", 1), ("A-03|t|a→b", 2)]
