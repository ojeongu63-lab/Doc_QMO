// 의견서 화면 계산 — 화면(DOM) 없이 값만 다룬다. 화면 쪽은 opinion.js. 시험: tests/js/opinion_core.test.js (node v10 으로 돌아서 옛 문법만)
// 구역·행·줄은 서버(opinion/rows.py 머리말)가 만들고, item(지적 하나)은 아래 request 가 만든다. 행에 화면이 덧붙이는 것: edited(고친 글), prev(전에 고친 글)
// 브라우저 저장 꼴: {docs: {문서번호: {rows: {행 열쇠: {keys, together, targets, count, lines: {줄 열쇠: 줄}, edited, seen}}}}, reviewee, date}
//   seen = 행 열쇠가 바뀌어 짝을 잃은 고친 글을 검토자가 이미 봄(그 글이 보인 행을 고침) — 다시 '전에 고친 글'로 보이지 않는다
// 서버가 행에 싣는 것(opinion/rows.py): group(체크가 여러 행으로 나뉘었을 때의 문제 종류), count(지적 수), targets(요약 행의 '(대상) …')
//   화면이 행에 다는 표시: dirty(이 화면에서 글을 고침), reset('되돌리기'를 누름) — 저장은 이 둘이 있는 행의 고친 글만 바꾼다
//   행은 문서마다 저장한다 — 기본설계서 하나가 두 묶음에 들어도 그 구역의 행은 한 벌
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  var O = QMO.opn = {};
  var copy = function (x) { return JSON.parse(JSON.stringify(x)); };
  var keysOf = function (r) { return r.lines.map(function (l) { return l.key; }); };
  var same = function (a, b) { return !!a && !!b && a.length === b.length && a.every(function (x, i) { return x === b[i]; }); };
  // 행 열쇠 '문서번호|opinion|체크(|문제 종류)' → '문서번호|opinion|체크' — 문서번호·체크 번호에는 '|' 가 없다(종류 글에는 있을 수 있다)
  var checkOf = function (key) { return String(key).split('|').slice(0, 3).join('|'); };

  // 묶음 문서들(DOCS 항목, 차례대로)과 선별 기록 → 서버에 보낼 {docs, items, folds} 와 넣지 않은 것 수
  // '포함' 지적은 items 에 넣지 않고 folds 로(대표 행에 '함께 검출' 문장이 붙는다). skipped.into = 포함 수, skipped.loose = 대표 없는 포함 수
  // 대표 없는 포함(S.loose)은 folds 에도 싣지 않는다 — 대표 행에 그 자리의 문제가 없는데 '함께 해결됩니다'가 붙지 않게(최종 검토)
  // item 열쇠 = 문서번호 + '#' + 선별 열쇠(공통 체크는 두 문서에 같은 열쇠가 나올 수 있어서). sel_key·ci·fi 는 화면이 지적으로 갈 때 쓴다
  O.request = function (list, recOf) {
    var S = QMO.sel, docs = [], items = [], folds = [], skipped = { none: 0, X: 0, gone: 0, waiting: 0, into: 0, loose: 0 };
    var units = list.map(function (d) {
      var dk = S.docKey(d);
      return { dk: dk, items: S.items(d), rec: recOf(dk) || { decisions: {} }, file: (d.map && d.map.file && d.map.file.name) || null };
    });
    var loose = S.loose(units), off = {};
    loose.forEach(function (x) { off[x.dk + '\u0001' + x.key] = true; });
    list.forEach(function (d, i) {
      var f = (d.map && d.map.file) || {}, u = units[i], dk = u.dk, rec = u.rec;
      docs.push({ path: d.path || '', file: f.name || '', docno: dk, title: f.title || '', kind: (d.map && d.map.kind) || null, name: d.name });
      u.items.forEach(function (it) {
        var x = rec.decisions[it.key];
        if (!x) { skipped.none++; return; }
        if (x.choice === '검토사항X') { skipped.X++; return; }
        var r = d.checks[it.ci];
        if (x.choice === S.INTO) {
          skipped.into++;
          if (!x.into || off[dk + '\u0001' + it.key]) return;
          var j = -1;
          list.forEach(function (e, n) { if (j < 0 && S.docKey(e) === x.into.doc) j = n; });
          folds.push({ doc: i, check: it.check, check_name: r.name || it.check, into_doc: j, into_check: x.into.check });
          return;
        }
        var self = x.choice === '자체수정';
        var item = { key: dk + '#' + it.key, sel_key: it.key, doc: i, ci: it.ci, fi: it.fi, check: it.check, check_name: r.name || it.check,
                     choice: x.choice, note: x.note || '', loc: it.loc,
                     title: it.title, message: it.message, places: copy(r.findings[it.fi].places || []) };
        if (self) item.fixes = S.fixesOf(x);           // 고칠 자리마다 수정 전·후(예전 꼴 결정도 한 줄로)
        items.push(item);
      });
      var o = S.orphans(d, rec);
      skipped.gone += o.gone.length; skipped.waiting += o.waiting;
    });
    skipped.loose = loose.length;
    return { docs: docs, items: items, folds: folds, skipped: skipped };
  };

  // 에이전트에게 보낼 줄 — 검토 의견 행의 줄마다 item + 틀 줄 + 그 행 머리. only = 그 행만
  O.facts = function (sections, items, only) {
    var by = {}, out = [];
    items.forEach(function (x) { by[x.key] = x; });
    sections.forEach(function (s) {
      s.rows.forEach(function (r) {
        if (r.kind !== 'opinion' || (only && r.key !== only) || r.targets) return;     // 요약 행의 예시는 코드가 만든 줄 — 에이전트가 쓰지 않는다
        r.lines.forEach(function (ln) {
          var it = by[ln.key];
          if (it) out.push(Object.assign({}, it, { template: ln.template, head: r.head }));
        });
      });
    });
    return out;
  };

  // 질의 칸 글(첫 줄 빼고). 요약 행(서버가 targets '(대상) …' 를 실은 행)은 줄이 예시 하나 — 줄 앞의 '- ' 대신 '(예) ', 그 다음에 대상 줄
  O.body = function (r) {
    if (!r.targets) return [r.head].concat(r.lines.map(function (l) { return l.text; })).concat([r.together, r.request])
      .filter(function (x) { return x; }).join('\n');
    // 요약 행 — 수기 의견서처럼: 문제와 요청을 한 문단으로, 그 아래 (예) 한 줄과 (대상) 줄
    var lines = r.lines.map(function (l) { return '(예) ' + String(l.text || '').replace(/^-\s*/, ''); });
    return [[r.head, r.request].filter(function (x) { return x; }).join(' ')].concat(lines).concat([r.targets, r.together])
      .filter(function (x) { return x; }).join('\n');
  };
  O.ymd = function (s) { return String(s || '').replace(/\D/g, ''); };
  // 질의 칸 글 — 첫 줄 '(YYYYMMDD, 검토기관)' 은 늘 화면 값으로, 그 아래는 고친 글이 있으면 그것
  O.compose = function (r, date, org) {
    return '(' + date + ', ' + (org || '{{검토기관명}}') + ')\n' + (r.edited != null ? r.edited : O.body(r));
  };

  var put = function (ln, o) {
    return Object.assign({}, ln, { text: o.source === 'agent' ? o.text : ln.template, source: o.source,
                                   reason: o.reason || '', looked: (o.looked || []).slice() });
  };
  // 에이전트 결과를 줄에 넣는다 — 고친 행의 글(edited)은 건드리지 않는다. 바뀐 줄 수
  O.apply = function (sections, lines) {
    var n = 0;
    sections.forEach(function (s) {
      s.rows.forEach(function (r) {
        r.lines = r.lines.map(function (ln) { var o = lines[ln.key]; if (!o) return ln; n++; return put(ln, o); });
      });
    });
    return n;
  };

  // 저장된 것과 합친다 — 줄은 메모와 틀 줄이 같을 때만(틀 줄이 바뀌었으면 문서 판이 바뀐 것 — 옛 판에서 대조한 줄은 버림)
  // 전에 받은 에이전트 결과(성공·실패 까닭)를, 고친 글은 그 행의 줄 묶음과 '함께 검출' 문장(together)·대상 줄(targets)이 같을 때만(옛 기록은 빈 글).
  // 요약 행은 줄이 예시 하나뿐이라 줄 묶음만 보면 대상이 늘거나 준 것을 모른다 — targets 와 지적 수(count, 옛 기록에는 없어 견주지 않음)로 안다.
  // 줄 묶음이 바뀌었으면 고친 글은 prev(전에 고친 글)로 보인다
  O.merge = function (sections, store) {
    var docs = (store && store.docs) || {};
    sections.forEach(function (s) {
      var sv = (docs[s.docno] && docs[s.docno].rows) || {}, live = {}, first = {};
      s.rows.forEach(function (r) {
        live[r.key] = true;
        if (r.kind === 'opinion' && !first[checkOf(r.key)]) first[checkOf(r.key)] = r;
      });
      s.rows.forEach(function (r) {
        r.edited = null; r.prev = null; r.dirty = false; r.reset = false; r.orphans = null;
        var x = sv[r.key];
        if (!x) return;
        r.lines = r.lines.map(function (ln) {
          var o = x.lines && x.lines[ln.key];
          if (!o || (o.note || '') !== (ln.note || '') || (o.template || '') !== (ln.template || '') ||
              (o.source !== 'agent' && !o.reason)) return ln;
          return put(ln, o);
        });
        if (x.edited != null) {
          var kept = same(x.keys, keysOf(r)) && (x.together || '') === (r.together || '') && (x.targets || '') === (r.targets || '') &&
                     (x.count == null || r.count == null || x.count === r.count);
          if (kept) r.edited = x.edited; else r.prev = x.edited;
        }
      });
      // 짝 잃은 고친 글 — 체크가 문제 종류로 여러 행이 되거나 다시 한 행이 되면 행 열쇠가 바뀐다. 말없이 사라지지 않게
      // 같은 체크의 첫 행에 '전에 고친 글'로 보인다. 그 행을 고치면(remember) 본 것으로 적어 더 보이지 않는다 — 기록은 남겨, 제 행이 돌아오면 살아난다
      Object.keys(sv).forEach(function (k) {
        var x = sv[k], r = first[checkOf(k)];
        if (live[k] || !r || !x || x.edited == null || x.seen || k.split('|')[1] !== 'opinion') return;
        r.prev = r.prev != null ? r.prev + '\n\n' + x.edited : x.edited;
        (r.orphans = r.orphans || []).push(k);
      });
    });
    return sections;
  };

  // 보이는 행을 저장 꼴로 — 다른 행은 그대로 둔다. 줄은 늘 더한다. 고친 글은 이 화면에서 고쳤거나(dirty) 되돌린(reset) 행만 바꾼다 —
  // 그 밖의 행은 저장된 고친 글과 그 줄 묶음을 그대로 둔다(다른 묶음·탭에서 고친 글, 선별이 바뀌어 prev 로 보이는 글을 지우지 않게)
  O.remember = function (store, sections) {
    store.docs = store.docs || {};
    sections.forEach(function (s) {
      var d = store.docs[s.docno] || (store.docs[s.docno] = { rows: {} });
      s.rows.forEach(function (r) {
        var old = d.rows[r.key], lines = {};
        if (old && old.lines) Object.keys(old.lines).forEach(function (k) { lines[k] = old.lines[k]; });
        r.lines.forEach(function (ln) { lines[ln.key] = copy(ln); });
        var x = { keys: keysOf(r), together: r.together || '', targets: r.targets || '', count: r.count != null ? r.count : null,
                  lines: lines, edited: r.edited != null ? r.edited : null };
        if (!r.dirty && !r.reset && old) {
          x.keys = old.keys; x.together = old.together || ''; x.targets = old.targets || ''; x.count = old.count != null ? old.count : null; x.edited = old.edited;
        }
        if ((r.dirty || r.reset) && r.orphans) r.orphans.forEach(function (k) { if (d.rows[k]) d.rows[k].seen = true; });
        d.rows[r.key] = x;
      });
    });
    return store;
  };

  // 화면 숫자 — 검토 의견 행의 줄만 센다(마이너·의견 없음 행은 에이전트가 쓰지 않음)
  O.tally = function (sections) {
    var n = { agent: 0, failed: 0, template: 0, edited: 0 };
    sections.forEach(function (s) {
      s.rows.forEach(function (r) {
        if (r.edited != null) n.edited++;
        if (r.kind !== 'opinion') return;
        r.lines.forEach(function (l) {
          if (l.source === 'agent') n.agent++;
          else { n.template++; if (l.reason) n.failed++; }
        });
      });
    });
    return n;
  };

  // 엑셀 요청 — 화면에서 본 글 그대로. 구역마다 docno·kind·pair 도 — 서버가 파일 속성에 적어 종합(12-03)이 문서 번호·짝을 안다
  //   pair: 기본설계서는 자기 번호, 상세설계서는 같은 묶음의 기본설계서 번호(없으면 빈 글), 그 밖은 빈 글
  O.payload = function (sections, date, org, reviewee) {
    var an = sections.filter(function (s) { return s.kind === 'AN'; })[0];
    return { org: org || '', reviewee: reviewee || '', sections: sections.map(function (s) {
      var kind = s.kind === 'AN' || s.kind === 'DS' ? s.kind : '';
      var pair = kind === 'AN' ? s.docno : kind === 'DS' && an ? an.docno : '';
      return { title: s.title, docno: s.docno || '', kind: kind, pair: pair || '',
               rows: s.rows.map(function (r) { return { no: r.no, text: O.compose(r, date, org), state: r.state }; }) };
    }) };
  };
  O.fileName = function (sections, date) {
    return '검토의견서_' + sections.map(function (s) { return s.docno; }).join('_') + '_' + date + '.xlsx';
  };
})();
