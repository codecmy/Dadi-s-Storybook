from __future__ import annotations

import base64
import json
import uuid

import boto3

from src.common import db, prompts, s3
from src.common.config import Config


def _seed(story_id: str, page_num: int) -> int:
    raw = f"{story_id}:{page_num}".encode("utf-8")
    return int.from_bytes(__import__("hashlib").sha256(raw).digest()[:4], "big") % 2_147_483_646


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
    key = f"stories/{story_id}/images/page-{int(page['pageNum']):02d}.png"
    if s3.object_exists(key) and not page.get("force"):
        return key
    prompt = prompts.build_image_prompt(page, metadata)
    image_bytes = _invoke_titan(prompt, _seed(story_id, int(page["pageNum"])))
    s3.put_bytes(key, image_bytes, "image/png")
    db.update_page(story_id, int(page["pageNum"]), {"imageKey": key, "imagePrompt": prompt})
    return key


def handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    metadata = event.get("metadata") or {
        "grandmotherName": story.get("grandmotherName"),
        "languageHint": story.get("languageHint"),
    }
    pages = story.get("pages") or []
    for page in pages:
        generate_page_image(story_id, page, metadata)
    db.set_status(story_id, "NARRATING", error="")
    return {"storyId": story_id, "metadata": metadata, "pages": pages}
