"""문서 보기 — 문서 하나를 읽고 찾는 창. 에이전트 도구(목차·읽기·ID 찾기·낱말 찾기), 대조(원문에 있나),
검토의견서 틀 줄(자리의 장절 이름)이 함께 쓴다.

읽기 결과 블록(blocks)과 문서 지도(map)만 본다. 자리(loc)는 뷰어와 같은 꼴 — 문단 's0/p3', 표 's0/p5/tbl0',
칸 's0/p5/tbl0/r1c2', 칸 안 표는 그 뒤로 이어짐. 문서 글은 메모리에만 둔다(load 의 기억도 메모리).
"""
import hashlib
import threading
from collections import OrderedDict
from pathlib import Path

from .. import ids as iu
from ..config import CFG
from ..docmap import build_map
from ..hwpx import convert

K = iu.k
SEP = "\x00"            # 글 조각 사이 — 공백을 지운 비교가 조각 경계를 넘지 않게


def _excerpt_len():
    return (CFG.get("opinion") or {}).get("excerpt", 120)


def _clip(text, at=0, n=None):
    """at 근처 n 글자(공백 한 칸으로)"""
    n = n or _excerpt_len()
    t = " ".join(str(text or "").split())
    if len(t) <= n:
        return t
    s = max(0, min(at - n // 3, len(t) - n))
    return ("…" if s else "") + t[s:s + n] + ("…" if s + n < len(t) else "")


def clean_loc(loc):
    """모델이 붙여 오는 괄호·공백을 뗀 자리"""
    return str(loc or "").strip().strip("[]()<>`'\" ").strip()


class DocView:
    def __init__(self, blocks, m):
        self.blocks, self.m = blocks, m
        f = m.get("file") or {}
        self.kind = m.get("kind")
        self.file, self.docno, self.title = f.get("name") or "", f.get("docno") or "", f.get("title") or ""
        self._top = {b["loc"]: i for i, b in enumerate(blocks)}
        secs = [(self._top[s["loc"]], s) for s in m.get("sections", []) if s["loc"] in self._top]
        self._secs = sorted(secs, key=lambda x: x[0])
        self._units = []                       # (자리, 글, 최상위 블록 차례) — 문단·제목·표 칸(칸 안 표까지)
        for i, b in enumerate(blocks):
            self._walk(b, i)
        self._all = SEP.join(K(t) for _, t, _ in self._units)
        self.sig = hashlib.sha1(self._all.encode("utf-8")).hexdigest()[:16]     # 글이 같으면 같은 값 — 에이전트 기억 열쇠

    def _walk(self, b, i):
        if b.get("type") == "table":
            for c in b.get("cells", []):
                self._units.append((f"{b['loc']}/r{c['r']}c{c['c']}", c.get("text") or "", i))
                for x in c.get("children") or []:
                    self._walk(x, i)
        else:
            self._units.append((b["loc"], b.get("text") or "", i))

    # ------------------------------------------------------------ 자리
    def _find(self, loc, bs=None):
        """자리 → (블록, 칸 또는 None). 뷰어 doc.js 의 find() 와 같은 규칙"""
        for b in self.blocks if bs is None else bs:
            if b["loc"] == loc:
                return b, None
            if b.get("type") == "table" and loc.startswith(b["loc"] + "/"):
                for c in b.get("cells", []):
                    cl = f"{b['loc']}/r{c['r']}c{c['c']}"
                    if cl == loc:
                        return b, c
                    if loc.startswith(cl + "/"):
                        r = self._find(loc, c.get("children") or [])
                        if r:
                            return r
        return None

    def _top_of(self, loc):
        parts = clean_loc(loc).split("/")
        for n in range(len(parts), 0, -1):
            i = self._top.get("/".join(parts[:n]))
            if i is not None:
                return i
        return None

    def section_of(self, loc):
        """자리가 속한 장절(문서 지도 sections 의 항목) — 그 자리 앞의 마지막 장절 제목. 첫 장절 앞이면 None"""
        i = self._top_of(loc) if loc else None
        if i is None:
            return None
        found = None
        for j, s in self._secs:
            if j > i:
                break
            found = s
        return found

    def section_label(self, loc):
        s = self.section_of(loc)
        return f"{s['number']} {' '.join(s['title'].split())}" if s else ""

    def outline(self):
        return [f"{s['number']} {' '.join(s['title'].split())}" for _, s in self._secs]

    # ------------------------------------------------------------ 읽기
    def text_at(self, loc):
        r = self._find(clean_loc(loc))
        if not r:
            return None
        b, c = r
        if c is not None:
            return c.get("text") or ""
        if b.get("type") == "table":
            return SEP.join(x.get("text") or "" for x in b.get("cells", []))
        return b.get("text") or ""

    def _row(self, b, r):
        cells = sorted((x for x in b.get("cells", []) if x["r"] == r), key=lambda x: x["c"])
        return " | ".join(" ".join((x.get("text") or "").split()) for x in cells)

    def read(self, loc):
        """자리의 글. 칸이면 그 행 전체(0행이 아니면 0행을 머리로), 표면 앞 10행, 문단이면 그 글. 없는 자리면 None"""
        r = self._find(clean_loc(loc))
        if not r:
            return None
        b, c = r
        if c is not None:
            row = "이 행: " + self._row(b, c["r"])
            return ("머리: " + self._row(b, 0) + "\n" + row) if c["r"] > 0 else row
        if b.get("type") == "table":
            return "\n".join(f"{n}행: {self._row(b, n)}" for n in range(min(b.get("rows", 0), 10)))
        return b.get("text") or ""

    # ------------------------------------------------------------ 찾기
    def find_id(self, id_, limit=20):
        """그 ID 가 나오는 곳 모두(공백·줄바꿈 차이 무시)"""
        want = K(id_)
        out = []
        if not want:
            return out
        for loc, text, _ in self._units:
            at = K(text).find(want)
            if at >= 0:
                out.append({"loc": loc, "section": self.section_label(loc), "excerpt": _clip(text, at)})
                if len(out) >= limit:
                    break
        return out

    def search(self, words, top=None):
        """낱말(공백으로 가름)이 들어 있는 개수로 점수 — 문단·제목·표 칸. 점수 높은 차례, 같으면 문서 차례"""
        top = top or (CFG.get("opinion") or {}).get("search_top", 5)
        ws = [K(w) for w in str(words or "").split() if K(w)]
        hits = []
        for n, (loc, text, _) in enumerate(self._units):
            kt = K(text)
            score = sum(1 for w in ws if w in kt)
            if score:
                hits.append((-score, n, loc, text))
        hits.sort()
        return [{"loc": loc, "section": self.section_label(loc), "excerpt": _clip(text), "score": -s}
                for s, _, loc, text in hits[:top]]

    def has(self, text):
        """문서 어딘가(문단·제목·모든 칸)에 그 글이 있나 — 공백 무시, 조각 경계는 넘지 않음"""
        t = K(text)
        return bool(t) and t in self._all


_CACHE, _LOCK, _MAX = OrderedDict(), threading.Lock(), 8


def load(path):
    """HWPX 파일 → DocView. (경로, 고친 시각) 열쇠로 메모리에 최근 몇 개를 기억한다(디스크에 남기지 않음)"""
    p = Path(path)
    key = (str(p.resolve()), p.stat().st_mtime_ns)
    with _LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
    tree = convert(p)
    v = DocView(tree["blocks"], build_map(tree, p.name))
    with _LOCK:
        _CACHE[key] = v
        while len(_CACHE) > _MAX:
            _CACHE.popitem(last=False)
    return v
