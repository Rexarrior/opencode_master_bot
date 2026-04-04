# Architecture: Decentralized Project Management Bot

## 1. System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Telegram Platform                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐   │
│  │ Private   │  │ Group    │  │ Group    │  │ State Chat       │   │
│  │ Chat      │  │ Chat X   │  │ Chat Y   │  │ (Event Log)      │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────────┬─────────┘   │
│       │              │             │                 │              │
└───────┼──────────────┼─────────────┼─────────────────┼──────────────┘
        │              │             │                 │
        ▼              ▼             ▼                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Bot Instance (single process)                    │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Telegram Layer (aiogram)                    │  │
│  │  ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐   │  │
│  │  │ Update      │ │ Command      │ │ Message              │   │  │
│  │  │ Router      │ │ Handlers     │ │ Handlers             │   │  │
│  │  └──────┬──────┘ └──────┬───────┘ └──────────┬───────────┘   │  │
│  │         └────────────────┼────────────────────┘               │  │
│  └──────────────────────────┼────────────────────────────────────┘  │
│                             ▼                                        │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Access Control Layer                        │  │
│  │  ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐   │  │
│  │  │ Whitelist   │ │ Group Chat   │ │ State Chat           │   │  │
│  │  │ Checker     │ │ Access       │ │ Access               │   │  │
│  │  └─────────────┘ └──────────────┘ └──────────────────────┘   │  │
│  └──────────────────────────┬────────────────────────────────────┘  │
│                             ▼                                        │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Core Logic Layer                            │  │
│  │  ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐   │  │
│  │  │ Message     │ │ State        │ │ Connection           │   │  │
│  │  │ Accumulator │ │ Manager      │ │ Manager              │   │  │
│  │  └─────────────┘ └──────────────┘ └──────────────────────┘   │  │
│  └──────────────────────────┬────────────────────────────────────┘  │
│                             ▼                                        │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Integration Layer                           │  │
│  │  ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐   │  │
│  │  │ OpenCode    │ │ State Chat   │ │ Voice                │   │  │
│  │  │ Runner      │ │ Client       │ │ Transcriber          │   │  │
│  │  └─────────────┘ └──────────────┘ └──────────────────────┘   │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Storage Layer                               │  │
│  │  ┌─────────────┐ ┌──────────────┐                             │  │
│  │  │ In-Memory   │ │ File System  │ (last_prompt, temp files)   │  │
│  │  │ State       │ │ (sessions)   │                             │  │
│  │  └─────────────┘ └──────────────┘                             │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌──────────────────┐
│  OpenCode Serve  │  (background process, started on bot startup)
│  (HTTP server)   │
└────────┬─────────┘
         │ localhost:<port>
         ▼
┌──────────────────┐
│  OpenCode Run    │  (short-lived client process per task)
│  --attach ...    │
└──────────────────┘
```

## 2. Tech Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Language | Python 3.12+ | Async support, rich ecosystem, Telegram bot libraries |
| Telegram Bot Framework | aiogram 3.x | Modern async, middleware, routers, FSM |
| Voice Transcription | MiniMax Speech Recognition API | Specified in requirements |
| State Persistence | Telegram State Chat (append-only log) | Decentralized, no external DB |
| Local State | In-memory dict + JSON serialization | Fast access, state chat is source of truth |
| Subprocess Management | asyncio.create_subprocess_exec | Async process control, streaming stdout/stderr |
| Testing | pytest + pytest-asyncio + aioresponses | Standard Python async testing stack |
| Type Checking | mypy | Static type safety |
| Linting | ruff | Fast, modern linter |
| Task Runner | just or make | Simple command orchestration |

## 3. Project Structure

```
opencode_bot/
├── src/
│   └── bot/
│       ├── __init__.py
│       ├── __main__.py              # Entry point
│       ├── config.py                # .env loading, validation
│       ├── main.py                  # Bot startup, dispatcher setup
│       │
│       ├── core/
│       │   ├── __init__.py
│       │   ├── state.py             # BotState model, transitions
│       │   ├── accumulator.py       # Message buffer per user
│       │   └── access.py            # Whitelist, group chat access
│       │
│       ├── handlers/
│       │   ├── __init__.py
│       │   ├── commands.py          # /start, /do, /new, /repeat, /disconnect, /connect
│       │   ├── discovery.py         # /list_bots, /list_projects
│       │   ├── messages.py          # Text/voice message handlers
│       │   ├── protocol.py          # Protocol message handler (runs before accumulator)
│       │   ├── gateway.py           # Gateway mode: forwarding to Worker
│       │   ├── worker.py            # Worker mode: handling control messages
│       │   └── admin.py             # /clear_state, /force_disconnect
│       │
│       ├── services/
│       │   ├── __init__.py
│       │   ├── opencode.py          # OpenCode server + runner
│       │   ├── state_chat.py        # State chat read/write, discovery
│       │   ├── voice.py             # MiniMax transcription
│       │   ├── connection.py        # Bot-to-bot connection protocol
│       │   └── streaming.py         # StreamBatcher, TypingKeeper
│       │
│       ├── protocols/
│       │   ├── __init__.py
│       │   ├── messages.py          # Protocol message types (ping, pong, control, etc.)
│       │   └── parser.py            # Parse protocol messages from chat
│       │
│       ├── middleware/
│       │   ├── __init__.py
│       │   └── access.py            # Access control middleware
│       │
│       └── models/
│           ├── __init__.py
│           └── types.py             # Pydantic models for state, config
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                  # Shared fixtures
│   ├── test_config.py
│   ├── test_access.py
│   ├── test_accumulator.py
│   ├── test_state.py
│   ├── test_opencode.py
│   ├── test_state_chat.py
│   ├── test_voice.py
│   ├── test_connection.py
│   ├── test_protocol.py
│   └── test_handlers/
│       ├── __init__.py
│       ├── test_commands.py
│       └── test_messages.py
│
├── .env.example
├── pyproject.toml
├── ruff.toml
└── justfile
```

## 4. Core Models

### 4.1 BotState

```python
from pydantic import BaseModel, Field, model_validator
from enum import Enum
import time

