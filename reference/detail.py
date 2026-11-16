# -*- coding: utf-8 -*-
"""
상세설계서 내 체크 상세-01 ~ 상세-06 (명세 7.3) — 상세설계서(DS)에만 돌린다.

상세-04 의 '다른 문서명'은 짝 기본설계서가 있어야 본다(m.partner — run.review 가 넣는다. 없으면 그 부분만 미수행).
"""
import re
from collections import OrderedDict, defaultdict

import trace_check as tc

from .. import idutil as iu
from ..model import cell, k
from ..result import check, ev_row, evidence, finding, item, result, tag
from .common import dk, sec_loc, tab_name, unavailable
from .places import names_check, plain_judge, presence_check, shown

# 하위 목록 → (종류코드, 이름)
SUB_LISTS = OrderedDict([('ds_sequences', ('SED', '시퀀스 목록')), ('ds_interfaces', ('SID', '인터페이스 목록')),
                         ('ds_tables', ('SBD', '테이블 목록'))])


def table_no(m, key):
    tr = m.tables.get(key)
    return next((n for n, t in enumerate(m.doc.tables) if tr and t is tr['table']), None)


def row_where(m, key, row):
    """목록 표의 그 행 — 원문 보기가 행 전체를 칠한다"""
    return {'문서': dk(m), '표번호': table_no(m, key), '행': row, '글': ''}


def sec_where(m, si):
    return {'문서': dk(m), '절번호': si, '글': ''}


def sub_list_unavailable(m, key, col=None):
    """하위 목록을 못 쓰면 사유. 테이블 목록은 필수 표가 아니라 테이블(SBD) 항목이 없으면 사유도 없다(None, False)."""
    kd = SUB_LISTS[key][0]
    if m.tables.get(key) is None and key not in iu.CFG['required_tables']['DS'] \
            and not any(it['kind'] == kd for it in m.items.values()):
        return None, False
    why = unavailable(m, key, col)
    return why, why is None


def is_blank_tbd(x):
    return not (x or '').strip() or iu.has_tbd(x)


def ids_text(ids, n=6):
    """ID 목록 글 — n 개 넘으면 '외 k개'. n=None 이면 모두(항목 목록에 없는 ID 라 줄이면 그 정보가 사라지는 곳)"""
    ids = sorted(ids)
    if n is None:
        return ', '.join(ids)
    return ', '.join(ids[:n]) + (f' 외 {len(ids) - n}개' if len(ids) > n else '')


# ---------------------------------------------------------------- 상세-01 ID별 명칭 일치
def comp_names(m):
    """함수 ID → 그 함수가 속한 컴포넌트의 이름들(공백 제거) — 본문 컴포넌트 절 제목, 짝지은 목록 이름 (← E18)"""
    out = defaultdict(set)
    funcs_of = {b['sec']: b['funcs'] for b in m.components['body']}
    for b in m.components['body']:
        for f in b['funcs']:
            out[m.sections[f]['id']].add(k(b['title']))
    for c in m.components['list']:
        names = {k(c['name'])} | set(iu.name_parts(c['name']))
        for _, hits in c['func_hits']:
            for h in hits:
                out[m.sections[h]['id']] |= names
        for f in funcs_of.get(c['pair'], []):
            out[m.sections[f]['id']] |= names
    return out


def sbd_judge(m, i, vals, row):
    """테이블(SBD) 항목 — 이름 짝(영문, 국문)으로 비교. 어느 꼴(국문만·영문만·'국문 (영문)')로 적었는지는 보지 않는다(원칙 6 예외)."""
    it = m.items.get(i, {})
    D = dk(m)
    fs = []

    def real(x):            # 'TBD' 는 이름이 아니다(공통-06 이 본다)
        x = (x or '').strip()
        return '' if iu.is_tbd(x) else x
    pt = (real(it.get('name_en')), real(it.get('name_ko')))
    pl = (real(row['en']), real(row['ko'])) if row else ('', '')
    if all(pt) and all(pl) and (k(pt[0]) != k(pl[0]) or k(pt[1]) != k(pl[1])):
        desc = (f"항목 표 (영문 '{shown(pt[0])}', 국문 '{shown(pt[1])}') vs "
                f"테이블 목록 (영문 '{shown(pl[0])}', 국문 '{shown(pl[1])}')")
        fs.append({'kind': '불일치', 'label': '이름 짝 불일치', 'places': ['본문 표', '테이블 목록'], 'desc': desc,
                   'where': [{'문서': D, '절': [i]}, {'문서': D, '표': tab_name(m, 'ds_tables'), '식별자': [i]}]})
    en = {k(x) for x in (pt[0], pl[0]) if x}
    ko = {k(x) for x in (pt[1], pl[1]) if x}
    if en or ko:
        bad = []
        for v in vals:
            for part in iu.name_parts(v[1]):
                pool = ko if re.search(r'[가-힣]', part) else en
                if pool and part not in pool:
                    bad.append(v)
                    break
        if bad:
            pair = f"영문 '{shown(pt[0] or pl[0])}', 국문 '{shown(pt[1] or pl[1])}'"
            desc = '; '.join(f"{v[0]} '{shown(v[1])}'" for v in bad) + f' — 이름 짝({pair}) 밖의 이름'
            fs.append({'kind': '불일치', 'places': [v[0] for v in bad], 'desc': desc, 'where': [v[2] for v in bad]})
        return fs
    # 짝을 모름 — 남은 자리끼리. '국문 (영문)' 은 두 이름 모두로 본다
    sets = [(v, set(iu.name_parts(v[1]))) for v in vals]
    ref = max(sets, key=lambda s: sum(1 for o in sets if o[1] & s[1]))
    bad = [v for v, s in sets if not (s & ref[1])]
    if bad:
        desc = '; '.join(f"{v[0]} '{shown(v[1])}'" for v in bad) + f" vs {ref[0][0]} '{shown(ref[0][1])}'"
        fs.append({'kind': '불일치', 'places': [v[0] for v in bad], 'desc': desc,
                   'where': [v[2] for v in bad] + [ref[0][2]]})
    return fs


