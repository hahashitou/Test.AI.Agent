"""Conversation storage abstraction and in-memory implementation."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from ai_agent_course.models import Conversation, Message


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist."""


class ConversationOwnershipError(PermissionError):
    """Raised when a user tries to access another user's conversation."""


class ConversationStore(Protocol):
    async def get_or_create(
        self, conversation_id: str | None, owner_id: str, title: str
    ) -> Conversation: ...

    async def get(self, conversation_id: str, owner_id: str) -> Conversation: ...

    async def append(
        self, conversation_id: str, owner_id: str, message: Message
    ) -> Conversation: ...

    async def delete(self, conversation_id: str, owner_id: str) -> None: ...


class InMemoryConversationStore:
    """Small process-local store suitable for teaching, tests, and local demos."""

    def __init__(self) -> None:
        self._conversations: dict[str, Conversation] = {}
        self._lock = asyncio.Lock()

    async def get_or_create(
        self, conversation_id: str | None, owner_id: str, title: str
    ) -> Conversation:
        async with self._lock:
            if conversation_id and conversation_id in self._conversations:
                conversation = self._conversations[conversation_id]
                self._require_owner(conversation, owner_id)
                return conversation.model_copy(deep=True)

            new_id = conversation_id or uuid4().hex
            conversation = Conversation(
                id=new_id,
                ownerId=owner_id,
                title=title[:80],
            )
            self._conversations[new_id] = conversation
            return conversation.model_copy(deep=True)

    async def get(self, conversation_id: str, owner_id: str) -> Conversation:
        async with self._lock:
            conversation = self._find(conversation_id)
            self._require_owner(conversation, owner_id)
            return conversation.model_copy(deep=True)

    async def append(
        self, conversation_id: str, owner_id: str, message: Message
    ) -> Conversation:
        async with self._lock:
            conversation = self._find(conversation_id)
            self._require_owner(conversation, owner_id)
            conversation.messages.append(message)
            conversation.updated_at = datetime.now(UTC)
            return conversation.model_copy(deep=True)

    async def delete(self, conversation_id: str, owner_id: str) -> None:
        async with self._lock:
            conversation = self._find(conversation_id)
            self._require_owner(conversation, owner_id)
            del self._conversations[conversation_id]

    def _find(self, conversation_id: str) -> Conversation:
        try:
            return self._conversations[conversation_id]
        except KeyError as exc:
            raise ConversationNotFoundError(
                f"Conversation '{conversation_id}' was not found"
            ) from exc

    @staticmethod
    def _require_owner(conversation: Conversation, owner_id: str) -> None:
        if conversation.owner_id != owner_id:
            raise ConversationOwnershipError(
                "Conversation is not owned by the requested user"
            )

