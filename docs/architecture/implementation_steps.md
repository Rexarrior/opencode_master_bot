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

**justfile:**
```justfile
default:
    @just --list

test:
    pytest tests/ -v --cov=src/bot --cov-report=term-missing

lint:
    ruff check src/ tests/

format:
    ruff format src/ tests/

typecheck:
    mypy src/bot

run:
    python -m src.bot
```

### Step 1.2: Config Module

**File:** `src/bot/config.py`

**Logic:**
1. Use `pydantic-settings` with `EnvSettingsSource`
2. Parse `ALLOWED_USERS` from comma-separated string to `list[int]`: `[int(x.strip()) for x in value.split(",") if x.strip()]`
3. Parse `ALLOWED_CHATS` from comma-separated string to `set[str]` (contains stringified IDs)
4. Auto-compute `BOT_TOKEN_HASH` as SHA256 of `BOT_TOKEN` if not provided
5. Validate: `BOT_TOKEN` and `BOT_ID` are required
6. `BOT_NAME` defaults to `BOT_ID` if empty (via `@model_validator`)

**Tests:**
- Valid env loads correctly
- Missing `BOT_TOKEN` raises error
- Missing `BOT_ID` raises error
- `ALLOWED_USERS` parsed from "123, 456" to `[123, 456]`
- `ALLOWED_USERS` parsed from "123,,456" to `[123, 456]` (empty skipped)
- `BOT_NAME` defaults to `BOT_ID`
- `BOT_TOKEN_HASH` auto-computed when absent
- `BOT_TOKEN_HASH` preserved when provided

### Step 1.3: Bot Core

**File:** `src/bot/main.py`

**Logic:**
1. Load config from env
2. Create `Bot` and `Dispatcher` from aiogram
3. Register routers: protocol (highest priority), commands, discovery, messages, admin
4. Register middleware (access control — Phase 1)
5. Start polling
6. On startup: publish state to state chat (if configured), send ping, start 60s rebroadcast task
7. On shutdown: cancel rebroadcast task, kill any running OpenCode, flush stream batchers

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
        if config.state_chat_id and str(chat_id) == str(config.state_chat_id):
            pass  # allow all in state chat (by ID)
        elif not config.state_chat_id and config.state_chat_name and chat.username == config.state_chat_name:
            pass  # allow all in state chat (by name fallback)
        elif str(chat_id) in config.allowed_chats:
            pass  # allow all in allowed groups
        else:
            raise SkipUpdate()

    else:
        raise SkipUpdate()  # channel, unknown
```

Busy check (Phase 2) is implemented as a handler-level decorator in `src/bot/core/access.py` that has access to StateManager:
```
async def check_busy(handler, state_manager, user_id, command):
    if command == "/clear_state":
        return await handler()  # emergency bypass

    state = state_manager.get_state()
    if state.status in BUSY_STATUSES:
        if state.controlled_by_user != user_id:
            return reply("Bot is busy")
    return await handler()
