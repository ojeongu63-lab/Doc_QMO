import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from qmo import sample
from qmo.server import Handler


@pytest.fixture()
def base(tmp_path):
    root = tmp_path / "docs"
    sample.make_pair(root / "샘플")
    (root / "메모.txt").write_text("hwpx 아님", encoding="utf-8")

    class H(Handler):
        docs_root = root
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get_json(url):
    with urllib.request.urlopen(url) as r:
        return json.loads(r.read().decode("utf-8"))


def test_root_serves_fresh_viewer(base):
    with urllib.request.urlopen(base + "/") as r:
        html = r.read().decode("utf-8")
        assert r.headers["Cache-Control"] == "no-store"
    assert "HWPX 파일을 이 화면에 끌어다 놓으세요" in html and "const SERVER=true;" in html
    assert "__CONFIG__" not in html and "/*__LIB__*/" not in html and "__DATA__" not in html and "__SERVER__" not in html


def test_unknown_path_is_404(base):
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/documents/")
    assert e.value.code == 404


def test_api_docs_lists_hwpx_only(base):
    d = get_json(base + "/api/docs")
    assert d["root"] == "docs"
    assert [(f["folder"], f["name"]) for f in d["files"]] == [("샘플", sample.AN_NAME), ("샘플", sample.DS_NAME)]


def test_api_review_builds_maps_and_checks(base):
    q = "&".join("f=" + urllib.parse.quote(f"샘플/{n}") for n in (sample.AN_NAME, sample.DS_NAME))
    d = get_json(base + "/api/review?" + q)
    assert d["errors"] == []
    an, ds = d["docs"]
    assert an["map"]["kind"] == "AN" and an["map"]["pair"]["name"] == sample.DS_NAME and an["blocks"]
    common = [(f"공통-{n:02d}", "미수행" if n in (7, 9, 14) else "부적합" if n == 17 else "적합") for n in range(1, 19)]   # 견본에는 식별자 형식 표·코드표·파란 글씨가 없음, 14 는 LLM 버튼으로만
    assert [(r["id"], r["verdict"]) for r in an["checks"]] == [("기본-01", "적합"), ("기본-02", "적합"),
                                                               ("기본-03", "적합"), ("기본-04", "적합"), *common]
    # 견본 상세설계서는 시퀀스 출처를 일부러 TBD 로 적었다 → 상세-04·05·06, 추적-03 부적합.
    # 짝 기본설계서가 함께 열렸으니 상세설계서 뒤에 쌍 체크(추적-01~05)가 붙는다
    assert [(r["id"], r["verdict"]) for r in ds["checks"]] == [("상세-01", "적합"), ("상세-02", "적합"), ("상세-03", "적합"),
                                                               ("상세-04", "부적합"), ("상세-05", "부적합"), ("상세-06", "부적합"),
                                                               *[(i, "부적합" if i in ("공통-06", "공통-10") else v) for i, v in common],   # TBD, 목록 구분행 '테이블 설계(SBD)' ↔ 장 '데이터베이스 설계'
                                                               ("추적-01", "적합"), ("추적-02", "부적합"), ("추적-03", "부적합"),
                                                               ("추적-04", "적합"), ("추적-05", "적합")]


def test_api_review_refuses_outside_files(base):
    d = get_json(base + "/api/review?f=" + urllib.parse.quote("../../etc/passwd") + "&f=" + urllib.parse.quote("메모.txt"))
    assert d["docs"] == [] and len(d["errors"]) == 2
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/api/review")
    assert e.value.code == 400
