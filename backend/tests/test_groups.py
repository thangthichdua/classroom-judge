from datetime import datetime

from tests.test_assignments import ALGEBRA, CODING, post, setup  # noqa: F401 (setup là fixture)

DATES = {"due_at": "2026-12-01T23:59:00+07:00", "close_at": "2026-12-03T23:59:00+07:00"}
ITEMS = [
    {k: v for k, v in CODING.items() if k not in DATES} | {"max_score": "4.5"},
    {k: v for k, v in ALGEBRA.items() if k not in DATES} | {"max_score": "3.25"},
    {"title": "Báo cáo", "type": "REGULAR", "max_score": "2.25", "score_policy": "LAST"},
]
at = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))  # cùng thời điểm, khác cách ghi múi giờ
GROUP = {"title": "Bài tập tuần 12", "description": "Làm cả ba bài", "total_score": "10", **DATES, "items": ITEMS}


def test_group_mixes_types_and_shares_deadline(client, setup):
    gv, room, svs = setup
    url = f"/classrooms/{room['id']}/groups"
    r = client.post(url, json=GROUP, headers=gv)
    assert r.status_code == 201, r.text
    g = r.json()
    assert [a["type"] for a in g["items"]] == ["CODING", "ALGEBRA", "REGULAR"]
    assert float(g["total_score"]) == 10 and {a["group_id"] for a in g["items"]} == {g["id"]}
    assert {at(a["due_at"]) for a in g["items"]} == {at(g["due_at"])}  # mọi bài theo hạn của assignment

    sv = svs[0][0]
    [mine] = client.get(url, headers=sv).json()
    assert {a["business_status"] for a in mine["items"]} == {"NOT_TURNED_IN"}
    assert mine["items"][1]["algebra"]["solution_expr"] is None  # không lộ đáp án qua danh sách assignment
    assert client.get(f"{url}/{g['id']}", headers=sv).json()["id"] == g["id"]

    r = client.patch(f"{url}/{g['id']}", json={"due_at": "2026-12-02T23:59:00+07:00"}, headers=gv)
    assert r.status_code == 200 and {at(a["due_at"]) for a in r.json()["items"]} == {at(r.json()["due_at"])}
    assert client.patch(f"{url}/{g['id']}", json={"due_at": "2026-12-09T23:59:00+07:00"}, headers=gv).status_code == 422
    assert client.delete(f"{url}/{g['id']}", headers=sv).status_code == 403
    assert client.delete(f"{url}/{g['id']}", headers=gv).status_code == 204
    assert client.get(url, headers=gv).json() == []


def test_group_scores_must_add_up(client, setup):
    gv, room, _ = setup
    url = f"/classrooms/{room['id']}/groups"
    r = client.post(url, json={**GROUP, "total_score": "9.5"}, headers=gv)
    assert r.status_code == 422 and "10" in r.text
    assert client.post(url, json={**GROUP, "items": []}, headers=gv).status_code == 422


def test_single_assignment_gets_its_own_group(client, setup):
    """Giao một bài kiểu cũ vẫn chạy: bài nằm trong một assignment chỉ có nó; xóa bài thì xóa luôn assignment."""
    gv, room, _ = setup
    a = post(client, room, gv, CODING).json()
    [g] = client.get(f"/classrooms/{room['id']}/groups", headers=gv).json()
    assert g["title"] == CODING["title"] and [x["id"] for x in g["items"]] == [a["id"]]
    assert client.delete(f"/assignments/{a['id']}", headers=gv).status_code == 204
    assert client.get(f"/classrooms/{room['id']}/groups", headers=gv).json() == []
