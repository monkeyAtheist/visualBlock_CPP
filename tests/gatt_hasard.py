"""La connexion GATT tirée au hasard (0.58), contre le faux BlueZ : un appareil aux services, caractéristiques, propriétés,
valeurs, erreurs et notifications tirés au hasard ; des opérations au hasard (lire, écrire, activer et arrêter les
notifications, attendre), désignées sous toutes les formes d'UUID, avec ou sans service, parfois fausses. Un modèle écrit
ici, à part du C++, prédit chaque réponse du banc (tests/banc_bluetooth.cpp, compilé avec ASan et UBSan), et le journal du
faux ne doit contenir aucune faute. test_bluetooth_transport.py en fait un passage à chaque fois.

    python3 tests/gatt_hasard.py GRAINE TIRAGES DOSSIER
"""
import json
import os
import pathlib
import random
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_bluetooth_transport as T  # noqa: E402

BASE = "-0000-1000-8000-00805f9b34fb"
ADDR = "C0:FF:EE:12:34:56"
PATH = "/org/bluez/hci0/dev_C0_FF_EE_12_34_56"
NOM = "Hasard"

# Les noms, pris dans le C++ (une table de données ; la logique, elle, est écrite ici).
SOURCE = open(os.path.join(T.RESOURCES, "bluetooth_calc.cpp"), encoding="utf-8").read()
NAMES = dict(re.findall(r'^\s*\{"([0-9a-f-]+)", "([^"]+)"\},', SOURCE.split("const Named kGattNames[] = {")[1].split("};")[0], re.M))
assert len(NAMES) >= 60 and "6e400003-b5a3-f393-e0a9-e50e24dcca9e" in NAMES and "2a18" in NAMES, len(NAMES)
ATT = {0x01: "poignée invalide", 0x02: "lecture non permise", 0x03: "écriture non permise", 0x04: "requête mal formée",
       0x05: "authentification insuffisante", 0x06: "requête non prise en charge", 0x07: "position invalide", 0x08: "autorisation insuffisante",
       0x09: "file d'écriture pleine", 0x0A: "attribut introuvable", 0x0B: "attribut trop court pour une lecture longue",
       0x0C: "clé de chiffrement trop courte", 0x0D: "taille de valeur refusée", 0x0E: "erreur improbable", 0x0F: "chiffrement insuffisant",
       0x10: "type de groupe non pris en charge", 0x11: "ressources insuffisantes", 0x12: "base d'attributs désynchronisée", 0x13: "valeur non permise",
       0xFC: "écriture refusée", 0xFD: "descripteur des notifications mal configuré", 0xFE: "opération déjà en cours", 0xFF: "valeur hors des bornes"}
BITS = [("read", "lecture"), ("write", "écriture"), ("write-without-response", "écriture sans réponse"), ("notify", "notification"),
        ("indicate", "indication"), ("broadcast", "diffusion"), ("authenticated-signed-writes", "écriture signée"),
        ("extended-properties", "propriétés étendues")]
FLAGS = [b for b, _ in BITS] + ["reliable-write", "writable-auxiliaries"]   # les deux dernières : des propriétés étendues, ignorées
PERDU = f"erreur l'appareil BLE « {NOM} » s'est déconnecté (hors de portée, éteint ?) : « Connecter un appareil BLE » le reconnecte"


def full(u):
    u = u.lower()
    return ("0000" + u + BASE) if len(u) == 4 else (u + BASE) if len(u) == 8 else u


def short(u):
    u = u.lower()
    if len(u) == 36 and u[8:] == BASE:
        return u[4:8] if u.startswith("0000") else u[:8]
    return u


def label(u):
    s = short(full(u))
    return f"{s} ({NAMES[s]})" if s in NAMES else s


def props(flags):
    t = ", ".join(n for b, n in BITS if b in flags)
    return t or "aucune"


def de(what):
    return ("d'" if what[0] in "aeiouAEIOU" or what.startswith("é") else "de ") + what


