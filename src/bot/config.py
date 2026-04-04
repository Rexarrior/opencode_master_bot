"""Configuration module — loads and validates environment variables."""

import hashlib
from typing import Self

from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BotConfig(BaseSettings):
    """Bot configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str
    bot_id: str
    bot_token_hash: str = ""
    bot_name: str = ""
    project_description: str = ""
    project_path: str = ""
    state_chat_id: int | None = None
    state_chat_name: str | None = None
    opencode_path: str = "opencode"
    minimax_api_key: str | None = None
    session_timeout: int = 3600
    allowed_users: list[int] = Field(default_factory=list)
    allowed_chats: set[str] = Field(default_factory=set)

    @model_validator(mode="before")
    @classmethod
    def parse_env_lists(cls, data):
        """Parse comma-separated strings from .env into lists/sets."""
        if isinstance(data, dict):
            if isinstance(data.get("allowed_users"), str):
                data["allowed_users"] = [
                    int(x.strip()) for x in data["allowed_users"].split(",") if x.strip()
                ]
            if isinstance(data.get("allowed_chats"), str):
                data["allowed_chats"] = set(
                    x.strip() for x in data["allowed_chats"].split(",") if x.strip()
                )
        return data

    @model_validator(mode="after")
    def set_defaults(self) -> Self:
        """Set computed defaults."""
        if not self.bot_name:
            self.bot_name = self.bot_id
        if not self.bot_token_hash:
            self.bot_token_hash = hashlib.sha256(self.bot_token.encode()).hexdigest()
        return self


def load_config() -> BotConfig:
    """Load configuration from environment."""
    return BotConfig()
