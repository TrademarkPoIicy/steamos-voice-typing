#!/usr/bin/python3
"""Tray icon for KDE Plasma (StatusNotifierItem over D-Bus, no extra libraries). Replaces the GNOME Shell bar of gnome-voice-typing.
  left click   start / pause dictation        middle click   close dictation        right click   settings window
The icon and tooltip follow the daemon state (it writes $XDG_RUNTIME_DIR/steamos-voice-typing-overlay/state.json while this runs)."""
import json, os, subprocess, sys
from gi.repository import Gio, GLib

N = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RT = os.environ.get('XDG_RUNTIME_DIR') or '/tmp/steamos-voice-typing-%d' % os.getuid()
OVDIR = RT + '/steamos-voice-typing-overlay'
CLI = N + '/bin/voice-typing'
ICONS = {'listening': ('mic-on', 'Listening'), 'starting': ('mic-ready', 'Starting'), 'paused': ('mic-off', 'Paused'),
         'error': ('dialog-warning', 'Problem'), 'hidden': ('mic-ready', 'Ready (not listening)'), 'stopped': ('mic-ready', 'Ready')}
XML = '''<node><interface name="org.kde.StatusNotifierItem">
 <property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/>
 <property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
 <property name="IconName" type="s" access="read"/><property name="ItemIsMenu" type="b" access="read"/>
 <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
 <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
 <signal name="NewIcon"/><signal name="NewToolTip"/><signal name="NewStatus"><arg type="s"/></signal>
</interface></node>'''

class Item:
    def __init__(self):
        self.state = 'stopped'; self.text = ''; self.model = ''
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.path = '/StatusNotifierItem'
        self.bus.register_object(self.path, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.on_call, self.on_get, None)
        self.name = 'org.kde.StatusNotifierItem-%d-1' % os.getpid()
        Gio.bus_own_name_on_connection(self.bus, self.name, Gio.BusNameOwnerFlags.NONE, self.register, None)
        os.makedirs(OVDIR, exist_ok=True); open(OVDIR + '/ready', 'w').close()
        GLib.timeout_add(250, self.poll)

    def register(self, *a):
        try: self.bus.call_sync('org.kde.StatusNotifierWatcher', '/StatusNotifierWatcher', 'org.kde.StatusNotifierWatcher',
                                'RegisterStatusNotifierItem', GLib.Variant('(s)', (self.name,)), None, 0, 3000, None)
        except GLib.Error as e: print('tray watcher not available:', e.message, file=sys.stderr)

    def on_get(self, conn, sender, path, iface, prop):
        icon, label = ICONS.get(self.state, ICONS['stopped'])
        tip = label + (' · ' + self.text if self.text and self.text != label else '') + ('\n' + self.model if self.model else '')
        return {'Category': GLib.Variant('s', 'ApplicationStatus'), 'Id': GLib.Variant('s', 'steamos-voice-typing'),
                'Title': GLib.Variant('s', 'Voice Typing'), 'Status': GLib.Variant('s', 'NeedsAttention' if self.state == 'listening' else 'Active'),
                'IconName': GLib.Variant('s', icon), 'ItemIsMenu': GLib.Variant('b', False),
                'ToolTip': GLib.Variant('(sa(iiay)ss)', (icon, [], 'Voice Typing', tip + '\nClick: start/pause · Middle-click: close · Right-click: settings'))}.get(prop)

    def on_call(self, conn, sender, path, iface, method, params, inv):
        if method == 'Activate': self.run('toggle')
        elif method == 'SecondaryActivate': self.run('close')
        elif method == 'ContextMenu': subprocess.Popen([sys.executable, N + '/bin/settings.py'], start_new_session=True)
        inv.return_value(None)

    def run(self, cmd): subprocess.Popen([CLI, cmd], stdout=subprocess.DEVNULL, start_new_session=True)

    def poll(self):
        st, text, model = self.state, self.text, self.model
        try:
            d = json.load(open(OVDIR + '/state.json')); st = d.get('state', 'hidden'); text = d.get('text', ''); model = d.get('model', '')
            if not os.path.exists(RT + '/steamos-voice-typing.sock'): st = 'stopped'
        except Exception: st = 'stopped' if not os.path.exists(RT + '/steamos-voice-typing.sock') else 'hidden'
        if (st, text, model) != (self.state, self.text, self.model):
            self.state, self.text, self.model = st, text, model
            for sig, args in (('NewIcon', None), ('NewToolTip', None), ('NewStatus', GLib.Variant('(s)', ('NeedsAttention' if st == 'listening' else 'Active',)))):
                self.bus.emit_signal(None, self.path, 'org.kde.StatusNotifierItem', sig, args)
        return True

if __name__ == '__main__':
    Item(); GLib.MainLoop().run()
