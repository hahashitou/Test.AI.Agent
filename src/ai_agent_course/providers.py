"""Model provider abstraction with local and OpenAI-compatible implementations."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Sequence
from typing import Protocol

import httpx

from ai_agent_course.agents import AgentDefinition
from ai_agent_course.config import Settings
from ai_agent_course.models import Message, UserProfile, VideoContext


class ProviderError(RuntimeError):
    """Raised when a model provider cannot complete a request."""


class ModelProvider(Protocol):
    async def stream(
        self,
        agent: AgentDefinition,
        user_input: str,
        history: Sequence[Message],
        profile: UserProfile,
        video_context: VideoContext | None = None,
    ) -> AsyncIterator[str]: ...

    async def close(self) -> None: ...


class LocalProvider:
    """Predictable offline provider that makes the project runnable without secrets."""

    async def stream(
        self,
        agent: AgentDefinition,
        user_input: str,
        history: Sequence[Message],
        profile: UserProfile,
        video_context: VideoContext | None = None,
    ) -> AsyncIterator[str]:
        if agent.name == "planner":
            response = self._plan(user_input, profile)
        elif agent.name == "summarizer":
            response = self._summarize(user_input)
        elif agent.name == "video_tutor":
            if video_context is None:
                raise ProviderError("video_tutor requires videoContext")
            response = self._video_tutor(user_input, video_context, profile)
        else:
            response = self._coach(user_input, history, profile)

        for chunk in self._chunks(response):
            await asyncio.sleep(0)
            yield chunk

    async def close(self) -> None:
        return None

    @staticmethod
    def _coach(
        user_input: str, history: Sequence[Message], profile: UserProfile
    ) -> str:
        previous_turns = sum(message.role == "user" for message in history)
        context_note = (
            f"这是我们第 {previous_turns + 1} 轮学习讨论。"
            if profile.locale.lower().startswith("zh")
            else f"This is learning turn {previous_turns + 1}."
        )
        if profile.locale.lower().startswith("zh"):
            return (
                f"{profile.display_name}，{context_note}\n\n"
                f"你提出的主题是：**{user_input}**。\n\n"
                "建议先明确核心概念，再用一个最小示例验证理解，最后独立完成一次变式练习。\n\n"
                "**下一步：**用两句话写下你已经知道的内容和最不确定的问题。"
            )
        return (
            f"{profile.display_name}, {context_note}\n\n"
            f"Your topic is **{user_input}**. Start with the core concept, verify it "
            "with a minimal example, and then complete one variation independently.\n\n"
            "**Next step:** write two sentences describing what you know and what is unclear."
        )

    @staticmethod
    def _plan(user_input: str, profile: UserProfile) -> str:
        goals = "、".join(profile.goals) if profile.goals else user_input
        if profile.locale.lower().startswith("zh"):
            return (
                f"## 学习目标\n掌握：{goals}\n\n"
                "## 阶段 1：建立基础\n"
                "- 梳理术语和核心原理\n- 完成一个可运行的最小示例\n\n"
                "## 阶段 2：动手实践\n"
                "- 拆解一个真实场景\n- 实现、测试并记录问题\n\n"
                "## 阶段 3：综合项目\n"
                "- 完成一个端到端作品\n- 根据反馈迭代一次\n\n"
                "## 完成标准\n能够独立解释设计选择，并通过测试演示结果。"
            )
        return (
            f"## Learning goal\nMaster: {goals}\n\n"
            "## Phase 1: Foundations\n- Learn the vocabulary and principles\n"
            "- Build one minimal runnable example\n\n"
            "## Phase 2: Practice\n- Break down a real scenario\n"
            "- Implement, test, and record findings\n\n"
            "## Phase 3: Capstone\n- Deliver an end-to-end project\n"
            "- Iterate once from feedback\n\n"
            "## Completion check\nExplain the design choices and demonstrate passing tests."
        )

    @staticmethod
    def _summarize(text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text).strip()
        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[。！？.!?])\s*", cleaned)
            if sentence.strip()
        ]
        selected = sentences[:3] or [cleaned]
        bullets = "\n".join(f"- {sentence}" for sentence in selected)
        return f"## 核心要点\n{bullets}\n\n## 行动建议\n根据以上要点完成一个最小实践并验证结果。"

    @classmethod
    def _video_tutor(
        cls,
        user_input: str,
        video_context: VideoContext,
        profile: UserProfile,
    ) -> str:
        cues = cls._select_video_cues(video_context)
        start = cls._format_timestamp(cues[0].start_seconds)
        end = cls._format_timestamp(cues[-1].end_seconds)
        transcript = " ".join(cue.text for cue in cues)

        if profile.locale.lower().startswith("zh"):
            return (
                f"## 基于视频的回答\n"
                f"视频：**{video_context.title}**\n\n"
                f"相关片段：**[{start}-{end}]**\n\n"
                f"字幕内容表明：{transcript}\n\n"
                f"针对“{user_input}”，应以这个片段表达的内容为依据；"
                "如果问题需要片段之外的信息，当前字幕不足以确认。"
            )
        return (
            "## Video-grounded answer\n"
            f"Video: **{video_context.title}**\n\n"
            f"Relevant segment: **[{start}-{end}]**\n\n"
            f"The transcript says: {transcript}\n\n"
            f"For “{user_input}”, the answer should be grounded in this segment; "
            "the supplied transcript cannot confirm details outside it."
        )

    @staticmethod
    def _select_video_cues(video_context: VideoContext):
        current = video_context.current_time_seconds
        nearby = [
            cue
            for cue in video_context.transcript
            if abs(((cue.start_seconds + cue.end_seconds) / 2) - current) <= 60
        ]
        candidates = nearby or list(video_context.transcript)
        closest = sorted(
            candidates,
            key=lambda cue: abs(
                ((cue.start_seconds + cue.end_seconds) / 2) - current
            ),
        )[:5]
        return sorted(closest, key=lambda cue: cue.start_seconds)

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        total_seconds = int(seconds)
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds_part = divmod(remainder, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{seconds_part:02d}"
        return f"{minutes:02d}:{seconds_part:02d}"

    @staticmethod
    def _chunks(text: str, size: int = 48) -> list[str]:
        return [text[index : index + size] for index in range(0, len(text), size)]


class OpenAICompatibleProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise ValueError(
                "OPENAI_API_KEY is required when AI_AGENT_PROVIDER=openai"
            )
        self._model = settings.openai_model
        self._client = httpx.AsyncClient(
            base_url=settings.openai_base_url,
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            timeout=settings.request_timeout_seconds,
        )

    async def stream(
        self,
        agent: AgentDefinition,
        user_input: str,
        history: Sequence[Message],
        profile: UserProfile,
        video_context: VideoContext | None = None,
    ) -> AsyncIterator[str]:
        profile_context = (
            f"Learner: {profile.display_name}; locale: {profile.locale}; "
            f"goals: {', '.join(profile.goals) or 'not provided'}."
        )
        messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": f"{agent.instructions}\n\n{profile_context}",
            }
        ]
        messages.extend(
            {"role": message.role, "content": message.content}
            for message in history[-20:]
        )
        if video_context is not None:
            transcript = "\n".join(
                f"[{LocalProvider._format_timestamp(cue.start_seconds)}-"
                f"{LocalProvider._format_timestamp(cue.end_seconds)}] {cue.text}"
                for cue in LocalProvider._select_video_cues(video_context)
            )
            user_input = (
                f"Video: {video_context.title}\n"
                f"Current playback time: "
                f"{LocalProvider._format_timestamp(video_context.current_time_seconds)}\n"
                f"Relevant transcript:\n{transcript}\n\n"
                f"Learner question: {user_input}"
            )
        messages.append({"role": "user", "content": user_input})

        try:
            response = await self._client.post(
                "/chat/completions",
                json={"model": self._model, "messages": messages},
            )
            response.raise_for_status()
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError(f"Model provider request failed: {exc}") from exc

        if not isinstance(content, str) or not content.strip():
            raise ProviderError("Model provider returned an empty response")

        for chunk in LocalProvider._chunks(content):
            yield chunk

    async def close(self) -> None:
        await self._client.aclose()


def create_provider(settings: Settings) -> ModelProvider:
    if settings.provider == "openai":
        return OpenAICompatibleProvider(settings)
    return LocalProvider()

