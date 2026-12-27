"""SSE and NDJSON serialization helpers."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ai_agent_course.models import StreamEvent


def supports_streaming(accept: str | None) -> bool:
    return accept is not None and (
        "text/event-stream" in accept or "application/x-ndjson" in accept
    )


async def to_sse(events: AsyncIterator[StreamEvent]) -> AsyncIterator[str]:
    async for event in events:
        yield f"data: {event.model_dump_json(by_alias=True)}\n\n"


async def to_ndjson(events: AsyncIterator[StreamEvent]) -> AsyncIterator[str]:
    async for event in events:
        yield event.model_dump_json(by_alias=True) + "\n"

