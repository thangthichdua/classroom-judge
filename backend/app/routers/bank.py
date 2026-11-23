"""Ngân hàng đề riêng của từng giảng viên: học phần (môn), chủ đề tự thêm bớt, độ khó 1-5 sao."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import DB, NOT_FOUND, Lecturer
from app.models import BankQuestion, BankTopic, Classroom, Course, User
from app.schemas import BankQuestionIn, BankQuestionOut, CourseOut, TopicIn, TopicOut, TopicRename

router = APIRouter(prefix="/bank", tags=["Ngân hàng đề"])


def _check_course(db: DB, user: User, code: str) -> None:
    """Chỉ dùng học phần giảng viên đang có lớp: ngân hàng đề phân theo môn mình dạy."""
    if code not in {c.code for c in list_courses(user, db)}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Bạn chưa có lớp nào của học phần {code}")


def _topic(db: DB, user: User, topic_id: int) -> BankTopic:
    t = db.get(BankTopic, topic_id)
    if t is None or t.lecturer_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return t


def _question(db: DB, user: User, question_id: int) -> BankQuestion:
    q = db.get(BankQuestion, question_id)
    if q is None or q.lecturer_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return q


def _q_out(q: BankQuestion) -> BankQuestionOut:
    return BankQuestionOut(id=q.id, created_at=q.created_at, course_code=q.course_code, topic_id=q.topic_id,
                           difficulty=q.difficulty, type=q.type, title=q.title, description=q.description, **q.spec)


def _apply(db: DB, user: User, q: BankQuestion, body: BankQuestionIn) -> None:
    _check_course(db, user, body.course_code)
    if body.topic_id is not None and _topic(db, user, body.topic_id).course_code != body.course_code:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Chủ đề không thuộc học phần này")
    for field in ("course_code", "topic_id", "difficulty", "type", "title", "description"):
        setattr(q, field, getattr(body, field))
    q.spec = body.model_dump(mode="json", include={"coding", "tests", "algebra"})


@router.get("/courses", response_model=list[CourseOut])
def list_courses(user: Lecturer, db: DB):
    rows = db.execute(
        select(Course.code, Course.name).join(Classroom, Classroom.course_code == Course.code)
        .where(Classroom.lecturer_id == user.id).distinct().order_by(Course.code)
    ).all()
    return [CourseOut(code=c, name=n) for c, n in rows]


@router.get("/topics", response_model=list[TopicOut])
def list_topics(user: Lecturer, db: DB, course_code: str | None = None):
    q = select(BankTopic).where(BankTopic.lecturer_id == user.id)
    if course_code:
        q = q.where(BankTopic.course_code == course_code)
    return db.scalars(q.order_by(BankTopic.course_code, BankTopic.name)).all()


def _save_topic(db: DB, t: BankTopic) -> BankTopic:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"Đã có chủ đề '{t.name}' trong học phần này") from None
    return t


@router.post("/topics", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
def create_topic(body: TopicIn, user: Lecturer, db: DB):
    _check_course(db, user, body.course_code)
    t = BankTopic(lecturer_id=user.id, course_code=body.course_code, name=body.name.strip())
    db.add(t)
    return _save_topic(db, t)


@router.patch("/topics/{topic_id}", response_model=TopicOut)
def rename_topic(topic_id: int, body: TopicRename, user: Lecturer, db: DB):
    t = _topic(db, user, topic_id)
    t.name = body.name.strip()
    return _save_topic(db, t)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_topic(topic_id: int, user: Lecturer, db: DB):
    """Xóa chủ đề không xóa câu hỏi: câu hỏi chuyển về "chưa có chủ đề" (ON DELETE SET NULL)."""
    db.delete(_topic(db, user, topic_id))
    db.commit()


@router.get("/questions", response_model=list[BankQuestionOut])
def list_questions(
    user: Lecturer, db: DB, course_code: str | None = None, topic_id: int | None = None,
    difficulty: int | None = None, type: str | None = None,
):
    q = select(BankQuestion).where(BankQuestion.lecturer_id == user.id)
    for col, value in ((BankQuestion.course_code, course_code), (BankQuestion.topic_id, topic_id),
                       (BankQuestion.difficulty, difficulty), (BankQuestion.type, type)):
        if value is not None and value != "":
            q = q.where(col == value)
    return [_q_out(x) for x in db.scalars(q.order_by(BankQuestion.created_at.desc()))]


@router.post("/questions", response_model=BankQuestionOut, status_code=status.HTTP_201_CREATED)
def create_question(body: BankQuestionIn, user: Lecturer, db: DB):
    q = BankQuestion(lecturer_id=user.id)
    _apply(db, user, q, body)
    db.add(q)
    db.commit()
    return _q_out(q)


@router.put("/questions/{question_id}", response_model=BankQuestionOut)
def update_question(question_id: int, body: BankQuestionIn, user: Lecturer, db: DB):
    q = _question(db, user, question_id)
    _apply(db, user, q, body)
    db.commit()
    return _q_out(q)


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: int, user: Lecturer, db: DB):
    db.delete(_question(db, user, question_id))
    db.commit()
