"""State management — stub for Phase 1."""

from src.bot.config import BotConfig


class BotState:
    """Stub — full model in Phase 3."""
    def __init__(self, bot_id: str):
        self.bot_id = bot_id
        self.status = "idle"
        self.controlled_by_user: int | None = None
        self.controlled_by_bot: str | None = None
        self.controlling: str | None = None


class StateManager:
    """Stub — full implementation in Phase 3."""
    def __init__(self, config: BotConfig) -> None:
        self._state = BotState(config.bot_id)

    def get_state(self) -> BotState:
        return self._state
