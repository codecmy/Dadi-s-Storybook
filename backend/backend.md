# Backend — Kahaani Wala Winter

## Purpose
Serverless backend that accepts a grandmother's audio story, transcribes it, turns it into a structured illustrated storybook, generates narration, and serves story data to the frontend.

## Stack
- **Runtime:** Python 3.12
- **Framework:** AWS Lambda + API Gateway (HTTP API)
- **IaC integration:** deployed via SAM template in `infrastructure/`
- **AWS SDK:** `boto3`
- **Packaging:** each Lambda is a small module; shared code in `backend/src/common/`

## Directory structure
```
backend/
  backend.md
  src/
    common/
      __init__.py
      config.py          # env vars, constants
      models.py          # dataclasses / typed dicts for Story, Page
      db.py              # DynamoDB helpers
      s3.py              # S3 presign/put/get helpers
      response.py        # API response helpers (CORS, JSON)
      prompts.py         # Bedrock prompt templates
      auth.py            # Cognito JWT claims + ownership helpers
    handlers/
      __init__.py
      create_story.py        # POST /stories (authenticated)
      get_upload_url.py      # POST /stories/{storyId}/upload-url (or combined with create)
      start_processing.py    # POST /stories/{storyId}/process (authenticated owner)
      get_story.py           # GET /stories/{storyId} (authenticated owner)
      get_public_story.py    # GET /public/stories/{shareId} (public share link)
      get_status.py          # GET /stories/{storyId}/status
      list_stories.py        # GET /stories (authenticated owner's library)
      me.py                  # GET /me (current Cognito user)
      set_sharing.py         # PATCH /stories/{storyId}/sharing (authenticated owner)
      update_page.py         # PATCH /stories/{storyId}/pages/{pageNum} (authenticated owner)
      regenerate_page.py     # POST /stories/{storyId}/pages/{pageNum}/regenerate (owner)
    pipeline/
      __init__.py
      orchestrator.py        # Step Functions task handler / single-pipeline entry
      transcribe_step.py     # start/check transcription
      structure_step.py      # Bedrock LLM: transcript -> story.json
      illustrate_step.py     # Bedrock image: page prompts -> images
      narrate_step.py        # Polly: narration text -> mp3
      finalize_step.py       # mark READY
  tests/
    unit/
      test_prompts.py
      test_story_schema.py
  requirements.txt
  requirements-dev.txt
```

> **MVP simplification:** If Step Functions feels heavy, implement one `process_story.py` Lambda invoked async by `start_processing`. It runs steps sequentially and updates status in DynamoDB after each step. The plan below supports either; prefer Step Functions if SAM template is used.

## Environment variables
| Var | Example | Notes |
|---|---|---|
| `STORIES_TABLE` | `DadisStorybook-Stories` | DynamoDB table name |
| `ASSETS_BUCKET` | `dadis-storybook-dev-123456789012` | S3 bucket |
| `AWS_REGION_NAME` | `us-east-1` | use `AWS_REGION_NAME` (Lambda already sets `AWS_REGION`) |
| `BEDROCK_TEXT_MODEL_ID` | `anthropic.claude-3-5-sonnet-20241022-v2:0` | configurable |
| `BEDROCK_IMAGE_MODEL_ID` | `amazon.titan-image-generator-v2:0` | configurable |
| `POLLY_VOICE_ID` | `Kajal` | neural voice |
| `POLLY_ENGINE` | `neural` | |
| `FRONTEND_ORIGIN` | `https://main.x.amplifyapp.com` | CORS; use `*` for local dev |
| `PRESIGN_TTL_SECONDS` | `900` | upload/download URL expiry |
| `MAX_PAGES` | `6` | cap for MVP cost/time |
| `COGNITO_USER_POOL_ID` | `us-east-1_abc123` | native AWS auth user pool |
| `COGNITO_APP_CLIENT_ID` | `...` | used for frontend token audience |

> Authentication is enforced by the API Gateway HTTP API JWT authorizer backed by Amazon Cognito. Lambdas also read Cognito JWT claims from `requestContext.authorizers.jwt.claims` and verify story ownership in DynamoDB.

Cognito config additions in `common/config.py`:
```python
COGNITO_USER_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "")
COGNITO_APP_CLIENT_ID = os.environ.get("COGNITO_APP_CLIENT_ID", "")
```

Read config once in `common/config.py`:

