"""Chạy EXPLAIN (ANALYZE, BUFFERS) cho các truy vấn tần suất cao (Bảng chỉ mục, báo cáo tuần 5).

Chạy sau scripts.seed_fake:  python -m scripts.explain_indexes
In ra kế hoạch thực thi và bảng tóm tắt: chỉ mục được dùng, thời gian thực thi.
"""

import re
import sys

from sqlalchemy import text

from app.db import engine

# (số thứ tự trong bảng chỉ mục tuần 5, mô tả, câu SQL; :sid/:aid/:cid/:col/:room lấy từ dữ liệu mẫu)
QUERIES = [
    (3, "Lớp của tôi (sinh viên)",
     "SELECT c.* FROM classrooms c JOIN enrollments e ON e.classroom_id = c.id "
     "WHERE e.student_id = :sid AND e.status = 'ACTIVE'"),
    (4, "Bài tập của lớp theo hạn nộp",
     "SELECT * FROM assignments WHERE classroom_id = :room ORDER BY due_at"),
    (5, "Việc cần làm của sinh viên",
     "SELECT assignment_id FROM student_assignments WHERE student_id = :sid AND business_status = 'NOT_TURNED_IN'"),
    (6, "Bài nộp của một bài tập, mới nhất trước",
     "SELECT id, student_id, submitted_at, verdict FROM submissions WHERE assignment_id = :aid "
     "ORDER BY submitted_at DESC LIMIT 50"),
    (8, "Bài đang chờ chấm bị treo",
     "SELECT id FROM submissions WHERE judge_status IN ('PENDING','QUEUED','COMPILING','RUNNING') "
     "AND submitted_at < now() - interval '2 minutes'"),
    (10, "Mở sổ điểm của lớp",
     "SELECT g.* FROM grade_columns c JOIN grade_entries g ON g.column_id = c.id "
     "WHERE c.classroom_id = :room ORDER BY c.position"),
    (11, "Bảng điểm cá nhân", "SELECT * FROM grade_entries WHERE student_id = :sid"),
    (13, "Đếm buổi vắng của sinh viên trong lớp",
     "SELECT count(*) FROM attendance_records r JOIN attendance_sessions s ON s.id = r.session_id "
     "WHERE r.student_id = :sid AND s.classroom_id = :room AND r.status = 'ABSENT'"),
    (14, "Thông báo chưa đọc",
     "SELECT id, title FROM notifications WHERE student_id = :sid AND is_read = false ORDER BY created_at DESC"),
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252, không in được tiếng Việt
    with engine.connect() as conn:
        conn.execute(text("ANALYZE"))
        sid, room = conn.execute(text("SELECT student_id, classroom_id FROM enrollments ORDER BY student_id LIMIT 1 OFFSET 1234")).one()
        aid = conn.scalar(text("SELECT id FROM assignments WHERE classroom_id = :room LIMIT 1"), {"room": room})
        params = {"sid": sid, "room": room, "aid": aid}

        def explain(sql: str) -> str:
            return "\n".join(r[0] for r in conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {sql}"), params))

        def exec_ms(plan: str) -> float:
            return float(re.search(r"Execution Time: ([\d.]+) ms", plan).group(1))

        summary = []
        for no, label, sql in QUERIES:
            explain(sql)  # chạy một lần cho dữ liệu vào bộ đệm, để hai lần đo dưới đây công bằng
            plan = explain(sql)
            used = sorted(set(re.findall(r"(?:Index Scan|Index Only Scan)(?: Backward)? using (\w+)|Bitmap Index Scan on (\w+)", plan)))
            used = sorted({a or b for a, b in used})
            seq = sorted(set(re.findall(r"Seq Scan on (\w+)", plan)))
            # Đo lại khi cấm trình lập kế hoạch dùng chỉ mục, để thấy chỉ mục giúp được bao nhiêu
            conn.execute(text("SET enable_indexscan = off; SET enable_bitmapscan = off; SET enable_indexonlyscan = off"))
            no_index_ms = exec_ms(explain(sql))
            conn.execute(text("RESET enable_indexscan; RESET enable_bitmapscan; RESET enable_indexonlyscan"))
            summary.append((no, label, used, seq, exec_ms(plan), no_index_ms))
            print(f"\n===== #{no} {label}\n{plan}")

        print("\n===== Tóm tắt (ms: có chỉ mục / cấm dùng chỉ mục)")
        print(f"{'#':>3}  {'Truy vấn':<40} {'ms':>7} {'không CM':>9}  Chỉ mục dùng / quét tuần tự")
        for no, label, used, seq, ms, no_ms in summary:
            print(
                f"{no:>3}  {label:<40} {ms:>7.3f} {no_ms:>9.3f}  {', '.join(used) or '-'}"
                + (f"  | Seq Scan: {', '.join(seq)}" if seq else "")
            )


if __name__ == "__main__":
    main()
