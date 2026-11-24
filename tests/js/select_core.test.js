// 선별 계산(src/qmo/viewer/ui/select_core.js) 시험 — node 로 돈다(tests/test_select_core.py 가 부름)
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert');
vm.runInThisContext(fs.readFileSync(path.join(__dirname, '../../src/qmo/viewer/ui/select_core.js'), 'utf8'));
const S = QMO.sel;
const t = (name, fn) => {
  try { fn(); console.log('ok  ', name); } catch (e) { console.log('FAIL', name, '\n', e.message); process.exitCode = 1; }
};
const eq = assert.deepStrictEqual;
const NOW = '2026-11-20T09:00:00.000Z';

const doc = () => ({
  name: 'ABC-DS-100_가짜_v1.0', map: { file: { docno: 'ABC-DS-100' } }, checks: [
    { id: '상세-04', verdict: '부적합', findings: [
      { title: '3.2 목록', message: '출처 다름', places: [{ loc: null, bad: true }, { loc: 's0/p3', bad: false }, { loc: 's0/p4', bad: true }] },
      { title: '3.2 목록', message: '출처 다름', places: [{ loc: 's0/p9', bad: true }] }] },
    { id: '공통-07', verdict: '미수행', findings: [] },
    { id: '공통-14', verdict: '확인 필요', findings: [
      { title: '1 개요', message: "'데이타' → '데이터' — 외래어 표기", candidate: true, fix: { before: '데이타', after: '데이터' },
        places: [{ loc: 's0/p1', bad: true }] }] }] });
const rec = () => ({ name: 'ABC-DS-100_가짜_v1.0', decisions: {} });

t('docKey 는 문서번호, 없으면 이름', () => {
  eq(S.docKey(doc()), 'ABC-DS-100');
  eq(S.docKey({ name: '메모', map: { file: {} } }), '메모');
  eq(S.docKey({ name: '끌어다 놓은 것' }), '끌어다 놓은 것');
});

t('items — 차례, 겹친 열쇠 #2, 공통-14 는 LLM 까닭을 뺀 열쇠, 고칠 자리는 첫 다른 쪽 자리', () => {
  const xs = S.items(doc());
  eq(xs.map(x => x.key), ['상세-04|3.2 목록|출처 다름', '상세-04|3.2 목록|출처 다름 #2', '공통-14|1 개요|데이타→데이터']);
  eq(xs.map(x => [x.ci, x.fi, x.loc]), [[0, 0, 's0/p4'], [0, 1, 's0/p9'], [2, 0, 's0/p1']]);
  eq(xs[2].fix, { before: '데이타', after: '데이터' });
  eq(xs[2].candidate, true);
  eq(xs[0].fix, null);
});

t('items — 미수행·오류 체크는 고를 것 없음, 검토 안 한 문서는 빈 목록', () => {
  const d = doc(); d.checks[0].verdict = '오류';
  eq(S.items(d).map(x => x.check), ['공통-14']);
  eq(S.items({ name: 'x' }), []);
});

t('choose — 기록, 값을 바꾸면 딸린 칸 비움, 같은 값이면 둠, null 이면 지움', () => {
  const r = rec(), [a] = S.items(doc());
  S.choose(r, a, '검토사항X', NOW);
  eq(r.decisions[a.key], { choice: '검토사항X', note: '', loc: 's0/p4', check: '상세-04',
                           title: '3.2 목록', message: '출처 다름', at: NOW });
  assert(S.setText(r, a.key, 'note', '상위 개념 이름', NOW));
  S.choose(r, a, '검토사항X', NOW);
  eq(r.decisions[a.key].note, '상위 개념 이름');
  S.choose(r, a, '자체수정', NOW);
  eq([r.decisions[a.key].note, r.decisions[a.key].fixes], ['', [{ loc: 's0/p4', doc: null, before: '', after: '' }]]);   // 첫 다른 쪽 자리에 빈 한 줄
  S.choose(r, a, null, NOW);
  eq(r.decisions, {});
});

t('choose — 공통-14 를 자체수정으로 고르면 수정 전·후를 미리 채움(검토자가 적은 것이 있으면 둠)', () => {
  const r = rec(), c = S.items(doc())[2];
  S.choose(r, c, '자체수정', NOW);
  eq(r.decisions[c.key].fixes, [{ loc: 's0/p1', doc: null, before: '데이타', after: '데이터' }]);
  assert(S.setFix(r, c.key, 0, 'after', '데이터를', NOW));
  S.choose(r, c, '자체수정', NOW);
  eq(r.decisions[c.key].fixes[0].after, '데이터를');
});

