"""뷰어 화면 시험 — 헤드리스 Chrome 으로 뷰어 HTML 을 열고, 스크립트로 누르고 친 뒤 결과를 읽는다(Chrome 없으면 건너뜀).

ui_run(tmp_path, docs, script) — script 는 뷰어가 뜬 뒤 도는 async 함수 몸통. return 한 값이 JSON 으로 돌아온다.
쓸 수 있는 도우미: wait(ms), key('3'[, 요소]) — keydown 을 보냄(요소를 안 주면 지금 커서가 있는 요소).
선별 도우미: DEC(문서 키, 체크, fi) — 브라우저에 저장된 결정(없으면 {}), CUR() — 지금 연 지적 [체크, fi], TAG() — 지금 지적 줄의 꼬리표 글.
지적 열기는 파이썬 OPEN(탭, 체크, fi[, doc=문서 차례]) 가 JS 를 만든다.
"""
import html as H
import json
import re
import shutil
import subprocess

import pytest

from qmo import sample
from qmo.server import review
from qmo.viewer.render import build_html

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
pytestmark = pytest.mark.skipif(not CHROME, reason="Chrome 없음")

HELP = ("const wait=ms=>new Promise(r=>setTimeout(r,ms));"
        "const key=(k,el)=>(el||document.activeElement||document.body).dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}));"
        "const DEC=(dk,c,fi)=>{const d=DOCS.find(x=>QMO.sel.docKey(x)===dk),it=d&&QMO.sel.items(d).find(x=>x.check===c&&x.fi===fi);"
        "const s=JSON.parse(localStorage.getItem('qmo.sel.v1')||'{}'),r=(s.docs||{})[dk];return (it&&r&&r.decisions[it.key])||{}};"
        "const CUR=()=>curF?[GROUPS[curF[0]].checks[curF[1]].id,curF[2]]:null;"
        "const TAG=()=>{const s=document.querySelector('#chk .fd.on .sg');return s?s.textContent:''};")


def OPEN(tab, check, fi, doc=None):
    """그 탭을 열고 그 체크의 fi 번째 지적을 누르는 JS. doc = 문서 차례(DOCS) — 공통 탭처럼 묶음이 문서마다 있을 때"""
    d, c = "null" if doc is None else int(doc), json.dumps(check, ensure_ascii=False)
    return (f"setTab('{tab}');showTab('chk');{{const gi=GROUPS.findIndex(g=>({d}===null||g.i==={d})&&(g.checks||[]).some(r=>r.id==={c}));"
            f"const ci=GROUPS[gi].checks.findIndex(r=>r.id==={c});document.querySelector('#chk .fd[data-f=\"'+gi+':'+ci+':{int(fi)}\"]').click()}}")


def ui_run(tmp_path, docs, script, profile=None, before="", server=False):
    """뷰어를 열어 script 를 돌리고 그 return 값을 돌려준다.
    profile: Chrome 사용자 폴더(같은 폴더를 주면 브라우저 저장이 이어짐). before: 뷰어 코드보다 먼저 도는 JS.
    server: 서버가 내보낸 뷰어처럼(서버 요청은 before 에서 fetch 를 가짜로 바꿔 시험한다)"""
    page = build_html(docs, server=server)
    if before:
        page = page.replace("</head>", f"<script>{before}</script></head>", 1)
    run = ("<script>" + HELP + "setTimeout(async()=>{let r;try{r=await (async()=>{" + script + "})()}"
           "catch(e){r={error:String(e&&e.stack||e)}}"
           "const p=document.createElement('pre');p.id='__out';p.textContent=JSON.stringify(r===undefined?null:r);"
           "document.body.appendChild(p)},300)</script></body>")
    page = page.replace("</body>", run, 1)
    f = tmp_path / "viewer.html"
    f.write_text(page, encoding="utf-8")
    prof = profile or (tmp_path / "profile")
    r = subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox", f"--user-data-dir={prof}",
                        "--virtual-time-budget=8000", "--window-size=1500,900", "--dump-dom", f.as_uri()],
                       capture_output=True, text=True, timeout=120)
    m = re.search(r'<pre id="__out">(.*?)</pre>', r.stdout, re.S)
    assert m, "화면 결과를 못 읽음: " + r.stderr[-500:]
    out = json.loads(H.unescape(m.group(1)))
    assert not (isinstance(out, dict) and "error" in out and len(out) == 1), out["error"] if isinstance(out, dict) else out
    return out


@pytest.fixture(scope="module")
def docs(tmp_path_factory):
    """견본 쌍을 서버처럼 검토한 결과(문서 지도 + 체크)"""
    root = tmp_path_factory.mktemp("docs")
    sample.make_pair(root / "샘플")
    return review(root, [f"샘플/{sample.AN_NAME}", f"샘플/{sample.DS_NAME}"])["docs"]


def test_ui_boots_with_checks(tmp_path, docs):
    ids = ui_run(tmp_path, docs, "setTab('detail');showTab('chk');"
                                 "return Array.from(document.querySelectorAll('.ckh b')).map(b=>b.textContent)")
    assert "상세-04" in ids and "기본-01" not in ids


def test_css_loads_whole(tmp_path, docs):
    """화면 모양(ui/style.css)이 처음 규칙(:root 색 변수)부터 끝 규칙까지 다 먹는다 — 주석이 잘못 닫히면 첫 규칙이 통째로 빠진다"""
    r = ui_run(tmp_path, docs, "const cs=getComputedStyle(document.documentElement),b=getComputedStyle(document.querySelector('#open'));"
                               "return [cs.getPropertyValue('--line').trim(),b.borderTopStyle]")
    assert r[0] and r[1] == "solid"


# ---------------------------------------------------------------- 선별
DETAIL = "setTab('detail');showTab('chk');"
ST = ("const st=()=>({bar:(document.querySelector('#selbar')||{}).textContent||'',"
      "fd:Array.from(document.querySelectorAll('#chk .fd')).map(e=>[e.dataset.f,e.dataset.choice||'',e.classList.contains('on')])});")
BLOCK = "Object.defineProperty(window,'localStorage',{configurable:true,get(){throw new Error('막힘')}});"


def test_choose_with_keys(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + "document.querySelector('#chk .fd').click();key('3');return st()")
    assert r["fd"][0][1] == "검토사항X" and r["fd"][1][2]            # 고른 것에 X, 다음 안 고른 지적으로 넘어감
    assert "선별 1/" in r["bar"]


def test_no_reviewer_name(tmp_path, docs):
    """검토자 이름 칸은 없다 — 화면에도, 고른 기록에도, 브라우저 저장에도 이름이 없다"""
    r = ui_run(tmp_path, docs, DETAIL + "document.querySelector('#chk .fd').click();key('1');"
               "document.querySelector('#chk .fd').click();"
               "const s=JSON.parse(localStorage.getItem('qmo.sel.v1')),ds=Object.values(s.docs);"
               "return {who:!!document.querySelector('#selwho'),box:document.querySelector('#insp .selbox').textContent,"
               "by:ds.some(d=>Object.values(d.decisions).some(x=>'by' in x)),kept:localStorage.getItem('qmo.reviewer')}")
    assert r["who"] is False and r["by"] is False and r["kept"] is None
    assert "이름 없음" not in r["box"] and "되돌리기" in r["box"]


def test_self_fix_fields(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + """
      document.querySelector('#chk .fd').click();key('2');
      const s=st(),a=document.activeElement.className,[gi,ci,fi]=curF,x=selItemAt(gi,ci,fi);
      const hit=find(x.item.loc,DOCS[GROUPS[gi].i].blocks),txt=hit.c?hit.c.text:hit.b.text;
      const b=document.querySelector('.selfb'),msg=()=>document.querySelector('.selfrow .selfind').textContent;
      b.value='없는 글자';b.dispatchEvent(new Event('input',{bubbles:true}));const miss=msg();
      b.value=txt;b.dispatchEvent(new Event('input',{bubbles:true}));const found=msg();
      return {s,a,miss,found,saved:SEL.docs[x.dk].decisions[x.item.key].fixes[0].before===txt}""")
    assert r["s"]["fd"][0][1] == "자체수정" and r["s"]["fd"][0][2]   # 자체수정은 넘어가지 않음
    assert "selfb" in r["a"] and "원문에 없음" in r["miss"] and "원문에서 찾음" in r["found"] and r["saved"]


def test_bulk_rest_and_clear(tmp_path, docs):
    r = ui_run(tmp_path, docs, DETAIL + """
      let ok=false,asked=0;window.confirm=()=>{asked++;return ok};
      const ck=document.querySelector('#chk .ck[data-ck] .selrest').dataset.ck,c=()=>document.querySelector(`.ck[data-ck="${ck}"] .selc`).textContent;
      document.querySelector('#chk .fd').click();key('1');
      document.querySelector(`.selrest[data-ck="${ck}"][data-v="검토사항X"]`).click();const a=c();
      const one=document.querySelector('#chk .fd').dataset.choice,sel=!!document.querySelector('#chk select.selrest');
      const clr=document.querySelector(`.selclr[data-ck="${ck}"]`);clr.click();const kept=c();
      ok=true;clr.click();return {a,one,sel,kept,asked,b:c()}""")
    n = int(r["a"].split("/")[1].split()[0])
    assert r["a"] == f"고름 {n}/{n} ✓ · O 1 · 자체 0 · 포함 0 · X {n - 1}" and r["one"] == "검토사항O"   # 나머지만 채움 — 먼저 고른 O 는 그대로
    assert not r["sel"]                                       # 일괄 채움은 단추로만(목록 상자는 화살표로 값이 바뀔 수 있어서)
    assert r["kept"] == r["a"] and r["asked"] == 2            # 비우기는 먼저 묻고, 아니라면 그대로
    assert r["b"] == f"고름 0/{n} · O 0 · 자체 0 · 포함 0 · X 0"


