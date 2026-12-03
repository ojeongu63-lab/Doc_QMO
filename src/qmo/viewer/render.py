"""문서 지도 뷰어 HTML 만들기

뷰어 HTML 하나에 다음을 넣는다(template.html 은 뼈대만).
- 화면 모양(ui/style.css)과 화면 코드(ui/*.js — 역할별 파일을 UI_FILES 차례로 이어 붙임)
- 미리 만든 문서 지도(파이썬 `qmo map` 결과) — 없으면 빈 화면
- 설정값(config.toml 을 JSON 으로)
- 브라우저 안에서 HWPX 를 읽고 문서 지도를 만드는 JavaScript(js/) — 끌어다 놓은 파일을 그 자리에서 처리
"""
import json
from pathlib import Path

from .. import config

HERE = Path(__file__).parent
TEMPLATE_PATH = HERE / "template.html"
JS_FILES = ["zip.js", "xml.js", "reader.js", "docmap.js"]
UI_FILES = ["base.js", "doc.js", "checks.js", "map.js", "select_core.js", "select.js", "opinion_core.js", "opinion.js", "merge_core.js", "merge.js", "app.js"]     # 한 <script> 에 이어 붙인다 — 전역 값·함수를 같이 쓴다. app.js(시작)는 맨 끝


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def lib_js():
    return "\n".join((HERE / "js" / f).read_text(encoding="utf-8") for f in JS_FILES)


def ui_js():
    return "\n".join((HERE / "ui" / f).read_text(encoding="utf-8") for f in UI_FILES)


def style_css():
    return (HERE / "ui" / "style.css").read_text(encoding="utf-8")


def build_html(docs=(), fresh_config=False, server=False):
    """docs: [{'name': 화면에 보일 이름, 'blocks': 읽기 결과 블록, 'map': 문서 지도}] → HTML 글.
    docs 가 비면 '파일을 끌어다 놓으세요' 화면으로 열린다.
    fresh_config: 설정 파일을 지금 다시 읽는다(서버가 요청마다 최신 설정을 쓰게).
    server: 서버가 내보내는 뷰어 — '문서 고르기'로 서버의 문서를 검토할 수 있다."""
    html = TEMPLATE_PATH.read_text(encoding="utf-8")
    html = html.replace("/*__STYLE__*/", style_css())
    html = html.replace("/*__LIB__*/", lib_js())
    html = html.replace("/*__UI__*/", ui_js())
    html = html.replace("__SERVER__", "true" if server else "false")
    html = html.replace("__CONFIG__", _json(config.load() if fresh_config else config.CFG))
    return html.replace("__DATA__", _json(list(docs)))      # 문서 글은 맨 나중에 넣는다(문서 안 글이 자리표로 바뀌지 않게)
