"""Streaming output batching and typing indicator."""

import asyncio
from typing import Callable, Awaitable, Any

import structlog

logger = structlog.get_logger()


class StreamBatcher:
    """Batches streaming output, sends every 5 seconds."""

    def __init__(
        self,
        send_fn: Callable[[str], Awaitable[None]],
        interval: float = 5.0,
    ) -> None:
        self.send_fn = send_fn
        self.interval = interval
        self._buffer: list[str] = []
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        if self._task and not self._task.done():
            raise RuntimeError("StreamBatcher already started")
        self._stop_event.clear()
        self._task = asyncio.create_task(self._flush_loop())

    async def add(self, chunk: str) -> None:
        self._buffer.append(chunk)

    async def _flush_loop(self) -> None:
        try:
            while not self._stop_event.is_set():
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=self.interval)
                except asyncio.TimeoutError:
                    await self._flush()
            await self._flush()
        except asyncio.CancelledError:
            await self._flush()

    async def _flush(self) -> None:
        if not self._buffer:
            return
        text = "".join(self._buffer)
        self._buffer.clear()
        await self.send_fn(text)

    async def flush_and_stop(self) -> None:
        self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._task.cancel()
                await asyncio.gather(self._task, return_exceptions=True)


class TypingKeeper:
    """Sends typing action periodically until stopped."""

    def __init__(self, bot: Any, chat_id: int) -> None:
        self.bot = bot
        self.chat_id = chat_id
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        if self._task and not self._task.done():
            raise RuntimeError("TypingKeeper already running")
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        try:
            while not self._stop_event.is_set():
                await self.bot.send_chat_action(self.chat_id, "typing")
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=3.0)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            pass

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._task.cancel()
