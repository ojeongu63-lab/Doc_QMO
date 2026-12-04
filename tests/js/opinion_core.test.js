// 의견서 화면 계산(src/qmo/viewer/ui/opinion_core.js) 시험 — node 로 돈다(tests/test_opinion_core.py 가 부름). 옛 node(v10) 문법만
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert');
['select_core.js', 'opinion_core.js'].forEach(f => vm.runInThisContext(fs.readFileSync(path.join(__dirname, '../../src/qmo/viewer/ui', f), 'utf8')));
const S = QMO.sel, O = QMO.opn;
const t = (name, fn) => {
  try { fn(); console.log('ok  ', name); } catch (e) { console.log('FAIL', name, '\n', e.message); process.exitCode = 1; }
};
const eq = assert.deepStrictEqual;
const NOW = '2026-11-20T09:00:00.000Z';

const doc = (docno, kind) => ({
  name: docno + '_가짜_v1.0', path: '샘플/' + docno + '.hwpx',
  map: { kind: kind, file: { name: docno + '_가짜_v1.0.hwpx', docno: docno, title: '가짜' } }, checks: [
    { id: '상세-04', name: '출처 기입 양식', verdict: '부적합', findings: [
      { title: '3.2 목록', message: '출처 다름', places: [{ loc: 's0/p4', bad: true, where: 'A' }] },
      { title: '3.3 목록', message: '출처 빔', places: [{ loc: 's0/p9', bad: true }] },
      { title: '3.4 목록', message: '출처 꼴', places: [{ loc: 's0/p11', bad: true }] }] },
    { id: '공통-14', name: '오탈자', verdict: '확인 필요', findings: [
      { title: '1 개요', message: "'데이타' → '데이터'", candidate: true, fix: { before: '데이타', after: '데이터' },
        places: [{ loc: 's0/p1', bad: true }] }] }] });

t('request — O·자체수정만, 문서 열쇠를 앞에 붙인 열쇠, 넣지 않은 것 수', () => {
  const an = doc('ABC-AN-100', 'AN'), ds = doc('ABC-DS-100', 'DS');
  const recs = { 'ABC-AN-100': { decisions: {} }, 'ABC-DS-100': { decisions: {} } };
  const its = S.items(ds), r = recs['ABC-DS-100'];
  S.choose(r, its[0], '검토사항O', NOW); S.setText(r, its[0].key, 'note', '메모', NOW);
  S.choose(r, its[1], '검토사항X', NOW);
  S.choose(r, its[3], '자체수정', NOW);
  r.decisions['상세-04|없는|지적'] = { choice: '검토사항O', check: '상세-04' };       // 사라진 지적
  const q = O.request([an, ds], dk => recs[dk]);
  eq(q.docs.map(d => [d.docno, d.kind, d.file, d.path, d.title]),
     [['ABC-AN-100', 'AN', 'ABC-AN-100_가짜_v1.0.hwpx', '샘플/ABC-AN-100.hwpx', '가짜'], ['ABC-DS-100', 'DS', 'ABC-DS-100_가짜_v1.0.hwpx', '샘플/ABC-DS-100.hwpx', '가짜']]);
  eq(q.items.map(x => [x.doc, x.check, x.check_name, x.choice]), [[1, '상세-04', '출처 기입 양식', '검토사항O'], [1, '공통-14', '오탈자', '자체수정']]);
  eq(q.items[0].key, 'ABC-DS-100#' + its[0].key);
  eq([q.items[0].sel_key, q.items[0].ci, q.items[0].fi, q.items[0].note, q.items[0].places[0].where], [its[0].key, 0, 0, '메모', 'A']);
  eq(q.items[1].fixes, [{ loc: 's0/p1', doc: null, before: '데이타', after: '데이터' }]);   // 자체수정은 고칠 자리마다
  r.decisions[its[3].key] = { choice: '자체수정', before: '앞', after: '뒤', loc: 's0/p1', check: '공통-14' };     // 예전 꼴 결정
  eq(O.request([an, ds], dk => recs[dk]).items[1].fixes, [{ loc: 's0/p1', doc: null, before: '앞', after: '뒤' }]);
  eq(q.skipped, { none: 5, X: 1, gone: 1, waiting: 0, into: 0, loose: 0 });                            // 안 고름: AN 4 + DS 1
});

