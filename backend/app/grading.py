"""Quy tắc nghiệp vụ dùng chung cho API nộp bài và Judge Worker."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, StudentAssignment, Submission


def mark_turned_in(sa: StudentAssignment, a: Assignment, now: datetime) -> None:
    """Nhãn nghiệp vụ theo Due Date (tuần 4); nộp lại sau khi giảng viên đã trả bài thì là RESUBMITTED."""
    if sa.business_status == "RETURNED":
        sa.business_status = "RESUBMITTED"
    elif sa.business_status == "NOT_TURNED_IN":
        sa.business_status = "TURNED_IN_LATE" if now > a.due_at else "TURNED_IN"


def refresh_official(db: Session, a: Assignment, student_id: int) -> None:
    """official_sub_id = lần nộp được tính điểm theo score_policy: BEST (cao nhất, sớm nhất nếu bằng) hoặc LAST."""
    q = select(Submission.id).where(
        Submission.assignment_id == a.id, Submission.student_id == student_id, Submission.auto_score.is_not(None)
    )
    order = (Submission.auto_score.desc(), Submission.attempt_no) if a.score_policy == "BEST" else (
        Submission.attempt_no.desc(),
    )
    sa = db.get(StudentAssignment, (a.id, student_id))
    sa.official_sub_id = db.scalar(q.order_by(*order).limit(1))
