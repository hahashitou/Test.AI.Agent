"""FastAPI entry point for the compact multi-agent service."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse

from ai_agent_course.agents import UnknownAgentError, create_default_registry
from ai_agent_course.config import Settings
from ai_agent_course.models import (
    AgentInfo,
    ChatRequest,
    ChatResponse,
    Conversation,
    SummaryRequest,
    SummaryResponse,
)
from ai_agent_course.orchestration import Orchestrator, VideoContextRequiredError
from ai_agent_course.providers import ProviderError, create_provider
from ai_agent_course.store import (
    ConversationNotFoundError,
    ConversationOwnershipError,
    InMemoryConversationStore,
)
from ai_agent_course.streaming import supports_streaming, to_ndjson, to_sse


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    registry = create_default_registry()
    store = InMemoryConversationStore()
    provider = create_provider(settings)
    orchestrator = Orchestrator(registry, store, provider)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await provider.close()

    application = FastAPI(
        title="AI Agent Course",
        description="A compact multi-agent learning service",
        version="0.1.0",
        lifespan=lifespan,
    )

    @application.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "healthy", "provider": settings.provider}

    @application.get("/v1/agents", response_model=list[AgentInfo], tags=["agents"])
    async def list_agents() -> list[AgentInfo]:
        return [
            AgentInfo(
                name=agent.name,
                version=agent.version,
                description=agent.description,
            )
            for agent in registry.list()
        ]

    @application.post(
        "/v1/chat",
        response_model=ChatResponse,
        response_model_by_alias=True,
        tags=["agents"],
    )
    async def chat(
        request: ChatRequest,
        accept: Annotated[str | None, Header()] = None,
    ) -> ChatResponse | StreamingResponse:
        if supports_streaming(accept):
            events = orchestrator.stream(request)
            if accept and "application/x-ndjson" in accept:
                return StreamingResponse(
                    to_ndjson(events),
                    media_type="application/x-ndjson",
                    headers={"Cache-Control": "no-cache"},
                )
            return StreamingResponse(
                to_sse(events),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no",
                },
            )

        try:
            return await orchestrator.chat(request)
        except UnknownAgentError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ConversationOwnershipError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except VideoContextRequiredError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @application.post(
        "/v1/summaries",
        response_model=SummaryResponse,
        tags=["generation"],
    )
    async def summarize(request: SummaryRequest) -> SummaryResponse:
        try:
            return SummaryResponse(summary=await orchestrator.summarize(request))
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @application.get(
        "/v1/conversations/{conversation_id}",
        response_model=Conversation,
        response_model_by_alias=True,
        tags=["conversations"],
    )
    async def get_conversation(
        conversation_id: str,
        user_id: Annotated[str, Query(alias="userId", min_length=1)],
    ) -> Conversation:
        try:
            return await store.get(conversation_id, user_id)
        except ConversationNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ConversationOwnershipError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @application.delete(
        "/v1/conversations/{conversation_id}",
        status_code=204,
        tags=["conversations"],
    )
    async def delete_conversation(
        conversation_id: str,
        user_id: Annotated[str, Query(alias="userId", min_length=1)],
    ) -> Response:
        try:
            await store.delete(conversation_id, user_id)
        except ConversationNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ConversationOwnershipError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return Response(status_code=204)

    return application


app = create_app()

