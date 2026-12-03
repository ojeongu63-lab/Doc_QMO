// 의견서 종합 화면(12-03) — 서버 화면에서만. 내려받은 검토의견서 엑셀 여러 개를 넣고(api/opinion/read), 구역을 골라 한 권으로 내려받는다(api/opinion/xlsx).
// 계산(차례·번호·같은 문서)은 merge_core.js(QMO.mrg), 여기는 그리기·넣기·내려받기. 넣은 엑셀은 메모리에만 — 브라우저 저장소에 넣지 않는다
let MRG={files:[],checked:[],reviewee:'',org:''};

function mrgOpen(){if(!SERVER)return;$('#mrg').hidden=false;mrgDraw()}
function mrgClose(){$('#mrg').hidden=true}

// 넣기 — 파일마다 읽기 요청 하나. 못 읽은 파일은 까닭과 함께 목록에. 이미 있던 파일의 체크는 그대로, 새 파일 몫만 처음 체크로
async function mrgAdd(list){
  const files=Array.from(list||[]);if(!files.length)return;
  for(const f of files){
    if(!/\.xlsx$/i.test(f.name)){MRG.files.push({name:f.name,error:'엑셀 파일(.xlsx)이 아니에요'});continue}
    note(`${f.name} 읽는 중…`);
    try{
      const r=await fetch('api/opinion/read?name='+encodeURIComponent(f.name),{method:'POST',body:f});
      let j={};try{j=await r.json()}catch(e){}
      if(!r.ok)throw new Error(j.error||('서버 오류 '+r.status));
      MRG.files.push({name:f.name,reviewee:j.reviewee||'',sections:j.sections||[]});
      if(j.org!=null)MRG.org=j.org;
      if(!MRG.reviewee&&j.reviewee)MRG.reviewee=j.reviewee;
    }catch(e){
      const m=String(e.message||e);
      MRG.files.push({name:f.name,error:m.indexOf(f.name+': ')===0?m.slice(f.name.length+2):m});
    }
  }
  MRG.checked=QMO.mrg.defaults(MRG.files,MRG.checked);
  note(`${files.length}개 파일을 넣었어요`);
  mrgDraw();
}
function mrgDrop(fi){MRG.checked=QMO.mrg.remove(MRG.files,MRG.checked,fi);MRG.files.splice(fi,1);mrgDraw()}

const mrgSecs=f=>f.sections||[];
function mrgPicked(){return QMO.mrg.order(MRG.files,MRG.checked).map(p=>MRG.files[p.fi].sections[p.si])}
// 담을 차례·같은 문서·피검토기관 알림
function mrgStatusHtml(){
  const list=mrgPicked(),dups=QMO.mrg.dups(MRG.files,MRG.checked);
  const whos=[...new Set(MRG.files.map(f=>f.reviewee).filter(Boolean))];
  return `<div class="w" id="mrgorder">${list.length?'담을 차례: '+list.map((s,i)=>`${i+1}. ${esc(s.docno||QMO.mrg.bare(s.title))}`).join('  '):''}</div>`
    +`<div class="w opnwarn" id="mrgdup">${dups.length?'같은 문서가 두 번 들어가요: '+esc(dups.join(', ')):''}</div>`
    +`<div class="w opnwarn" id="mrgdiff">${whos.length>1?'파일마다 피검토기관이 달라요: '+esc(whos.join(', ')):''}</div>`;
}
function mrgDraw(){
  const m=$('#mrgm');if(!m)return;
  const any=mrgPicked().length>0;
  let h=`<div class="opnhead"><h3>검토의견서 종합</h3><button id="mrgx">닫기</button></div>`
    +`<div class="bar opnbar"><button id="mrgadd">엑셀 넣기</button>`
    +`<label>피검토기관 <input id="mrgwho" value="${esc(MRG.reviewee)}" placeholder="상대 기관 이름"></label>`
    +`<button id="mrgdl" style="margin-left:auto"${any?'':' disabled'}>종합 엑셀 내려받기</button></div>`;
  if(!MRG.files.length)h+='<p class="w">내려받은 검토의견서 엑셀을 넣으세요 — 여러 개를 골라도, 이 칸에 끌어다 놓아도 돼요</p>';
  const on=[];                                  // 앞의 켜진 구역 — '앞 파일에도 있음'은 켜진 앞 사본이 있을 때만
  MRG.files.forEach((f,fi)=>{
    h+=`<div class="mrgfile"><div class="mrgfh"><b>${esc(f.name)}</b><button class="mrgdel" data-fi="${fi}" title="이 파일을 빼요">×</button></div>`;
    if(f.error)h+=`<div class="opnerr">${esc(f.name)}: ${esc(f.error)}</div>`;
    mrgSecs(f).forEach((s,si)=>{
      const dup=on.some(x=>QMO.mrg.same(x,s));if(MRG.checked[fi]&&MRG.checked[fi][si])on.push(s);
      h+=`<label class="mrgsec"><input type="checkbox" class="mrgck" data-f="${fi}:${si}"${MRG.checked[fi]&&MRG.checked[fi][si]?' checked':''}> `
        +`${esc(s.title)} <span class="w">(${esc(s.docno||'문서 번호 모름 — 넣은 차례로')}) · ${s.rows.length}행${dup?' · 앞 파일에도 있음':''}</span></label>`;
    });
    h+='</div>';
  });
  h+=`<div id="mrgstat">${mrgStatusHtml()}</div>`;
  m.innerHTML=h;
}

async function mrgDownload(){
  if(!mrgPicked().length)return;
  const ymd=QMO.opn.ymd(opnToday());
  try{
    const r=await fetch('api/opinion/xlsx',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(QMO.mrg.payload(MRG.files,MRG.checked,MRG.org,MRG.reviewee))});
    if(!r.ok){let m='서버 오류 '+r.status;try{m=(await r.json()).error||m}catch(e){}throw new Error(m)}
    const a=document.createElement('a');a.href=URL.createObjectURL(await r.blob());
    a.download=QMO.mrg.fileName(MRG.reviewee,ymd);document.body.appendChild(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    note('종합 엑셀을 내려받았어요');
  }catch(e){note('종합 엑셀을 만들지 못했어요: '+(e.message||e),true)}
}

// app.js 의 이벤트에서 부른다 — 처리했으면 true
function mrgClick(e){
  const t=e.target;
  if(t.id==='mrgopen'){mrgOpen();return true}
  if(!t.closest||!t.closest('#mrg'))return false;
  if(t.id==='mrg'||t.id==='mrgx'){mrgClose();return true}
  if(t.id==='mrgadd'){$('#mrgfile').click();return true}
  if(t.id==='mrgdl'){mrgDownload();return true}
  const d=t.closest('.mrgdel');if(d){mrgDrop(+d.dataset.fi);return true}
  return true;
}
function mrgInput(e){
  const t=e.target;if(!t.closest||!t.closest('#mrg'))return false;
  if(t.id==='mrgwho')MRG.reviewee=t.value.trim();
  return true;
}
function mrgChange(e){
  const t=e.target;
  if(t.id==='mrgfile'){const fs=Array.from(t.files||[]);t.value='';mrgAdd(fs);return true}
  if(!t.closest||!t.closest('#mrg'))return false;
  if(t.classList.contains('mrgck')){const [fi,si]=t.dataset.f.split(':').map(Number);if(MRG.checked[fi])MRG.checked[fi][si]=t.checked;mrgDraw()}
  return true;
}