def refus(err, action, u):
    """Ce que dit le transport d'une erreur de BlueZ (le modèle de BluezGatt::call)."""
    name, text = err
    text = text or name   # le faux, comme BlueZ, donne toujours un texte à une erreur : le nom, faute de mieux
    what = action + " " + label(u)
    m = re.search(r"ATT error: 0x([0-9a-fA-F]{2})", text)
    att = int(m.group(1), 16) if m else -1
    if att in (0x05, 0x08, 0x0C, 0x0F) or name in ("org.bluez.Error.NotAuthorized", "org.bluez.Error.AuthenticationRequired"):
        return (f"erreur l'appareil BLE « {NOM} » demande un appairage pour {what} : appairez-le d'abord (bluetoothctl pair {ADDR}), puis "
                "reconnectez-le"), False
    if att >= 0:
        t = ATT.get(att) or ("erreur de l'application de l'appareil" if 0x80 <= att <= 0x9F else "erreur")
        return f"erreur l'appareil BLE « {NOM} » refuse {de(what)} : {t} (erreur ATT 0x{att:02x})", False
    if name == "org.bluez.Error.NotPermitted":
        return f"erreur l'appareil BLE « {NOM} » ne permet pas {de(what)}" + (f" ({text})" if text else ""), False
    if name == "org.bluez.Error.NotSupported":
        return f"erreur l'appareil BLE « {NOM} » ne sait pas {what}", False
    if name == "org.bluez.Error.InProgress":
        return f"erreur une autre opération est déjà en cours sur {label(u)} ({action})", False
    if name == "org.bluez.Error.InvalidValueLength":
        return f"erreur l'appareil BLE « {NOM} » refuse la taille de la valeur ({what})", False
    if name == "org.bluez.Error.Failed" and "Not connected" in text:
        return PERDU, True
    assert name == "org.bluez.Error.Failed", name
    return f"erreur impossible {de(what)} (BlueZ : {text or 'échec'})", False


def erreur_tiree(rng, op):
    k = rng.random()
    if k < 0.35:
        code = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x42, 0x7F, 0x80, 0x9F, 0xA0,
                           0xFB, 0xFC, 0xFD, 0xFE, 0xFF])
        return ["org.bluez.Error.Failed", "Operation failed with ATT error: 0x%02x" % code if rng.random() < 0.7 else
                "Operation failed with ATT error: 0x%02X" % code]
    return rng.choice([["org.bluez.Error.NotAuthorized", "Not Authorized"], ["org.bluez.Error.NotPermitted", op + " not permitted"],
                       ["org.bluez.Error.NotPermitted", ""], ["org.bluez.Error.NotSupported", "Not supported"],
                       ["org.bluez.Error.InProgress", "In Progress"], ["org.bluez.Error.InvalidValueLength", "Invalid Length"],
                       ["org.bluez.Error.Failed", "Operation failed"], ["org.bluez.Error.Failed", ""], ["org.bluez.Error.Failed", "Not connected"]])


def octets(rng):
    n = rng.choice([0, 1, 1, 2, 2, 3, 4, 5, 8, 16, 20]) if rng.random() < 0.95 else rng.randint(21, 512)
    return bytes(rng.randrange(256) for _ in range(n)).hex()


def uuid_tire(rng):
    k = rng.random()
    if k < 0.4:
        return rng.choice(sorted(u for u in NAMES if len(u) == 4))
    if k < 0.65:
        return "%04x" % rng.randrange(0x10000)
    if k < 0.75:
        return "%08x" % rng.randrange(0x10000, 1 << 32)            # 32 bits
    return "%08x-%04x-%04x-%04x-%012x" % (rng.randrange(1 << 32), rng.randrange(1 << 16), rng.randrange(1 << 16), rng.randrange(1 << 16),
                                         rng.randrange(1 << 48))


def forme(rng, u):
    """Une façon d'écrire cet UUID : court, en majuscules, 0x, entier, entre accolades, sans tirets."""
    f = full(u)
    s = short(f)
    choix = [s, s.upper(), f, f.upper(), "{" + f + "}", f.replace("-", "")]
    if len(s) in (4, 8):
        choix += ["0x" + s, "0X" + s.upper()]
    return rng.choice(choix)


