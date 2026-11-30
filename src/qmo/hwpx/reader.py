"""HWPX → 블록 목록 (제목·문단·표·그림).

처음 만든 혼자 도는 뷰어(hwpx_viewer.py — 지금은 저장소에 없다)의 읽기 부분에서 시작했다. 거기서 바뀐 것은 둘이다.
- 블록마다 문서 안 차례 번호 `seq` 를 붙인다. `loc` 의 tbl/pic 번호는 run 안 차례라서
  한 문단에 표가 여럿이면 겹칠 수 있기 때문이다.
- 글자색: 검은색이 아닌 글자가 있으면 문단·칸에 `colors` 를 붙인다(공통-18 파란 글씨, 뷰어가 색으로 보임).
  `colors` 는 글을 색마다 나눈 조각 [[글, 색 또는 None], ...] 이고 조각을 이으면 `text` 와 같다.
"""
import re
import zipfile
from xml.etree import ElementTree as ET

NS = {
    "hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
    "hh": "http://www.hancom.co.kr/hwpml/2011/head",
    "hc": "http://www.hancom.co.kr/hwpml/2011/core",
    "opf": "http://www.idpf.org/2007/opf/",
}
HP = "{%s}" % NS["hp"]
HH = "{%s}" % NS["hh"]
HC = "{%s}" % NS["hc"]
RE_HEX = re.compile(r"#[0-9A-F]{6}")


def color_of(value):
    """글자색 → '#RRGGBB'(대문자). 검은색·없음·알 수 없는 꼴은 None"""
    c = (value or "").upper()
    return c if RE_HEX.fullmatch(c) and c != "#000000" else None


def merge(pieces):
    """이웃한 같은 색 조각을 합친다"""
    out = []
    for t, c in pieces:
        if out and out[-1][1] == c:
            out[-1][0] += t
        else:
            out.append([t, c])
    return out


def trim_pieces(pieces):
    """글 조각들 → 앞뒤 공백을 뗀 글(strip)의 조각들. 공백뿐인 조각은 색 없음으로 본다.
    색 있는 조각이 하나도 없으면 None"""
    raw = "".join(t for t, _ in pieces)
    lead, end = len(raw) - len(raw.lstrip()), len(raw.rstrip())
    out, pos = [], 0
    for t, c in pieces:
        a, b = max(lead, pos), min(end, pos + len(t))
        if a < b:
            s = t[a - pos:b - pos]
            out.append([s, c if s.strip() else None])
        pos += len(t)
    out = merge(out)
    return out if any(c for _, c in out) else None


def join_colors(blocks):
    """칸 안 문단들의 조각 → 칸 글(문단을 줄바꿈으로 이은 글)의 조각. 색 있는 문단이 없으면 None"""
    texted = [b for b in blocks if b.get("text")]
    if not any(b.get("colors") for b in texted):
        return None
    pieces = []
    for i, b in enumerate(texted):
        if i:
            pieces.append(["\n", None])
        pieces += [list(x) for x in (b.get("colors") or [[b["text"], None]])]
    return merge(pieces)


def load_header(z):
    """header.xml -> 스타일 이름, 문단모양별 개요수준, 글자모양(굵기/크기/글자색), 배경색"""
    h = ET.fromstring(z.read("Contents/header.xml"))
    styles = {s.get("id"): s.get("name") for s in h.iter(HH + "style")}
    outline = {}
    for pp in h.iter(HH + "paraPr"):
        hd = pp.find(HH + "heading")
        if hd is not None and hd.get("type") == "OUTLINE":
            outline[pp.get("id")] = int(hd.get("level")) + 1  # 1-based
    chars = {}
    for cp in h.iter(HH + "charPr"):
        chars[cp.get("id")] = {
            "size": int(cp.get("height", "1000")) / 100,
            "bold": cp.find(HH + "bold") is not None,
            "color": color_of(cp.get("textColor")),
        }
    fills = {}
    for bf in h.iter(HH + "borderFill"):
        wb = bf.find(".//" + HC + "winBrush")
        c = wb.get("faceColor") if wb is not None else None
        fills[bf.get("id")] = None if c in (None, "none", "#FFFFFF") else c
    return styles, outline, chars, fills


def section_files(z):
    hpf = ET.fromstring(z.read("Contents/content.hpf"))
    items = {i.get("id"): i.get("href") for i in hpf.iter("{%s}item" % NS["opf"])}
    spine = [r.get("idref") for r in hpf.iter("{%s}itemref" % NS["opf"])]
    secs = [items[s] for s in spine if s in items and "section" in items[s]]
    return secs or sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n))


