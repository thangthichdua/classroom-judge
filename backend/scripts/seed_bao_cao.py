"""Lớp trình diễn cho buổi báo cáo: 1 giảng viên, 3 sinh viên (A, B, C), đủ để kiểm tra mọi chức năng trên slide.

- SV A: nộp các đoạn mã trong demo/demo_code_sv_a.md để thấy AC, WA, TLE, MLE, RTE, CE.
- SV B, SV C: nộp mã trong demo/demo_code_gian_lan.md, giảng viên thấy cảnh báo sao chép.
- Assignment Toán đang mở: 16 câu đủ dạng + 1 bài nộp tệp, mỗi sinh viên một đề riêng (đáp án ghi vào
  demo/dap_an_bai_toan.md).
- Lịch sử: 3 assignment đã qua hạn có điểm, điểm danh 5 tuần, điểm TC và GK; điểm CK để giảng viên tự nhập.

Chỉ xóa các lớp của giảng viên trình diễn (gv.baocao@hust.edu.vn), không đụng dữ liệu khác.
Chạy trong thư mục backend (CSDL, Redis, S3 đang bật):  python -m scripts.seed_bao_cao
Chấm bài lập trình cần Judge Worker đang chạy.
"""

import sys
from pathlib import Path
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.grading import mark_turned_in, refresh_official
from app.main import app
from app.models import AlgebraInstance, Assignment, Classroom, Lecturer, StudentAssignment, Submission, User
from app.security import hash_password
from scripts.de_toan_bao_cao import FILE_ITEM, MATH_ITEMS
from scripts.seed_demo import ALGEBRA_SERIES, CPP_SUM, SUM_TESTS, algebra, check, coding, regular, submit_algebra

PASSWORD = "matkhau-123"
GV = ("gv.baocao@hust.edu.vn", "TS. Nguyễn Văn Bình", "GVBC01")
STUDENTS = [  # (vai trò, email, họ tên, MSSV)
    ("SV A", "sv.a@sis.hust.edu.vn", "Nguyễn Văn An", "20230001"),
    ("SV B", "sv.b@sis.hust.edu.vn", "Trần Thị Bình", "20230002"),
    ("SV C", "sv.c@sis.hust.edu.vn", "Lê Văn Cường", "20230003"),
]

PRIME_TESTS = [
    {"input": "10\n", "output": "4\n", "is_sample": True},
    {"input": "1\n", "output": "0\n"},
    {"input": "2\n", "output": "1\n"},
    {"input": "100000\n", "output": "9592\n"},
    {"input": "1000000\n", "output": "78498\n"},
]
KADANE_TESTS = [
    {"input": "5\n-2 1 -3 4 -1\n", "output": "4\n", "is_sample": True},
    {"input": "3\n-5 -2 -7\n", "output": "-2\n"},
    {"input": "8\n2 -1 2 3 -9 4 4 -1\n", "output": "8\n"},
]