t('request — 포함은 items 에서 빠지고 folds 로, skipped 에 포함·대표 없는 포함', () => {
  // 문서 하나: 공통-06 지적 1개(검토사항O), 상세-04 지적 1개(포함 → 공통-06), 추적-03 지적 1개(포함 → 없는 체크 '공통-99')
  const d = { name: 'ABC-DS-100_가짜', path: '샘플/ABC-DS-100.hwpx',
    map: { kind: 'DS', file: { name: 'ABC-DS-100_가짜.hwpx', docno: 'ABC-DS-100', title: '가짜' } }, checks: [
      { id: '공통-06', name: 'TBD·미작성', verdict: '부적합', findings: [{ title: '3 목록', message: 'TBD', places: [{ loc: 's0/p2', bad: true }] }] },
      { id: '상세-04', name: '출처 기입 양식', verdict: '부적합', findings: [{ title: '3.2 목록', message: '출처 빔', places: [{ loc: 's0/p4', bad: true }] }] },
      { id: '추적-03', name: '역방향 출처 존재', verdict: '부적합', findings: [{ title: '4 추적', message: '없음', places: [{ loc: 's0/p6', bad: true }] }] }] };
  const rec = { decisions: {} }, its = S.items(d);
  S.choose(rec, its.find(x => x.check === '공통-06'), '검토사항O', NOW);
  S.choose(rec, its.find(x => x.check === '상세-04'), '포함', NOW, { doc: 'ABC-DS-100', check: '공통-06' });
  S.choose(rec, its.find(x => x.check === '추적-03'), '포함', NOW, { doc: 'ABC-DS-100', check: '공통-99' });
  const q = O.request([d], () => rec);
  eq(q.items.map(x => x.check), ['공통-06']);
  eq(q.folds, [{ doc: 0, check: '상세-04', check_name: '출처 기입 양식', into_doc: 0, into_check: '공통-06' }]);   // 대표 없는 포함(추적-03)은 folds 에 안 싣는다
  eq([q.skipped.into, q.skipped.loose], [2, 1]);
});

t('request — 같은 자리의 대표 지적이 검토사항X 면 대표 없는 포함: folds 에 안 싣고(함께 검출 문장이 거짓이 되지 않게) 넣지 않은 것으로 센다', () => {
  // 상세-04 #0 은 4.2 칸(s0/p4), 그 칸을 가리킨 공통-06 지적은 #1. #0 은 다른 칸(s0/p2)
  const FILE = 'ABC-DS-100_가짜.hwpx';
  const d = { name: 'ABC-DS-100_가짜', path: '샘플/ABC-DS-100.hwpx',
    map: { kind: 'DS', file: { name: FILE, docno: 'ABC-DS-100', title: '가짜' } }, checks: [
      { id: '공통-06', name: 'TBD·미작성', verdict: '부적합', findings: [
        { title: '4.1 목록', message: 'TBD', places: [{ loc: 's0/p2', bad: true }] },
        { title: '4.2 목록', message: 'TBD', places: [{ loc: 's0/p4', bad: true }] }] },
      { id: '상세-04', name: '출처 기입 양식', verdict: '부적합', findings: [
        { title: '4.2 출처', message: '출처 빔', places: [{ loc: 's0/p4', bad: true }],
          overlap: { total: 1, into: { doc: FILE, check: '공통-06' }, near: [{ doc: FILE, check: '공통-06', fi: 1, shared: 1 }], more: 0,
                     same: [{ doc: FILE, check: '공통-06', fis: [1] }] } }] }] };
  const rec = { decisions: {} }, its = S.items(d), at = (c, fi) => its.find(x => x.check === c && x.fi === fi);
  S.choose(rec, at('상세-04', 0), '포함', NOW, { doc: 'ABC-DS-100', check: '공통-06' });
  S.choose(rec, at('공통-06', 0), '검토사항O', NOW);
  S.choose(rec, at('공통-06', 1), '검토사항X', NOW);
  const q = O.request([d], () => rec);
  eq([q.items.map(x => x.title), q.folds, q.skipped.into, q.skipped.loose], [['4.1 목록'], [], 1, 1]);
  S.choose(rec, at('공통-06', 1), '검토사항O', NOW);
  const q2 = O.request([d], () => rec);
  eq([q2.folds, q2.skipped.into, q2.skipped.loose], [[{ doc: 0, check: '상세-04', check_name: '출처 기입 양식', into_doc: 0, into_check: '공통-06' }], 1, 0]);
});