```python
import os

class Config:
    STORIES_TABLE = os.environ["STORIES_TABLE"]
    ASSETS_BUCKET = os.environ["ASSETS_BUCKET"]
    REGION = os.environ.get("AWS_REGION_NAME") or os.environ.get("AWS_REGION", "us-east-1")
    BEDROCK_TEXT_MODEL_ID = os.environ.get("BEDROCK_TEXT_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
    BEDROCK_IMAGE_MODEL_ID = os.environ.get("BEDROCK_IMAGE_MODEL_ID", "amazon.titan-image-generator-v2:0")
    POLLY_VOICE_ID = os.environ.get("POLLY_VOICE_ID", "Kajal")
    POLLY_ENGINE = os.environ.get("POLLY_ENGINE", "neural")
    FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "*")
    PRESIGN_TTL = int(os.environ.get("PRESIGN_TTL_SECONDS", "900"))
    MAX_PAGES = int(os.environ.get("MAX_PAGES", "6"))
```

## Data model
### DynamoDB item (Stories table)
```json
{
  "storyId": "uuid",              // private ID used for owner APIs
  "shareId": "uuid",              // public unguessable ID used in share links
  "ownerSub": "cognito-user-sub", // Cognito sub; partitions access
  "ownerEmail": "family@example.com",
  "isShared": true,               // false makes share link return 404
  "status": "CREATED|UPLOADING|TRANSCRIBING|STRUCTURING|ILLUSTRATING|NARRATING|READY|FAILED",
  "createdAt": "2026-...",
  "updatedAt": "2026-...",
  "title": "",
  "grandmotherName": "Dadi",
  "languageHint": "hi-IN",
  "originalAudioKey": "stories/<id>/original/audio.m4a",
  "transcriptKey": "stories/<id>/transcript/transcript.json",
  "storyJsonKey": "stories/<id>/story/story.json",
  "pages": [
    {
      "pageNum": 1,
      "sceneTitle": "...",
      "text": "...",
      "narrationText": "...",
      "imagePrompt": "...",
      "imageKey": "stories/<id>/images/page-01.png",
      "audioKey": "stories/<id>/narration/page-01.mp3"
    }
  ],
  "error": null
}
```

Use DynamoDB `UpdateExpression` for status transitions. Never overwrite the whole item from a worker unless necessary.

### DynamoDB indexes
- `OwnerIndex` — GSI partition key `ownerSub`, sort key `createdAt`; powers "My storybooks" list.
- `ShareIdIndex` — GSI partition key `shareId`; powers public share lookup without exposing `storyId`.

## Auth model (Amazon Cognito — native AWS)
- **User Pool** stores family accounts (email + password, optional MFA). The frontend uses Cognito Hosted UI or Amplify Auth; no custom password storage.
- API Gateway HTTP API JWT authorizer validates the ID token on protected routes and injects claims.
- Backend extracts `sub` from claims and stores it as `ownerSub` on every created story.
- Every mutating/owner route checks `ownerSub == claims.sub`; mismatch returns `403`.
- Public share route `GET /public/stories/{shareId}` is intentionally unauthenticated but can only read stories with `isShared=true`.
- No custom login endpoint exists; Cognito owns sign-up, sign-in, password reset, and token issuance.

### Claim extraction (common/auth.py)
```python
def get_user_sub(event):
    authorizers = event.get("requestContext", {}).get("authorizers", {})
    claims = next((v for v in authorizers.values() if isinstance(v, dict)), {})
    return str(claims.get("sub") or claims.get("cognito:username") or "")

def is_owner(event, story):
    sub = get_user_sub(event)
    return bool(sub and story.get("ownerSub") == sub)
```

## API contract

### Auth and library routes
- `GET /me` — authenticated; returns `{ sub, email, name }` from Cognito claims.
- `GET /stories` — authenticated; returns the current user's storybooks via `OwnerIndex`.
- `PATCH /stories/{storyId}/sharing` — authenticated owner; body `{ "isShared": true|false }`.
- `GET /public/stories/{shareId}` — public; returns a read-only storybook if `isShared=true`.

### `POST /stories`
Creates a story record and returns a presigned S3 PUT URL for the audio upload.

Request:
```json
{
  "grandmotherName": "Dadi",
  "languageHint": "hi-IN",
  "titleHint": "Sardi ki kahaani",
  "audioContentType": "audio/mpeg"
}
```

Response `201`:
```json
{
  "storyId": "<uuid>",
  "uploadUrl": "https://s3...",
  "uploadHeaders": {"Content-Type": "audio/mpeg"},
  "originalAudioKey": "stories/<uuid>/original/audio.mp3",
  "status": "UPLOADING"
}
```

