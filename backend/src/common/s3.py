import json
from typing import Any

import boto3

from .config import Config


def s3_client():
    return boto3.client("s3", region_name=Config.REGION)


def presign_put_url(key: str, content_type: str, expires_in: int | None = None) -> str:
    return s3_client().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": Config.ASSETS_BUCKET,
            "Key": key,
            "ContentType": content_type,
        },
        ExpiresIn=expires_in or Config.PRESIGN_TTL,
    )


def presign_get_url(key: str, expires_in: int | None = None) -> str:
    return s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": Config.ASSETS_BUCKET, "Key": key},
        ExpiresIn=expires_in or Config.PRESIGN_TTL,
    )


def put_json(key: str, data: Any) -> None:
    s3_client().put_object(
        Bucket=Config.ASSETS_BUCKET,
        Key=key,
        Body=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json; charset=utf-8",
    )


def get_json(key: str) -> Any:
    res = s3_client().get_object(Bucket=Config.ASSETS_BUCKET, Key=key)
    return json.loads(res["Body"].read().decode("utf-8"))


def put_bytes(key: str, data: bytes, content_type: str) -> None:
    s3_client().put_object(
        Bucket=Config.ASSETS_BUCKET,
        Key=key,
        Body=data,
        ContentType=content_type,
    )


def get_bytes(key: str) -> bytes:
    res = s3_client().get_object(Bucket=Config.ASSETS_BUCKET, Key=key)
    return res["Body"].read()


def object_exists(key: str) -> bool:
    try:
        s3_client().head_object(Bucket=Config.ASSETS_BUCKET, Key=key)
        return True
    except Exception:
        return False
