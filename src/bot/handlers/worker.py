"""Worker mode — handling control messages from Gateway bots."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from src.bot.core.state import StateManager, BotStatus
from src.bot.core.accumulator import MessageAccumulator
from src.bot.services.state_chat import StateChatClient
from src.bot.services.opencode import OpenCodeRunner, OpenCodeServer

router = Router(name="worker")


async def handle_control_message(
    text: str,
    state_manager: StateManager,
    accumulator: MessageAccumulator,
    state_chat: StateChatClient,
    runner: OpenCodeRunner,
) -> None:
    """Handle incoming control message from Gateway."""
    state = state_manager.get_state()
    
    if text == "/disconnect":
        await state_chat.send_control_response("accept")
        await state_manager.transition(BotStatus.CONNECTED)
        await state_manager.set_controlled_by_bot(None)
        return
    
    if text == "/new":
        accumulator.clear_all(state.controlled_by_bot or 0)
        await state_chat.send_control_response("buffer cleared")
        return
    
    if text == "/repeat":
        last_prompt = accumulator.get_last_prompt(state.controlled_by_bot or 0)
        if last_prompt:
            accumulator.add(state.controlled_by_bot or 0, last_prompt)
            await state_chat.send_control_response(f"repeating: {last_prompt[:100]}")
        else:
            await state_chat.send_control_response("no previous prompt")
        return
    
    # Regular text — accumulate
    accumulator.add(state.controlled_by_bot or 0, text)


async def execute_control_task(
    state_manager: StateManager,
    accumulator: MessageAccumulator,
    state_chat: StateChatClient,
    runner: OpenCodeRunner,
) -> None:
    """Execute accumulated prompt and stream results back."""
    state = state_manager.get_state()
    user_id = state.controlled_by_bot or 0
    prompt = accumulator.get_and_clear(user_id)
    
    if not prompt:
        await state_chat.send_control_response("No prompt to execute.")
        return
    
    await state_manager.transition(BotStatus.IN_PROJECT_EXTERNAL_CONTROL)
    
    async def on_chunk(text: str) -> None:
        await state_chat.send_control_response(text)
    
    try:
        result = await runner.run(
            prompt,
            on_chunk=on_chunk,
            continue_session=accumulator.should_continue_session(user_id),
        )
        accumulator.mark_session_active(user_id)
        await state_chat.send_control_response(f"\n\n✅ Done")
    except Exception as e:
        await state_chat.send_control_response(f"\n\n❌ Error: {e}")
    finally:
        await state_manager.transition(BotStatus.CONNECTED)
        await state_manager.set_controlled_by_bot(None)