t('setText — 메모는 검토사항O·X 만, 고르지 않은 지적은 안 됨', () => {
  const r = rec(), [a, b] = S.items(doc());
  S.choose(r, a, '검토사항O', NOW);
  assert(S.setText(r, a.key, 'note', '메모', NOW));
  assert(!S.setText(r, a.key, 'before', '앞', NOW));
  assert(!S.setText(r, b.key, 'note', '메모', NOW));
  S.choose(r, b, '자체수정', NOW);
  assert(!S.setText(r, b.key, 'note', '메모', NOW));                 // 자체수정의 글 칸은 fixes
  eq(r.decisions[a.key].note, '메모');
});

t('tally', () => {
  const r = rec(), xs = S.items(doc());
  S.choose(r, xs[0], '검토사항O', NOW); S.choose(r, xs[2], '자체수정', NOW);
  eq(S.tally(xs, r), { total: 3, O: 1, self: 1, into: 0, X: 0, none: 1 });
});

t('orphans — 지금 없는 지적은 사라진 지적, 안 돈 체크(미수행·결과 없음)는 기다림', () => {
  const r = rec(), d = doc();
  r.decisions['상세-04|3.2 목록|이제 없음'] = { choice: '검토사항O', check: '상세-04' };
  r.decisions['공통-07|2 장|TBD'] = { choice: '검토사항X', check: '공통-07' };
  r.decisions['추적-01|x|y'] = { choice: '검토사항X', check: '추적-01' };
  r.decisions['상세-04|3.2 목록|출처 다름'] = { choice: '검토사항X', check: '상세-04' };
  const o = S.orphans(d, r);
  eq(o.gone.map(x => x.key), ['상세-04|3.2 목록|이제 없음']);
  eq(o.waiting, 2);
});

const st = decs => ({ docs: { 'ABC-DS-100': { name: 'n', decisions: decs } } });
const dec = (choice, extra) => Object.assign({ choice, note: '', before: '', after: '', at: NOW }, extra || {});

t('merge — 같음·한쪽만·한쪽만 글은 묻지 않고, 값이나 글이 서로 다르면 엇갈림(내 값을 둠)', () => {
  const mine = st({ same: dec('검토사항O'), onlyMine: dec('검토사항X'), fill: dec('자체수정', { before: '앞' }),
                    diffChoice: dec('검토사항O'), diffText: dec('자체수정', { after: '데이터' }) });
  const theirs = st({ same: dec('검토사항O'), onlyTheirs: dec('검토사항X', { note: '영희 메모' }), fill: dec('자체수정', { after: '뒤' }),
                      diffChoice: dec('검토사항X'), diffText: dec('자체수정', { after: '데이터베이스' }) });
  theirs.docs['ABC-AN-100'] = { name: 'an', decisions: { k: dec('검토사항O') } };
  const m = S.merge(mine, theirs), D = m.docs['ABC-DS-100'].decisions;
  eq(Object.keys(D).sort(), ['diffChoice', 'diffText', 'fill', 'onlyMine', 'onlyTheirs', 'same']);
  eq(D.onlyTheirs.note, '영희 메모');
  eq(S.fixesOf(D.fill), [{ loc: null, doc: null, before: '앞', after: '뒤' }]);   // 예전 꼴끼리도 칸마다 채움
  eq(D.diffChoice.choice, '검토사항O');
  eq(m.conflicts.map(c => [c.doc, c.key, c.mine.choice, c.theirs.choice]),
     [['ABC-DS-100', 'diffChoice', '검토사항O', '검토사항X'], ['ABC-DS-100', 'diffText', '자체수정', '자체수정']]);
  eq(m.added, 2);                                   // 새로 들어온 결정: onlyTheirs, 다른 문서의 k (fill 은 채움이라 안 셈)
  eq(m.docs['ABC-AN-100'].decisions.k.choice, '검토사항O');
  eq(mine.docs['ABC-DS-100'].decisions.fill.after, '');   // 넣은 값을 바꾸지 않음
});

t('resolve — 엇갈림에서 고른 쪽으로', () => {
  const m = S.merge(st({ k: dec('검토사항O') }), st({ k: dec('검토사항X') }));
  S.resolve(m, m.conflicts[0], 'theirs');
  eq(m.docs['ABC-DS-100'].decisions.k.choice, '검토사항X');
});

