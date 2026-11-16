# -*- coding: utf-8 -*-
"""
공통사항 체크 공통-01 ~ 공통-17 (명세 7.5) — 기본설계서·상세설계서 각각에 돌린다.

체크 함수는 DocMap 하나를 받아 result() 를 돌려준다. 지적의 '자리'는 원문 보기 꼴(result.py 머리말).
"""
import re
from collections import Counter, OrderedDict, defaultdict

import trace_check as tc

from .. import idutil as iu
from ..model import cell, col_label, k, table_label, CFG
from ..result import check, ev_row, evidence, finding, item, outside, result, tag

RE_TBD = iu.RE_TBD


# ---------------------------------------------------------------- 도우미
def dk(m):
    """원문 보기의 문서 열쇠"""
    return '기본' if m.kind == 'AN' else '상세'


def sec_loc(m, i):
    s = m.sections[i]
    return f"{s['num']} {' '.join(s['title'].split())[:50]}"


def tab_name(m, key):
    tr = m.tables.get(key)
    if not tr:
        return table_label(key, m.kind)
    t = tr['table']
    return (t['caption'] or t.get('sec_title') or table_label(key, m.kind))[:40]


def unavailable(m, key, col=None):
    """그 표(칸)를 쓸 수 없으면 미수행 사유, 쓸 수 있으면 None (원칙 16)"""
    tr, lab = m.tables.get(key), table_label(key, m.kind)
    if tr is None:
        return f'표 없음: {lab}'
    if tr['content_rows'] < 1:
        return f'내용 행 없음: {lab}'
    if col and tr['cols'].get(col) is None and col in (CFG['tables'][key].get('cols') or {}):
        return f"칸 없음: {lab}의 '{col_label(key, col)}' 칸 (머리글 {[h[:12] for h in tr['header']]})"
    return None


def own_ids(m):
    """그 문서가 부여한 식별자(기본설계서 RQ, 상세설계서 DS) — 개정이력 등 양식 표는 빼고(원칙 11)"""
    pfx = 'RQ-' if m.kind == 'AN' else 'DS-'
    ids, _, _ = iu.expand(m.doc.blob)
    return {x for x in ids if x.startswith(pfx)}


def parse_date(s):
    mm = re.search(r'(\d{2,4})\D+(\d{1,2})\D+(\d{1,2})', s or '')
    if not mm:
        return None
    y, mo, d = (int(x) for x in mm.groups())
    return (y + 2000 if y < 100 else y, mo, d)


def parse_version(s):
    mm = re.search(r'(\d+)\s*\.\s*(\d+)', s or '')
    return f'{int(mm.group(1))}.{int(mm.group(2))}' if mm else ''


def revision_rows(m):
    tr = m.tables['revision']
    t, cols = tr['table'], tr['cols']
    out = []
    for r in range(1, t['rows']):
        vals = [cell(t, r, c).strip() for c in range(t['cols'])]
        if not any(vals):
            continue
        out.append({'row': r + 1, 'date': cell(t, r, cols['date']) if cols.get('date') is not None else '',
                    'version': cell(t, r, cols['version']) if cols.get('version') is not None else ''})
    return out


def level_skips(m):
    """본문 장절 번호 연속성 — 개요 수준이 두 단계 이상 깊어진 곳(번호는 수준을 세어 만들므로 결번은 이것뿐)"""
    out = []
    prev = 0
    for s in m.sections:
        if re.match(r'^\s*부록', s['title']):
            prev = s['level']
            continue
        if s['level'] > prev + 1:
            out.append(s['i'])
        prev = s['level']
    return out


# ---------------------------------------------------------------- 공통-01 ~ 03 (표지·파일명·개정이력)
FILE_PLACE = '파일명(문서 밖)'


@check('공통-01', '공통사항', '형식', '문서번호: 파일명 ↔ 표지')
def c01(m):
    f = m.file.get('docno', '')
    cv = m.cover.get('문서번호', '')
    cvn = iu.RE_DOCNO.search(cv)
    cvn = cvn.group(0) if cvn else ''
    A, B = '파일명', '표지 문서번호'
    cw = {'문서': dk(m), '글': cv} if cv else None

    def ev(verdict, diff=()):
        return evidence((A, B), [ev_row(f or '(파일명에 없음)', {A: f or '(없음)', B: cv or '(없음)'},
                                        {A: {'밖': FILE_PLACE}, **({B: cw} if cw else {})}, verdict, diff)],
                        '파일명 앞의 문서번호(ABC-AN-nnn·ABC-DS-nnn)와 표지의 문서번호 칸을 견줌')
    if not f:
        return result('공통-01', m.kind, 미수행=['파일명에서 문서번호를 읽지 못함'], performed=False,
                      근거=ev('비교 안 함 — 파일명에서 문서번호를 읽지 못함', [A]))
    if not cv:
        return result('공통-01', m.kind, [finding('표지', '표지에 문서번호가 없음', 자리=[])], 근거=ev('표지에 없음', [B]))
    if cvn != f:
        where = [outside(A, f, FILE_PLACE, True), tag(cw, B, cv, True)]
        return result('공통-01', m.kind, [finding('표지 문서번호', f"파일명 {f} vs 표지 {cv}", 항목=[item(f, '다름', where)], 자리=[cw])],
                      근거=ev('다름', [A, B]))
    return result('공통-01', m.kind, 상세=f'{f} 같음', 근거=ev('같음'))


@check('공통-02', '공통사항', '형식', '버전: 파일명 ↔ 개정이력 최신')
def c02(m):
    why = unavailable(m, 'revision', 'version')
    if why:
        return result('공통-02', m.kind, 미수행=[why], performed=False)
    fv = m.file.get('version', '')
    if not fv:
        return result('공통-02', m.kind, 미수행=['파일명에서 버전을 읽지 못함'], performed=False)
    rows = [r for r in revision_rows(m) if r['version'].strip()]
    A, B = '파일명 버전', '개정이력 최신 버전'
    how = '파일명 끝의 버전(_v1.2)과, 개정이력 표에서 버전이 적힌 마지막 행의 버전을 견줌'
    if not rows:
        return result('공통-02', m.kind, [finding('개정이력', '개정이력에 버전이 없음')],
                      근거=evidence((A, B), [ev_row(f'v{fv}', {A: f'v{fv}', B: '(없음)'}, {A: {'밖': FILE_PLACE}}, '개정이력에 버전 없음', [B])], how))
    last = rows[-1]
    lv = parse_version(last['version'])
    lw = {'문서': dk(m), '표번호': table_index(m, 'revision'), '행': last['row'], '글': ''}
    lval = f"{last['version']} ({last['row']}행 — 버전이 적힌 마지막 행)"
    same = lv == fv
    ev = evidence((A, B), [ev_row(f'v{fv}', {A: f'v{fv}', B: lval}, {A: {'밖': FILE_PLACE}, B: lw}, '같음' if same else '다름',
                                  [] if same else [A, B])], how)
    if not same:
        where = [outside(A, f'v{fv}', FILE_PLACE, True), tag(lw, B, lval, True)]
        return result('공통-02', m.kind, [finding(f"개정이력 {last['row']}행", f"파일명 v{fv} vs 개정이력 최신 {last['version']}",
                                                 항목=[item(f'v{fv}', '다름', where)], 자리=[lw])], 근거=ev)
    return result('공통-02', m.kind, 상세=f'v{fv} 같음', 근거=ev)


