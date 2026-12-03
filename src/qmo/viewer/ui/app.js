// 문서 열기·고르기·검토, 묶음·탭 바꾸기, 이벤트, 시작 — 맨 마지막에 붙는다
// ---------------------------------------------------------------- 서버에서 검토
async function openPicker(){
  $('#pkm').innerHTML='<p class="empty">문서 목록을 읽는 중…</p>';$('#picker').hidden=false;
  try{
    const r=await fetch('api/docs');const d=await r.json();const by={};
    d.files.forEach(f=>{(by[f.folder]=by[f.folder]||[]).push(f)});
    $('#pkm').innerHTML=`<h3>문서 고르기</h3><div class="w">서버의 ${esc(d.root)}/ 폴더에 있는 HWPX 예요. 기본설계서와 상세설계서를 함께 고르면 짝을 찾아요. 서버가 읽어 문서 지도와 검토 결과를 만들어 보내요(검토 결과는 저장하지 않음).</div><div class="pick">`
      +(Object.entries(by).map(([fd,fs])=>`<h4>${esc(fd||'(맨 위)')}</h4>`
        +fs.map(f=>`<label><input type="checkbox" value="${esc(f.path)}"> ${esc(f.name)}</label>`).join('')).join('')||'<p class="empty">문서가 없어요.</p>')
      +`</div><div class="bar"><button id="pkgo" class="on">검토하기</button><button id="pkx">닫기</button></div>`;
  }catch(e){$('#pkm').innerHTML=`<p class="empty">목록을 읽지 못했어요: ${esc(e.message||e)}</p><div class="bar"><button id="pkx">닫기</button></div>`}
}
async function runReview(paths){
  if(!paths.length){note('검토할 문서를 하나 이상 고르세요.',true);return null}
  $('#picker').hidden=true;note(`${paths.length}개 문서를 서버에서 읽고 검토하는 중…`);
  try{
    const r=await fetch('api/review?'+paths.map(p=>'f='+encodeURIComponent(p)).join('&'));const d=await r.json();
    if(!r.ok)throw new Error(d.error||r.status);
    DOCS.length=0;d.docs.forEach(x=>DOCS.push(x));curF=null;
    refreshDocs();if(DOCS.length)showTab('chk');
    if(d.errors.length)note('열지 못한 문서\n'+d.errors.join('\n'),true);else note(`${d.docs.length}개 문서를 검토했어요.`);
    return d;
  }catch(e){note('검토하지 못했어요: '+(e.message||e),true);return null}
}
// ---------------------------------------------------------------- 서버에 문서 넣기(12-01) — 누른 단추(놓은 칸)가 곧 폴더
// 넣은 파일은 서버의 문서 폴더에 남고(같은 이름이면 물어보고 바꿔 씀), 지금 열린 문서와 함께 다시 검토한다
function uploadOne(file,folder,replace){
  return fetch('api/upload?folder='+encodeURIComponent(folder)+'&name='+encodeURIComponent(file.name)+(replace?'&replace=1':''),{method:'POST',body:file});
}
async function putFiles(list,folder){
  const files=Array.from(list||[]);if(!files.length)return;
  const saved=[],msgs=[];
  for(const f of files){
    if(!/\.hwpx$/i.test(f.name)){msgs.push(notHwpx(f.name));continue}
    note(`${f.name} 올리는 중…`);
    try{
      let r=await uploadOne(f,folder,false),j=await r.json();
      if(r.status===409&&j.exists){
        if(!confirm(`같은 이름의 파일이 있어요: ${f.name}\n바꿔 쓸까요?`)){msgs.push(`${f.name}: 같은 이름의 파일이 있어 넣지 않았어요`);continue}
        r=await uploadOne(f,folder,true);j=await r.json();
      }
      if(!r.ok)throw new Error(j.error||r.status);
      saved.push({path:j.path,name:f.name});
    }catch(e){msgs.push(`${f.name}: ${e.message||e}`)}
  }
  if(saved.length){
    const d=await runReview([...new Set([...DOCS.map(x=>x.path).filter(Boolean),...saved.map(x=>x.path)])]);
    if(d)saved.forEach(x=>{const doc=DOCS.find(y=>y.path===x.path),k=doc&&doc.map&&doc.map.kind;   // 폴더와 내용이 다르면 알리기만
      if((folder==='기본설계서'&&k==='DS')||(folder==='상세설계서'&&k==='AN'))msgs.push(`${x.name}: ${folder} 폴더에 넣었지만 내용은 ${kindName(doc.map)}로 보여요 — 검토는 그대로 했어요`)});
  }
  if(msgs.length)note(msgs.join('\n'),true);
}
// 검토 묶음 — 짝(상세설계서와, 함께 연 그 짝 기본설계서)을 먼저, 그다음 어느 짝에도 들지 않은 문서 하나씩.
// 기본설계서 하나에 상세설계서 둘이 짝이면 같은 기본설계서가 두 묶음에 다 든다
function units(){
  const out=[],inPair=new Set(),no=d=>(d.map&&d.map.file&&d.map.file.docno)||d.name;
  DOCS.forEach((d,i)=>{const m=d.map;if(!m||m.kind!=='DS'||!m.pair)return;
    const a=DOCS.findIndex(x=>x.map&&x.map.kind==='AN'&&x.map.file.name===m.pair.name);
    if(a<0)return;inPair.add(a);inPair.add(i);
    out.push({key:`p${a}-${i}`,an:a,ds:i,docs:[a,i],label:`${no(DOCS[a])} ↔ ${no(d)}`})});
  DOCS.forEach((d,i)=>{if(inPair.has(i))return;const k=kindOf(d);
    const f=(d.map&&d.map.file)||{};
    out.push({key:`d${i}`,an:k==='AN'?i:-1,ds:k==='DS'?i:-1,docs:[i],label:`${f.docno&&f.title?f.docno+' '+f.title:d.name} — ${kindName(d.map)}`})});
  out.forEach(u=>{if(reviewed(u)&&(u.an>=0||u.ds>=0))u.label+=` · 부적합·확인 필요 ${TABS.reduce((n,t)=>n+(tabWhy(u,t.k)?0:badIn(tabLayout(u,t.k).groups)),0)}`});
  return out;
}
const EMPTY_INSP='<p class="empty">본문의 블록이나 표의 칸을 누르면 파서가 읽은 정보와 문서 지도가 붙인 이름표가 여기에 나와요.</p>';
// 묶음을 고른다 — 지금 탭을 쓸 수 있으면 그대로, 아니면 쓸 수 있는 첫 탭
function load(key){
  UNIT=VIEWS.find(x=>x.key===key)||VIEWS[0];
  if(!TAB||tabWhy(UNIT,TAB)){const t=TABS.find(x=>!tabWhy(UNIT,x.k));TAB=t?t.k:null}
  applyTab(true);
}
function setTab(k){
  const why=UNIT&&tabWhy(UNIT,k);
  if(!UNIT||why){if(why)note(why);return}
  if(k===TAB)return;
  TAB=k;applyTab(false);
}
// UNIT·TAB 으로 칸과 검토 결과를 다시 그린다. fresh = 묶음을 새로 골랐을 때(검색·스크롤을 비운다).
// 탭만 바꿨으면 계속 보이는 문서는 스크롤 자리와 왼쪽이 보던 문서를 그대로 둔다
function applyTab(fresh){
  const L=tabLayout(UNIT,TAB),keep={},was=cur;
  PANES.forEach((x,p)=>{const e=$('#pb'+p);if(e)keep[x.i]=e.scrollTop});
  PANES=L.docs.map(i=>({d:DOCS[i],i}));GROUPS=L.groups;
  const two=PANES.length>1;
  document.body.classList.toggle('pair',two);$('#ins').hidden=!two;
  const f=fresh?-1:PANES.findIndex(x=>x.d===was);
  focusP=f>=0?f:(two?1:0);cur=PANES[focusP].d;          // 두 칸이면 왼쪽 문서 지도·목차는 상세설계서부터
  curF=null;$('#insp').innerHTML=EMPTY_INSP;
  if(fresh){query='';$('#q').value='';$('#res').innerHTML='<p class="empty">식별자를 누르거나 검색하면 등장 위치가 나와요.</p>';$('#rh').textContent='검색 결과'}
  draw();
  if(!fresh){PANES.forEach((x,p)=>{if(keep[x.i]!=null)$('#pb'+p).scrollTop=keep[x.i]});if(query)search(query)}
  drawTabs();drawChecks();drawSide();
}
// 문서 하나를 보인다(문서 정보의 '짝 문서' 링크) — 지금 칸에 있으면 그 칸으로, 같은 묶음이면 그 문서의 탭으로, 아니면 그 문서가 든 묶음으로
function showDoc(i){
  if(i<0)return;
  const p=PANES.findIndex(x=>x.i===i);if(p>=0){setFocus(p);return}
  const k=kindOf(DOCS[i])==='AN'?'basic':'detail';
  if(UNIT&&UNIT.docs.indexOf(i)>=0){setTab(k);return}
  const u=VIEWS.find(v=>v.docs.indexOf(i)>=0);if(!u)return;
  TAB=k;$('#doc').value=u.key;load(u.key);
}
function fillDocs(){
  VIEWS=units();
  const o=v=>`<option value="${v.key}">${esc(v.label)}</option>`;
  const pv=VIEWS.filter(v=>v.docs.length>1),dv=VIEWS.filter(v=>v.docs.length===1);
  $('#doc').innerHTML=pv.length?`<optgroup label="짝 — 기본설계서 ↔ 상세설계서">${pv.map(o).join('')}</optgroup>${dv.length?`<optgroup label="짝 없음">${dv.map(o).join('')}</optgroup>`:''}`:dv.map(o).join('');
  $('#doc').hidden=!DOCS.length;
}
// 검토 결과만 바뀌었을 때(오탈자 검사) — 보던 묶음·탭·스크롤은 그대로 두고 숫자와 결과만 다시 그린다
function refreshChecks(){
  if(!UNIT)return;
  const key=UNIT.key;fillDocs();$('#doc').value=key;
  UNIT=VIEWS.find(v=>v.key===key)||UNIT;GROUPS=tabLayout(UNIT,TAB).groups;
  drawTabs();drawChecks();
}
function refreshDocs(sel){
  fillDocs();
  if(!DOCS.length){PANES=[];GROUPS=[];UNIT=null;cur=null;document.body.classList.remove('pair');$('#ins').hidden=true;drawTabs();welcome();return}
  const key=VIEWS.some(v=>v.key===sel)?sel:VIEWS[0].key;
  $('#doc').value=key;load(key);
}
function welcome(){
  $('#main').className='';
  if(SERVER){
    $('#main').innerHTML='<div class="welcome"><b>위쪽 \'기본설계서 넣기\'·\'상세설계서 넣기\'로 내 컴퓨터의 HWPX 를 넣으세요</b>넣은 파일은 서버의 문서 폴더에 저장되고 바로 검토해요. 화면에 끌어다 놓아도 돼요.<br>이미 넣은 문서는 \'문서 고르기\'로 다시 열어요.</div>';
    $('#mapv').innerHTML='<p class="empty">문서를 열면 문서 지도가 여기에 나와요.</p>';$('#chk').innerHTML='';
    $('#toc').innerHTML='';$('#stats').textContent='';return;
  }
  $('#main').innerHTML='<div class="welcome"><b>HWPX 파일을 이 화면에 끌어다 놓으세요</b>기본설계서와 상세설계서를 함께 놓아도 됩니다.<br>위쪽 \'HWPX 열기\' 단추로 골라도 됩니다.<br>파일은 이 브라우저 안에서만 읽고 어디로도 보내지 않습니다.</div>';
  $('#mapv').innerHTML='<p class="empty">파일을 열면 문서 지도가 여기에 나와요.</p>';
  $('#toc').innerHTML='';$('#stats').textContent='';
}
const notHwpx=name=>`${name}: HWPX 파일이 아닙니다${/\.hwp$/i.test(name)?' (.hwp 는 한글에서 .hwpx 로 저장한 뒤 넣어 주세요)':''}`;
async function addFiles(list){
  const files=Array.from(list||[]);if(!files.length)return;
  const used=new Set(DOCS.map(d=>d.name));let added=0,last=-1;const errs=[];
  for(const f of files){
    if(!/\.hwpx$/i.test(f.name)){errs.push(notHwpx(f.name));continue}
    try{
      note(`${f.name} 읽는 중…`);
      const doc=await QMO.convert(await f.arrayBuffer(),f.name);
      const map=QMO.buildMap(doc,f.name,CFG);
      let name=f.name.replace(/\.hwpx$/i,''),base=name,k=2;
      while(used.has(name)){name=`${base}_${k}`;k++}
      used.add(name);
      DOCS.push({name,blocks:doc.blocks,map});added++;last=DOCS.length-1;
    }catch(e){errs.push(`${f.name}: ${e.message||e}`)}
  }
  if(added){QMO.linkPairs(DOCS.map(d=>d.map));const u=units().find(v=>v.docs.includes(last));refreshDocs(u&&u.key)}
  if(errs.length)note('열지 못한 파일\n'+errs.join('\n'),true);
  else note(`${added}개 파일을 열었어요.`);
}
$('#doc').onchange=e=>load(e.target.value);
$('#ins').onclick=e=>{const on=document.body.classList.toggle('insp');e.target.classList.toggle('on',on);e.target.setAttribute('aria-pressed',on)};
$('#open').onclick=()=>$('#file').click();
$('#file').onchange=e=>{addFiles(e.target.files);e.target.value=''};
let putFolder='';
$('#putan').onclick=()=>{putFolder='기본설계서';$('#putfile').click()};
$('#putds').onclick=()=>{putFolder='상세설계서';$('#putfile').click()};
$('#putfile').onchange=e=>{putFiles(e.target.files,putFolder);e.target.value=''};
let dragDepth=0;
const hasFiles=e=>e.dataTransfer&&Array.from(e.dataTransfer.types||[]).indexOf('Files')>=0;
// 종합 칸(merge.js)이 열려 있으면 놓은 파일은 그 칸의 엑셀 — 문서 넣기 칸(#drop)을 띄우지 않는다
const mrgOn=()=>!$('#mrg').hidden;
window.addEventListener('dragenter',e=>{if(!hasFiles(e))return;e.preventDefault();if(mrgOn())return;dragDepth++;$('#drop').hidden=false});
// 서버 화면에서는 두 칸(기본설계서·상세설계서) — 놓은 칸이 곧 폴더. 서버가 아니면 지금처럼 브라우저 안에서만 읽는다
const zoneOf=e=>e.target&&e.target.closest?e.target.closest('#drop [data-folder]'):null;
const lightZone=z=>document.querySelectorAll('#drop .zone').forEach(x=>x.classList.toggle('on',x===z));
window.addEventListener('dragover',e=>{if(!hasFiles(e))return;e.preventDefault();e.dataTransfer.dropEffect='copy';if(SERVER)lightZone(zoneOf(e))});
window.addEventListener('dragleave',e=>{if(!hasFiles(e))return;dragDepth=Math.max(0,dragDepth-1);if(!dragDepth){$('#drop').hidden=true;lightZone(null)}});
window.addEventListener('drop',e=>{if(!hasFiles(e))return;e.preventDefault();dragDepth=0;$('#drop').hidden=true;lightZone(null);
  if(mrgOn()){mrgAdd(e.dataTransfer.files);return}
  if(!SERVER){addFiles(e.dataTransfer.files);return}
  const z=zoneOf(e);if(z)putFiles(e.dataTransfer.files,z.dataset.folder);else note('기본설계서·상세설계서 칸 가운데 하나에 놓으세요',true)});
