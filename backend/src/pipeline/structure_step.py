from __future__ import annotations

import json
from typing import Any

import boto3

from src.common import db, prompts, s3
from src.common.config import Config


def _read_transcript(transcript_key: str) -> str:
    data = s3.get_json(transcript_key)
    transcripts = data.get("results", {}).get("transcripts") or []
    if not transcripts:
        raise ValueError("Transcribe output has no transcript")
    return str(transcripts[0].get("transcript") or "").strip()


def _call_bedrock(prompt_text: str) -> str:
    client = boto3.client("bedrock-runtime", region_name=Config.REGION)
    response = client.converse(
        modelId=Config.BEDROCK_TEXT_MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt_text}]}],
        inferenceConfig={"maxTokens": 4096, "temperature": 0.4},
    )
    return str(response["output"]["message"]["content"][0]["text"])


def handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    metadata = event.get("metadata") or {}
    transcript_key = event.get("transcriptKey") or f"stories/{story_id}/transcript/transcript.json"

    db.set_status(story_id, "STRUCTURING", error="")
    transcript = _read_transcript(transcript_key)
    if not transcript:
        raise ValueError("Transcript is empty")

    prompt = prompts.build_structure_prompt(transcript, metadata, Config.MAX_PAGES)
    raw = _call_bedrock(prompt)
    try:
        story_data = prompts.extract_json_object(raw)
        story = prompts.normalize_story(story_data, metadata, Config.MAX_PAGES)
    except Exception:
        # One retry with a strict nudge.
        retry_prompt = prompt + "\n\nIMPORTANT: Return ONLY valid JSON. No markdown, no commentary."
        raw2 = _call_bedrock(retry_prompt)
        story_data = prompts.extract_json_object(raw2)
        story = prompts.normalize_story(story_data, metadata, Config.MAX_PAGES)

    story_json_key = f"stories/{story_id}/story/story.json"
    s3.put_json(story_json_key, story)
    db.update_story(
        story_id,
        {
            "title": story["title"],
            "language": story.get("language"),
            "storyJsonKey": story_json_key,
            "pages": story["pages"],
            "status": "ILLUSTRATING",
        },
    )
    return {
        "storyId": story_id,
        "metadata": metadata,
        "story": story,
        "storyJsonKey": story_json_key,
    }
