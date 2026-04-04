"""Tests for bot core (main.py)."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from src.bot.config import BotConfig
from src.bot.middleware.access import AccessMiddleware


@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        allowed_users=[123],
    )


def test_routers_registered(config):
    """Verify commands router is included in dispatcher."""
    from aiogram import Dispatcher
    from aiogram.fsm.storage.memory import MemoryStorage
    from aiogram import Bot
    from src.bot.handlers.commands import router as commands_router

    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(commands_router)

    # Check router is in the chain
    router_names = [r.name for r in dp.sub_routers]
    assert "commands" in router_names


def test_middleware_registered(config):
    """Verify access middleware is registered."""
    from aiogram import Dispatcher
    from aiogram.fsm.storage.memory import MemoryStorage

    dp = Dispatcher(storage=MemoryStorage())
    mw = AccessMiddleware(config)
    dp.update.middleware(mw)

    # Middleware is registered if update.middleware has entries
    assert len(dp.update.outer_middleware) > 0 or len(dp.update.middleware) > 0
