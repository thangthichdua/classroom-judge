"""Lược đồ CSDL theo thiết kế tuần 5 (31 bảng, chuẩn 3NF).

Quy ước: khóa chính BIGINT IDENTITY, thời gian TIMESTAMPTZ, điểm NUMERIC,
giá trị liệt kê là VARCHAR + CHECK. Tên ràng buộc do NAMING trong app.db đặt.
"""

from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

MAX_FILE_BYTES = 50 * 1024 * 1024  # NFR 1
MAX_SOURCE_BYTES = 65536


def _in(column: str, *values: str) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def pk_id() -> Mapped[int]:
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


def created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- Nhóm 1: Người dùng


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", "STUDENT", "LECTURER"), name="role"),)

    id: Mapped[int] = pk_id()
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    # Chuỗi Argon2id dài khoảng 97 ký tự; để 255 cho an toàn khi đổi tham số băm
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = created_at()

    student: Mapped["Student | None"] = relationship(back_populates="user")
    lecturer: Mapped["Lecturer | None"] = relationship(back_populates="user")


class Lecturer(Base):
    __tablename__ = "lecturers"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    staff_code: Mapped[str] = mapped_column(String(20), unique=True)
    department: Mapped[str] = mapped_column(String(100))

    user: Mapped[User] = relationship(back_populates="lecturer")


class Student(Base):
    __tablename__ = "students"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    mssv: Mapped[str] = mapped_column(String(10), unique=True)
    admin_class: Mapped[str | None] = mapped_column(String(20))

    user: Mapped[User] = relationship(back_populates="student")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = pk_id()
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = created_at()


# ---------------------------------------------------------------- Nhóm 2: Lớp học


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (CheckConstraint("credits > 0", name="credits"),)

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    credits: Mapped[int] = mapped_column(SmallInteger)


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (
        CheckConstraint(_in("status", "ACTIVE", "ARCHIVED"), name="status"),
        CheckConstraint("rounding_digits IN (1, 2)", name="rounding_digits"),
        # Mã lớp do phòng đào tạo cấp (khác mã tham gia): 6 chữ số, không trùng trong một học kỳ
        CheckConstraint("class_code ~ '^[0-9]{6}$'", name="class_code"),
        UniqueConstraint("semester", "class_code"),
    )

    id: Mapped[int] = pk_id()
    lecturer_id: Mapped[int] = mapped_column(ForeignKey("lecturers.user_id"), index=True)
    course_code: Mapped[str] = mapped_column(ForeignKey("courses.code"))
    class_code: Mapped[str] = mapped_column(String(6))
    name: Mapped[str] = mapped_column(String(100))
    semester: Mapped[str] = mapped_column(String(5))
    join_code: Mapped[str] = mapped_column(String(8), unique=True)
    status: Mapped[str] = mapped_column(String(10), server_default="ACTIVE")
    rounding_digits: Mapped[int] = mapped_column(SmallInteger, server_default="2")
    created_at: Mapped[datetime] = created_at()

    course: Mapped[Course] = relationship()
    schedules: Mapped[list["ClassSchedule"]] = relationship(
        cascade="all, delete-orphan", order_by="[ClassSchedule.weekday, ClassSchedule.start_time]"
    )
    makeups: Mapped[list["ClassMakeup"]] = relationship(
        cascade="all, delete-orphan", order_by="[ClassMakeup.session_date, ClassMakeup.start_time]"
    )


# Buổi học: theo tiết (period_from..period_to, 1-6 sáng, 7-12 chiều) hoặc theo giờ tự chọn (tiết NULL).
# start_time/end_time luôn có (tính từ tiết nếu chọn theo tiết) để thời khóa biểu chỉ cần đọc giờ.
_SLOT_CHECKS = (
    "(period_from IS NULL) = (period_to IS NULL) AND (period_from IS NULL OR period_from <= period_to)",
    "start_time < end_time",
)


class ClassSchedule(Base):
    """Lịch học cố định hằng tuần."""

    __tablename__ = "class_schedules"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 2 AND 8", name="weekday"),
        CheckConstraint(_SLOT_CHECKS[0], name="period"),
        CheckConstraint(_SLOT_CHECKS[1], name="time"),
    )

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    weekday: Mapped[int] = mapped_column(SmallInteger)  # 2 = thứ hai ... 8 = chủ nhật
    period_from: Mapped[int | None] = mapped_column(SmallInteger)
    period_to: Mapped[int | None] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    room: Mapped[str] = mapped_column(String(20))