def test_choices_survive_reload(tmp_path, docs):
    prof = tmp_path / "p"
    ui_run(tmp_path, docs, ST + DETAIL + "document.querySelector('#chk .fd').click();key('1');await wait(300);return st()", profile=prof)
    again = ui_run(tmp_path, docs, ST + DETAIL + "return st()", profile=prof)
    other = ui_run(tmp_path, docs, ST + DETAIL + "return st()", profile=tmp_path / "q")
    assert again["fd"][0][1] == "검토사항O" and other["fd"][0][1] == ""


def test_only_open_toggle(tmp_path, docs):
    r = ui_run(tmp_path, docs, DETAIL + """
      const f=document.querySelectorAll('#chk .fd');f[0].click();key('1');
      const o=document.querySelector('#selopen');o.click();return [f[0].offsetParent===null,f[1].offsetParent===null]""")
    assert r == [True, False]


def many_findings(docs):
    d = json.loads(json.dumps(docs))
    c = next(r for r in d[1]["checks"] if r["id"] == "상세-04")
    c["findings"] = [dict(c["findings"][0], message=f"{c['findings'][0]['message']} {i}") for i in range(60)]
    return d


def test_choose_keeps_list_scroll(tmp_path, docs):
    r = ui_run(tmp_path, many_findings(docs), DETAIL + """
      const nav=document.querySelector('nav');nav.scrollTop=700;await wait(50);
      const top=nav.getBoundingClientRect().top;
      const f=Array.from(document.querySelectorAll('#chk .fd')).find(e=>e.getBoundingClientRect().top>top+150);
      f.click();const before=nav.scrollTop;key('3');await wait(50);
      const on=document.querySelector('#chk .fd.on').getBoundingClientRect(),n=nav.getBoundingClientRect();
      return {before,after:nav.scrollTop,visible:on.top>=n.top&&on.bottom<=n.bottom,
              chosen:f.dataset.choice,moved:document.querySelector('#chk .fd.on')!==f}""")
    assert r["chosen"] == "검토사항X" and r["moved"]                # 고르고 다음으로 넘어갔는데
    assert r["before"] > 300 and abs(r["after"] - r["before"]) < 150 and r["visible"]   # 목록은 튀지 않고 다음 지적이 보임


def test_keys_ignored_in_inputs(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + """
      document.querySelector('#chk .fd').click();key('2');key('1',document.querySelector('.selfb'));
      const q=document.querySelector('#q');q.focus();key('3',q);return st().fd[0][1]""")
    assert r == "자체수정"


def test_storage_blocked_still_works(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + "document.querySelector('#chk .fd').click();key('3');return st()", before=BLOCK)
    assert r["fd"][0][1] == "검토사항X" and "자동 저장이 안 됩니다" in r["bar"]


def test_rereview_keeps_choices(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + """
      document.querySelector('#chk .fd').click();key('1');
      refreshDocs();setTab('detail');showTab('chk');const a=st();refreshChecks();return [a,st()]""")
    for s in r:
        assert s["fd"][0][1] == "검토사항O" and "선별 1/" in s["bar"]


def test_pair_tab_opens_panel(tmp_path, docs):
    r = ui_run(tmp_path, docs, """setTab('common');showTab('chk');const a=document.body.classList.contains('insp');
      document.querySelector('#chk .fd').click();
      return [a,document.body.classList.contains('insp'),document.querySelector('#ins').getAttribute('aria-pressed'),
              !!document.querySelector('#insp .selbox button[data-pick]')]""")
    assert r == [False, True, "true", True]


# ---------------------------------------------------------------- 선별 파일
CATCH = ("let __blob=null,__name='';URL.createObjectURL=b=>{__blob=b;return 'blob:x'};URL.revokeObjectURL=()=>{};"
         "HTMLAnchorElement.prototype.click=function(){__name=this.download};")
# 지금 상세 탭의 지적 i 번째 → {dk, key}
AT = "const at=i=>{const f=document.querySelectorAll('#chk .fd')[i].dataset.f.split(':').map(Number),x=selItemAt(f[0],f[1],f[2]);return {dk:x.dk,key:x.key}};"
# 파일 칸으로 선별 파일을 넣고, 파일 읽기(FileReader)가 끝나 selImport 가 돌 때까지 기다린다 — 가상 시간에서는 읽기가 늦게 끝날 수 있다
LOAD = ("let __imp=0;{const f=selImport;selImport=t=>{f(t);__imp++}}"
        "const load=async o=>{const n=__imp,dt=new DataTransfer();dt.items.add(new File([JSON.stringify(o)],'선별.json'));"
        "const i=document.querySelector('#selfile');i.files=dt.files;i.dispatchEvent(new Event('change',{bubbles:true}));"
        "for(let k=0;k<200&&__imp===n;k++)await wait(20);if(__imp===n)throw new Error('선별 파일을 못 읽음')};")
D = "const dec=(choice,x)=>Object.assign({choice,note:'',before:'',after:'',check:'상세-04',title:'t',message:'m',by:'영희',at:'2026-11-20T00:00:00Z'},x||{});"


def test_download_file_shape(tmp_path, docs):
    r = ui_run(tmp_path, docs, CATCH + AT + DETAIL + """
      document.querySelector('#chk .fd').click();key('1');document.querySelector('#seldl').click();await wait(50);
      return {name:__name,file:JSON.parse(await __blob.text()),k:at(0)}""")
    f, k = r["file"], r["k"]
    assert re.fullmatch(r"선별_XYZ-AN-001_XYZ-DS-001_\d{8}\.json", r["name"]), r["name"]
    assert f["qmo_selection"] == 2 and sorted(f["docs"]) == ["XYZ-DS-001"]      # 결정이 있는 문서만
    assert f["docs"]["XYZ-DS-001"]["decisions"][k["key"]]["choice"] == "검토사항O"


def test_import_merges_and_conflicts(tmp_path, docs):
    r = ui_run(tmp_path, docs, AT + LOAD + D + DETAIL + """
      const fd=document.querySelectorAll('#chk .fd');fd[0].click();key('1');fd[1].click();key('2');
      document.querySelector('.selfa').value='가';document.querySelector('.selfa').dispatchEvent(new Event('input',{bubbles:true}));
      const a=at(0),b=at(1),c=at(2);
      await load({qmo_selection:1,docs:{[a.dk]:{name:'n',decisions:{[a.key]:dec('검토사항X'),[b.key]:dec('자체수정',{after:'나'}),[c.key]:dec('검토사항X')}}}});
      const s1=document.querySelector('#selmore').textContent,open=!document.querySelector('#selm').hidden;
      document.querySelector('[data-resolve="0:theirs"]').click();
      return {s1,open,s2:document.querySelector('#selmore').textContent,
              ch:[a,b,c].map(x=>SEL.docs[x.dk].decisions[x.key].choice),after:QMO.sel.fixesOf(SEL.docs[b.dk].decisions[b.key])[0].after}""")
    assert "엇갈림 2개" in r["s1"] and r["open"]                 # 불러오면 엇갈림 창이 바로 뜸
    assert "엇갈림 1개" in r["s2"]
    assert r["ch"] == ["검토사항X", "자체수정", "검토사항X"] and r["after"] == "가"   # 고른 쪽 · 아직 안 고른 엇갈림은 내 것 · 새 결정은 들어옴


def test_import_other_docs_notice(tmp_path, docs):
    r = ui_run(tmp_path, docs, AT + LOAD + D + DETAIL + """
      let asked=0;window.confirm=()=>{asked++;return false};
      await load({qmo_selection:1,docs:{'ZZZ-DS-999':{name:'z',decisions:{k:dec('검토사항O')}}}});
      const kept=!!SEL.docs['ZZZ-DS-999'];
      const a=at(0);
      await load({qmo_selection:1,docs:{'ZZZ-DS-999':{name:'z',decisions:{k:dec('검토사항O')}},[a.dk]:{name:'n',decisions:{[a.key]:dec('검토사항O')}}}});
      return {asked,kept,note:document.querySelector('#note').textContent,now:!!SEL.docs['ZZZ-DS-999']}""")
    assert r["asked"] == 1 and not r["kept"]                     # 지금 문서가 하나도 없는 파일은 먼저 묻고, 아니라면 안 합침
    assert "ZZZ-DS-999" in r["note"] and r["now"]                 # 섞여 있으면 저장해 두고 알림


def test_gone_list(tmp_path, docs):
    r = ui_run(tmp_path, docs, AT + LOAD + D + DETAIL + """
      const a=at(0);
      await load({qmo_selection:1,docs:{[a.dk]:{name:'n',decisions:{'상세-04|없어진 제목|m':dec('검토사항O',{title:'없어진 제목'}),
                                                                   '공통-14|1 개요|가→나':dec('자체수정',{check:'공통-14'})}}}});
      const more=document.querySelector('#selmore').textContent,tip=document.querySelector('#selmore span').title;
      document.querySelector('[data-selgone]').click();
      return {more,tip,modal:document.querySelector('#selmm').textContent}""")
    assert "사라진 지적 1개" in r["more"] and "결과가 없는 체크의 결정 1개" in r["more"]
    # 결과가 없는 까닭은 셋 — 다시 붙는 길(공통-14 돌리기 · 짝 열기)과 붙지 않는 것(0개 · 표 없음으로 미수행)을 함께 알린다(12-14)
    assert "공통-14" in r["tip"] and "짝 기본설계서" in r["tip"] and "견줄 대상이 0개" in r["tip"]
    assert "없어진 제목" in r["modal"]



