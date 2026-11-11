"""Hàng đợi chấm trên Redis Streams (thiết kế tuần 5): API XADD vào judge.jobs, Worker đọc theo nhóm tiêu thụ."""

from functools import cache

import redis

from app.config import settings

STREAM = "judge.jobs"
GROUP = "judges"
DONE_CHANNEL = "judge.done"


@cache
def _api_redis() -> redis.Redis:
    return redis.Redis.from_url(settings.redis_url, socket_timeout=5)


def get_redis() -> redis.Redis:
    """Phụ thuộc FastAPI; kiểm thử thay bằng CSDL Redis số 1 để không lẫn với hàng đợi thật."""
    return _api_redis()
