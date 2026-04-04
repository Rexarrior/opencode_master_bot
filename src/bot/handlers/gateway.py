"""Gateway mode — forwarding user messages to Worker bot."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from src.bot.core.state import StateManager, BotStatus
from src.bot.core.accumulator import MessageAccumulator
from src.bot.services.state_chat import StateChatClient
from src.bot.services.streaming import StreamBatcher, TypingKeeper

router = Router(name="gateway")


async def handle_gateway_do(
    message: Message,
    state_manager: StateManager,
    accumulator: MessageAccumulator,
    state_chat: StateChatClient,
) -> None:
    """Forward accumulated prompt to Worker via control channel."""
    state = state_manager.get_state()
    if state.status != BotStatus.CONTROLLING:
        await message.answer("Not controlling any bot.")
        return
    
    user_id = message.from_user.id
    prompt = accumulator.get_and_clear(user_id)
    if not prompt:
        await message.answer("No accumulated prompt.")
        return
    
    worker_name = state.controlling or "unknown"
    await message.answer(f"<connected to {worker_name}> Running task...")
    
    # Send to worker
    await state_chat.send_control(prompt)
    # In full implementation: stream responses back with prefix
