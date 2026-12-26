# faux_bluez.py — un faux BlueZ (le service Bluetooth de Linux), sur un vrai bus D-Bus (un dbus-daemon privé), pour
# vérifier la branche Linux de bluetooth_transport.cpp (la famille Bluetooth, 0.54 ; la connexion GATT, 0.58) sans
# adaptateur Bluetooth.
#
# Il prend le nom org.bluez sur le bus, sert ce dont un programme a besoin (GetManagedObjects, SetDiscoveryFilter,
# StartDiscovery, StopDiscovery ; Properties.GetAll, Device1.Connect et Disconnect, GattCharacteristic1.ReadValue,
# WriteValue, StartNotify et StopNotify) d'après une scène (un fichier JSON : les adaptateurs, les appareils connus et
# leurs services GATT, les erreurs à rendre, et ce qui arrive après StartDiscovery : des appareils qui apparaissent,
# des RSSI et des données qui changent ; après StartNotify : les valeurs qu'envoie une caractéristique), et émet les
# signaux de BlueZ (InterfacesAdded, InterfacesRemoved, PropertiesChanged). Comme BlueZ, il signale la valeur lue par
# ReadValue comme un changement de « Value », juste avant sa réponse.
#
# Le protocole D-Bus est écrit ici à part, sans rien partager avec le C++ : le dbus-daemon vérifie tout message qu'il
# transmet, dans les deux sens. Le faux tient un journal (les appels, leurs arguments, le départ des clients) et y
# écrit ses FAUTES : une recherche jamais arrêtée par le programme qui l'a lancée, un StopDiscovery sans recherche ; des
# notifications jamais arrêtées, un appareil laissé connecté par le programme qui l'a connecté, un appareil connecté
# par un autre que le programme déconnecte.
#
#   python3 faux_bluez.py scene.json journal.txt      (DBUS_SYSTEM_BUS_ADDRESS=unix:path=…)
import json
import os
import select
import socket
import struct
import sys
import time

# --- le protocole -------------------------------------------------------------------------------------------------

ALIGN = {'y': 1, 'g': 1, 'v': 1, 'n': 2, 'q': 2, 'b': 4, 'i': 4, 'u': 4, 'h': 4, 's': 4, 'o': 4, 'a': 4,
         'x': 8, 't': 8, 'd': 8, '(': 8, '{': 8}
FIXED = {'y': 'B', 'n': 'h', 'q': 'H', 'b': 'I', 'i': 'i', 'u': 'I', 'h': 'I', 'x': 'q', 't': 'Q', 'd': 'd'}


def one_type(sig, i=0):
    """La fin du type complet qui commence en i."""
    c = sig[i]
    if c == 'a':
        return one_type(sig, i + 1)
    if c in '({':
        close = ')' if c == '(' else '}'
        i += 1
        while sig[i] != close:
            i = one_type(sig, i)
        return i + 1
    return i + 1


def types_of(sig):
    out, i = [], 0
    while i < len(sig):
        j = one_type(sig, i)
        out.append(sig[i:j])
        i = j
    return out


class Out:
    def __init__(self):
        self.b = bytearray()

    def pad(self, a):
        self.b += b'\0' * ((-len(self.b)) % a)

    def put(self, t, v):
        c = t[0]
        self.pad(ALIGN[c])
        if c in FIXED:
            if c == 'b':
                v = 1 if v else 0
            self.b += struct.pack('<' + FIXED[c], v)
        elif c in 'so':
            raw = v.encode('utf-8')
            self.b += struct.pack('<I', len(raw)) + raw + b'\0'
        elif c == 'g':
            raw = v.encode('ascii')
            self.b += bytes([len(raw)]) + raw + b'\0'
        elif c == 'v':
            vt, vv = v
            self.put('g', vt)
            self.put(vt, vv)
        elif c == 'a':
            at = len(self.b)
            self.b += b'\0\0\0\0'
            elem = t[1:]
            self.pad(ALIGN[elem[0]])
            start = len(self.b)
            if elem == 'y':
                self.b += bytes(v)
            elif elem[0] == '{':
                kt, vt = types_of(elem[1:-1])
                items = v.items() if isinstance(v, dict) else v
                for k, x in items:
                    self.pad(8)
                    self.put(kt, k)
                    self.put(vt, x)
            else:
                for x in v:
                    self.put(elem, x)
            struct.pack_into('<I', self.b, at, len(self.b) - start)
        elif c == '(':
            for ft, fv in zip(types_of(t[1:-1]), v):
                self.put(ft, fv)
        else:
            raise ValueError(t)


