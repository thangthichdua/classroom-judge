"""Điểm danh theo ngày và bảng điểm lớp (tích cực, bài tập, điểm danh, giữa kì, cuối kì, quá trình, học phần)."""

from collections import defaultdict
from datetime import date

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from app import formula
from app.deps import DB, NOT_FOUND, CurrentUser, Lecturer, member_classroom, owned_classroom
from app.models import (
    Assignment, AttendanceRecord, AttendanceSession, Classroom, Enrollment, GradeScheme, StudentAssignment, StudentGrade,
    Submission, User,
)
from app.models import Student as StudentProfile
from app.schemas import (
    HP_NAMES, QT_NAMES, AttendanceCount, AttendanceDayOut, AttendanceDaySummary, AttendanceIn, AttendanceRow, GradeIn,
    GradeRow, GradesOut, SchemeIn,
)

router = APIRouter(tags=["Điểm danh và bảng điểm"])


def scheme_of(db: DB, classroom_id: int) -> GradeScheme:
    """Bảng điểm của lớp; lớp tạo trước khi có bảng điểm thì tạo mặc định (10 điểm mỗi mục)."""
    scheme = db.get(GradeScheme, classroom_id)
    if scheme is None:
        db.execute(insert(GradeScheme).values(classroom_id=classroom_id).on_conflict_do_nothing())
        db.flush()
        scheme = db.get(GradeScheme, classroom_id)
    return scheme


def _students(db: DB, classroom_id: int, only: int | None = None):
    query = (
        select(Enrollment.student_id, StudentProfile.mssv, User.full_name)
        .join(StudentProfile, StudentProfile.user_id == Enrollment.student_id)
        .join(User, User.id == Enrollment.student_id)
        .where(Enrollment.classroom_id == classroom_id, Enrollment.status == "ACTIVE")
        .order_by(StudentProfile.mssv)
    )
    if only is not None:
        query = query.where(Enrollment.student_id == only)
    return db.execute(query).all()


# ---------------------------------------------------------------- Điểm danh


def _session(db: DB, classroom_id: int, day: date) -> AttendanceSession | None:
    return db.scalar(
        select(AttendanceSession)
        .where(AttendanceSession.classroom_id == classroom_id, AttendanceSession.session_date == day)
        .order_by(AttendanceSession.id)
        .limit(1)
    )


def _day(db: DB, classroom_id: int, day: date) -> AttendanceDayOut:
    session = _session(db, classroom_id, day)
    marks = {}
    if session is not None:
        marks = dict(db.execute(
            select(AttendanceRecord.student_id, AttendanceRecord.status).where(AttendanceRecord.session_id == session.id)
        ).all())
    return AttendanceDayOut(
        date=day,
        saved=session is not None,
        records=[AttendanceRow(student_id=s, mssv=m, full_name=n, status=marks.get(s, "PRESENT")) for s, m, n in _students(db, classroom_id)],
    )


@router.get("/classrooms/{classroom_id}/attendance", response_model=list[AttendanceDaySummary])
def list_attendance(classroom_id: int, user: Lecturer, db: DB):
    """Các ngày đã điểm danh, mới nhất trước, kèm số có mặt / muộn / có phép / vắng."""
    owned_classroom(db, classroom_id, user)
    rows = db.execute(
        select(AttendanceSession.session_date, AttendanceRecord.status, func.count())
        .join(AttendanceRecord, AttendanceRecord.session_id == AttendanceSession.id)
        .where(AttendanceSession.classroom_id == classroom_id)
        .group_by(AttendanceSession.session_date, AttendanceRecord.status)
    ).all()
    days: dict[date, dict] = defaultdict(dict)
    for day, st, n in rows:
        days[day][st.lower()] = n
    return [AttendanceDaySummary(date=d, **c) for d, c in sorted(days.items(), reverse=True)]


@router.get("/classrooms/{classroom_id}/attendance/{day}", response_model=AttendanceDayOut)
def get_attendance(classroom_id: int, day: date, user: Lecturer, db: DB):
    owned_classroom(db, classroom_id, user)
    return _day(db, classroom_id, day)


@router.put("/classrooms/{classroom_id}/attendance/{day}", response_model=AttendanceDayOut)
def save_attendance(classroom_id: int, day: date, body: AttendanceIn, user: Lecturer, db: DB):
    """Lưu điểm danh của một ngày (ghi đè lần lưu trước của ngày đó)."""
    owned_classroom(db, classroom_id, user)
    active = {s for s, _, _ in _students(db, classroom_id)}
    outsiders = {m.student_id for m in body.records} - active
    if outsiders:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Sinh viên không ở trong lớp: {sorted(outsiders)}")
    session = _session(db, classroom_id, day)
    if session is None:
        # Điểm danh thủ công: không mã PIN, không giới hạn thời gian
        session = AttendanceSession(classroom_id=classroom_id, session_date=day, pin_secret=None, duration_min=0,
                                    late_after_min=0, status="CLOSED")
        db.add(session)
        db.flush()
    rows = [{"session_id": session.id, "student_id": m.student_id, "status": m.status, "modified_by": user.id}
            for m in body.records]
    if rows:
        stmt = insert(AttendanceRecord).values(rows)
        db.execute(stmt.on_conflict_do_update(
            index_elements=["session_id", "student_id"],
            set_={"status": stmt.excluded.status, "modified_by": stmt.excluded.modified_by},
        ))
    db.commit()
    return _day(db, classroom_id, day)