# ---------------------------------------------------------------- 최종 검토에서 나온 것 + 고칠 자리 고르기
def test_other_tab_writes_survive(tmp_path, docs):
    """다른 탭이 저장한 결정을 이 탭이 고를 때 덮어쓰지 않고, 다른 탭이 저장하면 이 탭 화면도 바뀐다"""
    r = ui_run(tmp_path, docs, AT + DETAIL + """
      const a=at(0),b=at(1),c=at(2),K='qmo.sel.v1';
      const put=(k,ch)=>{const s=JSON.parse(localStorage.getItem(K)||'{"docs":{}}');
        (s.docs[a.dk]=s.docs[a.dk]||{name:'n',decisions:{}}).decisions[k]={choice:ch,note:'',before:'',after:'',check:'상세-04',title:'t',message:'m',by:'딴 탭',at:''};
        localStorage.setItem(K,JSON.stringify(s))};
      put(b.key,'검토사항O');
      document.querySelector('#chk .fd').click();key('3');
      const saved=JSON.parse(localStorage.getItem(K)).docs[a.dk].decisions;
      put(c.key,'검토사항X');window.dispatchEvent(new StorageEvent('storage',{key:K}));
      return {saved:[saved[a.key]&&saved[a.key].choice,saved[b.key]&&saved[b.key].choice],
              shown:document.querySelectorAll('#chk .fd')[2].dataset.choice||''}""")
    assert r["saved"] == ["검토사항X", "검토사항O"] and r["shown"] == "검토사항X"


def test_conflicts_survive_reload_and_mine_keeps_now(tmp_path, docs):
    prof = tmp_path / "p"
    ui_run(tmp_path, docs, AT + LOAD + D + DETAIL + """
      const fd=document.querySelectorAll('#chk .fd');fd[0].click();key('1');const a=at(0);
      await load({qmo_selection:1,docs:{[a.dk]:{name:'n',decisions:{[a.key]:dec('검토사항X')}}}});
      document.querySelector('#selmx').click();fd[0].click();key('2');await wait(300);return 1""", profile=prof)
    r = ui_run(tmp_path, docs, AT + DETAIL + """
      const s1=document.querySelector('#selmore').textContent;document.querySelector('[data-selconf]').click();
      const mine=document.querySelector('[data-resolve="0:mine"]').textContent;document.querySelector('[data-resolve="0:mine"]').click();
      const a=at(0);return {s1,mine,ch:SEL.docs[a.dk].decisions[a.key].choice,s2:document.querySelector('#selmore').textContent}""", profile=prof)
    assert "엇갈림 1개" in r["s1"] and "자체수정" in r["mine"]      # 다시 열어도 엇갈림이 남고, '내 것'은 지금 값
    assert r["ch"] == "자체수정" and "엇갈림" not in r["s2"]


def test_keys_work_after_controls(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + """
      const fd=document.querySelectorAll('#chk .fd');fd[0].click();
      const o=document.querySelector('#selopen');o.click();key('3',o);const a=st().fd[0][1];
      const b=document.querySelector('#chk .selrest');b.click();const on=curF.join(':');key('ArrowDown',b);
      return {a,moved:curF.join(':')!==on}""")
    assert r["a"] == "검토사항X" and r["moved"]


def test_keys_not_taken_while_reading_document(tmp_path, docs):
    r = ui_run(tmp_path, docs, ST + DETAIL + """
      document.querySelector('#chk .fd').click();const on=curF.join(':');
      document.querySelector('#main .blk').click();key('ArrowDown');key('3');
      return {same:curF&&curF.join(':')===on,choice:st().fd[0][1],box:!!document.querySelector('#insp .selbox')}""")
    assert r == {"same": True, "choice": "", "box": False}


def test_bar_shown_in_tab_without_findings(tmp_path, docs):
    r = ui_run(tmp_path, docs, "setTab('basic');showTab('chk');const b=document.querySelector('#selbar');"
                               "return [!!b,!!document.querySelector('#seldl'),b?b.textContent:'']")
    assert r[0] and r[1] and "선별 0/0" in r[2]


def two_places(docs):
    d = json.loads(json.dumps(docs))
    hs = [b for b in d[1]["blocks"] if b["type"] == "heading"]
    c = next(r for r in d[1]["checks"] if r["id"] == "상세-04")
    c["findings"][0]["places"] = [{"where": "목록", "loc": hs[0]["loc"], "text": hs[0]["text"], "bad": True},
                                  {"where": "본문", "loc": hs[1]["loc"], "text": hs[1]["text"], "bad": True}]
    return d, hs[0], hs[1]


def test_fix_places_add_remove(tmp_path, docs):
    d, h0, h1 = two_places(docs)
    r = ui_run(tmp_path, d, AT + DETAIL + f"""
      document.querySelector('#chk .fd').click();key('2');
      const rows=()=>Array.from(document.querySelectorAll('#insp .selfrow')),on=()=>rows().map(x=>x.querySelector('.selfx').checked);
      const first=on(),a=at(0),fx=()=>SEL.docs[a.dk].decisions[a.key].fixes;
      const c=rows()[1].querySelector('.selfx');c.checked=true;c.dispatchEvent(new Event('change',{{bubbles:true}}));
      const two=fx().map(f=>f.loc),flash=E(0,{json.dumps(h1["loc"])}).classList.contains('flash');
      const b=document.querySelectorAll('#insp .selfb')[1];b.value={json.dumps(h1["text"])};b.dispatchEvent(new Event('input',{{bubbles:true}}));
      const find=rows()[1].querySelector('.selfind').textContent,label=rows()[1].textContent;
      const c0=rows()[0].querySelector('.selfx');c0.checked=false;c0.dispatchEvent(new Event('change',{{bubbles:true}}));
      return {{first,two,flash,find,label,left:fx().map(f=>[f.loc,f.before])}}""")
    assert r["first"] == [True, False] and r["two"] == [h0["loc"], h1["loc"]] and r["flash"]
    assert "원문에서 찾음" in r["find"] and "본문" in r["label"] and r["left"] == [[h1["loc"], h1["text"]]]


def aligned(docs, tie=False):
    """상세-04 첫 지적을 이름 지적처럼 — 제목 세 곳(견본의 진짜 자리·글), 맞출 글(align) 붙임. tie 면 두 곳이 1:1"""
    d = json.loads(json.dumps(docs))
    hs = [b for b in d[1]["blocks"] if b["type"] == "heading"][:3]
    f = next(r for r in d[1]["checks"] if r["id"] == "상세-04")["findings"][0]
    use = hs[:2] if tie else hs
    f["places"] = [{"where": w, "loc": h["loc"], "text": h["text"], "bad": tie or k < 2} for k, (w, h) in enumerate(zip(["목록", "본문", "부록 A"], use))]
    f["align"] = {"ref": None if tie else hs[2]["text"], "options": [h["text"] for h in use],
                  "places": [{"loc": h["loc"], "doc": None, "text": h["text"]} for h in use]}
    return d, hs


def test_align_prefill_rows(tmp_path, docs):
    d, hs = aligned(docs)
    r = ui_run(tmp_path, d, AT + DETAIL + """
      document.querySelector('#chk .fd').click();key('2');const a=at(0);
      return {fx:SEL.docs[a.dk].decisions[a.key].fixes.map(f=>[f.before,f.after]),ref:document.querySelector('#insp .selref').textContent,
              finds:Array.from(document.querySelectorAll('#insp .selfrow .selfind')).map(x=>x.textContent).filter(Boolean),
              vals:Array.from(document.querySelectorAll('#insp .selfa')).map(x=>x.value)}""")
    assert r["fx"] == [[hs[0]["text"], hs[2]["text"]], [hs[1]["text"], hs[2]["text"]]]
    assert hs[2]["text"] in r["ref"] and len(r["finds"]) == 2 and all("원문에서 찾음" in x for x in r["finds"])
    assert r["vals"] == [hs[2]["text"]] * 2


def test_align_buttons_for_tie(tmp_path, docs):
    d, hs = aligned(docs, tie=True)
    r = ui_run(tmp_path, d, AT + DETAIL + """
      document.querySelector('#chk .fd').click();key('2');const a=at(0),fx=()=>SEL.docs[a.dk].decisions[a.key].fixes.map(f=>[f.loc,f.before,f.after]);
      const bs=()=>Array.from(document.querySelectorAll('#insp .selalign')),n=bs().length,empty=fx();
      bs()[0].click();const one=fx(),on0=bs()[0].classList.contains('on');
      bs()[1].click();return {n,empty,one,on0,two:fx(),on1:bs()[1].classList.contains('on')}""")
    h0, h1 = hs[0], hs[1]
    assert r["n"] == 2 and r["empty"] == [] and r["on0"] and r["on1"]
    assert r["one"] == [[h1["loc"], h1["text"], h0["text"]]] and r["two"] == [[h0["loc"], h0["text"], h1["text"]]]


def test_fixes_survive_reload(tmp_path, docs):
    d, hs = aligned(docs)
    prof = tmp_path / "p"
    ui_run(tmp_path, d, DETAIL + """
      document.querySelector('#chk .fd').click();key('2');const x=document.querySelector('#insp .selfa');
      x.value='고친 뒤';x.dispatchEvent(new Event('input',{bubbles:true}));await wait(200);return 1""", profile=prof)
    r = ui_run(tmp_path, d, DETAIL + """document.querySelector('#chk .fd').click();
      return Array.from(document.querySelectorAll('#insp .selfa')).map(x=>x.value)""", profile=prof)
    assert r == ["고친 뒤", hs[2]["text"]]


def test_legacy_decision_shows_as_one_row(tmp_path, docs):
    """예전 꼴(수정 전·후 한 벌) 결정이 브라우저에 남아 있어도 한 줄로 보인다"""
    f = next(r for r in docs[1]["checks"] if r["id"] == "상세-04")["findings"][0]
    key = f"상세-04|{f['title']}|{f['message']}"
    old = {"docs": {"XYZ-DS-001": {"name": docs[1]["name"], "decisions": {key: {
        "choice": "자체수정", "note": "", "before": "TBD", "after": "RQ-FR-RS-BK-001", "loc": f["places"][0]["loc"],
        "check": "상세-04", "title": f["title"], "message": f["message"], "at": "2026-11-20T00:00:00Z"}}}}, "conflicts": []}
    r = ui_run(tmp_path, docs, DETAIL + """document.querySelector('#chk .fd').click();
      return {rows:document.querySelectorAll('#insp .selfrow .selfx:checked').length,
              b:document.querySelector('#insp .selfb').value,a:document.querySelector('#insp .selfa').value,
              find:document.querySelector('#insp .selfrow .selfind').textContent}""",
               before="localStorage.setItem('qmo.sel.v1'," + json.dumps(json.dumps(old, ensure_ascii=False), ensure_ascii=False) + ")")
    assert r["rows"] == 1 and r["b"] == "TBD" and r["a"] == "RQ-FR-RS-BK-001" and "원문에서 찾음" in r["find"]


