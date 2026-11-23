"""Đẩy tiến trình chấm bài qua WebSocket (thiết kế tuần 5, Mục kênh WebSocket; làm ở tuần 10).

Trình duyệt không gửi được tiêu đề Authorization khi mở WebSocket và không được đặt JWT vào URL (URL bị
ghi nhật ký), nên trước tiên gọi POST /ws-ticket (kèm JWT) để lấy vé dùng một lần, sống 30 giây, rồi mở
/ws?ticket=... Mỗi socket đăng ký kênh Redis judge.done và chỉ chuyển tiếp sự kiện của chính sinh viên đó.
WebSocket chỉ để giảm độ trễ: kết quả luôn đọc lại được bằng GET /submissions/{id}.
"""

import asyncio
import json
import secrets
from typing import Annotated

import redis
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.deps import CurrentUser
from app.jobs import DONE_CHANNEL, get_async_redis, get_redis

router = APIRouter(tags=["Thời gian thực"])
TICKET_TTL_S = 30
POLICY_VIOLATION = 1008  # mã đóng WebSocket chuẩn khi từ chối vì chính sách (vé sai/hết hạn)


def _key(ticket: str) -> str:
    return f"ws:ticket:{ticket}"


@router.post("/ws-ticket")
def ws_ticket(user: CurrentUser, r: Annotated[redis.Redis, Depends(get_redis)]) -> dict:
    ticket = secrets.token_urlsafe(32)
    r.set(_key(ticket), user.id, ex=TICKET_TTL_S)
    return {"ticket": ticket, "expires_in": TICKET_TTL_S}


@router.websocket("/ws")
async def ws(websocket: WebSocket, r: Annotated[aioredis.Redis, Depends(get_async_redis)], ticket: str = ""):
    # shortcut: mỗi socket một kết nối Redis + một SUBSCRIBE; vài nghìn socket/bản API thì đổi sang một
    # subscriber chung cho cả tiến trình rồi phân phát theo student_id
    try:
        user_id = await r.getdel(_key(ticket)) if ticket else None  # GETDEL: vé chỉ dùng được một lần
        if user_id is None:
            await websocket.close(code=POLICY_VIOLATION)
            return
        user_id = int(user_id)
        await websocket.accept()
        pubsub = r.pubsub()
        await pubsub.subscribe(DONE_CHANNEL)
        await websocket.send_json({"ready": True})  # đã đăng ký kênh: từ đây không bỏ lỡ sự kiện nào

        async def forward():
            async for m in pubsub.listen():
                if m["type"] != "message":
                    continue
                event = json.loads(m["data"])
                if event.get("student_id") == user_id:
                    await websocket.send_json({k: v for k, v in event.items() if k != "student_id"})

        task = asyncio.create_task(forward())
        try:
            while True:  # trình duyệt không gửi gì; vòng này chỉ để biết khi socket đóng
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            task.cancel()
            await pubsub.aclose()
    finally:
        await r.aclose()
