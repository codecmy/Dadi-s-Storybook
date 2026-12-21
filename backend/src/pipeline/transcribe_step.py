from __future__ import annotations

import boto3
import json

from src.common import db, s3
from src.common.config import Config
from src.common.models import StoryItem


def _language_args(language_hint: str) -> dict:
    hint = (language_hint or "auto").strip()
    if hint and hint.lower() != "auto":
        return {"LanguageCode": hint}
    return {
        "IdentifyLanguage": True,
        "LanguageOptions": ["hi-IN", "en-IN", "en-US"],
    }


def start_handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    audio_key = story.get("originalAudioKey")
    if not audio_key:
        raise ValueError("Story has no originalAudioKey")

    job_name = f"dadis-storybook-{story_id}"[:200]
    transcript_key = f"stories/{story_id}/transcript/transcript.json"
    args = {
        "TranscriptionJobName": job_name,
        "Media": {"MediaFileUri": f"s3://{Config.ASSETS_BUCKET}/{audio_key}"},
        "OutputBucketName": Config.ASSETS_BUCKET,
        "OutputKey": transcript_key,
        "Settings": {"ShowSpeakerLabels": False},
        **_language_args(str(story.get("languageHint") or "auto")),
    }
    transcribe = boto3.client("transcribe", region_name=Config.REGION)
    try:
        transcribe.start_transcription_job(**args)
    except transcribe.exceptions.ConflictException:
        # Reuse an existing job (idempotency).
        pass

    db.set_status(story_id, "TRANSCRIBING", transcriptKey=transcript_key)
    return {
        "storyId": story_id,
        "transcribeJobName": job_name,
        "transcriptKey": transcript_key,
        "metadata": {
            "grandmotherName": story.get("grandmotherName"),
            "languageHint": story.get("languageHint"),
            "titleHint": story.get("titleHint"),
        },
    }


def check_handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    job_name = event["transcribeJobName"]
    transcribe = boto3.client("transcribe", region_name=Config.REGION)
    res = transcribe.get_transcription_job(TranscriptionJobName=job_name)
    job = res["TranscriptionJob"]
    status = job["TranscriptionJobStatus"]
    out = {
        "storyId": story_id,
        "transcribeJobName": job_name,
        "transcriptKey": event.get("transcriptKey"),
        "metadata": event.get("metadata") or {},
        "transcribeStatus": status,
    }
    if status == "FAILED":
        out["transcribeError"] = str(job.get("FailureReason") or "Transcription failed")
    return out
