"""가짜 견본 HWPX 만들기.

실제 설계서와 '구조'만 같고 내용은 지어낸 기본설계서·상세설계서 한 쌍을 만든다.
회사 문서 없이 시험·시연할 때 쓴다. 한글 프로그램에서 열리는 것까지는 보장하지 않고,
이 프로젝트의 읽기(qmo.hwpx)가 읽을 수 있는 최소한의 HWPX 꼴만 갖춘다.

구조는 reference/09_체크별_로직.md 의 설명을 따랐다.
- 기본설계서: 요구사항 목록 표, `이름 [ID: RQ-…]` 장절과 요구사항 항목 표, 요구사항 추적성 표
- 상세설계서: 상세설계 목록, 컴포넌트 목록, 시퀀스 목록, `이름 [ID: DS-…]` 장절과 설계 항목 표, 부록 A
"""
import argparse
import os
import zipfile
from xml.sax.saxutils import escape

NS_HH = "http://www.hancom.co.kr/hwpml/2011/head"
NS_HC = "http://www.hancom.co.kr/hwpml/2011/core"
NS_HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
NS_HS = "http://www.hancom.co.kr/hwpml/2011/section"
NS_OPF = "http://www.idpf.org/2007/opf/"

LABEL_BG = "#D9D9D9"

HEADER = f"""<?xml version="1.0" encoding="UTF-8"?>
<hh:head xmlns:hh="{NS_HH}" xmlns:hc="{NS_HC}">
 <hh:refList>
  <hh:borderFills>
   <hh:borderFill id="1"><hh:fillBrush><hc:winBrush faceColor="none"/></hh:fillBrush></hh:borderFill>
   <hh:borderFill id="2"><hh:fillBrush><hc:winBrush faceColor="{LABEL_BG}"/></hh:fillBrush></hh:borderFill>
  </hh:borderFills>
  <hh:charProperties>
   <hh:charPr id="0" height="1000"/>
   <hh:charPr id="1" height="1000"><hh:bold/></hh:charPr>
  </hh:charProperties>
  <hh:paraProperties>
   <hh:paraPr id="0"/>
   <hh:paraPr id="1"><hh:heading type="OUTLINE" idRef="0" level="0"/></hh:paraPr>
   <hh:paraPr id="2"><hh:heading type="OUTLINE" idRef="0" level="1"/></hh:paraPr>
   <hh:paraPr id="3"><hh:heading type="OUTLINE" idRef="0" level="2"/></hh:paraPr>
   <hh:paraPr id="4"><hh:heading type="OUTLINE" idRef="0" level="3"/></hh:paraPr>
  </hh:paraProperties>
  <hh:styles>
   <hh:style id="0" name="바탕글"/>
   <hh:style id="1" name="개요 1"/>
   <hh:style id="2" name="개요 2"/>
   <hh:style id="3" name="개요 3"/>
   <hh:style id="4" name="개요 4"/>
  </hh:styles>
 </hh:refList>
</hh:head>
"""

CONTENT_HPF = f"""<?xml version="1.0" encoding="UTF-8"?>
<opf:package xmlns:opf="{NS_OPF}">
 <opf:manifest><opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/></opf:manifest>
 <opf:spine><opf:itemref idref="section0"/></opf:spine>
</opf:package>
"""


def _p(text, para=0, bold=False):
    run = f'<hp:run charPrIDRef="{1 if bold else 0}"><hp:t>{escape(text)}</hp:t></hp:run>'
    return f'<hp:p paraPrIDRef="{para}" styleIDRef="{para}">{run}</hp:p>'


def _cell(spec, r, c):
    if isinstance(spec, str):
        spec = {"text": spec}
    label = spec.get("label", False)
    rs, cs = spec.get("rs", 1), spec.get("cs", 1)
    paras = "".join(_p(line, bold=label) for line in (spec.get("text") or "").split("\n"))
    return (f'<hp:tc borderFillIDRef="{2 if label else 1}"><hp:subList>{paras}</hp:subList>'
            f'<hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="{cs}" rowSpan="{rs}"/></hp:tc>')


def _table(rows):
    """rows: 행마다 칸 목록. 칸은 글 또는 {'text','label','rs','cs'}. 병합으로 덮인 자리는 None."""
    ncol = max(sum((x.get("cs", 1) if isinstance(x, dict) else 1) for x in row if x is not None) for row in rows)
    trs = []
    for r, row in enumerate(rows):
        tcs, c = [], 0
        for spec in row:
            if spec is None:
                c += 1
                continue
            tcs.append(_cell(spec, r, c))
            c += spec.get("cs", 1) if isinstance(spec, dict) else 1
        trs.append("<hp:tr>" + "".join(tcs) + "</hp:tr>")
    tbl = f'<hp:tbl rowCnt="{len(rows)}" colCnt="{ncol}">' + "".join(trs) + "</hp:tbl>"
    return f'<hp:p paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0">{tbl}</hp:run></hp:p>'


