"""Tests for busy check decorator (Phase 2 access control)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.bot.core.access import check_busy, BUSY_STATUSES
from src.bot.core.state import StateManager, BotState
from src.bot.config import BotConfig


@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        allowed_users="123",
    )


@pytest.fixture
def state_manager(config):
    return StateManager(config)


def _make_message(user_id=123, text="/do"):
    msg = MagicMock()
    msg.from_user.id = user_id
    msg.from_user.is_bot = False
    msg.text = text
    msg.answer = AsyncMock()
    return msg


@pytest.mark.asyncio
async def test_busy_controlling_user_passes(state_manager):
    """When bot is busy, controlling user should pass."""
    state_manager._state.status = "in_project_user_control"
    state_manager._state.controlled_by_user = 123

    handler = AsyncMock()
    msg = _make_message(user_id=123)

    decorator = check_busy(state_manager)
    wrapped = decorator(handler)
    await wrapped(msg)

    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_busy_other_user_rejected(state_manager):
    """When bot is busy, non-controlling user should be rejected."""
    state_manager._state.status = "in_project_user_control"
    state_manager._state.controlled_by_user = 123

    handler = AsyncMock()
    msg = _make_message(user_id=456, text="/do")

    decorator = check_busy(state_manager)
    wrapped = decorator(handler)
    await wrapped(msg)

    handler.assert_not_awaited()
    msg.answer.assert_awaited_once()


@pytest.mark.asyncio
async def test_clear_state_bypasses_busy(state_manager):
    """/clear_state should bypass busy check."""
    state_manager._state.status = "in_project_user_control"
    state_manager._state.controlled_by_user = 123

    handler = AsyncMock()
    msg = _make_message(user_id=456, text="/clear_state")

    decorator = check_busy(state_manager)
    wrapped = decorator(handler)
    await wrapped(msg)

    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_force_disconnect_bypasses_busy(state_manager):
    """/force_disconnect should bypass busy check."""
    state_manager._state.status = "controlling"
    state_manager._state.controlled_by_user = 123

    handler = AsyncMock()
    msg = _make_message(user_id=456, text="/force_disconnect")

    decorator = check_busy(state_manager)
    wrapped = decorator(handler)
    await wrapped(msg)

    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_idle_bot_passes(state_manager):
    """Idle bot should pass busy check for any user."""
    state_manager._state.status = "idle"

    handler = AsyncMock()
    msg = _make_message(user_id=999)

    decorator = check_busy(state_manager)
    wrapped = decorator(handler)
    await wrapped(msg)

    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_connected_bot_passes(state_manager):
    """Connected bot should pass busy check for any user."""
    state_manager._state.status = "connected"

    handler = AsyncMock()
    msg = _make_message(user_id=999)

    decorator = check_busy(state_manager)
    wrapped = decorator(handler)
    await wrapped(msg)

    handler.assert_awaited_once()
