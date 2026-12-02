# steamos-voice-typing

Offline voice typing for the Steam Deck. Press a shortcut, speak, and your words are typed into whatever has keyboard focus
(browsers, editors, Konsole, chat apps, game text boxes) as real key presses. Speech recognition runs on the Deck's processor.
No cloud, no account, no sudo.

This is a SteamOS port of [gnome-voice-typing](https://github.com/TrademarkPoIicy/gnome-voice-typing) by Jesse Fisher (MIT).
The daemon, the speech engines, the model manager, the voice commands and the text formatting come from it. The GNOME-only
parts were removed or replaced:

| gnome-voice-typing (Fedora/GNOME) | steamos-voice-typing (Steam Deck) |
| --- | --- |
| GNOME Shell extension (floating bar, cog panel, chimes) | KDE tray icon (`bin/indicator.py`), GTK 4 settings window (`bin/settings.py`), chimes and Plasma OSD from the daemon |
| GNOME custom keybinding `Super+H` | KDE global shortcut `Meta+H` (Desktop Mode) + built-in hotkey listener for Game Mode (`bin/hotkey.py`) |
| ydotool + a udev rule for /dev/uinput (sudo) | built-in virtual keyboard (`bin/uinput_kbd.py`). SteamOS already lets `deck` write /dev/uinput, so no sudo and no extra program |
| Vulkan GPU engine compiled on the machine | CPU only (sherpa-onnx Parakeet / Moonshine, optional faster-whisper). SteamOS has no compiler |
| dnf / apt / pacman packages | everything in your home folder: `~/.local/share/steamos-voice-typing` (program, Python venv, models) |

## Install

```sh
git clone https://github.com/TrademarkPoIicy/steamos-voice-typing ~/Projects/steamos-voice-typing
cd ~/Projects/steamos-voice-typing && ./install.sh
```

Options: `--model moonshine-base` (lighter, 410 MB RAM instead of 1.1 GB), `--no-service` (daemon starts on first use instead of at login,
so it does not sit in memory during games), `--shortcut Meta+Alt+H`, `--no-shortcut`.
SteamOS updates do not remove it (nothing is installed on the read-only system partition).

## Use

- **Desktop Mode:** `Meta+H` starts/pauses. Tray icon: click = start/pause, middle-click = close, right-click = settings.
  The app menu has **Voice Typing** and **Voice Typing Settings**.
- **Game Mode:** the background service listens for the Game Mode hotkey (default `Meta+H`, change it in Settings). In a game's controller
  layout, bind a button (for example L4) to the keyboard keys of that combo. Start/stop chimes tell you the state (there is no tray in Game Mode).
- Voice commands: "stop listening", "close dictation", "delete that", "new line", "new paragraph".
- CLI: `voice-typing toggle|start|pause|close|status`, `voice-typing-models list|install ID|remove ID`.

## Settings (`~/.config/steamos-voice-typing/config.json`, or the settings window)

`model`, `typing_method` (`auto` / `uinput` / `xdotool` / `clipboard` / `ydotool`), `gamemode_hotkey`, `hotkey_listener`
(`auto` = only when Plasma is not running, `always`, `off`), `sounds`, `osd`, `streaming`, `auto_pause_seconds`, `mic`,
plus the formatting and vocabulary options of gnome-voice-typing.

## Measured on a Steam Deck LCD (4-core Zen 2, SteamOS, Plasma 6.7 Wayland)

- Parakeet-TDT 0.6B int8: ~0.35-0.45 s per 2-3 s phrase, ~0.7 s per 6 s phrase; Moonshine base about the same on short phrases, no punctuation.
- Typing: ~0.1 s for a phrase. With "type while you talk" words appear while you are still speaking.
- Typed correctly into Konsole, a GTK 4 entry (Wayland and XWayland) and a Qt field.

## Limitations

- US keyboard layout: accents and other non-US characters are pasted through the Plasma clipboard in Desktop Mode and typed as the
  closest ASCII letters in Game Mode.
- /dev/uinput access comes from SteamOS's seat rules (the active session). If a future SteamOS removes it, typing falls back to
  xdotool (XWayland apps only) or clipboard paste; ydotool or a udev rule would then need sudo.
- Game Mode was not tested live yet. The hotkey listener and the virtual keyboard are the same pieces that work in Desktop Mode.
- Don't use Ctrl+Alt+F1..F12 as a hotkey: those switch the Linux console. The settings refuse them.

## Uninstall

`~/.local/share/steamos-voice-typing/uninstall.sh` (add `--keep-config` to keep your settings).

## License

MIT, copyright (c) 2026 Jesse Fisher. Speech models keep their own licenses (Parakeet CC-BY-4.0, Moonshine and Whisper MIT); see
THIRD_PARTY_LICENSES.md and `voice-typing-models licenses`.