# ---------------------------------------------------------------- 겹친 지적 묶기 — '포함'
# 견본 쌍: 상세-04·05·06·추적-03 의 0번이 강한 후보(대표 공통-06), 상세-04 1번은 후보 없음. 상세설계서 문서 키 XYZ-DS-001
def test_into_button_and_key(tmp_path, docs):
    """강한 후보: 단추 글에 대표가 보이고, 4 를 누르면 '포함 → 공통-06' 으로 저장되고 현황 줄에 센다"""
    r = ui_run(tmp_path, docs, OPEN("detail", "상세-04", 0) + "const b=document.querySelector('#insp [data-pick=\"포함\"]').textContent;"
               "const why=document.querySelector('#insp .selwhy').textContent;key('4');await wait(50);"
               "return {b,why,dec:DEC('XYZ-DS-001','상세-04',0),bar:document.querySelector('#selcnt').textContent,more:document.querySelector('#selmore').textContent}")
    assert "공통-06" in r["b"] and "1곳 모두" in r["why"]
    assert r["dec"]["choice"] == "포함" and r["dec"]["into"] == {"doc": "XYZ-DS-001", "check": "공통-06"}
    assert "포함 1" in r["bar"] and "대표 없는 포함 1개" in r["more"]


def test_loose_follows_head_choice(tmp_path, docs):
    """대표(공통-06)를 검토사항O 로 고르면 알림이 사라지고, X 로 바꾸면 다시 뜬다"""
    r = ui_run(tmp_path, docs, OPEN("detail", "상세-04", 0) + "key('4');await wait(50);" + OPEN("common", "공통-06", 1, doc=1) +
               "key('1');await wait(50);const a=document.querySelector('#selmore').textContent;" + OPEN("common", "공통-06", 1, doc=1) +
               "key('3');await wait(50);return [a,document.querySelector('#selmore').textContent]")
    assert "대표 없는 포함" not in r[0] and "대표 없는 포함 1개" in r[1]


def test_owner_card_fills_strong_candidates(tmp_path, docs):
    """공통-06 카드의 단추 — 강한 후보 넷 가운데 안 고른 것만 포함으로"""
    r = ui_run(tmp_path, docs, OPEN("detail", "상세-05", 0) + "key('3');await wait(50);setTab('common');showTab('chk');await wait(50);"
               "const b=document.querySelector('button.selinto');const t=b.textContent;b.click();await wait(50);"
               "return {t,d:['상세-04','상세-05','상세-06','추적-03'].map(c=>DEC('XYZ-DS-001',c,0).choice)}")
    assert "3개" in r["t"] and r["d"] == ["포함", "검토사항X", "포함", "포함"]


def test_near_list_jumps(tmp_path, docs):
    r = ui_run(tmp_path, docs, OPEN("common", "공통-06", 1, doc=1) + "const a=Array.from(document.querySelectorAll('#insp .selnear a'));"
               "const n=a.map(x=>x.textContent);a[0].click();await wait(80);return {n,cur:CUR()}")
    assert len(r["n"]) == 4 and "상세-04" in r["n"][0] and "1/1곳" in r["n"][0] and r["cur"] == ["상세-04", 0]


# 같은 자리 줄의 [여기에 포함](사용자 결정 11-24 — 대표 고르는 칸을 없앰). 견본: 상세-04 0번의 같은 자리 줄은 상세-05·상세-06·추적-03 의 0번, 공통-06 1번
HERE = "const here=v=>document.querySelector('#insp .selnear button.selhere[data-here=\"XYZ-DS-001|'+v+'\"]');"


def test_fold_here_button(tmp_path, docs):
    """같은 자리 줄의 [여기에 포함] — 그 체크로 '포함'이 저장되고 다음 안 고른 지적으로 넘어간다"""
    r = ui_run(tmp_path, docs, HERE + OPEN("detail", "상세-04", 0) +
               "const rows=document.querySelectorAll('#insp .selnear a[data-near]').length,n=document.querySelectorAll('#insp .selnear button.selhere').length;"
               "const b=here('상세-05|0'),t=b?[b.textContent,b.title]:null;"
               "const ix=selIx(),x=ix.list[QMO.sel.nextOpen(ix.list,ix.list.indexOf(selCur()),e=>selRecOf(e.dk))],next=[GROUPS[x.gi].checks[x.ci].id,x.fi];"
               "if(b)b.click();await wait(50);return {rows,n,t,next,dec:DEC('XYZ-DS-001','상세-04',0),cur:CUR()}")
    assert r["rows"] == 4 and r["n"] == 4                                              # 줄마다 단추 하나
    assert r["t"] == ["여기에 포함", "이 지적을 그 체크에 묶어요 — 의견서에는 그쪽 행만 나가요"]
    assert r["dec"]["choice"] == "포함" and r["dec"]["into"] == {"doc": "XYZ-DS-001", "check": "상세-05"}
    assert r["cur"] == r["next"] and r["cur"] != ["상세-05", 0]       # 다음 안 고른 지적으로 — 그 줄의 링크(상세-05 0번으로 가기)는 따라 눌리지 않음


def test_fold_here_changes_representative_and_keeps_memo(tmp_path, docs):
    """이미 '포함'인 지적: 지금 대표 줄은 '여기에 포함됨', 다른 줄의 단추를 누르면 대표가 바뀌고 메모는 남는다"""
    r = ui_run(tmp_path, docs, HERE + OPEN("detail", "상세-04", 0) + "key('4');await wait(50);" + OPEN("detail", "상세-04", 0) +
               "const m=document.querySelector('#insp #selnote');m.value='같은 문제';m.dispatchEvent(new Event('input',{bubbles:true}));"
               "const rows=Array.from(document.querySelectorAll('#insp .selnear a[data-near]')).map(a=>{const p=a.parentElement;"
               "return [a.dataset.near,(p.querySelector('.selherenow')||{}).textContent||'',!!p.querySelector('button.selhere')]});"
               "const b=here('추적-03|0');if(b)b.click();await wait(50);return {rows,dec:DEC('XYZ-DS-001','상세-04',0)}")
    assert sorted(r["rows"]) == [["XYZ-DS-001|공통-06|1", "여기에 포함됨", False], ["XYZ-DS-001|상세-05|0", "", True],
                                 ["XYZ-DS-001|상세-06|0", "", True], ["XYZ-DS-001|추적-03|0", "", True]]
    assert r["dec"]["choice"] == "포함" and r["dec"]["into"] == {"doc": "XYZ-DS-001", "check": "추적-03"}
    assert r["dec"]["note"] == "같은 문제"                                              # 대표만 바뀌고 메모는 남는다


def test_no_chooser_and_key4_without_candidate(tmp_path, docs):
    """대표 고르는 칸은 없다. 강한 후보가 없는 지적에서 4 는 아무것도 저장하지 않고 알림만"""
    r = ui_run(tmp_path, docs, OPEN("detail", "상세-04", 1) + "key('4');await wait(50);"
               "const a={box:!!document.querySelector('#selinto'),ok:!!document.querySelector('#selintook'),"
               "four:!!document.querySelector('#insp [data-pick=\"포함\"]'),dec:DEC('XYZ-DS-001','상세-04',1),cur:CUR(),"
               "note:document.querySelector('#note').textContent};"
               + OPEN("common", "공통-06", 1, doc=1) + "key('4');await wait(50);"
               "const b={dec:DEC('XYZ-DS-001','공통-06',1),cur:CUR(),note:document.querySelector('#note').textContent};"
               + OPEN("detail", "상세-04", 0) + "key('4');await wait(50);" + OPEN("detail", "상세-04", 0) +
               "return {a,b,box:!!document.querySelector('#selinto'),sel:document.querySelectorAll('#insp select').length}")
    assert r["a"] == {"box": False, "ok": False, "four": False, "dec": {}, "cur": ["상세-04", 1],
                      "note": "이 지적과 같은 자리를 가리키는 다른 지적이 없어요"}
    assert r["b"] == {"dec": {}, "cur": ["공통-06", 1], "note": "같은 자리의 다른 지적에서 [여기에 포함]을 누르세요"}   # 같은 자리 줄이 있으면 그 단추로
    assert not r["box"] and r["sel"] == 0                                               # 이미 포함인 지적에도 고르는 칸이 없다


def test_old_manual_into_still_loads(tmp_path, docs):
    """예전에 손으로 묶어 저장된 '포함'(대표가 같은 자리 체크가 아님 — 공통-10)도 읽히고 세이고 보인다: → 대표 줄, 체크 단위 '대표 없음', 메모, 되돌리기.
    4 는 그 대표를 둔 채 다음으로"""
    from qmo.selkey import items
    f = next(r for r in docs[1]["checks"] if r["id"] == "상세-04")["findings"][1]
    key = next(x["key"] for x in items(docs[1]["checks"]) if x["check"] == "상세-04" and x["fi"] == 1)
    old = {"docs": {"XYZ-DS-001": {"name": docs[1]["name"], "decisions": {key: {
        "choice": "포함", "into": {"doc": "XYZ-DS-001", "check": "공통-10"}, "note": "손으로 묶음", "loc": f["places"][0]["loc"],
        "check": "상세-04", "title": f["title"], "message": f["message"], "at": "2026-11-24T00:00:00Z"}}}}, "conflicts": []}
    r = ui_run(tmp_path, docs, OPEN("detail", "상세-04", 1) +
               "const q=s=>(document.querySelector('#insp '+s)||{}).textContent||'',b=document.querySelector('#insp [data-pick=\"포함\"]');"
               "const a={four:b?[b.textContent,b.getAttribute('aria-pressed')]:null,to:q('.selto'),lo:q('.selloose'),"
               "note:document.querySelector('#insp #selnote').value,back:!!document.querySelector('#insp a[data-pick=\"\"]'),"
               "near:!!document.querySelector('#insp .selnear'),tag:TAG(),bar:document.querySelector('#selcnt').textContent,"
               "more:document.querySelector('#selmore').textContent};"
               "key('4');await wait(50);return {a,dec:DEC('XYZ-DS-001','상세-04',1),cur:CUR()}",
               before="localStorage.setItem('qmo.sel.v1'," + json.dumps(json.dumps(old, ensure_ascii=False), ensure_ascii=False) + ")")
    a = r["a"]
    assert a["four"][0].startswith("포함 → 공통-10") and a["four"][1] == "true" and a["to"].startswith("→ 공통-10")
    assert a["lo"] == "대표 없음 — 공통-10 에 검토사항O·자체수정으로 고른 지적이 아직 없어요"      # 같은 자리가 없는 대표 — 체크 단위로 본다
    assert a["note"] == "손으로 묶음" and a["back"] and not a["near"] and a["tag"] == "포함→공통-10"
    assert "포함 1" in a["bar"] and "대표 없는 포함 1개" in a["more"]
    assert r["dec"]["into"] == {"doc": "XYZ-DS-001", "check": "공통-10"} and r["dec"]["note"] == "손으로 묶음"
    assert r["cur"] != ["상세-04", 1]


