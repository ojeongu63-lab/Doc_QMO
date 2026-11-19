"""문서 검토 뷰어 서버 — 브라우저로 http://<이 컴퓨터>:<포트>/ 에 들어가면 늘 최신 뷰어가 열린다.

- `/`              뷰어 화면. 요청마다 새로 만들므로 코드·설정을 고치면 새로고침만으로 반영된다.
- `/api/docs`      문서 폴더(기본 `documents/`)의 HWPX 목록
- `/api/review?f=…&f=…`  고른 문서를 이 서버(파이썬)가 읽어 문서 지도와 검토 체크를 만들어 돌려준다(11-18 사용자 결정).
                   문서 내용은 이 서버와 사용자 브라우저 사이(사내망)에서만 오간다. 서버는 받은 결과를 저장하지 않는다.
- `/api/typos?f=…`  공통-14 오탈자 — 그 문서를 사내 LLM 으로 뒤에서 검사한다(11-19 사용자 결정: 버튼으로 따로).
                   처음 부르면 시작하고, 다시 부르면 진행(묶음 몇 개 끝남)이나 결과(공통-14 체크)를 돌려준다.
                   결과는 서버 메모리에만 잠깐 둔다(디스크에 남기지 않음). LLM 주소는 환경 변수 QMO_LLM_URL.
- 브라우저에 HWPX 를 끌어다 놓는 문서 지도 보기는 그대로 브라우저 안에서만 처리한다(서버로 보내지 않음).
"""
import argparse
import json
import sys
import threading
from collections import OrderedDict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import typos
from .checks import CHECKS, run_all
from .checks.base import _run
from .docmap import build_map, link_pairs
from .hwpx import convert
from .viewer import build_html

DEFAULT_DOCS = Path(__file__).resolve().parents[2] / "documents"


def list_docs(root):
    root = Path(root)
    if not root.is_dir():
        return []
    out = []
    for p in sorted(root.rglob("*.hwpx")):
        rel = p.relative_to(root)
        out.append({"path": rel.as_posix(), "folder": rel.parent.as_posix() if rel.parent != Path(".") else "",
                    "name": p.name, "size": p.stat().st_size})
    return out


def safe_path(root, rel):
    """문서 폴더 안의 .hwpx 만 — 폴더 밖(../ 등)이나 다른 파일은 None"""
    root = Path(root).resolve()
    p = (root / rel).resolve()
    if root not in p.parents or p.suffix.lower() != ".hwpx" or not p.is_file():
        return None
    return p


def review(root, rels):
    """고른 문서들 → 문서 지도 + 체크 결과. 짝 문서는 함께 고른 문서 가운데서 찾는다."""
    docs, errors, used = [], [], set()
    for rel in rels:
        p = safe_path(root, rel)
        if p is None:
            errors.append(f"{rel}: 문서 폴더 안의 HWPX 파일이 아닙니다")
            continue
        try:
            tree = convert(p)
            m = build_map(tree, p.name)
        except Exception as e:
            errors.append(f"{p.name}: {type(e).__name__}: {e}")
            continue
        name, base, n = p.stem, p.stem, 2
        while name in used:
            name, n = f"{base}_{n}", n + 1
        used.add(name)
        docs.append({"name": name, "path": rel, "blocks": tree["blocks"], "map": m})
    link_pairs([d["map"] for d in docs])
    for d, rs in zip(docs, run_all([d["map"] for d in docs])):
        d["checks"] = rs
    return {"docs": docs, "errors": errors}


JOBS, JOBS_LOCK = OrderedDict(), threading.Lock()    # (파일, 고친 시각) → 오탈자 검사 진행·결과 (메모리에만, 최근 20개)


def typos_job(root, rel):
    """오탈자 검사(공통-14) — 문서마다 한 번 뒤에서 돌리고, 부를 때마다 지금 상태를 돌려준다.
    {state: running, done, total} / {state: done, check} / {state: error, error} — 실패한 일은 지우므로 다시 부르면 새로 시작"""
    p = safe_path(root, rel)
    if p is None:
        return 400, {"error": f"{rel}: 문서 폴더 안의 HWPX 파일이 아닙니다"}
    key = (str(p), p.stat().st_mtime_ns)
    with JOBS_LOCK:
        job = JOBS.get(key)
        if job is None:
            job = {"state": "running", "done": 0, "total": 0}
            JOBS[key] = job
            while len(JOBS) > 20:
                JOBS.popitem(last=False)
            threading.Thread(target=_typos, args=(p, job), daemon=True).start()
        snap = dict(job)
        if job["state"] == "error":
            JOBS.pop(key, None)
    return 200, snap


def _typos(p, job):
    try:
        tree = convert(p)
        m = build_map(tree, p.name)
        m["typos"] = typos.run(tree, m, progress=lambda d, t: job.update(done=d, total=t))
        job.update(check=_run(CHECKS["공통-14"], m), state="done")
    except typos.LLMError as e:
        job.update(state="error", error=str(e))
    except Exception as e:                       # 버그 — 화면에 그대로 보여 고친다
        job.update(state="error", error=f"{type(e).__name__}: {e}")


class Handler(BaseHTTPRequestHandler):
    server_version = "qmo-viewer"
    docs_root = DEFAULT_DOCS

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False, separators=(",", ":")), "application/json; charset=utf-8")

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if path in ("/", "/index.html"):
            try:
                self._send(200, build_html([], fresh_config=True, server=True))
            except Exception as e:                       # 뷰어를 못 만들면 까닭을 그대로 보여 준다
                self._send(500, f"뷰어를 만들지 못했습니다: {type(e).__name__}: {e}", "text/plain; charset=utf-8")
        elif path == "/api/docs":
            self._json(200, {"root": Path(self.docs_root).name, "files": list_docs(self.docs_root)})
        elif path == "/api/review":
            rels = parse_qs(url.query).get("f", [])
            if not rels:
                self._json(400, {"error": "f= 로 문서를 하나 이상 고르세요"})
                return
            try:
                self._json(200, review(self.docs_root, rels))
            except Exception as e:
                self._json(500, {"error": f"{type(e).__name__}: {e}"})
        elif path == "/api/typos":
            rels = parse_qs(url.query).get("f", [])
            if not rels:
                self._json(400, {"error": "f= 로 문서를 하나 고르세요"})
                return
            self._json(*typos_job(self.docs_root, rels[0]))
        elif path == "/healthz":
            self._send(200, "ok", "text/plain; charset=utf-8")
        else:
            self._send(404, "없는 주소입니다. / 로 들어가세요.", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {self.client_address[0]} {fmt % args}\n")


def serve(host, port, docs_root=None):
    if docs_root:
        Handler.docs_root = Path(docs_root)
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"[서버] http://{host}:{port}/ 에서 문서 검토 뷰어를 내보냅니다 (문서 폴더 {Handler.docs_root}, 끄려면 Ctrl+C)",
          flush=True)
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
    ap.add_argument("--docs", default=None, help="HWPX 문서 폴더 (기본: 프로젝트의 documents/)")
    a = ap.parse_args(argv)
    serve(a.host, a.port, a.docs)
