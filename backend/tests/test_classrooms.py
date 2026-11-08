CLASS = {
    "course_code": "MI3370",
    "course_name": "Đồ án II",
    "credits": 3,
    "name": "Đồ án II - 160234",
    "semester": "20261",
    "schedules": [{"weekday": 3, "period_from": 1, "period_to": 3, "room": "D3-301"}],
}


def create_class(client, headers, **overrides):
    r = client.post("/classrooms", json={**CLASS, **overrides}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_lecturer_creates_class_with_join_code(client, lecturer):
    room = create_class(client, lecturer())
    assert len(room["join_code"]) == 8
    assert room["schedules"][0]["room"] == "D3-301"


def test_student_cannot_create_class(client, student):
    headers, _ = student()
    assert client.post("/classrooms", json=CLASS, headers=headers).status_code == 403


def test_same_course_code_with_different_name_conflicts(client, lecturer):
    gv = lecturer()
    create_class(client, gv)
    r = client.post("/classrooms", json={**CLASS, "course_name": "Tên khác"}, headers=gv)
    assert r.status_code == 409


def test_join_list_and_roster(client, lecturer, student):
    gv = lecturer()
    room = create_class(client, gv)
    sv, sv_id = student()

    r = client.post("/classrooms/join", json={"join_code": room["join_code"].lower()}, headers=sv)
    assert r.status_code == 200
    assert r.json()["join_code"] is None  # sinh viên không thấy mã tham gia
    assert client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv).status_code == 409

    assert [c["id"] for c in client.get("/classrooms", headers=sv).json()] == [room["id"]]
    roster = client.get(f"/classrooms/{room['id']}/students", headers=gv).json()
    assert [s["student_id"] for s in roster] == [sv_id]
    assert client.get(f"/classrooms/{room['id']}/students", headers=sv).status_code == 403


def test_outsiders_get_404_not_403(client, lecturer, student):
    room = create_class(client, lecturer())
    other_gv = lecturer(email="gv2@hust.edu.vn", staff_code="GV002")
    sv, _ = student()
    for headers in (other_gv, sv):
        assert client.get(f"/classrooms/{room['id']}", headers=headers).status_code == 404
    assert client.patch(f"/classrooms/{room['id']}", json={"name": "x"}, headers=other_gv).status_code == 404


def test_removed_student_loses_access_and_cannot_rejoin(client, lecturer, student):
    gv = lecturer()
    room = create_class(client, gv)
    sv, sv_id = student()
    client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv)

    assert client.delete(f"/classrooms/{room['id']}/students/{sv_id}", headers=gv).status_code == 204
    assert client.get(f"/classrooms/{room['id']}", headers=sv).status_code == 404
    assert client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv).status_code == 403


def test_regenerated_join_code_invalidates_old_one(client, lecturer, student):
    gv = lecturer()
    room = create_class(client, gv)
    new = client.post(f"/classrooms/{room['id']}/join-code", headers=gv).json()["join_code"]
    assert new != room["join_code"]
    sv, _ = student()
    assert client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv).status_code == 404
    assert client.post("/classrooms/join", json={"join_code": new}, headers=sv).status_code == 200


def test_archived_class_rejects_new_students(client, lecturer, student):
    gv = lecturer()
    room = create_class(client, gv)
    client.patch(f"/classrooms/{room['id']}", json={"status": "ARCHIVED"}, headers=gv)
    sv, _ = student()
    assert client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv).status_code == 409
