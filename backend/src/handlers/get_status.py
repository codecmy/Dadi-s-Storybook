from __future__ import annotations

from src.common import db
from src.common.response import error, get_http_method, ok, parse_body


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})

    story_id = (event.get("pathParameters") or {}).get("storyId")
    if not story_id or not db.is_valid_story_id(story_id):
        return error("Invalid storyId", status_code=400)

    story = db.get_story(story_id)
    if not story:
        return error("Story not found", status_code=404)

    return ok(
        {
            "storyId": story.get("storyId"),
            "status": story.get("status"),
            "updatedAt": story.get("updatedAt"),
            "error": story.get("error") or None,
        }
    )
