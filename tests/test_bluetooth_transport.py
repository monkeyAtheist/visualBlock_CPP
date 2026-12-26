"""Le Bluetooth des programmes (0.54 ; la connexion GATT, 0.58), au plus près : resources/bluetooth_calc.cpp et
resources/bluetooth_transport.cpp.

Il n'y a ici ni adaptateur Bluetooth ni bus système D-Bus. Les adresses, les annonces BLE, l'iBeacon et les catégories se
comparent à ce que les normes en disent (Core Specification, Assigned Numbers) ; le protocole D-Bus, écrit à la main, aux
outils de référence : dbus-daemon, qui vérifie tout message qu'il transmet, busctl et dbus-monitor. BlueZ se joue par un
faux (tests/faux_bluez.py) sur un dbus-daemon privé, qui tient un journal ; la branche Windows (l'API Bluetooth et WinRT),
par un faux Windows (tests/banc_bluetooth_windows.cpp) qui surveille la discipline de qui l'appelle. Retirer une
précaution du transport fait échouer ces faux. Ce qui se lit (les messages D-Bus, les annonces, l'iBeacon) se passe au
hasard sous ASan et UBSan ; les mesures standard du GATT (la fréquence cardiaque, le nombre IEEE 11073) se comparent à un
modèle écrit ici, sur des valeurs tirées au hasard.

    python3 -m pytest tests/test_bluetooth_transport.py
"""
import copy
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import time

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
CALC = os.path.join(RESOURCES, "bluetooth_calc.cpp")
TRANSPORT = os.path.join(RESOURCES, "bluetooth_transport.cpp")
FAUX = os.path.join(HERE, "faux_bluez.py")
BANC = os.path.join(HERE, "banc_bluetooth.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
ASAN = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]


def compile_(d, name, sources, *flags, includes=(RESOURCES,), compiler="g++"):
    exe = os.path.join(str(d), name)
    inc = [x for i in includes for x in ("-I", i)]
    r = subprocess.run([compiler, "-std=c++17", *flags, *inc, "-o", exe, *sources, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_bluetooth"), "banc_bluetooth", [BANC, CALC], "-O1", *WARNINGS)


def demande(exe, lignes, env=None, timeout=120):
    """Les commandes, une par ligne ; les réponses (« ok … » sans son « ok », ou « erreur … »)."""
    r = subprocess.run([exe], input="\n".join(lignes) + "\n", capture_output=True, text=True, timeout=timeout, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    sorties = r.stdout.splitlines()
    assert len(sorties) == len(lignes), r.stdout + r.stderr
    return [s[3:] if s.startswith("ok ") else s for s in sorties], r.stderr


def un(exe, ligne, env=None, timeout=120):
    return demande(exe, [ligne], env, timeout)[0][0]


# --- les adresses, l'hexadécimal ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("texte,attendu", [
    ("c0:ff:ee:00:00:01", "C0:FF:EE:00:00:01"),
    ("C0-FF-EE-00-00-01", "C0:FF:EE:00:00:01"),
    ("c0ffee000001", "C0:FF:EE:00:00:01"),
    ("  00:1a:7d:da:71:13  ", "00:1A:7D:DA:71:13"),
    ("FF:FF:FF:FF:FF:FF", "FF:FF:FF:FF:FF:FF"),
    ("c0:ff:ee:00:00", None),           # cinq octets
    ("c0:ff:ee:00:00:01:02", None),     # sept
    ("c0:ff:ee:00:00:0g", None),
    ("c0ffee00000", None),
    ("Balise", None),
    ("", None),
])
def test_adresses(banc, texte, attendu):
    r = un(banc, "adresse " + texte)
    if attendu is None:
        assert r == "erreur pas une adresse"
    else:
        assert r == attendu + " " + str(int(attendu.replace(":", ""), 16))


def test_hexadecimal(banc):
    assert un(banc, "hex 4C00 0215") == "4c000215"
    assert un(banc, "hex ") == ""
    assert un(banc, "hex 4c0") == "erreur pas de l'hexadécimal"
    assert un(banc, "hex 4z00") == "erreur pas de l'hexadécimal"


# --- les annonces BLE (Core Specification, vol. 3, partie C, § 11 ; Supplement, partie A) -------------------------------

def section(type_, corps):
    return bytes([len(corps) + 1, type_]) + corps


def annonce(banc, octets):
    r = un(banc, "annonce " + octets.hex())
    assert not r.startswith("erreur"), r
    champs = {}
    for morceau in r.split(" "):
        if "=" in morceau:
            k, v = morceau.split("=", 1)
            champs[k] = v
        else:   # un nom avec des espaces : la suite du précédent
            champs[k] += " " + morceau
    return champs


def test_annonce_complete(banc):
    nom = "Capteur é".encode("utf-8")
    octets = (section(0x01, b"\x06") + section(0x09, nom) + section(0x03, bytes.fromhex("0f180a18")) + section(0x0A, b"\xf4")
              + section(0x19, bytes.fromhex("c103")) + section(0xFF, bytes.fromhex("4c000215") + bytes(16) + bytes.fromhex("0001000ac5"))
              + section(0x16, bytes.fromhex("aafe10f8")) + section(0x05, bytes.fromhex("78563412"))
              + section(0x07, bytes(range(16))))
    c = annonce(banc, octets)
    assert c["drapeaux"] == "6"
    assert c["nom"] == '"Capteur é"'
    assert c["tx"] == "-12"
    assert c["apparence"] == str(0x03C1)
    # les UUID de 16 et 32 bits sur la base du Bluetooth ; ceux de 128 bits écrits du dernier octet au premier
    assert c["uuids"].split(";") == ["0000180f-0000-1000-8000-00805f9b34fb", "0000180a-0000-1000-8000-00805f9b34fb",
                                     "12345678-0000-1000-8000-00805f9b34fb", "0f0e0d0c-0b0a-0908-0706-050403020100"]
    assert c["fabricant"] == "4c000215" + "00" * 16 + "0001000ac5"
    assert c["service"] == "0000feaa-0000-1000-8000-00805f9b34fb=10f8"
    assert c["ignorées"] == "0"
    # les données de service des UUID de 32 et de 128 bits
    c = annonce(banc, section(0x20, bytes.fromhex("78563412aabb")) + section(0x21, bytes(range(16)) + b"\x01"))
    assert c["service"] == "12345678-0000-1000-8000-00805f9b34fb=aabb;0f0e0d0c-0b0a-0908-0706-050403020100=01"


def test_annonce_nom_abrege_et_sections_ignorees(banc):
    c = annonce(banc, section(0x08, b"Cap") + section(0x2A, b"\x01\x02") + bytes([0]) + section(0x01, b"\x02"))
    assert c["nom"] == '"Cap"(abrégé)'
    assert c["ignorées"] == "1"            # le type 0x2A n'est pas lu ; une longueur nulle finit l'annonce (§ 11)
    assert c["drapeaux"] == "-"
    # le nom complet l'emporte sur le nom abrégé, dans quelque ordre qu'ils viennent
    c = annonce(banc, section(0x09, b"Capteur") + section(0x08, b"Cap"))
    assert c["nom"] == '"Capteur"'


def test_annonce_abimee(banc):
    # une section coupée : ce qui précède est lu, le reste ignoré ; un nom qui n'est pas de l'UTF-8 le devient
    c = annonce(banc, section(0x0A, b"\x04") + bytes([9, 0x09]) + b"abc")
    assert c["tx"] == "4"
    assert c["ignorées"] == "1"
    c = annonce(banc, section(0x09, b"A\xff\xfeB"))
    assert c["nom"] == '"A\\\\xFF\\\\xFEB"'    # les octets qui ne sont pas de l'UTF-8, écrits « \xFF »
    c = annonce(banc, section(0x03, b"\x0f"))   # un UUID de 16 bits à moitié : rien
    assert c["uuids"] == "" and c["ignorées"] == "1"


# --- l'iBeacon ------------------------------------------------------------------------------------------------------------

UUID = "f7826da6-4fa2-4e98-8024-bc5b71e0893e"


@pytest.mark.parametrize("donnees,attendu", [
    ("4c000215f7826da64fa24e988024bc5b71e0893e0001000ac5", (1, UUID, 1, 10, -59)),
    ("0215f7826da64fa24e988024bc5b71e0893e0001000ac5", (1, UUID, 1, 10, -59)),          # sans l'identifiant d'Apple
    ("4C000215F7826DA64FA24E988024BC5B71E0893EFFFFFFFF7F", (1, UUID, 65535, 65535, 127)),
    ("4c000215f7826da64fa24e988024bc5b71e0893e0001000a80", (1, UUID, 1, 10, -128)),
    ("4c000215f7826da64fa24e988024bc5b71e0893e0001000ac500", (1, UUID, 1, 10, -59)),   # un octet de plus, permis
    ("0600aabb; 4c000215f7826da64fa24e988024bc5b71e0893e0001000ac5", (1, UUID, 1, 10, -59)),   # parmi d'autres
    ("4c000215f7826da64fa24e988024bc5b71e0893e0001000a", None),   # coupé
    ("4c000216f7826da64fa24e988024bc5b71e0893e0001000ac5", None),   # pas 02 15
    ("06000215f7826da64fa24e988024bc5b71e0893e0001000ac5", None),   # pas Apple
    ("", None),
])
def test_ibeacon(banc, donnees, attendu):
    r = un(banc, "ibeacon " + donnees)
    if attendu is None:
        assert r == "0  0 0 nan", r
    else:
        valide, uuid, major, minor, puissance = r.split(" ")
        assert (int(valide), uuid, int(major), int(minor), float(puissance)) == attendu


def test_ibeacon_pas_de_l_hexadecimal(banc):
    """Des données qui ne sont pas de l'hexadécimal ne viennent pas d'une annonce : c'est une erreur, pas « pas un iBeacon »."""
    assert un(banc, "ibeacon 4c00 ; pas de l'hexa") == "erreur les données du fabricant ne sont pas de l'hexadécimal : « pas de l'hexa »"


# --- les catégories (Assigned Numbers : la classe d'un appareil classique, § 2.8 ; l'apparence BLE, § 2.6) -------------

@pytest.mark.parametrize("classe,attendu", [
    # la classe majeure dans les bits 8 à 12, la mineure dans les bits 2 à 7 ; au-dessus, les services
    (0x5A020C, "téléphone"),            # téléphone, mineure 3 : smartphone
    (0x7A0204, "téléphone"),            # mineure 1 : cellulaire
    (0x10010C, "ordinateur portable"),  # ordinateur, mineure 3 : portable
    (0x100104, "ordinateur"),           # mineure 1 : de bureau
    (0x000300, "point d'accès réseau"),
    (0x240404, "casque micro"),         # audio et vidéo, mineure 1 : wearable headset
    (0x240408, "kit mains libres"),     # mineure 2
    (0x24040C, "audio ou vidéo"),       # mineure 3 : réservée
    (0x240414, "haut-parleur"),         # mineure 5 : loudspeaker
    (0x240418, "casque"),               # mineure 6 : headphones
    (0x200420, "autoradio"),            # mineure 8 : car audio
    (0x002540, "clavier"),              # périphérique : les bits 6 et 7 disent clavier, pointage
    (0x002580, "souris"),
    (0x0025C0, "clavier et souris"),
    (0x000680, "imprimante"),           # imagerie : des bits, l'imprimante au bit 7
    (0x000620, "appareil photo"),       # bit 5
    (0x00060C, "imagerie"),             # aucun
    (0x000704, "montre"),               # objet porté, mineure 1 : wristwatch
    (0x000804, "jouet"),
    (0x000900, "appareil de santé"),
    (0x000000, ""),                     # divers
    (0x001F00, ""),                     # non classé
])
def test_categorie_d_une_classe(banc, classe, attendu):
    assert un(banc, f"classe {classe:#x}") == attendu


@pytest.mark.parametrize("apparence,attendu", [
    # la catégorie dans les bits 6 à 15, la sous-catégorie dans les bits 0 à 5
    (0x0040, "téléphone"),
    (0x0080, "ordinateur"),
    (0x00C0, "montre"),
    (0x00C1, "montre"),                 # sous-catégorie 1 : de sport
    (0x0100, "horloge"),
    (0x0180, "télécommande"),
    (0x0200, "balise"),                 # catégorie 8 : tag
    (0x0240, "porte-clés"),
    (0x0340, "cardiofréquencemètre"),
    (0x03C1, "clavier"),                # HID : la sous-catégorie dit le périphérique
    (0x03C2, "souris"),
    (0x03C4, "manette"),
    (0x0841, "haut-parleur"),           # audio sink, 1 : enceinte
    (0x0941, "écouteurs"),              # wearable audio device, 1 : earbud
    (0x0942, "casque micro"),           # 2 : headset
    (0x0A40, "aide auditive"),
    (0x0A80, "console de jeu"),
    (0x0C40, "oxymètre"),
    (0x0000, ""),
    (0xFFC0, ""),                       # une catégorie inconnue
])
def test_categorie_d_une_apparence(banc, apparence, attendu):
    assert un(banc, f"apparence {apparence:#x}") == attendu


# --- D-Bus : signatures, chemins, messages ---------------------------------------------------------------------------------

@pytest.mark.parametrize("signature,valide", [
    ("", 1), ("a{sv}", 1), ("oa{sa{sv}}", 1), ("a(yay)", 1), ("(i(sv)ad)", 1), ("v", 1), ("a{qv}", 1),
    ("a", 0), ("a{vs}", 0), ("{sv}", 0), ("a{sv", 0), ("(", 0), ("()", 0), ("a{s}", 0), ("a{svv}", 0), ("z", 0),
    ("a" * 33 + "y", 0), ("(" * 33 + "y" + ")" * 33, 0), ("a" * 32 + "y", 1),
])
def test_signatures(banc, signature, valide):
    assert un(banc, "signature " + signature) == str(valide)


@pytest.mark.parametrize("chemin,valide", [
    ("/", 1), ("/org/bluez/hci0", 1), ("/org/bluez/hci0/dev_C0_FF_EE_00_00_01", 1),
    ("", 0), ("org", 0), ("/org/", 0), ("//org", 0), ("/org//bluez", 0), ("/org/blu-ez", 0), ("/org/é", 0),
])
def test_chemins(banc, chemin, valide):
    assert un(banc, "chemin " + chemin) == str(valide)


def test_aller_retour(banc):
    """Chaque message d'essai (tous les types, leurs bornes, des conteneurs imbriqués, des tableaux vides), encodé en petit
    et en gros boutisme, se relit à l'identique."""
    assert un(banc, "aller-retour") == "18"


def signal(signature, corps, **champs):
    """Un signal encodé par le faux BlueZ (son propre encodeur, écrit à part)."""
    import faux_bluez
    f = dict(path="/essai/x", interface="org.essai.X", member="Sig")
    f.update(champs)
    return bytearray(faux_bluez.encode(4, 1, signature, corps, **{k: v for k, v in f.items() if v is not None}))


def abime(m, ou, octet):
    m[ou] = octet
    return m


def remplace(m, avant, apres):
    i = m.index(avant)
    m[i:i + len(avant)] = apres
    return m


@pytest.mark.parametrize("message,attendu", [
    (abime(signal("yu", (255, 7)), -7, 1), "bourrage non nul"),
    (abime(signal("s", ("abc",)), -1, ord("x")), "chaîne non terminée"),
    (signal("s", ("a\x00b",)), "caractère nul dans une chaîne"),
    (remplace(signal("s", ("abc",)), b"abc", b"\xffbc"), "chaîne qui n'est pas de l'UTF-8"),
    (remplace(signal("s", ("abc",)), b"abc", b"\xc1\xa1c"), "chaîne qui n'est pas de l'UTF-8"),           # « a » sur deux octets
    (remplace(signal("s", ("abc",)), b"abc", b"\xed\xa0\x80"), "chaîne qui n'est pas de l'UTF-8"),       # un demi-code UTF-16
    (remplace(signal("s", ("abcd",)), b"abcd", b"\xf4\x90\x80\x80"), "chaîne qui n'est pas de l'UTF-8"),   # au-delà de U+10FFFF
    (abime(signal("b", (True,)), -4, 2), "booléen qui n'est ni 0 ni 1"),
    (remplace(signal("y", (1,)), b"\x01y\x00", b"\x01u\x00"), "tronqué"),                # la signature dit plus que le corps
    (remplace(signal("y", (1,)), b"\x01y\x00", b"\x01z\x00"), "signature invalide"),
    (remplace(signal("y", (1,)), b"/essai/x", b"/essai/-"), "chemin d'objet invalide"),
    (abime(signal("ai", ([1, 2],)), -12, 6), "élément de tableau qui déborde"),
    (signal("y", (1,), member=None), "signal sans chemin, interface ou nom"),
    (signal("y", (1,), interface=None), "signal sans chemin, interface ou nom"),
    (abime(signal("y", (1,)), 1, 0), "type de message nul"),
    (abime(signal("y", (1,)), 3, 2), "version du protocole inconnue"),
    (abime(signal("y", (1,)), 0, ord("x")), "boutisme inconnu"),
    (abime(signal("y", (1,)), 8, 0), "numéro de série nul"),
])
def test_messages_refuses(banc, message, attendu):
    """Un message mal formé est refusé, pas lu de travers."""
    assert un(banc, "decode " + signal("yu", (255, 7)).hex()) == '4 /essai/x org.essai.X Sig {"type":"yu","data":[255,7]}'
    assert un(banc, "decode " + message.hex()) == "erreur message D-Bus invalide : " + attendu


def test_messages_toleres(banc):
    """Le dbus-daemon vérifie les noms (d'interface, de méthode, de service) de tout ce qu'il transmet ; le transport n'en
    refait pas la grammaire. Une longueur qui dépasse le message est vue avant tout. Les caractères de commande et les
    non-caractères d'Unicode sont de l'UTF-8 valide."""
    assert un(banc, "decode " + remplace(signal("y", (1,)), b"org.essai.X", b"org-essai.X").hex()).startswith("4 /essai/x org-essai.X Sig")
    assert un(banc, "decode " + signal("s", ("\x01\ufffe\U0010ffffé",)).hex()).endswith('{"type":"s","data":["\\u0001\ufffe\U0010ffffé"]}')
    assert un(banc, "decode " + abime(signal("yu", (255, 7)), 4, 200).hex()) == "erreur longueur 288 pour 96 octets"


# --- le bus et BlueZ (le faux) ----------------------------------------------------------------------------------------------

class Bus:
    """Un dbus-daemon privé, à une adresse donnée (« unix:path=… » ou « unix:abstract=… »)."""

    def __init__(self, adresse):
        self.p = subprocess.Popen(["dbus-daemon", "--session", "--address=" + adresse, "--nofork", "--print-address=1"], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True)
        self.address = self.p.stdout.readline().strip()
        assert self.address.startswith("unix:"), self.p.stderr.read()
        self.env = dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=self.address)

    def stop(self):
        self.p.terminate()
        self.p.wait(timeout=10)


