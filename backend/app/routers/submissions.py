"""Nộp bài lập trình (bất đồng bộ qua hàng đợi) và bài đại số động (chấm đồng bộ), tuần 4 Mục 2."""

import logging
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from urllib.parse import quote

import redis
from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app import algebra, storage
from app.config import settings
from app.deps import DB, NOT_FOUND, CurrentUser, Student
from app.grading import mark_turned_in, refresh_official
from app.jobs import STREAM, get_redis
from app.models import (
    MAX_SOURCE_BYTES,
    AlgebraInstance,
    Assignment,
    AssignmentFile,
    Classroom,
    File,
    StudentAssignment,
    Submission,
    SubmissionFile,
    TestCase,
    TestResult,
    User,
)
from app.routers.assignments import read_upload, visible_assignment
from app.similarity import check_submission
from app.schemas import AlgebraProblemOut, SubmissionCreate, SubmissionOut, TestResultOut

router = APIRouter(tags=["Bài nộp"])
log = logging.getLogger(__name__)
Redis = Annotated[redis.Redis, Depends(get_redis)]
UNPROCESSABLE = status.HTTP_422_UNPROCESSABLE_CONTENT


def _student_assignment(db: DB, assignment_id: int, user: User) -> tuple[Assignment, StudentAssignment]:
    """Bài được giao cho sinh viên đang học; khóa dòng student_assignments để các lần nộp đồng thời xếp hàng."""
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    if is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    sa = db.scalar(
        select(StudentAssignment)
        .where(StudentAssignment.assignment_id == a.id, StudentAssignment.student_id == user.id)
        .with_for_update()
    )
    return a, sa


def _instance(db: DB, a: Assignment, student_id: int) -> AlgebraInstance:
    """Đề cá nhân hóa: sinh một lần rồi lưu (UC_24 bước 2)."""
    inst = db.scalar(
        select(AlgebraInstance).where(AlgebraInstance.assignment_id == a.id, AlgebraInstance.student_id == student_id)
    )
    if inst is not None:
        return inst
    try:
        got = algebra.generate_instance(a.algebra, a.id, student_id)
    except ValueError as e:  # [2a] của UC_24: lỗi cấu hình đề, giảng viên phải sửa miền giá trị
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from None
    db.execute(
        insert(AlgebraInstance)
        .values(assignment_id=a.id, student_id=student_id, seed=got["seed"], params=got["params"],
                correct_answer=got["answer"], statement=got["statement"], choices=got["choices"])
        .on_conflict_do_nothing()
    )
    return db.scalar(
        select(AlgebraInstance).where(AlgebraInstance.assignment_id == a.id, AlgebraInstance.student_id == student_id)
    )


def _algebra_progress(db: DB, a: Assignment, student_id: int) -> tuple[int, bool]:
    """(số lượt còn lại, đã đúng chưa)."""
    used, solved = db.execute(
        select(func.count(), func.bool_or(Submission.verdict == "AC")).where(
            Submission.assignment_id == a.id, Submission.student_id == student_id
        )
    ).one()
    return a.algebra.max_attempts - used, bool(solved)


@router.get("/assignments/{assignment_id}/problem", response_model=AlgebraProblemOut)
def algebra_problem(assignment_id: int, user: Student, db: DB):
    """Đề bài đại số của riêng sinh viên đang xem (không bao giờ kèm nghiệm)."""
    a, sa = _student_assignment(db, assignment_id, user)
    if a.type != "ALGEBRA":
        raise HTTPException(UNPROCESSABLE, "Chỉ bài ALGEBRA có đề cá nhân hóa")
    inst = _instance(db, a, user.id)
    db.commit()
    left, solved = _algebra_progress(db, a, user.id)
    return AlgebraProblemOut(
        statement=inst.statement or algebra.render(a.algebra.latex_template, inst.params), attempts_left=left,
        solved=solved, question_type=a.algebra.question_type, choices=inst.choices, columns=a.algebra.columns,
    )


def _next_attempt(db: DB, a: Assignment, student_id: int) -> int:
    return 1 + (
        db.scalar(
            select(func.max(Submission.attempt_no)).where(
                Submission.assignment_id == a.id, Submission.student_id == student_id
            )
        )
        or 0
    )


