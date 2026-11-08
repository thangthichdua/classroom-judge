from fastapi import APIRouter, HTTPException, status
from sqlalchemy import exists, select

from app.deps import DB, NOT_FOUND, CurrentUser, Lecturer, is_active_student, member_classroom, owned_classroom
from app.models import (
    AlgebraAssignment,
    AlgebraInstance,
    Assignment,
    Classroom,
    CodingAssignment,
    CodingLanguage,
    Enrollment,
    GradeColumn,
    StudentAssignment,
    Submission,
    User,
    VariableDef,
)
from app.schemas import (
    AlgebraOut,
    AlgebraSpec,
    AssignmentCreate,
    AssignmentOut,
    AssignmentUpdate,
    CodingOut,
    CodingSpec,
)

router = APIRouter(tags=["Bài tập"])


def _out(a: Assignment, *, is_owner: bool, business_status: str | None = None) -> AssignmentOut:
    out = AssignmentOut.model_validate(
        {
            **{c.key: getattr(a, c.key) for c in Assignment.__table__.columns},
            "business_status": business_status,
        }
    )
    if a.coding:
        out.coding = CodingOut(
            time_limit_ms=a.coding.time_limit_ms,
            memory_limit_kb=a.coding.memory_limit_kb,
            languages=sorted(lang.language for lang in a.coding.languages),
        )
    if a.algebra:
        out.algebra = AlgebraOut.model_validate(a.algebra)
        if not is_owner:
            out.algebra.solution_expr = None  # không bao giờ gửi đáp án cho sinh viên
    return out


def _apply_coding(db: DB, target: CodingAssignment, spec: CodingSpec) -> None:
    target.time_limit_ms = spec.time_limit_ms
    target.memory_limit_kb = spec.memory_limit_kb
    # Xóa hẳn danh sách cũ trước khi thêm mới: cùng khóa chính (bài, ngôn ngữ) sẽ trùng nếu để chung một lần ghi
    target.languages.clear()
    db.flush()
    target.languages = [CodingLanguage(language=lang) for lang in sorted(set(spec.languages))]


def _apply_algebra(db: DB, target: AlgebraAssignment, spec: AlgebraSpec) -> None:
    for field, value in spec.model_dump(exclude={"variables"}).items():
        setattr(target, field, value)
    target.variables.clear()  # như trên: (bài, tên biến) là UNIQUE
    db.flush()
    target.variables = [VariableDef(**v.model_dump()) for v in spec.variables]


@router.post(
    "/classrooms/{classroom_id}/assignments", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED
)
def create_assignment(classroom_id: int, body: AssignmentCreate, user: Lecturer, db: DB):
    room = owned_classroom(db, classroom_id, user)
    if room.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Lớp đã được lưu trữ")
    if body.grade_column_id is not None:
        column = db.get(GradeColumn, body.grade_column_id)
        if column is None or column.classroom_id != room.id or column.archived_at is not None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cột điểm không thuộc lớp này")

    active = set(
        db.scalars(
            select(Enrollment.student_id).where(Enrollment.classroom_id == room.id, Enrollment.status == "ACTIVE")
        )
    )
    if body.audience == "SELECTED":
        outsiders = set(body.student_ids) - active
        if outsiders:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Sinh viên không ở trong lớp: {sorted(outsiders)}"
            )
        recipients = set(body.student_ids)
    else:
        recipients = active

    a = Assignment(
        classroom_id=room.id,
        **body.model_dump(include={"title", "description", "type", "max_score", "due_at", "close_at",
                                   "is_makeup", "audience", "score_policy", "grade_column_id"}),
    )
    if body.coding:
        a.coding = CodingAssignment()
        _apply_coding(db, a.coding, body.coding)
    if body.algebra:
        a.algebra = AlgebraAssignment()
        _apply_algebra(db, a.algebra, body.algebra)
    db.add(a)
    db.flush()
    db.add_all(StudentAssignment(assignment_id=a.id, student_id=sid) for sid in recipients)
    db.commit()
    return _out(a, is_owner=True)


@router.get("/classrooms/{classroom_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(classroom_id: int, user: CurrentUser, db: DB):
    room = member_classroom(db, classroom_id, user)
    if room.lecturer_id == user.id:
        items = db.scalars(
            select(Assignment).where(Assignment.classroom_id == room.id).order_by(Assignment.due_at)
        ).all()
        return [_out(a, is_owner=True) for a in items]
    # Sinh viên chỉ thấy bài được giao cho mình (có dòng student_assignments)
    rows = db.execute(
        select(Assignment, StudentAssignment.business_status)
        .join(StudentAssignment, StudentAssignment.assignment_id == Assignment.id)
        .where(Assignment.classroom_id == room.id, StudentAssignment.student_id == user.id)
        .order_by(Assignment.due_at)
    ).all()
    return [_out(a, is_owner=False, business_status=s) for a, s in rows]


def _visible_assignment(db: DB, assignment_id: int, user: User) -> tuple[Assignment, bool, str | None]:
    """(bài tập, người xem là giảng viên phụ trách?, trạng thái nộp nếu là sinh viên)."""
    a = db.get(Assignment, assignment_id)
    if a is not None:
        owner_id = db.scalar(select(Classroom.lecturer_id).where(Classroom.id == a.classroom_id))
        if owner_id == user.id:
            return a, True, None
        sa = db.get(StudentAssignment, (a.id, user.id))
        if sa is not None and is_active_student(db, a.classroom_id, user.id):
            return a, False, sa.business_status
    raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: int, user: CurrentUser, db: DB):
    a, is_owner, business_status = _visible_assignment(db, assignment_id, user)
    return _out(a, is_owner=is_owner, business_status=business_status)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(assignment_id: int, body: AssignmentUpdate, user: Lecturer, db: DB):
    a, is_owner, _ = _visible_assignment(db, assignment_id, user)
    if not is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if body.coding is not None and a.type != "CODING":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Chỉ bài CODING mới có cấu hình coding")
    if body.algebra is not None:
        if a.type != "ALGEBRA":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Chỉ bài ALGEBRA mới có cấu hình algebra")
        # Đề cá nhân hóa đã sinh theo cấu hình cũ; đổi biến/đáp án lúc này làm đề và đáp án lệch nhau
        if db.scalar(select(exists().where(AlgebraInstance.assignment_id == a.id))):
            raise HTTPException(status.HTTP_409_CONFLICT, "Đã có sinh viên nhận đề, không sửa được biến và đáp án")
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True, exclude={"coding", "algebra"}).items():
        setattr(a, field, value)
    if a.due_at > a.close_at:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "due_at phải trước hoặc bằng close_at")
    if body.coding is not None:
        _apply_coding(db, a.coding, body.coding)
    if body.algebra is not None:
        _apply_algebra(db, a.algebra, body.algebra)
    db.commit()
    return _out(a, is_owner=True)


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(assignment_id: int, user: Lecturer, db: DB):
    a, is_owner, _ = _visible_assignment(db, assignment_id, user)
    if not is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if db.scalar(select(exists().where(Submission.assignment_id == a.id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bài tập đã có bài nộp, không xóa được")
    db.delete(a)
    db.commit()
