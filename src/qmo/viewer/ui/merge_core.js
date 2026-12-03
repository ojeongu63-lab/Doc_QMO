// 의견서 종합 계산(12-03) — 화면(DOM) 없이 값만 다룬다. 화면 쪽은 merge.js. 시험: tests/js/merge_core.test.js (node v10 으로 돌아서 옛 문법만)
// files = 넣은 엑셀마다 서버(opinion/merge.py 의 read)가 준 {name, reviewee, sections: [{title, docno, kind, pair, rows}]}, 못 읽은 파일은 {name, error}
// checked[fi][si] = 그 구역을 담나. 차례는 짝끼리 — 짝 무리(기본설계서 → 그 짝 상세설계서) → 짝 없는 상세설계서 → 그 밖 → 번호 모름(넣은 차례)
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  var M = QMO.mrg = {};
  var secs = function (f) { return (f && f.sections) || []; };

  // 앞의 '숫자. ' 를 뗀 제목(공백 정리) — 번호 없는 구역이 같은 문서인지 볼 때
  M.bare = function (title) { return String(title || '').replace(/^\s*\d+\.\s*/, '').replace(/\s+/g, ' ').trim(); };
  var key = function (s) { return s.docno || M.bare(s.title); };
  M.same = function (a, b) { return a.docno && b.docno ? a.docno === b.docno : M.bare(a.title) === M.bare(b.title); };

  // 처음 체크 — 모두 켜되, 앞(먼저 넣은 파일, 같은 파일이면 앞 구역)에 '켜진' 같은 문서가 있으면 끈다.
  // prev = 이미 있던 파일들의 체크(앞에서부터) — 그 파일들은 그대로 두고, 뒤에 새로 넣은 파일 몫만 정한다
  M.defaults = function (files, prev) {
    var on = [];
    prev = prev || [];
    return files.map(function (f, fi) {
      return secs(f).map(function (s, si) {
        var v = fi < prev.length ? !!(prev[fi] && prev[fi][si]) : !on.some(function (x) { return M.same(x, s); });
        if (v) on.push(s);
        return v;
      });
    });
  };

  // 파일 fi 를 뺀 뒤의 체크 — 그 파일에서 켜져 있던 문서가 남은 파일 어디에도 켜져 있지 않으면 남은 첫 사본을 켠다
  // (고친 파일을 넣고 옛 파일을 빼도 그 문서가 소리 없이 빠지지 않게 — 최종 검토)
  M.remove = function (files, checked, fi) {
    var keep = function (x, i) { return i !== fi; };
    var rest = files.filter(keep), ck = checked.filter(keep).map(function (r) { return (r || []).slice(); });
    secs(files[fi]).forEach(function (s, si) {
      if (!(checked[fi] && checked[fi][si])) return;
      var on = false, hit = null;
      rest.forEach(function (f, i) {
        secs(f).forEach(function (x, j) {
          if (!M.same(x, s)) return;
          if (ck[i][j]) on = true;
          else if (!hit) hit = [i, j];
        });
      });
      if (!on && hit) ck[hit[0]][hit[1]] = true;
    });
    return ck;
  };

  var picked = function (files, checked) {
    var out = [];
    files.forEach(function (f, fi) {
      secs(f).forEach(function (s, si) { if (checked[fi] && checked[fi][si]) out.push({ fi: fi, si: si, s: s }); });
    });
    return out;
  };

  // 체크한 것 가운데 두 번 이상 든 문서(번호, 없으면 앞 번호를 뗀 제목) — 처음 나온 차례
  M.dups = function (files, checked) {
    var n = {}, order = [];
    picked(files, checked).forEach(function (x) {
      var k = key(x.s);
      if (!(k in n)) { n[k] = 0; order.push(k); }
      n[k]++;
    });
    return order.filter(function (k) { return n[k] > 1; });
  };

  // 정렬 열쇠 — 앞 칸부터 견주고, 같으면 넣은 차례(fi · si). 기본설계서의 짝은 늘 자기 번호
  var rank = function (x) {
    var s = x.s, k = s.kind === 'AN' || s.kind === 'DS' ? s.kind : '', pair = k === 'AN' ? s.docno : s.pair;
    if (!s.docno) return [4, '', 0, '', x.fi, x.si];
    if (k && pair) return [1, pair, k === 'AN' ? 0 : 1, s.docno, x.fi, x.si];
    if (k === 'DS') return [2, s.docno, 0, '', x.fi, x.si];
    return [3, s.docno, 0, '', x.fi, x.si];
  };
  var cmp = function (a, b) {
    for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    return 0;
  };
  M.order = function (files, checked) {
    return picked(files, checked).map(function (x) { return { x: x, r: rank(x) }; })
      .sort(function (a, b) { return cmp(a.r, b.r); })
      .map(function (y) { return { fi: y.x.fi, si: y.x.si }; });
  };

  // 구역 번호 n(1부터) — 제목 앞 '숫자. ' 를 바꾸거나 붙이고, 순번은 n-k. 받은 구역은 바꾸지 않고 새로 만든다
  M.renumber = function (sections) {
    return sections.map(function (s, i) {
      var n = i + 1, t = String(s.title || '');
      var c = JSON.parse(JSON.stringify(s));
      c.title = /^\s*\d+\.\s*/.test(t) ? t.replace(/^\s*\d+\.\s*/, n + '. ') : n + '. ' + t;
      c.rows = (c.rows || []).map(function (r, k) { r.no = n + '-' + (k + 1); return r; });
      return c;
    });
  };

  // 엑셀 요청(api/opinion/xlsx) — 고른 구역을 차례대로, 새 번호로. 글은 받은 그대로
  M.payload = function (files, checked, org, reviewee) {
    var list = M.order(files, checked).map(function (p) { return files[p.fi].sections[p.si]; });
    return { org: org || '', reviewee: reviewee || '', sections: M.renumber(list).map(function (s) {
      return { title: s.title, docno: s.docno || '', kind: s.kind || '', pair: s.pair || '',
               rows: s.rows.map(function (r) {
                 return { no: r.no, text: r.text || '', state: r.state || '', answer: r.answer || '', confirm: r.confirm || '' };
               }) };
    }) };
  };

  M.fileName = function (reviewee, ymd) {
    var who = String(reviewee || '').replace(/[\\/:*?"<>|]/g, '').trim();
    return '검토의견서_종합_' + (who ? who + '_' : '') + ymd + '.xlsx';
  };
})();