@check('공통-03', '공통사항', '형식', '제정·개정일자 ↔ 개정이력')
def c03(m):
    why = unavailable(m, 'revision', 'date')
    if why:
        return result('공통-03', m.kind, 미수행=[why], performed=False)
    rows = [r for r in revision_rows(m) if parse_date(r['date'])]
    fs, ev = [], []
    A, B = '표지', '개정이력'
    how = '표지의 제정일자는 개정이력의 날짜가 적힌 첫 행, 개정일자는 마지막 행의 날짜와 견줌(날짜 꼴은 맞춰 읽음)'
    if not rows:
        return result('공통-03', m.kind, [finding('개정이력', '개정이력에 날짜가 없음')],
                      근거=evidence((A, B), [ev_row('개정이력', {A: '—', B: '(날짜 없음)'}, {}, '개정이력에 날짜 없음', [B])], how))
    ti = table_index(m, 'revision')
    for label, want, ref in (('제정일자', rows[0], '최초'), ('개정일자', rows[-1], '최신')):
        cv = m.cover.get(label, '')
        rw = {'문서': dk(m), '표번호': ti, '행': want['row'], '글': ''}
        rv = f"{want['date']} ({want['row']}행 — {ref})"
        if not cv:
            fs.append(finding('표지', f'표지에 {label}가 없음'))
            ev.append(ev_row(label, {A: '(없음)', B: rv}, {B: rw}, '표지에 없음', [A]))
            continue
        cw = {'문서': dk(m), '글': cv}
        same = parse_date(cv) == parse_date(want['date'])
        if not same:
            where = [tag(cw, A, cv, True), tag(rw, B, rv, True)]
            fs.append(finding(f'표지 {label}', f"표지 {cv.split(':', 1)[-1].strip()} vs 개정이력 {ref} {want['date']}",
                              항목=[item(label, '다름', where)], 자리=[cw]))
        ev.append(ev_row(label, {A: cv, B: rv}, {A: cw, B: rw}, '같음' if same else '다름', [] if same else [A, B]))
    return result('공통-03', m.kind, fs, 근거=evidence((A, B), ev, how))


# ---------------------------------------------------------------- 공통-04 번호 순서 및 결번
LIST_KEYS = {'AN': ['item_list'], 'DS': ['item_list', 'ds_sequences', 'ds_interfaces', 'ds_tables']}


def list_ids(m, key):
    """목록 표의 ID 열 순서대로 (행 번호, ID)"""
    tr = m.tables.get(key)
    if not tr:
        return []
    t = tr['table']
    hd = [k(h) for h in tr['header']]
    c_id = next((i for i, h in enumerate(hd) if 'ID' in h.upper() and '명' not in h), 0)
    out = []
    for r in range(1, t['rows']):
        if t['grid'].get((r, c_id), {}).get('inherited'):
            continue
        v = k(cell(t, r, c_id))
        if iu.RE_ID.fullmatch(v):
            out.append((r + 1, v))
    return out


@check('공통-04', '공통사항', '구조', '번호 순서 및 결번')
def c04(m):
    fs, notes, skipped, ev = [], [], [], []
    D = dk(m)
    A, B = '읽은 것', '판별'
    lt = tab_name(m, 'item_list')
    # ID 일련번호 결번 — 그룹(종류·구성·분류)별 1..n
    groups = defaultdict(set)
    for x in own_ids(m):
        groups[x.rsplit('-', 1)[0]].add(int(x.rsplit('-', 1)[1]))
    for pre, nums in sorted(groups.items()):
        miss = [n for n in range(1, max(nums) + 1) if n not in nums]
        seen = f"{pre}-001 ~ {pre}-{max(nums):03d} 가운데 {len(nums)}개"
        if miss:
            near = sorted({f'{pre}-{x:03d}' for n in miss for x in (max((y for y in nums if y < n), default=0),
                                                                   min((y for y in nums if y > n), default=0)) if x})
            fs.append(finding(f'{pre}-…', f"일련번호 결번: {', '.join(f'{n:03d}' for n in miss)} (1~{max(nums):03d})",
                              항목=[item(f'{pre}-{n:03d}', '결번') for n in miss],
                              자리=[{'문서': D, '표': lt, '식별자': near}]))
            ev.append(ev_row(pre, {A: seen, B: f"결번 {', '.join(f'{n:03d}' for n in miss)}"}, {A: {'문서': D, '표': lt, '식별자': near}},
                             f'결번 {len(miss)}개', [B], 부분='ID 일련번호'))
        else:
            ends = sorted({f'{pre}-{min(nums):03d}', f'{pre}-{max(nums):03d}'})
            ev.append(ev_row(pre, {A: seen, B: '1부터 빠짐없이 이어짐'}, {A: {'문서': D, '표': lt, '식별자': ends}}, '이어짐', 부분='ID 일련번호'))
    # 목록 안 순서 — 같은 접두의 이웃 두 행
    for key in LIST_KEYS[m.kind]:
        if m.tables.get(key) is None:
            if key in CFG['required_tables'][m.kind]:
                skipped.append(f'표 없음: {table_label(key, m.kind)} (목록 순서)')
            continue
        seq = list_ids(m, key)
        bad = []
        tn = tab_name(m, key)
        for (r0, a), (r1, b) in zip(seq, seq[1:]):
            if a.rsplit('-', 1)[0] == b.rsplit('-', 1)[0] and int(b[-3:]) <= int(a[-3:]):
                bad.append(item(b, f'{a} 다음에 {b}' if a != b else f'{b} 가 연달아 두 번',
                                [{'문서': D, '표': tn, '식별자': sorted({a, b})}]))
        if bad:
            fs.append(finding(tn, f'목록 순서 이상 {len(bad)}곳', 항목=bad,
                              자리=[z for b in bad for z in b['자리']]))
        ends = sorted({seq[0][1], seq[-1][1]}) if seq else []
        ev.append(ev_row(tn, {A: f'{table_label(key, m.kind)} ID {len(seq)}행',
                              B: '; '.join(b['현상'] for b in bad[:6]) + (f' 외 {len(bad) - 6}곳' if len(bad) > 6 else '')
                              if bad else '같은 접두끼리 번호가 커지는 차례'},
                         {A: [z for b in bad for z in b['자리']][:20] if bad else {'문서': D, '표': tn, '식별자': ends}},
                         f'차례 이상 {len(bad)}곳' if bad else '차례 맞음', [B] if bad else [], 부분='목록 차례'))
    # 장절 번호 — 개요 수준이 두 단계 이상 깊어짐(공통-12 와 중복 허용)
    skips = level_skips(m)
    for i in skips:
        fs.append(finding(sec_loc(m, i), f"장절 단계 건너뜀: {m.sections[i]['level']}단계가 바로 앞 단계보다 두 단계 이상 깊음",
                          자리=[{'문서': D, '절번호': i, '글': ''}]))
    ev.append(ev_row('장절 단계', {A: f'장절 {len(m.sections)}개', B: ', '.join(sec_loc(m, i) for i in skips[:5]) or '두 단계 이상 깊어진 곳 없음'},
                     {A: [{'문서': D, '절번호': i, '글': ''} for i in skips[:20]]} if skips else {A: {'밖': '문서 전체 장절 차례'}},
                     f'건너뜀 {len(skips)}곳' if skips else '건너뜀 없음', [B] if skips else [], 부분='장절 단계'))
    # 참고문헌 번호 (기본설계서만, 없으면 건너뜀)
    if m.kind == 'AN':
        refs = [int(mm.group(1)) for p in m.doc.paras for mm in [re.match(r'^\s*\[(\d{2})\]', p['text'])] if mm]
        if refs:
            want = list(range(1, len(refs) + 1))
            ok = refs == want
            if not ok:
                fs.append(finding('참고문헌', f"참고문헌 번호가 [01]부터 이어지지 않음: {', '.join(f'[{n:02d}]' for n in refs)}"))
            ev.append(ev_row('참고문헌', {A: ', '.join(f'[{n:02d}]' for n in refs), B: '[01]부터 이어짐' if ok else '[01]부터 이어지지 않음'},
                             {A: {'밖': '문단 첫머리의 [nn] 번호'}}, '이어짐' if ok else '어긋남', [] if ok else [B], 부분='참고문헌'))
        else:
            notes.append('참고문헌 번호 없음 — 건너뜀')
            ev.append(ev_row('참고문헌', {A: '번호 없음', B: '—'}, {}, '비교 안 함 — 참고문헌 번호 없음', 부분='참고문헌'))
    return result('공통-04', m.kind, fs, 참고=notes, 미수행=skipped,
                  근거=evidence((A, B), ev, 'ID 일련번호는 같은 종류·구성·분류 묶음마다 1부터 빠짐없이 이어지는지, 목록 표는 같은 접두끼리 번호가 '
                                '커지는 차례인지, 장절은 두 단계 이상 깊어진 곳이 있는지, (기본설계서) 참고문헌 [nn] 번호가 [01]부터 이어지는지'))


