from __future__ import annotations

from src.common import auth, db
from src.common.response import error, get_http_method, ok


def _summary(story: dict) -> dict:
    return {
        "storyId": story.get("storyId"),
        "shareId": story.get("shareId") or story.get("storyId"),
        "title": story.get("title"),
        "status": story.get("status"),
        "grandmotherName": story.get("grandmotherName"),
        "isShared": bool(story.get("isShared", True)),
        "createdAt": story.get("createdAt"),
        "updatedAt": story.get("updatedAt"),
        "coverImageKey": (story.get("pages") or [{}])[0].get("imageKey") if story.get("pages") else None,
    }


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})
    try:
        owner_sub, _ = auth.require_user(event)
    except PermissionError as exc:
        return error(str(exc), status_code=401)
    try:
        stories = db.list_stories_for_owner(owner_sub)
        return ok({"stories": [_summary(s) for s in stories]})
    except Exception as exc:
        return error(f"Could not list stories: {exc}", status_code=500)
