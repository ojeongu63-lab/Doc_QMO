# -*- coding: utf-8 -*-
"""
추적성(문서 간) 체크 추적-01 ~ 추적-04 (명세 7.4) — 문서쌍에 한 번 돌린다: fn(기본설계서 지도, 상세설계서 지도).

두 문서의 코드가 달라도 ID 를 그대로 견준다(보정 없음 — 명세 결정 #18).
추적-02·03 은 결과에 정·역방향 매트릭스를 붙인다(result['매트릭스'], 명세 8.3).
"""
from collections import Counter, OrderedDict, defaultdict

from .. import idutil as iu
from ..model import CFG, cell, k
from ..result import absent, check, ev_row, evidence, finding, item, outside, result, tag
from .common import tab_name, unavailable
from .detail import SUB_LISTS, appendix_map, body_source, ids_text, is_blank_tbd
from .places import collect, shown

PAIR = '문서쌍'


def an_docno(an):
    return an.file.get('docno') or (iu.RE_DOCNO.search(an.cover.get('문서번호', '')) or [''])[0]


def an_defined(an):
    """기본설계서가 정의한 요구사항 ID → 이름. 장절 제목·항목 표·목록·추적성 표 어디든 있으면 정의된 것"""
    out = OrderedDict()
    for x in an.list_items:
        i = k(x['id'])
        if iu.RE_RQ.fullmatch(i):
            out.setdefault(i, x['title'].strip())
    for i, it in an.items.items():
        if i.startswith('RQ-'):
            nm = it.get('table_name') or it.get('name') or ''
            if not out.get(i):
                out[i] = nm.strip()
    tr = an.tables.get('an_trace')
    if tr and tr['cols'].get('rq') is not None:
        t = tr['table']
        for r in range(1, t['rows']):
            for i in sorted(x for x in iu.expand(cell(t, r, tr['cols']['rq']))[0] if x.startswith('RQ-')):
                out.setdefault(i, '')
    return out


def cited_in(text, docno):
    """출처 글에서 입력 기본설계서를 가리키는 RQ — 다른 문서번호를 붙여 인용한 것은 뺀다(명세 추적-01).
    → (입력 기본설계서 RQ 집합, 다른 기본설계서 RQ 집합)"""
    every = iu.rq_set(text)
    other = set()
    for c in iu.parse_sources(text)['cites']:
        if c['docno'] and docno and c['docno'] != docno:
            other |= set(c['ids'])
    return every - other, other


def citations(ds, docno):
    """상세설계서가 요구사항을 인용한 곳 모두 → {RQ: [(곳, 설계 항목 또는 행, 자리)]}, 다른 문서 인용 수"""
    D = '상세'
    out, other = defaultdict(list), set()
    for i, it in ds.items.items():
        b = body_source(ds, i)
        if b is None or not i.startswith('DS-'):
            continue
        mine, oth = cited_in(b, docno)
        other |= oth
        for q in mine:
            out[q].append(('본문 출처', i, {'문서': D, '칸': '출처', '식별자': [i]}))
    for key, (_, label) in SUB_LISTS.items():
        for r in ds.lists.get(key, []):
            for q in iu.rq_set(r['rq']):
                out[q].append((label, r['id'] or f"{r['row']}행", {'문서': D, '표': tab_name(ds, key), '식별자': [q]}))
    for c in ds.components['list'] if hasattr(ds, 'components') else []:
        for q in iu.rq_set(c['rq']):
            out[q].append(('컴포넌트 목록', ' '.join(c['name'].split()), {'문서': D, '표': tab_name(ds, 'ds_components'), '식별자': [q]}))
    tr = ds.tables.get('ds_appendix')
    if tr and tr['cols'].get('rq') is not None:
        # 부록 A 는 행마다 — 설계 항목 ID 가 아니라 장절('품질 요구사항 적용 설계')에 대응시킨 행도 인용이다
        t, cq, cd = tr['table'], tr['cols']['rq'], tr['cols'].get('ds')
        for r in range(1, t['rows']):
            who = shown(cell(t, r, cd), 30) if cd is not None else f'{r + 1}행'
            for q in iu.rq_set(cell(t, r, cq)):
                out[q].append(('부록 A', who or f'{r + 1}행', {'문서': D, '표': tab_name(ds, 'ds_appendix'), '식별자': [q]}))
    # 그 밖에 '관련 요구사항' 칸이 있는 표(화면 목록 등)
    known = {id(x['table']) for x in (ds.tables.get(key) for key in (*SUB_LISTS, 'ds_components', 'ds_appendix')) if x}
    known |= {id(it['table']) for it in ds.items.values() if it.get('table') is not None}
    keys = [k(x) for x in CFG['trace']['cite_columns']]
    for ti, t in enumerate(ds.doc.tables):
        if t.get('toc') or t.get('form') or id(t) in known:
            continue
        cq = next((c for c in range(t['cols']) if any(x in k(cell(t, 0, c)) for x in keys)), None)
        if cq is None:
            continue
        cap = ' '.join((t['caption'] or '').split())
        name = shown(cap if cap and len(cap) <= 20 else (t.get('sec_title') or cap or '목록 표'), 20)   # 표 이름이 긴 문장이면 절 제목
        for r in range(1, t['rows']):
            for q in iu.rq_set(cell(t, r, cq)):
                out[q].append((name, f'{r + 1}행', {'문서': D, '표번호': ti, '행': r + 1, '글': q}))
    return out, other