class In:
    def __init__(self, data, big):
        self.d, self.p, self.e = data, 0, '>' if big else '<'

    def align(self, a):
        self.p += (-self.p) % a

    def get(self, t):
        c = t[0]
        self.align(ALIGN[c])
        if c in FIXED:
            n = struct.calcsize(FIXED[c])
            v = struct.unpack_from(self.e + FIXED[c], self.d, self.p)[0]
            self.p += n
            return bool(v) if c == 'b' else v
        if c in 'so':
            n = struct.unpack_from(self.e + 'I', self.d, self.p)[0]
            self.p += 4
            v = self.d[self.p:self.p + n].decode('utf-8')
            self.p += n + 1
            return v
        if c == 'g':
            n = self.d[self.p]
            v = self.d[self.p + 1:self.p + 1 + n].decode('ascii')
            self.p += n + 2
            return v
        if c == 'v':
            vt = self.get('g')
            return (vt, self.get(vt))
        if c == 'a':
            n = struct.unpack_from(self.e + 'I', self.d, self.p)[0]
            self.p += 4
            elem = t[1:]
            self.align(ALIGN[elem[0]])
            end = self.p + n
            if elem == 'y':
                v = bytes(self.d[self.p:end])
                self.p = end
                return v
            out = []
            while self.p < end:
                if elem[0] == '{':
                    self.align(8)
                    kt, vt = types_of(elem[1:-1])
                    out.append((self.get(kt), self.get(vt)))
                else:
                    out.append(self.get(elem))
            return dict(out) if elem[0] == '{' else out
        if c == '(':
            return tuple(self.get(ft) for ft in types_of(t[1:-1]))
        raise ValueError(t)


def encode(kind, serial, body_sig='', body=(), **fields):
    out = Out()
    for t, v in zip(types_of(body_sig), body):
        out.put(t, v)
    codes = {'path': (1, 'o'), 'interface': (2, 's'), 'member': (3, 's'), 'error_name': (4, 's'), 'reply_serial': (5, 'u'),
             'destination': (6, 's'), 'sender': (7, 's')}
    hf = [(code, (t, fields[k])) for k, (code, t) in codes.items() if fields.get(k) is not None]
    if body_sig:
        hf.append((8, ('g', body_sig)))
    head = Out()
    head.b += b'l' + bytes([kind, 0, 1]) + struct.pack('<II', len(out.b), serial)
    head.put('a(yv)', hf)
    head.pad(8)
    return bytes(head.b + out.b)


