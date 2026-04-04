"""Shared test fixtures."""

import pytest
from src.bot.config import BotConfig


@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        bot_name="Test Bot",
        project_path="/tmp/test-project",
        allowed_users=[123, 456],
        allowed_chats={"-1001234567890"},
        state_chat_id=-1009998887776,
    )


@pytest.fixture
def config_no_state():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        allowed_users=[123],
    )


@pytest.fixture
def config_name_only():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        state_chat_name="my_state_chat",
        allowed_users=[123],
    )
