"""Voice transcription via local Whisper."""

import tempfile
import os
import structlog

logger = structlog.get_logger()

# faster-whisper is preferred for production use
try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    logger.warning("faster-whisper not installed, voice transcription disabled")


class VoiceTranscriber:
    """Transcribes voice messages using local Whisper."""

    def __init__(self, enabled: bool, model_name: str = "base") -> None:
        self.enabled = enabled and WHISPER_AVAILABLE
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        """Lazy-load Whisper model."""
        if not self.enabled:
            raise RuntimeError("Voice transcription is disabled")
        if self._model is None:
            logger.info("loading_whisper_model", model=self.model_name)
            self._model = WhisperModel(self.model_name, compute_type="float16")
        return self._model

    async def transcribe(self, file_path: str) -> str:
        """Transcribe audio file using Whisper."""
        if not self.enabled:
            raise RuntimeError("Voice transcription is disabled")

        model = self._get_model()
        segments, _ = model.transcribe(file_path, beam_size=5)
        text = "".join(seg.text for seg in segments)
        return text.strip()


async def handle_voice_message(message, bot, transcriber: VoiceTranscriber, accumulator) -> None:
    """Handle incoming voice message — download, transcribe, accumulate."""
    if not message.voice:
        return

    if not transcriber.enabled:
        await message.answer("Voice transcription is disabled.")
        return

    tmp_path = None
    try:
        # Download voice file
        file = await bot.get_file(message.voice.file_id)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".ogg")
        tmp_path = tmp.name
        tmp.close()
        await bot.download_file(file.file_path, tmp_path)

        # Transcribe
        text = await transcriber.transcribe(tmp_path)
        if text:
            accumulator.add(message.from_user.id, text)
            await message.answer(f"🎤 Transcribed: {text[:200]}")
        else:
            await message.answer("Could not transcribe voice message.")
    except RuntimeError as e:
        await message.answer(f"Transcription error: {e}")
    except Exception:
        logger.exception("voice_transcription_failed", user_id=message.from_user.id)
        await message.answer("Could not process voice message.")
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
