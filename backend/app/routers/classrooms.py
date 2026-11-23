from fastapi import APIRouter, HTTPException, status
from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased, selectinload

from app.deps import DB, CurrentUser, Lecturer, Student, member_classroom, owned_classroom
from app.models import (
    Assignment, ClassMakeup, ClassSchedule, Classroom, Course, Enrollment, GradeScheme, StudentAssignment, Submission,
    User,
)
from app.models import Student as StudentProfile
from app.schemas import (
    ClassroomCreate, ClassroomOut, ClassroomUpdate, GradebookAssignment, GradebookCell, GradebookOut,
    GradebookStudent, JoinIn, MakeupIn, RosterOut, SchedulesIn,
)
from app.security import new_join_code

router = APIRouter(tags=["Lớp học"])


def _out(room: Classroom, user: User) -> ClassroomOut:
    out = ClassroomOut.model_validate(room)
    out.course_name = room.course.name
    if room.lecturer_id != user.id:
        out.join_code = None
    return out


def _assign_unique_join_code(db: DB, room: Classroom) -> None:
    """Sinh mã tham gia; trùng (rất hiếm, 31^8 khả năng) thì sinh lại."""
    for _ in range(5):
        room.join_code = new_join_code()
        try:
            with db.begin_nested():
                db.flush()
            return
        except IntegrityError as e:
            if "class_code" in str(e.orig):  # hai người cùng tạo một mã lớp: không phải trùng mã tham gia
                raise _class_code_taken(room) from None
            continue
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Không sinh được mã tham gia, thử lại sau")


def _class_code_taken(room) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, f"Mã lớp {room.class_code} đã có ở học kỳ {room.semester}")


@router.post("/classrooms", response_model=ClassroomOut, status_code=status.HTTP_201_CREATED)
def create_classroom(body: ClassroomCreate, user: Lecturer, db: DB):
    if db.scalar(select(exists().where(Classroom.semester == body.semester, Classroom.class_code == body.class_code))):
        raise _class_code_taken(body)
    course = db.get(Course, body.course_code)
    if course is None:
        db.add(Course(code=body.course_code, name=body.course_name, credits=body.credits))
    elif (course.name, course.credits) != (body.course_name, body.credits):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Mã học phần {course.code} đã có với tên '{course.name}', {course.credits} tín chỉ",
        )
    room = Classroom(
        lecturer_id=user.id,
        course_code=body.course_code,
        class_code=body.class_code,
        name=body.name,
        semester=body.semester,
        rounding_digits=body.rounding_digits,
        schedules=[ClassSchedule(**s.model_dump()) for s in body.schedules],
    )
    db.add(room)
    _assign_unique_join_code(db, room)
    db.add(GradeScheme(classroom_id=room.id, **body.grade_max.model_dump()))
    db.commit()
    return _out(room, user)


@router.get("/classrooms", response_model=list[ClassroomOut])
def list_classrooms(user: CurrentUser, db: DB):
    if user.role == "LECTURER":
        query = select(Classroom).where(Classroom.lecturer_id == user.id)
    else:
        query = (
            select(Classroom)
            .join(Enrollment, Enrollment.classroom_id == Classroom.id)
            .where(Enrollment.student_id == user.id, Enrollment.status == "ACTIVE")
        )
    rooms = db.scalars(
        query.options(
            selectinload(Classroom.course), selectinload(Classroom.schedules), selectinload(Classroom.makeups)
        ).order_by(Classroom.created_at.desc())
    ).all()
    return [_out(r, user) for r in rooms]


@router.get("/classrooms/{classroom_id}", response_model=ClassroomOut)
def get_classroom(classroom_id: int, user: CurrentUser, db: DB):
    return _out(member_classroom(db, classroom_id, user), user)


@router.patch("/classrooms/{classroom_id}", response_model=ClassroomOut)
def update_classroom(classroom_id: int, body: ClassroomUpdate, user: Lecturer, db: DB):
    room = owned_classroom(db, classroom_id, user)
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(room, field, value)
    db.commit()
    return _out(room, user)


@router.put("/classrooms/{classroom_id}/schedules", response_model=ClassroomOut)
def replace_schedules(classroom_id: int, body: SchedulesIn, user: Lecturer, db: DB):
    """Sửa lịch học cố định (cả phòng học) của lớp: thay toàn bộ danh sách."""
    room = owned_classroom(db, classroom_id, user)
    room.schedules = [ClassSchedule(**s.model_dump()) for s in body.schedules]
    db.commit()
    return _out(room, user)


@router.post("/classrooms/{classroom_id}/makeups", response_model=ClassroomOut, status_code=status.HTTP_201_CREATED)
def add_makeup(classroom_id: int, body: MakeupIn, user: Lecturer, db: DB):
    room = owned_classroom(db, classroom_id, user)
    # isoweekday: thứ hai = 1 ... chủ nhật = 7; lịch lớp đánh số thứ hai = 2 ... chủ nhật = 8
    if body.replaces_date and body.replaces_date.isoweekday() + 1 not in {s.weekday for s in room.schedules}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Ngày được bù không có buổi học cố định của lớp")
    room.makeups.append(ClassMakeup(**body.model_dump()))
    db.commit()
    return _out(room, user)


