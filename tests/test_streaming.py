"""Tests for StreamBatcher and TypingKeeper."""

import asyncio
import pytest
from unittest.mock import AsyncMock

from src.bot.services.streaming import StreamBatcher, TypingKeeper


@pytest.mark.asyncio
async def test_batcher_flushes_on_interval():
    sent = []
    async def send_fn(text):
        sent.append(text)

    batcher = StreamBatcher(send_fn, interval=0.1)
    await batcher.start()
    await batcher.add("chunk1")
    await batcher.add("chunk2")
    await asyncio.sleep(0.25)
    await batcher.flush_and_stop()

    assert len(sent) >= 1
    assert "chunk1chunk2" in "".join(sent)


@pytest.mark.asyncio
async def test_batcher_flushes_remaining_on_stop():
    sent = []
    async def send_fn(text):
        sent.append(text)

    batcher = StreamBatcher(send_fn, interval=10.0)
    await batcher.start()
    await batcher.add("data")
    await batcher.flush_and_stop()

    assert sent == ["data"]


@pytest.mark.asyncio
async def test_batcher_no_flush_if_empty():
    sent = []
    async def send_fn(text):
        sent.append(text)

    batcher = StreamBatcher(send_fn, interval=0.1)
    await batcher.start()
    await asyncio.sleep(0.2)
    await batcher.flush_and_stop()

    assert sent == []


@pytest.mark.asyncio
async def test_batcher_double_start_raises():
    async def send_fn(text):
        pass

    batcher = StreamBatcher(send_fn, interval=10.0)
    await batcher.start()
    with pytest.raises(RuntimeError, match="already started"):
        await batcher.start()
    await batcher.flush_and_stop()


@pytest.mark.asyncio
async def test_typing_keeper_sends_actions():
    bot = AsyncMock()
    keeper = TypingKeeper(bot, chat_id=123)
    await keeper.start()
    await asyncio.sleep(0.5)
    await keeper.stop()

    assert bot.send_chat_action.call_count >= 1


@pytest.mark.asyncio
async def test_typing_keeper_stops_on_event():
    bot = AsyncMock()
    keeper = TypingKeeper(bot, chat_id=123)
    await keeper.start()
    await keeper.stop()
    # After stop, no more calls should be made
    count_after = bot.send_chat_action.call_count
    await asyncio.sleep(0.5)
    assert bot.send_chat_action.call_count == count_after


@pytest.mark.asyncio
async def test_typing_keeper_no_task_leak():
    bot = AsyncMock()
    keeper = TypingKeeper(bot, chat_id=123)
    await keeper.start()
    await keeper.stop()
    assert keeper._task is None or keeper._task.done()
