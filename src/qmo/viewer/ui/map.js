// 왼쪽 문서 지도·목차·위쪽 숫자
// 표지 값: 읽은 값(누르면 그 자리로) + 원문이 다르면 원문
function coverVal(e,key){
  if(!e)return '<span class="w">(표지에서 못 찾음)</span>';
  const v=e[key];
  return `<a href="#" data-go="${esc(e.loc)}">${esc(v||'(읽지 못함)')}</a>${v!==e.text?` <span class="w">'${esc(e.text)}'</span>`:''}`;
}
// 개정이력 값: 읽은 값 + 몇째 행 + 원문이 다르면 원문
function revVal(e){
  if(!e)return '<span class="w">(없음)</span>';
  return `${esc(e.value)} <span class="w">${e.row}행${e.value!==e.text?` '${esc(e.text)}'`:''}</span>`;
}
function drawMap(){
  const m=cur.map;
  if(!m){$('#mapv').innerHTML='<p class="empty">문서 지도가 없어요.</p>';return}
  const f=m.file||{},s=m.summary||{};
  const cv=m.cover||{},rv=m.revision,rt=(m.tables||{}).revision;
  let pair;
  if(!m.target)pair='<span class="w">-</span>';
  else if(m.pair){const pi=DOCS.findIndex(d=>d.map&&d.map.file.name===m.pair.name);
    pair=`<a href="#" data-doc="${pi}">${esc(m.pair.docno||m.pair.name)}</a> ${esc(m.pair.title||'')}<div class="w">${esc(m.pair.how)}</div>`}
  else pair=`<span class="w">${DOCS.length>1?'함께 연 문서 가운데 짝을 찾지 못함':'기본·상세설계서를 함께 열면 짝을 찾아요'}</span>`;
  let h='<h2 class="sec">문서 정보</h2><div class="info">'
    +`<div>종류</div><div><b>${kindName(m)}</b><div class="w">${esc(m.kind_how)}</div></div>`
    +`<div>문서명</div><div>${esc(f.title||'-')} <span class="w">(파일 이름)</span></div>`
    +`<div>짝 문서</div><div>${pair}</div>`
    +`<div>파일 이름</div><div>문서번호 ${esc(f.docno||'(못 읽음)')} · 버전 ${esc(f.version||'(못 읽음)')}</div>`
    +`<div>표지</div><div>문서번호 ${coverVal(cv['문서번호'],'docno')}<br>제정일자 ${coverVal(cv['제정일자'],'date')}<br>개정일자 ${coverVal(cv['개정일자'],'date')}</div>`
    +`<div>개정이력</div><div>${rv?`<a href="#" data-go="${esc(rt.loc)}">${rv.rows}행</a><br>첫 날짜 ${revVal(rv.first_date)}`
      +`<br>마지막 날짜 ${revVal(rv.last_date)}<br>마지막 버전 ${revVal(rv.last_version)}`:'<span class="w">(개정이력 표를 못 찾음)</span>'}</div>`
    +`<div>구성</div><div>장절 ${s.sections||0}개 · 표 ${s.tables||0}개</div></div>`;
  const secs=m.sections||[],ks=Object.values(m.kind_sections||{}),toc=m.toc;
  const depth=secs.reduce((a,x)=>Math.max(a,x.level),0);
  const apps=secs.filter(x=>x.appendix&&!(secs.find(y=>y.number===x.parent)||{}).appendix);
  h+='<h2 class="sec" style="margin-top:14px">장절</h2><div class="info">'
    +`<div>장절</div><div>${secs.length}개 · 깊이 ${depth}단계${apps.length?' · 부록 '+apps.map(x=>`<a href="#" data-go="${esc(x.loc)}">${esc(x.number)}</a>`).join(', '):''}</div>`
    +`<div>목차</div><div>${toc?`<a href="#" data-go="${esc(toc.loc)}">제목 줄 ${toc.entries.length}개</a> · 깊이 ${toc.depth}단계`:'<span class="w">(목차 표를 못 찾음)</span>'}</div>`
    +`<div>종류별 장</div><div>${ks.length?ks.map(k=>`<a href="#" data-go="${esc(k.loc)}">${esc(k.code)}</a> ${esc(k.number)} ${esc(k.name)} · ${k.count}개`
      +`${k.outside.length?` <span class="st no">장 밖 ${k.outside.length}</span>`:''}<div class="w">${esc(k.how)}</div>`).join(''):'<span class="w">-</span>'}</div>`
    +'</div>';
  h+='<h3 class="sub">찾은 표 ('+Object.keys(m.tables).length+')</h3>';
  h+=Object.values(m.tables).map(t=>`<div class="mrow" data-go="${t.loc}"><b>${esc(t.label)}</b> <span class="w">${t.section?esc(t.section)+'장':'첫 장절 앞'} · ${t.rows}행</span>`
    +((t.unknown_cols||[]).length?` <span class="st no" title="설정에 없는 칸 — 읽지 않음. 양식이 바뀌어 읽을 칸을 놓친 것은 아닌지 확인">`
      +`모르는 칸 ${t.unknown_cols.map(x=>"'"+esc(x.header)+"'").join(', ')}</span>`:'')
    +`<div class="w">${esc(t.how)}${(t.skip_cols||[]).length?`<br>읽지 않는 칸(검토에 안 씀): ${t.skip_cols.map(x=>esc(x.header)).join(', ')}`:''}</div></div>`).join('')||'<p class="empty">없음</p>';
  if(m.missing.length){
    h+='<h3 class="sub">못 찾은 표 ('+m.missing.length+')</h3>';
    h+=m.missing.map(x=>`<div class="mrow bad${x.optional?' opt':''}"><b>${esc(x.label)}</b>${x.optional?' <span class="w">(없어도 되는 표)</span>':''}<div class="w">${esc(x.why)}</div></div>`).join('');
  }
  if(m.other_tables.length){
    h+='<h3 class="sub">\'관련 요구사항\' 칸이 있는 그 밖의 표 ('+m.other_tables.length+')</h3>';
    h+=m.other_tables.map(x=>{const rq=new Set();(x.rows||[]).forEach(r=>(r.rq_ids||[]).forEach(i=>rq.add(i)));
      return `<div class="mrow" data-go="${x.loc}"><b>${x.section?esc(x.section)+' ':''}${esc(x.name||'')}</b> <span class="w">${(x.rows||[]).length}행 · 요구사항 ${rq.size}개 인용</span></div>`}).join('');
  }
  const items=Object.values(m.items);
  const st=s.source_states||{};
  h+=`<h3 class="sub">항목 (${items.length})</h3><div class="facts"><span>이 문서가 부여한 항목 ${s.items||0}개 · 항목 표 있음 ${s.items_with_table||0}개`
    +`<br>출처 — ${Object.entries(st).map(([k,v])=>k+' '+v).join(' · ')||'-'}</span></div>`;
  h+=items.map(it=>{
    const src=it.source;
    const stt=!it.table?'<span class="st no">항목 표 없음</span>':!src?'<span class="st no">출처 칸 없음</span>'
      :src.state==='있음'?`<span class="st ok">출처 ${esc(src.rq_ids.join(', ')||'(ID 없는 글)')}</span>`:`<span class="st no">출처 ${esc(src.state)}</span>`;
    return `<div class="mrow" data-go="${it.section_loc}"><b>${esc(it.id)}</b>${it.dup?' <span class="st no">장절 중복</span>':''}<div>${esc(it.name)}</div>`
      +`<div class="w">${esc(it.number)}장 · ${esc(it.what)}${it.parent?` · 위 '${esc(it.parent)} ${esc(it.parent_name||'')}'`:''} ${stt}`
      +((it.extra_rows||[]).length?` <a href="#" class="st" data-go="${esc(it.extra_rows[0].loc)}" title="항목 표에서 '칸 이름 | 값'으로 읽지 못해 줄 그대로 보관한 줄 — 누르면 첫 줄로">`
        +`칸으로 못 읽은 줄 ${it.extra_rows.length}</a>`:'')
      +'</div></div>'}).join('')||'<p class="empty">없음 — 장절 제목에서 식별자를 찾지 못했어요.</p>';
  const ut=m.unknown_tables||[];
  h+=`<h3 class="sub">이외 표 (${ut.length})</h3><div class="facts"><span>읽기는 했지만 역할을 붙이지 못한 표예요. 눌러서 무슨 표인지 직접 확인해 보세요.</span></div>`;
  h+=ut.map(t=>{
    const hd=t.picture_only?'<span class="st">그림만 든 표</span>':(t.header.some(x=>x)?'머리글: '+t.header.map(x=>esc(x||'(빈칸)')).join(' · '):'<span class="w">(첫 행 빈칸)</span>');
    return `<div class="mrow" data-go="${esc(t.loc)}"><b>${t.section?esc(t.section)+' '+esc(t.section_name):'첫 장절 앞'}</b> <span class="w">${t.rows}×${t.cols}</span>`
      +`<div class="w">${hd}</div></div>`}).join('')||'<p class="empty">없음 — 모든 표에 역할을 붙였어요.</p>';
  $('#mapv').innerHTML=h;
}
// 왼쪽 목차·문서 지도·위쪽 숫자 — cur(왼쪽이 보는 문서) 기준
function drawSide(){
  const hs=cur.blocks.filter(b=>b.type==='heading');
  const sl={};((cur.map||{}).sections||[]).forEach(x=>{sl[x.loc]=x});
  const tag=b=>{const x=sl[b.loc]||{};
    return (x.group?` <span class="st ok">${esc(x.group)}</span>`:'')
      +(x.appendix&&!(sl[b.loc]&&((cur.map.sections.find(y=>y.number===x.parent)||{}).appendix))?' <span class="st">부록</span>':'')};
  const who=PANES.length>1?`<div class="facts"><span>${esc(roleOf(cur))} ${esc(cur.name)} — 가운데 칸 머리를 누르면 바뀌어요</span></div>`:'';
  $('#toc').innerHTML=who+'<h2 class="sec">본문 장절 (개요 단계로 읽은 제목)</h2>'
    +hs.map(b=>`<a href="#" data-go="${b.loc}" style="padding-left:${6+(b.level-1)*12}px" title="${esc(b.text)}"><span class="n">${b.number}</span>${esc(b.text)}${tag(b)}</a>`).join('');
  drawMap();
  if(who)$('#mapv').insertAdjacentHTML('afterbegin',who);
  const n={heading:0,paragraph:0,table:0,image:0};
  (function w(bs){for(const b of bs){n[b.type]++;if(b.type==='table')b.cells.forEach(c=>w(c.children))}})(cur.blocks);
  const lc=Object.keys((cur.map||{}).labels||{}).length;
  $('#stats').textContent=`${paneName(focusP)}제목 ${n.heading} · 표 ${n.table} · 그림 ${n.image} · 본문 ${n.paragraph} · 이름표 붙은 자리 ${lc}`;
}
