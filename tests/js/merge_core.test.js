// 의견서 종합 계산(src/qmo/viewer/ui/merge_core.js) 시험 — node 로 돈다(tests/test_merge_core.py 가 부름). 옛 node(v10) 문법만
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert');
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '../../src/qmo/viewer/ui/merge_core.js'), 'utf8'));
const M = QMO.mrg;
const t = (name, fn) => {
  try { fn(); console.log('ok  ', name); } catch (e) { console.log('FAIL', name, '\n', e.message); process.exitCode = 1; }
};
const eq = assert.deepStrictEqual;
const KIND = { AN: '기본설계서', DS: '상세설계서' };
// 구역 하나 — 제목은 '<n>. <번호> <종류> 검토 의견', 행 둘
const sec = (docno, kind, pair, title, n) => ({
  title: title || ((n || 1) + '. ' + docno + ' ' + (KIND[kind] || '') + ' 검토 의견'), docno: docno, kind: kind, pair: pair,
  rows: [{ no: (n || 1) + '-1', text: docno + ' 첫 줄\n둘째 줄', answer: '', state: '열림', confirm: '' },
         { no: (n || 1) + '-2', text: docno + ' 둘째 행', answer: '답', state: '', confirm: '' }] });
const bundle = (an, ds) => ({ name: an + '.xlsx', reviewee: '', sections: [sec(an, 'AN', an, null, 1), sec(ds, 'DS', an, null, 2)] });
const all = files => files.map(f => (f.sections || []).map(() => true));
const ids = (files, ck) => M.order(files, ck).map(x => files[x.fi].sections[x.si].docno || files[x.fi].sections[x.si].title);

t('order — 짝끼리: 기본설계서 번호순, 바로 뒤에 그 짝 상세설계서', () => {
  const f = [bundle('XYZ-AN-002', 'XYZ-DS-002'), bundle('XYZ-AN-001', 'XYZ-DS-001')];
  eq(ids(f, all(f)), ['XYZ-AN-001', 'XYZ-DS-001', 'XYZ-AN-002', 'XYZ-DS-002']);
});

t('order — 기본설계서를 안 골라도 상세설계서는 그 짝 자리에', () => {
  const f = [bundle('XYZ-AN-002', 'XYZ-DS-002'), bundle('XYZ-AN-001', 'XYZ-DS-001')], ck = all(f);
  ck[1][0] = false;
  eq(ids(f, ck), ['XYZ-DS-001', 'XYZ-AN-002', 'XYZ-DS-002']);
});

t('order — 기본설계서만 든 파일이 먼저 와도 짝에서 떨어지지 않는다', () => {
  const f = [{ name: 'c.xlsx', sections: [sec('XYZ-AN-002', 'AN', 'XYZ-AN-002')] }, bundle('XYZ-AN-002', 'XYZ-DS-002')];
  const ck = M.defaults(f);
  eq(ck, [[true], [false, true]]);
  eq(M.order(f, ck), [{ fi: 0, si: 0 }, { fi: 1, si: 1 }]);
});

t('order — 1:2 짝(기본설계서 하나에 상세설계서 둘)', () => {
  const f = [bundle('XYZ-AN-001', 'XYZ-DS-003'), bundle('XYZ-AN-001', 'XYZ-DS-001')];
  const ck = M.defaults(f);
  eq(ck, [[true, true], [false, true]]);
  eq(ids(f, ck), ['XYZ-AN-001', 'XYZ-DS-001', 'XYZ-DS-003']);
});

t('order — 짝 무리 → 짝 없는 상세설계서 → 그 밖 → 번호 모름(넣은 차례)', () => {
  const f = [{ name: 'a', sections: [sec('', '', '', '1. 수기 둘')] },
             { name: 'b', sections: [sec('XYZ-DS-009', 'DS', '')] },
             { name: 'c', sections: [sec('XYZ-AN-050', '', '', '1. 분석 검토 의견')] },
             { name: 'd', sections: [sec('', 'AN', '', '1. 수기 하나 기본설계서 검토 의견')] },
             bundle('XYZ-AN-001', 'XYZ-DS-001')];
  eq(ids(f, all(f)), ['XYZ-AN-001', 'XYZ-DS-001', 'XYZ-DS-009', 'XYZ-AN-050', '1. 수기 둘', '1. 수기 하나 기본설계서 검토 의견']);
});

t('defaults — 못 읽은 파일은 빈 칸, 같은 파일을 두 번 넣으면 둘째는 모두 꺼짐 · 둘 다 켜면 dups', () => {
  const b = bundle('XYZ-AN-001', 'XYZ-DS-001'), f = [b, { name: 'x.xlsx', error: '아님' }, b];
  const ck = M.defaults(f);
  eq(ck, [[true, true], [], [false, false]]);
  eq(M.dups(f, ck), []);
  eq(M.dups(f, all(f)), ['XYZ-AN-001', 'XYZ-DS-001']);
});

t('defaults·same — 번호가 없으면 앞 번호를 뗀 제목으로', () => {
  const f = [{ name: 'a', sections: [sec('', 'AN', '', '1. 가 기본설계서 검토 의견')] },
             { name: 'b', sections: [sec('', 'AN', '', '3.  가  기본설계서 검토 의견')] }];
  eq(M.defaults(f), [[true], [false]]);
  eq(M.bare('3.  가  기본설계서 검토 의견'), '가 기본설계서 검토 의견');
  eq(M.same(sec('XYZ-AN-001', 'AN', ''), sec('XYZ-AN-001', 'AN', '', '9. 다른 제목')), true);
  eq(M.same(sec('XYZ-AN-001', 'AN', ''), sec('XYZ-AN-002', 'AN', '', '1. XYZ-AN-001 기본설계서 검토 의견')), false);
});

