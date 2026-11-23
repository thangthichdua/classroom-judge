"""Ngân hàng đề, giao nhiều bài một lần (kèm test soạn sẵn), bài nộp tệp kiểu Teams."""

from app import storage
from app.models import File, StudentAssignment, TestCase
from tests.test_assignments import ALGEBRA, CODING, setup  # noqa: F401 (fixture)
from tests.test_classrooms import create_class

FUTURE = {"due_at": "2030-01-10T23:59:00+07:00", "close_at": "2030-01-12T23:59:00+07:00"}
TESTS = [{"input": "1 2\n", "output": "3\n", "is_sample": True}, {"input": "5 5\n", "output": "10\n", "weight": "2"}]


def batch(client, gv, room, bodies):
    return client.post(f"/classrooms/{room['id']}/assignments/batch", json=bodies, headers=gv)


# ---------------------------------------------------------------- Giao nhiều bài


def test_batch_creates_each_assignment_with_its_tests(client, setup, db):
    gv, room, svs = setup
    r = batch(client, gv, room, [{**CODING, **FUTURE, "tests": TESTS}, {**CODING, **FUTURE, "title": "Bài 2"}])
    assert r.status_code == 201, r.text
    a1, a2 = r.json()
    assert db.query(StudentAssignment).filter_by(assignment_id=a2["id"]).count() == len(svs)
    cases = db.query(TestCase).filter_by(assignment_id=a1["id"]).order_by(TestCase.ordinal).all()
    assert [(c.ordinal, c.is_sample, float(c.weight)) for c in cases] == [(1, True, 1.0), (2, False, 2.0)]
    assert storage.get(db.get(File, cases[1].output_file_id).storage_key) == b"10\n"
    listed = client.get(f"/assignments/{a1['id']}/test-cases", headers=gv).json()
    assert len(listed) == 2


def test_batch_is_all_or_nothing_and_single_type(client, setup, db):
    gv, room, _ = setup
    bad = {**CODING, **FUTURE, "title": "Sai", "audience": "SELECTED", "student_ids": [999999]}
    r = batch(client, gv, room, [{**CODING, **FUTURE, "tests": TESTS}, bad])
    assert r.status_code == 422
    assert db.query(TestCase).count() == 0 and db.query(File).count() == 0  # test bài đầu đã dọn khỏi kho
    r = batch(client, gv, room, [{**CODING, **FUTURE}, {**ALGEBRA, **FUTURE}])
    assert r.status_code == 422 and "một loại" in r.json()["detail"]


def test_tests_only_for_coding(client, setup):
    gv, room, _ = setup
    r = client.post(f"/classrooms/{room['id']}/assignments", json={**ALGEBRA, "tests": TESTS}, headers=gv)
    assert r.status_code == 422


# ---------------------------------------------------------------- Ngân hàng đề


def test_bank_topics_and_questions(client, setup):
    gv, room, _ = setup
    assert client.get("/bank/courses", headers=gv).json() == [{"code": "MI3370", "name": "Đồ án II"}]
    t = client.post("/bank/topics", json={"course_code": "MI3370", "name": "Tích phân"}, headers=gv)
    assert t.status_code == 201, t.text
    t = t.json()
    dup = client.post("/bank/topics", json={"course_code": "MI3370", "name": "Tích phân"}, headers=gv)
    assert dup.status_code == 409
    q = {"course_code": "MI3370", "topic_id": t["id"], "difficulty": 4, "type": "ALGEBRA",
         "title": ALGEBRA["title"], "algebra": ALGEBRA["algebra"]}
    r = client.post("/bank/questions", json=q, headers=gv)
    assert r.status_code == 201, r.text
    qid = r.json()["id"]
    code = {"course_code": "MI3370", "difficulty": 1, "type": "CODING", "title": "Tổng", "coding": CODING["coding"],
            "tests": TESTS}
    assert client.post("/bank/questions", json=code, headers=gv).status_code == 201
    got = client.get("/bank/questions", params={"difficulty": 4}, headers=gv).json()
    assert [x["id"] for x in got] == [qid] and got[0]["algebra"]["solution_expr"] == "a**(n+1)/(n+1)"
    assert len(client.get("/bank/questions", params={"type": "CODING"}, headers=gv).json()[0]["tests"]) == 2

    r = client.put(f"/bank/questions/{qid}", json={**q, "difficulty": 5, "title": "Đổi tên"}, headers=gv)
    assert r.json()["difficulty"] == 5 and r.json()["title"] == "Đổi tên"
    # Xóa chủ đề: câu hỏi còn, chỉ mất chủ đề
    assert client.delete(f"/bank/topics/{t['id']}", headers=gv).status_code == 204
    assert client.get("/bank/questions", params={"difficulty": 5}, headers=gv).json()[0]["topic_id"] is None


