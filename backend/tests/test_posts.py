from tests.test_classrooms import create_class


def test_class_feed(client, lecturer, student):
    gv = lecturer()
    room = create_class(client, gv)
    url = f"/classrooms/{room['id']}/posts"
    sv, sv_id = student()
    client.post("/classrooms/join", json={"join_code": room["join_code"]}, headers=sv)
    outsider, _ = student(mssv="20230001")

    r = client.post(url, json={"title": "Lịch kiểm tra giữa kỳ", "content": "  Thứ hai tuần sau.\nMang máy tính.  "}, headers=gv)
    assert r.status_code == 201, r.text
    notice = r.json()
    assert notice["content"] == "Thứ hai tuần sau.\nMang máy tính." and notice["author_role"] == "LECTURER"
    question = client.post(url, json={"content": "Thầy ơi bài 3 nộp file gì ạ?"}, headers=sv).json()
    assert question["title"] is None
    reply = client.post(url, json={"content": "File .c em nhé", "parent_id": question["id"]}, headers=gv).json()

    feed = client.get(url, headers=sv).json()
    assert [p["id"] for p in feed] == [question["id"], notice["id"]]  # mới nhất trước
    assert [x["id"] for x in feed[0]["replies"]] == [reply["id"]]
    assert [p["can_delete"] for p in feed] == [True, False]  # sinh viên chỉ xóa bài của mình
    assert feed[0]["replies"][0]["can_delete"] is False

    bad = [
        {"content": "   "},
        {"content": "x", "title": "Tiêu đề", "parent_id": question["id"]},  # trả lời không có tiêu đề
    ]
    for body in bad:
        assert client.post(url, json=body, headers=sv).status_code == 422
    assert client.post(url, json={"content": "x", "parent_id": reply["id"]}, headers=sv).status_code == 404  # không trả lời lồng
    assert client.get(url, headers=outsider).status_code == 404
    assert client.post(url, json={"content": "x"}, headers=outsider).status_code == 404

    assert client.delete(f"{url}/{notice['id']}", headers=sv).status_code == 403
    assert client.delete(f"{url}/{question['id']}", headers=gv).status_code == 204  # giảng viên xóa được, kèm trả lời
    assert [p["id"] for p in client.get(url, headers=gv).json()] == [notice["id"]]

    client.patch(f"/classrooms/{room['id']}", json={"status": "ARCHIVED"}, headers=gv)
    assert client.post(url, json={"content": "x"}, headers=gv).status_code == 409
