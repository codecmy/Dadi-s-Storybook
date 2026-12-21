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
  shareId?: string;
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
  shareId: string;
  uploadUrl: string;
  uploadHeaders?: Record<string, string>;
  originalAudioKey: string;
  status: StoryStatus;
}
