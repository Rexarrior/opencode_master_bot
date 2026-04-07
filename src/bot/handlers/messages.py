"""Message handlers — text and voice messages."""

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from src.bot.config import BotConfig
from src.bot.core.accumulator import MessageAccumulator
from src.bot.core.state import StateManager, BotStatus
from src.bot.protocols.parser import parse_protocol_messages, is_protocol_message
from src.bot.services.streaming import StreamBatcher, TypingKeeper
from src.bot.services.opencode import OpenCodeRunner

router = Router(name="messages")


@router.message(lambda m: m.text and not m.text.startswith("/"))
async def handle_text_message(message: Message, accumulator: MessageAccumulator, state_manager: StateManager) -> None:
    """Handle regular text messages — accumulate them."""
    text = message.text or ""
    # Check for protocol messages
    if is_protocol_message(text):
        msgs = parse_protocol_messages(text)
        # If purely protocol, don't accumulate
        stripped = text
        for m in msgs:
            stripped = stripped.replace(f"<--{m.type}-->{m.payload or ''}</--{m.type}-->", "")
        if stripped.strip():
            accumulator.add(message.from_user.id, stripped.strip())
        return
    accumulator.add(message.from_user.id, text)


@router.message(Command("do"))
async def cmd_do(
    message: Message,
    accumulator: MessageAccumulator,
    state_manager: StateManager,
    runner: OpenCodeRunner,
    config: BotConfig,
) -> None:
    """Execute accumulated prompt."""
    user_id = message.from_user.id if message.from_user else 0
    if accumulator.is_empty(user_id):
        await message.answer("No accumulated prompt. Send a message first, then /do.")
        return
    
    prompt = accumulator.get_and_clear(user_id)
    state = state_manager.get_state()
    
    if state.status == BotStatus.CONNECTED:
        await state_manager.set_controlled_by_user(user_id)
        await state_manager.transition(BotStatus.IN_PROJECT_USER_CONTROL)
        
        sent = await message.answer("⏳ Running OpenCode...")
        
        # Streaming: batch output every 5s, show typing
        batcher = StreamBatcher(
            send_fn=lambda text: message.answer(f"⚙️ {text}"),
            interval=5.0,
        )
        keeper = TypingKeeper(message.bot, message.chat.id)
        
        async def on_chunk(text: str) -> None:
            await batcher.add(text)
        
        try:
            await batcher.start()
            await keeper.start()
            result = await runner.run(
                prompt,
                on_chunk=on_chunk,
                continue_session=accumulator.should_continue_session(user_id),
                timeout=config.session_timeout,
            )
            accumulator.mark_session_active(user_id)
            await batcher.flush_and_stop()
            await message.answer("✅ Done")
        except Exception as e:
            await batcher.flush_and_stop()
            await message.answer(f"❌ Error: {e}")
        finally:
            await keeper.stop()
            await state_manager.transition(BotStatus.CONNECTED)
            await state_manager.set_controlled_by_user(None)
    elif state.status == BotStatus.CONTROLLING:
        # Forward to worker via control channel
        await message.answer(f"Forwarding to worker...\n\nPrompt: {prompt[:200]}")
        # In full implementation: state_chat.send_control(prompt)
    else:
        await message.answer("Connect to a project first with /connect.")


@router.message(Command("new"))
async def cmd_new(message: Message, accumulator: MessageAccumulator) -> None:
    """Clear buffer and start fresh session."""
    accumulator.clear_all(message.from_user.id)
    await message.answer("Buffer cleared. Fresh session will be started on next /do.")


@router.message(Command("repeat"))
async def cmd_repeat(message: Message, accumulator: MessageAccumulator) -> None:
    """Retry the last prompt."""
    user_id = message.from_user.id
    last_prompt = accumulator.get_last_prompt(user_id)
    if not last_prompt:
        await message.answer("No previous prompt to repeat.")
        return
    accumulator.add(user_id, last_prompt)
    await message.answer(f"Repeating last prompt:\n\n{last_prompt[:200]}")


@router.message(lambda m: m.voice is not None)
async def handle_voice(message, bot, config: BotConfig, accumulator: MessageAccumulator) -> None:
    """Handle voice messages — transcribe and accumulate."""
    from src.bot.services.voice import handle_voice_message, VoiceTranscriber

    transcriber = VoiceTranscriber(enabled=config.voice_enabled, model_name=config.whisper_model)
    await handle_voice_message(message, bot, transcriber, accumulator)