@router.delete("/classrooms/{classroom_id}/attendance/{day}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attendance(classroom_id: int, day: date, user: Lecturer, db: DB):
    owned_classroom(db, classroom_id, user)
    session = _session(db, classroom_id, day)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ngày này chưa điểm danh")
    db.delete(session)
    db.commit()


# ---------------------------------------------------------------- Bảng điểm


def _f(x) -> float | None:
    return None if x is None else round(float(x), 2)


def _grades(db: DB, room: Classroom, only: int | None = None) -> GradesOut:
    scheme = scheme_of(db, room.id)
    students = _students(db, room.id, only)
    ids = [s for s, _, _ in students]
    manual = {g.student_id: g for g in db.scalars(
        select(StudentGrade).where(StudentGrade.classroom_id == room.id, StudentGrade.student_id.in_(ids))
    )}
    # Điểm bài tập = tổng điểm đạt / tổng điểm tối đa các bài được giao, quy về thang của mục bài tập
    official = aliased(Submission)
    work: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for sid, got, best in db.execute(
        select(StudentAssignment.student_id, func.coalesce(StudentAssignment.final_score, official.auto_score), Assignment.max_score)
        .join(Assignment, Assignment.id == StudentAssignment.assignment_id)
        .outerjoin(official, official.id == StudentAssignment.official_sub_id)
        .where(Assignment.classroom_id == room.id, StudentAssignment.student_id.in_(ids))
    ):
        work[sid][0] += float(got or 0)
        work[sid][1] += float(best)
    attendance: dict[int, AttendanceCount] = defaultdict(AttendanceCount)
    for sid, st, n in db.execute(
        select(AttendanceRecord.student_id, AttendanceRecord.status, func.count())
        .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
        .where(AttendanceSession.classroom_id == room.id, AttendanceRecord.student_id.in_(ids))
        .group_by(AttendanceRecord.student_id, AttendanceRecord.status)
    ):
        setattr(attendance[sid], st.lower(), n)
    sessions = db.scalar(select(func.count()).where(AttendanceSession.classroom_id == room.id))
    qt_tree = formula.parse(scheme.formula_qt, QT_NAMES)
    hp_tree = formula.parse(scheme.formula_hp, HP_NAMES)

    rows = []
    for sid, mssv, name in students:
        g = manual.get(sid)
        got, best = work.get(sid, (0.0, 0.0))
        v = {
            "tc": _f(g and g.tc), "gk": _f(g and g.gk), "ck": _f(g and g.ck),
            "dd": _f(g.dd if g and g.dd is not None else scheme.max_dd),
            "bt": round(got / best * float(scheme.max_bt), 2) if best else None,
        }
        values = {k.upper(): x or 0.0 for k, x in v.items()}  # mục chưa có điểm tính như 0
        qt = formula.evaluate(qt_tree, values)
        hp = formula.evaluate(hp_tree, {**values, "QT": qt or 0.0})
        rows.append(GradeRow(student_id=sid, mssv=mssv, full_name=name, **v, qt=_f(qt), hp=_f(hp), attendance=attendance[sid]))
    return GradesOut(scheme=SchemeIn.model_validate(scheme), sessions=sessions, rows=rows)


@router.get("/classrooms/{classroom_id}/grades", response_model=GradesOut)
def get_grades(classroom_id: int, user: CurrentUser, db: DB):
    """Giảng viên thấy cả lớp; sinh viên chỉ thấy dòng điểm của mình."""
    room = member_classroom(db, classroom_id, user)
    out = _grades(db, room, None if room.lecturer_id == user.id else user.id)
    db.commit()  # lưu bảng điểm mặc định nếu vừa tạo
    return out


@router.put("/classrooms/{classroom_id}/grades/scheme", response_model=GradesOut)
def save_scheme(classroom_id: int, body: SchemeIn, user: Lecturer, db: DB):
    room = owned_classroom(db, classroom_id, user)
    scheme = scheme_of(db, room.id)
    for field, value in body.model_dump().items():
        setattr(scheme, field, value)
    db.commit()
    return _grades(db, room)


@router.patch("/classrooms/{classroom_id}/grades/{student_id}", response_model=GradeRow)
def set_grade(classroom_id: int, student_id: int, body: GradeIn, user: Lecturer, db: DB):
    room = owned_classroom(db, classroom_id, user)
    if not _students(db, room.id, student_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    scheme = scheme_of(db, room.id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is not None and value > getattr(scheme, f"max_{field}"):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Điểm vượt điểm tối đa của mục ({getattr(scheme, f'max_{field}'):g})"
            )
    grade = db.get(StudentGrade, (room.id, student_id)) or StudentGrade(classroom_id=room.id, student_id=student_id)
    for field, value in changes.items():
        setattr(grade, field, value)
    grade.updated_at = func.now()
    db.add(grade)
    db.commit()
    return _grades(db, room, student_id).rows[0]
