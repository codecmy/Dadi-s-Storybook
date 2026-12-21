from __future__ import annotations

from typing import Any

from src.common import auth, db, s3
from src.common.response import error, get_http_method, ok


def _story_for_api(story: dict[str, Any], include_private: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "storyId": story.get("storyId"),
        "shareId": story.get("shareId") or story.get("storyId"),
        "status": story.get("status"),
        "title": story.get("title"),
        "grandmotherName": story.get("grandmotherName"),
        "languageHint": story.get("languageHint"),
        "createdAt": story.get("createdAt"),
        "updatedAt": story.get("updatedAt"),
        "error": story.get("error") or None,
        "pages": [],
    }
    if include_private:
        out["ownerSub"] = story.get("ownerSub")
        out["isShared"] = bool(story.get("isShared", True))
        out["transcriptKey"] = story.get("transcriptKey")
        out["storyJsonKey"] = story.get("storyJsonKey")

    audio_key = story.get("originalAudioKey")
    if audio_key:
        out["originalAudioUrl"] = s3.presign_get_url(audio_key)

    for page in story.get("pages") or []:
        item = dict(page)
        if page.get("imageKey"):
            item["imageUrl"] = s3.presign_get_url(page["imageKey"])
        if page.get("audioKey"):
            item["audioUrl"] = s3.presign_get_url(page["audioKey"])
        item.pop("imageKey", None)
        item.pop("audioKey", None)
        out["pages"].append(item)
    return out


def handler(event: dict, context=None) -> dict:
    if get_http_method(event) == "OPTIONS":
        return ok({})

    story_id = (event.get("pathParameters") or {}).get("storyId")
    if not story_id or not db.is_valid_story_id(story_id):
        return error("Invalid storyId", status_code=400)

    story = db.get_story(story_id)
    if not story:
        return error("Story not found", status_code=404)

    is_owner = auth.is_owner(event, story)
    include_private = is_owner
    if not include_private and not bool(story.get("isShared", True)):
        return error("Story not found", status_code=404)

    try:
        return ok(_story_for_api(story, include_private=include_private))
    except Exception as exc:
        return error(f"Could not load story: {exc}", status_code=500)