t('nextOpen — 뒤에서 첫 안 고른 것, 없으면 처음부터, 다 골랐으면 -1', () => {
  const r = rec(), list = ['a', 'b', 'c', 'd'].map(k => ({ key: k })), of = () => r;
  r.decisions = { a: {}, b: {} };
  eq(S.nextOpen(list, 1, of), 2);
  r.decisions = { a: {}, c: {}, d: {} };
  eq(S.nextOpen(list, 3, of), 1);
  r.decisions = { a: {}, b: {}, c: {}, d: {} };
  eq(S.nextOpen(list, 0, of), -1);
  r.decisions = {};
  eq(S.nextOpen(list, -1, of), 0);
});

t('findBefore', () => {
  eq(S.findBefore('데이타를 저장한다', '데이타'), 'found');
  eq(S.findBefore('데이터를 저장한다', '데이타'), 'missing');
  eq(S.findBefore('데이타와 데이타', '데이타'), 'twice');
  eq(S.findBefore('무엇이든', ''), '');
});

t('fileName·toFile·fromFile', () => {
  eq(S.fileName(['ABC-AN-100', 'ABC-DS-100'], new Date(2026, 10, 20, 9)), '선별_ABC-AN-100_ABC-DS-100_20261120.json');
  const s = st({ k: dec('검토사항O'), bad: dec('맞음') });
  s.docs['딴 문서'] = { name: 'x', decisions: { z: dec('검토사항X') } };
  const f = S.toFile(s, ['ABC-DS-100', '없는 문서'], NOW);
  eq([f.qmo_selection, f.made, Object.keys(f.docs)], [2, NOW, ['ABC-DS-100']]);
  const back = S.fromFile(JSON.parse(JSON.stringify(f)));
  eq(Object.keys(back.docs['ABC-DS-100'].decisions), ['k']);       // 모르는 값('맞음')은 버림
  assert.throws(() => S.fromFile({ docs: {} }), /선별 파일이 아닙니다/);
  assert.throws(() => S.fromFile(null), /선별 파일이 아닙니다/);
});

t('쌍 체크 — 고칠 자리가 다른 문서(기본설계서)에 있으면 그 문서 이름을 함께 남김', () => {
  const d = { name: 'DS', checks: [{ id: '추적-02', verdict: '부적합', findings: [
    { title: 'RQ-1', message: '미반영', places: [{ loc: 's0/p2', bad: true, doc: 'ABC-AN-100_가짜_v1.0.hwpx' }] }] }] };
  const [x] = S.items(d), r = rec();
  eq(x.doc, 'ABC-AN-100_가짜_v1.0.hwpx');
  S.choose(r, x, '검토사항O', NOW);
  eq(r.decisions[x.key].doc, 'ABC-AN-100_가짜_v1.0.hwpx');
  const y = S.items(doc())[0]; S.choose(r, y, '검토사항X', NOW);
  eq('doc' in r.decisions[y.key], false);              // 같은 문서 자리면 남기지 않음
});

t('resolve — 내 것은 지금 값을 그대로 둠(불러올 때 찍어 둔 옛 값으로 되돌리지 않음)', () => {
  const m = S.merge(st({ k: dec('검토사항O') }), st({ k: dec('검토사항X') }));
  m.docs['ABC-DS-100'].decisions.k = dec('자체수정', { before: '바꾼 값' });     // 불러온 뒤 검토자가 바꿈
  S.resolve(m, m.conflicts[0], 'mine');
  eq([m.docs['ABC-DS-100'].decisions.k.choice, m.docs['ABC-DS-100'].decisions.k.before], ['자체수정', '바꾼 값']);
});

t('items.places — 자리가 있는 곳만, 차례대로(고칠 자리 고르기)', () => {
  const [a] = S.items(doc());
  eq(a.places, [{ loc: 's0/p3', doc: null, where: '', text: '', bad: false }, { loc: 's0/p4', doc: null, where: '', text: '', bad: true }]);
});

t('toggleFix — 그 지적의 자리만 더하고 뺌, 자체수정만', () => {
  const r = rec(), [a, b] = S.items(doc());
  S.choose(r, a, '자체수정', NOW);
  assert(S.toggleFix(r, a, 's0/p3', null, true, NOW));
  eq(r.decisions[a.key].fixes, [{ loc: 's0/p4', doc: null, before: '', after: '' }, { loc: 's0/p3', doc: null, before: '', after: '' }]);
  assert(!S.toggleFix(r, a, 's0/p3', null, true, NOW));               // 이미 있음
  assert(!S.toggleFix(r, a, 's9/p9', null, true, NOW));               // 지적에 없는 자리
  assert(S.toggleFix(r, a, 's0/p4', null, false, NOW));
  eq(r.decisions[a.key].fixes.map(f => f.loc), ['s0/p3']);
  S.choose(r, b, '검토사항O', NOW);
  assert(!S.toggleFix(r, b, 's0/p9', null, true, NOW));               // 자체수정이 아님
});

