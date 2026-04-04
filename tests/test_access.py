"""Tests for access control middleware."""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from aiogram.types import Update, Message, User, Chat
from src.bot.middleware.access import AccessMiddleware


def _make_update(chat_type="private", chat_id=12345, user_id=123, chat_username=None):
    """Create a real Update with a message."""
    user = User(id=user_id, is_bot=False, first_name="Test")
    chat = Chat(id=chat_id, type=chat_type, username=chat_username)
    message = Message(message_id=1, date=datetime.now(timezone.utc), chat=chat, from_user=user)
    return Update(update_id=1, message=message)


@pytest.fixture
def handler():
    return AsyncMock()


@pytest.mark.asyncio
async def test_whitelisted_user_private_chat(config, handler):
    mw = AccessMiddleware(config)
    update = _make_update(chat_type="private", user_id=123)
    await mw(handler, update, {})
    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_non_whitelisted_user_private_chat(config, handler):
    mw = AccessMiddleware(config)
    update = _make_update(chat_type="private", user_id=999)
    await mw(handler, update, {})
    handler.assert_not_awaited()


@pytest.mark.asyncio
async def test_any_user_state_chat_by_id(config, handler):
    mw = AccessMiddleware(config)
    update = _make_update(chat_type="supergroup", chat_id=-1009998887776, user_id=999)
    await mw(handler, update, {})
    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_any_user_allowed_group_chat(config, handler):
    mw = AccessMiddleware(config)
    update = _make_update(chat_type="group", chat_id=-1001234567890, user_id=999)
    await mw(handler, update, {})
    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_unknown_group_chat_blocked(config, handler):
    mw = AccessMiddleware(config)
    update = _make_update(chat_type="group", chat_id=-1001111111111, user_id=999)
    await mw(handler, update, {})
    handler.assert_not_awaited()


@pytest.mark.asyncio
async def test_state_chat_by_name_allowed(config_name_only, handler):
    mw = AccessMiddleware(config_name_only)
    update = _make_update(chat_type="supergroup", chat_id=12345, user_id=999, chat_username="my_state_chat")
    await mw(handler, update, {})
    handler.assert_awaited_once()


@pytest.mark.asyncio
async def test_state_chat_by_name_wrong_name(config_name_only, handler):
    mw = AccessMiddleware(config_name_only)
    update = _make_update(chat_type="supergroup", chat_id=12345, user_id=999, chat_username="other_chat")
    await mw(handler, update, {})
    handler.assert_not_awaited()


@pytest.mark.asyncio
async def test_channel_update_blocked(config, handler):
    mw = AccessMiddleware(config)
    update = _make_update(chat_type="channel", user_id=999)
    await mw(handler, update, {})
    handler.assert_not_awaited()