def tirer(rng):
    pool = []
    services = []
    for _ in range(rng.randint(1, 5)):
        chars = []
        for _ in range(rng.choice([0, 1, 1, 2, 2, 3, 4, 6])):
            u = rng.choice(pool) if pool and rng.random() < 0.15 else uuid_tire(rng)
            pool.append(u)
            chances = {"read": 0.6, "write": 0.5, "notify": 0.5, "write-without-response": 0.4}   # lire, écrire, notifier plus souvent
            flags = sorted({f for f in FLAGS if rng.random() < chances.get(f, 0.25)}, key=FLAGS.index)
            c = {"uuid": u, "flags": flags, "value": octets(rng)}
            if rng.random() < 0.15:
                c["reads"] = [octets(rng) for _ in range(rng.randint(1, 3))]
            errs = {}
            for op, p in (("ReadValue", 0.12), ("WriteValue", 0.12), ("StartNotify", 0.06)):
                if rng.random() < p:
                    errs[op] = erreur_tiree(rng, "Read" if op == "ReadValue" else "Write")
            if errs:
                c["errors"] = errs
            if "notify" in flags or "indicate" in flags:
                c["notifications"] = [{"t": 0.002 * k, "value": octets(rng)} for k in range(rng.choice([0, 1, 2, 3, 5, 8]))]
            chars.append(c)
        services.append({"uuid": uuid_tire(rng) if rng.random() < 0.7 else rng.choice(["180f", "180d", "1800", "181a", "6e400001-b5a3-f393-e0a9-e50e24dcca9e"]),
                         "chars": chars})
    return {"services": services}


class Modele:
    """L'appareil tel que le transport doit le voir : ses caractéristiques, dans l'ordre des chemins, et leur état."""

    def __init__(self, g):
        self.chars = []
        for s in g["services"]:
            for c in s["chars"]:
                self.chars.append({"service": full(s["uuid"]), "uuid": full(c["uuid"]), "spec": c, "value": c["value"], "reads": list(c.get("reads", [])),
                                   "notifying": False, "queue": []})
        self.perdu = False

    def liste(self):
        return {"nom": NOM, "adresse": ADDR, "caracteristiques": [
            {"service": short(c["service"]), "uuid": short(c["uuid"]), "nom": NAMES.get(short(c["uuid"]), ""), "proprietes": props(c["spec"]["flags"])}
            for c in self.chars]}

    def trouver(self, u, s):
        """findCharacteristic : l'indice, ou le message d'erreur."""
        uu = full_de(u)
        ss = full_de(s) if s.strip() else ""
        for i, c in enumerate(self.chars):
            if c["uuid"] == uu and (not ss or c["service"] == ss):
                return i, None
        return None, (f"erreur l'appareil « {NOM} » n'a pas de caractéristique {label(uu)}" + (f" dans le service {label(ss)}" if ss else "") +
                      " : « Lister les caractéristiques » donne les siennes")

    def need(self, c, bits, what):
        if not any(b in c["spec"]["flags"] for b in bits):
            return f"erreur la caractéristique {label(c['uuid'])} {what} : ses propriétés sont « {props(c['spec']['flags'])} »"
        return None

    def lire(self, i):
        c = self.chars[i]
        if self.perdu:
            return PERDU
        e = self.need(c, ["read"], "ne se lit pas")
        if e:
            return e
        err = c["spec"].get("errors", {}).get("ReadValue")
        if err:
            msg, perdu = refus(err, "lire", c["uuid"])
            self.perdu = self.perdu or perdu
            return msg
        if c["reads"]:
            c["value"] = c["reads"].pop(0)
        return c["value"]

    def ecrire(self, i, avec):
        c = self.chars[i]
        if self.perdu:
            return PERDU
        f = c["spec"]["flags"]
        voulu = "write" if avec else "write-without-response"
        if voulu not in f:
            if "write" in f or "write-without-response" in f:
                return (f"erreur la caractéristique {label(c['uuid'])}" + (" ne s'écrit que sans réponse : mettez « avec réponse ? » à faux" if avec else
                                                                          " ne s'écrit qu'avec réponse : mettez « avec réponse ? » à vrai"))
            return self.need(c, [voulu], "ne s'écrit pas")
        err = c["spec"].get("errors", {}).get("WriteValue")
        if err:
            msg, perdu = refus(err, "écrire", c["uuid"])
            self.perdu = self.perdu or perdu
            return msg
        return "ok"

    def notifier(self, i, on):
        c = self.chars[i]
        if self.perdu:
            return PERDU, False
        if on == c["notifying"]:
            return "ok", False
        if on:
            e = self.need(c, ["notify", "indicate"], "n'envoie ni notifications ni indications")
            if e:
                return e, False
            err = c["spec"].get("errors", {}).get("StartNotify")
            if err:
                msg, perdu = refus(err, "activer les notifications de", c["uuid"])
                self.perdu = self.perdu or perdu
                return msg, False
            c["notifying"] = True
            c["queue"] += [n["value"] for n in c["spec"].get("notifications", [])]
            if c["spec"].get("notifications"):   # la valeur de l'appareil est la dernière qu'il a envoyée
                c["value"] = c["spec"]["notifications"][-1]["value"]
            return "ok", True
        c["notifying"] = False
        return "ok", False

    def compter(self, i):
        c = self.chars[i]
        q, c["queue"] = c["queue"], []
        return f"{len(q)} {q[0] if q else ''} {q[-1] if q else ''}"

    def attendre(self, i):
        c = self.chars[i]
        if c["queue"]:
            return c["queue"].pop(0)
        if self.perdu:
            return PERDU
        if not c["notifying"]:
            return f"erreur les notifications de {label(c['uuid'])} ne sont pas activées : « Activer les notifications » d'abord"
        return "rien"


