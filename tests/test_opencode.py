"""Tests for OpenCode server and runner."""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from src.bot.config import BotConfig
from src.bot.services.opencode import (
    OpenCodeServer,
    OpenCodeRunner,
    OpenCodeError,
    strip_ansi,
)


@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        opencode_path="opencode",
        project_path="/tmp/test",
    )


def test_strip_ansi():
    assert strip_ansi("\x1b[31mred\x1b[0m") == "red"
    assert strip_ansi("plain text") == "plain text"


@pytest.mark.asyncio
async def test_runner_parses_json_events(config):
    """Runner correctly parses text events and calls on_chunk."""
    server = MagicMock()
    server.base_url = "http://127.0.0.1:8080"

    runner = OpenCodeRunner(server, config)

    # Simulate NDJSON output
    events = [
        json.dumps({"type": "step_start", "step": "think"}),
        json.dumps({"type": "text", "part": {"text": "Hello"}}),
        json.dumps({"type": "text", "part": {"text": " world"}}),
        json.dumps({"type": "step_finish"}),
        "non-json line",
    ]
    output = "\n".join(events).encode() + b"\n"

    chunks = []
    async def on_chunk(text):
        chunks.append(text)

    # Mock subprocess
    mock_process = AsyncMock()
    mock_process.stdout = _async_iter([output])
    mock_process.returncode = 0
    mock_process.wait = AsyncMock()

    with patch("asyncio.create_subprocess_exec", return_value=mock_process):
        result = await runner.run("test prompt", on_chunk)

    assert result == "Hello world"
    assert chunks == ["Hello", " world"]


@pytest.mark.asyncio
async def test_runner_passes_continue_flag(config):
    """Runner passes --continue when continue_session=True."""
    server = MagicMock()
    server.base_url = "http://127.0.0.1:8080"
    runner = OpenCodeRunner(server, config)

    mock_process = AsyncMock()
    mock_process.stdout = _async_iter([b'{"type":"text","part":{"text":"ok"}}\n'])
    mock_process.returncode = 0
    mock_process.wait = AsyncMock()

    captured_args = []

    async def mock_exec(*args, **kwargs):
        captured_args.append(args)
        return mock_process

    async def on_chunk(t):
        pass

    with patch("asyncio.create_subprocess_exec", mock_exec):
        await runner.run("test", on_chunk, continue_session=True)

    assert "--continue" in captured_args[0]


@pytest.mark.asyncio
async def test_runner_nonzero_exit_raises(config):
    """Runner raises OpenCodeError on non-zero exit code."""
    server = MagicMock()
    server.base_url = "http://127.0.0.1:8080"
    runner = OpenCodeRunner(server, config)

    mock_process = AsyncMock()
    mock_process.stdout = _async_iter([b"error\n"])
    mock_process.returncode = 1
    mock_process.wait = AsyncMock()

    with patch("asyncio.create_subprocess_exec", return_value=mock_process):
        with pytest.raises(OpenCodeError):
            await runner.run("test", lambda t: None)


@pytest.mark.asyncio
async def test_runner_handles_non_json_lines(config):
    """Runner ignores non-JSON lines gracefully."""
    server = MagicMock()
    server.base_url = "http://127.0.0.1:8080"
    runner = OpenCodeRunner(server, config)

    output = b"model name\nnot json\n{\"type\":\"text\",\"part\":{\"text\":\"ok\"}}\n"

    chunks = []
    async def on_chunk(text):
        chunks.append(text)

    mock_process = AsyncMock()
    mock_process.stdout = _async_iter([output])
    mock_process.returncode = 0
    mock_process.wait = AsyncMock()

    with patch("asyncio.create_subprocess_exec", return_value=mock_process):
        result = await runner.run("test", on_chunk)

    assert result == "ok"


def _async_iter(items):
    """Create an async iterator from a list of items."""
    class AsyncIter:
        def __init__(self, data):
            self._data = data
            self._idx = 0

        def __aiter__(self):
            return self

        async def __anext__(self):
            if self._idx >= len(self._data):
                raise StopAsyncIteration
            item = self._data[self._idx]
            self._idx += 1
            return item

    return AsyncIter(items)
