#!/bin/bash
# Install script for Claude Usage Tray on Zorin/Ubuntu/GNOME

set -e

echo "=== Claude Usage Tray - Installation ==="
echo

# System dependencies (AppIndicator3, GTK3, libnotify)
echo "Installing system dependencies..."
sudo apt-get update -qq
sudo apt-get install -y -qq \
    gir1.2-ayatanaappindicator3-0.1 \
    gir1.2-notify-0.7 \
    python3-gi \
    python3-gi-cairo \
    gir1.2-gtk-3.0 \
    python3-venv \
    || sudo apt-get install -y -qq \
    gir1.2-appindicator3-0.1 \
    gir1.2-notify-0.7 \
    python3-gi \
    python3-gi-cairo \
    gir1.2-gtk-3.0 \
    python3-venv

# Create venv
VENV_DIR="$(dirname "$(readlink -f "$0")")/.venv"
echo "Creating virtual environment at $VENV_DIR..."
python3 -m venv --system-site-packages "$VENV_DIR"
"$VENV_DIR/bin/pip" install --quiet -r "$(dirname "$(readlink -f "$0")")/requirements.txt"

# Make main script executable
chmod +x "$(dirname "$(readlink -f "$0")")/claude_tray.py"

# Install autostart desktop file
DESKTOP_DIR="$HOME/.config/autostart"
mkdir -p "$DESKTOP_DIR"
SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"

cat > "$DESKTOP_DIR/claude-usage-tray.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Claude Usage Tray
Comment=Shows Claude.ai usage in system tray
Exec=$VENV_DIR/bin/python3 $SCRIPT_DIR/claude_tray.py
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
StartupNotify=false
Terminal=false
EOF

echo
echo "=== Installation complete ==="
echo "  Start now:    $VENV_DIR/bin/python3 $SCRIPT_DIR/claude_tray.py"
echo "  Autostart:    Enabled (runs at login)"
echo "  Remove:       rm $DESKTOP_DIR/claude-usage-tray.desktop"
