// ② 문서 지도 — src/qmo/ids.py 와 src/qmo/docmap/build.py 를 JavaScript 로 옮긴 것.
// 두 쪽 결과가 같은지는 tests/test_js_parity.py 가 본다. 파이썬 쪽을 고치면 이 파일도 같이 고친다.
// 설정값(CFG)은 src/qmo/config.toml 을 그대로 JSON 으로 받아 쓴다.
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  // ---------------------------------------------------------------- ids.py
  var RE_ID = /(?<![A-Za-z0-9])((?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3})(?:\s*~\s*((?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3}|\d{3})(?!\d))?/g;
  var RE_TBD = /TBD|TODO|미정(?!의)|추후\s*작성/;
  var RE_TITLE_ID = /^(.*?)\s*\[\s*(?:ID\s*:\s*)?([^\]]*?)\s*\]\s*$/;
  var RE_DOCNO = /(?<![A-Za-z0-9-])[A-Z]{2,}-[A-Z]{2}-\d{3}(?!\d)/;
  var RE_VERSION = /[_\s]v(\d+)[._](\d+)/i;
  var RE_VERSION_TAIL = /[_\s]v\d+[._]\d+.*$/i;
  var RE_DATE = /(\d{2,4})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})/;
  var RE_VER_NUM = /(\d+)\s*\.\s*(\d+)/;
  var RE_KIND_WORD = /(기본|상세)\s*설계서/g;
  var RE_CAND = /(?<![A-Za-z0-9-])((?:RQ|DS)-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)/g;
  var RE_GLUED = /[A-Za-z]+(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-[0-9]{3}(?![0-9])/g;
  var RE_REF = /^\s*\[(\d{2})\]/;
  var RE_COVER = /^\s*([^:：]{2,12}?)\s*[:：]\s*(.*)$/;
  var RE_GROUP_CODE = /\(\s*([A-Z]{2,3})\s*\)\s*$/;
  var RE_TOC_LINE = /^\s*(\d+(?:\.\d+)*)\.?\s+(.+?)(?:\s*\t\s*|\s*[.·…]{2,}\s*|\s+)(\d+)\s*$/;
  var RE_TOC_MARK = /^\s*<\s*(.+?)\s*>\s*$/;

  var K = function (s) { return (s || '').replace(/\s+/g, ''); };
  var pad3 = function (n) { return ('00' + n).slice(-3); };

  function span(first, end) {   // ids.py 의 _span — 펼친 식별자들만
    var head = first.slice(0, -3), start = parseInt(first.slice(-3), 10), whole = end.length > 3;
    if (whole && end.slice(0, -3) !== head) return [first, end];
    var stop = parseInt(end.slice(-3), 10);
    if (stop < start) return whole ? [first, end] : [first];
    var out = [];
    for (var n = start; n <= stop; n++) out.push(head + pad3(n));
    return out;
  }

  // 구분자 없이 이어진 식별자 사이에 띄어쓰기를 넣는다 — '…-002RQ-…' → '…-002 RQ-…' (공통-15 가 지적)
  var RE_UNGLUE = /([0-9]{3})(?=(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-[0-9]{3})/g;
  var RE_CONCAT = /(?<![A-Za-z0-9])(?:(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-[0-9]{3}(?:~[0-9]{3})?){2,}/g;
  var unglue = function (text) { return (text || '').replace(RE_UNGLUE, '$1 '); };
  function idsIn(text) {
    var out = [], m, t = unglue(text);
    RE_ID.lastIndex = 0;
    while ((m = RE_ID.exec(t))) out = out.concat(m[2] ? span(m[1], m[2]) : [m[1]]);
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

  var pad = function (n, w) { return String(n).padStart(w, '0'); };
  function parseDate(text) {
    var m = RE_DATE.exec(text || '');
    if (!m) return null;
    var y = parseInt(m[1], 10), mo = parseInt(m[2], 10), d = parseInt(m[3], 10);
    if (y < 100) y += 2000;
    return pad(y, 4) + '-' + pad(mo, 2) + '-' + pad(d, 2);
  }
  function parseVersion(text) {
    var m = RE_VER_NUM.exec(text || '');
    return m ? parseInt(m[1], 10) + '.' + parseInt(m[2], 10) : null;
  }
  function fileInfo(filename) {
    var base = (filename || '').replace(/^\(.*?\)\s*/, '');
    var d = RE_DOCNO.exec(base), v = RE_VERSION.exec(base);
    var title = base.replace(/\.hwpx?$/i, '');
    if (d) title = title.replace(d[0], '');
    title = title.replace(RE_VERSION_TAIL, '').replace(RE_KIND_WORD, '');
    title = title.replace(/[_\s]+/g, ' ').trim();
    return { name: filename, docno: d ? d[0] : null, version: v ? v[1] + '.' + v[2] : null, title: title || null };
  }

  QMO.ids = { idsIn: idsIn, rqList: rqList, hasTbd: hasTbd, kindOf: kindOf, readTitle: readTitle, fileInfo: fileInfo,
    parseDate: parseDate, parseVersion: parseVersion, K: K };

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
  function cellTables(x) {
    var norm = function (s) { return s.split(/\s+/).filter(function (w) { return w; }).join(' '); };
    return x.children.filter(function (b) { return b.type === 'table'; }).map(function (b) {
      var rows = [];
      for (var r = 0; r < b.rows; r++) rows.push(rowCells(b, r).map(function (y) { return norm(y.text); }));
      return rows;
    });
  }
  function pictureOnly(t) {
    var hasPic = function (blocks) {
      return blocks.some(function (b) {
        return b.type === 'image' || (b.type === 'table' && b.cells.some(function (c) { return hasPic(c.children); }));
      });
    };
    return !t.cells.some(function (c) { return c.text.trim(); }) && t.cells.some(function (c) { return hasPic(c.children); });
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
    var m = { kind: null, kind_how: '', target: false, file: fileInfo(filename), cover: {}, revision: null, pair: null,
      sections: [], kind_sections: {}, toc: null, refs: [], id_format: null, tbd: [], template_marks: [], id_marks: [], color_marks: [], id_concat: [], terms: null, tables: {}, missing: [], lists: {}, items: {}, other_tables: [],
      unknown_tables: [], labels: {}, summary: {} };
    var front = [];
    for (var fi = 0; fi < blocks.length && blocks[fi].type !== 'heading'; fi++) front.push(blocks[fi]);
    var roleOf = {};
    function label(loc, text, cat) { (m.labels[loc] = m.labels[loc] || []).push({ text: text, cat: cat }); }

    // 장절 — 위 장절, 부록인지, 제목 끝 종류 코드
    (function () {
      var stack = [], appWords = CFG.sections.appendix_words.map(K);
      blocks.forEach(function (b) {
        if (b.type !== 'heading') return;
        var nt = readTitle(b.text);
        while (stack.length && stack[stack.length - 1].level >= b.level) stack.pop();
        var parent = stack.length ? stack[stack.length - 1] : null;
        var topApp = appWords.some(function (w) { return K(b.text).indexOf(w) === 0; });
        var g = nt[1] ? null : RE_GROUP_CODE.exec(b.text);
        var code = g && !hasTbd(g[1]) ? g[1] : null;
        var s = { loc: b.loc, number: b.number, level: b.level, title: b.text, name: nt[0], id: nt[1],
          parent: parent ? parent.number : null, appendix: topApp || !!(parent && parent.appendix), group: code };
        m.sections.push(s);
        stack.push(s);
        if (topApp) label(b.loc, '부록 — 이 장절과 그 아래는 부록', 'info');
      });
    })();
    var secByLoc = {}, secByNumber = {};
    m.sections.forEach(function (s) {
      secByLoc[s.loc] = s;
      if (!Object.prototype.hasOwnProperty.call(secByNumber, s.number)) secByNumber[s.number] = s;
    });

    // 문서 종류
    (function () {
      var n = { RQ: 0, DS: 0 };
      m.sections.forEach(function (s) { if (s.id) n[s.id.slice(0, 2)] += 1; });
      var pre = CFG.kind.own_prefix;
      if (n.RQ !== n.DS) {
        m.kind = n.RQ > n.DS ? 'AN' : 'DS'; m.target = true;
        m.kind_how = '장절 제목의 식별자 — ' + pre.AN + ' ' + n.RQ + '개, ' + pre.DS + ' ' + n.DS + '개';
        return;
      }
      var words = CFG.kind.file_words;
      var frontText = front.filter(function (b) { return b.type === 'paragraph'; }).map(function (b) { return b.text; }).join(' ');
      var places = [['파일 이름', m.file.name], ['표지', frontText]], kinds = ['AN', 'DS'];
      for (var pi = 0; pi < places.length; pi++) {
        for (var i = 0; i < kinds.length; i++) {
          if (K(places[pi][1]).indexOf(K(words[kinds[i]])) >= 0) {
            m.kind = kinds[i]; m.target = true;
            m.kind_how = places[pi][0] + "에 '" + words[kinds[i]] + "'";
            return;
          }
        }
      }
      m.kind_how = '장절 제목에 ' + pre.AN + '·' + pre.DS + " 식별자가 없고, 파일 이름·표지에 '" + words.AN + "'·'" + words.DS
        + "'가 없음 — 검토 대상 아님(분석서 등)";
    })();

    // 표지
    (function () {
      var labels = {};
      CFG.cover.labels.forEach(function (x) { labels[K(x)] = x; });
      var found = [];
      front.forEach(function (b) {
        if (b.type === 'paragraph') {
          b.text.split('\n').forEach(function (line) {
            var mm = RE_COVER.exec(line);
            if (mm && Object.prototype.hasOwnProperty.call(labels, K(mm[1]))) found.push([labels[K(mm[1])], mm[2].trim(), b.loc]);
          });
        } else if (b.type === 'table') {
          for (var r = 0; r < b.rows; r++) {
            var cells = rowCells(b, r);
            for (var j = 0; j < cells.length - 1; j++) {
              if (Object.prototype.hasOwnProperty.call(labels, K(cells[j].text)))
                found.push([labels[K(cells[j].text)], cells[j + 1].text.trim(), cellLoc(b, cells[j + 1])]);
            }
          }
        }
      });
      found.forEach(function (f) {
        var lab = f[0], val = f[1], loc = f[2];
        if (Object.prototype.hasOwnProperty.call(m.cover, lab)) return;
        var e = { text: val, loc: loc }, meaning;
        if (K(lab) === '문서번호') {
          var dn = RE_DOCNO.exec(val);
          e.docno = dn ? dn[0] : null;
          meaning = e.docno || '(문서번호 꼴이 아님)';
        } else {
          e.date = parseDate(val);
          meaning = e.date || '(날짜로 읽지 못함)';
        }
        m.cover[lab] = e;
        label(loc, '표지의 ' + lab + ' → ' + meaning, 'info');
      });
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

    // 역할 표의 행들. cite 에 든 칸(위 문서를 가리키는 칸)은 'cite' 이름표, 나머지는 'list' 이름표
    function readRows(role, t, cols, name, cite) {
      var rows = [];
      for (var r = 1; r < t.rows; r++) {
        if (isGroupRow(t, r)) {
          var g = rowCells(t, r)[0];
          rows.push({ row: r + 1, group: g.text, loc: cellLoc(t, g) });
          label(cellLoc(t, g), name + ' ' + (r + 1) + '행 — 구분행', 'list');
          continue;
        }
        var row = { row: r + 1, locs: {} };    // locs: 칸 열쇠 → 그 칸 자리(체크가 근거 자리로 쓴다)
        Object.keys(cols).forEach(function (key) {
          var x = cellAt(t, r, cols[key]);
          var text = x ? x.text : '';
          row[key] = text;
          if (x) row.locs[key] = cellLoc(t, x);
          if (key === 'id' || key === 'ds') row[key + '_ids'] = idsIn(text);
          if (key === 'rq') { row.rq_ids = rqList(text); row.rq_tbd = hasTbd(text) && !row.rq_ids.length; }
          if (key === 'date') row.date_norm = parseDate(text);
          if (key === 'version') row.version_norm = parseVersion(text);
          // 여러 줄을 합친 칸: 값은 줄마다 담고, 이름표는 첫 줄에서 'a~b행' 으로 한 번만
          if (!x) return;
          var first = Math.max(x.r, 1);
          if (r !== first) return;
          var last = Math.min(x.r + x.rs, t.rows) - 1;
          var where = last > first ? (first + 1) + '~' + (last + 1) + '행' : (r + 1) + '행';
          var meaning = '';
          if (key === 'rq') meaning = row.rq_ids.length ? ' → 요구사항 ' + row.rq_ids.join(', ') : row.rq_tbd ? ' → TBD' : ' → (요구사항 ID 없음)';
          else if (key === 'date' || key === 'version') meaning = ' → ' + (row[key + '_norm'] || '(읽지 못함)');
          label(cellLoc(t, x), name + ' ' + where + ' · ' + colName(CFG, key) + meaning, cite.indexOf(key) >= 0 ? 'cite' : 'list');
        });
        rows.push(row);
      }
      return rows;
    }

    // 역할 표에서 읽지 않는 칸에 이름표. 설정 skip 의 칸은 '검토에 쓰지 않아 읽지 않음'(회색),
    // 그 밖의 칸은 '모르는 칸 — 확인 필요'(경고). 양식이 바뀌어 읽을 칸을 놓친 것을 사람이 알아보게.
    function markUnreadCols(role, t, cols, name) {
      var skip = (CFG.tables[role].skip || []).map(K);
      var used = Object.keys(cols).map(function (k) { return cols[k]; });
      var entry = m.tables[role];
      entry.skip_cols = []; entry.unknown_cols = [];
      var groups = {};
      for (var r = 1; r < t.rows; r++) if (isGroupRow(t, r)) groups[r] = true;
      rowCells(t, 0).forEach(function (h) {
        if (used.indexOf(h.c) >= 0) return;
        var body = t.cells.filter(function (x) { return x.c === h.c && x.r >= 1 && !groups[x.r] && x.text.trim(); });
        var hk = K(h.text);
        var text = h.text.split(/\s+/).filter(function (w) { return w; }).join(' ');
        if (!text && !body.length) return;
        var shown = (text.length > 20 ? text.slice(0, 20) + '…' : text) || '(빈 머리글)';
        var isSkip = !!hk && skip.some(function (w) { return w === hk || hk.indexOf(w) >= 0; });
        entry[isSkip ? 'skip_cols' : 'unknown_cols'].push({ c: h.c, header: shown });
        var why = isSkip ? '검토에 쓰지 않아 읽지 않음' : '모르는 칸: 읽지 않음, 확인 필요';
        var cat = isSkip ? 'skip' : 'warn';
        label(cellLoc(t, h), name + "의 '" + shown + "' 칸 머리글 — " + why, cat);
        body.forEach(function (x) {
          var last = Math.min(x.r + x.rs, t.rows) - 1;
          var where = last > x.r ? (x.r + 1) + '~' + (last + 1) + '행' : (x.r + 1) + '행';
          label(cellLoc(t, x), name + ' ' + where + " · '" + shown + "' — " + why, cat);
        });
      });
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
      m.lists[role] = readRows(role, t, cols, name, CFG.tables[role].cite || []);
      markUnreadCols(role, t, cols, name);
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

    // 식별자 형식 표 — '식별자 부여' 장절 아래 표에서 '식별자 형식' 칸 옆 칸의 글(공통-07)
    (function () {
      var spec = CFG.id_format, labs = spec.labels.map(K), list = tablesWithContext();
      for (var i = 0; i < list.length; i++) {
        var t = list[i][0], sec = list[i][1];
        if (roleOf[t.loc] || !sec || !spec.section_words.some(function (w) { return wordsHit(w, K(sec.text)); })) continue;
        for (var r = 0; r < t.rows; r++) {
          var cells = rowCells(t, r);
          for (var j = 0; j < cells.length - 1; j++) {
            if (labs.indexOf(K(cells[j].text)) < 0) continue;
            var v = cells[j + 1];
            roleOf[t.loc] = 'id_format';
            m.id_format = { loc: t.loc, section: sec.number, text: v.text, text_loc: cellLoc(t, v) };
            label(t.loc, '표 역할: 식별자 형식 표', 'role');
            label(cellLoc(t, v), '식별자 형식 → ' + v.text.split(/\s+/).filter(function (w) { return w; }).join(' '), 'info');
            return;
          }
        }
      }
    })();

    // 목차
    (function () {
      var labs = CFG.toc.labels.map(K), marks = CFG.toc.heading_marks.map(K);
      var t = front.find(function (b) {
        return b.type === 'table' && b.cells.some(function (c) { return labs.indexOf(K(c.text)) >= 0; });
      });
      if (!t) return;
      roleOf[t.loc] = 'toc';
      var entries = [], lines = 0, inHeads = true;
      t.cells.forEach(function (c) {
        c.text.split('\n').forEach(function (line) {
          lines += 1;
          var mk = RE_TOC_MARK.exec(line);
          if (mk) { inHeads = marks.some(function (w) { return K(mk[1]).indexOf(w) >= 0; }); return; }
          var mm = RE_TOC_LINE.exec(line);
          if (mm && inHeads) entries.push({ number: mm[1], level: mm[1].split('.').length, title: mm[2].trim(),
            page: parseInt(mm[3], 10), loc: cellLoc(t, c) });
        });
      });
      var depth = entries.reduce(function (a, e) { return Math.max(a, e.level); }, 0);
      m.toc = { loc: t.loc, lines: lines, entries: entries, depth: depth };
      label(t.loc, '목차 표 — 제목 줄 ' + entries.length + '개 · 깊이 ' + depth + '단계', 'role');
    })();

    // 참고문헌 번호 — 첫머리가 '[01]' 꼴인 본문 문단(공통-04)
    blocks.forEach(function (b) {
      if (b.type !== 'paragraph') return;
      var mm = RE_REF.exec(b.text);
      if (!mm) return;
      m.refs.push({ num: parseInt(mm[1], 10), loc: b.loc, text: b.text });
      label(b.loc, '참고문헌 번호 [' + mm[1] + ']', 'info');
    });

    // 문서 전체 훑기(공통-06·07·18) — TBD 자리, 양식 안내 글귀·예시 표, 식별자처럼 보이는 글, 파란 글씨
    (function () {
      var marks = CFG.scan.unwritten_marks.map(function (x) { return new RegExp(x); });
      var examples = CFG.scan.example_words.map(function (w) { return w.toLowerCase(); });
      var tcolors = CFG.scan.template_colors.map(function (c) { return c.toUpperCase(); });
      var isT = function (c) { return c !== null && tcolors.indexOf(c) >= 0; };
      var words = function (s) { return s.split(/\s+/).filter(function (w) { return w; }).join(' '); };
      var ids = {}, order = [], sec = '', front = true;
      function markOf(text) {
        for (var i = 0; i < marks.length; i++) { var mm = marks[i].exec(text || ''); if (mm) return mm[0]; }
        return '';
      }
      function note(x, loc, glued) {
        if (Object.prototype.hasOwnProperty.call(ids, x)) ids[x].n += 1;
        else { ids[x] = { text: x, loc: loc, n: 1, glued: glued }; order.push(x); }
      }
      function see(text, loc) {
        var mm, re = new RegExp(RE_CAND.source, 'g');
        while ((mm = re.exec(text))) note(mm[1], loc, false);
        re = new RegExp(RE_GLUED.source, 'g');
        while ((mm = re.exec(text))) note(mm[0], loc, true);
      }
      function tbd(text, loc, where) {
        var mm, re = new RegExp(RE_TBD.source, 'g');
        while ((mm = re.exec(text))) m.tbd.push({ loc: loc, section: sec, where: where, text: mm[0] });
      }
      // 식별자가 구분자 없이 이어진 곳(공통-15)
      var RE_PART = /(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-[0-9]{3}(?:~[0-9]{3})?/g;
      function concat(text, loc, where) {
        var mm;
        RE_CONCAT.lastIndex = 0;
        while ((mm = RE_CONCAT.exec(text))) m.id_concat.push({ loc: loc, section: sec, where: where, text: mm[0], parts: mm[0].match(RE_PART) });
      }
      // 블록·칸의 파란 글씨(공백 하나로 이음)
      function blueOf(x) {
        return words((x.colors || []).filter(function (y) { return isT(y[1]); }).map(function (y) { return y[0]; }).join(' '));
      }
      function color(x, loc, where) {
        var blue = blueOf(x);
        if (!blue) return;
        var why = hasTbd(blue) ? 'TBD' : markOf(blue) ? '양식 안내 글' : '그 밖';
        m.color_marks.push({ loc: loc, section: sec, where: where, why: why, text: blue });
      }
      // 둘째 행부터의 칸(라벨 칸 뺌)에 파란 글씨가 있고 그 밖 글은 TBD 뿐인 표 → 그 칸들의 파란 글씨(100자까지), 아니면 ''
      function blueOnly(t) {
        var blue = [];
        for (var i = 0; i < t.cells.length; i++) {
          var x = t.cells[i];
          if (x.r < 1 || isLabelCell(x, CFG)) continue;
          var rest = (x.colors || [[x.text, null]]).filter(function (y) { return !isT(y[1]); }).map(function (y) { return y[0]; }).join('');
          if (rest.replace(new RegExp(RE_TBD.source, 'g'), '').trim()) return '';
          if (blueOf(x)) blue.push(blueOf(x));
        }
        // 파란 글씨도 TBD 뿐이면 예시가 아니라 안 채운 칸 (칸마다 TBD 로 센다)
        if (!blue.join(' ').replace(new RegExp(RE_TBD.source, 'g'), '').replace(/[\s()\[\]\-.,:·/]+/g, '')) return '';
        return blue.join(' ').slice(0, 100);
      }
      function table(t, form) {
        var mk = null;
        var blue = blueOnly(t);
        if (blue) m.color_marks.push({ loc: t.loc, section: sec, where: '표 전체', why: '양식 예시 표', text: blue });
        t.cells.forEach(function (x) {
          var loc = cellLoc(t, x);
          var lab = words(x.c > 0 ? cellText(t, x.r, 0) : cellText(t, 0, x.c)).slice(0, 20) || '표';
          see(x.text, loc);
          concat(x.text, loc, lab);
          if (!form) tbd(x.text, loc, lab);
          if (!blue) color(x, loc, isLabelCell(x, CFG) ? '라벨 칸' : lab);
          if (mk === null) { var w = markOf(x.text); if (w) mk = [loc, w]; }
          x.children.forEach(function (ch) { if (ch.type === 'table') table(ch, form); });
        });
        if (mk) { m.template_marks.push({ loc: mk[0], section: sec, where: '양식 안내 글', text: mk[1] }); return; }
        var seen = {};
        t.cells.forEach(function (x) { var w = x.text.trim().toLowerCase(); if (examples.indexOf(w) >= 0) seen[w] = true; });
        var hit = Object.keys(seen).sort();
        if (hit.length >= CFG.scan.example_min) m.template_marks.push({ loc: t.loc, section: sec, where: '양식 예시 표', text: hit.join(', ') });
        else if (blue) m.template_marks.push({ loc: t.loc, section: sec, where: '양식 예시 표', text: '파란 글씨뿐: ' + blue.slice(0, 30) });
      }
      blocks.forEach(function (b) {
        if (b.type === 'heading') { sec = b.number; front = false; tbd(b.text, b.loc, '장절 제목'); see(b.text, b.loc); concat(b.text, b.loc, '장절 제목'); color(b, b.loc, '장절 제목'); }
        else if (b.type === 'paragraph') {
          tbd(b.text, b.loc, '본문'); see(b.text, b.loc); concat(b.text, b.loc, '본문'); color(b, b.loc, '본문');
          var w = markOf(b.text);
          if (w) m.template_marks.push({ loc: b.loc, section: sec, where: '양식 안내 글', text: w });
        } else if (b.type === 'table') {
          var role = roleOf[b.loc];
          if (role === 'toc') { b.cells.forEach(function (x) { see(x.text, cellLoc(b, x)); color(x, cellLoc(b, x), '목차'); }); return; }
          table(b, front || role === 'revision');
        }
      });
      m.id_marks = order.map(function (x) { return ids[x]; });
    })();

    // 용어 훑기(공통-13) — 표기가 갈린 영문 낱말, 숫자 단위 띄어쓰기, 동의어. 목차 표는 뺀다
    (function () {
      var spec = CFG.terms, units = spec.units;
      var esc = function (u) { return u.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); };
      var reUnit = new RegExp('(?<![0-9.])([0-9]+(?:\\.[0-9]+)?)( ?)(' + units.map(esc).join('|') + ')(?![A-Za-z가-힣])', 'g');
      var reRun = /(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*(?:[ \-][A-Za-z0-9]+)*/g;
      var reIdFull = /^(?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3}$/;
      var variants = new Map(), sec = '';
      var ustore = new Map();
      units.forEach(function (u) { ustore.set(u, { unit: u, attached: { n: 0, sample: '', places: [] }, spaced: { n: 0, sample: '', places: [] } }); });
      var syn = spec.synonyms.map(function (g) { return g.map(function (w) { return { text: w, n: 0, places: [] }; }); });
      function add(x, loc, n) {
        x.n += n === undefined ? 1 : n;
        if (x.places.length < spec.places && x.places.every(function (p) { return p.loc !== loc; })) x.places.push({ loc: loc, section: sec });
      }
      function see(text, loc) {
        var mm;
        reRun.lastIndex = 0;
        while ((mm = reRun.exec(text))) {
          var run = mm[0], words = run.split(' ');
          (words.length > 1 ? [run].concat(words) : [run]).forEach(function (w) {
            var key = w.replace(/[ -]/g, '').toLowerCase();
            if (key.length >= spec.min_len && !reIdFull.test(w)) {
              if (!variants.has(key)) variants.set(key, new Map());
              var forms = variants.get(key);
              if (!forms.has(w)) forms.set(w, { text: w, n: 0, places: [] });
              add(forms.get(w), loc);
            }
          });
        }
        reUnit.lastIndex = 0;
        while ((mm = reUnit.exec(text))) {
          var u = ustore.get(mm[3])[mm[2] ? 'spaced' : 'attached'];
          u.sample = u.sample || mm[0];
          add(u, loc);
        }
        syn.forEach(function (g) {
          g.forEach(function (x) { var c = text.split(x.text).length - 1; if (c) add(x, loc, c); });
        });
      }
      function table(t) {
        t.cells.forEach(function (x) {
          see(x.text, cellLoc(t, x));
          x.children.forEach(function (ch) { if (ch.type === 'table') table(ch); });
        });
      }
      blocks.forEach(function (b) {
        if (b.type === 'heading') { sec = b.number; see(b.text, b.loc); }
        else if (b.type === 'paragraph') see(b.text, b.loc);
        else if (b.type === 'table' && roleOf[b.loc] !== 'toc') table(b);
      });
      var vs = [];
      variants.forEach(function (forms, key) { if (forms.size > 1) vs.push({ key: key, forms: Array.from(forms.values()) }); });
      m.terms = {
        words: variants.size,
        variants: vs,
        units: Array.from(ustore.values()).filter(function (u) { return u.attached.n || u.spaced.n; }),
        synonyms: syn.filter(function (g) { return g.some(function (x) { return x.n; }); })
          .map(function (g) { return { terms: g.filter(function (x) { return x.n; }) }; })
      };
    })();

    // 개정이력
    if (m.tables.revision) {
      var rrows = (m.lists.revision || []).filter(function (r) { return !Object.prototype.hasOwnProperty.call(r, 'group'); });
      var dated = rrows.filter(function (r) { return r.date_norm; });
      var versioned = rrows.filter(function (r) { return r.version_norm; });
      var pick = function (r, key) { return r ? { row: r.row, text: r[key], value: r[key + '_norm'] } : null; };
      m.revision = { rows: rrows.length, first_date: pick(dated[0], 'date'), last_date: pick(dated[dated.length - 1], 'date'),
        last_version: pick(versioned[versioned.length - 1], 'version') };
    }

    // 항목 사전
    function readItemTable(it, t) {
      var id = it.id;
      it.table = t.loc;
      roleOf[t.loc] = 'item';
      label(t.loc, it.what + ' ' + id + ' 의 항목 표', 'item');
      var styled = t.cells.some(function (x) { return isLabelCell(x, CFG); });
      var isLab = styled ? function (x) { return isLabelCell(x, CFG); } : function (x) { return x.c === 0 && t.cols >= 2; };
      var srcWords = CFG.items.source_labels.map(K);
      var used = {};
      var mark = function (x) { used[x.r + ',' + x.c] = true; };
      var isUsed = function (x) { return !!used[x.r + ',' + x.c]; };
      for (var r = 0; r < t.rows; r++) {
        var cells = rowCells(t, r);
        for (var j = 0; j < cells.length; j++) {
          var x = cells[j];
          if (!isLab(x) || j + 1 >= cells.length) continue;
          var v = cells[j + 1];
          if (styled && isLabelCell(v, CFG)) continue;
          var key = x.text.trim();
          if (Object.prototype.hasOwnProperty.call(it.fields, key)) continue;
          var f = { text: v.text, loc: cellLoc(t, v), label_loc: cellLoc(t, x) };
          var tb = cellTables(v);
          if (tb.length) f.tables = tb;
          it.fields[key] = f;
          mark(x); mark(v);
          label(cellLoc(t, x), id + " 항목 표의 칸 이름 '" + key + "'", 'field');
          var more = tb.length ? ' (+칸 안 표 ' + tb.length + '개)' : '';
          if (srcWords.indexOf(K(key)) >= 0) {
            var rq = rqList(v.text), state, meaning;
            if (!v.text.trim()) { state = '빈칸'; meaning = ' → (빈칸)'; }
            else if (hasTbd(v.text) && !rq.length) { state = 'TBD'; meaning = ' → TBD'; }
            else { state = '있음'; meaning = rq.length ? ' → 요구사항 ' + rq.join(', ') : ' → (요구사항 ID 없는 글)'; }
            it.source = { text: v.text, loc: cellLoc(t, v), rq_ids: rq, state: state };
            label(cellLoc(t, v), id + ' 의 출처' + meaning + more, 'source');
          } else {
            label(cellLoc(t, v), id + " 의 '" + key + "'" + more, 'field');
          }
        }
      }
      readItemName(it, t, isLab);
      for (var r2 = 0; r2 < t.rows; r2++) {
        var cs = rowCells(t, r2);
        var texts = cs.map(function (x) { return x.text.split(/\s+/).filter(function (w) { return w; }).join(' '); });
        if (!texts.some(function (w) { return w; })) continue;
        if (cs.every(function (x) { return isUsed(x) || !x.text.trim(); })) continue;
        var first = cs.find(function (x) { return x.r === r2; }) || cs[0];
        it.extra_rows.push({ r: r2, cells: texts, loc: cellLoc(t, first) });
        cs.forEach(function (x) {
          if (x.r === r2 && x.text.trim() && !isUsed(x)) label(cellLoc(t, x), id + ' 항목 표 ' + r2 + '행 — 칸 이름으로 못 읽어 줄 그대로 보관', 'none');
        });
      }
    }
    function readItemName(it, t, isLab) {
      var id = it.id, names = CFG.items.name_labels;
      var key = Object.prototype.hasOwnProperty.call(names, it.kind) ? it.kind : (id.indexOf('RQ-') === 0 ? 'AN' : null);
      var fieldBy = function (words) {
        var ws = words.map(K);
        var k = Object.keys(it.fields).find(function (k) { return ws.indexOf(K(k)) >= 0; });
        return k === undefined ? null : [k, it.fields[k]];
      };
      var hit = key ? fieldBy(names[key]) : null, loc;
      if (hit) { it.table_name = hit[1].text; it.name_how = "'" + hit[0] + "' 칸"; loc = hit[1].loc; }
      else {
        var cells = rowCells(t, 0);
        var j = -1;
        for (var i = 0; i < cells.length; i++) if (isLab(cells[i])) { j = i; break; }
        if (j < 0 || j + 1 >= cells.length || isLab(cells[j + 1])) return;
        it.table_name = cells[j + 1].text; it.name_how = '첫 라벨 옆 칸';
        loc = cellLoc(t, cells[j + 1]);
      }
      it.table_name_loc = loc;
      label(loc, id + ' 의 이름(' + it.name_how + ')', 'item');
      var en = Object.prototype.hasOwnProperty.call(CFG.items.name_en_labels, it.kind) ? CFG.items.name_en_labels[it.kind] : null;
      var hitEn = en ? fieldBy(en) : null;
      if (hitEn) { it.table_name_en = hitEn[1].text; label(hitEn[1].loc, id + " 의 영문 이름('" + hitEn[0] + "' 칸)", 'item'); }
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
        table: null, table_name: null, table_name_en: null, table_name_loc: null, name_how: null, fields: {}, source: null, extra_rows: [] };
      var sec = secByLoc[h.loc];
      var up = sec.parent ? secByNumber[sec.parent] : null;
      it.parent = up ? up.number : null;
      it.parent_name = up ? up.name : null;
      label(h.loc, what + ' ' + id + " 의 장절 제목 · 이름 '" + name + "'" + (up ? " · 위 장절 '" + up.number + ' ' + up.name + "'" : ''), 'item');
      if (table) readItemTable(it, table);
      m.items[id] = it;
    });

    // 종류별 장
    (function () {
      var own = CFG.kind.own_prefix[kind || ''] || '';
      if (!own) return;
      var mine = Object.keys(m.items).map(function (k) { return m.items[k]; }).filter(function (x) { return x.id.indexOf(own + '-') === 0; });
      var codes = [];
      m.sections.forEach(function (s) { if (s.group && codes.indexOf(s.group) < 0) codes.push(s.group); });
      mine.forEach(function (x) { if (codes.indexOf(x.kind) < 0) codes.push(x.kind); });
      codes.forEach(function (code) {
        var its = mine.filter(function (x) { return x.kind === code; });
        var sec = m.sections.find(function (s) { return s.group === code; }) || null, how;
        if (sec) how = "제목 끝의 '(" + code + ")'";
        else {
          var tops = its.map(function (x) { return x.number.split('.')[0]; });
          var cnt = function (v) { return tops.filter(function (x) { return x === v; }).length; };
          var top = null;
          tops.forEach(function (v) { if (top === null || cnt(v) > cnt(top)) top = v; });
          sec = secByNumber[top];
          how = '그 종류 항목이 든 장 (' + its.length + '개 중 ' + cnt(top) + '개)';
        }
        var outside = its.filter(function (x) { return x.number.indexOf(sec.number + '.') !== 0; }).map(function (x) { return x.id; });
        m.kind_sections[code] = { code: code, number: sec.number, name: sec.name, loc: sec.loc, how: how, count: its.length, outside: outside };
        label(sec.loc, '종류별 장 — ' + code + ' 항목 ' + its.length + '개 (' + how + ')' + (outside.length ? ' · 이 장 밖에 ' + outside.length + '개' : ''), 'info');
      });
    })();

    // 그 밖의 표
    var cite = CFG.trace.cite_columns.map(K);
    tablesWithContext().forEach(function (e) {
      var t = e[0], sec = e[1];
      if (roleOf[t.loc]) return;
      var col = rowCells(t, 0).find(function (x) { return cite.some(function (w) { return K(x.text).indexOf(w) >= 0; }); });
      if (col) {
        // 목록 표처럼 행마다 '관련 요구사항' 칸을 읽는다. 표 이름은 바로 앞 장절 이름(예: '화면 목록')
        var secName = sec ? readTitle(sec.text)[0] : '';
        var name = secName || '그 밖의 표';
        label(t.loc, "'관련 요구사항' 칸이 있는 그 밖의 표 — 이 칸의 요구사항도 인용으로 읽는다", 'role');
        label(cellLoc(t, col), "인용으로 읽는 '관련 요구사항' 칸", 'head');
        var rows = readRows('other', t, { rq: col.c }, name, ['rq']);
        m.other_tables.push({ loc: t.loc, section: sec ? sec.number : '', name: name, cite_col: col.c, rows: rows });
      } else {
        m.unknown_tables.push({ loc: t.loc, section: sec ? sec.number : '', section_name: sec ? readTitle(sec.text)[0] : '',
          rows: t.rows, cols: t.cols,
          header: rowCells(t, 0).map(function (x) { return x.text.split(/\s+/).filter(function (w) { return w; }).join(' ').slice(0, 20); }).slice(0, 4),
          picture_only: pictureOnly(t) });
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
      items_extra_rows: mine.reduce(function (a, x) { return a + x.extra_rows.length; }, 0),
      source_states: states
    };
    return m;
  };

  // ---------------------------------------------------------------- 짝 문서 (build.py 의 link_pairs)
  function definedRq(m) {
    var out = new Set(Object.keys(m.items).filter(function (i) { return i.indexOf('RQ-') === 0; }));
    ['item_list', 'an_trace'].forEach(function (key) {
      (m.lists[key] || []).forEach(function (r) {
        (r.id_ids || []).concat(r.rq_ids || []).forEach(function (i) { if (i.indexOf('RQ-') === 0) out.add(i); });
      });
    });
    return out;
  }
  function citedRq(m) {
    var out = new Set();
    Object.keys(m.items).forEach(function (k) { var it = m.items[k]; if (it.source) it.source.rq_ids.forEach(function (i) { out.add(i); }); });
    var all = Object.keys(m.lists).map(function (k) { return m.lists[k]; })
      .concat(m.other_tables.map(function (o) { return o.rows; }));
    all.forEach(function (rows) { rows.forEach(function (r) { (r.rq_ids || []).forEach(function (i) { out.add(i); }); }); });
    return out;
  }
  QMO.linkPairs = function (maps) {
    maps.forEach(function (m) {
      m.pair = null;
      if (m.kind !== 'AN' && m.kind !== 'DS') return;
      var best = null, bestSame = null, bestHit = null;
      maps.forEach(function (o) {
        if (o === m || (o.kind !== 'AN' && o.kind !== 'DS') || o.kind === m.kind) return;
        var an = m.kind === 'AN' ? m : o, ds = m.kind === 'AN' ? o : m;
        var same = !!(K(m.file.title) && K(m.file.title) === K(o.file.title));
        var cited = citedRq(ds), def = definedRq(an), hit = 0;
        cited.forEach(function (i) { if (def.has(i)) hit++; });
        if (!(same || hit)) return;
        var better = bestSame === null || (same && !bestSame) || (same === bestSame && hit > bestHit);
        if (better) {
          var why = [];
          if (same) why.push("파일 이름의 문서명 '" + m.file.title + "'이 같음");
          if (cited.size) why.push('상세설계서가 인용한 요구사항 ' + cited.size + '개 중 ' + hit + '개가 기본설계서에 있음');
          best = { name: o.file.name, docno: o.file.docno, title: o.file.title, how: why.join(' · ') };
          bestSame = same; bestHit = hit;
        }
      });
      m.pair = best;
    });
    return maps;
  };
})();