t('refresh — fixes 가운데 지금 지적에 없는 자리는 버리고, 다 빠지면 처음처럼 다시 채움', () => {
  const r = rec(), [a, b] = S.items(doc());
  S.choose(r, a, '자체수정', NOW); S.toggleFix(r, a, 's0/p3', null, true, NOW);
  r.decisions[a.key].fixes[0].loc = 's7/p7';                          // 옛 판의 자리
  S.choose(r, b, '자체수정', NOW); r.decisions[b.key].fixes = [{ loc: 's7/p8', doc: null, before: '앞', after: '뒤' }];
  eq(S.refresh(r, S.items(doc())), 2);
  eq(r.decisions[a.key].fixes.map(f => f.loc), ['s0/p3']);
  eq(r.decisions[b.key].fixes, [{ loc: 's0/p9', doc: null, before: '', after: '' }]);
  eq(S.refresh(r, S.items(doc())), 0);
});

// 이름·표기 지적 — 체크가 붙인 align(맞출 글)으로 미리 채우기
const adoc = () => ({ name: 'ABC-AN-100_가짜_v1.0', map: { file: { docno: 'ABC-AN-100' } }, checks: [
  { id: '기본-01', verdict: '부적합', findings: [
    { title: 'RQ-1 — 본문 표·부록', message: "명칭 불일치", places: [{ loc: 's0/p5', bad: true, text: '가 나' },
      { loc: 's0/p7', bad: true, text: '가 나다' }, { loc: 's0/p6', bad: false, text: '가나' }],
      align: { ref: '가나', options: ['가나', '가 나', '가 나다'], places: [{ loc: 's0/p5', doc: null, text: '가 나' },
        { loc: 's0/p7', doc: null, text: '가 나다' }, { loc: 's0/p6', doc: null, text: '가나' }] } },
    { title: 'RQ-2', message: '출처 불일치', places: [{ loc: 's0/p8', bad: true, text: 'A' }, { loc: 's0/p9', bad: true, text: 'B' }],
      align: { ref: null, options: ['A', 'B'], places: [{ loc: 's0/p8', doc: null, text: 'A' }, { loc: 's0/p9', doc: null, text: 'B ' }] } }] }] });   // 갈래는 공백 정리한 꼴, 자리 글은 원래 글

t('fixesOf — 예전 꼴은 한 줄로, 없으면 빈 목록, 자체수정이 아니면 빈 목록', () => {
  eq(S.fixesOf({ choice: '자체수정', before: '앞', after: '뒤', loc: 's0/p1' }), [{ loc: 's0/p1', doc: null, before: '앞', after: '뒤' }]);
  eq(S.fixesOf({ choice: '자체수정' }), []);
  eq(S.fixesOf({ choice: '자체수정', fixes: [{ loc: 'a', before: 'x' }] }), [{ loc: 'a', doc: null, before: 'x', after: '' }]);
  eq(S.fixesOf({ choice: '검토사항O', loc: 's0/p1' }), []);
  eq(S.fixesOf(null), []);
});

t('items 에 align, choose — 기준이 있으면 다른 자리마다 미리 채움(원래 글 그대로), 없으면 빈 목록', () => {
  const r = rec(), [x, y] = S.items(adoc());
  eq(x.align.ref, '가나');
  S.choose(r, x, '자체수정', NOW);
  eq(r.decisions[x.key].fixes, [{ loc: 's0/p5', doc: null, before: '가 나', after: '가나' }, { loc: 's0/p7', doc: null, before: '가 나다', after: '가나' }]);
  S.choose(r, y, '자체수정', NOW);
  eq(r.decisions[y.key].fixes, []);                                   // 1:1 — 검토자가 단추로 고른다
});

t('alignTo — 고른 글과 다른 자리마다, options 에 없는 글이나 자체수정이 아니면 안 됨', () => {
  const r = rec(), [x, y] = S.items(adoc());
  S.choose(r, y, '자체수정', NOW);
  assert(S.alignTo(r, y, 'A', NOW));
  eq(r.decisions[y.key].fixes, [{ loc: 's0/p9', doc: null, before: 'B ', after: 'A' }]);
  assert(S.alignTo(r, y, 'B', NOW));
  eq(r.decisions[y.key].fixes, [{ loc: 's0/p8', doc: null, before: 'A', after: 'B' }]);
  assert(!S.alignTo(r, y, 'Z', NOW));
  S.choose(r, x, '검토사항O', NOW);
  assert(!S.alignTo(r, x, '가나', NOW));
});