$('#tg').onclick=e=>{const on=document.body.classList.toggle('show');e.target.classList.toggle('on',on);e.target.setAttribute('aria-pressed',on)};
$('#tm').onclick=e=>{const on=document.body.classList.toggle('map');e.target.classList.toggle('on',on);e.target.setAttribute('aria-pressed',on)};
document.querySelectorAll('.tabs button').forEach(bt=>bt.onclick=()=>showTab(bt.dataset.tab));
$('#pick').onclick=openPicker;
document.addEventListener('change',e=>{if(mrgChange(e)||opnChange(e))return;
  if(e.target.id==='evonly'){evOnly=e.target.checked;drawEvidence()}
  if(e.target.id==='selopen'){SELOPEN=e.target.checked;selPaint()}
  if(e.target.id==='selfile'){const f=e.target.files[0];e.target.value='';if(f){const r=new FileReader();r.onload=()=>selImport(r.result);r.readAsText(f)}}
  if(e.target.classList&&e.target.classList.contains('selfx'))selToggleFix(+e.target.dataset.p,e.target.checked)});
document.addEventListener('input',e=>{if(mrgInput(e)||opnInput(e))return;const id=e.target.id;
  if(id==='selnote')selText(id,e.target.value);
  if(e.target.classList&&(e.target.classList.contains('selfb')||e.target.classList.contains('selfa')))selFixText(e.target)});
