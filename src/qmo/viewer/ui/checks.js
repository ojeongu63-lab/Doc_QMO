// 검토 결과 — 검토 탭, 체크 카드, 공통-14 버튼, 지적 칠하기, 근거 창
// ---------------------------------------------------------------- 검토 결과
const VD={'적합':'ok','부적합':'bad','미수행':'na','확인 필요':'warn','오류':'bad'};
// 검토 탭 — 체크는 ID 앞부분으로 탭에 나눈다. 추적성 체크는 상세설계서의 checks 에 함께 오고 자리에 doc 이 적힌다(2단계)
const TABS=[
  {k:'basic',name:'기본',full:'기본설계서 내',ids:'기본-01~04',pre:'기본-',shows:'기본설계서만 띄워요'},
  {k:'detail',name:'상세',full:'상세설계서 내',ids:'상세-01~06',pre:'상세-',shows:'상세설계서만 띄워요'},
  {k:'trace',name:'추적성',full:'추적성',ids:'추적-01~05',pre:'추적-',shows:'기본설계서와 상세설계서를 나란히 띄워요'},
  {k:'common',name:'공통',full:'공통사항',ids:'공통-01~18',pre:'공통-',shows:'기본설계서와 상세설계서를 나란히 띄우고 결과를 문서별로 나눠요'}];
