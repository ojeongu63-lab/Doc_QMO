// HWPX(ZIP) 읽기 — 브라우저 안에서. 압축 풀기는 브라우저의 DecompressionStream('deflate-raw') 를 쓴다.
// 시험(node)에서는 QMO.inflateRaw 를 zlib 으로 바꿔 끼운다.
var QMO = (typeof QMO !== 'undefined') ? QMO : {};

QMO.inflateRaw = function (u8) {
  if (typeof DecompressionStream === 'undefined') {
    return Promise.reject(new Error('이 브라우저는 압축 풀기(DecompressionStream)를 지원하지 않습니다. 최신 Chrome·Edge·Firefox 로 열어 주세요.'));
  }
  var stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
  return new Response(stream).arrayBuffer().then(function (b) { return new Uint8Array(b); });
};

// ArrayBuffer → { names: [...], read(name) → Promise<글> }
QMO.readZip = function (buf) {
  var u8 = new Uint8Array(buf);
  var dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  var eocd = -1;
  for (var i = u8.length - 22; i >= Math.max(0, u8.length - 22 - 65535); i--) {
    if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error('ZIP 형식이 아닙니다(HWPX 가 아닌 파일일 수 있습니다).');
  var count = dv.getUint16(eocd + 10, true);
  var p = dv.getUint32(eocd + 16, true);
  var entries = {};
  var utf8 = new TextDecoder('utf-8');
  for (var n = 0; n < count; n++) {
    if (dv.getUint32(p, true) !== 0x02014b50) throw new Error('ZIP 목록이 깨져 있습니다.');
    var method = dv.getUint16(p + 10, true);
    var csize = dv.getUint32(p + 20, true);
    var nlen = dv.getUint16(p + 28, true), xlen = dv.getUint16(p + 30, true), clen = dv.getUint16(p + 32, true);
    var off = dv.getUint32(p + 42, true);
    var name = utf8.decode(u8.subarray(p + 46, p + 46 + nlen));
    entries[name] = { method: method, csize: csize, off: off };
    p += 46 + nlen + xlen + clen;
  }
  return {
    names: Object.keys(entries),
    read: function (name) {
      var e = entries[name];
      if (!e) return Promise.reject(new Error('필요한 내부 파일이 없습니다: ' + name + ' (암호가 걸린 문서일 수 있습니다)'));
      var start = e.off + 30 + dv.getUint16(e.off + 26, true) + dv.getUint16(e.off + 28, true);
      var data = u8.subarray(start, start + e.csize);
      var got = e.method === 0 ? Promise.resolve(data)
        : e.method === 8 ? QMO.inflateRaw(data)
        : Promise.reject(new Error('지원하지 않는 압축 방식(' + e.method + '): ' + name));
      return got.then(function (b) { return utf8.decode(b); });
    }
  };
};
