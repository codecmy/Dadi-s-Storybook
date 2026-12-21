from __future__ import annotations

import time

from src.common import db
from src.pipeline import finalize_step, illustrate_step, narrate_step, structure_step, transcribe_step


def handler(event: dict, context=None) -> dict:
    """MVP fallback processor - runs steps in one Lambda invocation.

    Step Functions is preferred; this is useful for small demos where Transcribe finishes quickly.
    """
    story_id = event["storyId"]
    try:
        started = transcribe_step.start_handler({"storyId": story_id})
        job_name = started["transcribeJobName"]

        deadline = time.time() + 14 * 60
        status = "IN_PROGRESS"
        while time.time() < deadline:
            checked = transcribe_step.check_handler(
                {
                    "storyId": story_id,
                    "transcribeJobName": job_name,
                    "transcriptKey": started["transcriptKey"],
                    "metadata": started["metadata"],
                }
            )
            status = checked["transcribeStatus"]
            if status == "COMPLETED":
                break
            if status == "FAILED":
                raise RuntimeError(checked.get("transcribeError") or "Transcription failed")
            time.sleep(10)
        else:
            raise TimeoutError("Transcription timed out")

        structured = structure_step.handler(
            {
                "storyId": story_id,
                "transcriptKey": started["transcriptKey"],
                "metadata": started["metadata"],
            }
        )
        illustrate_step.handler(
            {"storyId": story_id, "metadata": structured["metadata"], "pages": structured["pages"]}
        )
        narrate_step.handler(
            {"storyId": story_id, "metadata": structured["metadata"], "pages": structured["pages"]}
        )
        return finalize_step.handler({"storyId": story_id})
    except Exception as exc:
        finalize_step.fail_handler({"storyId": story_id, "error": str(exc), "step": "processor"})
        raise