def test_bank_is_private_and_course_must_be_taught(client, setup, lecturer):
    gv, room, (sv, *_) = setup
    other = lecturer("gv2@hust.edu.vn", "GV002")
    create_class(client, other, class_code="160299", course_code="MI1111", course_name="Giải tích 1")
    q = {"course_code": "MI3370", "difficulty": 3, "type": "ALGEBRA", "title": "T", "algebra": ALGEBRA["algebra"]}
    qid = client.post("/bank/questions", json=q, headers=gv).json()["id"]
    assert client.get("/bank/questions", headers=other).json() == []
    assert client.delete(f"/bank/questions/{qid}", headers=other).status_code == 404
    assert client.post("/bank/questions", json=q, headers=other).status_code == 422  # không dạy MI3370
    assert client.get("/bank/questions", headers=sv[0]).status_code == 403


# ---------------------------------------------------------------- Bài nộp tệp


def test_file_assignment_flow(client, setup):
    gv, room, svs = setup
    (sv, _), (sv2, _) = svs
    a = client.post(f"/classrooms/{room['id']}/assignments", headers=gv, json={
        "title": "Báo cáo tuần", "type": "REGULAR", "max_score": "10", **FUTURE,
    }).json()
    r = client.post(f"/assignments/{a['id']}/files", headers=gv, files=[("files", ("đề bài.pdf", b"%PDF", "application/pdf"))])
    assert r.status_code == 201, r.text
    fid = r.json()[0]["id"]
    seen = client.get(f"/assignments/{a['id']}", headers=sv).json()
    assert [f["original_name"] for f in seen["files"]] == ["đề bài.pdf"]
    got = client.get(f"/files/{fid}", headers=sv)
    assert got.status_code == 200 and got.content == b"%PDF"

    r = client.post(f"/assignments/{a['id']}/turn-in", headers=sv, files=[("files", ("bai.docx", b"abc"))])
    assert r.status_code == 201, r.text
    sub = r.json()
    assert sub["files"][0]["original_name"] == "bai.docx"
    assert client.get(f"/assignments/{a['id']}", headers=sv).json()["business_status"] == "TURNED_IN"
    sub_file = sub["files"][0]["id"]
    assert client.get(f"/files/{sub_file}", headers=gv).content == b"abc"
    assert client.get(f"/files/{sub_file}", headers=sv2).status_code == 404  # bài của bạn khác
    lecturer_view = client.get(f"/assignments/{a['id']}/submissions", headers=gv).json()
    assert lecturer_view[0]["files"][0]["id"] == sub_file
    assert client.delete(f"/assignments/{a['id']}/files/{fid}", headers=gv).status_code == 204
    assert client.get(f"/files/{fid}", headers=sv).status_code == 404


def test_turn_in_only_for_file_assignments(client, setup):
    gv, room, ((sv, _), _) = setup
    a = client.post(f"/classrooms/{room['id']}/assignments", headers=gv, json={**CODING, **FUTURE}).json()
    r = client.post(f"/assignments/{a['id']}/turn-in", headers=sv, files=[("files", ("x.c", b"int main(){}"))])
    assert r.status_code == 422