Handler logic:
- Require Cognito claims; reject with `401` when missing.
- Validate `audioContentType` in allowlist: `audio/mpeg,audio/mp4,audio/x-m4a,audio/wav,audio/webm,audio/ogg`.
- Generate `storyId = str(uuid.uuid4())` and separate `shareId = str(uuid.uuid4())`.
- Store `ownerSub` and `ownerEmail` from Cognito claims.
- Derive extension from content type.
- Build S3 key: `stories/{storyId}/original/audio.{ext}`.
- Put item in DynamoDB with status `UPLOADING`.
- Presign `put_object` URL (content-type must match).
- Return response.

### `POST /stories/{storyId}/process`
Starts async processing.

Request (optional):
```json
{ "force": false }
```

Response `202`:
```json
{ "storyId": "...", "status": "TRANSCRIBING" }
```

Handler logic:
- Require Cognito claims and verify `ownerSub` matches; reject `401`/`403` otherwise.
- Load story; confirm it exists and has `originalAudioKey`.
- If status is already in-progress/READY and not `force`, return current status.
- Set status to `TRANSCRIBING`.
- Start processing:
  - **Step Functions option:** `sfn.start_execution(input={"storyId": storyId})`.
  - **Simple option:** invoke `PROCESSOR_FUNCTION_NAME` Lambda with `InvocationType='Event'` payload `{"storyId": storyId}`.
- Return 202.

### `GET /stories/{storyId}/status`
Response `200`:
```json
{
  "storyId": "...",
  "status": "ILLUSTRATING",
  "updatedAt": "...",
  "error": null
}
```

### `GET /stories/{storyId}`
Returns full story for rendering. Generates presigned GET URLs for private S3 assets.

Response `200`:
```json
{
  "storyId": "...",
  "status": "READY",
  "title": "...",
  "grandmotherName": "Dadi",
  "languageHint": "hi-IN",
  "originalAudioUrl": "https://s3-presigned...",
  "pages": [
    {
      "pageNum": 1,
      "sceneTitle": "...",
      "text": "...",
      "narrationText": "...",
      "imageUrl": "https://s3-presigned...",
      "audioUrl": "https://s3-presigned..."
    }
  ],
  "createdAt": "...",
  "updatedAt": "..."
}
```

Handler logic:
- Load story from DynamoDB by `storyId`.
- If not found, 404.
- If caller is the owner, return extra private fields; otherwise require `isShared=true`.
- For each S3 key present, generate presigned `get_object` URL.
- Do not expose raw S3 keys unnecessarily (optional).

### `PATCH /stories/{storyId}/pages/{pageNum}` (optional)
Light text edit. Body: `{ "text": "...", "narrationText": "..." }`. Updates DynamoDB page entry.

### `POST /stories/{storyId}/pages/{pageNum}/regenerate` (optional)
Body: `{ "type": "image" | "narration" | "both" }`. Regenerates assets for one page. Useful for demo polish.

## CORS
All API responses must include:
```python
def cors_headers():
    return {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": Config.FRONTEND_ORIGIN,
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "GET,POST,PATCH,OPTIONS",
    }
```
Handle `OPTIONS` preflight with 200.

## Processing pipeline

### Orchestration
**Recommended:** Step Functions state machine with Lambda task states.

States:
1. `TranscribeStart` -> Lambda calls `start_transcription_job`
2. `TranscribeWait` -> Wait 15 seconds
3. `TranscribeCheck` -> Lambda calls `get_transcription_job`; choice: COMPLETED -> next, IN_PROGRESS -> wait, FAILED -> fail
4. `StructureStory` -> Lambda reads transcript, calls Bedrock, writes story.json
5. `IllustratePages` -> Map state over pages (max concurrency 2) or single Lambda looping pages
6. `NarratePages` -> Map state over pages or single Lambda looping
7. `Finalize` -> mark READY
8. Catch-all -> mark FAILED with error

**MVP simple alternative:** single `process_story` Lambda:
```python
def handler(event, context):
    story_id = event["storyId"]
    try:
        update_status(story_id, "TRANSCRIBING")
        transcript = transcribe_step.run(story_id)
        update_status(story_id, "STRUCTURING")
        story = structure_step.run(story_id, transcript)
        update_status(story_id, "ILLUSTRATING")
        illustrate_step.run(story_id, story)
        update_status(story_id, "NARRATING")
        narrate_step.run(story_id, story)
        finalize_step.run(story_id)
    except Exception as e:
        mark_failed(story_id, str(e))
        raise
```
This is acceptable for a demo if timeout is set high enough (15 min max Lambda; Step Functions preferred for long transcribe waits).

**Important:** Transcribe can take minutes. A single Lambda cannot wait efficiently. So either:
- use Step Functions wait/poll loop (best), OR
- start Transcribe job, then have Transcribe write to S3 and trigger an S3/Lambda continuation, OR
- use two Lambdas: starter + completion handler via EventBridge/CloudWatch (Transcribe supports job completion notifications).

