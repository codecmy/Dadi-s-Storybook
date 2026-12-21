# Kahaani Wala Winter — Dadi's Storybook (Plan)

## 1. Product summary
**One-liner:** Turn a grandmother's winter story recording into a shareable illustrated storybook that preserves her words, humor, and warmth.

**Core demo (must work):**
1. Play ~20 seconds of the original recording.
2. Show the finished storybook page with cleaned text, illustrations, and narration audio.

## 2. Goals / non-goals
### Goals (MVP)
- Upload or record a story audio (Hindi/English/Hinglish).
- Transcribe speech to text with timestamps.
- Clean transcript (remove long pauses/fillers) **without changing meaning, voice, or humor**.
- Convert transcript into a structured storybook (title, pages/scenes, image prompts, narration text).
- Generate 1 illustration per page in a consistent "warm winter / hand-drawn" style.
- Generate narration audio in a warm voice.
- Store original audio, transcript, story JSON, images, and narration in S3.
- Present a shareable storybook link (Amplify-hosted frontend) that plays narration and shows pages.
- Preserve the original recording alongside the finished book.

### Non-goals (MVP)
- User accounts / multi-tenant auth (optional later; MVP can use unguessable share IDs).
- Real-time collaborative editing.
- Perfect diarization for multiple speakers (assume mostly Dadi speaking).
- Mobile native apps.

## 3. User flow
1. **Create story**: User opens web app → clicks “New Story”.
2. **Add audio**: Upload audio file (or record in browser) + enter optional context (grandmother name, language hint, story theme).
3. **Processing**:
   - Audio uploaded to S3.
   - Transcribe job runs.
   - Bedrock structures/cleans into story JSON.
   - Bedrock image model generates illustrations per page.
   - Polly generates narration (per page or full story).
4. **Review**: User sees draft storybook, can tweak page text/captions (light edit) and regenerate a specific image/narration.
5. **Share**: User copies a share link; family can view/play without editing.

## 4. Architecture (MVP)
**Frontend:** React (Vite) SPA hosted on AWS Amplify Hosting.  
**API:** Amazon API Gateway (HTTP API) + AWS Lambda (Python).  
**Async processing:** S3 upload triggers / API-triggered Step Functions state machine (preferred) or a single “processor” Lambda for MVP. Step Functions recommended for visibility and retries.  
**AI/services:**
- Amazon Transcribe — speech-to-text (with timestamps, language identification or specified language).
- Amazon Bedrock — LLM for transcript cleanup + story structuring; image model for illustrations.
- Amazon Polly — narration.
**Storage:**
- S3 — audio, transcripts, images, narration, story JSON.
- DynamoDB — story metadata/status/page pointers (small, queryable).
**Sharing:** Public read via CloudFront/S3 signed-or-public story assets? For MVP, store assets in private S3 and serve via API presigned URLs; share page uses story ID (unguessable UUID).

```
[Browser/Amplify SPA]
   |  POST /stories (metadata)
   |  POST /stories/{id}/upload-url
   v
[API Gateway] -> [Lambda API] -> [DynamoDB: Stories]
   |                                |
   |                         [S3: original audio]
   |                                |
   |                         (start job)
   v                                v
[Lambda/Step Functions Orchestrator]
   |-> Transcribe -> transcript JSON in S3
   |-> Bedrock (LLM) -> story.json in S3 + DynamoDB update
   |-> Bedrock (Image) per page -> images in S3
   |-> Polly per page/full -> audio in S3
   v
[DynamoDB status = READY]
   |
[Browser GET /stories/{id}] -> renders book + presigned URLs
```

## 5. Data model (DynamoDB)
**Table: `Stories` (PK: `storyId`)**
- `storyId` (S, UUID)
- `status` (S): `CREATED | UPLOADING | TRANSCRIBING | STRUCTURING | ILLUSTRATING | NARRATING | READY | FAILED`
- `createdAt`, `updatedAt` (ISO strings)
- `title` (S)
- `grandmotherName` (S, optional)
- `languageHint` (S, e.g. `hi-IN`, `en-IN`, `auto`)
- `originalAudioKey` (S)
- `transcriptKey` (S)
- `storyJsonKey` (S)
- `coverImageKey` (S)
- `pages` (L of maps): `{ pageNum, text, imageKey, audioKey, imagePrompt }`
- `error` (S, optional)
- `shareId` (S, same as storyId for MVP; separate if needed)

**S3 layout (bucket: `dadis-storybook-<env>-<account>`):**
- `stories/{storyId}/original/audio.<ext>`
- `stories/{storyId}/transcript/transcript.json`
- `stories/{storyId}/story/story.json`
- `stories/{storyId}/images/page-01.png` ...
- `stories/{storyId}/narration/page-01.mp3` (or `full.mp3`)
- `stories/{storyId}/narration/full.mp3`

## 6. API surface (MVP)
- `POST /stories` — create story record; returns `storyId` + upload URL.
- `POST /stories/{storyId}/process` — start processing (after upload complete).
- `GET /stories/{storyId}` — fetch story metadata + presigned URLs for assets.
- `GET /stories/{storyId}/status` — lightweight status for polling.
- `PATCH /stories/{storyId}/pages/{pageNum}` — optional light edit (text) and mark for regen.
- `POST /stories/{storyId}/pages/{pageNum}/regenerate` — regen image or narration.

All responses JSON. CORS enabled for Amplify domain.

