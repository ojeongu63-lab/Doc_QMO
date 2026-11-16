"""문서 지도 뷰어 HTML 만들기

뷰어 HTML 하나에 세 가지를 넣는다.
- 미리 만든 문서 지도(파이썬 `qmo map` 결과) — 없으면 빈 화면
- 설정값(config.toml 을 JSON 으로)
- 브라우저 안에서 HWPX 를 읽고 문서 지도를 만드는 JavaScript(js/) — 끌어다 놓은 파일을 그 자리에서 처리
"""
import json
from pathlib import Path

from ..config import CFG

HERE = Path(__file__).parent
TEMPLATE_PATH = HERE / "template.html"
JS_FILES = ["zip.js", "xml.js", "reader.js", "docmap.js"]


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def lib_js():
    return "\n".join((HERE / "js" / f).read_text(encoding="utf-8") for f in JS_FILES)


def build_html(docs=()):
    """docs: [{'name': 화면에 보일 이름, 'blocks': 읽기 결과 블록, 'map': 문서 지도}] → HTML 글.
    docs 가 비면 '파일을 끌어다 놓으세요' 화면으로 열린다."""
    html = TEMPLATE_PATH.read_text(encoding="utf-8")
    html = html.replace("/*__LIB__*/", lib_js())
    html = html.replace("__CONFIG__", _json(CFG))
    return html.replace("__DATA__", _json(list(docs)))      # 문서 글은 맨 나중에 넣는다(문서 안 글이 자리표로 바뀌지 않게)