class BotStatus(str, Enum):
    IDLE = "idle"
    IDLE_BLOCKED = "idle_blocked"
    CONNECTED = "connected"
    IN_PROJECT_USER_CONTROL = "in_project_user_control"
    IN_PROJECT_EXTERNAL_CONTROL = "in_project_external_control"
    CONTROLLING = "controlling"

BUSY_STATUSES = [
    BotStatus.IN_PROJECT_USER_CONTROL,
    BotStatus.IN_PROJECT_EXTERNAL_CONTROL,
    BotStatus.CONTROLLING,
]

class BotState(BaseModel):
    bot_id: str
    bot_name: str
    project_description: str = ""
    project_path: str = ""
    status: BotStatus = BotStatus.IDLE
    controlled_by_user: int | None = None    # telegram user_id who controls
    controlled_by_bot: str | None = None     # bot_id of gateway that controls us
    controlling: str | None = None           # bot_id we are controlling (if gateway)
    last_prompt: str | None = None           # last prompt for /repeat
    last_prompt_user: int | None = None      # user_id who sent the last prompt
    last_activity_at: float = Field(default_factory=time.time)  # for SESSION_TIMEOUT
    updated_at: float = Field(default_factory=time.time)

    @model_validator(mode="after")
    def normalize_bot_name(self):
        if not self.bot_name:
            self.bot_name = self.bot_id
        return self
```

### 4.2 Config

```python
from pydantic import BaseModel, Field, model_validator
from enum import Enum
import hashlib
import time

class BotConfig(BaseModel):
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
    allowed_users: list[int] = []
    allowed_chats: set[str] = set()

    @model_validator(mode="before")
    @classmethod
    def parse_env_lists(cls, data):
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
    def set_defaults(self):
        if not self.bot_name:
            self.bot_name = self.bot_id
        if not self.bot_token_hash:
            self.bot_token_hash = hashlib.sha256(self.bot_token.encode()).hexdigest()
        return self
```

### 4.3 Protocol Messages

```python
# All protocol messages are plain text in Telegram with delimiters
# Claim and accept include both sender and target for self-contained protocol

# Discovery
PING = "<--ping--></--ping-->"
BOT_INFO = "<--bot_info-->{json}</--bot_info-->"

# Connection (claim includes from_id for self-contained protocol)
CLAIM_CONNECTION = "<--claim_connection-->{\"target\":\"<target>\",\"from\":\"<from>\"}</--claim_connection>"
ACCEPT_CONNECTION = "<--accept_connection-->{\"from\":\"<worker>\"}</--accept_connection>"
BREAK_CONNECTION = "<--break_connection-->{\"from\":\"<gateway>\"}</--break_connection>"
BREAK_CONNECTION_ACCEPT = "<--break_connection_accept-->{\"from\":\"<worker>\"}</--break_connection_accept>"

# Control
CONTROL = "<--control-->{text}</--control-->"
CONTROL_RESPONSE = "<--control_response-->{text}</--control_response>"

# State
STATE_PREFIX = "<--state-->"
STATE_SUFFIX = "</--state-->"
```

## 5. Key Component Details

### 5.0 Protocol Message Parser

```python
import re
import json

# Protocol delimiters — all use <--tag-->payload</--tag--> format
_PROTOCOL_PATTERN = r'<--(?P<tag>\w+)-->(?P<payload>.*?)</--\1-->'
_PROTOCOL_RE = re.compile(_PROTOCOL_PATTERN, re.DOTALL)

class ProtocolMessage:
    def __init__(self, type: str, payload: str | None = None):
        self.type = type
        self.payload = payload

def parse_protocol_messages(text: str) -> list[ProtocolMessage]:
    """Extract all protocol messages from a text string.
    Uses named groups so adding new message types doesn't shift indices."""
    messages = []
    for match in _PROTOCOL_RE.finditer(text):
        tag = match.group("tag")
        payload = match.group("payload")
        # ping has empty payload
        if tag == "ping" and not payload.strip():
            messages.append(ProtocolMessage(type="ping", payload=None))
        else:
            messages.append(ProtocolMessage(type=tag, payload=payload))
    return messages

def is_protocol_message(text: str) -> bool:
    """Check if text contains any protocol messages."""
    return bool(_PROTOCOL_RE.search(text))
```

The protocol parser runs BEFORE the message accumulator in the handler chain. If a message is purely protocol (no other text), it is routed to the protocol handler and NOT accumulated. If a message contains both protocol and regular text, the protocol parts are handled and the remaining text is accumulated.

**Message priority order** (for routing when multiple protocol messages are in one update):
`break_connection` > `break_connection_accept` > `claim_connection` > `accept_connection` > `control` > `control_response` > `bot_info` > `state` > `ping`

### 5.1 Access Control Middleware

Phase 1 runs in middleware (access check). Phase 2 runs in handler-level decorator (busy check, has access to StateManager).

```
PHASE 1 — Middleware (access check):
Incoming Update
    │
    ▼