# ---------------------------------------------------------------- 추적-01 인용 ID 실존
@check('추적-01', '추적성', '추적성', '인용 ID 실존', target='pair')
def t01(an, ds):
    defined = an_defined(an)
    cites, other = citations(ds, an_docno(an))
    fs, ev = [], []
    A, B = '상세설계서에서 인용한 곳', '기본설계서'
    an_tn = tab_name(an, 'item_list')
    for q in sorted(cites):
        where = OrderedDict()
        for place, who, w in cites[q]:
            where.setdefault(place, []).append(who)
        said = '; '.join(f'{p} {ids_text(set(ws), None)}' for p, ws in where.items())     # 인용한 설계 항목은 모두(항목 목록에 없음)
        found = q in defined
        ws = [tag(w, A, f'{place} {who}', not found) for place, who, w in cites[q]][:20]
        if not found:
            desc = '기본설계서에 없는 요구사항 — 인용한 곳: ' + said
            fs.append(finding(q, desc, 항목=[item(q, desc, ws)], 자리=ws))
        ev.append(ev_row(q, {A: said, B: f'있음 — {defined[q]}' if found and defined[q] else '있음' if found else '(없음)'},
                         {A: [w for _, _, w in cites[q]][:20], **({B: {'문서': '기본', '표': an_tn, '식별자': [q]}} if found else {})},
                         '있음' if found else '기본설계서에 없음', [] if found else [B]))
    detail = f'인용한 요구사항 {len(cites)}개, 기본설계서에 정의된 요구사항 {len(defined)}개'
    if other:
        detail += f', 다른 기본설계서를 문서번호로 인용한 {len(other)}개는 뺌'
    return result('추적-01', PAIR, fs, 상세=detail,
                  근거=evidence((A, B), ev, '상세설계서가 요구사항을 인용한 곳(본문 출처·하위 목록·컴포넌트 목록·부록 A·관련 요구사항 칸이 있는 표)을 '
                                '모두 모아, 인용한 요구사항마다 기본설계서(목록·장절 제목·항목 표·추적성 표)에 있는지 봄'))


