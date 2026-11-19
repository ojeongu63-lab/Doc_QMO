from qmo import ids as iu


def test_ids_in_expands_range_and_dedups():
    assert iu.ids_in("RQ-FR-SV-RC-005~007, RQ-FR-SV-RC-006") == [
        "RQ-FR-SV-RC-005", "RQ-FR-SV-RC-006", "RQ-FR-SV-RC-007"]


def test_ids_in_does_not_expand_reversed_range():
    assert iu.ids_in("RQ-FR-SV-RC-007~005") == ["RQ-FR-SV-RC-007"]


def test_ids_in_ignores_glued_prefix_letter():
    assert iu.ids_in("xRQ-FR-SV-RC-005") == []


def test_ids_in_splits_concatenated_ids():
    # 구분자 없이 이어진 식별자는 갈라 읽는다(공통-15 가 따로 지적) — 범위 끝 뒤도
    assert iu.ids_in("RQ-PS-SV-RC-002RQ-CR-SV-RC-005") == ["RQ-PS-SV-RC-002", "RQ-CR-SV-RC-005"]
    assert iu.ids_in("RQ-FR-SV-RC-001~002RQ-FR-SV-RD-001") == ["RQ-FR-SV-RC-001", "RQ-FR-SV-RC-002", "RQ-FR-SV-RD-001"]
    assert [m.group(0) for m in iu.RE_CONCAT.finditer("RQ-FR-SV-RC-001, RQ-PS-SV-RC-002RQ-CR-SV-RC-005")] == ["RQ-PS-SV-RC-002RQ-CR-SV-RC-005"]


def test_rq_list_keeps_only_requirements():
    assert iu.rq_list("DS-SCD-RS-BK-001 RQ-FR-RS-BK-002") == ["RQ-FR-RS-BK-002"]


def test_has_tbd():
    assert iu.has_tbd("TBD") and iu.has_tbd("추후 작성") and iu.has_tbd("미정")
    assert not iu.has_tbd("미정의 값")


def test_read_title_forms():
    assert iu.read_title("예약 요청 수신 [ID: DS-SCD-RS-BK-001]") == ("예약 요청 수신", "DS-SCD-RS-BK-001")
    assert iu.read_title("예약 요청 수신 [DS-SCD-RS-BK-001]") == ("예약 요청 수신", "DS-SCD-RS-BK-001")
    assert iu.read_title("개요") == ("개요", None)


def test_file_info():
    f = iu.file_info("(수정본) XYZ-DS-001_가상 예약 기능_상세설계서_v0.3.hwpx")
    assert f["docno"] == "XYZ-DS-001" and f["version"] == "0.3"
    assert iu.file_info("이름없음.hwpx")["docno"] is None


def test_docno_is_not_the_tail_of_an_id():
    assert iu.RE_DOCNO.findall("RQ-FR-SV-RE-001, ABC-AN-015_ABC 부가 서비스_기본설계서 RQ-FR-SV-RC-002") == ["ABC-AN-015"]


def test_ids_in_expands_range_written_with_whole_ids():
    assert iu.ids_in("RQ-IR-SV-RB-001 ~ RQ-IR-SV-RB-003") == [
        "RQ-IR-SV-RB-001", "RQ-IR-SV-RB-002", "RQ-IR-SV-RB-003"]
    assert iu.ids_in("RQ-IR-SV-RB-001~RQ-FR-SV-RB-003") == ["RQ-IR-SV-RB-001", "RQ-FR-SV-RB-003"]


def test_ranges_reports_bad_ranges():
    assert iu.ranges("RQ-FR-SV-RC-005~007, RQ-FR-SV-RC-007~005, RQ-IR-SV-RB-001~RQ-FR-SV-RB-003") == [
        ("RQ-FR-SV-RC-005~007", None),
        ("RQ-FR-SV-RC-007~005", "RQ-FR-SV-RC-007~005: 시작이 끝보다 큼"),
        ("RQ-IR-SV-RB-001~RQ-FR-SV-RB-003", "RQ-IR-SV-RB-001~RQ-FR-SV-RB-003: 앞부분이 다름")]