Determine chat type:
├── Private chat
│   └── Check user_id in config.allowed_users
│       ├── Yes → pass to Phase 2
│       └── No → ignore (no response)
│
├── Group chat (non-state)
│   └── Check str(chat_id) in config.allowed_chats
│       ├── Yes → pass to Phase 2
│       └── No → ignore
│
├── State chat
│   └── Check str(chat_id) == str(config.state_chat_id)
│       OR (config.state_chat_id is None AND chat.username == config.state_chat_name)
│       ├── Yes → pass to Phase 2
│       └── No → ignore
│
└── Channel/other
    └── ignore

PHASE 2 — Handler-level (busy check):
├── Command is /clear_state or /force_disconnect
│   └── Always allow (emergency bypass)
│
├── Bot is busy (state.status in BUSY_STATUSES)
│   └── Check if update.from_user.id == state.controlled_by_user
│       ├── Yes → pass
│       └── No → reply "Bot is busy, controlled by {controller}"
│
└── Bot is idle or connected
    └── pass
```

Note: `connected` state does NOT set `controlled_by_user`. Only `in_project_user_control` and `in_project_external_control` set controllers. This means any whitelisted user can send `/do` to a connected bot — the first one to `/do` becomes the controller.

### 5.2 Message Accumulator

```python
from collections import defaultdict

class MessageAccumulator:
    """Per-user message buffer. User IDs are int (Telegram user_id)."""

    def __init__(self):
        self._buffers: dict[int, list[str]] = defaultdict(list)
        self._last_prompts: dict[int, str] = {}  # user_id -> last prompt
        self._session_active: dict[int, bool] = {}  # user_id -> has OpenCode session

    def add(self, user_id: int, text: str):
        self._buffers[user_id].append(text)

    def get_and_clear(self, user_id: int) -> str:
        """Get accumulated text and clear buffer. Saves to last_prompts."""
        parts = self._buffers.pop(user_id, [])
        prompt = "\n".join(parts)
        if prompt:
            self._last_prompts[user_id] = prompt
        return prompt

    def get_last_prompt(self, user_id: int) -> str | None:
        return self._last_prompts.get(user_id)

    def clear(self, user_id: int):
        """Clear buffer only (preserves last_prompt for /repeat)."""
        self._buffers.pop(user_id, None)

    def clear_all(self, user_id: int):
        """Clear buffer AND last_prompt (used by /new for fresh session)."""
        self._buffers.pop(user_id, None)
        self._last_prompts.pop(user_id, None)
        self._session_active.pop(user_id, None)

    def is_empty(self, user_id: int) -> bool:
        return len(self._buffers.get(user_id, [])) == 0

    def should_continue_session(self, user_id: int) -> bool:
        """Returns True if an OpenCode session exists for this user."""
        return self._session_active.get(user_id, False)

    def mark_session_active(self, user_id: int):
        """Mark that an OpenCode session has been created for this user."""
        self._session_active[user_id] = True
```

### 5.3 OpenCode Server + Runner

**CRITICAL FINDING**: `opencode run` without `--attach` always fails with "Session not found". The CLI requires a running `opencode serve` backend.

**Architecture**: Two-process model:
1. `opencode serve --port <random>` — headless server, started once on bot startup, runs in background
2. `opencode run --attach http://localhost:<port> [--continue] [--format json] "<prompt>"` — client calls

```python
import re
import asyncio
import json
from typing import Callable, Awaitable

_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')
_PORT_RE = re.compile(r'localhost[:/](\d+)')

def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub('', text)

class OpenCodeServer:
    """Manages the opencode serve background process."""

    def __init__(self, config: BotConfig):
        self.config = config
        self._process: asyncio.subprocess.Process | None = None
        self._port: int | None = None
        self._base_url: str | None = None

    async def start(self) -> str:
        """Start opencode serve, return base URL."""
        self._process = await asyncio.create_subprocess_exec(
            "opencode", "serve",
            "--port", "0",  # random port
            "--hostname", "127.0.0.1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.DEVNULL,
            cwd=self.config.project_path or None,
        )
        # Read stderr to find the assigned port
        self._port = await self._read_port_from_stderr(timeout=30.0)
        self._base_url = f"http://127.0.0.1:{self._port}"
        # Drain stderr in background to prevent pipe buffer fill
        self._drain_task = asyncio.create_task(self._drain_stderr())
        return self._base_url

    async def _drain_stderr(self):
        """Background task to drain stderr pipe and prevent buffer fill."""
        try:
            while True:
                line = await self._process.stderr.readline()
                if not line:
                    break
        except Exception:
            pass

    async def stop(self):
        if self._process:
            self._process.kill()
            await self._process.wait()
        if self._drain_task and not self._drain_task.done():
            self._drain_task.cancel()
            try:
                await self._drain_task
            except asyncio.CancelledError:
                pass

    @property
    def base_url(self) -> str:
        if not self._base_url:
            raise RuntimeError("Server not started")
        return self._base_url


class OpenCodeRunner:
    """Manages OpenCode client execution with streaming."""

    def __init__(self, server: OpenCodeServer, config: BotConfig):
        self.server = server
        self.config = config
        self._process: asyncio.subprocess.Process | None = None
        self._running = False

    async def run(
        self,
        prompt: str,
        on_chunk: Callable[[str], Awaitable[None]],
        continue_session: bool = False,
        timeout: float = 600.0,
    ) -> str:
        """
        Run OpenCode with prompt via attach.
        Streams output chunks via on_chunk callback.
        Returns final text response.

        Uses: opencode run --attach <url> [--continue] --format json -- "<prompt>"
        """
        args = ["opencode", "run", "--attach", self.server.base_url]
        if continue_session:
            args.append("--continue")
        args.extend(["--format", "json", "--", prompt])

        self._process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,  # merge stderr to avoid deadlock
            stdin=asyncio.subprocess.DEVNULL,
            cwd=self.config.project_path or None,
        )
        self._running = True

        full_text = []
        loop = asyncio.get_running_loop()
        start_time = loop.time()
        try:
            async for line in self._process.stdout:
                elapsed = loop.time() - start_time
                remaining = timeout - elapsed
                if remaining <= 0:
                    await self.kill()
                    raise asyncio.TimeoutError("OpenCode run exceeded timeout")
                raw = line.decode("utf-8", errors="replace").strip()
                if not raw:
                    continue
                for event_text in raw.split("\n"):
                    event_text = strip_ansi(event_text).strip()
                    if not event_text:
                        continue
                    try:
                        event = json.loads(event_text)
                        if event.get("type") == "text":
                            text = event["part"]["text"]
                            full_text.append(text)
                            await on_chunk(text)
                    except json.JSONDecodeError:
                        pass  # Non-JSON line (model name, etc.)

            await self._process.wait()
        except asyncio.TimeoutError:
            await self.kill()
            raise
        finally:
            self._running = False

        if self._process.returncode != 0:
            raise OpenCodeError(
                f"OpenCode exited with code {self._process.returncode}"
            )

        return "".join(full_text)

    async def kill(self):
        """Kill the running client process."""
        if self._process and self._running:
            try:
                self._process.kill()
                await self._process.wait()
            except ProcessLookupError:
                pass  # already dead
        self._running = False

class OpenCodeError(Exception):
    pass
```

