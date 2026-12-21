from __future__ import annotations

from src.common import auth, db
from src.common.config import Config
from src.common.response import error, get_http_method, ok, parse_body
import boto3


def _start(story_id: str, force: bool) -> str:
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")

    status = str(story.get("status") or "")
    in_progress = status in {
        "TRANSCRIBING", "STRUCTURING", "ILLUSTRATING", "NARRATING", "READY"
    }
    if in_progress and not force:
        return status
    if status == "FAILED" and not force:
        return status

    db.set_status(story_id, "TRANSCRIBING", error="")

    payload = {"storyId": story_id}
    if Config.STATE_MACHINE_ARN:
        boto3.client("stepfunctions", region_name=Config.REGION).start_execution(
            stateMachineArn=Config.STATE_MACHINE_ARN,
            input=__import__("json").dumps(payload),
        )
    elif Config.PROCESSOR_FUNCTION_NAME:
        boto3.client("lambda", region_name=Config.REGION).invoke(
            FunctionName=Config.PROCESSOR_FUNCTION_NAME,
            InvocationType="Event",
            Payload=__import__("json").dumps(payload).encode("utf-8"),
        )
    else:
        raise RuntimeError(
            "No processor configured. Set STATE_MACHINE_ARN or PROCESSOR_FUNCTION_NAME."
        )
    return "TRANSCRIBING"


def handler(event: dict, context=None) -> dict:
    method = get_http_method(event)
    if method == "OPTIONS":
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
        force = bool(body.get("force"))
    except ValueError as exc:
        return error(str(exc))

    try:
        status = _start(story_id, force)
        return ok({"storyId": story_id, "status": status}, status_code=202)
    except LookupError:
        return error("Story not found", status_code=404)
    except Exception as exc:
        return error(f"Could not start processing: {exc}", status_code=500)
