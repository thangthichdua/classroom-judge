"""API nộp bài (tuần 8): kiểm tra đầu vào, giới hạn tần suất, xếp hàng đợi, chấm bài đại số đồng bộ, test case."""

import pytest
from sqlalchemy import update

from app.jobs import STREAM
from app.models import Assignment, StudentAssignment, Submission
from tests.conftest import test_redis
from tests.test_assignments import ALGEBRA, CODING, post, setup  # noqa: F401 (fixture)

FUTURE = {"due_at": "2030-01-10T23:59:00+07:00", "close_at": "2030-01-12T23:59:00+07:00"}
SOURCE = "a, b = map(int, input().split())\nprint(a + b)\n"


@pytest.fixture
def coding(client, setup):
    gv, room, svs = setup
    a = post(client, room, gv, {**CODING, **FUTURE}).json()
    return gv, a, svs


def add_test(client, gv, a, data_in=b"3 4\n", data_out=b"7\n", **form):
    return client.post(
        f"/assignments/{a['id']}/test-cases",
        headers=gv,
        files={"input": ("1.in", data_in), "output": ("1.out", data_out)},
        data=form,
    )


def submit(client, headers, a, **body):
    return client.post("/submissions", headers=headers, json={"assignment_id": a["id"], **body})


# ---------------------------------------------------------------- Test case


def test_upload_and_list_test_cases(client, coding):
    gv, a, [(sv, _), _] = coding
    r = add_test(client, gv, a, weight="2", is_sample="true")
    assert r.status_code == 201, r.text
    assert r.json() | {"id": 0} == {"id": 0, "ordinal": 1, "weight": "2.00", "is_sample": True,
                                    "input_bytes": 4, "output_bytes": 2}
    assert add_test(client, gv, a).json()["ordinal"] == 2
    assert [t["ordinal"] for t in client.get(f"/assignments/{a['id']}/test-cases", headers=gv).json()] == [1, 2]
    # sinh viên không xem/tải được test ẩn
    assert client.get(f"/assignments/{a['id']}/test-cases", headers=sv).status_code == 403
    assert add_test(client, sv, a).status_code == 403


def test_test_case_is_stored_in_s3(client, coding, db):
    from app import storage
    from app.models import File

    gv, a, _ = coding
    add_test(client, gv, a, data_in=b"10 20\n", data_out=b"30\n")
    keys = {f.original_name: f.storage_key for f in db.query(File)}
    assert storage.get(keys["1.in"]) == b"10 20\n" and storage.get(keys["1.out"]) == b"30\n"


def test_delete_test_case_blocked_after_submissions(client, coding):
    gv, a, [(sv, _), _] = coding
    tc = add_test(client, gv, a).json()
    tc2 = add_test(client, gv, a).json()
    assert client.delete(f"/test-cases/{tc2['id']}", headers=gv).status_code == 204
    submit(client, sv, a, language="PYTHON", source_code=SOURCE)
    assert client.delete(f"/test-cases/{tc['id']}", headers=gv).status_code == 409


# ---------------------------------------------------------------- Nộp bài lập trình


def test_coding_submission_is_queued(client, coding, db):
    gv, a, [(sv, sid), _] = coding
    add_test(client, gv, a)
    r = submit(client, sv, a, language="PYTHON", source_code=SOURCE)
    assert r.status_code == 202, r.text
    s = r.json()
    assert (s["judge_status"], s["attempt_no"], s["verdict"]) == ("QUEUED", 1, None)
    [(_, fields)] = test_redis.xrange(STREAM)
    assert int(fields[b"submission_id"]) == s["id"]
    assert db.get(StudentAssignment, (a["id"], sid)).business_status == "TURNED_IN"


def test_submit_rate_limit(client, coding):
    gv, a, [(sv, _), (sv2, _)] = coding
    add_test(client, gv, a)
    assert submit(client, sv, a, language="PYTHON", source_code=SOURCE).status_code == 202
    r = submit(client, sv, a, language="PYTHON", source_code=SOURCE)
    assert r.status_code == 429 and 0 < int(r.headers["Retry-After"]) <= 30
    assert submit(client, sv2, a, language="PYTHON", source_code=SOURCE).status_code == 202  # đếm theo sinh viên
    test_redis.delete(*test_redis.scan_iter("rate:*"))
    assert submit(client, sv, a, language="PYTHON", source_code=SOURCE).json()["attempt_no"] == 2


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"language": "C", "source_code": SOURCE}, 422),  # C không thuộc ngôn ngữ cho phép (CPP, PYTHON)
        ({"language": "PYTHON"}, 422),
        ({"language": "PYTHON", "source_code": "#" * 65537}, 413),
        ({"language": "PYTHON", "source_code": "ư" * 40000}, 413),  # 80 000 byte UTF-8 dù chỉ 40 000 ký tự
    ],
)
def test_invalid_submission_does_not_consume_rate_limit(client, coding, body, code):
    gv, a, [(sv, _), _] = coding
    add_test(client, gv, a)
    assert submit(client, sv, a, **body).status_code == code
    assert submit(client, sv, a, language="PYTHON", source_code=SOURCE).status_code == 202


