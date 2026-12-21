# Infrastructure — Kahaani Wala Winter

## Purpose
Provision the complete AWS resources for Dadi's Storybook: Amazon Cognito auth, storage, API, async processing, AI services access, and frontend hosting. All identity/auth is native AWS (Cognito); no custom auth database.

## Recommended approach
Use **AWS SAM** (Serverless Application Model) for the backend stack. It is simple for Lambda + API Gateway + DynamoDB + S3 + Step Functions and deploys with one command.

Alternative: CDK. Either is fine, but SAM templates are concrete and fast for this scope.

## Target region
**`us-east-1`** (recommended for Bedrock model availability). Make region configurable.

## Resources

### 1. S3 bucket — assets
Name: `dadis-storybook-${Stage}-${AWS::AccountId}`

Purpose:
- original audio uploads
- Transcribe transcript output
- story.json
- generated images
- generated narration audio

Configuration:
- Block all public access = ON.
- Default encryption = SSE-S3 (or SSE-KMS for stricter posture; SSE-S3 is fine for MVP).
- CORS rule for browser presigned PUT uploads:
  ```xml/json
  AllowedMethods: [PUT, GET, HEAD]
  AllowedOrigins: [FRONTEND_ORIGIN, http://localhost:5173]  (use parameter)
  AllowedHeaders: [*]
  ExposedHeaders: [ETag]
  MaxAge: 3000
  ```
- Lifecycle rule (optional): expire incomplete multipart uploads after 7 days; optionally transition old stories to IA later (not needed for demo).
- Bucket policy: no public access. Lambda/Transcribe access via IAM roles.

### 2. DynamoDB table — Stories
Name: `dadis-storybook-stories-${Stage}`

Schema:
- Partition key: `storyId` (String)
- No sort key needed for MVP.
- Billing mode: `PAY_PER_REQUEST` (on-demand, perfect for low/demo traffic).
- Point-in-time recovery: optional (off for demo).
- TTL attribute: optional `ttl` (not required).

GSIs (required for auth-aware app):
- `OwnerIndex`: partition key `ownerSub` (S), sort key `createdAt` (S). Powers `GET /stories` (user library).
- `ShareIdIndex`: partition key `shareId` (S). Powers `GET /public/stories/{shareId}` without exposing `storyId`.

Required attributes in definitions: `storyId`, `ownerSub`, `createdAt`, `shareId`.

### 3. Amazon Cognito User Pool — native auth
Name: `dadis-storybook-users-${Stage}`

Configuration:
- Sign-in: email.
- Password policy: min 8 chars, require upper/lower/digit/symbol.
- MFA: optional (recommended: `OPTIONAL` for demo; enforce in prod).
- User Pool Client: `dadis-storybook-app-${Stage}`; generate client secret = false (public SPA client).
- Explicit auth flows: `ALLOW_USER_SRP_AUTH`, `ALLOW_REFRESH_TOKEN_AUTH`.
- OAuth: authorization code grant with PKCE (if using Hosted UI); scopes `openid`, `email`, `profile`.
- Callback/logout URLs: `FrontendOrigin/callback`, `FrontendOrigin/`; add `http://localhost:5173/callback` for local dev.
- Store no passwords in DynamoDB; `ownerSub` in story items links ownership to Cognito `sub`.

Outputs needed by frontend/backend:
- `UserPoolId`, `AppClientId`, `IssuerUrl` (`https://cognito-idp.{region}.amazonaws.com/{UserPoolId}`).

### 4. API Gateway (HTTP API)
- Name: `dadis-storybook-api-${Stage}`
- CORS:
  - AllowOrigins: `${FrontendOrigin}` (param) and `http://localhost:5173`
  - AllowMethods: GET, POST, PATCH, OPTIONS
  - AllowHeaders: content-type
- JWT authorizer: `CognitoJwtAuthorizer` using `IssuerUrl` and `AppClientId`, JWT scope `openid`.
- Protected routes (JWT authorizer required):
  - `GET /me` -> `MeFunction`
  - `GET /stories` -> `ListStoriesFunction`
  - `POST /stories` -> `CreateStoryFunction`
  - `POST /stories/{storyId}/process` -> `StartProcessingFunction`
  - `GET /stories/{storyId}` -> `GetStoryFunction`
  - `PATCH /stories/{storyId}/sharing` -> `SetSharingFunction`
  - `PATCH /stories/{storyId}/pages/{pageNum}` -> `UpdatePageFunction`
  - `POST /stories/{storyId}/pages/{pageNum}/regenerate` -> `RegeneratePageFunction`
