"""Voice transcription via MiniMax Speech Recognition API."""

import tempfile
from typing import Any

import aiohttp
import structlog

logger = structlog.get_logger()

MINIMAX_API_URL = "https://api.minimax.chat/v1/audio/transcriptions"


class VoiceTranscriber:
    """Transcribes voice messages via MiniMax API."""

    def __init__(self, api_key: str | None) -> None:
        self.api_key = api_key

    async def transcribe(self, file_id: str, bot) -> str:
        """Download voice file and transcribe via MiniMax API."""
        if not self.api_key:
            raise RuntimeError("MINIMAX_API_KEY not configured")

        # Download file from Telegram
        file = await bot.get_file(file_id)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".ogg")
        tmp.close()
        try:
            await bot.download_file(file.file_path, tmp.name)
            return await self._call_minimax(tmp.name)
        finally:
            import os
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    async def _call_minimax(self, file_path: str) -> str:
        """Call MiniMax Speech Recognition API."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }
        async with aiohttp.ClientSession() as session:
            with open(file_path, "rb") as f:
                form = aiohttp.FormData()
                form.add_field("file", f, filename="voice.ogg", content_type="audio/ogg")
                form.add_field("model", "speech-01")
                async with session.post(MINIMAX_API_URL, headers=headers, data=form) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        raise RuntimeError(f"MiniMax API error {resp.status}: {text}")
                    data = await resp.json()
                    # MiniMax returns {"text": "..."} or {"data": {"text": "..."}}
                    return data.get("text") or data.get("data", {}).get("text", "")


async def handle_voice_message(message, bot, transcriber, accumulator) -> None:
    """Handle incoming voice message — download, transcribe, accumulate."""
    if not message.voice:
        return

    try:
        text = await transcriber.transcribe(message.voice.file_id, bot)
        if text:
            accumulator.add(message.from_user.id, text)
        else:
            await message.answer("Could not transcribe voice message.")
    except RuntimeError as e:
        if "not configured" in str(e):
            await message.answer("Voice transcription is not configured.")
        else:
            await message.answer(f"Transcription error: {e}")
    except Exception as e:
        logger.exception("voice_transcription_failed", user_id=message.from_user.id, error=str(e))
        await message.answer(f"Could not process voice message: {e}")
