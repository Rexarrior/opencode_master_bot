"""Tests for protocol message parser."""

import json
import pytest

from src.bot.protocols.parser import parse_protocol_messages, is_protocol_message


def test_parse_ping():
    msgs = parse_protocol_messages("<--ping--></--ping-->")
    assert len(msgs) == 1
    assert msgs[0].type == "ping"
    assert msgs[0].payload is None


def test_parse_bot_info():
    data = {"bot_id": "b1", "status": "idle"}
    msg_text = f"<--bot_info-->{json.dumps(data)}</--bot_info-->"
    msgs = parse_protocol_messages(msg_text)
    assert len(msgs) == 1
    assert msgs[0].type == "bot_info"
    assert json.loads(msgs[0].payload) == data


def test_parse_claim_connection():
    data = {"target": "worker-1", "from": "gateway-1"}
    msg_text = f"<--claim_connection-->{json.dumps(data)}</--claim_connection-->"
    msgs = parse_protocol_messages(msg_text)
    assert len(msgs) == 1
    assert msgs[0].type == "claim_connection"
    assert json.loads(msgs[0].payload) == data


def test_parse_control():
    msg_text = "<--control-->fix the bug</--control-->"
    msgs = parse_protocol_messages(msg_text)
    assert len(msgs) == 1
    assert msgs[0].type == "control"
    assert msgs[0].payload == "fix the bug"


def test_parse_state():
    data = {"bot_id": "b1", "status": "connected"}
    msg_text = f"<--state-->{json.dumps(data)}</--state-->"
    msgs = parse_protocol_messages(msg_text)
    assert len(msgs) == 1
    assert msgs[0].type == "state"
    assert json.loads(msgs[0].payload) == data


def test_multiple_protocol_messages():
    text = "<--ping--></--ping--><--bot_info-->{\"bot_id\":\"b1\"}</--bot_info-->"
    msgs = parse_protocol_messages(text)
    assert len(msgs) == 2
    assert msgs[0].type == "ping"
    assert msgs[1].type == "bot_info"


def test_is_protocol_message():
    assert is_protocol_message("<--ping--></--ping-->") is True
    assert is_protocol_message("just text") is False


def test_malformed_delimiter_ignored():
    msgs = parse_protocol_messages("<--broken>text</--broken>")
    assert len(msgs) == 0


def test_protocol_with_nested_json():
    data = {"msg": "hello <--control--> world"}
    msg_text = f"<--bot_info-->{json.dumps(data)}</--bot_info-->"
    msgs = parse_protocol_messages(msg_text)
    assert len(msgs) == 1
    assert msgs[0].type == "bot_info"