### 5.4 State Chat Client

```python
import json

class StateChatClient:
    """Reads/writes state to Telegram group chat."""

    def __init__(self, bot: Bot, config: BotConfig):
        self.bot = bot
        self.chat_id = int(config.state_chat_id) if config.state_chat_id else None
        self.config = config
        self._known_bots: dict[str, dict] = {}  # bot_id -> info dict
        self._ping_lock = asyncio.Lock()

    async def publish_state(self, state: BotState):
        """Publish state as JSON in chat."""
        if self.chat_id is None:
            return  # state chat not configured
        json_text = state.model_dump_json()
        message = f"{STATE_PREFIX}{json_text}{STATE_SUFFIX}"
        for chunk in self._split_message(message):
            await self.bot.send_message(self.chat_id, chunk)

    async def send_ping(self, wait_timeout: float = 10.0) -> list[dict]:
        """Send ping, wait for bot_info responses."""
        if self.chat_id is None:
            return []  # state chat not configured
        async with self._ping_lock:
            return await self._do_ping(wait_timeout)

    async def _do_ping(self, wait_timeout: float) -> list[dict]:
        """Internal ping implementation."""
        await self.bot.send_message(self.chat_id, PING)
        await asyncio.sleep(wait_timeout)
        # _known_bots is populated by register_bot_info() calls from
        # the protocol handler during the sleep wait
        return list(self._known_bots.values())

    def register_bot_info(self, info: dict):
        """Called by protocol message handler when bot_info arrives.
        Sibling detection and idle_blocked state update is handled
        in the protocol handler (Section 5.4 / Step 3.4)."""
        self._known_bots[info["bot_id"]] = info

    async def send_bot_info(self, state: BotState):
        """Send full bot info for discovery."""
        info = {
            "bot_id": state.bot_id,
            "bot_name": state.bot_name,
            "project_description": state.project_description,
            "project_path": state.project_path,
            "status": state.status.value,
            "bot_token_hash": self.config.bot_token_hash,
        }
        msg = f"<--bot_info-->{json.dumps(info)}</--bot_info-->"
        await self.bot.send_message(self.chat_id, msg)

    async def send_claim_connection(self, target_bot_id: str, from_bot_id: str):
        payload = json.dumps({"target": target_bot_id, "from": from_bot_id})
        msg = f"<--claim_connection-->{payload}</--claim_connection>"
        await self.bot.send_message(self.chat_id, msg)

    async def send_accept_connection(self, from_bot_id: str):
        payload = json.dumps({"from": from_bot_id})
        msg = f"<--accept_connection-->{payload}</--accept_connection>"
        await self.bot.send_message(self.chat_id, msg)

    async def send_break_connection(self, from_bot_id: str):
        payload = json.dumps({"from": from_bot_id})
        msg = f"<--break_connection-->{payload}</--break_connection>"
        await self.bot.send_message(self.chat_id, msg)

    async def send_break_connection_accept(self, from_bot_id: str):
        payload = json.dumps({"from": from_bot_id})
        msg = f"<--break_connection_accept-->{payload}</--break_connection_accept>"
        await self.bot.send_message(self.chat_id, msg)

    async def send_control(self, text: str):
        msg = f"<--control-->{text}</--control-->"
        await self.bot.send_message(self.chat_id, msg)

    async def send_control_response(self, text: str):
        msg = f"<--control_response-->{text}</--control_response>"
        await self.bot.send_message(self.chat_id, msg)

    def _split_message(self, text: str, limit: int = 4096) -> list[str]:
        """Split message respecting Telegram 4096 char limit.
        Does not split in the middle of protocol delimiters (opening or closing)."""
        if len(text) <= limit:
            return [text]
        chunks = []
        start = 0
        delimiters = [
            "</--state-->", "</--bot_info-->",
            "</--claim_connection>", "</--accept_connection>",
            "</--break_connection>", "</--break_connection_accept>",
            "</--control-->", "</--control_response-->",
            "<--state-->", "<--bot_info-->",
            "<--claim_connection-->", "<--accept_connection-->",
            "<--break_connection-->", "<--break_connection_accept-->",
            "<--control-->", "<--control_response-->",
        ]
        while start < len(text):
            end = min(start + limit, len(text))
            if end < len(text):
                for delim in delimiters:
                    pos = text.rfind(delim, start, end)
                    if pos > start:
                        end = pos + len(delim)
                        break
            # Safety: always advance at least 1 char to prevent infinite loop
            if end <= start:
                end = start + 1
            chunks.append(text[start:end])
            start = end
        return chunks
```

