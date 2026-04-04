"""Tests for state manager stub."""

from src.bot.core.state import BotState, StateManager
from src.bot.config import BotConfig


def test_state_defaults_to_idle(config):
    sm = StateManager(config)
    state = sm.get_state()
    assert state.status == "idle"
    assert state.controlled_by_user is None
    assert state.controlled_by_bot is None
    assert state.controlling is None


def test_state_has_bot_id(config):
    sm = StateManager(config)
    state = sm.get_state()
    assert state.bot_id == config.bot_id
