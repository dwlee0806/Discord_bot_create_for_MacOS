#!/bin/bash
# Discord Bot Controller — One-command setup for macOS
# Usage: bash setup.sh
set -e

BOLD="\033[1m"; GREEN="\033[32m"; YELLOW="\033[33m"; RED="\033[31m"; RESET="\033[0m"
info()  { echo -e "${GREEN}[✓]${RESET} $1"; }
warn()  { echo -e "${YELLOW}[!]${RESET} $1"; }
error() { echo -e "${RED}[✗]${RESET} $1"; exit 1; }

echo -e "\n${BOLD}Discord Bot Controller — Setup${RESET}\n"

# ── 1. Requirements check ──────────────────────────────────────────────────────
command -v python3 >/dev/null 2>&1 || error "Python 3 not found. Install from python.org"
command -v claude  >/dev/null 2>&1 || error "Claude Code CLI not found. Install from claude.ai/code"

PYTHON3=$(command -v python3)
CLAUDE=$(command -v claude)
HOME_DIR="$HOME"
BASE_DIR="$HOME/.discord-bot-controller"
PLIST_LABEL="com.discord-bot-controller.agent"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_LABEL}.plist"

info "Python3: $PYTHON3"
info "Claude:  $CLAUDE"

# ── 2. Install Python dependencies ────────────────────────────────────────────
echo ""
warn "Installing Python dependencies..."
pip3 install --quiet discord.py customtkinter
info "Dependencies installed"

# ── 3. Create directories ──────────────────────────────────────────────────────
mkdir -p "$BASE_DIR/scripts" "$BASE_DIR/logs" "$BASE_DIR/uploads"

# ── 4. Copy scripts ────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts"
cp "$SCRIPT_DIR/discord-bridge.py" "$BASE_DIR/scripts/"
cp "$SCRIPT_DIR/bot-ui.py"         "$BASE_DIR/scripts/"
info "Scripts installed to $BASE_DIR/scripts/"

# ── 5. Set up .env ────────────────────────────────────────────────────────────
ENV_FILE="$BASE_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
    echo ""
    warn "Discord Bot Token required."
    warn "Get it from: discord.com/developers → Your App → Bot → Token"
    echo -n "  Enter your bot token: "
    read -rs BOT_TOKEN
    echo ""

    echo ""
    warn "Your Discord User ID required (for authorization)."
    warn "Find it: Discord Settings → Advanced → Developer Mode ON"
    warn "  → Right-click your username → Copy User ID"
    echo -n "  Enter your Discord user ID: "
    read -r USER_ID
    echo ""

    printf 'DISCORD_BOT_TOKEN=%s\nALLOWED_USER_IDS=%s\n' "$BOT_TOKEN" "$USER_ID" > "$ENV_FILE"
    chmod 600 "$ENV_FILE"
    info ".env created (permissions: owner-only)"
else
    warn ".env already exists, skipping token setup"
    # [H5 FIX] Ensure secure permissions on existing .env
    chmod 600 "$ENV_FILE"
fi

# ── 6. Register launchd ───────────────────────────────────────────────────────
sed \
  -e "s|PYTHON3_PATH|$PYTHON3|g" \
  -e "s|HOME_DIR|$HOME_DIR|g" \
  "$(dirname "${BASH_SOURCE[0]}")/launchd/com.discord-bot-controller.agent.plist.template" \
  > "$PLIST_PATH"

launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load   "$PLIST_PATH"
info "launchd registered — bot will auto-start on login"

# ── 7. Create Desktop app ─────────────────────────────────────────────────────
APP_PATH="$HOME/Desktop/Discord Bot Controller.app"
mkdir -p "$APP_PATH/Contents/MacOS"

cat > "$APP_PATH/Contents/MacOS/launcher" <<EOF
#!/bin/bash
exec "$PYTHON3" "$BASE_DIR/scripts/bot-ui.py"
EOF
chmod +x "$APP_PATH/Contents/MacOS/launcher"

cat > "$APP_PATH/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>Discord Bot Controller</string>
    <key>CFBundleIdentifier</key><string>com.discord-bot-controller.ui</string>
    <key>CFBundleVersion</key><string>1.0</string>
    <key>CFBundleExecutable</key><string>launcher</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF

info "Discord Bot Controller.app created on Desktop"

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}Setup complete!${RESET}"
echo ""
echo "  1. Enable Message Content Intent in Discord Developer Portal"
echo "     → discord.com/developers → Your App → Bot → Privileged Gateway Intents"
echo "  2. Open 'Discord Bot Controller' on your Desktop to manage the bot"
echo "  3. @mention the bot in Discord to send Claude Code commands"
echo ""
open "$APP_PATH" 2>/dev/null || true