## 7. Story JSON schema (Bedrock output)
```json
{
  "title": "Sardi Wali Gajar ka Halwa",
  "language": "hi-IN",
  "tone": "warm, nostalgic, humorous",
  "summary": "1-2 sentence summary",
  "pages": [
    {
      "pageNum": 1,
      "sceneTitle": "Gaon ki Sardi",
      "text": "Cleaned story text in Dadi's voice...",
      "narrationText": "Same or slightly smoothed for TTS...",
      "imagePrompt": "Warm hand-drawn illustration of ...",
      "winterMotifs": ["fog", "quilts", "angithi"]
    }
  ],
  "originalQuotes": ["short memorable lines preserved verbatim"],
  "safetyFlags": []
}
```
**Rule:** LLM must preserve meaning and memorable phrases; it may remove fillers/false starts and fix punctuation but must not sanitize away personality.

## 8. Implementation milestones
### M0 — Repo & foundations
- Confirm repo structure (`frontend/`, `backend/`, `infrastructure/`).
- Pick stack versions: Node 20 + Vite + React + TS; Python 3.12 for Lambdas; AWS SAM or CDK (recommend **AWS SAM** for simple serverless MVP).
- Create `.env.example` files and local run instructions.

### M1 — Infrastructure (deployable skeleton)
- SAM/CDK template: S3 bucket, DynamoDB table, API Gateway, Lambdas, IAM roles.
- Permissions for Transcribe, Bedrock (model IDs), Polly, S3, DynamoDB.
- Amplify hosting config for frontend (manual connect or amplify.yml).
- Output API URL for frontend config.

### M2 — Backend API + processing pipeline
- Implement `create_story`, `get_upload_url`, `start_processing`, `get_story`, `get_status`.
- Implement orchestrator:
  1. Start Transcribe job (from S3 audio) → wait/poll or event callback.
  2. Read transcript; call Bedrock LLM to produce `story.json`.
  3. For each page: call Bedrock image model; store PNG to S3.
  4. For each page: call Polly; store MP3 to S3.
  5. Update DynamoDB to `READY`.
- Add idempotency (safe retries) and error handling/status updates.

### M3 — Frontend
- Pages: Home (create), Processing status, Storybook viewer, Share view.
- Audio upload/record (MediaRecorder) + progress.
- Storybook UI: cover + page carousel, “Play original” snippet, page narration player, illustrations.
- Poll status endpoint until READY.

### M4 — Polish & demo
- Seed a demo story (pre-generated) so demo works offline-ish if AWS fails.
- Add “Play 20s original recording” button on viewer.
- Visual theme: warm winter palette, large readable type.
- README with deploy/run/demo script.

## 9. Recommended tech choices (concrete)
- **Frontend:** React + Vite + TypeScript, Tailwind CSS, React Router.
- **Backend:** Python 3.12 Lambdas, `boto3`.
- **IaC:** AWS SAM (`template.yaml`) — simplest for Lambda/API/DynamoDB/S3.
- **Orchestration:** Step Functions Standard (handles waits/retries). MVP fallback: single Lambda with async invocation + self-polling (less ideal but simpler).
- **Bedrock LLM:** `anthropic.claude-3-5-sonnet` (or available Claude/Nova in region) — configurable via env.
- **Bedrock image:** `amazon.titan-image-generator-v2:0` (configurable).
- **Polly voice:** `Kajal` (Neural, en-IN / hi-IN support as available) or `Aditi`; configurable. Pick voice that best matches language.
- **Region:** `us-east-1` (broad Bedrock model availability) — confirm model access.

## 10. Environment variables
Backend:
- `STORIES_TABLE`
- `ASSETS_BUCKET`
- `REGION`
- `BEDROCK_TEXT_MODEL_ID`
- `BEDROCK_IMAGE_MODEL_ID`
- `POLLY_VOICE_ID`
- `POLLY_ENGINE=neural`
- `FRONTEND_ORIGIN` (CORS)

Frontend:
- `VITE_API_BASE_URL`
- `VITE_DEMO_STORY_ID` (optional)

## 11. Acceptance criteria
- [ ] User can upload a recorded audio story.
- [ ] System produces a transcript and a structured story JSON.
- [ ] Story text retains key original phrases/humor (manual spot check).
- [ ] At least 3-6 illustrated pages generated with consistent style.
- [ ] Narration audio plays per page or for full story.
- [ ] Original recording is playable from the storybook page.
- [ ] Shareable URL opens the storybook.
- [ ] Demo script: play 20s original -> show finished page.

## 12. Demo script (2 minutes)
1. "This is Dadi's original story" — play 20 seconds of the raw recording.
2. "We upload it to Kahaani Wala Winter." (show upload screen / already processed).
3. Open finished storybook: title, illustrated pages, Dadi's preserved lines.
4. Click narration — warm voice reads the page.
5. Show share link: "the family can keep this forever."

## 13. Risks & mitigations
- **Bedrock model access not enabled:** document model access steps in infra.md; make model IDs env-configurable.
- **Transcribe latency:** show processing status; use demo pre-seeded story as backup.
- **Image inconsistency:** use a fixed style prefix + same seed strategy / character description in every prompt.
- **Hindi/Hinglish TTS quality:** choose Polly voice per language; allow storing narration as original-audio-only fallback.
- **Large audio:** limit to 10 minutes / 50 MB in MVP; validate on upload.

## 14. Agent handoff order
1. Read `plan.md` (this file).
2. Implement `infrastructure/` per `infrastructure/infra.md` and deploy skeleton.
3. Implement `backend/` per `backend/backend.md`.
4. Implement `frontend/` per `frontend/frontend.md`.
5. Run end-to-end test with a sample audio and fix integration issues.
6. Prepare demo seed story.
