# OpenCode Bot 🤖

Decentralized Telegram bot for managing coding projects via the [OpenCode](https://github.com/nicepkg/opencode) CLI.

## Features

- **Direct Project Control** — send text/voice messages, execute with OpenCode
- **Bot-to-Bot Control** — one bot can remotely control another's OpenCode session
- **Decentralized Sync** — state stored in a shared Telegram group chat
- **Message Accumulation** — build prompts from multiple messages before executing
- **Voice Transcription** — MiniMax API for voice-to-text
- **Streaming Output** — real-time OpenCode output with typing indicators

## Quick Start

### 1. Install dependencies

```bash
pip install -e ".[dev]"
```

### 2. Configure

Copy `.env.example` to `.env` and fill in:

```env
BOT_TOKEN=your:telegram_bot_token
BOT_ID=my-bot
BOT_NAME=My Bot
PROJECT_PATH=/path/to/your/project
ALLOWED_USERS=123456789
```

> `ALLOWED_USERS` — your Telegram **numeric user ID** (not username). Empty = allow everyone (dev mode).

### 3. Run

```bash
python -m src.bot
```

Or with [just](https://github.com/casey/just):

```bash
just run
```

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Show available commands |
| `/do` | Execute accumulated prompt in OpenCode |
| `/new` | Clear buffer and start fresh session |
| `/repeat` | Retry the last prompt |
| `/disconnect` | Exit project connection mode |
| `/connect [BOT]` | Connect to own or another bot's project |
| `/list_bots` | Show all bots in state chat |
| `/list_projects` | Show all projects |
| `/force_disconnect` | Break connection without waiting |
| `/clear_state` | Reset state completely (emergency) |

## Architecture

```
src/bot/
├── main.py              # Bot lifecycle, DI setup
├── config.py            # BotConfig (pydantic-settings)
├── core/
│   ├── state.py         # BotState, StateManager, transitions
│   ├── access.py        # @check_busy decorator
│   └── accumulator.py   # MessageAccumulator
├── handlers/
│   ├── commands.py      # /start, /connect, /disconnect
│   ├── discovery.py     # /list_bots, /list_projects
│   ├── messages.py      # Text + voice, /do, /new, /repeat
│   ├── admin.py         # /clear_state, /force_disconnect
│   ├── worker.py        # Worker mode control handler
│   └── gateway.py       # Gateway mode forwarding
├── services/
│   ├── opencode.py      # OpenCodeServer + OpenCodeRunner
│   ├── state_chat.py    # StateChatClient
│   ├── streaming.py     # StreamBatcher + TypingKeeper
│   └── voice.py         # VoiceTranscriber (MiniMax)
├── protocols/
│   ├── messages.py      # Protocol message templates
│   └── parser.py        # Protocol message parser
└── middleware/
    └── access.py        # AccessMiddleware
```

## Development

```bash
just test       # run tests
just lint       # run ruff
just format     # format code
just typecheck  # run mypy
just run        # start the bot
```

## License

MIT