t('body — 함께 검출 문장은 지적 줄 뒤, 요청 앞', () => {
  eq(O.body({ head: '머리', lines: [{ text: '- 줄' }], together: '같은 자리에서 …', request: '요청' }), '머리\n- 줄\n같은 자리에서 …\n요청');
  eq(O.body({ head: '머리', lines: [{ text: '- 줄' }], together: '', request: '요청' }), '머리\n- 줄\n요청');
});

const edit = (r, t) => { r.edited = t; r.dirty = true; };
const line = (key, x) => Object.assign({ key: key, note: '', text: '- 틀 ' + key, template: '- 틀 ' + key, source: 'template', reason: '', looked: [] }, x || {});
const secs = () => [
  { title: '1. 가 기본설계서 검토 의견', docno: 'A', kind: 'AN', rows: [{ key: 'A|none|', no: '1-1', kind: 'none', head: '검토 결과 별도 의견 없습니다.', request: '', state: '닫힘', lines: [], findings: [] }] },
  { title: '2. 가 상세설계서 검토 의견', docno: 'D', kind: 'DS', rows: [
    { key: 'D|minor|', no: '2-1', kind: 'minor', head: '안내', request: '', state: '열림', lines: [line('m1')], findings: [] },
    { key: 'D|opinion|상세-04', no: '2-2', kind: 'opinion', check: '상세-04', head: '머리', request: '요청', state: '열림',
      lines: [line('k1'), line('k2', { note: '메모' })], findings: [{ doc: 1, key: 'k1' }, { doc: 1, key: 'k2' }] }] }];

t('body·compose — 날짜·기관 첫 줄, 고친 글 우선, 기관 없으면 자리표', () => {
  const r = secs()[1].rows[1];
  eq(O.body(r), '머리\n- 틀 k1\n- 틀 k2\n요청');
  eq(O.compose(r, '20261120', ''), '(20261120, {{검토기관명}})\n머리\n- 틀 k1\n- 틀 k2\n요청');
  r.edited = '고친 글';
  eq(O.compose(r, '20261120', '검토기관A'), '(20261120, 검토기관A)\n고친 글');
  eq(O.body(secs()[0].rows[0]), '검토 결과 별도 의견 없습니다.');
  eq(O.ymd('2026-11-20'), '20261120');
});

t('facts — 검토 의견 행의 줄마다 item + 틀 줄 + 머리, 한 행만도', () => {
  const items = [{ key: 'k1', check: '상세-04' }, { key: 'k2', check: '상세-04' }, { key: 'm1', check: '공통-14' }];
  eq(O.facts(secs(), items).map(f => [f.key, f.template, f.head]), [['k1', '- 틀 k1', '머리'], ['k2', '- 틀 k2', '머리']]);
  eq(O.facts(secs(), items, 'D|opinion|상세-04').length, 2);
  eq(O.facts(secs(), items, 'D|minor|').length, 0);
});

