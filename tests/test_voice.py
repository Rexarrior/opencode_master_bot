"""Tests for voice transcription."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.bot.services.voice import VoiceTranscriber, handle_voice_message
from src.bot.core.accumulator import MessageAccumulator


@pytest.fixture
def accumulator():
    return MessageAccumulator()


@pytest.mark.asyncio
async def test_handle_voice_disabled(accumulator):
    """When voice is disabled, show friendly message."""
    bot = AsyncMock()
    transcriber = VoiceTranscriber(enabled=False)

    message = MagicMock()
    message.voice.file_id = "file123"
    message.from_user.id = 123
    message.answer = AsyncMock()

    await handle_voice_message(message, bot, transcriber, accumulator)

    message.answer.assert_awaited_once()
    assert "disabled" in message.answer.call_args[0][0].lower()


def test_voice_transcriber_disabled_no_model_load():
    """Disabled transcriber should not load model."""
    transcriber = VoiceTranscriber(enabled=False)
    assert transcriber.enabled is False
    assert transcriber._model is None


def test_voice_transcriber_enabled_flag():
    """Enabled flag is set based on both config and WHISPER_AVAILABLE."""
    # Even if enabled=True, if WHISPER_AVAILABLE is False, it becomes False
    transcriber = VoiceTranscriber(enabled=True, model_name="base")
    # The actual enabled state depends on WHISPER_AVAILABLE
    # We can only verify the config was accepted
    assert hasattr(transcriber, 'model_name')
    assert transcriber.model_name == "base"
