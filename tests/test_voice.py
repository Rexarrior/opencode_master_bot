"""Tests for voice transcription."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
import json

from src.bot.services.voice import VoiceTranscriber, handle_voice_message
from src.bot.core.accumulator import MessageAccumulator


@pytest.fixture
def transcriber():
    return VoiceTranscriber(api_key="test-key")


@pytest.fixture
def transcriber_no_key():
    return VoiceTranscriber(api_key=None)


@pytest.fixture
def accumulator():
    return MessageAccumulator()


@pytest.mark.asyncio
async def test_transcribe_no_api_key(transcriber_no_key):
    """Should raise RuntimeError when no API key."""
    bot = AsyncMock()
    with pytest.raises(RuntimeError, match="not configured"):
        await transcriber_no_key.transcribe("file123", bot)


@pytest.mark.asyncio
async def test_handle_voice_success(accumulator):
    """Successful transcription should add text to accumulator."""
    bot = AsyncMock()
    transcriber = VoiceTranscriber(api_key="test-key")

    # Mock transcribe to avoid Windows temp file issues
    transcriber.transcribe = AsyncMock(return_value="hello world")

    message = MagicMock()
    message.voice.file_id = "file123"
    message.from_user.id = 123
    message.answer = AsyncMock()

    await handle_voice_message(message, bot, transcriber, accumulator)

    assert accumulator.get_and_clear(123) == "hello world"


@pytest.mark.asyncio
async def test_handle_voice_api_error(accumulator):
    """API error should show user-friendly message."""
    bot = AsyncMock()
    transcriber = VoiceTranscriber(api_key="test-key")

    # Mock transcribe to raise RuntimeError
    transcriber.transcribe = AsyncMock(side_effect=RuntimeError("MiniMax API error 500: Internal error"))

    message = MagicMock()
    message.voice.file_id = "file123"
    message.from_user.id = 123
    message.answer = AsyncMock()

    await handle_voice_message(message, bot, transcriber, accumulator)

    message.answer.assert_awaited_once()
    assert "error" in message.answer.call_args[0][0].lower()


@pytest.mark.asyncio
async def test_handle_voice_no_config(accumulator):
    """When no API key configured, show friendly message."""
    bot = AsyncMock()
    transcriber = VoiceTranscriber(api_key=None)

    message = MagicMock()
    message.voice.file_id = "file123"
    message.from_user.id = 123
    message.answer = AsyncMock()

    await handle_voice_message(message, bot, transcriber, accumulator)

    message.answer.assert_awaited_once()
    assert "not configured" in message.answer.call_args[0][0].lower()
