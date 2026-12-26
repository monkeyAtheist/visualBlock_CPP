"""La famille Bluetooth dans les VI (0.54) : les cinq blocs des groupes « Appareils » et « Annonces BLE » ; l'iBeacon lu
par un bloc ; les erreurs −19 ; ce que voit un programme, sans bus système D-Bus (ici, il n'y en a pas) et contre un faux
BlueZ (tests/faux_bluez.py, sur un dbus-daemon privé) ; l'exemple DemoBluetooth ; le CMakeLists.txt du code généré.

Le transport (D-Bus et BlueZ sous Linux ; l'API Bluetooth et WinRT sous Windows) s'essaie au plus près dans
tests/test_bluetooth_transport.py.

    python3 -m pytest tests/test_bluetooth.py
"""
import json
import math
import os
import shutil
import subprocess

import pytest

from harness import ROOT
from test_arrays import strict
from test_bluetooth_transport import SCENE, bluez, bus, discipline  # noqa: F401 (bus, bluez : les fixtures du bus et du faux)
from test_core import cli, make_project, node
from test_web import Plan, essai, lance, valeurs

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)

FAMILLE = [b for b in _DATA["blocks"] if b["category"] == "Bluetooth"]
GROUPES = {
    "Appareils": ["bt.adapters", "bt.scan", "bt.rssi"],
    "Annonces BLE": ["bt.listen", "bt.ibeacon"],
    # la connexion GATT (0.58) : tests/test_gatt.py
    "Connexion GATT": ["bt.connect", "bt.characteristics", "bt.read", "bt.write", "bt.notify", "bt.wait", "bt.disconnect"],
    "Mesures standard": ["bt.heart_rate", "bt.ieee11073"],
}
BEACON = "4c000215f7826da64fa24e988024bc5b71e0893e0001000ac5"


def flottant(texte):
    return float(texte.replace("−", "-").replace("∞", "inf"))


def construit(tmp_path, plan, nom="P"):
    nodes, wires, vs = plan.vi()
    d = make_project(str(tmp_path), {"Main": (nodes, wires, vs)})
    code, out = cli("build", d)
    assert code == 0, out
    return d, os.path.join(d, "build", "bin", nom)


def execute(exe, env=None):
    r = subprocess.run([exe], capture_output=True, timeout=120, env=env)
    out = r.stdout.decode("utf-8") + r.stderr.decode("utf-8")
    assert r.returncode == 0, out
    return r.stdout.decode("utf-8").splitlines(), out


def sans_bus(tmp_path):
    """Un environnement dont le bus système est absent, ce que la machine ait ou non le sien."""
    return dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={tmp_path}/absent")


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """La famille, entre Wi-Fi et Instruments : quatre groupes depuis la 0.58, dans l'ordre de la palette ; chaque bloc
    demande fl_bluetooth.h et se décrit, et dit son erreur (−19), sauf « Déconnecter l'appareil BLE », qui n'en lève jamais.
    Les recherches attendent, et ce qui parle à un appareil connecté. Aucune broche ne s'appelle « interface » (une macro
    de <windows.h>)."""
    categories = _DATA["categories"]
    assert categories[categories.index("Wi-Fi") + 1] == "Bluetooth" and categories[categories.index("Bluetooth") + 1] == "Instruments"
    assert [b["id"] for b in FAMILLE] == [i for g in GROUPES.values() for i in g]
    assert list(dict.fromkeys(b["group"] for b in FAMILLE)) == list(GROUPES)
    for b in FAMILLE:
        assert b["includes"] == ['"fl_bluetooth.h"'], b["id"]
        assert b["description"] and b["keywords"], b["id"]
        assert ("(code −19)" in b["description"]) == (b["id"] != "bt.disconnect"), b["id"]
        assert all(p["id"] != "interface" for p in b.get("inputs", []) + b.get("outputs", [])), b["id"]
    assert [b["id"] for b in FAMILLE if b.get("waits")] == ["bt.scan", "bt.rssi", "bt.listen", "bt.connect", "bt.read", "bt.write", "bt.notify", "bt.wait"]
    chercher = next(b for b in FAMILLE if b["id"] == "bt.scan")
    assert chercher["inputs"][2]["values"] == ["tous", "classiques", "BLE"]
    assert [p["name"] for p in chercher["outputs"]] == ["noms", "adresses", "RSSI (dBm)", "types", "catégories"]
    mesurer = next(b for b in FAMILLE if b["id"] == "bt.rssi")
    assert [p["name"] for p in mesurer["outputs"]] == ["RSSI (dBm)", "mesures (dBm)", "instants (s)", "trouvé ?", "nom", "adresse"]
    ecouter = next(b for b in FAMILLE if b["id"] == "bt.listen")
    assert [p["name"] for p in ecouter["outputs"]] == ["instants (s)", "adresses", "noms", "RSSI (dBm)", "puissances d'émission (dBm)",
                                                       "données du fabricant", "données de service", "services"]
    ibeacon = next(b for b in FAMILLE if b["id"] == "bt.ibeacon")
    assert [p["name"] for p in ibeacon["outputs"]] == ["iBeacon ?", "UUID", "major", "minor", "puissance à 1 m (dBm)"]


