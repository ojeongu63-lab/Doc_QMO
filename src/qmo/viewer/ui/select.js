// 선별 화면 — 검토 결과의 지적·후보마다 검토사항O / 자체수정 / 검토사항X / 포함(다른 체크의 지적에 묶음). 계산은 select_core.js(QMO.sel), 여기는 그리기·저장·키보드
// 저장: 브라우저(localStorage)에 자동으로. 서버에는 아무것도 보내지 않는다. 막혀 있으면 메모리로만 두고 알린다
// 저장소 꼴: {docs: {문서키: {name, decisions}}, conflicts: [불러온 파일과의 엇갈림 — 아직 안 고른 것]}
// 바꿀 때마다 저장된 것을 다시 읽어 그 위에 바꾼다(selMutate) — 다른 탭에서 고른 것을 덮어쓰지 않게
const SEL_KEY='qmo.sel.v1';
let SEL={docs:{},conflicts:[]},SELOK=true,SELOPEN=false,SELASK=null;   // SELASK = 대표 고르는 칸을 연 지적(후보 없이 4·포함 단추를 누름)
const SG={'검토사항O':{tag:'O',cls:'o'},'자체수정':{tag:'자체',cls:'s'},'검토사항X':{tag:'X',cls:'x'},'포함':{tag:'포함',cls:'i'}};
const PICK_KEYS={'1':'검토사항O','2':'자체수정','3':'검토사항X','4':'포함','0':null};
const selNorm=o=>({docs:(o&&o.docs)||{},conflicts:(o&&Array.isArray(o.conflicts))?o.conflicts:[]});
function selLoad(){
  try{
    const s=localStorage.getItem(SEL_KEY);
    if(s)SEL=selNorm(JSON.parse(s));
  }catch(e){SELOK=false}
}
function selSave(){
  try{localStorage.setItem(SEL_KEY,JSON.stringify(SEL));SELOK=true}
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
function selTally(list){const n={total:list.length,O:0,self:0,into:0,X:0,none:0};
  list.forEach(e=>{const c=(selDec(e)||{}).choice;n[c==='검토사항O'?'O':c==='자체수정'?'self':c==='포함'?'into':c==='검토사항X'?'X':'none']++});return n}
const selPart=n=>`O ${n.O} · 자체 ${n.self} · 포함 ${n.into} · X ${n.X}`;
// 묶음 전체(네 탭 합계) — 문서마다 그 문서의 고를 것
function selUnitTally(){
  const n={total:0,O:0,self:0,into:0,X:0,none:0};if(!UNIT)return n;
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
    +`<div class="selrow"><label><input type="checkbox" id="selopen"${SELOPEN?' checked':''}> 안 고른 것만</label></div>`
    +`<div class="selrow"><button id="seldl" title="이 묶음의 선별 결과를 파일 하나로 — 다른 컴퓨터·다른 사람에게 넘길 때">선별 파일 내려받기</button>`
    +`<button id="selup" title="선별 파일을 불러와 지금 고른 것과 합쳐요">불러오기</button>${opnButton()}</div><div id="selmore" class="selmore"></div>`
    +`<div id="selwarn" class="selwarn"${SELOK?' hidden':''}>자동 저장이 안 됩니다 — 선별 파일로 내려받으세요</div>`
    +`<div class="w">지적을 누르고 1 검토사항O · 2 자체수정 · 3 검토사항X · 4 포함 · 0 되돌림 · ↑↓ 이동</div></div>`;
}
// 체크 카드의 '고름 n/m · O · 자체 · 포함 · X' 와 묶음 단추(고를 것이 없으면 ''). 일괄 채움은 단추로만 — 목록 상자는 화살표 키로 값이 바뀌어 저절로 채워질 수 있다
// .selown 은 이 체크가 강한 후보의 대표일 때 '모두 포함으로' 단추 자리 — 안 고른 후보 수가 고를 때마다 바뀌어 selPaint 가 채운다
function selCard(gi,ci){
  if(!selIx().list.some(e=>e.gi===gi&&e.ci===ci))return '';
  const b=QMO.sel.CHOICES.map(c=>`<button class="selrest" data-ck="${gi}:${ci}" data-v="${c}" title="아직 안 고른 지적을 모두 ${c}(으)로">${SG[c].tag}</button>`).join('');
  return `<div class="selck"><span class="selc"></span><span class="w">나머지 모두 →</span>${b}`
    +`<button class="selclr" data-ck="${gi}:${ci}" title="이 체크에서 고른 것을 모두 안 고름으로(먼저 물어요)">비우기</button></div><div class="selown" data-own="${gi}:${ci}"></div>`;
}
// 화면의 고른 표시만 고친다(목록을 다시 그리지 않아 스크롤이 그대로)
function selPaint(){
  const el=$('#chk');if(!el)return;
  el.classList.toggle('selopen',SELOPEN);
  el.querySelectorAll('.fd[data-f]').forEach(f=>{
    const e=selIx().byF[f.dataset.f],d=e?selDec(e)||{}:{},v=d.choice||'',to=v===QMO.sel.INTO&&d.into;
    if(v)f.dataset.choice=v;else delete f.dataset.choice;
    let s=f.querySelector('.sg');if(!s){s=document.createElement('span');f.insertBefore(s,f.firstChild)}
    s.className='sg'+(v?' '+SG[v].cls:'');s.textContent=v?SG[v].tag+(to?'→'+to.check:''):'';s.title=to?`${to.doc} ${to.check} 에 포함`:'';
  });
  el.querySelectorAll('.ck[data-ck]').forEach(c=>{
    const s=c.querySelector('.selc');if(!s)return;
    const [gi,ci]=c.dataset.ck.split(':').map(Number),n=selTally(selIx().list.filter(e=>e.gi===gi&&e.ci===ci));
    s.textContent=`고름 ${n.total-n.none}/${n.total}`+(n.total&&!n.none?' ✓':'')+' · '+selPart(n);
  });
  const ow=el.querySelectorAll('.selown[data-own]'),ss=ow.length?selStrongAll():[];
  ow.forEach(o=>{const [gi,ci]=o.dataset.own.split(':').map(Number),n=ss.length?selOwnOpen(ss,gi,ci).length:0;
    o.innerHTML=n?`<button class="selinto" data-ck="${gi}:${ci}" title="이 체크를 대표로 가리킨 강한 후보(네 탭 합계) 가운데 안 고른 것만 '포함'으로">포함될 후보 ${n}개 → 모두 포함으로</button>`:''});
  const cnt=$('#selcnt');
  if(cnt){const n=selTally(selIx().list),u=selUnitTally();
    cnt.textContent=`선별 ${n.total-n.none}/${n.total} · ${selPart(n)} · 안 고름 ${n.none}`;
    cnt.title=`이 묶음 전체(네 탭): 선별 ${u.total-u.none}/${u.total} · ${selPart(u)}`}
  const w=$('#selwarn');if(w)w.hidden=SELOK;
  const mo=$('#selmore');
  if(mo){const o=selOrphans(),ps=[],L=selLoose();
    if(SEL.conflicts.length)ps.push(`<a href="#" data-selconf>엇갈림 ${SEL.conflicts.length}개</a>`);
    if(L.length)ps.push(`<a href="#" data-selloose title="포함으로 묶었는데 대표 체크에 검토사항O·자체수정으로 고른 지적이 없어요 — 누르면 첫 것으로">대표 없는 포함 ${L.length}개</a>`);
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
const selDesc=x=>{if(!x)return '안 고름';const fs=QMO.sel.fixesOf(x);   // 포함은 대표까지 — 대표만 다른 엇갈림도 두 단추가 달라 보이게
  return `${x.choice}${x.into?` → ${x.into.doc} ${x.into.check}`:''}${fs.length?` ${fs.length}곳: ${fs.map(f=>`'${f.before}' → '${f.after}'`).join(', ')}`:''}${x.note?` · ${x.note}`:''} — ${selWhen(x.at)}`};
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
// 수정 전이 고칠 자리의 원문에 있나 — 다른 문서 자리(쌍 체크)면 그 문서에서
function selFindMsg(e,f){
  if(!f||!f.loc)return '고칠 자리를 모르는 수정이에요';
  const d=f.doc?DOCS.find(x=>x.map&&x.map.file.name===f.doc):DOCS[GROUPS[e.gi].i];
  const r=d&&find(f.loc,d.blocks),txt=r?(r.c?r.c.text:r.b.text):'';
  return {found:'원문에서 찾음',missing:'원문에 없음 — 수정본에서 고칠 수 없어요',twice:'원문에 두 번 넘게 나옴 — 수정본에서는 직접 고쳐야 해요','':''}[QMO.sel.findBefore(txt,f.before)];
}
const selWhen=s=>{if(!s)return '';const d=new Date(s),p=x=>String(x).padStart(2,'0');return `${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`};
// 자체수정의 고칠 자리 목록 — 이름·표기 지적은 맞출 글(align)의 자리(원래 글), 그 밖은 지적의 자리
const selFixRows=e=>e.item.align?e.item.align.places:e.item.places;
const selSame=(a,b)=>a.loc===b.loc&&(a.doc||null)===(b.doc||null);
// 자리마다 체크 칸과 수정 전·후. 기준이 있으면 기준 줄, 기준이 없는 1:1 지적은 '‘A’ 로 맞춤' 단추(11-23 사용자 결정)
function selFixField(e,d){
  const a=e.item.align,ps=selFixRows(e),fs=QMO.sel.fixesOf(d),g=GROUPS[e.gi];
  const where=p=>{const q=paneOf(g,p),pl=e.item.places.find(x=>selSame(x,p));return `${q>=0?paneName(q):''}${(pl&&pl.where)||'자리'}`};
  const io=(f,i)=>`<div class="selfio"><input class="selfb" data-i="${i}" value="${esc(f.before)}" placeholder="수정 전" aria-label="수정 전">`
    +` → <input class="selfa" data-i="${i}" value="${esc(f.after)}" placeholder="수정 후" aria-label="수정 후"></div><div class="w selfind">${esc(selFindMsg(e,f))}</div>`;
  let h='<div class="selfix"><div class="w">고칠 자리</div>';
  const F=QMO.sel.form;
  if(a&&a.ref!=null)h+=`<div class="w selref">기준: ${esc(a.places.filter(p=>F(p.text)===a.ref).map(where).join('·'))} ‘${esc(a.ref)}’</div>`;
  else if(a){
    const cur=fs.length&&fs.every(f=>f.after===fs[0].after)?fs[0].after:null;
    h+='<div class="w">기준이 없어요 — 어느 쪽으로 맞출까요?</div><div class="selaligns">'
      +a.options.map((t,k)=>`<button class="selalign${cur===t?' on':''}" data-k="${k}">‘${esc(t)}’ 로 맞춤 <span class="w">(${esc(a.places.filter(p=>F(p.text)===t).map(where).join('·'))})</span></button>`).join('')+'</div>';
  }
  if(!ps.length&&!fs.length)return h+'<div class="w">고칠 자리가 문서에 없어요</div></div>';
  h+=ps.map((p,pi)=>{const i=fs.findIndex(f=>selSame(f,p)),ref=a&&a.ref!=null&&F(p.text)===a.ref;
    return `<div class="selfrow" data-p="${pi}"><label class="selfl"><input type="checkbox" class="selfx" data-p="${pi}"${i>=0?' checked':''}> ${esc(where(p))}`
      +`${ref?' <span class="w">(기준)</span>':''}</label>${i>=0?io(fs[i],i):''}</div>`}).join('');
  // 지적의 자리에 없는 수정(옛 선별 파일에서 온 자리 모르는 수정 등)도 보인다
  fs.forEach((f,i)=>{if(!ps.some(p=>selSame(f,p)))h+=`<div class="selfrow"><span class="selfl w">${f.loc?'지금 지적에 없는 자리':'자리 모름'}</span>${io(f,i)}</div>`});
  return h+'</div>';
}
// ---- 포함(겹친 지적 묶기). 결과의 overlap 은 파일 이름으로, 선별의 into 는 문서 키로 문서를 가리킨다 — 둘 다 지금 묶음(UNIT.docs)에서 찾고, 없으면 -1
const selUnitDoc=ok=>{const a=UNIT?UNIT.docs.filter(i=>ok(DOCS[i])):[];return a.length?a[0]:-1};
const selFileDoc=fn=>selUnitDoc(d=>!!(d.map&&d.map.file&&d.map.file.name===fn));
const selKeyDoc=dk=>selUnitDoc(d=>QMO.sel.docKey(d)===dk);
const selCkOf=(dk,id)=>{const i=selKeyDoc(dk);return i<0?null:(DOCS[i].checks||[]).find(r=>r.id===id)||null};
// 강한 후보의 대표 {doc: 문서 키, check}. 대표 문서가 묶음에 없으면 null — 그 후보는 보이지 않는다
const selStrong=it=>{const o=it.overlap&&it.overlap.into,i=o?selFileDoc(o.doc):-1;return i<0?null:{doc:QMO.sel.docKey(DOCS[i]),check:o.check}};
// 다른 문서의 체크면 앞에 [기본]·[상세] — 묶음의 두 문서에 같은 체크 ID(공통-06 등)가 있어서
const selDocTag=(dk,own)=>{if(dk===own)return '';const i=selKeyDoc(dk);return `[${(i>=0&&{AN:'기본',DS:'상세'}[kindOf(DOCS[i])])||dk}] `};
const selCkName=(x,own)=>selDocTag(x.doc,own)+x.check;
const selAskOf=e=>e.dk+'\u0001'+e.key;
// 대표 없는 포함(묶음 전체, 네 탭) → [{dk, key, into, (same)}]. file(파일 이름)이 있어야 같은 자리의 대표 지적으로 가린다(overlap.same 의 doc 이 파일 이름)
const selLoose=()=>UNIT?QMO.sel.loose(UNIT.docs.map(i=>{const d=DOCS[i],dk=QMO.sel.docKey(d);
  return {dk,items:QMO.sel.items(d),rec:selRecOf(dk),file:(d.map&&d.map.file&&d.map.file.name)||null}})):[];
// 같은 자리의 다른 지적 — 문서를 묶음에서 못 찾으면 뺀다 → [{dk, check, fi, shared, title}]
function selNearRows(it){
  const o=it.overlap;if(!o||!o.near)return [];
  return o.near.map(x=>{const i=selFileDoc(x.doc);if(i<0)return null;const r=(DOCS[i].checks||[]).find(c=>c.id===x.check),f=r&&(r.findings||[])[x.fi];
    return {dk:QMO.sel.docKey(DOCS[i]),check:x.check,fi:x.fi,shared:x.shared,title:f?f.title:''}}).filter(Boolean);
}
// 대표 고르는 칸(값 '문서 키|체크 ID') — 같은 자리 체크(함께 가리킨 자리 수 합이 큰 것부터) → 이 묶음에서 지적이 있는 나머지 체크(자기 문서 먼저). 자기 체크는 뺀다
// 값을 바꾸기만 해서는 저장하지 않는다 — Enter·'확정' 단추로 저장(selIntoOk), Esc 로 닫음(selIntoEsc). Chrome 은 ↑↓ 만으로 change 를 내서(11-24 사용자 결정)
function selIntoBox(e,d){
  const own=e.dk+'|'+e.item.check,sum={},near=[],rest=[],seen={};
  selNearRows(e.item).forEach(x=>{const k=x.dk+'|'+x.check;if(k===own)return;if(!(k in sum)){sum[k]=0;near.push(k)}sum[k]+=x.shared});
  near.sort((a,b)=>sum[b]-sum[a]);
  const ds=UNIT.docs.filter(i=>QMO.sel.docKey(DOCS[i])===e.dk).concat(UNIT.docs.filter(i=>QMO.sel.docKey(DOCS[i])!==e.dk));
  ds.forEach(i=>{const dk=QMO.sel.docKey(DOCS[i]);QMO.sel.items(DOCS[i]).forEach(it=>{const k=dk+'|'+it.check;if(k===own||k in sum||seen[k])return;seen[k]=1;rest.push(k)})});
  const now=d.choice===QMO.sel.INTO&&d.into?d.into.doc+'|'+d.into.check:'',lost=now&&!(now in sum)&&rest.indexOf(now)<0;   // 지금 결과에 없는 대표(불러온 파일 등)도 보이게
  const opt=(k,n)=>{const p=k.lastIndexOf('|'),x={doc:k.slice(0,p),check:k.slice(p+1)},r=selCkOf(x.doc,x.check);
    return `<option value="${esc(k)}"${k===now?' selected':''}>${esc(selCkName(x,e.dk)+(r?' '+r.name:''))}${n?` · 같은 자리 ${esc(n)}곳`:''}</option>`};
  const os=near.length?`<optgroup label="같은 자리">${near.map(k=>opt(k,sum[k])).join('')}</optgroup><optgroup label="그 밖의 체크">${rest.map(k=>opt(k)).join('')}</optgroup>`:rest.map(k=>opt(k)).join('');
  return `<label for="selinto">${now?'대표 바꾸기':'어느 체크에 포함할까요'}</label><div class="selintorow"><select id="selinto">${now?'':'<option value="">대표 체크 고르기…</option>'}${lost?opt(now):''}${os}</select>`
    +`<button id="selintook" title="고른 체크에 포함하고 다음 안 고른 지적으로 (Enter)">확정</button></div><div class="selintohelp">↑↓ 고르기 · Enter 확정 · Esc 닫기</div>`;
}
// 포함을 고른 뒤 — 대표 체크, 대표 없는 포함이면 그 사실. 같은 자리로 가렸으면(그 자리를 가리킨 대표 체크의 지적이 검토사항O·자체수정이 아님) 그렇게 적는다
function selIntoNow(e,d){
  const x=d.into;if(!x)return '';
  const r=selCkOf(x.doc,x.check),n=selCkName(x,e.dk),lo=selLoose().find(y=>y.dk===e.dk&&y.key===e.key);
  const why=lo&&(lo.same?`같은 자리를 가리킨 ${esc(n)} 지적 가운데 검토사항O·자체수정으로 고른 것이 없어요`:`${esc(n)} 에 검토사항O·자체수정으로 고른 지적이 아직 없어요`);
  return `<div class="selto">→ ${esc(n)}${r?' '+esc(r.name):''}</div>`+(lo?`<div class="selloose">대표 없음 — ${why}</div>`:'');
}
// 같은 자리의 다른 지적 — 고른 값과 상관없이 늘 보인다. 누르면 그 지적으로(selJump)
function selNearBox(e){
  const o=e.item.overlap,rs=selNearRows(e.item);if(!rs.length&&!(o&&o.more))return '';
  return `<div class="selnear"><div class="w">같은 자리의 다른 지적</div>`
    +rs.map(x=>`<a href="#" data-near="${esc(x.dk+'|'+x.check+'|'+x.fi)}">${esc(selDocTag(x.dk,e.dk)+x.check)} · ${esc(x.title)} · ${esc(x.shared)}/${esc(o.total)}곳 같음</a>`).join('')
    +(o.more?`<div class="w">… 외 ${esc(o.more)}개</div>`:'')+'</div>';
}
// 넷째 단추 글: 포함으로 골랐으면 그 대표, 아니면 강한 후보의 대표, 후보가 없으면 '포함 …'(누르면 대표 고르는 칸)
function selBox(gi,ci,fi){
  const e=selItemAt(gi,ci,fi);if(!e)return '';
  const d=selDec(e)||{},v=d.choice||'',I=QMO.sel.INTO,to=selStrong(e.item),at=v===I&&d.into?d.into:to;
  const btn=(c,k,t)=>`<button data-pick="${c}" class="pk ${SG[c].cls}${v===c?' on':''}" aria-pressed="${v===c}">${t||c}<kbd>${k}</kbd></button>`;
  let h=`<div class="selbox"><div class="selbtns">${btn('검토사항O',1)}${btn('자체수정',2)}${btn('검토사항X',3)}${btn(I,4,at?`포함 → ${esc(selCkName(at,e.dk))}`:'포함 …')}</div>`;
  if(to)h+=`<div class="selwhy">가리킨 ${esc(e.item.overlap.total)}곳 모두 ${esc(selCkName(to,e.dk))} 이 가리킴</div>`;
  if(v==='자체수정')h+=selFixField(e,d);
  if(v==='검토사항O')h+=`<label>메모<input id="selnote" value="${esc(d.note)}" placeholder="의견서에 쓸 말 (선택)"></label>`;
  if(v==='검토사항X')h+=`<label>아닌 까닭<input id="selnote" value="${esc(d.note)}" placeholder="왜 지적이 아닌지 (선택)"></label>`;
  if(v===I)h+=selIntoNow(e,d);
  if(v===I||SELASK===selAskOf(e))h+=selIntoBox(e,d);
  if(v===I)h+=`<label>메모<input id="selnote" value="${esc(d.note)}" placeholder="왜 같은 문제인지 (선택)"></label>`;
  if(v)h+=`<div class="w">${selWhen(d.at)} · <a href="#" data-pick="">되돌리기 (0)</a></div>`;
  return h+selNearBox(e)+'</div>';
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
// 지금 지적(curF)을 고른다. 자체수정은 넘어가지 않고 수정 전 칸으로, 되돌림(null)은 제자리, 포함은 selInto, 그 밖은 다음 안 고른 지적으로
function selPick(choice){
  const e=selCur();if(!e)return;
  if(choice===QMO.sel.INTO){selInto(e);return}
  SELASK=null;
  selMutate(st=>QMO.sel.choose(selRecIn(st,e.dk,e.name),e.item,choice,selNow()));selPaint();
  if(choice&&choice!=='자체수정'){selNext();return}
  selRefreshBox();
  if(choice==='자체수정'){const b=document.querySelector('#insp .selfb')||document.querySelector('#insp .selalign');if(b)b.focus()}
}
// 체크 하나의 지적들 — value 면 안 고른 것만 채우고, null 이면 (물어본 뒤) 모두 비운다
function selRest(ck,value){
  const [gi,ci]=ck.split(':').map(Number),now=selNow(),es=selIx().list.filter(e=>e.gi===gi&&e.ci===ci);
  if(value===null){const n=es.filter(e=>selDec(e)).length;
    if(!n||!confirm(`이 체크에서 고른 ${n}개를 모두 안 고름으로 되돌릴까요? 적어 둔 메모·수정 전후·까닭도 지워져요.`))return}
  selMutate(st=>es.forEach(e=>{const r=selRecIn(st,e.dk,e.name);if(value===null||!r.decisions[e.key])QMO.sel.choose(r,e.item,value,now)}));
  selPaint();selRefreshBox();
}
// 포함(키 4·넷째 단추) — 이미 포함이면 그 대표, 아니면 강한 후보의 대표로 고르고 다음 안 고른 지적으로.
// 대표를 모르면(후보 없음) 넘어가지 않고 대표 고르는 칸을 열어 커서를 둔다 — 도구가 대표를 짐작해 채우지 않는다
function selInto(e){
  const d=selDec(e),to=d&&d.choice===QMO.sel.INTO&&d.into?d.into:selStrong(e.item);
  if(!to){SELASK=selAskOf(e);selRefreshBox();const s=document.querySelector('#insp #selinto');if(s)s.focus();return}
  selMutate(st=>QMO.sel.choose(selRecIn(st,e.dk,e.name),e.item,QMO.sel.INTO,selNow(),to));selPaint();selNext();
}
// 대표 고르는 칸의 확정(Enter·'확정' 단추) — 고른 체크로 포함하고 키 4 처럼 다음 안 고른 지적으로. 빈 첫 줄이면 아무것도 안 함
function selIntoOk(val){
  const e=selCur(),p=val.lastIndexOf('|');if(!e||p<0)return;
  SELASK=null;
  selMutate(st=>QMO.sel.choose(selRecIn(st,e.dk,e.name),e.item,QMO.sel.INTO,selNow(),{doc:val.slice(0,p),check:val.slice(p+1)}));selPaint();selNext();
}
// 대표 고르는 칸의 Esc — 저장하지 않고 닫는다(이미 포함이면 지금 대표로 다시 그림). 커서가 칸에서 빠져 목록 쪽 키가 다시 먹는다
function selIntoEsc(){
  SELASK=null;const a=document.activeElement;if(a&&a.blur)a.blur();selRefreshBox();
}
// 지적 하나로 간다(문서 키·체크·지적 차례) — 그 체크가 다른 탭에 있으면 탭을 바꾼다. 같은 자리의 다른 지적·대표 없는 포함 알림이 쓴다
function selJump(dk,check,fi){
  const i=selKeyDoc(dk),t=TABS.find(x=>check.indexOf(x.pre)===0);if(i<0||!t)return;
  const why=tabWhy(UNIT,t.k);if(why){note(why);return}
  setTab(t.k);showTab('chk');
  const gi=GROUPS.findIndex(g=>g.i===i&&(g.checks||[]).some(r=>r.id===check)),r=gi>=0?GROUPS[gi].checks.find(x=>x.id===check):null;
  if(r&&(r.findings||[])[fi])selGo({gi,ci:GROUPS[gi].checks.indexOf(r),fi});
}
const selNearGo=s=>{const p=s.split('|'),fi=+p.pop(),ck=p.pop();selJump(p.join('|'),ck,fi)};
function selLooseGo(){
  const x=selLoose()[0],i=x?selKeyDoc(x.dk):-1;if(i<0)return;
  const it=QMO.sel.items(DOCS[i]).find(y=>y.key===x.key);if(it)selJump(x.dk,it.check,it.fi);
}
// 묶음 전체(네 탭)의 강한 후보 → [{dk, name, item, into}]
function selStrongAll(){
  const out=[];if(!UNIT)return out;
  UNIT.docs.forEach(i=>{const d=DOCS[i],dk=QMO.sel.docKey(d);QMO.sel.items(d).forEach(it=>{const to=selStrong(it);if(to)out.push({dk,name:d.name,item:it,into:to})})});
  return out;
}
// 체크 카드 (gi, ci) 를 대표로 가리킨 강한 후보 가운데 안 고른 것
function selOwnOpen(ss,gi,ci){
  const g=GROUPS[gi],r=g&&g.checks&&g.checks[ci];if(!r)return [];
  const dk=QMO.sel.docKey(DOCS[g.i]);
  return ss.filter(s=>s.into.doc===dk&&s.into.check===r.id&&!selRecOf(s.dk).decisions[s.item.key]);
}
// 대표 카드의 '모두 포함으로' — 이 체크를 가리킨 강한 후보 가운데 안 고른 것만(다른 탭의 지적도) 포함으로. 고른 것은 그대로
function selOwnFill(ck){
  const [gi,ci]=ck.split(':').map(Number),g=GROUPS[gi],r=g&&g.checks&&g.checks[ci];if(!r)return;
  const into={doc:QMO.sel.docKey(DOCS[g.i]),check:r.id},now=selNow(),ss=selStrongAll().filter(s=>s.into.doc===into.doc&&s.into.check===into.check);
  const n=selMutate(st=>{let n=0;ss.forEach(s=>{const rec=selRecIn(st,s.dk,s.name);if(!rec.decisions[s.item.key]){QMO.sel.choose(rec,s.item,QMO.sel.INTO,now,into);n++}});return n});
  selPaint();selRefreshBox();
  if(n)note(`${n}개를 포함 → ${r.id} 로 골랐어요(네 탭 합계). 되돌리려면 그 지적에서 0`);
}
// 포함 쪽 누름 — 이 파일이 app.js 보다 먼저 붙어 이것이 먼저 돈다. app.js 의 처리에는 걸리는 것이 없다.
// 대표 고르는 칸의 change 는 듣지 않는다(값만 바뀌어서는 저장하지 않음 — 확정은 '확정' 단추와 selKey 의 Enter)
document.addEventListener('click',e=>{
  const t=e.target;if(!t||!t.closest)return;
  const nr=t.closest('[data-near]');if(nr){e.preventDefault();selNearGo(nr.dataset.near);return}
  if(t.closest('[data-selloose]')){e.preventDefault();selLooseGo();return}
  if(t.closest('#selintook')){const s=document.querySelector('#insp #selinto');if(s)selIntoOk(s.value);return}
  const ow=t.closest('button.selinto');if(ow)selOwnFill(ow.dataset.ck);
});
function selText(id,val){
  const e=selCur();if(!e)return;
  selMutate(st=>QMO.sel.setText(selRecIn(st,e.dk,e.name),e.key,{selnote:'note'}[id],val,selNow()));
  const w=$('#selwarn');if(w)w.hidden=SELOK;
}
// 자체수정 줄의 수정 전·후 — 수정 전이면 그 줄의 '원문에서 찾음'만 다시
function selFixText(el){
  const e=selCur();if(!e)return;
  const i=+el.dataset.i,field=el.classList.contains('selfb')?'before':'after';
  selMutate(st=>QMO.sel.setFix(selRecIn(st,e.dk,e.name),e.key,i,field,el.value,selNow()));
  if(field==='before'){const m=el.closest('.selfrow').querySelector('.selfind');if(m)m.textContent=selFindMsg(e,QMO.sel.fixesOf(selDec(e))[i])}
  const w=$('#selwarn');if(w)w.hidden=SELOK;
}
// 고칠 자리 더하기·빼기 — 더하면 그 자리로 가서 반짝이고 수정 전 칸에 커서
function selToggleFix(pi,on){
  const e=selCur(),p=e&&selFixRows(e)[pi];if(!p)return;
  selMutate(st=>QMO.sel.toggleFix(selRecIn(st,e.dk,e.name),e.item,p.loc,p.doc||null,on,selNow()));
  selRefreshBox();
  if(on){const q=paneOf(GROUPS[e.gi],p);if(q>=0)flash(p.loc,q)}
  const x=document.querySelector(`#insp .selfrow[data-p="${pi}"] ${on?'.selfb':'.selfx'}`);if(x)x.focus();
}
// 기준이 없는 지적 — 고른 글로 맞춤(다른 글의 자리마다 줄이 채워짐)
function selAlign(k){
  const e=selCur(),a=e&&e.item.align;if(!a||a.options[k]==null)return;
  selMutate(st=>QMO.sel.alignTo(selRecIn(st,e.dk,e.name),e.item,a.options[k],selNow()));
  selRefreshBox();const b=document.querySelectorAll('#insp .selalign')[k];if(b)b.focus();
}
// 다른 탭이 저장하면 이 탭도 따라간다
window.addEventListener('storage',e=>{if(e.key!==SEL_KEY&&e.key!==null)return;selLoad();selPaint();selRefreshBox(true)});
// 키보드 — 오른쪽에 선별 칸이 보일 때만(지적을 누른 뒤). 글 쓰는 칸·목록 상자·창이 열려 있으면 안 먹는다(입력 칸의 Enter 는 다음 지적으로)
// 대표 고르는 칸: Enter = 확정(그 체크로 포함하고 다음으로), Esc = 저장 없이 닫기(칸·'확정' 단추 어디에 커서가 있든)
const SEL_NOTYPE=/^(checkbox|radio|button|submit|reset|file|image|color|range)$/i;
function selKey(e){
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const t=e.target,typing=t&&(t.isContentEditable||t.tagName==='TEXTAREA'||t.tagName==='SELECT'||(t.tagName==='INPUT'&&!SEL_NOTYPE.test(t.type)));
  if(e.key==='Escape'&&t&&(t.id==='selinto'||t.id==='selintook')){e.preventDefault();selIntoEsc();return}
  if(t&&t.id==='selinto'){if(e.key==='Enter'){e.preventDefault();selIntoOk(t.value)}return}
  if(typing){if(e.key==='Enter'&&(t.id==='selnote'||(t.classList&&(t.classList.contains('selfb')||t.classList.contains('selfa'))))){e.preventDefault();selNext()}return}
  if(t&&t.closest&&t.closest('#insp .selfix'))return;   // 자체수정 칸의 단추·체크 칸 — 숫자로 고른 값이 바뀌면 적어 둔 수정 전·후가 날아간다
  if(!$('#evid').hidden||!$('#picker').hidden||!$('#selm').hidden||!$('#opn').hidden||$('#chk').hidden)return;
  if(!selCur()||!document.querySelector('#insp .selbox'))return;     // 문서 블록을 눌러 읽는 중이면 화살표·숫자는 문서 몫
  if(e.key in PICK_KEYS){e.preventDefault();selPick(PICK_KEYS[e.key]);return}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    const cur=selCur(),list=selIx().list.filter(x=>!SELOPEN||!selDec(x)||x===cur);
    e.preventDefault();
    const p=Math.max(0,Math.min(list.length-1,list.indexOf(cur)+(e.key==='ArrowDown'?1:-1)));selGo(list[p]);
  }
}
selLoad();