@check('상세-01', '상세설계서 내', '구조', 'ID별 명칭 일치', target='DS')
def d01(m):
    cn = comp_names(m)
    tl = {r['id']: r for r in m.lists.get('ds_tables', [])}

    def judge(m_, i, vals):
        kd = iu.kind_of(i)
        if kd == 'SBD':
            return sbd_judge(m_, i, vals, tl.get(i))
        bad = cn.get(i, set()) if kd == 'SCD' else set()
        fs = plain_judge(m_, i, vals, not_ref=bad)
        for f in fs:
            comp = [p for g, ps in f.get('groups', {}).items() if g in bad for p in ps]
            if comp:
                f['desc'] += f" — {'·'.join(comp)}에 함수명 대신 컴포넌트명을 적음"
        return fs
    return names_check('상세-01', m, judge)


@check('상세-02', '상세설계서 내', '구조', 'ID 존재·순서', target='DS')
def d02(m):
    return presence_check('상세-02', m)


# ---------------------------------------------------------------- 상세-03 종류코드별 목록 ↔ 본문 제목 ↔ 표 이름
C3 = ('목록', '짝지은 본문 장절', '본문 표 이름·소속 함수', '짝지은 근거')


def component_part(m):
    """컴포넌트 목록 ↔ 본문 컴포넌트 절 — 함수 이름으로 지은 짝(문서 지도)을 보고 어긋난 것을 낸다.
    → (지적, 참고, 근거 줄)"""
    secs = m.sections
    lst, body = m.components['list'], m.components['body']
    funcs_of = {b['sec']: b['funcs'] for b in body}
    sec_of = m.components['comp_of']          # 함수 장절 → 컴포넌트 절(컴포넌트 절 밖이면 None)
    full = m.components['full']               # 함수 장절 → 이름 전체 꼴

    def under(h):
        return f"'{sec_loc(m, sec_of[h])}' 아래" if sec_of.get(h) is not None else '컴포넌트 절 밖'
    fs, notes, ev = [], [], []
    L, S, F, H = C3
    by_pair = defaultdict(list)
    for c in lst:
        if c['pair'] is not None:
            by_pair[c['pair']].append(c)
    # 한 본문 절에 여러 목록 컴포넌트가 짝지어지면 — 이름이 맞는 하나가 그 절의 주인, 나머지는 '본문에 절 없음'
    owner = {}
    for si, cs in by_pair.items():
        title = k(secs[si]['title']).lower()

        def name_hit(c):
            ns = {k(c['name']).lower()} | {x.lower() for x in iu.name_parts(c['name'])}
            return any(len(n) >= 4 and (n == title or n in title or title in n) for n in ns)
        owner[si] = (next((c for c in cs if k(c['name']).lower() == title), None)
                     or next((c for c in cs if name_hit(c)), None)
                     or max(cs, key=lambda c: (sum(1 for _, h in c['func_hits'] if h), -lst.index(c))))
    listed = {h for c in lst for _, hits in c['func_hits'] for h in hits}
    for c in lst:
        nm = shown(c['name'], 40)
        lw = [row_where(m, 'ds_components', r) for r in c['rows']]
        si = c['pair']
        n_list = len(c['func_hits'])
        if si is None:
            if c['reference']:
                notes.append(f"컴포넌트 '{nm}': 함수 칸이 '참조' 뿐 — 본문 절 없음(다른 문서에서 설계)")
                ev.append(ev_row(nm, {L: nm, S: '—', F: '—', H: '—'}, {L: lw}, '비교 안 함 — 함수 칸이 참조 뿐', 부분='컴포넌트 목록'))
            else:
                lt = [tag(w, L, nm, True) for w in lw]
                desc = '목록에만 있음 — 본문에 이 컴포넌트 절이 없고, 함수 이름으로도 찾지 못함'
                fs.append(finding(f"컴포넌트 '{nm}'", desc, 항목=[item(nm, desc, lt)], 자리=lt))
                ev.append(ev_row(nm, {L: nm, S: '(없음)', F: f'목록 함수 {n_list}개 — 본문에서 못 찾음', H: '짝 못 지음'},
                                 {L: lw}, '목록에만 있음', [S], 부분='컴포넌트 목록'))
            continue
        hits_all = [h for _, hs in c['func_hits'] for h in hs]
        if owner[si] is not c:
            hits = list(dict.fromkeys(h[0] for _, h in c['func_hits'] if h))
            desc = f"본문에 컴포넌트 절 없음 — 소속 함수 {len(hits)}개가 '{sec_loc(m, si)}' 절 아래에 있음"
            its = [item(secs[h]['id'], under(h), [tag(sec_where(m, h), F, secs[h]['title'], True)]) for h in hits]
            fs.append(finding(f"컴포넌트 '{nm}'", desc, 항목=its or [item(nm, desc, lw)], 자리=lw + [sec_where(m, si)]))
            ev.append(ev_row(nm, {L: nm, S: f"(없음 — 함수가 '{sec_loc(m, si)}' 아래)", F: f'목록 함수 {n_list}개 · 본문에서 찾음 {len(hits)}개',
                                  H: f"{c['how']} — 이 절은 '{shown(owner[si]['name'], 30)}' 의 짝"},
                             {L: lw, S: sec_where(m, si), F: [sec_where(m, h) for h in hits[:20]]}, '본문에 컴포넌트 절 없음', [S], 부분='컴포넌트 목록'))
            continue
        title = secs[si]['title']
        name_diff = k(c['name']) != k(title)
        name_space = not name_diff and iu.form_diff(c['name'], title)
        here_t = [tag(w, L, nm, name_diff or name_space) for w in lw] + [tag(sec_where(m, si), S, sec_loc(m, si), name_diff or name_space)]
        if name_diff:
            desc = f"이름 다름 — 목록 '{nm}' vs 본문 '{sec_loc(m, si)}'"
            fs.append(finding(f"컴포넌트 '{nm}'", desc, 항목=[item(nm, desc, here_t)], 자리=here_t))
        elif name_space:
            desc = f"목록 '{nm}' / 본문 '{shown(title, 40)}'"
            fs.append(finding(f"컴포넌트 '{nm}'", '표기 차이(공백): ' + desc, 관점='형식', 항목=[item(nm, desc, here_t)], 자리=here_t))
        bad = []
        for f, hits in c['func_hits']:
            top = [h for h in hits if iu.func_full(f) in full.get(h, ())] or hits     # 이름 전체가 같은 함수를 먼저
            if not hits:
                bad.append(item(shown(f, 40), '목록에만 있는 함수 — 본문에 같은 이름의 함수 절이 없음', lw))
            elif all(sec_of.get(h) != si for h in top):
                h = top[0]
                bad.append(item(secs[h]['id'], f'목록 소속과 본문 절이 다름 — 본문 {under(h)}', [sec_where(m, h)] + lw))
        for f in funcs_of.get(si, []):
            if f not in listed:
                bad.append(item(secs[f]['id'], '본문에만 있는 함수 — 목록 함수 칸에 없음', [sec_where(m, f)]))
        kinds = OrderedDict()
        for b in bad:
            kinds[b['현상'].split(' — ')[0]] = kinds.get(b['현상'].split(' — ')[0], 0) + 1
        if bad:
            fs.append(finding(f"컴포넌트 '{nm}' 함수", '함수가 맞지 않음 — ' + ', '.join(f'{x} {n}' for x, n in kinds.items()),
                              항목=bad, 자리=[w for b in bad for w in b['자리']][:20]))
        in_body = len(funcs_of.get(si, []))
        verdict = ' · '.join(['이름 다름'] * name_diff + ['표기 차이'] * name_space + [f'{x} {n}' for x, n in kinds.items()]) or '같음'
        ev.append(ev_row(nm, {L: nm, S: sec_loc(m, si), F: f'목록 함수 {n_list}개 · 본문 절 아래 함수 {in_body}개',
                              H: c['how'] + (f' (목록 함수 중 {len(set(hits_all))}개가 본문 함수와 같은 이름)' if c['how'] == '함수 이름' else '')},
                         {L: lw, S: sec_where(m, si), F: [sec_where(m, f) for f in funcs_of.get(si, [])[:20]]}, verdict,
                         ([L, S] if name_diff or name_space else []) + ([F] if bad else []), 부분='컴포넌트 목록'))
    for b in body:
        if b['sec'] not in by_pair:
            desc = f"본문에만 있는 컴포넌트 절 — 목록에 없음 (함수 {len(b['funcs'])}개)"
            sw = tag(sec_where(m, b['sec']), S, sec_loc(m, b['sec']), True)
            fs.append(finding(sec_loc(m, b['sec']), desc, 항목=[item(shown(secs[b['sec']]['title'], 40), desc, [sw])], 자리=[sw]))
            ev.append(ev_row(shown(secs[b['sec']]['title'], 40), {L: '(없음)', S: sec_loc(m, b['sec']), F: f"본문 절 아래 함수 {len(b['funcs'])}개",
                                                                   H: '목록에 짝이 없음'},
                             {S: sec_where(m, b['sec'])}, '본문에만 있음', [L], 부분='컴포넌트 목록'))
    seq_list = list(dict.fromkeys(c['pair'] for c in lst if c['pair'] is not None and owner.get(c['pair']) is c))
    seq_body = [b['sec'] for b in body if b['sec'] in set(seq_list)]
    out = iu.out_of_order(seq_list, seq_body)
    if out:
        fs.append(finding('컴포넌트 목록 ↔ 본문', f'차례가 다름 — 본문 컴포넌트 절 {len(out)}개가 목록 차례를 벗어남',
                          항목=[item(shown(secs[s]['title'], 40), '목록과 차례가 다름', [sec_where(m, s)]) for s in out],
                          자리=[sec_where(m, s) for s in out]))
    return fs, notes, ev


