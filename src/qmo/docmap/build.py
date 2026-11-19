"""문서 지도 만들기.

읽기(qmo.hwpx)가 낸 블록 목록은 '어디에 무슨 글자가 있나'만 안다.
문서 지도는 거기에 뜻을 붙인다 — '이 표는 부록 A', '이 칸은 DS-…-001 의 출처'.
검토 체크는 블록이 아니라 이 지도를 보고 판정한다.

지도에 담기는 것
- kind      : 문서 종류(AN 기본설계서 / DS 상세설계서 / None 검토 대상 아님)와 그렇게 본 까닭
- file      : 파일 이름에서 읽은 문서번호·버전·문서명
- cover     : 표지(첫 장절 앞)의 문서번호·제정일자·개정일자
- revision  : 개정이력 표의 첫·마지막 날짜와 마지막 버전
- pair      : 짝 문서(link_pairs 가 여러 문서를 함께 보고 채운다)
- sections  : 장절 목록(번호·단계·제목·식별자, 위 장절, 부록인지, 제목 끝 종류 코드)
- kind_sections : 종류별 장 — 종류코드(FR, SCD …)마다 그 종류 항목을 묶는 장절
- toc       : 목차(목차 표의 '번호 제목 쪽' 줄들)
- refs      : 참고문헌 번호 — 첫머리가 '[01]' 꼴인 본문 문단들(공통-04)
- id_format : 식별자 형식 표의 형식 글(예: RQ-종류코드-구성코드-분류코드-일련번호(3자리))(공통-07)
- tbd, template_marks, id_marks : 문서 전체를 훑어 모은 TBD 자리, 양식 안내 글귀·예시 표, 식별자처럼 보이는 글(공통-06·07)
- color_marks : 양식 안내 글자색(파란 글씨)이 남은 자리와 그 까닭(공통-18)
- id_concat : 식별자가 구분자 없이 이어진 곳(공통-15) — 다른 곳에서는 갈라 읽는다
- terms     : 표기가 갈린 영문 낱말·숫자 단위 띄어쓰기·동의어(공통-13 이 후보로 낸다)
- other_tables : '관련 요구사항' 칸이 있는 그 밖의 표(화면 목록 등)와 그 행들 — 목록 표처럼 행마다 요구사항을 읽는다
- unknown_tables : 읽기는 했지만 역할을 붙이지 못한 표(사람이 직접 확인하도록 목록으로 보인다)
- sections  : 장절 목록(번호·단계·제목, 제목에 적힌 식별자)
- tables    : 역할별 표(어느 표를, 무엇을 보고 알아봤나, 칸 자리)
- missing   : 있어야 하는데 못 찾은 표
- lists     : 역할 표의 행들(목록·추적성 표·부록 A …)
- items     : 항목 사전(요구사항·설계 항목마다 이름·장절·항목 표·칸 값·출처)
- labels    : 자리(loc)마다 붙인 이름표 — 뷰어가 이것을 보여 준다
- summary   : 숫자 요약
"""
import re
from collections import OrderedDict

from .. import ids as iu
from ..config import CFG

K = iu.k
RE_ENG_RUN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*(?:[ \-][A-Za-z0-9]+)*")   # 영문 낱말열(공백·하이픈으로 이어짐)
RE_ID_FULL = re.compile(iu.ID_BODY)
RE_ID_PART = re.compile(iu.ID_BODY.replace(r"\d", "[0-9]") + r"(?:~[0-9]{3})?")   # 이어진 식별자의 한 조각(범위 끝 포함)


# ---------------------------------------------------------------- 표 다루기
def cell_at(t, r, c):
    if r >= t["rows"] or c >= t["cols"]:
        return None
    i = t["grid"][r][c]
    return t["cells"][i] if i is not None else None


def cell_text(t, r, c):
    x = cell_at(t, r, c)
    return x["text"] if x else ""


def cell_loc(t, x):
    return f"{t['loc']}/r{x['r']}c{x['c']}"


def row_cells(t, r):
    """r 행의 칸들(병합으로 같은 칸이 여러 자리를 덮으면 한 번만, 왼쪽부터)"""
    seen, out = set(), []
    for c in range(t["cols"]):
        i = t["grid"][r][c]
        if i is not None and i not in seen:
            seen.add(i)
            out.append(t["cells"][i])
    return out


def is_group_row(t, r):
    """칸 하나가 행 전체를 덮는 행(구분행). 예: '기능 요구사항(FR)'"""
    return t["cols"] > 1 and len(row_cells(t, r)) == 1


def is_label_cell(x):
    return bool(x and (x.get("bg") or x.get("bold")) and x["text"].strip()
                and len(x["text"].strip()) <= CFG["items"]["label_max_len"])


def words_hit(word, text_k):
    """낱말의 띄어 쓴 조각이 차례대로 모두 들어 있나(공백 지운 글에서).
    '시퀀스 목록' 은 '시퀀스 목록' 뿐 아니라 '시퀀스 설계 목록' 에도 맞는다."""
    pos = 0
    for tok in word.split():
        i = text_k.find(K(tok), pos)
        if i < 0:
            return False
        pos = i + len(K(tok))
    return True


def match_cols(t, spec_cols):
    """머리글(첫 행)에서 역할 칸을 찾는다. 낱말과 똑같은 칸을 먼저, 없으면 낱말이 든 칸.
    한 칸은 한 역할에만 쓴다. → {칸 열쇠: 열 번호}, {칸 열쇠: 맞춘 머리글}"""
    header = [(x["c"], K(x["text"])) for x in row_cells(t, 0)]
    used, cols, why = set(), {}, {}
    for key, words in spec_cols.items():
        words = [K(w) for w in words]
        hit = next(((c, h) for w in words for c, h in header if c not in used and h == w), None)
        if hit is None:
            hit = next(((c, h) for w in words for c, h in header if c not in used and w and w in h), None)
        if hit:
            used.add(hit[0])
            cols[key], why[key] = hit
    return cols, why


