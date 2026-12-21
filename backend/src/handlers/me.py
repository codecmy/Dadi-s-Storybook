from __future__ import annotations

from src.common import auth
from src.common.response import error, get_http_method, ok


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})
    try:
        sub, email = auth.require_user(event)
    except PermissionError as exc:
        return error(str(exc), status_code=401)
    claims = auth.get_claims(event)
    name = str(claims.get("name") or claims.get("cognito:username") or email or "Family member")
    return ok({"sub": sub, "email": email, "name": name})
