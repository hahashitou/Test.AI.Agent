"""Agent execution and conversation orchestration."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ai_agent_course.agents import AgentDefinition, AgentRegistry
from ai_agent_course.models import (
    ChatRequest,
    ChatResponse,
    Message,
    StreamEvent,
    SummaryRequest,
)
from ai_agent_course.providers import ModelProvider, ProviderError
from ai_agent_course.store import ConversationStore


class VideoContextRequiredError(ValueError):
    """Raised when the video tutor is selected without transcript context."""


class Orchestrator:
    def __init__(
        self,
        registry: AgentRegistry,
        store: ConversationStore,
        provider: ModelProvider,
    ) -> None:
        self._registry = registry
        self._store = store
        self._provider = provider

    async def chat(self, request: ChatRequest) -> ChatResponse:
        conversation_id, agent, history = await self._prepare(request)
        chunks: list[str] = []
        async for chunk in self._provider.stream(
            agent,
            request.message,
            history,
            request.profile,
            request.video_context,
        ):
            chunks.append(chunk)

        content = "".join(chunks).strip()
        if not content:
            raise ProviderError("Model provider returned an empty response")
        await self._save_assistant_message(
            conversation_id, request.profile.id, agent.name, content
        )
        return ChatResponse(
            content=content,
            conversationId=conversation_id,
            agent=agent.name,
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        try:
            conversation_id, agent, history = await self._prepare(request)
            yield StreamEvent(
                type="processing",
                data=f"agent={agent.name}; conversationId={conversation_id}",
            )

            chunks: list[str] = []
            async for chunk in self._provider.stream(
                agent,
                request.message,
                history,
                request.profile,
                request.video_context,
            ):
                chunks.append(chunk)
                yield StreamEvent(type="content_text_delta", data=chunk)

            content = "".join(chunks).strip()
            if not content:
                raise ProviderError("Model provider returned an empty response")
            await self._save_assistant_message(
                conversation_id, request.profile.id, agent.name, content
            )
            yield StreamEvent(
                type="response_completed",
                data={
                    "conversationId": conversation_id,
                    "agent": agent.name,
                },
            )
        except Exception as exc:
            yield StreamEvent(
                type="response_failed",
                data={"code": type(exc).__name__, "message": str(exc)},
            )

    async def summarize(self, request: SummaryRequest) -> str:
        agent = self._registry.get("summarizer")
        profile = self._summary_profile(request)
        chunks = [
            chunk
            async for chunk in self._provider.stream(
                agent, request.content, (), profile, None
            )
        ]
        summary = "".join(chunks).strip()
        if not summary:
            raise ProviderError("Model provider returned an empty summary")
        return summary

    async def _prepare(
        self, request: ChatRequest
    ) -> tuple[str, AgentDefinition, list[Message]]:
        agent = self._registry.route(
            request.agent,
            request.message,
            has_video_context=request.video_context is not None,
        )
        if agent.name == "video_tutor" and request.video_context is None:
            raise VideoContextRequiredError(
                "video_tutor requires videoContext with timestamped transcript cues"
            )
        conversation = await self._store.get_or_create(
            request.conversation_id,
            request.profile.id,
            request.message,
        )
        history = list(conversation.messages)
        await self._store.append(
            conversation.id,
            request.profile.id,
            Message(role="user", content=request.message, agent=agent.name),
        )
        return conversation.id, agent, history

    async def _save_assistant_message(
        self, conversation_id: str, owner_id: str, agent_name: str, content: str
    ) -> None:
        await self._store.append(
            conversation_id,
            owner_id,
            Message(role="assistant", content=content, agent=agent_name),
        )

    @staticmethod
    def _summary_profile(request: SummaryRequest):
        from ai_agent_course.models import UserProfile

        return UserProfile(id="summary", displayName="Learner", locale=request.locale)

