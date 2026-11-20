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
  S.choose(r, a, '검토사항X', '홍길동', NOW);
  eq(r.decisions[a.key], { choice: '검토사항X', note: '', before: '', after: '', loc: 's0/p4', check: '상세-04',
                           title: '3.2 목록', message: '출처 다름', by: '홍길동', at: NOW });
  assert(S.setText(r, a.key, 'note', '상위 개념 이름', '홍길동', NOW));
  S.choose(r, a, '검토사항X', '홍길동', NOW);
  eq(r.decisions[a.key].note, '상위 개념 이름');
  S.choose(r, a, '자체수정', '홍길동', NOW);
  eq([r.decisions[a.key].note, r.decisions[a.key].before, r.decisions[a.key].after], ['', '', '']);
  S.choose(r, a, null, '홍길동', NOW);
  eq(r.decisions, {});
});

t('choose — 공통-14 를 자체수정으로 고르면 수정 전·후를 미리 채움(검토자가 적은 것이 있으면 둠)', () => {
  const r = rec(), c = S.items(doc())[2];
  S.choose(r, c, '자체수정', '', NOW);
  eq([r.decisions[c.key].before, r.decisions[c.key].after], ['데이타', '데이터']);
  S.setText(r, c.key, 'after', '데이터를', '', NOW);
  S.choose(r, c, '자체수정', '', NOW);
  eq(r.decisions[c.key].after, '데이터를');
});

t('setText — 그 값에 딸린 칸만, 고르지 않은 지적은 안 됨', () => {
  const r = rec(), [a, b] = S.items(doc());
  S.choose(r, a, '자체수정', '', NOW);
  assert(S.setText(r, a.key, 'before', '앞', '김', NOW));
  assert(!S.setText(r, a.key, 'note', '메모', '김', NOW));
  assert(!S.setText(r, b.key, 'note', '메모', '김', NOW));
  eq([r.decisions[a.key].before, r.decisions[a.key].by], ['앞', '김']);
});

t('tally', () => {
  const r = rec(), xs = S.items(doc());
  S.choose(r, xs[0], '검토사항O', '', NOW); S.choose(r, xs[2], '자체수정', '', NOW);
  eq(S.tally(xs, r), { total: 3, O: 1, self: 1, X: 0, none: 1 });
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
const dec = (choice, extra) => Object.assign({ choice, note: '', before: '', after: '', by: '', at: NOW }, extra || {});

t('merge — 같음·한쪽만·한쪽만 글은 묻지 않고, 값이나 글이 서로 다르면 엇갈림(내 값을 둠)', () => {
  const mine = st({ same: dec('검토사항O'), onlyMine: dec('검토사항X'), fill: dec('자체수정', { before: '앞' }),
                    diffChoice: dec('검토사항O'), diffText: dec('자체수정', { after: '데이터' }) });
  const theirs = st({ same: dec('검토사항O'), onlyTheirs: dec('검토사항X', { by: '영희' }), fill: dec('자체수정', { after: '뒤' }),
                      diffChoice: dec('검토사항X', { by: '영희' }), diffText: dec('자체수정', { after: '데이터베이스' }) });
  theirs.docs['ABC-AN-100'] = { name: 'an', decisions: { k: dec('검토사항O') } };
  const m = S.merge(mine, theirs), D = m.docs['ABC-DS-100'].decisions;
  eq(Object.keys(D).sort(), ['diffChoice', 'diffText', 'fill', 'onlyMine', 'onlyTheirs', 'same']);
  eq(D.onlyTheirs.by, '영희');
  eq([D.fill.before, D.fill.after], ['앞', '뒤']);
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
  eq([f.qmo_selection, f.made, Object.keys(f.docs)], [1, NOW, ['ABC-DS-100']]);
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
  S.choose(r, x, '검토사항O', '', NOW);
  eq(r.decisions[x.key].doc, 'ABC-AN-100_가짜_v1.0.hwpx');
  const y = S.items(doc())[0]; S.choose(r, y, '검토사항X', '', NOW);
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

t('setLoc — 자체수정만, 그 지적의 자리 가운데서만', () => {
  const r = rec(), [a, b] = S.items(doc());
  S.choose(r, a, '자체수정', '', NOW);
  assert(S.setLoc(r, a, 's0/p3', null, '김', NOW));
  eq([r.decisions[a.key].loc, r.decisions[a.key].by], ['s0/p3', '김']);
  assert(!S.setLoc(r, a, 's9/p9', null, '김', NOW));                      // 지적에 없는 자리
  S.choose(r, b, '검토사항O', '', NOW);
  assert(!S.setLoc(r, b, 's0/p9', null, '김', NOW));                      // 자체수정이 아님
});

t('refresh — 판이 바뀌어 고칠 자리가 이제 지적에 없으면 지금 첫 다른 쪽 자리로, 있으면 둠', () => {
  const r = rec(), [a, b] = S.items(doc());
  S.choose(r, a, '자체수정', '', NOW); S.setLoc(r, a, 's0/p3', null, '', NOW);
  S.choose(r, b, '자체수정', '', NOW); r.decisions[b.key].loc = 's7/p7';    // 옛 판의 자리
  eq(S.refresh(r, S.items(doc())), 1);
  eq([r.decisions[a.key].loc, r.decisions[b.key].loc], ['s0/p3', 's0/p9']);
});
