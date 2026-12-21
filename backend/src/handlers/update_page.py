from __future__ import annotations

from src.common import auth, db
from src.common.response import error, get_http_method, ok, parse_body


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})

    story_id = (event.get("pathParameters") or {}).get("storyId")
    page_num_raw = (event.get("pathParameters") or {}).get("pageNum")
    if not story_id or not db.is_valid_story_id(story_id):
        return error("Invalid storyId", status_code=400)
    try:
        page_num = int(page_num_raw)
    except Exception:
        return error("Invalid pageNum", status_code=400)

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

    updates: dict[str, str] = {}
    for key in ("text", "narrationText", "sceneTitle", "imagePrompt"):
        if key in body:
            value = str(body[key] or "").strip()
            if key in ("text", "narrationText") and not value:
                return error(f"{key} cannot be empty")
            updates[key] = value

    if not updates:
        return error("No supported fields to update")

    try:
        db.update_page(story_id, page_num, updates)
        return ok({"storyId": story_id, "pageNum": page_num, "updated": updates})
    except KeyError as exc:
        return error(str(exc), status_code=404)
    except Exception as exc:
        return error(f"Could not update page: {exc}", status_code=500)
