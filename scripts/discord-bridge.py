#!/usr/bin/env python3
"""
Discord Gateway Bridge
Connects a Discord bot to Claude Code running on your Mac.

Usage:
    python3 discord-bridge.py

Requirements:
    pip3 install discord.py
    Set DISCORD_BOT_TOKEN in .env
    Set ALLOWED_USER_IDS in .env (comma-separated Discord user IDs)
"""

import discord
import asyncio
import os
import re
import sys
import logging
import shutil
import time
from pathlib import Path
from datetime import datetime

# ── Config ─────────────────────────────────────────────────────────────────────

BASE_DIR        = Path.home() / ".discord-bot-controller"
ENV_FILE        = BASE_DIR / ".env"
LOG_FILE        = BASE_DIR / "logs" / "discord-bridge.log"
UPLOAD_DIR      = BASE_DIR / "uploads"
CLAUDE_BIN      = shutil.which("claude") or "/opt/homebrew/bin/claude"
DEFAULT_CWD     = str(Path.home())
MAX_LENGTH      = 1900
COMMAND_TIMEOUT = 300  # seconds
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10MB per file
MAX_UPLOAD_DIR  = 100 * 1024 * 1024  # 100MB total
USER_COOLDOWN   = 30  # seconds between commands per user

NEW_SESSION_KEYWORDS = ["new session", "reset"]
SAFE_FILENAME_RE = re.compile(r'[^\w\-. ]')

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

# [C1 FIX] Authorized users — empty = reject all, must be configured
_allowed_raw = env.get("ALLOWED_USER_IDS", os.environ.get("ALLOWED_USER_IDS", ""))
ALLOWED_USER_IDS: set[int] = set()
if _allowed_raw:
    for uid in _allowed_raw.split(","):
        uid = uid.strip()
        if uid.isdigit():
            ALLOWED_USER_IDS.add(int(uid))

if not ALLOWED_USER_IDS:
    print("WARNING: ALLOWED_USER_IDS not set. No users will be authorized.")
    print(f"  Add ALLOWED_USER_IDS=your_discord_id to {ENV_FILE}")
    print("  Find your ID: Discord Settings → Advanced → Developer Mode ON → Right-click your name → Copy ID")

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
user_last_command: dict[int, float] = {}  # [H1 FIX] per-user cooldown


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


def is_authorized(user_id: int) -> bool:
    """[C1 FIX] Check if user is in the allowlist."""
    return user_id in ALLOWED_USER_IDS


def sanitize_filename(name: str) -> str:
    """[C2 FIX] Remove path traversal and unsafe characters."""
    name = Path(name).name              # strip directory components
    name = SAFE_FILENAME_RE.sub('_', name)  # replace unsafe chars
    name = name[:200]                   # limit length
    return name or "unnamed_file"


def get_upload_dir_size() -> int:
    """[M1 FIX] Get total size of uploads directory."""
    if not UPLOAD_DIR.exists():
        return 0
    return sum(f.stat().st_size for f in UPLOAD_DIR.rglob("*") if f.is_file())


def cleanup_old_uploads(max_age_hours: int = 24):
    """[M5 FIX] Remove uploads older than max_age_hours."""
    if not UPLOAD_DIR.exists():
        return
    cutoff = time.time() - (max_age_hours * 3600)
    for f in UPLOAD_DIR.iterdir():
        if f.is_file() and f.stat().st_mtime < cutoff:
            f.unlink(missing_ok=True)


