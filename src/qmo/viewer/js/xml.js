// 아주 작은 XML 읽기 — Python ElementTree 와 같은 꼴(tag='{namespace}이름', attrib, text, tail, children)로 낸다.
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

QMO.xmlDecode = function (s) {
  return s.replace(/&(#x[0-9a-fA-F]+|#\d+|lt|gt|amp|quot|apos);/g, function (m, e) {
    if (e[0] === '#') return String.fromCodePoint(e[1] === 'x' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10));
    return { lt: '<', gt: '>', amp: '&', quot: '"', apos: "'" }[e];
  });
};

QMO.parseXML = function (src) {
  var str = src.replace(/\r\n?/g, '\n');
  var n = str.length, i = 0;
  var root = { children: [] };
  var stack = [{ node: root, ns: { xml: 'http://www.w3.org/XML/1998/namespace' } }];
  function addText(t) {
    if (!t) return;
    var el = stack[stack.length - 1].node;
    if (el.children.length) { var c = el.children[el.children.length - 1]; c.tail += t; }
    else el.text = (el.text || '') + t;
  }
  while (i < n) {
    var lt = str.indexOf('<', i);
    if (lt < 0) { addText(QMO.xmlDecode(str.slice(i))); break; }
    if (lt > i) addText(QMO.xmlDecode(str.slice(i, lt)));
    if (str.startsWith('<?', lt)) { i = str.indexOf('?>', lt) + 2; continue; }
    if (str.startsWith('<!--', lt)) { i = str.indexOf('-->', lt) + 3; continue; }
    if (str.startsWith('<![CDATA[', lt)) { var ce = str.indexOf(']]>', lt); addText(str.slice(lt + 9, ce)); i = ce + 3; continue; }
    if (str.startsWith('<!', lt)) { i = str.indexOf('>', lt) + 1; continue; }
    if (str[lt + 1] === '/') { stack.pop(); i = str.indexOf('>', lt) + 1; continue; }
    var j = lt + 1, q = null;
    for (; j < n; j++) {
      var ch = str[j];
      if (q) { if (ch === q) q = null; }
      else if (ch === '"' || ch === "'") q = ch;
      else if (ch === '>') break;
    }
    var inner = str.slice(lt + 1, j);
    var selfClose = inner.charAt(inner.length - 1) === '/';
    if (selfClose) inner = inner.slice(0, -1);
    var qname = /^[^\s]+/.exec(inner)[0];
    var rest = inner.slice(qname.length);
    var raw = {}, re = /([^\s=]+)\s*=\s*("([^"]*)"|'([^']*)')/g, a;
    while ((a = re.exec(rest))) raw[a[1]] = QMO.xmlDecode(a[3] !== undefined ? a[3] : a[4]);
    var parentNs = stack[stack.length - 1].ns, ns = parentNs;
    Object.keys(raw).forEach(function (k) {
      if (k === 'xmlns' || k.indexOf('xmlns:') === 0) {
        if (ns === parentNs) ns = Object.assign({}, parentNs);
        ns[k === 'xmlns' ? '' : k.slice(6)] = raw[k];
      }
    });
    var resolve = function (qn, isAttr) {
      var c = qn.indexOf(':');
      if (c < 0) return (isAttr || !ns['']) ? qn : '{' + ns[''] + '}' + qn;
      var pre = qn.slice(0, c);
      return ns[pre] ? '{' + ns[pre] + '}' + qn.slice(c + 1) : qn;
    };
    var attrib = {};
    Object.keys(raw).forEach(function (k) {
      if (k === 'xmlns' || k.indexOf('xmlns:') === 0) return;
      attrib[resolve(k, true)] = raw[k];
    });
    var el = { tag: resolve(qname, false), attrib: attrib, text: '', tail: '', children: [] };
    stack[stack.length - 1].node.children.push(el);
    if (!selfClose) stack.push({ node: el, ns: ns });
    i = j + 1;
  }
  return root.children[0];
};

// ElementTree 흉내 — 바로 아래 자식 / 첫 자식 / 자기 포함 모든 자손 / 자기 빼고 첫 자손 / 글 모두
QMO.findall = function (el, tag) { return el.children.filter(function (c) { return c.tag === tag; }); };
QMO.find = function (el, tag) { return el.children.find(function (c) { return c.tag === tag; }) || null; };
QMO.iter = function (el, tag) {
  var out = [];
  (function w(e) { if (e.tag === tag) out.push(e); e.children.forEach(w); })(el);
  return out;
};
QMO.findDeep = function (el, tag) {
  for (var k = 0; k < el.children.length; k++) {
    var c = el.children[k];
    if (c.tag === tag) return c;
    var r = QMO.findDeep(c, tag);
    if (r) return r;
  }
  return null;
};
QMO.itertext = function (el) {
  var out = [el.text || ''];
  el.children.forEach(function (c) { out.push(QMO.itertext(c), c.tail || ''); });
  return out.join('');
};
