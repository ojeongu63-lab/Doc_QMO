import json
import os
import re
import shutil
import subprocess

import pytest

from qmo.cli import main


def test_cli_sample_and_map(tmp_path):
    src, out = tmp_path / "docs", tmp_path / "out"
    assert main(["sample", "-o", str(src)]) == 0
    files = sorted(str(p) for p in src.iterdir())
    assert main(["map", *files, "-o", str(out)]) == 0
    names = sorted(os.listdir(out))
    assert "문서지도뷰어.html" in names
    assert sum(n.endswith("_map.json") for n in names) == 2
    html = (out / "문서지도뷰어.html").read_text(encoding="utf-8")
    assert "__DATA__" not in html and "표 역할: 부록 A" in html


@pytest.mark.skipif(not shutil.which("node"), reason="node 없음")
def test_viewer_script_is_valid_javascript(tmp_path):
    from qmo.viewer.render import build_html
    s = build_html([])
    js = re.findall(r"<script>(.*?)</script>", s, re.S)[-1]
    p = tmp_path / "v.js"
    p.write_text(js, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def write_selection(tmp_path, ds_path, picks):
    """상세설계서의 선별 파일(판 2)을 쓴다 — picks: {(체크 ID, 그 체크 안의 지적 차례): 선택}. '포함' 의 대표는 공통-06"""
    from qmo import selkey
    from qmo.checks import run_all
    from qmo.docmap import build_map, link_pairs
    from qmo.hwpx import convert
    an = [str(p) for p in sorted(tmp_path.glob("*.hwpx")) if str(p) != str(ds_path)]
    maps = [build_map(convert(p), os.path.basename(p)) for p in (*an, str(ds_path))]
    link_pairs(maps)
    checks = run_all(maps)[-1]
    decisions, nth = {}, {}
    for it in selkey.items(checks):
        n = nth[it["check"]] = nth.get(it["check"], -1) + 1
        c = picks.get((it["check"], n))
        if c:
            d = {"choice": c}
            if c == "포함":
                d["into"] = {"doc": "XYZ-DS-001", "check": "공통-06"}
            decisions[it["key"]] = d
    f = tmp_path / "선별.json"
    f.write_text(json.dumps({"qmo_selection": 2, "made": "2026-11-24T00:00:00Z",
                             "docs": {"XYZ-DS-001": {"name": "상세", "decisions": decisions}}}, ensure_ascii=False), encoding="utf-8")
    return f


def test_overlap_counts_sample(tmp_path, capsys):
    from qmo import sample
    an, ds = sample.make_pair(tmp_path)
    assert main(["overlap", str(an), str(ds)]) == 0
    out = capsys.readouterr().out
    assert "강한 후보 4" in out and "상세-04 1" in out and "추적-03 1" in out and "약한 후보 0" in out


def test_overlap_scores_selection(tmp_path, capsys):
    """선별 파일: 강한 후보 넷 가운데 둘을 포함, 하나를 X, 하나는 안 고름 + 후보 없는 지적 하나를 손으로 포함"""
    from qmo import sample
    an, ds = sample.make_pair(tmp_path)
    sel = write_selection(tmp_path, ds, {("상세-04", 0): "포함", ("상세-05", 0): "포함", ("상세-06", 0): "검토사항X", ("상세-04", 1): "포함"})
    assert main(["overlap", str(an), str(ds), "--sel", str(sel)]) == 0
    out = capsys.readouterr().out
    assert "강한 후보 4개 → 포함 2 · 다르게 고름 1 · 안 고름 1" in out
    assert "후보 없이 포함 1개" in out and "상세-04 → 공통-06 1" in out


def test_overlap_rejects_non_selection_file(tmp_path, capsys):
    from qmo import sample
    an, ds = sample.make_pair(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text('{"hello": 1}', encoding="utf-8")
    assert main(["overlap", str(an), str(ds), "--sel", str(bad)]) != 0
    assert "선별 파일이 아닙니다" in capsys.readouterr().err
