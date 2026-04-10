# Discord Bot Controller for macOS

> Control Claude Code remotely via Discord — from your phone, tablet, or anywhere.

Your Mac becomes a Claude Code terminal accessible through Discord. Send a message, get results.

---

## How it works

```
Discord (phone / anywhere)
        ↓  @mention
  Discord Bot (your server)
        ↓  WebSocket
  Bridge script (Mac)
        ↓  claude -p "..."
  Claude Code (AI agent)
        ↓
  Response → Discord
```

## Features

- **Remote control** — Send commands to Claude Code via Discord @mention
- **File upload** — Upload files directly in Discord; Claude reads and processes them
- **Conversation continuity** — Context is preserved across messages until you say *"new session"*
- **Auto-start** — Bot launches automatically on Mac startup via launchd
- **Desktop toggle UI** — Start/stop the bot and toggle caffeinate (sleep prevention) from a native macOS app
- **Sleep prevention** — Keep the bot alive even with the MacBook lid closed

## Requirements

- macOS 12+
- [Claude Code CLI](https://claude.ai/code) installed
- Python 3.10+
- A Discord bot token ([create one here](https://discord.com/developers/applications))

## Setup (one command)

```bash
git clone https://github.com/dwlee0806/Discord_bot_create_for_MacOS.git
cd Discord_bot_create_for_MacOS
bash setup.sh
```

`setup.sh` will:
1. Install dependencies (`discord.py`, `customtkinter`)
2. Ask for your bot token and store it securely in `~/.discord-bot-controller/.env`
3. Register the bot as a launchd agent (auto-start on login)
4. Create **Discord Bot Controller.app** on your Desktop

## Discord setup

Before using, enable **Message Content Intent** in the Discord Developer Portal:

```
discord.com/developers → Your Application → Bot
→ Privileged Gateway Intents → Message Content Intent → ON
```

## Usage

| Action | How |
|--------|-----|
| Send a command | `@YourBot what files are in my project?` |
| Upload a file | Attach a file (no mention needed) |
| Continue conversation | Just keep sending messages |
| Start new conversation | Say `new session` or `reset` |
| Check bot status | `@YourBot status` |
| Check connectivity | `@YourBot ping` |

## Desktop Controller

Open **Discord Bot Controller.app** from your Desktop to:

- **Start / Stop** the bot
- **Enable / Disable** Sleep Prevention (caffeinate) — keeps the bot alive when the lid is closed

## File structure

```
~/.discord-bot-controller/
├── .env                  # your bot token (never commit this)
├── scripts/
│   ├── discord-bridge.py # bot ↔ Claude Code bridge
│   └── bot-ui.py         # desktop controller UI
├── logs/
│   ├── discord-bridge.log
│   └── discord-bridge-error.log
└── uploads/              # files sent via Discord
```

## Security note

- Your bot token is stored locally in `~/.discord-bot-controller/.env`
- Never commit `.env` to version control
- Consider restricting the bot to specific channels or users for sensitive setups

---

Made & distributed by [dwlee08](https://github.com/dwlee0806) · sjeff.dulee@gmail.com
