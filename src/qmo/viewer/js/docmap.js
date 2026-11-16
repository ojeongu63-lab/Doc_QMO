// ② 문서 지도 — src/qmo/ids.py 와 src/qmo/docmap/build.py 를 JavaScript 로 옮긴 것.
// 두 쪽 결과가 같은지는 tests/test_js_parity.py 가 본다. 파이썬 쪽을 고치면 이 파일도 같이 고친다.
// 설정값(CFG)은 src/qmo/config.toml 을 그대로 JSON 으로 받아 쓴다.
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  // ---------------------------------------------------------------- ids.py
  var RE_ID = /(?<![A-Za-z0-9])((?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3})(?:\s*~\s*(\d{3}))?/g;
  var RE_TBD = /TBD|TODO|미정(?!의)|추후\s*작성/;
  var RE_TITLE_ID = /^(.*?)\s*\[\s*(?:ID\s*:\s*)?([^\]]*?)\s*\]\s*$/;
  var RE_DOCNO = /(?<![A-Za-z0-9-])[A-Z]{2,}-[A-Z]{2}-\d{3}(?!\d)/;
  var RE_VERSION = /[_\s]v(\d+)[._](\d+)/i;

  var K = function (s) { return (s || '').replace(/\s+/g, ''); };
  var pad3 = function (n) { return ('00' + n).slice(-3); };

  function idsIn(text) {
    var out = [], m;
    RE_ID.lastIndex = 0;
    while ((m = RE_ID.exec(text || ''))) {
      var first = m[1], end = m[2];
      out.push(first);
      if (end) {
        var head = first.slice(0, -3), start = parseInt(first.slice(-3), 10), stop = parseInt(end, 10);
        if (stop > start) for (var n = start + 1; n <= stop; n++) out.push(head + pad3(n));
      }
    }
    return out.filter(function (x, i) { return out.indexOf(x) === i; });
  }
  var rqList = function (text) { return idsIn(text).filter(function (i) { return i.indexOf('RQ-') === 0; }); };
  var hasTbd = function (text) { return RE_TBD.test(text || ''); };
  var kindOf = function (id) { var p = id.split('-'); return p.length > 1 ? p[1] : ''; };

  function readTitle(title) {
    var t = (title || '').trim();
    var m = RE_TITLE_ID.exec(t);
    if (m) {
      var found = idsIn(m[2]);
      if (found.length) return [m[1].trim(), found[0]];
    }
    var f2 = idsIn(t);
    return [t, f2.length ? f2[0] : null];
  }

  function fileInfo(filename) {
    var base = (filename || '').replace(/^\(.*?\)\s*/, '');
    var d = RE_DOCNO.exec(base), v = RE_VERSION.exec(base);
    return { name: filename, docno: d ? d[0] : null, version: v ? v[1] + '.' + v[2] : null };
  }

  QMO.ids = { idsIn: idsIn, rqList: rqList, hasTbd: hasTbd, kindOf: kindOf, readTitle: readTitle, fileInfo: fileInfo, K: K };

  // ---------------------------------------------------------------- 표 다루기
  function cellAt(t, r, c) {
    if (r >= t.rows || c >= t.cols) return null;
    var i = t.grid[r][c];
    return i === null ? null : t.cells[i];
  }
  function cellText(t, r, c) { var x = cellAt(t, r, c); return x ? x.text : ''; }
  function cellLoc(t, x) { return t.loc + '/r' + x.r + 'c' + x.c; }
  function rowCells(t, r) {
    var seen = {}, out = [];
    for (var c = 0; c < t.cols; c++) {
      var i = t.grid[r][c];
      if (i !== null && !seen[i]) { seen[i] = true; out.push(t.cells[i]); }
    }
    return out;
  }
  function isGroupRow(t, r) { return t.cols > 1 && rowCells(t, r).length === 1; }
  function isLabelCell(x, CFG) {
    return !!(x && (x.bg || x.bold) && x.text.trim() && x.text.trim().length <= CFG.items.label_max_len);
  }
  function wordsHit(word, textK) {
    var toks = word.split(/\s+/).filter(function (x) { return x; }), pos = 0;
    for (var i = 0; i < toks.length; i++) {
      var at = textK.indexOf(K(toks[i]), pos);
      if (at < 0) return false;
      pos = at + K(toks[i]).length;
    }
    return true;
  }
  function matchCols(t, specCols) {
    var header = rowCells(t, 0).map(function (x) { return [x.c, K(x.text)]; });
    var used = {}, cols = {}, why = {};
    Object.keys(specCols).forEach(function (key) {
      var words = specCols[key].map(K), hit = null, wi, hi;
      for (wi = 0; wi < words.length && !hit; wi++)
        for (hi = 0; hi < header.length && !hit; hi++)
          if (!used[header[hi][0]] && header[hi][1] === words[wi]) hit = header[hi];
      for (wi = 0; wi < words.length && !hit; wi++)
        for (hi = 0; hi < header.length && !hit; hi++)
          if (!used[header[hi][0]] && words[wi] && header[hi][1].indexOf(words[wi]) >= 0) hit = header[hi];
      if (hit) { used[hit[0]] = true; cols[key] = hit[0]; why[key] = hit[1]; }
    });
    return [cols, why];
  }
  var colName = function (CFG, key) { return Object.prototype.hasOwnProperty.call(CFG.column_names, key) ? CFG.column_names[key] : key; };

  // ---------------------------------------------------------------- 지도 만들기
  QMO.buildMap = function (doc, filename, CFG) {
    var blocks = doc.blocks;
    var m = { kind: null, kind_how: '', file: fileInfo(filename), sections: [], tables: {}, missing: [], lists: {},
      items: {}, other_tables: [], labels: {}, summary: {} };
    var roleOf = {};
    function label(loc, text, cat) { (m.labels[loc] = m.labels[loc] || []).push({ text: text, cat: cat }); }

    // 장절
    blocks.forEach(function (b) {
      if (b.type === 'heading') {
        var nt = readTitle(b.text);
        m.sections.push({ loc: b.loc, number: b.number, level: b.level, title: b.text, name: nt[0], id: nt[1] });
      }
    });

    // 문서 종류
    (function () {
      var n = { RQ: 0, DS: 0 };
      m.sections.forEach(function (s) { if (s.id) n[s.id.slice(0, 2)] += 1; });
      var pre = CFG.kind.own_prefix;
      if (n.RQ !== n.DS) {
        m.kind = n.RQ > n.DS ? 'AN' : 'DS';
        m.kind_how = '장절 제목의 식별자 — ' + pre.AN + ' ' + n.RQ + '개, ' + pre.DS + ' ' + n.DS + '개';
        return;
      }
      var docno = m.file.docno || '';
      var kinds = ['AN', 'DS'];
      for (var i = 0; i < kinds.length; i++) {
        if (docno.indexOf('-' + kinds[i] + '-') >= 0) { m.kind = kinds[i]; m.kind_how = '파일 이름의 문서번호 ' + docno; return; }
      }
      m.kind_how = '장절 제목의 식별자도, 파일 이름의 문서번호도 없어 알 수 없음';
    })();
    var kind = m.kind;

    function tablesWithContext() {
      var out = [], sec = null, prev = '';
      blocks.forEach(function (b, idx) {
        if (b.type === 'heading') { sec = b; prev = ''; }
        else if (b.type === 'paragraph') prev = b.text;
        else if (b.type === 'table') out.push([b, sec, prev, idx]);
      });
      return out;
    }
    function roleLabel(role) {
      var lab = CFG.tables[role].label;
      return Object.prototype.hasOwnProperty.call(lab, kind || '') ? lab[kind] : lab[Object.keys(lab)[0]];
    }

    function readRows(role, t, cols, name) {
      var rows = [];
      for (var r = 1; r < t.rows; r++) {
        if (isGroupRow(t, r)) {
          var g = rowCells(t, r)[0];
          rows.push({ row: r + 1, group: g.text });
          label(cellLoc(t, g), name + ' ' + (r + 1) + '행 — 구분행', 'list');
          continue;
        }
        var row = { row: r + 1 };
        Object.keys(cols).forEach(function (key) {
          var x = cellAt(t, r, cols[key]);
          var text = x ? x.text : '';
          row[key] = text;
          if (key === 'id' || key === 'ds') row[key + '_ids'] = idsIn(text);
          if (key === 'rq') { row.rq_ids = rqList(text); row.rq_tbd = hasTbd(text) && !row.rq_ids.length; }
          if (!x) return;
          var meaning = '';
          if (key === 'rq') meaning = row.rq_ids.length ? ' → 요구사항 ' + row.rq_ids.join(', ') : row.rq_tbd ? ' → TBD' : ' → (요구사항 ID 없음)';
          label(cellLoc(t, x), name + ' ' + (r + 1) + '행 · ' + colName(CFG, key) + meaning, key === 'rq' ? 'cite' : 'list');
        });
        rows.push(row);
      }
      return rows;
    }

    function assign(role, t, cols, how, sec) {
      var name = roleLabel(role);
      if (m.tables[role]) { label(t.loc, name + '로 보이는 표가 또 있음 — 첫 표만 씀', 'warn'); return; }
      roleOf[t.loc] = role;
      m.tables[role] = { loc: t.loc, label: name, how: how, section: sec ? sec.number : '', cols: Object.assign({}, cols), rows: t.rows };
      label(t.loc, '표 역할: ' + name, 'role');
      label(t.loc, '알아본 까닭: ' + how, 'how');
      Object.keys(cols).forEach(function (key) {
        label(cellLoc(t, cellAt(t, 0, cols[key])), name + "의 '" + colName(CFG, key) + "' 칸 머리글", 'head');
      });
      m.lists[role] = readRows(role, t, cols, name);
    }

    // 표 역할
    tablesWithContext().forEach(function (e) {
      var t = e[0], sec = e[1], prev = e[2];
      var ctxTitle = sec ? sec.text : '';
      var tk = K(ctxTitle), pk = K(prev);
      var header = rowCells(t, 0).map(function (x) { return K(x.text); }).join(' ');
      var order = CFG.roles.order;
      for (var oi = 0; oi < order.length; oi++) {
        var role = order[oi], spec = CFG.tables[role];
        if (kind && spec.docs.indexOf(kind) < 0) continue;
        var cols = matchCols(t, spec.cols)[0];
        if (!spec.need.every(function (n) { return Object.prototype.hasOwnProperty.call(cols, n); })) continue;
        var swT = spec.section_words.find(function (w) { return wordsHit(w, tk); }) || null;
        var swP = swT ? null : (spec.section_words.find(function (w) { return wordsHit(w, pk); }) || null);
        var hw = spec.header_words.find(function (w) { return header.indexOf(K(w)) >= 0; }) || null;
        if (!(swT || swP || hw)) continue;
        var how = swT ? "앞 장절 '" + ctxTitle + "'의 낱말 '" + swT + "'"
          : swP ? "표 앞 문단의 낱말 '" + swP + "'" : "머리글의 낱말 '" + hw + "'";
        how += ' + 머리글 칸 ' + Object.keys(cols).map(function (k) { return "'" + cellText(t, 0, cols[k]) + "'"; }).join(', ');
        assign(role, t, cols, how, sec);
        break;
      }
    });
    (CFG.expected[kind || ''] || []).forEach(function (role) {
      if (m.tables[role]) return;
      var spec = CFG.tables[role];
      m.missing.push({ role: role, label: roleLabel(role), optional: CFG.expected.optional.indexOf(role) >= 0,
        why: '앞 장절 제목에 ' + spec.section_words.map(function (w) { return "'" + w + "'"; }).join(' 또는 ')
          + '의 낱말이 차례대로 들어 있고 머리글에 ' + spec.need.map(function (n) { return "'" + colName(CFG, n) + "'"; }).join(', ')
          + ' 칸이 있는 표를 찾지 못함' });
    });

    // 항목 사전
    function readItemTable(it, t) {
      var id = it.id;
      it.table = t.loc;
      roleOf[t.loc] = 'item';
      label(t.loc, it.what + ' ' + id + ' 의 항목 표', 'item');
      var styled = t.cells.some(function (x) { return isLabelCell(x, CFG); });
      var srcWords = CFG.items.source_labels.map(K);
      for (var r = 0; r < t.rows; r++) {
        var cells = rowCells(t, r);
        for (var j = 0; j < cells.length; j++) {
          var x = cells[j];
          var lab = styled ? isLabelCell(x, CFG) : (x.c === 0 && t.cols >= 2);
          if (!lab || j + 1 >= cells.length) continue;
          var v = cells[j + 1];
          if (styled && isLabelCell(v, CFG)) continue;
          var key = x.text.trim();
          if (Object.prototype.hasOwnProperty.call(it.fields, key)) continue;
          it.fields[key] = { text: v.text, loc: cellLoc(t, v), label_loc: cellLoc(t, x) };
          label(cellLoc(t, x), id + " 항목 표의 칸 이름 '" + key + "'", 'field');
          if (srcWords.indexOf(K(key)) >= 0) {
            var rq = rqList(v.text), state, meaning;
            if (!v.text.trim()) { state = '빈칸'; meaning = ' → (빈칸)'; }
            else if (hasTbd(v.text) && !rq.length) { state = 'TBD'; meaning = ' → TBD'; }
            else { state = '있음'; meaning = rq.length ? ' → 요구사항 ' + rq.join(', ') : ' → (요구사항 ID 없는 글)'; }
            it.source = { text: v.text, loc: cellLoc(t, v), rq_ids: rq, state: state };
            label(cellLoc(t, v), id + ' 의 출처' + meaning, 'source');
          } else {
            label(cellLoc(t, v), id + " 의 '" + key + "'", 'field');
          }
        }
      }
      if (id.indexOf('DS-') === 0) {
        var nx = cellAt(t, 0, 1);
        if (nx) { it.table_name = nx.text; label(cellLoc(t, nx), id + ' 의 이름(항목 표 첫 행 둘째 칸)', 'item'); }
      } else {
        var names = CFG.items.an_name_labels.map(K);
        var hitKey = Object.keys(it.fields).find(function (k) { return names.indexOf(K(k)) >= 0; });
        if (hitKey !== undefined) it.table_name = it.fields[hitKey].text;
      }
    }
    var itemWord = CFG.kind.item_name;
    var heads = [];
    blocks.forEach(function (b, i) { if (b.type === 'heading') heads.push(i); });
    heads.forEach(function (hi, n) {
      var h = blocks[hi];
      var nt = readTitle(h.text), name = nt[0], id = nt[1];
      if (!id) return;
      var what = id.indexOf('RQ-') === 0 ? itemWord.AN : itemWord.DS;
      var end = n + 1 < heads.length ? heads[n + 1] : blocks.length;
      var table = blocks.slice(hi + 1, end).find(function (b) { return b.type === 'table' && !roleOf[b.loc]; }) || null;
      if (m.items[id]) {
        m.items[id].dup = (m.items[id].dup || 1) + 1;
        label(h.loc, what + ' ' + id + ' 의 장절 제목이 또 나옴 — 첫 장절만 씀', 'warn');
        return;
      }
      var it = { id: id, kind: kindOf(id), what: what, name: name, number: h.number, section_loc: h.loc,
        table: null, table_name: null, fields: {}, source: null };
      label(h.loc, what + ' ' + id + " 의 장절 제목 · 이름 '" + name + "'", 'item');
      if (table) readItemTable(it, table);
      m.items[id] = it;
    });

    // 그 밖의 표
    var cite = CFG.trace.cite_columns.map(K);
    tablesWithContext().forEach(function (e) {
      var t = e[0], sec = e[1];
      if (roleOf[t.loc]) return;
      var col = rowCells(t, 0).find(function (x) { return cite.some(function (w) { return K(x.text).indexOf(w) >= 0; }); });
      if (col) {
        m.other_tables.push({ loc: t.loc, section: sec ? sec.number : '', cite_col: col.c });
        label(t.loc, "'관련 요구사항' 칸이 있는 그 밖의 표 — 이 칸의 요구사항도 인용으로 읽는다", 'role');
        label(cellLoc(t, col), "인용으로 읽는 '관련 요구사항' 칸", 'head');
      } else {
        label(t.loc, '알아본 역할 없음', 'none');
      }
    });

    // 요약
    var items = Object.keys(m.items).map(function (k) { return m.items[k]; });
    var own = CFG.kind.own_prefix[kind || ''] || '';
    var mine = items.filter(function (x) { return own && x.id.indexOf(own + '-') === 0; });
    var states = {};
    mine.forEach(function (x) {
      var st = x.table === null ? '항목 표 없음' : x.source === null ? '출처 칸 없음' : x.source.state;
      states[st] = (states[st] || 0) + 1;
    });
    m.summary = {
      sections: m.sections.length,
      tables: blocks.filter(function (b) { return b.type === 'table'; }).length,
      roles_found: Object.keys(m.tables).length,
      roles_missing: m.missing.filter(function (x) { return !x.optional; }).length,
      items: mine.length,
      items_with_table: mine.filter(function (x) { return x.table; }).length,
      source_states: states
    };
    return m;
  };
})();
