"""Command handlers — /start, /do, /new, /repeat, /disconnect, /connect."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import CommandStart, Command

router = Router(name="commands")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """Send available commands list."""
    text = (
        "🤖 <b>OpenCode Bot</b>\n\n"
        "Available commands:\n"
        "/do — Execute accumulated prompt in OpenCode\n"
        "/new — Clear buffer and start fresh session\n"
        "/repeat — Retry the last prompt\n"
        "/disconnect — Exit project connection mode\n"
        "/connect [BOT] — Connect to own or another bot's project\n"
        "/list_bots — Show all bots in state chat\n"
        "/list_projects — Show all projects\n"
        "/force_disconnect — Break connection without waiting\n"
        "/clear_state — Reset state completely (emergency)"
    )
    await message.answer(text)
