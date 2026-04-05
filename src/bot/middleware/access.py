"""Access control middleware — Phase 1 (whitelist/group chat check)."""

from typing import Any, Callable, Awaitable
import structlog

from aiogram import BaseMiddleware
from aiogram.types import Update, Message

from src.bot.config import BotConfig

logger = structlog.get_logger()


class AccessMiddleware(BaseMiddleware):
    """Phase 1: Check whitelist and group chat access."""

    def __init__(self, config: BotConfig) -> None:
        self.config = config

    async def __call__(
        self,
        handler: Callable[[Any, dict[str, Any]], Awaitable[Any]],
        event: Any,
        data: dict[str, Any],
    ) -> Any:
        """Filter updates by access rules."""
        if not isinstance(event, Update):
            return await handler(event, data)

        message: Message | None = event.message or event.edited_message
        if message is None and event.callback_query is not None:
            cbq_msg = event.callback_query.message
            if cbq_msg is not None and hasattr(cbq_msg, "chat"):
                message = cbq_msg  # type: ignore[assignment]

        if message is None:
            return await handler(event, data)

        chat_type = message.chat.type
        chat_id = message.chat.id
        user_id = message.from_user.id if message.from_user else None

        if user_id is None:
            return  # No user, skip

        if chat_type == "private":
            # If allowed_users is empty, allow everyone (dev mode)
            if self.config.allowed_users_list and user_id not in self.config.allowed_users_list:
                logger.debug("access_denied_private", user_id=user_id, chat_id=chat_id)
                return  # Skip — no response
            return await handler(event, data)

        if chat_type in ("group", "supergroup"):
            # Check if this is the state chat
            if self.config.state_chat_id_int and str(chat_id) == str(self.config.state_chat_id_int):
                return await handler(event, data)
            if (
                not self.config.state_chat_id_int
                and self.config.state_chat_name_str
                and message.chat.username == self.config.state_chat_name_str
            ):
                return await handler(event, data)
            # Check if it's an allowed group chat
            if str(chat_id) in self.config.allowed_chats_set:
                return await handler(event, data)
            logger.debug("access_denied_group", user_id=user_id, chat_id=chat_id)
            return  # Skip

        # Channel/other — skip
        logger.debug("access_denied_unknown", chat_type=chat_type, chat_id=chat_id)
        return