def full_de(texte):
    t = texte.strip()
    if t.startswith("{") and t.endswith("}"):
        t = t[1:-1].strip()
    if len(t) > 2 and t[:2] in ("0x", "0X"):
        t = t[2:]
    if len(t) == 32:
        t = f"{t[:8]}-{t[8:12]}-{t[12:16]}-{t[16:20]}-{t[20:]}"
    return full(t)


def operations(rng, m):
    """Les commandes et les réponses attendues, en jouant le modèle."""
    lignes, attendu = [], []
    n = len(m.chars)
    for _ in range(rng.randint(5, 30)):
        if n == 0 or rng.random() < 0.08:
            u = uuid_tire(rng)
            s = ""
            i, err = m.trouver(u, s)
            if i is None:
                op = rng.choice(["lire", "notifier", "attendre"])
                lignes.append({"lire": f"lire {forme(rng, u)}|", "notifier": f"notifier {forme(rng, u)}||1", "attendre": f"attendre {forme(rng, u)}||10"}[op])
                attendu.append(err)
                continue
        else:
            i = rng.randrange(n)
        c = m.chars[i]
        uf = forme(rng, c["uuid"])
        k = rng.random()
        if k < 0.7:
            sf = ""
        elif k < 0.9:
            sf = forme(rng, c["service"])
        else:
            sf = forme(rng, rng.choice(m.chars)["service"]) if rng.random() < 0.5 else forme(rng, uuid_tire(rng))
        j, err = m.trouver(uf, sf)
        op = rng.choice(["lire", "lire", "ecrire", "notifier", "notifier", "attendre"])
        if op == "lire":
            lignes.append(f"lire {uf}|{sf}")
            attendu.append(err or m.lire(j))
        elif op == "ecrire":
            avec = rng.random() < 0.6
            v = octets(rng)
            lignes.append(f"ecrire {uf}|{sf}|{v}|{1 if avec else 0}")
            attendu.append(err or m.ecrire(j, avec))
        elif op == "notifier":
            on = rng.random() < 0.7
            lignes.append(f"notifier {uf}|{sf}|{1 if on else 0}")
            if err:
                attendu.append(err)
                continue
            r, demarre = m.notifier(j, on)
            attendu.append(r)
            if demarre:   # les notifications arrivent dans les millisecondes qui suivent : on les compte toutes
                lignes.append(f"compter {uf}|{sf}|150")
                attendu.append(m.compter(j))
        else:
            lignes.append(f"attendre {uf}|{sf}|{rng.choice([0, 5, 30])}")
            attendu.append(err or m.attendre(j))
    lignes.append("deconnecter")
    attendu.append("ok")
    return lignes, attendu


