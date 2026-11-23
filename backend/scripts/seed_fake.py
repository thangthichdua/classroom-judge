"""Sinh dữ liệu giả lập để kiểm chứng chỉ mục (kế hoạch tuần 5, Mục 4).

50 lớp x 60 sinh viên x 10 bài, khoảng 30 000 bài nộp, 45 000 bản ghi điểm danh.
Chỉ chạy trên CSDL trống:  python -m scripts.seed_fake
"""

import random
import sys
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, insert, select

from app.db import SessionLocal
from app.models import (
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Classroom,
    CodingAssignment,
    Course,
    Enrollment,
    GradeColumn,
    GradeEntry,
    Lecturer,
    Notification,
    Student,
    StudentAssignment,
    Submission,
    User,
)
from app.security import hash_password

CLASSES, PER_CLASS, ASSIGNMENTS, SESSIONS, LECTURERS = 50, 60, 10, 15, 10


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252, không in được tiếng Việt
    rnd = random.Random(7)
    pw = hash_password("matkhau-123")  # băm một lần, dùng chung: băm Argon2 30 000 lần mất vài phút
    now = datetime.now(UTC)
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            raise SystemExit("CSDL đã có dữ liệu; script này chỉ chạy trên CSDL trống")

        def bulk(model, rows, returning=None):
            if returning is None:
                db.execute(insert(model), rows)
                return None
            return list(db.scalars(insert(model).returning(returning), rows))

        lec_ids = bulk(
            User,
            [dict(full_name=f"GV {i}", email=f"gv{i}@hust.edu.vn", password_hash=pw, role="LECTURER") for i in range(LECTURERS)],
            User.id,
        )
        bulk(Lecturer, [dict(user_id=u, staff_code=f"GV{u:04d}", department="Toán Tin") for u in lec_ids])
        n_students = CLASSES * PER_CLASS
        stu_ids = bulk(
            User,
            [dict(full_name=f"SV {i}", email=f"sv{i}@sis.hust.edu.vn", password_hash=pw, role="STUDENT") for i in range(n_students)],
            User.id,
        )
        bulk(Student, [dict(user_id=u, mssv=f"2023{i:06d}") for i, u in enumerate(stu_ids)])
        bulk(Course, [dict(code="MI3370", name="Đồ án II", credits=3)])

        room_ids = bulk(
            Classroom,
            [
                dict(lecturer_id=lec_ids[c % LECTURERS], course_code="MI3370", class_code=f"{100000 + c}", name=f"Lớp {c}",
                     semester="20261", join_code=f"SEED{c:04d}")
                for c in range(CLASSES)
            ],
            Classroom.id,
        )
        members = {r: stu_ids[c * PER_CLASS:(c + 1) * PER_CLASS] for c, r in enumerate(room_ids)}
        bulk(Enrollment, [dict(classroom_id=r, student_id=s) for r, ss in members.items() for s in ss])

        sub_rows, sa_rows = [], []
        for r, ss in members.items():
            a_ids = bulk(
                Assignment,
                [
                    dict(
                        classroom_id=r,
                        title=f"Bài {k}",
                        type="CODING",
                        max_score=10,
                        due_at=now + timedelta(days=k - 5),
                        close_at=now + timedelta(days=k - 3),
                    )
                    for k in range(ASSIGNMENTS)
                ],
                Assignment.id,
            )
            bulk(CodingAssignment, [dict(assignment_id=a, time_limit_ms=1000, memory_limit_kb=262144) for a in a_ids])
            for a in a_ids:
                for s in ss:
                    sa_rows.append(dict(assignment_id=a, student_id=s, business_status="TURNED_IN"))
                    # 0,5% bài còn đang chờ chấm: đúng tỉ lệ mà chỉ mục một phần (#8) nhắm tới
                    status = "PENDING" if rnd.random() < 0.005 else "JUDGED"
                    sub_rows.append(
                        dict(
                            assignment_id=a,
                            student_id=s,
                            attempt_no=1,
                            submitted_at=now - timedelta(minutes=rnd.randint(0, 20000)),
                            judge_status=status,
                            verdict=None if status == "PENDING" else rnd.choice(["AC", "WA", "TLE"]),
                            language="CPP",
                            source_code="int main(){}",
                        )
                    )
        bulk(StudentAssignment, sa_rows)
        bulk(Submission, sub_rows)

        col_rows, entry_rows, ses_rows = [], [], []
        for r in room_ids:
            col_rows += [
                dict(classroom_id=r, name=n, position=i, weight=w, source="MANUAL")
                for i, (n, w) in enumerate([("Chuyên cần", 10), ("Bài tập", 30), ("Giữa kỳ", 20), ("Cuối kỳ", 40)])
            ]
            ses_rows += [
                dict(classroom_id=r, session_date=date(2026, 9, 7) + timedelta(weeks=w), duration_min=10, late_after_min=5, status="CLOSED")
                for w in range(SESSIONS)
            ]
        col_ids = bulk(GradeColumn, col_rows, GradeColumn.id)
        col_room = {cid: row["classroom_id"] for cid, row in zip(col_ids, col_rows, strict=True)}
        for cid, r in col_room.items():
            entry_rows += [dict(column_id=cid, student_id=s, value=round(rnd.uniform(3, 10), 2)) for s in members[r]]
        bulk(GradeEntry, entry_rows)
        ses_ids = bulk(AttendanceSession, ses_rows, AttendanceSession.id)
        bulk(
            AttendanceRecord,
            [
                dict(session_id=sid, student_id=s, status=rnd.choices(["PRESENT", "LATE", "ABSENT"], [85, 10, 5])[0])
                for sid, row in zip(ses_ids, ses_rows, strict=True)
                for s in members[row["classroom_id"]]
            ],
        )
        bulk(
            Notification,
            [dict(student_id=s, title="Nhắc nộp bài", content="...", kind="AUTO", is_read=rnd.random() < 0.9) for s in stu_ids for _ in range(5)],
        )
        db.commit()
        print(
            f"Đã sinh: {len(stu_ids)} sinh viên, {len(room_ids)} lớp, {len(sub_rows)} bài nộp, "
            f"{len(entry_rows)} ô điểm, {len(ses_ids) * PER_CLASS} bản ghi điểm danh"
        )


if __name__ == "__main__":
    main()
