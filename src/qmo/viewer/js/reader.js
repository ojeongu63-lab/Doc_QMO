// ① 읽기 — src/qmo/hwpx/reader.py 를 JavaScript 로 옮긴 것. 두 쪽 결과가 같은지는 tests/test_js_parity.py 가 본다.
// reader.py 를 고치면 이 파일도 같이 고친다.
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

(function () {
  var NS = {
    hp: 'http://www.hancom.co.kr/hwpml/2011/paragraph',
    hh: 'http://www.hancom.co.kr/hwpml/2011/head',
    hc: 'http://www.hancom.co.kr/hwpml/2011/core',
    opf: 'http://www.idpf.org/2007/opf/'
  };
  var HP = '{' + NS.hp + '}', HH = '{' + NS.hh + '}', HC = '{' + NS.hc + '}', OPF = '{' + NS.opf + '}';
  var get = function (el, k, d) { return Object.prototype.hasOwnProperty.call(el.attrib, k) ? el.attrib[k] : (d === undefined ? null : d); };

  function loadHeader(h) {
    var styles = {}, outline = {}, chars = {}, fills = {};
    QMO.iter(h, HH + 'style').forEach(function (s) { styles[get(s, 'id')] = get(s, 'name'); });
    QMO.iter(h, HH + 'paraPr').forEach(function (pp) {
      var hd = QMO.find(pp, HH + 'heading');
      if (hd && get(hd, 'type') === 'OUTLINE') outline[get(pp, 'id')] = parseInt(get(hd, 'level'), 10) + 1;
    });
    QMO.iter(h, HH + 'charPr').forEach(function (cp) {
      chars[get(cp, 'id')] = { size: parseInt(get(cp, 'height', '1000'), 10) / 100, bold: QMO.find(cp, HH + 'bold') !== null };
    });
    QMO.iter(h, HH + 'borderFill').forEach(function (bf) {
      var wb = QMO.findDeep(bf, HC + 'winBrush');
      var c = wb ? get(wb, 'faceColor') : null;
      fills[get(bf, 'id')] = (c === null || c === 'none' || c === '#FFFFFF') ? null : c;
    });
    return { styles: styles, outline: outline, chars: chars, fills: fills };
  }

  function sectionFiles(hpf, names) {
    var items = {};
    QMO.iter(hpf, OPF + 'item').forEach(function (i) { items[get(i, 'id')] = get(i, 'href'); });
    var spine = QMO.iter(hpf, OPF + 'itemref').map(function (r) { return get(r, 'idref'); });
    var secs = spine.filter(function (s) { return items[s] && items[s].indexOf('section') >= 0; }).map(function (s) { return items[s]; });
    if (secs.length) return secs;
    return names.filter(function (n) { return /^Contents\/section\d+\.xml/.test(n); }).sort();
  }

  function Builder(hdr) {
    this.styles = hdr.styles; this.outline = hdr.outline; this.chars = hdr.chars; this.fills = hdr.fills;
    this.counter = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    this.seq = 0;
  }
  Builder.prototype.nextSeq = function () { this.seq += 1; return this.seq; };
  Builder.prototype.paraText = function (p) {
    var out = [];
    QMO.findall(p, HP + 'run').forEach(function (r) {
      QMO.findall(r, HP + 't').forEach(function (t) {
        out.push(t.text || '');
        t.children.forEach(function (ch) {
          if (ch.tag === HP + 'lineBreak') out.push('\n');
          else if (ch.tag === HP + 'tab') out.push('\t');
          else out.push(QMO.itertext(ch));
          out.push(ch.tail || '');
        });
      });
    });
    return out.join('');
  };
  Builder.prototype.paraFmt = function (p) {
    var self = this;
    var cps = QMO.findall(p, HP + 'run').map(function (r) { return self.chars[get(r, 'charPrIDRef')] || {}; });
    var sizes = cps.map(function (c) { return c.size === undefined ? 10 : c.size; });
    return { bold: cps.some(function (c) { return c.bold; }), size: sizes.length ? Math.max.apply(null, sizes) : 10 };
  };
  Builder.prototype.paragraphs = function (plist, loc) {
    var self = this, out = [];
    plist.forEach(function (p, i) {
      var ploc = loc + '/p' + i;
      var text = self.paraText(p).trim();
      var lvl = self.outline[get(p, 'paraPrIDRef')];
      if (text) {
        var fmt = self.paraFmt(p);
        var blk = { loc: ploc, seq: self.nextSeq(), text: text, style: self.styles[get(p, 'styleIDRef')] === undefined ? null : self.styles[get(p, 'styleIDRef')], bold: fmt.bold, size: fmt.size };
        if (lvl && loc.indexOf('/') < 0) {
          self.counter[lvl - 1] += 1;
          for (var z = lvl; z < self.counter.length; z++) self.counter[z] = 0;
          blk.type = 'heading'; blk.level = lvl; blk.number = self.counter.slice(0, lvl).join('.');
        } else {
          blk.type = 'paragraph';
        }
        out.push(blk);
      }
      QMO.findall(p, HP + 'run').forEach(function (r) {
        r.children.forEach(function (ctrl, j) {
          if (ctrl.tag === HP + 'tbl') out.push(self.table(ctrl, ploc + '/tbl' + j));
          else if (ctrl.tag === HP + 'pic') {
            var img = QMO.findDeep(ctrl, HC + 'img');
            out.push({ type: 'image', loc: ploc + '/pic' + j, seq: self.nextSeq(), ref: img ? get(img, 'binaryItemIDRef') : null });
          }
        });
      });
    });
    return out;
  };
  Builder.prototype.table = function (tbl, loc) {
    var self = this;
    var R = parseInt(get(tbl, 'rowCnt'), 10), C = parseInt(get(tbl, 'colCnt'), 10);
    var seq = self.nextSeq();
    var cells = [], grid = [];
    for (var y = 0; y < R; y++) { var row = []; for (var x = 0; x < C; x++) row.push(null); grid.push(row); }
    QMO.findall(tbl, HP + 'tr').forEach(function (tr) {
      QMO.findall(tr, HP + 'tc').forEach(function (tc) {
        var a = QMO.find(tc, HP + 'cellAddr'), s = QMO.find(tc, HP + 'cellSpan');
        var r = parseInt(get(a, 'rowAddr'), 10), c = parseInt(get(a, 'colAddr'), 10);
        var rs = parseInt(get(s, 'rowSpan'), 10), cs = parseInt(get(s, 'colSpan'), 10);
        var sub = QMO.find(tc, HP + 'subList');
        var blocks = self.paragraphs(sub ? QMO.findall(sub, HP + 'p') : [], loc + '/r' + r + 'c' + c);
        var text = blocks.filter(function (b) { return b.text; }).map(function (b) { return b.text; }).join('\n');
        var k = cells.length;
        var bf = self.fills[get(tc, 'borderFillIDRef')];
        cells.push({
          r: r, c: c, rs: rs, cs: cs, text: text,
          bg: bf === undefined ? null : bf,
          bold: blocks.some(function (b) { return b.bold; }),
          children: blocks.filter(function (b) { return b.type !== 'paragraph'; })
        });
        for (var rr = r; rr < Math.min(r + rs, R); rr++)
          for (var cc = c; cc < Math.min(c + cs, C); cc++) grid[rr][cc] = k;
      });
    });
    return { type: 'table', loc: loc, seq: seq, rows: R, cols: C, cells: cells, grid: grid };
  };

  // ArrayBuffer(HWPX) → { source, blocks }
  QMO.convert = async function (buf, source) {
    var z = QMO.readZip(buf);
    var header = QMO.parseXML(await z.read('Contents/header.xml'));
    var b = new Builder(loadHeader(header));
    var doc = { source: source, blocks: [] };
    var secs = sectionFiles(QMO.parseXML(await z.read('Contents/content.hpf')), z.names);
    for (var si = 0; si < secs.length; si++) {
      var root = QMO.parseXML(await z.read(secs[si]));
      doc.blocks = doc.blocks.concat(b.paragraphs(QMO.findall(root, HP + 'p'), 's' + si));
    }
    return doc;
  };
})();
