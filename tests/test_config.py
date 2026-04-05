"""Tests for config module."""

import hashlib
import pytest
from pydantic_settings import SettingsConfigDict
from src.bot.config import BotConfig


class _TC(BotConfig):
    """BotConfig that doesn't read .env file."""
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def test_valid_config(config):
    assert config.bot_token == "test:token"
    assert config.bot_id == "test-bot-1"
    assert config.bot_name == "Test Bot"
    assert config.allowed_users_list == [123, 456]
    assert config.allowed_chats_set == {"-1001234567890"}
    assert config.state_chat_id_int == -1009998887776


def test_missing_bot_token_raises():
    with pytest.raises(Exception):
        _TC(bot_id="test")


def test_missing_bot_id_raises():
    with pytest.raises(Exception):
        _TC(bot_token="test:token")


def test_allowed_users_parsed_from_string():
    cfg = _TC(bot_token="t:1", bot_id="b1", allowed_users="123, 456")
    assert cfg.allowed_users_list == [123, 456]


def test_allowed_users_skips_empty():
    cfg = _TC(bot_token="t:1", bot_id="b1", allowed_users="123,,456")
    assert cfg.allowed_users_list == [123, 456]


def test_empty_allowed_users():
    cfg = _TC(bot_token="t:1", bot_id="b1")
    assert cfg.allowed_users_list == []
    assert cfg.allowed_chats_set == set()


def test_bot_name_defaults_to_bot_id():
    cfg = _TC(bot_token="t:1", bot_id="my-bot")
    assert cfg.bot_name == "my-bot"


def test_bot_token_hash_auto_computed():
    cfg = _TC(bot_token="t:1", bot_id="b1")
    assert cfg.bot_token_hash != ""
    assert len(cfg.bot_token_hash) == 64


def test_bot_token_hash_preserved():
    expected = hashlib.sha256(b"t:1").hexdigest()
    cfg = _TC(bot_token="t:1", bot_id="b1", bot_token_hash=expected)
    assert cfg.bot_token_hash == expected