### 5.5 Connection Manager

```
Gateway Bot                    State Chat                    Worker Bot
    │                              │                              │
    │── claim_connection           │                              │
    │  {target:"A",from:"G"} ─────>│                              │
    │                              │── claim_connection ─────────>│
    │                              │  {target:"A",from:"G"}       │
    │                              │                              │
    │                              │  (atomic: check idle, set    │
    │                              │   controlled_by_bot="G")     │
    │                              │                              │
    │                              │<── accept_connection ────────│
    │                              │  {from:"A"}                  │
    │<── accept_connection ────────│                              │
    │  {from:"A"}                  │                              │
    │                              │                              │
    │── control("fix bug") ───────>│                              │
    │                              │── control("fix bug") ───────>│
    │                              │                              │
    │                              │<── control_response(accept) ─│
    │<── control_response(accept) ─│                              │
    │                              │                              │
    │── control("/do") ───────────>│                              │
    │                              │── control("/do") ───────────>│
    │                              │                              │
    │                              │<── control_response(stream) ─│
    │<── control_response(stream) ─│                              │
    │                              │<── control_response(stream) ─│
    │<── control_response(stream) ─│                              │
    │                              │<── control_response(final) ──│
    │<── control_response(final) ──│                              │
    │                              │                              │
    │── control("/disconnect") ───>│                              │
    │                              │── control("/disconnect") ───>│
    │                              │<── control_response(accept) ─│
    │<── control_response(accept) ─│                              │
    │                              │                              │
    │── break_connection ─────────>│                              │
    │  {from:"G"}                  │                              │
    │                              │── break_connection ─────────>│
    │                              │  {from:"G"}                  │
    │                              │                              │
    │                              │<── break_connection_accept ──│
    │                              │  {from:"A"}                  │
    │<── break_connection_accept ──│                              │
    │  {from:"A"}                  │                              │
```

**Atomic claim handling**: Worker uses `asyncio.Lock` to atomically check status and set `controlled_by_bot` before sending accept. If two Gateways claim simultaneously, only the first lock-acquirer succeeds; the second finds the Worker already busy and silently ignores the claim.

Teardown is initiated by the Gateway. Gateway sends `/disconnect` control message, Worker transitions to `connected` immediately (killing the OpenCode runner if still running) and responds with `control_response(accept)`. Then Gateway sends `break_connection` to finalize. Worker responds with `break_connection_accept`. Both sides reset state. The Worker is safe to accept new claims immediately after responding to `/disconnect` — the `break_connection` is a cleanup confirmation, not a state transition trigger.

## 6. Important Technical Notes

### 6.1 OpenCode Server + Client Architecture

**Verified behavior** (tested on live system):
- `opencode run "prompt"` — ALWAYS fails with "Session not found"
- `opencode serve` — starts headless HTTP server on a port
- `opencode run --attach http://localhost:<port> --format json -- "<prompt>"` — works, creates session
- `opencode run --attach ... --continue --format json -- "<prompt>"` — works, continues last session
- `opencode run --attach ... --format json -- "<prompt>"` — outputs JSON events (NDJSON)

**JSON event format** (`--format json`):
```
{"type":"step_start",...}
{"type":"text","part":{"text":"answer text","time":{"start":...,"end":...}}}
{"type":"step_finish","part":{"cost":0.001,"tokens":{...}}}
```

**Architecture**: The bot starts `opencode serve` once on startup (background process), then uses `opencode run --attach` for each task.

**Session continuity**:
- First `/do`: `opencode run --attach <url> --format json -- "<prompt>"` (creates new session)
- Subsequent `/do`: `opencode run --attach <url> --continue --format json -- "<prompt>"` (continues)
- `/new`: run without `--continue` (creates fresh session)
- `/repeat`: re-run same prompt with `--continue`

**Server lifecycle**: Started on bot startup, killed on bot shutdown. Port auto-assigned (`--port 0`).

### 6.2 State Chat Discovery

**Problem**: Telegram delivers messages as real-time updates to running bots — bots do not receive message history on startup. Explicit history retrieval (`getMessages`) is possible but impractical for state reconstruction (requires pagination through potentially thousands of unrelated messages).

**Solution**: State broadcast approach — each bot publishes full state on startup and responds to pings with `bot_info` messages.

On startup:
1. Bot publishes its state to state chat
2. Bot sends `<--ping--></--ping-->`
3. Other bots respond with `<--bot_info-->{json}</--bot_info-->`
4. Bot builds its view of the system from responses

**Limitation**: A restarting bot cannot discover bots that were offline during restart. Mitigation:
- Periodic state rebroadcast: every 60s, each bot re-publishes its state to state chat
- This ensures eventual consistency even after restarts

**Note on STATE_CHAT_NAME**: If only `STATE_CHAT_NAME` is configured (without `STATE_CHAT_ID`), the bot can identify incoming state chat messages by username but cannot send messages (Telegram API requires numeric chat_id). A warning is logged on startup in this case.

### 6.3 Streaming Output Batching

