"""문서 검토 뷰어 서버 — 브라우저로 http://<이 컴퓨터>:<포트>/ 에 들어가면 늘 최신 뷰어가 열린다.

- `/`              뷰어 화면. 요청마다 새로 만들므로 코드·설정을 고치면 새로고침만으로 반영된다.
- `/api/docs`      문서 폴더(기본 `documents/`)의 HWPX 목록
- `/api/review?f=…&f=…`  고른 문서를 이 서버(파이썬)가 읽어 문서 지도와 검토 체크를 만들어 돌려준다(11-18 사용자 결정).
                   문서 내용은 이 서버와 사용자 브라우저 사이(사내망)에서만 오간다. 서버는 검토 결과를 저장하지 않는다.
- `POST /api/upload?folder=기본설계서|상세설계서&name=…(&replace=1)`  사용자가 넣은 HWPX 하나(몸통 = 파일 그대로)를
                   문서 폴더의 그 폴더에 저장한다(12-01 사용자 결정 — 넣은 파일은 남긴다). 같은 이름이 있으면 409, replace=1 이면 바꿔 쓴다.
- `/api/typos?f=…`  공통-14 오탈자 — 그 문서를 사내 LLM 으로 뒤에서 검사한다(11-19 사용자 결정: 버튼으로 따로).
                   처음 부르면 시작하고, 다시 부르면 진행(묶음 몇 개 끝남)이나 결과(공통-14 체크)를 돌려준다.
                   결과는 서버 메모리에만 잠깐 둔다(디스크에 남기지 않음). LLM 주소는 환경 변수 QMO_LLM_URL.
- `POST /api/opinion`  검토의견서 틀 초안 — 브라우저가 보낸 묶음 문서·선별(검토사항O·자체수정)로 구역·행을 만든다(LLM 없이).
                   양식(templates/)의 마이너 안내 글을 쓰므로 양식이 없으면 409. 검토기관명은 환경 변수 QMO_REVIEW_ORG.
- `POST /api/opinion/agent`  에이전트로 지적 줄 쓰기를 뒤에서 시작 → 일 번호. `GET /api/opinion/agent?job=…` 진행·끝난 줄.
                   모르는 일(서버가 다시 켜짐 등)은 404. 일·답 기억은 서버 메모리에만.
- `POST /api/opinion/xlsx`  화면에서 검토자가 본 글로 양식 엑셀을 채워 돌려준다.
- `POST /api/opinion/read?name=…`  의견서 종합(12-03) — 내려받은 의견서 엑셀 하나(몸통 = 파일 그대로)를 구역·행으로 읽어 돌려준다. 남기지 않는다.
- 이 서버 화면에 HWPX 를 끌어다 놓으면 놓은 칸(기본설계서·상세설계서)으로 /api/upload 에 올려 저장·검토한다(12-01, viewer/ui/app.js).
  브라우저 안에서만 처리하는(서버로 보내지 않는) 것은 내려받은 뷰어 HTML(qmo viewer)에 끌어다 놓을 때다.
"""
import argparse
import io
import json
import os
import re
import sys
import threading
import uuid
import zipfile
from collections import OrderedDict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import typos
from .agent import docview, writer
from .checks import CHECKS, run_all
from .checks.base import _run
from .config import ENV_PATH, load_env, server_port
from .docmap import build_map, link_pairs
from .hwpx import convert
from .opinion import excel
from .opinion import merge as opinion_merge
from .opinion import rows as opinion_rows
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


UPLOAD_FOLDERS = ("기본설계서", "상세설계서")     # 사용자가 문서를 넣는 폴더 — 누른 단추(놓은 칸)가 곧 폴더
MAX_UPLOAD = 50 * 1024 * 1024                    # 파일 하나 — 가장 큰 설계서가 35MB
_SAVE_LOCK = threading.Lock()                     # '있나 확인 → 저장'을 한 번에 — 같은 이름을 동시에 넣어도 말없이 덮지 않게


