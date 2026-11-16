"""식별자·범위·TBD·문서번호 다루기.

규칙은 reference/09_체크별_로직.md 0장을 따른다.
- 식별자 꼴: `RQ|DS - 종류(2~3자) - 구성(2자) - 분류(2자) - 번호(3자리)`. 예: RQ-FR-SV-RC-005
- 범위: `…-005~007` 은 005·006·007 로 펼쳐 읽는다.
- TBD 로 보는 글: TBD, TODO, 미정, 추후 작성 (`미정의` 는 아님)
"""
import re

_WS = re.compile(r"\s+")

ID_BODY = r"(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3}"
RE_ID = re.compile(r"(?<![A-Za-z0-9])(" + ID_BODY + r")(?:\s*~\s*(\d{3}))?")
RE_TBD = re.compile(r"TBD|TODO|미정(?!의)|추후\s*작성")
RE_TITLE_ID = re.compile(r"^(?P<name>.*?)\s*\[\s*(?:ID\s*:\s*)?(?P<ids>[^\]]*?)\s*\]\s*$")
RE_DOCNO = re.compile(r"(?<![A-Za-z0-9-])[A-Z]{2,}-[A-Z]{2}-\d{3}(?!\d)")  # 앞에 - 가 오면 식별자의 꼬리(RQ-FR-SV-RE-001 의 SV-RE-001)라 뺀다
RE_VERSION = re.compile(r"[_\s]v(\d+)[._](\d+)", re.I)


def k(s):
    """공백·줄바꿈을 모두 지운 글 (뜻 비교용)"""
    return _WS.sub("", s or "")


def ids_in(text):
    """글 안의 식별자를 나온 차례대로. 범위(~)는 펼치고, 같은 것은 한 번만."""
    out = []
    for m in RE_ID.finditer(text or ""):
        first, end = m.group(1), m.group(2)
        out.append(first)
        if end:
            head, start, stop = first[:-3], int(first[-3:]), int(end)
            if stop > start:  # 시작 > 끝이면 펼치지 않는다
                out += [f"{head}{n:03d}" for n in range(start + 1, stop + 1)]
    return list(dict.fromkeys(out))


def rq_list(text):
    """글 안의 요구사항 ID (차례 유지)"""
    return [i for i in ids_in(text) if i.startswith("RQ-")]


def has_tbd(text):
    return bool(RE_TBD.search(text or ""))


def kind_of(id_):
    """식별자의 종류코드. RQ-FR-… → FR, DS-SCD-… → SCD"""
    parts = id_.split("-")
    return parts[1] if len(parts) > 1 else ""


def read_title(title):
    """장절 제목 → (이름, 식별자). `이름 [ID: 식별자]` 꼴을 먼저 보고, 아니면 제목 안 첫 식별자."""
    t = (title or "").strip()
    m = RE_TITLE_ID.match(t)
    if m:
        found = ids_in(m.group("ids"))
        if found:
            return m.group("name").strip(), found[0]
    found = ids_in(t)
    return t, (found[0] if found else None)


def file_info(filename):
    """파일 이름 → 문서번호, 버전. 앞의 `(…)` 는 무시한다."""
    base = re.sub(r"^\(.*?\)\s*", "", filename or "")
    docno = RE_DOCNO.search(base)
    ver = RE_VERSION.search(base)
    return {
        "name": filename,
        "docno": docno.group(0) if docno else None,
        "version": f"{ver.group(1)}.{ver.group(2)}" if ver else None,
    }
