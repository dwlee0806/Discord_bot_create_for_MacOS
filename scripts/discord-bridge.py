#!/usr/bin/env python3
"""
Discord Gateway Bridge
Connects a Discord bot to Claude Code running on your Mac.

Usage:
    python3 discord-bridge.py

    # Keep alive in tmux:
    tmux new -s claude-bot "python3 discord-bridge.py"

Requirements:
    pip3 install discord.py
    Set DISCORD_BOT_TOKEN in .env
"""

import discord
import asyncio
import os
import sys
import logging
import shutil
from pathlib import Path
from datetime import datetime

# ── Config ─────────────────────────────────────────────────────────────────────

BASE_DIR      = Path.home() / ".discord-bot-controller"
ENV_FILE      = BASE_DIR / ".env"
LOG_FILE      = BASE_DIR / "logs" / "discord-bridge.log"
CLAUDE_BIN    = shutil.which("claude") or "/opt/homebrew/bin/claude"
DEFAULT_CWD   = str(Path.home())
MAX_LENGTH    = 1900
COMMAND_TIMEOUT = 300  # seconds

NEW_SESSION_KEYWORDS = ["new session", "reset", "새 세션", "새세션", "리셋"]

# ── Load .env ──────────────────────────────────────────────────────────────────

def load_env(path: Path) -> dict:
    env = {}
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env

env = load_env(ENV_FILE)
BOT_TOKEN = env.get("DISCORD_BOT_TOKEN", os.environ.get("DISCORD_BOT_TOKEN", ""))

if not BOT_TOKEN:
    print("ERROR: DISCORD_BOT_TOKEN not set.")
    print(f"  Add it to {ENV_FILE} or export it as an environment variable.")
    sys.exit(1)

# ── Logging ────────────────────────────────────────────────────────────────────

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("discord-bridge")

# ── Discord Bot ────────────────────────────────────────────────────────────────

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

command_lock = asyncio.Lock()
channel_sessions: dict[int, bool] = {}


def split_message(text: str, limit: int = MAX_LENGTH) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1 or split_at < limit // 2:
            split_at = limit
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


def is_new_session(content: str) -> bool:
    c = content.lower()
    return any(kw in c for kw in NEW_SESSION_KEYWORDS)


async def run_claude(prompt: str, continue_session: bool = False, cwd: str = DEFAULT_CWD) -> str:
    if not Path(CLAUDE_BIN).exists():
        return f"ERROR: Claude CLI not found at `{CLAUDE_BIN}`. Install Claude Code first."
    try:
        cmd = [CLAUDE_BIN, "-p"]
        if continue_session:
            cmd.append("--continue")
        cmd.append(prompt)

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=COMMAND_TIMEOUT)
        except asyncio.TimeoutError:
            process.kill()
            await process.communicate()
            return "TIMEOUT: Task exceeded 5 minutes and was cancelled."

        output = stdout.decode("utf-8", errors="replace").strip()
        if not output and stderr:
            err = stderr.decode("utf-8", errors="replace").strip()
            return f"Error:\n```\n{err[:1500]}\n```"
        return output or "(no response)"

    except Exception as e:
        return f"ERROR: {type(e).__name__}: {str(e)[:500]}"


@client.event
async def on_ready():
    log.info(f"Bot connected: {client.user} (ID: {client.user.id})")
    log.info(f"Guilds: {[g.name for g in client.guilds]}")
    await client.change_presence(
        activity=discord.Activity(type=discord.ActivityType.listening, name="Claude Code")
    )


@client.event
async def on_message(message: discord.Message):
    if message.author == client.user or message.author.bot:
        return

    # Trigger: mention or file attachment
    content = message.content.strip()
    has_mention = client.user in message.mentions
    has_attachment = len(message.attachments) > 0

    if not has_mention and not has_attachment:
        return

    content = content.replace(f"<@{client.user.id}>", "").strip()

    # Download attachments
    if has_attachment:
        upload_dir = BASE_DIR / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        saved = []
        for att in message.attachments:
            dest = upload_dir / att.filename
            await att.save(dest)
            saved.append(str(dest))
            log.info(f"Downloaded: {att.filename} ({att.size} bytes)")
        file_list = "\n".join(f"- {p}" for p in saved)
        content = (content or "Analyze this file.") + f"\n\n[Attached files saved to]\n{file_list}\nPlease read and process them."

    if not content:
        await message.reply("How can I help you?")
        return

    # Built-in commands
    if content.lower() in ("ping",):
        await message.reply("Pong! Bridge is running.")
        return

    if content.lower() in ("status",):
        ch_id = message.channel.id
        has_session = channel_sessions.get(ch_id, False)
        locked = "busy" if command_lock.locked() else "idle"
        session_info = "active (continuing conversation)" if has_session else "none (will start new)"
        await message.reply(f"**Status**: {locked}\n**Session**: {session_info}\n**CWD**: `{DEFAULT_CWD}`")
        return

    # New session reset
    if is_new_session(content):
        channel_sessions[message.channel.id] = False
        await message.reply("Session reset. Next message will start a fresh conversation.")
        return

    # Rate limit
    if command_lock.locked():
        await message.reply("Still working on the previous task. Please wait!")
        return

    async with command_lock:
        ch_id = message.channel.id
        has_session = channel_sessions.get(ch_id, False)
        mode = "continue" if has_session else "new"
        log.info(f"[{mode}] {message.author}: {content[:100]}")

        async with message.channel.typing():
            response = await run_claude(prompt=content, continue_session=has_session)

        channel_sessions[ch_id] = True

        chunks = split_message(response)
        for i, chunk in enumerate(chunks):
            if i == 0:
                await message.reply(chunk)
            else:
                await message.channel.send(chunk)

        log.info(f"[{mode}] Response sent ({len(response)} chars)")


if __name__ == "__main__":
    log.info("Starting Discord Bridge...")
    try:
        client.run(BOT_TOKEN, log_handler=None)
    except discord.LoginFailure:
        log.error("Login failed — check your DISCORD_BOT_TOKEN.")
        sys.exit(1)
    except KeyboardInterrupt:
        log.info("Shutting down.")
