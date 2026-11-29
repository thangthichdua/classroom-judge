"""Dữ liệu trình diễn: xóa MỌI lớp học rồi tạo lại 6 lớp có đủ các chức năng mới.

Mỗi lớp: lịch học và phòng, khoảng 5 sinh viên, assignment trộn Toán / lập trình / nộp tệp (bài đã qua hạn có bài
nộp và điểm, bài sắp tới hạn còn để làm), bảng tin, điểm danh vài tuần, bảng điểm với công thức riêng, một buổi học bù.
Tài khoản (giảng viên, sinh viên) và ngân hàng đề được giữ nguyên.

Chạy trong thư mục backend (CSDL, Redis, S3 đang bật):  python -m scripts.seed_demo --xoa-het
"""

import random
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app import storage
from app.db import SessionLocal
from app.grading import mark_turned_in, refresh_official
from app.main import app
from app.models import AlgebraInstance, Assignment, StudentAssignment, Submission, User

LECTURER = "gv.giaodien@hust.edu.vn"
PASSWORD = "matkhau-123"  # mật khẩu thử của mọi tài khoản dev (xem tai_khoan_mat_khau.md)
SEMESTER = "20261"
PER_CLASS = 5
STAR = "Lê Hoàng Nam"  # sinh viên thử có mặt ở một lớp của mỗi học phần

# Học phần: (tên, tín chỉ, công thức điểm quá trình, công thức điểm học phần); mỗi học phần một cách tính khác nhau
COURSES = {
    "MI1121": ("Giải tích II", 4, "=ROUND(0,2*TC + 0,3*BT + 0,2*DD + 0,3*GK; 1)", "=ROUND(0,4*QT + 0,6*CK; 1)"),
    "MI3310": ("Kỹ thuật lập trình", 3, "=ROUND(0,4*BT + 0,1*DD + 0,5*GK; 1)", "=IF(CK < 3; 0; ROUND(0,5*QT + 0,5*CK; 1))"),
    "MI3090": ("Cấu trúc dữ liệu và giải thuật", 3, "=ROUND(AVERAGE(TC; BT; DD; GK); 1)", "=ROUND(0,3*QT + 0,7*CK; 1)"),
}
# (học phần, nhóm, mã lớp, lịch: [(thứ, tiết từ, tiết đến, phòng)]); tiết 7-12 là buổi chiều tiết 1-6
CLASSES = [
    ("MI1121", 1, "177123", [(2, 7, 9, "D9-205"), (5, 1, 2, "D9-205")]),
    ("MI1121", 2, "177124", [(4, 4, 6, "D5-106")]),
    ("MI3310", 1, "174374", [(3, 1, 4, "D9-103")]),
    ("MI3310", 2, "174375", [(6, 10, 12, "TC-205")]),
    ("MI3090", 1, "174381", [(5, 7, 9, "D7-202")]),
    ("MI3090", 2, "174382", [(7, 1, 3, "D3-301")]),
]

ALGEBRA_NUMERIC = {
    "latex_template": r"\int_0^{a} x^{n}\,dx",
    "solution_expr": "a**(n+1)/(n+1)",
    "max_attempts": 3,
    "variables": [
        {"name": "a", "kind": "RANGE", "domain_spec": {"min": 1, "max": 5, "step": 1}},
        {"name": "n", "kind": "SET", "domain_spec": {"values": [1, 2, 3]}},
    ],
}
ALGEBRA_SERIES = {
    "latex_template": r"\sum_{k=0}^{\infty} \left(\frac{1}{a}\right)^{k}",
    "solution_expr": "a/(a-1)",
    "max_attempts": 3,
    "variables": [{"name": "a", "kind": "RANGE", "domain_spec": {"min": 2, "max": 9, "step": 1}}],
}
SUM_TESTS = [{"input": "1 2\n", "output": "3\n", "is_sample": True}, {"input": "-5 12\n", "output": "7\n"},
             {"input": "1000000 1000000\n", "output": "2000000\n"}]
REVERSE_TESTS = [{"input": "abc\n", "output": "cba\n", "is_sample": True}, {"input": "racecar\n", "output": "racecar\n"}]
CPP_SUM = "#include <iostream>\nint main(){long long a,b;std::cin>>a>>b;std::cout<<a+b<<\"\\n\";}\n"


def coding(title, score, tests, description):
    return {"title": title, "type": "CODING", "max_score": str(score), "description": description,
            "coding": {"time_limit_ms": 1000, "memory_limit_kb": 65536, "languages": ["C", "CPP", "PYTHON"]},
            "tests": tests}


