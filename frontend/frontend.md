# Frontend — Kahaani Wala Winter

## Purpose
A warm, simple web app where a family member uploads/records Dadi's winter story and receives a shareable illustrated storybook with narration and the original audio preserved.

## Stack
- **Framework:** React 18 + TypeScript
- **Build:** Vite
- **Styling:** Tailwind CSS
- **Routing:** React Router
- **HTTP:** native `fetch` (small wrapper)
- **Audio recording:** browser `MediaRecorder` API
- **Hosting:** AWS Amplify Hosting

## Directory structure
```
frontend/
  frontend.md
  index.html
  package.json
  vite.config.ts
  tailwind.config.js
  postcss.config.js
  tsconfig.json
  .env.example
  public/
    favicon.svg
  src/
    main.tsx
    App.tsx
    index.css
    vite-env.d.ts
    types/
      story.ts
    lib/
      api.ts            # API client
      config.ts         # env config
      format.ts         # small helpers
    hooks/
      useStory.ts       # fetch/poll story
      useRecorder.ts    # MediaRecorder wrapper
    components/
      Layout.tsx
      Button.tsx
      Card.tsx
      StatusBadge.tsx
      AudioPlayer.tsx
      PageViewer.tsx
      Loader.tsx
    pages/
      HomePage.tsx        # create/upload
      ProcessingPage.tsx  # status polling
      StorybookPage.tsx   # final storybook viewer (shareable)
      NotFoundPage.tsx
```

## Environment variables
`.env.example`:
```env
VITE_API_BASE_URL=https://xxxxxxxx.execute-api.us-east-1.amazonaws.com
VITE_DEMO_STORY_ID=
VITE_COGNITO_USER_POOL_ID=us-east-1_xxxxxxxx
VITE_COGNITO_APP_CLIENT_ID=xxxxxxxxxxxxxxxxxxxxxxxxxx
VITE_COGNITO_REGION=us-east-1
```

`src/lib/config.ts`:
```ts
export const config = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '',
  demoStoryId: import.meta.env.VITE_DEMO_STORY_ID || '',
};
```

## Routes
| Path | Page | Purpose |
|---|---|---|
| `/` | `HomePage` | Create new story, upload/record audio |
| `/login` | `LoginPage` | Cognito sign in, sign up, verification, and password reset |
| `/stories/:storyId/processing` | `ProcessingPage` | Show pipeline progress, poll until ready |
| `/stories/:storyId` | `StorybookPage` | Owner-only storybook viewer (requires Cognito login) |
| `/share/:shareId` | `StorybookPage mode="public"` | Public read-only storybook viewer (no login required) |
| `*` | `NotFoundPage` | 404 |

The share link is `/share/:shareId`. It uses the separate, unguessable `shareId` from the create response and calls the public endpoint `GET /public/stories/{shareId}`. Family members can open it without an account. The owner-only `/stories/:storyId` route calls the protected `GET /stories/{storyId}` endpoint.

## Types (`src/types/story.ts`)
```ts
export type StoryStatus =
  | 'CREATED'
  | 'UPLOADING'
  | 'TRANSCRIBING'
  | 'STRUCTURING'
  | 'ILLUSTRATING'
  | 'NARRATING'
  | 'READY'
  | 'FAILED';

export interface StoryPage {
  pageNum: number;
  sceneTitle?: string;
  text: string;
  narrationText?: string;
  imageUrl?: string;
  audioUrl?: string;
}

export interface Story {
  storyId: string;
  status: StoryStatus;
  title?: string;
  grandmotherName?: string;
  languageHint?: string;
  originalAudioUrl?: string;
  pages: StoryPage[];
  createdAt?: string;
  updatedAt?: string;
  error?: string | null;
}

export interface CreateStoryResponse {
  storyId: string;
  uploadUrl: string;
  uploadHeaders?: Record<string, string>;
  originalAudioKey: string;
  status: StoryStatus;
}
```

