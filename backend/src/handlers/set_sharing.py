from __future__ import annotations

from src.common import auth, db
from src.common.response import error, get_http_method, ok, parse_body


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})
    story_id = (event.get("pathParameters") or {}).get("storyId")
    if not story_id or not db.is_valid_story_id(story_id):
        return error("Invalid storyId", status_code=400)
    try:
        auth.require_user(event)
    except PermissionError as exc:
        return error(str(exc), status_code=401)
    story = db.get_story(story_id)
    if not story:
        return error("Story not found", status_code=404)
    if not auth.is_owner(event, story):
        return error("Forbidden", status_code=403)
    try:
        body = parse_body(event)
    except ValueError as exc:
        return error(str(exc))
    if "isShared" not in body:
        return error("isShared is required")
    is_shared = bool(body["isShared"])
    updated = db.update_story(story_id, {"isShared": is_shared})
    return ok(
        {
            "storyId": story_id,
            "shareId": updated.get("shareId") or story_id,
            "isShared": is_shared,
        }
    )