t('apply — 줄을 바꾸고, 고친 행의 글은 그대로', () => {
  const s = secs(); s[1].rows[1].edited = '내가 고침';
  eq(O.apply(s, { k1: line('k1', { text: '- 에이전트', source: 'agent', looked: ['찾기'] }), zz: line('zz') }), 1);
  eq([s[1].rows[1].lines[0].text, s[1].rows[1].lines[0].source, s[1].rows[1].lines[0].template, s[1].rows[1].edited],
     ['- 에이전트', 'agent', '- 틀 k1', '내가 고침']);
});

t('remember·merge — 에이전트 줄은 메모가 같을 때만, 고친 글은 줄 묶음이 같을 때만(아니면 전에 고친 글)', () => {
  const s = secs(); O.apply(s, { k1: line('k1', { text: '- 에이전트', source: 'agent' }), k2: line('k2', { note: '메모', reason: '대조: X', looked: ['낱말'] }) });
  edit(s[1].rows[1], '고침');
  const store = O.remember({ docs: {} }, s);
  const a = O.merge(secs(), store);
  eq([a[1].rows[1].lines[0].text, a[1].rows[1].lines[1].reason, a[1].rows[1].lines[1].text, a[1].rows[1].edited, a[1].rows[1].prev],
     ['- 에이전트', '대조: X', '- 틀 k2', '고침', null]);
  const b = secs(); b[1].rows[1].lines[0].note = '새 메모';                           // 메모가 바뀌면 에이전트 줄은 버림
  eq(O.merge(b, store)[1].rows[1].lines[0].text, '- 틀 k1');
  const c = secs(); c[1].rows[1].lines.pop();                                      // 줄 묶음이 바뀌면 전에 고친 글로
  const m = O.merge(c, store)[1].rows[1];
  eq([m.edited, m.prev], [null, '고침']);
  const again = O.merge(secs(), O.remember(store, O.merge(c, store)));             // 전에 고친 글은 저장해도 남는다
  eq(again[1].rows[1].edited, '고침');
});

t('merge — 고친 행도 together 가 바뀌면 옛 글을 쓰지 않는다(같으면 그대로, 옛 꼴 기록은 빈 글로 본다)', () => {
  const withT = (txt) => { const s = secs(); s[1].rows[1].together = txt; return s; };
  const store = O.remember({ docs: {} }, withT('같은 자리에서 A'));
  const e = O.merge(withT('같은 자리에서 A'), store); edit(e[1].rows[1], '고친 글'); O.remember(store, e);
  const same1 = O.merge(withT('같은 자리에서 A'), store)[1].rows[1];
  eq([same1.edited, same1.prev], ['고친 글', null]);
  const diff = O.merge(withT('같은 자리에서 A·B'), store)[1].rows[1];
  eq([diff.edited, diff.prev], [null, '고친 글']);
  const gone = O.merge(withT(''), store)[1].rows[1];
  eq([gone.edited, gone.prev], [null, '고친 글']);
  const old = { docs: { D: { rows: { 'D|opinion|상세-04': { keys: ['k1', 'k2'], lines: {}, edited: '옛 글' } } } } };   // together 없이 저장된 기록
  eq(O.merge(withT(''), old)[1].rows[1].edited, '옛 글');
  eq(O.merge(withT('같은 자리에서 A'), old)[1].rows[1].prev, '옛 글');
});

t('merge_saved — 사라졌다 돌아온 행의 고친 글이 다시 보임', () => {
  const s = secs(); edit(s[1].rows[1], '고침');
  const store = O.remember({ docs: {} }, s);
  const gone = secs(); gone[1].rows.pop();
  O.remember(store, O.merge(gone, store));                                         // 그 행이 없는 화면을 저장해도
  eq(O.merge(secs(), store)[1].rows[1].edited, '고침');
});

t('tally — 검토 의견 행의 줄만', () => {
  const s = secs(); O.apply(s, { k1: line('k1', { source: 'agent' }), k2: line('k2', { reason: '대조: X' }) });
  s[1].rows[1].edited = '고침';
  eq(O.tally(s), { agent: 1, failed: 1, template: 1, edited: 1 });
});

