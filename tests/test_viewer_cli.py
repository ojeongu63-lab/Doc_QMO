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
    from qmo.viewer.render import TEMPLATE_PATH
    s = TEMPLATE_PATH.read_text(encoding="utf-8")
    js = re.findall(r"<script>(.*?)</script>", s, re.S)[-1]
    p = tmp_path / "v.js"
    p.write_text(js, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
