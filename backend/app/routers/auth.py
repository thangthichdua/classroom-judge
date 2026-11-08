from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.deps import DB, CurrentUser
from app.models import RefreshToken, Student, User
from app.schemas import Login, StudentRegister, TokenOut, UserOut
from app.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Xác thực"])

REFRESH_COOKIE = "refresh_token"


def _issue_tokens(db: DB, user: User, response: Response) -> TokenOut:
    token, token_hash = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        )
    )
    db.commit()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/auth",  # trình duyệt chỉ gửi cookie cho /auth/refresh, /auth/logout
    )
    return TokenOut(access_token=create_access_token(user.id, user.role))


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_student(body: StudentRegister, db: DB):
    """Sinh viên tự đăng ký. Tài khoản giảng viên do quản trị tạo bằng scripts/create_lecturer.py."""
    user = User(
        full_name=body.full_name,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        role="STUDENT",
    )
    user.student = Student(mssv=body.mssv, admin_class=body.admin_class)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email hoặc MSSV đã được đăng ký") from None
    return user


@router.post("/login", response_model=TokenOut)
def login(body: Login, response: Response, db: DB):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email hoặc mật khẩu không đúng")
    return _issue_tokens(db, user, response)


@router.post("/refresh", response_model=TokenOut)
def refresh(response: Response, db: DB, refresh_token: Annotated[str | None, Cookie()] = None):
    """Xoay vòng: mỗi refresh token chỉ dùng được một lần."""
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Phiên đăng nhập không hợp lệ")
    if not refresh_token:
        raise unauthorized
    row = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token)).with_for_update()
    )
    if row is None:
        raise unauthorized
    if row.revoked:
        # Token đã dùng rồi mà vẫn bị gửi lại: có thể đã bị đánh cắp. Thu hồi mọi phiên của người dùng.
        db.execute(update(RefreshToken).where(RefreshToken.user_id == row.user_id).values(revoked=True))
        db.commit()
        raise unauthorized
    if row.expires_at <= datetime.now(UTC):
        raise unauthorized
    row.revoked = True
    return _issue_tokens(db, db.get(User, row.user_id), response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DB, refresh_token: Annotated[str | None, Cookie()] = None):
    if refresh_token:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == hash_refresh_token(refresh_token))
            .values(revoked=True)
        )
        db.commit()
    response.delete_cookie(REFRESH_COOKIE, path="/auth")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
