from __future__ import annotations

import base64
import hashlib
import json

import boto3

from src.common import db, prompts, s3
from src.common.config import Config


def _seed(story_id: str, page_num: int) -> int:
    raw = f"{story_id}:{page_num}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(raw).digest()[:4], "big") % 2_147_483_646


def _invoke_titan(prompt: str, seed: int) -> bytes:
    client = boto3.client("bedrock-runtime", region_name=Config.REGION)
    body = {
        "taskType": "TEXT_IMAGE",
        "textToImageParams": {"text": prompt},
        "imageGenerationConfig": {
            "numberOfImages": 1,
            "height": 1024,
            "width": 1024,
            "cfgScale": 8.0,
            "seed": seed,
        },
    }
    res = client.invoke_model(
        modelId=Config.BEDROCK_IMAGE_MODEL_ID,
        body=json.dumps(body),
        accept="application/json",
        contentType="application/json",
    )
    payload = json.loads(res["body"].read())
    images = payload.get("images") or []
    if not images:
        raise ValueError("Image model returned no images")
    return base64.b64decode(images[0])


def generate_page_image(story_id: str, page: dict, metadata: dict | None = None) -> str:
    metadata = metadata or {}
    page_num = int(page["pageNum"])
    key = f"stories/{story_id}/images/page-{page_num:02d}.png"
    if s3.object_exists(key) and not page.get("force"):
        return key
    prompt = prompts.build_image_prompt(page, metadata)
    image_bytes = _invoke_titan(prompt, _seed(story_id, page_num))
    s3.put_bytes(key, image_bytes, "image/png")
    db.update_page(story_id, page_num, {"imageKey": key, "imagePrompt": prompt})
    return key


def _metadata_for(story_id: str, metadata: dict | None) -> dict:
    if metadata:
        return metadata
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    return {
        "grandmotherName": story.get("grandmotherName"),
        "languageHint": story.get("languageHint"),
        "language": story.get("language"),
    }


def handler(event: dict, context=None) -> dict:
    """Generate one page when invoked by Step Functions Map, or all pages otherwise."""
    story_id = event["storyId"]
    metadata = _metadata_for(story_id, event.get("metadata"))
    page = event.get("page")

    # Step Functions Map path: generate exactly the page passed in the event.
    if isinstance(page, dict) and page:
        page_with_force = dict(page)
        if event.get("force"):
            page_with_force["force"] = True
        key = generate_page_image(story_id, page_with_force, metadata)
        return {
            "storyId": story_id,
            "pageNum": int(page["pageNum"]),
            "imageKey": key,
            "metadata": metadata,
        }

    # Direct/orchestrator path: generate every page.
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    pages = story.get("pages") or []
    keys = []
    for item in pages:
        keys.append(generate_page_image(story_id, item, metadata))
    db.set_status(story_id, "NARRATING", error="")
    return {"storyId": story_id, "metadata": metadata, "pages": pages, "imageKeys": keys}
