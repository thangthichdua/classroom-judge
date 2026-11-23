"""Cảnh báo sao chép mã nguồn (tuần 9)."""

from app.models import StudentAssignment
from app.similarity import fingerprint, similarity, tokens
from tests.test_assignments import setup  # noqa: F401 (fixture)
from tests.test_submissions import add_test, coding, submit  # noqa: F401 (fixture)

ORIGINAL = """
def solve(nums):
    # tổng các số chẵn
    total = 0
    for x in nums:
        if x % 2 == 0:
            total += x
    return total

n = int(input())
arr = list(map(int, input().split()))
print(solve(arr))
"""

# Cùng thuật toán, đổi tên biến, chú thích và hằng chuỗi
RENAMED = """
def tinh(ds):
    s = 0  # bien tong
    for phan_tu in ds:
        if phan_tu % 2 == 0:
            s += phan_tu
    return s

k = int(input())
a = list(map(int, input().split()))
print(tinh(a))
"""

DIFFERENT = """
import sys
data = sys.stdin.read().split()
n = int(data[0])
values = sorted(int(v) for v in data[1:n + 1])
best = max(values[i + 1] - values[i] for i in range(n - 1)) if n > 1 else 0
while best > 10:
    best //= 2
print(best, len(values), sum(values))
"""


def fp(src, lang="PYTHON"):
    return fingerprint(src, lang)


def test_renaming_does_not_hide_copy():
    assert tokens("x = 1  # c\ny = 'a#b'", "PYTHON") == ["V", "=", "N", "V", "=", "S"]
    assert tokens('int a = 2; // x\n/* y */ printf("//");', "C") == ["int", "V", "=", "N", ";", "V", "(", "S", ")", ";"]
    assert similarity(fp(ORIGINAL), fp(RENAMED)) == 1.0
    assert similarity(fp(ORIGINAL), fp(DIFFERENT)) < 0.3
    assert fp("print(1)") is None  # quá ngắn, không so


def test_alert_flow(client, coding, db):
    gv, a, [(sv, sid), (sv2, sid2)] = coding
    add_test(client, gv, a)
    assert submit(client, sv, a, language="PYTHON", source_code=ORIGINAL).status_code == 202
    assert submit(client, sv2, a, language="PYTHON", source_code=RENAMED).status_code == 202

    url = f"/assignments/{a['id']}/similarity-alerts"
    [alert] = client.get(url, headers=gv, params={"status": "PENDING"}).json()
    assert alert["similarity"] == "1.000" and alert["status"] == "PENDING"
    assert {s["student_id"] for s in alert["students"]} == {sid, sid2}
    assert client.get(url, headers=sv).status_code == 403  # sinh viên không thấy cảnh báo

    review = f"/similarity-alerts/{alert['id']}"
    assert client.patch(review, headers=gv, json={"status": "CONFIRMED", "scores": {"999": 0}}).status_code == 422
    assert client.patch(review, headers=gv, json={"status": "CONFIRMED", "scores": {str(sid): 99}}).status_code == 422
    r = client.patch(review, headers=gv, json={"status": "CONFIRMED", "note": "Chép bài", "scores": {str(sid2): 0}})
    assert r.status_code == 200 and r.json()["status"] == "CONFIRMED"
    sa = db.get(StudentAssignment, (a["id"], sid2))
    assert sa.final_score == 0 and sa.graded_by is not None
    assert client.get(url, headers=gv, params={"status": "PENDING"}).json() == []


def test_no_alert_for_different_code(client, coding):
    gv, a, [(sv, _), (sv2, _)] = coding
    add_test(client, gv, a)
    submit(client, sv, a, language="PYTHON", source_code=ORIGINAL)
    submit(client, sv2, a, language="PYTHON", source_code=DIFFERENT)
    assert client.get(f"/assignments/{a['id']}/similarity-alerts", headers=gv).json() == []
