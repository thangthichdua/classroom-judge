"""Kho tệp tương thích S3 (SeaweedFS). API dùng khóa `api` (đọc/ghi); Worker dùng khóa `judge` (chỉ đọc)."""

import hashlib
import uuid
from functools import cache

import boto3
from botocore.exceptions import ClientError

from app.config import settings
from app.models import File


def client(access_key: str, secret_key: str):
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="us-east-1",
    )


@cache
def api_client():
    return client(settings.s3_access_key, settings.s3_secret_key)


def put(key: str, data: bytes) -> None:
    s3 = api_client()
    try:
        s3.put_object(Bucket=settings.s3_bucket, Key=key, Body=data)
    except ClientError as e:
        if e.response["Error"]["Code"] != "NoSuchBucket":
            raise
        s3.create_bucket(Bucket=settings.s3_bucket)  # lần ghi đầu tiên trên kho mới
        s3.put_object(Bucket=settings.s3_bucket, Key=key, Body=data)


def get(key: str, s3=None) -> bytes:
    return (s3 or api_client()).get_object(Bucket=settings.s3_bucket, Key=key)["Body"].read()


def delete(key: str) -> None:
    api_client().delete_object(Bucket=settings.s3_bucket, Key=key)


def save_file(uploader_id: int, name: str, data: bytes, prefix: str, mime: str = "text/plain") -> File:
    """Ghi tệp lên kho và trả về dòng `files` chưa add vào phiên; ghi CSDL lỗi thì người gọi xóa storage_key."""
    f = File(uploader_id=uploader_id, storage_key=f"{prefix}/{uuid.uuid4().hex}", original_name=name[:255] or "tep",
             mime_type=mime[:100], size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    put(f.storage_key, data)
    return f
