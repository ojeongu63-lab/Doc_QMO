// 의견서 화면 — 검토 결과의 선별(검토사항O·자체수정)로 검토의견서 초안을 보고 고치고 엑셀로 받는다. 계산은 opinion_core.js(QMO.opn)
// 서버 화면에서만 — 틀 초안(api/opinion), 에이전트(api/opinion/agent), 엑셀(api/opinion/xlsx) 은 서버가 만든다.
// 열면 틀 초안('가')이 바로 보이고, '에이전트로 쓰기'를 누르면 끝난 줄부터 바뀐다. 검토자가 고친 행은 에이전트 결과가 덮지 않는다.
// 보인 초안 전체(에이전트 줄·까닭·찾아본 곳)·고친 글·피검토기관·날짜는 브라우저에 자동 저장 — 다시 열면 저장된 그대로(qmo.opn.v1)
const OPN_KEY='qmo.opn.v1';
let OPN=null,OPNS={docs:{},reviewee:'',date:''},OPN_TMR=null,OPNOK=true;   // OPNOK = 브라우저 저장이 되나   // OPN = 지금 칸 {unit, req, sections, org, err, loading, job, prog, old}
// old = 서버가 옛 판(folds 를 모름) — 포함을 보냈는데 답의 행에 together 가 하나도 없음. 새 서버는 행마다 together(없으면 '')를 준다
function opnLoad(){
  try{const s=localStorage.getItem(OPN_KEY);if(s){const o=JSON.parse(s);OPNS={docs:o.docs||{},reviewee:o.reviewee||'',date:o.date||''}}}
  catch(e){OPNOK=false}
}
// 저장된 것을 다시 읽고(다른 탭이 쓴 다른 문서 행을 덮지 않게) 지금 칸을 더해 저장한다
function opnSave(o){
  const who=OPNS.reviewee,date=OPNS.date;opnLoad();OPNS.reviewee=who;OPNS.date=date;
  if(o&&o.sections.length)QMO.opn.remember(OPNS,o.sections);
  try{localStorage.setItem(OPN_KEY,JSON.stringify(OPNS));OPNOK=true}catch(e){OPNOK=false}
  const w=document.querySelector('#opnsavewarn');if(w)w.hidden=OPNOK;
}
const opnSaveSoon=()=>{clearTimeout(OPN_TMR);OPN_TMR=setTimeout(()=>opnSave(OPN),300)};
const opnToday=()=>{const d=new Date(),p=x=>String(x).padStart(2,'0');return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}`};
const opnDate=()=>OPNS.date||opnToday();
const opnFirst=()=>`(${QMO.opn.ymd(opnDate())}, ${OPN&&OPN.org?OPN.org:'{{검토기관명}}'})`;
const opnRow=key=>{for(const s of OPN.sections)for(const r of s.rows)if(r.key===key)return r;return null};
const opnItem=key=>OPN&&OPN.req.items.find(x=>x.key===key);
const opnJSON=(url,obj)=>fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)});

// 현황 줄의 단추 — 서버 화면이고 묶음을 열었을 때만
const opnButton=()=>SERVER&&UNIT?'<button id="opnopen" title="고른 지적(검토사항O·자체수정)으로 검토의견서 초안을 만들어요">의견서 초안</button>':'';

async function opnOpen(){
  if(!SERVER||!UNIT)return;
  $('#opn').hidden=false;
  if(OPN&&OPN.job&&OPN.unit===UNIT.key){opnDraw();return}          // 에이전트가 쓰는 중이면 그대로 보인다
  opnLoad();
  const req=QMO.opn.request(UNIT.docs.map(i=>DOCS[i]),dk=>selRecOf(dk));
  const o=OPN={unit:UNIT.key,req,sections:[],org:'',err:'',loading:true,job:null,prog:null,old:false};
  opnDraw();
  try{
    // summary:1 = 이 화면은 요약 행(예시 + 대상 줄)을 엮을 줄 안다 — 서버는 이 표시가 있을 때만 요약한다(옛 화면에는 줄마다 문장)
    const r=await opnJSON('api/opinion',{docs:req.docs,items:req.items,folds:req.folds,summary:1});const j=await r.json();
    if(!r.ok)throw new Error(j.error||('서버 오류 '+r.status));
    o.old=req.folds.length>0&&!(j.sections||[]).some(s=>(s.rows||[]).some(x=>'together' in x));
    o.org=j.org||'';o.sections=QMO.opn.merge(j.sections||[],OPNS);
    opnSave(o);
  }catch(e){o.err='의견서 초안을 만들지 못했어요: '+(e.message||e)}
  o.loading=false;
  if(OPN===o)opnDraw();
}
function opnClose(){$('#opn').hidden=true}

function opnLinesHtml(r){
  if(r.kind!=='opinion')return '';
  return r.lines.map((l,i)=>`<div class="opnline ${l.source==='agent'?'ag':l.reason?'fail':''}">${r.targets?'예시':`줄 ${i+1}`} · ${l.source==='agent'?'에이전트':'틀 줄'}`
    +`${l.reason?` — ${esc(l.reason)}`:''}${l.looked&&l.looked.length?` · 찾아본 곳: ${esc(l.looked.join(', '))}`:''}</div>`).join('');
}
function opnRowHtml(r){
  const body=r.edited!=null?r.edited:QMO.opn.body(r),busy=!!(OPN&&OPN.job);
  const fs=r.findings.map(f=>{const it=opnItem(f.key);return it?`<a href="#" class="opnf" data-of="${esc(f.key)}">${esc(it.title)} ↗</a>`:''}).filter(Boolean).join(' ');
  // 검토 의견 행의 머리 — 체크가 여러 행으로 나뉘었으면 문제 종류(group)를 붙인다. 건수는 그 행의 지적 수(count — 요약 행은 줄이 예시 하나뿐)
  const name=r.kind==='opinion'?`${r.check} ${r.check_name}${r.group?` · ${r.group}`:''}`:r.check_name;
  const n=r.count||r.lines.length;
  return `<div class="opnrow${r.edited!=null?' edited':''}" data-row="${esc(r.key)}">`
    +`<div class="opnrh"><b>${esc(r.no)}</b> ${esc(name)} <span class="w">${n?`${n}건 · `:''}${r.targets?'요약(예시 + 대상 목록) · ':''}상태 ${esc(r.state)}</span>`
    +`<span class="opnmark w"${r.edited!=null?'':' hidden'}>고침</span>`
    +(r.kind==='opinion'?`<button class="opnredo" data-row="${esc(r.key)}"${busy?' disabled':''}>이 행 다시 쓰기</button>`:'')
    +`<button class="opnreset" data-row="${esc(r.key)}"${r.edited!=null?'':' hidden'}>되돌리기</button></div>`
    +`<div class="w opnfirst">${esc(opnFirst())}</div>`
    +`<textarea class="opntext" data-row="${esc(r.key)}" rows="${Math.min(14,Math.max(2,body.split('\n').length+1))}">${esc(body)}</textarea>`
    +`<div class="opnlines">${opnLinesHtml(r)}</div>`
    +(r.prev!=null?`<div class="opnprev"><b>전에 고친 글</b> — 선별이 바뀌어 새 초안을 보여요. 필요하면 옮겨 쓰세요<pre>${esc(r.prev)}</pre></div>`:'')
    +(fs?`<div class="w opnfs">근거 지적: ${fs}</div>`:'')+'</div>';
}
const opnProg=()=>OPN&&OPN.prog?`에이전트가 쓰는 중… ${OPN.prog.done}/${OPN.prog.total}`:'';
function opnTallyText(){
  const t=QMO.opn.tally(OPN.sections);
  return `에이전트 줄 ${t.agent} · 틀 줄 ${t.template}(그중 실패·대조 걸림 ${t.failed}) · 내가 고친 행 ${t.edited}`;
}
function opnDraw(){
  const m=$('#opnm');if(!OPN){m.innerHTML='';return}
  const sk=OPN.req.skipped,has=OPN.sections.length>0;
  let h=`<div class="opnhead"><h3>의견서 초안 — ${esc(OPN.req.docs.map(d=>d.docno).join(' · '))}</h3><button id="opnx">닫기</button></div>`
    +`<div class="bar opnbar"><label>피검토기관 <input id="opnwho" value="${esc(OPNS.reviewee)}" placeholder="상대 기관 이름"></label>`
    +`<label>날짜 <input id="opndate" type="date" value="${esc(opnDate())}"></label>`
    +`<button id="opnrun"${!has||OPN.job?' disabled':''} title="검토사항O 지적마다 사내 LLM 이 원문을 찾아 읽고 줄을 써요. 문서에 없는 값을 쓰면 그 줄은 틀 줄로 둬요">에이전트로 쓰기</button>`
    +`<span id="opnprog" class="w">${esc(opnProg())}</span>`
    +`<button id="opndl" style="margin-left:auto"${has?'':' disabled'}>엑셀 내려받기</button></div>`;
  if(OPN.loading)h+='<p class="w">초안을 만드는 중…</p>';
  if(OPN.err)h+=`<p class="opnerr">${esc(OPN.err)}</p>`;
  h+=`<div class="w" id="opnskip">넣지 않음: 안 고른 지적 ${sk.none} · 검토사항X ${sk.X}${sk.into?` · 포함 ${sk.into}`:''}`
    +`${sk.gone?` · 사라진 지적 ${sk.gone}`:''}${sk.waiting?` · 결과가 없는 체크의 결정 ${sk.waiting}(공통-14 를 돌리거나 짝 기본설계서를 함께 열면 들어가요 · 견줄 대상이 0개라 미수행이면 안 들어가요)`:''}</div>`;
  if(sk.loose>0)h+=`<div class="w opnwarn" id="opnloose">대표 없는 포함 ${sk.loose}개 — 이 지적들은 어느 행에도 없습니다</div>`;
  if(OPN.old)h+=`<div class="w opnwarn" id="opnold">서버가 옛 판이라 '포함'이 의견서에 반영되지 않았습니다 — 서버를 다시 켠 뒤 새로고침하세요</div>`;
  h+=`<div class="w opnwarn" id="opnsavewarn"${OPNOK?' hidden':''}>자동 저장이 안 됩니다 — 고친 글은 이 칸을 닫기 전에 엑셀로 받아 두세요</div>`;
  if(has&&!OPN.org)h+='<div class="w opnwarn">검토기관명이 서버에 설정되지 않아 {{검토기관명}} 으로 둬요 — .qmo.env 의 QMO_REVIEW_ORG</div>';
  if(has)h+=`<div class="w" id="opntally">${esc(opnTallyText())}</div>`;
  OPN.sections.forEach(s=>{h+=`<h4 class="opnsec">${esc(s.title)}</h4>`+s.rows.map(opnRowHtml).join('')});
  m.innerHTML=h;
}
// 에이전트 결과가 오면 — 줄 정보와 고치지 않은 행의 글만 바꾼다(쓰고 있는 칸은 건드리지 않음)
function opnRefresh(){
  if(!OPN||$('#opn').hidden)return;
  OPN.sections.forEach(s=>s.rows.forEach(r=>{
    const el=document.querySelector(`#opn .opnrow[data-row="${CSS.escape(r.key)}"]`);if(!el)return;
    el.querySelector('.opnlines').innerHTML=opnLinesHtml(r);
    const t=el.querySelector('textarea');
    if(r.edited==null&&t!==document.activeElement)t.value=QMO.opn.body(r);
  }));
  const t=$('#opntally');if(t)t.textContent=opnTallyText();
  const p=$('#opnprog');if(p)p.textContent=opnProg();
}

