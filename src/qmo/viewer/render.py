"""문서 지도 뷰어 HTML 만들기"""
import json
from pathlib import Path

TEMPLATE_PATH = Path(__file__).with_name("template.html")


def build_html(docs):
    """docs: [{'name': 화면에 보일 이름, 'blocks': 읽기 결과 블록, 'map': 문서 지도}] → HTML 글"""
    data = json.dumps(docs, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE_PATH.read_text(encoding="utf-8").replace("__DATA__", data)