t('toggleFix — align 자리를 더하면 원래 글을 수정 전으로, 기준과 다르면 수정 후는 기준', () => {
  const r = rec(), [x] = S.items(adoc());
  S.choose(r, x, '자체수정', NOW);
  assert(S.toggleFix(r, x, 's0/p5', null, false, NOW));
  assert(S.toggleFix(r, x, 's0/p5', null, true, NOW));
  assert(S.toggleFix(r, x, 's0/p6', null, true, NOW));               // 기준 자리 — 수정 후는 비워 둠
  eq(r.decisions[x.key].fixes.slice(1), [{ loc: 's0/p5', doc: null, before: '가 나', after: '가나' }, { loc: 's0/p6', doc: null, before: '가나', after: '' }]);
});

t('setFix — 그 줄의 수정 전·후만, 자체수정만', () => {
  const r = rec(), [x] = S.items(adoc());
  S.choose(r, x, '자체수정', NOW);
  assert(S.setFix(r, x.key, 1, 'after', '가나 다', NOW));
  eq(r.decisions[x.key].fixes[1].after, '가나 다');
  assert(!S.setFix(r, x.key, 5, 'after', 'x', NOW));
  assert(!S.setFix(r, x.key, 0, 'note', 'x', NOW));
  const old = { decisions: { k: { choice: '자체수정', before: '앞', after: '', loc: 's0/p1' } } };   // 예전 꼴도 고치면 fixes 로
  assert(S.setFix(old, 'k', 0, 'after', '뒤', NOW));
  eq([old.decisions.k.fixes, 'before' in old.decisions.k], [[{ loc: 's0/p1', doc: null, before: '앞', after: '뒤' }], false]);
});

t('merge — fixes: 같은 자리면 칸마다 채움, 자리 묶음이 다르면 엇갈림, 한쪽이 비면 다른 쪽', () => {
  const fx = (fixes) => ({ choice: '자체수정', note: '', fixes: fixes, at: NOW });
  const A = { loc: 'a', doc: null, before: '앞', after: '' }, A2 = { loc: 'a', doc: null, before: '', after: '뒤' };
  const B = { loc: 'b', doc: null, before: 'x', after: 'y' }, E = { loc: 'c', doc: null, before: '', after: '' };
  const m = S.merge(st({ fill: fx([A]), diff: fx([A]), blank: fx([E]), same: fx([A, B]) }),
                    st({ fill: fx([A2]), diff: fx([B]), blank: fx([B]), same: fx([A, B]) }));
  const D = m.docs['ABC-DS-100'].decisions;
  eq(S.fixesOf(D.fill), [{ loc: 'a', doc: null, before: '앞', after: '뒤' }]);
  eq(S.fixesOf(D.blank), [B]);
  eq(m.conflicts.map(c => c.key), ['diff']);
});

t('refresh — 예전 꼴 결정의 자리가 이제 없으면 그 글을 다른 자리로 옮기지 않는다(최종 검토)', () => {
  const d = { name: 'x', map: { file: { docno: 'X' } }, checks: [{ id: '상세-04', verdict: '부적합', findings: [
    { title: 't', message: 'm', places: [{ loc: 's0/p20', bad: true }, { loc: 's0/p21', bad: true }] }] }] };
  const [x] = S.items(d), r = rec();
  r.decisions[x.key] = { choice: '자체수정', before: '예전 글', after: '새 글', loc: 's0/p10' };
  eq(S.refresh(r, S.items(d)), 1);
  eq(r.decisions[x.key].fixes, [{ loc: 's0/p20', doc: null, before: '', after: '' }]);
});

t('자리 없는 지적 — 자체수정 칸이 한 줄 있고, refresh 가 적어 둔 글을 지우지 않는다(최종 검토)', () => {
  const d = { name: 'x', map: { file: { docno: 'X' } }, checks: [{ id: '공통-01', verdict: '부적합', findings: [
    { title: '표지', message: '문서번호 없음', places: [{ where: '표지', loc: null, bad: true }] }] }] };
  const [x] = S.items(d), r = rec();
  S.choose(r, x, '자체수정', NOW);
  eq(r.decisions[x.key].fixes, [{ loc: null, doc: null, before: '', after: '' }]);
  r.decisions[x.key] = { choice: '자체수정', before: '앞 글', after: '뒤 글', loc: null };   // 예전 꼴
  eq(S.refresh(r, S.items(d)), 0);
  eq(S.fixesOf(r.decisions[x.key]), [{ loc: null, doc: null, before: '앞 글', after: '뒤 글' }]);
});

