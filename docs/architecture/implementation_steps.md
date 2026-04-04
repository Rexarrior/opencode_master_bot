# Implementation Steps: Detailed Breakdown

## Phase 1: Foundation

### Step 1.1: Project Setup

**Files to create:**
- `pyproject.toml` — dependencies, tool configs
- `ruff.toml` — linting rules
- `.env.example` — template with all variables
- `src/bot/__init__.py`, `src/bot/__main__.py`, `src/bot/main.py`
- `src/bot/core/__init__.py`
- `src/bot/handlers/__init__.py`
- `src/bot/services/__init__.py`
- `src/bot/protocols/__init__.py`
- `src/bot/middleware/__init__.py`
- `src/bot/models/__init__.py`
- `tests/__init__.py`, `tests/conftest.py`

**Dependencies:**
```toml
[project]
name = "opencode-bot"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "aiogram>=3.14,<4",
    "pydantic>=2.0,<3",
    "pydantic-settings>=2.0,<3",
    "aiohttp>=3.9,<4",
    "structlog>=24.1,<25",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0,<9",
    "pytest-asyncio>=0.24,<1",
    "aioresponses>=0.7,<1",
    "pytest-cov>=5.0,<6",
    "mypy>=1.10,<2",
    "ruff>=0.6,<1",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"

[tool.mypy]
strict = true
```

### Step 1.2: Config Module

**File:** `src/bot/config.py`

**Logic:**
1. Use `pydantic-settings` with `EnvSettingsSource`
2. Parse `ALLOWED_USERS` from comma-separated string to `list[int]`
3. Parse `ALLOWED_CHATS` from comma-separated string to `list[str]`
4. Validate: `BOT_TOKEN` and `BOT_ID` are required
5. `BOT_NAME` defaults to `BOT_ID` if empty

**Tests:**
- Valid env loads correctly
- Missing `BOT_TOKEN` raises error
- Missing `BOT_ID` raises error
- `ALLOWED_USERS` parsed from "123,456" to `[123, 456]`
- `BOT_NAME` defaults to `BOT_ID`

### Step 1.3: Bot Core

**File:** `src/bot/main.py`

**Logic:**
1. Load config from env
2. Create `Bot` and `Dispatcher` from aiogram
3. Register routers (commands, messages, admin)
4. Register middleware (access control)
5. Start polling
6. On startup: publish state to state chat (if configured)
7. On shutdown: clean up subprocesses

**Tests:**
- Bot starts without errors (integration, mocked)
- Routers are registered
- Middleware is registered

### Step 1.4: Access Control Middleware

**File:** `src/bot/middleware/access.py`

**Logic:**
```
on_pre_process(update):
    chat_type = update.event.chat.type
    chat_id = update.event.chat.id
    user_id = update.event.from_user.id

    if chat_type == "private":
        if user_id not in config.allowed_users:
            raise SkipUpdate()

    elif chat_type in ("group", "supergroup"):
        if chat_id is state_chat_id:
            pass  # allow all in state chat
        elif str(chat_id) in config.allowed_chats or chat_id in config.allowed_chats:
            pass  # allow all in allowed groups
        else:
            raise SkipUpdate()

    else:
        raise SkipUpdate()  # channel, unknown
```

**Tests:**
- Whitelisted user, private chat → passes
- Non-whitelisted user, private chat → blocked
- Any user, state chat → passes
- Any user, allowed group chat → passes
- Any user, unknown group chat → blocked
- Channel update → blocked

## Phase 2: OpenCode Integration

### Step 2.1: OpenCode Runner

**File:** `src/bot/services/opencode.py`

**Logic:**
1. Build command: `opencode -p "<prompt>" -q [-c <project_path>]`
2. `asyncio.create_subprocess_exec` with PIPE for stdout/stderr
3. Read stdout line by line, call `on_chunk` for each
4. Wait for process completion
5. Return full output
6. `kill()` method for force disconnect

**Tests:**
- Successful run returns output
- Chunks are streamed via callback
- Exit code 1 raises error
- `kill()` terminates process
- Project path passed via `-c`

### Step 2.2: Message Accumulator

**File:** `src/bot/core/accumulator.py`

**Logic:**
- Dict of `user_id -> list[str]` for buffers
- Dict of `user_id -> str` for last prompts
- `add(user_id, text)` — append to buffer
- `get_and_clear(user_id)` — join, save to last_prompts, clear buffer
- `get_last_prompt(user_id)` — return last prompt
- `clear(user_id)` — clear buffer only

**Tests:**
- Add single message, get returns it
- Add multiple messages, get returns joined
- Get clears buffer
- Last prompt saved after get_and_clear
- Repeat returns last prompt
- Clear removes buffer but not last_prompt

### Step 2.3: Streaming

**File:** `src/bot/services/streaming.py`

**Logic:**
- `StreamBatcher`: collects chunks, flushes every 5s
- `TypingKeeper`: sends `send_chat_action("typing")` every 3s
- Both run as asyncio tasks, stoppable via `asyncio.Event`

**Tests:**
- Batcher collects chunks, flushes on interval
- Batcher flushes remaining on stop
- No flush if buffer empty
- Typing keeper sends actions periodically
- Typing keeper stops on event

## Phase 3: State Chat

### Step 3.1: State Chat Client