async function opnRun(rowKey){
  const o=OPN;if(!o||o.job||!o.sections.length)return;
  const facts=QMO.opn.facts(o.sections,o.req.items,rowKey||null);
  if(!facts.length){note('에이전트가 쓸 검토 의견 줄이 없어요');return}
  o.job='시작';o.prog={done:0,total:facts.length};opnDraw();
  let lost=false;
  try{
    const r=await opnJSON('api/opinion/agent',{docs:o.req.docs,facts,fresh:rowKey?facts.map(f=>f.key):[]});const j=await r.json();
    if(!r.ok)throw new Error(j.error||('서버 오류 '+r.status));
    o.job=j.job;
    for(;;){
      await new Promise(res=>setTimeout(res,1500));
      const p=await fetch('api/opinion/agent?job='+encodeURIComponent(o.job));const s=await p.json();
      if(p.status===404){lost=true;throw new Error(s.error||'일 없음')}
      if(!p.ok||s.state==='error')throw new Error(s.error||('서버 오류 '+p.status));
      if(QMO.opn.apply(o.sections,s.lines||{}))opnSave(o);
      o.prog={done:s.done,total:s.total};
      if(OPN===o)opnRefresh();
      if(s.state==='done')break;
    }
    if(OPN===o)note(`에이전트가 줄을 다 썼어요 — ${opnTallyText()}`);
  }catch(e){note(lost?'에이전트 일을 잃었어요 — 다시 눌러 주세요(받은 줄은 그대로 있어요)':'에이전트로 쓰지 못했어요: '+(e.message||e),true)}
  o.job=null;o.prog=null;
  if(OPN===o&&!$('#opn').hidden)opnDraw();
}

