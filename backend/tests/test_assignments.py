import pytest
from sqlalchemy.exc import IntegrityError

from app.models import AlgebraInstance, GradeColumn, StudentAssignment, Submission
from tests.test_classrooms import create_class

CODING = {
    "title": "Tổng hai số",
    "type": "CODING",
    "max_score": "10",
    "due_at": "2026-11-20T23:59:00+07:00",
    "close_at": "2026-11-22T23:59:00+07:00",
    "coding": {"time_limit_ms": 1000, "memory_limit_kb": 262144, "languages": ["CPP", "PYTHON", "CPP"]},
}
ALGEBRA = {
    "title": "Tích phân xác định",
    "type": "ALGEBRA",
    "max_score": "1",
    "due_at": "2026-11-20T23:59:00+07:00",
    "close_at": "2026-11-20T23:59:00+07:00",
    "algebra": {
        "latex_template": r"\int_0^{a} x^{n}\,dx",
        "solution_expr": "a**(n+1)/(n+1)",
        "variables": [
            {"name": "a", "kind": "RANGE", "domain_spec": {"min": 1, "max": 5, "step": 1}},
            {"name": "n", "kind": "SET", "domain_spec": {"values": [1, 2, 3]}},
        ],
    },
}


@pytest.fixture
def setup(client, lecturer, student):
    """Một lớp có giảng viên và hai sinh viên đã vào lớp."""
    gv = lecturer()
    room = create_class(client, gv)
    svs = []
    for mssv in ("20237388", "20230002"):
        headers, sid = student(mssv)
        client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=headers)
        svs.append((headers, sid))
    return gv, room, svs


def post(client, room, headers, body):
    return client.post(f"/classrooms/{room['id']}/assignments", json=body, headers=headers)


def test_coding_assignment_is_given_to_every_student(client, setup, db):
    gv, room, svs = setup
    r = post(client, room, gv, CODING)
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["coding"]["languages"] == ["CPP", "PYTHON"]
    assigned = db.query(StudentAssignment).filter_by(assignment_id=a["id"]).all()
    assert {s.student_id for s in assigned} == {sid for _, sid in svs}
    assert {s.business_status for s in assigned} == {"NOT_TURNED_IN"}


def test_student_joining_later_receives_existing_assignments(client, setup, student):
    gv, room, _ = setup
    post(client, room, gv, CODING)
    late, _ = student("20239999")
    client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=late)
    items = client.get(f"/classrooms/{room['id']}/assignments", headers=late).json()
    assert [i["title"] for i in items] == ["Tổng hai số"]
    assert items[0]["business_status"] == "NOT_TURNED_IN"


def test_selected_audience_hides_assignment_from_others(client, setup):
    gv, room, [(sv1, id1), (sv2, _)] = setup
    r = post(client, room, gv, {**CODING, "is_makeup": True, "audience": "SELECTED", "student_ids": [id1]})
    assert r.status_code == 201, r.text
    assert len(client.get(f"/classrooms/{room['id']}/assignments", headers=sv1).json()) == 1
    assert client.get(f"/classrooms/{room['id']}/assignments", headers=sv2).json() == []
    assert client.get(f"/assignments/{r.json()['id']}", headers=sv2).status_code == 404


def test_selected_student_must_be_in_class(client, setup, student):
    gv, room, _ = setup
    _, outsider = student("20238888")
    r = post(client, room, gv, {**CODING, "audience": "SELECTED", "student_ids": [outsider]})
    assert r.status_code == 422


def test_algebra_solution_is_hidden_from_students(client, setup):
    gv, room, [(sv, _), _] = setup
    a = post(client, room, gv, ALGEBRA).json()
    assert client.get(f"/assignments/{a['id']}", headers=gv).json()["algebra"]["solution_expr"] == "a**(n+1)/(n+1)"
    seen = client.get(f"/assignments/{a['id']}", headers=sv).json()
    assert seen["algebra"]["solution_expr"] is None
    assert [v["name"] for v in seen["algebra"]["variables"]] == ["a", "n"]


@pytest.mark.parametrize(
    "change",
    [
        {"close_at": "2026-11-01T00:00:00+07:00"},  # hạn đóng trước hạn nộp
        {"due_at": "2026-11-20T23:59:00"},  # thiếu múi giờ
        {"coding": None},  # bài CODING thiếu cấu hình chấm
        {"type": "REGULAR"},  # bài thường lại có cấu hình chấm
        {"audience": "SELECTED"},  # thiếu danh sách sinh viên
    ],
)
def test_invalid_assignment_rejected(client, setup, change):
    gv, room, _ = setup
    assert post(client, room, gv, {**CODING, **change}).status_code == 422


def test_grade_column_must_belong_to_same_class(client, setup, lecturer, db):
    gv, room, _ = setup
    other = create_class(client, gv, name="Lớp khác", class_code="160299")
    col = GradeColumn(classroom_id=other["id"], name="Bài tập", position=1, weight=30, source="ASSIGNMENT")
    db.add(col)
    db.commit()
    assert post(client, room, gv, {**CODING, "grade_column_id": col.id}).status_code == 422