class ClassMakeup(Base):
    """Buổi học bù một lần; replaces_date = ngày buổi học cố định bị nghỉ (nếu bù cho buổi đó)."""

    __tablename__ = "class_makeups"
    __table_args__ = (
        CheckConstraint(_SLOT_CHECKS[0], name="period"),
        CheckConstraint(_SLOT_CHECKS[1], name="time"),
    )

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    session_date: Mapped[date] = mapped_column(Date)
    period_from: Mapped[int | None] = mapped_column(SmallInteger)
    period_to: Mapped[int | None] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    room: Mapped[str] = mapped_column(String(20))
    replaces_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = created_at()


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (CheckConstraint(_in("status", "ACTIVE", "DROPPED"), name="status"),)

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), primary_key=True)
    # Chỉ mục #3: "Lớp của tôi" theo chiều sinh viên
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id"), primary_key=True, index=True)
    joined_at: Mapped[datetime] = created_at()
    status: Mapped[str] = mapped_column(String(10), server_default="ACTIVE")
    process_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    exam_banned: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class Announcement(Base):
    """Bảng tin của lớp (kiểu Teams): bài đăng gốc (parent_id NULL, có thể có tiêu đề) và trả lời."""

    __tablename__ = "announcements"

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("announcements.id", ondelete="CASCADE"), index=True)
    title: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()

    author: Mapped[User] = relationship()


class Resource(Base):
    __tablename__ = "resources"

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id"))
    title: Mapped[str] = mapped_column(String(200))
    week_no: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = created_at()


# ---------------------------------------------------------------- Nhóm 3: Tệp


class File(Base):
    __tablename__ = "files"
    __table_args__ = (
        CheckConstraint(f"size_bytes BETWEEN 0 AND {MAX_FILE_BYTES}", name="size_bytes"),
        CheckConstraint(_in("scan_status", "PENDING", "CLEAN", "INFECTED"), name="scan_status"),
    )

    id: Mapped[int] = pk_id()
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    scan_status: Mapped[str] = mapped_column(String(10), server_default="PENDING")
    created_at: Mapped[datetime] = created_at()


class AssignmentFile(Base):
    __tablename__ = "assignment_files"

    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id"), primary_key=True)


class SubmissionFile(Base):
    __tablename__ = "submission_files"

    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("files.id"), primary_key=True)


# ---------------------------------------------------------------- Nhóm 4: Bài tập


class AssignmentGroup(Base):
    """Một "assignment" như của Teams: nhóm nhiều bài (Toán, lập trình, nộp tệp) chung hạn nộp.
    Tổng điểm = tổng max_score các bài con (không lưu riêng để không lệch nhau khi sửa điểm một bài)."""

    __tablename__ = "assignment_groups"
    __table_args__ = (CheckConstraint("due_at <= close_at", name="due_before_close"),)

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    close_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()

    items: Mapped[list["Assignment"]] = relationship(order_by="Assignment.id")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint(_in("type", "REGULAR", "CODING", "ALGEBRA"), name="type"),
        CheckConstraint(_in("audience", "ALL", "SELECTED"), name="audience"),
        CheckConstraint(_in("score_policy", "BEST", "LAST"), name="score_policy"),
        CheckConstraint("max_score > 0", name="max_score"),
        CheckConstraint("due_at <= close_at", name="due_before_close"),
        # Bài tập chỉ liên kết được cột điểm của chính lớp mình
        ForeignKeyConstraint(
            ["grade_column_id", "classroom_id"],
            ["grade_columns.id", "grade_columns.classroom_id"],
            name="fk_assignments_grade_column_same_class",
        ),
        Index("ix_assignments_classroom_id_due_at", "classroom_id", "due_at"),  # chỉ mục #4
    )

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"))
    group_id: Mapped[int] = mapped_column(ForeignKey("assignment_groups.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    type: Mapped[str] = mapped_column(String(10))
    max_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    close_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_makeup: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    audience: Mapped[str] = mapped_column(String(10), server_default="ALL")
    score_policy: Mapped[str] = mapped_column(String(5), server_default="BEST")
    grade_column_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = created_at()

    coding: Mapped["CodingAssignment | None"] = relationship(cascade="all, delete-orphan")
    algebra: Mapped["AlgebraAssignment | None"] = relationship(cascade="all, delete-orphan")
    # Tệp đề đính kèm (bài nộp tệp như assignment của Teams)
    files: Mapped[list[File]] = relationship(secondary="assignment_files", order_by="File.id")


class CodingAssignment(Base):
    __tablename__ = "coding_assignments"
    __table_args__ = (
        CheckConstraint("time_limit_ms BETWEEN 100 AND 10000", name="time_limit_ms"),
        CheckConstraint("memory_limit_kb BETWEEN 16384 AND 1048576", name="memory_limit_kb"),
    )

    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), primary_key=True)
    time_limit_ms: Mapped[int] = mapped_column(Integer)
    memory_limit_kb: Mapped[int] = mapped_column(Integer)

    languages: Mapped[list["CodingLanguage"]] = relationship(cascade="all, delete-orphan")


