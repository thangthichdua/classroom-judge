import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.config import settings

_hasher = PasswordHasher()  # Argon2id, tham số mặc định của argon2-cffi
# Băm sẵn một mật khẩu giả: khi email không tồn tại vẫn tốn cùng thời gian kiểm tra,
# để không đoán được email nào đã có tài khoản bằng cách đo thời gian phản hồi
_DUMMY_HASH = _hasher.hash("dummy-password")

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(user_id: int, role: str) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Ném jwt.InvalidTokenError nếu chữ ký sai, hết hạn hoặc không phải access token."""
    # leeway: đồng hồ máy (WSL2, nhiều máy chủ API) có thể bị chỉnh lùi vài giây làm iat "ở tương lai"
    payload = jwt.decode(
        token, settings.jwt_secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}, leeway=30
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return payload


def new_refresh_token() -> tuple[str, str]:
    """Trả về (token gửi cho trình duyệt, băm SHA-256 lưu trong CSDL)."""
    token = secrets.token_urlsafe(32)
    return token, hash_refresh_token(token)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# Bỏ các ký tự dễ nhầm (0/O, 1/I/L) vì sinh viên gõ mã tham gia bằng tay
_JOIN_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_join_code() -> str:
    return "".join(secrets.choice(_JOIN_ALPHABET) for _ in range(8))
