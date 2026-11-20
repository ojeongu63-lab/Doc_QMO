// 선별 화면 — 검토 결과의 지적·후보마다 검토사항O / 자체수정 / 검토사항X. 계산은 select_core.js(QMO.sel), 여기는 그리기·저장·키보드
// 저장: 브라우저(localStorage)에 자동으로. 서버에는 아무것도 보내지 않는다. 막혀 있으면 메모리로만 두고 알린다
// 저장소 꼴: {docs: {문서키: {name, decisions}}, conflicts: [불러온 파일과의 엇갈림 — 아직 안 고른 것]}
// 바꿀 때마다 저장된 것을 다시 읽어 그 위에 바꾼다(selMutate) — 다른 탭에서 고른 것을 덮어쓰지 않게
const SEL_KEY='qmo.sel.v1',WHO_KEY='qmo.reviewer';
let SEL={docs:{},conflicts:[]},SELOK=true,WHO='',SELOPEN=false;
const SG={'검토사항O':{tag:'O',cls:'o'},'자체수정':{tag:'자체',cls:'s'},'검토사항X':{tag:'X',cls:'x'}};
const PICK_KEYS={'1':'검토사항O','2':'자체수정','3':'검토사항X','0':null};
const selNorm=o=>({docs:(o&&o.docs)||{},conflicts:(o&&Array.isArray(o.conflicts))?o.conflicts:[]});
function selLoad(){
  try{
    const s=localStorage.getItem(SEL_KEY);
    if(s)SEL=selNorm(JSON.parse(s));
    WHO=localStorage.getItem(WHO_KEY)||'';
  }catch(e){SELOK=false}
}
function selSave(){
  try{localStorage.setItem(SEL_KEY,JSON.stringify(SEL));localStorage.setItem(WHO_KEY,WHO);SELOK=true}
  catch(e){SELOK=false}
}
// 저장된 것을 다시 읽고 fn 으로 바꾼 뒤 저장한다. 지난번 저장이 실패했으면(막힘·가득 참) 메모리 것이 더 새로우니 그것을 쓴다
function selMutate(fn){
  let st=SEL;
  if(SELOK){try{const s=localStorage.getItem(SEL_KEY);st=s?selNorm(JSON.parse(s)):selNorm(null)}catch(e){st=SEL}}
  const r=fn(st);SEL=st;selSave();return r;
}
const selRecIn=(st,dk,name)=>st.docs[dk]||(st.docs[dk]={name:name||dk,decisions:{}});
const SEL_EMPTY={decisions:{}};
const selRecOf=dk=>SEL.docs[dk]||SEL_EMPTY;        // 읽기만 — 빈 기록을 만들지 않음
const selNow=()=>new Date().toISOString();
// 지금 탭(GROUPS)의 고를 것 — 화면 차례. 묶음 g 의 결정은 문서 DOCS[g.i] 에 든다(추적성 묶음은 상세설계서)
// 처음 만들 때 저장된 기록을 지금 결과에 맞춘다 — 판이 바뀌어 고칠 자리가 없어졌으면 지금 자리로, 문서 이름도 지금 파일로
let SELIX=null,SELIXG=null;
function selIx(){
  if(SELIXG===GROUPS&&SELIX)return SELIX;
  const list=[],byF={},docs={};
  GROUPS.forEach((g,gi)=>{
    const d=DOCS[g.i];if(!d||!g.checks)return;
    const dk=QMO.sel.docKey(d),its={},all=QMO.sel.items(d);docs[dk]={d,all};
    all.forEach(it=>{its[it.check+':'+it.fi]=it});
    g.checks.forEach((r,ci)=>(r.findings||[]).forEach((f,fi)=>{
      const it=its[r.id+':'+fi];if(!it)return;
      const e={gi,ci,fi,item:it,key:it.key,dk,name:d.name};list.push(e);byF[gi+':'+ci+':'+fi]=e}));
  });
  SELIX={list,byF};SELIXG=GROUPS;
  const stale=Object.keys(docs).filter(dk=>{const r=SEL.docs[dk];
    return r&&(r.name!==docs[dk].d.name||QMO.sel.refresh(JSON.parse(JSON.stringify(r)),docs[dk].all))});
  if(stale.length)selMutate(st=>stale.forEach(dk=>{const r=st.docs[dk];if(r){r.name=docs[dk].d.name;QMO.sel.refresh(r,docs[dk].all)}}));
  return SELIX;
}
function selItemAt(gi,ci,fi){return selIx().byF[gi+':'+ci+':'+fi]||null}
const selDec=e=>selRecOf(e.dk).decisions[e.key];
const selCur=()=>curF&&selItemAt(curF[0],curF[1],curF[2]);
function selTally(list){const n={total:list.length,O:0,self:0,X:0,none:0};
  list.forEach(e=>{const c=(selDec(e)||{}).choice;n[c==='검토사항O'?'O':c==='자체수정'?'self':c==='검토사항X'?'X':'none']++});return n}