t('renumber — 구역 제목 앞 번호와 순번만 새로, 글·상태·답변은 그대로', () => {
  const a = sec('XYZ-DS-001', 'DS', '', '2. 가 상세설계서 검토 의견', 2), b = sec('', '', '', '수기 의견'), c = sec('XYZ-AN-001', 'AN', 'XYZ-AN-001');
  c.rows = [];
  const out = M.renumber([c, b, a]);
  eq(out.map(s => s.title), ['1. XYZ-AN-001 기본설계서 검토 의견', '2. 수기 의견', '3. 가 상세설계서 검토 의견']);
  eq(out[2].rows.map(r => r.no), ['3-1', '3-2']);
  eq(out[2].rows.map(r => [r.text, r.state, r.answer, r.confirm]), a.rows.map(r => [r.text, r.state, r.answer, r.confirm]));
  eq(a.title, '2. 가 상세설계서 검토 의견');                       // 받은 것은 바꾸지 않는다
  eq(a.rows[0].no, '2-1');
});

t('payload — 고른 구역만 차례대로, 새 번호, 칸 그대로', () => {
  const f = [bundle('XYZ-AN-002', 'XYZ-DS-002'), bundle('XYZ-AN-001', 'XYZ-DS-001')], ck = all(f);
  ck[0][0] = false;
  const p = M.payload(f, ck, '갑', '을');
  eq([p.org, p.reviewee], ['갑', '을']);
  eq(p.sections.map(s => [s.title, s.docno, s.kind, s.pair]),
     [['1. XYZ-AN-001 기본설계서 검토 의견', 'XYZ-AN-001', 'AN', 'XYZ-AN-001'],
      ['2. XYZ-DS-001 상세설계서 검토 의견', 'XYZ-DS-001', 'DS', 'XYZ-AN-001'],
      ['3. XYZ-DS-002 상세설계서 검토 의견', 'XYZ-DS-002', 'DS', 'XYZ-AN-002']]);
  eq(p.sections[2].rows[1], { no: '3-2', text: 'XYZ-DS-002 둘째 행', state: '', answer: '답', confirm: '' });
});

t('fileName — 피검토기관 · 날짜, 파일 이름에 못 쓰는 글자는 뺀다', () => {
  eq(M.fileName('갑 기관', '20261203'), '검토의견서_종합_갑 기관_20261203.xlsx');
  eq(M.fileName('a/b:c*?', '20261203'), '검토의견서_종합_abc_20261203.xlsx');
  eq(M.fileName('', '20261203'), '검토의견서_종합_20261203.xlsx');
  eq(M.fileName(' \\/ ', '20261203'), '검토의견서_종합_20261203.xlsx');
});

// 파일을 고쳐 다시 넣을 때(최종 검토) — 같은 문서는 '켜진' 앞 사본이 있을 때만 끄고, 파일을 빼면 그 파일에만 켜져 있던 문서는 남은 첫 사본을 켠다
t('defaults — 앞 사본이 꺼져 있으면 새로 넣은 파일의 같은 문서는 켠다(이미 있던 파일의 체크는 그대로)', () => {
  const y = bundle('XYZ-AN-001', 'XYZ-DS-003'), x2 = bundle('XYZ-AN-001', 'XYZ-DS-001');
  eq(M.defaults([y, x2], [[false, true]]), [[false, true], [true, true]]);
  eq(M.defaults([y, x2], [[true, true]]), [[true, true], [false, true]]);
});

t('remove — 뺀 파일에만 켜져 있던 문서는 남은 첫 사본을 켜고, 이미 켜진 사본이 있으면 그대로', () => {
  const x = bundle('XYZ-AN-001', 'XYZ-DS-001'), y = bundle('XYZ-AN-001', 'XYZ-DS-003'), x2 = bundle('XYZ-AN-001', 'XYZ-DS-001');
  eq(M.remove([x, y, x2], [[true, true], [false, true], [false, false]], 0), [[true, true], [false, true]]);
  eq(M.remove([x, y, x2], [[true, true], [false, true], [true, false]], 0), [[false, true], [true, true]]);
  eq(M.remove([x, y], [[false, true], [true, true]], 0), [[true, true]]);
});

t('고쳐 다시 넣기 — 빼고 넣든 넣고 빼든 기본설계서가 빠지지 않는다', () => {
  const x = bundle('XYZ-AN-001', 'XYZ-DS-001'), y = bundle('XYZ-AN-001', 'XYZ-DS-003'), x2 = bundle('XYZ-AN-001', 'XYZ-DS-001');
  let f = [x, y], ck = M.defaults(f);
  ck = M.remove(f, ck, 0); f = [y];                                     // X 를 빼고
  f = [y, x2]; ck = M.defaults(f, ck);                                  // 고친 X' 를 넣음
  eq(ids(f, ck), ['XYZ-AN-001', 'XYZ-DS-001', 'XYZ-DS-003']);
  f = [x, y]; ck = M.defaults(f);
  f = [x, y, x2]; ck = M.defaults(f, ck);                               // X' 를 먼저 넣고
  ck = M.remove(f, ck, 0); f = [y, x2];                                 // X 를 뺌
  eq(ids(f, ck), ['XYZ-AN-001', 'XYZ-DS-001', 'XYZ-DS-003']);
});