# ---------------------------------------------------------------- 공통-05 고유성
@check('공통-05', '공통사항', '구조', '고유성 (ID, 설계 항목 이름)')
def c05(m):
    fs, ev = [], []
    D = dk(m)
    A, B = '읽은 것', '판별'
    lt = tab_name(m, 'item_list')

    def dup_text(cnt, unit='번'):
        d = [(i, n) for i, n in sorted(cnt.items()) if n > 1]
        return ', '.join(f'{i} {n}{unit}' for i, n in d[:8]) + (f' 외 {len(d) - 8}개' if len(d) > 8 else ''), [i for i, _ in d]
    # (1) 같은 자리 안의 ID 중복 — 목록, 장절 제목, 본문 표
    lst = Counter(i for _, i in list_ids(m, 'item_list'))
    for i, n in sorted(lst.items()):
        if n > 1:
            fs.append(finding(lt, f'목록에 {i} 가 {n}번', 항목=[item(i)],
                              자리=[{'문서': D, '표': lt, '식별자': [i]}]))
    txt, dups = dup_text(lst)
    ev.append(ev_row('목록 ID', {A: f'목록 ID {sum(lst.values())}행 (서로 다른 ID {len(lst)}개)', B: txt or '겹친 ID 없음'},
                     {A: {'문서': D, '표': lt, '식별자': dups[:20]}} if dups else {A: {'밖': '목록 표 ID 열에서 셈'}},
                     f'겹침 {len(dups)}개' if dups else '겹침 없음', [B] if dups else [], 부분='ID'))
    multi = {i: len(it['secs']) for i, it in m.items.items() if len(it['secs']) > 1}
    for i, it in sorted(m.items.items()):
        if len(it['secs']) > 1:
            fs.append(finding(', '.join(m.sections[s_]['num'] for s_ in it['secs']), f'장절 제목에 {i} 가 {len(it["secs"])}번',
                              항목=[item(i)], 자리=[{'문서': D, '절': [i]}]))
    txt, dups = dup_text(multi)
    n_titles = sum(len(it['secs']) for it in m.items.values())
    ev.append(ev_row('장절 제목 ID', {A: f'ID 가 적힌 장절 제목 {n_titles}개', B: txt or '겹친 ID 없음'},
                     {A: {'문서': D, '절': dups[:20]}} if dups else {A: {'밖': '장절 제목의 [ID: …]에서 셈'}},
                     f'겹침 {len(dups)}개' if dups else '겹침 없음', [B] if dups else [], 부분='ID'))
    if m.kind == 'AN':          # 추적성 표 — 요구사항마다 한 행
        tr = m.tables.get('an_trace')
        if tr and tr['cols'].get('rq') is not None:
            t, c = tr['table'], tr['cols']['rq']
            tn = tab_name(m, 'an_trace')
            cnt = Counter(x for r in range(1, t['rows']) if not t['grid'].get((r, c), {}).get('inherited')
                          for x in iu.RE_ID.findall(k(cell(t, r, c))))
            for i, n in sorted(cnt.items()):
                if n > 1:
                    fs.append(finding(tn, f'추적성 표에 {i} 가 {n}행', 항목=[item(i)],
                                      자리=[{'문서': D, '표': tn, '식별자': [i]}]))
            txt, dups = dup_text(cnt, '행')
            ev.append(ev_row('추적성 표 ID', {A: f'추적성 표 요구사항 {sum(cnt.values())}행 (서로 다른 요구사항 {len(cnt)}개)', B: txt or '겹친 요구사항 없음'},
                             {A: {'문서': D, '표': tn, '식별자': dups[:20]}} if dups else {A: {'밖': '추적성 표 식별자 칸에서 셈'}},
                             f'겹침 {len(dups)}개' if dups else '겹침 없음', [B] if dups else [], 부분='ID'))
    else:                       # 부록 A — 설계 항목마다 요구사항 수만큼 행이 있으므로 (설계 항목, 요구사항) 짝이 겹칠 때만
        tr = m.tables.get('ds_appendix')
        if tr and tr['cols'].get('ds') is not None and tr['cols'].get('rq') is not None:
            t, cd, cq = tr['table'], tr['cols']['ds'], tr['cols']['rq']
            tn = tab_name(m, 'ds_appendix')
            cnt = Counter((d, q) for r in range(1, t['rows']) for d in iu.RE_ID.findall(k(cell(t, r, cd)))
                          for q in iu.rq_set(cell(t, r, cq)))
            for (d, q), n in sorted(cnt.items()):
                if n > 1:
                    fs.append(finding(tn, f'부록 A 에 {d} ↔ {q} 가 {n}번', 항목=[item(d)],
                                      자리=[{'문서': D, '표': tn, '식별자': [d]}]))
            dd = [(d, q, n) for (d, q), n in sorted(cnt.items()) if n > 1]
            ev.append(ev_row('부록 A 짝', {A: f'부록 A (설계 항목, 요구사항) 짝 {sum(cnt.values())}개 (서로 다른 짝 {len(cnt)}개)',
                                          B: ', '.join(f'{d}↔{q} {n}번' for d, q, n in dd[:6]) or '겹친 짝 없음'},
                             {A: {'문서': D, '표': tn, '식별자': sorted({d for d, _, _ in dd})[:20]}} if dd else {A: {'밖': '부록 A 에서 셈'}},
                             f'겹침 {len(dd)}개' if dd else '겹침 없음', [B] if dd else [], 부분='ID'))
        # (2) 이름 — 같은 종류 안에서 서로 다른 ID 가 같은 이름이면 안 된다. 함수명은 컴포넌트가 달라도(원칙 9).
        #     2026-10-12: 함수 밖 설계 항목(시퀀스·인터페이스·테이블·화면)까지 넓힘. 장절 제목 이름과 본문 표 이름을 모두 본다
        for kd in sorted({it['kind'] for it in m.items.values() if it['id'].startswith('DS-')}):
            label = '함수명' if kd == 'SCD' else f'{kd} 이름'
            groups = OrderedDict()
            n_items = 0
            for i, it in sorted(m.items.items()):
                if it['kind'] != kd:
                    continue
                n_items += 1
                for nm in (it.get('table_name') or '', it.get('name') or ''):
                    if k(nm) and not iu.is_tbd(nm):
                        groups.setdefault(k(nm).lower(), [nm, set()])[1].add(i)
            done = []
            for nm, ids in sorted(groups.values(), key=lambda g: -len(g[1])):
                if len(ids) < 2 or any(ids <= d for d in done):      # 이미 낸 묶음에 들어가면 다시 내지 않는다
                    continue
                done.append(ids)
                ids = sorted(ids)
                fs.append(finding(f"{label} '{' '.join(nm.split())[:40]}'", f'{label}이 같은 서로 다른 ID {len(ids)}개: {", ".join(ids)}',
                                  항목=[item(i, 자리=[{'문서': D, '절': [i]}]) for i in ids], 자리=[{'문서': D, '절': ids}]))
            shared = [(g[0], sorted(g[1])) for g in groups.values() if len(g[1]) > 1 and set(g[1]) in [set(d) for d in done]]
            ev.append(ev_row(f'{kd} 이름', {A: f'{kd} 항목 {n_items}개의 장절 제목·본문 표 이름 (서로 다른 이름 {len(groups)}개)',
                                           B: ', '.join(f"'{' '.join(n.split())[:20]}' {len(i_)}개" for n, i_ in shared[:6]) or '같은 이름 없음'},
                             {A: {'문서': D, '절': sorted({i for _, i_ in shared for i in i_})[:20]}} if shared else {A: {'밖': f'{kd} 항목 이름에서 셈'}},
                             f'같은 이름 {len(shared)}묶음' if shared else '같은 이름 없음', [B] if shared else [], 부분='이름'))
    return result('공통-05', m.kind, fs,
                  근거=evidence((A, B), ev, 'ID 는 목록·장절 제목·추적성 표(상세는 부록 A 의 짝)마다 한 번씩만 나오는지, '
                                '(상세) 설계 항목 이름은 같은 종류 안에서 서로 다른 ID 가 같은 이름을 쓰지 않는지 셈'))


