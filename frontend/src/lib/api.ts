import { config } from './config';
import type { CreateStoryResponse, Story } from '../types/story';
import { fetchAuthSession } from 'aws-amplify/auth';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let accessToken: string | undefined;
  if (config.cognitoUserPoolId && config.cognitoAppClientId) {
    try {
      const session = await fetchAuthSession();
      accessToken = session.tokens?.accessToken?.toString();
    } catch {
      accessToken = undefined;
    }
  }
  const res = await fetch(`${config.apiBaseUrl}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...(init?.headers || {}),
    },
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

  getPublicStory: (shareId: string) =>
    request<Story>(`/public/stories/${encodeURIComponent(shareId)}`),

  getStatus: (storyId: string) =>
    request<{ storyId: string; status: Story['status']; error?: string | null }>(`/stories/${storyId}/status`),
};