t('줄바꿈·두 칸 띄움만 다른 글은 같은 글 — 기준과 같으면 고칠 자리가 아님(최종 검토)', () => {
  const d = { name: 'x', map: { file: { docno: 'X' } }, checks: [{ id: '기본-01', verdict: '부적합', findings: [
    { title: 't', message: 'm', places: [{ loc: 'a', bad: false }, { loc: 'b', bad: false }, { loc: 'c', bad: true }],
      align: { ref: '예약 요청 접수', options: ['예약 요청 접수', '예약요청 접수'], places: [{ loc: 'a', doc: null, text: '예약 요청\n접수' },
        { loc: 'b', doc: null, text: '예약 요청 접수' }, { loc: 'c', doc: null, text: '예약요청 접수' }] } }] }] };
  const [x] = S.items(d), r = rec();
  S.choose(r, x, '자체수정', NOW);
  eq(r.decisions[x.key].fixes, [{ loc: 'c', doc: null, before: '예약요청 접수', after: '예약 요청 접수' }]);
  assert(S.alignTo(r, x, '예약요청 접수', NOW));
  eq(r.decisions[x.key].fixes.map(f => [f.loc, f.before]), [['a', '예약 요청\n접수'], ['b', '예약 요청 접수']]);   // 수정 전은 원래 글
});

// ---- 값 '포함' — 겹친 지적을 대표 체크에 묶는다
const odoc = () => ({
  name: 'ABC-DS-100_가짜_v1.0', map: { file: { docno: 'ABC-DS-100' } }, checks: [
    { id: '공통-06', verdict: '부적합', findings: [
      { title: 'TBD', message: '미작성', places: [{ loc: 's0/p4', bad: true }] }] },
    { id: '상세-04', verdict: '부적합', findings: [
      { title: '3.2 목록', message: '출처 다름', places: [{ loc: 's0/p4', bad: true }],
        overlap: { total: 1, into: { doc: 'ABC-DS-100_가짜_v1.0.hwpx', check: '공통-06' },
                   near: [{ doc: 'ABC-DS-100_가짜_v1.0.hwpx', check: '공통-06', fi: 0, shared: 1 }], more: 0 } },
      { title: '3.3 목록', message: '출처 다름', places: [{ loc: 's0/p9', bad: true }] }] }] });
const INTO = { doc: 'ABC-DS-100', check: '공통-06' };

t('items — 겹침 정보를 싣는다', () => {
  const xs = S.items(odoc());
  eq(xs[1].overlap.into.check, '공통-06');
  eq(xs[2].overlap, null);
});

t('choose — 포함은 into 와 함께, 다른 값으로 바꾸면 into 가 없다, into 없이는 안 된다', () => {
  const r = rec(), xs = S.items(odoc());
  S.choose(r, xs[1], '포함', NOW);
  eq(Object.keys(r.decisions), []);
  S.choose(r, xs[1], '포함', NOW, INTO);
  eq([r.decisions[xs[1].key].choice, r.decisions[xs[1].key].into], ['포함', INTO]);
  eq(S.setText(r, xs[1].key, 'note', '같은 TBD', NOW), true);
  S.choose(r, xs[1], '검토사항X', NOW);
  eq(r.decisions[xs[1].key].into, undefined);
});

t('tally — 포함을 따로 센다', () => {
  const r = rec(), xs = S.items(odoc());
  S.choose(r, xs[0], '검토사항O', NOW); S.choose(r, xs[1], '포함', NOW, INTO);
  eq(S.tally(xs, r), { total: 3, O: 1, self: 0, into: 1, X: 0, none: 1 });
});

t('loose — 대표(검토사항O·자체수정)가 없는 포함', () => {
  const r = rec(), xs = S.items(odoc()), u = () => [{ dk: 'ABC-DS-100', items: xs, rec: r }];
  S.choose(r, xs[1], '포함', NOW, INTO);
  eq(S.loose(u()).map(x => x.key), [xs[1].key]);                 // 공통-06 을 아직 안 고름
  S.choose(r, xs[0], '검토사항X', NOW);
  eq(S.loose(u()).length, 1);                                    // X 는 대표가 아니다
  S.choose(r, xs[0], '자체수정', NOW);
  eq(S.loose(u()), []);                                          // 자체수정도 대표
  S.choose(r, xs[0], '검토사항O', NOW);
  eq(S.loose(u()), []);
  S.choose(r, xs[1], '포함', NOW, { doc: '없는-문서', check: '공통-06' });
  eq(S.loose(u()).length, 1);                                    // 가리킨 문서가 묶음에 없음
});