# ---------------------------------------------------------------- 공통-06 TBD·미작성
UNWRITTEN = [re.compile(x) for x in CFG['unwritten']['marks']]
EXAMPLE_WORDS = {w.lower() for w in CFG['unwritten']['example_words']}


def template_mark(text):
    """양식의 작성 안내·자리 표시 글이면 그 글귀"""
    t = (text or '').strip()
    return next((mm.group(0) for p in UNWRITTEN for mm in [p.search(t)] if mm), '')


def visible_value(v):
    """표 칸에 작성자가 쓴 값이 있나 — 공란·TBD·칸 이름(표의 뼈대)은 값이 아니다"""
    t = (v.get('text') or '').strip()
    return bool(t) and not iu.is_tbd(t) and tc.norm(t) not in tc.FIELD_LABELS


@check('공통-06', '공통사항', '구조', 'TBD·미작성')
def c06(m):
    """TBD 표시와, 배포 양식을 그대로 둔 곳(작성 안내 글이 남음 / 내용이 파란 양식 글뿐)을 장절마다 묶어 지적한다.
    양식 그대로인 곳은 2026-10-12 추가(지금 도구 E22 의 '양식 잔존' 가운데 미작성인 것) — 같은 장절의 TBD 와 한 건으로 합쳐진다."""
    d = m.doc
    D = dk(m)
    by_sec = OrderedDict()

    def add(si, field, place, kind='TBD'):
        key = si if si is not None and si >= 0 else -1
        e = by_sec.setdefault(key, {'n': Counter(), 'fields': Counter(), 'places': [], 'kinds': []})
        e['n'][kind] += 1
        e['fields'][field] += 1
        e['places'].append(place)
        e['kinds'].append(kind)
    for s in m.sections:            # 장절 제목 자체('데이터베이스 설계(TBD)')
        for _ in RE_TBD.finditer(s['title']):
            add(s['i'], '장절 제목', {'문서': D, '절번호': s['i'], '글': 'TBD'})
    for p in d.paras:
        for _ in RE_TBD.finditer(p['text']):
            add(p['sec'], '본문', {'문서': D, '절번호': p['sec'], '글': RE_TBD.search(p['text']).group(0)})
        mk = template_mark(p['text'])
        if mk:
            add(p['sec'], '양식 안내 글', {'문서': D, '절번호': p['sec'], '글': mk}, '양식')
    for h in getattr(d, 'hidden', []):               # 공란으로 읽은 파란 문단 가운데 양식 안내 글
        mk = template_mark(h['text'])
        if mk:
            add(h['sec'], '양식 안내 글', {'문서': D, '절번호': h['sec'], '글': mk}, '양식')
    for ti, t in enumerate(d.tables):
        if t.get('toc'):
            continue
        g = t['grid']
        if not t.get('form'):
            for (r, c), v in sorted(g.items()):
                if v.get('inherited'):
                    continue
                for mm in RE_TBD.finditer(v.get('text') or ''):
                    lab = k(cell(t, r, 0)) if c > 0 else k(cell(t, 0, c))
                    add(t.get('sec'), lab[:12] or '표', {'문서': D, '표번호': ti, '행': r + 1, '글': mm.group(0)})
        # 양식 그대로인 표: 작성 안내 글이 남음 / 예시 데이터 / 내용 행이 모두 파란 양식 글(공란으로 읽힘)
        content = [(r, c, v) for (r, c), v in sorted(g.items()) if r >= 1 and not v.get('inherited')]
        mk = next(((r, x) for (r, c), v in sorted(g.items())
                   for x in [template_mark(v.get('text')) or template_mark(v.get('hidden'))] if x), None)
        words = {((v.get('text') or v.get('hidden') or '').strip().lower()) for v in g.values()}
        if mk:
            add(t.get('sec'), '양식 안내 글', {'문서': D, '표번호': ti, '행': mk[0] + 1, '글': mk[1]}, '양식')
        elif len(EXAMPLE_WORDS & words) >= CFG['unwritten']['example_min']:
            add(t.get('sec'), '양식 예시 표', {'문서': D, '표번호': ti, '행': 1, '글': ''}, '양식')
        elif content and any(v.get('hidden') for _, _, v in content) and not any(visible_value(v) for _, _, v in content):
            add(t.get('sec'), '양식 예시 표(파란 글씨뿐)', {'문서': D, '표번호': ti, '행': 2, '글': ''}, '양식')
    fs = []
    for si, e in by_sec.items():
        loc = sec_loc(m, si) if si >= 0 else '첫 장 앞'
        fields = ', '.join(f'{f} {n}' if n > 1 else f for f, n in e['fields'].items())
        total = sum(e['n'].values())
        head = f"TBD {total}곳" if set(e['n']) == {'TBD'} else f"미작성 {total}곳(TBD {e['n']['TBD']}, 양식 그대로 {e['n']['양식']})"
        fs.append(finding(loc, f'{head} — {fields}', 자리=e['places'][:30]))
    # 근거 — 장절마다(첫 장 앞 포함) 찾은 TBD·양식 그대로 개수. 0 인 장절도 남겨 훑은 범위를 보인다
    A, B = 'TBD', '양식 그대로'
    ev = []
    for si in ([-1] if -1 in by_sec else []) + [x['i'] for x in m.sections]:
        e = by_sec.get(si)
        loc = sec_loc(m, si) if si >= 0 else '첫 장 앞'
        if not e:
            ev.append(ev_row(loc, {A: '0', B: '0'}, {A: {'문서': D, '절번호': si, '글': ''}}, '없음'))
            continue
        pt = [w for w, kd in zip(e['places'], e['kinds']) if kd == 'TBD'][:20]
        pf = [w for w, kd in zip(e['places'], e['kinds']) if kd == '양식'][:20]
        fields = ', '.join(f'{f} {n}' if n > 1 else f for f, n in e['fields'].items())
        ev.append(ev_row(loc, {A: f"{e['n']['TBD']}곳", B: f"{e['n']['양식']}곳"}, {**({A: pt} if pt else {}), **({B: pf} if pf else {})},
                         f'있음 — {fields}', [c for c, w in ((A, pt), (B, pf)) if w]))
    n_tab = sum(1 for t in d.tables if not t.get('toc'))
    return result('공통-06', m.kind, fs,
                  근거=evidence((A, B), ev, f"장절 제목 {len(m.sections)}개, 본문 문단 {len(d.paras)}개, 표 {n_tab}개(목차 표 제외)를 훑어 "
                                "TBD 표시와 배포 양식을 그대로 둔 곳(작성 안내 글, 예시 표, 내용이 파란 양식 글뿐인 표)을 장절마다 셈"))


