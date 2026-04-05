"""Shared test fixtures."""

import pytest
from pydantic_settings import SettingsConfigDict
from src.bot.config import BotConfig


class TestConfig(BotConfig):
    """BotConfig that doesn't read .env file."""
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


@pytest.fixture(autouse=True)
def isolate_env(monkeypatch):
    """Prevent tests from reading env vars that might interfere."""
    for key in [
        "BOT_TOKEN", "BOT_ID", "BOT_TOKEN_HASH", "BOT_NAME",
        "PROJECT_DESCRIPTION", "PROJECT_PATH", "STATE_CHAT_ID",
        "STATE_CHAT_NAME", "OPENCODE_PATH", "MINIMAX_API_KEY",
        "SESSION_TIMEOUT", "ALLOWED_USERS", "ALLOWED_CHATS",
    ]:
        monkeypatch.delenv(key, raising=False)


def _test_config(**kwargs):
    """Create BotConfig without reading .env file."""
    return TestConfig(**kwargs)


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
