"""Tuần 10: vé WebSocket dùng một lần, kênh /ws chỉ chuyển tiếp sự kiện của chính sinh viên; sổ điểm lớp."""

import json

import pytest
from starlette.websockets import WebSocketDisconnect

from app.jobs import DONE_CHANNEL
from app.models import StudentAssignment
from tests.conftest import test_redis
from tests.test_assignments import ALGEBRA, post, setup  # noqa: F401 (fixture)
from tests.test_submissions import FUTURE, answer_of, submit


def ticket(client, headers) -> str:
    r = client.post("/ws-ticket", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["expires_in"] == 30
    return r.json()["ticket"]


def rejected(client, url) -> int:
    with pytest.raises(WebSocketDisconnect) as e, client.websocket_connect(url):
        pass
    return e.value.code


def test_ticket_needs_login_and_expires(client, student):
    assert client.post("/ws-ticket").status_code == 401
    sv, _ = student()
    t = ticket(client, sv)
    assert 0 < test_redis.ttl(f"ws:ticket:{t}") <= 30


def test_bad_or_reused_ticket_is_rejected(client, student):
    sv, _ = student()
    assert rejected(client, "/ws") == 1008
    assert rejected(client, "/ws?ticket=khong-ton-tai") == 1008
    t = ticket(client, sv)
    with client.websocket_connect(f"/ws?ticket={t}") as ws:
        assert ws.receive_json() == {"ready": True}
    assert rejected(client, f"/ws?ticket={t}") == 1008  # vé chỉ dùng được một lần


def test_only_own_events_are_forwarded(client, student):
    sv, me = student()
    _, other = student("20230002")
    with client.websocket_connect(f"/ws?ticket={ticket(client, sv)}") as ws:
        assert ws.receive_json() == {"ready": True}  # đã SUBSCRIBE xong, phát sự kiện từ đây không bị lỡ
        test_redis.publish(DONE_CHANNEL, json.dumps({"submission_id": 1, "student_id": other, "judge_status": "RUNNING"}))
        test_redis.publish(DONE_CHANNEL, json.dumps(
            {"submission_id": 2, "student_id": me, "judge_status": "RUNNING", "done": 3, "total": 10}))
        assert ws.receive_json() == {"submission_id": 2, "judge_status": "RUNNING", "done": 3, "total": 10}


def test_gradebook(client, setup, db):
    gv, room, [(sv, sid), (sv2, sid2)] = setup
    a = post(client, room, gv, {**ALGEBRA, **FUTURE}).json()
    client.get(f"/assignments/{a['id']}/problem", headers=sv)
    assert submit(client, sv, a, answer_text="-1").json()["verdict"] == "WA"
    assert submit(client, sv, a, answer_text=repr(answer_of(db, a, sid))).json()["verdict"] == "AC"

    url = f"/classrooms/{room['id']}/gradebook"
    assert client.get(url, headers=sv).status_code == 403
    g = client.get(url, headers=gv).json()
    assert [x["title"] for x in g["assignments"]] == [ALGEBRA["title"]]
    assert {s["student_id"] for s in g["students"]} == {sid, sid2}
    cells = {c["student_id"]: c for c in g["cells"]}
    assert cells[sid] | {"assignment_id": 0} == {"assignment_id": 0, "student_id": sid,
                                                 "business_status": "TURNED_IN", "score": "1.00", "verdict": "AC"}
    assert (cells[sid2]["business_status"], cells[sid2]["score"]) == ("NOT_TURNED_IN", None)
    assert g["verdicts"] == {"AC": 1, "WA": 1}

    # điểm giảng viên chấm lại (final_score) được ưu tiên hơn điểm tự động
    db.get(StudentAssignment, (a["id"], sid)).final_score = 0.5
    db.commit()
    cells = {c["student_id"]: c for c in client.get(url, headers=gv).json()["cells"]}
    assert cells[sid]["score"] == "0.50"