**Recommended simple-real approach:** use Step Functions with Wait+Poll. It is clean and demo-friendly.

## Step details

### 1. Transcribe (`pipeline/transcribe_step.py`)
Input: `storyId`, S3 audio location, language hint.

```python
def start_job(story_id, bucket, audio_key, language_hint):
    client = boto3.client("transcribe", region_name=Config.REGION)
    media_uri = f"s3://{bucket}/{audio_key}"
    job_name = f"dadis-storybook-{story_id}"[:200]  # Transcribe name constraints
    args = {
        "TranscriptionJobName": job_name,
        "Media": {"MediaFileUri": media_uri},
        "OutputBucketName": bucket,
        "OutputKey": f"stories/{story_id}/transcript/transcript.json",
        "Settings": {
            "ShowSpeakerLabels": False,
        },
    }
    if language_hint and language_hint != "auto":
        args["LanguageCode"] = language_hint  # e.g. hi-IN, en-IN
    else:
        args["IdentifyLanguage"] = True
        args["LanguageOptions"] = ["hi-IN", "en-IN"]  # limit for accuracy
    client.start_transcription_job(**args)
    return job_name
```

Check job:
```python
def check_job(job_name):
    client = boto3.client("transcribe", region_name=Config.REGION)
    res = client.get_transcription_job(TranscriptionJobName=job_name)
    job = res["TranscriptionJob"]
    return job["TranscriptionJobStatus"], job
```

When complete, read transcript JSON from S3. The Transcribe output contains `results.transcripts[0].transcript`. Also keep item-level segments if present for pause cleanup heuristics.

**Pause/filler cleanup (lightweight, pre-LLM):**
- Extract raw transcript text.
- Optionally remove obvious filler tokens via a small list (`um`, `uh`, `hmm`, `मतलब`, `अरे` only when clearly filler — be conservative). Better to let LLM handle conservatively.
- Pass raw transcript to LLM as primary source; do not over-process.

### 2. Structure story (`pipeline/structure_step.py`)
Input: raw transcript text, story metadata (grandmotherName, languageHint). Output: story JSON stored in S3 and key fields in DynamoDB.

Use Bedrock Converse API (preferred, model-agnostic):

```python
def structure_story(transcript_text, metadata):
    bedrock = boto3.client("bedrock-runtime", region_name=Config.REGION)
    prompt = build_structure_prompt(transcript_text, metadata)
    response = bedrock.converse(
        modelId=Config.BEDROCK_TEXT_MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 4096, "temperature": 0.4},
    )
    text = response["output"]["message"]["content"][0]["text"]
    return parse_story_json(text)
```

#### Prompt template (`common/prompts.py`)
```python
STRUCTURE_PROMPT = """You are helping preserve a grandmother's spoken story as an illustrated children's/family storybook.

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
- Grandmother name: {grandmother_name}
- Language hint: {language_hint}
- Title hint: {title_hint}

Transcript:
\"\"\"
{transcript}
\"\"\"
"""
```

**Parsing:** extract JSON from model output robustly (strip markdown fences if present). Validate required keys; if invalid, retry once with a "return valid JSON only" nudge.

**Post-processing:**
- Cap pages to `Config.MAX_PAGES`.
- Ensure `pageNum` is sequential.
- Store `story.json` to S3.
- Update DynamoDB: `title`, `storyJsonKey`, `pages` (without URLs).

### 3. Illustrate (`pipeline/illustrate_step.py`)
For each page, call Bedrock image model.

**Titan Image Generator v2 example:**
```python
def generate_image(prompt, seed=None):
    bedrock = boto3.client("bedrock-runtime", region_name=Config.REGION)
    body = {
        "taskType": "TEXT_IMAGE",
        "textToImageParams": {"text": prompt[:512]},
        "imageGenerationConfig": {
            "numberOfImages": 1,
            "height": 1024,
            "width": 1024,
            "cfgScale": 8.0,
        }
    }
    if seed is not None:
        body["imageGenerationConfig"]["seed"] = seed
    res = bedrock.invoke_model(
        modelId=Config.BEDROCK_IMAGE_MODEL_ID,
        body=json.dumps(body),
        accept="application/json",
        contentType="application/json",
    )
    payload = json.loads(res["body"].read())
    b64 = payload["images"][0]
    return base64.b64decode(b64)
```

**Style consistency:**
- Prefix every image prompt with a fixed style string:
  ```
  Warm hand-drawn children's storybook illustration, soft winter palette (cream, amber, muted red, pine green), gentle watercolor texture, expressive Indian grandmother character, cozy nostalgic mood, no text, no watermark.
  Scene:
  ```