const tabOf=k=>TABS.find(t=>t.k===k);
const BAD=r=>r.verdict==='부적합'||r.verdict==='확인 필요';
// 그 탭을 못 쓰면 이유, 쓰면 ''
function tabWhy(u,k){
  if(u.an<0&&u.ds<0)return '기본설계서·상세설계서가 아니라 검토하지 않아요';
  if(k==='basic'&&u.an<0)return '짝 기본설계서를 같이 골라야 볼 수 있어요';
  if(k==='detail'&&u.ds<0)return '짝 상세설계서를 같이 골라야 볼 수 있어요';
  if(k==='trace'&&(u.an<0||u.ds<0))return u.an<0?'짝 기본설계서를 같이 골라야 볼 수 있어요':'짝 상세설계서를 같이 골라야 볼 수 있어요';
  return '';
}
// 묶음 u 를 탭 k 로 볼 때 → {docs: 칸마다 문서 번호, groups: 검토 결과 묶음 [{title, p(지적 자리가 있는 칸), i(선별 결정이 드는 문서), checks}]}
// checks 가 undefined 면 검토하지 않은 문서(끌어다 놓은 HWPX)
function tabLayout(u,k){
  const t=tabOf(k),pick=i=>{const c=DOCS[i].checks;return c?c.filter(r=>r.id.indexOf(t?t.pre:'\u0000')===0):undefined};
  const both=[u.an,u.ds].filter(i=>i>=0),no=i=>(DOCS[i].map&&DOCS[i].map.file.docno)||DOCS[i].name;
  if(k==='basic')return {docs:[u.an],groups:[{title:'',p:0,i:u.an,checks:pick(u.an)}]};
  if(k==='detail')return {docs:[u.ds],groups:[{title:'',p:0,i:u.ds,checks:pick(u.ds)}]};
  if(k==='trace'){const a=pick(u.an),d=pick(u.ds);
    return {docs:both,groups:[{title:'',p:1,i:u.ds,checks:a||d?(a||[]).concat(d||[]):undefined}]}}   // 쌍 체크는 상세설계서에 딸림
  if(k==='common')return {docs:both,groups:both.map((i,p)=>({title:`${kindOf(DOCS[i])==='AN'?'기본설계서':'상세설계서'} 공통 — ${no(i)}`,p,i,checks:pick(i)}))};
  return {docs:u.docs,groups:u.docs.map((i,p)=>({title:'',p,i,checks:DOCS[i].checks}))};
}
const badIn=groups=>groups.reduce((n,g)=>n+(g.checks||[]).filter(BAD).length,0);
const reviewed=u=>u.docs.some(i=>DOCS[i].checks);
function drawTabs(){
  const el=$('#rtabs');el.hidden=!UNIT;if(!UNIT){el.innerHTML='';return}
  const rv=reviewed(UNIT);
  el.innerHTML=TABS.map(t=>{const why=tabWhy(UNIT,t.k),n=!why&&rv?badIn(tabLayout(UNIT,t.k).groups):0;
    return `<button class="rt${t.k===TAB?' on':''}${why?' off':''}" data-rt="${t.k}" aria-pressed="${t.k===TAB}" aria-disabled="${!!why}"`
      +` title="${esc(why||`${t.full} (${t.ids}) — ${t.shows}`)}">${t.name}${n?`<span class="cnt" title="부적합·확인 필요 체크 ${n}개">${n}</span>`:''}</button>`}).join('');
}
let curF=null,evG=null,evCi=null,evOnly=false;   // curF = [묶음, 체크, 지적]
function paneOf(g,pl){
  if(pl.doc){const p=PANES.findIndex(x=>x.d.map&&x.d.map.file.name===pl.doc);return p}
  return g.p;
}
function drawChecks(){
  const el=$('#chk'),all=GROUPS.flatMap(g=>g.checks||[]),t=tabOf(TAB);
  if(!PANES.some(x=>x.d.checks)){el.innerHTML=`<p class="empty">${SERVER?"검토 결과는 위쪽 '문서 고르기'로 연 문서나, '기본설계서 넣기'·'상세설계서 넣기'로 넣은 문서(끌어다 놓아도 돼요)에 나와요.":"검토 결과는 서버 뷰어에서 '문서 고르기'로 연 문서에 나와요."}</p>`;return}
  if(!t){el.innerHTML='<p class="empty">기본설계서·상세설계서가 아니라 검토하지 않았어요.</p>';return}
  if(!all.length){el.innerHTML=`<h2 class="sec">${esc(t.full)} (${t.ids})</h2><p class="empty">아직 만들지 않은 검토예요. 만들면 여기에 나와요.</p>`;return}
  const cnt={};all.forEach(r=>{cnt[r.verdict]=(cnt[r.verdict]||0)+1});
  let h=`<h2 class="sec">${esc(t.full)} — 체크 ${all.length}개</h2><div class="facts"><span>${Object.entries(cnt).map(([k,v])=>esc(k)+' '+v).join(' · ')}</span></div>`+selBar();
  GROUPS.forEach((g,gi)=>{
    if(g.title)h+=`<div class="ckg">${esc(g.title)}</div>`;
    h+=(g.checks||[]).map((r,ci)=>{
      const fs=r.findings||[];
      return `<div class="ck" data-ck="${gi}:${ci}"><div class="ckh"><b>${esc(r.id)}</b>${esc(r.name)}<span class="vd ${VD[r.verdict]||'na'}">${esc(r.verdict)}${fs.length?' '+fs.length:''}</span></div>`
        +`<div class="w">${esc(r.summary)}</div>`
        +(r.skipped||[]).map(x=>`<div class="w">⚠ 못 한 부분: ${esc(x)}</div>`).join('')
        +(r.notes||[]).map(x=>`<div class="w">참고: ${esc(x)}</div>`).join('')
        +(r.id==='공통-14'?typoBox(g,r):'')
        +selCard(gi,ci)
        +fs.map((f,fi)=>`<div class="fd${curF&&curF.join(':')===[gi,ci,fi].join(':')?' on':''}" data-f="${gi}:${ci}:${fi}">`
          +`${f.candidate?'<span class="st">후보</span> ':''}<b>${esc(f.title)}</b>${f.view&&f.view!==r.view?` <span class="vw">[${esc(f.view)}]</span>`:''}<div>${esc(f.message)}</div></div>`).join('')
        +(r.evidence?`<a class="evb" data-ev="${gi}:${ci}">근거 ${r.evidence.rows.length}줄 보기</a>`:'')
        +'</div>'}).join('');
  });
  el.innerHTML=h;selPaint();
}
// 공통-14 오탈자 — 서버가 사내 LLM 으로 뒤에서 검사한다(문서 하나에 20초~1분쯤). 버튼을 누르면 시작하고 2초마다 진행을 묻는다
const TYPO={};   // 문서 경로 → {state:'running',done,total} / {state:'error',error}
function typoBox(g,r){
  const d=DOCS[g.i];if(!SERVER||!d||!d.path)return '';
  const s=TYPO[d.path];
  if(s&&s.state==='running')return `<div class="w typo-run">사내 LLM 으로 검사하는 중… ${s.total?`묶음 ${s.done}/${s.total}`:'준비 중'}</div>`;
  if(r.verdict!=='미수행')return '';
  return (s&&s.state==='error'?`<div class="w" style="color:var(--bad)">${esc(s.error)}</div>`:'')
    +`<button class="typo" data-typo="${g.i}">오탈자 검사(LLM) — 1분쯤</button>`;
}
async function runTypos(i){
  const d=DOCS[i];if(!d||!d.path||(TYPO[d.path]&&TYPO[d.path].state==='running'))return;
  const path=d.path;TYPO[path]={state:'running',done:0,total:0};drawChecks();
  try{
    for(;;){
      const r=await fetch('api/typos?f='+encodeURIComponent(path));const j=await r.json();
      if(!r.ok||j.state==='error')throw new Error(j.error||r.status);
      if(j.state==='done'){
        delete TYPO[path];
        const k=(d.checks||[]).findIndex(x=>x.id==='공통-14');if(k>=0)d.checks[k]=j.check;
        if(DOCS.indexOf(d)>=0)refreshChecks();             // 그사이 다른 문서를 검토했으면 화면은 그대로
        note(`오탈자 검사를 마쳤어요 — ${j.check.summary}`);return}
      TYPO[path]={state:'running',done:j.done,total:j.total};drawChecks();
      await new Promise(res=>setTimeout(res,2000));
    }
  }catch(e){TYPO[path]={state:'error',error:'오탈자 검사를 못 했어요: '+(e.message||e)};drawChecks()}
}
// 고른 지적의 자리를 칠한다 — 빨강 = 다른 쪽, 초록 점선 = 견준 쪽. 칸마다 먼저 보일 자리(빨강 먼저)를 돌려준다
function applyHits(){
  document.querySelectorAll('.fhit,.fref').forEach(e=>e.classList.remove('fhit','fref'));
  const firsts={};
  const g=curF&&GROUPS[curF[0]];if(!g)return firsts;
  const f=g.checks[curF[1]].findings[curF[2]];
  f.places.forEach(pl=>{if(!pl.loc)return;const p=paneOf(g,pl);const e=p>=0&&E(p,pl.loc);if(!e)return;
    e.classList.add(pl.bad?'fhit':'fref');const c=firsts[p];if(!c||(pl.bad&&!c.bad))firsts[p]={e,bad:pl.bad}});
  return firsts;
}
function flash(loc,p=focusP){const e=E(p,loc);if(!e)return;e.scrollIntoView({block:'center'});e.classList.remove('flash');void e.offsetWidth;e.classList.add('flash')}
function showFinding(gi,ci,fi){
  curF=[gi,ci,fi];const g=GROUPS[gi],r=g.checks[ci],f=r.findings[fi];
  document.querySelectorAll('.fd').forEach(e=>e.classList.toggle('on',e.dataset.f===curF.join(':')));
  Object.values(applyHits()).forEach(x=>x.e.scrollIntoView({block:'center'}));   // 쌍 보기면 두 칸이 각자 제 자리로
  if(document.body.classList.contains('pair')&&!document.body.classList.contains('insp')){   // 쌍 보기는 오른쪽 패널이 접혀 있다 — 고를 수 있게 펼친다
    document.body.classList.add('insp');$('#ins').classList.add('on');$('#ins').setAttribute('aria-pressed',true)}
  $('#insp').innerHTML=selBox(gi,ci,fi)+`<h3 class="sub" style="margin-top:0">${esc(r.id)} ${esc(r.name)} — ${f.candidate?'후보 (지적이 아니라 검토자가 고름)':'지적'}</h3>`
    +kv({'위치':f.title,'현상':f.message,'관점':f.view||r.view})
    +`<h3 class="sub">자리 — 누르면 그 자리로 (본문 빨강 = ${f.candidate?'적게 쓴 표기, 초록 점선 = 많이 쓴 표기':'다른 쪽, 초록 점선 = 견준 쪽'})</h3>`
    +f.places.map(pl=>{const p=paneOf(g,pl);return `<div class="res"${pl.loc&&p>=0?` data-to="${esc(pl.loc)}" data-p="${p}"`:''}>`
      +`<div>${pl.bad?`<span class="st no">${f.candidate?'적게 씀':'다름'}</span> `:''}${p>=0?paneName(p):''}<b>${esc(pl.where)}</b> ${esc(pl.text)}</div>`
      +`<div class="w">${pl.loc?esc(pl.loc):'문서에 없음'}</div></div>`}).join('');
}
function drawEvidence(){
  const g=GROUPS[evG],r=g.checks[evCi],ev=r.evidence,nb=ev.rows.filter(x=>x.bad.length).length;
  const rows=ev.rows.filter(x=>!evOnly||x.bad.length);
  const pc=c=>{const dn=ev.docs&&ev.docs[c];return dn?paneOf(g,{doc:dn}):g.p};   // 쌍 체크는 칸마다 자리가 있는 문서가 다르다
  $('#evm').innerHTML=`<h3>${esc(r.id)} ${esc(r.name)} — 근거</h3><div class="w">${esc(ev.how)}</div>`
    +`<div class="bar"><label><input type="checkbox" id="evonly"${evOnly?' checked':''}> 다른 줄만 보기 (${nb} / ${ev.rows.length}줄)</label>`
    +`<span class="w">칸을 누르면 그 자리로 가요</span><button id="evx" style="margin-left:auto">닫기</button></div>`
    +`<table class="ev"><tr><th>ID</th>${ev.cols.map(c=>`<th>${esc(c)}</th>`).join('')}<th>견줌</th></tr>`
    +rows.map(x=>`<tr><td>${esc(x.key)}</td>`
      +ev.cols.map(c=>{const loc=x.locs[c];
        return `<td class="${x.bad.indexOf(c)>=0?'bad':''}"${loc&&pc(c)>=0?` data-to="${esc(loc)}" data-p="${pc(c)}"`:''}>${esc(x.values[c]==null?'':x.values[c])}</td>`}).join('')
      +`<td>${esc(x.verdict)}</td></tr>`).join('')
    +'</table>';
  $('#evid').hidden=false;
}
function showTab(t){
  document.querySelectorAll('.tabs button').forEach(x=>x.classList.toggle('on',x.dataset.tab===t));
  ['chk','mapv','toc'].forEach(id=>{$('#'+id).hidden=id!==t});
}