const selPart=n=>`O ${n.O} · 자체 ${n.self} · X ${n.X}`;
// 묶음 전체(네 탭 합계) — 문서마다 그 문서의 고를 것
function selUnitTally(){
  const n={total:0,O:0,self:0,X:0,none:0};if(!UNIT)return n;
  UNIT.docs.forEach(i=>{const d=DOCS[i];const t=QMO.sel.tally(QMO.sel.items(d),selRecOf(QMO.sel.docKey(d)));Object.keys(n).forEach(k=>{n[k]+=t[k]})});
  return n;
}
// 현황 줄이 필요한가 — 이 묶음에 고를 것·결정·엇갈림이 있으면(고를 것이 없는 탭에서도 내려받기·불러오기·사라진 지적을 보게)
function selNeeded(){
  if(selIx().list.length||SEL.conflicts.length)return true;
  return !!UNIT&&UNIT.docs.some(i=>{const r=SEL.docs[QMO.sel.docKey(DOCS[i])];return QMO.sel.items(DOCS[i]).length||(r&&Object.keys(r.decisions).length)});
}
// 검토 결과 맨 위 현황 줄(필요 없으면 '')
function selBar(){
  if(!selNeeded())return '';
  return `<div id="selbar" class="selbar"><div><b id="selcnt"></b></div>`
    +`<div class="selrow"><label><input type="checkbox" id="selopen"${SELOPEN?' checked':''}> 안 고른 것만</label>`
    +`<label>검토자 <input id="selwho" value="${esc(WHO)}" placeholder="이름 (비워도 됨)"></label></div>`
    +`<div class="selrow"><button id="seldl" title="이 묶음의 선별 결과를 파일 하나로 — 다른 컴퓨터·다른 사람에게 넘길 때">선별 파일 내려받기</button>`
    +`<button id="selup" title="선별 파일을 불러와 지금 고른 것과 합쳐요">불러오기</button></div><div id="selmore" class="selmore"></div>`
    +`<div id="selwarn" class="selwarn"${SELOK?' hidden':''}>자동 저장이 안 됩니다 — 선별 파일로 내려받으세요</div>`
    +`<div class="w">지적을 누르고 1 검토사항O · 2 자체수정 · 3 검토사항X · 0 되돌림 · ↑↓ 이동</div></div>`;
}
// 체크 카드의 '고름 n/m · O · 자체 · X' 와 묶음 단추(고를 것이 없으면 ''). 일괄 채움은 단추로만 — 목록 상자는 화살표 키로 값이 바뀌어 저절로 채워질 수 있다
function selCard(gi,ci){
  if(!selIx().list.some(e=>e.gi===gi&&e.ci===ci))return '';
  const b=QMO.sel.CHOICES.map(c=>`<button class="selrest" data-ck="${gi}:${ci}" data-v="${c}" title="아직 안 고른 지적을 모두 ${c}(으)로">${SG[c].tag}</button>`).join('');
  return `<div class="selck"><span class="selc"></span><span class="w">나머지 모두 →</span>${b}`
    +`<button class="selclr" data-ck="${gi}:${ci}" title="이 체크에서 고른 것을 모두 안 고름으로(먼저 물어요)">비우기</button></div>`;
}
// 화면의 고른 표시만 고친다(목록을 다시 그리지 않아 스크롤이 그대로)
function selPaint(){
  const el=$('#chk');if(!el)return;
  el.classList.toggle('selopen',SELOPEN);
  el.querySelectorAll('.fd[data-f]').forEach(f=>{
    const e=selIx().byF[f.dataset.f],v=e?(selDec(e)||{}).choice||'':'';
    if(v)f.dataset.choice=v;else delete f.dataset.choice;
    let s=f.querySelector('.sg');if(!s){s=document.createElement('span');f.insertBefore(s,f.firstChild)}
    s.className='sg'+(v?' '+SG[v].cls:'');s.textContent=v?SG[v].tag:'';
  });
  el.querySelectorAll('.ck[data-ck]').forEach(c=>{
    const s=c.querySelector('.selc');if(!s)return;
    const [gi,ci]=c.dataset.ck.split(':').map(Number),n=selTally(selIx().list.filter(e=>e.gi===gi&&e.ci===ci));
    s.textContent=`고름 ${n.total-n.none}/${n.total}`+(n.total&&!n.none?' ✓':'')+' · '+selPart(n);
  });
  const cnt=$('#selcnt');
  if(cnt){const n=selTally(selIx().list),u=selUnitTally();
    cnt.textContent=`선별 ${n.total-n.none}/${n.total} · ${selPart(n)} · 안 고름 ${n.none}`;
    cnt.title=`이 묶음 전체(네 탭): 선별 ${u.total-u.none}/${u.total} · ${selPart(u)}`}
  const w=$('#selwarn');if(w)w.hidden=SELOK;
  const mo=$('#selmore');
  if(mo){const o=selOrphans(),ps=[];
    if(SEL.conflicts.length)ps.push(`<a href="#" data-selconf>엇갈림 ${SEL.conflicts.length}개</a>`);
    if(o.gone.length)ps.push(`<a href="#" data-selgone>사라진 지적 ${o.gone.length}개</a>`);
    if(o.waiting)ps.push(`<span title="버튼으로 돌리는 공통-14 처럼 아직 안 돈 체크 — 돌리면 다시 붙어요">아직 안 돈 체크의 결정 ${o.waiting}개</span>`);
    mo.innerHTML=ps.join(' · ')}
}
// 이 묶음 문서들의 결정 가운데 지금 결과에 없는 것 → {gone:[{…결정, key, docName}], waiting}
function selOrphans(){
  const out={gone:[],waiting:0};if(!UNIT)return out;
  UNIT.docs.forEach(i=>{const d=DOCS[i],o=QMO.sel.orphans(d,selRecOf(QMO.sel.docKey(d)));
    o.gone.forEach(x=>out.gone.push(Object.assign({docName:QMO.sel.docKey(d)},x)));out.waiting+=o.waiting});
  return out;
}
// 선별 파일 — 이름은 묶음의 문서들, 안에는 결정이 있는 문서만
function selDownload(){
  if(!UNIT)return;
  const keys=UNIT.docs.map(i=>QMO.sel.docKey(DOCS[i])),has=keys.filter(k=>SEL.docs[k]&&Object.keys(SEL.docs[k].decisions).length);
  const text=JSON.stringify(QMO.sel.toFile(SEL,has,selNow()),null,1);
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'application/json'}));
  a.download=QMO.sel.fileName(keys,new Date());document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