class CodingLanguage(Base):
    __tablename__ = "coding_languages"
    __table_args__ = (CheckConstraint(_in("language", "C", "CPP", "PYTHON"), name="language"),)

    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("coding_assignments.assignment_id", ondelete="CASCADE"), primary_key=True
    )
    language: Mapped[str] = mapped_column(String(10), primary_key=True)


class TestCase(Base):
    __tablename__ = "test_cases"
    __test__ = False  # không phải lớp kiểm thử của pytest
    __table_args__ = (
        UniqueConstraint("assignment_id", "ordinal"),
        CheckConstraint("weight > 0", name="weight"),
    )

    id: Mapped[int] = pk_id()
    assignment_id: Mapped[int] = mapped_column(ForeignKey("coding_assignments.assignment_id", ondelete="CASCADE"))
    ordinal: Mapped[int] = mapped_column(SmallInteger)
    input_file_id: Mapped[int] = mapped_column(ForeignKey("files.id"))
    output_file_id: Mapped[int] = mapped_column(ForeignKey("files.id"))
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="1")
    is_sample: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class AlgebraAssignment(Base):
    __tablename__ = "algebra_assignments"
    __table_args__ = (
        CheckConstraint("tolerance > 0", name="tolerance"),
        CheckConstraint("max_attempts >= 1", name="max_attempts"),
        CheckConstraint(_in("question_type", "NUMERIC", "SINGLE", "MULTIPLE", "LOGIC"), name="question_type"),
        CheckConstraint("columns IN (1, 2, 4)", name="columns"),
    )

    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), primary_key=True)
    latex_template: Mapped[str] = mapped_column(Text)
    solution_expr: Mapped[str] = mapped_column(Text)
    tolerance: Mapped[float] = mapped_column(Double, server_default="1e-6")
    max_attempts: Mapped[int] = mapped_column(SmallInteger)
    # Trắc nghiệm kế thừa đồ án 1 (migration 0005)
    question_type: Mapped[str] = mapped_column(String(10), server_default="NUMERIC")
    options: Mapped[list] = mapped_column(JSONB, server_default="[]")
    correct: Mapped[list] = mapped_column(JSONB, server_default="[]")
    logic_rule: Mapped[str] = mapped_column(Text, server_default="")
    columns: Mapped[int] = mapped_column(SmallInteger, server_default="1")

    variables: Mapped[list["VariableDef"]] = relationship(cascade="all, delete-orphan", order_by="VariableDef.id")