def save_upload(root, folder, name, data, replace=False):
    """넣은 HWPX 하나를 <문서 폴더>/<folder>/<이름> 에 저장 → (상태 코드, 답).
    이름 속 폴더 경로는 버리고 확장자는 .hwpx 로 맞춘다(목록은 *.hwpx 만 찾는다). 압축 파일이고 Contents/header.xml 이 있어야 HWPX.
    같은 이름이 있으면 replace 일 때만 바꿔 쓴다. 임시 이름으로 다 쓴 뒤 이름을 바꿔, 반쯤 쓴 파일이 목록에 보이지 않게 한다."""
    if folder not in UPLOAD_FOLDERS:
        return 400, {"error": "폴더는 기본설계서·상세설계서 가운데 하나여야 합니다"}
    base = re.split(r"[\\/]", name or "")[-1].strip()
    if not base or base.startswith(".") or not base.lower().endswith(".hwpx"):
        return 400, {"error": f"HWPX 파일(.hwpx)만 넣을 수 있습니다: {name}"}
    base = base[:-len(".hwpx")] + ".hwpx"
    if not data:
        return 400, {"error": f"빈 파일입니다: {base}"}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            ok = "Contents/header.xml" in z.namelist()
    except zipfile.BadZipFile:
        ok = False
    if not ok:
        return 400, {"error": f"HWPX 파일이 아닙니다(읽을 수 없음): {base}"}
    d = (Path(root) / folder).resolve()
    p = d / base
    if p.parent != d:
        return 400, {"error": f"HWPX 파일(.hwpx)만 넣을 수 있습니다: {name}"}
    rel = f"{folder}/{base}"
    conflict = 409, {"exists": True, "path": rel, "error": f"같은 이름의 파일이 있습니다: {base}"}
    if p.exists() and not replace:                # 다 쓰기 전에 먼저 알린다(아래에서 한 번 더 본다)
        return conflict
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{base}.{uuid.uuid4().hex}.part"
    try:
        tmp.write_bytes(data)
        with _SAVE_LOCK:
            existed = p.exists()
            if existed and not replace:
                return conflict
            os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)
    return 200, {"path": rel, "replaced": existed}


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


# ---------------------------------------------------------------- 검토의견서
MAX_BODY = 5 * 1024 * 1024
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
OPN_JOBS, OPN_LOCK = OrderedDict(), threading.Lock()      # 일 번호 → 에이전트 진행·끝난 줄 (메모리에만, 최근 20개)


class BadRequest(Exception):
    pass


def _views(root, docs):
    out = []
    for d in docs or []:
        p = safe_path(root, (d or {}).get("path") or "")
        if p is None:
            raise BadRequest(f"{(d or {}).get('path')}: 문서 폴더 안의 HWPX 파일이 아닙니다")
        out.append(docview.load(p))
    return out


def opinion_draft(root, body):
    """틀 초안 — {docs, items, folds} → {org, sections}. folds 는 '포함' 지적(없으면 빈 목록 — 옛 화면)"""
    docs, items, folds = body.get("docs") or [], body.get("items") or [], body.get("folds") or []
    views = _views(root, docs)
    try:
        intro = excel.minor_intro()
    except excel.FormMissing as e:
        return 409, {"error": str(e)}
    # summary = 요약 행(예시 + 대상 줄)을 아는 화면이 보낸 표시 — 없으면(옛 화면) 요약하지 않고 줄마다 문장
    secs = opinion_rows.build(docs, items, views, intro, opinion_rows.load_sentences(), folds, summary=bool(body.get("summary")))
    return 200, {"org": (os.environ.get("QMO_REVIEW_ORG") or "").strip(), "sections": secs}


def opinion_agent_start(root, body):
    """에이전트 일 시작 — {docs, facts, fresh} → {job}"""
    views, facts = _views(root, body.get("docs")), list(body.get("facts") or [])
    job_id = uuid.uuid4().hex[:12]
    job = {"state": "running", "done": 0, "total": len(facts), "lines": {}}
    with OPN_LOCK:
        OPN_JOBS[job_id] = job
        while len(OPN_JOBS) > 20:
            OPN_JOBS.popitem(last=False)

    def got(key, line):
        with OPN_LOCK:
            job["lines"][key] = line
            job["done"] = len(job["lines"])

    def work():
        try:
            res = writer.run(facts, views, progress=got, fresh=body.get("fresh") or ())
            with OPN_LOCK:
                job["lines"].update(res)
                job.update(done=len(job["lines"]), state="done")
        except Exception as e:                       # 버그 — 화면에 그대로 보여 고친다
            with OPN_LOCK:
                job.update(state="error", error=f"{type(e).__name__}: {e}")
    threading.Thread(target=work, daemon=True).start()
    return 200, {"job": job_id}


