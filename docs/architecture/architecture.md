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
│  OpenCode CLI    │
│  (subprocess)    │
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
│       │   └── admin.py             # /clear_state, /force_disconnect
│       │
│       ├── services/
│       │   ├── __init__.py
│       │   ├── opencode.py          # OpenCode subprocess management
│       │   ├── state_chat.py        # State chat read/write, discovery
│       │   ├── voice.py             # MiniMax transcription
│       │   └── connection.py        # Bot-to-bot connection protocol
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
class BotStatus(str, Enum):
    IDLE = "idle"
    IDLE_BLOCKED = "idle_blocked"
    CONNECTED = "connected"
    IN_PROJECT_USER_CONTROL = "in_project_user_control"
    IN_PROJECT_EXTERNAL_CONTROL = "in_project_external_control"
    CONTROLLING = "controlling"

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
    last_prompt_user: str | None = None      # who sent the last prompt
    updated_at: float                        # timestamp
```

### 4.2 Config

```python
class BotConfig(BaseModel):
    bot_token: str
    bot_id: str
    bot_name: str = ""
    project_description: str = ""
    project_path: str = ""
    state_chat_id: str | None = None
    state_chat_name: str | None = None
    opencode_path: str = "opencode"
    minimax_api_key: str | None = None
    session_timeout: int = 3600
    allowed_users: list[int] = []
    allowed_chats: list[str] = []
```

### 4.3 Protocol Messages

```python
# All protocol messages are plain text in Telegram with delimiters

# Discovery
PING = "<--ping--/>"
PONG = "<--pong--/>"
BOT_INFO = "<--bot_info-->{json}</--bot_info-->"  # bot_id, bot_name, project_description, project_path, status
LIST_PROJECTS = "<--list_projects--/>"
PROJECT_INFO = "<--project_info-->{json}</--project_info-->"  # same payload as BOT_INFO

# Connection
CLAIM_CONNECTION = "<--claim_connection-->{bot_id}</--claim_connection>"
ACCEPT_CONNECTION = "<--accept_connection-->{bot_id}</--accept_connection>"
BREAK_CONNECTION = "<--break_connection-->accept</--break_connection>"

# Control
CONTROL = "<--control-->{text}</--control-->"
CONTROL_RESPONSE = "<--control_response-->{text}</--control_response>"

# State
STATE_PREFIX = "<--state-->"
STATE_SUFFIX = "</--state-->"
```

## 5. Key Component Details

### 5.1 Access Control Middleware

```
Incoming Update
    │
    ▼
Determine chat type:
├── Private chat
│   └── Check user_id in allowed_users
│       ├── Yes → continue to busy check
│       └── No → ignore (no response)
│
├── Group chat (non-state)
│   └── Check chat_id in allowed_chats
│       ├── Yes → continue to busy check
│       └── No → ignore
│
├── State chat
│   └── Check chat matches state_chat_id or state_chat_name
│       ├── Yes → continue to busy check
│       └── No → ignore
│
└── Channel/other
    └── ignore

Busy check (after access pass):
├── Command is /clear_state
│   └── Always allow (emergency bypass)
│
├── Bot is busy (status in [in_project_user_control, in_project_external_control, controlling])
│   └── Check if update.from_user.id matches controlled_by_user
│       ├── Yes → pass
│       └── No → reject with "Bot is busy, controlled by {controller}"
│
└── Bot is idle or connected
    └── pass
```

### 5.2 Message Accumulator

```python
class MessageAccumulator:
    """Per-user message buffer."""

    def __init__(self):
        self._buffers: dict[str, list[str]] = defaultdict(list)
        self._last_prompts: dict[str, str] = {}  # user_id -> last prompt

    def add(self, user_id: str, text: str):
        self._buffers[user_id].append(text)

    def get_and_clear(self, user_id: str) -> str:
        """Get accumulated text and clear buffer. Saves to last_prompts."""
        parts = self._buffers.pop(user_id, [])
        prompt = "\n".join(parts)
        if prompt:
            self._last_prompts[user_id] = prompt
        return prompt

    def get_last_prompt(self, user_id: str) -> str | None:
        return self._last_prompts.get(user_id)

    def clear(self, user_id: str):
        self._buffers.pop(user_id, None)
