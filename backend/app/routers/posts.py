"""Bảng tin lớp học kiểu Teams: giảng viên và sinh viên trong lớp đăng bài, trả lời, xóa bài của mình."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.deps import DB, NOT_FOUND, CurrentUser, member_classroom
from app.models import Announcement, Classroom, User
from app.schemas import PostIn, PostOut

router = APIRouter(tags=["Bảng tin"])


def _out(post: Announcement, room: Classroom, user: User, replies: list[Announcement] = ()) -> PostOut:
    return PostOut(
        id=post.id,
        title=post.title,
        content=post.content,
        created_at=post.created_at,
        author_id=post.author_id,
        author_name=post.author.full_name,
        author_role=post.author.role,
        # tác giả xóa bài của mình; giảng viên phụ trách xóa được mọi bài trong lớp
        can_delete=user.id in (post.author_id, room.lecturer_id),
        replies=[_out(r, room, user) for r in replies],
    )


@router.get("/classrooms/{classroom_id}/posts", response_model=list[PostOut])
def list_posts(classroom_id: int, user: CurrentUser, db: DB):
    """Bài đăng gốc mới nhất trước, trả lời của mỗi bài theo thứ tự thời gian."""
    room = member_classroom(db, classroom_id, user)
    rows = db.scalars(
        select(Announcement)
        .options(selectinload(Announcement.author))
        .where(Announcement.classroom_id == classroom_id)
        .order_by(Announcement.created_at, Announcement.id)
    ).all()
    replies: dict[int, list[Announcement]] = {}
    for r in rows:
        if r.parent_id is not None:
            replies.setdefault(r.parent_id, []).append(r)
    tops = [r for r in rows if r.parent_id is None][::-1]
    return [_out(p, room, user, replies.get(p.id, [])) for p in tops]


@router.post("/classrooms/{classroom_id}/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post(classroom_id: int, body: PostIn, user: CurrentUser, db: DB):
    room = member_classroom(db, classroom_id, user)
    if room.status != "ACTIVE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Lớp đã được lưu trữ, không đăng bài được nữa")
    if body.parent_id is not None:
        parent = db.get(Announcement, body.parent_id)
        if parent is None or parent.classroom_id != classroom_id or parent.parent_id is not None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Không có bài đăng này trong lớp")
    post = Announcement(classroom_id=classroom_id, author_id=user.id, **body.model_dump())
    db.add(post)
    db.commit()
    return _out(post, room, user)


@router.delete("/classrooms/{classroom_id}/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(classroom_id: int, post_id: int, user: CurrentUser, db: DB):
    """Xóa bài đăng gốc thì xóa luôn các trả lời."""
    room = member_classroom(db, classroom_id, user)
    post = db.get(Announcement, post_id)
    if post is None or post.classroom_id != classroom_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if user.id not in (post.author_id, room.lecturer_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người đăng hoặc giảng viên được xóa bài này")
    db.delete(post)
    db.commit()