def algebra(title, score, spec):
    return {"title": title, "type": "ALGEBRA", "max_score": str(score), "algebra": spec}


def regular(title, score, description):
    return {"title": title, "type": "REGULAR", "max_score": str(score), "score_policy": "LAST", "description": description}


# Mỗi học phần hai assignment: một đã qua hạn (có bài nộp, có điểm), một sắp tới hạn (sinh viên còn phải làm)
WORK = {
    "MI1121": [
        ("Bài tập tuần 9: Tích phân", "Làm cả hai bài, mỗi bài được nộp tối đa 3 lần.", -12,
         [algebra("Tích phân xác định", 6, ALGEBRA_NUMERIC), algebra("Tổng chuỗi hình học", 4, ALGEBRA_SERIES)]),
        ("Bài tập tuần 12: Chuỗi số", "Bài 3 nộp ảnh chụp hoặc PDF lời giải viết tay.", 5,
         [algebra("Tích phân với tham số", 4, ALGEBRA_NUMERIC), algebra("Tổng chuỗi", 3, ALGEBRA_SERIES),
          regular("Trình bày lời giải xét hội tụ", 3, "Xét sự hội tụ của chuỗi Σ 1/n^p theo p, trình bày đủ các bước.")]),
    ],
    "MI3310": [
        ("Lab 1: Nhập xuất và biểu thức", "Nộp code lên hệ thống và báo cáo ngắn.", -9,
         [coding("Tổng hai số", 7, SUM_TESTS, "Đọc hai số nguyên a, b (|a|, |b| ≤ 10^9), in a + b."),
          regular("Báo cáo lab 1", 3, "Báo cáo 1-2 trang: cách làm, các trường hợp đã thử.")]),
        ("Lab 2: Xâu ký tự", "Hai bài lập trình, chấm tự động bằng test.", 6,
         [coding("Đảo ngược xâu", 6, REVERSE_TESTS, "Đọc một xâu (không có dấu cách), in xâu đảo ngược."),
          coding("Tổng hai số lớn", 4, SUM_TESTS, "Như bài tổng hai số nhưng a, b có thể tới 10^18.")]),
    ],
    "MI3090": [
        ("Bài tập lớn giữa kì", "Nộp mã nguồn và báo cáo trong một tệp nén.", -7,
         [regular("Cài đặt bảng băm", 10, "Cài đặt bảng băm mở địa chỉ, đo thời gian với 10^5 khóa, nộp tệp .zip.")]),
        ("Tuần 12: Cây nhị phân", "Một bài lập trình, một câu Toán và một báo cáo ngắn.", 4,
         [coding("Tổng hai số (khởi động)", 5, SUM_TESTS, "Bài khởi động: đọc a, b, in a + b."),
          algebra("Đếm số nút", 2, ALGEBRA_SERIES),
          regular("Vẽ cây sau khi chèn", 3, "Chèn lần lượt 50, 30, 70, 20, 40, 60, 80 vào cây BST, nộp hình vẽ.")]),
    ],
}

