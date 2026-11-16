"""HWPX 문서 구조 변환기

HWPX 파일을 넣으면 두 가지가 나옵니다.
  1) <문서이름>_tree.json  : 제목/본문/표/그림을 구조화한 결과
  2) <문서이름>_viewer.html : 그 결과를 원문처럼 펼쳐 보는 뷰어 (브라우저로 열기)

사용법
  python hwpx_viewer.py 문서.hwpx                  문서 하나
  python hwpx_viewer.py 상위.hwpx 하위.hwpx        여러 문서를 뷰어 하나에 (문서구조뷰어.html)
  python hwpx_viewer.py 문서.hwpx -o 결과폴더      저장 위치 지정
  python hwpx_viewer.py                            파일 선택 창이 열림

필요한 것: Python 3.8 이상. 추가 설치 없음.
"""
import argparse, os
import sys, json, zipfile, re, collections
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
                blk = {"loc": ploc, "text": text, "style": self.styles.get(p.get("styleIDRef")), **self.para_fmt(p)}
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
                        out.append({"type": "image", "loc": f"{ploc}/pic{j}",
                                    "ref": img.get("binaryItemIDRef") if img is not None else None})
        return out

    def table(self, tbl, loc):
        R, C = int(tbl.get("rowCnt")), int(tbl.get("colCnt"))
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
        return {"type": "table", "loc": loc, "rows": R, "cols": C, "cells": cells, "grid": grid}


def convert(path):
    with zipfile.ZipFile(path) as z:
        b = Builder(*load_header(z))
        doc = {"source": path, "blocks": []}
        for si, name in enumerate(section_files(z)):
            root = ET.fromstring(z.read(name))
            doc["blocks"] += b.paragraphs(root.findall(HP + "p"), f"s{si}")
        return doc