def sub_list_part(m, key, kd, label):
    """시퀀스·인터페이스·테이블 목록 ↔ 본문(장절 제목·항목 표)의 그 종류 → (지적, 근거 줄)"""
    D = dk(m)
    L, S, F, H = C3
    rows = m.lists.get(key, [])
    fs, ev = [], []
    tbd = [r for r in rows if r['tbd']]
    if tbd:
        ws = [tag(row_where(m, key, r['row']), L, r['raw_id'] or '(빈칸)', True) for r in tbd]
        fs.append(finding(label, f'ID 가 TBD·빈칸인 행 {len(tbd)}개 — 본문과 대응할 수 없음',
                          항목=[item(f"{label} {r['row']}행", 'ID 가 TBD·빈칸', [w]) for r, w in zip(tbd, ws)], 자리=ws))
        for r in tbd:
            ev.append(ev_row(f"{label} {r['row']}행", {L: f"ID '{r['raw_id'] or '(빈칸)'}' {r['name']}".strip(), S: '—', F: '—', H: 'ID 가 없어 짝 못 지음'},
                             {L: row_where(m, key, r['row'])}, 'ID 가 TBD·빈칸', [L], 부분=label))
    lid = OrderedDict((r['id'], r) for r in rows if not r['tbd'] and iu.RE_ID.fullmatch(r['id']))
    body = [i for i, it in m.items.items() if it['kind'] == kd and i.startswith('DS-')]
    for i, r in lid.items():
        if i not in m.items:
            w = [tag(row_where(m, key, r['row']), L, r['name'] or i, True)]
            fs.append(finding(i, f'{label}에만 있음 — 본문에 장절·항목 표가 없음', 항목=[item(i, '', w)], 자리=w))
            ev.append(ev_row(i, {L: r['name'] or i, S: '(없음)', F: '(없음)', H: 'ID'}, {L: row_where(m, key, r['row'])},
                             f'{label}에만 있음', [S, F], 부분=label))
    for i in body:
        if i not in lid:
            it = m.items[i]
            w = [tag({'문서': D, '절': [i]}, S, it.get('name', ''), True)]
            fs.append(finding(i, f'본문에만 있음 — {label}에 없음', 항목=[item(i, '', w)], 자리=w))
            ev.append(ev_row(i, {L: '(없음)', S: it.get('name', '') or '(이름 없음)', F: it.get('table_name', '') or '—', H: 'ID'},
                             {S: {'문서': D, '절': [i]}}, '본문에만 있음', [L], 부분=label))
    for i, r in lid.items():
        it = m.items.get(i)
        if not it:
            continue
        rw = row_where(m, key, r['row'])
        sw = {'문서': D, '절': [i]}
        if kd == 'SBD':
            # 영문명 = 항목 표 '테이블명(영문)', 국문명 = 장절 제목(이름 짝 — 장절 제목은 짝의 한쪽이거나 '국문 (영문)')
            msg = []
            if r['en'] and it.get('table_name') and k(r['en']) != k(it['table_name']):
                msg.append(f"영문명: 목록 '{shown(r['en'])}' vs 항목 표 '{shown(it['table_name'])}'")
            pair = {k(x) for x in (r['en'], r['ko']) if x}
            if it.get('name') and pair and not set(iu.name_parts(it['name'])) <= pair:
                msg.append(f"국문명: 목록 '{shown(r['ko'])}' vs 장절 제목 '{shown(it['name'])}'")
            lv = f"영문 '{r['en']}' / 국문 '{r['ko']}'"
            w2 = [tag(rw, L, lv, bool(msg)), tag(sw, S, it.get('name', ''), bool(msg))]
            if msg:
                fs.append(finding(i, '이름 다름 — ' + '; '.join(msg), 항목=[item(i, '; '.join(msg), w2)], 자리=w2))
            ev.append(ev_row(i, {L: lv, S: it.get('name', '') or '(이름 없음)', F: it.get('table_name', '') or '—', H: 'ID (테이블은 이름 짝)'},
                             {L: rw, S: sw}, '이름 다름' if msg else '같음', [L, S] if msg else [], 부분=label))
            continue
        vals = [(p, v, w) for p, v, w in (('목록', r['name'], rw), ('장절 제목', it.get('name', ''), sw),
                                           ('본문 표', it.get('table_name', ''), sw)) if v]
        got = plain_judge(m, i, vals)
        for f in got:
            where = [tag(w, p, v, p in f['places']) for p, v, w in vals]
            if f['kind'] == '표기 차이':
                fs.append(finding(i, '표기 차이(공백): ' + f['desc'], 관점='형식', 항목=[item(i, f['desc'], where)], 자리=f['where']))
            else:
                fs.append(finding(i, '이름 다름 — ' + f['desc'], 항목=[item(i, f['desc'], where)], 자리=f['where']))
        diff = {p for f in got for p in f['places']}
        col = {'목록': L, '장절 제목': S, '본문 표': F}
        ev.append(ev_row(i, {L: r['name'] or '(이름 없음)', S: it.get('name', '') or '(이름 없음)', F: it.get('table_name', '') or '—', H: 'ID'},
                         {L: rw, S: sw}, ' · '.join(dict.fromkeys('이름 다름' if f['kind'] != '표기 차이' else '표기 차이' for f in got)) or '같음',
                         [col[p] for p in diff], 부분=label))
    return fs, ev


