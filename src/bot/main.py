"""Bot startup and lifecycle management."""

import asyncio
import logging

import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from src.bot.config import load_config
from src.bot.handlers.commands import router as commands_router
from src.bot.middleware.access import AccessMiddleware


logger = structlog.get_logger()


def setup_logging() -> None:
    """Configure structured logging."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


async def on_startup(bot: Bot, config) -> None:
    """Called when bot starts."""
    me = await bot.me()
    logger.info("bot_started", bot_name=me.username, bot_id=config.bot_id)
    if not config.state_chat_id and not config.state_chat_name:
        logger.warning("state_chat_not_configured", bot_id=config.bot_id)
    elif config.state_chat_name and not config.state_chat_id:
        logger.warning("state_chat_name_only", note="Bot can receive but NOT send messages to state chat without numeric STATE_CHAT_ID")


async def on_shutdown(bot: Bot, config) -> None:
    """Called when bot shuts down."""
    logger.info("bot_stopped", bot_id=config.bot_id)


async def main() -> None:
    """Main entry point."""
    setup_logging()
    config = load_config()

    storage = MemoryStorage()
    bot = Bot(token=config.bot_token)
    dp = Dispatcher(storage=storage)

    # Register middleware
    dp.update.middleware(AccessMiddleware(config))

    # Register routers
    dp.include_router(commands_router)

    # Register startup/shutdown handlers
    dp.startup.register(lambda bot: on_startup(bot, config))
    dp.shutdown.register(lambda bot: on_shutdown(bot, config))

    logger.info("starting_polling", bot_id=config.bot_id)
    try:
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        logger.info("keyboard_interrupt")
    finally:
        await bot.session.close()