def ensure_accounts():
    """Tạo tài khoản nếu chưa có; chạy lại không tạo trùng."""
    with SessionLocal() as db:
        if not db.scalar(select(User.id).where(User.email == GV[0])):
            u = User(full_name=GV[1], email=GV[0], password_hash=hash_password(PASSWORD), role="LECTURER")
            u.lecturer = Lecturer(staff_code=GV[2], department="Toán Tin")
            db.add(u)
            db.commit()
    client = TestClient(app)
    for _, email, name, mssv in STUDENTS:
        r = client.post("/auth/register", json={"full_name": name, "email": email, "password": PASSWORD, "mssv": mssv})
        if r.status_code not in (201, 409):
            raise SystemExit(f"Không tạo được {email}: {r.text[:200]}")
    return client


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    client = ensure_accounts()
    call = lambda method, url, headers, **kw: check(client.request(method, url, headers=headers, **kw))

    def login(email):
        r = check(client.post("/auth/login", json={"email": email, "password": PASSWORD}))
        return {"Authorization": "Bearer " + r["access_token"]}

    with SessionLocal() as db:
        lecturer_id = db.scalar(select(User.id).where(User.email == GV[0]))
        n = db.execute(delete(Classroom).where(Classroom.lecturer_id == lecturer_id)).rowcount
        db.commit()
        ids = {email: db.scalar(select(User.id).where(User.email == email)) for _, email, *_ in STUDENTS}
    print(f"Đã xóa {n} lớp cũ của giảng viên trình diễn")

    gv = login(GV[0])
    members = [(ids[email], email, name) for _, email, name, _ in STUDENTS]
    tokens = {sid: login(email) for sid, email, _ in members}
    (a_id, *_), (b_id, *_), (c_id, *_) = members

    room = call("POST", "/classrooms", gv, json={
        "course_code": "MI3310", "course_name": "Kỹ thuật lập trình", "credits": 3, "class_code": "199001",
        "name": "Kỹ thuật lập trình - lớp báo cáo", "semester": "20261",
        "schedules": [{"weekday": 3, "period_from": 1, "period_to": 4, "room": "D9-103"}],
    })
    base = f"/classrooms/{room['id']}"
    for sid, *_ in members:
        call("POST", "/classrooms/join", tokens[sid], json={"join_code": room["join_code"]})
    call("POST", f"{base}/posts", gv, json={
        "title": "Lab 3 đã mở", "content": "Các em làm Lab 3 và bài Toán tuần 12, hạn nộp sau 7 ngày."})

    now = datetime.now(UTC).replace(second=0, microsecond=0)

    def group(title, desc, items, due_in):
        due = now + timedelta(days=max(due_in, 7))
        g = call("POST", f"{base}/groups", gv, json={
            "title": title, "description": desc, "total_score": str(sum(Decimal(i["max_score"]) for i in items)),
            "due_at": due.isoformat(), "close_at": (due + timedelta(days=2)).isoformat(), "items": items})
        return g

    def move_to_past(g, days_ago):
        past = now - timedelta(days=days_ago)
        call("PATCH", f"{base}/groups/{g['id']}", gv, json={
            "due_at": past.isoformat(), "close_at": (past + timedelta(days=2)).isoformat()})

    # ---------- Lịch sử: ba assignment đã qua hạn, đã có điểm
    g1 = group("Lab 1: Nhập xuất", "Bài khởi động.", [coding("Tổng hai số", 10, SUM_TESTS, "Đọc a, b, in a + b.")], -1)
    past_coding(g1["items"][0], {a_id: ("AC", 1), b_id: ("WA", Decimal("0.67")), c_id: ("AC", 1)})
    move_to_past(g1, 28)

    g2 = group("Bài tập Toán tuần 8: Chuỗi", "Mỗi bài nộp tối đa 3 lần.",
               [algebra("Tổng chuỗi hình học", 10, ALGEBRA_SERIES)], -1)
    submit_algebra(call, g2["items"][0], members, tokens, Rigged([True, False, True]), right_rate=0.5)
    move_to_past(g2, 21)

    g3 = group("Báo cáo lab 2", "Nộp báo cáo PDF.", [regular("Báo cáo lab 2", 10, "Báo cáo 1-2 trang.")], -1)
    report = g3["items"][0]
    with SessionLocal() as db:
        for sid, score in ((a_id, "9"), (b_id, "7.5"), (c_id, "8")):
            call("POST", f"/assignments/{report['id']}/turn-in", tokens[sid],
                 files=[("files", ("bao_cao.pdf", b"%PDF-1.4\n% bao cao minh hoa\n", "application/pdf"))])
            sa = db.get(StudentAssignment, (report["id"], sid))
            sa.final_score, sa.graded_by = Decimal(score), lecturer_id
            sa.business_status, sa.returned_at = "RETURNED", datetime.now(UTC)
        db.commit()
    move_to_past(g3, 14)

    # ---------- Đang mở: sinh viên tự làm trong buổi báo cáo
    math = group("Bài tập Toán tổng hợp tuần 12",
                 "16 câu Toán (tích phân, đạo hàm, giới hạn, chuỗi, ma trận, phương trình) và 1 bài chứng minh nộp tệp. "
                 "Mỗi bạn nhận một đề riêng. Câu điền số nhập số hoặc phân số, ví dụ 81/4; mỗi câu nộp tối đa 3 lần.",
                 [*MATH_ITEMS, FILE_ITEM], 7)
    lab3 = group("Lab 3: Lập trình", "Nộp mã C, C++ hoặc Python. Bài được chấm tự động bằng test ẩn.", [
        {**coding("Đếm số nguyên tố", 5, PRIME_TESTS,
                  "Cho số nguyên n (1 ≤ n ≤ 10^6). In số lượng số nguyên tố không vượt quá n."),
         "coding": {"time_limit_ms": 1000, "memory_limit_kb": 65536, "languages": ["C", "CPP", "PYTHON"]}},
        coding("Dãy con có tổng lớn nhất", 5, KADANE_TESTS,
               "Dòng 1: n (1 ≤ n ≤ 10^5). Dòng 2: n số nguyên. In tổng lớn nhất của một đoạn con liên tiếp khác rỗng."),
    ], 7)

    # ---------- Điểm danh 5 tuần (thứ 3), một buổi SV B đi muộn, SV C vắng một buổi
    today = date.today()
    sessions = [today - timedelta(days=d) for d in range(35, 0, -1) if (today - timedelta(days=d)).isoweekday() == 2]
    for k, day in enumerate(sessions):
        marks = [{"student_id": a_id, "status": "PRESENT"},
                 {"student_id": b_id, "status": "LATE" if k == 1 else "PRESENT"},
                 {"student_id": c_id, "status": "ABSENT" if k == 2 else "PRESENT"}]
        call("PUT", f"{base}/attendance/{day.isoformat()}", gv, json={"records": marks})

    # ---------- Bảng điểm: TC, GK đã có; DD của SV C bị trừ; CK để trống cho giảng viên nhập trực tiếp
    for sid, tc, gk, dd in ((a_id, "9", "8", None), (b_id, "8", "6.5", None), (c_id, "7", "7", "8")):
        call("PATCH", f"{base}/grades/{sid}", gv, json={"tc": tc, "gk": gk, **({"dd": dd} if dd else {})})

    # ---------- Đề Toán riêng của từng sinh viên -> demo/dap_an_bai_toan.md (xem đề không tốn lượt nộp)
    print(f"\nĐã tạo lớp {room['name']}, mã tham gia {room['join_code']}")
    lines = ["# Đáp án bài Toán của từng sinh viên", "",
             f"Do `python -m scripts.seed_bao_cao` sinh lúc {datetime.now():%d/%m/%Y %H:%M}; chạy lại thì đề đổi.",
             "Câu trắc nghiệm: nhập chữ cái theo thứ tự phương án sinh viên thấy trên màn hình.", ""]
    for (role, email, name, _), (sid, *_) in zip(STUDENTS, members):
        lines += [f"## {role}: {name} (`{email}`)", "", "| # | Câu | Đề | Đáp án |", "|---|---|---|---|"]
        for i, item in enumerate(x for x in math["items"] if x["type"] == "ALGEBRA"):
            prob = call("GET", f"/assignments/{item['id']}/problem", tokens[sid])
            with SessionLocal() as db:
                ans = db.scalar(select(AlgebraInstance.correct_answer).where(
                    AlgebraInstance.assignment_id == item["id"], AlgebraInstance.student_id == sid))
            if prob["choices"]:
                ans += " (" + "; ".join(f"{chr(65 + j)}. {c}" for j, c in enumerate(prob["choices"])) + ")"
            else:
                ans = f"{float(ans):.6g}"
            lines.append(f"| {i + 1} | {item['title']} | {prob['statement'].replace('|', '/')} | {ans} |")
        lines.append("")
    out = Path(__file__).resolve().parents[2] / "demo" / "dap_an_bai_toan.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Đã ghi đáp án Toán của từng sinh viên vào {out}")
    print(f"Lab 3: bài {[a['id'] for a in lab3['items']]}")


class Rigged:
    """Thay random.Random cho submit_algebra: đúng/sai theo thứ tự cho trước."""

    def __init__(self, seq):
        self.seq = iter(seq)

    def random(self):
        return 0.0 if next(self.seq) else 1.0


def past_coding(a, results):
    """Bài lập trình cũ: ghi kết quả chấm sẵn (không cần máy chấm), results = {sv: (phán quyết, tỷ lệ điểm)}."""
    with SessionLocal() as db:
        assignment = db.get(Assignment, a["id"])
        for sid, (verdict, ratio) in results.items():
            db.add(Submission(assignment_id=a["id"], student_id=sid, attempt_no=1, language="CPP", source_code=CPP_SUM,
                              judge_status="JUDGED", verdict=verdict, auto_score=assignment.max_score * ratio))
            mark_turned_in(db.get(StudentAssignment, (a["id"], sid)), assignment, datetime.now(UTC))
            db.flush()
            refresh_official(db, assignment, sid)
        db.commit()


if __name__ == "__main__":
    main()