async function opnDownload(){
  if(!OPN||!OPN.sections.length)return;
  const date=QMO.opn.ymd(opnDate());
  try{
    const r=await opnJSON('api/opinion/xlsx',QMO.opn.payload(OPN.sections,date,OPN.org,OPNS.reviewee));
    if(!r.ok){let m='서버 오류 '+r.status;try{m=(await r.json()).error||m}catch(e){}throw new Error(m)}
    const a=document.createElement('a');a.href=URL.createObjectURL(await r.blob());
    a.download=QMO.opn.fileName(OPN.sections,date);document.body.appendChild(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    note('검토의견서 엑셀을 내려받았어요');
  }catch(e){note('엑셀을 만들지 못했어요: '+(e.message||e),true)}
}

// 근거 지적으로 — 칸을 닫고 그 체크가 있는 탭에서 그 지적을 연다
function opnGo(key){
  const it=opnItem(key);if(!it||!UNIT)return;
  const di=UNIT.docs[it.doc],k=(TABS.find(t=>it.check.indexOf(t.pre)===0)||{}).k;
  opnClose();
  if(k&&k!==TAB)setTab(k);
  showTab('chk');
  const gi=GROUPS.findIndex(g=>g.i===di&&g.checks&&g.checks.some(r=>r.id===it.check));
  if(gi<0){note('그 지적을 지금 검토 결과에서 찾지 못했어요');return}
  const ci=GROUPS[gi].checks.findIndex(r=>r.id===it.check);
  showFinding(gi,ci,it.fi);
}

// app.js 의 이벤트에서 부른다 — 처리했으면 true
function opnClick(e){
  const t=e.target;
  if(t.id==='opnopen'){opnOpen();return true}
  if(!t.closest('#opn'))return false;
  if(t.id==='opnx'){opnClose();return true}
  if(t.id==='opnrun'){opnRun(null);return true}
  if(t.id==='opndl'){opnDownload();return true}
  const rd=t.closest('.opnredo');if(rd){opnRun(rd.dataset.row);return true}
  const rs=t.closest('.opnreset');if(rs){const r=opnRow(rs.dataset.row);if(r){r.edited=null;r.prev=null;r.reset=true;r.dirty=false;opnSave(OPN);opnDraw()}return true}
  const f=t.closest('.opnf');if(f){e.preventDefault();opnGo(f.dataset.of);return true}
  return true;
}
function opnInput(e){
  const t=e.target;if(!OPN||!t.closest||!t.closest('#opn'))return false;
  if(t.id==='opnwho'){OPNS.reviewee=t.value.trim();opnSaveSoon();return true}
  if(t.classList.contains('opntext')){
    const r=opnRow(t.dataset.row);if(!r)return true;
    r.edited=t.value;r.dirty=true;r.reset=false;
    const el=t.closest('.opnrow');el.classList.add('edited');
    el.querySelector('.opnmark').hidden=false;el.querySelector('.opnreset').hidden=false;
    const n=$('#opntally');if(n)n.textContent=opnTallyText();
    opnSaveSoon();return true;
  }
  return true;
}
function opnChange(e){
  const t=e.target;if(t.id!=='opndate')return false;
  OPNS.date=t.value||'';opnSave(OPN);
  document.querySelectorAll('#opn .opnfirst').forEach(x=>{x.textContent=opnFirst()});
  return true;
}
opnLoad();
