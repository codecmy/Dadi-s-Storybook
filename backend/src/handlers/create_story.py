from __future__ import annotations

import json
import uuid

from src.common import auth, db, s3
from src.common.config import ALLOWED_AUDIO_CONTENT_TYPES
from src.common.response import error, get_http_method, ok, parse_body


def handler(event: dict, context=None) -> dict:
    method = get_http_method(event)
    if method == "OPTIONS":
        return ok({})

    try:
        owner_sub, owner_email = auth.require_user(event)
    except PermissionError as exc:
        return error(str(exc), status_code=401)

    try:
        body = parse_body(event)
    except ValueError as exc:
        return error(str(exc))

    content_type = str(body.get("audioContentType") or "").strip().lower()
    if content_type not in ALLOWED_AUDIO_CONTENT_TYPES:
        return error(
            "Unsupported audioContentType. Use audio/mpeg, audio/mp4, audio/x-m4a, "
            "audio/wav, audio/webm, or audio/ogg."
        )

    try:
        story_id = db.new_story_id()
        share_id = str(uuid.uuid4())
        name = str(body.get("grandmotherName") or "Dadi").strip()[:120] or "Dadi"
        language_hint = str(body.get("languageHint") or "hi-IN").strip()[:20]
        title_hint = str(body.get("titleHint") or "").strip()[:200]
        ext = ALLOWED_AUDIO_CONTENT_TYPES[content_type]
        audio_key = f"stories/{story_id}/original/audio.{ext}"
        created_at = db.now_iso()

        item = {
            "storyId": story_id,
            "shareId": share_id,
            "ownerSub": owner_sub,
            "ownerEmail": owner_email,
            "isShared": True,
            "status": "UPLOADING",
            "createdAt": created_at,
            "updatedAt": created_at,
            "title": title_hint or f"{name}'s Winter Story",
            "grandmotherName": name,
            "languageHint": language_hint,
            "titleHint": title_hint,
            "originalAudioKey": audio_key,
            "pages": [],
            "error": "",
        }
        db.create_story_item(item)
        upload_url = s3.presign_put_url(audio_key, content_type)
        return ok(
            {
                "storyId": story_id,
                "shareId": share_id,
                "uploadUrl": upload_url,
                "uploadHeaders": {"Content-Type": content_type},
                "originalAudioKey": audio_key,
                "status": "UPLOADING",
            },
            status_code=201,
        )
    except Exception as exc:
        return error(f"Could not create story: {exc}", status_code=500)