@check('상세-03', '상세설계서 내', '구조', '종류코드별 목록 ↔ 본문 제목 ↔ 표 이름', target='DS')
def d03(m):
    fs, notes, skipped, done, ev = [], [], [], 0, []
    why = unavailable(m, 'ds_components', 'funcs')
    if why:
        skipped.append(f'{why} — 컴포넌트 목록 부분')
    else:
        done += 1
        f, n, e = component_part(m)
        fs += f
        notes += n
        ev += e
    for key, (kd, label) in SUB_LISTS.items():
        why, ok = sub_list_unavailable(m, key)
        if why:
            skipped.append(f'{why} — {label} 부분')
        if ok:
            done += 1
            f, e = sub_list_part(m, key, kd, label)
            fs += f
            ev += e
    c = m.components
    return result('상세-03', m.kind, fs, 참고=notes, 미수행=skipped, performed=bool(done),
                  상세=f"컴포넌트 목록 {len(c['list'])}개 · 본문 절 {len(c['body'])}개, 짝 {sum(1 for x in c['list'] if x['pair'] is not None)}",
                  근거=evidence(C3, ev, '컴포넌트 목록은 줄마다 본문 컴포넌트 절과 짝짓고(함수 이름 먼저, 여러 곳에 같은 이름이면 근거로 안 씀 → '
                                '컴포넌트 이름 → 포함) 이름·소속 함수를 견줌. 시퀀스·인터페이스·테이블 목록은 ID 로 짝짓고 이름을 견줌'))