def test_student_cannot_create_or_edit(client, setup):
    _, room, [(sv, _), _] = setup
    assert post(client, room, sv, CODING).status_code == 403


def test_update_keeps_due_before_close(client, setup):
    gv, room, _ = setup
    a = post(client, room, gv, CODING).json()
    r = client.patch(f"/assignments/{a['id']}", json={"due_at": "2026-11-21T10:00:00+07:00"}, headers=gv)
    assert r.status_code == 200
    r = client.patch(f"/assignments/{a['id']}", json={"due_at": "2026-12-30T10:00:00+07:00"}, headers=gv)
    assert r.status_code == 422


def test_delete_blocked_once_submissions_exist(client, setup, db):
    gv, room, [(_, sid), _] = setup
    a = post(client, room, gv, CODING).json()
    db.add(Submission(assignment_id=a["id"], student_id=sid, attempt_no=1, judge_status="PENDING", language="CPP"))
    db.commit()
    assert client.delete(f"/assignments/{a['id']}", headers=gv).status_code == 409

    b = post(client, room, gv, {**CODING, "title": "Chưa ai nộp"}).json()
    assert client.delete(f"/assignments/{b['id']}", headers=gv).status_code == 204


def test_database_rejects_submission_from_unassigned_student(client, setup, student, db):
    """Ràng buộc khóa ngoại phức hợp submissions -> student_assignments (thiết kế tuần 5)."""
    gv, room, [(_, id1), _] = setup
    a = post(client, room, gv, {**CODING, "audience": "SELECTED", "student_ids": [id1]}).json()
    _, outsider = student("20237777")
    db.add(Submission(assignment_id=a["id"], student_id=outsider, attempt_no=1))
    with pytest.raises(IntegrityError):
        db.commit()


def test_database_rejects_oversized_source_code(client, setup, db):
    gv, room, [(_, sid), _] = setup
    a = post(client, room, gv, CODING).json()
    db.add(Submission(assignment_id=a["id"], student_id=sid, attempt_no=1, source_code="x" * 65537))
    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize(
    "algebra_change",
    [
        {"solution_expr": "a**(m+1)"},  # biến m chưa khai báo
        {"solution_expr": "__import__('os')"},  # cố chạy mã
        {"variables": [{"name": "a", "kind": "RANGE", "domain_spec": {"min": 5, "max": 1, "step": 1}}]},
        {"variables": [{"name": "a", "kind": "SET", "domain_spec": {"values": []}}]},
        {"variables": [{"name": "pi", "kind": "SET", "domain_spec": {"values": [1]}}]},  # trùng hằng số
        {"variables": [{"name": "a", "kind": "FUNCTION", "domain_spec": {"expr": "b + 1"}}]},
    ],
)
def test_invalid_algebra_rejected(client, setup, algebra_change):
    gv, room, _ = setup
    body = {**ALGEBRA, "algebra": {**ALGEBRA["algebra"], **algebra_change}}
    assert post(client, room, gv, body).status_code == 422


def test_function_variable_may_use_earlier_variables(client, setup):
    gv, room, _ = setup
    variables = ALGEBRA["algebra"]["variables"] + [{"name": "c", "kind": "FUNCTION", "domain_spec": {"expr": "a + n"}}]
    body = {**ALGEBRA, "algebra": {**ALGEBRA["algebra"], "variables": variables, "solution_expr": "c^2"}}
    assert post(client, room, gv, body).status_code == 201


def test_patch_replaces_coding_and_algebra_specs(client, setup):
    gv, room, _ = setup
    coding = post(client, room, gv, CODING).json()
    spec = {"time_limit_ms": 2000, "memory_limit_kb": 131072, "languages": ["C", "CPP"]}
    r = client.patch(f"/assignments/{coding['id']}", json={"coding": spec}, headers=gv)
    assert r.status_code == 200, r.text
    assert r.json()["coding"] == spec

    algebra = post(client, room, gv, ALGEBRA).json()
    new = {**ALGEBRA["algebra"], "solution_expr": "a**n", "variables": ALGEBRA["algebra"]["variables"][::-1]}
    r = client.patch(f"/assignments/{algebra['id']}", json={"algebra": new}, headers=gv)
    assert r.status_code == 200, r.text
    assert r.json()["algebra"]["solution_expr"] == "a**n"
    # Bài lập trình không nhận cấu hình đại số và ngược lại
    assert client.patch(f"/assignments/{coding['id']}", json={"algebra": new}, headers=gv).status_code == 422
    assert client.patch(f"/assignments/{algebra['id']}", json={"coding": spec}, headers=gv).status_code == 422


def test_algebra_locked_once_a_student_has_a_personal_problem(client, setup, db):
    gv, room, [(_, sid), _] = setup
    a = post(client, room, gv, ALGEBRA).json()
    db.add(AlgebraInstance(assignment_id=a["id"], student_id=sid, seed=1, params={"a": 2, "n": 1}, correct_answer="2"))
    db.commit()
    r = client.patch(f"/assignments/{a['id']}", json={"algebra": ALGEBRA["algebra"]}, headers=gv)
    assert r.status_code == 409