@router.post("/submissions", response_model=SubmissionOut, status_code=status.HTTP_202_ACCEPTED)
def submit(body: SubmissionCreate, user: Student, db: DB, r: Redis, response: Response):
    a, sa = _student_assignment(db, body.assignment_id, user)
    now = datetime.now(UTC)
    if now > a.close_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bài đã qua hạn đóng, không nhận bài nộp")
    if a.type == "CODING":
        return _submit_code(body, a, sa, user, db, r, now)
    if a.type == "ALGEBRA":
        response.status_code = status.HTTP_201_CREATED
        return _submit_algebra(body, a, sa, user, db, now)
    raise HTTPException(UNPROCESSABLE, "Bài nộp tệp dùng POST /assignments/{id}/turn-in")


MAX_TURN_IN_FILES = 10


@router.post("/assignments/{assignment_id}/turn-in", response_model=SubmissionOut, status_code=status.HTTP_201_CREATED)
def turn_in(assignment_id: int, files: list[UploadFile], user: Student, db: DB):
    """Nộp tệp cho bài REGULAR (như assignment của Teams); mỗi lần nộp là một lần nộp mới, lần cuối được tính."""
    a, sa = _student_assignment(db, assignment_id, user)
    now = datetime.now(UTC)
    if a.type != "REGULAR":
        raise HTTPException(UNPROCESSABLE, "Chỉ bài nộp tệp nhận tệp đính kèm")
    if now > a.close_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bài đã qua hạn đóng, không nhận bài nộp")
    if not 1 <= len(files) <= MAX_TURN_IN_FILES:
        raise HTTPException(UNPROCESSABLE, f"Nộp từ 1 đến {MAX_TURN_IN_FILES} tệp")
    saved = []
    try:
        for up in files:
            saved.append(storage.save_file(user.id, up.filename or "tep", read_upload(up), "sub",
                                           up.content_type or "application/octet-stream"))
        s = Submission(assignment_id=a.id, student_id=user.id, attempt_no=_next_attempt(db, a, user.id))
        db.add_all([s, *saved])
        db.flush()
        db.add_all(SubmissionFile(submission_id=s.id, file_id=f.id) for f in saved)
        mark_turned_in(sa, a, now)
        sa.official_sub_id = s.id
        db.commit()
    except Exception:
        db.rollback()
        for f in saved:
            storage.delete(f.storage_key)
        raise
    db.refresh(s)
    return SubmissionOut.model_validate(s)


@router.get("/files/{file_id}")
def download_file(file_id: int, user: CurrentUser, db: DB):
    """Tải tệp đề (ai xem được bài) hoặc tệp bài nộp (chính sinh viên đó, giảng viên phụ trách). Tệp test thì không."""
    f = db.get(File, file_id)
    allowed = False
    if f is not None:
        link = db.scalar(select(AssignmentFile).where(AssignmentFile.file_id == f.id))
        if link is not None:
            visible_assignment(db, link.assignment_id, user)  # 404 nếu không xem được bài
            allowed = True
        else:
            sub = db.scalar(select(Submission).join(SubmissionFile).where(SubmissionFile.file_id == f.id))
            if sub is not None:
                owner = db.scalar(
                    select(Classroom.lecturer_id).join(Assignment, Assignment.classroom_id == Classroom.id)
                    .where(Assignment.id == sub.assignment_id)
                )
                allowed = user.id in (sub.student_id, owner)
    if not allowed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return Response(
        storage.get(f.storage_key), media_type=f.mime_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(f.original_name)}"},
    )


