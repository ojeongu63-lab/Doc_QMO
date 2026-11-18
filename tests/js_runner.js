// 시험용: 브라우저용 JavaScript(src/qmo/viewer/js)를 node 에서 돌려 HWPX → {tree, map} JSON 을 낸다.
// 쓰는 법: node js_runner.js <js 폴더> <설정 JSON 파일> <HWPX>...
const fs = require('fs'), zlib = require('zlib'), vm = require('vm'), path = require('path');
const { TextDecoder } = require('util');
const [jsDir, cfgPath, ...files] = process.argv.slice(2);
const ctx = { console, TextDecoder, Object, Array, String, Math, JSON, Promise, Error, parseInt, Uint8Array, DataView, Set };
vm.createContext(ctx);
for (const f of ['zip.js', 'xml.js', 'reader.js', 'docmap.js'])
  vm.runInContext(fs.readFileSync(path.join(jsDir, f), 'utf8'), ctx, { filename: f });
vm.runInContext('QMO.inflateRaw = function (u8) { return Promise.resolve(new Uint8Array(__inflate(u8))); };',
  Object.assign(ctx, { __inflate: u8 => zlib.inflateRawSync(Buffer.from(u8)) }));
const CFG = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
(async () => {
  const out = [];
  for (const f of files) {
    const buf = fs.readFileSync(f);
    const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
    const tree = await ctx.QMO.convert(ab, path.basename(f));
    out.push({ tree, map: ctx.QMO.buildMap(tree, path.basename(f), CFG) });
  }
  ctx.QMO.linkPairs(out.map(x => x.map));
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