def test_chaque_bloc_se_compile(tmp_path):
    """Le code de chaque bloc, tel que le catalogue l'écrit, se compile sans le moindre avertissement avec g++ et clang++,
    et après les macros de <windows.h> : un VI qui les contient tous, un appareil BLE câblé sur ceux qui en prennent un
    (0.58), et que l'on n'exécute pas."""
    nodes = [node(f"b{i}", b["id"], 40 + 300 * i, 40) for i, b in enumerate(FAMILLE)]
    nodes.append(node("ble", "bt.connect", 40, 300))
    wires = [{"id": f"w{i}", "from": ["ble", "out"], "to": [f"b{i}", "ble"]} for i, b in enumerate(FAMILLE)
             if any(p["type"] == "ble" for p in b.get("inputs", []))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = cli("build", d)
    assert code == 0, out
    strict(d)


# --- l'iBeacon -------------------------------------------------------------------------------------------------------------

def test_ibeacon(tmp_path):
    """Les données d'une balise, avec ou sans l'identifiant d'Apple, parmi d'autres ; des données qui n'en sont pas : faux,
    vide, 0 et NaN. La puissance à 1 m va droit dans « Distance d'après le RSSI » de la famille Wi-Fi."""
    p = Plan()
    for k, donnees in enumerate((BEACON, BEACON[4:], "0600aabb;" + BEACON.upper(), "4c000216", "")):
        b = p.bloc("bt.ibeacon", data=donnees)
        for pin in ("valid", "uuid", "major", "minor", "power"):
            p.sortie(f"{k} {pin}", (b, pin))
    b = p.bloc("bt.ibeacon", data=BEACON)
    p.sortie("distance", (p.bloc("wifi.distance", rssi=-79.0, at1m=(b, "power"), n=2.0), "out"))
    d, exe = construit(tmp_path, p)
    lignes, out = execute(exe)
    v = valeurs(lignes)
    for k in range(3):
        assert (v[f"{k} valid"], v[f"{k} uuid"], v[f"{k} major"], v[f"{k} minor"], flottant(v[f"{k} power"])) == (
            "true", "f7826da6-4fa2-4e98-8024-bc5b71e0893e", "1", "10", -59), out
    for k in (3, 4):
        assert (v[f"{k} valid"], v[f"{k} uuid"], v[f"{k} major"], v[f"{k} minor"]) == ("false", "", "0", "0") and math.isnan(flottant(v[f"{k} power"].lower())), out
    assert flottant(v["distance"]) == pytest.approx(10), out
    strict(d)


# --- les erreurs -------------------------------------------------------------------------------------------------------

def test_erreurs(tmp_path, monkeypatch):
    """Les erreurs d'un bloc Bluetooth : −19, et le message dit ce qui ne va pas. Sans bus système D-Bus, chaque bloc qui
    demande au système le dit, avec l'adresse essayée."""
    monkeypatch.setenv("DBUS_SYSTEM_BUS_ADDRESS", f"unix:path={tmp_path}/absent")
    cas = []

    def un(attendu, construit_):
        plan = Plan(f"p{len(cas)}_")
        construit_(plan)
        cas.append(("-19", attendu, essai(len(cas), plan)))

    un("la durée doit être de 0 à 3600 secondes", lambda p: p.bloc("bt.scan", seconds=-1.0))
    un("la durée doit être de 0 à 3600 secondes", lambda p: p.bloc("bt.listen", seconds=4000.0))
    un("le type de recherche doit être « tous », « classiques » ou « BLE » (pas « aucun »)", lambda p: p.bloc("bt.scan", type="aucun"))
    un("l'appareil à mesurer n'est pas désigné : son adresse (« C0:FF:EE:00:00:01 ») ou son nom", lambda p: p.bloc("bt.rssi", device=" "))
    un("les données du fabricant ne sont pas de l'hexadécimal : « zz »", lambda p: p.bloc("bt.ibeacon", data="zz"))
    sans = f"pas de bus système D-Bus ({tmp_path}/absent) : sans lui, pas de BlueZ, le service Bluetooth de Linux"
    un(sans, lambda p: p.bloc("bt.adapters"))
    un(sans, lambda p: p.bloc("bt.scan", seconds=1.0))
    un(sans, lambda p: p.bloc("bt.rssi", device="Balise", seconds=1.0))
    un(sans, lambda p: p.bloc("bt.listen", seconds=1.0))
    d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
    lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    strict(d)


# --- contre le faux BlueZ ------------------------------------------------------------------------------------------------

def test_faux_bluez(tmp_path, bus, bluez):
    """Un programme contre le faux BlueZ : l'adaptateur ; les appareils vus, du plus fort au plus faible, en tableaux
    parallèles ; le RSSI d'une balise désignée par son nom (qu'elle ne dit qu'au bout d'un moment), ses mesures et leur
    médiane, puis par son adresse ; un appareil absent (NaN, « trouvé ? » faux) ; les annonces, et l'iBeacon que disent les
    données de la première. Chaque recherche est arrêtée, sans faute."""
    p = Plan()
    a = p.bloc("bt.adapters")
    p.sortie("adaptateurs", (a, "names"))
    p.sortie("adresses des adaptateurs", (a, "addresses"))
    s = p.bloc("bt.scan", seconds=0.8)
    for pin in ("names", "addresses", "rssi", "kinds", "categories"):
        p.sortie(pin, (s, pin))
    for k, appareil in enumerate(("balise", "c0-ff-ee-00-00-01", "Inconnu")):
        m = p.bloc("bt.rssi", device=appareil, seconds=0.8)
        for pin in ("rssi", "samples", "times", "found", "name", "address"):
            p.sortie(f"mesure {k} {pin}", (m, pin))
    e = p.bloc("bt.listen", seconds=0.8)
    for pin in ("times", "addresses", "names", "rssi", "tx", "manufacturer", "service", "uuids"):
        p.sortie("annonces " + pin, (e, pin))
    b = p.bloc("bt.ibeacon", data=(p.bloc("arr.index", a=(e, "manufacturer"), i=0), "out"))
    for pin in ("valid", "uuid", "major", "minor", "power"):
        p.sortie("ibeacon " + pin, (b, pin))
    _, exe = construit(tmp_path, p)
    f = bluez(SCENE)
    lignes, out = execute(exe, env=bus.env)
    v = valeurs(lignes)
    assert (json.loads(v["adaptateurs"]), json.loads(v["adresses des adaptateurs"])) == (["hci0"], ["00:1A:7D:DA:71:13"]), out
    assert json.loads(v["names"]) == ["Balise", "Ancien", "Casque"], out
    assert json.loads(v["addresses"]) == ["C0:FF:EE:00:00:01", "77:88:99:AA:BB:CC", "11:22:33:44:55:66"], out
    rssi = v["rssi"].strip("[]").split(", ")
    assert [float(x) for x in rssi[:2]] == [-59, -80] and math.isnan(flottant(rssi[2].lower())), out
    assert json.loads(v["kinds"]) == ["BLE", "classique", "classique"] and json.loads(v["categories"]) == ["", "téléphone", "casque micro"], out
    for k in (0, 1):
        assert flottant(v[f"mesure {k} rssi"]) == -62 and json.loads(v[f"mesure {k} samples"]) == [-61, -63, -63, -59], out
        instants = json.loads(v[f"mesure {k} times"])
        assert len(instants) == 4 and instants == sorted(instants) and 0 < instants[0] < instants[-1] < 0.8, out
        assert (v[f"mesure {k} found"], v[f"mesure {k} name"], v[f"mesure {k} address"]) == ("true", "Balise", "C0:FF:EE:00:00:01"), out
    assert math.isnan(flottant(v["mesure 2 rssi"].lower())) and (v["mesure 2 samples"], v["mesure 2 found"], v["mesure 2 name"]) == ("[]", "false", ""), out
    assert json.loads(v["annonces addresses"]) == ["C0:FF:EE:00:00:01"] * 3 + ["77:88:99:AA:BB:CC", "C0:FF:EE:00:00:01"], out
    assert json.loads(v["annonces names"]) == ["Balise"] * 3 + ["Ancien", "Balise"], out
    assert json.loads(v["annonces rssi"]) == [-61, -63, -63, -80, -59], out
    assert json.loads(v["annonces manufacturer"]) == [BEACON] * 3 + ["", BEACON], out
    assert json.loads(v["annonces uuids"])[0] == "0000feaa-0000-1000-8000-00805f9b34fb", out
    tx = v["annonces tx"].strip("[]").split(", ")
    assert [float(x) for x in tx[:3]] == [-12] * 3 and math.isnan(flottant(tx[3].lower())), out
    assert (v["ibeacon valid"], v["ibeacon uuid"], v["ibeacon major"], v["ibeacon minor"], flottant(v["ibeacon power"])) == (
        "true", "f7826da6-4fa2-4e98-8024-bc5b71e0893e", "1", "10", -59), out
    lignes_ = f.journal()
    assert lignes_.count("appel StartDiscovery") == lignes_.count("appel StopDiscovery") == 5, lignes_
    discipline(lignes_)


# --- l'exemple, et le code généré -----------------------------------------------------------------------------------------

def test_demo_bluetooth(tmp_path, bus, bluez):
    """DemoBluetooth, sans Bluetooth : la balise lue dans ses données, la médiane qui ignore la mesure aberrante, la
    distance (le modèle de la famille Wi-Fi, la puissance à 1 m de la balise pour RSSI à 1 m) et la proximité ; puis
    « pas de Bluetooth », que dit « En cas d'erreur ». Contre le faux BlueZ : l'adaptateur, trois appareils, le plus fort,
    cinq annonces dont quatre iBeacon."""
    d = tmp_path / "DemoBluetooth"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBluetooth"), d)
    code, out = cli("build", str(d))
    assert code == 0, out
    exe = os.path.join(str(d), "build", "bin", "DemoBluetooth")
    lignes, out = execute(exe, env=sans_bus(tmp_path))
    v = valeurs(lignes)
    assert list(v) == ["UUID", "major", "minor", "puissance à 1 m (dBm)", "RSSI médian (dBm)", "distance (m)", "proximité", "adaptateurs",
                       "appareils vus", "Bluetooth", "annonces BLE", "iBeacon entendus"], out
    assert (v["UUID"], v["major"], v["minor"], flottant(v["puissance à 1 m (dBm)"])) == ("5e1b2c3d-4a5b-4c6d-8e7f-90a1b2c3d4e5", "3", "258", -59), out
    serie = [-68.0, -66.0, -69.0, -67.0, -85.0, -68.0, -67.0, -66.0, -69.0, -68.0]
    mediane = float(sorted(serie)[4] + sorted(serie)[5]) / 2
    assert flottant(v["RSSI médian (dBm)"]) == mediane == -68, out
    assert flottant(v["distance (m)"]) == pytest.approx(10 ** ((-59 - mediane) / (10 * 2.2)), rel=1e-12) and v["proximité"] == "proche", out
    assert (v["adaptateurs"], v["appareils vus"], v["annonces BLE"], v["iBeacon entendus"]) == ("[]", "0", "0", "0"), out
    assert v["Bluetooth"] == f"pas de Bluetooth : pas de bus système D-Bus ({tmp_path}/absent) : sans lui, pas de BlueZ, le service Bluetooth de Linux", out
    f = bluez(SCENE)
    lignes, out = execute(exe, env=bus.env)
    v = valeurs(lignes)
    assert (v["adaptateurs"], v["appareils vus"], v["annonces BLE"], v["iBeacon entendus"]) == ('["hci0"]', "3", "5", "4"), out
    assert v["Bluetooth"] == "le plus fort : « Balise » (C0:FF:EE:00:00:01), -59 dBm, BLE, catégorie non dite", out
    discipline(f.journal())


def test_cmakelists(tmp_path):
    """Un projet qui se sert du Bluetooth compile bluetooth_calc.cpp et bluetooth_transport.cpp avec lui, sans bibliothèque
    de plus (ni fil, ni libdbus) ; un projet qui ne s'en sert pas n'en a rien."""
    p = Plan()
    p.sortie("iBeacon", (p.bloc("bt.ibeacon", data=BEACON), "valid"))
    d, _ = construit(tmp_path / "avec", p)
    gen = os.path.join(d, "build", "gen")
    cmake = open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8").read()
    assert "bluetooth_calc.cpp" in cmake and "bluetooth_transport.cpp" in cmake, cmake
    assert "Threads" not in cmake and "CMAKE_DL_LIBS" not in cmake and "dbus" not in cmake.lower(), cmake
    for f in ("fl_bluetooth.h", "bluetooth_transport.h", "bluetooth_calc.cpp", "bluetooth_transport.cpp"):
        assert os.path.exists(os.path.join(gen, f)), f
    q = Plan()
    q.sortie("x", (q.bloc("num.add", x=1.0, y=2.0), "out"))
    e, _ = construit(tmp_path / "sans", q)
    assert not any(f.startswith(("bluetooth_", "fl_bluetooth")) for f in os.listdir(os.path.join(e, "build", "gen")))
