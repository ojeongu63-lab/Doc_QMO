"""QMO 명령

  qmo map 기본.hwpx 상세.hwpx [-o 결과폴더]   문서 지도를 만들고 뷰어(HTML)로 본다
  qmo viewer [-o 파일.html]                   빈 뷰어 — 브라우저에서 HWPX 를 끌어다 놓아 문서 지도를 본다
  qmo serve [--host 0.0.0.0] [--port 8600]    뷰어 서버 — 브라우저로 접속하면 늘 최신 뷰어가 열린다(.qmo.env 를 읽는다)
  qmo sample [-o 폴더]                        가짜 견본 HWPX 한 쌍을 만든다(내용은 지어낸 것)
"""
import argparse
import json
import os
import sys
import zipfile

from . import sample
from .docmap import build_map, link_pairs
from .hwpx import convert
from .viewer import build_html


def unique_name(path, used):
    name = os.path.splitext(os.path.basename(path))[0]
    base, k = name, 2
    while name in used:
        name = f"{base}_{k}"
        k += 1
    used.add(name)
    return name


def cmd_map(a):
    os.makedirs(a.out, exist_ok=True)
    docs, used = [], set()
    for f in a.files:
        if f.lower().endswith(".hwp"):
            print(f"[건너뜀] {f}: .hwp 는 읽지 못합니다. 한글에서 .hwpx 로 저장한 뒤 넣어 주세요.")
            continue
        try:
            d = convert(f)
        except zipfile.BadZipFile:
            print(f"[실패] {f}: HWPX(ZIP) 형식이 아닙니다.")
            continue
        except KeyError as e:
            print(f"[실패] {f}: 필요한 내부 파일이 없습니다 ({e}). 암호가 걸린 문서일 수 있습니다.")
            continue
        name = unique_name(f, used)
        docs.append({"name": name, "blocks": d["blocks"], "map": build_map(d, os.path.basename(f)), "tree": d})
    if not docs:
        return 1
    link_pairs([x["map"] for x in docs])
    for x in docs:
        m, name = x["map"], x["name"]
        for suffix, obj in (("_tree.json", x.pop("tree")), ("_map.json", m)):
            with open(os.path.join(a.out, name + suffix), "w", encoding="utf-8") as fp:
                json.dump(obj, fp, ensure_ascii=False, indent=1)
        s = m["summary"]
        kind = {"AN": "기본설계서", "DS": "상세설계서"}.get(m["kind"], "검토 대상 아님(분석서 등)")
        print(f"[지도] {name} — {kind}: 찾은 표 {s['roles_found']}개 · 못 찾은 표 {s['roles_missing']}개 · "
              f"항목 {s['items']}개(항목 표 있음 {s['items_with_table']}개)")
        if m["pair"]:
            print(f"       짝: {m['pair']['name']} ({m['pair']['how']})")
        for e in m["missing"]:
            print(f"       못 찾음: {e['label']}{' (없어도 되는 표)' if e['optional'] else ''}")
    html = (docs[0]["name"] + "_지도뷰어.html") if len(docs) == 1 else "문서지도뷰어.html"
    hp = os.path.join(a.out, html)
    with open(hp, "w", encoding="utf-8") as fp:
        fp.write(build_html(docs))
    print(f"[뷰어] {hp}")
    return 0


def cmd_viewer(a):
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fp:
        fp.write(build_html([]))
    print(f"[뷰어] {a.out} — 브라우저로 열고 HWPX 파일을 끌어다 놓으세요")
    return 0


def cmd_serve(a):
    from .server import start
    start(a.host, a.port, a.docs)
    return 0


def cmd_check(a):
    """HWPX 를 읽어 문서 지도를 만들고 검토 체크를 돌려 판정을 찍는다(-v 면 지적까지)"""
    from .checks import run_all
    maps = []
    for f in a.files:
        m = build_map(convert(f), os.path.basename(f))
        maps.append((f, m))
    link_pairs([m for _, m in maps])
    for (f, m), rs in zip(maps, run_all([m for _, m in maps])):
        print(f"■ {os.path.basename(f)} — {m['kind'] or '검토 대상 아님'}")
        if not rs:
            print("   (돌릴 체크 없음)")
        for r in rs:
            print(f"   {r['id']} {r['name']}: {r['verdict']}" + (f" (지적 {len(r['findings'])})" if r["findings"] else "")
                  + f" — {r['summary']}")
            for s in r["skipped"]:
                print(f"      못 함: {s}")
            for s in r["notes"]:
                print(f"      참고: {s}")
            if a.verbose:
                for x in r["findings"]:
                    print(f"      · [{x['view']}] {x['title']} | {x['message']}")
    return 0


def _load_selection(path):
    """선별 파일(판 1·2) 을 읽어 {문서 키: {열쇠: 결정}} 로 — 선별 파일이 아니면 ValueError"""
    try:
        with open(path, encoding="utf-8") as fh:
            obj = json.load(fh)
    except (OSError, ValueError) as e:
        raise ValueError(f"선별 파일을 읽지 못했습니다: {e}")
    if not isinstance(obj, dict) or obj.get("qmo_selection") not in (1, 2) or not isinstance(obj.get("docs"), dict):
        raise ValueError("선별 파일이 아닙니다")
    out = {}
    for dk, src in obj["docs"].items():
        ds = src.get("decisions") if isinstance(src, dict) else None
        out[dk] = {k: x for k, x in (ds or {}).items() if isinstance(x, dict)} if isinstance(ds, dict) else {}
    return out


def _by_check(counts):
    """{체크: 수} → '상세-04 1 · 상세-05 2' (체크 ID 차례)"""
    return " · ".join(f"{c} {n}" for c, n in sorted(counts.items()))


