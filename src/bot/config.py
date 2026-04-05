"""Configuration module — loads and validates environment variables."""

import hashlib
from typing import Self

from pydantic import BaseModel, Field, model_validator, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BotConfig(BaseSettings):
    """Bot configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str
    bot_id: str
    bot_token_hash: str = ""
    bot_name: str = ""
    project_description: str = ""
    project_path: str = ""
    state_chat_id: str = ""
    state_chat_name: str = ""
    opencode_path: str = "opencode"
    minimax_api_key: str = ""
    session_timeout: int = 3600
    allowed_users: str = ""
    allowed_chats: str = ""

    @field_validator("session_timeout", mode="before")
    @classmethod
    def parse_session_timeout(cls, value):
        if value is None or value == "":
            return 3600
        return int(value)

    @model_validator(mode="after")
    def parse_all(self) -> Self:
        """Parse and validate all fields after loading."""
        # Parse allowed_users
        if self.allowed_users and self.allowed_users.strip():
            self._allowed_users_list = [
                int(x.strip()) for x in self.allowed_users.split(",") if x.strip()
            ]
        else:
            self._allowed_users_list = []

        # Parse allowed_chats
        if self.allowed_chats and self.allowed_chats.strip():
            self._allowed_chats_set = set(
                x.strip() for x in self.allowed_chats.split(",") if x.strip()
            )
        else:
            self._allowed_chats_set = set()

        # Parse state_chat_id
        if self.state_chat_id and self.state_chat_id.strip():
            try:
                self._state_chat_id_int = int(self.state_chat_id.strip())
            except ValueError:
                self._state_chat_id_int = None
        else:
            self._state_chat_id_int = None

        # Defaults
        if not self.bot_name:
            self.bot_name = self.bot_id
        if not self.bot_token_hash:
            self.bot_token_hash = hashlib.sha256(self.bot_token.encode()).hexdigest()
        if not self.minimax_api_key:
            self.minimax_api_key = None  # type: ignore

        return self

    @property
    def allowed_users_list(self) -> list[int]:
        return self._allowed_users_list

    @property
    def allowed_chats_set(self) -> set[str]:
        return self._allowed_chats_set

    @property
    def state_chat_id_int(self) -> int | None:
        return self._state_chat_id_int

    @property
    def state_chat_name_str(self) -> str | None:
        return self.state_chat_name if self.state_chat_name else None


def load_config() -> BotConfig:
    """Load configuration from environment."""
    return BotConfig()