```

**Tests:**
- Whitelisted user, private chat → passes
- Non-whitelisted user, private chat → blocked
- Any user, state chat → passes
- Any user, allowed group chat → passes
- Any user, unknown group chat → blocked
- Channel update → blocked
- Busy bot: controlling user → passes
- Busy bot: other user → rejected
- /clear_state while busy → passes (emergency bypass)

## Phase 2: OpenCode Integration

### Step 2.1: OpenCode Server + Runner

**File:** `src/bot/services/opencode.py`

**Architecture**: Two-process model (verified on live system):
1. `OpenCodeServer` — manages `opencode serve` background process
2. `OpenCodeRunner` — runs `opencode run --attach <url>` per task

**OpenCodeServer Logic:**
1. On bot startup: start `opencode serve --port 0 --hostname 127.0.0.1` as background subprocess
2. Detect assigned port (poll or parse output)
3. Provide `base_url` property for runner
4. On bot shutdown: kill server process

**OpenCodeRunner Logic:**
1. Build command: `opencode run --attach <base_url> [--continue] --format json -- "<prompt>"`
2. `asyncio.create_subprocess_exec` with PIPE for stdout, STDOUT merged into stdout, DEVNULL for stdin
3. Read stdout line by line, parse JSON events
4. Extract `type == "text"` events, call `on_chunk` with `part.text`
5. Wait for process completion with timeout
6. Check returncode, raise `OpenCodeError` if non-zero
7. Return concatenated text
8. `kill()` method for force disconnect (sets _running=False; the client process is short-lived)

**Tests:**
- Server starts, port detected
- Runner connects to server, returns text
- JSON events parsed correctly (step_start, text, step_finish)
- `--continue` flag passed when continue_session=True
- Exit code non-zero raises OpenCodeError
- stderr merged into stdout (no deadlock)
- stdin=DEVNULL (no hanging)
- Server killed on bot shutdown
- Runner handles non-JSON lines gracefully

### Step 2.2: Message Accumulator

**File:** `src/bot/core/accumulator.py`

**Logic:**
- Dict of `int (user_id) -> list[str]` for buffers
- Dict of `int (user_id) -> str` for last prompts
- Dict of `int (user_id) -> bool` for session_active tracking
- `add(user_id, text)` — append to buffer
- `get_and_clear(user_id)` — join, save to last_prompts, clear buffer
- `get_last_prompt(user_id)` — return last prompt
- `clear(user_id)` — clear buffer only
- `clear_all(user_id)` — clear buffer, last_prompt, and session_active (used by /new)
- `is_empty(user_id)` — check if buffer empty
- `should_continue_session(user_id)` — check if session_active
- `mark_session_active(user_id)` — set session_active after first /do

**Tests:**
- Add single message, get returns it
- Add multiple messages, get returns joined
- Get clears buffer
- Last prompt saved after get_and_clear
- Repeat returns last prompt
- Clear removes buffer but not last_prompt
- clear_all removes buffer, last_prompt, and session_active
- is_empty returns correct value
- Two users accumulate independently
- session_active tracked per user

### Step 2.3: Streaming

**File:** `src/bot/services/streaming.py`

**Logic:**
- `StreamBatcher`: collects chunks, flushes every 5s, uses asyncio.Event for clean stop, prevents double-start
- `TypingKeeper`: sends `send_chat_action("typing")` every 3s until stop event

```python
class TypingKeeper:
    """Sends typing action periodically until stopped."""

    def __init__(self, bot, chat_id):
        self.bot = bot
        self.chat_id = chat_id
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self):
        if self._task and not self._task.done():
            raise RuntimeError("TypingKeeper already running")
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop())

    async def _loop(self):
        try:
            while not self._stop_event.is_set():
                await self.bot.send_chat_action(self.chat_id, "typing")
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=3.0)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            pass

    async def stop(self):
        self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._task.cancel()
