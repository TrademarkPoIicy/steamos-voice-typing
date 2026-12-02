"""Built-in virtual keyboard for SteamOS: types text through /dev/uinput with no extra programs (no ydotool, no compiler, no sudo).
SteamOS already gives the 'deck' user read/write access to /dev/uinput (an ACL set for Steam Input), so this works out of the box.
Because the keys come from a (virtual) keyboard device, they work in KDE Plasma (Wayland and X11) and in Game Mode (gamescope).
Characters are mapped for the US keyboard layout (SteamOS default)."""
import fcntl, os, struct, time

EV_SYN, EV_KEY, SYN_REPORT = 0, 1, 0
UI_SET_EVBIT, UI_SET_KEYBIT, UI_DEV_CREATE, UI_DEV_DESTROY = 0x40045564, 0x40045565, 0x5501, 0x5502
NAME = b'steamos-voice-typing virtual keyboard'
KEY_BACKSPACE, KEY_ENTER, KEY_LEFTCTRL, KEY_LEFTSHIFT, KEY_LEFTALT, KEY_INSERT, KEY_LEFTMETA, KEY_V = 14, 28, 29, 42, 56, 110, 125, 47

_ROWS = {'1234567890-=': 2, 'qwertyuiop[]': 16, "asdfghjkl;'`": 30, '\\zxcvbnm,./': 43}
_SHIFTED = {'1234567890-=': '!@#$%^&*()_+', 'qwertyuiop[]': 'QWERTYUIOP{}', "asdfghjkl;'`": 'ASDFGHJKL:"~', '\\zxcvbnm,./': '|ZXCVBNM<>?'}
KEYMAP = {' ': (57, False), '\n': (KEY_ENTER, False), '\t': (15, False)}
for row, start in _ROWS.items():
    for i, ch in enumerate(row): KEYMAP[ch] = (start + i, False)
    for i, ch in enumerate(_SHIFTED[row]): KEYMAP[ch] = (start + i, True)

# key names for shortcut strings like "Meta+H" (also used by the Game Mode hotkey listener)
KEYNAMES = {'ctrl': KEY_LEFTCTRL, 'control': KEY_LEFTCTRL, 'shift': KEY_LEFTSHIFT, 'alt': KEY_LEFTALT, 'meta': KEY_LEFTMETA, 'super': KEY_LEFTMETA,
            'space': 57, 'enter': KEY_ENTER, 'return': KEY_ENTER, 'tab': 15, 'esc': 1, 'escape': 1, 'backspace': KEY_BACKSPACE,
            'insert': KEY_INSERT, 'home': 102, 'end': 107, 'pause': 119, 'scrolllock': 70, 'menu': 139, 'print': 99}
for c in 'abcdefghijklmnopqrstuvwxyz0123456789': KEYNAMES[c] = KEYMAP[c][0]
for n in range(1, 13): KEYNAMES['f%d' % n] = (59 + n - 1) if n <= 10 else (87 + n - 11)
for n in range(13, 25): KEYNAMES['f%d' % n] = 183 + n - 13

def parse_combo(s):
    """'Meta+H' -> [125, 35]. Raises ValueError on an unknown key name."""
    out = []
    for part in s.replace(' ', '').split('+'):
        k = KEYNAMES.get(part.lower())
        if k is None: raise ValueError('unknown key %r in %r' % (part, s))
        out.append(k)
    mods = set(out[:-1])
    if KEY_LEFTCTRL in mods and KEY_LEFTALT in mods and out and (59 <= out[-1] <= 68 or out[-1] in (87, 88, KEY_BACKSPACE)):
        raise ValueError('%s switches the Linux console (VT) or kills the session; choose another combo' % s)
    return out

def available(): return os.access('/dev/uinput', os.W_OK)

class Keyboard:
    def __init__(self, key_delay_ms=6, name=NAME):
        self.delay = max(0, key_delay_ms) / 1000.0
        self.fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        # only ordinary keyboard keys: no power/sleep/suspend keys, so logind never treats this device as a power button
        for k in list(range(1, 89)) + [KEY_INSERT, 102, 107, 119, 99, 139, 97, 100, 125, 126] + list(range(183, 195)): fcntl.ioctl(self.fd, UI_SET_KEYBIT, k)
        # legacy struct uinput_user_dev: name[80], input_id (bustype=BUS_VIRTUAL 0x06, vendor, product, version), ff_effects_max, 4 x 64 abs ints
        os.write(self.fd, struct.pack('80sHHHHi', name, 0x06, 0x1209, 0x5654, 1, 0) + b'\0' * (4 * 64 * 4))
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        time.sleep(1.0)          # give the compositor (KWin / gamescope) time to pick up the new keyboard before the first key

    def _ev(self, typ, code, val):
        t = time.time()
        os.write(self.fd, struct.pack('llHHi', int(t), int((t % 1) * 1e6), typ, code, val))

    def key(self, code, down):
        self._ev(EV_KEY, code, 1 if down else 0); self._ev(EV_SYN, SYN_REPORT, 0)

    def tap(self, code, shift=False):
        if shift: self.key(KEY_LEFTSHIFT, True)
        self.key(code, True); time.sleep(self.delay / 2); self.key(code, False)
        if shift: self.key(KEY_LEFTSHIFT, False)
        time.sleep(self.delay)

    def combo(self, codes):
        for c in codes: self.key(c, True); time.sleep(0.01)
        for c in reversed(codes): self.key(c, False); time.sleep(0.01)
        time.sleep(self.delay)

    def type(self, text):
        """Types the characters it can map; returns the characters it skipped (non-US-layout)."""
        skipped = ''
        for ch in text:
            m = KEYMAP.get(ch)
            if m is None: skipped += ch; continue
            self.tap(*m)
        return skipped

    def backspace(self, n):
        for _ in range(n): self.tap(KEY_BACKSPACE)

    def close(self):
        if self.fd is not None:
            try: fcntl.ioctl(self.fd, UI_DEV_DESTROY)
            except OSError: pass
            os.close(self.fd); self.fd = None

if __name__ == '__main__':       # manual test: python3 uinput_kbd.py "text to type" [delay_s]
    import sys
    time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 2)
    k = Keyboard(); print('skipped:', repr(k.type(sys.argv[1] if len(sys.argv) > 1 else 'hello from the deck'))); time.sleep(0.2); k.close()
