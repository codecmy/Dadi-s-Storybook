from __future__ import annotations

from typing import Any


def _claims_from_request_context(event: dict[str, Any]) -> dict[str, Any]:
    ctx = event.get("requestContext") or {}

    # HTTP API JWT authorizer (API Gateway payload format 2.0):
    # requestContext.authorizers.<name>.claims
    authorizers = ctx.get("authorizers") or {}
    for value in authorizers.values():
        if isinstance(value, dict):
            claims = value.get("claims") or {}
            if isinstance(claims, dict) and claims:
                return claims
            if value:
                return value

    # Some SAM/HTTP API configurations surface claims under requestContext.authorizer.
    authorizer = ctx.get("authorizer") or {}
    if isinstance(authorizer, dict):
        claims = authorizer.get("claims") or {}
        if isinstance(claims, dict) and claims:
            return claims
        # API Gateway REST JWT shape: authorizer.jwt.claims
        jwt = authorizer.get("jwt") or {}
        if isinstance(jwt, dict):
            claims = jwt.get("claims") or {}
            if isinstance(claims, dict) and claims:
                return claims

    return {}


def get_claims(event: dict[str, Any]) -> dict[str, Any]:
    return _claims_from_request_context(event)


def get_user_sub(event: dict[str, Any]) -> str:
    claims = get_claims(event)
    sub = claims.get("sub") or claims.get("cognito:username")
    return str(sub or "")


def get_user_email(event: dict[str, Any]) -> str:
    claims = get_claims(event)
    return str(claims.get("email") or "")


def require_user(event: dict[str, Any]) -> tuple[str, str]:
    sub = get_user_sub(event)
    if not sub:
        raise PermissionError("Authentication required")
    return sub, get_user_email(event)


def is_owner(event: dict[str, Any], story: dict[str, Any]) -> bool:
    sub = get_user_sub(event)
    owner = str(story.get("ownerSub") or "")
    return bool(sub and owner and sub == owner)