- Public routes (no authorizer):
  - `GET /public/stories/{shareId}` -> `GetPublicStoryFunction`
  - `GET /stories/{storyId}/status` -> `GetStatusFunction` (low-risk status only; can also be protected if desired)

Use HTTP API (not REST API) for simplicity/lower cost.

### 4. Lambda functions

#### API Lambdas
| Function | Handler | Timeout | Memory | Purpose |
|---|---|---:|---:|---|
| `MeFunction` | `src/handlers/me.handler` | 15s | 128 | Return current Cognito user profile |
| `ListStoriesFunction` | `src/handlers/list_stories.handler` | 15s | 256 | List owner's stories via GSI |
| `GetPublicStoryFunction` | `src/handlers/get_public_story.handler` | 30s | 256 | Public read-only share view by shareId |
| `SetSharingFunction` | `src/handlers/set_sharing.handler` | 30s | 256 | Toggle story share link on/off |
| `CreateStoryFunction` | `src/handlers/create_story.handler` | 30s | 256 | Create DynamoDB record, presign upload URL |
| `StartProcessingFunction` | `src/handlers/start_processing.handler` | 30s | 256 | Validate and start Step Functions execution |
| `GetStoryFunction` | `src/handlers/get_story.handler` | 30s | 256 | Load story, presign asset URLs |
| `GetStatusFunction` | `src/handlers/get_status.handler` | 15s | 128 | Return status |
| `UpdatePageFunction` | `src/handlers/update_page.handler` | 30s | 256 | Optional edit |
| `RegeneratePageFunction` | `src/handlers/regenerate_page.handler` | 300s | 512 | Optional regen |

#### Pipeline Lambdas
| Function | Handler | Timeout | Memory | Purpose |
|---|---|---:|---:|---|
| `TranscribeStartFunction` | `src/pipeline/transcribe_step.start_handler` | 60s | 256 | Start Transcribe job |
| `TranscribeCheckFunction` | `src/pipeline/transcribe_step.check_handler` | 30s | 256 | Check Transcribe job status |
| `StructureStoryFunction` | `src/pipeline/structure_step.handler` | 120s | 512 | Bedrock LLM -> story.json |
| `IllustratePageFunction` | `src/pipeline/illustrate_step.handler` | 120s | 512 | Bedrock image -> PNG to S3 |
| `NarratePageFunction` | `src/pipeline/narrate_step.handler` | 120s | 256 | Polly -> MP3 to S3 |
| `FinalizeFunction` | `src/pipeline/finalize_step.handler` | 30s | 256 | Mark READY |
| `FailFunction` | `src/pipeline/finalize_step.fail_handler` | 30s | 256 | Mark FAILED |

Shared environment variables for all functions:
```yaml
Environment:
  Variables:
    STORIES_TABLE: !Ref StoriesTable
    ASSETS_BUCKET: !Ref AssetsBucket
    BEDROCK_TEXT_MODEL_ID: !Ref BedrockTextModelId
    BEDROCK_IMAGE_MODEL_ID: !Ref BedrockImageModelId
    POLLY_VOICE_ID: !Ref PollyVoiceId
    POLLY_ENGINE: neural
    FRONTEND_ORIGIN: !Ref FrontendOrigin
    MAX_PAGES: "6"
    COGNITO_USER_POOL_ID: !Ref UserPool
    COGNITO_APP_CLIENT_ID: !Ref UserPoolClient
```

### 5. Step Functions state machine
Name: `dadis-storybook-pipeline-${Stage}`

Use Standard workflow (supports waits and long runs).