def a_le_bus():
    if not shutil.which("dbus-daemon"):
        pytest.skip("dbus-daemon absent")


@pytest.fixture
def bus(tmp_path):
    a_le_bus()
    d = tmp_path / "bus"
    d.mkdir()
    b = Bus(f"unix:path={d}/sock")
    yield b
    b.stop()


class Bluez:
    """Le faux BlueZ, sur un bus, d'après une scène ; son journal."""

    def __init__(self, bus_, d, scene_):
        self.d = d
        (d / "scene.json").write_text(json.dumps(scene_), encoding="utf-8")
        self.path = d / "journal.txt"
        self.p = subprocess.Popen([sys.executable, FAUX, str(d / "scene.json"), str(self.path)], env=bus_.env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True)
        fin = time.monotonic() + 15
        while time.monotonic() < fin and "prêt" not in self.lire():
            assert self.p.poll() is None, self.p.stdout.read()
            time.sleep(0.05)
        assert "prêt" in self.lire()

    def lire(self):
        return self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []

    def journal(self):
        """Le journal, une fois que le faux a vu partir les clients (le départ d'un client lui arrive après lui)."""
        avant, stable = None, time.monotonic()
        while time.monotonic() - stable < 0.4:
            lignes = self.lire()
            if lignes != avant:
                avant, stable = lignes, time.monotonic()
            time.sleep(0.05)
        return avant

    def stop(self):
        self.p.terminate()
        self.p.wait(timeout=10)


@pytest.fixture
def bluez(bus, tmp_path):
    lances = []

    def lance_(scene_):
        d = tmp_path / f"faux{len(lances)}"
        d.mkdir()
        f = Bluez(bus, d, scene_)
        lances.append(f)
        return f
    yield lance_
    for f in lances:
        f.stop()


def discipline(lignes):
    """Aucune faute : chaque recherche lancée arrêtée, aucun StopDiscovery de trop ; et chaque client parti."""
    assert not [x for x in lignes if x.startswith("FAUTE")], lignes
    assert lignes.count("appel StartDiscovery") >= lignes.count("appel StopDiscovery"), lignes


HCI0 = {"path": "/org/bluez/hci0", "props": {"Address": "00:1A:7D:DA:71:13", "Name": "poste", "Alias": "poste", "Powered": True, "Discovering": False,
                                              "PowerState": "on"}}
BEACON = "0215f7826da64fa24e988024bc5b71e0893e0001000ac5"
SCENE = {
    "adapters": [HCI0],
    "devices": [
        {"path": "/org/bluez/hci0/dev_11_22_33_44_55_66", "props": {"Address": "11:22:33:44:55:66", "Name": "Casque", "Class": 0x240404, "Paired": True,
                                                                     "Connected": True}},
        {"path": "/org/bluez/hci0/dev_77_88_99_AA_BB_CC", "props": {"Address": "77:88:99:AA:BB:CC", "Name": "Ancien", "Paired": False}},
        {"path": "/org/bluez/hci0/dev_AA_AA_AA_AA_AA_AA", "props": {"Address": "AA:AA:AA:AA:AA:AA", "Name": "Rangé", "Paired": True}},
    ],
    "events": [
        {"t": 0.1, "path": "/org/bluez/hci0/dev_C0_FF_EE_00_00_01",
         "added": {"Address": "C0:FF:EE:00:00:01", "AddressType": "random", "RSSI": -61, "TxPower": -12, "ManufacturerData": {"0x004c": BEACON},
                   "UUIDs": ["0000feaa-0000-1000-8000-00805f9b34fb"]}},
        {"t": 0.2, "path": "/org/bluez/hci0/dev_C0_FF_EE_00_00_01", "changed": {"RSSI": -63}},
        {"t": 0.3, "path": "/org/bluez/hci0/dev_C0_FF_EE_00_00_01", "changed": {"ManufacturerData": {"0x004c": BEACON}}},
        {"t": 0.35, "path": "/org/bluez/hci0/dev_77_88_99_AA_BB_CC", "changed": {"RSSI": -80, "Class": 0x5A020C}},
        {"t": 0.4, "path": "/org/bluez/hci0/dev_C0_FF_EE_00_00_01", "changed": {"RSSI": -59, "Name": "Balise"}},
        {"t": 0.45, "path": "/org/bluez/hci0/dev_AA_AA_AA_AA_AA_AA", "changed": {"Paired": False}},   # rien d'annoncé
        {"t": 0.5, "path": "/org/bluez/hci1/dev_DE_AD_BE_EF_00_00", "added": {"Address": "DE:AD:BE:EF:00:00", "RSSI": -40}},   # un autre adaptateur
    ],
}


