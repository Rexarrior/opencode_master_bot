"""Tests for MessageAccumulator."""

from src.bot.core.accumulator import MessageAccumulator


def test_add_single_message():
    acc = MessageAccumulator()
    acc.add(1, "hello")
    assert acc.get_and_clear(1) == "hello"


def test_add_multiple_messages_joined():
    acc = MessageAccumulator()
    acc.add(1, "line1")
    acc.add(1, "line2")
    assert acc.get_and_clear(1) == "line1\nline2"


def test_get_clears_buffer():
    acc = MessageAccumulator()
    acc.add(1, "msg")
    acc.get_and_clear(1)
    assert acc.is_empty(1)


def test_last_prompt_saved():
    acc = MessageAccumulator()
    acc.add(1, "prompt")
    acc.get_and_clear(1)
    assert acc.get_last_prompt(1) == "prompt"


def test_repeat_returns_last_prompt():
    acc = MessageAccumulator()
    acc.add(1, "first")
    acc.get_and_clear(1)
    assert acc.get_last_prompt(1) == "first"


def test_clear_keeps_last_prompt():
    acc = MessageAccumulator()
    acc.add(1, "prompt")
    acc.get_and_clear(1)
    acc.add(1, "new")
    acc.clear(1)
    assert acc.get_last_prompt(1) == "prompt"
    assert acc.is_empty(1)


def test_clear_all_removes_everything():
    acc = MessageAccumulator()
    acc.add(1, "prompt")
    acc.get_and_clear(1)
    acc.mark_session_active(1)
    acc.clear_all(1)
    assert acc.get_last_prompt(1) is None
    assert acc.is_empty(1)
    assert not acc.should_continue_session(1)


def test_is_empty_correct():
    acc = MessageAccumulator()
    assert acc.is_empty(1) is True
    acc.add(1, "msg")
    assert acc.is_empty(1) is False


def test_two_users_independent():
    acc = MessageAccumulator()
    acc.add(1, "user1")
    acc.add(2, "user2")
    assert acc.get_and_clear(1) == "user1"
    assert acc.get_and_clear(2) == "user2"


def test_session_active_tracked():
    acc = MessageAccumulator()
    assert acc.should_continue_session(1) is False
    acc.mark_session_active(1)
    assert acc.should_continue_session(1) is True