def build_hwpx(path, elements):
    """elements: ('h', 단계, 글) / ('p', 글) / ('t', rows) / ('raw', 문단 XML) 의 목록 → HWPX 파일"""
    body = []
    for e in elements:
        if e[0] == "h":
            body.append(_p(e[2], para=e[1]))
        elif e[0] == "p":
            body.append(_p(e[1]))
        elif e[0] == "t":
            body.append(_table(e[1]))
        elif e[0] == "raw":                       # 원문 XML 그대로(시험용 경계 사례)
            body.append(e[1])
    section = f'<?xml version="1.0" encoding="UTF-8"?>\n<hs:sec xmlns:hs="{NS_HS}" xmlns:hp="{NS_HP}">' + "".join(body) + "</hs:sec>"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/hwp+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("Contents/header.xml", HEADER)
        z.writestr("Contents/content.hpf", CONTENT_HPF)
        z.writestr("Contents/section0.xml", section)
    return path


def L(text):
    """라벨 칸(회색 배경 + 굵게)"""
    return {"text": text, "label": True}


AN_NAME = "XYZ-AN-001_가상 예약 기능_기본설계서_v1.0.hwpx"
DS_NAME = "XYZ-DS-001_가상 예약 기능_상세설계서_v0.3.hwpx"

RQ = [("RQ-FR-RS-BK-001", "예약 요청 접수", "사용자가 시설 예약을 요청하면 요청을 접수하고 접수 번호를 알려 주어야 한다."),
      ("RQ-FR-RS-BK-002", "예약 취소", "사용자는 이용일 하루 전까지 예약을 취소할 수 있어야 한다."),
      ("RQ-FR-RS-BK-003", "예약 현황 조회", "관리자는 날짜별 예약 현황을 조회할 수 있어야 한다.")]


def front(docno, kind_name, made, revised, rev_rows):
    """표지(사업명·문서명·문서번호·제정일자·개정일자)와 개정이력 표 — 실제 문서처럼 첫 장절 앞에 둔다.
    날짜·버전 꼴을 일부러 섞는다(2025.10.29. / 2026. 09. 18 / v1.0 / v.1.0)."""
    return [("p", "가상 예약 시스템 구축 사업"), ("p", f"가상 예약 기능 {kind_name}"),
            ("p", f"문서번호: {docno}"), ("p", f"제정일자: {made}"), ("p", f"개정일자: {revised}"),
            ("t", [[L("날짜"), L("버전"), L("내용"), L("작성자")], *[[d, v, c, "작성자A"] for d, v, c in rev_rows]])]


def toc_table(body):
    """본문 장절로 목차 표를 만든다 — 실제 문서처럼 '목 차' 칸과 '<제목 차례>' 아래 '번호. 제목<탭>쪽' 줄들"""
    counter, lines, page = [0] * 10, ["<제목 차례>"], 3
    for e in body:
        if e[0] == "h":
            lvl = e[1]
            counter[lvl - 1] += 1
            counter[lvl:] = [0] * (len(counter) - lvl)
            lines.append(".".join(str(n) for n in counter[:lvl]) + f". {e[2]}\t{page}")
            page += 1 if lvl <= 2 else 0
    return ("t", [[""], [L("목     차")], ["\n".join(lines)]])


def basic_elements():
    body = basic_body()
    return [*front("XYZ-AN-001", "기본설계서", "2025.10.29.", "2026. 09. 18",
                   [("2025. 10. 29.", "v0.9", "초안 작성"), ("2026. 09. 18", "v.1.0", "검토 의견 반영")]),
            toc_table(body), *body]


def basic_body():
    els = [("h", 1, "개요"), ("p", "이 문서는 가상 예약 기능의 기본설계서이다(시험용 가짜 문서)."),
           ("h", 2, "구성"), ("t", [[L("모듈명"), L("역할")], ["예약 접수", "예약 요청을 받는다"]]),
           ("h", 1, "가상 예약 기능 요구사항"),
           ("h", 2, "요구사항 목록"),
           ("p", "< 요구사항 목록 >"),
           ("t", [[L("식별자(ID)"), L("요구사항 제목"), L("비고")],
                  [{"text": "기능 요구사항(FR)", "cs": 3}],
                  *[[i, n, ""] for i, n, _ in RQ]]),
           ("h", 2, "기능 요구사항 (FR)"),
           ("h", 3, "기능 요구사항 정의")]
    for i, n, d in RQ:
        els += [("h", 4, f"{n} [ID: {i}]"),
                ("t", [[L("요구사항 ID"), i], [L("요구사항명"), n], [L("우선순위"), "상"],
                       [L("출처"), "운영개념기술서 3장"], [L("설명"), d]])]
    els += [("h", 1, "요구사항 추적성"),
            ("t", [[L("출처"), L("기본설계서 식별자"), L("식별자 명")],
                   *[["운영개념기술서 3장", i, n] for i, n, _ in RQ]])]
    return els