```

**Tests:**
- Batcher collects chunks, flushes on interval
- Batcher flushes remaining on stop
- No flush if buffer empty
- Double start raises RuntimeError
- Typing keeper sends actions every 3s
- Typing keeper stops on event
- Task does not leak on shutdown

## Phase 3: State Chat

### Step 3.1: State Chat Client

**File:** `src/bot/services/state_chat.py`

**Logic:**
- `publish_state(state)` — serialize to JSON, wrap in delimiters, send (split if >4096)
- `send_ping()` — send `<--ping--></--ping-->`, wait timeout, return collected bot_info
- `send_bot_info(state)` — send `<--bot_info-->{json}</--bot_info-->` (includes bot_token_hash)
- `register_bot_info(info)` — called by protocol handler to update _known_bots
- `send_claim_connection(target, from_bot_id)` — send claim with both IDs
- `send_accept_connection(from_bot_id)` — send accept
- `send_break_connection(from_bot_id)` — send break
- `send_break_connection_accept(from_bot_id)` — send break accept
- `send_control(text)` — send control message
- `send_control_response(text)` — send control response
- `_split_message(text, limit=4096)` — split respecting both opening and closing delimiters

**Tests:**
- State message format correct
- Long state split into multiple messages without breaking delimiters
- Ping message format correct (self-closing)
- Bot list updated from bot_info responses
- _split_message doesn't split inside any delimiter (opening or closing)
- All send methods produce correct format

### Step 3.2: State Management

**File:** `src/bot/core/state.py`

**Logic:**
- `BotState` model with validation (bot_name defaults to bot_id, updated_at defaults to time.time)
- `StateManager` class with `asyncio.Lock` for thread-safe transitions:
  - `transition(new_status)` — acquire lock, validate transition, update status, update `last_activity_at`, publish (only on status change)
  - `set_controlled_by_user(user_id)` — update controller
  - `set_controlled_by_bot(bot_id)` — update external controller
  - `publish()` — send to state chat (only on status transitions)
  - `try_claim(from_bot_id)` — atomic: if status == connected, set controlled_by_bot and return True; else return False
  - `touch()` — update `last_activity_at` (called on every user interaction)
- Periodic rebroadcast task: every 60s, republish full state
- SESSION_TIMEOUT task: every 30s, check inactivity and auto-disconnect from connected/controlling
- Transition validation table:

| From | To | Valid |
|------|-----|-------|
| idle | connected | Yes |
| idle | controlling | Yes |
| idle | idle_blocked | Yes |
| idle_blocked | idle | Yes |
| idle_blocked | controlling | Yes (can act as Gateway even if sibling busy) |
| connected | in_project_user_control | Yes |
| connected | in_project_external_control | Yes |
| connected | idle | Yes (user /disconnect) |
| in_project_user_control | connected | Yes (OpenCode finishes, /disconnect, or SESSION_TIMEOUT — kill runner) |
| in_project_external_control | connected | Yes |
| controlling | idle | Yes (/disconnect, /force_disconnect, or SESSION_TIMEOUT) |
| any | idle | Yes (/clear_state) |
| connected | idle | Yes (SESSION_TIMEOUT) |

**Tests:**
- All valid transitions succeed
- Invalid transitions raise error
- State published only on status transition (not on every field update)
- controlled_by_user field updated correctly
- controlled_by_bot field updated correctly
- Periodic rebroadcast sends state
- SESSION_TIMEOUT triggers auto-disconnect
- Concurrent transitions serialized by lock
- try_claim is atomic (no double-claim)

### Step 3.3: Connection Protocol

**File:** `src/bot/services/connection.py`

**Logic:**
- `claim_connection(target_bot_id)` — send claim, wait for accept (timeout 30s)
- `handle_claim(claimant_id)` — if idle or connected, accept and update state
- `handle_accept(acceptor_id)` — mark connection established, transition to controlling
- `break_connection()` — send break, reset state
- `handle_break_connection(bot_id)` — respond with break_connection_accept, reset state
- Handler for incoming protocol messages in state chat

**Tests:**
- Claim → accept flow completes
- Claim timeout → error
- Claim when busy → no response (implicit reject)
- Break connection resets state
- Incoming claim handled correctly
- break_connection → break_connection_accept flow

### Step 3.4: Protocol Message Handler

**File:** `src/bot/handlers/protocol.py`

**Logic:**
- Runs BEFORE message accumulator in the handler chain
- On every incoming message in state chat, run `parse_protocol_messages()`
- If protocol messages found:
  - Route each to its handler:
    - `ping` → send_bot_info
    - `bot_info` → register_bot_info, check for sibling (same bot_token_hash, different bot_id) → update idle_blocked if needed
    - `state` → parse JSON, update local bot registry, check for sibling busy → update idle_blocked
    - `claim_connection` → try_claim (atomic), if success send accept_connection
    - `accept_connection` → mark connection established, transition to controlling
    - `break_connection` → send break_connection_accept, reset state
    - `break_connection_accept` → reset state
    - `control` → forward to worker handler (validate controlled_by_bot matches sender)
    - `control_response` → forward to gateway handler (stream to user)
  - If message also contains non-protocol text, pass remaining text to accumulator
  - If message is purely protocol, do NOT accumulate
- Priority order: break > break_accept > claim > accept > control > control_response > bot_info > state > ping

**Tests:**
- Pure protocol message → handled, not accumulated
- Mixed message → protocol handled, text accumulated
- Multiple protocol messages in one Telegram message → all parsed and handled
- Malformed delimiter → ignored, text accumulated normally
- Protocol message with JSON containing delimiter chars → handled correctly
- Incoming state message from sibling → idle_blocked updated
- Incoming state message from non-sibling → registry updated only

### Step 4.0: SESSION_TIMEOUT

**Decision**: `SESSION_TIMEOUT` controls auto-disconnect after inactivity. If a bot is in `connected`, `controlling`, or `in_project_external_control` state with no activity for N seconds, it auto-disconnects back to `idle`/`connected` respectively.

**Logic:**
- On each state transition and user interaction, update `last_activity_at`
- Background task checks every 30s: if `now - last_activity_at > SESSION_TIMEOUT`:
  - `connected` → `idle`
  - `controlling` → `idle` (send break_connection)
  - `in_project_external_control` → `connected` (Gateway crashed, free the Worker)
  - `in_project_user_control` → `connected` (kill OpenCode runner, clear controlled_by_user)
- `/clear_state` resets the timer

**Tests:**
- Timeout triggers auto-disconnect from connected
- Timeout triggers auto-disconnect from controlling
- Activity resets timer
- /clear_state resets timer

## Phase 4: Bot-to-Bot Control

### Step 4.1: Gateway Mode

**File:** `src/bot/handlers/commands.py` (connect/disconnect), `src/bot/handlers/gateway.py` (message forwarding)

**Logic:**
- `/connect` (no args) handler:
  1. Check not already connected or controlling
  2. Transition to `connected` (do NOT set controlled_by_user)
  3. Notify user
- `/connect <bot_id>` handler:
  1. Check not already controlling
  2. Send claim via state chat
  3. Wait for accept (timeout 30s)
  4. Update state to `controlling`, set `controlling` field
  5. Notify user
- Message handler when controlling:
  1. Accumulate messages
  2. On `/do`, send as control message
  3. On `/repeat`, forward as control message (worker uses --continue)
  4. On `/new`, forward as control message (worker runs without --continue)
  5. Stream control responses to user with prefix `<connected to {BOT_NAME}>`
- `/disconnect` handler:
  1. Send control "/disconnect"
  2. Wait for response (timeout 30s)
  3. Send break_connection
  4. Reset state

**Tests:**
- /connect (no args) → connected state
- /connect succeeds with accept
- /connect fails on timeout
- /connect fails when already controlling
- Messages forwarded as control
- /do triggers execution
- /disconnect resets state, sends break
- Output prefixed with bot name

### Step 4.2: Worker Mode

**File:** `src/bot/handlers/worker.py`

**Logic:**
- Handle incoming control messages (via protocol parser):
  1. Parse `<--control-->...<--control-->`
  2. Validate: only accept from bot in `controlled_by_bot`
  3. If text, add to accumulator (from gateway bot as user)
  4. If `/do`, execute with `continue_session=True` (unless after /new), stream responses
  5. If `/disconnect`, accept and respond
  6. If `/new`, clear buffer, flag next run as non-continue
  7. If `/repeat`, retry last prompt with `continue_session=True`
- Send control responses back
- After task completion, transition back to `connected` (not `controlling`)

**Tests:**
- Control text added to buffer
- Control /do executes with --continue and streams
- Control /disconnect accepted
- Control /new clears buffer, next run without --continue
- Responses sent as control_response
- Control from non-controlling bot ignored
- After task, state returns to connected

### Step 4.3: Edge Cases

**Logic:**
- `/force_disconnect`:
  1. Kill OpenCode client process if running
  2. Reset state without waiting for response
  3. Notify user
- Sibling bot blocking protocol:
  1. On startup, bot publishes state with `bot_token_hash`
  2. When receiving bot_info, check if `bot_token_hash` matches own hash but `bot_id` differs
  3. If matching sibling is busy (status in BUSY_STATUSES), transition to `idle_blocked`
  4. If matching sibling becomes idle, transition back to `idle`
  5. `BOT_TOKEN_HASH` is auto-computed as SHA256 of `BOT_TOKEN` if not provided in .env
- Connection handshake timeout:
  1. 30s timeout on accept
  2. On timeout, notify user, return to previous state

**Tests:**
- Force disconnect kills OpenCode client process
- Force disconnect resets state
- Sibling busy → idle_blocked (matched by token_hash)
- Sibling idle → idle
- Handshake timeout handled
- Double-claim race: only first claimant succeeds (atomic try_claim)

## Phase 5: Voice & Polish

### Step 5.1: Voice Transcription

**File:** `src/bot/services/voice.py`

**Logic:**
1. On voice message: download file via `bot.download(file_id)` into `tempfile.NamedTemporaryFile(delete=True, suffix=".ogg")`
2. Send to MiniMax Speech Recognition API
3. Return transcribed text
4. Add text to accumulator
5. Temp file auto-deleted on close

**Tests:**
- Voice message downloaded into temp file
- API call made with correct params
- Transcription returned
- API error handled gracefully
- Temp file cleaned up after transcription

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
