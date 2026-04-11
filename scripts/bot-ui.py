#!/usr/bin/env python3
"""
Discord Bot Controller — Desktop UI
Glassmorphism-inspired dark theme with customtkinter

Requirements:
    pip3 install customtkinter
"""

import customtkinter as ctk
import subprocess
import os
import threading
import shutil
from pathlib import Path
from datetime import datetime

# ── Constants ──────────────────────────────────────────────────────────────────
PLIST_LABEL    = "com.discord-bot-controller.agent"
BASE_DIR       = Path.home() / ".discord-bot-controller"
PLIST_PATH     = Path.home() / "Library/LaunchAgents" / f"{PLIST_LABEL}.plist"
# [M6 FIX] PID file in user dir, not world-writable /tmp
CAFFEINATE_PID = str(BASE_DIR / "caffeinate.pid")
LOG_FILE       = BASE_DIR / "logs" / "discord-bridge.log"

C_BG       = "#0d1117"
C_CARD     = "#161b22"
C_BORDER   = "#30363d"
C_GREEN    = "#2ea043";  C_GREEN_HV  = "#3fb950"
C_RED      = "#da3633";  C_RED_HV    = "#f85149"
C_AMBER    = "#d29922";  C_AMBER_HV  = "#e3b341"
C_GRAY     = "#484f58";  C_GRAY_HV   = "#6e7681"
C_TEXT     = "#f0f6fc"
C_SUBTEXT  = "#8b949e"

# ── State helpers ──────────────────────────────────────────────────────────────

def is_bot_running() -> bool:
    r = subprocess.run(["launchctl", "list", PLIST_LABEL], capture_output=True)
    return r.returncode == 0

def is_caffeinate_running() -> bool:
    if not os.path.exists(CAFFEINATE_PID):
        return False
    try:
        pid = Path(CAFFEINATE_PID).read_text().strip()
        return subprocess.run(["kill", "-0", pid], capture_output=True).returncode == 0
    except Exception:
        return False

def toggle_bot():
    if is_bot_running():
        subprocess.run(["launchctl", "unload", str(PLIST_PATH)])
    else:
        subprocess.run(["launchctl", "load", str(PLIST_PATH)])
    app.after(700, app.refresh)

