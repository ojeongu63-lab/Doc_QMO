"""식별자·범위·TBD·문서번호 다루기.

규칙은 reference/09_체크별_로직.md 0장을 따른다.
- 식별자 꼴: `RQ|DS - 종류(2~3자) - 구성(2자) - 분류(2자) - 번호(3자리)`. 예: RQ-FR-SV-RC-005
- 범위: `…-005~007` 은 005·006·007 로 펼쳐 읽는다.
- 붙은 식별자: `…-002RQ-…` 처럼 구분자 없이 이어진 식별자는 갈라 읽는다(공통-15 가 지적한다).
- TBD 로 보는 글: TBD, TODO, 미정, 추후 작성 (`미정의` 는 아님)
"""
import re

_WS = re.compile(r"\s+")

ID_BODY = r"(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3}"
RE_ID = re.compile(r"(?<![A-Za-z0-9])(" + ID_BODY + r")(?:\s*~\s*(" + ID_BODY + r"|\d{3})(?!\d))?")  # 범위 끝: '~007' 또는 '~ RQ-…-007'
RE_TBD = re.compile(r"TBD|TODO|미정(?!의)|추후\s*작성")
RE_TITLE_ID = re.compile(r"^(?P<name>.*?)\s*\[\s*(?:ID\s*:\s*)?(?P<ids>[^\]]*?)\s*\]\s*$")
RE_DOCNO = re.compile(r"(?<![A-Za-z0-9-])[A-Z]{2,}-[A-Z]{2}-\d{3}(?!\d)")  # 앞에 - 가 오면 식별자의 꼬리(RQ-FR-SV-RE-001 의 SV-RE-001)라 뺀다
RE_VERSION = re.compile(r"[_\s]v(\d+)[._](\d+)", re.I)
RE_VERSION_TAIL = re.compile(r"[_\s]v\d+[._]\d+.*$", re.I)
RE_DATE = re.compile(r"(\d{2,4})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")
RE_VER_NUM = re.compile(r"(\d+)\s*\.\s*(\d+)")
RE_KIND_WORD = re.compile(r"(기본|상세)\s*설계서")
RE_GROUP_CODE = re.compile(r"\(\s*([A-Z]{2,3})\s*\)\s*$")       # 종류별 장 제목 끝의 '(FR)'
RE_TOC_LINE = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+(.+?)(?:\s*\t\s*|\s*[.·…]{2,}\s*|\s+)(\d+)\s*$")  # '1.1. 목적<탭>7'
RE_TOC_MARK = re.compile(r"^\s*<\s*(.+?)\s*>\s*$")               # '<제목 차례>'
RE_CAND = re.compile(r"(?<![A-Za-z0-9-])((?:RQ|DS)-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)")      # 식별자처럼 보이는 글(꼴이 틀려도)
RE_GLUED = re.compile(r"[A-Za-z]+(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-[0-9]{3}(?![0-9])")   # 앞에 영문자가 붙은 식별자
RE_CONCAT = re.compile(r"(?<![A-Za-z0-9])(?:" + ID_BODY.replace(r"\d", "[0-9]") + r"(?:~[0-9]{3})?){2,}")   # 구분자 없이 이어진 식별자 둘 이상(범위 끝 뒤 포함)
RE_UNGLUE = re.compile(r"([0-9]{3})(?=(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-[0-9]{3})")       # 이어진 곳(번호 바로 뒤 식별자)
RE_REF = re.compile(r"^\s*\[(\d{2})\]")                     # 참고문헌 번호 '[01] …'
RE_COVER = re.compile(r"^\s*([^:：]{2,12}?)\s*[:：]\s*(.*)$")  # 표지의 '라벨: 값'


def k(s):
    """공백·줄바꿈을 모두 지운 글 (뜻 비교용)"""
    return _WS.sub("", s or "")


def _span(first, end):
    """범위 하나 → (펼친 식별자들, 오류 글 또는 None). end 는 '007' 또는 식별자 전체.
    시작 > 끝이거나 앞부분이 다르면 펼치지 않는다(끝까지 식별자로 적었으면 그 식별자도 넣는다)."""
    head, start = first[:-3], int(first[-3:])
    whole = len(end) > 3
    if whole and end[:-3] != head:
        return [first, end], f"{first}~{end}: 앞부분이 다름"
    stop = int(end[-3:])
    if stop < start:
        return ([first, end] if whole else [first]), f"{first}~{end}: 시작이 끝보다 큼"
    return [f"{head}{n:03d}" for n in range(start, stop + 1)], None


def unglue(text):
    """구분자 없이 이어진 식별자 사이에 띄어쓰기를 넣는다 — '…-002RQ-…' → '…-002 RQ-…'"""
    return RE_UNGLUE.sub(r"\1 ", text or "")


def ids_in(text):
    """글 안의 식별자를 나온 차례대로. 범위(~)는 펼치고, 같은 것은 한 번만. 붙은 식별자는 갈라 읽는다."""
    out = []
    for m in RE_ID.finditer(unglue(text)):
        out += _span(m.group(1), m.group(2))[0] if m.group(2) else [m.group(1)]
    return list(dict.fromkeys(out))


def ranges(text):
    """글 안의 범위(~) 표기들 → [(적은 글, 오류 글 또는 None)] (상세-04 범위 오류, 상세-05 범위 표기)"""
    return [(m.group(0), _span(m.group(1), m.group(2))[1]) for m in RE_ID.finditer(unglue(text)) if m.group(2)]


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


def title_name(title):
    """제목이 '이름 [ID: 식별자]' 꼴이면 이름, 아니면 '' (기본-01 이 장절 제목·목차의 이름으로 견준다)"""
    m = RE_TITLE_ID.match(re.sub(r"[\r\n]+", " ", (title or "").strip()))
    return m.group("name").strip() if m and ids_in(m.group("ids")) else ""


def parse_date(text):
    """날짜 글 → 'YYYY-MM-DD'. 꼴 차이(2026.09.18. / 2026. 09. 18 / 26-9-18)는 무시하고 두 자리 연도는 2000 을 더한다."""
    m = RE_DATE.search(text or "")
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 100:
        y += 2000
    return f"{y:04d}-{mo:02d}-{d:02d}"


def parse_version(text):
    """버전 글 → '숫자.숫자'. v1.2 / 1.2 / v.1.2 는 모두 '1.2'."""
    m = RE_VER_NUM.search(text or "")
    return f"{int(m.group(1))}.{int(m.group(2))}" if m else None


def file_info(filename):
    """파일 이름 → 문서번호, 버전, 문서명. 앞의 `(…)` 는 무시한다.
    문서명은 문서번호·버전·'기본설계서/상세설계서'를 떼고 밑줄을 띄어쓰기로 바꾼 것(짝 문서를 찾는 데 쓴다).
    예: ABC-DS-010_ISO-8601_날짜_표기_적용_상세설계서_v2.0.hwpx → 'ISO-8601 날짜 표기 적용'"""
    base = re.sub(r"^\(.*?\)\s*", "", filename or "")
    docno = RE_DOCNO.search(base)
    ver = RE_VERSION.search(base)
    title = re.sub(r"\.hwpx?$", "", base, flags=re.I)
    if docno:
        title = title.replace(docno.group(0), "", 1)
    title = RE_KIND_WORD.sub("", RE_VERSION_TAIL.sub("", title))
    title = re.sub(r"[_\s]+", " ", title).strip()
    return {
        "name": filename,
        "docno": docno.group(0) if docno else None,
        "version": f"{ver.group(1)}.{ver.group(2)}" if ver else None,
        "title": title or None,
    }