def scene(**changes):
    s = copy.deepcopy(SCENE)
    for k, v in changes.items():
        s[k] = v
    return s


def adaptateur(**props):
    a = copy.deepcopy(HCI0)
    a["props"].update(props)
    return a


def appareils(r):
    assert not r.startswith("erreur"), r
    return {d["adresse"]: d for d in json.loads(r)}


def test_sans_bus(banc, tmp_path):
    """Sans bus système : chaque commande le dit, avec les adresses essayées ; une adresse qui n'est pas « unix: » aussi."""
    env = dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={tmp_path}/absent,guid=0123")
    attendu = f"erreur pas de bus système D-Bus ({tmp_path}/absent) : sans lui, pas de BlueZ, le service Bluetooth de Linux"
    r, _ = demande(banc, ["adaptateurs", "recherche |1|tous", "mesure |Balise|1", "annonces |1|"], env)
    assert r == [attendu] * 4
    env["DBUS_SYSTEM_BUS_ADDRESS"] = "tcp:host=localhost,port=1"
    assert un(banc, "adaptateurs", env).startswith("erreur DBUS_SYSTEM_BUS_ADDRESS ne donne aucune adresse « unix: » (« tcp:host=localhost,port=1 »)")
    if not os.path.exists("/run/dbus/system_bus_socket") and not os.path.exists("/var/run/dbus/system_bus_socket"):
        env.pop("DBUS_SYSTEM_BUS_ADDRESS")
        assert un(banc, "adaptateurs", env) == ("erreur pas de bus système D-Bus (/run/dbus/system_bus_socket, /var/run/dbus/system_bus_socket) : "
                                                "sans lui, pas de BlueZ, le service Bluetooth de Linux")


def test_adresses_du_bus(banc, tmp_path):
    """Les adresses de DBUS_SYSTEM_BUS_ADDRESS : la seconde d'une liste, un chemin échappé (%20…), une socket abstraite.
    Sans BlueZ, le bus répond (« Hello ») et c'est BlueZ qui manque."""
    a_le_bus()
    sans_bluez = "erreur BlueZ, le service Bluetooth de Linux, n'est pas lancé (sudo systemctl start bluetooth)"
    d = tmp_path / "bus é x"
    d.mkdir()
    bus_ = Bus("unix:path=" + str(d / "sock").replace("%", "%25").replace(" ", "%20").replace("é", "%c3%a9"))
    try:
        assert "%20" in bus_.address
        env = dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={tmp_path}/absent;{bus_.address}")
        assert un(banc, "adaptateurs", env) == sans_bluez
    finally:
        bus_.stop()
    bus_ = Bus(f"unix:abstract={tmp_path}/abstrait")
    try:
        assert un(banc, "adaptateurs", bus_.env) == sans_bluez
    finally:
        bus_.stop()


def test_sans_bluez(banc, bus):
    r, _ = demande(banc, ["adaptateurs", "recherche |1|tous", "mesure |Balise|1", "annonces |1|"], bus.env)
    assert r == ["erreur BlueZ, le service Bluetooth de Linux, n'est pas lancé (sudo systemctl start bluetooth)"] * 4


def test_aucun_adaptateur(banc, bus, bluez):
    f = bluez(scene(adapters=[]))
    r, _ = demande(banc, ["adaptateurs", "recherche |1|tous"], bus.env)
    assert r == ["[]", "erreur aucun adaptateur Bluetooth (pas de clé ni de carte Bluetooth, ou pas de pilote)"]
    assert "appel StartDiscovery" not in f.journal()


@pytest.mark.parametrize("props,attendu", [
    ({"Powered": False, "PowerState": "off"}, "erreur l'adaptateur hci0 est éteint : allumez-le (bluetoothctl power on)"),
    ({"Powered": False, "PowerState": "off-blocked"}, "erreur l'adaptateur hci0 est bloqué (rfkill : le mode avion ?)"),
])
def test_adaptateur_eteint(banc, bus, bluez, props, attendu):
    f = bluez(scene(adapters=[adaptateur(**props)]))
    r, _ = demande(banc, ["adaptateurs", "recherche |1|tous", "mesure |Balise|1", "annonces |1|"], bus.env)
    assert r == ['[{"nom":"hci0","adresse":"00:1A:7D:DA:71:13"}]'] + [attendu] * 3
    lignes = f.journal()
    assert "appel StartDiscovery" not in lignes and "appel SetDiscoveryFilter" not in " ".join(lignes)
    discipline(lignes)


def test_recherche(banc, bus, bluez):
    """Les appareils vus pendant la durée : ceux qui ont annoncé un RSSI, et un connecté (son RSSI inconnu) ; pas un appareil
    connu qui n'a rien annoncé, ni celui d'un autre adaptateur. Du plus fort au plus faible, leurs types et catégories ; le
    filtre de BlueZ dit le transport et demande chaque annonce (DuplicateData) ; la recherche arrêtée."""
    f = bluez(SCENE)
    r = appareils(un(banc, "recherche |1|tous", bus.env))
    assert list(r) == ["C0:FF:EE:00:00:01", "77:88:99:AA:BB:CC", "11:22:33:44:55:66"]
    assert r["C0:FF:EE:00:00:01"] == {"nom": "Balise", "adresse": "C0:FF:EE:00:00:01", "rssi": -59, "type": "BLE", "categorie": "", "tx": -12,
                                      "classe": 0, "apparence": -1}
    assert r["77:88:99:AA:BB:CC"]["rssi"] == -80 and r["77:88:99:AA:BB:CC"]["type"] == "classique" and r["77:88:99:AA:BB:CC"]["categorie"] == "téléphone"
    assert r["11:22:33:44:55:66"]["rssi"] is None and r["11:22:33:44:55:66"]["categorie"] == "casque micro"
    lignes = f.journal()
    assert lignes[1:] == ["appel GetManagedObjects", "appel SetDiscoveryFilter DuplicateData=1 Transport=auto", "appel StartDiscovery",
                          "appel StopDiscovery", "client parti"]
    discipline(lignes)


@pytest.mark.parametrize("type_,transport", [("classiques", "bredr"), ("BLE", "le")])
def test_recherche_d_un_transport(banc, bus, bluez, type_, transport):
    f = bluez(SCENE)
    r = appareils(un(banc, f"recherche hci0|0.7|{type_}", bus.env))
    assert r
    if type_ == "classiques":
        assert all("classique" in d["type"] for d in r.values())
    else:
        assert r["C0:FF:EE:00:00:01"]["type"] == "BLE"
    assert f"appel SetDiscoveryFilter DuplicateData=1 Transport={transport}" in f.journal()


def test_choix_de_l_adaptateur(banc, bus, bluez):
    """Le premier par défaut ; sinon son numéro, son nom (la casse n'y fait rien) ou son adresse (sous toutes ses formes)."""
    hci1 = {"path": "/org/bluez/hci1", "props": {"Address": "00:1A:7D:DA:71:14", "Powered": True, "Discovering": False}}
    s = scene(adapters=[hci1, HCI0])   # dans le désordre : rangés par chemin
    s["events"].append({"t": 0.55, "path": "/org/bluez/hci1/dev_DE_AD_BE_EF_00_00", "changed": {"RSSI": -41}})
    f = bluez(s)
    lignes = ["adaptateurs"] + [f"recherche {a}|0.7|tous" for a in ("", "0", "1", "hci1", "HCI1", "00-1a-7d-da-71-14", "001A7DDA7114", "2", "hci9")]
    r, _ = demande(banc, lignes, bus.env)
    assert json.loads(r[0]) == [{"nom": "hci0", "adresse": "00:1A:7D:DA:71:13"}, {"nom": "hci1", "adresse": "00:1A:7D:DA:71:14"}]
    sur0, sur1 = {"C0:FF:EE:00:00:01", "77:88:99:AA:BB:CC", "11:22:33:44:55:66"}, {"DE:AD:BE:EF:00:00"}
    assert [set(appareils(x)) for x in r[1:8]] == [sur0, sur0, sur1, sur1, sur1, sur1, sur1]
    assert r[8] == "erreur il n'y a pas d'adaptateur Bluetooth numéro 2 : les numéros vont de 0 à 1"
    assert r[9] == "erreur aucun adaptateur Bluetooth ne s'appelle « hci9 » ; il y a : hci0 (00:1A:7D:DA:71:13), hci1 (00:1A:7D:DA:71:14)"
    discipline(f.journal())


def test_recherche_deja_en_cours(banc, bus, bluez):
    """Un autre programme cherche déjà : les RSSI que BlueZ connaît sont frais, et comptent. Une recherche « déjà en cours »
    (InProgress) n'est pas la nôtre : on l'écoute, on ne l'arrête pas."""
    s = scene(adapters=[adaptateur(Discovering=True)], events=[])
    s["devices"][1]["props"]["RSSI"] = -70
    for erreurs in ({}, {"StartDiscovery": "org.bluez.Error.InProgress"}):
        s["errors"] = erreurs
        f = bluez(s)
        r, _ = demande(banc, ["recherche |0.3|tous", "mesure |Ancien|0.3"], bus.env)
        assert list(appareils(r[0])) == ["77:88:99:AA:BB:CC", "11:22:33:44:55:66"]
        assert json.loads(r[1]) == {"nom": "Ancien", "adresse": "77:88:99:AA:BB:CC", "mesures": [[0, -70]]}
        lignes = f.journal()
        assert lignes.count("appel StopDiscovery") == (0 if erreurs else 2), lignes
        discipline(lignes)
        f.stop()


@pytest.mark.parametrize("erreurs,attendu", [
    ({"StartDiscovery": "org.bluez.Error.NotReady"}, "erreur l'adaptateur hci0 n'est pas prêt (éteint ?)"),
    ({"StartDiscovery": "org.bluez.Error.NotAuthorized"}, "erreur BlueZ refuse la recherche : pas autorisé"),
    ({"StartDiscovery": "org.bluez.Error.NotSupported"}, "erreur l'adaptateur hci0 ne sait pas faire cette recherche"),
    ({"StartDiscovery": "org.bluez.Error.Failed"}, "erreur BlueZ : refusé par la scène"),
    ({"StartDiscovery": "org.bluez.Error.Busy"}, "erreur BlueZ : org.bluez.Error.Busy (refusé par la scène)"),
    ({"SetDiscoveryFilter": "org.bluez.Error.NotReady"}, "erreur l'adaptateur hci0 n'est pas prêt (éteint ?)"),
    ({"GetManagedObjects": "org.freedesktop.DBus.Error.AccessDenied"},
     "erreur le bus système D-Bus refuse l'accès à BlueZ (la règle de /etc/dbus-1/system.d/bluetooth.conf : être du groupe bluetooth ?)"),
])
def test_erreurs_de_bluez(banc, bus, bluez, erreurs, attendu):
    f = bluez(scene(errors=erreurs))
    r, _ = demande(banc, ["recherche |1|tous", "mesure |Balise|1", "annonces |1|"], bus.env)
    assert r == [attendu] * 3
    lignes = f.journal()
    assert "appel StopDiscovery" not in lignes   # rien n'a été lancé
    discipline(lignes)