- Use a stable `seed` derived from `storyId` (e.g., `int(uuid.UUID(storyId).int % 2147483647)`) for visual coherence across pages (best-effort).
- Keep character description constant (from metadata or generated in structure step).

Store each image as `stories/{storyId}/images/page-{n:02d}.png` in S3 (`ContentType=image/png`).

### 4. Narrate (`pipeline/narrate_step.py`)
Use Polly `synthesize_speech`.

```python
def synthesize(text, language_code):
    polly = boto3.client("polly", region_name=Config.REGION)
    # Pick voice based on language
    voice_id = Config.POLLY_VOICE_ID
    # For Hindi, Kajal (neural) is a good default when available.
    res = polly.synthesize_speech(
        Text=text,
        OutputFormat="mp3",
        VoiceId=voice_id,
        Engine=Config.POLLY_ENGINE,
        LanguageCode=language_code if language_code in ("hi-IN", "en-IN") else None,
    )
    return res["AudioStream"].read()
```

Notes:
- Polly has text length limits per request (see service limits). For MVP, page narration text is short (<= ~1500 chars) so single call is fine.
- If `LanguageCode` causes issues for Hinglish, omit it and rely on `VoiceId`.
- Also generate `full.mp3` by concatenating page narration texts (or synthesizing full text) — optional; per-page is enough for MVP.
- Store as `stories/{storyId}/narration/page-{n:02d}.mp3`.

### 5. Finalize (`pipeline/finalize_step.py`)
- Re-read page keys from S3/DynamoDB updates.
- Set status `READY`, update `updatedAt`, set `title` if empty.
- Optionally write a public-friendly `story.json` manifest.

## Error handling
- Wrap each step in try/except; on failure call `mark_failed(story_id, step, error_message)`.
- Store `error` as a short user-safe message; log full exception to CloudWatch.
- Make steps idempotent:
  - Transcribe: if job already exists/completed, reuse.
  - Structure: overwrite `story.json` is fine.
  - Illustrate/narrate: skip page if key already exists unless `force=true`.
- Set Lambda timeouts appropriately (API lambdas 30s; processor/orchestrator tasks 5 min; Step Functions handles long waits).

## Local/dev testing
- Use `python -m pytest backend/tests/unit` for pure logic (prompt building, JSON parsing, schema validation).
- For manual AWS testing, use a `.env` and run handlers with sample events:
  ```bash
  cd backend
  python -c "from src.handlers.create_story import handler; print(handler({'body':'{"grandmotherName":"Dadi","languageHint":"hi-IN","audioContentType":"audio/mpeg"}'}, None))"
  ```
- Use `moto` only if you want mocked AWS tests; not required for MVP.

## Dependencies (`requirements.txt`)
```
boto3>=1.34.0
```
(Keep minimal; Lambda already has boto3, but pin for local dev.)

`requirements-dev.txt`:
```
pytest>=8.0.0
moto[s3,dynamodb]>=5.0.0
python-dotenv>=1.0.0
```

## Security notes
- S3 bucket private; no public ACLs.
- Presigned URLs expire (default 15 min). Frontend should refetch story when URLs expire.
- Validate `storyId` as UUID before using in S3 keys.
- CORS restricted to frontend origin in prod.
- No secrets in code; all config via env vars / IAM roles.
- Limit audio size (API can check content-length if provided; also enforce S3 bucket policy limit).
- Cognito handles sign-up/sign-in/password reset; never roll a custom auth database.
- Every mutating route validates the JWT claims and checks `ownerSub` against the story before acting.
- `shareId` is random/unguessable and separate from the internal `storyId`.

## Definition of done (backend)
- [ ] `POST /stories` returns storyId + presigned upload URL.
- [ ] Uploading audio to presigned URL succeeds.
- [ ] `POST /stories/{storyId}/process` starts pipeline.
- [ ] Transcribe job completes and transcript stored in S3.
- [ ] Bedrock produces valid `story.json` with 3-6 pages.
- [ ] Images generated and stored per page.
- [ ] Narration MP3 generated and stored per page.
- [ ] `GET /stories/{storyId}` returns READY story with playable URLs.
- [ ] Errors set status FAILED with message.
- [ ] Cognito JWT authorizer rejects unauthenticated calls to protected routes.
- [ ] User A cannot read/modify User B's stories (owner check returns 403).
- [ ] Public share endpoint works with `shareId` and respects `isShared=false`.
- [ ] `GET /stories` lists only the authenticated user's storybooks.
