"""Admin handlers — /clear_state, /force_disconnect."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from src.bot.core.state import StateManager, BotStatus
from src.bot.core.accumulator import MessageAccumulator
from src.bot.services.state_chat import StateChatClient

router = Router(name="admin")


@router.message(Command("clear_state"))
async def cmd_clear_state(message: Message, state_manager: StateManager, accumulator: MessageAccumulator, state_chat: StateChatClient) -> None:
    """Reset state completely and publish clean state."""
    state = state_manager.get_state()
    accumulator.clear_all(message.from_user.id)
    await state_manager.transition(BotStatus.IDLE)
    await state_manager.set_controlled_by_user(None)
    await state_manager.set_controlled_by_bot(None)
    await state_manager.set_controlling(None)
    await state_chat.publish_state(state)
    await message.answer("State cleared.")


@router.message(Command("force_disconnect"))
async def cmd_force_disconnect(message: Message, state_manager: StateManager, accumulator: MessageAccumulator, state_chat: StateChatClient) -> None:
    """Break connection without waiting for response."""
    state = state_manager.get_state()
    accumulator.clear_all(message.from_user.id)
    
    if state.status == BotStatus.CONTROLLING:
        await state_chat.send_break_connection(state.controlling or "")
        await state_manager.set_controlling(None)
    elif state.status in (BotStatus.IN_PROJECT_USER_CONTROL, BotStatus.IN_PROJECT_EXTERNAL_CONTROL):
        # Kill runner would happen here in full implementation
        pass
    
    await state_manager.set_controlled_by_user(None)
    await state_manager.set_controlled_by_bot(None)
    await state_manager.transition(BotStatus.IDLE)
    await state_chat.publish_state(state)
    await message.answer("Connection force closed.")