def test_submission_rules(client, coding, db, student):
    gv, a, [(sv, _), _] = coding
    assert submit(client, sv, a, language="PYTHON", source_code=SOURCE).status_code == 409  # chưa có test
    add_test(client, gv, a)
    assert submit(client, gv, a, language="PYTHON", source_code=SOURCE).status_code == 403  # giảng viên
    outsider, _ = student("20230099")
    assert submit(client, outsider, a, language="PYTHON", source_code=SOURCE).status_code == 404
    db.execute(update(Assignment).where(Assignment.id == a["id"]).values(
        due_at="2020-01-01T00:00:00+07:00", close_at="2020-01-02T00:00:00+07:00"))
    db.commit()
    assert submit(client, sv, a, language="PYTHON", source_code=SOURCE).status_code == 409  # qua hạn đóng


def test_late_submission_is_marked(client, coding, db):
    gv, a, [(sv, sid), _] = coding
    add_test(client, gv, a)
    db.execute(update(Assignment).where(Assignment.id == a["id"]).values(due_at="2020-01-01T00:00:00+07:00"))
    db.commit()
    submit(client, sv, a, language="PYTHON", source_code=SOURCE)
    assert db.get(StudentAssignment, (a["id"], sid)).business_status == "TURNED_IN_LATE"


def test_who_can_see_a_submission(client, coding):
    gv, a, [(sv, _), (sv2, _)] = coding
    add_test(client, gv, a)
    s = submit(client, sv, a, language="PYTHON", source_code=SOURCE).json()
    assert client.get(f"/submissions/{s['id']}", headers=sv).json()["source_code"] == SOURCE
    assert client.get(f"/submissions/{s['id']}", headers=gv).status_code == 200
    assert client.get(f"/submissions/{s['id']}", headers=sv2).status_code == 404
    assert len(client.get(f"/assignments/{a['id']}/submissions", headers=gv).json()) == 1
    assert client.get(f"/assignments/{a['id']}/submissions", headers=sv2).json() == []


# ---------------------------------------------------------------- Bài đại số động


@pytest.fixture
def algebra(client, setup):
    gv, room, svs = setup
    body = {**ALGEBRA, **FUTURE, "score_policy": "BEST"}
    body["algebra"] = {**body["algebra"], "max_attempts": 3}
    return gv, post(client, room, gv, body).json(), svs


def answer_of(db, a, sid) -> float:
    from app.models import AlgebraInstance

    return float(db.query(AlgebraInstance).filter_by(assignment_id=a["id"], student_id=sid).one().correct_answer)


def test_problem_is_personal_and_stable(client, algebra, db):
    _, a, [(sv, sid), (sv2, _)] = algebra
    p = client.get(f"/assignments/{a['id']}/problem", headers=sv).json()
    assert p["attempts_left"] == 3 and not p["solved"]
    assert p["statement"].startswith(r"\int_0^{") and "{a}" not in p["statement"]
    assert client.get(f"/assignments/{a['id']}/problem", headers=sv).json() == p  # mở lại vẫn đề cũ
    assert "solution" not in str(p) and str(answer_of(db, a, sid)) not in str(p)


def test_algebra_wrong_then_right(client, algebra, db):
    _, a, [(sv, sid), _] = algebra
    client.get(f"/assignments/{a['id']}/problem", headers=sv)
    correct = answer_of(db, a, sid)
    r = submit(client, sv, a, answer_text=str(correct + 1))
    assert r.status_code == 201 and r.json()["verdict"] == "WA" and r.json()["attempts_left"] == 2
    assert submit(client, sv, a, answer_text="3/").status_code == 422  # sai cú pháp: không trừ lượt
    r = submit(client, sv, a, answer_text=repr(correct))
    assert r.json()["verdict"] == "AC" and r.json()["auto_score"] == "1.00" and r.json()["attempt_no"] == 2
    assert submit(client, sv, a, answer_text="1").status_code == 409  # đã đúng
    sa = db.get(StudentAssignment, (a["id"], sid))
    assert db.get(Submission, sa.official_sub_id).verdict == "AC"  # BEST: lần đúng


def test_algebra_attempts_run_out(client, algebra):
    _, a, [(sv, _), _] = algebra
    for left in (2, 1, 0):
        assert submit(client, sv, a, answer_text="-1").json()["attempts_left"] == left
    assert submit(client, sv, a, answer_text="-1").status_code == 409


def test_algebra_bad_config_reported(client, setup):
    gv, room, [(sv, _), _] = setup
    body = {**ALGEBRA, **FUTURE}
    body["algebra"] = {**body["algebra"], "solution_expr": "1/(a-a)"}
    a = post(client, room, gv, body).json()
    r = client.get(f"/assignments/{a['id']}/problem", headers=sv)
    assert r.status_code == 409 and "miền giá trị" in r.json()["detail"]
