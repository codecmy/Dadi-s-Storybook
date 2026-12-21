from __future__ import annotations

from src.common import db
from src.pipeline import illustrate_step, narrate_step


def handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    page_num = int(event["pageNum"])
    regen_type = str(event.get("type") or "both").lower()
    force = bool(event.get("force", True))

    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    page = next((p for p in (story.get("pages") or []) if int(p.get("pageNum", -1)) == page_num), None)
    if not page:
        raise LookupError("Page not found")
    page["force"] = force
    metadata = {
        "grandmotherName": story.get("grandmotherName"),
        "languageHint": story.get("languageHint"),
        "language": story.get("language"),
    }

    if regen_type in {"image", "both"}:
        illustrate_step.generate_page_image(story_id, page, metadata)
    if regen_type in {"narration", "both"}:
        narrate_step.synthesize_page(story_id, page, metadata.get("language") or "hi-IN")
    return {"storyId": story_id, "pageNum": page_num, "status": "READY"}