class VariableDef(Base):
    __tablename__ = "variable_defs"
    __table_args__ = (
        UniqueConstraint("assignment_id", "name"),
        CheckConstraint(_in("kind", "RANGE", "SET", "FUNCTION"), name="kind"),
    )

    id: Mapped[int] = pk_id()
    assignment_id: Mapped[int] = mapped_column(ForeignKey("algebra_assignments.assignment_id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(10))
    domain_spec: Mapped[dict] = mapped_column(JSONB)


class AlgebraInstance(Base):
    __tablename__ = "algebra_instances"
    __table_args__ = (UniqueConstraint("assignment_id", "student_id"),)

    id: Mapped[int] = pk_id()
    assignment_id: Mapped[int] = mapped_column(ForeignKey("algebra_assignments.assignment_id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id"))
    seed: Mapped[int] = mapped_column(BigInteger)
    params: Mapped[dict] = mapped_column(JSONB)
    correct_answer: Mapped[str] = mapped_column(Text)  # số (repr float) hoặc chữ cái đúng "A,C"
    statement: Mapped[str | None] = mapped_column(Text)  # NULL với đề sinh trước 0005: tính lại bằng render()
    choices: Mapped[list | None] = mapped_column(JSONB)


# ---------------------------------------------------------------- Nhóm 5: Bài nộp & chấm điểm

BUSINESS_STATUSES = ("NOT_TURNED_IN", "TURNED_IN", "TURNED_IN_LATE", "RESUBMITTED", "RETURNED")
JUDGE_STATUSES = ("PENDING", "QUEUED", "COMPILING", "RUNNING", "JUDGED", "SYSTEM_ERROR")


class StudentAssignment(Base):
    __tablename__ = "student_assignments"
    __table_args__ = (
        CheckConstraint(_in("business_status", *BUSINESS_STATUSES), name="business_status"),
        CheckConstraint("final_score >= 0", name="final_score"),
        Index("ix_student_assignments_student_id_business_status", "student_id", "business_status"),  # #5
    )

    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id"), primary_key=True)
    business_status: Mapped[str] = mapped_column(String(16), server_default="NOT_TURNED_IN")
    # Vòng tham chiếu với submissions: khóa ngoại thêm sau khi tạo cả hai bảng
    official_sub_id: Mapped[int | None] = mapped_column(
        ForeignKey("submissions.id", ondelete="SET NULL", use_alter=True)
    )
    final_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    feedback: Mapped[str | None] = mapped_column(Text)
    graded_by: Mapped[int | None] = mapped_column(ForeignKey("lecturers.user_id"))
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("assignment_id", "student_id", "attempt_no"),  # chỉ mục #7
        # Chỉ nộp được bài đã được giao: khóa ngoại phức hợp tới student_assignments
        ForeignKeyConstraint(
            ["assignment_id", "student_id"],
            ["student_assignments.assignment_id", "student_assignments.student_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("attempt_no >= 1", name="attempt_no"),
        CheckConstraint(_in("judge_status", *JUDGE_STATUSES), name="judge_status"),
        CheckConstraint(_in("verdict", "AC", "WA", "TLE", "MLE", "RTE", "CE"), name="verdict"),
        CheckConstraint(_in("language", "C", "CPP", "PYTHON"), name="language"),
        CheckConstraint(f"octet_length(source_code) <= {MAX_SOURCE_BYTES}", name="source_size"),
        CheckConstraint("octet_length(judge_message) <= 4096", name="judge_message_size"),
        Index("ix_submissions_assignment_id_submitted_at", "assignment_id", text("submitted_at DESC")),  # #6
        # #8: chỉ mục một phần cho các bài chưa chấm xong (tìm bài treo)
        Index(
            "ix_submissions_pending",
            "submitted_at",
            postgresql_where=text("judge_status IN ('PENDING', 'QUEUED', 'COMPILING', 'RUNNING')"),
        ),
    )

    id: Mapped[int] = pk_id()
    assignment_id: Mapped[int] = mapped_column(BigInteger)
    student_id: Mapped[int] = mapped_column(BigInteger)
    attempt_no: Mapped[int] = mapped_column(SmallInteger)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    judge_status: Mapped[str | None] = mapped_column(String(12))
    verdict: Mapped[str | None] = mapped_column(String(4))
    auto_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    language: Mapped[str | None] = mapped_column(String(10))
    source_code: Mapped[str | None] = mapped_column(Text)
    answer_text: Mapped[str | None] = mapped_column(Text)
    judge_message: Mapped[str | None] = mapped_column(Text)  # tuần 8: thông báo lỗi biên dịch (<= 4 KB)

    files: Mapped[list[File]] = relationship(secondary="submission_files", order_by="File.id")  # không selectin: judge_worker không có quyền đọc bảng nối


class SimilarityAlert(Base):
    """Cảnh báo hai sinh viên nộp mã giống nhau (tuần 9); giảng viên xác nhận gian lận hoặc bỏ qua."""

    __tablename__ = "similarity_alerts"
    __table_args__ = (
        UniqueConstraint("assignment_id", "student_a", "student_b"),
        CheckConstraint("student_a < student_b", name="pair_order"),
        CheckConstraint("similarity BETWEEN 0 AND 1", name="similarity"),
        CheckConstraint(_in("status", "PENDING", "CONFIRMED", "DISMISSED"), name="status"),
    )

    id: Mapped[int] = pk_id()
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"))
    student_a: Mapped[int] = mapped_column(ForeignKey("students.user_id"))
    student_b: Mapped[int] = mapped_column(ForeignKey("students.user_id"))
    sub_a_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"))
    sub_b_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"))
    similarity: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    status: Mapped[str] = mapped_column(String(10), server_default="PENDING")
    note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("lecturers.user_id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class TestResult(Base):
    __tablename__ = "test_results"
    __test__ = False
    __table_args__ = (CheckConstraint(_in("verdict", "AC", "WA", "TLE", "MLE", "RTE"), name="verdict"),)

    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), primary_key=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), primary_key=True)
    verdict: Mapped[str] = mapped_column(String(4))
    time_ms: Mapped[int] = mapped_column(Integer)
    memory_kb: Mapped[int] = mapped_column(Integer)


# ---------------------------------------------------------------- Nhóm 6: Sổ điểm


class GradeColumn(Base):
    __tablename__ = "grade_columns"
    __table_args__ = (
        UniqueConstraint("id", "classroom_id"),  # đích của khóa ngoại phức hợp từ assignments
        CheckConstraint("weight BETWEEN 0 AND 100", name="weight"),
        CheckConstraint(_in("source", "MANUAL", "ATTENDANCE", "ASSIGNMENT"), name="source"),
        CheckConstraint(_in("makeup_policy", "REPLACE_LOWEST", "ADD"), name="makeup_policy"),
        Index("ix_grade_columns_classroom_id_position", "classroom_id", "position"),  # #10
    )

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(SmallInteger)
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    source: Mapped[str] = mapped_column(String(10))
    makeup_policy: Mapped[str | None] = mapped_column(String(15))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GradeEntry(Base):
    __tablename__ = "grade_entries"
    __table_args__ = (CheckConstraint("value BETWEEN 0 AND 10", name="value"),)

    column_id: Mapped[int] = mapped_column(ForeignKey("grade_columns.id", ondelete="CASCADE"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id"), primary_key=True, index=True)  # #11
    value: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    is_override: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    updated_at: Mapped[datetime] = created_at()


class GradeEntryHistory(Base):
    __tablename__ = "grade_entry_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["column_id", "student_id"],
            ["grade_entries.column_id", "grade_entries.student_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(_in("source", "MANUAL", "ATTENDANCE", "ASSIGNMENT", "RESTORE"), name="source"),
        Index(  # #12
            "ix_grade_entry_history_cell_changed_at", "column_id", "student_id", text("changed_at DESC")
        ),
    )

    id: Mapped[int] = pk_id()
    column_id: Mapped[int] = mapped_column(BigInteger)
    student_id: Mapped[int] = mapped_column(BigInteger)
    old_value: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    new_value: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    source: Mapped[str] = mapped_column(String(12))
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # NULL = hệ thống
    changed_at: Mapped[datetime] = created_at()


GRADE_ITEMS = ("tc", "bt", "dd", "gk", "ck", "qt", "hp")  # tích cực, bài tập, điểm danh, giữa kì, cuối kì, quá trình, học phần
DEFAULT_FORMULA_QT = "=ROUND((TC + BT + DD + GK) / 4; 1)"
DEFAULT_FORMULA_HP = "=ROUND(0,3*QT + 0,7*CK; 1)"


class GradeScheme(Base):
    """Bảng điểm của lớp: điểm tối đa từng mục và công thức tính điểm quá trình, điểm học phần."""

    __tablename__ = "grade_schemes"
    __table_args__ = tuple(CheckConstraint(f"max_{k} > 0", name=f"max_{k}") for k in GRADE_ITEMS)

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), primary_key=True)
    max_tc: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    max_bt: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    max_dd: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    max_gk: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    max_ck: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    max_qt: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    max_hp: Mapped[Decimal] = mapped_column(Numeric(6, 2), server_default="10")
    formula_qt: Mapped[str] = mapped_column(Text, server_default=DEFAULT_FORMULA_QT)
    formula_hp: Mapped[str] = mapped_column(Text, server_default=DEFAULT_FORMULA_HP)


class StudentGrade(Base):
    """Điểm giảng viên nhập tay. NULL: điểm danh lấy tối đa, các mục khác là chưa có (tính như 0)."""

    __tablename__ = "student_grades"

    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id"), primary_key=True)
    tc: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    dd: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    gk: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    ck: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    updated_at: Mapped[datetime] = created_at()


# ---------------------------------------------------------------- Nhóm 7: Điểm danh


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        CheckConstraint(_in("status", "OPEN", "CLOSED"), name="status"),
        Index("ix_attendance_sessions_classroom_id_session_date", "classroom_id", "session_date"),  # #13
    )

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"))
    session_date: Mapped[date] = mapped_column(Date)
    pin_secret: Mapped[str | None] = mapped_column(String(32))  # NULL = điểm danh thủ công
    opened_at: Mapped[datetime] = created_at()
    duration_min: Mapped[int] = mapped_column(SmallInteger)
    late_after_min: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(8), server_default="OPEN")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (CheckConstraint(_in("status", "PRESENT", "LATE", "EXCUSED", "ABSENT"), name="status"),)

    session_id: Mapped[int] = mapped_column(ForeignKey("attendance_sessions.id", ondelete="CASCADE"), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id"), primary_key=True, index=True)  # #13
    status: Mapped[str] = mapped_column(String(10), server_default="ABSENT")
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    modified_by: Mapped[int | None] = mapped_column(ForeignKey("lecturers.user_id"))


# ---------------------------------------------------------------- Nhóm 8: Nhắc nhở & thông báo


class ReminderRule(Base):
    __tablename__ = "reminder_rules"

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    absence_limit: Mapped[int | None] = mapped_column(SmallInteger)
    missing_limit: Mapped[int | None] = mapped_column(SmallInteger)
    template: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(_in("kind", "AUTO", "MANUAL"), name="kind"),
        # #14: chỉ mục một phần cho thông báo chưa đọc
        Index(
            "ix_notifications_unread",
            "student_id",
            text("created_at DESC"),
            postgresql_where=text("is_read = false"),
        ),
    )

    id: Mapped[int] = pk_id()
    student_id: Mapped[int] = mapped_column(ForeignKey("students.user_id", ondelete="CASCADE"))
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("reminder_rules.id", ondelete="SET NULL"))
    sender_id: Mapped[int | None] = mapped_column(ForeignKey("lecturers.user_id"))
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(10))
    is_read: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = created_at()