async def run_claude(prompt: str, continue_session: bool = False, cwd: str = DEFAULT_CWD) -> str:
    if not Path(CLAUDE_BIN).exists():
        # [M4 FIX] Don't expose internal paths in Discord
        log.error(f"Claude CLI not found at {CLAUDE_BIN}")
        return "Error: Claude Code CLI is not installed on the host machine."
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
            return "Task timed out (5 min limit) and was cancelled."

        output = stdout.decode("utf-8", errors="replace").strip()
        if not output and stderr:
            # [M4 FIX] Log full error internally, send generic message to Discord
            err = stderr.decode("utf-8", errors="replace").strip()
            log.error(f"Claude stderr: {err[:500]}")
            return "An error occurred while processing your request. Check host logs for details."
        return output or "(no response)"

    except Exception as e:
        log.error(f"run_claude exception: {type(e).__name__}: {e}")
        return "An unexpected error occurred. Check host logs for details."


@client.event
async def on_ready():
    log.info(f"Bot connected: {client.user} (ID: {client.user.id})")
    log.info(f"Guilds: {[g.name for g in client.guilds]}")
    log.info(f"Authorized users: {ALLOWED_USER_IDS or '(none — all commands will be rejected)'}")
    await client.change_presence(
        activity=discord.Activity(type=discord.ActivityType.listening, name="Claude Code")
    )
    # Clean up old uploads on startup
    cleanup_old_uploads()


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

    # ── [C1 FIX] Authorization check ──
    if not is_authorized(message.author.id):
        await message.reply("⛔ You are not authorized to use this bot. Ask the bot owner to add your Discord user ID to the config.")
        log.warning(f"Unauthorized access attempt: {message.author} (ID: {message.author.id})")
        return

    content = content.replace(f"<@{client.user.id}>", "").strip()

    # ── [C2 + M1 + M2 FIX] Safe file downloads ──
    if has_attachment:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        cleanup_old_uploads()

        if get_upload_dir_size() > MAX_UPLOAD_DIR:
            await message.reply("Upload storage is full. Please try again later.")
            return

        saved = []
        for att in message.attachments:
            if att.size > MAX_UPLOAD_SIZE:
                await message.reply(f"File `{att.filename}` exceeds 10MB limit. Skipped.")
                continue
            safe_name = sanitize_filename(att.filename)
            dest = UPLOAD_DIR / safe_name
            # Avoid overwriting: append timestamp if exists
            if dest.exists():
                stem, suffix = dest.stem, dest.suffix
                dest = UPLOAD_DIR / f"{stem}_{int(time.time())}{suffix}"
            await att.save(dest)
            saved.append(str(dest))
            log.info(f"Downloaded: {safe_name} ({att.size} bytes)")

        if saved:
            file_list = "\n".join(f"- {p}" for p in saved)
            content = (content or "Analyze this file.") + f"\n\n[Attached files saved to]\n{file_list}\nPlease read and process them."

    if not content:
        await message.reply("How can I help you?")
        return

    # Built-in commands (no cooldown needed)
    if content.lower() in ("ping",):
        await message.reply("Pong! Bridge is running.")
        return

    if content.lower() in ("status",):
        ch_id = message.channel.id
        has_session = channel_sessions.get(ch_id, False)
        locked = "busy" if command_lock.locked() else "idle"
        session_info = "active" if has_session else "none"
        await message.reply(f"**Status**: {locked}\n**Session**: {session_info}")
        return

    if is_new_session(content):
        channel_sessions[message.channel.id] = False
        await message.reply("Session reset. Next message starts a fresh conversation.")
        return

    # ── [H1 FIX] Per-user cooldown ──
    now = time.time()
    last = user_last_command.get(message.author.id, 0)
    if now - last < USER_COOLDOWN:
        remaining = int(USER_COOLDOWN - (now - last))
        await message.reply(f"Please wait {remaining}s before sending another command.")
        return

    # Concurrent lock
    if command_lock.locked():
        await message.reply("Still working on the previous task. Please wait!")
        return

    async with command_lock:
        user_last_command[message.author.id] = time.time()

        ch_id = message.channel.id
        has_session = channel_sessions.get(ch_id, False)
        mode = "continue" if has_session else "new"
        # [H4 FIX] Log only metadata, not message content
        log.info(f"[{mode}] user={message.author.id} len={len(content)}")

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
