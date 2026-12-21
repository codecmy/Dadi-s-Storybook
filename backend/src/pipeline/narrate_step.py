from __future__ import annotations

import boto3

from src.common import db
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
    from src.common import s3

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
        # Neural/LanguageCode combination can be unsupported for some voices; retry minimal.
        params.pop("LanguageCode", None)
        params["Engine"] = "standard"
        audio = polly.synthesize_speech(**params)["AudioStream"].read()

    s3.put_bytes(key, audio, "audio/mpeg")
    db.update_page(story_id, page_num, {"audioKey": key})
    return key


def handler(event: dict, context=None) -> dict:
    story_id = event["storyId"]
    story = db.get_story(story_id)
    if not story:
        raise LookupError("Story not found")
    language = str(event.get("metadata", {}).get("language") or story.get("language") or story.get("languageHint") or "hi-IN")
    pages = story.get("pages") or []
    for page in pages:
        synthesize_page(story_id, page, language)
    db.set_status(story_id, "NARRATING", error="")
    return {"storyId": story_id, "pages": pages, "language": language}