def opinion_agent_poll(job_id):
    with OPN_LOCK:
        job = OPN_JOBS.get(job_id)
        if job is None:
            return 404, {"error": "에이전트 일을 찾지 못했어요 — 서버가 다시 켜졌을 수 있어요. 다시 눌러 주세요"}
        return 200, dict(job, lines=dict(job["lines"]))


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

    def _bytes(self, code, data, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", 'attachment; filename="opinion.xlsx"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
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
        elif path == "/api/opinion/agent":
            self._json(*opinion_agent_poll((parse_qs(url.query).get("job") or [""])[0]))
        elif path == "/healthz":
            self._send(200, "ok", "text/plain; charset=utf-8")
        else:
            self._send(404, "없는 주소입니다. / 로 들어가세요.", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def do_POST(self):
        url = urlsplit(self.path)
        path = url.path
        routes = {"/api/opinion": "draft", "/api/opinion/agent": "agent", "/api/opinion/xlsx": "xlsx"}
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0:                                        # 음수면 rfile.read(-1) 이 한도 없이 끝까지 읽는다
            self._json(400, {"error": "Content-Length 가 잘못되었습니다"})
            return
        if path == "/api/upload":                        # 파일 그대로 — 의견서 요청(MAX_BODY)과 한도가 다르다
            self._upload(parse_qs(url.query), n)
            return
        if n > MAX_BODY:
            if n <= 10 * MAX_BODY:                       # 다 읽어 버려야 브라우저가 답을 받는다
                self.rfile.read(n)
            self._json(413, {"error": f"보낸 내용이 너무 큽니다({n // 1024 // 1024}MB > {MAX_BODY // 1024 // 1024}MB)"})
            return
        raw = self.rfile.read(n) if n else b""
        if path == "/api/opinion/read":                  # 엑셀 그대로 — JSON 이 아니다
            self._read_opinion(parse_qs(url.query), raw)
            return
        if path not in routes:
            self._send(404, "없는 주소입니다.", "text/plain; charset=utf-8")
            return
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "JSON 이 아닙니다"})
            return
        try:
            kind = routes[path]
            if kind == "draft":
                self._json(*opinion_draft(self.docs_root, body))
            elif kind == "agent":
                self._json(*opinion_agent_start(self.docs_root, body))
            else:
                try:
                    self._bytes(200, excel.write(body), XLSX)
                except excel.FormMissing as e:
                    self._json(409, {"error": str(e)})
        except BadRequest as e:
            self._json(400, {"error": str(e)})
        except Exception as e:
            self._json(500, {"error": f"{type(e).__name__}: {e}"})

    def _read_opinion(self, q, raw):
        name = (q.get("name") or [""])[0]
        try:
            j = opinion_merge.read(raw, name)
        except opinion_merge.NotOpinion as e:
            self._json(400, {"error": f"{name}: {e}"})
            return
        except Exception as e:
            self._json(500, {"error": f"{type(e).__name__}: {e}"})
            return
        self._json(200, dict(j, org=(os.environ.get("QMO_REVIEW_ORG") or "").strip()))

    def _upload(self, q, n):
        if n > MAX_UPLOAD:
            if n <= 2 * MAX_UPLOAD:                      # 다 읽어 버려야 브라우저가 답을 받는다
                self.rfile.read(n)
            self._json(413, {"error": f"파일이 너무 큽니다({n // 1024 // 1024}MB > {MAX_UPLOAD // 1024 // 1024}MB)"})
            return
        data = self.rfile.read(n) if n else b""
        one = lambda k: (q.get(k) or [""])[0]
        try:
            self._json(*save_upload(self.docs_root, one("folder"), one("name"), data, one("replace") == "1"))
        except Exception as e:
            self._json(500, {"error": f"{type(e).__name__}: {e}"})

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


SETTINGS = ("QMO_LLM_URL", "QMO_LLM_MODEL", "QMO_REVIEW_ORG", "QMO_PORT")


def start(host="0.0.0.0", port=None, docs_root=None):
    """서버 켜기 — 저장소 맨 위의 .qmo.env 를 스스로 읽고(어느 운영체제·폴더든) 포트를 정해 serve. 읽은 설정은 이름만 알린다"""
    load_env()
    if ENV_PATH.is_file():
        have = [k for k in SETTINGS if os.environ.get(k)]
        print(f"[서버] 설정 파일(.qmo.env)을 읽음 — 설정된 것: {', '.join(have) or '없음'}", flush=True)
    else:
        print("[서버] 설정 파일(.qmo.env)이 없음 — 저장소 맨 위의 .qmo.env.example 을 복사해 만든다", flush=True)
    if not os.environ.get("QMO_LLM_URL"):
        print("[서버] 사내 LLM 주소(QMO_LLM_URL)가 없어 오탈자 검사와 의견서 '에이전트로 쓰기'는 쓸 수 없음", flush=True)
    serve(host, server_port(port), docs_root)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="qmo serve")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=None, help="포트 (기본: .qmo.env 의 QMO_PORT, 없으면 8600)")
    ap.add_argument("--docs", default=None, help="HWPX 문서 폴더 (기본: 프로젝트의 documents/)")
    a = ap.parse_args(argv)
    start(a.host, a.port, a.docs)