```

### 5.3 OpenCode Runner

```python
import re

_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')

def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub('', text)

class OpenCodeRunner:
    """Manages OpenCode subprocess execution with streaming."""

    def __init__(self, config: BotConfig):
        self.config = config
        self._process: asyncio.subprocess.Process | None = None
        self._running = False
        self._last_response: str = ""  # stored for session continuity

    async def run(
        self,
        prompt: str,
        on_chunk: Callable[[str], Awaitable[None]],
        timeout: float = 600.0,
    ) -> str:
        """
        Run OpenCode with prompt.
        Streams output chunks via on_chunk callback.
        Returns final output.
        """
        args = [
            self.config.opencode_path,
            "-p", prompt,
            "-q",  # quiet mode, no spinner
        ]
        if self.config.project_path:
            args.extend(["-c", self.config.project_path])

        self._process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.DEVNULL,  # prevent hanging on interactive prompts
            cwd=self.config.project_path or None,
        )
        self._running = True

        full_output = []
        try:
            async for line in self._process.stdout:
                text = strip_ansi(line.decode("utf-8", errors="replace"))
                full_output.append(text)
                await on_chunk(text)

            stderr_output = await self._process.stderr.read()
            await asyncio.wait_for(self._process.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            await self.kill()
            raise
        finally:
            self._running = False

        self._last_response = "".join(full_output)
        return self._last_response

    async def kill(self):
        if self._process and self._running:
            self._process.kill()
            await self._process.wait()
            self._running = False

    def get_last_response(self) -> str:
        return self._last_response
```

### 5.4 State Chat Client

```python
class StateChatClient:
    """Reads/writes state to Telegram group chat."""

    def __init__(self, bot: Bot, chat_id: int):
        self.bot = bot
        self.chat_id = chat_id
        self._known_bots: dict[str, BotInfo] = {}  # bot_id -> info
        self._last_seen_offset = 0
        self._pong_event: asyncio.Event | None = None

    async def publish_state(self, state: BotState):
        """Publish state as JSON in chat."""
        json_text = state.model_dump_json()
        message = f"<--state-->{json_text}</--state-->"
        chunks = self._split_message(message)
        for chunk in chunks:
            await self.bot.send_message(self.chat_id, chunk)

    async def send_ping(self, wait_timeout: float = 10.0) -> list[BotInfo]:
        """Send ping, collect bot_info responses with timeout."""
        self._pong_event = asyncio.Event()
        await self.bot.send_message(self.chat_id, "<--ping--/>")
        # Wait for timeout; handlers populate _known_bots from bot_info messages
        await asyncio.sleep(wait_timeout)
        return list(self._known_bots.values())

    async def send_pong(self):
        """Send bare pong (legacy, kept for compatibility)."""
        await self.bot.send_message(self.chat_id, "<--pong--/>")

    async def send_bot_info(self, state: BotState):
        """Send full bot info for discovery."""
        info = {
            "bot_id": state.bot_id,
            "bot_name": state.bot_name,
            "project_description": state.project_description,
            "project_path": state.project_path,
            "status": state.status,
        }
        json_text = json.dumps(info)
        msg = f"<--bot_info-->{json_text}</--bot_info-->"
        await self.bot.send_message(self.chat_id, msg)

    async def send_claim_connection(self, target_bot_id: str):
        msg = f"<--claim_connection-->{target_bot_id}</--claim_connection>"
        await self.bot.send_message(self.chat_id, msg)

    async def send_control(self, text: str):
        msg = f"<--control-->{text}</--control-->"
        await self.bot.send_message(self.chat_id, msg)

    async def send_control_response(self, text: str):
        msg = f"<--control_response-->{text}</--control_response>"
        await self.bot.send_message(self.chat_id, msg)
```

### 5.5 Connection Manager

```
Gateway Bot                    State Chat                    Worker Bot
    │                              │                              │
    │── claim_connection(A) ──────>│                              │
    │                              │── claim_connection(A) ──────>│
    │                              │                              │
    │                              │<── accept_connection(G) ─────│
    │<── accept_connection(G) ─────│                              │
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
    │── break_connection ──────────>│                              │
    │ (gateway initiates break)    │                              │
    │                              │── break_connection ─────────>│
    │                              │<── break_connection(accept) ─│
    │<── break_connection(accept) ─│                              │
```

Teardown is initiated by the Gateway. Gateway sends `/disconnect` control message, Worker accepts and responds. Then Gateway sends `break_connection` to finalize. Worker responds with `break_connection(accept)`. Both sides reset state.

## 6. Important Technical Notes

### 6.1 OpenCode Session Continuity

OpenCode non-interactive mode creates a **new session per run**. Each run is independent. To achieve session continuity:

**Approach**: Include previous context in the prompt.
- Store the last OpenCode response in `OpenCodeRunner._last_response`
- On next `/do`, prepend: `Previous context: {last_response}\n\nNew task: {new_prompt}`
- The `/repeat` command re-sends the exact same prompt

This is a pragmatic workaround. OpenCode's `.opencode/sessions` stores session data for interactive mode but non-interactive runs do not continue previous sessions.

### 6.2 State Chat Discovery

**Problem**: Standard Telegram Bot API cannot read chat history (only incoming updates).

**Solution**: State broadcast approach — each bot publishes full state on startup and responds to pings with `bot_info` messages.

On startup:
1. Bot publishes its state to state chat
2. Bot sends `<--ping--/>`
3. Other bots respond with `<--bot_info-->{json}</--bot_info-->`
4. Bot builds its view of the system from responses

**Limitation**: A restarting bot cannot discover bots that were offline during restart. Mitigation:
- Periodic state rebroadcast: every 60s, each bot re-publishes its state to state chat
- This ensures eventual consistency even after restarts

### 6.3 Streaming Output Batching

```python
class StreamBatcher:
    """Batches streaming output, sends every 5 seconds."""

    def __init__(self, send_fn, interval=5.0):
        self.send_fn = send_fn
        self.interval = interval
        self._buffer = []
        self._task: asyncio.Task | None = None
        self._stopped = False

    async def start(self):
        self._stopped = False
        self._task = asyncio.create_task(self._flush_loop())

    async def add(self, chunk: str):
        self._buffer.append(chunk)

    async def _flush_loop(self):
        try:
            while not self._stopped:
                await asyncio.sleep(self.interval)
                await self._flush()
        except asyncio.CancelledError:
            await self._flush()  # final flush on cancel

    async def _flush(self):
        if not self._buffer:
            return
        text = "".join(self._buffer)
        self._buffer.clear()
        await self.send_fn(text)

    async def flush_and_stop(self):
        self._stopped = True
        await self._flush()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
```

`flush_and_stop` is called by the handler when OpenCode completes or on `/force_disconnect`. It is also called in the bot's shutdown lifecycle to prevent task leaks.

### 6.4 State Publish Throttling

State is published on **status transitions only**, not on every field update. During an OpenCode run the status does not change, so no state spam. The `updated_at` field is updated in memory but not published unless status changes.

A periodic rebroadcast task runs every 60s to ensure eventual consistency after restarts.

### 6.5 Voice Message Handler

```
Voice message received
    │
    ▼
Download file via bot.download(file_id)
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
```

## 7. State Machine (Detailed)

```
                    ┌─────────────────────────────────────────┐
                    │                                         │
                    ▼                                         │
    ┌──────┐    /connect     ┌───────────┐                   │
    │ IDLE │ ──────────────> │ CONNECTED │                   │
    └──┬───┘                 └─────┬─────┘                   │
       │                           │                         │
       │ /connect <other>          │ /do                     │
       ▼                           ▼                         │
 ┌───────────────┐          ┌────────────────────┐            │
 │  CONTROLLING  │◄─────────│ IN_PROJECT_USER_   │            │
 └───────┬───────┘          │     CONTROL        │            │
         │                  └────────────────────┘            │
         │ /do (from remote)                                  │
         ▼                                                    │
 ┌───────────────────────────┐                                │
 │ IN_PROJECT_EXTERNAL_CONTROL│                                │
 └───────────┬───────────────┘                                │
             │                                                │
             │ /disconnect or /force_disconnect or done       │
             ▼                                                │
     (back to previous state)                                 │
                                                              │
     /disconnect from CONNECTED ───> IDLE                     │
     /disconnect from CONTROLLING ──> IDLE                    │
     /clear_state from any state ───> IDLE                    │
     idle → idle_blocked (sibling busy)                       │
     idle_blocked → idle (sibling idle)                       │
```

### State + controlled_by invariant

| Status | controlled_by_user | controlled_by_bot | controlling |
|--------|-------------------|-------------------|-------------|
| idle | None | None | None |
| idle_blocked | None | None | None |
| connected | user_id | None | None |
| in_project_user_control | user_id | None | None |
| in_project_external_control | None | bot_id (gateway) | None |
| controlling | None | None | bot_id (worker) |

### Streaming Prefix for Gateway Mode

When a Gateway bot relays OpenCode output from a Worker, all streamed messages are prefixed:
`<подключен к {BOT_NAME}> {output}`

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
- /new → buffer cleared, last_prompt preserved
- Empty buffer + /do → error message, no OpenCode call

**State Transitions:**
- idle + /connect → connected
- idle + /connect <other> → controlling
- connected + /do → in_project_user_control
- connected + /disconnect → idle
- in_project_user_control + done → connected
- controlling + remote /do → in_project_external_control
- controlling + /disconnect → idle
- in_project_external_control + done → controlling
- Any + /clear_state → idle
- idle + sibling busy → idle_blocked
- idle_blocked + sibling idle → idle

**OpenCode Runner:**
- Successful run → full output returned, ANSI stripped
- Streaming → chunks delivered via callback
- Error (exit code 1) → error reported
- Kill → process terminated
- Timeout → process killed, exception raised
- stdin=DEVNULL → no hanging on prompts

**Protocol Parsing:**
- Valid ping → parsed as PING
- Valid bot_info → parsed, known_bots updated
- Valid state message → JSON extracted
- Valid control message → text extracted
- Valid control_response → text extracted
- Valid claim/accept/break → parsed correctly
- Malformed message → ignored
- Control message from non-controlling bot → ignored

**Discovery:**
- /list_bots → sends ping, collects bot_info, formats list
- /list_projects → sends list_projects, collects project_info, formats table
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
| OpenCode not found | Log error, notify user, stay in current state |
| OpenCode crash (exit 1) | Report error, wait for next prompt, stay connected |
| OpenCode timeout | Kill process, report timeout, stay connected |
| MiniMax API error | Report error, voice message ignored, prompt buffer unchanged |
| State chat unreachable | Log warning, continue operating without state sync |
| Connection handshake timeout | Report timeout, return to idle/controlling |
| Force disconnect | Kill subprocess, reset state, notify both sides |
| Duplicate bot ID | Log warning, both instances operate independently |
| Message too long (>4096) | Split into multiple Telegram messages |
| Empty prompt on /do | Reply "No prompt accumulated. Send your task first." |
| Control message from non-controlling bot | Ignore and log |
| ANSI escape sequences in output | Strip before sending to Telegram |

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
