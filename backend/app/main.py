from fastapi import FastAPI

from app.routers import assignments, auth, bank, classrooms, grades, live, posts, similarity, submissions, testcases

app = FastAPI(
    title="Hệ thống chấm điểm và quản lý bài tập/lớp học",
    version="0.2.0",
    description="Xác thực, lớp học, bài tập (tuần 7); nộp bài, test case, chấm tự động (tuần 8). Tài liệu tương tác tại /docs.",
)
app.include_router(auth.router)
app.include_router(classrooms.router)
app.include_router(assignments.router)
app.include_router(testcases.router)
app.include_router(submissions.router)
app.include_router(similarity.router)
app.include_router(live.router)
app.include_router(bank.router)
app.include_router(posts.router)
app.include_router(grades.router)


@app.get("/health", tags=["Hệ thống"])
def health():
    return {"status": "ok"}