// 대표가 있는지를 같은 자리로 가린다(최종 검토) — 상세-04 #0 은 s0/p4 칸, 그 칸을 가리킨 공통-06 지적은 #1 뿐(#0 은 다른 칸 s0/p2).
// overlap.same 의 doc 은 파일 이름이라 unit 의 file(문서의 map.file.name)과 견준다
const FILE = 'ABC-DS-100_가짜_v1.0.hwpx';
const sdoc = () => ({
  name: 'ABC-DS-100_가짜_v1.0', map: { file: { docno: 'ABC-DS-100', name: FILE } }, checks: [
    { id: '공통-06', verdict: '부적합', findings: [
      { title: '4.1 TBD', message: '미작성', places: [{ loc: 's0/p2', bad: true }] },
      { title: '4.2 TBD', message: '미작성', places: [{ loc: 's0/p4', bad: true }] }] },
    { id: '상세-04', verdict: '부적합', findings: [
      { title: '4.2 출처', message: '출처 빔', places: [{ loc: 's0/p4', bad: true }],
        overlap: { total: 1, into: { doc: FILE, check: '공통-06' }, near: [{ doc: FILE, check: '공통-06', fi: 1, shared: 1 }], more: 0,
                   same: [{ doc: FILE, check: '공통-06', fis: [1] }] } },
      { title: '5.1 출처', message: '출처 꼴', places: [{ loc: 's0/p9', bad: true }] }] },
    { id: '상세-05', verdict: '부적합', findings: [
      { title: '부록 A', message: '없음', places: [{ loc: 's0/p7', bad: true }] }] }] });
const sat = (xs, check, fi) => xs.filter(x => x.check === check && x.fi === fi)[0];

t('loose — 같은 자리를 가리킨 대표 지적이 검토사항X 면, 대표 체크의 다른 지적이 검토사항O 여도 대표 없음(same: true)', () => {
  const r = rec(), xs = S.items(sdoc()), u = [{ dk: 'ABC-DS-100', file: FILE, items: xs, rec: r }];
  S.choose(r, sat(xs, '상세-04', 0), '포함', NOW, INTO);
  S.choose(r, sat(xs, '공통-06', 0), '검토사항O', NOW);            // 다른 칸(4.1)
  S.choose(r, sat(xs, '공통-06', 1), '검토사항X', NOW);            // 같은 칸(4.2)
  eq(S.loose(u), [{ dk: 'ABC-DS-100', key: sat(xs, '상세-04', 0).key, into: INTO, same: true }]);
  S.choose(r, sat(xs, '공통-06', 1), '자체수정', NOW);
  eq(S.loose(u), []);                                              // 같은 자리의 대표 지적이 자체수정 — 대표 있음
  S.choose(r, sat(xs, '공통-06', 1), '검토사항O', NOW);
  eq(S.loose(u), []);
  S.choose(r, sat(xs, '공통-06', 0), null, NOW);
  eq(S.loose(u), []);                                              // 다른 칸의 지적은 상관없다
});

t('loose — 대표 체크와 같은 자리가 없는 포함(손으로 고름)은 체크 단위: 그 체크에 검토사항O·자체수정이 하나라도 있으면 대표 있음', () => {
  const r = rec(), xs = S.items(sdoc()), u = [{ dk: 'ABC-DS-100', file: FILE, items: xs, rec: r }];
  S.choose(r, sat(xs, '상세-04', 1), '포함', NOW, INTO);              // 겹침 정보 없음
  S.choose(r, sat(xs, '상세-04', 0), '포함', NOW, { doc: 'ABC-DS-100', check: '상세-05' });   // same 에 상세-05 가 없음
  S.choose(r, sat(xs, '공통-06', 0), '검토사항O', NOW); S.choose(r, sat(xs, '공통-06', 1), '검토사항X', NOW);
  S.choose(r, sat(xs, '상세-05', 0), '검토사항O', NOW);
  eq(S.loose(u), []);
  S.choose(r, sat(xs, '공통-06', 0), '검토사항X', NOW); S.choose(r, sat(xs, '상세-05', 0), '검토사항X', NOW);
  eq(S.loose(u).map(x => [x.key, x.into.check, 'same' in x]),
     [[sat(xs, '상세-04', 0).key, '상세-05', false], [sat(xs, '상세-04', 1).key, '공통-06', false]]);
});

