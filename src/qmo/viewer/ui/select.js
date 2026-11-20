// 선별 화면 — 검토 결과의 지적·후보마다 검토사항O / 자체수정 / 검토사항X. 계산은 select_core.js(QMO.sel), 여기는 그리기·저장·키보드
// 저장: 브라우저(localStorage)에 자동으로. 서버에는 아무것도 보내지 않는다. 막혀 있으면 메모리로만 두고 알린다
const SEL_KEY='qmo.sel.v1',WHO_KEY='qmo.reviewer';
let SEL={docs:{}},SELOK=true,WHO='',SELOPEN=false,SELCONF=[];   // SELCONF = 마지막으로 불러온 파일과의 엇갈림(아직 안 고른 것)
const SG={'검토사항O':{tag:'O',cls:'o'},'자체수정':{tag:'자체',cls:'s'},'검토사항X':{tag:'X',cls:'x'}};
const PICK_KEYS={'1':'검토사항O','2':'자체수정','3':'검토사항X','0':null};
function selLoad(){
  try{
    const s=localStorage.getItem(SEL_KEY);
    if(s){const o=JSON.parse(s);if(o&&o.docs)SEL=o}
    WHO=localStorage.getItem(WHO_KEY)||'';
  }catch(e){SELOK=false}
}
function selSave(){
  try{localStorage.setItem(SEL_KEY,JSON.stringify(SEL));localStorage.setItem(WHO_KEY,WHO);SELOK=true}
  catch(e){SELOK=false}
}
function selRec(dk,name){return SEL.docs[dk]||(SEL.docs[dk]={name:name||dk,decisions:{}})}
const selNow=()=>new Date().toISOString();
// 지금 탭(GROUPS)의 고를 것 — 화면 차례. 묶음 g 의 결정은 문서 DOCS[g.i] 에 든다(추적성 묶음은 상세설계서)
let SELIX=null,SELIXG=null;
function selIx(){
  if(SELIXG===GROUPS&&SELIX)return SELIX;
  const list=[],byF={};
  GROUPS.forEach((g,gi)=>{
    const d=DOCS[g.i];if(!d||!g.checks)return;
    const dk=QMO.sel.docKey(d),its={};
    QMO.sel.items(d).forEach(it=>{its[it.check+':'+it.fi]=it});
    g.checks.forEach((r,ci)=>(r.findings||[]).forEach((f,fi)=>{
      const it=its[r.id+':'+fi];if(!it)return;
      const e={gi,ci,fi,item:it,key:it.key,dk,name:d.name};list.push(e);byF[gi+':'+ci+':'+fi]=e}));
  });
  SELIX={list,byF};SELIXG=GROUPS;return SELIX;
}
function selItemAt(gi,ci,fi){return selIx().byF[gi+':'+ci+':'+fi]||null}
const selDec=e=>selRec(e.dk,e.name).decisions[e.key];
function selTally(list){const n={total:list.length,O:0,self:0,X:0,none:0};
  list.forEach(e=>{const c=(selDec(e)||{}).choice;n[c==='검토사항O'?'O':c==='자체수정'?'self':c==='검토사항X'?'X':'none']++});return n}