# 최종 검토의 재현: 상세-04 #0(4.2 칸) → 포함(공통-06), 공통-06 #0(4.1 — 다른 칸) → 검토사항O, 공통-06 #1(4.2 — 같은 칸) → 검토사항X
SAME_X = (OPEN("detail", "상세-04", 0) + "key('4');await wait(50);" + OPEN("common", "공통-06", 0, doc=1) + "key('1');await wait(50);"
          + OPEN("common", "공통-06", 1, doc=1) + "key('3');await wait(50);")


def test_loose_judged_at_same_place(tmp_path, docs):
    """같은 자리를 가리킨 대표 지적이 검토사항X 면 대표 체크의 다른 지적이 검토사항O 여도 대표 없음 — 그 자리의 대표 지적을 O 로 고르면 사라진다"""
    r = ui_run(tmp_path, docs, SAME_X + "const a=document.querySelector('#selmore').textContent;"
               + OPEN("detail", "상세-04", 0) + "const lo=(document.querySelector('#insp .selloose')||{}).textContent||'';"
               + OPEN("common", "공통-06", 1, doc=1) + "key('1');await wait(50);"
               + "return {a,lo,b:document.querySelector('#selmore').textContent}")
    assert "대표 없는 포함 1개" in r["a"]
    assert r["lo"] == "대표 없음 — 같은 자리를 가리킨 공통-06 지적 가운데 검토사항O·자체수정으로 고른 것이 없어요"
    assert "대표 없는 포함" not in r["b"]


# ---------------------------------------------------------------- 의견서
# 가짜 서버 — window.__ans[주소 앞부분] = 답({status, body} 또는 그것을 돌려주는 함수(주소, 요청)). 받은 요청은 window.__req
STUB = ("window.__req=[];window.__ans={};"
        "window.fetch=async(u,o)=>{u=String(u);window.__req.push({u,body:o&&o.body});"
        "const k=Object.keys(window.__ans).sort((a,b)=>b.length-a.length).find(x=>u.indexOf(x)===0);"
        "if(!k)return new Response('{}',{status:404});let a=window.__ans[k];if(typeof a==='function')a=a(u,o);"
        "return new Response(a.raw!==undefined?a.raw:JSON.stringify(a.body),{status:a.status||200,"
        "headers:{'Content-Type':a.type||'application/json'}})};")
OPN_OPEN = "document.querySelector('#opnopen').click();await wait(300);"
ROWS = ("const rows=()=>Array.from(document.querySelectorAll('#opn .opnrow')).map(r=>({key:r.dataset.row,"
        "text:r.querySelector('textarea').value,meta:r.textContent}));")
TYPE = ("const type=(key,v)=>{const t=document.querySelector(`#opn textarea[data-row=\"${key}\"]`);t.value=v;"
        "t.dispatchEvent(new Event('input',{bubbles:true}))};")


def opn_answer(docs, picks, org="검토기관A"):
    """브라우저가 보낼 선별(picks: [(문서 차례, 체크, 지적 차례, 고름)])로 서버가 줄 틀 초안 — rows.build 를 그대로 쓴다"""
    from qmo.agent.docview import DocView
    from qmo.opinion.rows import build, load_sentences
    meta = [{"path": d["path"], "file": d["map"]["file"]["name"], "docno": d["map"]["file"]["docno"],
             "title": d["map"]["file"]["title"], "kind": d["map"]["kind"], "name": d["name"]} for d in docs]
    items = []
    for i, cid, fi, choice in picks:
        r = next(x for x in docs[i]["checks"] if x["id"] == cid)
        f = r["findings"][fi]
        items.append({"key": f"{meta[i]['docno']}#{cid}|{f['title']}|{f['message']}", "doc": i, "check": cid,
                      "check_name": r["name"], "choice": choice, "note": "", "before": "", "after": "", "loc": None,
                      "loc_doc": None, "title": f["title"], "message": f["message"], "places": f["places"]})
    secs = build(meta, items, [DocView(d["blocks"], d["map"]) for d in docs], "안내", load_sentences())
    return {"org": org, "sections": secs}, [x["key"] for x in items]


def ans(obj):
    return "window.__ans['api/opinion']={body:" + json.dumps(obj, ensure_ascii=False) + "};"


def test_opinion_warns_loose(tmp_path, docs):
    """대표 없는 포함은 의견서 화면에 알리고, 요청의 items 에도 folds 에도 없다('넣지 않음' 줄에 포함으로 센다)"""
    a, _ = opn_answer(docs, [])
    r = ui_run(tmp_path, docs, STUB + ans(a) + DETAIL + OPEN("detail", "상세-04", 0) + "key('4');await wait(50);" + OPN_OPEN
               + "const q=JSON.parse(window.__req.find(x=>x.u==='api/opinion').body);"
               + "return {folds:q.folds,items:q.items.length,skip:document.querySelector('#opnskip').textContent,"
               + "loose:(document.querySelector('#opnloose')||{}).textContent||''}", server=True)
    assert "대표 없는 포함 1개" in r["loose"] and "· 포함 1" in r["skip"]
    assert r["folds"] == [] and r["items"] == 0


def test_opinion_loose_at_same_place(tmp_path, docs):
    """최종 검토의 재현 — 같은 자리의 대표 지적이 검토사항X: 의견서 화면에 대표 없는 포함, 요청의 folds 에 없어 공통-06 행에 '함께 검출' 문장이 안 붙는다"""
    from qmo.agent.docview import DocView
    from qmo.opinion.rows import build, load_sentences
    a, _ = opn_answer(docs, [(1, "공통-06", 0, "검토사항O")])
    r = ui_run(tmp_path, docs, STUB + ans(a) + SAME_X + OPN_OPEN + "const q=JSON.parse(window.__req.find(x=>x.u==='api/opinion').body);"
               + "return {q,skip:document.querySelector('#opnskip').textContent,loose:(document.querySelector('#opnloose')||{}).textContent||''}",
               server=True)
    q = r["q"]
    assert q["folds"] == [] and [(x["check"], x["fi"]) for x in q["items"]] == [("공통-06", 0)]
    assert "대표 없는 포함 1개" in r["loose"] and "· 포함 1" in r["skip"]
    secs = build(q["docs"], q["items"], [DocView(d["blocks"], d["map"]) for d in docs], "안내", load_sentences(), q["folds"])
    row = next(x for s in secs for x in s["rows"] if x["key"] == "XYZ-DS-001|opinion|공통-06")
    assert row["together"] == "" and len(row["lines"]) == 1


def test_opinion_warns_old_server(tmp_path, docs):
    """새 화면이 옛 서버(folds 를 모름)와 이야기하면 — 포함을 보냈는데 답의 행에 together 가 하나도 없으면 알린다(최종 검토)"""
    a, _ = opn_answer(docs, [(1, "공통-06", 1, "검토사항O")])                       # 새 서버: 행마다 together(빈 글이라도)
    old = json.loads(json.dumps(a))
    for s in old["sections"]:
        for row in s["rows"]:
            del row["together"]
    look = ("const q=JSON.parse(window.__req.find(x=>x.u==='api/opinion').body),w=document.querySelector('#opnold');"
            "return {folds:q.folds.length,text:w?w.textContent:''}")
    fold = OPEN("detail", "상세-04", 0) + "key('4');await wait(50);" + OPEN("common", "공통-06", 1, doc=1) + "key('1');await wait(50);"
    r = ui_run(tmp_path, docs, STUB + ans(old) + fold + OPN_OPEN + look, server=True)
    assert r == {"folds": 1, "text": "서버가 옛 판이라 '포함'이 의견서에 반영되지 않았습니다 — 서버를 다시 켠 뒤 새로고침하세요"}
    r = ui_run(tmp_path, docs, STUB + ans(a) + fold + OPN_OPEN + look, profile=tmp_path / "p2", server=True)
    assert r == {"folds": 1, "text": ""}                                                # together 가 있으면 새 서버
    r = ui_run(tmp_path, docs, STUB + ans(old) + DETAIL + OPN_OPEN + look, profile=tmp_path / "p3", server=True)
    assert r == {"folds": 0, "text": ""}                                                # 포함을 안 보냈으면 알릴 것 없음


def test_opinion_button_only_on_server(tmp_path, docs):
    q = DETAIL + "return !!document.querySelector('#opnopen')"
    assert ui_run(tmp_path, docs, q) is False
    assert ui_run(tmp_path, docs, q, profile=tmp_path / "p2", server=True) is True


