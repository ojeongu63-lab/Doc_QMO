# -*- coding: utf-8 -*-
"""
기본설계서 내 체크 기본-01 ~ 기본-04 (명세 7.2) — 기본설계서(AN)에만 돌린다.
"""
from collections import OrderedDict, defaultdict

import trace_check as tc

from .. import idutil as iu
from ..model import cell, k
from ..result import check, ev_row, evidence, finding, item, result, tag
from .common import dk, tab_name, unavailable
from .places import names_check, presence_check, shown


@check('기본-01', '기본설계서 내', '구조', 'ID별 명칭 일치', target='AN')
def b01(m):
    return names_check('기본-01', m)


@check('기본-02', '기본설계서 내', '구조', 'ID 존재·순서', target='AN')
def b02(m):
    return presence_check('기본-02', m)


# ---------------------------------------------------------------- 기본-03 본문 표 출처 ↔ 추적성 표 출처
def lines(x):
    return [ln for ln in (x or '').split('\n') if ln.strip()]


@check('기본-03', '기본설계서 내', '추적성', '본문 표 출처 ↔ 추적성 표 출처', target='AN')
def b03(m):
    why = unavailable(m, 'an_trace', 'source') or unavailable(m, 'an_trace', 'rq')
    if why:
        return result('기본-03', m.kind, 미수행=[why], performed=False)
    tr = m.tables['an_trace']
    t, cs, ci = tr['table'], tr['cols']['source'], tr['cols']['rq']
    tn = tab_name(m, 'an_trace')
    trace, merged = OrderedDict(), set()
    for r in range(1, t['rows']):
        if tc.is_group_row(t['grid'], r, t['cols']):
            continue
        v = cell(t, r, cs)
        for i in sorted(x for x in iu.expand(cell(t, r, ci))[0] if x.startswith('RQ-')):
            # 출처 칸을 세로로 합쳐 여러 요구사항에 한 번 적은 값도 그 요구사항들의 출처로 본다(2026-10-12 사용자 결정 ⓒ)
            if tc.is_group_cell(t['grid'], r, cs):
                merged.add(i)
            vs = trace.setdefault(i, [])
            if v.strip() and v not in vs:
                vs.append(v)
    D = dk(m)
    A, B = '본문 표 출처', '추적성 표 출처'
    fs, n, ev = [], 0, []
    body = [i for i, it in m.items.items() if i.startswith('RQ-') and it.get('table') is not None]
    for i in list(trace) + [x for x in body if x not in trace]:
        it = m.items.get(i)
        wa, wb = {'문서': D, '칸': '출처', '식별자': [i]}, {'문서': D, '표': tn, '식별자': [i]}
        if i not in trace:
            ev.append(ev_row(i, {A: it['rows'].get('출처', ''), B: '(없음)'}, {A: wa}, '비교 안 함 — 추적성 표에 없음(기본-02 가 봄)', [B]))
            continue
        b = '\n'.join(trace[i])
        if not it or it.get('table') is None:
            ev.append(ev_row(i, {A: '(없음)', B: b}, {B: wb}, '비교 안 함 — 본문 항목 표 없음(기본-02 가 봄)', [A]))
            continue
        a = it['rows'].get('출처', '')
        n += 1
        note = ' (추적성 표는 출처 칸을 여러 요구사항 줄에 걸쳐 합쳐 적음)' if i in merged else ''
        same = k(a) == k(b) or sorted(k(x) for x in lines(a)) == sorted(k(x) for x in lines(b))
        spaced = same and k(a) == k(b) and iu.form_diff(a, b)
        where = [tag(wa, A, a, not same or spaced), tag(wb, B, b, not same or spaced)]
        if not same:
            desc = f"본문 표 '{shown(a, 80) or '(빈칸)'}' vs 추적성 표 '{shown(b, 80) or '(빈칸)'}'{note}"
            fs.append(finding(i, '출처 불일치: ' + desc, 항목=[item(i, desc, where)], 자리=where))
        elif spaced:
            desc = f"본문 표 '{shown(a, 80)}' / 추적성 표 '{shown(b, 80)}'{note}"
            fs.append(finding(i, '표기 차이(공백): ' + desc, 관점='형식', 항목=[item(i, desc, where)], 자리=where))
        verdict = '출처 불일치' if not same else '표기 차이' if spaced else '같음'
        ev.append(ev_row(i, {A: a or '(빈칸)', B: b or '(빈칸)'}, {A: wa, B: wb}, verdict + ('' if not note else ' — 추적성 표 합친 칸'),
                         [] if verdict == '같음' else [A, B]))
    return result('기본-03', m.kind, fs, 상세=f'두 곳에 모두 있는 요구사항 {n}개 비교',
                  근거=evidence([A, B], ev, '요구사항마다 본문 항목 표의 출처 칸과 요구사항 추적성 표의 출처 칸을 견줌(줄 차례는 보지 않음)'))


# ---------------------------------------------------------------- 기본-04 우선순위 값 정의 ↔ 사용
@check('기본-04', '기본설계서 내', '구조', '우선순위 값 정의 ↔ 사용', target='AN')
def b04(m):
    why = unavailable(m, 'priority_def')
    if why:
        return result('기본-04', m.kind, 미수행=[why], performed=False)
    t = m.tables['priority_def']['table']
    defined = [k(cell(t, r, 0)) for r in range(1, t['rows']) if k(cell(t, r, 0))]
    ti = next((n for n, x in enumerate(m.doc.tables) if x is t), None)
    def_row = {k(cell(t, r, 0)): r + 1 for r in range(1, t['rows']) if k(cell(t, r, 0))}
    used = defaultdict(list)
    for i, it in sorted(m.items.items()):
        if i.startswith('RQ-') and it.get('table') is not None:
            used[k(it.get('priority', ''))].append(i)
    A, B = '본문 표 우선순위', '우선순위 정의표'
    fs, ev = [], []
    for v, ids in sorted(used.items()):
        ok = v in defined
        dw = {'문서': dk(m), '표번호': ti, '행': def_row[v], '글': ''} if ok else None
        for i in ids:
            iw = {'문서': dk(m), '칸': 'ID', '식별자': [i]}
            ev.append(ev_row(i, {A: v or '(빈칸)', B: f'정의됨 ({def_row[v]}행)' if ok else f"정의 안 됨 — 정의는 {', '.join(defined)}"},
                             {A: iw, **({B: dw} if dw else {})}, '정의된 값' if ok else '정의 안 된 값', [] if ok else [A, B]))
        if ok:
            continue
        where = [tag({'문서': dk(m), '칸': 'ID', '식별자': [i]}, A, v or '(빈칸)', True) for i in ids]
        fs.append(finding(f"우선순위 '{v or '(빈칸)'}'",
                          f"우선순위 정의표({', '.join(defined)})에 없는 값 — 요구사항 {len(ids)}개: {', '.join(ids)}",
                          항목=[item(i, f"우선순위 '{v or '(빈칸)'}'", [w]) for i, w in zip(ids, where)], 자리=where[:20]))
    use = ', '.join((v or '(빈칸)') + f' {len(x)}' for v, x in sorted(used.items()))
    return result('기본-04', m.kind, fs, 상세=f"정의 {', '.join(defined)} / 사용 {use}",
                  근거=evidence((A, B), ev, '요구사항 항목 표마다 우선순위 칸의 값을 읽어, 우선순위 정의표 첫 칸에 있는 값인지 봄(공백 무시)'))
