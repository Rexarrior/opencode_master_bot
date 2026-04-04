# Processed Idea: Decentralized Project Management Bot

## 1. Problem Statement

Developers and teams need a way to remotely manage coding tasks via Telegram, leveraging OpenCode's AI-powered coding capabilities. The system should support multiple bots working together in a decentralized manner, allowing one bot to delegate work to another that has access to a specific project.

## 2. Core Value Proposition

- **Remote project management**: Give coding tasks to AI via Telegram from anywhere
- **Voice support**: Speak your task instead of typing
- **Decentralized architecture**: Multiple bots can collaborate; one bot can control another
- **State persistence**: Bot state survives restarts via Telegram group chat as a state store
- **Session continuity**: Continue OpenCode sessions across interactions

## 3. Actors & Roles

| Actor | Description |
|-------|-------------|
| **User** | Human interacting with a bot via Telegram private chat or group chat |
| **Worker Bot** | Bot that has access to a project folder and can run OpenCode |
| **Gateway Bot** | Bot that the user directly talks to; can forward commands to a Worker Bot |
| **State Chat** | Telegram group chat that serves as the shared state store for all bots |

> Note: A single bot instance can act as both Gateway and Worker simultaneously.

### 3.1 Access Model

| Context | Access Rule |
|---------|-------------|
| Private chat | Bot responds only to whitelisted users |
| Group chat (bot added, chat in ALLOWED_CHATS) | Bot responds to ALL members of that group, regardless of whitelist |
| State chat | Users can send commands directly; bot responds to all members |
| Cross-context | Group chat access is scoped to that group only — users from other contexts still need whitelist entry |

> Note: Groups must be explicitly listed in `ALLOWED_CHATS`. The bot does NOT auto-respond in every group it is added to — only in pre-configured groups.

## 4. Key User Flows

### 4.1 Direct Project Control
```
User → Bot (Worker): /start
Bot: Shows commands
User → Bot: "fix the login bug" (text)
User → Bot: "check /var/log/app.log first" (text)
User → Bot: /do
Bot: Runs OpenCode, streams output (note: OpenCode requires a running serve process; bot starts serve on startup)
Bot: Returns final result (bot is in in_project_user_control)
User → Bot: /repeat (retry same task)
Bot: Runs same prompt again (uses --continue), streams output
User → Bot: /disconnect → Bot goes to connected (can accept new /do)
User → Bot: /disconnect again → Bot goes to idle
```

### 4.2 Remote Control via Gateway
```
User → Bot B (Gateway): /list_bots
Bot B: Lists available bots (including Bot A - Worker)
User → Bot B: /list_projects
Bot B: Shows available projects with bot names
User → Bot B: /connect A
Bot B ↔ Bot A: Handshake via State Chat
User → Bot B: "check the logs"
Bot B → Bot A: Forwards task via State Chat
Bot A: Runs OpenCode, streams results back through Bot B
Bot B → User: Shows streaming output + final result
User → Bot B: /disconnect
Bot B ↔ Bot A: Connection teardown
```

### 4.3 Voice Input
```
User → Bot: (voice message) "there's a timeout on form save, investigate"
Bot: Transcribes via MiniMax Speech Recognition
User → Bot: /do
Bot: Runs transcribed text through OpenCode
```

### 4.4 State Chat as Direct Control Channel
```
User → State Chat: /list_bots
All Bots: Respond with bot_info
User → State Chat: @BotA /do check logs
Bot A: Executes and streams results in state chat
```

### 4.5 Group Chat Access
```
Admin adds Bot to Group Chat X
User1 (not whitelisted) → Group Chat X: /start
Bot: Responds normally
User1 → Group Chat X: "fix the bug"
User1 → Group Chat X: /do
Bot: Executes task

User2 (same user) → Private Chat with Bot: /start
Bot: Ignores (user not in whitelist)
```

## 5. State Machine

### Bot States

| State | Description |
|-------|-------------|
| `idle` | Bot is free, no active connections |
| `idle_blocked` | Bot is idle but a sibling instance (same TG bot, different ID) is busy |
| `connected` | Bot is connected to its project (ready to receive tasks) |
| `in_project_user_control` | Bot is actively working on a task from direct user |
| `in_project_external_control` | Bot is actively working on a task from another bot |
| `controlling` | Bot is acting as a Gateway, connected to another Worker bot |

### State Transitions

