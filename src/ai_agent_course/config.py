"""Application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Settings:
    provider: Literal["local", "openai"] = "local"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    request_timeout_seconds: float = 30.0

    @classmethod
    def from_env(cls) -> "Settings":
        provider = os.getenv("AI_AGENT_PROVIDER", "local").strip().lower()
        if provider not in {"local", "openai"}:
            raise ValueError("AI_AGENT_PROVIDER must be 'local' or 'openai'")

        timeout_text = os.getenv("AI_AGENT_TIMEOUT_SECONDS", "30")
        try:
            timeout = float(timeout_text)
        except ValueError as exc:
            raise ValueError("AI_AGENT_TIMEOUT_SECONDS must be a number") from exc
        if timeout <= 0:
            raise ValueError("AI_AGENT_TIMEOUT_SECONDS must be greater than zero")

        return cls(
            provider=provider,
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_base_url=os.getenv(
                "OPENAI_BASE_URL", "https://api.openai.com/v1"
            ).rstrip("/"),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            request_timeout_seconds=timeout,
        )