def detail_elements():
    body = detail_body()
    return [*front("XYZ-DS-001", "상세설계서", "2026.04.08.", "2026.07.07.",
                   [("2026. 04. 08.", "v0.2", "초안 작성"), ("2026. 07. 07.", "0.3", "검토 의견 반영")]),
            toc_table(body), *body]


def detail_body():
    an_doc = "XYZ-AN-001_가상 예약 기능_기본설계서"
    return [
        ("h", 1, "개요"), ("p", "이 문서는 가상 예약 기능의 상세설계서이다(시험용 가짜 문서)."),
        ("h", 1, "설계 개요"),
        ("h", 2, "상세설계 목록"),
        ("t", [[L("식별자(ID)"), L("상세설계 제목"), L("비고")],
               [{"text": "컴포넌트 설계(SCD)", "cs": 3}],
               ["DS-SCD-RS-BK-001", "예약 요청 수신", ""],
               ["DS-SCD-RS-BK-002", "예약 취소 처리", ""],
               [{"text": "시퀀스 설계(SED)", "cs": 3}],
               ["DS-SED-RS-BK-001", "예약 요청 흐름", ""]]),
        ("h", 1, "컴포넌트 설계"),
        ("h", 2, "컴포넌트 목록"),
        ("t", [[L("컴포넌트 명"), L("설명"), L("함수 목록"), L("관련 요구사항")],
               ["ReservationController", "예약을 받고 취소한다", "예약 요청 수신\n예약 취소 처리", "RQ-FR-RS-BK-001~002"]]),
        ("h", 3, "ReservationController"),
        ("h", 4, "예약 요청 수신 [ID: DS-SCD-RS-BK-001]"),
        ("t", [[L("함수명"), "예약 요청 수신"],
               [L("설명"), "예약 요청을 받아 검증하고 접수 번호를 발급한다."],
               [L("출처"), f"{an_doc} RQ-FR-RS-BK-001"]]),
        ("h", 4, "예약 취소 처리 [ID: DS-SCD-RS-BK-002]"),
        ("t", [[L("함수명"), "예약 취소 처리"],
               [L("설명"), "이용일 하루 전까지의 취소 요청을 처리한다."],
               [L("출처"), "RQ-FR-RS-BK-002"]]),
        ("h", 1, "시퀀스 설계"),
        ("h", 2, "시퀀스 설계 목록"),
        ("t", [[L("ID"), L("시퀀스 명"), L("설명"), L("관련요구사항")],
               ["DS-SED-RS-BK-001", "예약 요청 흐름", "요청이 접수되는 흐름", "TBD"]]),
        ("h", 2, "예약 요청 흐름 [ID: DS-SED-RS-BK-001]"),
        ("t", [[L("시퀀스명"), "예약 요청 흐름"],
               [L("설명"), "사용자 → 예약 관리 → 저장소 순서로 요청이 흐른다."],
               [L("출처"), "TBD"]]),
        ("h", 1, "데이터베이스 설계(TBD)"),
        ("h", 1, "부록 A. 요구사항 추적성"),
        ("t", [[L("상세설계서 식별자"), L("상세설계서 식별자명"), L("기본설계서 식별자"), L("기본설계서 식별자명")],
               ["DS-SCD-RS-BK-001", "예약 요청 수신", "RQ-FR-RS-BK-001", "예약 요청 접수"],
               ["DS-SCD-RS-BK-002", "예약 취소 처리", "RQ-FR-RS-BK-002", "예약 취소"],
               ["DS-SED-RS-BK-001", "예약 요청 흐름", "TBD", ""]]),
    ]


def make_pair(out_dir):
    """가짜 견본 한 쌍을 out_dir 에 만든다 → (기본설계서 경로, 상세설계서 경로)"""
    os.makedirs(out_dir, exist_ok=True)
    an = build_hwpx(os.path.join(out_dir, AN_NAME), basic_elements())
    ds = build_hwpx(os.path.join(out_dir, DS_NAME), detail_elements())
    return an, ds


def main(argv=None):
    ap = argparse.ArgumentParser(description="가짜 견본 HWPX 한 쌍을 만든다(내용은 지어낸 것).")
    ap.add_argument("-o", "--out", default=os.path.join("documents", "샘플"))
    a = ap.parse_args(argv)
    for p in make_pair(a.out):
        print(p)


if __name__ == "__main__":
    main()