def cell_tables(x):
    """칸 안에 든 표들 → [표마다 [줄마다 [칸 글]]] (칸 글의 공백은 한 칸으로)"""
    return [[[" ".join(y["text"].split()) for y in row_cells(b, r)] for r in range(b["rows"])]
            for b in x["children"] if b["type"] == "table"]


def picture_only(t):
    """글은 하나도 없고 그림만 든 표(관계도·구조도를 담는 틀)"""
    def has_pic(blocks):
        return any(b["type"] == "image" or (b["type"] == "table" and any(has_pic(c["children"]) for c in b["cells"]))
                   for b in blocks)
    return not any(c["text"].strip() for c in t["cells"]) and any(has_pic(c["children"]) for c in t["cells"])


# ---------------------------------------------------------------- 지도 만들기
class MapBuilder:
    def __init__(self, doc, filename):
        self.blocks = doc["blocks"]
        self.m = OrderedDict(
            kind=None, kind_how="", target=False, file=iu.file_info(filename), cover=OrderedDict(),
            revision=None, pair=None, sections=[], kind_sections=OrderedDict(), toc=None, refs=[], id_format=None, tbd=[], template_marks=[], id_marks=[], color_marks=[], id_concat=[], terms=None, tables=OrderedDict(),
            missing=[], lists=OrderedDict(), items=OrderedDict(), other_tables=[], unknown_tables=[],
            labels=OrderedDict(), summary=OrderedDict())

    # 이름표 하나 붙이기. cat 은 뷰어에서 색을 고르는 데 쓴다.
    def label(self, loc, text, cat):
        self.m["labels"].setdefault(loc, []).append({"text": text, "cat": cat})

    def build(self):
        self.read_sections()
        self.decide_kind()
        self.read_cover()
        self.find_roles()
        self.read_id_format()
        self.read_toc()
        self.read_refs()
        self.scan_text()
        self.scan_terms()
        self.read_revision()
        self.read_items()
        self.read_kind_sections()
        self.mark_other_tables()
        self.summarize()
        return self.m

    # 장절 -------------------------------------------------------------
    def read_sections(self):
        """장절마다 위 장절(바로 위 단계), 부록인지(제목이 '부록'으로 시작하거나 부록 아래), 제목 끝 종류 코드"""
        stack = []                                # 지금 장절까지 이어지는 위 장절들
        app_words = [K(w) for w in CFG["sections"]["appendix_words"]]
        for b in self.blocks:
            if b["type"] != "heading":
                continue
            name, id_ = iu.read_title(b["text"])
            while stack and stack[-1]["level"] >= b["level"]:
                stack.pop()
            parent = stack[-1] if stack else None
            top_app = any(K(b["text"]).startswith(w) for w in app_words)
            g = None if id_ else iu.RE_GROUP_CODE.search(b["text"])
            code = g.group(1) if g and not iu.has_tbd(g.group(1)) else None
            s = OrderedDict(loc=b["loc"], number=b["number"], level=b["level"], title=b["text"], name=name, id=id_,
                            parent=parent["number"] if parent else None,
                            appendix=top_app or bool(parent and parent["appendix"]), group=code)
            self.m["sections"].append(s)
            stack.append(s)
            if top_app:
                self.label(b["loc"], "부록 — 이 장절과 그 아래는 부록", "info")
        self.sec_by_loc = {s["loc"]: s for s in self.m["sections"]}
        self.sec_by_number = {}
        for s in self.m["sections"]:
            self.sec_by_number.setdefault(s["number"], s)

    # 문서 종류 ---------------------------------------------------------
    def decide_kind(self):
        n = {"RQ": 0, "DS": 0}
        for s in self.m["sections"]:
            if s["id"]:
                n[s["id"][:2]] += 1
        pre = CFG["kind"]["own_prefix"]
        if n["RQ"] != n["DS"]:
            kind = "AN" if n["RQ"] > n["DS"] else "DS"
            self.m["kind"], self.m["target"] = kind, True
            self.m["kind_how"] = f"장절 제목의 식별자 — {pre['AN']} {n['RQ']}개, {pre['DS']} {n['DS']}개"
            return
        words = CFG["kind"]["file_words"]
        front = " ".join(b["text"] for b in self.front() if b["type"] == "paragraph")
        for where, text in (("파일 이름", self.m["file"]["name"]), ("표지", front)):
            for kind in ("AN", "DS"):
                if K(words[kind]) in K(text):
                    self.m["kind"], self.m["target"] = kind, True
                    self.m["kind_how"] = f"{where}에 '{words[kind]}'"
                    return
        self.m["kind_how"] = (f"장절 제목에 {pre['AN']}·{pre['DS']} 식별자가 없고, 파일 이름·표지에 "
                              f"'{words['AN']}'·'{words['DS']}'가 없음 — 검토 대상 아님(분석서 등)")

    def front(self):
        """첫 장절 앞의 블록들(표지·개정이력·목차가 있는 곳)"""
        out = []
        for b in self.blocks:
            if b["type"] == "heading":
                break
            out.append(b)
        return out

    # 표지 ---------------------------------------------------------------
    def read_cover(self):
        """첫 장절 앞에서 '라벨: 값' 문단이나 '라벨 | 값' 표 칸을 찾는다. 라벨마다 처음 것만."""
        labels = {K(x): x for x in CFG["cover"]["labels"]}
        found = []
        for b in self.front():
            if b["type"] == "paragraph":
                for line in b["text"].split("\n"):
                    m = iu.RE_COVER.match(line)
                    if m and K(m.group(1)) in labels:
                        found.append((labels[K(m.group(1))], m.group(2).strip(), b["loc"]))
            elif b["type"] == "table":
                for r in range(b["rows"]):
                    cells = row_cells(b, r)
                    for j, x in enumerate(cells[:-1]):
                        if K(x["text"]) in labels:
                            found.append((labels[K(x["text"])], cells[j + 1]["text"].strip(), cell_loc(b, cells[j + 1])))
        for lab, val, loc in found:
            if lab in self.m["cover"]:
                continue
            e = OrderedDict(text=val, loc=loc)
            if K(lab) == "문서번호":
                d = iu.RE_DOCNO.search(val)
                e["docno"] = d.group(0) if d else None
                meaning = e["docno"] or "(문서번호 꼴이 아님)"
            else:
                e["date"] = iu.parse_date(val)
                meaning = e["date"] or "(날짜로 읽지 못함)"
            self.m["cover"][lab] = e
            self.label(loc, f"표지의 {lab} → {meaning}", "info")

    # 개정이력 -----------------------------------------------------------
    def read_revision(self):
        rows = [r for r in self.m["lists"].get("revision", []) if "group" not in r]
        if "revision" not in self.m["tables"]:
            return
        dated = [r for r in rows if r.get("date_norm")]
        versioned = [r for r in rows if r.get("version_norm")]
        pick = lambda r, key: OrderedDict(row=r["row"], text=r[key], value=r[key + "_norm"]) if r else None
        self.m["revision"] = OrderedDict(
            rows=len(rows),
            first_date=pick(dated[0] if dated else None, "date"),
            last_date=pick(dated[-1] if dated else None, "date"),
            last_version=pick(versioned[-1] if versioned else None, "version"))

    # 표 역할 -----------------------------------------------------------
    def tables_with_context(self):
        """맨 바깥 표마다 (표, 바로 앞 장절, 바로 앞 문단 글, 블록 차례)"""
        sec, prev = None, ""
        for idx, b in enumerate(self.blocks):
            if b["type"] == "heading":
                sec, prev = b, ""
            elif b["type"] == "paragraph":
                prev = b["text"]
            elif b["type"] == "table":
                yield b, sec, prev, idx

    def find_roles(self):
        kind = self.m["kind"]
        self.role_of = {}                      # 표 loc → 역할
        for t, sec, prev, _ in self.tables_with_context():
            ctx_title = sec["text"] if sec else ""
            tk, pk = K(ctx_title), K(prev)
            header = " ".join(K(x["text"]) for x in row_cells(t, 0))
            for role in CFG["roles"]["order"]:
                spec = CFG["tables"][role]
                if kind and kind not in spec["docs"]:
                    continue
                cols, why = match_cols(t, spec["cols"])
                if not all(n in cols for n in spec["need"]):
                    continue
                sw_t = next((w for w in spec["section_words"] if words_hit(w, tk)), None)
                sw_p = None if sw_t else next((w for w in spec["section_words"] if words_hit(w, pk)), None)
                hw = next((w for w in spec["header_words"] if K(w) in header), None)
                if not (sw_t or sw_p or hw):
                    continue
                how = (f"앞 장절 '{ctx_title}'의 낱말 '{sw_t}'" if sw_t
                       else f"표 앞 문단의 낱말 '{sw_p}'" if sw_p else f"머리글의 낱말 '{hw}'")
                how += " + 머리글 칸 " + ", ".join(f"'{cell_text(t, 0, c)}'" for c in cols.values())
                self.assign(role, t, cols, how, sec)
                break

        for role in CFG["expected"].get(kind or "", []):
            if role not in self.m["tables"]:
                spec = CFG["tables"][role]
                self.m["missing"].append(OrderedDict(
                    role=role, label=self.role_label(role), optional=role in CFG["expected"]["optional"],
                    why="앞 장절 제목에 " + " 또는 ".join(f"'{w}'" for w in spec["section_words"])
                        + "의 낱말이 차례대로 들어 있고 머리글에 "
                        + ", ".join(f"'{CFG['column_names'].get(n, n)}'" for n in spec["need"])
                        + " 칸이 있는 표를 찾지 못함"))

    def role_label(self, role):
        lab = CFG["tables"][role]["label"]
        return lab.get(self.m["kind"] or "", next(iter(lab.values())))

    def assign(self, role, t, cols, how, sec):
        name = self.role_label(role)
        if role in self.m["tables"]:           # 같은 역할 표가 또 있음 — 첫 표만 쓴다
            self.label(t["loc"], f"{name}로 보이는 표가 또 있음 — 첫 표만 씀", "warn")
            return
        self.role_of[t["loc"]] = role
        self.m["tables"][role] = OrderedDict(
            loc=t["loc"], label=name, how=how, section=sec["number"] if sec else "",
            cols={key: c for key, c in cols.items()}, rows=t["rows"])
        self.label(t["loc"], f"표 역할: {name}", "role")
        self.label(t["loc"], f"알아본 까닭: {how}", "how")
        for key, c in cols.items():
            x = cell_at(t, 0, c)
            self.label(cell_loc(t, x), f"{name}의 '{CFG['column_names'].get(key, key)}' 칸 머리글", "head")
        self.m["lists"][role] = self.read_rows(role, t, cols, name, CFG["tables"][role].get("cite", []))
        self.mark_unread_cols(role, t, cols, name)

    def mark_unread_cols(self, role, t, cols, name):
        """역할 표에서 읽지 않는 칸에 이름표. 설정 skip 의 칸은 '검토에 쓰지 않아 읽지 않음'(회색),
        그 밖의 칸은 '모르는 칸 — 확인 필요'(경고). 양식이 바뀌어 읽을 칸을 놓친 것을 사람이 알아보게."""
        skip = [K(w) for w in CFG["tables"][role].get("skip", [])]
        used = set(cols.values())
        entry = self.m["tables"][role]
        entry["skip_cols"], entry["unknown_cols"] = [], []
        groups = {r for r in range(1, t["rows"]) if is_group_row(t, r)}
        for h in row_cells(t, 0):
            if h["c"] in used:
                continue
            body = [x for x in t["cells"] if x["c"] == h["c"] and x["r"] >= 1 and x["r"] not in groups and x["text"].strip()]
            hk = K(h["text"])
            text = " ".join(h["text"].split())
            if not text and not body:
                continue                          # 머리글도 칸 글도 없는 빈 칸
            shown = (text[:20] + "…" if len(text) > 20 else text) or "(빈 머리글)"
            is_skip = bool(hk) and any(w == hk or w in hk for w in skip)
            entry["skip_cols" if is_skip else "unknown_cols"].append(OrderedDict(c=h["c"], header=shown))
            why, cat = ("검토에 쓰지 않아 읽지 않음", "skip") if is_skip else ("모르는 칸: 읽지 않음, 확인 필요", "warn")
            self.label(cell_loc(t, h), f"{name}의 '{shown}' 칸 머리글 — {why}", cat)
            for x in body:
                last = min(x["r"] + x["rs"], t["rows"]) - 1
                where = f"{x['r'] + 1}~{last + 1}행" if last > x["r"] else f"{x['r'] + 1}행"
                self.label(cell_loc(t, x), f"{name} {where} · '{shown}' — {why}", cat)

    def read_rows(self, role, t, cols, name, cite=()):
        """역할 표의 행들. cite 에 든 칸(위 문서를 가리키는 칸)은 'cite' 이름표, 나머지는 'list' 이름표"""
        rows = []
        cn = CFG["column_names"]
        for r in range(1, t["rows"]):
            if is_group_row(t, r):
                x = row_cells(t, r)[0]
                rows.append(OrderedDict(row=r + 1, group=x["text"], loc=cell_loc(t, x)))
                self.label(cell_loc(t, x), f"{name} {r + 1}행 — 구분행", "list")
                continue
            row = OrderedDict(row=r + 1, locs=OrderedDict())    # locs: 칸 열쇠 → 그 칸 자리(체크가 근거 자리로 쓴다)
            for key, c in cols.items():
                x = cell_at(t, r, c)
                text = x["text"] if x else ""
                row[key] = text
                if x:
                    row["locs"][key] = cell_loc(t, x)
                if key in ("id", "ds"):
                    row[key + "_ids"] = iu.ids_in(text)
                if key == "rq":
                    row["rq_ids"] = iu.rq_list(text)
                    row["rq_tbd"] = iu.has_tbd(text) and not row["rq_ids"]
                if key == "date":
                    row["date_norm"] = iu.parse_date(text)
                if key == "version":
                    row["version_norm"] = iu.parse_version(text)
                # 여러 줄을 합친 칸: 값은 줄마다 담고, 이름표는 첫 줄에서 'a~b행' 으로 한 번만
                first = max(x["r"], 1) if x else r
                if x is None or r != first:
                    continue
                last = min(x["r"] + x["rs"], t["rows"]) - 1
                where = f"{first + 1}~{last + 1}행" if last > first else f"{r + 1}행"
                meaning = ""
                if key == "rq":
                    meaning = (" → 요구사항 " + ", ".join(row["rq_ids"]) if row["rq_ids"]
                               else " → TBD" if row["rq_tbd"] else " → (요구사항 ID 없음)")
                elif key in ("date", "version"):
                    meaning = " → " + (row[key + "_norm"] or "(읽지 못함)")
                self.label(cell_loc(t, x), f"{name} {where} · {cn.get(key, key)}{meaning}",
                           "cite" if key in cite else "list")
            rows.append(row)
        return rows

    # 항목 사전 ---------------------------------------------------------
    def read_items(self):
        kind = self.m["kind"]
        item_word = CFG["kind"]["item_name"]
        heads = [i for i, b in enumerate(self.blocks) if b["type"] == "heading"]
        for n, hi in enumerate(heads):
            h = self.blocks[hi]
            name, id_ = iu.read_title(h["text"])
            if not id_:
                continue
            what = item_word["AN"] if id_.startswith("RQ-") else item_word["DS"]
            end = heads[n + 1] if n + 1 < len(heads) else len(self.blocks)
            table = next((b for b in self.blocks[hi + 1:end]
                          if b["type"] == "table" and b["loc"] not in self.role_of), None)
            it = OrderedDict(id=id_, kind=iu.kind_of(id_), what=what, name=name, number=h["number"],
                             section_loc=h["loc"], table=None, table_name=None, table_name_en=None, table_name_loc=None, name_how=None,
                             fields=OrderedDict(), source=None, extra_rows=[])
            if id_ in self.m["items"]:
                self.m["items"][id_]["dup"] = self.m["items"][id_].get("dup", 1) + 1
                self.label(h["loc"], f"{what} {id_} 의 장절 제목이 또 나옴 — 첫 장절만 씀", "warn")
                continue
            sec = self.sec_by_loc[h["loc"]]
            up = self.sec_by_number.get(sec["parent"]) if sec["parent"] else None
            it["parent"] = up["number"] if up else None
            it["parent_name"] = up["name"] if up else None
            self.label(h["loc"], f"{what} {id_} 의 장절 제목 · 이름 '{name}'"
                       + (f" · 위 장절 '{up['number']} {up['name']}'" if up else ""), "item")
            if table is not None:
                self.read_item_table(it, table, kind)
            self.m["items"][id_] = it

    def read_item_table(self, it, t, kind):
        """항목 표를 '라벨 칸 → 같은 줄 바로 오른쪽 값 칸'으로 읽는다.
        - 값 칸 안에 표가 있으면 그 표의 줄들도 칸 값(tables)에 담는다.
        - 이렇게 읽지 못한 줄(하위 표, 아래로 적은 값 등)은 extra_rows 에 줄 그대로 보관한다.
        - 이름은 종류마다 정한 이름 칸에서, 없으면 첫 줄 첫 라벨 옆 칸에서 읽는다."""
        id_ = it["id"]
        it["table"] = t["loc"]
        self.role_of[t["loc"]] = "item"
        self.label(t["loc"], f"{it['what']} {id_} 의 항목 표", "item")
        styled = any(is_label_cell(x) for x in t["cells"])
        is_lab = (lambda x: is_label_cell(x)) if styled else (lambda x: x["c"] == 0 and t["cols"] >= 2)
        src_words = [K(w) for w in CFG["items"]["source_labels"]]
        used = set()                              # 칸 이름·값으로 읽은 칸(시작 자리)
        for r in range(t["rows"]):
            cells = row_cells(t, r)
            for j, x in enumerate(cells):
                if not is_lab(x) or j + 1 >= len(cells):
                    continue
                v = cells[j + 1]
                if styled and is_label_cell(v):
                    continue
                key = x["text"].strip()
                if key in it["fields"]:
                    continue
                f = OrderedDict(text=v["text"], loc=cell_loc(t, v), label_loc=cell_loc(t, x))
                tb = cell_tables(v)
                if tb:
                    f["tables"] = tb
                it["fields"][key] = f
                used |= {(x["r"], x["c"]), (v["r"], v["c"])}
                self.label(cell_loc(t, x), f"{id_} 항목 표의 칸 이름 '{key}'", "field")
                more = f" (+칸 안 표 {len(tb)}개)" if tb else ""
                if K(key) in src_words:
                    rq = iu.rq_list(v["text"])
                    if not v["text"].strip():
                        state, meaning = "빈칸", " → (빈칸)"
                    elif iu.has_tbd(v["text"]) and not rq:
                        state, meaning = "TBD", " → TBD"
                    else:
                        state = "있음"
                        meaning = " → 요구사항 " + ", ".join(rq) if rq else " → (요구사항 ID 없는 글)"
                    it["source"] = OrderedDict(text=v["text"], loc=cell_loc(t, v), rq_ids=rq, state=state)
                    self.label(cell_loc(t, v), f"{id_} 의 출처{meaning}{more}", "source")
                else:
                    self.label(cell_loc(t, v), f"{id_} 의 '{key}'{more}", "field")
        self.read_item_name(it, t, is_lab)
        # 칸 이름·값으로 읽지 못한 칸이 남은 줄은 줄 그대로 보관한다
        for r in range(t["rows"]):
            cells = row_cells(t, r)
            texts = [" ".join(x["text"].split()) for x in cells]
            if not any(texts) or all((x["r"], x["c"]) in used or not x["text"].strip() for x in cells):
                continue
            first = next((x for x in cells if x["r"] == r), cells[0])
            it["extra_rows"].append(OrderedDict(r=r, cells=texts, loc=cell_loc(t, first)))
            for x in cells:
                if x["r"] == r and x["text"].strip() and (x["r"], x["c"]) not in used:
                    self.label(cell_loc(t, x), f"{id_} 항목 표 {r}행 — 칸 이름으로 못 읽어 줄 그대로 보관", "none")

    def read_item_name(self, it, t, is_lab):
        id_ = it["id"]
        names = CFG["items"]["name_labels"]
        key = it["kind"] if it["kind"] in names else ("AN" if id_.startswith("RQ-") else None)

        def field_by(words):
            ws = [K(w) for w in words]
            return next(((k, f) for k, f in it["fields"].items() if K(k) in ws), None)
        hit = field_by(names[key]) if key else None
        if hit:
            it["table_name"], it["name_how"] = hit[1]["text"], f"'{hit[0]}' 칸"
            loc = hit[1]["loc"]
        else:
            cells = row_cells(t, 0)
            j = next((i for i, x in enumerate(cells) if is_lab(x)), None)
            if j is None or j + 1 >= len(cells) or is_lab(cells[j + 1]):
                return
            it["table_name"], it["name_how"] = cells[j + 1]["text"], "첫 라벨 옆 칸"
            loc = cell_loc(t, cells[j + 1])
        it["table_name_loc"] = loc
        self.label(loc, f"{id_} 의 이름({it['name_how']})", "item")
        en = CFG["items"]["name_en_labels"].get(it["kind"])
        hit = field_by(en) if en else None
        if hit:
            it["table_name_en"] = hit[1]["text"]
            self.label(hit[1]["loc"], f"{id_} 의 영문 이름('{hit[0]}' 칸)", "item")

    # 그 밖의 표 --------------------------------------------------------
    # 목차 ---------------------------------------------------------------
    def read_toc(self):
        """첫 장절 앞에서 '목차' 칸이 있는 표를 찾아, 칸 글을 줄마다 '번호 제목 <탭> 쪽' 으로 읽는다.
        '<제목 차례>' 같은 구간 표시가 있으면 제목 구간의 줄만 읽는다(표·그림 차례는 뺀다)."""
        labels = [K(w) for w in CFG["toc"]["labels"]]
        marks = [K(w) for w in CFG["toc"]["heading_marks"]]
        t = next((b for b in self.front() if b["type"] == "table"
                  and any(K(c["text"]) in labels for c in b["cells"])), None)
        if t is None:
            return
        self.role_of[t["loc"]] = "toc"
        entries, lines, in_heads = [], 0, True
        for c in t["cells"]:
            for line in c["text"].split("\n"):
                lines += 1
                mk = iu.RE_TOC_MARK.match(line)
                if mk:
                    in_heads = any(w in K(mk.group(1)) for w in marks)
                    continue
                m = iu.RE_TOC_LINE.match(line)
                if m and in_heads:
                    entries.append(OrderedDict(number=m.group(1), level=m.group(1).count(".") + 1,
                                               title=m.group(2).strip(), page=int(m.group(3)),
                                               loc=cell_loc(t, c)))
        depth = max((e["level"] for e in entries), default=0)
        self.m["toc"] = OrderedDict(loc=t["loc"], lines=lines, entries=entries, depth=depth)
        self.label(t["loc"], f"목차 표 — 제목 줄 {len(entries)}개 · 깊이 {depth}단계", "role")

    # 참고문헌 번호 --------------------------------------------------------
    def read_refs(self):
        """본문 문단 가운데 첫머리가 '[01]' 꼴(두 자리 번호)인 것 — 공통-04 가 [01]부터 이어지는지 본다"""
        for b in self.blocks:
            if b["type"] != "paragraph":
                continue
            mm = iu.RE_REF.match(b["text"])
            if mm:
                self.m["refs"].append(OrderedDict(num=int(mm.group(1)), loc=b["loc"], text=b["text"]))
                self.label(b["loc"], f"참고문헌 번호 [{mm.group(1)}]", "info")

    # 식별자 형식 표 --------------------------------------------------------
    def read_id_format(self):
        """'식별자 부여' 장절 아래 표에서 '식별자 형식' 칸 옆 칸의 글(공통-07). 키-값 표라 역할 표처럼 머리글로 찾지 않는다"""
        spec = CFG["id_format"]
        labels = [K(w) for w in spec["labels"]]
        for t, sec, _, _ in self.tables_with_context():
            if t["loc"] in self.role_of or not sec or not any(words_hit(w, K(sec["text"])) for w in spec["section_words"]):
                continue
            for r in range(t["rows"]):
                cells = row_cells(t, r)
                for j, x in enumerate(cells[:-1]):
                    if K(x["text"]) in labels:
                        v = cells[j + 1]
                        self.role_of[t["loc"]] = "id_format"
                        self.m["id_format"] = OrderedDict(loc=t["loc"], section=sec["number"], text=v["text"], text_loc=cell_loc(t, v))
                        self.label(t["loc"], "표 역할: 식별자 형식 표", "role")
                        self.label(cell_loc(t, v), "식별자 형식 → " + " ".join(v["text"].split()), "info")
                        return

    # 문서 전체 훑기 -------------------------------------------------------
    def scan_text(self):
        """문서 전체 글을 훑어 공통-06·07·18 이 쓸 자리를 모은다(체크는 문서 지도만 보므로).
        tbd            TBD 표시 [{loc, section, where, text}] — 장절 제목·본문 문단·표 칸. 첫 장절 앞 표·목차 표·개정이력은 뺀다
                       where 는 '장절 제목' / '본문' / 표 칸이면 그 행 첫 칸(첫 열이면 머리글)의 글
        template_marks 양식 그대로인 곳 [{loc, section, where, text}] — 양식 안내 글귀가 남은 문단·표(표마다 첫 곳), 양식 예시 표
                       (예시 낱말이 든 표, 본문 칸이 파란 글씨뿐인 표)
        id_marks       식별자처럼 보이는 글 [{text, loc, n, glued}] — 서로 다른 글마다 처음 자리와 나온 수. glued = 앞에 영문자가 붙음
        color_marks    양식 안내 글자색(파란 글씨) [{loc, section, where, why, text}] — 문서 전체(표지·목차·개정이력 포함).
                       text 는 파란 글씨만. why 는 'TBD' / '양식 안내 글' / '양식 예시 표'(표 하나로 셈) / '그 밖'.
                       where 는 tbd 와 같되 라벨 칸이면 '라벨 칸', 파란 글씨뿐인 표는 '표 전체'
        id_concat      식별자가 구분자 없이 이어진 곳 [{loc, section, where, text, parts}] — 목차 표는 뺀다(장절 제목과 겹침)
        section 은 가장 가까운 앞 장절 번호(첫 장절 앞이면 '')."""
        marks = [re.compile(x) for x in CFG["scan"]["unwritten_marks"]]
        examples = {w.lower() for w in CFG["scan"]["example_words"]}
        tcolors = {c.upper() for c in CFG["scan"]["template_colors"]}
        ids = OrderedDict()
        st = {"sec": "", "front": True}

        def mark_of(text):
            return next((mm.group(0) for p in marks for mm in [p.search(text or "")] if mm), "")

        def see(text, loc):
            for mm in iu.RE_CAND.finditer(text):
                note(mm.group(1), loc, False)
            for mm in iu.RE_GLUED.finditer(text):
                note(mm.group(0), loc, True)

        def note(x, loc, glued):
            if x in ids:
                ids[x]["n"] += 1
            else:
                ids[x] = OrderedDict(text=x, loc=loc, n=1, glued=glued)

        def tbd(text, loc, where):
            for mm in iu.RE_TBD.finditer(text):
                self.m["tbd"].append(OrderedDict(loc=loc, section=st["sec"], where=where, text=mm.group(0)))

        def concat(text, loc, where):
            for mm in iu.RE_CONCAT.finditer(text):
                self.m["id_concat"].append(OrderedDict(loc=loc, section=st["sec"], where=where, text=mm.group(0),
                                                       parts=RE_ID_PART.findall(mm.group(0))))

        def blue_of(x):
            """블록·칸의 파란 글씨(공백 하나로 이음)"""
            return " ".join(" ".join(t for t, c in x.get("colors") or [] if c in tcolors).split())

        def color(x, loc, where):
            blue = blue_of(x)
            if blue:
                why = "TBD" if iu.has_tbd(blue) else "양식 안내 글" if mark_of(blue) else "그 밖"
                self.m["color_marks"].append(OrderedDict(loc=loc, section=st["sec"], where=where, why=why, text=blue))

        def blue_only(t):
            """둘째 행부터의 칸(라벨 칸 뺌)에 파란 글씨가 있고 그 밖 글은 TBD 뿐인 표 → 그 칸들의 파란 글씨(100자까지), 아니면 ''.
            파란 글씨도 TBD 뿐이면 예시가 아니라 안 채운 칸이므로 '' (칸마다 TBD 로 센다)"""
            blue = []
            for x in t["cells"]:
                if x["r"] < 1 or is_label_cell(x):
                    continue
                rest = "".join(s for s, c in x.get("colors") or [[x["text"], None]] if c not in tcolors)
                if iu.RE_TBD.sub("", rest).strip():
                    return ""
                blue += [blue_of(x)] if blue_of(x) else []
            if not re.sub(r"[\s()\[\]\-.,:·/]+", "", iu.RE_TBD.sub("", " ".join(blue))):
                return ""
            return " ".join(blue)[:100]

        def table(t, form):
            mk = None
            blue = blue_only(t)
            if blue:
                self.m["color_marks"].append(OrderedDict(loc=t["loc"], section=st["sec"], where="표 전체", why="양식 예시 표", text=blue))
            for x in t["cells"]:
                loc = cell_loc(t, x)
                lab = " ".join((cell_text(t, x["r"], 0) if x["c"] > 0 else cell_text(t, 0, x["c"])).split())[:20] or "표"
                see(x["text"], loc)
                concat(x["text"], loc, lab)
                if not form:
                    tbd(x["text"], loc, lab)
                if not blue:
                    color(x, loc, "라벨 칸" if is_label_cell(x) else lab)
                if mk is None:
                    w = mark_of(x["text"])
                    if w:
                        mk = (loc, w)
                for ch in x["children"]:
                    if ch["type"] == "table":
                        table(ch, form)
            if mk:
                self.m["template_marks"].append(OrderedDict(loc=mk[0], section=st["sec"], where="양식 안내 글", text=mk[1]))
                return
            hit = sorted({x["text"].strip().lower() for x in t["cells"]} & examples)
            if len(hit) >= CFG["scan"]["example_min"]:
                self.m["template_marks"].append(OrderedDict(loc=t["loc"], section=st["sec"], where="양식 예시 표", text=", ".join(hit)))
            elif blue:
                self.m["template_marks"].append(OrderedDict(loc=t["loc"], section=st["sec"], where="양식 예시 표", text="파란 글씨뿐: " + blue[:30]))
        for b in self.blocks:
            if b["type"] == "heading":
                st["sec"], st["front"] = b["number"], False
                tbd(b["text"], b["loc"], "장절 제목")
                see(b["text"], b["loc"])
                concat(b["text"], b["loc"], "장절 제목")
                color(b, b["loc"], "장절 제목")
            elif b["type"] == "paragraph":
                tbd(b["text"], b["loc"], "본문")
                see(b["text"], b["loc"])
                concat(b["text"], b["loc"], "본문")
                color(b, b["loc"], "본문")
                w = mark_of(b["text"])
                if w:
                    self.m["template_marks"].append(OrderedDict(loc=b["loc"], section=st["sec"], where="양식 안내 글", text=w))
            elif b["type"] == "table":
                role = self.role_of.get(b["loc"])
                if role == "toc":
                    for x in b["cells"]:
                        see(x["text"], cell_loc(b, x))
                        color(x, cell_loc(b, x), "목차")
                    continue
                table(b, st["front"] or role == "revision")
        self.m["id_marks"] = list(ids.values())

    # 용어 훑기 -----------------------------------------------------------
    def scan_terms(self):
        """공통-13 이 후보로 낼 재료. 장절 제목·본문 문단·표 칸(목차 표는 장절 제목과 겹쳐 뺌)을 훑는다.
        variants  영문 낱말열(과 그 안의 낱말 하나하나)을 공백·하이픈을 지우고 소문자로 만든 꼴이 같은데 원래 표기가 둘 이상인 묶음
                  [{key, forms: [{text, n, places}]}] — 식별자와 min_len 글자 미만은 뺀다
        units     숫자 단위마다 붙여 쓴 것(3초)·띄어 쓴 것(3 초) [{unit, attached: {n, sample, places}, spaced: {...}}]
        synonyms  설정 동의어 묶음마다 문서에 나온 말 [{terms: [{text, n, places}]}]
        words     살펴본 영문 낱말 꼴(공백·하이픈·대소문자 무시) 수
        places 는 [{loc, section}] — 처음 나온 자리부터 places 개까지(같은 자리는 한 번)"""
        spec = CFG["terms"]
        units = spec["units"]
        re_unit = re.compile(r"(?<![0-9.])([0-9]+(?:\.[0-9]+)?)( ?)(" + "|".join(re.escape(u) for u in units) + r")(?![A-Za-z가-힣])")
        variants = OrderedDict()
        ustore = OrderedDict((u, OrderedDict(unit=u, attached=OrderedDict(n=0, sample="", places=[]),
                                            spaced=OrderedDict(n=0, sample="", places=[]))) for u in units)
        syn = [[OrderedDict(text=w, n=0, places=[]) for w in g] for g in spec["synonyms"]]
        st = {"sec": ""}

        def add(x, loc, n=1):
            x["n"] += n
            if len(x["places"]) < spec["places"] and all(p["loc"] != loc for p in x["places"]):
                x["places"].append(OrderedDict(loc=loc, section=st["sec"]))

        def see(text, loc):
            for mm in RE_ENG_RUN.finditer(text):
                run = mm.group(0)
                words = run.split(" ")
                for s in ([run] + words) if len(words) > 1 else [run]:
                    key = re.sub(r"[ -]", "", s).lower()
                    if len(key) >= spec["min_len"] and not RE_ID_FULL.fullmatch(s):
                        add(variants.setdefault(key, OrderedDict()).setdefault(s, OrderedDict(text=s, n=0, places=[])), loc)
            for mm in re_unit.finditer(text):
                u = ustore[mm.group(3)]["spaced" if mm.group(2) else "attached"]
                u["sample"] = u["sample"] or mm.group(0)
                add(u, loc)
            for g in syn:
                for x in g:
                    c = text.count(x["text"])
                    if c:
                        add(x, loc, c)

        def table(t):
            for x in t["cells"]:
                see(x["text"], cell_loc(t, x))
                for ch in x["children"]:
                    if ch["type"] == "table":
                        table(ch)
        for b in self.blocks:
            if b["type"] == "heading":
                st["sec"] = b["number"]
                see(b["text"], b["loc"])
            elif b["type"] == "paragraph":
                see(b["text"], b["loc"])
            elif b["type"] == "table" and self.role_of.get(b["loc"]) != "toc":
                table(b)
        self.m["terms"] = OrderedDict(
            words=len(variants),
            variants=[OrderedDict(key=k_, forms=list(fs.values())) for k_, fs in variants.items() if len(fs) > 1],
            units=[u for u in ustore.values() if u["attached"]["n"] or u["spaced"]["n"]],
            synonyms=[OrderedDict(terms=[x for x in g if x["n"]]) for g in syn if any(x["n"] for x in g)])

    # 종류별 장 -----------------------------------------------------------
    def read_kind_sections(self):
        """종류코드마다 그 종류 항목을 묶는 장절. ① 제목 끝에 '(FR)' 처럼 코드를 적은 장절,
        없으면 ② 그 종류 항목이 가장 많이 든 장(1단계). 그 장절 밖에 있는 항목도 적는다."""
        own = CFG["kind"]["own_prefix"].get(self.m["kind"] or "", "")
        if not own:
            return
        mine = [x for x in self.m["items"].values() if x["id"].startswith(own + "-")]
        codes = list(dict.fromkeys([s["group"] for s in self.m["sections"] if s["group"]] + [x["kind"] for x in mine]))
        for code in codes:
            its = [x for x in mine if x["kind"] == code]
            sec = next((s for s in self.m["sections"] if s["group"] == code), None)
            if sec:
                how = f"제목 끝의 '({code})'"
            else:
                tops = [x["number"].split(".")[0] for x in its]
                top = max(dict.fromkeys(tops), key=tops.count)
                sec = self.sec_by_number[top]
                how = f"그 종류 항목이 든 장 ({len(its)}개 중 {tops.count(top)}개)"
            outside = [x["id"] for x in its if not x["number"].startswith(sec["number"] + ".")]
            self.m["kind_sections"][code] = OrderedDict(
                code=code, number=sec["number"], name=sec["name"], loc=sec["loc"], how=how,
                count=len(its), outside=outside)
            self.label(sec["loc"], f"종류별 장 — {code} 항목 {len(its)}개 ({how})"
                       + (f" · 이 장 밖에 {len(outside)}개" if outside else ""), "info")

    def mark_other_tables(self):
        cite = [K(w) for w in CFG["trace"]["cite_columns"]]
        for t, sec, _, _ in self.tables_with_context():
            if t["loc"] in self.role_of:
                continue
            col = next((x for x in row_cells(t, 0) if any(w in K(x["text"]) for w in cite)), None)
            if col is not None:
                # 목록 표처럼 행마다 '관련 요구사항' 칸을 읽는다. 표 이름은 바로 앞 장절 이름(예: '화면 목록')
                sec_name = iu.read_title(sec["text"])[0] if sec else ""
                name = sec_name or "그 밖의 표"
                self.label(t["loc"], "'관련 요구사항' 칸이 있는 그 밖의 표 — 이 칸의 요구사항도 인용으로 읽는다",
                           "role")
                self.label(cell_loc(t, col), "인용으로 읽는 '관련 요구사항' 칸", "head")
                rows = self.read_rows("other", t, {"rq": col["c"]}, name, ["rq"])
                self.m["other_tables"].append(OrderedDict(loc=t["loc"], section=sec["number"] if sec else "",
                                                          name=name, cite_col=col["c"], rows=rows))
            else:
                self.m["unknown_tables"].append(OrderedDict(
                    loc=t["loc"], section=sec["number"] if sec else "", section_name=iu.read_title(sec["text"])[0] if sec else "",
                    rows=t["rows"], cols=t["cols"],
                    header=[" ".join(x["text"].split())[:20] for x in row_cells(t, 0)][:4],
                    picture_only=picture_only(t)))
                self.label(t["loc"], "알아본 역할 없음", "none")

    # 요약 ---------------------------------------------------------------
    def summarize(self):
        items = self.m["items"].values()
        own = CFG["kind"]["own_prefix"].get(self.m["kind"] or "", "")
        mine = [x for x in items if own and x["id"].startswith(own + "-")]
        states = OrderedDict()
        for x in mine:
            st = ("항목 표 없음" if x["table"] is None else "출처 칸 없음" if x["source"] is None
                  else x["source"]["state"])
            states[st] = states.get(st, 0) + 1
        self.m["summary"] = OrderedDict(
            sections=len(self.m["sections"]),
            tables=sum(1 for b in self.blocks if b["type"] == "table"),
            roles_found=len(self.m["tables"]),
            roles_missing=sum(1 for x in self.m["missing"] if not x["optional"]),
            items=len(mine),
            items_with_table=sum(1 for x in mine if x["table"]),
            items_extra_rows=sum(len(x["extra_rows"]) for x in mine),
            source_states=states,
        )