t('payload·fileName — 엑셀 요청과 파일 이름', () => {
  const s = secs(); s[1].rows[1].edited = '고침';
  const p = O.payload(s, '20261120', '검토기관A', '피검');
  eq([p.org, p.reviewee, p.sections.length, p.sections[1].title], ['검토기관A', '피검', 2, '2. 가 상세설계서 검토 의견']);
  eq(p.sections[1].rows.map(r => [r.no, r.text, r.state]),
     [['2-1', '(20261120, 검토기관A)\n안내\n- 틀 m1', '열림'], ['2-2', '(20261120, 검토기관A)\n고침', '열림']]);
  eq(O.fileName(s, '20261120'), '검토의견서_A_D_20261120.xlsx');
  eq(O.fileName([s[1]], '20261120'), '검토의견서_D_20261120.xlsx');
});

t('payload — 구역마다 docno·kind·pair(기본설계서는 자기 번호, 상세설계서는 묶음의 기본설계서 번호)', () => {
  const an = { title: '1. 가 기본설계서 검토 의견', docno: 'XYZ-AN-001', kind: 'AN', rows: [] };
  const ds = { title: '2. 가 상세설계서 검토 의견', docno: 'XYZ-DS-001', kind: 'DS', rows: [] };
  const other = { title: '1. 나 검토 의견', docno: '나_v1.0', kind: null, rows: [] };
  const pick = p => p.sections.map(s => [s.docno, s.kind, s.pair]);
  eq(pick(O.payload([an, ds], '20261203', '', '')), [['XYZ-AN-001', 'AN', 'XYZ-AN-001'], ['XYZ-DS-001', 'DS', 'XYZ-AN-001']]);
  eq(pick(O.payload([ds], '20261203', '', '')), [['XYZ-DS-001', 'DS', '']]);
  eq(pick(O.payload([other], '20261203', '', '')), [['나_v1.0', '', '']]);
});

t('merge — 틀 줄이 바뀌었으면(문서 판이 바뀜) 전에 받은 에이전트 줄을 되살리지 않는다', () => {
  const s = secs(); O.apply(s, { k1: line('k1', { text: '- ‘4.2 옛 장절’ 에이전트', source: 'agent' }) });
  const store = O.remember({ docs: {} }, s);
  const b = secs(); b[1].rows[1].lines[0].template = b[1].rows[1].lines[0].text = '- ‘4.3 새 장절’ 틀';
  const ln = O.merge(b, store)[1].rows[1].lines[0];
  eq([ln.text, ln.source], ['- ‘4.3 새 장절’ 틀', 'template']);
  eq(O.merge(secs(), store)[1].rows[1].lines[0].text, '- ‘4.2 옛 장절’ 에이전트');      // 같은 판이면 그대로
});

t('remember — 이 화면에서 고치지 않은 행은 저장된 고친 글을 지우지 않는다(다른 묶음·탭에서 고친 글)', () => {
  const store = { docs: {} };
  const A = O.merge(secs(), store);                                                 // A 를 먼저 열어 둠(고친 글 없음)
  const B = O.merge(secs(), store); edit(B[1].rows[1], 'B 에서 고친 글'); O.remember(store, B);
  O.apply(A, { k1: line('k1', { text: '- 에이전트', source: 'agent' }) }); O.remember(store, A);   // A 의 에이전트 일이 저장
  const now = O.merge(secs(), store)[1].rows[1];
  eq([now.edited, now.lines[0].text], ['B 에서 고친 글', '- 에이전트']);
  A[1].rows[1].reset = true; A[1].rows[1].edited = null; O.remember(store, A);       // '되돌리기'는 지운다
  eq(O.merge(secs(), store)[1].rows[1].edited, null);
  edit(A[1].rows[1], 'A 에서 고침'); O.remember(store, A);
  eq(O.merge(secs(), store)[1].rows[1].edited, 'A 에서 고침');
});

