"""Shared test fixtures."""

import os
import pytest
from src.bot.config import BotConfig


@pytest.fixture(autouse=True)
def isolate_env(monkeypatch):
    """Prevent tests from reading the real .env file."""
    # Clear any env vars that might interfere
    for key in [
        "BOT_TOKEN", "BOT_ID", "BOT_TOKEN_HASH", "BOT_NAME",
        "PROJECT_DESCRIPTION", "PROJECT_PATH", "STATE_CHAT_ID",
        "STATE_CHAT_NAME", "OPENCODE_PATH", "MINIMAX_API_KEY",
        "SESSION_TIMEOUT", "ALLOWED_USERS", "ALLOWED_CHATS",
    ]:
        monkeypatch.delenv(key, raising=False)


def _test_config(**kwargs):
    """Create BotConfig without reading .env file."""
    return BotConfig.model_validate(kwargs)


@pytest.fixture
def config():
    return _test_config(
        bot_token="test:token",
        bot_id="test-bot-1",
        bot_name="Test Bot",
        project_path="/tmp/test-project",
        allowed_users="123, 456",
        allowed_chats="-1001234567890",
        state_chat_id="-1009998887776",
    )


@pytest.fixture
def config_no_state():
    return _test_config(
        bot_token="test:token",
        bot_id="test-bot-1",
        allowed_users="123",
    )


@pytest.fixture
def config_name_only():
    return _test_config(
        bot_token="test:token",
        bot_id="test-bot-1",
        state_chat_name="my_state_chat",
        allowed_users="123",
    )