TEMPLATE = r'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>문서 구조 뷰어</title>
<style>
:root{--bg:#f6f5f1;--panel:#fff;--ink:#1f1e1c;--sub:#6b6a66;--line:#dddbd3;--label:#ecebe5;--acc:#1f5fa8;--accbg:#e4eefb;--hit:#fde9a8;--h:#0f6e56;--hbg:#e1f5ee;--t:#7a3f12;--tbg:#faeeda;--p:#555;--pbg:#eeede8;--i:#7a2a52;--ibg:#fbeaf0}
@media (prefers-color-scheme:dark){:root{--bg:#1b1b1a;--panel:#242422;--ink:#ecebe6;--sub:#a3a29c;--line:#3a3a37;--label:#33332f;--acc:#86b7ee;--accbg:#1d3350;--hit:#6b5512;--h:#7fd8ba;--hbg:#103a30;--t:#f3c382;--tbg:#45300f;--p:#bbb;--pbg:#30302d;--i:#f0a8c6;--ibg:#451f31}}
*{box-sizing:border-box}
body{margin:0;font:14px/1.6 -apple-system,"Malgun Gothic","Apple SD Gothic Neo",sans-serif;background:var(--bg);color:var(--ink)}
header{position:sticky;top:0;z-index:5;background:var(--panel);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header h1{font-size:15px;margin:0 8px 0 0;font-weight:600}
select,input,button{font:inherit;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:5px 9px}
button{cursor:pointer}button.on{background:var(--accbg);color:var(--acc);border-color:var(--acc)}
input[type=search]{width:230px}
.stats{color:var(--sub);font-size:12.5px;margin-left:auto}
.wrap{display:grid;grid-template-columns:270px minmax(0,1fr) 310px;gap:0;height:calc(100vh - 53px)}
nav,aside,main{overflow:auto;padding:14px}
nav{border-right:1px solid var(--line);background:var(--panel)}
aside{border-left:1px solid var(--line);background:var(--panel)}
nav a{display:block;color:var(--ink);text-decoration:none;padding:2px 6px;border-radius:4px;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
nav a:hover{background:var(--label)}nav a .n{color:var(--sub);margin-right:6px}
h2.sec{font-size:12px;color:var(--sub);font-weight:600;margin:0 0 8px;letter-spacing:.02em}
.blk{position:relative;margin:0 0 10px;padding:6px 10px;border-radius:6px;border:1px solid transparent;background:var(--panel)}
.blk:hover{border-color:var(--line)}.blk.sel{border-color:var(--acc)}
.tag{display:none;font-size:11px;border-radius:4px;padding:0 6px;margin-right:8px;font-family:ui-monospace,Menlo,monospace;vertical-align:1px}
body.show .tag{display:inline-block}
.tag.heading{color:var(--h);background:var(--hbg)}.tag.table{color:var(--t);background:var(--tbg)}.tag.paragraph{color:var(--p);background:var(--pbg)}.tag.image{color:var(--i);background:var(--ibg)}
.hd{font-weight:600}.hd .n{color:var(--acc);margin-right:8px}
.l1{font-size:19px}.l2{font-size:17px}.l3{font-size:15.5px}.l4,.l5,.l6{font-size:14.5px}
.para{white-space:pre-wrap}
table.t{border-collapse:collapse;width:100%;margin-top:4px;font-size:13px}
table.t td{border:1px solid var(--line);padding:4px 7px;vertical-align:top;white-space:pre-wrap;word-break:break-word;position:relative;cursor:pointer}
table.t td.lab{background:var(--label);font-weight:600}
table.t td:hover{outline:2px solid var(--acc);outline-offset:-2px}
table.t td.sel{outline:2px solid var(--acc);outline-offset:-2px;background:var(--accbg)}
.rc{display:none;position:absolute;right:2px;top:0;font:10px ui-monospace,Menlo,monospace;color:var(--sub)}
body.show .rc{display:block}
.img{color:var(--i);background:var(--ibg);border-radius:6px;padding:8px 10px;font-size:13px;display:inline-block}
.id{color:var(--acc);cursor:pointer;border-bottom:1px dotted var(--acc)}
mark{background:var(--hit);color:inherit;border-radius:2px}
.kv{display:grid;grid-template-columns:86px minmax(0,1fr);gap:4px 10px;font-size:13px;margin-bottom:14px}
.kv div:nth-child(odd){color:var(--sub)}.kv div:nth-child(even){word-break:break-all;white-space:pre-wrap}
.res{font-size:12.5px;padding:6px 8px;border:1px solid var(--line);border-radius:6px;margin-bottom:6px;cursor:pointer}
.res:hover{border-color:var(--acc)}.res .w{color:var(--sub)}
.legend{font-size:12px;color:var(--sub);margin-top:12px;line-height:1.9}
.legend .tag{display:inline-block}
.empty{color:var(--sub);font-size:13px}
@media (max-width:1000px){.wrap{grid-template-columns:minmax(0,1fr);height:auto}nav,aside{border:0;border-bottom:1px solid var(--line);max-height:38vh}}
</style>
</head>
<body class="show">
<header>
  <h1>문서 구조 뷰어</h1>
  <select id="doc" aria-label="문서 선택"></select>
  <button id="tg" class="on" aria-pressed="true">구조 표시</button>
  <input id="q" type="search" placeholder="식별자나 단어 검색" aria-label="검색">
  <span class="stats" id="stats"></span>
</header>
<div class="wrap">
  <nav><h2 class="sec">목차 (추론된 제목 계층)</h2><div id="toc"></div></nav>
  <main id="main"></main>
  <aside>
    <h2 class="sec">선택한 요소</h2><div id="insp"><p class="empty">본문의 블록이나 표의 칸을 누르면 파서가 읽어 낸 정보가 여기에 나와요.</p></div>
    <h2 class="sec" id="rh" style="margin-top:18px">검색 결과</h2><div id="res"><p class="empty">식별자를 누르거나 검색하면 등장 위치가 나와요.</p></div>
    <div class="legend"><span class="tag heading">heading</span>제목 <span class="tag paragraph">paragraph</span>본문<br><span class="tag table">table</span>표 <span class="tag image">image</span>그림<br>회색 칸 = 배경색이나 굵은 글씨로 판단한 라벨 칸<br>칸 오른쪽 위 숫자 = 행,열 좌표</div>
  </aside>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
const DOCS=JSON.parse(document.getElementById('data').textContent);
const $=s=>document.querySelector(s);
const esc=s=>s.replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const IDRE=/[A-Z][A-Z0-9]*(?:-[A-Z0-9]+){2,}(?:~\d+)?/g;
let cur=null,index=[],query='';
function rich(t){
  let h=esc(t).replace(IDRE,m=>`<span class="id" data-id="${m}">${m}</span>`);
  if(query){const q=esc(query).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');h=h.replace(new RegExp(`(${q})(?![^<]*>)`,'g'),'<mark>$1</mark>')}
  return h;
}
function isLab(c){return !!(c.bg||c.bold)}
function labelOf(t,c){
  const g=t.grid,cs=t.cells;
  for(let x=c.c-1;x>=0;x--){const k=g[c.r][x];if(k!=null&&cs[k]!==c&&isLab(cs[k]))return cs[k].text}
  for(let y=c.r-1;y>=0;y--){const k=g[y][c.c];if(k!=null&&cs[k]!==c&&isLab(cs[k]))return cs[k].text}
  return '';
}
function renderBlocks(bs,sect){
  let h='';
  for(const b of bs){
    if(b.type==='heading'){sect=b.number+' '+b.text;
      index.push({loc:b.loc,text:b.text,where:'제목',sect});
      h+=`<div class="blk" data-loc="${b.loc}" id="b-${b.loc}"><span class="tag heading">heading L${b.level}</span><span class="hd l${b.level}"><span class="n">${b.number}</span>${rich(b.text)}</span></div>`}
    else if(b.type==='paragraph'){
      index.push({loc:b.loc,text:b.text,where:'본문',sect});
      h+=`<div class="blk" data-loc="${b.loc}" id="b-${b.loc}"><span class="tag paragraph">paragraph</span><span class="para">${rich(b.text)}</span></div>`}
    else if(b.type==='image'){
      h+=`<div class="blk" data-loc="${b.loc}" id="b-${b.loc}"><span class="tag image">image</span><span class="img">그림: ${esc(b.ref||'?')}</span></div>`}
    else if(b.type==='table'){
      const labs=b.cells.filter(isLab);
      const kind=!labs.length?'일반표':(labs.every(c=>c.r===0)?'목록표':'키-값표');
      let rows='';
      for(let r=0;r<b.rows;r++){
        rows+='<tr>';
        b.cells.forEach((c,k)=>{if(c.r!==r)return;
          const loc=`${b.loc}/r${c.r}c${c.c}`;
          index.push({loc,text:c.text,where:'표 칸',sect,label:labelOf(b,c)});
          rows+=`<td class="${isLab(c)?'lab':''}" data-loc="${loc}" data-cell="${k}" id="b-${loc}" rowspan="${c.rs}" colspan="${c.cs}"><span class="rc">${c.r},${c.c}</span>${rich(c.text)}${c.children.length?renderBlocks(c.children,sect):''}</td>`});
        rows+='</tr>'}
      h+=`<div class="blk" data-loc="${b.loc}" id="b-${b.loc}"><span class="tag table">table ${b.rows}×${b.cols} · ${kind}</span><table class="t">${rows}</table></div>`}
  }
  return h;
}
function find(loc,bs){
  for(const b of bs){if(b.loc===loc)return {b};
    if(b.type==='table'){
      if(loc.startsWith(b.loc+'/')){
        for(const c of b.cells){const cl=`${b.loc}/r${c.r}c${c.c}`;
          if(cl===loc)return {b,c};
          if(loc.startsWith(cl+'/')){const r=find(loc,c.children);if(r)return r}}}}}
  return null;
}
function kv(o){return '<div class="kv">'+Object.entries(o).map(([k,v])=>`<div>${k}</div><div>${esc(String(v))}</div>`).join('')+'</div>'}
function inspect(loc){
  const r=find(loc,cur.blocks);if(!r)return;
  document.querySelectorAll('.sel').forEach(e=>e.classList.remove('sel'));
  const el=document.getElementById('b-'+loc);if(el)el.classList.add('sel');
  const {b,c}=r;let o;
  if(c){o={'종류':isLab(c)?'표 칸 (라벨)':'표 칸 (값)','위치':loc,'행, 열':`${c.r}, ${c.c}`,'병합':`세로 ${c.rs} × 가로 ${c.cs}`,'배경색':c.bg||'없음','굵게':c.bold?'예':'아니오','이 칸의 라벨':isLab(c)?'(이 칸이 라벨)':(labelOf(b,c)||'(없음)'),'내용':c.text||'(빈 칸)'}}
  else if(b.type==='heading'){o={'종류':'제목','위치':b.loc,'수준':b.level,'계산된 번호':b.number,'한글 스타일':b.style,'글자 크기':b.size+'pt','내용':b.text}}
  else if(b.type==='paragraph'){o={'종류':'본문 문단','위치':b.loc,'한글 스타일':b.style,'굵게':b.bold?'예':'아니오','글자 크기':b.size+'pt','내용':b.text}}
  else if(b.type==='table'){o={'종류':'표','위치':b.loc,'크기':`${b.rows}행 × ${b.cols}열`,'칸 수':b.cells.length,'병합된 칸':b.cells.filter(x=>x.rs>1||x.cs>1).length,'라벨 칸':b.cells.filter(isLab).length}}
  else{o={'종류':'그림','위치':b.loc,'파일 참조':b.ref}}
  $('#insp').innerHTML=kv(o);
}
function search(q){
  query=q.trim();$('#q').value=query;draw(false);
  if(!query){$('#res').innerHTML='<p class="empty">식별자를 누르거나 검색하면 등장 위치가 나와요.</p>';$('#rh').textContent='검색 결과';return}
  const hits=index.filter(x=>x.text.includes(query));
  $('#rh').textContent=`검색 결과 ${hits.length}곳`;
  $('#res').innerHTML=hits.slice(0,200).map(x=>`<div class="res" data-go="${x.loc}"><div>${esc(x.sect.slice(0,40))}</div><div class="w">${x.where}${x.label?` · 라벨 “${esc(x.label.replace(/\s+/g,' ').slice(0,18))}”`:''} · ${x.loc}</div></div>`).join('')||'<p class="empty">찾지 못했어요.</p>';
}
function go(loc){const el=document.getElementById('b-'+loc);if(el){el.scrollIntoView({block:'center'});inspect(loc)}}
function draw(top=true){
  index=[];
  $('#main').innerHTML=renderBlocks(cur.blocks,'(앞부분)');
  if(top)$('#main').scrollTop=0;
}
function load(i){
  cur=DOCS[i];query='';$('#q').value='';draw();
  const hs=cur.blocks.filter(b=>b.type==='heading');
  $('#toc').innerHTML=hs.map(b=>`<a href="#" data-go="${b.loc}" style="padding-left:${6+(b.level-1)*12}px" title="${esc(b.text)}"><span class="n">${b.number}</span>${esc(b.text)}</a>`).join('');
  const n={heading:0,paragraph:0,table:0,image:0};
  (function w(bs){for(const b of bs){n[b.type]++;if(b.type==='table')b.cells.forEach(c=>w(c.children))}})(cur.blocks);
  $('#stats').textContent=`제목 ${n.heading} · 표 ${n.table} · 그림 ${n.image} · 본문 ${n.paragraph}`;
  $('#insp').innerHTML='<p class="empty">본문의 블록이나 표의 칸을 누르면 파서가 읽어 낸 정보가 여기에 나와요.</p>';
  search('');
}
$('#doc').innerHTML=DOCS.map((d,i)=>`<option value="${i}">${esc(d.name)}</option>`).join('');
$('#doc').onchange=e=>load(+e.target.value);
$('#tg').onclick=e=>{const on=document.body.classList.toggle('show');e.target.classList.toggle('on',on);e.target.setAttribute('aria-pressed',on)};
let tmr;$('#q').oninput=e=>{clearTimeout(tmr);tmr=setTimeout(()=>search(e.target.value),250)};
document.addEventListener('click',e=>{
  const id=e.target.closest('.id');if(id){search(id.dataset.id);return}
  const g=e.target.closest('[data-go]');if(g){e.preventDefault();go(g.dataset.go);return}
  const el=e.target.closest('td[data-loc],.blk[data-loc]');if(el)inspect(el.dataset.loc);
});
load(0);
</script>
</body>
</html>
'''


def build_html(docs):
    data = json.dumps(docs, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", data)


def pick_files():
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk(); root.withdraw()
        return list(filedialog.askopenfilenames(title="HWPX 파일 선택", filetypes=[("HWPX 문서", "*.hwpx")]))
    except Exception:
        return []


def main():
    ap = argparse.ArgumentParser(description="HWPX 문서를 구조화해 JSON과 HTML 뷰어로 내보냅니다.")
    ap.add_argument("files", nargs="*", help="HWPX 파일 (여러 개 가능)")
    ap.add_argument("-o", "--out", help="결과를 저장할 폴더 (기본: 첫 번째 입력 파일과 같은 폴더)")
    a = ap.parse_args()
    files = a.files or pick_files()
    if not files:
        ap.print_help(); return 1
    out = a.out or os.path.dirname(os.path.abspath(files[0]))
    os.makedirs(out, exist_ok=True)
    docs, used = [], set()
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        base, k = name, 2
        while name in used:  # 이름이 같은 파일이 여러 개면 번호를 붙임
            name = f"{base}_{k}"; k += 1
        used.add(name)
        if f.lower().endswith(".hwp"):
            print(f"[건너뜀] {f}: .hwp는 지원하지 않습니다. 한글에서 .hwpx로 저장하거나 변환한 뒤 넣어 주세요."); continue
        try:
            d = convert(f)
        except zipfile.BadZipFile:
            print(f"[실패] {f}: HWPX(ZIP) 형식이 아닙니다."); continue
        except KeyError as e:
            print(f"[실패] {f}: 필요한 내부 파일이 없습니다 ({e}). 암호가 걸린 문서일 수 있습니다."); continue
        except Exception as e:
            print(f"[실패] {f}: {type(e).__name__}: {e}"); continue
        d["source"] = os.path.basename(f)
        jp = os.path.join(out, name + "_tree.json")
        with open(jp, "w", encoding="utf-8") as fp:
            json.dump(d, fp, ensure_ascii=False, indent=1)
        n = collections.Counter()
        def count(bs):
            for x in bs:
                n[x["type"]] += 1
                if x["type"] == "table":
                    for c in x["cells"]:
                        count(c["children"])
        count(d["blocks"])
        print(f"[완료] {name}: 제목 {n['heading']} · 표 {n['table']} · 그림 {n['image']} · 본문 {n['paragraph']}  →  {jp}")
        if not n["heading"]:
            print("       주의: 제목이 하나도 잡히지 않았습니다. 이 문서는 개요 기능을 쓰지 않았을 수 있습니다.")
        docs.append({"name": name, "blocks": d["blocks"]})
    if not docs:
        return 1
    hp = os.path.join(out, (docs[0]["name"] + "_viewer.html") if len(docs) == 1 else "문서구조뷰어.html")
    with open(hp, "w", encoding="utf-8") as fp:
        fp.write(build_html(docs))
    print(f"[뷰어] {hp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
