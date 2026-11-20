// 가운데 문서 — 블록 그리기, 자리 찾기, 선택한 요소, 검색, 칸 머리, 다시 그리기
function renderBlocks(bs,sect){
  let h='';
  for(const b of bs){
    const item=labs(b.loc).some(l=>l.cat==='item')?' m-item':'';
    if(b.type==='heading'){sect=b.number+' '+b.text;
      index.push({loc:b.loc,text:b.text,where:'제목',sect,p:rp});
      h+=`<div class="blk${item}" data-loc="${b.loc}" id="b${rp}-${b.loc}"><span class="tag heading">heading L${b.level}</span>`
        +`<span class="hd l${b.level}"><span class="n">${b.number}</span>${ctext(b)}</span>${badges(b.loc)}</div>`}
    else if(b.type==='paragraph'){
      index.push({loc:b.loc,text:b.text,where:'본문',sect,p:rp});
      h+=`<div class="blk" data-loc="${b.loc}" id="b${rp}-${b.loc}"><span class="tag paragraph">paragraph</span><span class="para">${ctext(b)}</span>${badges(b.loc)}</div>`}
    else if(b.type==='image'){
      h+=`<div class="blk" data-loc="${b.loc}" id="b${rp}-${b.loc}"><span class="tag image">image</span><span class="img">그림: ${esc(b.ref||'?')}</span></div>`}
    else if(b.type==='table'){
      const labsT=b.cells.filter(isLab);
      const kind=!labsT.length?'일반표':(labsT.every(c=>c.r===0)?'목록표':'키-값표');
      let rows='';
      for(let r=0;r<b.rows;r++){
        rows+='<tr>';
        b.cells.forEach((c,k)=>{if(c.r!==r)return;
          const loc=`${b.loc}/r${c.r}c${c.c}`;
          index.push({loc,text:c.text,where:'표 칸',sect,label:labelOf(b,c),p:rp});
          rows+=`<td class="${isLab(c)?'lab':''}${cellClass(loc)}" data-loc="${loc}" data-cell="${k}" id="b${rp}-${loc}" rowspan="${c.rs}" colspan="${c.cs}">`
            +`<span class="rc">${c.r},${c.c}</span>${ctext(c)}${c.children.length?renderBlocks(c.children,sect):''}</td>`});
        rows+='</tr>'}
      h+=`<div class="blk${item}" data-loc="${b.loc}" id="b${rp}-${b.loc}"><span class="tag table">table ${b.rows}×${b.cols} · ${kind}</span>${badges(b.loc)}<table class="t">${rows}</table></div>`}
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
function inspect(loc,p=focusP){
  if(!PANES[p])return;
  setFocus(p);
  const r=find(loc,cur.blocks);if(!r)return;
  document.querySelectorAll('.sel').forEach(e=>e.classList.remove('sel'));
  const el=E(p,loc);if(el)el.classList.add('sel');
  const {b,c}=r;let o;
  if(c){o={'종류':isLab(c)?'표 칸 (라벨)':'표 칸 (값)','위치':loc,'행, 열':`${c.r}, ${c.c}`,'병합':`세로 ${c.rs} × 가로 ${c.cs}`,
    '배경색':c.bg||'없음','굵게':c.bold?'예':'아니오','이 칸의 라벨':isLab(c)?'(이 칸이 라벨)':(labelOf(b,c)||'(없음)'),'내용':c.text||'(빈 칸)'}}
  else if(b.type==='heading'){o={'종류':'제목','위치':b.loc,'수준':b.level,'계산된 번호':b.number,'한글 스타일':b.style,'글자 크기':b.size+'pt','내용':b.text}}
  else if(b.type==='paragraph'){o={'종류':'본문 문단','위치':b.loc,'한글 스타일':b.style,'굵게':b.bold?'예':'아니오','글자 크기':b.size+'pt','내용':b.text}}
  else if(b.type==='table'){o={'종류':'표','위치':b.loc,'크기':`${b.rows}행 × ${b.cols}열`,'칸 수':b.cells.length,'병합된 칸':b.cells.filter(x=>x.rs>1||x.cs>1).length,'라벨 칸':b.cells.filter(isLab).length}}
  else{o={'종류':'그림','위치':b.loc,'파일 참조':b.ref}}
  if(PANES.length>1)o=Object.assign({'문서':cur.name},o);
  let m=mapLines(loc);
  if(c){const tl=mapLines(b.loc);   // 칸이면 '이 칸' 과 '이 칸이 든 표' 를 나눠 보인다 — 칸 자신의 이름표가 없으면 없다고 먼저 말한다
    if(tl)m=`<h3 class="sub">이 칸</h3>`+(m||'<p class="empty">이 칸: 이름표 없음 — 문서 지도가 이 칸에는 뜻을 붙이지 않았어요.</p>')+`<h3 class="sub">이 칸이 든 표</h3>`+tl}
  $('#insp').innerHTML='<h3 class="sub" style="margin-top:0">파서가 읽은 것</h3>'+kv(o)+'<h3 class="sub">문서 지도가 붙인 이름표</h3>'+(m||'<p class="empty">이름표 없음 — 문서 지도가 이 요소에는 뜻을 붙이지 않았어요.</p>');
}
function search(q){
  if(!cur)return;
  query=q.trim();$('#q').value=query;draw(false);
  if(!query){$('#res').innerHTML='<p class="empty">식별자를 누르거나 검색하면 등장 위치가 나와요.</p>';$('#rh').textContent='검색 결과';return}
  const hits=index.filter(x=>x.text.includes(query));
  $('#rh').textContent=`검색 결과 ${hits.length}곳`;
  $('#res').innerHTML=hits.slice(0,200).map(x=>`<div class="res" data-go="${x.loc}" data-p="${x.p}"><div>${paneName(x.p)}${esc(x.sect.slice(0,40))}</div>`
    +`<div class="w">${x.where}${x.label?` · 라벨 “${esc(x.label.replace(/\s+/g,' ').slice(0,18))}”`:''} · ${x.loc}</div></div>`).join('')||'<p class="empty">찾지 못했어요.</p>';
}
function go(loc,p=focusP){const el=E(p,loc);if(el){el.scrollIntoView({block:'center'});inspect(loc,p)}}
// 문서 칸 머리 — 어느 문서를 보는지. 두 칸이면 누른 칸을 왼쪽 문서 지도·목차가 본다
function paneHead(x,p){
  const m=x.d.map||{},f=m.file||{};
  return `<div class="ph" data-ph="${p}"><b>${esc(roleOf(x.d))}</b><span>${esc(f.docno||x.d.name)} ${esc(f.title||'')}</span>`
    +(PANES.length>1?`<span class="w">${p===focusP?'· 왼쪽 문서 지도·목차가 보는 문서':'· 누르면 왼쪽 문서 지도·목차가 이 문서로'}</span>`:'')+'</div>';
}
function draw(top=true){
  if(!PANES.length)return;
  index=[];
  const keep=PANES.map((_,p)=>{const e=$('#pb'+p);return e?e.scrollTop:0});
  const two=PANES.length>1;let h='';
  PANES.forEach((x,p)=>{rp=p;rdoc=x.d;h+=`<div class="pane${two&&p===focusP?' focus':''}" id="pb${p}" data-p="${p}">${paneHead(x,p)}${renderBlocks(x.d.blocks,'(앞부분)')}</div>`});
  rp=0;rdoc=null;
  $('#main').className=two?'two':'';$('#main').innerHTML=h;
  PANES.forEach((_,p)=>{$('#pb'+p).scrollTop=top?0:keep[p]});
  applyHits();
}
// 왼쪽 문서 지도·목차·숫자가 볼 칸을 바꾼다
function setFocus(p){
  if(p===focusP&&cur===PANES[p].d)return;
  focusP=p;cur=PANES[p].d;
  document.querySelectorAll('.pane').forEach(e=>{const q=+e.dataset.p;e.classList.toggle('focus',PANES.length>1&&q===focusP);
    const ph=e.querySelector('.ph');if(ph)ph.outerHTML=paneHead(PANES[q],q)});
  drawSide();
}