# ---------------------------------------------------------------- 공통-07 식별자 형식
def strict_pattern(m):
    """'식별자 형식' 표의 형식 글에서 엄격 정규식. 자릿수는 괄호의 'n자리/n글자', 없으면 코드표의 코드 길이."""
    tr = m.tables.get('id_format')
    t = tr['table']
    fmt = next((cell(t, r, c) for r in range(t['rows']) for c in range(t['cols'])
                if re.match(r'^\s*(RQ|DS)\s*-', cell(t, r, c)) and not iu.RE_ID.fullmatch(k(cell(t, r, c)))), '')
    if not fmt:
        return None, ''
    parts = [x.strip() for x in k(fmt).split('-')]
    pfx = parts[0]
    lens = []
    code_tables = ['kind_codes', 'comp_codes', 'class_codes']
    for n, p in enumerate(parts[1:]):
        mm = re.search(r'(\d+)\s*(?:자리|글자)', p)
        if mm:
            lens.append(int(mm.group(1)))
        elif n < 3 and m.tables.get(code_tables[n]):
            ct = m.tables[code_tables[n]]['table']
            ls = Counter(len(k(cell(ct, r, 1))) for r in range(1, ct['rows']) if re.fullmatch(r'[A-Z]+', k(cell(ct, r, 1))))
            lens.append(ls.most_common(1)[0][0] if ls else None)
        else:
            lens.append(None)
    if len(lens) != 4 or None in lens:
        return None, fmt
    pat = pfx + ''.join(f'-[A-Z]{{{n}}}' for n in lens[:3]) + f'-\\d{{{lens[3]}}}'
    return re.compile(pat), fmt


@check('공통-07', '공통사항', '형식', '식별자 형식 준수')
def c07(m):
    why = unavailable(m, 'id_format')
    if why:
        return result('공통-07', m.kind, 미수행=[why], performed=False)
    rx, fmt = strict_pattern(m)
    if rx is None:
        return result('공통-07', m.kind, 미수행=[f"식별자 형식 글을 읽지 못함 ('{fmt[:40]}')"], performed=False)
    own = 'RQ' if m.kind == 'AN' else 'DS'
    text = m.doc.blob + '\n' + '\n'.join(s['title'] for s in m.sections)
    bad, seen = OrderedDict(), OrderedDict()
    for mm in iu.RE_CAND.finditer(text):
        x = mm.group(1)
        seen.setdefault(x, '이 문서가 부여한 식별자' if x.startswith(own) else '다른 문서 식별자(인용)')
        if x.startswith(own):
            if not rx.fullmatch(x):
                bad.setdefault(x, '형식과 다름')
        elif not iu.RE_ID.fullmatch(x):         # 인용한 다른 문서의 식별자는 느슨한 꼴만 본다
            bad.setdefault(x, '식별자 꼴이 아님')
    for mm in re.finditer(r'[A-Za-z]+((?:RQ|DS)-[A-Z]{2,3}-[A-Z]{2}-[A-Z]{2}-\d{3})(?![0-9])', text):
        bad.setdefault(mm.group(0), '식별자 앞에 글자가 붙음')
        seen.setdefault(mm.group(0), '글자가 붙은 식별자')
    fs = [finding(x, why_, 항목=[item(x, why_, [tag({'문서': dk(m), '글': x}, '식별자', x, True)])], 자리=[{'문서': dk(m), '글': x}])
          for x, why_ in bad.items()]
    A, B = '어느 식별자', '판별'
    ev = [ev_row(x, {A: kind_, B: bad.get(x) or ('형식에 맞음' if kind_.startswith('이 문서') else '식별자 꼴에 맞음')},
                 {A: {'문서': dk(m), '글': x}}, bad.get(x) or '맞음', [B] if x in bad else [])
          for x, kind_ in sorted(seen.items(), key=lambda kv: (kv[0] not in bad, kv[1], kv[0]))]
    return result('공통-07', m.kind, fs, 상세=f"형식 {fmt.strip()[:60]} → {rx.pattern}",
                  근거=evidence((A, B), ev, f"문서 전체 글과 장절 제목에서 식별자처럼 보이는 글을 모두 모아, 이 문서가 부여한 식별자({own}-…)는 "
                                f"식별자 형식 표의 형식({rx.pattern})에, 다른 문서 식별자는 식별자 꼴에 맞는지 봄"))


# ---------------------------------------------------------------- 공통-08 장절 제목 ID 표기
@check('공통-08', '공통사항', '형식', '장절 제목 ID 표기 형식')
def c08(m):
    fs, ev = [], []
    A, B = '장절 제목', '판별'
    for s in m.sections:
        r = iu.read_id_title(s['title'])
        if not r:
            continue
        sw = {'문서': dk(m), '절번호': s['i'], '글': ''}
        title = ' '.join(s['title'].split())
        if r['ok'] and not r['diffs']:
            ev.append(ev_row(r['id'] or s['num'], {A: title, B: "'제목 [ID: 식별자]' 형식에 맞음"}, {A: sw}, '맞음'))
            continue
        if not r['ok']:
            fs.append(finding(sec_loc(m, s['i']), '[ID: …] 표기가 깨짐 — 식별자를 읽을 수 없음', 관점='구조',
                              항목=[item(r['id'], 자리=[tag(sw, A, title, True)])], 자리=[sw]))
            ev.append(ev_row(r['id'] or s['num'], {A: title, B: '[ID: …] 표기가 깨짐'}, {A: sw}, '깨짐', [A, B]))
            continue
        fs.append(finding(sec_loc(m, s['i']), '표기 차이: ' + ', '.join(r['diffs']) + f" — 기준 '{r['canonical']}'",
                          관점='형식', 항목=[item(r['id'], 자리=[tag(sw, A, title, True)])], 자리=[{'문서': dk(m), '절': [r['id']]}]))
        ev.append(ev_row(r['id'], {A: title, B: '표기 차이: ' + ', '.join(r['diffs']) + f" — 기준 '{r['canonical']}'"}, {A: sw},
                         '표기 차이', [A, B]))
    return result('공통-08', m.kind, fs,
                  근거=evidence((A, B), ev, "식별자가 적힌 장절 제목마다 '제목 [ID: 식별자]' 꼴(대괄호·ID:·띄어쓰기)인지 봄"))


# ---------------------------------------------------------------- 공통-09 코드 정의 ↔ 사용
@check('공통-09', '공통사항', '구조', '코드 정의 ↔ 사용')
def c09(m):
    used_ids = own_ids(m)
    fs, notes, skipped, ev = [], [], [], []
    done = 0
    A9, B9 = '코드표', '쓴 식별자'
    for n, (key, label) in enumerate((('kind_codes', '종류코드'), ('comp_codes', '구성코드'), ('class_codes', '분류코드'))):
        why = unavailable(m, key)
        if why:
            skipped.append(why)
            continue
        t = m.tables[key]['table']
        ti = table_index(m, key)
        def_row = {k(cell(t, r, 1)): r + 1 for r in range(1, t['rows']) if re.fullmatch(r'[A-Z]{2,3}', k(cell(t, r, 1)))}
        defined = set(def_row)
        used = defaultdict(list)
        for x in used_ids:
            used[x.split('-')[n + 1]].append(x)
        done += 1
        undef = sorted(set(used) - defined)
        if undef:
            ids = sorted(x for c in undef for x in used[c])
            fs.append(finding(tab_name(m, key), f"{label}표에 없는 코드를 씀: {', '.join(undef)}",
                              항목=[item(x, 자리=[tag({'문서': dk(m), '글': x}, '쓴 식별자', x, True)]) for x in ids],
                              자리=[{'문서': dk(m), '글': x} for x in ids[:20]]))
        unused = sorted(defined - set(used))
        if unused:
            notes.append(f"{label}: 정의됐으나 이 문서에서 안 쓰는 코드 {', '.join(unused)}")
        for c in sorted(defined | set(used)):
            xs = sorted(used.get(c, []))
            ev.append(ev_row(c, {A9: f'정의됨 ({def_row[c]}행)' if c in defined else '(없음)',
                                 B9: f'{len(xs)}개' + (f" — {', '.join(xs[:4])}" + (' …' if len(xs) > 4 else '') if xs else '')},
                             {**({A9: {'문서': dk(m), '표번호': ti, '행': def_row[c], '글': ''}} if c in defined else {}),
                              **({B9: [{'문서': dk(m), '글': x} for x in xs[:10]]} if xs else {})},
                             '정의·씀' if c in defined and xs else '정의 안 된 코드를 씀' if xs else '정의됐으나 안 씀(참고)',
                             [A9] if xs and c not in defined else [], 부분=label))
    return result('공통-09', m.kind, fs, 참고=notes, 미수행=skipped, performed=bool(done),
                  근거=evidence((A9, B9), ev, '그 문서가 부여한 식별자의 종류·구성·분류코드(둘째~넷째 자리)마다, 종류코드·구성코드·분류코드 표의 '
                                '둘째 칸에 정의된 코드인지 봄. 정의됐으나 안 쓰는 코드는 참고'))