class Builder:
    def __init__(self, styles, outline, chars, fills):
        self.styles, self.outline, self.chars, self.fills = styles, outline, chars, fills
        self.counter = [0] * 10
        self.seq = 0

    def next_seq(self):
        self.seq += 1
        return self.seq

    def para_pieces(self, p):
        """문단 → run 마다 [글, 글자색]"""
        pieces = []
        for r in p.findall(HP + "run"):
            out = []
            for t in r.findall(HP + "t"):
                out.append(t.text or "")
                for ch in t:  # 문단 안 강제 줄바꿈/탭을 보존
                    if ch.tag == HP + "lineBreak":
                        out.append("\n")
                    elif ch.tag == HP + "tab":
                        out.append("\t")
                    else:
                        out.append("".join(ch.itertext()))
                    out.append(ch.tail or "")
            pieces.append(["".join(out), self.chars.get(r.get("charPrIDRef"), {}).get("color")])
        return pieces

    def para_fmt(self, p):
        cps = [self.chars.get(r.get("charPrIDRef"), {}) for r in p.findall(HP + "run")]
        return {
            "bold": any(c.get("bold") for c in cps),
            "size": max([c.get("size", 10) for c in cps] or [10]),
        }

    def paragraphs(self, plist, loc):
        """문단 목록 -> 블록 목록. 문단 안의 표/그림은 문단 뒤에 별도 블록으로 펼침."""
        out = []
        for i, p in enumerate(plist):
            ploc = f"{loc}/p{i}"
            pieces = self.para_pieces(p)
            text = "".join(t for t, _ in pieces).strip()
            lvl = self.outline.get(p.get("paraPrIDRef"))
            if text:
                blk = {"loc": ploc, "seq": self.next_seq(), "text": text,
                       "style": self.styles.get(p.get("styleIDRef")), **self.para_fmt(p)}
                colors = trim_pieces(pieces)
                if colors:
                    blk["colors"] = colors
                if lvl and "/" not in loc:  # 본문 최상위 문단만 제목 후보
                    self.counter[lvl - 1] += 1
                    self.counter[lvl:] = [0] * (len(self.counter) - lvl)
                    blk.update(type="heading", level=lvl,
                               number=".".join(str(n) for n in self.counter[:lvl]))
                else:
                    blk["type"] = "paragraph"
                out.append(blk)
            for r in p.findall(HP + "run"):
                for j, ctrl in enumerate(r):
                    if ctrl.tag == HP + "tbl":
                        out.append(self.table(ctrl, f"{ploc}/tbl{j}"))
                    elif ctrl.tag == HP + "pic":
                        img = ctrl.find(".//" + HC + "img")
                        out.append({"type": "image", "loc": f"{ploc}/pic{j}", "seq": self.next_seq(),
                                    "ref": img.get("binaryItemIDRef") if img is not None else None})
        return out

    def table(self, tbl, loc):
        R, C = int(tbl.get("rowCnt")), int(tbl.get("colCnt"))
        seq = self.next_seq()
        cells = []
        grid = [[None] * C for _ in range(R)]
        for tr in tbl.findall(HP + "tr"):
            for tc in tr.findall(HP + "tc"):
                a, s = tc.find(HP + "cellAddr"), tc.find(HP + "cellSpan")
                r, c = int(a.get("rowAddr")), int(a.get("colAddr"))
                rs, cs = int(s.get("rowSpan")), int(s.get("colSpan"))
                sub = tc.find(HP + "subList")
                blocks = self.paragraphs(sub.findall(HP + "p") if sub is not None else [], f"{loc}/r{r}c{c}")
                text = "\n".join(b["text"] for b in blocks if b.get("text"))
                k = len(cells)
                cells.append({
                    "r": r, "c": c, "rs": rs, "cs": cs, "text": text,
                    "bg": self.fills.get(tc.get("borderFillIDRef")),
                    "bold": any(b.get("bold") for b in blocks),
                    "children": [b for b in blocks if b["type"] != "paragraph"],  # 중첩 표/그림
                })
                colors = join_colors(blocks)
                if colors:
                    cells[-1]["colors"] = colors
                for rr in range(r, min(r + rs, R)):
                    for cc in range(c, min(c + cs, C)):
                        grid[rr][cc] = k  # 병합 셀은 같은 셀 번호로 채움
        return {"type": "table", "loc": loc, "seq": seq, "rows": R, "cols": C, "cells": cells, "grid": grid}


def convert(path):
    """HWPX 파일 → {'source': 경로, 'blocks': [...]}"""
    with zipfile.ZipFile(path) as z:
        b = Builder(*load_header(z))
        doc = {"source": str(path), "blocks": []}
        for si, name in enumerate(section_files(z)):
            root = ET.fromstring(z.read(name))
            doc["blocks"] += b.paragraphs(root.findall(HP + "p"), f"s{si}")
        return doc