class ExportLog(Base):
    __tablename__ = "export_logs"

    id: Mapped[int] = pk_id()
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True)
    lecturer_id: Mapped[int] = mapped_column(ForeignKey("lecturers.user_id"))
    template: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = created_at()


# ---------------------------------------------------------------- Nhóm 9: Ngân hàng đề (migration 0006)


class BankTopic(Base):
    """Chủ đề do giảng viên tự đặt trong từng học phần, ví dụ "Tích phân" của MI1111."""

    __tablename__ = "bank_topics"
    __table_args__ = (UniqueConstraint("lecturer_id", "course_code", "name"),)

    id: Mapped[int] = pk_id()
    lecturer_id: Mapped[int] = mapped_column(ForeignKey("lecturers.user_id", ondelete="CASCADE"))
    course_code: Mapped[str] = mapped_column(ForeignKey("courses.code"))
    name: Mapped[str] = mapped_column(String(100))


class BankQuestion(Base):
    """Câu hỏi riêng của một giảng viên; spec giữ nguyên dạng thân yêu cầu giao bài (coding + tests, hoặc algebra)."""

    __tablename__ = "bank_questions"
    __table_args__ = (
        CheckConstraint("difficulty BETWEEN 1 AND 5", name="difficulty"),
        CheckConstraint(_in("type", "CODING", "ALGEBRA"), name="type"),
        Index("ix_bank_questions_lecturer_id_course_code", "lecturer_id", "course_code"),
    )

    id: Mapped[int] = pk_id()
    lecturer_id: Mapped[int] = mapped_column(ForeignKey("lecturers.user_id", ondelete="CASCADE"))
    course_code: Mapped[str] = mapped_column(ForeignKey("courses.code"))
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("bank_topics.id", ondelete="SET NULL"))
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    type: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    spec: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