## API client (`src/lib/api.ts`)
```ts
import { config } from './config';
import type { CreateStoryResponse, Story } from '../types/story';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${config.apiBaseUrl}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  createStory: (body: {
    grandmotherName?: string;
    languageHint?: string;
    titleHint?: string;
    audioContentType: string;
  }) => request<CreateStoryResponse>('/stories', { method: 'POST', body: JSON.stringify(body) }),

  uploadAudio: async (uploadUrl: string, file: Blob, contentType: string) => {
    const res = await fetch(uploadUrl, {
      method: 'PUT',
      headers: { 'Content-Type': contentType },
      body: file,
    });
    if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
  },

  startProcessing: (storyId: string) =>
    request<{ storyId: string; status: string }>(`/stories/${storyId}/process`, { method: 'POST' }),

  getStory: (storyId: string) => request<Story>(`/stories/${storyId}`),

  getStatus: (storyId: string) =>
    request<{ storyId: string; status: Story['status']; error?: string | null }>(`/stories/${storyId}/status`),
};
```

## Pages

### HomePage (`/`)
**Goal:** make starting a story effortless.

UI sections:
1. **Hero**
   - Title: "Kahaani Wala Winter"
   - Subtitle: "Turn Dadi's winter stories into an illustrated storybook your family can keep forever."
   - Warm winter visual (CSS illustration/pattern; no heavy assets required).

2. **Create story form** (Card)
   - `Grandmother's name` (text, optional, default "Dadi")
   - `Language` (select): `Hindi (hi-IN)`, `English (en-IN)`, `Auto-detect (auto)`; default `hi-IN`
   - `Story title hint` (optional)
   - **Audio input** (two options, tabs or stacked):
     - **Upload audio file** (`accept="audio/*"`, max 50 MB)
     - **Record audio** (MediaRecorder). Buttons: Record / Stop / Preview. Shows timer.
   - Selected audio preview player (`<audio controls src={objectUrl}>`).
   - Primary CTA: **"Make Storybook"**

3. **Demo link** (if `VITE_DEMO_STORY_ID` set)
   - "See a sample storybook" -> `/stories/${demoStoryId}`

**Submit flow:**
```ts
async function handleCreate() {
  setBusy(true); setError(null);
  try {
    const contentType = audioBlob.type || 'audio/webm';
    const { storyId, uploadUrl } = await api.createStory({
      grandmotherName, languageHint, titleHint, audioContentType: contentType,
    });
    await api.uploadAudio(uploadUrl, audioBlob, contentType);
    await api.startProcessing(storyId);
    navigate(`/stories/${storyId}/processing`);
  } catch (e) {
    setError(e instanceof Error ? e.message : 'Something went wrong');
  } finally {
    setBusy(false);
  }
}
```

Validation:
- Require audio file/recording before submit.
- Max size 50 MB.
- Show friendly error messages.

### ProcessingPage (`/stories/:storyId/processing`)
**Goal:** reassure the user while the pipeline runs.

UI:
- Title: "Making Dadi's storybook..."
- Status stepper showing current stage:
  - Upload received
  - Transcribing voice
  - Structuring the story
  - Painting illustrations
  - Recording narration
  - Ready
- Current status text + small description per stage.
- Poll `GET /stories/:storyId/status` every 5 seconds.
- On `READY` -> auto-navigate to `/stories/:storyId`.
- On `FAILED` -> show error and "Try again" (link back home) / "Retry processing" button.
- Show note: "This can take a few minutes. You can keep this page open."

Use `useStory` hook or inline `useEffect` polling:
```ts
useEffect(() => {
  let active = true;
  const poll = async () => {
    const s = await api.getStatus(storyId!);
    if (!active) return;
    setStatus(s);
    if (s.status === 'READY') navigate(`/stories/${storyId}`, { replace: true });
    if (s.status === 'FAILED') return;
    timer = window.setTimeout(poll, 5000);
  };
  poll();
  return () => { active = false; window.clearTimeout(timer); };
}, [storyId]);
```

### StorybookPage (`/stories/:storyId`)
**Goal:** the demo moment / shareable keepsake.

Fetch full story on mount. If not READY, show status / redirect to processing.

Layout:
1. **Top bar**
   - Back/home link
   - Share button (copies current URL) — "Copy share link"
   - Small badge: "Made with love"

2. **Hero / cover**
   - Title (big, warm serif/display font)
   - "A winter story by {grandmotherName}"
   - Cover image: use page 1 illustration if no dedicated cover.

3. **Original recording block (demo-critical)**
   - Label: "Dadi's original voice"
   - `<audio controls>` for `originalAudioUrl`
   - Button: **"Play first 20 seconds"** — plays original audio and stops at 20s (or pauses). Implementation:
     ```ts
     const playSnippet = async () => {
       const a = originalRef.current!;
       a.currentTime = 0;
       await a.play();
       window.setTimeout(() => a.pause(), 20000);
     };
     ```
   - This is the key demo control; make it prominent.

