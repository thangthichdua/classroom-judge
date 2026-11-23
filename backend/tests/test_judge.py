"""Judge Worker đầu-cuối: API nộp bài -> worker.judge() chấm trong Docker rootless -> kết quả trong CSDL.

Worker kết nối bằng vai trò judge_worker (quyền tối thiểu) và khóa S3 chỉ-đọc, nên các ca này cũng kiểm
chứng rằng quyền đã cấp là đủ. Cần Docker rootless và ảnh judge-c, judge-python (judge/build.sh);
không có thì bỏ qua.
"""

import os
import shutil
import subprocess

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import sessionmaker

from app import storage
from app.config import settings
from app.judge import worker
from tests.conftest import test_redis
from tests.test_assignments import CODING, post, setup  # noqa: F401 (fixture)
from tests.test_submissions import FUTURE, add_test, submit

if hasattr(os, "getuid"):
    os.environ.setdefault("DOCKER_HOST", f"unix:///run/user/{os.getuid()}/docker.sock")  # Docker rootless
has_sandbox = shutil.which("docker") and subprocess.run(
    ["docker", "image", "inspect", "judge-c", "judge-python"], capture_output=True
).returncode == 0
pytestmark = pytest.mark.skipif(not has_sandbox, reason="cần Docker rootless và ảnh judge-c, judge-python")

# Cùng mật khẩu judge_worker (vai trò của cả cụm PostgreSQL), nhưng trỏ vào CSDL kiểm thử
judge_engine = create_engine(
    settings.judge_database_url.rsplit("/", 1)[0] + "/" + settings.test_database_url.rsplit("/", 1)[1]
)
JudgeSession = sessionmaker(judge_engine, expire_on_commit=False)
s3 = storage.client(settings.judge_s3_access_key, settings.judge_s3_secret_key)

C_SUM = '#include <stdio.h>\nint main(){long a,b;scanf("%ld %ld",&a,&b);printf("%ld\\n",a+b);return 0;}\n'
PY_SUM = "a, b = map(int, input().split())\nprint(a + b)\n"


@pytest.fixture
def task(client, setup):
    """Bài C/Python, TL 1 s, ML 64 MB, 3 test trọng số 1, 1, 2."""
    gv, room, svs = setup
    body = {**CODING, **FUTURE, "coding": {"time_limit_ms": 1000, "memory_limit_kb": 65536, "languages": ["C", "PYTHON"]}}
    a = post(client, room, gv, body).json()
    tests = ((b"3 4\n", b"7\n", "1"), (b"-5 5\n", b"0\n", "1"), (b"2000000000 2000000000\n", b"4000000000\n", "2"))
    for data_in, data_out, w in tests:
        assert add_test(client, gv, a, data_in, data_out, weight=w).status_code == 201
    return a, svs


def judged(client, headers, a, language, source):
    for key in test_redis.scan_iter("rate:*"):  # giới hạn 1 lần/30 s đã có ca kiểm thử riêng
        test_redis.delete(key)
    s = submit(client, headers, a, language=language, source_code=source)
    assert s.status_code == 202, s.text
    event = worker.judge(JudgeSession, s3, s.json()["id"])
    return event, client.get(f"/submissions/{s.json()['id']}", headers=headers).json()


def test_accepted_c_and_python(client, task):
    a, [(sv, _), (sv2, _)] = task
    event, s = judged(client, sv, a, "C", C_SUM)
    assert event["verdict"] == "AC" and s["auto_score"] == "10.00" and s["judge_status"] == "JUDGED"
    assert [t["verdict"] for t in s["tests"]] == ["AC", "AC", "AC"]
    _, s = judged(client, sv2, a, "PYTHON", PY_SUM)
    assert s["verdict"] == "AC"


def test_progress_events_in_order(client, task):
    """Tuần 10: COMPILING -> RUNNING 0/3 -> 1/3 -> 2/3 -> 3/3, rồi sự kiện JUDGED; mọi sự kiện mang student_id."""
    a, [(sv, sid), _] = task
    s = submit(client, sv, a, language="PYTHON", source_code=PY_SUM).json()
    events = []
    done = worker.judge(JudgeSession, s3, s["id"], notify=events.append)
    assert [(e["judge_status"], e.get("done")) for e in events] == [
        ("COMPILING", None), ("RUNNING", 0), ("RUNNING", 1), ("RUNNING", 2), ("RUNNING", 3)]
    assert all(e["student_id"] == sid and e["submission_id"] == s["id"] for e in events + [done])
    assert done["judge_status"] == "JUDGED" and done["verdict"] == "AC"


def test_partial_score_by_weight(client, task):
    a, [(sv, _), _] = task
    # int 32 bit tràn ở test 3 (trọng số 2/4): đúng 2 test đầu -> 10 * 2/4 = 5 điểm
    source = '#include <stdio.h>\nint main(){int a,b;scanf("%d %d",&a,&b);printf("%d\\n",a+b);return 0;}\n'
    _, s = judged(client, sv, a, "C", source)
    assert (s["verdict"], s["auto_score"]) == ("WA", "5.00")
    assert [t["verdict"] for t in s["tests"]] == ["AC", "AC", "WA"]


def test_compile_error_and_runtime_verdicts(client, task):
    a, [(sv, _), _] = task
    _, s = judged(client, sv, a, "C", "int main(){ return x; }")
    assert (s["verdict"], s["auto_score"], s["tests"]) == ("CE", "0.00", [])
    assert "undeclared" in s["judge_message"]
    for source, verdict in (
        ("int main(){ for(;;); }", "TLE"),
        ("int main(){ int *p = 0; return *p; }", "RTE"),
        ("#include <stdlib.h>\n#include <string.h>\nint main(){ for(;;) memset(malloc(1<<20), 1, 1<<20); }", "MLE"),
    ):
        _, s = judged(client, sv, a, "C", source)
        assert s["verdict"] == verdict, (source, s)


def test_official_submission_follows_best_policy(client, task, db):
    from app.models import StudentAssignment

    a, [(sv, sid), _] = task
    _, good = judged(client, sv, a, "PYTHON", PY_SUM)
    judged(client, sv, a, "PYTHON", "print(0)")
    assert db.get(StudentAssignment, (a["id"], sid)).official_sub_id == good["id"]


def test_already_judged_is_skipped(client, task):
    a, [(sv, _), _] = task
    event, s = judged(client, sv, a, "PYTHON", PY_SUM)
    assert worker.judge(JudgeSession, s3, s["id"]) is None  # việc bị giao lại sau khi đã chấm: không chấm hai lần


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT password_hash FROM users",
        "UPDATE student_assignments SET final_score = 10",
        "UPDATE submissions SET source_code = ''",
        "DELETE FROM test_results",
    ],
)
def test_worker_role_is_least_privilege(sql):
    with judge_engine.connect() as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text(sql))