def build_map(doc, filename):
    """읽기 결과(convert 의 반환값)와 파일 이름 → 문서 지도"""
    return MapBuilder(doc, filename).build()


# ---------------------------------------------------------------- 짝 문서
def defined_rq(m):
    """기본설계서에 있는 요구사항 — 장절 제목·요구사항 목록·추적성 표 어디든"""
    out = {i for i in m["items"] if i.startswith("RQ-")}
    for key in ("item_list", "an_trace"):
        for r in m["lists"].get(key, []):
            out |= {i for i in r.get("id_ids", []) + r.get("rq_ids", []) if i.startswith("RQ-")}
    return out


def cited_rq(m):
    """상세설계서가 인용한 요구사항 — 항목 표 출처·목록의 관련 요구사항·부록 A·그 밖의 표의 관련 요구사항"""
    out = set()
    for it in m["items"].values():
        if it.get("source"):
            out |= set(it["source"]["rq_ids"])
    for rows in list(m["lists"].values()) + [o["rows"] for o in m["other_tables"]]:
        for r in rows:
            out |= set(r.get("rq_ids", []))
    return out


def link_pairs(maps):
    """함께 넣은 문서들 가운데 기본설계서 ↔ 상세설계서 짝을 찾아 m['pair'] 에 적는다.
    ① 파일 이름의 문서명이 같거나 ② 상세설계서가 인용한 요구사항이 그 기본설계서에 있으면 짝 후보.
    문서명이 같은 것을 먼저, 그다음 겹치는 요구사항이 많은 것을 고른다."""
    for m in maps:
        m["pair"] = None
        if m["kind"] not in ("AN", "DS"):
            continue
        best, best_key = None, None
        for o in maps:
            if o is m or o["kind"] not in ("AN", "DS") or o["kind"] == m["kind"]:
                continue
            an, ds = (m, o) if m["kind"] == "AN" else (o, m)
            same = bool(K(m["file"]["title"]) and K(m["file"]["title"]) == K(o["file"]["title"]))
            cited = cited_rq(ds)
            hit = len(cited & defined_rq(an))
            if not (same or hit):
                continue
            key = (same, hit)
            if best_key is None or key > best_key:
                why = []
                if same:
                    why.append(f"파일 이름의 문서명 '{m['file']['title']}'이 같음")
                if cited:
                    why.append(f"상세설계서가 인용한 요구사항 {len(cited)}개 중 {hit}개가 기본설계서에 있음")
                best, best_key = OrderedDict(name=o["file"]["name"], docno=o["file"]["docno"],
                                             title=o["file"]["title"], how=" · ".join(why)), key
        m["pair"] = best
    return maps
