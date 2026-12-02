"""Hotkey listener for Game Mode (gamescope has no KDE global shortcuts).
Watches the keyboards in /dev/input (SteamOS gives the 'deck' user read access, no sudo) for the configured combo, e.g. Meta+H.
Steam Input can send that combo from any Deck button (Controller settings > a button > Keyboard keys, add a second key for a chord).
'auto' mode stays quiet while Plasma is running, so the KDE shortcut and this listener never both toggle at once.
Keys are not grabbed: the game still sees them."""
import fcntl, os, re, select, struct, subprocess, threading, time
import uinput_kbd

EVSIZE = struct.calcsize('llHHi')
def _evname(fd):
    buf = bytearray(256)
    try: fcntl.ioctl(fd, 0x80000000 | (256 << 16) | (0x45 << 8) | 6, buf); return buf.split(b'\0')[0].decode('utf-8', 'replace')
    except OSError: return ''

def keyboards():
    """event device paths whose kernel handlers include 'kbd' (keyboards, Steam Input's virtual keyboard, power buttons...)"""
    out = []
    try: blocks = open('/proc/bus/input/devices').read().split('\n\n')
    except OSError: return out
    for b in blocks:
        h = re.search(r'^H: Handlers=(.*)$', b, re.M); n = re.search(r'^N: Name="(.*)"$', b, re.M)
        if not h or 'kbd' not in h.group(1).split(): continue
        if n and n.group(1) == uinput_kbd.NAME.decode(): continue      # never react to our own typing
        ev = re.search(r'\bevent(\d+)\b', h.group(1))
        if ev: out.append('/dev/input/event' + ev.group(1))
    return out

def plasma_running():
    return subprocess.run(['pgrep', '-x', 'plasmashell'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

class Listener(threading.Thread):
    def __init__(self, get_cfg, on_hotkey, log=print):
        super().__init__(daemon=True); self.get_cfg = get_cfg; self.on_hotkey = on_hotkey; self.log = log
        self.fds = {}; self.down = set(); self.fired = False; self._plasma = (0.0, False)

    def _rescan(self):
        want = set(keyboards())
        for p in list(self.fds):
            if p not in want: os.close(self.fds.pop(p))
        for p in want - set(self.fds):
            try: self.fds[p] = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
            except OSError: pass

    def _active(self):
        mode = self.get_cfg('hotkey_listener', 'auto')
        if mode == 'off': return False
        if mode == 'always': return True
        t, v = self._plasma
        if time.time() - t > 3: v = plasma_running(); self._plasma = (time.time(), v)
        return not v

    def run(self):
        last_scan = 0
        while True:
            try:
                if time.time() - last_scan > 5: self._rescan(); last_scan = time.time()
                if not self.fds: time.sleep(1); continue
                r, _, _ = select.select(list(self.fds.values()), [], [], 1.0)
                for fd in r:
                    try: data = os.read(fd, EVSIZE * 64)
                    except OSError: last_scan = 0; continue
                    for i in range(0, len(data) - EVSIZE + 1, EVSIZE):
                        _, _, typ, code, val = struct.unpack('llHHi', data[i:i + EVSIZE])
                        if typ != 1: continue
                        if val == 1: self.down.add(code)
                        elif val == 0: self.down.discard(code); self.fired = False if not self.down else self.fired
                        if val != 1: continue
                        try: combo = uinput_kbd.parse_combo(self.get_cfg('gamemode_hotkey', 'Meta+H'))
                        except ValueError: continue
                        mods = {uinput_kbd.KEY_LEFTCTRL: {29, 97}, uinput_kbd.KEY_LEFTSHIFT: {42, 54}, uinput_kbd.KEY_LEFTALT: {56, 100}, uinput_kbd.KEY_LEFTMETA: {125, 126}}
                        if code != combo[-1] or self.fired: continue
                        if all((self.down & mods[k]) if k in mods else (k in self.down) for k in combo[:-1]) and self._active():
                            self.fired = True; self.log('Game Mode hotkey pressed'); threading.Thread(target=self.on_hotkey, daemon=True).start()
            except Exception as e:
                self.log('hotkey listener error %r' % e); time.sleep(2); last_scan = 0
