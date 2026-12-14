// 선별 계산 — 화면(DOM) 없이 값만 다룬다. 화면 쪽은 select.js. 시험: tests/js/select_core.test.js (node v10 으로 돌아서 옛 문법만)
// 저장소 꼴: {docs: {문서키: {name, decisions: {열쇠: 결정}}}}
// 결정: {choice, note, loc, (doc), check, title, message, at, (fixes), (into)} — choice 는 ALL(CHOICES + 포함) 가운데 하나. 안 고름 = 기록 없음
//       포함 = 다른 체크의 지적과 같은 문제라 그 체크(대표)에 묶는다. into = {doc: 문서 키(docKey), check: 체크 ID} — 대표가 있는 곳
//       loc = 지적의 첫 다른 쪽 자리, doc = 쌍 체크(추적-*)의 자리면 그 자리가 있는 문서의 파일 이름(상세설계서 자리여도)
//       자체수정은 fixes = [{loc, doc, before, after}] — 고칠 자리마다 수정 전·후(11-23). 예전 꼴(before·after·loc 한 벌)은 fixesOf 가 한 줄로 읽는다
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  var S = QMO.sel = {};
  S.CHOICES = ['검토사항O', '자체수정', '검토사항X'];   // 체크 카드의 '나머지 모두 →' 단추가 이것으로 그려진다 — 포함은 지적마다 대표를 골라야 해서 여기 넣지 않는다
  S.INTO = '포함';
  S.ALL = S.CHOICES.concat([S.INTO]);
  var FIELDS = { '검토사항O': ['note'], '자체수정': [], '검토사항X': ['note'], '포함': ['note'] };   // 자체수정의 글 칸은 fixes(setFix)
  var TEXTS = ['note'], FIX = ['before', 'after'];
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
  // loc = 고칠 자리(다른 쪽으로 칠한 첫 자리, 없으면 자리가 있는 첫 자리). doc = 쌍 체크(추적-*)의 자리면 그 자리가 있는 문서의 파일 이름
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
                   places: places, align: f.align ? copy(f.align) : null, overlap: f.overlap ? copy(f.overlap) : null });
      });
    });
    return out;
  };

  // 자체수정의 고칠 자리마다 수정 전·후. 예전 꼴(before·after·loc 한 벌)은 한 줄로 읽는다. 자체수정이 아니면 빈 목록
  var clean = function (f) { return { loc: f.loc || null, doc: f.doc || null, before: f.before || '', after: f.after || '' }; };
  S.fixesOf = function (x) {
    if (!x || x.choice !== '자체수정') return [];
    if (Array.isArray(x.fixes)) return x.fixes.map(clean);
    return (x.before || x.after || x.loc) ? [clean(x)] : [];
  };
  // 공백(줄바꿈·여러 칸)을 한 칸으로 정리한 꼴 — 맞출 글끼리 견줄 때(파이썬 checks/base.py spaced_form 과 같은 규칙)
  S.form = function (t) { return String(t || '').split(/\s+/).filter(function (x) { return x; }).join(' '); };
  var setFixes = function (x, fs, now) { x.fixes = fs; delete x.before; delete x.after; if (now) x.at = now; };
  // 처음 채우기 — 맞출 글(align)의 기준이 있으면 기준과 글이 다른 자리마다(원래 글 → 기준), 기준이 없으면 빈 목록(검토자가 고름),
  // 공통-14 는 후보의 수정 전·후, 그 밖은 첫 다른 쪽 자리에 빈 한 줄
  var startFixes = function (item) {
    var a = item.align;
    if (a && a.ref != null) {
      return a.places.filter(function (p) { return S.form(p.text) !== a.ref; })
        .map(function (p) { return { loc: p.loc, doc: p.doc || null, before: p.text, after: a.ref }; });
    }
    if (a) return [];
    var f = item.fix || {};                          // 자리 없는 지적(표지에 문서번호 없음 등)도 수정 전·후를 적을 한 줄
    return [{ loc: item.loc || null, doc: item.loc ? item.doc || null : null, before: f.before || '', after: f.after || '' }];
  };

  // 고르기. 다른 값으로 바꾸면 딸린 칸을 비우고(자체수정은 처음 채우기), 같은 값이면 둔다
  // 포함은 into({doc, check} 둘 다)와 함께만 — 없으면 아무것도 바꾸지 않는다
  S.choose = function (rec, item, choice, now, into) {
    var d = rec.decisions;
    if (!choice) { delete d[item.key]; return rec; }
    if (choice === S.INTO && !(into && into.doc && into.check)) return rec;
    var old = d[item.key], same = !!old && old.choice === choice;
    var x = { choice: choice, note: same ? (old.note || '') : '', loc: item.loc, check: item.check,
              title: item.title, message: item.message, at: now };
    if (item.doc) x.doc = item.doc;
    if (choice === '자체수정') x.fixes = same ? S.fixesOf(old) : startFixes(item);
    if (choice === S.INTO) x.into = { doc: into.doc, check: into.check };
    d[item.key] = x;
    return rec;
  };

  // 딸린 칸에 적기 — 그 값에 딸린 칸만(검토사항O·X 의 메모). 적었으면 true
  S.setText = function (rec, key, field, text, now) {
    var x = rec.decisions[key];
    if (!x || !FIELDS[x.choice] || FIELDS[x.choice].indexOf(field) < 0) return false;
    x[field] = text; x.at = now;
    return true;
  };

  // 자체수정 i 번째 줄의 수정 전·후 고치기
  S.setFix = function (rec, key, i, field, text, now) {
    var x = rec.decisions[key];
    if (!x || x.choice !== '자체수정' || FIX.indexOf(field) < 0) return false;
    var fs = S.fixesOf(x);
    if (!fs[i]) return false;
    fs[i][field] = text;
    setFixes(x, fs, now);
    return true;
  };

  // 그 지적의 자리인가 — 맞출 글의 자리(원래 글이 있음) 먼저, 없으면 지적의 자리
  var placeOf = function (item, loc, doc) {
    var hit = function (p) { return p.loc === loc && (p.doc || null) === (doc || null); };
    return (item.align && item.align.places.filter(hit)[0]) || item.places.filter(hit)[0] || null;
  };
  var fixAt = function (fs, loc, doc) {
    for (var i = 0; i < fs.length; i++) if (fs[i].loc === loc && (fs[i].doc || null) === (doc || null)) return i;
    return -1;
  };
  // 고칠 자리 더하기·빼기 — 그 지적의 자리만. 맞출 글이 있는 자리면 수정 전 = 그 자리의 원래 글, 기준과 다르면 수정 후 = 기준
  S.toggleFix = function (rec, item, loc, doc, on, now) {
    var x = rec.decisions[item.key];
    if (!x || x.choice !== '자체수정') return false;
    var p = placeOf(item, loc, doc);
    if (!p) return false;
    var fs = S.fixesOf(x), at = fixAt(fs, loc, doc);
    if (on) {
      if (at >= 0) return false;
      var a = item.align, t = a ? (p.text || '') : '';
      fs.push({ loc: loc, doc: doc || null, before: t, after: a && a.ref != null && S.form(t) !== a.ref ? a.ref : '' });
    } else {
      if (at < 0) return false;
      fs.splice(at, 1);
    }
    setFixes(x, fs, now);
    return true;
  };

  // 맞출 글 고르기(기준이 없는 1:1 지적) — 고른 글과 글이 다른 자리마다(원래 글 → 고른 글)
  S.alignTo = function (rec, item, text, now) {
    var x = rec.decisions[item.key], a = item.align;
    if (!x || x.choice !== '자체수정' || !a || a.options.indexOf(text) < 0) return false;
    setFixes(x, a.places.filter(function (p) { return S.form(p.text) !== text; })
      .map(function (p) { return { loc: p.loc, doc: p.doc || null, before: p.text, after: text }; }), now);
    return true;
  };

  // 지금 결과에 맞춘다(판이 바뀜) — 지적의 자리가 이제 없으면 지금의 첫 다른 쪽 자리로, 자체수정의 고칠 자리 가운데 없어진 곳은 버리고
  // 다 빠지면 처음처럼 다시 채운다(다른 자리에 몰래 적용하지 않음). 고친 결정 수
  S.refresh = function (rec, items) {
    var n = 0;
    items.forEach(function (it) {
      var x = rec.decisions[it.key];
      if (!x) return;
      var changed = false, fs = S.fixesOf(x);       // 예전 꼴의 고칠 자리는 x.loc 이다 — 바꾸기 전에 읽는다
      if (it.loc && x.loc && !placeOf(it, x.loc, x.doc)) {
        x.loc = it.loc; if (it.doc) x.doc = it.doc; else delete x.doc;
        changed = true;
      }
      if (x.choice === '자체수정') {
        // 자리를 모르는 줄(자리 없는 지적, 옛 파일)은 그대로 둔다
        var keep = fs.filter(function (f) { return !f.loc || placeOf(it, f.loc, f.doc); });
        if (keep.length !== fs.length) { setFixes(x, keep.length ? keep : startFixes(it)); changed = true; }
        else if (changed) setFixes(x, fs);           // 예전 꼴이면 지금 고칠 자리를 fixes 로 굳힌다
      }
      if (changed) n++;
    });
    return n;
  };

  S.tally = function (items, rec) {
    var n = { total: items.length, O: 0, self: 0, into: 0, X: 0, none: 0 };
    items.forEach(function (it) {
      var x = rec.decisions[it.key], c = x && x.choice;
      if (c === '검토사항O') n.O++; else if (c === '자체수정') n.self++; else if (c === '포함') n.into++; else if (c === '검토사항X') n.X++; else n.none++;
    });
    return n;
  };

  // 대표 없는 포함 — units = [{dk, items, rec, (file)}](묶음의 문서마다, file = 그 문서의 파일 이름 map.file.name).
  // 포함이 가리킨 문서(units 에서 dk 가 into.doc 인 것)·체크의 지적 가운데 검토사항O·자체수정인 것이 없으면 대표 없음(가리킨 문서가 units 에 없어도).
  // 포함한 지적이 그 체크와 같은 자리를 가리켰으면(overlap.same 에 그 문서 파일·체크가 있음) 같은 자리의 지적만 본다 — 다른 칸의 지적이
  // 검토사항O 여도 이 자리의 문제는 의견서에 안 나가서(최종 검토). 같은 자리가 없거나(손으로 고름) file 을 모르면(옛 호출) 체크 단위.
  // → [{dk, key, into, (same: true — 같은 자리로 가렸음)}]
  S.loose = function (units) {
    var out = [];
    units.forEach(function (u) {
      u.items.forEach(function (it) {
        var x = u.rec.decisions[it.key];
        if (!x || x.choice !== S.INTO || !x.into) return;
        var head = false, same = false;
        units.forEach(function (v) {
          if (v.dk !== x.into.doc) return;
          var fis = null;                              // 같은 자리를 가리킨 대표 체크의 지적 차례들, 없으면 체크 단위
          ((v.file && it.overlap && it.overlap.same) || []).forEach(function (g) {
            if (g.doc === v.file && g.check === x.into.check) fis = g.fis;
          });
          if (fis) same = true;
          v.items.forEach(function (h) {
            var y = v.rec.decisions[h.key];
            if (h.check === x.into.check && (!fis || fis.indexOf(h.fi) >= 0) && y && (y.choice === '검토사항O' || y.choice === '자체수정')) head = true;
          });
        });
        if (head) return;
        var e = { dk: u.dk, key: it.key, into: { doc: x.into.doc, check: x.into.check } };
        if (same) e.same = true;
        out.push(e);
      });
    });
    return out;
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
  var fixKey = function (fs) { return fs.map(function (f) { return (f.loc || '') + '\u0001' + (f.doc || ''); }).join('\u0002'); };
  var blank = function (fs) { return fs.every(function (f) { return !f.before && !f.after; }); };
  function cmpFixes(fa, fb) {
    if (fixKey(fa) === fixKey(fb)) {
      var fill = false;
      for (var i = 0; i < fa.length; i++) {
        for (var j = 0; j < FIX.length; j++) {
          var x = fa[i][FIX[j]], y = fb[i][FIX[j]];
          if (x === y) continue;
          if (x && y) return 'conflict';
          fill = true;
        }
      }
      return fill ? 'fill' : 'same';
    }
    if (blank(fb)) return 'same';                    // 저쪽이 비었으면 내 것
    if (blank(fa)) return 'fill';                    // 내 것이 비었으면 저쪽
    return 'conflict';
  }
  function mergeFixes(fa, fb) {
    if (fixKey(fa) !== fixKey(fb)) return blank(fa) ? copy(fb) : fa;
    return fa.map(function (f, i) { var g = copy(f); FIX.forEach(function (k) { if (!g[k] && fb[i][k]) g[k] = fb[i][k]; }); return g; });
  }
  function compare(a, b) {
    if (a.choice !== b.choice) return 'conflict';
    if (a.choice === S.INTO) {
      var ai = a.into || {}, bi = b.into || {};
      if (ai.doc !== bi.doc || ai.check !== bi.check) return 'conflict';
    }
    var fill = false;
    for (var i = 0; i < TEXTS.length; i++) {
      var x = a[TEXTS[i]] || '', y = b[TEXTS[i]] || '';
      if (x === y) continue;
      if (x && y) return 'conflict';
      fill = true;
    }
    if (a.choice === '자체수정') {
      var c = cmpFixes(S.fixesOf(a), S.fixesOf(b));
      if (c === 'conflict') return c;
      if (c === 'fill') fill = true;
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
        if (c === 'fill') {
          TEXTS.forEach(function (f) { if (!m[f] && t[f]) m[f] = t[f]; });
          if (m.choice === '자체수정') setFixes(m, mergeFixes(S.fixesOf(m), S.fixesOf(t)));
        } else if (c === 'conflict') conflicts.push({ doc: dk, key: k, mine: copy(m), theirs: t });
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
    return { qmo_selection: 2, made: now, docs: docs };
  };

  // 선별 파일(판 1·2) → 저장소. 꼴이 다르면 오류, 모르는 값의 결정과 into 없는 포함은 버린다
  S.fromFile = function (obj) {
    if (!obj || (obj.qmo_selection !== 1 && obj.qmo_selection !== 2) || !obj.docs || typeof obj.docs !== 'object') throw new Error('선별 파일이 아닙니다');
    var docs = {};
    Object.keys(obj.docs).forEach(function (dk) {
      var src = obj.docs[dk] || {}, D = {};
      Object.keys(src.decisions || {}).forEach(function (k) {
        var x = src.decisions[k];
        if (!x || S.ALL.indexOf(x.choice) < 0) return;
        if (x.choice === S.INTO && !(x.into && x.into.doc && x.into.check)) return;
        D[k] = copy(x);
      });
      docs[dk] = { name: src.name || dk, decisions: D };
    });
    return { docs: docs };
  };
})();
