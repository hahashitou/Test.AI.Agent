from __future__ import annotations

import pytest

from ai_agent_course.agents import UnknownAgentError, create_default_registry
from ai_agent_course.config import Settings
from ai_agent_course.models import ChatRequest
from ai_agent_course.orchestration import Orchestrator
from ai_agent_course.providers import LocalProvider, create_provider
from ai_agent_course.store import InMemoryConversationStore


def test_auto_router_covers_four_core_agents():
    registry = create_default_registry()

    assert registry.route("auto", "请给我一个学习计划").name == "planner"
    assert registry.route("auto", "总结这段内容").name == "summarizer"
    assert registry.route("auto", "什么是工具调用").name == "coach"
    assert registry.route("auto", "视频中讲了什么").name == "video_tutor"
    assert (
        registry.route("auto", "解释这一段", has_video_context=True).name
        == "video_tutor"
    )


def test_unknown_explicit_agent_fails_clearly():
    registry = create_default_registry()

    with pytest.raises(UnknownAgentError, match="Unknown agent"):
        registry.route("missing", "hello")


def test_openai_provider_requires_key():
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        create_provider(Settings(provider="openai", openai_api_key=None))


async def test_second_turn_uses_same_conversation():
    store = InMemoryConversationStore()
    orchestrator = Orchestrator(
        create_default_registry(),
        store,
        LocalProvider(),
    )
    first = await orchestrator.chat(
        ChatRequest(
            message="解释 Agent",
            profile={"id": "student", "displayName": "Learner"},
        )
    )
    second = await orchestrator.chat(
        ChatRequest(
            message="再举一个例子",
            conversationId=first.conversation_id,
            profile={"id": "student", "displayName": "Learner"},
        )
    )

    conversation = await store.get(second.conversation_id, "student")
    assert second.conversation_id == first.conversation_id
    assert len(conversation.messages) == 4
    assert "第 2 轮" in second.content