@pytest.mark.parametrize("erreur,filtres", [
    # un BlueZ d'avant DuplicateData (5.43) : le filtre redemandé sans lui
    ("org.bluez.Error.InvalidArguments", ["DuplicateData=1 Transport=auto", "Transport=auto"]),
    # un BlueZ d'avant le filtre (5.41) : la recherche sans filtre
    ("org.freedesktop.DBus.Error.UnknownMethod", ["DuplicateData=1 Transport=auto"]),
])
def test_bluez_ancien(banc, bus, bluez, erreur, filtres):
    f = bluez(scene(errors={"SetDiscoveryFilter": erreur}))
    assert "C0:FF:EE:00:00:01" in appareils(un(banc, "recherche |0.7|tous", bus.env))
    lignes = f.journal()
    assert [x[len("appel SetDiscoveryFilter "):] for x in lignes if x.startswith("appel SetDiscoveryFilter")] == filtres
    assert lignes.count("appel StartDiscovery") == 1 and lignes.count("appel StopDiscovery") == 1
    discipline(lignes)


def test_bluez_muet(banc, bus, bluez):
    bluez(scene(silent=["GetManagedObjects"]))
    debut = time.monotonic()
    assert un(banc, "recherche |1|tous", bus.env) == "erreur BlueZ ne répond pas (GetManagedObjects)"
    assert 4.5 < time.monotonic() - debut < 8


def test_mesure(banc, bus, bluez):
    """Le RSSI d'un appareil désigné par son nom (qu'il ne dit qu'au bout de 0,4 s), sans égard à la casse, ou par son
    adresse sous toute forme : chaque annonce, à son instant ; une annonce dont seules les données reviennent est une
    mesure (DuplicateData) ; un appareil qu'on n'a pas vu, rien."""
    f = bluez(SCENE)
    r, _ = demande(banc, ["mesure |Balise|1", "mesure hci0|balise|1", "mesure |c0-ff-ee-00-00-01|1", "mesure |C0FFEE000001|1",
                          "mesure |Casque|0.3", "mesure |Inconnu|0.3", "mesure |DE:AD:BE:EF:00:00|0.7"], bus.env)
    for x in r[:4]:
        m = json.loads(x)
        assert (m["nom"], m["adresse"]) == ("Balise", "C0:FF:EE:00:00:01")
        assert [v for _, v in m["mesures"]] == [-61, -63, -63, -59]
        instants = [t for t, _ in m["mesures"]]
        assert instants == sorted(instants) and 0.05 < instants[0] and instants[-1] < 1, instants
    assert json.loads(r[4]) == {"nom": "Casque", "adresse": "11:22:33:44:55:66", "mesures": []}   # connecté, sans RSSI
    assert json.loads(r[5]) == json.loads(r[6]) == {"nom": "", "adresse": "", "mesures": []}
    discipline(f.journal())


def test_annonces(banc, bus, bluez):
    """Les annonces, dans l'ordre où elles arrivent ; le nom, le dernier connu de l'appareil ; celles d'un appareil désigné ;
    rien d'un autre adaptateur, rien d'un changement qui n'est pas une annonce."""
    f = bluez(SCENE)
    r, _ = demande(banc, ["annonces |1|", "annonces 0|1|Balise", "annonces |1|c0:ff:ee:00:00:01", "annonces |1|Ancien", "annonces |1|Inconnu"],
                   bus.env)
    tout = json.loads(r[0])
    assert [(a["adresse"], a["rssi"]) for a in tout] == [("C0:FF:EE:00:00:01", -61), ("C0:FF:EE:00:00:01", -63), ("C0:FF:EE:00:00:01", -63),
                                                         ("77:88:99:AA:BB:CC", -80), ("C0:FF:EE:00:00:01", -59)]
    balise = [a for a in tout if a["adresse"] == "C0:FF:EE:00:00:01"]
    assert {a["nom"] for a in balise} == {"Balise"}
    assert {(a["tx"], a["fabricant"], a["service"], a["uuids"]) for a in balise} == {(-12, "4c00" + BEACON, "", "0000feaa-0000-1000-8000-00805f9b34fb")}
    assert [a["instant"] for a in tout] == sorted(a["instant"] for a in tout)
    assert [a["rssi"] for a in json.loads(r[1])] == [a["rssi"] for a in json.loads(r[2])] == [-61, -63, -63, -59]
    assert [a["nom"] for a in json.loads(r[3])] == ["Ancien"]
    assert json.loads(r[4]) == []
    lignes = f.journal()
    assert lignes.count("appel SetDiscoveryFilter DuplicateData=1 Transport=le") == 5
    discipline(lignes)


def test_durees(banc, bus, bluez):
    """Une durée nulle : la recherche lancée et arrêtée aussitôt. Une durée hors de 0 à 3600 s : refusée, sans rien
    demander à BlueZ."""
    f = bluez(SCENE)
    debut = time.monotonic()
    r, _ = demande(banc, ["recherche |0|tous", "mesure |Balise|0", "annonces |0|"], bus.env)
    assert time.monotonic() - debut < 3
    assert [x.startswith("erreur") for x in r] == [False] * 3
    lignes = f.journal()
    assert lignes.count("appel StopDiscovery") == 3
    discipline(lignes)
    n = len(lignes)
    for duree in ("-1", "3600.5", "nan", "inf", "-inf"):
        r, _ = demande(banc, [f"recherche |{duree}|tous", f"mesure |Balise|{duree}", f"annonces |{duree}|"], bus.env)
        assert r == ["erreur la durée doit être de 0 à 3600 secondes"] * 3, duree
    assert len(f.journal()) == n


def test_sous_asan(bus, bluez, tmp_path):
    """La branche Linux entière, sous ASan et UBSan, contre le faux : aucune faute de mémoire, aucun rapport."""
    exe = compile_(tmp_path, "banc_san", [BANC, CALC], *ASAN)
    env = dict(bus.env, ASAN_OPTIONS="detect_leaks=1")
    lignes = ["adaptateurs", "recherche |0.7|tous", "recherche 0|0.7|classiques", "mesure |Balise|0.7", "annonces |0.7|", "annonces |0.7|Balise",
              "aller-retour"]
    for s in (SCENE, scene(errors={"SetDiscoveryFilter": "org.bluez.Error.InvalidArguments"}), scene(adapters=[adaptateur(Powered=False)])):
        f = bluez(s)
        r, err = demande(exe, lignes, env)
        assert err == "", err[-3000:]
        discipline(f.journal())
        f.stop()


# --- D-Bus contre les outils de référence ----------------------------------------------------------------------------------