# ---------------------------------------------------------------- 추적-02 정방향 커버리지
@check('추적-02', '추적성', '추적성', '정방향 커버리지 (기본 → 상세)', target='pair')
def t02(an, ds):
    defined = an_defined(an)
    cites, _ = citations(ds, an_docno(an))
    rows, miss, ev = [], [], []
    A, B, C = '기본설계서 요구사항', '반영한 설계 항목(본문 출처)', '본문 출처 밖 인용'
    for q, name in defined.items():
        by = sorted({who for place, who, _ in cites.get(q, []) if place == '본문 출처'})
        elsewhere = sorted({place for place, _, _ in cites.get(q, []) if place != '본문 출처'})
        rows.append(OrderedDict([('RQ ID', q), ('종류', iu.kind_of(q)), ('제목', name), ('반영 DS ID', ', '.join(by)),
                                 ('반영 건수', len(by)), ('반영 여부', '반영' if by else '미반영'),
                                 ('본문 출처 밖 인용', '' if by else ', '.join(elsewhere)), ('미반영 사유', '')]))
        out_w = [(f'{place} {who}', w) for place, who, w in cites.get(q, []) if place != '본문 출처']
        ev.append(ev_row(q, {A: name or '(이름 없음)', B: ', '.join(by) or '(없음)',
                             C: '; '.join(dict.fromkeys(f'{place} {who}' for place, who, _ in cites.get(q, []) if place != '본문 출처')) or '—'},
                         {A: {'문서': '기본', '절': [q]}, B: [{'문서': '상세', '칸': '출처', '식별자': [d]} for d in by][:20],
                          C: [w for _, w in out_w][:20]},
                         '반영' if by else '미반영', [] if by else [B]))
        if not by:
            miss.append((q, elsewhere, name, out_w))
    fs = []
    if miss:
        kinds = Counter(iu.kind_of(q) for q, *_ in miss)
        its = [item(q, '어느 설계 항목의 본문 출처에도 없음' + (f" — {'·'.join(e)}에만 있음" if e else ''),
                    [tag({'문서': '기본', '절': [q]}, A, nm, True), absent('상세', B)] + [tag(w, C, v) for v, w in ow[:10]])
               for q, e, nm, ow in miss]
        fs.append(finding('기본설계서 요구사항', f"미반영 {len(miss)}개 / {len(defined)}개 — "
                          + ', '.join(f'{kd} {n}' for kd, n in sorted(kinds.items())) + ' (사유 기재 요청)',
                          항목=its, 자리=[x['자리'][0] for x in its][:20]))
    n_in = len(defined) - len(miss)
    rate = f'{n_in / len(defined) * 100:.0f}%' if defined else '-'
    r = result('추적-02', PAIR, fs, 상세=f'반영률 {n_in}/{len(defined)} ({rate})',
               근거=evidence((A, B, C), ev, '기본설계서에 정의된 요구사항마다, 상세설계서 설계 항목 표의 출처 칸에 적혀 있으면 반영. '
                             '컴포넌트 목록·부록 A 등 요약표에만 있으면 미반영으로 보고 그 곳을 적음(결정 #24)'))
    r['매트릭스'] = rows
    return r


# ---------------------------------------------------------------- 추적-03 역방향 출처 존재
@check('추적-03', '추적성', '추적성', '역방향 출처 존재 (상세 → 기본)', target='pair')
def t03(an, ds):
    ap = appendix_map(ds)
    has_ap = ds.tables.get('ds_appendix') is not None
    ap_tn = tab_name(ds, 'ds_appendix')
    rows, bad, ev = [], [], []
    A, B = '본문 출처', '부록 A 기본설계서 식별자'
    missing = ('없음(빈칸)', 'TBD', '출처 칸 없음')
    for i, it in ds.items.items():
        if not i.startswith('DS-'):
            continue
        b = body_source(ds, i)
        e = ap.get(i)
        if b is None:
            have = '항목 표 없음' if it.get('table') is None else '출처 칸 없음'
        elif not b.strip():
            have = '없음(빈칸)'
        elif iu.has_tbd(b) and not iu.rq_set(b):
            have = 'TBD'
        else:
            have = '있음'
        ap_txt = '' if e is None else ('TBD' if e['tbd'] and not e['rq'] else ', '.join(sorted(e['rq'])))
        if e is None:
            same = '부록 A 없음' if has_ap else '-'
        elif b is None:
            same = '-'
        else:
            ta, tb = e['tbd'] or not e['rq'], is_blank_tbd(b)
            same = ('둘 다 TBD' if ta and tb else '불일치' if ta or tb
                    else '일치' if e['rq'] == iu.rq_set(b) else '불일치')
        rows.append(OrderedDict([('DS ID', i), ('종류', it['kind']), ('이름', it.get('name') or it.get('table_name', '')),
                                 ('본문 출처', shown(b or '', 120)), ('부록 A 기본설계서 식별자', ap_txt),
                                 ('출처 유무', have), ('본문-부록A 일치', same)]))
        sw = {'문서': '상세', '칸': '출처', '식별자': [i]}
        ev.append(ev_row(i, {A: b if b is not None and b.strip() else f'({have})', B: f"{ap_txt or '(없음)'} — {same}" if e is not None else '(부록 A 에 없음)'},
                         {**({A: sw} if it.get('table') is not None else {}), **({B: {'문서': '상세', '표': ap_tn, '식별자': [i]}} if e else {})},
                         f'출처 {have}', [A] if have in missing else []))
        if have in missing:
            bad.append(item(i, f'출처 {have}', [tag(sw, A, b or '', True)]))
    fs = []
    if bad:
        fs.append(finding('설계 항목 출처', f'출처가 없거나 TBD 인 설계 항목 {len(bad)}개: {ids_text([x["id"] for x in bad])}',
                          항목=bad, 자리=[x['자리'][0] for x in bad][:20]))
    cnt = Counter(r_['본문-부록A 일치'] for r_ in rows)
    r = result('추적-03', PAIR, fs, 상세=f"설계 항목 {len(rows)}개, 출처 없음·TBD {len(bad)} · 본문-부록A "
                                        + ', '.join(f'{x} {n}' for x, n in cnt.most_common()),
               근거=evidence((A, B), ev, '상세설계서 설계 항목마다 항목 표의 출처 칸에 요구사항이 적혀 있는지(빈칸·TBD·칸 없음은 지적). '
                             '부록 A 와의 일치는 참고로 함께 적음(판정은 상세-06)'))
    r['매트릭스'] = rows
    return r