def test_opinion_opens_with_template_rows(tmp_path, docs):
    a, keys = opn_answer(docs, [(1, "상세-04", 0, "검토사항O")])
    r = ui_run(tmp_path, docs, STUB + ans(a) + ROWS + DETAIL + "document.querySelector('#chk .fd').click();key('1');" + OPN_OPEN
               + "const q=JSON.parse(window.__req.find(x=>x.u==='api/opinion').body);"
               + "return {items:q.items.map(x=>x.key),docs:q.docs.map(d=>d.docno),rows:rows(),"
               + "first:document.querySelector('#opn .opnfirst').textContent,skip:document.querySelector('#opnskip').textContent}",
               server=True)
    assert r["items"] == keys and r["docs"] == ["XYZ-AN-001", "XYZ-DS-001"]
    assert [x["key"] for x in r["rows"]] == ["XYZ-AN-001|none|", "XYZ-DS-001|opinion|상세-04"]
    assert r["rows"][0]["text"] == "검토 결과 별도 의견 없습니다."
    assert "- ‘4.2 예약 요청 흐름 [ID: DS-SED-RS-BK-001]’ — 빈칸·TBD 1개" in r["rows"][1]["text"]
    assert re.fullmatch(r"\(\d{8}, 검토기관A\)", r["first"].strip()), r["first"]
    assert "안 고른 지적" in r["skip"]


def test_opinion_skip_counts_decisions_without_results(tmp_path, docs):
    """결과가 없는 체크(공통-14 미수행)의 결정은 의견서에 넣지 않고 '넣지 않음' 줄에 센다 — 다시 들어가는 길도 알린다(12-14)"""
    a, _ = opn_answer(docs, [(1, "상세-04", 0, "검토사항O")])
    skip = ui_run(tmp_path, docs, STUB + ans(a) + AT + LOAD + D + DETAIL + "document.querySelector('#chk .fd').click();key('1');"
                  + "const x=at(0);await load({qmo_selection:1,docs:{[x.dk]:{name:'n',decisions:{'공통-14|1 개요|가→나':"
                  + "dec('자체수정',{check:'공통-14'})}}}});" + OPN_OPEN + "return document.querySelector('#opnskip').textContent",
                  server=True)
    assert "결과가 없는 체크의 결정 1" in skip and "공통-14" in skip and "짝 기본설계서" in skip


def test_summary_row_shows_example_and_targets(tmp_path, docs):
    """요약 행(서버가 targets 를 실은 행) — 글은 머리 + (예) 줄 + 대상 줄 + 요청, 머리에 문제 종류·지적 수·요약, 줄 표시는 '예시'"""
    a, _ = opn_answer(docs, [(1, "상세-04", 0, "검토사항O"), (1, "상세-05", 0, "검토사항O")])
    row = a["sections"][1]["rows"][0]
    row.update(targets="(대상) DS-SED-RS-BK-001 ~ 004", count=4, group="빈칸·TBD N개")
    r = ui_run(tmp_path, docs, STUB + ans(a) + ROWS + DETAIL
               + "const fd=()=>document.querySelectorAll('#chk .fd');fd()[0].click();key('1');fd()[2].click();key('1');" + OPN_OPEN
               + "return {rows:rows(),asked:JSON.parse(window.__req.find(x=>x.u==='api/opinion').body).summary}", server=True)
    assert r["asked"] == 1                                    # 화면이 요약 행을 안다고 알린다 — 서버는 이때만 요약한다
    r = r["rows"]
    summary, plain = r[1], r[2]
    lines = summary["text"].split("\n")
    assert lines[1].startswith("(예) ‘4.2 예약 요청 흐름") and lines[2] == "(대상) DS-SED-RS-BK-001 ~ 004" and len(lines) == 3
    assert lines[0].endswith("바랍니다.") and "있습니다. " in lines[0]            # 문제와 요청이 한 문단(수기 의견서처럼)
    assert "빈칸·TBD N개" in summary["meta"] and "4건" in summary["meta"] and "요약" in summary["meta"] and "예시 ·" in summary["meta"]
    assert "줄 1 ·" not in summary["meta"]
    assert plain["text"].split("\n")[1].startswith("- ") and "줄 1 ·" in plain["meta"] and "1건" in plain["meta"] and "요약" not in plain["meta"]


def test_edit_not_overwritten_by_agent(tmp_path, docs):
    a, keys = opn_answer(docs, [(1, "상세-04", 0, "검토사항O"), (1, "상세-05", 0, "검토사항O")])
    line = lambda k, t: {"key": k, "text": t, "source": "agent", "reason": "", "looked": ["찾기 'X'"]}
    agent = ("window.__ans['api/opinion/agent?job=']={body:" + json.dumps(
        {"state": "done", "done": 2, "total": 2, "lines": {keys[0]: line(keys[0], "- 에이전트 줄 1"), keys[1]: line(keys[1], "- 에이전트 줄 2")}},
        ensure_ascii=False) + "};window.__ans['api/opinion/agent']={body:{job:'j1'}};")
    r = ui_run(tmp_path, docs, STUB + ans(a) + agent + ROWS + TYPE + DETAIL
               + "const fd=()=>document.querySelectorAll('#chk .fd');fd()[0].click();key('1');fd()[2].click();key('1');" + OPN_OPEN
               + "type('XYZ-DS-001|opinion|상세-04','내가 고친 글');document.querySelector('#opnrun').click();await wait(2500);"
               + "const sent=JSON.parse(window.__req.find(x=>x.u==='api/opinion/agent').body);"
               + "return {rows:rows(),facts:sent.facts.map(f=>[f.key,f.head.length>0,f.template.slice(0,2)]),"
               + "tally:document.querySelector('#opntally').textContent}", server=True)
    ed, other = r["rows"][1], r["rows"][2]
    assert ed["text"] == "내가 고친 글" and "에이전트" in ed["meta"]                     # 글은 그대로, 줄 정보만
    assert "- 에이전트 줄 2" in other["text"] and "찾기 'X'" in other["meta"]
    assert [f[0] for f in r["facts"]] == keys and all(f[1] and f[2] == "- " for f in r["facts"])
    assert "에이전트 줄 2" in r["tally"] and "고친 행 1" in r["tally"]


def test_opinion_saved_across_reload(tmp_path, docs):
    a, keys = opn_answer(docs, [(1, "상세-04", 0, "검토사항O")])
    prof = tmp_path / "prof"
    ui_run(tmp_path, docs, STUB + ans(a) + TYPE + DETAIL + "document.querySelector('#chk .fd').click();key('1');" + OPN_OPEN
           + "const w=document.querySelector('#opnwho');w.value='피검토기관';w.dispatchEvent(new Event('input',{bubbles:true}));"
           + "type('XYZ-DS-001|opinion|상세-04','고친 글');await wait(500);return 1", profile=prof, server=True)
    r = ui_run(tmp_path, docs, STUB + ans(a) + ROWS + DETAIL + OPN_OPEN
               + "return {who:document.querySelector('#opnwho').value,rows:rows()}", profile=prof, server=True)
    assert r["who"] == "피검토기관" and r["rows"][1]["text"] == "고친 글"


def test_lost_job_keeps_lines(tmp_path, docs):
    a, keys = opn_answer(docs, [(1, "상세-04", 0, "검토사항O")])
    first = {"state": "running", "done": 1, "total": 2,
             "lines": {keys[0]: {"key": keys[0], "text": "- 받은 줄", "source": "agent", "reason": "", "looked": []}}}
    poll = ("let __n=0;window.__ans['api/opinion/agent?job=']=()=>(++__n===1?{body:" + json.dumps(first, ensure_ascii=False)
            + "}:{status:404,body:{error:'에이전트 일을 찾지 못했어요'}});window.__ans['api/opinion/agent']={body:{job:'j1'}};")
    r = ui_run(tmp_path, docs, STUB + ans(a) + poll + ROWS + DETAIL + "document.querySelector('#chk .fd').click();key('1');" + OPN_OPEN
               + "document.querySelector('#opnrun').click();await wait(3600);"
               + "return {rows:rows(),note:document.querySelector('#note').textContent,run:document.querySelector('#opnrun').disabled}",
               server=True)
    assert "- 받은 줄" in r["rows"][1]["text"] and "잃었어요" in r["note"] and r["run"] is False


def test_download_request_shape(tmp_path, docs):
    a, keys = opn_answer(docs, [(1, "상세-04", 0, "검토사항O")])
    x = "window.__ans['api/opinion/xlsx']={raw:'PK',type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'};"
    r = ui_run(tmp_path, docs, CATCH + STUB + ans(a) + x + TYPE + DETAIL + "document.querySelector('#chk .fd').click();key('1');"
               + OPN_OPEN + "type('XYZ-DS-001|opinion|상세-04','고친 글');document.querySelector('#opndl').click();await wait(300);"
               + "return {name:__name,body:JSON.parse(window.__req.find(x=>x.u==='api/opinion/xlsx').body)}", server=True)
    b = r["body"]
    assert re.fullmatch(r"검토의견서_XYZ-AN-001_XYZ-DS-001_\d{8}\.xlsx", r["name"]), r["name"]
    assert b["org"] == "검토기관A" and [s["title"] for s in b["sections"]] == [s["title"] for s in a["sections"]]
    rows = [row for s in b["sections"] for row in s["rows"]]
    assert all(re.match(r"\(\d{8}, 검토기관A\)\n", row["text"]) for row in rows)
    assert rows[1]["text"].endswith("\n고친 글") and rows[0]["state"] == "닫힘"


def test_opinion_form_missing_message(tmp_path, docs):
    r = ui_run(tmp_path, docs, STUB + "window.__ans['api/opinion']={status:409,body:{error:'양식 파일이 없습니다 — templates/ 에 넣으세요'}};"
               + DETAIL + OPN_OPEN + "return document.querySelector('#opn').textContent", server=True)
    assert "양식 파일이 없습니다" in r


def test_opinion_storage_blocked_warns(tmp_path, docs):
    """브라우저 저장이 막히면 의견서 칸에도 알린다(선별 화면과 같게)"""
    a, keys = opn_answer(docs, [(1, "상세-04", 0, "검토사항O")])
    r = ui_run(tmp_path, docs, STUB + ans(a) + DETAIL + OPN_OPEN + "const w=document.querySelector('#opnsavewarn');"
               "return {shown:!!w&&!w.hidden,text:w?w.textContent:''}", before=BLOCK, server=True)
    assert r["shown"] and "자동 저장" in r["text"]


