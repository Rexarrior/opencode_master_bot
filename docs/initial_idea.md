# Initial Idea: Decentralized Project Management Bot via OpenCode

## Core Concept
A decentralized bot for project management using OpenCode. The bot operates in two main modes:

1. **Project Management via OpenCode**: Runs OpenCode in non-interactive mode in a project folder (configured via .env).
2. **Decentralized Synchronization**: Bot state lives in a separate Telegram group chat (state chat).

## Key Features

### Project Management Mode
- Receives user tasks as text messages, multiple messages, voice messages, or combinations
- Reads/transcribes messages and accumulates them into a single prompt
- On `/do` command: launches the accumulated prompt in OpenCode and streams results back to user
- Shows "typing" indicator while OpenCode is running
- Streams output chunks to user every ~5 seconds to avoid spam
- Sends remaining output on completion (no duplicates)
- `/disconnect`: exits project connection mode
- `/new`: starts a fresh OpenCode session

### Decentralized Synchronization
- State chat identified by name or ID in .env (ID takes priority)
- Each bot instance has a unique ID in .env
- On initialization: if state chat not found, starts with empty state; if found, reads messages until finding first message with its ID
- State changes are published to the state chat
- State message format: `<--state--> {JSON state, possibly split across messages} </--state-->`

### Bot-to-Bot Communication
- Multiple TG bots can run on the same state chat (different IDs)
- One bot can control others through the state chat
- Control protocol uses special message formats:
  - `<--ping--></--ping-->` / `<--bot_info-->{json}</--bot_info-->`
  - `<--claim_connection-->{"target":"A","from":"G"}</--claim_connection>` / `<--accept_connection-->{"from":"A"}</--accept_connection-->`
  - `<--control-->text</--control-->` / `<--control_response-->response</--control_response-->`
  - `<--break_connection-->{"from":"G"}</--break_connection>` / `<--break_connection_accept-->{"from":"A"}</--break_connection_accept>`

### Bot States
- ID, name, project description (from .env)
- State: connected, in project (user control), in project (external control), who controls, idle, idle but blocked
- State published on any change
- If same bot with different IDs runs from different locations, only one can work on a project at a time; others show "idle but blocked"

### Commands
- `/list_bots`: show all bots in state chat
- `/list_projects`: show all connected bot instances and their project info (each instance responds with its project details)
- `/connect BOT`: connect to specified bot's project
- `/force_disconnect`: break connection without waiting for response
- `/clear_state`: reset state completely and publish clean state (emergency command — always available to whitelisted users)
- `/repeat`: retry the last prompt sent to OpenCode

### State Chat as Direct Control Channel
Users can send bot commands directly in the state chat. The bot responds to commands there just like in private chat. This allows managing any bot in the system from the state chat itself.

### Whitelist & Group Chat Access
- Bot has a whitelist of allowed chats and users (configured in .env)
- In private chats: bot only responds to whitelisted users
- In group chats where the bot is added: bot responds to ALL users in that group, regardless of whitelist
- Group chat access is scoped to that group only — users from other chats still need to be whitelisted
- Whitelist supports both chat IDs/names and user IDs

### Example Flow
User interacts with Bot B, which connects to Bot A (which has OpenCode access to a project). Messages flow through B to A, A runs OpenCode and streams results back through B to user.
