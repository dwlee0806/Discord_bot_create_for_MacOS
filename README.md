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
git clone https://github.com/dwlee0806/discord-agent-gateway-for-ClaudeCode.git
cd discord-agent-gateway-for-ClaudeCode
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

## Security

**Authorization (required)**: Only users listed in `ALLOWED_USER_IDS` can interact with the bot. Without this, all commands are rejected. This prevents unauthorized users from accessing Claude Code on your Mac.

```env
# .env
ALLOWED_USER_IDS=123456789012345678,987654321098765432
```

**Other safeguards built-in:**
- `.env` file is `chmod 600` (owner-only readable)
- File uploads are sanitized (no path traversal), size-limited (10MB), and auto-cleaned after 24h
- Error messages to Discord are generic — full details stay in local logs only
- Per-user cooldown (30s) prevents command spam
- Logs record only metadata (user ID, message length), not message content

---

## Using a different AI agent

The bridge is not limited to Claude Code. Only **one function** in `scripts/discord-bridge.py` needs to be changed — `run_claude()`.

Find this block:

```python
async def run_claude(prompt: str, continue_session: bool = False, cwd: str = DEFAULT_CWD) -> str:
    cmd = [CLAUDE_BIN, "-p"]
    if continue_session:
        cmd.append("--continue")
    cmd.append(prompt)
    ...
```

Replace the `cmd` list with your agent's CLI. Examples:

### Aider

```python
cmd = ["aider", "--message", prompt, "--yes", "--no-pretty"]
# Note: --continue is not applicable, remove continue_session logic
```

### Gemini CLI

```python
cmd = ["gemini", "-p", prompt]
```

### OpenAI API (direct)

```python
import openai
# Replace run_claude entirely:
async def run_claude(prompt: str, **kwargs) -> str:
    client = openai.AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content
```

### Anthropic API (direct, no Claude Code CLI needed)

```python
import anthropic
async def run_claude(prompt: str, **kwargs) -> str:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}]
    )
    return message.content[0].text
```

Everything else — Discord connection, file uploads, session tracking, the Desktop UI, launchd auto-start — stays exactly the same.

---

Made & distributed by [dwlee08](https://github.com/dwlee0806)