# ---------------------------------------------------------------- 공통-10 목록 구분행 ↔ 장 구성 (+ 맞는 칸)
RE_CODE_TAIL = re.compile(r'\s*\(\s*([A-Z]{2,3})\s*\)\s*$')
OPTIONAL_WORDS = [k(w) for w in CFG['common_10']['optional_words']]


def group_key(title):
    """구분행·장 제목의 비교 꼴 — 끝의 '(IR)' 와 있어도 없어도 되는 낱말('요구사항')을 떼고 공백 없이"""
    x = k(RE_CODE_TAIL.sub('', title))
    for w in OPTIONAL_WORDS:
        x = x.replace(w, '')
    return x


def table_index(m, key):
    tr = m.tables.get(key)
    return next((n for n, t in enumerate(m.doc.tables) if tr and t is tr['table']), None)


C10 = ('목록 구분행', '짝지은 본문 장', '항목이 놓인 장절')


@check('공통-10', '공통사항', '구조', '목록 구분행 ↔ 장 구성 (항목이 맞는 장절에 있는가)')
def c10(m):
    why = unavailable(m, 'item_list')
    if why:
        return result('공통-10', m.kind, 미수행=[why], performed=False)
    fs, ev = [], []
    D = dk(m)
    G, S, P = C10
    secs = m.sections
    group_sec, group_text = {}, {}
    ti = table_index(m, 'item_list')
    for g in m.list_groups:
        text = g['text']
        gt = ' '.join(text.split())
        gw = {'문서': D, '표번호': ti, '행': g['row'] + 1, '글': ''}
        mm = RE_CODE_TAIL.search(text)
        code = mm.group(1) if mm else ''
        group_text[code or group_key(text)] = gt
        want = group_key(text)
        hit = [s for s in secs if not s['id'] and group_key(s['title']) == want]
        if hit:
            group_sec[code or want] = hit[0]['i']
            ev.append(ev_row(gt, {G: gt, S: sec_loc(m, hit[0]['i']), P: '—'}, {G: gw, S: {'문서': D, '절번호': hit[0]['i'], '글': ''}},
                             '같음', 부분='구분행 ↔ 장'))
            continue
        cand = [s for s in secs if code and RE_CODE_TAIL.search(s['title']) and RE_CODE_TAIL.search(s['title']).group(1) == code]
        how = '장 제목 끝의 코드'
        if not cand and code:   # 상세설계서 장 제목에는 코드가 없다 — 그 종류 항목이 든 장
            cand = [secs[i] for i in m.kind_sections.get(code, [])]
            how = f'{code} 항목이 든 장'
        if cand:
            group_sec[code or want] = cand[0]['i']
            sw = {'문서': D, '절번호': cand[0]['i'], '글': ''}
            where = [tag(gw, G, gt, True), tag(sw, S, sec_loc(m, cand[0]['i']), True)]
            fs.append(finding(f"목록 구분행 '{gt}'", f"제목 불일치 — 본문 '{sec_loc(m, cand[0]['i'])}'", 항목=[item(gt, '제목 불일치', where)],
                              자리=where))
            ev.append(ev_row(gt, {G: gt, S: f"{sec_loc(m, cand[0]['i'])} ({how}로 짝지음)", P: '—'}, {G: gw, S: sw},
                             '제목 불일치', [G, S], 부분='구분행 ↔ 장'))
        else:
            where = [tag(gw, G, gt, True)]
            fs.append(finding(f"목록 구분행 '{gt}'", '대응하는 장이 없음', 항목=[item(gt, '대응하는 장이 없음', where)], 자리=where))
            ev.append(ev_row(gt, {G: gt, S: '(없음)', P: '—'}, {G: gw}, '대응하는 장이 없음', [S], 부분='구분행 ↔ 장'))
    # 맞는 칸 — 그 장절 아래 ID 제목은 그 종류여야, 한 종류는 한 장절 안에, 항목 단계는 그 종류의 보통 단계
    bad = []
    lv_by_kind = defaultdict(Counter)
    for it in m.items.values():
        for si in it['secs']:
            lv_by_kind[it['kind']][secs[si]['level']] += 1
    for code, gi in group_sec.items():
        if not re.fullmatch(r'[A-Z]{2,3}', code):
            continue
        for it in m.items.values():
            for si in it['secs']:
                inside = gi in m.ancestors(si)
                if inside and it['kind'] != code and it['kind'] in group_sec:
                    bad.append(item(it['id'], f"'{sec_loc(m, gi)}' 아래에 {it['kind']} 항목", [{'문서': dk(m), '절': [it['id']]}]))
                elif not inside and it['kind'] == code:
                    bad.append(item(it['id'], f"{code} 항목이 '{sec_loc(m, gi)}' 밖에 있음", [{'문서': dk(m), '절': [it['id']]}]))
    for it in m.items.values():
        normal = lv_by_kind[it['kind']].most_common(1)[0][0] if lv_by_kind[it['kind']] else None
        for si in it['secs']:
            if normal and secs[si]['level'] < normal:
                bad.append(item(it['id'], f"항목 제목이 묶음 단계({secs[si]['level']}단계)에 있음 — 이 종류는 보통 {normal}단계",
                                [{'문서': dk(m), '절': [it['id']]}]))
    for b in bad:
        fs.append(finding(b['id'], '맞는 칸: ' + b['현상'], 항목=[b], 자리=b['자리']))
    # 근거 — 항목마다 그 종류의 구분행·장과, 실제로 놓인 장절(단계)
    why_of = defaultdict(list)
    for b in bad:
        why_of[b['id']].append(b['현상'].split(' — ')[0])
    for i, it in sorted(m.items.items()):
        if not it['secs'] or not i.startswith(('RQ-', 'DS-')):
            continue
        si = it['secs'][0]
        top = ([a for a in m.ancestors(si) if a in group_sec.values()] or m.ancestors(si)[-1:] or [si])[0]
        gi = group_sec.get(it['kind'])
        ev.append(ev_row(i, {G: group_text.get(it['kind'], '(구분행 없음)'), S: sec_loc(m, gi) if gi is not None else '(없음)',
                             P: f"{sec_loc(m, top)} › {secs[si]['num']} ({secs[si]['level']}단계)"},
                         {**({S: {'문서': D, '절번호': gi, '글': ''}} if gi is not None else {}), P: {'문서': D, '절': [i]}},
                         ' · '.join(dict.fromkeys(why_of[i])) or '맞음', [P] if i in why_of else [], 부분='항목 자리'))
    return result('공통-10', m.kind, fs,
                  근거=evidence(C10, ev, '목록의 구분행마다 같은 제목의 장을 찾고(없으면 장 끝 코드·그 종류 항목이 든 장으로 짝지음), '
                                '항목마다 자기 종류의 장 안에 보통 단계로 놓였는지 봄'))


