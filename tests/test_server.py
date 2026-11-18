import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from qmo.server import Handler


@pytest.fixture()
def base():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_root_serves_fresh_viewer(base):
    with urllib.request.urlopen(base + "/") as r:
        html = r.read().decode("utf-8")
        assert r.headers["Cache-Control"] == "no-store"
    assert "HWPX 파일을 이 화면에 끌어다 놓으세요" in html
    assert "__CONFIG__" not in html and "/*__LIB__*/" not in html and "__DATA__" not in html


def test_unknown_path_is_404(base):
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/documents/")
    assert e.value.code == 404
