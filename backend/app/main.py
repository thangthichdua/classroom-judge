from fastapi import FastAPI

from app.routers import assignments, auth, classrooms

app = FastAPI(
    title="Hệ thống chấm điểm và quản lý bài tập/lớp học",
    version="0.1.0",
    description="Backend nền tảng (tuần 7): xác thực, lớp học, bài tập. Tài liệu tương tác tại /docs.",
)
app.include_router(auth.router)
app.include_router(classrooms.router)
app.include_router(assignments.router)


@app.get("/health", tags=["Hệ thống"])
def health():
    return {"status": "ok"}
