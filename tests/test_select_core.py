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


def test_items_skips_and_suffixes():
    """미수행·오류 체크는 없고, 같은 열쇠는 ' #2', fix 가 있으면 수정 전→수정 후"""
    from qmo import selkey
    f = {"title": "t", "message": "m"}
    checks = [{"id": "A-01", "verdict": "미수행", "findings": [f]},
              {"id": "A-02", "verdict": "오류", "findings": [f]},
              {"id": "A-03", "verdict": "지적", "findings": [f, f, {"title": "t", "message": "x", "fix": {"before": "a", "after": "b"}}]}]
    assert [(x["key"], x["fi"]) for x in selkey.items(checks)] == [
        ("A-03|t|m", 0), ("A-03|t|m #2", 1), ("A-03|t|a→b", 2)]