// ---------------------------------------------------------------- 요약 행 (11-25) — 서버가 행에 targets('(대상) …')를 싣는다
t('body — 요약 행은 (예) 줄 + 대상 줄, 보통 행은 그대로(targets 칸이 없는 옛 서버의 행도)', () => {
  const r = { head: '머리 4건', lines: [{ text: '- 첫 지적 문장' }], targets: '(대상) A-001 ~ 004', together: '함께', request: '요청' };
  eq(O.body(r), '머리 4건 요청\n(예) 첫 지적 문장\n(대상) A-001 ~ 004\n함께');          // 문제 + 요청이 한 문단, 그 아래 예시·대상
  eq(O.body({ head: '머리', lines: [{ text: '- 가' }, { text: '- 나' }], targets: '', together: '', request: '요청' }), '머리\n- 가\n- 나\n요청');
  eq(O.body({ head: '머리', lines: [{ text: '- 가' }], together: '', request: '요청' }), '머리\n- 가\n요청');
  eq(O.body({ head: '머리', lines: [{ text: '줄표 없이 쓴 줄' }], targets: '(대상) X', request: '' }), '머리\n(예) 줄표 없이 쓴 줄\n(대상) X');
});

t('body — 예시가 여러 줄인 요약 행(12-04: 제목이 대상인 종류)은 줄마다 (예), 그 아래 (그 밖 n건) 줄', () => {
  const r = { head: '머리 5건', lines: [{ text: '- 가 — 1' }, { text: '- 나 — 2' }, { text: '- 다 — 3' }],
              targets: '(그 밖 2건) 라, 마', together: '', request: '요청' };
  eq(O.body(r), '머리 5건 요청\n(예) 가 — 1\n(예) 나 — 2\n(예) 다 — 3\n(그 밖 2건) 라, 마');
});

t('merge — 대상 목록이 바뀌면 고친 글을 잇지 않는다(예시 줄이 같아도). 같으면 그대로, 옛 기록은 빈 글로 본다', () => {
  const withG = (txt) => { const s = secs(); s[1].rows[1].targets = txt; return s; };
  const store = O.remember({ docs: {} }, withG('(대상) A-001 ~ 004'));
  const e = O.merge(withG('(대상) A-001 ~ 004'), store); edit(e[1].rows[1], '고친 글'); O.remember(store, e);
  const same1 = O.merge(withG('(대상) A-001 ~ 004'), store)[1].rows[1];
  eq([same1.edited, same1.prev], ['고친 글', null]);
  const diff = O.merge(withG('(대상) A-001 ~ 005'), store)[1].rows[1];
  eq([diff.edited, diff.prev], [null, '고친 글']);
  const old = { docs: { D: { rows: { 'D|opinion|상세-04': { keys: ['k1', 'k2'], lines: {}, edited: '옛 글' } } } } };   // targets 없이 저장된 기록
  eq(O.merge(withG(''), old)[1].rows[1].edited, '옛 글');
  eq(O.merge(withG('(대상) A-001'), old)[1].rows[1].prev, '옛 글');
});

t('remember — 고치지 않은 행은 저장된 대상 목록을 그대로 둔다(전에 고친 글과 짝이 맞게)', () => {
  const withG = (txt) => { const s = secs(); s[1].rows[1].targets = txt; return s; };
  const store = O.remember({ docs: {} }, withG('(대상) 가'));
  const e = O.merge(withG('(대상) 가'), store); edit(e[1].rows[1], '고친 글'); O.remember(store, e);
  O.remember(store, O.merge(withG('(대상) 가, 나'), store));                 // 선별이 바뀐 화면을 열기만 함(고치지 않음)
  const back = O.merge(withG('(대상) 가'), store)[1].rows[1];
  eq([back.edited, back.prev], ['고친 글', null]);
  const now = O.merge(withG('(대상) 가, 나'), store)[1].rows[1];
  eq([now.edited, now.prev], [null, '고친 글']);
});