def test_digit_keys_do_nothing_inside_fix_panel(tmp_path, docs):
    """자체수정 칸의 단추·체크 칸에 커서가 있을 때 숫자를 눌러도 고른 값이 바뀌지 않는다 — 적어 둔 수정 전·후가 날아가지 않게(최종 검토)"""
    d, hs = aligned(docs, tie=True)
    r = ui_run(tmp_path, d, ST + DETAIL + """
      document.querySelector('#chk .fd').click();key('2');const b=document.querySelector('#insp .selalign');b.focus();
      key('1',b);key('0',b);const c=document.querySelector('#insp .selfx');c.focus();key('3',c);return st().fd[0][1]""")
    assert r == "자체수정"


def test_fix_row_for_finding_without_place(tmp_path, docs):
    """문서에 자리가 없는 지적(공통-17 '표 없음')도 자체수정 칸에 수정 전·후를 적을 수 있다(최종 검토)"""
    r = ui_run(tmp_path, docs, "setTab('common');showTab('chk');"
               "const f=Array.from(document.querySelectorAll('#chk .fd')).find(x=>/표 없음/.test(x.textContent));f.click();key('2');"
               "return {inputs:document.querySelectorAll('#insp .selfb').length,text:document.querySelector('#insp .selfix').textContent}")
    assert r["inputs"] == 1 and "자리 모름" in r["text"]


# ---------------------------------------------------------------- 문서 넣기 (서버 화면 — 12-01)
# 가짜 서버의 업로드 답: 주소의 folder·name 으로 경로를 만들어 저장한 척한다. ups()·revs() = 보낸 업로드·검토 요청
PUT = STUB + ("window.__ans['api/upload']=(u)=>{const q=new URL(u,'http://x').searchParams;"
              "return {body:{path:q.get('folder')+'/'+q.get('name'),replaced:false}}};"
              "const ups=()=>window.__req.filter(x=>x.u.indexOf('api/upload')===0).map(x=>Object.fromEntries(new URL(x.u,'http://x').searchParams));"
              "const revs=()=>window.__req.filter(x=>x.u.indexOf('api/review')===0).map(x=>new URL(x.u,'http://x').searchParams.getAll('f'));"
              "const NOTE=()=>document.querySelector('#note').textContent;")
VIS = "const vis=s=>{const e=document.querySelector(s);return !!e&&!e.hidden&&getComputedStyle(e).display!=='none'};"


def review_ans(docs):
    return "window.__ans['api/review']={body:" + json.dumps({"docs": docs, "errors": []}, ensure_ascii=False) + "};"


def put_js(name, folder):
    return f"await putFiles([new File(['x'],{json.dumps(name, ensure_ascii=False)})],{json.dumps(folder, ensure_ascii=False)});"


def test_put_buttons_only_on_server(tmp_path, docs):
    look = VIS + ("return {open:vis('#open'),an:vis('#putan'),ds:vis('#putds'),"
                  "t:[document.querySelector('#putan').textContent,document.querySelector('#putds').textContent]}")
    assert ui_run(tmp_path, docs, look, server=True) == {"open": False, "an": True, "ds": True, "t": ["기본설계서 넣기", "상세설계서 넣기"]}
    r = ui_run(tmp_path, docs, look)
    assert (r["open"], r["an"], r["ds"]) == (True, False, False)


def test_put_uploads_then_reviews_with_open_docs(tmp_path, docs):
    """넣은 문서는 지금 열린 문서와 함께 검토한다 — 기본설계서가 열려 있으면 상세설계서만 넣어도 짝이 이어진다"""
    r = ui_run(tmp_path, docs, PUT + review_ans(docs) + put_js("새 문서.hwpx", "상세설계서") + "return {ups:ups(),revs:revs()}",
               server=True)
    assert r["ups"] == [{"folder": "상세설계서", "name": "새 문서.hwpx"}]
    assert r["revs"] == [[f"샘플/{sample.AN_NAME}", f"샘플/{sample.DS_NAME}", "상세설계서/새 문서.hwpx"]]


def test_put_same_open_doc_reviews_once(tmp_path, docs):
    fixed = "window.__ans['api/upload']={body:{path:" + json.dumps(f"샘플/{sample.DS_NAME}", ensure_ascii=False) + ",replaced:true}};"
    r = ui_run(tmp_path, docs, PUT + fixed + review_ans(docs) + put_js(sample.DS_NAME, "상세설계서") + "return revs()", server=True)
    assert r == [[f"샘플/{sample.AN_NAME}", f"샘플/{sample.DS_NAME}"]]


def test_put_asks_before_replacing(tmp_path, docs):
    exists = ("window.__ans['api/upload']=(u)=>u.indexOf('replace=1')<0"
              "?{status:409,body:{exists:true,path:'상세설계서/a.hwpx',error:'같은 이름의 파일이 있습니다: a.hwpx'}}"
              ":{body:{path:'상세설계서/a.hwpx',replaced:true}};")
    look = put_js("a.hwpx", "상세설계서") + "return {ups:ups(),revs:revs().length,asked:window.__asked||'',note:NOTE()}"
    yes = ui_run(tmp_path, docs, PUT + exists + review_ans(docs) + "window.confirm=m=>{window.__asked=m;return true};" + look, server=True)
    assert yes["asked"] == "같은 이름의 파일이 있어요: a.hwpx\n바꿔 쓸까요?"
    assert yes["ups"] == [{"folder": "상세설계서", "name": "a.hwpx"}, {"folder": "상세설계서", "name": "a.hwpx", "replace": "1"}]
    assert yes["revs"] == 1
    no = ui_run(tmp_path, docs, PUT + exists + review_ans(docs) + "window.confirm=()=>false;" + look, server=True)
    assert len(no["ups"]) == 1 and no["revs"] == 0
    assert no["note"] == "a.hwpx: 같은 이름의 파일이 있어 넣지 않았어요"


def test_put_warns_wrong_folder(tmp_path, docs):
    """상세설계서를 기본설계서 폴더에 넣으면 저장·검토는 그대로 하고 알리기만 한다"""
    import copy
    moved = copy.deepcopy(docs)
    moved[1]["path"] = f"기본설계서/{sample.DS_NAME}"
    r = ui_run(tmp_path, docs, PUT + review_ans(moved) + put_js(sample.DS_NAME, "기본설계서") + "return {note:NOTE(),n:DOCS.length}",
               server=True)
    assert f"{sample.DS_NAME}: 기본설계서 폴더에 넣었지만 내용은 상세설계서로 보여요 — 검토는 그대로 했어요" in r["note"]
    assert r["n"] == 2


def test_put_refuses_non_hwpx_without_sending(tmp_path, docs):
    r = ui_run(tmp_path, docs, PUT + review_ans(docs) + put_js("a.hwp", "기본설계서") + "return {ups:ups(),revs:revs(),note:NOTE()}",
               server=True)
    assert r["ups"] == [] and r["revs"] == []
    assert ".hwp 는 한글에서 .hwpx 로 저장한 뒤" in r["note"]


def drop_js(name, target):
    """target(요소를 찾는 JS 식)에 파일 하나를 끌어다 놓는다"""
    return (f"{{const dt=new DataTransfer();dt.items.add(new File(['x'],{json.dumps(name, ensure_ascii=False)}));"
            f"({target}).dispatchEvent(new DragEvent('drop',{{dataTransfer:dt,bubbles:true,cancelable:true}}))}}")


def test_server_drop_puts_into_zone(tmp_path, docs):
    """서버 화면에서 끌어다 놓으면 놓은 칸이 곧 폴더 — 칸 밖에 놓으면 넣지 않고 알린다"""
    zone = "document.querySelector('#drop [data-folder=\"상세설계서\"]')"
    r = ui_run(tmp_path, docs, PUT + review_ans(docs) + drop_js("d.hwpx", zone) + "await wait(300);const a=ups();"
               + drop_js("e.hwpx", "document.body") + "await wait(100);return {a,b:ups().length,note:NOTE()}", server=True)
    assert r["a"] == [{"folder": "상세설계서", "name": "d.hwpx"}]
    assert r["b"] == 1 and r["note"] == "기본설계서·상세설계서 칸 가운데 하나에 놓으세요"


def test_server_first_screen(tmp_path):
    """서버 첫 화면은 넣기를 안내하고 문서 고르기 창을 저절로 열지 않는다. 끌어다 놓기는 두 칸(서버가 아닐 때는 지금 안내 그대로)"""
    look = ("const z=Array.from(document.querySelectorAll('#drop [data-folder]'));"
            "const r={picker:document.querySelector('#picker').hidden,main:document.querySelector('#main').textContent,"
            "local:!document.querySelector('#drop .local').hidden,zones:z.filter(x=>!x.hidden).map(x=>x.dataset.folder),"
            "drop:document.querySelector('#drop').textContent};"
            "PANES=[{d:{name:'x'},i:0}];drawChecks();r.chk=document.querySelector('#chk').textContent;return r")   # 검토 결과 없는 문서
    s = ui_run(tmp_path, [], look, server=True)
    assert s["picker"] is True and "기본설계서 넣기" in s["main"]
    # 서버 화면에서는 끌어다 놓은 문서도 서버에 넣고 검토한다 — '문서 지도만 보여요'는 서버 화면에 맞지 않는다(12-14)
    assert "문서 지도만" not in s["chk"] and "상세설계서 넣기" in s["chk"]
    assert s["local"] is False and s["zones"] == ["기본설계서", "상세설계서"]
    v = ui_run(tmp_path, [], look)
    assert v["local"] is True and v["zones"] == [] and "어디로도 보내지 않습니다" in v["drop"]