def _submit_code(body, a, sa, user, db, r, now) -> SubmissionOut:
    allowed = {lang.language for lang in a.coding.languages}
    if body.language not in allowed or not body.source_code:
        raise HTTPException(UNPROCESSABLE, f"Cần mã nguồn và ngôn ngữ thuộc {sorted(allowed)}")
    if len(body.source_code.encode()) > MAX_SOURCE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Mã nguồn vượt 64 KB")
    if not db.scalar(select(exists().where(TestCase.assignment_id == a.id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bài chưa có test case, chưa nộp được")
    # Giới hạn tần suất đặt sau mọi kiểm tra: lần nộp bị từ chối vì dữ liệu sai không tốn lượt chờ
    key = f"rate:submit:{user.id}"
    if not r.set(key, 1, nx=True, ex=settings.submit_interval_s):
        wait = max(r.ttl(key), 1)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Nộp quá nhanh, thử lại sau {wait} giây",
                            {"Retry-After": str(wait)})
    s = Submission(
        assignment_id=a.id, student_id=user.id, attempt_no=_next_attempt(db, a, user.id), judge_status="PENDING",
        language=body.language, source_code=body.source_code,
    )
    db.add(s)
    mark_turned_in(sa, a, now)
    try:
        db.flush()
        check_submission(db, s, now)  # cùng giao dịch: bài nộp và cảnh báo sao chép ghi cùng lúc
        db.commit()  # CSDL trước, hàng đợi sau (tuần 5): không có việc trong hàng đợi mà CSDL không biết
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lần nộp trùng, thử lại") from None
    try:
        r.xadd(STREAM, {"submission_id": s.id})
        s.judge_status = "QUEUED"
        db.commit()
    except redis.RedisError:
        # Bài vẫn được ghi nhận (PENDING); Worker quét bài PENDING quá 2 phút và đưa lại vào hàng đợi
        log.exception("Không đẩy được bài nộp %s vào hàng đợi", s.id)
    return SubmissionOut.model_validate(s)


def _submit_algebra(body, a, sa, user, db, now) -> SubmissionOut:
    if not body.answer_text:
        raise HTTPException(UNPROCESSABLE, "Cần đáp án answer_text")
    inst = _instance(db, a, user.id)
    left, solved = _algebra_progress(db, a, user.id)
    if solved:
        raise HTTPException(status.HTTP_409_CONFLICT, "Đã trả lời đúng, điểm lấy theo lần đúng đầu tiên")
    if left <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Đã hết lượt nộp")
    answer = body.answer_text
    try:
        if inst.choices:  # trắc nghiệm: đúng khi chọn đủ và chỉ các phương án đúng
            answer = algebra.normalize_choice(answer, len(inst.choices))
            ok = answer == inst.correct_answer
        else:
            ok = algebra.is_correct(answer, float(inst.correct_answer), a.algebra.tolerance)
    except ValueError as e:  # [5b] của UC_24: sai cú pháp, không trừ lượt
        raise HTTPException(UNPROCESSABLE, f"Đáp án không hợp lệ: {e}") from None
    s = Submission(
        assignment_id=a.id, student_id=user.id, attempt_no=_next_attempt(db, a, user.id), judge_status="JUDGED",
        verdict="AC" if ok else "WA", auto_score=a.max_score if ok else Decimal(0), answer_text=answer,
    )
    db.add(s)
    mark_turned_in(sa, a, now)
    db.flush()
    refresh_official(db, a, user.id)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lần nộp trùng, thử lại") from None
    out = SubmissionOut.model_validate(s)
    out.attempts_left = left - 1
    return out


def _with_tests(db: DB, s: Submission) -> SubmissionOut:
    out = SubmissionOut.model_validate(s)
    rows = db.execute(
        select(TestCase.ordinal, TestResult.verdict, TestResult.time_ms, TestResult.memory_kb)
        .join(TestCase, TestCase.id == TestResult.test_case_id)
        .where(TestResult.submission_id == s.id)
        .order_by(TestCase.ordinal)
    ).all()
    out.tests = [TestResultOut(ordinal=o, verdict=v, time_ms=t, memory_kb=m) for o, v, t, m in rows]
    return out


@router.get("/submissions/{submission_id}", response_model=SubmissionOut)
def get_submission(submission_id: int, user: CurrentUser, db: DB):
    s = db.get(Submission, submission_id)
    if s is not None:
        owner = db.scalar(
            select(Classroom.lecturer_id).join(Assignment, Assignment.classroom_id == Classroom.id)
            .where(Assignment.id == s.assignment_id)
        )
        if s.student_id == user.id or owner == user.id:
            return _with_tests(db, s)
    raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)


@router.get("/assignments/{assignment_id}/submissions", response_model=list[SubmissionOut])
def list_submissions(assignment_id: int, user: CurrentUser, db: DB):
    """Giảng viên: mọi bài nộp; sinh viên: bài nộp của chính mình. Mới nhất trước (chỉ mục #6)."""
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    q = select(Submission).where(Submission.assignment_id == a.id).order_by(Submission.submitted_at.desc())
    if not is_owner:
        q = q.where(Submission.student_id == user.id)
    return [SubmissionOut.model_validate(s) for s in db.scalars(q)]