t('loose — file 없는 unit(옛 호출)은 체크 단위 그대로', () => {
  const r = rec(), xs = S.items(sdoc()), u = [{ dk: 'ABC-DS-100', items: xs, rec: r }];
  S.choose(r, sat(xs, '상세-04', 0), '포함', NOW, INTO);
  S.choose(r, sat(xs, '공통-06', 0), '검토사항O', NOW); S.choose(r, sat(xs, '공통-06', 1), '검토사항X', NOW);
  eq(S.loose(u), []);
  S.choose(r, sat(xs, '공통-06', 0), '검토사항X', NOW);
  eq(S.loose(u), [{ dk: 'ABC-DS-100', key: sat(xs, '상세-04', 0).key, into: INTO }]);
});

t('loose — 대표가 짝의 다른 문서면 그 문서(unit)의 file 로 same 을 찾는다', () => {
  const AF = 'ABC-AN-100_가짜_v1.0.hwpx';
  const an = { name: 'ABC-AN-100_가짜_v1.0', map: { file: { docno: 'ABC-AN-100', name: AF } }, checks: [
    { id: '공통-06', verdict: '부적합', findings: [
      { title: '2.1 TBD', message: '미작성', places: [{ loc: 's0/p3', bad: true }] },
      { title: '2.2 TBD', message: '미작성', places: [{ loc: 's0/p5', bad: true }] }] }] };
  const ds = { name: 'ABC-DS-100_가짜_v1.0', map: { file: { docno: 'ABC-DS-100', name: FILE } }, checks: [
    { id: '추적-02', verdict: '부적합', findings: [
      { title: 'RQ-1', message: '미반영', places: [{ loc: 's0/p5', bad: true, doc: AF }],
        overlap: { total: 1, into: { doc: AF, check: '공통-06' }, near: [{ doc: AF, check: '공통-06', fi: 1, shared: 1 }], more: 0,
                   same: [{ doc: AF, check: '공통-06', fis: [1] }] } }] }] };
  const ra = { decisions: {} }, rd = { decisions: {} }, xa = S.items(an), xd = S.items(ds), to = { doc: 'ABC-AN-100', check: '공통-06' };
  const u = [{ dk: 'ABC-AN-100', file: AF, items: xa, rec: ra }, { dk: 'ABC-DS-100', file: FILE, items: xd, rec: rd }];
  S.choose(rd, xd[0], '포함', NOW, to);
  S.choose(ra, sat(xa, '공통-06', 0), '검토사항O', NOW);
  eq(S.loose(u), [{ dk: 'ABC-DS-100', key: xd[0].key, into: to, same: true }]);
  S.choose(ra, sat(xa, '공통-06', 1), '검토사항O', NOW);
  eq(S.loose(u), []);
});

t('merge — 옛 기록과 포함: 한쪽만 고름, into 가 다르면 엇갈림', () => {
  const k = S.items(odoc())[1].key, mk = into => ({ docs: { 'ABC-DS-100': { name: 'n', decisions: { [k]: { choice: '포함', into: into, note: '', at: NOW } } } } });
  eq(S.merge({ docs: {} }, mk(INTO)).added, 1);
  eq(S.merge(mk(INTO), mk(INTO)).conflicts, []);
  eq(S.merge(mk(INTO), mk({ doc: 'ABC-DS-100', check: '추적-03' })).conflicts.length, 1);
});

t('toFile/fromFile — 판 2 로 쓰고 1·2 를 읽는다', () => {
  const r = rec(), xs = S.items(odoc());
  S.choose(r, xs[1], '포함', NOW, INTO);
  const file = S.toFile({ docs: { 'ABC-DS-100': r } }, ['ABC-DS-100'], NOW);
  eq(file.qmo_selection, 2);
  eq(S.fromFile(file).docs['ABC-DS-100'].decisions[xs[1].key].into, INTO);
  const old = { qmo_selection: 1, docs: { 'ABC-DS-100': { name: 'n', decisions: { a: { choice: '검토사항O' }, b: { choice: '포함' }, c: { choice: '모름' } } } } };
  eq(Object.keys(S.fromFile(old).docs['ABC-DS-100'].decisions), ['a']);          // into 없는 포함·모르는 값은 버린다
  assert.throws(() => S.fromFile({ qmo_selection: 3, docs: {} }));
});