# ---------------------------------------------------------------- 상세-04 출처 기입 양식 (지금 도구 E17 방식)
V_ORDER = ['빈칸·TBD', '문서번호 누락', '순서 역전', '다른 문서명', '범위 오류', '꼴 혼용']


@check('상세-04', '상세설계서 내', '형식', '출처 기입 양식', target='DS')
def d04(m):
    D = dk(m)
    an = getattr(m, 'partner', None)
    an_no = an_title = ''
    if an is not None:
        an_no = an.file.get('docno') or ''
        an_title = an.header_title
    viol = OrderedDict()
    forms = {'정식': set(), 'ID만': set()}
    n = 0

    def add(typ, i, desc):
        lst = viol.setdefault((typ, iu.kind_of(i)), OrderedDict())
        lst.setdefault(i, desc)
    for i, it in sorted(m.items.items()):
        src = it.get('source')
        if src is None:
            continue
        n += 1
        if src['blank'] or src['tbd']:
            add('빈칸·TBD', i, '출처가 비었음' if src['blank'] else '출처가 TBD')
            continue
        for c in src['cites']:
            if c['form'] == '문서번호 누락':
                add('문서번호 누락', i, f"'{shown(c['docname'], 40)}' 앞에 '문서번호_' 가 없음")
            elif c['form'] == '순서 역전':
                add('순서 역전', i, f"요구사항 ID 가 '{shown(c['docname'], 40)}' 앞에 옴")
            else:
                forms['정식'].add(i)
                if an_no and c['docno'] == an_no and an_title and k(c['docname']) != k(an_title):
                    add('다른 문서명', i, f"'{shown(c['docname'], 40)}' vs 기본설계서 제목 '{shown(an_title, 40)}'")
        if src['ids_only']:
            forms['ID만'].add(i)
        if src['range_errors']:
            add('범위 오류', i, ', '.join(src['range_errors']))
    a, b = forms['정식'], forms['ID만']
    if a and b:
        minor, label = (a, '정식 꼴') if len(a) < len(b) else (b, '요구사항 ID 만 적은 꼴')
        for i in sorted(minor):
            add('꼴 혼용', i, f'문서 안에 정식 꼴 {len(a)}개와 ID 만 {len(b)}개가 섞임 — 적은 쪽({label})')
    fs = []
    raw = {i: body_source(m, i) or '' for i in m.items}
    for (typ, kd), lst in sorted(viol.items(), key=lambda x: (V_ORDER.index(x[0][0]), x[0][1])):
        ws = {i: tag({'문서': D, '칸': '출처', '식별자': [i]}, '출처 칸', raw.get(i, ''), True) for i in lst}
        fs.append(finding(f'{kd} 출처', f'{typ} {len(lst)}개: {ids_text(lst)}',
                          항목=[item(i, d, [ws[i]]) for i, d in lst.items()], 자리=list(ws.values())[:20]))
    # 근거 — 출처 칸마다 읽은 글과 판별한 꼴
    bad_of = defaultdict(list)
    for (typ, _), lst in viol.items():
        for i in lst:
            bad_of[i].append(typ)
    A, B = '출처 칸', '판별한 꼴'
    ev = []
    for i, it in sorted(m.items.items()):
        src = it.get('source')
        if src is None:
            continue
        kinds = (['빈칸'] if src['blank'] else ['TBD'] if src['tbd'] else
                 [c['form'] for c in src['cites']] + (['요구사항 ID 만'] if src['ids_only'] else []))
        ev.append(ev_row(i, {A: raw.get(i, '') or '(빈칸)', B: ', '.join(dict.fromkeys(kinds)) or '(인용 없음)'},
                         {A: {'문서': D, '칸': '출처', '식별자': [i]}},
                         ' · '.join(sorted(set(bad_of[i]), key=V_ORDER.index)) or '맞음', [A, B] if i in bad_of else []))
    skipped = [] if an is not None else ['기본설계서 없음 — 다른 문서명 확인을 뺌']
    return result('상세-04', m.kind, fs, 미수행=skipped,
                  상세=f"출처 칸 {n}개 — 꼴 {', '.join(f'{x} {c}' for x, c in m.source_forms.most_common())}",
                  근거=evidence((A, B), ev, "설계 항목 표의 출처 칸마다 꼴을 판별 — 요구사항 ID 만 / '문서번호_문서명 요구사항ID' 정식 꼴은 맞음, "
                                '문서번호 누락·순서 역전·다른 문서명·범위 오류·빈칸·TBD, 한 문서 안 꼴 혼용(적은 쪽)은 지적'))


