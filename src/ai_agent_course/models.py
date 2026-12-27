"""Public request, response, and conversation models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UserProfile(BaseModel):
    id: str = Field(min_length=1)
    display_name: str = Field(default="Learner", alias="displayName")
    locale: str = "zh-CN"
    goals: list[str] = Field(default_factory=list)

    model_config = ConfigDict(populate_by_name=True)


class TranscriptCue(BaseModel):
    start_seconds: float = Field(ge=0, alias="startSeconds")
    end_seconds: float = Field(gt=0, alias="endSeconds")
    text: str = Field(min_length=1, max_length=5_000)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("text")
    @classmethod
    def text_must_contain_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("transcript cue text must contain non-whitespace text")
        return value

    @model_validator(mode="after")
    def end_must_follow_start(self) -> "TranscriptCue":
        if self.end_seconds <= self.start_seconds:
            raise ValueError("endSeconds must be greater than startSeconds")
        return self


class VideoContext(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    current_time_seconds: float = Field(ge=0, alias="currentTimeSeconds")
    transcript: list[TranscriptCue] = Field(min_length=1, max_length=10_000)

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("title")
    @classmethod
    def title_must_contain_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("video title must contain non-whitespace text")
        return value


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20_000)
    profile: UserProfile
    conversation_id: str | None = Field(default=None, alias="conversationId")
    agent: str = Field(
        default="auto",
        description="auto, coach, planner, summarizer or video_tutor",
    )
    video_context: VideoContext | None = Field(default=None, alias="videoContext")

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("message")
    @classmethod
    def message_must_contain_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message must contain non-whitespace text")
        return value


class SummaryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=100_000)
    locale: str = "zh-CN"

    @field_validator("content")
    @classmethod
    def content_must_contain_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content must contain non-whitespace text")
        return value


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    agent: str | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC), alias="createdAt"
    )

    model_config = ConfigDict(populate_by_name=True)


class Conversation(BaseModel):
    id: str
    owner_id: str = Field(alias="ownerId")
    title: str
    messages: list[Message] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC), alias="createdAt"
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC), alias="updatedAt"
    )

    model_config = ConfigDict(populate_by_name=True)


class ChatResponse(BaseModel):
    content: str
    conversation_id: str = Field(alias="conversationId")
    agent: str

    model_config = ConfigDict(populate_by_name=True)


class SummaryResponse(BaseModel):
    summary: str
    agent: str = "summarizer"


class AgentInfo(BaseModel):
    name: str
    version: str
    description: str


StreamEventType = Literal[
    "processing",
    "content_text_delta",
    "response_completed",
    "response_failed",
]


class StreamEvent(BaseModel):
    type: StreamEventType
    data: str | dict[str, str]

