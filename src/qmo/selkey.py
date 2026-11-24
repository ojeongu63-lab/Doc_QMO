"""선별 열쇠 — 브라우저(viewer/ui/select_core.js 의 S.findingKey·S.items)와 같은 열쇠를 파이썬에서 만든다.

선별 파일은 열쇠로 지적을 찾으므로 한 글자라도 다르면 짝이 안 맞는다. 규칙을 바꾸면 양쪽을 함께 고칠 것
(tests/test_select_core.py 가 견본 쌍으로 두 쪽의 열쇠를 견준다).
"""


def finding_key(check_id, f):
    """같은 지적인지 알아보는 이름 — 체크 ID|제목|문구. 자체수정 제안(fix)이 있으면 문구 대신 '수정 전→수정 후'"""
    fix = f.get("fix")
    if fix:
        return f"{check_id}|{f['title']}|{fix['before']}→{fix['after']}"
    return f"{check_id}|{f['title']}|{f['message']}"


def items(checks):
    """문서 하나의 고를 것 [{key, check, fi}] — 체크 차례·지적 차례. 미수행·오류 체크는 없음, 같은 열쇠가 또 나오면 ' #2'"""
    out, seen = [], {}
    for r in checks or []:
        if r["verdict"] in ("미수행", "오류"):
            continue
        for fi, f in enumerate(r.get("findings") or []):
            k = finding_key(r["id"], f)
            seen[k] = seen.get(k, 0) + 1
            if seen[k] > 1:
                k += f" #{seen[k]}"
            out.append({"key": k, "check": r["id"], "fi": fi})
    return out