// 묶음 전체(네 탭 합계) — 문서마다 그 문서의 고를 것
function selUnitTally(){
  const n={total:0,O:0,self:0,X:0,none:0};if(!UNIT)return n;
  UNIT.docs.forEach(i=>{const d=DOCS[i];const t=QMO.sel.tally(QMO.sel.items(d),selRec(QMO.sel.docKey(d),d.name));Object.keys(n).forEach(k=>{n[k]+=t[k]})});
  return n;
}
// 검토 결과 맨 위 현황 줄(고를 것이 없으면 '')
function selBar(){
  if(!selIx().list.length)return '';
  return `<div id="selbar" class="selbar"><div><b id="selcnt"></b></div>`
    +`<div class="selrow"><label><input type="checkbox" id="selopen"${SELOPEN?' checked':''}> 안 고른 것만</label>`
    +`<label>검토자 <input id="selwho" value="${esc(WHO)}" placeholder="이름 (비워도 됨)"></label></div>`
    +`<div class="selrow"><button id="seldl" title="이 묶음의 선별 결과를 파일 하나로 — 다른 컴퓨터·다른 사람에게 넘길 때">선별 파일 내려받기</button>`
    +`<button id="selup" title="선별 파일을 불러와 지금 고른 것과 합쳐요">불러오기</button></div><div id="selmore" class="selmore"></div>`
    +`<div id="selwarn" class="selwarn"${SELOK?' hidden':''}>자동 저장이 안 됩니다 — 선별 파일로 내려받으세요</div>`
    +`<div class="w">지적을 누르고 1 검토사항O · 2 자체수정 · 3 검토사항X · 0 되돌림 · ↑↓ 이동</div></div>`;
}
// 체크 카드의 '고름 n/m' 과 묶음 단추(고를 것이 없으면 '')
function selCard(gi,ci){
  if(!selIx().list.some(e=>e.gi===gi&&e.ci===ci))return '';
  const o=QMO.sel.CHOICES.map(c=>`<option value="${c}">${c}</option>`).join('');
  return `<div class="selck"><span class="selc"></span>`
    +`<select class="selrest" data-ck="${gi}:${ci}" title="아직 안 고른 지적만 채워요"><option value="">나머지 모두 →</option>${o}</select>`
    +`<button class="selclr" data-ck="${gi}:${ci}" title="이 체크에서 고른 것을 모두 안 고름으로">비우기</button></div>`;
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
    s.textContent=`고름 ${n.total-n.none}/${n.total}`+(n.total&&!n.none?' ✓':'');
  });
  const cnt=$('#selcnt');
  if(cnt){const n=selTally(selIx().list),u=selUnitTally();
    cnt.textContent=`선별 ${n.total-n.none}/${n.total} · O ${n.O} · 자체 ${n.self} · X ${n.X} · 안 고름 ${n.none}`;
    cnt.title=`이 묶음 전체(네 탭): 선별 ${u.total-u.none}/${u.total} · O ${u.O} · 자체 ${u.self} · X ${u.X}`}
  const w=$('#selwarn');if(w)w.hidden=SELOK;
  const mo=$('#selmore');
  if(mo){const o=selOrphans(),ps=[];
    if(SELCONF.length)ps.push(`<a href="#" data-selconf>엇갈림 ${SELCONF.length}개</a>`);
    if(o.gone.length)ps.push(`<a href="#" data-selgone>사라진 지적 ${o.gone.length}개</a>`);
    if(o.waiting)ps.push(`<span title="버튼으로 돌리는 공통-14 처럼 아직 안 돈 체크 — 돌리면 다시 붙어요">아직 안 돈 체크의 결정 ${o.waiting}개</span>`);
    mo.innerHTML=ps.join(' · ')}
}
// 이 묶음 문서들의 결정 가운데 지금 결과에 없는 것 → {gone:[{…결정, key, docName}], waiting}
function selOrphans(){
  const out={gone:[],waiting:0};if(!UNIT)return out;
  UNIT.docs.forEach(i=>{const d=DOCS[i],o=QMO.sel.orphans(d,selRec(QMO.sel.docKey(d),d.name));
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
// 불러오기 — 합치고, 엇갈림이 있으면 창을 띄운다. 지금 연 문서가 하나도 없는 파일이면 먼저 묻는다
function selImport(text){
  let inc;try{inc=QMO.sel.fromFile(JSON.parse(text))}catch(e){note('불러오지 못했어요: '+(e.message||e),true);return}
  const open=new Set(DOCS.map(d=>QMO.sel.docKey(d))),ks=Object.keys(inc.docs),other=ks.filter(k=>!open.has(k));
  if(ks.length&&other.length===ks.length&&!confirm(`지금 연 문서가 아닌 선별 파일입니다(${other.join(', ')}). 그래도 합칠까요?`))return;
  const m=QMO.sel.merge(SEL,inc);SEL={docs:m.docs};
  SELCONF=SELCONF.filter(c=>!m.conflicts.some(x=>x.doc===c.doc&&x.key===c.key)).concat(m.conflicts);
  selSave();selPaint();if(curF)showFinding(curF[0],curF[1],curF[2]);
  const n=other.length?other.map(k=>`${k} ${Object.keys(inc.docs[k].decisions).length}개`).join(', '):'';
  note(`불러왔어요 — 새 결정 ${m.added}개, 엇갈림 ${m.conflicts.length}개`+(n?`. 다른 문서(${n})의 결정도 저장해 둠 — 그 문서를 열면 보여요`:''));
  if(m.conflicts.length)selModal('conf');
}
const selDesc=x=>`${x.choice}${x.before||x.after?` '${x.before}' → '${x.after}'`:''}${x.note?` · ${x.note}`:''} — ${x.by||'이름 없음'} ${selWhen(x.at)}`;
// 창: 'conf' 엇갈림 고르기 / 'gone' 사라진 지적 보기
function selModal(kind){
  let h;
  if(kind==='conf'){
    if(!SELCONF.length){$('#selm').hidden=true;return}
    h=`<h3>엇갈림 ${SELCONF.length}개 — 같은 지적을 다르게 골랐어요</h3><div class="w">남길 쪽을 누르세요. 고르기 전까지는 내 것이 남아 있어요.</div>`
      +SELCONF.map((c,i)=>`<div class="selcf"><b>${esc(c.doc)} · ${esc(c.mine.check||'')} ${esc(c.mine.title||'')}</b><div class="w">${esc(c.mine.message||'')}</div>`
        +`<button data-resolve="${i}:mine">내 것: ${esc(selDesc(c.mine))}</button><button data-resolve="${i}:theirs">불러온 것: ${esc(selDesc(c.theirs))}</button></div>`).join('');
  }else{
    const g=selOrphans().gone;
    h=`<h3>사라진 지적 ${g.length}개</h3><div class="w">고른 기록은 있는데 지금 검토 결과에는 없는 지적이에요. 문서를 고쳐 없어졌을 수 있어요. 선별 파일에는 그대로 남아요.</div>`
      +g.map(x=>`<div class="selcf"><b>${esc(x.docName)} · ${esc(x.check||'')} ${esc(x.title||'')}</b><div class="w">${esc(x.message||'')}</div><div>${esc(selDesc(x))}</div></div>`).join('');
  }
  $('#selmm').innerHTML=h+'<div class="bar"><button id="selmx" style="margin-left:auto">닫기</button></div>';$('#selm').hidden=false;
}
function selResolve(i,pick){
  const c=SELCONF[i];if(!c)return;QMO.sel.resolve(SEL,c,pick);SELCONF.splice(i,1);
  selSave();selPaint();if(curF)showFinding(curF[0],curF[1],curF[2]);selModal('conf');
}
// 오른쪽 패널 맨 위 — 고르는 단추와 딸린 칸
function selFindMsg(e,before){
  if(!e.item.loc)return '고칠 자리가 문서에 없어요';
  const d=e.item.doc?DOCS.find(x=>x.map&&x.map.file.name===e.item.doc):DOCS[GROUPS[e.gi].i];
  const r=d&&find(e.item.loc,d.blocks),txt=r?(r.c?r.c.text:r.b.text):'';
  return {found:'원문에서 찾음',missing:'원문에 없음 — 수정본에서 고칠 수 없어요',twice:'원문에 두 번 넘게 나옴 — 수정본에서는 직접 고쳐야 해요','':''}[QMO.sel.findBefore(txt,before)];
}
const selWhen=s=>{if(!s)return '';const d=new Date(s),p=x=>String(x).padStart(2,'0');return `${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`};
function selBox(gi,ci,fi){
  const e=selItemAt(gi,ci,fi);if(!e)return '';
  const d=selDec(e)||{},v=d.choice||'';
  const btn=(c,k)=>`<button data-pick="${c}" class="pk ${SG[c].cls}${v===c?' on':''}" aria-pressed="${v===c}">${c}<kbd>${k}</kbd></button>`;
  let h=`<div class="selbox"><div class="selbtns">${btn('검토사항O',1)}${btn('자체수정',2)}${btn('검토사항X',3)}</div>`;
  if(v==='자체수정')h+=`<label>수정 전<input id="selbefore" value="${esc(d.before)}" placeholder="고치기 전 글"></label>`
    +`<label>수정 후<input id="selafter" value="${esc(d.after)}" placeholder="고친 뒤 글"></label><div id="selfind" class="w">${esc(selFindMsg(e,d.before))}</div>`;
  if(v==='검토사항O')h+=`<label>메모<input id="selnote" value="${esc(d.note)}" placeholder="의견서에 쓸 말 (선택)"></label>`;
  if(v==='검토사항X')h+=`<label>아닌 까닭<input id="selnote" value="${esc(d.note)}" placeholder="왜 지적이 아닌지 (선택)"></label>`;
  if(v)h+=`<div class="w">${esc(d.by||'이름 없음')} · ${selWhen(d.at)} · <a href="#" data-pick="">되돌리기 (0)</a></div>`;
  return h+'</div>';
}
function selGo(e){
  showFinding(e.gi,e.ci,e.fi);
  const f=document.querySelector(`#chk .fd[data-f="${e.gi}:${e.ci}:${e.fi}"]`);if(f)f.scrollIntoView({block:'nearest'});
}
function selNext(){
  const ix=selIx(),pos=curF?ix.list.indexOf(selItemAt(curF[0],curF[1],curF[2])):-1;
  const n=QMO.sel.nextOpen(ix.list,pos,e=>selRec(e.dk,e.name));
  if(n>=0)selGo(ix.list[n]);else{note('이 탭의 지적을 모두 골랐어요.');if(curF)showFinding(curF[0],curF[1],curF[2])}
}
// 지금 지적(curF)을 고른다. 자체수정은 넘어가지 않고 수정 전 칸으로, 되돌림(null)은 제자리, 그 밖은 다음 안 고른 지적으로
function selPick(choice){
  if(!curF)return;const e=selItemAt(curF[0],curF[1],curF[2]);if(!e)return;
  QMO.sel.choose(selRec(e.dk,e.name),e.item,choice,WHO,selNow());selSave();selPaint();
  if(choice&&choice!=='자체수정'){selNext();return}
  showFinding(curF[0],curF[1],curF[2]);
  if(choice==='자체수정'){const b=$('#selbefore');if(b)b.focus()}
}
// 체크 하나의 지적들 — value 면 안 고른 것만 채우고, null 이면 모두 비운다
function selRest(ck,value){
  const [gi,ci]=ck.split(':').map(Number),now=selNow();
  selIx().list.filter(e=>e.gi===gi&&e.ci===ci&&(value===null||!selDec(e))).forEach(e=>QMO.sel.choose(selRec(e.dk,e.name),e.item,value,WHO,now));
  selSave();selPaint();if(curF)showFinding(curF[0],curF[1],curF[2]);
}
function selText(id,val){
  const e=curF&&selItemAt(curF[0],curF[1],curF[2]);if(!e)return;
  QMO.sel.setText(selRec(e.dk,e.name),e.key,{selbefore:'before',selafter:'after',selnote:'note'}[id],val,WHO,selNow());selSave();
  if(id==='selbefore'){const m=$('#selfind');if(m)m.textContent=selFindMsg(e,val)}
  const w=$('#selwarn');if(w)w.hidden=SELOK;
}
// 키보드 — 글 쓰는 칸·창이 열려 있으면 숫자·화살표는 안 먹는다(입력 칸의 Enter 는 다음 지적으로)
function selKey(e){
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const t=e.target,typing=t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.tagName==='SELECT'||t.isContentEditable);
  if(typing){if(e.key==='Enter'&&/^sel(before|after|note)$/.test(t.id)){e.preventDefault();selNext()}return}
  if(!$('#evid').hidden||!$('#picker').hidden||!$('#selm').hidden||$('#chk').hidden)return;
  if(e.key in PICK_KEYS){if(!curF||!selItemAt(curF[0],curF[1],curF[2]))return;e.preventDefault();selPick(PICK_KEYS[e.key]);return}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    const ix=selIx(),list=ix.list.filter(x=>!SELOPEN||!selDec(x)||(curF&&x===selItemAt(curF[0],curF[1],curF[2])));if(!list.length)return;
    e.preventDefault();
    let p=curF?list.indexOf(selItemAt(curF[0],curF[1],curF[2])):-1;
    p=p<0?0:Math.max(0,Math.min(list.length-1,p+(e.key==='ArrowDown'?1:-1)));selGo(list[p]);
  }
}
selLoad();