```python
class StreamBatcher:
    """Batches streaming output, sends every 5 seconds."""

    def __init__(self, send_fn, interval=5.0):
        self.send_fn = send_fn
        self.interval = interval
        self._buffer: list[str] = []
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self):
        if self._task and not self._task.done():
            raise RuntimeError("StreamBatcher already started")
        self._stop_event.clear()
        self._task = asyncio.create_task(self._flush_loop())

    async def add(self, chunk: str):
        self._buffer.append(chunk)

    async def _flush_loop(self):
        try:
            while not self._stop_event.is_set():
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=self.interval)
                except asyncio.TimeoutError:
                    await self._flush()
            # Final flush after stop
            await self._flush()
        except asyncio.CancelledError:
            await self._flush()

    async def _flush(self):
        if not self._buffer:
            return
        text = "".join(self._buffer)
        self._buffer.clear()
        await self.send_fn(text)

    async def flush_and_stop(self):
        self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self._task.cancel()
                await asyncio.gather(self._task, return_exceptions=True)
```

`flush_and_stop` is called by the handler when OpenCode completes or on `/force_disconnect`. It is also called in the bot's shutdown lifecycle to prevent task leaks.

### 6.4 State Publish Throttling

State is published on **status transitions only**, not on every field update. During an OpenCode run the status does not change, so no state spam. The `updated_at` and `last_activity_at` fields are updated in memory but not published unless status changes.

A periodic rebroadcast task runs every 60s to ensure eventual consistency after restarts.

**SESSION_TIMEOUT**: A background task checks every 30s. If `now - state.last_activity_at > SESSION_TIMEOUT`:
- `connected` → `idle`
- `controlling` → `idle` (send break_connection)
- `in_project_user_control` → `connected` (kill OpenCode runner, clear controlled_by_user)
- `in_project_external_control` → `connected` (Gateway crashed, clear controlled_by_bot)

`last_activity_at` is updated on every user interaction, command, and state transition. `/clear_state` resets the timer.

### 6.5 Voice Message Handler

```
Voice message received
    │
    ▼
Download file via bot.download(file_id) → tempfile (auto-deleted)
    │
    ▼
Check minimax_api_key configured
    ├── No → reply "Voice transcription not configured"
    └── Yes → continue
    │
    ▼
Send audio to MiniMax Speech Recognition API
    │
    ▼
Parse response
    ├── Success → add transcribed text to accumulator
    └── Error → reply "Could not transcribe voice", ignore message
    │
    ▼
Temp file automatically cleaned up (tempfile.NamedTemporaryFile delete=True)
```

## 7. State Machine (Detailed)

Two distinct roles:
- **Worker**: receives tasks, runs OpenCode. States: idle, idle_blocked, connected, in_project_user_control, in_project_external_control
- **Gateway**: forwards user tasks to Worker. States: idle, controlling

```
WORKER STATE MACHINE:

    ┌──────┐   /connect (own)   ┌───────────┐
    │ IDLE │ ─────────────────> │ CONNECTED │
    └──┬───┘                    └─────┬─────┘
       │                              │
       │ /connect <other>             │ /do (direct user)
       ▼                              ▼
 ┌───────────────┐          ┌────────────────────┐
 │  CONTROLLING  │          │ IN_PROJECT_USER_   │
 │  (Gateway)    │          │     CONTROL        │
 └───────────────┘          └─────────┬──────────┘
                                      │
                            done → back to CONNECTED
                            /disconnect → back to CONNECTED
                                      │
                            /disconnect (again) → IDLE


    ┌──────────────┐   /connect <other>   ┌───────────────┐
    │ IDLE_BLOCKED │ ───────────────────> │  CONTROLLING  │
    └──────────────┘                      │  (Gateway)    │
    (sibling busy, but can                └───────────────┘
     still act as Gateway)


WORKER receiving external control:

    ┌───────────┐   control /do    ┌───────────────────────────┐
    │ CONNECTED │ ───────────────> │ IN_PROJECT_EXTERNAL_CONTROL│
    └───────────┘                  └───────────────┬───────────┘
                                                   │
                                  done or /disconnect or /force_disconnect
                                  or SESSION_TIMEOUT
                                                   ▼
                                             back to CONNECTED


GATEWAY STATE MACHINE:

    ┌──────┐   /connect <bot>   ┌───────────────┐
    │ IDLE │ ─────────────────> │  CONTROLLING  │
    └──┬───┘                    └───────┬───────┘
       │                                │
       │ /connect <other>               │ /disconnect or /force_disconnect
       │ (from idle_blocked)            │ or SESSION_TIMEOUT
       ▼                                ▼
 ┌───────────────┐                  IDLE
 │  CONTROLLING  │
 │  (Gateway)    │
 └───────────────┘


COMMON TRANSITIONS:
    any → idle (/clear_state)
    idle → idle_blocked (sibling busy detected)
    idle_blocked → idle (sibling became idle)
    connected → idle (SESSION_TIMEOUT)
    controlling → idle (SESSION_TIMEOUT)
    in_project_external_control → connected (SESSION_TIMEOUT — Gateway crashed)
    in_project_user_control → connected (SESSION_TIMEOUT — kill runner)
```

### State + controlled_by invariant

| Status | Role | controlled_by_user | controlled_by_bot | controlling |
|--------|------|-------------------|-------------------|-------------|
| idle | Worker/Gateway | None | None | None |
| idle_blocked | Worker | None | None | None |
| connected | Worker | None | None | None |
| in_project_user_control | Worker | user_id | None | None |
| in_project_external_control | Worker | None | bot_id (gateway) | None |
| controlling | Gateway | user_id (who initiated /connect) | None | bot_id (worker) |

Note: `connected` means the bot is ready to receive tasks but no one has claimed it yet. Any whitelisted user can send `/do`. The first `/do` sets `controlled_by_user` and transitions to `in_project_user_control`. A bot in `idle_blocked` can still act as Gateway (`/connect <other_bot>` → `controlling`).

For `controlling` state, `controlled_by_user` is set to the user who initiated `/connect`. This allows the Phase 2 busy check to correctly identify and allow the controlling user while rejecting other users.

