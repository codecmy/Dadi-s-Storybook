import os


class Config:
    STORIES_TABLE = os.environ["STORIES_TABLE"]
    ASSETS_BUCKET = os.environ["ASSETS_BUCKET"]
    REGION = os.environ.get("AWS_REGION_NAME") or os.environ.get("AWS_REGION", "us-east-1")
    BEDROCK_TEXT_MODEL_ID = os.environ.get(
        "BEDROCK_TEXT_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"
    )
    BEDROCK_IMAGE_MODEL_ID = os.environ.get(
        "BEDROCK_IMAGE_MODEL_ID", "amazon.titan-image-generator-v2:0"
    )
    POLLY_VOICE_ID = os.environ.get("POLLY_VOICE_ID", "Kajal")
    POLLY_ENGINE = os.environ.get("POLLY_ENGINE", "neural")
    FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "*")
    PRESIGN_TTL = int(os.environ.get("PRESIGN_TTL_SECONDS", "900"))
    MAX_PAGES = int(os.environ.get("MAX_PAGES", "6"))
    STATE_MACHINE_ARN = os.environ.get("STATE_MACHINE_ARN", "")
    PROCESSOR_FUNCTION_NAME = os.environ.get("PROCESSOR_FUNCTION_NAME", "")
    REGENERATE_FUNCTION_NAME = os.environ.get("REGENERATE_FUNCTION_NAME", "")


ALLOWED_AUDIO_CONTENT_TYPES = {
    "audio/mpeg": "mp3",
    "audio/mp4": "mp4",
    "audio/x-m4a": "m4a",
    "audio/m4a": "m4a",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/webm": "webm",
    "audio/ogg": "ogg",
}