4. **Storybook pages**
   - Page carousel / vertical stack. Carousel recommended:
     - Left/right arrows + page dots.
     - Each page shows:
       - illustration (large)
       - scene title
       - story text (readable, generous line height)
       - page narration audio player (if `audioUrl`)
   - Also support "Read all pages" vertical scroll below on mobile.

5. **Page narration controls**
   - Per-page play/pause.
   - Optional "Play full story" that plays page audio sequentially (simple queue).

6. **Footer**
   - "Preserved with Kahaani Wala Winter"
   - Created date

**Loading/empty states:**
- Loading skeleton.
- If status not READY: "This storybook is still being made" + link to processing page.
- If FAILED: show error.

## Components

### `AudioPlayer.tsx`
Simple wrapper around `<audio>` with label and optional snippet button.
Props: `src`, `label`, `snippetSeconds?`, `className?`.

### `PageViewer.tsx`
Shows current page image, text, narration. Props: `pages`, `initialPage?`.

### `useRecorder.ts`
```ts
export function useRecorder() {
  // returns: { isRecording, audioBlob, audioUrl, duration, error, start, stop, reset }
  // uses navigator.mediaDevices.getUserMedia({ audio: true })
  // MediaRecorder with mimeType detection (audio/webm;codecs=opus fallback)
}
```
Handle permission denial gracefully.

### `StatusBadge.tsx`
Maps status to color/label.

## Visual design
Theme: **warm winter, nostalgic, family keepsake**.

- Background: cream/parchment (`#FBF6EF`) with subtle warm gradient.
- Primary: deep maroon/clay (`#8B3A2E`) for CTAs.
- Accent: amber/gold (`#D9A441`) for highlights.
- Text: dark brown (`#2C1F1A`), not pure black.
- Cards: off-white with soft shadow and rounded corners.
- Typography:
  - Headings: serif/display (e.g. Google Font `Lora` or `Playfair Display`).
  - Body: clean sans (`Inter` or system).
- Use generous spacing and large text (this is for family viewing).
- Avoid cold/techy dashboard look.
- Add small decorative winter motifs (snow dots/stars) in CSS/SVG, subtle.

Tailwind config extend:
```js
theme: {
  extend: {
    colors: {
      parchment: '#FBF6EF',
      clay: '#8B3A2E',
      amberwarm: '#D9A441',
      cocoa: '#2C1F1A',
      pine: '#4F6A57',
    },
    fontFamily: {
      serif: ['Lora', 'serif'],
      sans: ['Inter', 'system-ui', 'sans-serif'],
    }
  }
}
```

## Accessibility / UX
- Buttons have clear labels.
- Audio controls are native (accessible).
- Images have alt text (`Illustration for page {n}: {sceneTitle}`).
- Loading/progress states are visible.
- Mobile responsive (stack layout on small screens).
- Copy-share gives feedback ("Copied!").

## Local development
```bash
cd frontend
npm install
cp .env.example .env
# set VITE_API_BASE_URL to deployed API or local
npm run dev
```

Vite dev server: `http://localhost:5173`.

## Build
```bash
npm run build
npm run preview
```

## Amplify notes
- `amplify.yml` at repo root or frontend config:
  ```yaml
  version: 1
  applications:
    - appRoot: frontend
      frontend:
        phases:
          preBuild:
            commands:
              - npm ci
          build:
            commands:
              - npm run build
        artifacts:
          baseDirectory: dist
          files:
            - '**/*'
        cache:
          paths:
            - node_modules/**/*
  ```
- Set `VITE_API_BASE_URL` in Amplify environment variables.
- SPA rewrite rule: redirect all routes to `/index.html` (for React Router).

## Definition of done (frontend)
- [ ] User can enter story metadata and select/upload/record audio.
- [ ] App uploads audio via presigned URL and starts processing.
- [ ] Processing page polls and shows step progress.
- [ ] Storybook page renders title, pages, illustrations, and narration.
- [ ] Original audio is playable; "Play first 20 seconds" works.
- [ ] Share link copies current URL and opens the same story.
- [ ] Mobile layout works.
- [ ] Warm visual theme applied.
- [ ] Handles loading/error/not-ready states.
