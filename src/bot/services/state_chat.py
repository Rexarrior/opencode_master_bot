"""State Chat Client — reads/writes state to Telegram group chat."""

import asyncio
import json
from typing import Any

import structlog
from aiogram import Bot

from src.bot.config import BotConfig
from src.bot.core.state import BotState
from src.bot.protocols.messages import (
    STATE_PREFIX,
    STATE_SUFFIX,
    PING,
    BOT_INFO_TEMPLATE,
    CLAIM_CONNECTION_TEMPLATE,
    ACCEPT_CONNECTION_TEMPLATE,
    BREAK_CONNECTION_TEMPLATE,
    BREAK_CONNECTION_ACCEPT_TEMPLATE,
    CONTROL_TEMPLATE,
    CONTROL_RESPONSE_TEMPLATE,
)

logger = structlog.get_logger()


class StateChatClient:
    """Reads/writes state to Telegram group chat."""

    def __init__(self, bot: Bot, config: BotConfig) -> None:
        self.bot = bot
        self.chat_id: int | None = int(config.state_chat_id) if config.state_chat_id else None
        self.config = config
        self._known_bots: dict[str, dict[str, Any]] = {}
        self._ping_lock = asyncio.Lock()

    async def publish_state(self, state: BotState) -> None:
        """Publish state as JSON in chat."""
        if self.chat_id is None:
            return
        json_text = state.model_dump_json()
        message = f"{STATE_PREFIX}{json_text}{STATE_SUFFIX}"
        for chunk in self._split_message(message):
            await self.bot.send_message(self.chat_id, chunk)

    async def send_ping(self, wait_timeout: float = 10.0) -> list[dict[str, Any]]:
        """Send ping, wait for bot_info responses."""
        if self.chat_id is None:
            return []
        async with self._ping_lock:
            return await self._do_ping(wait_timeout)

    async def _do_ping(self, wait_timeout: float) -> list[dict[str, Any]]:
        """Internal ping implementation."""
        await self.bot.send_message(self.chat_id, PING)
        await asyncio.sleep(wait_timeout)
        return list(self._known_bots.values())

    def register_bot_info(self, info: dict[str, Any]) -> None:
        """Called by protocol message handler when bot_info arrives."""
        self._known_bots[info["bot_id"]] = info

    async def send_bot_info(self, state: BotState) -> None:
        """Send full bot info for discovery."""
        info = {
            "bot_id": state.bot_id,
            "bot_name": state.bot_name,
            "project_description": state.project_description,
            "project_path": state.project_path,
            "status": state.status,
            "bot_token_hash": self.config.bot_token_hash,
        }
        msg = BOT_INFO_TEMPLATE.format(json.dumps(info))
        await self.bot.send_message(self.chat_id, msg)

    async def send_claim_connection(self, target_bot_id: str, from_bot_id: str) -> None:
        payload = json.dumps({"target": target_bot_id, "from": from_bot_id})
        msg = CLAIM_CONNECTION_TEMPLATE.format(payload)
        await self.bot.send_message(self.chat_id, msg)

    async def send_accept_connection(self, from_bot_id: str) -> None:
        payload = json.dumps({"from": from_bot_id})
        msg = ACCEPT_CONNECTION_TEMPLATE.format(payload)
        await self.bot.send_message(self.chat_id, msg)

    async def send_break_connection(self, from_bot_id: str) -> None:
        payload = json.dumps({"from": from_bot_id})
        msg = BREAK_CONNECTION_TEMPLATE.format(payload)
        await self.bot.send_message(self.chat_id, msg)

    async def send_break_connection_accept(self, from_bot_id: str) -> None:
        payload = json.dumps({"from": from_bot_id})
        msg = BREAK_CONNECTION_ACCEPT_TEMPLATE.format(payload)
        await self.bot.send_message(self.chat_id, msg)

    async def send_control(self, text: str) -> None:
        msg = CONTROL_TEMPLATE.format(text)
        await self.bot.send_message(self.chat_id, msg)

    async def send_control_response(self, text: str) -> None:
        msg = CONTROL_RESPONSE_TEMPLATE.format(text)
        await self.bot.send_message(self.chat_id, msg)

    def _split_message(self, text: str, limit: int = 4096) -> list[str]:
        """Split message respecting Telegram 4096 char limit."""
        if len(text) <= limit:
            return [text]
        chunks = []
        start = 0
        delimiters = [
            "</--state-->", "</--bot_info-->",
            "</--claim_connection>", "</--accept_connection>",
            "</--break_connection>", "</--break_connection_accept>",
            "</--control-->", "</--control_response-->",
            "<--state-->", "<--bot_info-->",
            "<--claim_connection-->", "<--accept_connection-->",
            "<--break_connection-->", "<--break_connection_accept-->",
            "<--control-->", "<--control_response-->",
        ]
        while start < len(text):
            end = min(start + limit, len(text))
            if end < len(text):
                for delim in delimiters:
                    pos = text.rfind(delim, start, end)
                    if pos > start:
                        end = pos + len(delim)
                        break
            if end <= start:
                end = start + 1
            chunks.append(text[start:end])
            start = end
        return chunks
