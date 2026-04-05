"""Bot startup and lifecycle management."""

import asyncio
import logging
from functools import partial

import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from src.bot.config import load_config
from src.bot.core.accumulator import MessageAccumulator
from src.bot.core.state import StateManager, BotStatus
from src.bot.handlers.admin import router as admin_router
from src.bot.handlers.commands import router as commands_router
from src.bot.handlers.discovery import router as discovery_router
from src.bot.handlers.gateway import router as gateway_router
from src.bot.handlers.messages import router as messages_router
from src.bot.handlers.worker import router as worker_router
from src.bot.middleware.access import AccessMiddleware
from src.bot.protocols.parser import is_protocol_message
from src.bot.services.opencode import OpenCodeRunner, OpenCodeServer
from src.bot.services.state_chat import StateChatClient
from src.bot.services.streaming import StreamBatcher, TypingKeeper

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


async def on_startup(
    bot: Bot,
    config,
    state_manager: StateManager,
    state_chat: StateChatClient,
    server: OpenCodeServer,
) -> None:
    """Called when bot starts."""
    me = await bot.me()
    logger.info("bot_started", bot_name=me.username, bot_id=config.bot_id)

    # Start OpenCode server
    if config.project_path:
        try:
            await server.start()
            logger.info("opencode_server_ready", url=server.base_url)
        except Exception as e:
            logger.error("opencode_server_failed", error=str(e))

    # Publish state and discover other bots
    if state_chat.chat_id:
        await state_chat.publish_state(state_manager.get_state())
        bots = await state_chat.send_ping(wait_timeout=10.0)
        logger.info("discovery_complete", bots_found=len(bots))
    else:
        logger.warning("state_chat_not_configured", bot_id=config.bot_id)


async def on_shutdown(
    bot: Bot,
    config,
    server: OpenCodeServer,
) -> None:
    """Called when bot shuts down."""
    await server.stop()
    logger.info("bot_stopped", bot_id=config.bot_id)


async def main() -> None:
    """Main entry point."""
    setup_logging()
    config = load_config()

    storage = MemoryStorage()
    bot = Bot(token=config.bot_token)
    dp = Dispatcher(storage=storage)

    # Core services
    accumulator = MessageAccumulator()
    server = OpenCodeServer(config)
    runner = OpenCodeRunner(server, config)
    state_chat = StateChatClient(bot, config)
    state_manager = StateManager(
        config,
        on_state_publish=state_chat.publish_state,
    )

    # Register middleware
    dp.update.middleware(AccessMiddleware(config))

    # Register routers (protocol first, then commands, then messages)
    dp.include_router(commands_router)
    dp.include_router(discovery_router)
    dp.include_router(messages_router)
    dp.include_router(admin_router)
    dp.include_router(worker_router)
    dp.include_router(gateway_router)

    # Inject dependencies into workflow data
    dp.workflow_data.update(
        config=config,
        state_manager=state_manager,
        state_chat=state_chat,
        accumulator=accumulator,
        server=server,
        runner=runner,
    )

    # Register startup/shutdown handlers
    dp.startup.register(
        partial(on_startup, config=config, state_manager=state_manager,
                state_chat=state_chat, server=server)
    )
    dp.shutdown.register(
        partial(on_shutdown, config=config, server=server)
    )

    logger.info("starting_polling", bot_id=config.bot_id)
    try:
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        logger.info("keyboard_interrupt")
    finally:
        await bot.session.close()
