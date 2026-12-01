import io
import json
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from qmo import sample, server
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


# ---------------------------------------------------------------- 문서 넣기 (POST /api/upload)
def post(base, query, data):
    """→ (상태 코드, 답 JSON)"""
    req = urllib.request.Request(f"{base}/api/upload?{query}", data=data, method="POST")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def q(folder, name, replace=False):
    return urllib.parse.urlencode({"folder": folder, "name": name, **({"replace": "1"} if replace else {})})


def an_bytes(tmp_path):
    return (tmp_path / "docs" / "샘플" / sample.AN_NAME).read_bytes()


def test_upload_saves_into_folder_then_lists_and_reviews(base, tmp_path):
    data, root = an_bytes(tmp_path), tmp_path / "docs"
    st, d = post(base, q("기본설계서", sample.AN_NAME), data)
    assert st == 200 and d == {"path": f"기본설계서/{sample.AN_NAME}", "replaced": False}
    assert (root / "기본설계서" / sample.AN_NAME).read_bytes() == data
    files = get_json(base + "/api/docs")["files"]
    assert ("기본설계서", sample.AN_NAME) in [(f["folder"], f["name"]) for f in files]
    r = get_json(base + "/api/review?f=" + urllib.parse.quote(f"기본설계서/{sample.AN_NAME}"))
    assert r["errors"] == [] and r["docs"][0]["map"]["kind"] == "AN"
    assert not list(root.rglob("*.part"))                     # 임시 파일이 남지 않음


def test_upload_same_name_needs_replace(base, tmp_path):
    data = an_bytes(tmp_path)
    assert post(base, q("상세설계서", "a.hwpx"), data)[0] == 200
    st, d = post(base, q("상세설계서", "a.hwpx"), data)
    assert st == 409 and d["exists"] is True and d["path"] == "상세설계서/a.hwpx"
    assert "같은 이름의 파일이 있습니다: a.hwpx" in d["error"]
    assert post(base, q("상세설계서", "a.hwpx", replace=True), data) == (200, {"path": "상세설계서/a.hwpx", "replaced": True})


def test_upload_keeps_odd_names(base, tmp_path):
    """한글·공백·&·#·괄호는 그대로, 확장자만 소문자로(문서 고르기 목록은 *.hwpx 만 찾는다)"""
    st, d = post(base, q("기본설계서", "가 & 나 (1)#.HWPX"), an_bytes(tmp_path))
    assert st == 200 and d["path"] == "기본설계서/가 & 나 (1)#.hwpx"
    assert (tmp_path / "docs" / "기본설계서" / "가 & 나 (1)#.hwpx").is_file()


def test_upload_drops_path_in_name(base, tmp_path):
    data, root = an_bytes(tmp_path), tmp_path / "docs"
    assert post(base, q("기본설계서", "../x.hwpx"), data)[1]["path"] == "기본설계서/x.hwpx"
    assert post(base, q("기본설계서", "C:\\a\\y.hwpx"), data)[1]["path"] == "기본설계서/y.hwpx"
    assert sorted(p.name for p in (root / "기본설계서").iterdir()) == ["x.hwpx", "y.hwpx"]
    assert not (root / "x.hwpx").exists() and not (tmp_path / "x.hwpx").exists()


def test_upload_refuses_bad_input(base, tmp_path):
    data, root = an_bytes(tmp_path), tmp_path / "docs"
    plain = io.BytesIO()
    with zipfile.ZipFile(plain, "w") as z:                     # 압축 파일이지만 HWPX 가 아님
        z.writestr("a.txt", "x")
    bad = [("샘플", sample.AN_NAME, data), ("", "a.hwpx", data), ("기본설계서", "메모.txt", data),
           ("기본설계서", ".x.hwpx", data), ("기본설계서", ".hwpx", data), ("기본설계서", "e.hwpx", b""),
           ("기본설계서", "z.hwpx", b"not a zip"), ("기본설계서", "p.hwpx", plain.getvalue())]
    for folder, name, body in bad:
        st, d = post(base, q(folder, name), body)
        assert st == 400 and d["error"], (folder, name)
    assert not (root / "기본설계서").exists() or not list((root / "기본설계서").iterdir())
    assert sorted(p.name for p in (root / "샘플").iterdir()) == sorted([sample.AN_NAME, sample.DS_NAME])


def test_upload_too_big(base, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "MAX_UPLOAD", 2000)            # 견본 기본설계서는 2,923바이트
    st, d = post(base, q("기본설계서", "big.hwpx"), an_bytes(tmp_path))
    assert st == 413 and "파일이 너무 큽니다" in d["error"]
    assert not (tmp_path / "docs" / "기본설계서" / "big.hwpx").exists()


def test_upload_same_name_at_once_does_not_overwrite(tmp_path, monkeypatch):
    """두 사람이 같은 이름을 거의 동시에 넣어도 하나만 저장되고 다른 하나는 '이미 있음' — 말없이 덮지 않는다"""
    root = tmp_path / "docs"
    sample.make_pair(root / "샘플")
    data = (root / "샘플" / sample.AN_NAME).read_bytes()
    slow = Path.write_bytes

    def write_slowly(self, b):                                  # 두 요청이 모두 '없음'을 본 뒤에 저장하게
        time.sleep(0.3)
        return slow(self, b)
    monkeypatch.setattr(Path, "write_bytes", write_slowly)
    got = []
    ts = [threading.Thread(target=lambda: got.append(server.save_upload(root, "기본설계서", "같음.hwpx", data))) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sorted(st for st, _ in got) == [200, 409]
    assert not list(root.rglob("*.part"))


def raw_post(base, path, length, body):
    """Content-Length 를 손으로 적은 요청 → 상태 코드(몸통을 다 보내고 쓰기를 닫는다)"""
    u = urllib.parse.urlsplit(base)
    with socket.create_connection((u.hostname, u.port), timeout=10) as s:
        s.sendall(f"POST {path} HTTP/1.1\r\nHost: x\r\nContent-Length: {length}\r\n\r\n".encode() + body)
        s.shutdown(socket.SHUT_WR)
        data = b""
        while chunk := s.recv(65536):
            data += chunk
    return int(data.split(b" ", 2)[1]) if data else None


def test_post_refuses_bad_content_length(base, tmp_path):
    """음수·숫자 아닌 Content-Length 는 400 — 50MB(의견서는 5MB) 한도를 건너뛰고 끝까지 읽지 않는다"""
    body = an_bytes(tmp_path)
    for length in ("-1", "abc"):
        assert raw_post(base, "/api/upload?" + q("기본설계서", "neg.hwpx"), length, body) == 400, length
        assert raw_post(base, "/api/opinion", length, b"{}") == 400, length
    assert not (tmp_path / "docs" / "기본설계서").exists()
