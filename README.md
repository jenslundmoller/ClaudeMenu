# ClaudeMenu

Linux system tray application that shows your Claude.ai usage statistics — inspired by [claude-bar](https://github.com/BOUSHABAMohammed/claude-bar) for macOS.

![System Tray](https://img.shields.io/badge/Linux-System_Tray-orange)
![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## What it does

- Shows your **5-hour usage percentage** directly in the system tray panel (e.g. `CC: 42%`)
- Dropdown menu with **5-hour** and **7-day** usage windows and time until reset
- **Desktop notifications** when usage reaches 80%
- Auto-refreshes every 5 minutes
- Uses **Claude Code's own OAuth token** — no browser cookies, no manual login
- **No third-party Python dependencies** (standard library only)

## Installation

### Prerequisites

- Linux with GNOME-based desktop (Ubuntu, Zorin, Pop!_OS, etc.)
- Python 3.10+
- Claude Code installed and logged in (`claude` — run `/login` if needed)

### Quick install

```bash
git clone https://github.com/jenslundmoller/ClaudeMenu.git
cd ClaudeMenu

# Install system dependency (if not already installed)
sudo apt install gir1.2-ayatanaappindicator3-0.1

# Run installer (sets up venv, dependencies, and autostart)
./install.sh
```

### Start manually

```bash
.venv/bin/python3 claude_tray.py
```

The app will also start automatically on next login.

## How it authenticates

The tray reads the OAuth access token that Claude Code already stores in
`~/.claude/.credentials.json`, and calls the same endpoint the CLI itself uses:

```
GET https://api.anthropic.com/api/oauth/usage
Authorization: Bearer <access token>
```

So if `claude` is logged in, the tray works. There is nothing else to configure.

**It never refreshes the token.** The refresh token rotates on use, so renewing it here
would invalidate the copy Claude Code holds and force the CLI to log in again. When the
access token expires, the tray simply reports that and picks up the new one on a later poll,
once Claude Code has renewed it on its own.

### Why not read the browser's session cookie?

Earlier versions extracted the `sessionKey` cookie for `claude.ai` from Brave/Chrome/
Chromium/Firefox and replayed it. **Don't do this.** The request carries the session cookie
without the other things a real browser sends (`anthropic-device-id`, `sessionKeyLC`,
`cf_clearance`) and over a non-browser TLS fingerprint. Anthropic tightened session binding
around 2026-08-28, and such a request now reads as a stolen session — the server responds by
revoking **every session on the account**, logging you out of all browsers *and* Claude Code,
repeatedly. The OAuth token above is the supported way to do this.

## Troubleshooting

**Tray shows `CC: ?` and the menu says "kør /login i Claude Code"**

The tray found no usable token. Check that Claude Code is logged in and the token is current:

```bash
python3 -c "
import json, time, os
p = os.path.expanduser('~/.claude/.credentials.json')
try:
    o = json.load(open(p)).get('claudeAiOauth') or {}
except Exception as e:
    raise SystemExit(f'cannot read {p}: {e}')
exp = o.get('expiresAt', 0) / 1000
print('token present:', bool(o.get('accessToken')))
print('expires:', time.strftime('%F %T', time.localtime(exp)),
      '(EXPIRED)' if exp <= time.time() else '(valid)')
"
```

If it is expired or missing, run `claude` and then `/login`. The tray recovers on its next
poll — no restart needed.

**The tray still behaves the same after editing `claude_tray.py`**

It does not reload on its own. Restart it:

```bash
pkill -f claude_tray.py; .venv/bin/python3 claude_tray.py &
```

## Development

To exercise the token lookup and the live API call without starting GTK or the tray icon,
import the module with `gi` stubbed out:

```bash
.venv/bin/python3 - <<'EOF'
import importlib.util, sys, types, json

gi = types.ModuleType("gi"); gi.require_version = lambda *a, **k: None
repo = types.ModuleType("gi.repository")
class _Stub:
    def __getattr__(self, n): return _Stub()
    def __call__(self, *a, **k): return _Stub()
for n in ("Gtk", "Notify", "GLib", "AyatanaAppIndicator3", "AppIndicator3"):
    setattr(repo, n, _Stub())
gi.repository = repo
sys.modules["gi"], sys.modules["gi.repository"] = gi, repo

spec = importlib.util.spec_from_file_location("ct", "claude_tray.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

T = mod.ClaudeUsageTray
print("token found:", bool(T._get_token()))
print(json.dumps(T._fetch_usage(object.__new__(T)), indent=2))
EOF
```

`_get_token` is a `staticmethod`, so it is callable straight off the class;
`_fetch_usage` is an instance method that touches no instance state, so
`object.__new__(T)` is enough to call it without running `__init__` (which would build
the indicator and menu).

## Uninstall

```bash
rm ~/.config/autostart/claude-usage-tray.desktop
```
