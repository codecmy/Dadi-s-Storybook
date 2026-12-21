from __future__ import annotations

import boto3

from src.common import auth, db
from src.common.config import Config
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
        body = parse_body(event)
    except ValueError as exc:
        return error(str(exc))

    regen_type = str(body.get("type") or "both").strip().lower()
    if regen_type not in {"image", "narration", "both"}:
        return error("type must be image, narration, or both")

    try:
        auth.require_user(event)
    except PermissionError as exc:
        return error(str(exc), status_code=401)

    story = db.get_story(story_id)
    if not story:
        return error("Story not found", status_code=404)
    if not auth.is_owner(event, story):
        return error("Forbidden", status_code=403)
    page = None
    for p in story.get("pages") or []:
        if int(p.get("pageNum", -1)) == page_num:
            page = p
            break
    if not page:
        return error("Page not found", status_code=404)

    if not Config.REGENERATE_FUNCTION_NAME:
        return error("Regeneration is not configured", status_code=501)

    payload = {
        "storyId": story_id,
        "pageNum": page_num,
        "type": regen_type,
        "force": True,
    }
    boto3.client("lambda", region_name=Config.REGION).invoke(
        FunctionName=Config.REGENERATE_FUNCTION_NAME,
        InvocationType="Event",
        Payload=__import__("json").dumps(payload).encode("utf-8"),
    )
    return ok(
        {"storyId": story_id, "pageNum": page_num, "type": regen_type, "status": "REGENERATING"},
        status_code=202,
    )
