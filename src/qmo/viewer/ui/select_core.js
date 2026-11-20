// 선별 계산 — 화면(DOM) 없이 값만 다룬다. 화면 쪽은 select.js. 시험: tests/js/select_core.test.js (node v10 으로 돌아서 옛 문법만)
// 저장소 꼴: {docs: {문서키: {name, decisions: {열쇠: 결정}}}}
// 결정: {choice, note, before, after, loc, (doc), check, title, message, by, at} — choice 는 CHOICES 가운데 하나. 안 고름 = 기록 없음
//       loc = 고칠 자리, doc = 그 자리가 다른 문서에 있으면(쌍 체크) 그 파일 이름
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  var S = QMO.sel = {};
  S.CHOICES = ['검토사항O', '자체수정', '검토사항X'];
  var FIELDS = { '검토사항O': ['note'], '자체수정': ['before', 'after'], '검토사항X': ['note'] };
  var TEXTS = ['note', 'before', 'after'];
  var copy = function (x) { return JSON.parse(JSON.stringify(x)); };

  // 결정을 담는 문서의 이름 — 파일 이름의 문서번호(판이 바뀌어도 이어지게), 못 읽었으면 화면 이름
  S.docKey = function (doc) {
    var f = doc && doc.map && doc.map.file;
    return (f && f.docno) || doc.name;
  };

  // 같은 지적인지 알아보는 이름. 공통-14 는 LLM 이 붙이는 까닭(문구 끝)이 돌릴 때마다 달라질 수 있어 '수정 전→수정 후'로
  S.findingKey = function (checkId, f) {
    if (f.fix) return checkId + '|' + f.title + '|' + f.fix.before + '→' + f.fix.after;
    return checkId + '|' + f.title + '|' + f.message;
  };

  // 문서 하나의 고를 것 — 체크 차례·지적 차례. 미수행·오류 체크는 없음. 같은 열쇠가 또 나오면 ' #2'
  // loc = 고칠 자리(다른 쪽으로 칠한 첫 자리, 없으면 자리가 있는 첫 자리). doc = 그 자리가 다른 문서에 있으면 그 파일 이름(쌍 체크)
  S.items = function (doc) {
    var out = [], seen = {};
    ((doc && doc.checks) || []).forEach(function (r, ci) {
      if (r.verdict === '미수행' || r.verdict === '오류') return;
      (r.findings || []).forEach(function (f, fi) {
        var k = S.findingKey(r.id, f);
        seen[k] = (seen[k] || 0) + 1;
        if (seen[k] > 1) k += ' #' + seen[k];
        var places = (f.places || []).filter(function (p) { return p.loc; }).map(function (p) {
          return { loc: p.loc, doc: p.doc || null, where: p.where || '', text: p.text || '', bad: !!p.bad };
        });
        var pl = places.filter(function (p) { return p.bad; })[0] || places[0];
        out.push({ key: k, check: r.id, ci: ci, fi: fi, title: f.title, message: f.message,
                   candidate: !!f.candidate, fix: f.fix || null, loc: pl ? pl.loc : null, doc: (pl && pl.doc) || null,
                   places: places });
      });
    });
    return out;
  };

  // 고르기. 다른 값으로 바꾸면 딸린 칸을 비우고, 같은 값이면 둔다. 공통-14 자체수정은 비어 있으면 후보의 글로 채운다
  S.choose = function (rec, item, choice, who, now) {
    var d = rec.decisions;
    if (!choice) { delete d[item.key]; return rec; }
    var old = d[item.key];
    var x = { choice: choice, note: '', before: '', after: '', loc: item.loc, check: item.check,
              title: item.title, message: item.message, by: who || '', at: now };
    if (item.doc) x.doc = item.doc;
    if (old && old.choice === choice) TEXTS.forEach(function (k) { x[k] = old[k] || ''; });
    if (choice === '자체수정' && item.fix && !x.before && !x.after) { x.before = item.fix.before; x.after = item.fix.after; }
    d[item.key] = x;
    return rec;
  };

  // 딸린 칸에 적기 — 그 값에 딸린 칸만. 적었으면 true
  S.setText = function (rec, key, field, text, who, now) {
    var x = rec.decisions[key];
    if (!x || FIELDS[x.choice].indexOf(field) < 0) return false;
    x[field] = text; x.by = who || ''; x.at = now;
    return true;
  };

  var onItem = function (item, loc, doc) {
    return item.places.some(function (p) { return p.loc === loc && (p.doc || null) === (doc || null); });
  };
  // 자체수정의 고칠 자리를 그 지적의 다른 자리로 — 그 지적에 있는 자리만. 바꿨으면 true
  S.setLoc = function (rec, item, loc, doc, who, now) {
    var x = rec.decisions[item.key];
    if (!x || x.choice !== '자체수정' || !onItem(item, loc, doc)) return false;
    x.loc = loc; if (doc) x.doc = doc; else delete x.doc;
    x.by = who || ''; x.at = now;
    return true;
  };

  // 지금 결과에 맞춘다 — 고칠 자리가 이제 그 지적에 없으면(판이 바뀜) 지금의 첫 다른 쪽 자리로. 고친 결정 수
  S.refresh = function (rec, items) {
    var n = 0;
    items.forEach(function (it) {
      var x = rec.decisions[it.key];
      if (!x || !it.loc || onItem(it, x.loc, x.doc)) return;
      x.loc = it.loc; if (it.doc) x.doc = it.doc; else delete x.doc;
      n++;
    });
    return n;
  };

  S.tally = function (items, rec) {
    var n = { total: items.length, O: 0, self: 0, X: 0, none: 0 };
    items.forEach(function (it) {
      var x = rec.decisions[it.key], c = x && x.choice;
      if (c === '검토사항O') n.O++; else if (c === '자체수정') n.self++; else if (c === '검토사항X') n.X++; else n.none++;
    });
    return n;
  };

  // 지금 결과에 없는 결정. 그 체크가 지금 돌았으면 사라진 지적, 안 돌았으면(미수행·결과에 없음) 기다림
  S.orphans = function (doc, rec) {
    var have = {}, ran = {};
    S.items(doc).forEach(function (it) { have[it.key] = true; });
    ((doc && doc.checks) || []).forEach(function (r) { if (r.verdict !== '미수행') ran[r.id] = true; });
    var gone = [], waiting = 0;
    Object.keys(rec.decisions).forEach(function (k) {
      if (have[k]) return;
      var x = rec.decisions[k];
      if (ran[x.check]) gone.push(Object.assign({ key: k }, x)); else waiting++;
    });
    return { gone: gone, waiting: waiting };
  };

  // 두 결정을 견준다 → 'same' | 'fill'(한쪽에만 있는 글을 채우면 같아짐) | 'conflict'
  function compare(a, b) {
    if (a.choice !== b.choice) return 'conflict';
    var fill = false;
    for (var i = 0; i < TEXTS.length; i++) {
      var x = a[TEXTS[i]] || '', y = b[TEXTS[i]] || '';
      if (x === y) continue;
      if (x && y) return 'conflict';
      fill = true;
    }
    return fill ? 'fill' : 'same';
  }

  // 합치기(불러오기) — 넣은 값은 바꾸지 않고 새 저장소를 돌려준다. 엇갈림은 내 값을 두고 목록으로만
  S.merge = function (mine, theirs) {
    var docs = copy(mine.docs || {}), conflicts = [], added = 0;
    Object.keys(theirs.docs || {}).forEach(function (dk) {
      var src = theirs.docs[dk];
      if (!docs[dk]) docs[dk] = { name: src.name, decisions: {} };
      var D = docs[dk].decisions;
      Object.keys(src.decisions).forEach(function (k) {
        var t = copy(src.decisions[k]), m = D[k];
        if (!m) { D[k] = t; added++; return; }
        var c = compare(m, t);
        if (c === 'fill') TEXTS.forEach(function (f) { if (!m[f] && t[f]) m[f] = t[f]; });
        else if (c === 'conflict') conflicts.push({ doc: dk, key: k, mine: copy(m), theirs: t });
      });
    });
    return { docs: docs, conflicts: conflicts, added: added };
  };

  // 엇갈림 고르기 — 불러온 것이면 그 값으로, 내 것이면 지금 값을 그대로 둔다(불러올 때 찍어 둔 값으로 되돌리지 않음)
  S.resolve = function (store, conflict, pick) {
    if (pick !== 'theirs') return;
    if (!store.docs[conflict.doc]) store.docs[conflict.doc] = { name: conflict.doc, decisions: {} };
    store.docs[conflict.doc].decisions[conflict.key] = copy(conflict.theirs);
  };

  // from 뒤의 첫 안 고른 것, 없으면 처음부터, 그래도 없으면 -1. recOf(item) = 그 지적의 문서 기록
  S.nextOpen = function (list, from, recOf) {
    var n = list.length;
    for (var s = 1; s <= n; s++) {
      var i = (from + s) % n;
      if (from < 0) i = s - 1;
      if (i === from) break;
      if (!recOf(list[i]).decisions[list[i].key]) return i;
    }
    return -1;
  };

  // 수정 전 글이 고칠 자리의 원문에 몇 번 있나 → 'found'(한 번) | 'missing' | 'twice'(두 번 이상) | ''(수정 전이 빔)
  S.findBefore = function (text, before) {
    if (!before) return '';
    var n = String(text || '').split(before).length - 1;
    return n === 0 ? 'missing' : n === 1 ? 'found' : 'twice';
  };

  var pad = function (x) { return (x < 10 ? '0' : '') + x; };
  S.fileName = function (keys, date) {
    return '선별_' + keys.join('_') + '_' + date.getFullYear() + pad(date.getMonth() + 1) + pad(date.getDate()) + '.json';
  };

  S.toFile = function (store, keys, now) {
    var docs = {};
    keys.forEach(function (k) { if (store.docs[k]) docs[k] = copy(store.docs[k]); });
    return { qmo_selection: 1, made: now, docs: docs };
  };

  // 선별 파일 → 저장소. 꼴이 다르면 오류, 모르는 값의 결정은 버린다
  S.fromFile = function (obj) {
    if (!obj || obj.qmo_selection !== 1 || !obj.docs || typeof obj.docs !== 'object') throw new Error('선별 파일이 아닙니다');
    var docs = {};
    Object.keys(obj.docs).forEach(function (dk) {
      var src = obj.docs[dk] || {}, D = {};
      Object.keys(src.decisions || {}).forEach(function (k) {
        var x = src.decisions[k];
        if (x && S.CHOICES.indexOf(x.choice) >= 0) D[k] = copy(x);
      });
      docs[dk] = { name: src.name || dk, decisions: D };
    });
    return { docs: docs };
  };
})();
