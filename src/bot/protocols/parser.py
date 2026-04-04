"""Protocol message parser."""

import re
import json


_PROTOCOL_PATTERN = r'<--(?P<tag>\w+)-->(?P<payload>.*?)</--\1-->'
_PROTOCOL_RE = re.compile(_PROTOCOL_PATTERN, re.DOTALL)


class ProtocolMessage:
    def __init__(self, type: str, payload: str | None = None):
        self.type = type
        self.payload = payload


def parse_protocol_messages(text: str) -> list[ProtocolMessage]:
    """Extract all protocol messages from a text string."""
    messages = []
    for match in _PROTOCOL_RE.finditer(text):
        tag = match.group("tag")
        payload = match.group("payload")
        if tag == "ping" and not payload.strip():
            messages.append(ProtocolMessage(type="ping", payload=None))
        else:
            messages.append(ProtocolMessage(type=tag, payload=payload))
    return messages


def is_protocol_message(text: str) -> bool:
    """Check if text contains any protocol messages."""
    return bool(_PROTOCOL_RE.search(text))
