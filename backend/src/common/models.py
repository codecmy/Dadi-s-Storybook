"""Shared typed shapes (lightweight for MVP)."""
from typing import TypedDict, NotRequired


class StoryPage(TypedDict, total=False):
    pageNum: int
    sceneTitle: str
    text: str
    narrationText: str
    imagePrompt: str
    winterMotifs: list[str]
    imageKey: str
    audioKey: str


class StoryItem(TypedDict, total=False):
    storyId: str
    shareId: str
    status: str
    createdAt: str
    updatedAt: str
    title: str
    grandmotherName: str
    languageHint: str
    titleHint: str
    originalAudioKey: str
    transcriptKey: str
    storyJsonKey: str
    pages: list[StoryPage]
    error: NotRequired[str | None]