def toggle_caffeinate():
    if is_caffeinate_running():
        try:
            pid = Path(CAFFEINATE_PID).read_text().strip()
            subprocess.run(["kill", pid])
            os.remove(CAFFEINATE_PID)
        except Exception:
            pass
    else:
        proc = subprocess.Popen(
            ["caffeinate", "-dims"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True
        )
        Path(CAFFEINATE_PID).write_text(str(proc.pid))
    app.after(400, app.refresh)

def get_last_log() -> str:
    try:
        lines = LOG_FILE.read_text().splitlines()
        for line in reversed(lines):
            if "[INFO]" in line and "Bot connected" in line:
                return "Connected ✓"
            if "[INFO]" in line and "Command from" in line:
                ts = line.split("[INFO]")[0].strip()[-8:]
                return f"Last cmd: {ts}"
        return "Waiting for activity..."
    except Exception:
        return "Log unavailable"

# ── App ────────────────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Discord Bot Controller")
        self.geometry("340x500")
        self.resizable(False, False)
        self.configure(fg_color=C_BG)
        self._build_ui()
        self.after(100, self.refresh)

    def show_info(self):
        popup = ctk.CTkToplevel(self)
        popup.title("About")
        popup.geometry("340x410")
        popup.resizable(False, False)
        popup.configure(fg_color=C_BG)
        popup.grab_set()

        ctk.CTkLabel(popup, text="ⓘ  How it works",
                     font=ctk.CTkFont("SF Pro Display", 15, "bold"),
                     text_color=C_TEXT).pack(anchor="w", padx=24, pady=(24, 4))
        ctk.CTkFrame(popup, height=1, fg_color=C_BORDER).pack(fill="x", padx=20, pady=(0, 12))

        for title, body in [
            ("🤖  Bot Status",
             "Controls the bridge between your Discord bot and\n"
             "Claude Code running on this Mac. When the bot is\n"
             "running, you can @mention it in Discord to send\n"
             "commands to Claude from anywhere."),
            ("☕  Sleep Prevention (Caffeinate)",
             "When you close your MacBook lid, macOS enters\n"
             "sleep mode and the bot goes offline. Caffeinate\n"
             "prevents this, keeping the bot alive even with\n"
             "the lid closed. Turn ON before leaving, OFF when\n"
             "back home to save battery."),
            ("⚡  Auto Start",
             "The bot launches automatically every time your\n"
             "Mac starts up via launchd. Caffeinate does NOT\n"
             "auto-start — enable it manually here whenever\n"
             "you need remote access."),
        ]:
            card = ctk.CTkFrame(popup, fg_color=C_CARD, corner_radius=10,
                                border_width=1, border_color=C_BORDER)
            card.pack(fill="x", padx=20, pady=4)
            ctk.CTkLabel(card, text=title,
                         font=ctk.CTkFont("SF Pro Text", 12, "bold"),
                         text_color=C_TEXT).pack(anchor="w", padx=14, pady=(10, 2))
            ctk.CTkLabel(card, text=body,
                         font=ctk.CTkFont("SF Pro Text", 11),
                         text_color=C_SUBTEXT, justify="left", wraplength=270
                         ).pack(anchor="w", padx=14, pady=(0, 10))

        ctk.CTkButton(popup, text="Close",
                      font=ctk.CTkFont("SF Pro Text", 12),
                      height=34, corner_radius=8,
                      fg_color=C_GRAY, hover_color=C_GRAY_HV,
                      command=popup.destroy).pack(fill="x", padx=20, pady=(8, 20))

    def _card(self, label: str) -> ctk.CTkFrame:
        outer = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=12,
                             border_width=1, border_color=C_BORDER)
        outer.pack(fill="x", padx=20, pady=6)
        ctk.CTkLabel(outer, text=label,
                     font=ctk.CTkFont("SF Pro Text", 9, "bold"),
                     text_color=C_SUBTEXT).pack(anchor="w", padx=16, pady=(12, 2))
        return outer

    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(24, 0))

        title_row = ctk.CTkFrame(hdr, fg_color="transparent")
        title_row.pack(fill="x")
        ctk.CTkLabel(title_row, text="⬡  Discord Bot Controller",
                     font=ctk.CTkFont("SF Pro Display", 16, "bold"),
                     text_color=C_TEXT).pack(side="left")
        ctk.CTkButton(title_row, text="ⓘ",
                      font=ctk.CTkFont("SF Pro Text", 13),
                      width=28, height=28, corner_radius=14,
                      fg_color="transparent", hover_color=C_CARD,
                      text_color=C_SUBTEXT,
                      command=self.show_info).pack(side="right")

        ctk.CTkLabel(hdr, text="Powered by Claude Code  ·  macOS",
                     font=ctk.CTkFont("SF Pro Text", 11),
                     text_color=C_SUBTEXT).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(hdr, text="Made & distributed by dwlee08  ·  sjeff.dulee@gmail.com",
                     font=ctk.CTkFont("SF Pro Text", 9),
                     text_color="#4a5058").pack(anchor="w", pady=(1, 0))

        ctk.CTkFrame(self, height=1, fg_color=C_BORDER).pack(fill="x", padx=20, pady=16)

        # Bot card
        bot_card = self._card("BOT STATUS")
        bot_row = ctk.CTkFrame(bot_card, fg_color="transparent")
        bot_row.pack(fill="x", padx=16, pady=(4, 0))
        self.bot_dot    = ctk.CTkLabel(bot_row, text="⬤", font=ctk.CTkFont(size=13), text_color=C_GRAY)
        self.bot_dot.pack(side="left")
        self.bot_status = ctk.CTkLabel(bot_row, text="Checking...",
                                       font=ctk.CTkFont("SF Pro Text", 13), text_color=C_TEXT)
        self.bot_status.pack(side="left", padx=8)
        self.bot_btn    = ctk.CTkButton(bot_card, text="...",
                                        font=ctk.CTkFont("SF Pro Text", 12, "bold"),
                                        height=36, corner_radius=8,
                                        fg_color=C_GRAY, hover_color=C_GRAY_HV,
                                        command=lambda: threading.Thread(target=toggle_bot, daemon=True).start())
        self.bot_btn.pack(fill="x", padx=16, pady=(10, 16))

        # Caffeinate card
        caf_card = self._card("SLEEP PREVENTION")
        caf_row = ctk.CTkFrame(caf_card, fg_color="transparent")
        caf_row.pack(fill="x", padx=16, pady=(4, 0))
        self.caf_dot    = ctk.CTkLabel(caf_row, text="⬤", font=ctk.CTkFont(size=13), text_color=C_GRAY)
        self.caf_dot.pack(side="left")
        self.caf_status = ctk.CTkLabel(caf_row, text="Checking...",
                                       font=ctk.CTkFont("SF Pro Text", 13), text_color=C_TEXT)
        self.caf_status.pack(side="left", padx=8)
        ctk.CTkLabel(caf_card, text="Enable to keep bot alive when lid is closed",
                     font=ctk.CTkFont("SF Pro Text", 10),
                     text_color=C_SUBTEXT).pack(anchor="w", padx=16)
        self.caf_btn    = ctk.CTkButton(caf_card, text="...",
                                        font=ctk.CTkFont("SF Pro Text", 12, "bold"),
                                        height=36, corner_radius=8,
                                        fg_color=C_GRAY, hover_color=C_GRAY_HV,
                                        command=lambda: threading.Thread(target=toggle_caffeinate, daemon=True).start())
        self.caf_btn.pack(fill="x", padx=16, pady=(10, 16))

        ctk.CTkFrame(self, height=1, fg_color=C_BORDER).pack(fill="x", padx=20, pady=(8, 0))
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=24, pady=(8, 16))
        self.log_label  = ctk.CTkLabel(footer, text="", font=ctk.CTkFont("SF Mono", 10), text_color=C_SUBTEXT)
        self.log_label.pack(side="left")
        self.time_label = ctk.CTkLabel(footer, text="", font=ctk.CTkFont("SF Mono", 10), text_color=C_SUBTEXT)
        self.time_label.pack(side="right")

    def refresh(self):
        bot_on = is_bot_running()
        caf_on = is_caffeinate_running()

        if bot_on:
            self.bot_dot.configure(text_color=C_GREEN)
            self.bot_status.configure(text="Running", text_color=C_TEXT)
            self.bot_btn.configure(text="Stop Bot", fg_color=C_RED, hover_color=C_RED_HV)
        else:
            self.bot_dot.configure(text_color=C_GRAY)
            self.bot_status.configure(text="Stopped", text_color=C_SUBTEXT)
            self.bot_btn.configure(text="Start Bot", fg_color=C_GREEN, hover_color=C_GREEN_HV)

        if caf_on:
            self.caf_dot.configure(text_color=C_AMBER)
            self.caf_status.configure(text="Active — lid close safe", text_color=C_TEXT)
            self.caf_btn.configure(text="Disable", fg_color=C_GRAY, hover_color=C_GRAY_HV)
        else:
            self.caf_dot.configure(text_color=C_GRAY)
            self.caf_status.configure(text="Inactive", text_color=C_SUBTEXT)
            self.caf_btn.configure(text="Enable", fg_color=C_AMBER, hover_color=C_AMBER_HV)

        self.log_label.configure(text=get_last_log())
        self.time_label.configure(text=datetime.now().strftime("%H:%M:%S"))
        self.after(2000, self.refresh)


app = App()
app.mainloop()
