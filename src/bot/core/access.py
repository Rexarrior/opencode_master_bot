"""Access control — Phase 2 (busy check decorator)."""

from functools import wraps
from typing import Callable, Any

from aiogram.types import Message

from src.bot.core.state import StateManager

BUSY_STATUSES = [
    "in_project_user_control",
    "in_project_external_control",
    "controlling",
]


def check_busy(state_manager: StateManager):
    """Handler-level decorator that checks if bot is busy.
    
    If bot is busy and user is not the controller, reject with a message.
    /clear_state and /force_disconnect always bypass this check.
    """
    def decorator(fn):
        @wraps(fn)
        async def wrapper(message: Message, *args, **kwargs):
            command = kwargs.get("command") or getattr(message, "text", "")
            # Extract command from text
            if command and command.startswith("/"):
                cmd = command.split()[0].split("@")[0]
            else:
                cmd = ""

            # Emergency bypass
            if cmd in ("/clear_state", "/force_disconnect"):
                return await fn(message, *args, **kwargs)

            state = state_manager.get_state()
            if state.status in BUSY_STATUSES:
                user_id = message.from_user.id if message.from_user else None
                if state.controlled_by_user != user_id:
                    await message.answer("Bot is busy, controlled by another user.")
                    return
            return await fn(message, *args, **kwargs)
        return wrapper
    return decorator
