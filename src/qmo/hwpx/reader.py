"""HWPX → 블록 목록 (제목·문단·표·그림).

`hwpx_viewer.py` 의 읽기 부분을 그대로 옮겨 왔다. 바뀐 것은 하나뿐이다.
- 블록마다 문서 안 차례 번호 `seq` 를 붙인다. `loc` 의 tbl/pic 번호는 run 안 차례라서
  한 문단에 표가 여럿이면 겹칠 수 있기 때문이다(docs/01_체크_분석.md 5.2).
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


def load_header(z):
    """header.xml -> 스타일 이름, 문단모양별 개요수준, 글자모양(굵기/크기), 배경색"""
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

    def para_text(self, p):
        out = []
        for r in p.findall(HP + "run"):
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
        return "".join(out)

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
            text = self.para_text(p).strip()
            lvl = self.outline.get(p.get("paraPrIDRef"))
            if text:
                blk = {"loc": ploc, "seq": self.next_seq(), "text": text,
                       "style": self.styles.get(p.get("styleIDRef")), **self.para_fmt(p)}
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
