#!/usr/bin/python3
"""Settings window (GTK 4, ships with SteamOS). Replaces the cog panel of the GNOME Shell extension.
Every change is sent to the daemon with `voice-typing --apply {...}` and saved in ~/.config/steamos-voice-typing/config.json."""
import json, os, subprocess, sys, threading
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib

N = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = N + '/bin/voice-typing'; MODELS = N + '/bin/voice-typing-models'
CFGFILE = (os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')) + '/steamos-voice-typing/config.json'
CATALOG = json.load(open(N + '/data/models.json'))

def cfg():
    d = json.load(open(N + '/data/config.default.json'))
    try: d.update(json.load(open(CFGFILE)))
    except Exception: pass
    return d

def apply(**kw):
    r = subprocess.run([CLI, '--apply', json.dumps(kw)], capture_output=True, text=True, timeout=30)
    try: return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: return {'error': r.stdout + r.stderr}

def model_states():
    r = subprocess.run([MODELS, 'status', '--json'], capture_output=True, text=True, timeout=30)
    try: return {m['id']: m for m in json.loads(r.stdout)['models']}
    except Exception: return {}

def mics():
    out = [('', 'System default')]
    try:
        for d in json.loads(subprocess.run(['pactl', '--format=json', 'list', 'sources'], capture_output=True, text=True, timeout=3).stdout):
            if d.get('monitor_source') or '.monitor' in d['name']: continue
            out.append((d['name'], d.get('description') or d['name']))
    except Exception: pass
    return out

class Win(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Voice Typing settings'); self.set_default_size(560, 720)
        self.c = cfg(); self.status = Gtk.Label(xalign=0, wrap=True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=16, margin_bottom=16, margin_start=16, margin_end=16)
        sc = Gtk.ScrolledWindow(vexpand=True); sc.set_child(box); self.set_child(sc)
        def head(t): box.append(Gtk.Label(label='<b>%s</b>' % t, use_markup=True, xalign=0, margin_top=8))
        def row(label, widget, hint=''):
            h = Gtk.Box(spacing=10); l = Gtk.Label(label=label, xalign=0, hexpand=True, wrap=True)
            if hint: l.set_tooltip_text(hint); widget.set_tooltip_text(hint)
            h.append(l); h.append(widget); box.append(h)
        def combo(key, items, hint=''):
            dd = Gtk.DropDown.new_from_strings([t for _, t in items]); vals = [v for v, _ in items]
            cur = self.c.get(key); dd.set_selected(vals.index(cur) if cur in vals else 0)
            dd.connect('notify::selected', lambda d, _p: self.save(**{key: vals[d.get_selected()]})); return dd
        def switch(key, hint=''):
            s = Gtk.Switch(active=bool(self.c.get(key, True)), valign=Gtk.Align.CENTER)
            s.connect('notify::active', lambda w, _p: self.save(**{key: w.get_active()})); return s

        head('Speech model (runs on the Deck, offline)')
        self.models_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); box.append(self.models_box); self.fill_models()

        head('Typing')
        row('Typing method', combo('typing_method', [('auto', 'Automatic'), ('uinput', 'Built-in virtual keyboard'), ('xdotool', 'xdotool (X11 apps only)'),
            ('clipboard', 'Clipboard + Ctrl+V (Desktop Mode)'), ('ydotool', 'ydotool (if installed)')]),
            'Automatic uses the built-in virtual keyboard, which works in Desktop Mode and Game Mode without sudo.')
        row('Add a space after each phrase', switch('trailing_space'))
        row('Punctuation', combo('punctuation', [('model', 'From the model'), ('none', 'Remove')]))
        row('Capitalization', combo('capitalization', [('model', 'From the model'), ('sentence', 'Capitalize sentences'), ('lower', 'Lowercase')]))
        row('Spoken punctuation ("comma", "period")', switch('spoken_punctuation'))
        row('Type while you talk', combo('streaming', [('auto', 'Automatic'), (True, 'Always'), (False, 'At the end of each phrase')]),
            'Automatic types partial results only when the processor keeps up.')

        head('Microphone and sounds')
        row('Microphone', combo('mic', mics()))
        row('Noise suppression', switch('noise_suppression'))
        row('Pause after silence', combo('auto_pause_seconds', [(10, '10 s'), (30, '30 s'), (60, '1 min'), (120, '2 min'), (0, 'Never')]))
        row('Start and stop chimes', switch('sounds'))
        row('On-screen message in Desktop Mode', switch('osd'))

        head('Shortcuts')
        box.append(Gtk.Label(xalign=0, wrap=True, label='Desktop Mode: Meta+H (change it in System Settings > Shortcuts > Voice Typing). '
                             'Game Mode: the combo below. In a game\'s controller settings, bind a button (for example a back grip) to these keys.'))
        e = Gtk.Entry(text=self.c.get('gamemode_hotkey', 'Meta+H'), placeholder_text='Meta+H'); b = Gtk.Button(label='Save')
        b.connect('clicked', lambda *_: self.save(gamemode_hotkey=e.get_text().strip()))
        h = Gtk.Box(spacing=6); h.append(e); h.append(b); row('Game Mode hotkey', h, 'Examples: Meta+H, Ctrl+Alt+H, F9')
        row('Listen for it', combo('hotkey_listener', [('auto', 'Only in Game Mode'), ('always', 'Always'), ('off', 'Off')]),
            '"Only in Game Mode" avoids double toggles with the KDE shortcut in Desktop Mode.')
        box.append(self.status)

    def save(self, **kw):
        r = apply(**kw); self.status.set_text(r.get('error') or 'Saved.')

    def fill_models(self):
        while (ch := self.models_box.get_first_child()): self.models_box.remove(ch)
        st = model_states(); cur = cfg().get('model')
        for e in CATALOG:
            m = st.get(e['id'], {}); state = m.get('state', 'missing'); size = m.get('size', 0)
            h = Gtk.Box(spacing=8)
            l = Gtk.Label(xalign=0, hexpand=True, wrap=True, use_markup=True,
                          label='<b>%s</b>%s\n<small>%s · %s · %.0f MB</small>' % (GLib.markup_escape_text(e['name']), '  (in use)' if e['id'] == cur else '',
                                GLib.markup_escape_text(e['label']), e.get('speed', ''), size / 1048576))
            h.append(l)
            if state == 'installed':
                if e['id'] != cur:
                    b = Gtk.Button(label='Use'); b.connect('clicked', lambda _b, i=e['id']: (self.save(model=i), GLib.timeout_add(1500, self.refill))); h.append(b)
            elif state in ('downloading', 'verifying', 'installing'):
                h.append(Gtk.Label(label='Downloading…')); GLib.timeout_add(2000, self.refill)
            else:
                b = Gtk.Button(label='Download'); b.connect('clicked', lambda _b, i=e['id']: self.download(i)); h.append(b)
            self.models_box.append(h)

    def refill(self): self.fill_models(); return False
    def download(self, mid):
        self.status.set_text('Downloading %s…' % mid)
        def job():
            r = subprocess.run([MODELS, 'install', mid], capture_output=True, text=True)
            GLib.idle_add(lambda: (self.status.set_text('Downloaded %s.' % mid if r.returncode == 0 else 'Download failed: ' + r.stderr[-300:]), self.fill_models()))
        threading.Thread(target=job, daemon=True).start(); GLib.timeout_add(500, self.refill)

app = Gtk.Application(application_id='io.github.steamos_voice_typing.Settings')
app.connect('activate', lambda a: (a.get_active_window() or Win(a)).present())
app.run(None)
