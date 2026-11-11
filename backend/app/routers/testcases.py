"""Test case của bài lập trình: tệp .in/.out lưu trên kho S3, siêu dữ liệu trong bảng files/test_cases."""

import hashlib
import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, File as FileParam, Form, HTTPException, UploadFile, status
from sqlalchemy import delete, exists, func, select

from app import storage
from app.deps import DB, NOT_FOUND, Lecturer
from app.models import MAX_FILE_BYTES, File, Submission, TestCase, User
from app.routers.assignments import visible_assignment
from app.schemas import TestCaseOut

router = APIRouter(tags=["Test case"])


def _owned_coding(db: DB, assignment_id: int, user: User):
    a, is_owner, _ = visible_assignment(db, assignment_id, user)
    if not is_owner:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    if a.type != "CODING":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Chỉ bài CODING có test case")
    return a


def _read(upload: UploadFile) -> bytes:
    data = upload.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Tệp {upload.filename} vượt 50 MB")
    return data


def _out(tc: TestCase, sizes: dict[int, int]) -> TestCaseOut:
    return TestCaseOut(id=tc.id, ordinal=tc.ordinal, weight=tc.weight, is_sample=tc.is_sample,
                       input_bytes=sizes[tc.input_file_id], output_bytes=sizes[tc.output_file_id])


@router.post("/assignments/{assignment_id}/test-cases", response_model=TestCaseOut,
             status_code=status.HTTP_201_CREATED)
def upload_test_case(
    assignment_id: int,
    user: Lecturer,
    db: DB,
    input: Annotated[UploadFile, FileParam(description="Dữ liệu vào (.in)")],
    output: Annotated[UploadFile, FileParam(description="Đáp án (.out)")],
    weight: Annotated[Decimal, Form(gt=0, max_digits=5, decimal_places=2)] = Decimal(1),
    is_sample: Annotated[bool, Form()] = False,
):
    a = _owned_coding(db, assignment_id, user)
    files = []
    for upload in (input, output):
        data = _read(upload)
        f = File(uploader_id=user.id, storage_key=f"tc/{uuid.uuid4().hex}", original_name=upload.filename or "test",
                 mime_type="text/plain", size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        storage.put(f.storage_key, data)
        files.append(f)
    try:
        db.add_all(files)
        db.flush()
        ordinal = 1 + (db.scalar(select(func.max(TestCase.ordinal)).where(TestCase.assignment_id == a.id)) or 0)
        tc = TestCase(assignment_id=a.id, ordinal=ordinal, input_file_id=files[0].id, output_file_id=files[1].id,
                      weight=weight, is_sample=is_sample)
        db.add(tc)
        db.commit()
        db.refresh(tc)
    except Exception:
        db.rollback()
        for f in files:  # không để tệp mồ côi trên kho khi ghi CSDL thất bại
            storage.delete(f.storage_key)
        raise
    return _out(tc, {f.id: f.size_bytes for f in files})


@router.get("/assignments/{assignment_id}/test-cases", response_model=list[TestCaseOut])
def list_test_cases(assignment_id: int, user: Lecturer, db: DB):
    a = _owned_coding(db, assignment_id, user)
    cases = db.scalars(select(TestCase).where(TestCase.assignment_id == a.id).order_by(TestCase.ordinal)).all()
    ids = [i for tc in cases for i in (tc.input_file_id, tc.output_file_id)]
    sizes = dict(db.execute(select(File.id, File.size_bytes).where(File.id.in_(ids))).all())
    return [_out(tc, sizes) for tc in cases]


@router.delete("/test-cases/{test_case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(test_case_id: int, user: Lecturer, db: DB):
    tc = db.get(TestCase, test_case_id)
    if tc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    a = _owned_coding(db, tc.assignment_id, user)
    # Đổi bộ test khi đã có bài chấm làm điểm cũ và mới không cùng thước đo (chấm lại: chưa làm ở tuần 8)
    if db.scalar(select(exists().where(Submission.assignment_id == a.id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bài đã có bài nộp, không xóa được test case")
    keys = db.scalars(select(File.storage_key).where(File.id.in_([tc.input_file_id, tc.output_file_id]))).all()
    file_ids = [tc.input_file_id, tc.output_file_id]
    db.delete(tc)
    db.flush()
    db.execute(delete(File).where(File.id.in_(file_ids)))
    db.commit()
    for key in keys:
        storage.delete(key)