def _tally(label, counts):
    n = sum(counts.values())
    return f"{label} {n}" + (f"({_by_check(counts)})" if n else "")


def cmd_overlap(a):
    """겹친 지적 묶기 후보(강한·약한)를 세고, --sel 선별 파일이 있으면 검토자가 고른 것과 견준다. 지적 문구는 찍지 않는다"""
    from collections import Counter
    from .checks import run_all
    from .config import CFG
    from . import selkey
    sel = None
    if a.sel:
        try:
            sel = _load_selection(a.sel)
        except ValueError as e:
            print(f"qmo overlap: {e}", file=sys.stderr)
            return 2
    owner = CFG["overlap"]["owner"]
    maps = []
    for f in a.files:
        maps.append(build_map(convert(f), os.path.basename(f)))
    link_pairs(maps)
    results = run_all(maps)

    def dockey(m):
        # 선별의 문서 키(select_core.js S.docKey) — 문서번호, 없으면 파일 이름에서 확장자를 뗀 것
        return m["file"].get("docno") or os.path.splitext(m["file"]["name"])[0]
    key_of = {m["file"]["name"]: dockey(m) for m in maps}

    total = {"strong": Counter(), "weak": Counter(), "cls": Counter(), "weak_in": 0, "loose": Counter()}
    for m, rs in zip(maps, results):
        mine = {"strong": Counter(), "weak": Counter(), "cls": Counter(), "weak_in": 0, "loose": Counter()}
        decisions = (sel or {}).get(dockey(m), {})
        by_id = {r["id"]: r for r in rs}
        for it in selkey.items(rs):
            f = by_id[it["check"]]["findings"][it["fi"]]
            ov = f.get("overlap")
            d = decisions.get(it["key"])
            if ov and ov.get("into"):
                mine["strong"][it["check"]] += 1
                into = ov["into"]
                if d is None:
                    mine["cls"]["안 고름"] += 1
                elif d.get("choice") == "포함" and (d.get("into") or {}).get("check") == into["check"] \
                        and (d.get("into") or {}).get("doc") == key_of.get(into["doc"]):
                    mine["cls"]["포함"] += 1
                else:
                    mine["cls"]["다르게 고름"] += 1
            elif ov and it["check"] != owner:
                mine["weak"][it["check"]] += 1
                if d and d.get("choice") == "포함":
                    mine["weak_in"] += 1
            elif d and d.get("choice") == "포함":
                mine["loose"][f"{it['check']} → {(d.get('into') or {}).get('check', '?')}"] += 1
        for k in ("strong", "weak", "cls", "loose"):
            total[k].update(mine[k])
        total["weak_in"] += mine["weak_in"]
        print(f"■ {m['file']['name']}")
        _print_overlap(mine, sel is not None)
    if len(maps) > 1:
        print("■ 합계")
        _print_overlap(total, sel is not None)
    return 0


def _print_overlap(t, scored):
    print("   " + _tally("강한 후보", t["strong"]) + " · " + _tally("약한 후보", t["weak"]))
    if not scored:
        return
    ns, nw, nl = sum(t["strong"].values()), sum(t["weak"].values()), sum(t["loose"].values())
    c = t["cls"]
    print(f"   강한 후보 {ns}개 → 포함 {c['포함']} · 다르게 고름 {c['다르게 고름']} · 안 고름 {c['안 고름']}")
    print(f"   약한 후보 {nw}개 → 포함 {t['weak_in']}")
    print(f"   후보 없이 포함 {nl}개" + (f" ({_by_check(t['loose'])})" if nl else ""))


def cmd_sample(a):
    for p in sample.make_pair(a.out):
        print(p)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="qmo", description="설계서 검토 에이전트")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("map", help="문서 지도를 만들고 뷰어(HTML)로 본다")
    p.add_argument("files", nargs="+", help="HWPX 파일 (기본설계서·상세설계서)")
    p.add_argument("-o", "--out", default=os.path.join("out", "지도"), help="결과 폴더 (기본: out/지도)")
    p.set_defaults(fn=cmd_map)
    p = sub.add_parser("viewer", help="빈 뷰어(HWPX 를 끌어다 놓아 본다)를 만든다")
    p.add_argument("-o", "--out", default=os.path.join("out", "문서지도뷰어.html"))
    p.set_defaults(fn=cmd_viewer)
    p = sub.add_parser("serve", help="뷰어 서버를 띄운다")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=None, help="포트 (기본: .qmo.env 의 QMO_PORT, 없으면 8600)")
    p.add_argument("--docs", default=None, help="HWPX 문서 폴더 (기본: 프로젝트의 documents/)")
    p.set_defaults(fn=cmd_serve)
    p = sub.add_parser("check", help="검토 체크를 돌려 판정을 찍는다")
    p.add_argument("files", nargs="+", help="HWPX 파일 (기본설계서·상세설계서)")
    p.add_argument("-v", "--verbose", action="store_true", help="지적까지 찍는다")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("overlap", help="겹친 지적 묶기 후보를 세고, 선별 파일과 견준다")
    p.add_argument("files", nargs="+", help="HWPX 파일 (기본설계서·상세설계서)")
    p.add_argument("--sel", default=None, help="브라우저에서 내보낸 선별 파일(.json)")
    p.set_defaults(fn=cmd_overlap)
    p = sub.add_parser("sample", help="가짜 견본 HWPX 한 쌍을 만든다")
    p.add_argument("-o", "--out", default=os.path.join("documents", "샘플"))
    p.set_defaults(fn=cmd_sample)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
