from __future__ import annotations

from src.common import db, s3
from src.common.response import error, get_http_method, ok


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})
    share_id = (event.get("pathParameters") or {}).get("shareId")
    if not share_id:
        return error("Invalid shareId", status_code=400)
    # Legacy demo/storyId links still work; modern share links use a UUID shareId.
    if not db.is_valid_story_id(share_id):
        return error("Invalid shareId", status_code=400)
    story = db.get_story_by_share_id(share_id) or db.get_story(share_id)
    if not story or not bool(story.get("isShared", True)):
        return error("Story not found", status_code=404)
    try:
        out = {
            "storyId": story.get("storyId"),
            "shareId": story.get("shareId"),
            "status": story.get("status"),
            "title": story.get("title"),
            "grandmotherName": story.get("grandmotherName"),
            "languageHint": story.get("languageHint"),
            "createdAt": story.get("createdAt"),
            "updatedAt": story.get("updatedAt"),
            "error": story.get("error") or None,
            "pages": [],
        }
        if story.get("originalAudioKey"):
            out["originalAudioUrl"] = s3.presign_get_url(story["originalAudioKey"])
        for page in story.get("pages") or []:
            item = dict(page)
            if page.get("imageKey"):
                item["imageUrl"] = s3.presign_get_url(page["imageKey"])
            if page.get("audioKey"):
                item["audioUrl"] = s3.presign_get_url(page["audioKey"])
            item.pop("imageKey", None)
            item.pop("audioKey", None)
            out["pages"].append(item)
        return ok(out)
    except Exception as exc:
        return error(f"Could not load shared story: {exc}", status_code=500)
