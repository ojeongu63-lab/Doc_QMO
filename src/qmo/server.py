"""문서 지도 뷰어 서버 — 브라우저로 http://<이 컴퓨터>:<포트>/ 에 들어가면 늘 최신 뷰어가 열린다.

- 뷰어 화면(HTML·JavaScript)만 내보낸다. HWPX 는 사용자가 브라우저에 끌어다 놓고, 브라우저 안에서 읽는다.
  그래서 이 서버로는 문서가 오가지 않는다(서버에 문서를 올리지도, 서버의 문서를 내보내지도 않는다).
- 요청마다 뷰어를 새로 만든다. 뷰어 코드(template.html, js/)나 설정(config.toml)을 고치면
  서버를 다시 켜지 않아도 브라우저 새로고침만으로 반영된다.
"""
import argparse
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .viewer import build_html


class Handler(BaseHTTPRequestHandler):
    server_version = "qmo-viewer"

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            try:
                self._send(200, build_html([], fresh_config=True))
            except Exception as e:                       # 뷰어를 못 만들면 까닭을 그대로 보여 준다
                self._send(500, f"뷰어를 만들지 못했습니다: {type(e).__name__}: {e}", "text/plain; charset=utf-8")
        elif path == "/healthz":
            self._send(200, "ok", "text/plain; charset=utf-8")
        else:
            self._send(404, "없는 주소입니다. / 로 들어가세요.", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {self.client_address[0]} {fmt % args}\n")


def serve(host, port):
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"[서버] http://{host}:{port}/ 에서 문서 지도 뷰어를 내보냅니다 (끄려면 Ctrl+C)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="qmo serve")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8600)
    a = ap.parse_args(argv)
    serve(a.host, a.port)
