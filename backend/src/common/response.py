import json
from decimal import Decimal
from typing import Any

from .config import Config


def _json_default(value: Any):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def cors_headers() -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": Config.FRONTEND_ORIGIN,
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "GET,POST,PATCH,OPTIONS",
    }


def response(status_code: int, body: Any = None) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": cors_headers(),
        "body": "" if body is None else json.dumps(body, default=_json_default),
    }


def ok(body: Any, status_code: int = 200) -> dict[str, Any]:
    return response(status_code, body)


def error(message: str, status_code: int = 400, **extra: Any) -> dict[str, Any]:
    payload = {"error": message}
    payload.update(extra)
    return response(status_code, payload)


def parse_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        import base64

        raw = base64.b64decode(raw).decode("utf-8")
    if isinstance(raw, str):
        raw = raw.strip() or "{}"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON body") from exc
    elif isinstance(raw, dict):
        data = raw
    else:
        raise ValueError("Invalid request body")
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    return data


def get_path_param(event: dict[str, Any], name: str) -> str | None:
    params = event.get("pathParameters") or {}
    value = params.get(name)
    return value if isinstance(value, str) and value else None


def get_http_method(event: dict[str, Any]) -> str:
    # HTTP API v2 and REST API v1 shapes
    return (
        event.get("requestContext", {}).get("http", {}).get("method")
        or event.get("httpMethod")
        or ""
    ).upper()