@router.delete("/classrooms/{classroom_id}/makeups/{makeup_id}", response_model=ClassroomOut)
def delete_makeup(classroom_id: int, makeup_id: int, user: Lecturer, db: DB):
    room = owned_classroom(db, classroom_id, user)
    makeup = next((m for m in room.makeups if m.id == makeup_id), None)
    if makeup is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không có buổi học bù này")
    room.makeups.remove(makeup)
    db.commit()
    return _out(room, user)


@router.post("/classrooms/{classroom_id}/join-code", response_model=ClassroomOut)
def regenerate_join_code(classroom_id: int, user: Lecturer, db: DB):
    """Đổi mã tham gia (khi mã cũ bị lộ ra ngoài lớp)."""
    room = owned_classroom(db, classroom_id, user)
    _assign_unique_join_code(db, room)
    db.commit()
    return _out(room, user)


@router.post("/classrooms/join", response_model=ClassroomOut)
def join_classroom(body: JoinIn, user: Student, db: DB):
    room = db.scalar(select(Classroom).where(Classroom.join_code == body.join_code.upper()))
    if room is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mã tham gia không đúng")
    if room.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Lớp đã được lưu trữ, không nhận thêm sinh viên")
    enrollment = db.get(Enrollment, (room.id, user.id))
    if enrollment is not None:
        if enrollment.status == "DROPPED":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn đã bị xóa khỏi lớp này, hãy liên hệ giảng viên")
        raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đã ở trong lớp này")
    db.add(Enrollment(classroom_id=room.id, student_id=user.id))
    db.flush()
    # Bài đã giao cho cả lớp trước khi sinh viên vào lớp cũng phải xuất hiện với sinh viên này
    ids = db.scalars(select(Assignment.id).where(Assignment.classroom_id == room.id, Assignment.audience == "ALL"))
    rows = [{"assignment_id": a, "student_id": user.id} for a in ids]
    if rows:
        db.execute(insert(StudentAssignment).values(rows).on_conflict_do_nothing())
    db.commit()
    return _out(room, user)


@router.get("/classrooms/{classroom_id}/students", response_model=list[RosterOut])
def roster(classroom_id: int, user: Lecturer, db: DB):
    owned_classroom(db, classroom_id, user)
    rows = db.execute(
        select(
            Enrollment.student_id,
            StudentProfile.mssv,
            User.full_name,
            User.email,
            Enrollment.joined_at,
            Enrollment.status,
        )
        .join(StudentProfile, StudentProfile.user_id == Enrollment.student_id)
        .join(User, User.id == Enrollment.student_id)
        .where(Enrollment.classroom_id == classroom_id)
        .order_by(StudentProfile.mssv)
    ).all()
    return [RosterOut(**r._mapping) for r in rows]


@router.get("/classrooms/{classroom_id}/gradebook", response_model=GradebookOut)
def gradebook(classroom_id: int, user: Lecturer, db: DB):
    """Bảng sinh viên × bài tập và phân bố phán quyết cho giảng viên phụ trách (tuần 10)."""
    owned_classroom(db, classroom_id, user)
    assignments = db.scalars(
        select(Assignment).where(Assignment.classroom_id == classroom_id).order_by(Assignment.due_at, Assignment.id)
    ).all()
    students = db.execute(
        select(Enrollment.student_id, StudentProfile.mssv, User.full_name)
        .join(StudentProfile, StudentProfile.user_id == Enrollment.student_id)
        .join(User, User.id == Enrollment.student_id)
        .where(Enrollment.classroom_id == classroom_id, Enrollment.status == "ACTIVE")
        .order_by(StudentProfile.mssv)
    ).all()
    official = aliased(Submission)
    cells = db.execute(
        select(
            StudentAssignment.assignment_id, StudentAssignment.student_id, StudentAssignment.business_status,
            func.coalesce(StudentAssignment.final_score, official.auto_score).label("score"), official.verdict,
        )
        .join(Assignment, Assignment.id == StudentAssignment.assignment_id)
        .outerjoin(official, official.id == StudentAssignment.official_sub_id)
        .where(Assignment.classroom_id == classroom_id)
    ).all()
    verdicts = db.execute(
        select(Submission.verdict, func.count())
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .where(Assignment.classroom_id == classroom_id, Submission.verdict.is_not(None))
        .group_by(Submission.verdict)
    ).all()
    return GradebookOut(
        assignments=[GradebookAssignment.model_validate(a, from_attributes=True) for a in assignments],
        students=[GradebookStudent(**s._mapping) for s in students],
        cells=[GradebookCell(**c._mapping) for c in cells],
        verdicts=dict(verdicts),
    )


@router.delete("/classrooms/{classroom_id}/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student(classroom_id: int, student_id: int, user: Lecturer, db: DB):
    """Đánh dấu DROPPED thay vì xóa: giữ lại lịch sử nộp bài và điểm."""
    owned_classroom(db, classroom_id, user)
    enrollment = db.get(Enrollment, (classroom_id, student_id))
    if enrollment is None or enrollment.status == "DROPPED":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sinh viên không ở trong lớp")
    enrollment.status = "DROPPED"
    db.commit()