Definition (conceptual):
```json
{
  "StartAt": "MarkTranscribing",
  "States": {
    "MarkTranscribing": { "Type": "Task", "Resource": "<TranscribeStartFn>", "Next": "WaitForTranscribe" },
    "WaitForTranscribe": { "Type": "Wait", "Seconds": 15, "Next": "CheckTranscribe" },
    "CheckTranscribe": { "Type": "Task", "Resource": "<TranscribeCheckFn>", "Next": "TranscribeDone?" },
    "TranscribeDone?": {
      "Type": "Choice",
      "Choices": [
        {"Variable": "$.transcribeStatus", "StringEquals": "COMPLETED", "Next": "StructureStory"},
        {"Variable": "$.transcribeStatus", "StringEquals": "FAILED", "Next": "FailPipeline"}
      ],
      "Default": "WaitForTranscribe"
    },
    "StructureStory": { "Type": "Task", "Resource": "<StructureFn>", "Next": "IllustratePages" },
    "IllustratePages": {
      "Type": "Map",
      "ItemsPath": "$.pages",
      "MaxConcurrency": 2,
      "Parameters": {"storyId.$": "$.storyId", "page.$": "$$.Map.Item.Value"},
      "Iterator": { "StartAt": "IllustratePage", "States": { "IllustratePage": { "Type": "Task", "Resource": "<IllustrateFn>", "End": true } } },
      "ResultPath": "$.illustrationResults",
      "Next": "NarratePages"
    },
    "NarratePages": {
      "Type": "Map",
      "ItemsPath": "$.pages",
      "MaxConcurrency": 2,
      "Parameters": {"storyId.$": "$.storyId", "page.$": "$$.Map.Item.Value"},
      "Iterator": { "StartAt": "NarratePage", "States": { "NarratePage": { "Type": "Task", "Resource": "<NarrateFn>", "End": true } } },
      "ResultPath": "$.narrationResults",
      "Next": "Finalize"
    },
    "Finalize": { "Type": "Task", "Resource": "<FinalizeFn>", "End": true },
    "FailPipeline": { "Type": "Task", "Resource": "<FailFn>", "End": true }
  }
}
```

Add `Catch` on task states to route to `FailPipeline` with error info:
```json
"Catch": [{"ErrorEquals": ["States.ALL"], "ResultPath": "$.errorInfo", "Next": "FailPipeline"}]
```

The `StartProcessingFunction` passes `{"storyId": "<id>"}` as execution input. Each task reads/writes DynamoDB/S3 as needed and returns the enriched payload.

### 6. IAM permissions

#### API Lambdas (common)
- `dynamodb:GetItem`, `PutItem`, `UpdateItem`, `Query` on Stories table and indexes.
- `s3:PutObject` (for presign context not needed, but presign uses caller creds) — presign URL generation needs `s3:PutObject` permission for the key.
- `s3:GetObject` on bucket for presigned GET generation.
- `states:StartExecution` on state machine (StartProcessing only).

#### Transcribe Lambdas
- `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`
- `s3:GetObject` on assets bucket (Transcribe reads audio)
- `s3:PutObject` on assets bucket (Transcribe writes transcript)
- `dynamodb:UpdateItem`, `GetItem`

#### Structure Lambda
- `bedrock:InvokeModel` on the configured text model (and/or `bedrock:Converse`).
- `s3:GetObject`, `s3:PutObject`
- `dynamodb:UpdateItem`, `GetItem`

#### Illustrate Lambda
- `bedrock:InvokeModel` on image model.
- `s3:PutObject`
- `dynamodb:UpdateItem`, `GetItem`

#### Narrate Lambda
- `polly:SynthesizeSpeech`
- `s3:PutObject`
- `dynamodb:UpdateItem`, `GetItem`

#### Principle
Scope resources to the specific bucket/table/model ARNs where practical. For demo, `*` for Bedrock model actions is sometimes needed depending on model ARN format; prefer specific model ARN:

```yaml
- Effect: Allow
  Action:
    - bedrock:InvokeModel
  Resource:
    - !Sub "arn:aws:bedrock:${AWS::Region}::foundation-model/${BedrockTextModelId}"
    - !Sub "arn:aws:bedrock:${AWS::Region}::foundation-model/${BedrockImageModelId}"
```

> Note: some Bedrock model IDs may require inference profile ARNs. If so, allow the relevant inference profile and foundation model resources.

### 7. Bedrock model access (manual prerequisite)
Before deployment/use, enable model access in the target region:
1. AWS Console -> Amazon Bedrock -> Model access.
2. Enable the selected text model (e.g., Claude 3.5 Sonnet / Nova Pro).
3. Enable the selected image model (e.g., Titan Image Generator v2).
4. Confirm access status is `Access granted`.

Document the exact model IDs chosen in deployment notes. Make them SAM parameters so they can be changed without code edits.