# ---------------------------------------------------------------- 공통-11·12 목차 ↔ 본문
def toc_match(m):
    """목차 항목을 차례로 본문 장절 제목에 맞춘다(뜻 비교). → [(목차 항목, 장절 번호 또는 None)]"""
    out, start = [], 0
    for e in m.toc['entries']:
        want = k((e['num'] + e['title']) if e['num'].startswith('부록') else e['title'])
        hit = next((s['i'] for s in m.sections[start:] if k(s['title']) == want), None)
        if hit is None:          # 앞쪽 순서가 어긋난 경우까지
            hit = next((s['i'] for s in m.sections if k(s['title']) == want), None)
        else:
            start = hit + 1
        out.append((e, hit))
    return out


@check('공통-11', '공통사항', '구조', '목차 ↔ 본문 장절 제목')
def c11(m):
    if not m.toc['present']:
        return result('공통-11', m.kind, 미수행=['목차 없음'], performed=False)
    fs, ev = [], []
    D = dk(m)
    T, B = '목차', '본문 장절 제목'
    for e, hit in toc_match(m):
        label = f"목차 '{e['num']} {e['title'][:40]}'"
        tv = f"{e['num']} {' '.join(e['title'].split())}".strip() + (f" ({e['page']}쪽)" if e.get('page') else '')
        tw = {'문서': D, '글': e['title'][:30], '목차': True}
        if hit is None:
            where = [tag(tw, T, tv, True)]
            fs.append(finding(label, '본문에 같은 제목의 장절이 없음', 항목=[item(e['num'] or e['title'][:20], '본문에 없음', where)], 자리=where))
            ev.append(ev_row(e['num'] or e['title'][:20], {T: tv, B: '(없음)'}, {T: tw}, '본문에 같은 제목 없음', [B]))
            continue
        bw = {'문서': D, '절번호': hit, '글': ''}
        bv = sec_loc(m, hit)
        spaced = iu.form_diff(e['title'], m.sections[hit]['title']) and not e['num'].startswith('부록')
        if spaced:
            where = [tag(tw, T, tv, True), tag(bw, B, bv, True)]
            fs.append(finding(label, f"표기 차이 — 본문 '{' '.join(m.sections[hit]['title'].split())[:50]}'", 관점='형식',
                              항목=[item(e['num'] or e['title'][:20], '표기 차이', where)], 자리=where[1:]))
        ev.append(ev_row(e['num'] or e['title'][:20], {T: tv, B: bv}, {T: tw, B: bw}, '표기 차이' if spaced else '같음',
                         [T, B] if spaced else []))
    return result('공통-11', m.kind, fs, 상세=f"목차 {m.toc['depth']}단계 설정, 항목 {len(m.toc['entries'])}줄",
                  근거=evidence((T, B), ev, '목차 줄마다 본문에서 같은 제목(공백 무시)의 장절을 차례대로 찾아 짝지음 — 번호는 공통-12 가 봄'))


@check('공통-12', '공통사항', '구조', '장절번호 연속성, 쪽번호 순서')
def c12(m):
    fs, ev = [], []
    D = dk(m)
    A, B = '목차 번호·쪽', '본문 장절 번호'
    skips = level_skips(m)
    for i in skips:
        fs.append(finding(sec_loc(m, i), '장절 단계 건너뜀(두 단계 이상 깊어짐)', 자리=[{'문서': D, '절번호': i, '글': ''}]))
        prev = m.sections[i - 1]['level'] if i > 0 else 0
        ev.append(ev_row(m.sections[i]['num'] or sec_loc(m, i), {A: '—', B: f"{m.sections[i]['num']} ({m.sections[i]['level']}단계 — 앞 장절 {prev}단계)"},
                         {B: {'문서': D, '절번호': i, '글': ''}}, '단계 건너뜀', [B], 부분='장절 단계'))
    if not skips:
        ev.append(ev_row('장절 단계', {A: '—', B: f'장절 {len(m.sections)}개 — 두 단계 이상 깊어진 곳 없음'}, {B: {'밖': '문서 전체 장절 차례'}},
                         '건너뜀 없음', 부분='장절 단계'))
    if m.toc['present']:
        # 목차 번호 ↔ 본문 번호 — 한 곳에서 어긋나면 뒤가 줄줄이 밀리므로, 이어서 어긋난 묶음을 한 지점으로(항목에 모두)
        run = []

        def flush():
            if run:
                e0, h0 = run[0]
                fs.append(finding(f"목차 '{e0['num']} {e0['title'][:30]}'",
                                  f"목차 번호와 본문 번호가 다름 — 여기서부터 {len(run)}개 (목차 {e0['num']} / 본문 {m.sections[h0]['num']})",
                                  항목=[item(m.sections[h]['id'] or e['num'], f"목차 {e['num']} / 본문 {m.sections[h]['num']}",
                                             [{'문서': dk(m), '절번호': h, '글': ''}]) for e, h in run],
                                  자리=[{'문서': dk(m), '절번호': h0, '글': ''}]))
                run.clear()
        for e, hit in toc_match(m):
            if hit is not None and not e['num'].startswith('부록') and e['num'] != m.sections[hit]['num']:
                run.append((e, hit))
            elif hit is not None:
                flush()
        flush()
        pages = [e['page'] for e in m.toc['entries']]
        down = set()
        for n, ((a, b), e) in enumerate(zip(zip(pages, pages[1:]), m.toc['entries'][1:]), 1):
            if b < a:
                fs.append(finding(f"목차 '{e['num']} {e['title'][:30]}'", f'쪽 번호가 줄어듦: {a} → {b}'))
                down.add(n)
        for n, (e, hit) in enumerate(toc_match(m)):
            tv = f"{e['num']} {' '.join(e['title'].split())[:30]} ({e['page']}쪽)"
            tw = {'문서': D, '글': e['title'][:30], '목차': True}
            if hit is None:
                ev.append(ev_row(e['num'] or e['title'][:20], {A: tv, B: '(본문에 같은 제목 없음 — 공통-11)'}, {A: tw},
                                 '비교 안 함 — 본문에 같은 제목 없음' if n not in down else f'쪽 줄어듦: {pages[n - 1]} → {pages[n]}', [A] if n in down else [],
                                 부분='목차 ↔ 본문'))
                continue
            bn = m.sections[hit]['num']
            num_diff = not e['num'].startswith('부록') and e['num'] != bn
            verdict = ' · '.join(['번호 다름'] * num_diff + ([f'쪽 줄어듦: {pages[n - 1]} → {pages[n]}'] if n in down else [])) or '같음'
            ev.append(ev_row(e['num'] or e['title'][:20], {A: tv, B: bn or '(번호 없음)'}, {A: tw, B: {'문서': D, '절번호': hit, '글': ''}},
                             verdict, ([A, B] if num_diff else []) + ([A] if n in down and not num_diff else []), 부분='목차 ↔ 본문'))
    return result('공통-12', m.kind, fs,
                  근거=evidence((A, B), ev, '본문 장절이 두 단계 이상 깊어진 곳이 있는지, 목차 줄마다 짝지은 본문 장절(공통-11 과 같은 짝)과 번호가 같은지, '
                                '목차의 쪽 번호가 앞 줄보다 줄어들지 않는지'))


# ---------------------------------------------------------------- 공통-13 용어·단위·약어 표기 (반자동)
RE_ENG_RUN = re.compile(r'(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*(?:[ \-][A-Za-z0-9]+)*')
UNITS = ['초', '분', '시간', '일', '개', '건', '회', '명', 'ms', 'MB', 'KB', 'GB', 'TB', 'km', 'NM', 'kn', '%']
RE_NUM_UNIT = re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)( ?)(' + '|'.join(UNITS) + r')(?![A-Za-z가-힣])')


