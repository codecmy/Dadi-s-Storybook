from __future__ import annotations

import json
import re
from typing import Any

STYLE_PREFIX = (
    "Warm hand-drawn children's storybook illustration, soft winter palette "
    "(cream, amber, muted red, pine green), gentle watercolor texture, expressive Indian grandmother character, "
    "cozy nostalgic mood, no text, no watermark. Scene: "
)


def _character_desc(metadata: dict[str, Any]) -> str:
    name = (metadata.get("grandmotherName") or "Dadi").strip() or "Dadi"
    return (
        f"{name}, an elderly Indian grandmother with a kind expressive face, warm shawl/sweater, "
        "winter home setting, consistent character appearance across pages"
    )


def build_structure_prompt(transcript_text: str, metadata: dict[str, Any], max_pages: int = 6) -> str:
    name = (metadata.get("grandmotherName") or "Dadi").strip() or "Dadi"
    language_hint = (metadata.get("languageHint") or "auto").strip() or "auto"
    title_hint = (metadata.get("titleHint") or "").strip()
    character_desc = _character_desc(metadata)
    return f"""You are helping preserve a grandmother's spoken story as an illustrated children's/family storybook.

Your job: turn the transcript into a structured storybook JSON.
Rules (very important):
- Preserve the grandmother's meaning, humor, personality, and memorable phrases.
- Do NOT sanitize her voice or make it generic.
- Remove only obvious filler words, false starts, and long pauses.
- Keep the language natural. If the transcript is Hinglish, keep Hinglish.
- Do not invent events that are not in the transcript. You may smooth transitions lightly.
- Create 3 to {max_pages} pages. Each page should be one scene/moment.
- For each page, write an imagePrompt for a warm, hand-drawn winter illustration. Keep character description consistent across pages: "{character_desc}".
- narrationText should be close to the page text but easy to read aloud.

Return ONLY valid JSON matching this schema:
{{
  "title": "string",
  "language": "hi-IN|en-IN|hinglish",
  "tone": "string",
  "summary": "string",
  "pages": [
    {{
      "pageNum": 1,
      "sceneTitle": "string",
      "text": "string",
      "narrationText": "string",
      "imagePrompt": "string",
      "winterMotifs": ["string"]
    }}
  ],
  "originalQuotes": ["string"]
}}

Story metadata:
- Grandmother name: {name}
- Language hint: {language_hint}
- Title hint: {title_hint}

Transcript:
\"\"\"
{transcript_text.strip()}
\"\"\"
"""


def extract_json_object(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    # Strip markdown fences if present
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    if not text.startswith("{"):
        match = re.search(r"(\{.*\})", text, flags=re.DOTALL)
        if match:
            text = match.group(1)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Model output JSON must be an object")
    return data


def normalize_story(data: dict[str, Any], metadata: dict[str, Any], max_pages: int = 6) -> dict[str, Any]:
    pages_in = data.get("pages")
    if not isinstance(pages_in, list) or not pages_in:
        raise ValueError("Story JSON must include a non-empty pages array")

    pages: list[dict[str, Any]] = []
    for i, raw in enumerate(pages_in[:max_pages], start=1):
        if not isinstance(raw, dict):
            continue
        text = str(raw.get("text") or "").strip()
        if not text:
            continue
        narration = str(raw.get("narrationText") or text).strip()
        image_prompt = str(raw.get("imagePrompt") or "").strip()
        if not image_prompt:
            image_prompt = f"{_character_desc(metadata)} in a winter scene: {text[:180]}"
        pages.append(
            {
                "pageNum": i,
                "sceneTitle": str(raw.get("sceneTitle") or f"Scene {i}").strip(),
                "text": text,
                "narrationText": narration,
                "imagePrompt": image_prompt,
                "winterMotifs": [str(m) for m in (raw.get("winterMotifs") or []) if str(m).strip()][:6],
            }
        )

    if len(pages) < 1:
        raise ValueError("No valid pages produced")

    title = str(data.get("title") or metadata.get("titleHint") or "Dadi's Winter Story").strip()
    language = str(data.get("language") or metadata.get("languageHint") or "hi-IN").strip()
    return {
        "title": title,
        "language": language,
        "tone": str(data.get("tone") or "warm, nostalgic, humorous").strip(),
        "summary": str(data.get("summary") or "").strip(),
        "pages": pages,
        "originalQuotes": [str(q).strip() for q in (data.get("originalQuotes") or []) if str(q).strip()][:10],
        "safetyFlags": [str(f).strip() for f in (data.get("safetyFlags") or []) if str(f).strip()],
    }


def build_image_prompt(page: dict[str, Any], metadata: dict[str, Any]) -> str:
    character_desc = _character_desc(metadata)
    scene = str(page.get("imagePrompt") or page.get("text") or "A cozy winter family moment").strip()
    return f"{STYLE_PREFIX}{character_desc}. {scene}"[:1000]