```
idle → connected (user sends /connect to own project)
idle → controlling (user sends /connect <other_bot>)
idle → idle_blocked (sibling instance becomes busy)
idle_blocked → idle (sibling instance becomes idle)
idle_blocked → controlling (user sends /connect <other_bot>)
connected → in_project_user_control (user sends /do)
connected → idle (user sends /disconnect)
in_project_user_control → connected (OpenCode finishes or /disconnect)
connected → in_project_external_control (remote bot sends /do via control channel)
in_project_external_control → connected (remote task finishes or /disconnect or /force_disconnect)
controlling → idle (/disconnect or /force_disconnect)
any → idle (/clear_state)
connected → idle (SESSION_TIMEOUT)
controlling → idle (SESSION_TIMEOUT)
in_project_user_control → connected (SESSION_TIMEOUT — kill runner)
in_project_external_control → connected (SESSION_TIMEOUT — Gateway crashed)

## 6. Message Accumulation Model

- Bot accumulates all incoming messages (text, transcribed voice) into a **pending prompt buffer**
- Buffer is cleared after `/do` execution
- Last prompt is saved before execution (for `/repeat`)
- `/new` clears the buffer AND the last prompt, and starts a fresh OpenCode session (no --continue)
- `/repeat` re-sends the last prompt to OpenCode (uses `--continue` flag to persist session)
- Buffer is per-user (if multiple users interact simultaneously)

## 7. Commands Reference

| Command | Context | Description |
|---------|---------|-------------|
| `/start` | Any | Show available commands |
| `/do` | Private, Group, State Chat | Execute accumulated prompt in OpenCode |
| `/new` | Private, Group, State Chat | Clear buffer and start fresh OpenCode session |
| `/repeat` | Private, Group, State Chat | Retry the last prompt sent to OpenCode |
| `/disconnect` | Private, Group, State Chat | Exit project connection mode |
| `/list_bots` | Any | Show all bots in state chat (requires state chat) |
| `/list_projects` | Any | Show all connected bot instances with project info (requires state chat) |
| `/connect BOT` | Private, Group, State Chat | Connect to specified bot's project (requires state chat) |
| `/connect` | Private, Group, State Chat | Connect to own project (requires PROJECT_PATH) |
| `/force_disconnect` | Any | Break connection without waiting for response |
| `/clear_state` | Any | Reset state completely and publish clean state (emergency — always available to whitelisted users) |

## 8. Streaming & UX Considerations

- While OpenCode runs, bot shows "typing" indicator
- Output chunks are batched and sent every ~5 seconds to avoid spam
- On completion, any remaining unsent output is delivered
- No duplicate messages (track what has been sent)
- Streaming prefix: `<connected to {BOT_NAME}> {output}` for Gateway mode (output follows on same line with space separator)

## 9. Decentralized State Protocol

### State Chat as Broadcast Channel
- Telegram group chat serves as a communication channel between bots
- Telegram delivers messages as real-time updates to running bots — bots do not receive message history on startup. Explicit history retrieval (`getMessages`) is possible but impractical for state reconstruction.
- Each bot publishes its state on startup and periodically (60s rebroadcast)
- Bots discover each other via ping/bot_info exchange
- State messages use delimiters: `<--state--> ... </--state-->`

### Bot Discovery
- `/list_bots` triggers `<--ping--></--ping-->`; bots respond with `<--bot_info-->{json}</--bot_info-->`
- `/list_projects` triggers the same ping; project details extracted from bot_info
- Responses build the available bots/projects list
- Timeout-based: bots that don't respond within N seconds are considered offline

### Connection Handshake
1. Gateway sends `<--claim_connection-->{"target":"WORKER_ID","from":"GATEWAY_ID"}</--claim_connection>`
2. Worker responds `<--accept_connection-->{"from":"WORKER_ID"}</--accept_connection-->`
3. Control channel established
4. All subsequent user messages forwarded as `<--control-->text</--control-->`
5. Worker responses as `<--control_response-->response</--control_response-->`
6. Teardown: Gateway sends `/disconnect` control, Worker transitions to `connected` immediately and responds with `control_response(accept)`, Gateway sends `<--break_connection-->{"from":"GATEWAY_ID"}</--break_connection>`, Worker responds `<--break_connection_accept-->{"from":"WORKER_ID"}</--break_connection_accept>`

### Conflict Resolution
- If same TG bot runs with different IDs from different locations, only one can be "in project" at a time
- Sibling instances detect busy state (matching bot_token_hash, different bot_id) and transition to `idle_blocked`
- This prevents race conditions on the same project folder

## 10. Configuration (.env)

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | Yes | Telegram Bot API token |
| `BOT_ID` | Yes | Unique identifier for this bot instance |
| `BOT_TOKEN_HASH` | No | Hash of BOT_TOKEN for reliable sibling instance detection (auto-computed if absent) |
| `BOT_NAME` | No | Human-readable name (defaults to BOT_ID) |
| `PROJECT_DESCRIPTION` | No | Short description of the project |
| `PROJECT_PATH` | No | Path to project folder for OpenCode |
| `STATE_CHAT_ID` | No | Telegram chat ID (numeric) for state sync (priority over name) |
| `STATE_CHAT_NAME` | No | Telegram chat username for state sync (used if ID not set — note: if only name is set, bot can receive but NOT send messages) |
| `OPENCODE_PATH` | No | Path to OpenCode binary (defaults to `opencode`) |
| `MINIMAX_API_KEY` | No | API key for MiniMax speech recognition |
| `SESSION_TIMEOUT` | No | Seconds of inactivity before auto-disconnect (default 3600) |
| `ALLOWED_USERS` | No | Comma-separated list of Telegram user IDs allowed in private chats |
| `ALLOWED_CHATS` | No | Comma-separated list of chat IDs where bot responds to all members |

## 11. Edge Cases & Considerations

### 11.1 Bot Restarts
- On restart, bot publishes its state and sends ping to discover other bots
- Cannot replay chat history (Telegram Bot API limitation)
- State is reconstructed via broadcast: other bots respond with bot_info
- If state chat is unreachable, starts fresh (operates in standalone mode)

### 11.2 Network Partitions
- If Gateway loses connection to State Chat, control channel breaks
- `/force_disconnect` exists for cleanup when graceful teardown fails

### 11.3 Concurrent Users
- Each user has their own message buffer
- Only one user can control a bot at a time — busy bot rejects all other users
- State tracks who currently controls the bot (`controlled_by_user` or `controlled_by_bot` fields)
- Exception: `/clear_state` is an emergency command available to ALL whitelisted users at any time, regardless of who controls the bot

### 11.4 Long-Running OpenCode Tasks
- OpenCode may run for minutes; bot must maintain connection
- Telegram has message edit limits; streaming via separate messages

### 11.5 Voice Message Limits
- Telegram voice messages have duration limits
- MiniMax API has rate limits and costs

### 11.6 State Chat Message Limits
- Telegram group chat messages persist indefinitely
- No periodic compaction needed

### 11.7 Security & Access Control
- Private chats: whitelist-based access control
- Group chats: open access to all members (scoped to that group only)
- State chat: users can send commands directly to any bot
- Whitelist supports both user IDs and chat IDs/names
- Bot-to-bot control: any bot in state chat can attempt to connect to another (should there be bot-level ACL?)

## 12. Resolved Decisions

1. **Access Control**: Whitelist is per-bot in `.env`. Permission leak is accepted by design — user whitelisted on Bot A can control Bot B through Bot A via state chat.
2. **Busy Bot**: Rejects requests from non-controlling users.
3. **State Chat Message Limits**: Telegram does not impose hard history limits for group chats — messages persist as long as the chat exists. No compaction needed.
4. **Concurrent Users**: Only the user who "claimed" the bot can interact with it while busy. Others are rejected.
5. **OpenCode Crash**: Bot reports the error in chat and waits for next prompt. Non-interactive CLI means individual failures don't corrupt state. Added `/repeat` command to retry last prompt.
6. **OpenCode Session Persistence**: Uses standard OpenCode session mechanism (`.opencode/sessions`). We consume, don't modify.
7. **Billing**: MiniMax API costs are covered by the token configured in each bot's `.env`. TokenPlan is used.
8. **State Chat Creation**: Created manually by user. Bot can operate without it but will error on any command requiring state chat.

## 13. Non-Functional Requirements

- **Reliability**: Bot should recover state after restart
- **Responsiveness**: Streaming output within 5s of generation
- **Scalability**: Support 10+ bots in one state chat
- **Observability**: Clear logging of state transitions and control flow

## 14. Out of Scope (for now)

- Web interface
- Database persistence (state chat is the source of truth)
- Multi-project support per bot instance
- Task scheduling / cron
- File uploads/downloads via Telegram
