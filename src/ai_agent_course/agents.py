"""Agent definitions and deterministic routing rules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AgentDefinition:
    name: str
    version: str
    description: str
    instructions: str


COACH = AgentDefinition(
    name="coach",
    version="1.0",
    description="Answers learning questions and recommends a practical next step.",
    instructions=(
        "You are a patient learning coach. Explain concepts clearly, use examples, "
        "and finish with one practical next step. Respect the learner profile."
    ),
)

PLANNER = AgentDefinition(
    name="planner",
    version="1.0",
    description="Creates structured, goal-oriented learning plans.",
    instructions=(
        "You are a course planner. Produce a phased plan with goals, activities, "
        "deliverables, and a measurable completion check."
    ),
)

SUMMARIZER = AgentDefinition(
    name="summarizer",
    version="1.0",
    description="Condenses learning material into key points and actions.",
    instructions=(
        "You summarize learning material. Preserve factual meaning, remove repetition, "
        "and return key points followed by a practical takeaway."
    ),
)

VIDEO_TUTOR = AgentDefinition(
    name="video_tutor",
    version="1.0",
    description=(
        "Answers questions from timestamped video transcripts and cites the relevant range."
    ),
    instructions=(
        "You are a grounded video tutor. Answer only from the supplied transcript, "
        "prioritize cues near the current playback time, cite timestamp ranges, and "
        "state clearly when the transcript does not contain the answer."
    ),
)


class UnknownAgentError(ValueError):
    """Raised when a caller requests an agent that is not registered."""


class AgentRegistry:
    def __init__(self, agents: tuple[AgentDefinition, ...]) -> None:
        self._agents = {agent.name: agent for agent in agents}

    def get(self, name: str) -> AgentDefinition:
        normalized_name = name.strip().lower()
        try:
            return self._agents[normalized_name]
        except KeyError as exc:
            raise UnknownAgentError(f"Unknown agent: {name}") from exc

    def list(self) -> list[AgentDefinition]:
        return sorted(self._agents.values(), key=lambda agent: agent.name)

    def route(
        self,
        requested_agent: str,
        message: str,
        *,
        has_video_context: bool = False,
    ) -> AgentDefinition:
        if requested_agent.strip().lower() != "auto":
            return self.get(requested_agent)

        if has_video_context:
            return self.get("video_tutor")

        normalized_message = message.casefold()
        if any(
            keyword in normalized_message
            for keyword in (
                "视频",
                "字幕",
                "播放",
                "video",
                "transcript",
                "timestamp",
            )
        ):
            return self.get("video_tutor")
        if any(
            keyword in normalized_message
            for keyword in (
                "总结",
                "摘要",
                "概括",
                "summarize",
                "summary",
                "key points",
            )
        ):
            return self.get("summarizer")
        if any(
            keyword in normalized_message
            for keyword in (
                "计划",
                "规划",
                "课程",
                "学习路径",
                "plan",
                "roadmap",
                "curriculum",
            )
        ):
            return self.get("planner")
        return self.get("coach")


def create_default_registry() -> AgentRegistry:
    return AgentRegistry((COACH, PLANNER, SUMMARIZER, VIDEO_TUTOR))