# ---------------------------------------------------------------- 상세-05 하위 목록 관련요구사항 ↔ 본문 출처
def body_source(m, i):
    it = m.items.get(i)
    if not it or it.get('table') is None or '출처' not in it['rows']:
        return None
    return it['rows']['출처']


def diff_text(a_label, a, b_label, b):
    parts = []
    # 어느 쪽에만 있는 요구사항은 항목 목록에 따로 없으므로 줄이지 않는다(검토의견서에 '외 n개'가 남지 않게, 2026-10-15)
    if a - b:
        parts.append(f'{a_label}에만 {ids_text(a - b, None)}')
    if b - a:
        parts.append(f'{b_label}에만 {ids_text(b - a, None)}')
    return '; '.join(parts)


L5, B5 = '목록 관련 요구사항', '본문 출처'


@check('상세-05', '상세설계서 내', '추적성', '하위 목록 관련요구사항 ↔ 본문 출처', target='DS')
def d05(m):
    D = dk(m)
    fs, skipped, done, notes, ev = [], [], 0, [], []
    tbd = OrderedDict()                 # 목록 이름 → [항목]
    why = unavailable(m, 'ds_components', 'rq') or unavailable(m, 'ds_components', 'funcs')
    if why:
        skipped.append(f'{why} — 컴포넌트 목록 부분')
    else:
        done += 1
        funcs_of = {b['sec']: b['funcs'] for b in m.components['body']}
        unknown = 0
        for c in m.components['list']:
            nm = shown(c['name'], 40)
            lw = [row_where(m, 'ds_components', r) for r in c['rows']]
            if c['reference']:
                ev.append(ev_row(nm, {L5: c['rq'], B5: ''}, {L5: lw}, '비교 안 함 — 다른 문서 참조 행', 부분='컴포넌트 목록'))
                continue
            members = list(dict.fromkeys(h[0] for _, h in c['func_hits'] if h)) or funcs_of.get(c['pair'], [])
            ids = [m.sections[h]['id'] for h in members]
            srcs = [s for s in (body_source(m, i) for i in ids) if s is not None]
            if not srcs:
                unknown += 1
                ev.append(ev_row(nm, {L5: c['rq'], B5: '(소속 함수를 찾지 못함)'}, {L5: lw},
                                 '비교 안 함 — 소속 함수를 찾지 못함(상세-03 이 봄)', 부분='컴포넌트 목록'))
                continue
            fw0 = [{'문서': D, '칸': '출처', '식별자': [i]} for i in ids]
            ls = iu.rq_set(c['rq'])
            bs = set().union(*(iu.rq_set(s) for s in srcs))
            ta, tb = is_blank_tbd(c['rq']), all(is_blank_tbd(s) for s in srcs)
            bad = not (ta or tb) and ls != bs
            lw_t = [tag(w, L5, c['rq'], ta or bad) for w in lw]
            fw = [tag(w, f'{B5} ({i})', body_source(m, i) or '', tb or bad) for w, i in zip(fw0, ids)]
            union = ', '.join(sorted(bs)) or '(빈칸·TBD)'
            verdict = ('TBD·빈칸 — 목록' if ta else 'TBD·빈칸 — 소속 함수 출처 모두' if tb else '불일치' if bad else '같음')
            ev.append(ev_row(nm, {L5: c['rq'], B5: f'{union} (소속 함수 {len(ids)}개 출처 합)'}, {L5: lw, B5: fw}, verdict,
                             [L5, B5] if bad else [L5] if ta else [B5] if tb else [], 부분='컴포넌트 목록'))
            if ta:
                tbd.setdefault('컴포넌트 목록', []).append(item(nm, '목록 관련 요구사항이 TBD·빈칸', lw_t))
                continue
            if tb:
                tbd.setdefault('컴포넌트 목록', []).append(item(nm, f'소속 함수 {len(srcs)}개의 출처가 모두 TBD·빈칸', lw_t + fw))
                continue
            if bad:
                desc = diff_text('목록', ls, '소속 함수 출처', bs)
                fs.append(finding(f"컴포넌트 '{nm}'", f'관련 요구사항 불일치 — {desc} (소속 함수 {len(ids)}개)',
                                  항목=[item(nm, desc, lw_t + fw)], 자리=lw_t + fw[:10]))
        if unknown:
            notes.append(f'소속 함수를 찾지 못해 비교하지 못한 컴포넌트 {unknown}개(상세-03 이 봄)')
    for key, (kd, label) in SUB_LISTS.items():
        why, ok = sub_list_unavailable(m, key, 'rq')
        if why:
            skipped.append(f'{why} — {label} 부분')
        if not ok:
            continue
        done += 1
        for r in m.lists.get(key, []):
            rid = r['id'] or f"{label} {r['row']}행"
            lw = row_where(m, key, r['row'])
            if r['tbd'] or r['id'] not in m.items:
                # 짝 지을 본문이 없어도(대응 불가는 상세-03) 목록 쪽 관련 요구사항이 비었거나 TBD 면 그것만으로 지적
                if is_blank_tbd(r['rq']):
                    tbd.setdefault(label, []).append(item(rid, '목록 관련 요구사항이 TBD·빈칸(본문 항목 없음)',
                                                          [tag(lw, L5, r['rq'], True)]))
                ev.append(ev_row(rid, {L5: r['rq'], B5: '(본문 항목 없음)'}, {L5: lw},
                                 'TBD·빈칸 — 목록(본문 항목 없음)' if is_blank_tbd(r['rq']) else '비교 안 함 — 본문 항목 없음(상세-03 이 봄)',
                                 [L5] if is_blank_tbd(r['rq']) else [], 부분=label))
                continue
            b = body_source(m, r['id'])
            i = r['id']
            if b is None:
                ev.append(ev_row(i, {L5: r['rq'], B5: '(본문 항목 표 없음)'}, {L5: lw}, '비교 안 함 — 본문 항목 표에 출처 칸 없음', 부분=label))
                continue
            bw = {'문서': D, '칸': '출처', '식별자': [i]}
            ta, tb = is_blank_tbd(r['rq']), is_blank_tbd(b)
            ea, na, _ = iu.expand(r['rq'])
            eb, nb, _ = iu.expand(b)
            sa, sb = {x for x in ea if x.startswith('RQ-')}, {x for x in eb if x.startswith('RQ-')}
            bad = not (ta or tb) and sa != sb
            rng = not (ta or tb) and not bad and bool(na) != bool(nb) and len(sa) > 1
            w = [tag(lw, L5, r['rq'], ta or bad or rng), tag(bw, B5, b, tb or bad or rng)]
            verdict = ('TBD·빈칸 — ' + ('둘 다' if ta and tb else '목록' if ta else '본문 출처') if ta or tb
                       else '불일치' if bad else '표기 차이(범위 표기)' if rng else '같음')
            ev.append(ev_row(i, {L5: r['rq'], B5: b}, {L5: lw, B5: bw}, verdict,
                             [x for x, on in ((L5, ta or bad or rng), (B5, tb or bad or rng)) if on], 부분=label))
            if ta or tb:
                desc = '둘 다 TBD·빈칸' if ta and tb else ('목록 관련 요구사항이 TBD·빈칸' if ta else '본문 출처가 TBD·빈칸')
                tbd.setdefault(label, []).append(item(i, desc, w))
                continue
            if bad:
                desc = diff_text('목록', sa, '본문 출처', sb)
                fs.append(finding(i, f'관련 요구사항 불일치 — {desc}', 항목=[item(i, desc, w)], 자리=w))
            elif rng:          # (← E10) 펼치면 같은데 한쪽만 범위 표기
                desc = f"{'목록' if na else '본문 출처'}은 범위 표기({na[0] if na else nb[0]}), 다른 쪽은 낱개"
                fs.append(finding(i, '표기 차이: ' + desc, 관점='형식', 항목=[item(i, desc, w)], 자리=w))
    for label, its in tbd.items():
        fs.append(finding(label, f'관련 요구사항 또는 본문 출처가 TBD·빈칸 {len(its)}개', 항목=its,
                          자리=[w for x in its for w in x['자리']][:20]))
    return result('상세-05', m.kind, fs, 참고=notes, 미수행=skipped, performed=bool(done),
                  근거=evidence([L5, B5], ev, '컴포넌트 목록의 관련 요구사항은 소속 함수 본문 출처의 합과, '
                                '시퀀스·인터페이스·테이블 목록의 관련 요구사항은 그 항목 본문 출처와 요구사항 ID 묶음으로 견줌'))