document.addEventListener('keydown',selKey);
let tmr;$('#q').oninput=e=>{clearTimeout(tmr);tmr=setTimeout(()=>search(e.target.value),250)};
document.addEventListener('click',e=>{
  if(mrgClick(e)||opnClick(e))return;
  if(e.target.id==='evid'||e.target.id==='evx'){$('#evid').hidden=true;return}
  if(e.target.id==='picker'||e.target.id==='pkx'){$('#picker').hidden=true;return}
  if(e.target.id==='selm'||e.target.id==='selmx'){$('#selm').hidden=true;return}
  if(e.target.id==='seldl'){selDownload();return}
  if(e.target.id==='selup'){$('#selfile').click();return}
  const rs=e.target.closest('[data-resolve]');if(rs){const [i,p]=rs.dataset.resolve.split(':');selResolve(+i,p);return}
  if(e.target.closest('[data-selconf]')){e.preventDefault();selModal('conf');return}
  if(e.target.closest('[data-selgone]')){e.preventDefault();selModal('gone');return}
  const pk=e.target.closest('[data-pick]');if(pk){e.preventDefault();selPick(pk.dataset.pick||null);return}
  const sa=e.target.closest('.selalign');if(sa){selAlign(+sa.dataset.k);return}
  const sr=e.target.closest('.selrest');if(sr){selRest(sr.dataset.ck,sr.dataset.v);return}
  const sc=e.target.closest('.selclr');if(sc){selRest(sc.dataset.ck,null);return}
  if(e.target.id==='pkgo'){runReview(Array.from(document.querySelectorAll('#pkm input:checked')).map(x=>x.value));return}
  const to=e.target.closest('[data-to]');
  const pOf=x=>x.dataset.p!=null?+x.dataset.p:focusP;
  if(to){e.preventDefault();const p=pOf(to);if(to.closest('#evid')){$('#evid').hidden=true;go(to.dataset.to,p);flash(to.dataset.to,p)}else flash(to.dataset.to,p);return}
  const rt=e.target.closest('[data-rt]');if(rt){setTab(rt.dataset.rt);return}
  const ty=e.target.closest('[data-typo]');if(ty){runTypos(+ty.dataset.typo);return}
  const fd=e.target.closest('.fd');if(fd){const [gi,ci,fi]=fd.dataset.f.split(':').map(Number);showFinding(gi,ci,fi);return}
  const ev=e.target.closest('[data-ev]');if(ev){e.preventDefault();[evG,evCi]=ev.dataset.ev.split(':').map(Number);evOnly=false;drawEvidence();return}
  const ph=e.target.closest('[data-ph]');if(ph){setFocus(+ph.dataset.ph);return}
  const id=e.target.closest('.id');if(id){search(id.dataset.id);return}
  const dd=e.target.closest('[data-doc]');if(dd){e.preventDefault();showDoc(+dd.dataset.doc);return}
  const g=e.target.closest('[data-go]');if(g){e.preventDefault();go(g.dataset.go,pOf(g));return}
  const el=e.target.closest('td[data-loc],.blk[data-loc]');if(el){const pn=el.closest('.pane');inspect(el.dataset.loc,pn?+pn.dataset.p:focusP)}
});
if(SERVER){$('#pick').hidden=false;$('#mrgopen').hidden=false;$('#open').hidden=true;$('#putan').hidden=false;$('#putds').hidden=false;$('h1').textContent='문서 검토 뷰어';
  $('#drop .local').hidden=true;document.querySelectorAll('#drop .zone').forEach(x=>x.hidden=false)}
refreshDocs();
