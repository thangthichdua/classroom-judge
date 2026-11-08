from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.deps import DB, CurrentUser, Lecturer, Student, member_classroom, owned_classroom
from app.models import Assignment, ClassSchedule, Classroom, Course, Enrollment, StudentAssignment, User
from app.models import Student as StudentProfile
from app.schemas import ClassroomCreate, ClassroomOut, ClassroomUpdate, JoinIn, RosterOut
from app.security import new_join_code

router = APIRouter(tags=["Lớp học"])


def _out(room: Classroom, user: User) -> ClassroomOut:
    out = ClassroomOut.model_validate(room)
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
        except IntegrityError:
            continue
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Không sinh được mã tham gia, thử lại sau")


@router.post("/classrooms", response_model=ClassroomOut, status_code=status.HTTP_201_CREATED)
def create_classroom(body: ClassroomCreate, user: Lecturer, db: DB):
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
        name=body.name,
        semester=body.semester,
        rounding_digits=body.rounding_digits,
        schedules=[ClassSchedule(**s.model_dump()) for s in body.schedules],
    )
    db.add(room)
    _assign_unique_join_code(db, room)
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
    rooms = db.scalars(query.order_by(Classroom.created_at.desc())).all()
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


@router.delete("/classrooms/{classroom_id}/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student(classroom_id: int, student_id: int, user: Lecturer, db: DB):
    """Đánh dấu DROPPED thay vì xóa: giữ lại lịch sử nộp bài và điểm."""
    owned_classroom(db, classroom_id, user)
    enrollment = db.get(Enrollment, (classroom_id, student_id))
    if enrollment is None or enrollment.status == "DROPPED":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sinh viên không ở trong lớp")
    enrollment.status = "DROPPED"
    db.commit()