# ---------------------------------------------------------------- 상세-06 부록 A ↔ 본문 출처
def appendix_map(m):
    """부록 A → {설계 항목 ID: {'rq': 기본설계서 식별자 집합, 'tbd': TBD 가 적힌 행이 있음}} (상세-06, 추적-01·03)"""
    tr = m.tables.get('ds_appendix')
    ap = OrderedDict()
    if not tr or tr['cols'].get('ds') is None or tr['cols'].get('rq') is None:
        return ap
    t, cd, cq = tr['table'], tr['cols']['ds'], tr['cols']['rq']
    for r in range(1, t['rows']):
        if tc.is_group_row(t['grid'], r, t['cols']):
            continue
        q = cell(t, r, cq)
        for d in sorted(x for x in iu.expand(cell(t, r, cd))[0] if x.startswith('DS-')):
            e = ap.setdefault(d, {'rq': set(), 'tbd': False})
            e['rq'] |= iu.rq_set(q)
            e['tbd'] |= iu.has_tbd(q)
    return ap


@check('상세-06', '상세설계서 내', '추적성', '부록 A ↔ 본문 출처', target='DS')
def d06(m):
    why = unavailable(m, 'ds_appendix', 'ds') or unavailable(m, 'ds_appendix', 'rq')
    if why:
        return result('상세-06', m.kind, 미수행=[why], performed=False)
    D = dk(m)
    tn = tab_name(m, 'ds_appendix')
    ap = appendix_map(m)
    A6, B6 = '부록 A 기본설계서 식별자', '본문 출처'
    tbd, bad, absent, n, ev = [], [], [], 0, []
    for i, it in m.items.items():
        b = body_source(m, i)
        if b is None or not i.startswith('DS-'):
            continue
        bw = {'문서': D, '칸': '출처', '식별자': [i]}
        if i not in ap:
            absent.append(i)
            ev.append(ev_row(i, {A6: '(없음)', B6: b}, {B6: bw}, '비교 안 함 — 부록 A 에 없음(상세-02 가 봄)', [A6]))
            continue
        n += 1
        e = ap[i]
        aw = {'문서': D, '표': tn, '식별자': [i]}
        av = ', '.join(sorted(e['rq'])) + (' (TBD 적힌 행 있음)' if e['tbd'] else '') if e['rq'] or e['tbd'] else '(빈칸)'
        ta, tb = e['tbd'] or not e['rq'], is_blank_tbd(b)
        sb = iu.rq_set(b)
        off = not (ta or tb) and e['rq'] != sb
        w = [tag(aw, A6, av, ta or off), tag(bw, B6, b, tb or off)]
        ev.append(ev_row(i, {A6: av, B6: b}, {A6: aw, B6: bw},
                         ('TBD·빈칸 — ' + ('둘 다' if ta and tb else '부록 A' if ta else '본문 출처')) if ta or tb else '불일치' if off else '같음',
                         [x for x, on in ((A6, ta or off), (B6, tb or off)) if on]))
        if ta or tb:
            tbd.append(item(i, '둘 다 TBD·빈칸' if ta and tb else ('부록 A 가 TBD·빈칸' if ta else '본문 출처가 TBD·빈칸'), w))
            continue
        if off:
            bad.append(item(i, diff_text('부록 A', e['rq'], '본문 출처', sb), w))
    fs = []
    if bad:
        fs.append(finding(tn, f'부록 A 와 본문 출처가 다른 설계 항목 {len(bad)}개: {ids_text([x["id"] for x in bad])}',
                          항목=bad, 자리=[w for x in bad for w in x['자리']][:20]))
    if tbd:
        fs.append(finding(tn, f'부록 A 또는 본문 출처가 TBD·빈칸인 설계 항목 {len(tbd)}개: {ids_text([x["id"] for x in tbd])}',
                          항목=tbd, 자리=[w for x in tbd for w in x['자리']][:20]))
    detail = f'비교 {n}개' + (f', 부록 A 에 없는 설계 항목 {len(absent)}개는 비교에서 뺌(상세-02 가 봄)' if absent else '')
    return result('상세-06', m.kind, fs, 상세=detail,
                  근거=evidence([A6, B6], ev, '설계 항목마다 부록 A 의 기본설계서 식별자(여러 행이면 합)와 본문 항목 표의 출처를 요구사항 ID 묶음으로 견줌'))
