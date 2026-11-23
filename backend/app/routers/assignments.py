import time
from types import SimpleNamespace
from typing import Annotated

from fastapi import APIRouter, HTTPException, UploadFile, status
from pydantic import Field
from sqlalchemy import delete, exists, select
from sqlalchemy.orm import selectinload

from app import algebra, storage

from app.deps import DB, NOT_FOUND, CurrentUser, Lecturer, is_active_student, member_classroom, owned_classroom
from app.models import (
    MAX_FILE_BYTES,
    AlgebraAssignment,
    AlgebraInstance,
    Assignment,
    AssignmentFile,
    AssignmentGroup,
    Classroom,
    CodingAssignment,
    CodingLanguage,
    Enrollment,
    File,
    GradeColumn,
    StudentAssignment,
    Submission,
    TestCase,
    User,
    VariableDef,
)
from app.schemas import (
    AlgebraOut,
    AlgebraPreviewOut,
    FileOut,
    TemplateDraft,
    TemplatePreviewOut,
    AlgebraSpec,
    AssignmentCreate,
    AssignmentOut,
    AssignmentUpdate,
    CodingOut,
    CodingSpec,
    GroupCreate,
    GroupOut,
    GroupUpdate,
)

router = APIRouter(tags=["Bài tập"])


def read_upload(upload: UploadFile) -> bytes:
    data = upload.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Tệp {upload.filename} vượt 50 MB")
    return data


def add_test_case(db, assignment_id: int, ordinal: int, fin: File, fout: File, weight, is_sample) -> TestCase:
    db.add_all([fin, fout])
    db.flush()
    tc = TestCase(assignment_id=assignment_id, ordinal=ordinal, input_file_id=fin.id, output_file_id=fout.id,
                  weight=weight, is_sample=is_sample)
    db.add(tc)
    return tc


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
    out.files = [FileOut.model_validate(f) for f in a.files]
    if a.algebra:
        out.algebra = AlgebraOut.model_validate(a.algebra)
        if not is_owner:  # không bao giờ gửi đáp án cho sinh viên; phương án đã thế số lấy ở /problem
            out.algebra.solution_expr = out.algebra.options = out.algebra.correct = out.algebra.logic_rule = None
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


def _create(
    db: DB, room: Classroom, body: AssignmentCreate, user: User, active: set[int], keys: list[str],
    group: AssignmentGroup | None = None,
) -> Assignment:
    """Thêm một bài (chưa commit) vào `group`, hoặc vào một assignment riêng chỉ có bài này.
    storage_key của test đã ghi lên kho được nối vào `keys` để dọn khi lỗi."""
    if body.grade_column_id is not None:
        column = db.get(GradeColumn, body.grade_column_id)
        if column is None or column.classroom_id != room.id or column.archived_at is not None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cột điểm không thuộc lớp này")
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
    if group is None:
        group = AssignmentGroup(classroom_id=room.id, title=body.title, due_at=body.due_at, close_at=body.close_at)
        db.add(group)
    group.items.append(a)
    if body.coding:
        a.coding = CodingAssignment()
        _apply_coding(db, a.coding, body.coding)
    if body.algebra:
        a.algebra = AlgebraAssignment()
        _apply_algebra(db, a.algebra, body.algebra)
    db.add(a)
    db.flush()
    for i, t in enumerate(body.tests, 1):
        fin = storage.save_file(user.id, f"{i}.in", t.input.encode(), "tc")
        keys.append(fin.storage_key)
        fout = storage.save_file(user.id, f"{i}.out", t.output.encode(), "tc")
        keys.append(fout.storage_key)
        add_test_case(db, a.id, i, fin, fout, t.weight, t.is_sample)
    db.add_all(StudentAssignment(assignment_id=a.id, student_id=sid) for sid in recipients)
    return a


def _create_many(
    db: DB, classroom_id: int, bodies: list[AssignmentCreate], user: User, group_body: GroupCreate | None = None
) -> list[Assignment]:
    """Giao các bài trong một giao dịch. Có group_body: mọi bài chung một assignment (hạn theo assignment)."""
    room = owned_classroom(db, classroom_id, user)
    if room.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Lớp đã được lưu trữ")
    active = set(
        db.scalars(
            select(Enrollment.student_id).where(Enrollment.classroom_id == room.id, Enrollment.status == "ACTIVE")
        )
    )
    group = None
    if group_body is not None:
        group = AssignmentGroup(
            classroom_id=room.id, **group_body.model_dump(include={"title", "description", "due_at", "close_at"})
        )
        db.add(group)
        bodies = [b.model_copy(update={"due_at": group.due_at, "close_at": group.close_at}) for b in bodies]
    keys: list[str] = []
    try:
        items = [_create(db, room, b, user, active, keys, group) for b in bodies]
        db.commit()
    except Exception:
        db.rollback()
        for key in keys:  # không để tệp test mồ côi trên kho
            storage.delete(key)
        raise
    return items