def frame_length(buf):
    if len(buf) < 16:
        return 0
    e = '>' if buf[0:1] == b'B' else '<'
    body, fields = struct.unpack_from(e + 'I', buf, 4)[0], struct.unpack_from(e + 'I', buf, 12)[0]
    return ((16 + fields + 7) // 8) * 8 + body


def decode(buf):
    big = buf[0:1] == b'B'
    i = In(buf, big)
    i.p = 4
    _body_len = i.get('u')
    serial = i.get('u')
    names = {1: 'path', 2: 'interface', 3: 'member', 4: 'error_name', 5: 'reply_serial', 6: 'destination', 7: 'sender', 8: 'signature'}
    m = {'type': buf[1], 'serial': serial, 'signature': ''}
    for code, (_t, v) in i.get('a(yv)'):
        if code in names:
            m[names[code]] = v
    i.align(8)
    m['body'] = [i.get(t) for t in types_of(m['signature'])]
    return m


# --- les propriétés de BlueZ, et leurs types --------------------------------------------------------------------

TYPES = {
    'Address': 's', 'AddressType': 's', 'Name': 's', 'Alias': 's', 'Class': 'u', 'Appearance': 'q', 'Icon': 's', 'Paired': 'b',
    'Bonded': 'b', 'Trusted': 'b', 'Blocked': 'b', 'LegacyPairing': 'b', 'RSSI': 'n', 'Connected': 'b', 'UUIDs': 'as',
    'Modalias': 's', 'Adapter': 'o', 'ManufacturerData': 'a{qv}', 'ServiceData': 'a{sv}', 'TxPower': 'n', 'ServicesResolved': 'b',
    'AdvertisingFlags': 'ay', 'Powered': 'b', 'PowerState': 's', 'Discoverable': 'b', 'Pairable': 'b', 'DiscoverableTimeout': 'u',
    'PairableTimeout': 'u', 'Discovering': 'b', 'Roles': 'as',
    # GATT (0.58)
    'UUID': 's', 'Primary': 'b', 'Device': 'o', 'Service': 'o', 'Flags': 'as', 'Value': 'ay', 'Notifying': 'b', 'Handle': 'q',
}

BASE = '-0000-1000-8000-00805f9b34fb'


def full_uuid(u):
    u = u.lower()
    return ('0000' + u + BASE) if len(u) == 4 else (u + BASE) if len(u) == 8 else u


def typed(props):
    """{nom: valeur JSON} → {nom: (signature, valeur)} ; ay en hexadécimal, a{qv} et a{sv} en dictionnaires d'hexadécimal."""
    out = {}
    for k, v in props.items():
        t = TYPES[k]
        if t == 'ay':
            v = bytes.fromhex(v)
        elif t == 'a{qv}':
            v = [(int(c, 0), ('ay', bytes.fromhex(h))) for c, h in v.items()]
        elif t == 'a{sv}':
            v = [(u, ('ay', bytes.fromhex(h))) for u, h in v.items()]
        out[k] = (t, v)
    return out


# --- le service ---------------------------------------------------------------------------------------------------

class Faux:
    def __init__(self, scene, journal):
        self.scene = scene
        self.journal = open(journal, 'a', encoding='utf-8', buffering=1)
        self.serial = 0
        self.buf = b''
        self.adapters = {a['path']: dict(a['props']) for a in scene.get('adapters', [])}
        self.devices = {d['path']: dict(d['props']) for d in scene.get('devices', [])}
        self.errors = scene.get('errors', {})
        self.discovering = {}   # client → chemin de l'adaptateur
        # les adaptateurs où un autre programme cherche déjà (Discovering vrai dans la scène) : leur recherche continue
        self.external = {a['path'] for a in scene.get('adapters', []) if a['props'].get('Discovering')}
        self.timeline = []      # (instant, événement)
        self.filters = {}
        self.later = []         # (instant, rang, action) : ce que le GATT a programmé
        self.rank = 0
        self.gatt = {}          # chemin de l'appareil → ses services et caractéristiques (exportés une fois résolus)
        self.chars = {}         # chemin d'une caractéristique → sa description
        self.connected_by = {}  # chemin de l'appareil → le client qui l'a connecté
        self.notify = {}        # chemin d'une caractéristique → les clients abonnés
        for d in scene.get('devices', []):
            if 'gatt' in d:
                self.prepare(d['path'], d['gatt'])
                if d['props'].get('Connected'):
                    self.devices[d['path']]['ServicesResolved'] = True
        for path, g in scene.get('gatt', {}).items():   # les services d'un appareil qui n'apparaît qu'à la recherche
            self.prepare(path, g)

    def log(self, text):
        self.journal.write(text + '\n')

    def connect(self):
        address = os.environ['DBUS_SYSTEM_BUS_ADDRESS']
        path = address.split('path=', 1)[1].split(',')[0]
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(path)
        self.sock.sendall(b'\0AUTH EXTERNAL ' + str(os.getuid()).encode().hex().encode() + b'\r\n')
        line = b''
        while not line.endswith(b'\r\n'):
            line += self.sock.recv(1)
        assert line.startswith(b'OK'), line
        self.sock.sendall(b'BEGIN\r\n')
        self.name = self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'Hello')['body'][0]
        for _ in range(60):   # le faux d'avant peut tenir le nom un instant encore
            r = self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName', 'su', ('org.bluez', 4))
            if r['body'][0] == 1:
                break
            time.sleep(0.05)
        assert r['body'][0] == 1, r
        self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'AddMatch', 's',
                  ("type='signal',sender='org.freedesktop.DBus',member='NameOwnerChanged'",))
        self.log('prêt')

    def next_serial(self):
        self.serial += 1
        return self.serial

    def send(self, data):
        self.sock.sendall(data)

    def read_message(self, timeout):
        while True:
            n = frame_length(self.buf)
            if n and len(self.buf) >= n:
                m = decode(self.buf[:n])
                self.buf = self.buf[n:]
                return m
            r, _, _ = select.select([self.sock], [], [], timeout)
            if not r:
                return None
            data = self.sock.recv(65536)
            if not data:
                raise SystemExit(0)
            self.buf += data

    def call(self, dest, path, iface, member, sig='', body=()):
        s = self.next_serial()
        self.send(encode(1, s, sig, body, path=path, interface=iface, member=member, destination=dest))
        while True:
            m = self.read_message(5)
            if m is None:
                raise RuntimeError('pas de réponse à ' + member)
            if m.get('reply_serial') == s:
                if m['type'] == 3:
                    raise RuntimeError(m['error_name'])
                return m
            if m['type'] == 1:
                self.handle(m)

    def reply(self, m, sig='', body=()):
        self.send(encode(2, self.next_serial(), sig, body, reply_serial=m['serial'], destination=m.get('sender')))

    def error(self, m, name, text=''):
        self.send(encode(3, self.next_serial(), 's', (text or name,), reply_serial=m['serial'], destination=m.get('sender'), error_name=name))

    def signal(self, path, iface, member, sig, body):
        self.send(encode(4, self.next_serial(), sig, body, path=path, interface=iface, member=member))

    def objects(self):
        out = []
        for path, props in sorted(self.adapters.items()):
            out.append((path, [('org.bluez.Adapter1', typed(props)), ('org.freedesktop.DBus.Properties', {})]))
        for path, props in sorted(self.devices.items()):
            out.append((path, [('org.bluez.Device1', typed(props)), ('org.freedesktop.DBus.Properties', {})]))
            if props.get('ServicesResolved'):
                out.extend(self.gatt_objects(path))
        return out

    # --- le GATT ------------------------------------------------------------------------------------------------

    def prepare(self, dev, gatt):
        """Les chemins et les propriétés des services et des caractéristiques d'un appareil de la scène."""
        handle = 0x0a
        services = []
        for s in gatt.get('services', []):
            sp = '%s/service%04x' % (dev, handle)
            handle += 1
            chars = []
            for c in s.get('chars', []):
                cp = '%s/char%04x' % (sp, handle)
                handle += 2
                desc = dict(c)
                desc['path'], desc['service'], desc['device'] = cp, sp, dev
                desc['value'] = bytes.fromhex(c.get('value', ''))
                self.chars[cp] = desc
                chars.append(cp)
            services.append((sp, full_uuid(s['uuid']), chars))
        self.gatt[dev] = {'services': services, 'scene': gatt}

    def gatt_objects(self, dev):
        out = []
        for sp, uuid, chars in self.gatt.get(dev, {}).get('services', []):
            out.append((sp, [('org.bluez.GattService1', {'UUID': ('s', uuid), 'Primary': ('b', True), 'Device': ('o', dev)}),
                             ('org.freedesktop.DBus.Properties', {})]))
            for cp in chars:
                c = self.chars[cp]
                props = {'UUID': ('s', full_uuid(c['uuid'])), 'Service': ('o', sp), 'Flags': ('as', c.get('flags', [])),
                         'Value': ('ay', c['value']), 'Notifying': ('b', bool(self.notify.get(cp)))}
                out.append((cp, [('org.bluez.GattCharacteristic1', props), ('org.freedesktop.DBus.Properties', {})]))
        return out

    def schedule(self, delay, action):
        self.rank += 1
        self.later.append((time.monotonic() + delay, self.rank, action))
        self.later.sort(key=lambda x: (x[0], x[1]))

    def device_changed(self, dev, changed, invalidated=()):
        self.devices[dev].update(changed)
        self.signal(dev, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as', ('org.bluez.Device1', typed(changed), list(invalidated)))

    def resolve(self, dev):
        if not self.devices[dev].get('Connected'):
            return
        for path, itfs in self.gatt_objects(dev):
            self.signal('/', 'org.freedesktop.DBus.ObjectManager', 'InterfacesAdded', 'oa{sa{sv}}', (path, itfs))
        self.device_changed(dev, {'ServicesResolved': True})
        drop = self.gatt[dev]['scene'].get('drop_after')
        if drop is not None:
            self.schedule(drop, lambda: self.disconnected(dev, 'l\'appareil s\'est déconnecté'))

    def disconnected(self, dev, why):
        """L'appareil n'est plus connecté : ses objets GATT disparaissent, les abonnements avec."""
        if not self.devices[dev].get('Connected'):
            return
        self.log('déconnecté ' + dev + ' (' + why + ')')
        resolved = self.devices[dev].get('ServicesResolved')
        self.device_changed(dev, {'Connected': False, 'ServicesResolved': False})
        self.connected_by.pop(dev, None)
        if resolved:
            for path, itfs in reversed(self.gatt_objects(dev)):
                self.signal('/', 'org.freedesktop.DBus.ObjectManager', 'InterfacesRemoved', 'oas', (path, [i for i, _ in itfs]))
        for cp, c in self.chars.items():
            if c['device'] == dev:
                self.notify.pop(cp, None)
        self.later = [x for x in self.later if getattr(x[2], 'device', None) != dev]

    def notify_value(self, cp, value):
        c = self.chars[cp]
        if not self.notify.get(cp) or not self.devices[c['device']].get('Connected'):
            return
        c['value'] = value
        self.signal(cp, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                    ('org.bluez.GattCharacteristic1', {'Value': ('ay', value)}, []))

    def handle_gatt(self, m, member, sender):
        path = m.get('path')
        iface = m.get('interface')
        if iface == 'org.freedesktop.DBus.Properties' and member == 'GetAll':
            what = m['body'][0]
            self.log('appel GetAll ' + what)
            if what == 'org.bluez.Device1' and path in self.devices:
                return self.reply(m, 'a{sv}', (typed(self.devices[path]),))
            return self.error(m, 'org.freedesktop.DBus.Error.UnknownObject', 'pas d\'objet ' + path)
        if iface == 'org.bluez.Device1':
            if path not in self.devices:
                return self.error(m, 'org.freedesktop.DBus.Error.UnknownObject', 'pas d\'objet ' + path)
            g = self.gatt.get(path, {}).get('scene', {})
            if member == 'Connect':
                self.log('appel Connect ' + path)
                if self.devices[path].get('Connected'):
                    return self.error(m, 'org.bluez.Error.AlreadyConnected', 'Already Connected')
                c = g.get('connect', {})
                if c.get('silent'):
                    return
                if 'error' in c:
                    return self.error(m, c['error'], c.get('text', ''))

                def done():
                    self.connected_by[path] = sender
                    self.device_changed(path, {'Connected': True})
                    self.reply(m)
                    if not g.get('never_resolved'):
                        self.schedule(g.get('resolve_delay', 0.05), lambda: self.resolve(path))
                if c.get('delay'):
                    self.schedule(c['delay'], done)
                else:
                    done()
                return
            if member == 'Disconnect':
                self.log('appel Disconnect ' + path)
                if self.devices[path].get('Connected') and self.connected_by.get(path) != sender:
                    self.log('FAUTE Disconnect d\'un appareil que ce programme n\'a pas connecté')
                self.reply(m)
                self.disconnected(path, 'Disconnect')
                return
        if iface == 'org.bluez.GattCharacteristic1':
            c = self.chars.get(path)
            if c is None or not self.devices[c['device']].get('ServicesResolved'):
                return self.error(m, 'org.freedesktop.DBus.Error.UnknownObject', 'pas d\'objet ' + str(path))
            u = c['uuid']
            errors = c.get('errors', {})
            if member == 'ReadValue':
                self.log('appel ReadValue ' + u)
                if 'ReadValue' in errors:
                    return self.error(m, errors['ReadValue'][0], errors['ReadValue'][1])
                if 'read' not in c.get('flags', []):
                    return self.error(m, 'org.bluez.Error.NotPermitted', 'Read not permitted')
                if c.get('reads'):
                    c['value'] = bytes.fromhex(c['reads'].pop(0))
                # comme BlueZ : la valeur lue est signalée comme un changement, avant la réponse
                self.signal(path, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                            ('org.bluez.GattCharacteristic1', {'Value': ('ay', c['value'])}, []))
                return self.reply(m, 'ay', (c['value'],))
            if member == 'WriteValue':
                value, options = m['body']
                kind = options.get('type', ('s', ''))[1]
                self.log('appel WriteValue %s %s %s' % (u, value.hex(), kind))
                if 'WriteValue' in errors:
                    return self.error(m, errors['WriteValue'][0], errors['WriteValue'][1])
                c['written'] = value
                for e in c.get('answers', []):   # une écriture qui fait répondre une autre caractéristique (une commande)
                    if bytes.fromhex(e['when']) == value:
                        target = next((cp for cp, x in self.chars.items() if x['service'] == c['service'] and full_uuid(x['uuid']) == full_uuid(e['char'])), path)
                        self.schedule(e.get('t', 0.02), lambda target=target, v=bytes.fromhex(e['value']): self.notify_value(target, v))
                return self.reply(m)
            if member == 'StartNotify':
                self.log('appel StartNotify ' + u)
                if 'StartNotify' in errors:
                    return self.error(m, errors['StartNotify'][0], errors['StartNotify'][1])
                clients = self.notify.setdefault(path, set())
                if sender in clients:
                    return self.reply(m)
                first = not clients
                clients.add(sender)
                self.reply(m)
                if first:
                    self.signal(path, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                                ('org.bluez.GattCharacteristic1', {'Notifying': ('b', True)}, []))
                for e in c.get('notifications', []):
                    if 'count' in e:   # une rafale : count valeurs d'un coup, le préfixe suivi d'un compteur de 16 bits
                        def burst(cp=path, n=e['count'], prefix=e['prefix']):
                            for k in range(n):
                                self.notify_value(cp, bytes.fromhex(prefix + '%04x' % k))
                        act = burst
                    else:
                        act = (lambda cp=path, v=bytes.fromhex(e['value']): self.notify_value(cp, v))
                    act.device = c['device']
                    self.schedule(e['t'], act)
                return
            if member == 'StopNotify':
                self.log('appel StopNotify ' + u)
                clients = self.notify.get(path, set())
                if sender not in clients:
                    self.log('FAUTE StopNotify sans abonnement')
                    return self.error(m, 'org.bluez.Error.Failed', 'No notify session started')
                clients.discard(sender)
                self.reply(m)
                if not clients:
                    self.signal(path, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                                ('org.bluez.GattCharacteristic1', {'Notifying': ('b', False)}, []))
                return
        self.log('appel inattendu %s.%s' % (iface, member))
        return self.error(m, 'org.freedesktop.DBus.Error.UnknownMethod', 'inconnu du faux')

    def handle(self, m):
        member, sender = m.get('member'), m.get('sender')
        iface = m.get('interface')
        if iface == 'org.freedesktop.DBus.ObjectManager' and member == 'GetManagedObjects':
            self.log('appel GetManagedObjects')
            if member in self.scene.get('silent', []):
                return
            if member in self.errors:
                return self.error(m, self.errors[member])
            return self.reply(m, 'a{oa{sa{sv}}}', (self.objects(),))
        if iface == 'org.bluez.Adapter1' and m.get('path') in self.adapters:
            path = m['path']
            if member == 'SetDiscoveryFilter':
                f = m['body'][0]
                text = ' '.join('%s=%s' % (k, int(v[1]) if v[0] == 'b' else v[1]) for k, v in sorted(f.items()))
                self.log('appel SetDiscoveryFilter ' + text)
                err = self.errors.get('SetDiscoveryFilter')
                if err == 'org.bluez.Error.InvalidArguments' and 'DuplicateData' in f:
                    return self.error(m, err, 'Invalid arguments in method call')
                if err and err != 'org.bluez.Error.InvalidArguments':
                    return self.error(m, err)
                self.filters[sender] = f
                return self.reply(m)
            if member == 'StartDiscovery':
                self.log('appel StartDiscovery')
                if 'StartDiscovery' in self.errors:
                    return self.error(m, self.errors['StartDiscovery'], 'refusé par la scène')
                if sender in self.discovering:
                    return self.error(m, 'org.bluez.Error.InProgress', 'Operation already in progress')
                self.discovering[sender] = path
                self.reply(m)
                if not self.adapters[path].get('Discovering'):
                    self.adapters[path]['Discovering'] = True
                    self.signal(path, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                                ('org.bluez.Adapter1', {'Discovering': ('b', True)}, []))
                t0 = time.monotonic()
                self.timeline = sorted(((t0 + e['t'], i, e) for i, e in enumerate(self.scene.get('events', []))), key=lambda x: (x[0], x[1]))
                return
            if member == 'StopDiscovery':
                self.log('appel StopDiscovery')
                if sender not in self.discovering:
                    self.log('FAUTE StopDiscovery sans recherche')
                    return self.error(m, 'org.bluez.Error.Failed', 'No discovery started')
                del self.discovering[sender]
                self.timeline = []
                self.reply(m)
                self.stopped(path)
                return
        if iface in ('org.freedesktop.DBus.Properties', 'org.bluez.Device1', 'org.bluez.GattCharacteristic1'):
            if member in self.scene.get('silent', []):
                return
            self.handle_gatt(m, member, sender)
            return
        self.log('appel inattendu %s.%s' % (iface, member))
        self.error(m, 'org.freedesktop.DBus.Error.UnknownMethod', 'inconnu du faux')

    def stopped(self, path):
        """Comme BlueZ quand la dernière recherche d'un adaptateur s'arrête : Discovering faux, les RSSI oubliés."""
        if path in self.external or any(p == path for p in self.discovering.values()):
            return
        self.adapters[path]['Discovering'] = False
        self.signal(path, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                    ('org.bluez.Adapter1', {'Discovering': ('b', False)}, []))
        for dev, props in sorted(self.devices.items()):
            gone = [k for k in ('RSSI', 'TxPower') if k in props]
            if dev.startswith(path + '/') and gone:
                for k in gone:
                    del props[k]
                self.signal(dev, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as', ('org.bluez.Device1', {}, gone))

    def emit(self, e):
        path = e['path']
        if 'added' in e:
            self.devices[path] = dict(e['added'])
            self.signal('/', 'org.freedesktop.DBus.ObjectManager', 'InterfacesAdded', 'oa{sa{sv}}',
                        (path, [('org.bluez.Device1', typed(e['added'])), ('org.freedesktop.DBus.Properties', {})]))
        else:
            changed = e.get('changed', {})
            self.devices.setdefault(path, {}).update(changed)
            for k in e.get('invalidated', []):
                self.devices[path].pop(k, None)
            self.signal(path, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', 'sa{sv}as',
                        ('org.bluez.Device1', typed(changed), e.get('invalidated', [])))

    def run(self):
        while True:
            now = time.monotonic()
            while self.timeline and self.timeline[0][0] <= now:
                self.emit(self.timeline.pop(0)[2])
            while self.later and self.later[0][0] <= now:
                self.later.pop(0)[2]()
            nxt = [x[0] for x in (self.timeline[:1] + self.later[:1])]
            timeout = (min(nxt) - now) if nxt else 1.0
            m = self.read_message(max(timeout, 0))
            if m is None:
                continue
            if m['type'] == 1:
                self.handle(m)
            elif m['type'] == 4 and m.get('member') == 'NameOwnerChanged':
                name, old, new = m['body']
                if name.startswith(':') and new == '' and name != self.name:
                    self.log('client parti')
                    if name in self.discovering:
                        self.log('FAUTE recherche jamais arrêtée')
                        path = self.discovering.pop(name)
                        self.timeline = []
                        self.stopped(path)
                    for cp, clients in sorted(self.notify.items()):
                        if name in clients:   # BlueZ les arrête, mais le programme devait le faire
                            self.log('FAUTE notifications jamais arrêtées ' + self.chars[cp]['uuid'])
                            clients.discard(name)
                    for dev, who in sorted(self.connected_by.items()):
                        if who == name:   # BlueZ, lui, le laisse connecté
                            self.log('FAUTE appareil laissé connecté ' + dev)


def main():
    scene = json.load(open(sys.argv[1], encoding='utf-8'))
    f = Faux(scene, sys.argv[2])
    f.connect()
    f.run()


if __name__ == '__main__':
    main()
