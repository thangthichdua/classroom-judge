"""Kho tệp tương thích S3 (SeaweedFS). API dùng khóa `api` (đọc/ghi); Worker dùng khóa `judge` (chỉ đọc)."""

from functools import cache

import boto3
from botocore.exceptions import ClientError

from app.config import settings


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
