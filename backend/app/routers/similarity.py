"""Cảnh báo sao chép mã nguồn (tuần 9): chỉ giảng viên phụ trách xem và ra quyết định cuối cùng."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.deps import DB, NOT_FOUND, Lecturer
from app.models import SimilarityAlert, Student, StudentAssignment, User
from app.routers.assignments import visible_assignment
from app.schemas import SimilarityAlertOut, SimilarityReview, SimilarityStudent

router = APIRouter(tags=["Cảnh báo sao chép"])


def _owned(db: DB, assignment_id: int, user: User):
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    if not is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return a


def _out(db: DB, alert: SimilarityAlert) -> SimilarityAlertOut:
    people = {
        uid: (mssv, name)
        for uid, mssv, name in db.execute(
            select(Student.user_id, Student.mssv, User.full_name).join(User, User.id == Student.user_id)
            .where(Student.user_id.in_([alert.student_a, alert.student_b]))
        )
    }
    students = [
        SimilarityStudent(student_id=sid, mssv=people[sid][0], full_name=people[sid][1], submission_id=sub)
        for sid, sub in ((alert.student_a, alert.sub_a_id), (alert.student_b, alert.sub_b_id))
    ]
    return SimilarityAlertOut(
        id=alert.id, assignment_id=alert.assignment_id, similarity=alert.similarity, status=alert.status,
        students=students, note=alert.note, reviewed_at=alert.reviewed_at, created_at=alert.created_at,
    )


@router.get("/assignments/{assignment_id}/similarity-alerts", response_model=list[SimilarityAlertOut])
def list_alerts(assignment_id: int, user: Lecturer, db: DB,
                state: Annotated[Literal["PENDING", "CONFIRMED", "DISMISSED"] | None, Query(alias="status")] = None):
    """Cặp bài nộp giống nhau, giống nhất trước. Lọc ?status=PENDING để xem cảnh báo chưa xử lý."""
    a = _owned(db, assignment_id, user)
    q = select(SimilarityAlert).where(SimilarityAlert.assignment_id == a.id)
    if state:
        q = q.where(SimilarityAlert.status == state)
    return [_out(db, x) for x in db.scalars(q.order_by(SimilarityAlert.similarity.desc(), SimilarityAlert.id))]


@router.patch("/similarity-alerts/{alert_id}", response_model=SimilarityAlertOut)
def review_alert(alert_id: int, body: SimilarityReview, user: Lecturer, db: DB):
    alert = db.get(SimilarityAlert, alert_id)
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    a = _owned(db, alert.assignment_id, user)
    if not set(body.scores) <= {alert.student_a, alert.student_b}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "scores chỉ chứa hai sinh viên của cảnh báo")
    if any(v > a.max_score for v in body.scores.values()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Điểm tối đa của bài là {a.max_score}")
    alert.status, alert.note = body.status, body.note
    alert.reviewed_by, alert.reviewed_at = user.id, datetime.now(UTC)
    for sid, score in body.scores.items():
        sa = db.get(StudentAssignment, (a.id, sid))
        sa.final_score, sa.graded_by = score, user.id
    db.commit()
    return _out(db, alert)