### Streaming Prefix for Gateway Mode

When a Gateway bot relays OpenCode output from a Worker, all streamed messages are prefixed:
`<connected to {BOT_NAME}> {output}`

This prefix is applied in the gateway handler before sending chunks to the user, not in the StreamBatcher.

## 8. Implementation Steps

### Phase 1: Foundation (Week 1)

**Step 1.1: Project Setup**
- [ ] Create project structure (directories, pyproject.toml)
- [ ] Configure ruff, mypy, pytest
- [ ] Create .env.example with all variables
- [ ] Set up CI (optional)

**Step 1.2: Config Module**
- [ ] Implement BotConfig with pydantic-settings
- [ ] Validate required fields
- [ ] Handle defaults

**Step 1.3: Bot Core**
- [ ] Initialize aiogram dispatcher
- [ ] Set up basic /start handler
- [ ] Implement bot startup/shutdown lifecycle

**Step 1.4: Access Control Middleware**
- [ ] Implement whitelist checker
- [ ] Implement group chat access logic
- [ ] Wire middleware into dispatcher

### Phase 2: OpenCode Integration (Week 2)

**Step 2.1: OpenCode Runner**
- [ ] Implement subprocess execution
- [ ] Implement stdout streaming
- [ ] Handle errors and exit codes

**Step 2.2: Message Accumulator**
- [ ] Implement per-user buffer
- [ ] Implement /do handler (get buffer, run opencode)
- [ ] Implement /new handler (clear buffer)
- [ ] Implement /repeat handler

**Step 2.3: Streaming**
- [ ] Implement StreamBatcher (5s intervals)
- [ ] Implement typing indicator
- [ ] Wire streaming to Telegram messages

### Phase 3: State Chat (Week 3)

**Step 3.1: State Chat Client**
- [ ] Implement state publishing
- [ ] Implement ping/pong protocol
- [ ] Implement bot discovery (/list_bots, /list_projects)

**Step 3.2: State Management**
- [ ] Implement BotState model
- [ ] Implement state transitions
- [ ] Publish state on every change

**Step 3.3: Connection Protocol**
- [ ] Implement claim/accept connection
- [ ] Implement control message forwarding
- [ ] Implement break connection

### Phase 4: Bot-to-Bot Control (Week 4)

**Step 4.1: Gateway Mode**
- [ ] Implement /connect <bot> handler
- [ ] Forward user messages as control messages
- [ ] Handle control responses and stream to user

**Step 4.2: Worker Mode**
- [ ] Handle incoming control messages
- [ ] Execute commands on behalf of gateway
- [ ] Stream results back as control responses

**Step 4.3: Edge Cases**
- [ ] Implement /force_disconnect
- [ ] Handle timeout on connection handshake
- [ ] Handle sibling bot blocking

### Phase 5: Voice & Polish (Week 5)

**Step 5.1: Voice Transcription**
- [ ] Implement MiniMax API client
- [ ] Handle voice message downloads
- [ ] Transcribe and add to accumulator

**Step 5.2: Error Handling**
- [ ] Graceful error recovery
- [ ] User-friendly error messages
- [ ] Logging

**Step 5.3: Testing**
- [ ] Write unit tests for all components
- [ ] Integration tests for handlers
- [ ] Mock Telegram API, OpenCode, MiniMax

## 9. Testing Strategy

### 9.1 Unit Tests

| Module | What to Test |
|--------|-------------|
| `config.py` | Valid config loads, missing required fields fail, defaults applied |
| `access.py` | Whitelist allows/blocks, group chat allows all, state chat allows all |
| `accumulator.py` | Add messages, get_and_clear returns joined text, last_prompt saved, /repeat works |
| `state.py` | State transitions valid, invalid transitions rejected, controlled_by invariant |
| `opencode.py` | Subprocess starts, output streamed, error handling, kill works |
| `state_chat.py` | State message formatting, message splitting, ping/pong parsing |
| `voice.py` | Audio file download, API call, transcription result |
| `connection.py` | Claim/accept flow, control message formatting, break flow |
| `protocol/parser.py` | Parse all protocol message types, handle malformed input |

### 9.2 Test Fixtures

```python
# conftest.py

@pytest.fixture
def config():
    return BotConfig(
        bot_token="test:token",
        bot_id="test-bot-1",
        bot_name="Test Bot",
        project_path="/tmp/test-project",
    )

@pytest.fixture
def mock_bot():
    """Mock aiogram Bot."""
    bot = AsyncMock(spec=Bot)
    bot.send_message = AsyncMock()
    bot.send_chat_action = AsyncMock()
    return bot

@pytest.fixture
def mock_opencode():
    """Mock OpenCode subprocess."""
    # Use asyncio subprocess mock
    pass

@pytest.fixture
def accumulator():
    return MessageAccumulator()

@pytest.fixture
def state(config):
    return BotState(
        bot_id=config.bot_id,
        bot_name=config.bot_name,
        project_path=config.project_path,
        updated_at=time.time(),
    )
```

### 9.3 Key Test Cases

**Access Control:**
- Whitelisted user in private chat → allowed
- Non-whitelisted user in private chat → blocked
- Any user in allowed group chat → allowed
- Any user in state chat → allowed (for bot commands)
- User in non-allowed group chat → blocked
- Busy bot: controlling user sends command → allowed
- Busy bot: non-controlling user sends command → rejected
- /clear_state from whitelisted user while bot busy → allowed (emergency bypass)