@router.post(
    "/classrooms/{classroom_id}/assignments", response_model=AssignmentOut, status_code=status.HTTP_201_CREATED
)
def create_assignment(classroom_id: int, body: AssignmentCreate, user: Lecturer, db: DB):
    return _out(_create_many(db, classroom_id, [body], user)[0], is_owner=True)


@router.post(
    "/classrooms/{classroom_id}/assignments/batch", response_model=list[AssignmentOut],
    status_code=status.HTTP_201_CREATED,
)
def create_assignments(
    classroom_id: int, body: Annotated[list[AssignmentCreate], Field(min_length=1, max_length=50)], user: Lecturer, db: DB
):
    """Giao nhiều bài cùng một loại trong một lần: hoặc giao được hết, hoặc không bài nào."""
    if len({b.type for b in body}) > 1:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Mỗi lần chỉ giao một loại bài")
    return [_out(a, is_owner=True) for a in _create_many(db, classroom_id, body, user)]


@router.post("/classrooms/{classroom_id}/groups", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(classroom_id: int, body: GroupCreate, user: Lecturer, db: DB):
    """Assignment kiểu Teams: một lần giao nhiều bài, có thể trộn Toán, lập trình, nộp tệp."""
    items = _create_many(db, classroom_id, body.items, user, body)
    return _groups(db, classroom_id, user, items[0].group_id)[0]


def _groups(db: DB, classroom_id: int, user: User, group_id: int | None = None) -> list[GroupOut]:
    """Assignment của lớp, hạn gần trước. Sinh viên chỉ thấy bài được giao cho mình (và assignment có bài đó)."""
    room = member_classroom(db, classroom_id, user)
    owner = room.lecturer_id == user.id
    items_of = selectinload(AssignmentGroup.items)
    query = (
        select(AssignmentGroup)
        .where(AssignmentGroup.classroom_id == room.id)
        .options(
            items_of.selectinload(Assignment.coding).selectinload(CodingAssignment.languages),
            items_of.selectinload(Assignment.algebra),
            items_of.selectinload(Assignment.files),
        )
        .order_by(AssignmentGroup.due_at, AssignmentGroup.id)
    )
    if group_id is not None:
        query = query.where(AssignmentGroup.id == group_id)
    statuses = {}
    if not owner:
        statuses = dict(db.execute(
            select(StudentAssignment.assignment_id, StudentAssignment.business_status)
            .join(Assignment, Assignment.id == StudentAssignment.assignment_id)
            .where(Assignment.classroom_id == room.id, StudentAssignment.student_id == user.id)
        ).all())
    out = []
    for g in db.scalars(query).all():
        items = g.items if owner else [a for a in g.items if a.id in statuses]
        if items:
            out.append(GroupOut(
                id=g.id, classroom_id=g.classroom_id, title=g.title, description=g.description,
                due_at=g.due_at, close_at=g.close_at, total_score=sum(a.max_score for a in items),
                items=[_out(a, is_owner=owner, business_status=statuses.get(a.id)) for a in items],
            ))
    return out


@router.get("/classrooms/{classroom_id}/groups", response_model=list[GroupOut])
def list_groups(classroom_id: int, user: CurrentUser, db: DB):
    return _groups(db, classroom_id, user)


@router.get("/classrooms/{classroom_id}/groups/{group_id}", response_model=GroupOut)
def get_group(classroom_id: int, group_id: int, user: CurrentUser, db: DB):
    found = _groups(db, classroom_id, user, group_id)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return found[0]


def _owned_group(db: DB, classroom_id: int, group_id: int, user: User) -> AssignmentGroup:
    owned_classroom(db, classroom_id, user)
    g = db.get(AssignmentGroup, group_id)
    if g is None or g.classroom_id != classroom_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return g


@router.patch("/classrooms/{classroom_id}/groups/{group_id}", response_model=GroupOut)
def update_group(classroom_id: int, group_id: int, body: GroupUpdate, user: Lecturer, db: DB):
    """Sửa tên, hướng dẫn, hạn nộp/hạn đóng; hạn mới áp cho mọi bài trong assignment."""
    g = _owned_group(db, classroom_id, group_id, user)
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(g, field, value)
    if g.due_at > g.close_at:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Hạn nộp phải trước hoặc bằng hạn đóng")
    for a in g.items:
        a.due_at, a.close_at = g.due_at, g.close_at
    db.commit()
    return _groups(db, classroom_id, user, group_id)[0]


@router.delete("/classrooms/{classroom_id}/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(classroom_id: int, group_id: int, user: Lecturer, db: DB):
    g = _owned_group(db, classroom_id, group_id, user)
    if db.scalar(select(exists().where(Submission.assignment_id.in_([a.id for a in g.items])))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Assignment đã có bài nộp, không xóa được")
    for a in g.items:
        db.delete(a)
    db.delete(g)
    db.commit()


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


def visible_assignment(db: DB, assignment_id: int, user: User) -> tuple[Assignment, bool, str | None]:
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
    a, is_owner, business_status = visible_assignment(db, assignment_id, user)
    return _out(a, is_owner=is_owner, business_status=business_status)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(assignment_id: int, body: AssignmentUpdate, user: Lecturer, db: DB):
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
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
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    if not is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if db.scalar(select(exists().where(Submission.assignment_id == a.id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bài tập đã có bài nộp, không xóa được")
    group_id = a.group_id
    db.delete(a)
    db.flush()
    if not db.scalar(select(exists().where(Assignment.group_id == group_id))):
        db.delete(db.get(AssignmentGroup, group_id))  # assignment không còn bài nào
    db.commit()


@router.post("/assignments/{assignment_id}/files", response_model=list[FileOut], status_code=status.HTTP_201_CREATED)
def attach_files(assignment_id: int, files: list[UploadFile], user: Lecturer, db: DB):
    """Tệp đề đính kèm (đề PDF, dữ liệu, mẫu báo cáo...), như assignment của Teams."""
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    if not is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    saved = []
    try:
        for up in files:
            saved.append(storage.save_file(user.id, up.filename or "tep", read_upload(up), "af",
                                           up.content_type or "application/octet-stream"))
        db.add_all(saved)
        db.flush()
        db.add_all(AssignmentFile(assignment_id=a.id, file_id=f.id) for f in saved)
        db.commit()
    except Exception:
        db.rollback()
        for f in saved:
            storage.delete(f.storage_key)
        raise
    return [FileOut.model_validate(f) for f in saved]


@router.delete("/assignments/{assignment_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def detach_file(assignment_id: int, file_id: int, user: Lecturer, db: DB):
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    link = db.get(AssignmentFile, (a.id, file_id))
    if not is_owner or link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    f = db.get(File, file_id)
    db.delete(link)
    db.flush()
    db.execute(delete(File).where(File.id == file_id))
    db.commit()
    storage.delete(f.storage_key)


@router.post("/algebra/render", response_model=TemplatePreviewOut)
def render_template(body: TemplateDraft, user: Lecturer, seed: int = 0):
    """Ô xem trước lúc soạn đề: thế tham số theo `seed`, tính @...@ và dọn biểu thức như đề sinh viên nhận."""
    try:
        return algebra.preview_template(body.variables, body.latex_template, body.options, seed)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from None


PREVIEW_SEEDS = 100  # đồ án 1 quét seed 1..100 lúc lưu câu hỏi
PREVIEW_BUDGET_S = 5.0


@router.post("/algebra/preview", response_model=AlgebraPreviewOut)
def preview_algebra(body: AlgebraSpec, user: Lecturer, seed: int = 0):
    """Bốc thử đề như sinh viên `seed` sẽ nhận, kèm đáp án; quét thêm các seed khác để đếm bad seed."""
    alg = SimpleNamespace(**body.model_dump(exclude={"variables"}), variables=body.variables)
    try:
        one = algebra.generate_instance(alg, 0, seed)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from None
    sampled = rerolled = failed = 0
    error = None
    deadline = time.monotonic() + PREVIEW_BUDGET_S  # khối @...@ nặng (tích phân) thì quét ít seed hơn
    for s in range(1, PREVIEW_SEEDS + 1):
        if time.monotonic() > deadline:
            break
        sampled += 1
        try:
            got = algebra.generate_instance(alg, 0, s)
            rerolled += got["seed"] != algebra.base_seed(0, s)
        except ValueError as e:
            failed += 1
            error = str(e)
    return AlgebraPreviewOut(statement=one["statement"], choices=one["choices"], answer=one["answer"],
                             params=one["params"], sampled=sampled, rerolled=rerolled, failed=failed, error=error)
