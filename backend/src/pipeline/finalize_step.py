from __future__ import annotations

from src.common import db


def handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    title = str(story.get("title") or "Dadi's Winter Story")
    db.update_story(story_id, {"status": "READY", "title": title, "error": ""})
    return {"storyId": story_id, "status": "READY"}


def fail_handler(event: dict, context=None) -> dict:
    story_id = event.get("storyId")
    if not story_id:
        return {"ok": False}
    error_info = event.get("errorInfo") or {}
    cause = str(
        event.get("error")
        or error_info.get("Cause")
        or error_info.get("Error")
        or event.get("transcribeError")
        or "Processing failed"
    )
    step = str(error_info.get("Error") or event.get("step") or "pipeline")
    db.mark_failed(story_id, cause, step=step)
    return {"storyId": story_id, "status": "FAILED"}
