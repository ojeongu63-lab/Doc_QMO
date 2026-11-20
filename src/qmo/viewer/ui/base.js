// 공통 — 전역 값(문서·설정·화면 상태)과 글 도구(esc·rich·ctext·이름표·note). render.py 가 ui/ 파일을 이 차례로 이어 붙인다
const DOCS=JSON.parse(document.getElementById('data').textContent);
const CFG=JSON.parse(document.getElementById('cfg').textContent);
const SERVER=__SERVER__;   // 서버가 내보낸 뷰어면 '문서 고르기'로 서버에서 검토(문서 지도 + 체크)한다
const $=s=>document.querySelector(s);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const IDRE=/[A-Z][A-Z0-9]*(?:-[A-Z0-9]+){2,}(?:~\d+)?/g;
let cur=null,index=[],query='';
// 위 드롭다운은 검토 묶음(VIEWS) — 짝(기본설계서 ↔ 상세설계서) 또는 짝 없는 문서 하나. UNIT = 고른 묶음.
// 검토 탭(TAB: basic·detail·trace·common)이 가운데 칸(PANES)과 검토 결과 묶음(GROUPS)을 정한다 — tabLayout.
// 가운데 칸은 1칸 또는 [기본설계서(상위), 상세설계서(하위)] 2칸.
// cur = 왼쪽 문서 지도·목차가 보는 문서(focusP 칸의 문서). 칸 안 자리의 요소 id 는 'b{칸}-{자리}' — 두 문서의 자리 이름이 겹쳐서
let PANES=[],focusP=0,VIEWS=[],GROUPS=[],UNIT=null,TAB=null;
let rp=0,rdoc=null;                         // 그리는 중인 칸·문서
const E=(p,loc)=>document.getElementById(`b${p}-${loc}`);
function labs(loc){const d=rdoc||cur;return ((d&&d.map&&d.map.labels)||{})[loc]||[]}
function rich(t){
  let h=esc(t).replace(IDRE,m=>`<span class="id" data-id="${m}">${m}</span>`);
  if(query){const q=esc(query).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');h=h.replace(new RegExp(`(${q})(?![^<]*>)`,'g'),'<mark>$1</mark>')}
  return h;
}
// 글자색 조각(colors)이 있으면 조각마다 그 색을 입힌다. 흰 글씨는 화면에서 안 보여 색을 입히지 않는다
function ctext(x){
  if(!x.colors)return rich(x.text);
  return x.colors.map(([t,c])=>c&&/^#[0-9A-F]{6}$/.test(c)&&c!=='#FFFFFF'?`<span class="fc" style="--fc:${c}">${rich(t)}</span>`:rich(t)).join('');
}
function badges(loc){
  return labs(loc).filter(l=>l.cat!=='how').map(l=>{
    const c=(l.cat==='source'||l.cat==='cite')?'mb src':(l.cat==='none'||l.cat==='skip')?'mb none':l.cat==='warn'?'mb warn':'mb';
    return `<span class="${c}">${esc(l.text)}</span>`}).join('');
}
function cellClass(loc){
  const ls=labs(loc);if(!ls.length)return '';
  if(ls.some(l=>l.cat==='source'||l.cat==='cite'))return ' m-source';
  if(ls.some(l=>l.cat==='warn'))return ' m-warn';
  if(ls.some(l=>l.cat==='head'))return ' m-head';
  if(ls.every(l=>l.cat==='skip'||l.cat==='none'))return ' m-skip';   // 읽지 않은 칸·줄 그대로 보관한 칸은 회색 줄
  return ' m-cell';
}
function isLab(c){return !!(c.bg||c.bold)}
function labelOf(t,c){
  const g=t.grid,cs=t.cells;
  for(let x=c.c-1;x>=0;x--){const k=g[c.r][x];if(k!=null&&cs[k]!==c&&isLab(cs[k]))return cs[k].text}
  for(let y=c.r-1;y>=0;y--){const k=g[y][c.c];if(k!=null&&cs[k]!==c&&isLab(cs[k]))return cs[k].text}
  return '';
}
function kv(o){return '<div class="kv">'+Object.entries(o).map(([k,v])=>`<div>${k}</div><div>${esc(String(v))}</div>`).join('')+'</div>'}
function mapLines(loc){
  return labs(loc).map(l=>`<div class="ml ${esc(l.cat)}">${esc(l.text)}</div>`).join('');
}
const kindOf=d=>d&&d.map&&d.map.kind;
const ROLE={AN:'기본설계서 (상위)',DS:'상세설계서 (하위)'};
const roleOf=d=>ROLE[kindOf(d)]||kindName(d&&d.map);
const paneName=p=>PANES.length>1?({AN:'[기본] ',DS:'[상세] '}[kindOf(PANES[p].d)]||''):'';
const KIND={AN:'기본설계서',DS:'상세설계서'};
const kindName=m=>m&&m.kind?KIND[m.kind]:'검토 대상 아님(분석서 등)';
let noteTmr;
function note(msg,err){const n=$('#note');n.textContent=msg;n.className=err?'err':'';n.hidden=false;clearTimeout(noteTmr);noteTmr=setTimeout(()=>{n.hidden=true},err?9000:3500)}
