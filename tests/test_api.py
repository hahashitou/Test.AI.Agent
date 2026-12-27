from __future__ import annotations

import json

import httpx
import pytest

from ai_agent_course.api import create_app
from ai_agent_course.config import Settings


@pytest.fixture
def app():
    return create_app(Settings(provider="local"))


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test"
    ) as test_client:
        yield test_client


def chat_payload(message: str, **overrides):
    payload = {
        "message": message,
        "agent": "auto",
        "profile": {
            "id": "student-1",
            "displayName": "小明",
            "locale": "zh-CN",
        },
    }
    payload.update(overrides)
    return payload


async def test_health_and_agent_catalog(client: httpx.AsyncClient):
    health = await client.get("/health")
    agents = await client.get("/v1/agents")

    assert health.json() == {"status": "healthy", "provider": "local"}
    assert [item["name"] for item in agents.json()] == [
        "coach",
        "planner",
        "summarizer",
        "video_tutor",
    ]


async def test_chat_routes_to_planner_and_persists_history(
    client: httpx.AsyncClient,
):
    response = await client.post(
        "/v1/chat",
        json=chat_payload("请设计一个 Python 学习计划"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["agent"] == "planner"
    assert "阶段 1" in body["content"]

    history = await client.get(
        f"/v1/conversations/{body['conversationId']}",
        params={"userId": "student-1"},
    )
    assert history.status_code == 200
    assert [message["role"] for message in history.json()["messages"]] == [
        "user",
        "assistant",
    ]


async def test_conversation_owner_is_enforced(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/chat",
        json=chat_payload("解释 Agent 编排"),
    )
    conversation_id = response.json()["conversationId"]

    forbidden = await client.get(
        f"/v1/conversations/{conversation_id}",
        params={"userId": "another-user"},
    )

    assert forbidden.status_code == 403


async def test_ndjson_stream_contains_terminal_event(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/chat",
        json=chat_payload("总结：Agent 负责决策。工具负责执行。"),
        headers={"Accept": "application/x-ndjson"},
    )

    events = [json.loads(line) for line in response.text.splitlines()]
    assert response.status_code == 200
    assert events[0]["type"] == "processing"
    assert any(event["type"] == "content_text_delta" for event in events)
    assert events[-1]["type"] == "response_completed"
    assert events[-1]["data"]["agent"] == "summarizer"


async def test_summary_endpoint_is_stateless(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/summaries",
        json={
            "content": "Agent 负责推理。工具负责执行。编排器连接各个组件。",
            "locale": "zh-CN",
        },
    )

    assert response.status_code == 200
    assert "核心要点" in response.json()["summary"]


async def test_unknown_agent_returns_not_found(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/chat",
        json=chat_payload("hello", agent="missing"),
    )

    assert response.status_code == 404


async def test_video_context_routes_to_grounded_video_tutor(
    client: httpx.AsyncClient,
):
    response = await client.post(
        "/v1/chat",
        json=chat_payload(
            "这里为什么要使用依赖注入？",
            videoContext={
                "title": "FastAPI 架构入门",
                "currentTimeSeconds": 75,
                "transcript": [
                    {
                        "startSeconds": 0,
                        "endSeconds": 20,
                        "text": "本节介绍 API 的基本结构。",
                    },
                    {
                        "startSeconds": 65,
                        "endSeconds": 85,
                        "text": "依赖注入把资源创建与业务处理分离，便于测试和替换。",
                    },
                    {
                        "startSeconds": 90,
                        "endSeconds": 110,
                        "text": "下一节将介绍异常处理。",
                    },
                ],
            },
        ),
    )

    assert response.status_code == 200
    assert response.json()["agent"] == "video_tutor"
    assert "[01:05-01:50]" in response.json()["content"]
    assert "依赖注入把资源创建与业务处理分离" in response.json()["content"]


async def test_video_tutor_requires_transcript_context(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/chat",
        json=chat_payload("视频中讲了什么？", agent="video_tutor"),
    )

    assert response.status_code == 422
    assert "requires videoContext" in response.json()["detail"]


async def test_invalid_transcript_time_range_is_rejected(client: httpx.AsyncClient):
    response = await client.post(
        "/v1/chat",
        json=chat_payload(
            "解释这个片段",
            videoContext={
                "title": "Invalid",
                "currentTimeSeconds": 10,
                "transcript": [
                    {
                        "startSeconds": 20,
                        "endSeconds": 10,
                        "text": "invalid range",
                    }
                ],
            },
        ),
    )

    assert response.status_code == 422

