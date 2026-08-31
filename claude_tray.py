#!/usr/bin/env python3
"""Claude Code Usage Monitor - Linux System Tray Application.

Shows Claude.ai usage statistics in the system tray with
desktop notifications when usage approaches limits.
"""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Notify", "0.7")

# Support both AppIndicator3 and AyatanaAppIndicator3 (Zorin/Ubuntu)
try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator3
except (ValueError, ImportError):
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3

from gi.repository import Gtk, Notify, GLib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Usage is read with Claude Code's own OAuth token, against the same endpoint the
# CLI itself uses. An earlier version replayed the browser's claude.ai session
# cookie instead; to the server that looks like a stolen session, and it responds
# by revoking every session on the account.
CREDENTIALS_PATH = os.path.expanduser("~/.claude/.credentials.json")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
OAUTH_BETA = "oauth-2025-04-20"
USER_AGENT = "claude-usage-tray/1.0 (+https://github.com/jenslundmoller/ClaudeMenu)"

REFRESH_INTERVAL = 300  # seconds (5 minutes)
NOTIFY_THRESHOLD = 80  # percent


class ClaudeUsageTray:
    def __init__(self):
        icon_path = os.path.join(SCRIPT_DIR, "claude-icon.svg")
        self.indicator = AppIndicator3.Indicator.new(
            "claude-usage",
            icon_path,
            AppIndicator3.IndicatorCategory.APPLICATION_STATUS,
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_label("CC: …", "CC: 100%")

        Notify.init("Claude Usage")

        self.notified_this_period = False
        self._build_menu()
        self._start_refresh_thread()

    def _build_menu(self):
        menu = Gtk.Menu()

        self.five_hour_item = Gtk.MenuItem(label="5-timers vindue: …")
        menu.append(self.five_hour_item)

        self.seven_day_item = Gtk.MenuItem(label="7-dages vindue: …")
        menu.append(self.seven_day_item)

        menu.append(Gtk.SeparatorMenuItem())

        self.notify_item = Gtk.MenuItem(
            label=f"Notifikation ved: {NOTIFY_THRESHOLD}%"
        )
        menu.append(self.notify_item)

        menu.append(Gtk.SeparatorMenuItem())

        refresh_item = Gtk.MenuItem(label="Opdater nu")
        refresh_item.connect("activate", self._on_refresh)
        menu.append(refresh_item)

        quit_item = Gtk.MenuItem(label="Afslut")
        quit_item.connect("activate", self._on_quit)
        menu.append(quit_item)

        menu.show_all()
        self.indicator.set_menu(menu)

    # ── Credentials ────────────────────────────────────────────────

    @staticmethod
    def _get_token():
        """Read Claude Code's OAuth access token from its credentials file.

        Deliberately read-only. The refresh token rotates on use, so renewing it
        here would invalidate the copy Claude Code holds and force it to log in
        again. An expired token is reported as missing instead, and picked up on
        a later poll once the CLI has renewed it.
        """
        try:
            with open(CREDENTIALS_PATH) as f:
                oauth = json.load(f).get("claudeAiOauth") or {}
        except (OSError, ValueError):
            return None

        token = oauth.get("accessToken")
        expires_at = oauth.get("expiresAt")  # epoch milliseconds
        if not token:
            return None
        if expires_at and expires_at / 1000 <= time.time():
            return None
        return token

    # ── API calls ──────────────────────────────────────────────────

    def _fetch_usage(self):
        token = self._get_token()
        if not token:
            return None

        req = urllib.request.Request(
            USAGE_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "anthropic-beta": OAUTH_BETA,
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.load(resp)

    # ── Display helpers ────────────────────────────────────────────

    @staticmethod
    def _format_reset_time(iso_str):
        if not iso_str:
            return "?"
        reset_dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        diff = reset_dt - now
        total_secs = int(diff.total_seconds())
        if total_secs <= 0:
            return "nu"
        hours, remainder = divmod(total_secs, 3600)
        minutes = remainder // 60
        if hours > 24:
            return reset_dt.strftime("%-d. %b")
        if hours > 0:
            return f"{hours}t {minutes}m"
        return f"{minutes}m"

    def _update_display(self):
        try:
            data = self._fetch_usage()
        except Exception:
            data = None

        if not data:
            GLib.idle_add(self.indicator.set_label, "CC: ?", "CC: 100%")
            GLib.idle_add(
                self.five_hour_item.set_label,
                "5-timers vindue: kør /login i Claude Code",
            )
            GLib.idle_add(
                self.seven_day_item.set_label,
                "7-dages vindue: --",
            )
            return

        five = data.get("five_hour", {})
        seven = data.get("seven_day", {})

        five_pct = five.get("utilization", 0)
        five_reset = self._format_reset_time(five.get("resets_at"))
        seven_pct = seven.get("utilization", 0)
        seven_reset = self._format_reset_time(seven.get("resets_at"))

        tray_label = f"CC: {five_pct:.0f}%"
        five_text = f"5-timers vindue:  {five_pct:.0f}%  (resets in {five_reset})"
        seven_text = f"7-dages vindue:  {seven_pct:.0f}%  (resets {seven_reset})"

        GLib.idle_add(self.indicator.set_label, tray_label, "CC: 100%")
        GLib.idle_add(self.five_hour_item.set_label, five_text)
        GLib.idle_add(self.seven_day_item.set_label, seven_text)

        # Notification when threshold is reached
        if five_pct >= NOTIFY_THRESHOLD and not self.notified_this_period:
            self.notified_this_period = True
            GLib.idle_add(self._send_notification, five_pct)
        elif five_pct < NOTIFY_THRESHOLD:
            self.notified_this_period = False

    def _send_notification(self, pct):
        n = Notify.Notification.new(
            "Claude Code Forbrug",
            f"5-timers forbrug er på {pct:.0f}%",
            "dialog-warning",
        )
        n.show()

    # ── Threading ──────────────────────────────────────────────────

    def _start_refresh_thread(self):
        def loop():
            while True:
                self._update_display()
                time.sleep(REFRESH_INTERVAL)

        t = threading.Thread(target=loop, daemon=True)
        t.start()

    # ── Menu callbacks ─────────────────────────────────────────────

    def _on_refresh(self, _widget):
        threading.Thread(target=self._update_display, daemon=True).start()

    def _on_quit(self, _widget):
        Notify.uninit()
        Gtk.main_quit()


def main():
    app = ClaudeUsageTray()
    try:
        Gtk.main()
    except KeyboardInterrupt:
        Notify.uninit()


if __name__ == "__main__":
    main()
