#!/usr/bin/env bash
# Removes steamos-voice-typing from your home folder. Keeps nothing unless you pass --keep-config.
APP=steamos-voice-typing
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/$APP"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/$APP"
systemctl --user disable --now "$APP.service" 2>/dev/null
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/$APP.service"; systemctl --user daemon-reload 2>/dev/null
pkill -f "$DATA/bin/indicator.py" 2>/dev/null; pkill -f "$DATA/bin/dictated.py" 2>/dev/null
kwriteconfig6 --file kglobalshortcutsrc --group services --group "$APP.desktop" --key _launch --delete 2>/dev/null
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/applications/$APP.desktop" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/$APP-settings.desktop" \
      "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/$APP-tray.desktop" "$HOME/.local/bin/voice-typing" "$HOME/.local/bin/voice-typing-models"
kbuildsycoca6 >/dev/null 2>&1
qdbus6 org.kde.kglobalaccel /component/steamos_voice_typing_desktop org.kde.kglobalaccel.Component.cleanUp >/dev/null 2>&1
[ "${1:-}" = --keep-config ] || rm -rf "$CONF" "${XDG_STATE_HOME:-$HOME/.local/state}/$APP"
rm -rf "$DATA"
echo "steamos-voice-typing removed."