### 8. Amplify Hosting (frontend)
Option A (recommended for demo): connect GitHub repo in Amplify Console.
- App root: `frontend`
- Build settings: use `frontend/amplify.yml` or root `amplify.yml`
- Env vars: `VITE_API_BASE_URL=<API Gateway URL>`, `VITE_COGNITO_USER_POOL_ID=<output>`, `VITE_COGNITO_APP_CLIENT_ID=<output>`, `VITE_COGNITO_REGION=us-east-1`.
- Add SPA rewrite rule: source `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp)$)([^.]+$)/>` -> target `/index.html` -> type `200`

Option B: S3 + CloudFront static hosting (more infra work; not necessary since Amplify is requested).

## SAM template (`infrastructure/template.yaml`)

The deployable template is maintained at `infrastructure/template.yaml`. It replaces the earlier skeleton and provisions Cognito, DynamoDB GSIs, API JWT authorizer, all Lambdas, IAM policies, the S3 bucket, and the Step Functions pipeline. Key structure:
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: Kahaani Wala Winter - Dadi's Storybook

Parameters:
  Stage:
    Type: String
    Default: dev
  FrontendOrigin:
    Type: String
    Default: http://localhost:5173
  BedrockTextModelId:
    Type: String
    Default: anthropic.claude-3-5-sonnet-20241022-v2:0
  BedrockImageModelId:
    Type: String
    Default: amazon.titan-image-generator-v2:0
  PollyVoiceId:
    Type: String
    Default: Kajal

Globals:
  Function:
    Runtime: python3.12
    Timeout: 30
    MemorySize: 256
    Environment:
      Variables:
        STORIES_TABLE: !Ref StoriesTable
        ASSETS_BUCKET: !Ref AssetsBucket
        BEDROCK_TEXT_MODEL_ID: !Ref BedrockTextModelId
        BEDROCK_IMAGE_MODEL_ID: !Ref BedrockImageModelId
        POLLY_VOICE_ID: !Ref PollyVoiceId
        POLLY_ENGINE: neural
        FRONTEND_ORIGIN: !Ref FrontendOrigin
        MAX_PAGES: "6"

Resources:
  AssetsBucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Sub dadis-storybook-${Stage}-${AWS::AccountId}
      PublicAccessBlockConfiguration:
        BlockPublicAcls: true
        BlockPublicPolicy: true
        IgnorePublicAcls: true
        RestrictPublicBuckets: true
      CorsConfiguration:
        CorsRules:
          - AllowedHeaders: ['*']
            AllowedMethods: [PUT, GET, HEAD]
            AllowedOrigins:
              - !Ref FrontendOrigin
              - http://localhost:5173
            MaxAge: 3000

  StoriesTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: !Sub dadis-storybook-stories-${Stage}
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: storyId
          AttributeType: S
      KeySchema:
        - AttributeName: storyId
          KeyType: HASH

  HttpApi:
    Type: AWS::Serverless::HttpApi
    Properties:
      CorsConfiguration:
        AllowOrigins:
          - !Ref FrontendOrigin
          - http://localhost:5173
        AllowHeaders: [content-type]
        AllowMethods: [GET, POST, PATCH, OPTIONS]

  UserPool:
    Type: AWS::Cognito::UserPool
    Properties:
      UserPoolName: !Sub dadis-storybook-users-${Stage}
      AutoVerifiedAttributes: [email]
      Policies:
        PasswordPolicy:
          MinimumLength: 8
          RequireLowercase: true
          RequireUppercase: true
          RequireNumbers: true
          RequireSymbols: true

  UserPoolClient:
    Type: AWS::Cognito::UserPoolClient
    Properties:
      UserPoolId: !Ref UserPool
      ClientName: !Sub dadis-storybook-app-${Stage}
      GenerateSecret: false
      ExplicitAuthFlows:
        - ALLOW_USER_SRP_AUTH
        - ALLOW_REFRESH_TOKEN_AUTH
      PreventUserExistenceErrors: ENABLED

  # Lambda functions, JWT authorizer, and state machine are defined in template.yaml.

Outputs:
  ApiUrl:
    Value: !Sub "https://${HttpApi}.execute-api.${AWS::Region}.amazonaws.com"
  AssetsBucketName:
    Value: !Ref AssetsBucket
  StoriesTableName:
    Value: !Ref StoriesTable
  UserPoolId:
    Value: !Ref UserPool
  AppClientId:
    Value: !Ref UserPoolClient
  IssuerUrl:
    Value: !Sub "https://cognito-idp.${AWS::Region}.amazonaws.com/${UserPool}"
