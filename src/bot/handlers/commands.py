"""Command handlers — /start, /connect, /disconnect."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import CommandStart, Command

from src.bot.core.state import StateManager, BotStatus
from src.bot.services.state_chat import StateChatClient
from src.bot.core.accumulator import MessageAccumulator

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


@router.message(Command("connect"))
async def cmd_connect(message: Message, state_manager: StateManager, state_chat: StateChatClient, accumulator: MessageAccumulator) -> None:
    """Connect to own project or another bot's project."""
    state = state_manager.get_state()
    if state.status not in (BotStatus.IDLE, BotStatus.IDLE_BLOCKED):
        await message.answer("Already connected or controlling. Use /disconnect first.")
        return

    # Extract bot_id from command args
    parts = (message.text or "").split(maxsplit=1)
    args = parts[1].strip() if len(parts) > 1 else ""
    
    if not args:
        # Connect to own project
        if not state_manager._config.project_path:
            await message.answer("PROJECT_PATH not configured.")
            return
        await state_manager.transition(BotStatus.CONNECTED)
        await state_chat.publish_state(state)
        await message.answer("Connected to own project. Send messages, then /do to execute.")
    else:
        # Connect to another bot
        if state_chat.chat_id is None:
            await message.answer("State chat is not configured.")
            return
        await message.answer(f"Connecting to {args}...")
        await state_chat.send_claim_connection(args, state_manager._config.bot_id)
        # In full implementation: wait for accept with timeout
        await message.answer("Connection request sent. Waiting for response...")


@router.message(Command("disconnect"))
async def cmd_disconnect(message: Message, state_manager: StateManager, state_chat: StateChatClient, accumulator: MessageAccumulator) -> None:
    """Disconnect from project or stop controlling."""
    state = state_manager.get_state()
    user_id = message.from_user.id if message.from_user else 0
    accumulator.clear_all(user_id)
    
    if state.status == BotStatus.CONNECTED:
        await state_manager.transition(BotStatus.IDLE)
        await state_chat.publish_state(state)
        await message.answer("Disconnected from project.")
    elif state.status == BotStatus.CONTROLLING:
        # Send disconnect to worker
        await state_chat.send_control("/disconnect")
        await state_chat.send_break_connection(state.controlling or "")
        await state_manager.set_controlling(None)
        await state_manager.transition(BotStatus.IDLE)
        await state_chat.publish_state(state)
        await message.answer("Disconnected from remote bot.")
    elif state.status in (BotStatus.IN_PROJECT_USER_CONTROL, BotStatus.IN_PROJECT_EXTERNAL_CONTROL):
        # Kill runner and go to connected
        await state_manager.transition(BotStatus.CONNECTED)
        await state_manager.set_controlled_by_user(None)
        await state_manager.set_controlled_by_bot(None)
        await state_chat.publish_state(state)
        await message.answer("Task stopped. Still connected to project.")
    else:
        await message.answer("Not connected to anything.")