**Message Accumulation:**
- Single text message → buffer has message
- Multiple text messages → buffer has all joined
- Voice message → transcribed text in buffer
- Text + voice combined → both in buffer
- /do → buffer cleared, last_prompt saved
- /repeat → last_prompt re-executed
- /new → buffer cleared, last_prompt cleared, session_active reset
- Empty buffer + /do → error message, no OpenCode call
- Two users send messages simultaneously, /do from user A only executes user A's buffer

**State Transitions:**
- idle + /connect → connected
- idle + /connect <other> → controlling
- connected + /do → in_project_user_control (sets controlled_by_user)
- connected + /do (from gateway) → in_project_external_control (sets controlled_by_bot)
- connected + /disconnect → idle
- in_project_user_control + done → connected (clears controlled_by_user)
- in_project_external_control + done → connected (clears controlled_by_bot)
- controlling + /disconnect → idle
- Any + /clear_state → idle
- idle + sibling busy → idle_blocked (matched by bot_token_hash)
- idle_blocked + sibling idle → idle
- connected + SESSION_TIMEOUT → idle
- controlling + SESSION_TIMEOUT → idle
- Concurrent transitions serialized by asyncio.Lock

**OpenCode Server + Runner:**
- Server starts, port detected from stderr
- Runner connects to server, returns text
- JSON events parsed correctly (step_start, text, step_finish)
- Run with --continue → session continued
- Streaming → chunks delivered via callback
- Error (exit code non-zero) → OpenCodeError raised
- Kill → client process terminated
- Timeout → process killed from start time (not after streaming)
- stdin=DEVNULL → no hanging on prompts
- stderr merged into stdout → no deadlock
- Server killed on bot shutdown
- Runner handles non-JSON lines gracefully
- Server failure at startup → bot starts in degraded mode

**Protocol Parsing:**
- Valid ping → parsed as PING
- Valid bot_info → parsed, known_bots updated
- Valid state message → JSON extracted
- Valid control message → text extracted
- Valid control_response → text extracted
- Valid claim/accept/break → parsed correctly
- Malformed message → ignored (no crash)
- Control message from non-controlling bot → ignored
- Protocol message embedded in regular text → protocol handled, text accumulated
- Multiple protocol messages in one Telegram message → all parsed
- Truncated protocol message → ignored
- Protocol message with JSON containing delimiter characters → handled by regex boundaries
- Case sensitivity of delimiters → case-sensitive match

**Discovery:**
- /list_bots → sends ping, collects bot_info, formats list
- /list_projects → sends ping, collects bot_info, formats table with project details
- Timeout on discovery → returns what was collected, notes missing bots

**Connection:**
- Claim → accept flow completes
- Claim timeout → error returned to user
- Claim when busy → no response (implicit reject)
- Break connection resets state
- Incoming control message → processed or rejected
- Control response forwarded with prefix in gateway mode

**Gateway Mode:**
- /connect <bot_id> succeeds with accept
- /connect (no args) → own project, connected state
- Messages forwarded as control
- /do triggers execution, output prefixed
- /disconnect resets state, sends break

**Voice:**
- Voice downloaded, transcribed, added to buffer
- Temp file cleaned up after transcription
- Missing API key → error message
- API error → error message, buffer unchanged

**StreamBatcher:**
- Collects chunks, flushes on interval
- Flushes remaining on stop
- No flush if buffer empty
- Double start raises RuntimeError
- Task does not leak on shutdown

### 9.4 Mocking Strategy

```python
# Mock OpenCode subprocess
async def mock_opencode_process(prompt, exit_code=0, output="done"):
    process = AsyncMock()
    process.stdout = AsyncIteratorMock([f"{output}\n".encode()])
    process.stderr = AsyncIteratorMock([])
    process.returncode = exit_code
    process.wait = AsyncMock(return_value=exit_code)
    process.kill = AsyncMock()
    return process

# Mock Telegram Bot API
@pytest.fixture
def mocked_bot():
    with patch("aiogram.Bot") as MockBot:
        bot = AsyncMock()
        bot.send_message = AsyncMock()
        bot.send_chat_action = AsyncMock()
        bot.download = AsyncMock()  # for voice
        MockBot.return_value = bot
        yield bot
```

## 10. Error Handling Strategy

| Error | Handling |
|-------|----------|
| OpenCode not found | Log error, notify user, start bot in degraded mode (without OpenCode) |
| OpenCode serve fails to start | Log error, start bot in degraded mode, notify on /start |
| OpenCode crash (exit non-zero) | Report error, wait for next prompt, stay connected |
| OpenCode timeout | Kill client process, report timeout, stay connected |
| MiniMax API error | Report error, voice message ignored, prompt buffer unchanged |
| State chat unreachable | Log warning, continue operating without state sync |
| Connection handshake timeout | Report timeout, return to idle/controlling |
| Force disconnect | Kill OpenCode client process, reset state, notify both sides |
| Duplicate bot ID | Log warning, both instances operate independently |
| Message too long (>4096) | Split into multiple Telegram messages via `_split_message` |
| Empty prompt on /do | Reply "No prompt accumulated. Send your task first." |
| Control message from non-controlling bot | Ignore and log |
| ANSI escape sequences in output | Stripped by `strip_ansi()` before sending |
| Voice temp files | Auto-deleted via `tempfile.NamedTemporaryFile(delete=True)` |
| Telegram 429 rate limit | Retry with exponential backoff (max 3 retries) |
| Double-claim race | Atomic try_claim with lock; second claimant silently rejected |

## 11. Logging

```python
# Structured logging
import structlog

logger = structlog.get_logger()

# Key log points:
# - Bot startup (config summary)
# - State transitions (from -> to, triggered_by)
# - OpenCode execution (prompt preview, duration, exit_code)
# - Connection events (claim, accept, break, with peer)
# - Access denied events (user_id, chat_id, reason)
# - Errors (with context)
```
