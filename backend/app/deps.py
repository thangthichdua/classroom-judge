"""Phụ thuộc dùng chung: xác thực và hai lớp kiểm tra quyền (vai trò + tư cách thành viên lớp)."""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Classroom, Enrollment, User
from app.security import decode_access_token

DB = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    db: DB, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Chưa đăng nhập hoặc phiên đã hết hạn", {"WWW-Authenticate": "Bearer"}
    )
    if creds is None:
        raise unauthorized
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.InvalidTokenError:
        raise unauthorized from None
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_lecturer(user: CurrentUser) -> User:
    if user.role != "LECTURER":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ giảng viên được thực hiện thao tác này")
    return user


def require_student(user: CurrentUser) -> User:
    if user.role != "STUDENT":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ sinh viên được thực hiện thao tác này")
    return user


Lecturer = Annotated[User, Depends(require_lecturer)]
Student = Annotated[User, Depends(require_student)]

# Trả 404 (không phải 403) khi người dùng không thuộc lớp: không để lộ lớp/bài nào tồn tại (IDOR)
NOT_FOUND = "Không tìm thấy"


def owned_classroom(db: Session, classroom_id: int, user: User) -> Classroom:
    """Lớp do chính giảng viên `user` phụ trách."""
    room = db.get(Classroom, classroom_id)
    if room is None or room.lecturer_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return room


def member_classroom(db: Session, classroom_id: int, user: User) -> Classroom:
    """Lớp mà `user` là giảng viên phụ trách hoặc sinh viên đang học."""
    room = db.get(Classroom, classroom_id)
    if room is not None and (room.lecturer_id == user.id or is_active_student(db, classroom_id, user.id)):
        return room
    raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)


def is_active_student(db: Session, classroom_id: int, student_id: int) -> bool:
    return (
        db.scalar(
            select(Enrollment.status).where(
                Enrollment.classroom_id == classroom_id, Enrollment.student_id == student_id
            )
        )
        == "ACTIVE"
    )
