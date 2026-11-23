"""Test chạy trên PostgreSQL thật (settings.test_database_url), dựng lược đồ bằng chính migration Alembic."""

from pathlib import Path

import pytest
import redis
import redis.asyncio as aioredis
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app import storage
from app.config import settings
from app.db import Base, get_db
from app.jobs import get_async_redis, get_redis
from app.main import app
from app.models import Lecturer, User
from app.security import hash_password

BACKEND = Path(__file__).resolve().parents[1]
engine = create_engine(settings.test_database_url)
TestSession = sessionmaker(engine, expire_on_commit=False)
PASSWORD = "matkhau-123"
# Redis số 1: hàng đợi và bộ đếm tần suất của kiểm thử không lẫn với judge.jobs thật (số 0)
TEST_REDIS_URL = settings.redis_url.rsplit("/", 1)[0] + "/1"
test_redis = redis.Redis.from_url(TEST_REDIS_URL)


@pytest.fixture(scope="session", autouse=True)
def schema():
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.cmd_opts = type("Opts", (), {"x": [f"url={settings.test_database_url}"]})()
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.connect() as conn:
        for key in conn.execute(text("SELECT storage_key FROM files")).scalars():
            storage.delete(key)
    for key in test_redis.scan_iter():
        test_redis.delete(key)
    names = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    with TestSession() as session:
        yield session


@pytest.fixture
def client():
    def override():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[get_redis] = lambda: test_redis
    app.dependency_overrides[get_async_redis] = lambda: aioredis.from_url(TEST_REDIS_URL)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def login(client: TestClient, email: str) -> str:
    r = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture
def lecturer(client, db):
    """Tạo giảng viên trực tiếp trong CSDL (không có API đăng ký giảng viên), trả về header xác thực."""

    def make(email="gv@hust.edu.vn", staff_code="GV001"):
        user = User(full_name="TS. Giảng Viên", email=email, password_hash=hash_password(PASSWORD), role="LECTURER")
        user.lecturer = Lecturer(staff_code=staff_code, department="Toán Tin")
        db.add(user)
        db.commit()
        return auth(login(client, email))

    return make


@pytest.fixture
def student(client):
    """Đăng ký sinh viên qua API, trả về (header xác thực, user id)."""

    def make(mssv="20237388", email=None):
        email = email or f"sv{mssv}@sis.hust.edu.vn"
        r = client.post(
            "/auth/register",
            json={"full_name": f"Sinh viên {mssv}", "email": email, "password": PASSWORD, "mssv": mssv},
        )
        assert r.status_code == 201, r.text
        return auth(login(client, email)), r.json()["id"]

    return make