// 불러오기 — 합치고, 엇갈림이 있으면 창을 띄운다(엇갈림은 저장해 두어 다시 열어도 남는다). 지금 연 문서가 하나도 없는 파일이면 먼저 묻는다
function selImport(text){
  let inc;try{inc=QMO.sel.fromFile(JSON.parse(text))}catch(e){note('불러오지 못했어요: '+(e.message||e),true);return}
  const open=new Set(DOCS.map(d=>QMO.sel.docKey(d))),ks=Object.keys(inc.docs),other=ks.filter(k=>!open.has(k));
  if(ks.length&&other.length===ks.length&&!confirm(`지금 연 문서가 아닌 선별 파일입니다(${other.join(', ')}). 그래도 합칠까요?`))return;
  const m=selMutate(st=>{const m=QMO.sel.merge(st,inc);st.docs=m.docs;
    st.conflicts=st.conflicts.filter(c=>!m.conflicts.some(x=>x.doc===c.doc&&x.key===c.key)).concat(m.conflicts);return m});
  selPaint();selRefreshBox();
  const n=other.length?other.map(k=>`${k} ${Object.keys(inc.docs[k].decisions).length}개`).join(', '):'';
  note(`불러왔어요 — 새 결정 ${m.added}개, 엇갈림 ${m.conflicts.length}개`+(n?`. 다른 문서(${n})의 결정도 저장해 둠 — 그 문서를 열면 보여요`:''));
  if(m.conflicts.length)selModal('conf');
}
const selDesc=x=>x?`${x.choice}${x.before||x.after?` '${x.before}' → '${x.after}'`:''}${x.note?` · ${x.note}`:''} — ${x.by||'이름 없음'} ${selWhen(x.at)}`:'안 고름';
// 창: 'conf' 엇갈림 고르기('내 것'은 지금 값) / 'gone' 사라진 지적 보기
function selModal(kind){
  let h;
  if(kind==='conf'){
    const cs=SEL.conflicts;if(!cs.length){$('#selm').hidden=true;return}
    h=`<h3>엇갈림 ${cs.length}개 — 같은 지적을 다르게 골랐어요</h3><div class="w">남길 쪽을 누르세요. 고르기 전까지는 내 것이 남아 있어요. 창을 닫아도 엇갈림은 남아요.</div>`
      +cs.map((c,i)=>{const now=selRecOf(c.doc).decisions[c.key],t=c.theirs;
        return `<div class="selcf"><b>${esc(c.doc)} · ${esc(t.check||'')} ${esc(t.title||'')}</b><div class="w">${esc(t.message||'')}</div>`
          +`<button data-resolve="${i}:mine">내 것: ${esc(selDesc(now))}</button><button data-resolve="${i}:theirs">불러온 것: ${esc(selDesc(t))}</button></div>`}).join('');
  }else{
    const g=selOrphans().gone;
    h=`<h3>사라진 지적 ${g.length}개</h3><div class="w">고른 기록은 있는데 지금 검토 결과에는 없는 지적이에요. 문서를 고쳐 없어졌을 수 있어요. 선별 파일에는 그대로 남아요.</div>`
      +g.map(x=>`<div class="selcf"><b>${esc(x.docName)} · ${esc(x.check||'')} ${esc(x.title||'')}</b><div class="w">${esc(x.message||'')}</div><div>${esc(selDesc(x))}</div></div>`).join('');
  }
  $('#selmm').innerHTML=h+'<div class="bar"><button id="selmx" style="margin-left:auto">닫기</button></div>';$('#selm').hidden=false;
}
function selResolve(i,pick){
  const c=SEL.conflicts[i];if(!c)return;
  selMutate(st=>{if(pick==='theirs')QMO.sel.resolve(st,c,'theirs');
    const j=st.conflicts.findIndex(x=>x.doc===c.doc&&x.key===c.key);if(j>=0)st.conflicts.splice(j,1)});
  selPaint();selRefreshBox();selModal('conf');
}
// 오른쪽 패널 맨 위 — 고르는 단추와 딸린 칸
const selWhere=e=>{const d=selDec(e);return d&&d.choice==='자체수정'?{loc:d.loc,doc:d.doc||null}:{loc:e.item.loc,doc:e.item.doc}};
function selFindMsg(e,before){
  const w=selWhere(e);if(!w.loc)return '고칠 자리가 문서에 없어요';
  const d=w.doc?DOCS.find(x=>x.map&&x.map.file.name===w.doc):DOCS[GROUPS[e.gi].i];
  const r=d&&find(w.loc,d.blocks),txt=r?(r.c?r.c.text:r.b.text):'';
  return {found:'원문에서 찾음',missing:'원문에 없음 — 수정본에서 고칠 수 없어요',twice:'원문에 두 번 넘게 나옴 — 수정본에서는 직접 고쳐야 해요','':''}[QMO.sel.findBefore(txt,before)];
}
const selWhen=s=>{if(!s)return '';const d=new Date(s),p=x=>String(x).padStart(2,'0');return `${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`};
// 자체수정의 고칠 자리 — 지적의 자리가 여럿이면 고른다(처음은 첫 다른 쪽 자리)
function selLocField(e,d){
  const ps=e.item.places;if(!ps.length)return '<div class="w">고칠 자리가 문서에 없어요</div>';
  const g=GROUPS[e.gi],lab=p=>{const q=paneOf(g,p);return `${q>=0?paneName(q):''}${p.where||'자리'} · ${p.text.replace(/\s+/g,' ').slice(0,28)}${p.bad?' (다름)':''}`};
  const at=ps.findIndex(p=>p.loc===d.loc&&(p.doc||null)===(d.doc||null));
  if(ps.length===1)return `<div class="selloc1">고칠 자리 · ${esc(lab(ps[0]))}</div>`;
  return `<label>고칠 자리<select id="selloc">${ps.map((p,i)=>`<option value="${i}"${i===at?' selected':''}>${esc(lab(p))}</option>`).join('')}</select></label>`;
}
function selBox(gi,ci,fi){
  const e=selItemAt(gi,ci,fi);if(!e)return '';
  const d=selDec(e)||{},v=d.choice||'';
  const btn=(c,k)=>`<button data-pick="${c}" class="pk ${SG[c].cls}${v===c?' on':''}" aria-pressed="${v===c}">${c}<kbd>${k}</kbd></button>`;
  let h=`<div class="selbox"><div class="selbtns">${btn('검토사항O',1)}${btn('자체수정',2)}${btn('검토사항X',3)}</div>`;
  if(v==='자체수정')h+=selLocField(e,d)+`<label>수정 전<input id="selbefore" value="${esc(d.before)}" placeholder="고치기 전 글"></label>`
    +`<label>수정 후<input id="selafter" value="${esc(d.after)}" placeholder="고친 뒤 글"></label><div id="selfind" class="w">${esc(selFindMsg(e,d.before))}</div>`;
  if(v==='검토사항O')h+=`<label>메모<input id="selnote" value="${esc(d.note)}" placeholder="의견서에 쓸 말 (선택)"></label>`;
  if(v==='검토사항X')h+=`<label>아닌 까닭<input id="selnote" value="${esc(d.note)}" placeholder="왜 지적이 아닌지 (선택)"></label>`;
  if(v)h+=`<div class="w">${esc(d.by||'이름 없음')} · ${selWhen(d.at)} · <a href="#" data-pick="">되돌리기 (0)</a></div>`;
  return h+'</div>';
}
// 오른쪽 선별 칸만 다시 그린다(문서 스크롤은 그대로). quiet: 다른 탭의 변화라면 이 탭에서 글을 쓰는 중엔 건드리지 않음
function selRefreshBox(quiet){
  const b=document.querySelector('#insp .selbox');if(!b||!curF)return;
  if(quiet&&b.contains(document.activeElement))return;
  b.outerHTML=selBox(curF[0],curF[1],curF[2]);
}
function selGo(e){
  showFinding(e.gi,e.ci,e.fi);
  const f=document.querySelector(`#chk .fd[data-f="${e.gi}:${e.ci}:${e.fi}"]`);if(f)f.scrollIntoView({block:'nearest'});
}
function selNext(){
  const ix=selIx(),pos=curF?ix.list.indexOf(selCur()):-1;
  const n=QMO.sel.nextOpen(ix.list,pos,e=>selRecOf(e.dk));
  if(n>=0)selGo(ix.list[n]);else{note('이 탭의 지적을 모두 골랐어요.');selRefreshBox()}
}
// 지금 지적(curF)을 고른다. 자체수정은 넘어가지 않고 수정 전 칸으로, 되돌림(null)은 제자리, 그 밖은 다음 안 고른 지적으로
function selPick(choice){
  const e=selCur();if(!e)return;
  selMutate(st=>QMO.sel.choose(selRecIn(st,e.dk,e.name),e.item,choice,WHO,selNow()));selPaint();
  if(choice&&choice!=='자체수정'){selNext();return}
  selRefreshBox();
  if(choice==='자체수정'){const b=$('#selbefore');if(b)b.focus()}
}
// 체크 하나의 지적들 — value 면 안 고른 것만 채우고, null 이면 (물어본 뒤) 모두 비운다
function selRest(ck,value){
  const [gi,ci]=ck.split(':').map(Number),now=selNow(),es=selIx().list.filter(e=>e.gi===gi&&e.ci===ci);
  if(value===null){const n=es.filter(e=>selDec(e)).length;
    if(!n||!confirm(`이 체크에서 고른 ${n}개를 모두 안 고름으로 되돌릴까요? 적어 둔 메모·수정 전후·까닭도 지워져요.`))return}
  selMutate(st=>es.forEach(e=>{const r=selRecIn(st,e.dk,e.name);if(value===null||!r.decisions[e.key])QMO.sel.choose(r,e.item,value,WHO,now)}));
  selPaint();selRefreshBox();
}
function selText(id,val){
  const e=selCur();if(!e)return;
  selMutate(st=>QMO.sel.setText(selRecIn(st,e.dk,e.name),e.key,{selbefore:'before',selafter:'after',selnote:'note'}[id],val,WHO,selNow()));
  if(id==='selbefore'){const m=$('#selfind');if(m)m.textContent=selFindMsg(e,val)}
  const w=$('#selwarn');if(w)w.hidden=SELOK;
}
// 고칠 자리 바꾸기 — 그 자리로 가서 반짝이고, 수정 전을 그 자리에서 다시 찾는다
function selSetLoc(i){
  const e=selCur(),p=e&&e.item.places[i];if(!p)return;
  selMutate(st=>QMO.sel.setLoc(selRecIn(st,e.dk,e.name),e.item,p.loc,p.doc,WHO,selNow()));
  selRefreshBox();const s=$('#selloc');if(s)s.focus();
  const q=paneOf(GROUPS[e.gi],p);if(q>=0)flash(p.loc,q);
}
// 다른 탭이 저장하면 이 탭도 따라간다
window.addEventListener('storage',e=>{if(e.key!==SEL_KEY&&e.key!==null)return;selLoad();selPaint();selRefreshBox(true)});
// 키보드 — 오른쪽에 선별 칸이 보일 때만(지적을 누른 뒤). 글 쓰는 칸·목록 상자·창이 열려 있으면 안 먹는다(입력 칸의 Enter 는 다음 지적으로)
const SEL_NOTYPE=/^(checkbox|radio|button|submit|reset|file|image|color|range)$/i;
function selKey(e){
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const t=e.target,typing=t&&(t.isContentEditable||t.tagName==='TEXTAREA'||t.tagName==='SELECT'||(t.tagName==='INPUT'&&!SEL_NOTYPE.test(t.type)));
  if(typing){if(e.key==='Enter'&&/^sel(before|after|note)$/.test(t.id)){e.preventDefault();selNext()}return}
  if(!$('#evid').hidden||!$('#picker').hidden||!$('#selm').hidden||$('#chk').hidden)return;
  if(!selCur()||!document.querySelector('#insp .selbox'))return;     // 문서 블록을 눌러 읽는 중이면 화살표·숫자는 문서 몫
  if(e.key in PICK_KEYS){e.preventDefault();selPick(PICK_KEYS[e.key]);return}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    const cur=selCur(),list=selIx().list.filter(x=>!SELOPEN||!selDec(x)||x===cur);
    e.preventDefault();
    const p=Math.max(0,Math.min(list.length-1,list.indexOf(cur)+(e.key==='ArrowDown'?1:-1)));selGo(list[p]);
  }
}
selLoad();