# ---------------------------------------------------------------- 추적-04 문서 간 구성·분류코드 일치 (← E20)
def code_counts(m, pos):
    """그 문서가 부여한 식별자(기본 RQ, 상세 DS)의 pos 자리 코드(2 구성, 3 분류)별 개수 → (Counter, 처음 나온 차례)"""
    pfx = 'RQ-' if m.kind == 'AN' else 'DS-'
    seen = OrderedDict()
    for x in iu.RE_ID.findall(iu.unglue(m.doc.blob)):
        if x.startswith(pfx):
            seen.setdefault(x, None)
    return Counter(x.split('-')[pos] for x in seen), list(OrderedDict.fromkeys(x.split('-')[pos] for x in seen))


def main_code(m, pos):
    """pos 자리 코드의 최빈값. 같으면 먼저 나온 것"""
    cnt, order = code_counts(m, pos)
    return max(cnt, key=lambda c: (cnt[c], -order.index(c))) if cnt else None


@check('추적-04', '추적성', '형식', '문서 간 구성·분류코드 일치', target='pair')
def t04(an, ds):
    fs, done, ev = [], [], []
    A, B = '기본설계서', '상세설계서'
    COUNTED = '문서 전체 식별자에서 셈'

    def shown_counts(m, pos, main):
        cnt, _ = code_counts(m, pos)
        return f"주 {main} — " + ', '.join(f'{c} {n}개' for c, n in cnt.most_common())
    for pos, label in ((2, '구성코드'), (3, '분류코드')):
        a, d = main_code(an, pos), main_code(ds, pos)
        if not a or not d:
            continue
        done.append(f'{label} {a}/{d}')
        av, dv = shown_counts(an, pos, a), shown_counts(ds, pos, d)
        if a != d:
            where = [outside(A, av, f'기본설계서 {COUNTED}', True), outside(B, dv, f'상세설계서 {COUNTED}', True)]
            fs.append(finding(label, f'{label} 기본설계서 {a} vs 상세설계서 {d}', 항목=[item(label, '다름', where)]))
        ev.append(ev_row(label, {A: av, B: dv}, {A: {'밖': f'기본설계서 {COUNTED}'}, B: {'밖': f'상세설계서 {COUNTED}'}},
                         '같음' if a == d else '다름', [] if a == d else [A, B]))
    if not done:
        return result('추적-04', PAIR, 미수행=['그 문서가 부여한 식별자가 없음'], performed=False)
    return result('추적-04', PAIR, fs, 상세='주 코드(기본/상세) ' + ', '.join(done),
                  근거=evidence((A, B), ev, '두 문서가 각자 부여한 식별자(기본 RQ, 상세 DS)를 문서 전체 글에서 모아 구성코드(셋째 자리)·분류코드(넷째 자리)별로 세고, '
                                '가장 많은 코드(주 코드)끼리 견줌'))



