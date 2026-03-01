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
- Extracts session cookie from **Brave**, Chrome, or Firefox — no manual login needed

## Installation

### Prerequisites

- Linux with GNOME-based desktop (Ubuntu, Zorin, Pop!_OS, etc.)
- Python 3.10+
- A browser with an active claude.ai session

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

## Uninstall

```bash
rm ~/.config/autostart/claude-usage-tray.desktop
```