```

## Suggested file layout
```
infrastructure/
  infra.md
  template.yaml
  samconfig.toml          # deploy defaults (stack name, region, capabilities)
  statemachine/
    pipeline.asl.json     # external ASL definition referenced by template.yaml
```

## Deploy commands
Prereqs: AWS CLI configured, AWS SAM CLI installed, Docker optional (for `--use-container` if native deps; not needed here).

```bash
cd infrastructure

# Build
sam build --template-file template.yaml

# First deploy (guided)
sam deploy --guided \
  --stack-name dadis-storybook-dev \
  --region us-east-1 \
  --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM \
  --parameter-overrides Stage=dev FrontendOrigin=http://localhost:5173

# Subsequent deploys
sam build && sam deploy
```

Capture outputs:
```bash
aws cloudformation describe-stacks \
  --stack-name dadis-storybook-dev \
  --query "Stacks[0].Outputs"
```

Set frontend env vars from the stack outputs:
- `VITE_API_BASE_URL` → `ApiUrl`
- `VITE_COGNITO_USER_POOL_ID` → `UserPoolId`
- `VITE_COGNITO_APP_CLIENT_ID` → `AppClientId`
- `VITE_COGNITO_REGION` → deployment region, usually `us-east-1`

## CI/CD
Backend CI/CD is defined in `.github/workflows/backend.yml`.

On pull requests it runs:
- Python compile check
- backend unit tests
- `sam validate --lint`
- `sam build`

On pushes to `main` it additionally deploys the SAM stack.

Required GitHub repository configuration:
- Secret `AWS_ROLE_TO_ASSUME` — IAM role ARN trusted by GitHub OIDC.
- Secret `SAM_ARTIFACT_BUCKET` — S3 bucket used by SAM for packaged artifacts.
- Variables: `AWS_REGION`, `SAM_STACK_NAME`, `STAGE`, `FRONTEND_ORIGIN`, `BEDROCK_TEXT_MODEL_ID`, `BEDROCK_IMAGE_MODEL_ID`, `POLLY_VOICE_ID`.

The frontend CI/CD is handled by AWS Amplify using `amplify.yml`.

## Local backend testing
```bash
# run a single function locally
sam local invoke MeFunction --event ../backend/events/me.json
sam local invoke CreateStoryFunction --event ../backend/events/create-story.json

# run local API
sam local start-api --port 3001 --env-vars env.local.json
```

Create `env.local.json` with table/bucket names pointing to real dev resources (local Lambda still calls real AWS services).

## Observability
- CloudWatch Logs for each Lambda (default).
- Step Functions execution history (very useful for debugging pipeline).
- Set log retention to 14 days to control cost.
- Add structured logs: `print(json.dumps({"storyId": ..., "step": ..., "msg": ...}))`.

## Cost / safety notes (MVP)
- DynamoDB on-demand: pennies for demo.
- S3: small; set lifecycle if needed.
- Transcribe/Polly/Bedrock: usage-based; demo volume is tiny but be aware.
- Set `MAX_PAGES=6` to cap image/narration costs.
- No public bucket. No wildcard admin IAM.
- Delete stack when done: `sam delete --stack-name dadis-storybook-dev` (empty S3 bucket first).

## Deployment checklist
- [ ] Bedrock model access enabled for text + image models in target region.
- [ ] `sam build` succeeds.
- [ ] `sam deploy` succeeds.
- [ ] API URL output works (`GET /stories/nonexistent` returns 404 JSON, not 500).
- [ ] S3 CORS allows browser PUT from frontend origin.
- [ ] Frontend can call API (CORS ok).
- [ ] Step Functions execution visible in console when processing starts.
- [ ] A sample story reaches READY.
- [ ] Cognito user can sign up/sign in; protected routes reject missing/invalid tokens.
- [ ] Owner checks prevent cross-user access to stories.
- [ ] Share link works via `/public/stories/{shareId}`.

## Definition of done (infra)
- [ ] SAM template provisions bucket, table, API, Lambdas, state machine, IAM.
- [ ] Parameters allow changing model IDs/origin/stage without code changes.
- [ ] Deploy command documented and reproducible.
- [ ] Outputs expose API URL for frontend.
- [ ] Least-privilege IAM for each function role.
- [ ] Cognito user pool/client and JWT authorizer are provisioned.
- [ ] DynamoDB OwnerIndex and ShareIdIndex exist and are used by list/share handlers.