**File:** `src/bot/services/state_chat.py`

**Logic:**
- `publish_state(state)` — serialize to JSON, wrap in delimiters, send
- `send_ping()` — send `<--ping--/>`
- `send_pong()` — send `<--pong--/>`
- `request_project_list()` — send `<--list_projects--/>`
- Message splitting if >4096 chars
- Track known bots from pong responses

**Tests:**
- State message format correct
- Long state split into multiple messages
- Ping message format correct
- Bot list updated from pong responses

### Step 3.2: State Management

**File:** `src/bot/core/state.py`

**Logic:**
- `BotState` model with validation
- `StateManager` class:
  - `transition(new_status)` — validate transition, update, publish
  - `set_controlled_by(user_or_bot_id)` — update controller
  - `publish()` — send to state chat
- Transition validation table:

| From | To | Valid |
|------|-----|-------|
| idle | connected | Yes |
| idle | controlling | Yes |
| idle | idle_blocked | Yes |
| idle_blocked | idle | Yes |
| connected | in_project_user_control | Yes |
| connected | idle | Yes |
| in_project_user_control | connected | Yes |
| in_project_user_control | idle | Yes (force) |
| controlling | in_project_external_control | Yes |
| controlling | idle | Yes |
| in_project_external_control | controlling | Yes |
| in_project_external_control | idle | Yes (force) |
| any | idle | Yes (/clear_state) |

**Tests:**
- All valid transitions succeed
- Invalid transitions raise error
- State published on transition
- controlled_by field updated correctly

### Step 3.3: Connection Protocol

**File:** `src/bot/services/connection.py`

**Logic:**
- `claim_connection(target_bot_id)` — send claim, wait for accept (timeout 30s)
- `handle_claim(claimant_id)` — if idle, accept and update state
- `handle_accept(acceptor_id)` — mark connection established
- `break_connection()` — send break, reset state
- Handler for incoming protocol messages in state chat

**Tests:**
- Claim → accept flow completes
- Claim timeout → error
- Claim when busy → reject (no response or explicit reject)
- Break connection resets state
- Incoming claim handled correctly

## Phase 4: Bot-to-Bot Control

### Step 4.1: Gateway Mode

**File:** `src/bot/handlers/gateway.py`

**Logic:**
- `/connect <bot_id>` handler:
  1. Check not already controlling
  2. Send claim via state chat
  3. Wait for accept
  4. Update state to `controlling`
  5. Notify user
- Message handler when controlling:
  1. Accumulate messages
  2. On `/do`, send as control message
  3. Stream control responses to user
- `/disconnect` handler:
  1. Send control "/disconnect"
  2. Wait for response
  3. Reset state

**Tests:**
- /connect succeeds with accept
- /connect fails on timeout
- /connect fails when already controlling
- Messages forwarded as control
- /do triggers execution
- /disconnect resets state

### Step 4.2: Worker Mode

**File:** `src/bot/handlers/worker.py`

**Logic:**
- Handle incoming control messages:
  1. Parse `<--control-->...<--control-->`
  2. If text, add to accumulator (from gateway bot as user)
  3. If `/do`, execute and stream responses
  4. If `/disconnect`, accept and break
  5. If `/new`, clear and start fresh
  6. If `/repeat`, retry last prompt
- Send control responses back

**Tests:**
- Control text added to buffer
- Control /do executes and streams
- Control /disconnect accepted
- Control /new clears buffer
- Responses sent as control_response

### Step 4.3: Edge Cases

**Logic:**
- `/force_disconnect`:
  1. Kill OpenCode subprocess if running
  2. Reset state without waiting for response
  3. Notify user
- Sibling bot blocking:
  1. On state change to busy, check if same TG bot (same token)
  2. If yes and different bot_id, set self to idle_blocked
  3. On sibling idle, set self back to idle
- Connection handshake timeout:
  1. 30s timeout on accept
  2. On timeout, notify user, return to previous state

**Tests:**
- Force disconnect kills process
- Force disconnect resets state
- Sibling busy → idle_blocked
- Sibling idle → idle
- Handshake timeout handled

## Phase 5: Voice & Polish

### Step 5.1: Voice Transcription

**File:** `src/bot/services/voice.py`

**Logic:**
1. On voice message: download file via `bot.download(file_id)`
2. Send to MiniMax Speech Recognition API
3. Return transcribed text
4. Add text to accumulator

**Tests:**
- Voice message downloaded
- API call made with correct params
- Transcription returned
- API error handled gracefully

### Step 5.2: Error Handling

**Logic:**
- Wrap all external calls in try/except
- Log errors with context
- Send user-friendly messages
- Never crash the bot

**Tests:**
- OpenCode not found → error message
- MiniMax API down → error message
- State chat unreachable → warning logged
- Network error → graceful recovery

### Step 5.3: Full Integration Tests

**Test scenarios:**
1. User sends text → /do → gets OpenCode output
2. User sends text + voice → /do → gets combined output
3. User sends text → /new → buffer cleared
4. User sends text → /do → /repeat → same output
5. User connects to bot B → sends task → gets result → disconnects
6. Bot A controls Bot B → task executed → result returned
7. /clear_state resets everything
8. /force_disconnect kills running process
9. Multiple users try to control busy bot → only controller succeeds
10. Bot restarts → recovers state from state chat
