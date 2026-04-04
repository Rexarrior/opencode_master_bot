"""Discovery handlers — /list_bots, /list_projects."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from src.bot.services.state_chat import StateChatClient
from src.bot.core.state import StateManager

router = Router(name="discovery")


@router.message(Command("list_bots"))
async def cmd_list_bots(message: Message, state_manager: StateManager, state_chat: StateChatClient) -> None:
    """List all known bots in state chat."""
    if state_chat.chat_id is None:
        await message.answer("State chat is not configured.")
        return
    bots = await state_chat.send_ping(wait_timeout=10.0)
    if not bots:
        await message.answer("No other bots found in state chat.")
        return
    lines = [f"🤖 **{b['bot_name']}** (`{b['bot_id']}`) — {b['status']}" for b in bots]
    await message.answer("Bots in state chat:\n" + "\n".join(lines))


@router.message(Command("list_projects"))
async def cmd_list_projects(message: Message, state_manager: StateManager, state_chat: StateChatClient) -> None:
    """List all projects with bot info."""
    if state_chat.chat_id is None:
        await message.answer("State chat is not configured.")
        return
    bots = await state_chat.send_ping(wait_timeout=10.0)
    projects = [b for b in bots if b.get("project_path")]
    if not projects:
        await message.answer("No projects found.")
        return
    lines = [f"📁 **{p['project_description'] or p['project_path']}** — {p['bot_name']} ({p['status']})" for p in projects]
    await message.answer("Projects:\n" + "\n".join(lines))
