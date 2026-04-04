"""Per-user message accumulator."""

from collections import defaultdict


class MessageAccumulator:
    """Per-user message buffer. User IDs are int (Telegram user_id)."""

    def __init__(self) -> None:
        self._buffers: dict[int, list[str]] = defaultdict(list)
        self._last_prompts: dict[int, str] = {}
        self._session_active: dict[int, bool] = {}

    def add(self, user_id: int, text: str) -> None:
        """Add text to user's buffer."""
        self._buffers[user_id].append(text)

    def get_and_clear(self, user_id: int) -> str:
        """Get accumulated text, save to last_prompts, clear buffer."""
        parts = self._buffers.pop(user_id, [])
        prompt = "\n".join(parts)
        if prompt:
            self._last_prompts[user_id] = prompt
        return prompt

    def get_last_prompt(self, user_id: int) -> str | None:
        """Return last prompt for /repeat."""
        return self._last_prompts.get(user_id)

    def clear(self, user_id: int) -> None:
        """Clear buffer only (preserves last_prompt for /repeat)."""
        self._buffers.pop(user_id, None)

    def clear_all(self, user_id: int) -> None:
        """Clear buffer, last_prompt, and session_active (used by /new)."""
        self._buffers.pop(user_id, None)
        self._last_prompts.pop(user_id, None)
        self._session_active.pop(user_id, None)

    def is_empty(self, user_id: int) -> bool:
        """Check if user's buffer is empty."""
        return len(self._buffers.get(user_id, [])) == 0

    def should_continue_session(self, user_id: int) -> bool:
        """Check if an OpenCode session exists for this user."""
        return self._session_active.get(user_id, False)

    def mark_session_active(self, user_id: int) -> None:
        """Mark that an OpenCode session has been created for this user."""
        self._session_active[user_id] = True
