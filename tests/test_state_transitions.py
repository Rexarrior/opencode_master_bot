"""Tests for state machine transitions."""

import asyncio
import pytest
from unittest.mock import AsyncMock

from src.bot.core.state import (
    BotState,
    BotStatus,
    StateManager,
    InvalidTransitionError,
    BUSY_STATUSES,
)
from src.bot.config import BotConfig


@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        allowed_users=[123],
    )


@pytest.fixture
def state_manager(config):
    return StateManager(config)


# Valid transitions
@pytest.mark.asyncio
async def test_idle_to_connected(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    assert state_manager.get_state().status == BotStatus.CONNECTED


@pytest.mark.asyncio
async def test_idle_to_controlling(state_manager):
    await state_manager.transition(BotStatus.CONTROLLING)
    assert state_manager.get_state().status == BotStatus.CONTROLLING


@pytest.mark.asyncio
async def test_idle_to_idle_blocked(state_manager):
    await state_manager.transition(BotStatus.IDLE_BLOCKED)
    assert state_manager.get_state().status == BotStatus.IDLE_BLOCKED


@pytest.mark.asyncio
async def test_idle_blocked_to_idle(state_manager):
    await state_manager.transition(BotStatus.IDLE_BLOCKED)
    await state_manager.transition(BotStatus.IDLE)
    assert state_manager.get_state().status == BotStatus.IDLE


@pytest.mark.asyncio
async def test_idle_blocked_to_controlling(state_manager):
    await state_manager.transition(BotStatus.IDLE_BLOCKED)
    await state_manager.transition(BotStatus.CONTROLLING)
    assert state_manager.get_state().status == BotStatus.CONTROLLING


@pytest.mark.asyncio
async def test_connected_to_in_project_user_control(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    await state_manager.transition(BotStatus.IN_PROJECT_USER_CONTROL)
    assert state_manager.get_state().status == BotStatus.IN_PROJECT_USER_CONTROL


@pytest.mark.asyncio
async def test_connected_to_in_project_external_control(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    await state_manager.transition(BotStatus.IN_PROJECT_EXTERNAL_CONTROL)
    assert state_manager.get_state().status == BotStatus.IN_PROJECT_EXTERNAL_CONTROL


@pytest.mark.asyncio
async def test_connected_to_idle(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    await state_manager.transition(BotStatus.IDLE)
    assert state_manager.get_state().status == BotStatus.IDLE


@pytest.mark.asyncio
async def test_in_project_user_control_to_connected(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    await state_manager.transition(BotStatus.IN_PROJECT_USER_CONTROL)
    await state_manager.transition(BotStatus.CONNECTED)
    assert state_manager.get_state().status == BotStatus.CONNECTED


@pytest.mark.asyncio
async def test_in_project_external_control_to_connected(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    await state_manager.transition(BotStatus.IN_PROJECT_EXTERNAL_CONTROL)
    await state_manager.transition(BotStatus.CONNECTED)
    assert state_manager.get_state().status == BotStatus.CONNECTED


@pytest.mark.asyncio
async def test_controlling_to_idle(state_manager):
    await state_manager.transition(BotStatus.CONTROLLING)
    await state_manager.transition(BotStatus.IDLE)
    assert state_manager.get_state().status == BotStatus.IDLE


# Invalid transitions
@pytest.mark.asyncio
async def test_invalid_idle_to_in_project_user_control(state_manager):
    with pytest.raises(InvalidTransitionError):
        await state_manager.transition(BotStatus.IN_PROJECT_USER_CONTROL)


@pytest.mark.asyncio
async def test_invalid_connected_to_controlling(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    with pytest.raises(InvalidTransitionError):
        await state_manager.transition(BotStatus.CONTROLLING)


@pytest.mark.asyncio
async def test_invalid_idle_blocked_to_connected(state_manager):
    await state_manager.transition(BotStatus.IDLE_BLOCKED)
    with pytest.raises(InvalidTransitionError):
        await state_manager.transition(BotStatus.CONNECTED)


# State publish on transition
@pytest.mark.asyncio
async def test_state_published_on_transition(config):
    publish_mock = AsyncMock()
    sm = StateManager(config, on_state_publish=publish_mock)
    await sm.transition(BotStatus.CONNECTED)
    publish_mock.assert_awaited_once()


# controlled_by fields
@pytest.mark.asyncio
async def test_set_controlled_by_user(state_manager):
    await state_manager.set_controlled_by_user(123)
    assert state_manager.get_state().controlled_by_user == 123


@pytest.mark.asyncio
async def test_set_controlled_by_bot(state_manager):
    await state_manager.set_controlled_by_bot("bot-2")
    assert state_manager.get_state().controlled_by_bot == "bot-2"


@pytest.mark.asyncio
async def test_set_controlling(state_manager):
    await state_manager.set_controlling("bot-3")
    assert state_manager.get_state().controlling == "bot-3"


# try_claim
@pytest.mark.asyncio
async def test_try_claim_succeeds(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    result = await state_manager.try_claim("gateway-1")
    assert result is True
    assert state_manager.get_state().controlled_by_bot == "gateway-1"


@pytest.mark.asyncio
async def test_try_claim_fails_when_not_connected(state_manager):
    result = await state_manager.try_claim("gateway-1")
    assert result is False


@pytest.mark.asyncio
async def test_try_claim_fails_when_busy(state_manager):
    await state_manager.transition(BotStatus.CONNECTED)
    await state_manager.transition(BotStatus.IN_PROJECT_USER_CONTROL)
    result = await state_manager.try_claim("gateway-1")
    assert result is False


# touch
@pytest.mark.asyncio
async def test_touch_updates_activity(state_manager):
    import time
    old = state_manager.get_state().last_activity_at
    await asyncio.sleep(0.01)
    await state_manager.touch()
    assert state_manager.get_state().last_activity_at > old


# BUSY_STATUSES constant
def test_busy_statuses_contains_correct_statuses():
    assert BotStatus.IN_PROJECT_USER_CONTROL in BUSY_STATUSES
    assert BotStatus.IN_PROJECT_EXTERNAL_CONTROL in BUSY_STATUSES
    assert BotStatus.CONTROLLING in BUSY_STATUSES
    assert BotStatus.IDLE not in BUSY_STATUSES
    assert BotStatus.CONNECTED not in BUSY_STATUSES