# ---------------------------------------------------------------- 의견서 종합 (서버 화면 — 12-03)
# 가짜 서버의 읽기 답: 파일 이름마다 window.__mrg[이름] — 몸통(구역들) 또는 {status, body}. 내려받기는 CATCH 로 잡는다
def mrg_sec(docno, kind, pair, n):
    names = {"AN": "기본설계서", "DS": "상세설계서"}
    return {"title": f"{n}. {docno} {names.get(kind, '')} 검토 의견", "docno": docno, "kind": kind, "pair": pair,
            "rows": [{"no": f"{n}-1", "text": f"(20261201, 갑)\n{docno} 글", "answer": "", "state": "열림", "confirm": ""}]}


def mrg_file(an, ds, reviewee=""):
    return {"reviewee": reviewee, "sections": [mrg_sec(an, "AN", an, 1), mrg_sec(ds, "DS", an, 2)]}


def MRG(answers):
    return (STUB + CATCH + VIS + "window.__mrg=" + json.dumps(answers, ensure_ascii=False) + ";"
            "window.__ans['api/opinion/read']=(u)=>{const n=new URL(u,'http://x').searchParams.get('name'),a=window.__mrg[n];"
            "return a&&a.status?a:{body:Object.assign({file:n,org:'검토기관A'},a)}};"
            "window.__ans['api/opinion/xlsx']={raw:'xlsx',type:'application/octet-stream'};"
            "const reads=()=>window.__req.filter(x=>x.u.indexOf('api/opinion/read')===0).length;"
            "const cks=()=>Array.from(document.querySelectorAll('#mrg input.mrgck')).map(x=>[x.dataset.f,x.checked]);"
            "const txt=s=>(document.querySelector(s)||{}).textContent||'';")


MRG_OPEN = "document.querySelector('#mrgopen').click();await wait(50);"
AB = {"A.xlsx": mrg_file("XYZ-AN-002", "XYZ-DS-002", "갑"), "B.xlsx": mrg_file("XYZ-AN-001", "XYZ-DS-001", "을")}


def add_js(*names):
    return "await mrgAdd([" + ",".join(f"new File(['x'],{json.dumps(n, ensure_ascii=False)})" for n in names) + "]);await wait(50);"


def test_merge_button_only_on_server(tmp_path, docs):
    look = VIS + "return vis('#mrgopen')"
    assert ui_run(tmp_path, docs, look, server=True) is True
    assert ui_run(tmp_path, docs, look, profile=tmp_path / "p2") is False


def test_merge_reads_and_orders(tmp_path, docs):
    r = ui_run(tmp_path, docs, MRG(AB) + MRG_OPEN + add_js("A.xlsx", "B.xlsx")
               + "return {ck:cks(),order:txt('#mrgorder'),who:document.querySelector('#mrgwho').value,diff:txt('#mrgdiff')}",
               server=True)
    assert r["ck"] == [["0:0", True], ["0:1", True], ["1:0", True], ["1:1", True]]
    o = r["order"]
    assert 0 <= o.index("XYZ-AN-001") < o.index("XYZ-DS-001") < o.index("XYZ-AN-002") < o.index("XYZ-DS-002"), o
    assert r["who"] == "갑" and "갑" in r["diff"] and "을" in r["diff"]


def test_merge_duplicate_off_and_warns(tmp_path, docs):
    r = ui_run(tmp_path, docs, MRG(AB) + MRG_OPEN + add_js("A.xlsx", "A.xlsx")
               + "const a={ck:cks(),text:txt('#mrgm'),dup:txt('#mrgdup')};"
               + "document.querySelector('#mrg input.mrgck[data-f=\"1:0\"]').click();await wait(30);"
               + "return {a,dup:txt('#mrgdup')}", server=True)
    assert r["a"]["ck"] == [["0:0", True], ["0:1", True], ["1:0", False], ["1:1", False]]
    assert "앞 파일에도 있음" in r["a"]["text"] and r["a"]["dup"] == ""
    assert "같은 문서가 두 번 들어가요" in r["dup"] and "XYZ-AN-002" in r["dup"]


def test_merge_download_payload(tmp_path, docs):
    r = ui_run(tmp_path, docs, MRG(AB) + MRG_OPEN + "const k0=Object.keys(localStorage).sort();" + add_js("A.xlsx", "B.xlsx")
               + "document.querySelector('#mrg input.mrgck[data-f=\"1:0\"]').click();await wait(30);"
               + "const w=document.querySelector('#mrgwho');w.value='갑 기관';w.dispatchEvent(new Event('input',{bubbles:true}));"
               + "document.querySelector('#mrgdl').click();await wait(100);"
               + "const q=JSON.parse(window.__req.find(x=>x.u==='api/opinion/xlsx').body);"
               + "return {q,name:__name,same:JSON.stringify(k0)===JSON.stringify(Object.keys(localStorage).sort())}", server=True)
    q = r["q"]
    assert [s["title"] for s in q["sections"]] == ["1. XYZ-DS-001 상세설계서 검토 의견", "2. XYZ-AN-002 기본설계서 검토 의견",
                                                   "3. XYZ-DS-002 상세설계서 검토 의견"]
    assert [[x["no"] for x in s["rows"]] for s in q["sections"]] == [["1-1"], ["2-1"], ["3-1"]]
    assert q["sections"][0]["rows"][0]["text"] == "(20261201, 갑)\nXYZ-DS-001 글"
    assert [(s["docno"], s["kind"], s["pair"]) for s in q["sections"]][0] == ("XYZ-DS-001", "DS", "XYZ-AN-001")
    assert q["reviewee"] == "갑 기관" and q["org"] == "검토기관A"
    assert re.fullmatch(r"검토의견서_종합_갑 기관_\d{8}\.xlsx", r["name"]), r["name"]
    assert r["same"] is True


def test_merge_read_error_listed(tmp_path, docs):
    bad = {"a.xlsx": {"status": 400, "body": {"error": "a.xlsx: 검토의견서 양식이 아닙니다 — 구역 줄이 없습니다"}}}
    r = ui_run(tmp_path, docs, MRG(bad) + MRG_OPEN + add_js("a.xlsx", "b.txt")
               + "return {text:txt('#mrgm'),boxes:cks().length,reads:reads(),dl:document.querySelector('#mrgdl').disabled}",
               server=True)
    assert "a.xlsx: 검토의견서 양식이 아닙니다 — 구역 줄이 없습니다" in r["text"]
    assert "b.txt: 엑셀 파일(.xlsx)이 아니에요" in r["text"]
    assert r["boxes"] == 0 and r["reads"] == 1 and r["dl"] is True


def test_merge_empty_disables_download(tmp_path, docs):
    r = ui_run(tmp_path, docs, MRG(AB) + MRG_OPEN + add_js("A.xlsx")
               + "const dl=()=>document.querySelector('#mrgdl').disabled,box=s=>document.querySelector(`#mrg input.mrgck[data-f=\"${s}\"]`);"
               + "const a=[dl(),txt('#mrgorder').trim()!==''];box('0:0').click();box('0:1').click();await wait(30);"
               + "const b=[dl(),txt('#mrgorder').trim()];box('0:0').click();await wait(30);"
               + "document.querySelector('#mrg .mrgdel[data-fi=\"0\"]').click();await wait(30);"
               + "return {a,b,c:[dl(),txt('#mrgorder').trim(),cks().length]}", server=True)
    assert r["a"] == [False, True] and r["b"] == [True, ""] and r["c"] == [True, "", 0]


def test_merge_drop_goes_to_panel(tmp_path, docs):
    enter = ("{const dt=new DataTransfer();dt.items.add(new File(['x'],'A.xlsx'));"
             "window.dispatchEvent(new DragEvent('dragenter',{dataTransfer:dt,bubbles:true,cancelable:true}))}")
    r = ui_run(tmp_path, docs, MRG(AB) + MRG_OPEN + enter + "const shown=vis('#drop');"
               + drop_js("A.xlsx", "document.querySelector('#mrgm')") + "await wait(80);"
               + "return {shown,reads:reads(),ups:window.__req.filter(x=>x.u.indexOf('api/upload')===0).length,drop:vis('#drop'),n:cks().length}",
               server=True)
    assert r == {"shown": False, "reads": 1, "ups": 0, "drop": False, "n": 2}


def test_merge_keys_not_taken(tmp_path, docs):
    r = ui_run(tmp_path, docs, MRG(AB) + OPEN("detail", "상세-04", 0) + MRG_OPEN + "key('1');await wait(30);"
               + "return DEC('XYZ-DS-001','상세-04',0)", server=True)
    assert r == {}


def test_merge_replace_file_keeps_document(tmp_path, docs):
    """고친 파일을 넣고 옛 파일을 빼도(1:2 짝) 기본설계서가 빠지지 않고, '앞 파일에도 있음'은 켜진 앞 사본이 있을 때만(최종 검토)"""
    ans = {"X.xlsx": mrg_file("XYZ-AN-001", "XYZ-DS-001"), "Y.xlsx": mrg_file("XYZ-AN-001", "XYZ-DS-003"),
           "X2.xlsx": mrg_file("XYZ-AN-001", "XYZ-DS-001")}
    lab = "const lab=f=>{const b=document.querySelector(`#mrg input.mrgck[data-f=\"${f}\"]`);return b.closest('label').textContent.indexOf('앞 파일에도 있음')>=0};"
    r = ui_run(tmp_path, docs, MRG(ans) + lab + MRG_OPEN + add_js("X.xlsx", "Y.xlsx", "X2.xlsx")
               + "document.querySelector('#mrg .mrgdel[data-fi=\"0\"]').click();await wait(30);"
               + "const a={ck:cks(),order:txt('#mrgorder'),yLab:lab('0:0')};"
               + "document.querySelector('#mrg input.mrgck[data-f=\"0:0\"]').click();await wait(30);"
               + "return {a,x2Lab:lab('1:0')}", server=True)
    assert r["a"]["ck"] == [["0:0", True], ["0:1", True], ["1:0", False], ["1:1", True]]
    assert "XYZ-AN-001" in r["a"]["order"] and r["a"]["yLab"] is False
    assert r["x2Lab"] is False                          # 앞 사본(Y)을 끄면 X2 의 기본설계서 줄에서 '앞 파일에도 있음'이 사라진다
