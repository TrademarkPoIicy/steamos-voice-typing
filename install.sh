#!/usr/bin/env bash
# steamos-voice-typing installer for the Steam Deck. Everything goes into your home folder: no sudo, no pacman,
# nothing on the read-only system partition, so SteamOS updates do not remove it. Safe to re-run (upgrades in place).
#   ./install.sh [--model ID] [--no-service] [--no-shortcut] [--shortcut Meta+H] [--no-models]
set -euo pipefail
APP=steamos-voice-typing
SRC="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/$APP"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/$APP"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
BIN="$HOME/.local/bin"
MODEL=moonshine-base; SERVICE=1; SHORTCUT='Meta+H'; MODELS=1
while [ $# -gt 0 ]; do case "$1" in
  --model) MODEL="$2"; shift;; --no-service) SERVICE=0;; --no-shortcut) SHORTCUT='';; --shortcut) SHORTCUT="$2"; shift;;
  --no-models) MODELS=0;; -h|--help) sed -n 2,5p "$0"; exit 0;; *) echo "unknown option $1" >&2; exit 2;; esac; shift; done
say() { printf '==> %s\n' "$*"; }
[ "$(id -u)" != 0 ] || { echo "Run this as your normal user (deck), not root." >&2; exit 1; }
command -v pw-record >/dev/null || { echo "pw-record (PipeWire) is missing." >&2; exit 1; }

say "Program files -> $DATA"
mkdir -p "$DATA" "$CONF" "$BIN" "$APPS" "$UNITS" "$AUTOSTART" "$DATA/models"
for d in bin data sounds; do rm -rf "$DATA/$d"; cp -a "$SRC/src/$d" "$DATA/$d"; done
cp -a "$SRC/uninstall.sh" "$SRC/VERSION" "$SRC/LICENSE" "$SRC/THIRD_PARTY_LICENSES.md" "$DATA/"
chmod +x "$DATA"/bin/* "$DATA/uninstall.sh"
[ -f "$CONF/config.json" ] || cp "$DATA/data/config.default.json" "$CONF/config.json"
ln -sfn "$DATA/bin/voice-typing" "$BIN/voice-typing"; ln -sfn "$DATA/bin/voice-typing-models" "$BIN/voice-typing-models"

say "Python environment -> $DATA/venv (pip, inside your home folder)"
[ -x "$DATA/venv/bin/python" ] || python3 -m venv "$DATA/venv"
"$DATA/venv/bin/python" -m pip install -q --upgrade pip
"$DATA/venv/bin/python" -m pip install -q -r "$DATA/data/requirements.txt"

if [ "$MODELS" = 1 ]; then say "Speech model: $MODEL"; "$DATA/bin/voice-typing-models" install "$MODEL"; fi

say "Launchers"
cat > "$APPS/$APP.desktop" <<EOT
[Desktop Entry]
Type=Application
Name=Voice Typing
GenericName=Dictation
Comment=Start or pause offline voice typing into the focused window
Exec=$DATA/bin/voice-typing toggle
Icon=audio-input-microphone
Categories=Utility;Accessibility;
Keywords=dictation;speech;voice;typing;
StartupNotify=false
X-KDE-Shortcuts=${SHORTCUT}
Actions=close;settings;
[Desktop Action close]
Name=Close dictation
Exec=$DATA/bin/voice-typing close
[Desktop Action settings]
Name=Settings
Exec=$DATA/venv/bin/python $DATA/bin/settings.py
EOT
cat > "$APPS/$APP-settings.desktop" <<EOT
[Desktop Entry]
Type=Application
Name=Voice Typing Settings
Exec=/usr/bin/python3 $DATA/bin/settings.py
Icon=preferences-desktop-accessibility
Categories=Settings;Utility;
EOT
sed -i "s#^Exec=$DATA/venv/bin/python $DATA/bin/settings.py#Exec=/usr/bin/python3 $DATA/bin/settings.py#" "$APPS/$APP.desktop"
cat > "$AUTOSTART/$APP-tray.desktop" <<EOT
[Desktop Entry]
Type=Application
Name=Voice Typing tray icon
Exec=/usr/bin/python3 $DATA/bin/indicator.py
Icon=audio-input-microphone
X-KDE-autostart-phase=2
NoDisplay=true
EOT

if [ -n "$SHORTCUT" ]; then
  say "KDE global shortcut: $SHORTCUT (System Settings > Shortcuts > Voice Typing to change it)"
  kwriteconfig6 --file kglobalshortcutsrc --group services --group "$APP.desktop" --key _launch "$SHORTCUT"
  kbuildsycoca6 >/dev/null 2>&1 || true
  # tell the running kglobalaccel (inside KWin) about it right away; it also picks it up at the next login
  qdbus6 org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel.blockGlobalShortcuts false >/dev/null 2>&1 || true
fi

if [ "$SERVICE" = 1 ]; then
  say "Background service (systemd --user, runs in Desktop Mode and Game Mode)"
  cat > "$UNITS/$APP.service" <<EOT
[Unit]
Description=Voice typing daemon (offline dictation)
After=pipewire.service wireplumber.service
[Service]
ExecStart=$DATA/bin/voice-typingd
Restart=on-failure
RestartSec=3
Nice=5
[Install]
WantedBy=default.target
EOT
  systemctl --user daemon-reload
  systemctl --user enable "$APP.service" >/dev/null 2>&1
  systemctl --user restart "$APP.service"
fi
pgrep -f "$DATA/bin/indicator.py" >/dev/null || (setsid /usr/bin/python3 "$DATA/bin/indicator.py" >/dev/null 2>&1 < /dev/null &)
say "Done. Press $SHORTCUT (Desktop Mode) or the Game Mode hotkey, or open 'Voice Typing' from the app menu. Undo: $DATA/uninstall.sh"