// ---------------------------------------------------------------- 독립 검토 I2·I3 — 고친 글이 틀리게 이어지지도, 말없이 사라지지도 않게
const splitRows = () => {            // 상세-04 한 행이 문제 종류 두 행으로 나뉜 모습
  const s = secs(), r = s[1].rows[1];
  s[1].rows.splice(1, 1, Object.assign({}, r, { key: 'D|opinion|상세-04|갑', lines: [r.lines[0]] }),
                         Object.assign({}, r, { key: 'D|opinion|상세-04|을', lines: [r.lines[1]] }));
  return s;
};

t('merge — 행 열쇠가 바뀌어 짝을 잃은 고친 글은 같은 체크 첫 행의 전에 고친 글로 보인다(나뉠 때도, 다시 합쳐질 때도)', () => {
  const store = O.remember({ docs: {} }, secs());
  const e = O.merge(secs(), store); edit(e[1].rows[1], '한 행일 때 고친 글'); O.remember(store, e);
  const m = O.merge(splitRows(), store);
  eq([m[1].rows[1].edited, m[1].rows[1].prev, m[1].rows[2].edited, m[1].rows[2].prev], [null, '한 행일 때 고친 글', null, null]);
  eq(m[1].rows[0].prev, null);                                                // 다른 행(마이너)에는 붙지 않는다
  // 거꾸로 — 나뉜 행을 고쳐 두었는데 다시 한 행이 됨
  const st2 = O.remember({ docs: {} }, splitRows());
  const e2 = O.merge(splitRows(), st2); edit(e2[1].rows[2], '을 행에서 고친 글'); O.remember(st2, e2);
  eq(O.merge(secs(), st2)[1].rows[1].prev, '을 행에서 고친 글');
});

t('merge·remember — 짝 잃은 옛 글은 그 행을 고치면 더 보이지 않고, 제 행이 돌아오면 그대로 살아난다', () => {
  const store = O.remember({ docs: {} }, secs());
  const e = O.merge(secs(), store); edit(e[1].rows[1], '한 행일 때 고친 글'); O.remember(store, e);
  const m = O.merge(splitRows(), store); edit(m[1].rows[1], '갑 행을 새로 고침'); O.remember(store, m);
  const again = O.merge(splitRows(), store);
  eq([again[1].rows[1].edited, again[1].rows[1].prev], ['갑 행을 새로 고침', null]);
  eq(O.merge(secs(), store)[1].rows[1].edited, '한 행일 때 고친 글');           // 선별을 되돌려 한 행으로 돌아오면 예전 글 그대로
});

t('merge — 지적 수(count)가 달라졌으면 줄·대상이 같아도 고친 글을 잇지 않는다. 옛 기록(count 없음)은 견주지 않는다', () => {
  const withN = (n) => { const s = secs(); s[1].rows[1].count = n; return s; };
  const store = O.remember({ docs: {} }, withN(5));
  const e = O.merge(withN(5), store); edit(e[1].rows[1], '5건일 때 고친 글'); O.remember(store, e);
  eq(O.merge(withN(5), store)[1].rows[1].edited, '5건일 때 고친 글');
  const less = O.merge(withN(4), store)[1].rows[1];
  eq([less.edited, less.prev], [null, '5건일 때 고친 글']);
  const old = { docs: { D: { rows: { 'D|opinion|상세-04': { keys: ['k1', 'k2'], lines: {}, edited: '옛 글' } } } } };
  eq(O.merge(withN(2), old)[1].rows[1].edited, '옛 글');
});

t('facts — 요약 행은 에이전트에 보내지 않는다(예시는 코드가 만든다)', () => {
  const s = secs(), r = s[1].rows[1];
  r.lines = [r.lines[0]]; r.targets = '(대상) A-001 ~ 004'; r.count = 4;
  r.findings = [{ doc: 1, key: 'k1' }, { doc: 1, key: 'k2' }, { doc: 1, key: 'k3' }, { doc: 1, key: 'k4' }];
  const items = ['k1', 'k2', 'k3', 'k4'].map(k => ({ key: k, title: k }));
  eq(O.facts(s, items).map(f => f.key), []);                    // 요약 행의 예시는 코드가 만든 줄 — 에이전트에 보내지 않는다
});