def test_messages_ecrits_compares_a_busctl(banc, bus):
    """Les messages d'essai, émis sur le bus : le dbus-daemon les vérifie et les transmet tous, et busctl les lit comme
    nous ; dbus-monitor lit celui que busctl ne sait pas écrire en JSON (un dictionnaire à clés entières)."""
    if not shutil.which("busctl") or not shutil.which("dbus-monitor"):
        pytest.skip("busctl ou dbus-monitor absent")
    mon = subprocess.Popen(["busctl", "--address=" + bus.address, "monitor", "--json=short"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True)
    dm = subprocess.Popen(["dbus-monitor", "--address", bus.address, "interface='org.essai.X'"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True)
    try:
        time.sleep(1.0)
        r = subprocess.run([banc], input="emettre\n", capture_output=True, text=True, timeout=60, env=bus.env)
        assert r.returncode == 0 and r.stdout.splitlines()[-1] == "ok", r.stdout + r.stderr
        time.sleep(1.0)
    finally:
        mon.terminate()
        dm.terminate()
    nous = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
    assert len(nous) == 9
    lus = {}
    for ligne in mon.communicate(timeout=10)[0].splitlines():
        m = json.loads(ligne)
        if m.get("interface") == "org.essai.X":
            p = m.get("payload", {"type": "", "data": []})
            lus[p["type"]] = p
    for n in nous:
        if n["type"] == "a{qv}":
            continue
        assert lus.get(n["type"]) == n, (n, lus.get(n["type"]))
    texte = dm.communicate(timeout=10)[0]
    assert texte.count("member=Sig") == 9
    i = texte.index("uint16 76")
    assert "02 15 00 ff" in texte[i:i + 200] and "uint16 6" in texte[i:]


EMIS = [
    ("a{sv}nqyb(ix)ay", ["2", "RSSI", "n", "-61", "Name", "s", "Balise é", "-32768", "65535", "255", "true", "42", "-9000000000", "3", "1", "2", "255"],
     [{"RSSI": {"type": "n", "data": -61}, "Name": {"type": "s", "data": "Balise é"}}, -32768, 65535, 255, True, [42, -9000000000], [1, 2, 255]]),
    ("tdxaasgo", ["18446744073709551615", "-1.25", "-9223372036854775808", "2", "2", "a", 'b"\\', "0", "a{sv}", "/org/bluez/hci0"],
     [18446744073709551615, -1.25, -9223372036854775808, [["a", 'b"\\'], []], "a{sv}", "/org/bluez/hci0"]),
    ("a{oa{sa{sv}}}", ["1", "/org/bluez/hci0/dev_C0", "1", "org.bluez.Device1", "2", "Address", "s", "C0:FF:EE:00:00:01", "RSSI", "n", "-61"],
     [{"/org/bluez/hci0/dev_C0": {"org.bluez.Device1": {"Address": {"type": "s", "data": "C0:FF:EE:00:00:01"}, "RSSI": {"type": "n", "data": -61}}}}]),
    ("v", ["v", "v", "u", "7"], [{"type": "v", "data": {"type": "v", "data": {"type": "u", "data": 7}}}]),
    ("a(nn)asay", ["2", "-1", "1", "-32768", "32767", "0", "0"], [[[-1, 1], [-32768, 32767]], [], []]),
    ("a{qv}", ["2", "76", "ay", "4", "2", "21", "0", "255", "6", "ay", "0"], [{"76": {"type": "ay", "data": [2, 21, 0, 255]}, "6": {"type": "ay", "data": []}}]),
    ("a{yd}(b(s))", ["1", "3", "0.5", "false", "x\ny"], [{"3": 0.5}, [False, ["x\ny"]]]),
]


def test_messages_lus_compares_a_busctl(banc, bus):
    """Des signaux émis par busctl (d'autres types, d'autres imbrications), relus comme busctl les a écrits."""
    if not shutil.which("busctl"):
        pytest.skip("busctl absent")
    p = subprocess.Popen([banc], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=bus.env)
    p.stdin.write("ecouter 3\n")
    p.stdin.flush()
    assert p.stdout.readline().strip() == "prêt"
    for signature, args, _ in EMIS:
        r = subprocess.run(["busctl", "--address=" + bus.address, "--", "emit", "/essai/x", "org.essai.X", "Sig", signature, *args], capture_output=True,
                           text=True, timeout=30)
        assert r.returncode == 0, r.stderr
    out, err = p.communicate(timeout=30)
    lus = [json.loads(x) for x in out.splitlines() if x.startswith("{")]
    assert lus == [{"type": s, "data": d} for s, _, d in EMIS], (out, err)
    assert out.splitlines()[-1] == "ok"


# --- le GATT, sans système (0.58) ------------------------------------------------------------------------------------------

BASE = "-0000-1000-8000-00805f9b34fb"
NUS_TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"


@pytest.mark.parametrize("texte,attendu", [
    ("2A19", f'00002a19{BASE} 2a19 "Niveau de batterie" "2a19 (Niveau de batterie)"'),
    ("0x180f", f'0000180f{BASE} 180f "Batterie" "180f (Batterie)"'),
    (" 0X2a37 ", f'00002a37{BASE} 2a37 "Mesure de fréquence cardiaque" "2a37 (Mesure de fréquence cardiaque)"'),
    ("0001FFE0", f'0001ffe0{BASE} 0001ffe0 "" "0001ffe0"'),
    ("{6E400003-B5A3-F393-E0A9-E50E24DCCA9E}", f'{NUS_TX} {NUS_TX} "Émission du port série (notifications)" "{NUS_TX} (Émission du port série (notifications))"'),
    ("6e400003b5a3f393e0a9e50e24dcca9e", f'{NUS_TX} {NUS_TX} "Émission du port série (notifications)" "{NUS_TX} (Émission du port série (notifications))"'),
    (f"00002A19{BASE.upper()}", f'00002a19{BASE} 2a19 "Niveau de batterie" "2a19 (Niveau de batterie)"'),
    ("2a1", None), ("2a1g", None), ("", None), ("0x", None), ("6e400003-b5a3-f393-e0a9", None), ("6e400003+b5a3-f393-e0a9-e50e24dcca9e", None),
    ("6e400003-b5a3-f393-e0a9-e50e24dcca9", None), ("12345", None),
])
def test_uuid(banc, texte, attendu):
    """Un UUID court (16 ou 32 bits, complété par la base du Bluetooth) ou entier, avec ou sans tirets, accolades, casse ;
    sa forme courte, son nom, son libellé ; ce qui n'en est pas un."""
    r = un(banc, "uuid " + texte)
    assert r == (attendu or "erreur pas un UUID"), r


def test_proprietes(banc):
    assert demande(banc, ["proprietes 0x1A", "proprietes 0", "proprietes 0xFF", "proprietes 0x24"])[0] == [
        "lecture, écriture, notification", "aucune",
        "lecture, écriture, écriture sans réponse, notification, indication, diffusion, écriture signée, propriétés étendues",
        "écriture sans réponse, indication"]


def cardio_modele(v):
    """La mesure de fréquence cardiaque d'après la spécification du service Heart Rate (écrite ici, à part du C++)."""
    if not v:
        return None
    f = v[0]
    need = 1 + (2 if f & 1 else 1) + (2 if f & 8 else 0)
    if len(v) < need:
        return None
    p = 1
    if f & 1:
        bpm = v[1] | v[2] << 8
        p = 3
    else:
        bpm = v[1]
        p = 2
    contact_mesure = bool(f & 4)
    contact = contact_mesure and bool(f & 2)
    energie = -1
    if f & 8:
        energie = v[p] | v[p + 1] << 8
        p += 2
    rr = []
    if f & 16:
        while p + 1 < len(v):
            rr.append((v[p] | v[p + 1] << 8) / 1024.0)
            p += 2
    return f"{bpm} {int(contact)} {int(contact_mesure)} {energie} [" + ",".join(repr(x) if x != int(x) else str(int(x)) for x in rr) + "]"


@pytest.mark.parametrize("hexa,attendu", [
    ("0048", "72 0 0 -1 []"),
    ("0648", "72 1 1 -1 []"),
    ("0448", "72 0 1 -1 []"),
    ("014801", "328 0 0 -1 []"),
    ("08483412", "72 0 0 4660 []"),
    ("10480004", "72 0 0 -1 [1]"),
    ("1d4801f40100020004ff", "328 0 1 500 [0.5,1]"),   # u16, contact mesuré, énergie, deux RR, un octet de trop ignoré
])
def test_frequence_cardiaque(banc, hexa, attendu):
    assert un(banc, "cardio " + hexa) == attendu == cardio_modele(bytes.fromhex(hexa))


def test_frequence_cardiaque_trop_courte(banc):
    r, _ = demande(banc, ["cardio ", "cardio 01", "cardio 0948", "cardio 08"])
    assert r[0] == "erreur la mesure de fréquence cardiaque est vide : au moins 2 octets (les drapeaux, puis les battements par minute)"
    assert r[1] == "erreur la mesure de fréquence cardiaque est trop courte : 1 octet, il en faut 3 d'après ses drapeaux (0x01)"
    assert r[2] == "erreur la mesure de fréquence cardiaque est trop courte : 2 octets, il en faut 5 d'après ses drapeaux (0x09)"
    assert r[3] == "erreur la mesure de fréquence cardiaque est trop courte : 1 octet, il en faut 4 d'après ses drapeaux (0x08)"


def ieee_modele(v, position, court):
    """Un nombre IEEE 11073-20601 (FLOAT, SFLOAT), d'après la norme : écrit ici, à part du C++."""
    n = 2 if court else 4
    if position + n > len(v):
        return None
    if court:
        raw = v[position] | v[position + 1] << 8
        if raw == 0x07FE:
            return math.inf
        if raw == 0x0802:
            return -math.inf
        if raw in (0x07FF, 0x0800, 0x0801):
            return math.nan
        m, e = raw & 0x0FFF, raw >> 12
        m = m - 0x1000 if m >= 0x0800 else m
        e = e - 16 if e >= 8 else e
    else:
        raw = struct.unpack_from("<I", bytes(v), position)[0]
        if raw == 0x007FFFFE:
            return math.inf
        if raw == 0x00800002:
            return -math.inf
        if raw in (0x007FFFFF, 0x00800000, 0x00800001):
            return math.nan
        m, e = raw & 0xFFFFFF, raw >> 24
        m = m - 0x1000000 if m >= 0x800000 else m
        e = e - 256 if e >= 128 else e
    return m * 10.0 ** e if e >= 0 else m / 10.0 ** (-e)


def nombre(t):
    return float(t.replace("inf", "inf").replace("nan", "nan"))


@pytest.mark.parametrize("hexa,position,court,attendu", [
    ("6d0100ff", 0, False, 36.5), ("006d0100ff", 1, False, 36.5), ("6df1", 0, True, 36.5), ("fbffff02", 0, False, -500.0),
    ("ffff7f00", 0, False, math.nan), ("00008000", 0, False, math.nan), ("01008000", 0, False, math.nan),
    ("feff7f00", 0, False, math.inf), ("02008000", 0, False, -math.inf), ("ff07", 0, True, math.nan), ("0008", 0, True, math.nan),
    ("fe07", 0, True, math.inf), ("0208", 0, True, -math.inf), ("0108", 0, True, math.nan), ("ff0f", 0, True, -1.0),
    ("0000", 0, True, 0.0), ("e8030000", 0, False, 1000.0),
])
def test_ieee_11073(banc, hexa, position, court, attendu):
    r = un(banc, f"ieee {hexa}|{position}|{16 if court else 32}")
    x = nombre(r)
    assert (math.isnan(x) and math.isnan(attendu)) or x == attendu, r
    m = ieee_modele(bytes.fromhex(hexa), position, court)
    assert (math.isnan(m) and math.isnan(attendu)) or m == attendu


def test_ieee_11073_trop_court(banc):
    r, _ = demande(banc, ["ieee 6d0100|0|32", "ieee 6d0100ff|1|32", "ieee 6d|0|16", "ieee |0|16"])
    assert r[0] == "erreur pas assez d'octets pour un nombre IEEE 11073 sur 32 bits à la position 0 : la valeur en a 3"
    assert r[1] == "erreur pas assez d'octets pour un nombre IEEE 11073 sur 32 bits à la position 1 : la valeur en a 4"
    assert r[2] == "erreur pas assez d'octets pour un nombre IEEE 11073 sur 16 bits à la position 0 : la valeur en a 1"
    assert r[3] == "erreur pas assez d'octets pour un nombre IEEE 11073 sur 16 bits à la position 0 : la valeur en a 0"


def test_mesures_au_hasard(banc):
    """Des mesures de fréquence cardiaque et des nombres IEEE 11073 tirés au hasard (des drapeaux, des longueurs, des
    octets quelconques, des valeurs spéciales), comparés au modèle : 4 000 tirages de chaque."""
    rnd = random.Random(58)
    lignes, attendus = [], []
    for _ in range(4000):
        v = bytes(rnd.randrange(256) for _ in range(rnd.randrange(0, 12)))
        if v and rnd.random() < 0.7:
            v = bytes([rnd.choice([0, 1, 4, 6, 8, 9, 16, 17, 22, 25, 31, 255])]) + v[1:]
        lignes.append("cardio " + v.hex())
        attendus.append(cardio_modele(v))
    speciaux16 = [0x07FF, 0x0800, 0x07FE, 0x0802, 0x0801]
    speciaux32 = [0x007FFFFF, 0x00800000, 0x007FFFFE, 0x00800002, 0x00800001]
    for _ in range(4000):
        court = rnd.random() < 0.5
        position = rnd.randrange(0, 4)
        v = bytearray(rnd.randrange(256) for _ in range(rnd.randrange(0, 9)))
        if rnd.random() < 0.2 and len(v) >= position + (2 if court else 4):
            if court:
                struct.pack_into("<H", v, position, rnd.choice(speciaux16))
            else:
                struct.pack_into("<I", v, position, rnd.choice(speciaux32))
        lignes.append(f"ieee {bytes(v).hex()}|{position}|{16 if court else 32}")
        attendus.append(ieee_modele(bytes(v), position, court))
    r, err = demande(banc, lignes, timeout=300)
    for ligne, obtenu, attendu in zip(lignes, r, attendus):
        if attendu is None:
            assert obtenu.startswith("erreur "), (ligne, obtenu)
        elif isinstance(attendu, str):
            assert obtenu == attendu, (ligne, obtenu, attendu)
        else:
            x = nombre(obtenu)
            assert (math.isnan(x) and math.isnan(attendu)) or x == attendu, (ligne, obtenu, attendu)


# --- le GATT, contre le faux BlueZ (0.58) ---------------------------------------------------------------------------------

CARDIO = "/org/bluez/hci0/dev_C0_FF_EE_00_00_02"


def gatt_cardio(**changes):
    g = {"services": [
        {"uuid": "1800", "chars": [{"uuid": "2a00", "flags": ["read"], "value": "43617264696f"}]},
        {"uuid": "180f", "chars": [{"uuid": "2a19", "flags": ["read", "notify"], "value": "57"}]},
        {"uuid": "180d", "chars": [{"uuid": "2a37", "flags": ["notify"], "notifications": [{"t": 0.05, "value": "1648"}, {"t": 0.10, "value": "1649"},
                                                                                                {"t": 0.15, "value": "164a"}]},
                                   {"uuid": "2a39", "flags": ["write"]}, {"uuid": "2a38", "flags": ["read"], "value": "01"}]},
        {"uuid": "6e400001-b5a3-f393-e0a9-e50e24dcca9e", "chars": [
            {"uuid": "6e400002-b5a3-f393-e0a9-e50e24dcca9e", "flags": ["write", "write-without-response"],
             "answers": [{"when": "41540d", "char": NUS_TX, "value": "4f4b"}]},
            {"uuid": NUS_TX, "flags": ["indicate"]}]}]}
    g.update(changes)
    return g


def scene_gatt(connecte=False, gatt=None):
    d = {"path": CARDIO, "props": {"Address": "C0:FF:EE:00:00:02", "Name": "Cardio", "Connected": connecte}, "gatt": gatt or gatt_cardio()}
    return scene(devices=[d], events=[])


def discipline_gatt(lignes):
    assert not [x for x in lignes if x.startswith("FAUTE")], lignes


def test_gatt_connexion(banc, bus, bluez):
    """Se connecter à un appareil connu de BlueZ ; ses caractéristiques, rangées par service et par poignée, leurs noms et
    leurs propriétés ; lire un texte, un octet ; écrire avec réponse, refusé sans réponse ; les notifications, trois valeurs
    dans l'ordre ; lire une caractéristique dont les notifications sont activées ne fait pas de fausse notification (BlueZ
    signale la valeur lue comme un changement) ; les indications d'une caractéristique qui n'a que celles-ci ; une commande
    écrite sur le port série BLE et sa réponse ; se déconnecter : les notifications arrêtées, l'appareil rendu."""
    f = bluez(scene_gatt())
    lignes = ["connecter |cardio|5", "lire 2a00|", "lire 2A19|0x180F", "ecrire 2a39||01|1", "ecrire 2a39||01|0", "attendre 2a37||10",
              "notifier 2a37||1", "attendre 2a37||1000", "attendre 2a37||1000", "notifier 2a19||1", "lire 2a19|", "attendre 2a19||300",
              "attendre 2a37||1000", "attendre 2a37||200", f"notifier {NUS_TX}||1", "ecrire 6e400002-b5a3-f393-e0a9-e50e24dcca9e||41540d|0",
              f"attendre {NUS_TX}||1000", "lire 2a37|", "lire 9999|", "lire 2a38|1800", "notifier 2a00||1", "deconnecter", "lire 2a19|"]
    r, err = demande(banc, lignes, env=bus.env, timeout=60)
    c = json.loads(r[0])
    assert (c["nom"], c["adresse"]) == ("Cardio", "C0:FF:EE:00:00:02"), r[0]
    assert [(x["service"], x["uuid"], x["nom"], x["proprietes"]) for x in c["caracteristiques"]] == [
        ("1800", "2a00", "Nom de l'appareil", "lecture"), ("180f", "2a19", "Niveau de batterie", "lecture, notification"),
        ("180d", "2a37", "Mesure de fréquence cardiaque", "notification"), ("180d", "2a39", "Commande du cardiofréquencemètre", "écriture"),
        ("180d", "2a38", "Position du capteur cardiaque", "lecture"),
        ("6e400001-b5a3-f393-e0a9-e50e24dcca9e", "6e400002-b5a3-f393-e0a9-e50e24dcca9e", "Réception du port série (y écrire)",
         "écriture, écriture sans réponse"),
        ("6e400001-b5a3-f393-e0a9-e50e24dcca9e", NUS_TX, "Émission du port série (notifications)", "indication")], r[0]
    assert r[1:5] == ["43617264696f", "57", "ok", "erreur la caractéristique 2a39 (Commande du cardiofréquencemètre) ne s'écrit qu'avec réponse : "
                                                  "mettez « avec réponse ? » à vrai"], r
    assert r[5] == "erreur les notifications de 2a37 (Mesure de fréquence cardiaque) ne sont pas activées : « Activer les notifications » d'abord"
    assert r[6:13] == ["ok", "1648", "1649", "ok", "57", "rien", "164a"], r
    assert r[13:17] == ["rien", "ok", "ok", "4f4b"], r
    assert r[17] == "erreur la caractéristique 2a37 (Mesure de fréquence cardiaque) ne se lit pas : ses propriétés sont « notification »"
    assert r[18] == "erreur l'appareil « Cardio » n'a pas de caractéristique 9999 : « Lister les caractéristiques » donne les siennes"
    assert r[19] == ("erreur l'appareil « Cardio » n'a pas de caractéristique 2a38 (Position du capteur cardiaque) dans le service 1800 (Accès générique) : "
                     "« Lister les caractéristiques » donne les siennes")
    assert r[20] == "erreur la caractéristique 2a00 (Nom de l'appareil) n'envoie ni notifications ni indications : ses propriétés sont « lecture »"
    assert r[21:] == ["ok", "erreur pas de connexion"], r
    j = f.journal()
    assert "appel WriteValue 2a39 01 request" in j and "appel WriteValue 6e400002-b5a3-f393-e0a9-e50e24dcca9e 41540d command" in j, j
    assert j.count("appel StartNotify 2a37") == 1 and "appel StopNotify 2a37" in j and "appel StopNotify 2a19" in j and f"appel StopNotify {NUS_TX}" in j, j
    assert j.index("appel Disconnect " + CARDIO) > j.index("appel StopNotify 2a37"), j
    assert "appel StartDiscovery" not in j, j
    discipline_gatt(j)


def test_gatt_recherche(banc, bus, bluez):
    """Un appareil que BlueZ ne connaît pas encore : cherché par son nom, la recherche arrêtée avant la connexion ; par une
    adresse jamais vue : « aucun appareil BLE … vu »."""
    s = scene_gatt()
    d = s["devices"].pop()
    s["events"] = [{"t": 0.1, "path": CARDIO, "added": dict(d["props"], AddressType="random", RSSI=-60)}]
    s["gatt"] = {CARDIO: d["gatt"]}
    f = bluez(s)
    r, err = demande(banc, ["connecter |Cardio|5", "lire 2a19|", "deconnecter", "connecter |DE:AD:00:00:00:01|0.4"], env=bus.env, timeout=60)
    assert json.loads(r[0])["adresse"] == "C0:FF:EE:00:00:02" and r[1:3] == ["57", "ok"], r
    assert r[3] == ("erreur aucun appareil BLE « DE:AD:00:00:00:01 » vu en 0.4 s : est-il allumé, à portée, et libre ? (un appareil BLE connecté à "
                    "un téléphone ne s'annonce souvent plus)"), r
    j = f.journal()
    assert j.index("appel StopDiscovery") < j.index("appel Connect " + CARDIO), j
    discipline(j)
    discipline_gatt(j)


@pytest.mark.parametrize("connect,attendu,annule", [
    ({"error": "org.bluez.Error.Failed", "text": "le-connection-abort-by-local"},
     "erreur l'appareil BLE « Cardio » ne répond pas : hors de portée, éteint, ou déjà connecté à un autre appareil ? (BlueZ : le-connection-abort-by-local)", False),
    ({"silent": True}, "erreur l'appareil BLE « Cardio » ne répond pas en 0.5 s : hors de portée, éteint, ou déjà connecté à un autre appareil ?", True),
    ({"error": "org.bluez.Error.NotReady"}, "erreur l'adaptateur hci0 n'est pas prêt (éteint ?)", False),
])
def test_gatt_connexion_refusee(banc, bus, bluez, connect, attendu, annule):
    """Une connexion que BlueZ refuse, ou qui ne vient pas à temps : abandonnée (Disconnect), et le message le dit."""
    f = bluez(scene_gatt(gatt=gatt_cardio(connect=connect)))
    assert un(banc, "connecter |Cardio|0.5", env=bus.env) == attendu
    j = f.journal()
    assert ("appel Disconnect " + CARDIO in j) == annule, j
    discipline_gatt(j)


def test_gatt_services_jamais_lus(banc, bus, bluez):
    f = bluez(scene_gatt(gatt=gatt_cardio(never_resolved=True)))
    assert un(banc, "connecter |Cardio|0.5", env=bus.env) == "erreur les services de l'appareil BLE « Cardio » ne se lisent pas en 0.5 s"
    j = f.journal()
    assert "appel Disconnect " + CARDIO in j, j
    discipline_gatt(j)


def test_gatt_deja_connecte(banc, bus, bluez):
    """Un appareil déjà connecté (par le système, un autre programme) : ni Connect, ni Disconnect ; il le reste."""
    f = bluez(scene_gatt(connecte=True))
    r, _ = demande(banc, ["connecter |C0FFEE000002|2", "lire 2a00|", "notifier 2a37||1", "attendre 2a37||1000", "deconnecter"], env=bus.env)
    assert r[1:] == ["43617264696f", "ok", "1648", "ok"], r
    j = f.journal()
    assert not [x for x in j if x.startswith(("appel Connect", "appel Disconnect"))] and "appel StopNotify 2a37" in j, j
    discipline_gatt(j)


@pytest.mark.parametrize("operation,erreur,attendu", [
    ("lire 2a19|", ("org.bluez.Error.Failed", "Operation failed with ATT error: 0x05"),
     "erreur l'appareil BLE « Cardio » demande un appairage pour lire 2a19 (Niveau de batterie) : appairez-le d'abord (bluetoothctl pair C0:FF:EE:00:00:02), puis reconnectez-le"),
    ("lire 2a19|", ("org.bluez.Error.NotAuthorized", "Not Authorized"),
     "erreur l'appareil BLE « Cardio » demande un appairage pour lire 2a19 (Niveau de batterie) : appairez-le d'abord (bluetoothctl pair C0:FF:EE:00:00:02), puis reconnectez-le"),
    ("lire 2a19|", ("org.bluez.Error.Failed", "Operation failed with ATT error: 0x0e"),
     "erreur l'appareil BLE « Cardio » refuse de lire 2a19 (Niveau de batterie) : erreur improbable (erreur ATT 0x0e)"),
    ("lire 2a19|", ("org.bluez.Error.Failed", "Operation failed with ATT error: 0x14"),
     "erreur l'appareil BLE « Cardio » refuse de lire 2a19 (Niveau de batterie) : erreur (erreur ATT 0x14)"),
    ("lire 2a19|", ("org.bluez.Error.NotPermitted", "Read not permitted"),
     "erreur l'appareil BLE « Cardio » ne permet pas de lire 2a19 (Niveau de batterie) (Read not permitted)"),
    ("lire 2a19|", ("org.bluez.Error.InProgress", "In Progress"), "erreur une autre opération est déjà en cours sur 2a19 (Niveau de batterie) (lire)"),
    ("lire 2a19|", ("org.bluez.Error.Failed", "Not connected"),
     "erreur l'appareil BLE « Cardio » s'est déconnecté (hors de portée, éteint ?) : « Connecter un appareil BLE » le reconnecte"),
    ("ecrire 2a19||00|1", None, None),
])
def test_gatt_refus_de_l_appareil(banc, bus, bluez, operation, erreur, attendu):
    """Ce que BlueZ rend d'un appareil qui refuse, en clair : l'appairage demandé (une erreur ATT 0x05, 0x08, 0x0c, 0x0f, ou
    NotAuthorized), une autre erreur ATT, connue ou non, une opération non permise, déjà en cours, un appareil perdu."""
    g = gatt_cardio()
    if erreur:
        g["services"][1]["chars"][0]["errors"] = {"ReadValue": list(erreur)}
        f = bluez(scene_gatt(gatt=g))
        assert demande(banc, ["connecter |Cardio|2", operation], env=bus.env)[0][1] == attendu
    else:   # une écriture que la caractéristique n'offre pas
        f = bluez(scene_gatt(gatt=g))
        assert demande(banc, ["connecter |Cardio|2", operation], env=bus.env)[0][1] == (
            "erreur la caractéristique 2a19 (Niveau de batterie) ne s'écrit pas : ses propriétés sont « lecture, notification »")
    discipline_gatt(f.journal())


def test_gatt_ecriture_refusee(banc, bus, bluez):
    g = gatt_cardio()
    g["services"][2]["chars"][1]["errors"] = {"WriteValue": ["org.bluez.Error.InvalidValueLength", "Invalid Length"]}
    f = bluez(scene_gatt(gatt=g))
    r, _ = demande(banc, ["connecter |Cardio|2", "ecrire 2a39||0102|1"], env=bus.env)
    assert r[1] == "erreur l'appareil BLE « Cardio » refuse la taille de la valeur (écrire 2a39 (Commande du cardiofréquencemètre))"
    discipline_gatt(f.journal())


def test_gatt_perte(banc, bus, bluez):
    """Un appareil qui se déconnecte de lui-même : les valeurs déjà reçues se prennent encore, puis l'erreur ; une lecture
    aussi. Ni StopNotify d'un appareil perdu, ni faute ; le Disconnect de la connexion qu'on a faite, sans effet."""
    f = bluez(scene_gatt(gatt=gatt_cardio(drop_after=0.4)))
    r, _ = demande(banc, ["connecter |Cardio|2", "notifier 2a37||1", "compter 2a37||600", "attendre 2a37||100", "lire 2a19|", "deconnecter"], env=bus.env)
    assert r[2] == "3 1648 164a", r
    perdu = "erreur l'appareil BLE « Cardio » s'est déconnecté (hors de portée, éteint ?) : « Connecter un appareil BLE » le reconnecte"
    assert r[3:] == [perdu, perdu, "ok"], r
    j = f.journal()
    assert "appel Disconnect " + CARDIO in j and not [x for x in j if x.startswith("appel StopNotify")], j
    discipline_gatt(j)


def test_gatt_file_pleine(banc, bus, bluez):
    """Une rafale de 10 005 notifications, que le programme ne prend pas à mesure : les 10 000 dernières attendent, la plus
    ancienne se perd au-delà. Sous Linux, ce qui n'est pas encore lu attend dans la socket du bus, et une boucle qui prend
    les valeurs à mesure les lit toutes ; ici, la rafale envoyée, une lecture d'une autre caractéristique lit tout ce qui
    la précède avant sa réponse, et range tout d'un coup."""
    g = gatt_cardio()
    g["services"][2]["chars"][0]["notifications"] = [{"t": 0.05, "count": 10005, "prefix": "aa"}]
    f = bluez(scene_gatt(gatt=g))
    r, _ = demande(banc, ["connecter |Cardio|2", "notifier 2a37||1", "patienter 3000", "lire 2a19|", "compter 2a37||0"], env=bus.env, timeout=120)
    assert r[3:] == ["57", "10000 aa0005 aa2714"], r
    discipline_gatt(f.journal())


def test_gatt_programme_qui_abandonne(banc, bus, bluez):
    """Le faux voit un programme qui part sans se déconnecter : ses notifications jamais arrêtées, l'appareil laissé
    connecté (BlueZ, lui, le laisserait)."""
    f = bluez(scene_gatt())
    demande(banc, ["connecter |Cardio|2", "notifier 2a37||1", "abandonner"], env=bus.env)
    j = f.journal()
    assert "FAUTE notifications jamais arrêtées 2a37" in j and "FAUTE appareil laissé connecté " + CARDIO in j, j


@pytest.mark.parametrize("avant,apres,scene_,lignes,attendu", [
    # La déconnexion oubliée : BlueZ laisserait l'appareil connecté.
    ('                bus_.call(kBluez, devicePath_, kDevice1, "Disconnect", "", {}, 5000);\n', "", {}, ["connecter |Cardio|2", "deconnecter"],
     "FAUTE appareil laissé connecté"),
    # Les notifications jamais arrêtées (d'un appareil connecté par un autre : la déconnexion ne les arrêterait pas).
    ('                bus_.call(kBluez, paths_[i], kGattCharacteristic1, "StopNotify", "", {}, 2000);\n', "", {"connecte": True},
     ["connecter |Cardio|2", "notifier 2a37||1", "deconnecter"], "FAUTE notifications jamais arrêtées"),
    # Un appareil connecté par un autre, déconnecté comme si c'était le nôtre.
    ("        if (own_) {   // même perdu", "        if (true) {   // même perdu", {"connecte": True}, ["connecter |Cardio|2", "deconnecter"],
     "FAUTE Disconnect d'un appareil que ce programme n'a pas connecté"),
    # La valeur lue prise pour une notification.
    ("            if (k != echo) route(before[k]);\n", "            (void)echo, route(before[k]);\n", {},
     ["connecter |Cardio|2", "notifier 2a19||1", "lire 2a19|", "attendre 2a19||300"], "\nok 57\nok 57\n"),
])
def test_bluez_gatt_le_faux_voit_ce_qu_on_lui_retire(tmp_path, bus, bluez, avant, apres, scene_, lignes, attendu):
    source = open(TRANSPORT, encoding="utf-8").read()
    assert avant and source.count(avant) == 1, avant
    d = tmp_path / "mutant"
    d.mkdir()
    (d / "bluetooth_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    shutil.copy(os.path.join(RESOURCES, "bluetooth_transport.h"), d / "bluetooth_transport.h")
    exe = compile_(d, "mutant", [BANC, CALC], "-O1", includes=(str(d), RESOURCES))
    f = bluez(scene_gatt(**scene_))
    r = subprocess.run([exe], input="\n".join(lignes) + "\n", capture_output=True, text=True, timeout=60, env=bus.env)
    assert attendu in "\n" + r.stdout + "\n".join(f.journal()) + "\n", (r.stdout, r.stderr, f.journal())


def test_gatt_sous_asan(tmp_path, bus, bluez):
    """La connexion, les opérations, les notifications, une rafale et la perte de l'appareil, sous ASan et UBSan."""
    exe = compile_(tmp_path, "banc_san", [BANC, CALC], *ASAN)
    g = gatt_cardio(drop_after=1.5)
    g["services"][2]["chars"][0]["notifications"] = [{"t": 0.05, "count": 300, "prefix": "bb"}]
    f = bluez(scene_gatt(gatt=g))
    lignes = ["connecter |Cardio|3", "lire 2a00|", "ecrire 2a39||01|1", "notifier 2a37||1", "notifier 2a19||1", "lire 2a19|", "compter 2a37||500",
              "attendre 2a37||2000", "deconnecter"]
    r = subprocess.run([exe], input="\n".join(lignes) + "\n", capture_output=True, text=True, timeout=120, env=bus.env)
    out = r.stdout.splitlines()
    assert r.returncode == 0 and r.stderr == "" and out[6] == "ok 300 bb0000 bb012b" and out[7].startswith("erreur l'appareil BLE « Cardio » s'est déconnecté"), (r.stdout, r.stderr)
    discipline_gatt(f.journal())


# --- la branche Windows, contre le faux ----------------------------------------------------------------------------------

def banc_windows(d, *flags, source=None, name="banc_bluetooth_windows"):
    includes = (os.path.dirname(source), RESOURCES, WINSTUB) if source else (RESOURCES, WINSTUB)
    return compile_(d, name, [os.path.join(HERE, "banc_bluetooth_windows.cpp"), CALC], "-O1", "-g", *flags, includes=includes)


@pytest.fixture(scope="module")
def win(tmp_path_factory):
    return banc_windows(tmp_path_factory.mktemp("banc_bluetooth_windows"), *WARNINGS[:-1])


def lance(exe, *args):
    r = subprocess.run([exe, *args], capture_output=True, timeout=300)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


@pytest.mark.parametrize("partie", ["adaptateurs", "recherche", "mesure", "annonces", "refus", "tardive", "durees", "sansapi", "sanscombase",
                                    "gatt", "gatt_nom", "gatt_refus", "gatt_perte", "gatt_tardive"])
def test_branche_windows(win, partie):
    """adaptateurs : les radios, leur nom (UTF-16) et leur adresse ; aucune. recherche : les appareils classiques (ceux qu'une
    recherche voit, les connectés) et les BLE, leur RSSI, leur nom venu d'une réponse ; le multiple de 1,28 s. mesure : par
    nom et par adresse ; un appareil classique (Windows ne donne pas son RSSI). annonces : les données en sections, l'iBeacon,
    la puissance d'émission. refus : chaque BluetoothError, une classe WinRT absente, un accès refusé. tardive : une annonce
    après remove_Received (l'état partagé lui survit). durees : 0, hors bornes. sansapi, sanscombase : un Windows sans
    BluetoothApis.dll, sans WinRT. gatt (0.58) : la connexion par adresse, la session maintenue, les caractéristiques rangées
    par poignée (sans le service que Windows se réserve), lire sans le cache, un appairage demandé, écrire avec et sans
    réponse, les notifications et les indications, la fermeture et la destruction. gatt_nom : par le nom, une adresse que
    Windows ne connaît qu'une fois entendue, un appareil jamais entendu. gatt_refus : un appareil injoignable puis joignable,
    jamais joignable, Windows muet (l'opération annulée), un Windows trop ancien, sans les interfaces récentes, des arguments
    hors bornes. gatt_perte : les valeurs reçues avant la perte, puis l'erreur. gatt_tardive : une notification après
    remove_ValueChanged. Chaque partie finit par la discipline : toute poignée, toute HSTRING, tout objet COM rendus,
    RoInitialize refermé, les gestionnaires désinscrits, le watcher arrêté ; pour le GATT, chaque appel WinRT sur un fil en
    MTA, aucune opération abandonnée, les descripteurs remis à zéro, la session, les services et l'appareil fermés."""
    code, out, err = lance(win, partie)
    assert code == 0 and err == "", out + err


def test_branche_windows_sous_asan(tmp_path):
    exe = banc_windows(tmp_path, *ASAN[1:], name="banc_win_san")
    for partie in ("tout", "sansapi", "sanscombase"):
        code, out, err = lance(exe, partie)
        assert code == 0 and err == "", out + err[-3000:]


def test_gatt_windows_au_hasard(tmp_path):
    """La branche Windows du GATT contre le faux (0.58), sous ASan et UBSan : 40 appareils tirés au hasard (des services, dont
    ceux que Windows se réserve, des caractéristiques, leurs propriétés, leurs valeurs, des refus, des erreurs ATT, un appareil
    injoignable, des notifications), rendus dans le désordre, et des opérations au hasard ; chaque réponse comparée au modèle
    écrit dans le banc, puis le bilan du faux. La graine change d'une passe à l'autre : un échec la donne."""
    exe = banc_windows(tmp_path, *ASAN[1:], name="banc_win_hasard")
    graine = str(int(time.time()) % 1000000)
    code, out, err = lance(exe, "gatt_hasard", "40", graine)
    assert code == 0 and err == "" and " 0 écarts" in out, (graine, out[-3000:], err[-3000:])


def test_gatt_au_hasard(tmp_path):
    """La connexion GATT tirée au hasard contre le faux BlueZ (0.58, tests/gatt_hasard.py) : 25 appareils et leurs opérations,
    chaque réponse prédite par un modèle écrit à part du C++, le banc sous ASan et UBSan. La graine change d'une passe à
    l'autre : un échec la donne."""
    a_le_bus()
    graine = str(int(time.time()) % 1000000)
    r = subprocess.run([sys.executable, os.path.join(HERE, "gatt_hasard.py"), graine, "25", str(tmp_path)], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0 and " 0 écarts" in r.stdout, (graine, r.stdout[-3000:], r.stderr[-3000:])


@pytest.mark.parametrize("avant,apres,attendu,asan", [
    # Un gestionnaire qui ne se dit pas agile : WinRT le rappellerait par un marshaleur, ou le refuserait.
    ("if (sameGuid(iid, kIidUnknown) || sameGuid(iid, kIidAgile) || sameGuid(", "if (sameGuid(iid, kIidUnknown) || sameGuid(", "n'est pas agile", False),
    # Un gestionnaire qui ne répond pas à l'IID de son délégué.
    (" || sameGuid(iid, kReceived ? kIidReceivedHandler : kIidStoppedHandler)) {", ") {", "l'IID de son délégué", False),
    # L'état partagé sans la référence d'un gestionnaire : une annonce tardive le touche après sa fin.
    ("    explicit EventHandler(Shared* s) : shared_(s) { shared_->retain(); }", "    explicit EventHandler(Shared* s) : shared_(s) {}", "AddressSanitizer",
     True),
    # Le gestionnaire Received jamais désinscrit.
    ("        if (r1 >= 0) w->remove_Received(receivedToken);\n", "", "encore inscrit quand le watcher est rendu", False),
    # Le watcher jamais arrêté.
    ("                w->Stop();\n", "", "jamais été arrêté (Stop)", False),
    # Le nom de la classe (HSTRING) jamais rendu.
    ("        rt.deleteString(name);\n", "", "HSTRING jamais rendue", False),
    # WinRT jamais refermé sur le fil de l'écoute.
    ("        rt->roUninitialize();\n", "", "sans RoUninitialize", False),
    # WinRT ouvert en STA : les événements n'y arriveraient que par sa boucle de messages.
    ("rt->roInitialize(kMultithreaded)", "rt->roInitialize(0)", "pas en MTA", False),
    # Un tampon de données jamais rendu.
    ("                            buffer->Release();\n", "", "objet(s) COM jamais rendus", False),
    # Les sections lues au-delà de leur nombre.
    ("for (std::uint32_t i = 0; i < n && i < 256; ++i) {", "for (std::uint32_t i = 0; i < 256; ++i) {", "GetAt hors des bornes", False),
    # La recherche classique jamais refermée.
    ("    api.findDeviceClose(find);\n", "", "une poignée jamais refermée : recherche-appareil", False),
    # Les radios jamais refermées.
    ("            if (r.handle) CloseHandle(r.handle);\n", "            (void)r;\n", "une poignée jamais refermée : radio", False),
    # La taille des paramètres de recherche, puis celle des informations d'une radio, non dites.
    ("    p.size = sizeof p;\n    p.returnAuthenticated = 1;", "    p.returnAuthenticated = 1;", "BluetoothFindFirstDevice : dwSize faux", False),
    ("            info.size = sizeof info;\n            if (api.radioInfo(", "            if (api.radioInfo(", "BluetoothGetRadioInfo : dwSize faux", False),
    # Une bibliothèque chargée par son seul nom : le dossier du programme passerait avant celui du système.
    ("    return LoadLibraryW(path.c_str());", "    return LoadLibraryW(name);", "sans le chemin du système", False),
    # --- le GATT (0.58)
    # Un gestionnaire ValueChanged qui ne se dit pas agile.
    ("        if (own || sameGuid(iid, kIidAgile) || sameGuid(iid, kIidUnknown)) {", "        if (own || sameGuid(iid, kIidUnknown)) {",
     "ValueChanged : le gestionnaire n'est pas agile", False),
    # La session rendue sans lâcher la connexion.
    ("            session_->put_MaintainConnection(0);\n", "", "rendue avec MaintainConnection vrai", False),
    # L'appareil rendu sans Close.
    ("            Held<Closable> c(asA<Closable>(device_, kIidClosable));\n            if (c) c->Close();\n",
     "            Held<Closable> c(asA<Closable>(device_, kIidClosable));\n", "BluetoothLEDevice rendu sans Close", False),
    # Une lecture dans le cache de Windows : une valeur périmée.
    ("ReadValueWithCacheModeAsync(kUncached, &op)", "ReadValueWithCacheModeAsync(0, &op)", "une valeur lue dans le cache de Windows", False),
    # Le gestionnaire ValueChanged jamais désinscrit.
    ("        rtChars_[i]->remove_ValueChanged(tokens_[i]);\n", "", "gestionnaire ValueChanged jamais désinscrit", False),
    # Une opération qui ne finit pas, abandonnée sans Cancel.
    ("        info->Cancel();\n", "", "sans Cancel", False),
    # Les notifications jamais arrêtées à la fermeture.
    ('                    descriptor(i, 0, "arrêter les notifications", 2000);\n', "", "notifications jamais arrêtées", False),
    # Le fil de la connexion qui ne referme pas WinRT, ou qui l'ouvre en STA.
    ("        rt_.roUninitialize();\n", "", "sans RoUninitialize", False),
    ("rt_.roInitialize(kMultithreaded)", "rt_.roInitialize(0)", "pas en MTA", False),
    # L'état partagé sans la référence d'un gestionnaire : une notification tardive le touche après sa fin.
    ("    GattHandler(GattShared* s, std::size_t index, bool status) : shared_(s), index_(index), status_(status) { shared_->retain(); }",
     "    GattHandler(GattShared* s, std::size_t index, bool status) : shared_(s), index_(index), status_(status) {}", "AddressSanitizer", True),
])
def test_branche_windows_le_faux_voit_ce_qu_on_lui_retire(tmp_path, avant, apres, attendu, asan):
    """Le faux Windows n'est pas complaisant : sans ce qui compte, le banc échoue."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert avant and source.count(avant) == 1, avant
    (tmp_path / "bluetooth_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    shutil.copy(os.path.join(RESOURCES, "bluetooth_transport.h"), tmp_path / "bluetooth_transport.h")
    exe = banc_windows(tmp_path, *(ASAN[1:] if asan else []), source=str(tmp_path / "bluetooth_transport.cpp"), name="mutant")
    code, out, err = lance(exe, "tout")
    assert code != 0 and attendu in out + err, (out + err)[-3000:]


@pytest.mark.parametrize("avant,apres,erreurs,attendu", [
    # La recherche jamais arrêtée : BlueZ la laisserait courir jusqu'au départ du programme.
    ('            bus.call(kBluez, adapterPath, kAdapter1, "StopDiscovery", "", {}, 2000);\n', "", {}, "FAUTE recherche jamais arrêtée"),
    # Un BlueZ ancien, son refus de DuplicateData pris pour un échec.
    ('            if (e.name == "org.bluez.Error.InvalidArguments" && attempt == 0) {', "            if (false) {",
     {"SetDiscoveryFilter": "org.bluez.Error.InvalidArguments"}, "erreur BlueZ : org.bluez.Error.InvalidArguments"),
    # La recherche d'un autre arrêtée comme si c'était la nôtre.
    ("    d.t0 = Clock::now();\n", "    d.started = true;\n    d.t0 = Clock::now();\n", {"StartDiscovery": "org.bluez.Error.InProgress"},
     "FAUTE StopDiscovery sans recherche"),
    # Sans abonnement aux signaux de BlueZ : rien n'est vu.
    ('            d.bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s", {Value::str(r)}, 5000);',
     "            (void)r;", {}, "\nok []\n"),
])
def test_bluez_le_faux_voit_ce_qu_on_lui_retire(tmp_path, bus, bluez, avant, apres, erreurs, attendu):
    """Le faux BlueZ non plus : une précaution retirée du transport s'y voit."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert avant and source.count(avant) == 1, avant
    d = tmp_path / "mutant"
    d.mkdir()
    (d / "bluetooth_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    shutil.copy(os.path.join(RESOURCES, "bluetooth_transport.h"), d / "bluetooth_transport.h")
    exe = compile_(d, "mutant", [BANC, CALC], "-O1", includes=(str(d), RESOURCES))
    f = bluez(scene(errors=erreurs))
    r = subprocess.run([exe], input="recherche |0.7|tous\nannonces |0.7|\n", capture_output=True, text=True, timeout=60, env=bus.env)
    assert attendu in "\n" + r.stdout + "\n".join(f.journal()) + "\n", (r.stdout, r.stderr, f.journal())


# --- au hasard ----------------------------------------------------------------------------------------------------------

def test_au_hasard_sous_asan(tmp_path):
    """Des messages D-Bus valides abîmés (octets changés, coupés, rallongés, longueurs aux limites, dans les deux
    boutismes), des annonces BLE et des données d'iBeacon au hasard, sous ASan et UBSan : refusés ou relus, et relus, ils se
    réécrivent à l'identique. Trois graines de 30 000 tirages."""
    exe = compile_(tmp_path, "fuzz", [os.path.join(HERE, "banc_bluetooth_fuzz.cpp"), CALC], *ASAN)
    env = dict(os.environ, ASAN_OPTIONS="detect_stack_use_after_return=0:max_allocation_size_mb=1024", FUZZ_ENCOURS=str(tmp_path / "encours"))
    for graine in (1, 2, 3):
        r = subprocess.run([exe, str(graine), "30000"], capture_output=True, text=True, timeout=900, env=env)
        assert r.returncode == 0 and f"graine {graine} : 30000 tirages" in r.stdout and r.stderr == "", (graine, r.stdout[-2000:], r.stderr[-3000:])


# --- la compilation -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("compiler", ["g++", "clang++"])
def test_compilation_sans_avertissement(compiler, tmp_path):
    """Le transport et les calculs se compilent sans le moindre avertissement, sous Linux et (contre les en-têtes
    factices) sous Windows ; et après les macros de <windows.h> (min, max, near, far, interface…)."""
    if not shutil.which(compiler):
        pytest.skip(compiler + " absent")
    for source in (TRANSPORT, CALC):
        r = subprocess.run([compiler, "-std=c++17", "-O2", *WARNINGS, "-I", RESOURCES, "-c", "-o", os.devnull, source], capture_output=True, text=True,
                           timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", *WARNINGS, "-D_WIN32=1", "-I", RESOURCES, "-I", WINSTUB, TRANSPORT], capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    avant = tmp_path / "avant.h"
    avant.write_text("".join(f"#include <{h_}>\n" for h_ in ("algorithm", "atomic", "cerrno", "chrono", "cmath", "cstddef", "cstdint", "cstdio", "cstdlib",
                                                              "cstring", "deque", "limits", "map", "memory", "set", "stdexcept", "string", "utility",
                                                              "vector", "fcntl.h", "poll.h", "sys/socket.h", "sys/un.h", "unistd.h")))
    for source in (TRANSPORT, CALC):
        r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", "-I", RESOURCES, "-include", str(avant), "-include",
                            os.path.join(WINSTUB, "macros_hostiles.h"), source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[:4000]


def test_branche_windows_en_32_bits(tmp_path):
    """La disposition des structures de l'API Bluetooth tient en 32 bits comme en 64 : les static_assert le vérifient,
    compilés pour x86 (clang++ -m32), avec la convention __stdcall."""
    if not shutil.which("clang++"):
        pytest.skip("clang++ absent")
    stub = tmp_path / "stub32" / "gnu"
    stub.mkdir(parents=True)
    (stub / "stubs-32.h").write_text("")
    v = sorted(os.listdir("/usr/include/c++"), key=lambda s: [int(x) for x in s.split(".") if x.isdigit()])[-1]
    r = subprocess.run(["clang++", "-m32", "-std=c++17", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-Wno-macro-redefined", "-D_WIN32=1",
                        "-D__stdcall=__attribute__((stdcall))", "-isystem", str(tmp_path / "stub32"), "-isystem", f"/usr/include/c++/{v}",
                        "-isystem", f"/usr/include/x86_64-linux-gnu/c++/{v}", "-isystem", "/usr/include/x86_64-linux-gnu", "-I", RESOURCES, "-I", WINSTUB,
                        TRANSPORT], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