POSTS = {
    "MI1121": ("Lịch thi giữa kì", "Thi giữa kì vào buổi học tuần 10, 60 phút, được mang một tờ A4 công thức.",
               "Thầy ơi bài tích phân em nhập đáp án dạng phân số được không ạ?", "Được em, ví dụ 7/3, hệ thống tự quy đổi."),
    "MI3310": ("Nộp lab đúng hạn", "Lab nộp trễ bị ghi nộp trễ; sau hạn đóng hệ thống không nhận bài nữa.",
               "Lab 2 có được dùng thư viện string không ạ?", "Được dùng std::string, không dùng std::reverse."),
    "MI3090": ("Bài tập lớn", "Nhóm tối đa 2 người, mỗi người vẫn nộp một bản trên hệ thống.",
               "Báo cáo bài tập lớn có cần đo bộ nhớ không thầy?", "Không bắt buộc, chỉ cần đo thời gian."),
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if "--xoa-het" not in sys.argv:
        raise SystemExit("Script XÓA MỌI LỚP HỌC rồi tạo lại dữ liệu trình diễn. Chạy lại với --xoa-het nếu chắc chắn.")
    rnd = random.Random(2026)
    wipe()
    client = TestClient(app)
    call = lambda method, url, headers, **kw: check(client.request(method, url, headers=headers, **kw))

    def login(email):
        r = client.post("/auth/login", json={"email": email, "password": PASSWORD})
        return {"Authorization": "Bearer " + r.json()["access_token"]} if r.status_code == 200 else None

    gv = login(LECTURER)
    with SessionLocal() as db:
        lecturer_id = db.scalar(select(User.id).where(User.email == LECTURER))
        pool = [tuple(r) for r in db.execute(
            select(User.id, User.email, User.full_name).where(
                User.role == "STUDENT", User.email.like("sv%@sis.hust.edu.vn"), User.full_name.not_like("SV%"))
            .order_by(User.id)
        )]
    tokens: dict[int, dict] = {}

    def usable(students):
        """Sinh viên đăng nhập được bằng mật khẩu thử (vài tài khoản cũ dùng mật khẩu khác thì bỏ qua)."""
        for s in students:
            tok = tokens.get(s[0]) or login(s[1])
            if tok:
                tokens[s[0]] = tok
                yield s

    star = next(usable(s for s in pool if s[2] == STAR))
    others = usable(s for s in pool if s[0] != star[0])
    today = date.today()

    for ci, (code, group, class_code, slots) in enumerate(CLASSES):
        name, credits, f_qt, f_hp = COURSES[code]
        room = call("POST", "/classrooms", gv, json={
            "course_code": code, "course_name": name, "credits": credits, "class_code": class_code,
            "name": f"{name} - nhóm {group}", "semester": SEMESTER,
            "schedules": [{"weekday": d, "period_from": a, "period_to": b, "room": r} for d, a, b, r in slots],
        })
        base = f"/classrooms/{room['id']}"
        call("PUT", f"{base}/grades/scheme", gv, json={**{f"max_{k}": "10" for k in "tc bt dd gk ck qt hp".split()},
                                                       "formula_qt": f_qt, "formula_hp": f_hp})
        members = [star] if group == 1 else []
        members += [next(others) for _ in range(PER_CLASS - len(members))]
        for sid, *_ in members:
            call("POST", "/classrooms/join", tokens[sid], json={"join_code": room["join_code"]})

        # Bảng tin: thông báo của giảng viên, câu hỏi của sinh viên và câu trả lời
        title, body, question, answer = POSTS[code]
        call("POST", f"{base}/posts", gv, json={"title": title, "content": body})
        q = call("POST", f"{base}/posts", tokens[members[1][0]], json={"content": question})
        call("POST", f"{base}/posts", gv, json={"content": answer, "parent_id": q["id"]})

        # Assignment: tạo với hạn trong tương lai để sinh viên nộp được, rồi dời hạn của bài cũ về quá khứ
        for title, desc, due_in, items in WORK[code]:
            due = datetime.now(UTC).replace(hour=16, minute=59, second=0, microsecond=0) + timedelta(days=max(due_in, 1))
            g = call("POST", f"{base}/groups", gv, json={
                "title": title, "description": desc, "total_score": str(sum(Decimal(i["max_score"]) for i in items)),
                "due_at": due.isoformat(), "close_at": (due + timedelta(days=2)).isoformat(), "items": items,
            })
            if due_in < 0:
                for a in g["items"]:
                    submit_past(call, a, members, tokens, lecturer_id, rnd)
                past = datetime.now(UTC) + timedelta(days=due_in)
                call("PATCH", f"{base}/groups/{g['id']}", gv, json={
                    "due_at": past.isoformat(), "close_at": (past + timedelta(days=2)).isoformat()})
            else:  # bài sắp tới hạn: một vài sinh viên đã làm câu Toán
                for a in (x for x in g["items"] if x["type"] == "ALGEBRA"):
                    submit_algebra(call, a, members[:2], tokens, rnd, right_rate=1.0)

        # Điểm danh các buổi cố định của 5 tuần gần nhất
        weekdays = {d for d, *_ in slots}
        absent: dict[int, int] = {}
        for back in range(35, 0, -1):
            day = today - timedelta(days=back)
            if (day.isoweekday() + 1) not in weekdays:
                continue
            marks = []
            for sid, *_ in members:
                st = rnd.choices(["PRESENT", "LATE", "EXCUSED", "ABSENT"], [86, 6, 3, 5])[0]
                absent[sid] = absent.get(sid, 0) + (st == "ABSENT")
                marks.append({"student_id": sid, "status": st})
            call("PUT", f"{base}/attendance/{day.isoformat()}", gv, json={"records": marks})

        # Bảng điểm: tích cực và giữa kì đã có, cuối kì chưa thi; vắng nhiều thì trừ điểm danh
        for sid, *_ in members:
            grade = {"tc": str(rnd.choice([7, 8, 8.5, 9, 10])), "gk": str(rnd.choice([5, 6, 6.5, 7, 7.5, 8, 9]))}
            if absent.get(sid, 0) >= 1:
                grade["dd"] = str(max(0, 10 - 2 * absent[sid]))
            call("PATCH", f"{base}/grades/{sid}", gv, json=grade)

        if ci == 0:  # nghỉ buổi thứ hai tới, học bù sáng thứ bảy tuần sau
            nxt = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
            call("POST", f"{base}/makeups", gv, json={
                "session_date": (nxt + timedelta(days=5)).isoformat(), "period_from": 1, "period_to": 4,
                "room": "D5-106", "replaces_date": nxt.isoformat()})
        print(f"Đã tạo {room['name']} ({code}-{class_code}): {len(members)} sinh viên, mã tham gia {room['join_code']}")


def submit_past(call, a, members, tokens, lecturer_id, rnd):
    if a["type"] == "ALGEBRA":
        submit_algebra(call, a, members, tokens, rnd, right_rate=0.7)
    elif a["type"] == "REGULAR":  # nộp tệp rồi giảng viên chấm (chưa có API chấm tay: ghi thẳng điểm)
        for sid, *_ in members[:-1]:  # một bạn không nộp
            call("POST", f"/assignments/{a['id']}/turn-in", tokens[sid],
                 files=[("files", ("bai_lam.pdf", b"%PDF-1.4\n% bai lam minh hoa\n", "application/pdf"))])
        with SessionLocal() as db:
            for sid, *_ in members[:-1]:
                sa = db.get(StudentAssignment, (a["id"], sid))
                sa.final_score = Decimal(str(round(rnd.uniform(0.6, 1.0) * float(a["max_score"]) * 4) / 4))
                sa.graded_by, sa.business_status, sa.returned_at = lecturer_id, "RETURNED", datetime.now(UTC)
            db.commit()
    else:  # bài lập trình cũ: kết quả chấm sẵn (máy chấm không cần chạy để có dữ liệu trình diễn)
        with SessionLocal() as db:
            assignment = db.get(Assignment, a["id"])
            for i, (sid, *_) in enumerate(members):
                ok = i < len(members) - 1
                db.add(Submission(
                    assignment_id=a["id"], student_id=sid, attempt_no=1, language="CPP", source_code=CPP_SUM,
                    judge_status="JUDGED", verdict="AC" if ok else "WA",
                    auto_score=assignment.max_score if ok else assignment.max_score / 3,
                ))
                mark_turned_in(db.get(StudentAssignment, (a["id"], sid)), assignment, datetime.now(UTC))
                db.flush()
                refresh_official(db, assignment, sid)
            db.commit()


def submit_algebra(call, a, members, tokens, rnd, right_rate):
    for sid, *_ in members:
        call("GET", f"/assignments/{a['id']}/problem", tokens[sid])  # sinh đề riêng của sinh viên
        with SessionLocal() as db:
            correct = db.scalar(select(AlgebraInstance.correct_answer).where(
                AlgebraInstance.assignment_id == a["id"], AlgebraInstance.student_id == sid))
        answer = correct if rnd.random() < right_rate else str(float(correct) + 1)
        call("POST", "/submissions", tokens[sid], json={"assignment_id": a["id"], "answer_text": answer})


def check(r):
    if r.status_code >= 400:
        raise SystemExit(f"{r.request.method} {r.request.url.path} -> {r.status_code}: {r.text[:300]}")
    return r.json() if r.content else None


def wipe() -> None:
    """Xóa mọi lớp (các bảng con xóa theo), rồi xóa tệp không còn gì tham chiếu, cả trên kho S3."""
    with SessionLocal() as db:
        n = db.execute(text("DELETE FROM classrooms")).rowcount
        keys = db.scalars(text("""
            DELETE FROM files f
            WHERE NOT EXISTS (SELECT 1 FROM assignment_files x WHERE x.file_id = f.id)
              AND NOT EXISTS (SELECT 1 FROM submission_files x WHERE x.file_id = f.id)
              AND NOT EXISTS (SELECT 1 FROM test_cases x WHERE f.id IN (x.input_file_id, x.output_file_id))
              AND NOT EXISTS (SELECT 1 FROM resources x WHERE x.file_id = f.id)
            RETURNING storage_key
        """)).all()
        db.commit()
    for key in keys:
        storage.delete(key)
    print(f"Đã xóa {n} lớp và {len(keys)} tệp không còn dùng")


if __name__ == "__main__":
    main()
