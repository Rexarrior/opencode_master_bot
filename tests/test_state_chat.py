"""Tests for StateChatClient."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock

from src.bot.services.state_chat import StateChatClient
from src.bot.core.state import BotState, BotStatus
from src.bot.config import BotConfig


@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        state_chat_id="-1009998887776",
        bot_token_hash="abc123",
    )


@pytest.fixture
def mock_bot():
    bot = AsyncMock()
    bot.send_message = AsyncMock()
    return bot


@pytest.fixture
def client(mock_bot, config):
    return StateChatClient(mock_bot, config)


@pytest.fixture
def state(config):
    return BotState(
        bot_id=config.bot_id,
        bot_name=config.bot_name,
        project_path=config.project_path,
    )


@pytest.mark.asyncio
async def test_publish_state_format(client, mock_bot, state):
    await client.publish_state(state)
    mock_bot.send_message.assert_awaited_once()
    call_args = mock_bot.send_message.call_args[0]
    assert call_args[0] == -1009998887776
    assert "<--state-->" in call_args[1]
    assert "</--state-->" in call_args[1]


@pytest.mark.asyncio
async def test_publish_state_no_chat_id(config, mock_bot, state):
    config._state_chat_id_int = None
    client = StateChatClient(mock_bot, config)
    await client.publish_state(state)
    mock_bot.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_send_bot_info_format(client, mock_bot, state):
    await client.send_bot_info(state)
    mock_bot.send_message.assert_awaited_once()
    call_args = mock_bot.send_message.call_args[0]
    assert "<--bot_info-->" in call_args[1]
    assert "</--bot_info-->" in call_args[1]
    payload = call_args[1].replace("<--bot_info-->", "").replace("</--bot_info-->", "")
    data = json.loads(payload)
    assert data["bot_id"] == "test-bot-1"
    assert data["bot_token_hash"] == "abc123"


@pytest.mark.asyncio
async def test_send_claim_connection(client, mock_bot):
    await client.send_claim_connection("worker-1", "gateway-1")
    call_args = mock_bot.send_message.call_args[0]
    assert "<--claim_connection-->" in call_args[1]
    payload = call_args[1].split("<--claim_connection-->")[1].split("</--claim_connection-->")[0]
    data = json.loads(payload)
    assert data["target"] == "worker-1"
    assert data["from"] == "gateway-1"


@pytest.mark.asyncio
async def test_send_control(client, mock_bot):
    await client.send_control("fix the bug")
    call_args = mock_bot.send_message.call_args[0]
    assert "<--control-->fix the bug</--control-->" == call_args[1]


@pytest.mark.asyncio
async def test_send_control_response(client, mock_bot):
    await client.send_control_response("done")
    call_args = mock_bot.send_message.call_args[0]
    assert "<--control_response-->done</--control_response-->" == call_args[1]


def test_register_bot_info(client):
    info = {"bot_id": "b2", "status": "idle"}
    client.register_bot_info(info)
    assert client._known_bots["b2"] == info


def test_split_message_short():
    from src.bot.services.state_chat import StateChatClient
    client = StateChatClient(AsyncMock(), MagicMock())
    result = client._split_message("short text")
    assert result == ["short text"]


def test_split_message_long():
    from src.bot.services.state_chat import StateChatClient
    client = StateChatClient(AsyncMock(), MagicMock())
    long_text = "A" * 5000
    result = client._split_message(long_text)
    assert len(result) > 1
    assert "".join(result) == long_text
