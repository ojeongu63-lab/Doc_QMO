"""뷰어 화면 시험 — 헤드리스 Chrome 으로 뷰어 HTML 을 열고, 스크립트로 누르고 친 뒤 결과를 읽는다(Chrome 없으면 건너뜀).

ui_run(tmp_path, docs, script) — script 는 뷰어가 뜬 뒤 도는 async 함수 몸통. return 한 값이 JSON 으로 돌아온다.
쓸 수 있는 도우미: wait(ms), key('3'[, 요소]) — keydown 을 보냄(요소를 안 주면 지금 커서가 있는 요소).
"""
import html as H
import json
import re
import shutil
import subprocess

import pytest

from qmo import sample
from qmo.server import review
from qmo.viewer.render import build_html

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
pytestmark = pytest.mark.skipif(not CHROME, reason="Chrome 없음")

HELP = ("const wait=ms=>new Promise(r=>setTimeout(r,ms));"
        "const key=(k,el)=>(el||document.activeElement||document.body).dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}));")


def ui_run(tmp_path, docs, script, profile=None, before=""):
    """뷰어를 열어 script 를 돌리고 그 return 값을 돌려준다.
    profile: Chrome 사용자 폴더(같은 폴더를 주면 브라우저 저장이 이어짐). before: 뷰어 코드보다 먼저 도는 JS"""
    page = build_html(docs, server=False)
    if before:
        page = page.replace("</head>", f"<script>{before}</script></head>", 1)
    run = ("<script>" + HELP + "setTimeout(async()=>{let r;try{r=await (async()=>{" + script + "})()}"
           "catch(e){r={error:String(e&&e.stack||e)}}"
           "const p=document.createElement('pre');p.id='__out';p.textContent=JSON.stringify(r===undefined?null:r);"
           "document.body.appendChild(p)},300)</script></body>")
    page = page.replace("</body>", run, 1)
    f = tmp_path / "viewer.html"
    f.write_text(page, encoding="utf-8")
    prof = profile or (tmp_path / "profile")
    r = subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox", f"--user-data-dir={prof}",
                        "--virtual-time-budget=8000", "--window-size=1500,900", "--dump-dom", f.as_uri()],
                       capture_output=True, text=True, timeout=120)
    m = re.search(r'<pre id="__out">(.*?)</pre>', r.stdout, re.S)
    assert m, "화면 결과를 못 읽음: " + r.stderr[-500:]
    out = json.loads(H.unescape(m.group(1)))
    assert not (isinstance(out, dict) and "error" in out and len(out) == 1), out["error"] if isinstance(out, dict) else out
    return out


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    """견본 쌍을 서버처럼 검토한 결과(문서 지도 + 체크)"""
    root = tmp_path_factory.mktemp("docs")
    sample.make_pair(root / "샘플")
    return review(root, [f"샘플/{sample.AN_NAME}", f"샘플/{sample.DS_NAME}"])["docs"]


def test_ui_boots_with_checks(tmp_path, docs):
    ids = ui_run(tmp_path, docs, "setTab('detail');showTab('chk');"
                                 "return Array.from(document.querySelectorAll('.ckh b')).map(b=>b.textContent)")
    assert "상세-04" in ids and "기본-01" not in ids