def main():
    graine, tirages, dossier = int(sys.argv[1]), int(sys.argv[2]), pathlib.Path(sys.argv[3])
    dossier.mkdir(parents=True, exist_ok=True)
    exe = T.compile_(dossier, "banc_san", [T.BANC, T.CALC], *T.ASAN)
    bus = T.Bus(f"unix:path={dossier}/sock")
    ecarts = 0
    stats = {"operations": 0, "erreurs": 0, "caracteristiques": 0}
    debut = time.monotonic()
    try:
        for t in range(tirages):
            rng = random.Random(graine * 1_000_003 + t)
            g = tirer(rng)
            m = Modele(g)
            lignes, attendu = operations(rng, m)
            lignes.insert(0, f"connecter |{NOM}|3")
            attendu.insert(0, json.dumps(Modele(g).liste(), ensure_ascii=False))
            d = dossier / f"t{t}"
            d.mkdir(exist_ok=True)
            scene_ = T.scene(devices=[{"path": PATH, "props": {"Address": ADDR, "Name": NOM, "Connected": False}, "gatt": g}], events=[])
            f = T.Bluez(bus, d, scene_)
            try:
                r = T.subprocess.run([exe], input="\n".join(lignes) + "\n", capture_output=True, text=True, timeout=300, env=bus.env)
                sorties = [s[3:] if s.startswith("ok ") else s for s in r.stdout.splitlines()]
                j = f.journal()
            finally:
                f.stop()
            probleme = []
            if r.returncode != 0 or r.stderr:
                probleme.append(f"code {r.returncode}, stderr {r.stderr[-2000:]}")
            if len(sorties) != len(lignes):
                probleme.append(f"{len(sorties)} réponses pour {len(lignes)} lignes")
            else:
                if json.loads(sorties[0]) != json.loads(attendu[0]):
                    probleme.append(f"liste : {sorties[0]} au lieu de {attendu[0]}")
                for k in range(1, len(lignes)):
                    if sorties[k] != attendu[k]:
                        probleme.append(f"ligne {k} « {lignes[k]} » : {sorties[k]!r} au lieu de {attendu[k]!r}")
            fautes = [x for x in j if x.startswith("FAUTE")]
            if fautes:
                probleme.append("fautes du faux : " + "; ".join(fautes))
            stats["operations"] += len(lignes)
            stats["erreurs"] += sum(1 for a in attendu if a.startswith("erreur"))
            stats["caracteristiques"] += len(m.chars)
            if probleme:
                ecarts += 1
                (d / "ecart.txt").write_text("\n".join(probleme) + "\n\n" + "\n".join(lignes) + "\n", encoding="utf-8")
                print(f"tirage {t} : ÉCART\n  " + "\n  ".join(probleme[:6]), flush=True)
            else:
                for x in d.iterdir():
                    x.unlink()
                d.rmdir()
            if t % 50 == 49:
                print(f"{t + 1} tirages, {ecarts} écarts, {time.monotonic() - debut:.0f} s", flush=True)
    finally:
        bus.stop()
    print(f"graine {graine} : {tirages} tirages, {stats['caracteristiques']} caractéristiques, {stats['operations']} opérations "
          f"({stats['erreurs']} erreurs attendues), {ecarts} écarts, {time.monotonic() - debut:.0f} s")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
