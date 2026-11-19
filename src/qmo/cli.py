"""QMO 명령

  qmo map 기본.hwpx 상세.hwpx [-o 결과폴더]   문서 지도를 만들고 뷰어(HTML)로 본다
  qmo viewer [-o 파일.html]                   빈 뷰어 — 브라우저에서 HWPX 를 끌어다 놓아 문서 지도를 본다
  qmo serve [--host 0.0.0.0] [--port 8600]    뷰어 서버 — 브라우저로 접속하면 늘 최신 뷰어가 열린다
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
    from .server import serve
    serve(a.host, a.port, a.docs)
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
    p.add_argument("--port", type=int, default=8600)
    p.add_argument("--docs", default=None, help="HWPX 문서 폴더 (기본: 프로젝트의 documents/)")
    p.set_defaults(fn=cmd_serve)
    p = sub.add_parser("check", help="검토 체크를 돌려 판정을 찍는다")
    p.add_argument("files", nargs="+", help="HWPX 파일 (기본설계서·상세설계서)")
    p.add_argument("-v", "--verbose", action="store_true", help="지적까지 찍는다")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("sample", help="가짜 견본 HWPX 한 쌍을 만든다")
    p.add_argument("-o", "--out", default=os.path.join("documents", "샘플"))
    p.set_defaults(fn=cmd_sample)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
