"""State management — BotState model and StateManager with transitions."""

import asyncio
import time
from enum import Enum
from typing import Callable, Awaitable

import structlog
from pydantic import BaseModel, Field, model_validator

logger = structlog.get_logger()


class BotStatus(str, Enum):
    IDLE = "idle"
    IDLE_BLOCKED = "idle_blocked"
    CONNECTED = "connected"
    IN_PROJECT_USER_CONTROL = "in_project_user_control"
    IN_PROJECT_EXTERNAL_CONTROL = "in_project_external_control"
    CONTROLLING = "controlling"


BUSY_STATUSES = [
    BotStatus.IN_PROJECT_USER_CONTROL,
    BotStatus.IN_PROJECT_EXTERNAL_CONTROL,
    BotStatus.CONTROLLING,
]

# Valid transitions: from_status -> set of allowed to_statuses
_VALID_TRANSITIONS: dict[BotStatus | str, set[BotStatus]] = {
    BotStatus.IDLE: {
        BotStatus.CONNECTED,
        BotStatus.CONTROLLING,
        BotStatus.IDLE_BLOCKED,
    },
    BotStatus.IDLE_BLOCKED: {
        BotStatus.IDLE,
        BotStatus.CONTROLLING,
    },
    BotStatus.CONNECTED: {
        BotStatus.IN_PROJECT_USER_CONTROL,
        BotStatus.IN_PROJECT_EXTERNAL_CONTROL,
        BotStatus.IDLE,
    },
    BotStatus.IN_PROJECT_USER_CONTROL: {
        BotStatus.CONNECTED,
    },
    BotStatus.IN_PROJECT_EXTERNAL_CONTROL: {
        BotStatus.CONNECTED,
    },
    BotStatus.CONTROLLING: {
        BotStatus.IDLE,
    },
}


class BotState(BaseModel):
    """Full bot state model."""

    bot_id: str
    bot_name: str
    project_description: str = ""
    project_path: str = ""
    status: BotStatus = BotStatus.IDLE
    controlled_by_user: int | None = None
    controlled_by_bot: str | None = None
    controlling: str | None = None
    last_prompt: str | None = None
    last_prompt_user: int | None = None
    last_activity_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)

    @model_validator(mode="after")
    def normalize_bot_name(self) -> "BotState":
        if not self.bot_name:
            self.bot_name = self.bot_id
        return self


class StateManager:
    """Manages bot state with thread-safe transitions and publish hooks."""

    def __init__(
        self,
        config,
        on_state_publish: Callable[[BotState], Awaitable[None]] | None = None,
    ) -> None:
        self._config = config
        self._state = BotState(
            bot_id=config.bot_id,
            bot_name=config.bot_name,
            project_description=config.project_description,
            project_path=config.project_path,
        )
        self._lock = asyncio.Lock()
        self._on_publish = on_state_publish

    def get_state(self) -> BotState:
        return self._state

    async def transition(self, new_status: BotStatus) -> None:
        """Validate and apply a state transition. Publishes on status change."""
        async with self._lock:
            old_status = self._state.status
            self._validate_transition(old_status, new_status)
            self._state.status = new_status
            self._state.last_activity_at = time.time()
            self._state.updated_at = time.time()
            logger.info(
                "state_transition",
                bot_id=self._state.bot_id,
                old=old_status.value,
                new=new_status.value,
            )
        if self._on_publish:
            await self._on_publish(self._state)

    def _validate_transition(self, from_status: BotStatus, to_status: BotStatus) -> None:
        allowed = _VALID_TRANSITIONS.get(from_status, set())
        if to_status not in allowed:
            raise InvalidTransitionError(
                f"Invalid transition: {from_status.value} -> {to_status.value}"
            )

    async def set_controlled_by_user(self, user_id: int | None) -> None:
        async with self._lock:
            self._state.controlled_by_user = user_id
            self._state.last_activity_at = time.time()

    async def set_controlled_by_bot(self, bot_id: str | None) -> None:
        async with self._lock:
            self._state.controlled_by_bot = bot_id
            self._state.last_activity_at = time.time()

    async def set_controlling(self, bot_id: str | None) -> None:
        async with self._lock:
            self._state.controlling = bot_id
            self._state.last_activity_at = time.time()

    async def try_claim(self, from_bot_id: str) -> bool:
        """Atomic: if status == connected, set controlled_by_bot and return True."""
        async with self._lock:
            if self._state.status != BotStatus.CONNECTED:
                return False
            self._state.controlled_by_bot = from_bot_id
            self._state.last_activity_at = time.time()
            return True

    async def touch(self) -> None:
        """Update last_activity_at."""
        async with self._lock:
            self._state.last_activity_at = time.time()

    async def publish(self) -> None:
        """Manually publish current state."""
        if self._on_publish:
            await self._on_publish(self._state)


class InvalidTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    pass
