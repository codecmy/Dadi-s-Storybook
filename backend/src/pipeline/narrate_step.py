from __future__ import annotations

import boto3

from src.common import db, s3
from src.common.config import Config


def _voice_for_language(language: str) -> str:
    lang = (language or "").strip().lower()
    if lang.startswith("hi"):
        return Config.POLLY_VOICE_ID  # e.g. Kajal
    if lang.startswith("en"):
        return "Raveena" if Config.POLLY_VOICE_ID == "Kajal" else Config.POLLY_VOICE_ID
    return Config.POLLY_VOICE_ID


def _language_code(language: str) -> str | None:
    lang = (language or "").strip()
    if lang in {"hi-IN", "en-IN", "en-US", "en-GB"}:
        return lang
    return None


def synthesize_page(story_id: str, page: dict, language: str) -> str:
    page_num = int(page["pageNum"])
    key = f"stories/{story_id}/narration/page-{page_num:02d}.mp3"
    if s3.object_exists(key) and not page.get("force"):
        return key

    text = (page.get("narrationText") or page.get("text") or "").strip()
    if not text:
        raise ValueError(f"Page {page_num} has no narration text")

    polly = boto3.client("polly", region_name=Config.REGION)
    params = {
        "Text": text[:2800],
        "OutputFormat": "mp3",
        "VoiceId": _voice_for_language(language),
    }
    if Config.POLLY_ENGINE:
        params["Engine"] = Config.POLLY_ENGINE
    lang_code = _language_code(language)
    if lang_code:
        params["LanguageCode"] = lang_code

    try:
        audio = polly.synthesize_speech(**params)["AudioStream"].read()
    except Exception:
        # Some voice/engine/language combinations are unsupported. Retry with a
        # widely available voice and no LanguageCode for Hinglish/auto cases.
        retry_params = {
            "Text": params["Text"],
            "OutputFormat": "mp3",
            "VoiceId": "Aditi",
            "Engine": "standard",
        }
        audio = polly.synthesize_speech(**retry_params)["AudioStream"].read()

    s3.put_bytes(key, audio, "audio/mpeg")
    db.update_page(story_id, page_num, {"audioKey": key})
    return key


def _language_for(story_id: str, metadata: dict | None, story: dict | None) -> str:
    metadata = metadata or {}
    story = story or {}
    return str(
        metadata.get("language")
        or story.get("language")
        or metadata.get("languageHint")
        or story.get("languageHint")
        or "hi-IN"
    )


def handler(event: dict, context=None) -> dict:
    """Narrate one page when invoked by Step Functions Map, or all pages otherwise."""
    story_id = event["storyId"]
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")

    language = _language_for(story_id, event.get("metadata"), story)
    db.set_status(story_id, "NARRATING", error="")
    page = event.get("page")

    # Step Functions Map path: narrate exactly the page passed in the event.
    if isinstance(page, dict) and page:
        page_with_force = dict(page)
        if event.get("force"):
            page_with_force["force"] = True
        key = synthesize_page(story_id, page_with_force, language)
        return {
            "storyId": story_id,
            "pageNum": int(page["pageNum"]),
            "audioKey": key,
            "language": language,
        }

    # Direct/orchestrator path: narrate every page.
    pages = story.get("pages") or []
    keys = []
    for item in pages:
        keys.append(synthesize_page(story_id, item, language))
    return {"storyId": story_id, "pages": pages, "language": language, "audioKeys": keys}