@check('공통-13', '공통사항', '형식', '용어·단위·약어 표기 통일', how='반자동')
def c13(m):
    text = m.doc.blob
    groups = []
    variants = defaultdict(Counter)
    for mm in RE_ENG_RUN.finditer(text):
        run = mm.group(0)
        words = run.split(' ')
        for s in ([run] + words) if len(words) > 1 else [run]:      # 구절 전체와, 구절 안의 낱말 하나하나
            key = re.sub(r'[\s\-]', '', s).lower()
            if len(key) >= 4 and not iu.RE_ID.fullmatch(s):
                variants[key][s] += 1
    for key, c in variants.items():
        forms = {re.sub(r'[\s\-]', '', f) for f in c}
        if len(c) > 1 and (len(forms) < len(c)):       # 공백·하이픈만 다른 꼴이 있는 묶음
            groups.append(('표기 변형', dict(c)))
    for grp in CFG['synonyms']['groups']:
        hit = {g: text.count(g) for g in grp if g in text}
        if len(hit) > 1:
            groups.append(('동의어', hit))
    units = defaultdict(Counter)
    for mm in RE_NUM_UNIT.finditer(text):
        units[mm.group(3)]['붙임' if not mm.group(2) else '띄움'] += 1
    for u, c in units.items():
        if len(c) > 1:
            groups.append(('숫자 단위 띄어쓰기', {f'숫자{u} ({n})' if f == '붙임' else f'숫자 {u} ({n})': n for f, n in c.items()}))
    cands = [{'종류': g, '표기': forms} for g, forms in groups]
    if not cands:
        return result('공통-13', m.kind, 상세='후보 없음')
    r = result('공통-13', m.kind, 확인=f'표기 갈림 후보 {len(cands)}묶음 — 선별 탭에서 고름')
    r['후보'] = cands
    return r


# ---------------------------------------------------------------- 공통-14 오탈자 (LLM)
@check('공통-14', '공통사항', '형식', '오탈자', how='LLM 활용')
def c14(m):
    return result('공통-14', m.kind, 미수행=['LLM 미실행'], performed=False)


# ---------------------------------------------------------------- 공통-15 식별자 연접
@check('공통-15', '공통사항', '형식', '식별자 연접 (구분자 누락)')
def c15(m):
    fs, ev = [], []
    A, B = '읽은 글', '판별'
    found = getattr(m.doc, 'concat_at', [])
    for at in found:
        parts = iu.RE_ID.findall(iu.unglue(at['글']))
        where = (f"{(m.doc.tables[at['표번호']]['caption'] or '표')[:30]} {at['행']}행" if '표번호' in at
                 else sec_loc(m, at['절번호']) if at.get('절번호', -1) >= 0 else '첫 장 앞')
        w = dict(at, 문서=dk(m))
        fs.append(finding(where, ' + '.join(parts) + f" — 원문 '{at['글']}'", 항목=[item(p, 자리=[tag(w, A, at['글'], True)]) for p in parts],
                          자리=[w]))
        ev.append(ev_row(where, {A: at['글'], B: '구분자 없이 붙음: ' + ' + '.join(parts)}, {A: w}, '붙음', [A, B]))
    n_ids = len(iu.RE_ID.findall(iu.unglue(m.doc.blob)))
    ev.insert(0, ev_row('문서 전체', {A: f'문서 전체 글(본문 문단·표 칸)의 식별자 {n_ids}곳',
                                     B: f'식별자가 구분자 없이 붙은 곳 {len(found)}곳' if found else '붙은 곳 없음'},
                        {A: {'밖': '문서 전체 글'}}, f'붙음 {len(found)}곳' if found else '붙은 곳 없음', [B] if found else []))
    return result('공통-15', m.kind, fs,
                  근거=evidence((A, B), ev, '문서를 읽을 때 문단·표 칸마다 식별자 바로 뒤에 다른 식별자가 구분자(공백·쉼표·줄바꿈·/ 등) 없이 '
                                '이어진 곳을 적어 둔 것(…-001RQ-… 꼴)'))


# ---------------------------------------------------------------- 공통-16 분류코드 혼용
@check('공통-16', '공통사항', '형식', '분류코드 혼용')
def c16(m):
    pfx = 'RQ-' if m.kind == 'AN' else 'DS-'
    order = OrderedDict()
    for x in iu.RE_ID.findall(iu.unglue(m.doc.blob)):
        if x.startswith(pfx):
            order.setdefault(x.split('-')[3], set()).add(x)
    if not order:
        return result('공통-16', m.kind, 미수행=['그 문서가 부여한 식별자가 없음'], performed=False)
    main = max(order, key=lambda c: (len(order[c]), -list(order).index(c)))
    fs, ev = [], []
    A, B = '쓴 식별자 수', '식별자'
    for c, ids in order.items():
        ids = sorted(ids)
        ws = [{'문서': dk(m), '글': x} for x in ids[:20]]
        if c != main:
            fs.append(finding(f'분류코드 {c}', f'주 분류코드 {main} 와 다른 {c} 를 쓴 식별자 {len(ids)}개',
                              항목=[item(x, 자리=[tag(w, '식별자', x, True)]) for x, w in zip(ids, ws + [{'문서': dk(m), '글': x} for x in ids[20:]])],
                              자리=ws))
        ev.append(ev_row(c, {A: f'{len(ids)}개', B: ', '.join(ids[:8]) + (f' 외 {len(ids) - 8}개' if len(ids) > 8 else '')}, {B: ws},
                         '주 분류코드' if c == main else f'다른 분류코드 — 주 분류코드는 {main}', [] if c == main else [A, B]))
    return result('공통-16', m.kind, fs, 상세=f'주 분류코드 {main}',
                  근거=evidence((A, B), ev, f"문서 전체 글에서 그 문서가 부여한 식별자({pfx}…)를 모아 분류코드(넷째 자리)별로 셈 — 가장 많은 것이 주 분류코드"))


# ---------------------------------------------------------------- 공통-17 필수 표 존재
@check('공통-17', '공통사항', '구조', '필수 표 존재')
def c17(m):
    fs, notes, ev = [], [], []
    A, B, C = '찾은 표', '찾은 방법', '내용 행·칸'
    for key in CFG['required_tables'][m.kind]:
        tr = m.tables.get(key)
        lab = table_label(key, m.kind)
        if tr is None:
            fs.append(finding(lab, '표 없음 — 그 표를 쓰는 체크는 미수행'))
            want = CFG['tables'][key]
            ev.append(ev_row(lab, {A: '(없음)', B: f"첫 칸 {want.get('first', [])}" + (f" · 표 이름 {want['names']}" if want.get('names') else '') + ' 로 찾지 못함',
                                   C: '—'}, {}, '표 없음', [A]))
            continue
        tw = {'문서': dk(m), '표번호': next((n for n, t in enumerate(m.doc.tables) if t is tr['table']), None), '행': 1, '글': ''}
        miss = [col_label(key, c) for c in tr['missing_cols']]
        if tr['content_rows'] < 1:
            fs.append(finding(tab_name(m, key), '머리글만 있고 내용 행이 없음'))
        if tr['missing_cols']:
            fs.append(finding(tab_name(m, key), f"칸 없음: {', '.join(miss)} (머리글 {[h[:12] for h in tr['header']]})"))
        if tr['how'] != '첫 칸':
            notes.append(f"{tab_name(m, key)}: 머리글이 양식과 다름 — {tr['how']}으로 찾음")
        bad = [x for x, on in (('내용 행 없음', tr['content_rows'] < 1), (f"칸 없음({', '.join(miss)})", bool(miss))) if on]
        ev.append(ev_row(lab, {A: tab_name(m, key), B: '머리글 첫 칸' if tr['how'] == '첫 칸' else f"{tr['how']} (첫 칸 '{tr['header'][0][:20]}')",
                               C: f"내용 {tr['content_rows']}행" + (f" · 못 찾은 칸 {', '.join(miss)}" if miss else ' · 필요한 칸 모두')},
                         {A: tw}, ' · '.join(bad) or '있음', [C] if bad else []))
    return result('공통-17', m.kind, fs, 참고=notes,
                  근거=evidence((A, B, C), ev, '검토에 필요한 표마다 머리글 첫 칸(없으면 표 이름·절 제목)으로 찾고, 내용 행과 필요한 칸(비슷한 말)이 있는지 봄'))
