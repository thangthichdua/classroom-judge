CLASS = {
    "course_code": "MI3370",
    "class_code": "160234",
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
    r = client.post("/classrooms", json={**CLASS, "class_code": "160235", "course_name": "Tên khác"}, headers=gv)
    assert r.status_code == 409 and "Mã học phần MI3370" in r.json()["detail"]


def test_class_code_unique_per_semester(client, lecturer, student):
    """Mỗi học phần nhiều lớp, mỗi lớp một mã lớp (khác mã tham gia) không trùng trong học kỳ."""
    gv = lecturer()
    room = create_class(client, gv)
    assert room["class_code"] == "160234"
    assert create_class(client, gv, class_code="160235")["course_code"] == "MI3370"  # cùng học phần, lớp khác
    r = client.post("/classrooms", json=CLASS, headers=gv)
    assert r.status_code == 409 and r.json()["detail"] == "Mã lớp 160234 đã có ở học kỳ 20261"
    assert create_class(client, gv, semester="20262")["class_code"] == "160234"  # học kỳ khác thì được
    for bad in ("16023", "1602345", "AB1234"):
        assert client.post("/classrooms", json={**CLASS, "class_code": bad}, headers=gv).status_code == 422
    body = {k: v for k, v in CLASS.items() if k != "class_code"}
    assert client.post("/classrooms", json=body, headers=gv).status_code == 422
    sv, _ = student()
    client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv)
    assert client.get(f"/classrooms/{room['id']}", headers=sv).json()["class_code"] == "160234"  # sinh viên cũng thấy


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


def test_schedule_by_periods_or_by_time(client, lecturer):
    gv = lecturer()
    room = create_class(client, gv, schedules=[
        {"weekday": 2, "period_from": 7, "period_to": 9, "room": "D9-205"},  # chiều tiết 1-3
        {"weekday": 5, "start_time": "18:00", "end_time": "20:30", "room": "TC-201"},
    ])
    by_period, by_time = room["schedules"]
    assert (by_period["start_time"], by_period["end_time"]) == ("12:30:00", "14:55:00")
    assert by_time["period_from"] is None and by_time["end_time"] == "20:30:00"
    bad = [
        [],  # lớp phải có lịch học
        [{"weekday": 2, "period_from": 5, "period_to": 8, "room": "D9-205"}],  # sáng sang chiều
        [{"weekday": 2, "period_from": 3, "room": "D9-205"}],
        [{"weekday": 2, "start_time": "10:00", "end_time": "09:00", "room": "D9-205"}],
        [{"weekday": 2, "period_from": 1, "period_to": 2, "room": "D9 205"}],  # phòng dạng tòa-phòng
        [{"weekday": 9, "period_from": 1, "period_to": 2, "room": "D9-205"}],
    ]
    for schedules in bad:
        r = client.post("/classrooms", json={**CLASS, "class_code": "160299", "schedules": schedules}, headers=gv)
        assert r.status_code == 422, schedules
    r = client.put(f"/classrooms/{room['id']}/schedules", json={"schedules": [
        {"weekday": 4, "period_from": 1, "period_to": 4, "room": "D5-106"}]}, headers=gv)
    assert r.status_code == 200 and [s["room"] for s in r.json()["schedules"]] == ["D5-106"]


def test_makeup_sessions(client, lecturer, student):
    gv = lecturer()
    room = create_class(client, gv)  # thứ ba, tiết 1-3
    url = f"/classrooms/{room['id']}/makeups"
    makeup = {"session_date": "2026-11-28", "period_from": 7, "period_to": 9, "room": "D5-106"}
    # 24/11/2026 là thứ ba: buổi cố định hôm đó được bù bằng buổi thứ bảy
    r = client.post(url, json={**makeup, "replaces_date": "2026-11-24"}, headers=gv)
    assert r.status_code == 201, r.text
    [m] = r.json()["makeups"]
    assert (m["start_time"], m["replaces_date"]) == ("12:30:00", "2026-11-24")
    # 25/11 là thứ tư, lớp không học thứ tư
    assert client.post(url, json={**makeup, "replaces_date": "2026-11-25"}, headers=gv).status_code == 422
    sv, _ = student()
    client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv)
    assert client.post(url, json=makeup, headers=sv).status_code == 403
    assert client.get("/classrooms", headers=sv).json()[0]["makeups"][0]["room"] == "D5-106"  # sinh viên thấy lịch bù
    other = lecturer("gv2@hust.edu.vn", "GV002")
    assert client.delete(f"{url}/{m['id']}", headers=other).status_code == 404
    assert client.delete(f"{url}/{m['id']}", headers=gv).json()["makeups"] == []
    assert client.delete(f"{url}/{m['id']}", headers=gv).status_code == 404