# ---------------------------------------------------------------- 추적-05 인용 요구사항 명칭 일치 (2026-10-12 추가, ← 지금 도구 E08 의 부록 A 부분)
@check('추적-05', '추적성', '추적성', '인용 요구사항 명칭 일치', target='pair')
def t05(an, ds):
    """상세설계서 부록 A 의 '기본설계서 식별자명'이 기본설계서에 적힌 그 요구사항의 이름과 같은지.
    기본설계서 안에서 이름이 여러 개면(기본-01 이 볼 일) 그 가운데 하나와 같으면 된다. 뜻이 다르면 불일치, 공백만 다르면 표기 차이."""
    why = unavailable(ds, 'ds_appendix', 'rq') or unavailable(ds, 'ds_appendix', 'rq_name')
    if why:
        return result('추적-05', PAIR, 미수행=[why], performed=False)
    places, _, _ = collect(an)
    an_names = defaultdict(list)                 # RQ → [(위치, 이름)]
    for p in places:
        for i, nm in p['names'].items():
            if nm and not iu.is_tbd(nm):
                an_names[i].append((p['이름'], nm))
    tr = ds.tables['ds_appendix']
    t, cq, cn = tr['table'], tr['cols']['rq'], tr['cols']['rq_name']
    tn, an_tn = tab_name(ds, 'ds_appendix'), tab_name(an, 'item_list')
    seen = OrderedDict()                          # RQ → {부록 A 이름: 행들}
    multi = 0
    for r in range(1, t['rows']):
        qs = iu.rq_set(cell(t, r, cq))
        name = cell(t, r, cn).strip()
        if not qs or not name or iu.is_tbd(name):
            continue
        if len(qs) > 1:                           # 한 칸에 요구사항 여럿 — 이름을 짝지을 수 없다
            multi += 1
            continue
        q = qs.pop()
        if q in an_names:
            seen.setdefault(q, OrderedDict()).setdefault(name, []).append(r + 1)
    fs, ev = [], []
    A, B = '부록 A 이름', '기본설계서 이름'
    for q, names in seen.items():
        ref = an_names[q]
        keys = {k(n) for _, n in ref}
        main_place, main_name = next(((p, n) for p, n in ref if p == '목록'), ref[0])
        aw, bw = {'문서': '상세', '표': tn, '식별자': [q]}, {'문서': '기본', '표': an_tn, '식별자': [q]}
        bad = [n for n in names if k(n) not in keys]
        spaced = [n for n in names if k(n) in keys and all(iu.form_diff(n, x) for _, x in ref if k(x) == k(n))]
        a_val = ' / '.join(names)
        b_val = f"{main_name} ({main_place})" + (f' 외 {len(keys) - 1}가지' if len(keys) > 1 else '')
        if bad:                                   # 요구사항 ID 당 1건 — 부록 A 행마다 이름이 다르면 모두 적는다
            where = [tag(aw, A, ' / '.join(bad), True), tag(bw, B, b_val, True)]
            desc = '부록 A ' + ', '.join(f"'{shown(n)}'" for n in bad) + f" vs 기본설계서 {main_place} '{shown(main_name)}'"
            fs.append(finding(q, '명칭 불일치: ' + desc, 항목=[item(q, desc, where)], 자리=where))
        if spaced:
            same = next(x for _, x in ref if k(x) == k(spaced[0]))
            where = [tag(aw, A, spaced[0], True), tag(bw, B, same, True)]
            desc = f"부록 A '{shown(spaced[0])}' / 기본설계서 '{shown(same)}'"
            fs.append(finding(q, '표기 차이(공백): ' + desc, 관점='형식', 항목=[item(q, desc, where)], 자리=where))
        verdict = ' · '.join(x for x, on in (('명칭 불일치', bad), ('표기 차이', spaced)) if on) or '같음'
        ev.append(ev_row(q, {A: a_val, B: b_val}, {A: aw, B: bw}, verdict, [] if verdict == '같음' else [A, B]))
    detail = f'부록 A 에 이름을 적은 요구사항 {len(seen)}개 비교'
    if multi:
        detail += f', 한 칸에 요구사항을 여럿 적어 이름을 짝지을 수 없는 행 {multi}개는 뺌'
    return result('추적-05', PAIR, fs, 상세=detail,
                  근거=evidence([A, B], ev, '부록 A 에 이름을 적은 요구사항마다, 그 이름이 기본설계서(목록·장절 제목·본문 표·추적성 표)에 적힌 이름 가운데 하나와 같은지'))
