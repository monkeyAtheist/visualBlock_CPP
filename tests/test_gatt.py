"""La connexion à un appareil BLE dans les VI (0.58) : les sept blocs du groupe « Connexion GATT » et les deux du groupe
« Mesures standard » de la famille Bluetooth ; le fil « appareil BLE », une référence comme une caméra ; les erreurs −19 ;
ce que voit un programme, sans bus système D-Bus (ici, il n'y en a pas) et contre le faux BlueZ (tests/faux_bluez.py, sur
un dbus-daemon privé) ; l'exemple DemoGatt ; le format 41 ; ce que l'analyse refuse d'un appareil BLE.

Le transport (BlueZ sous Linux, WinRT sous Windows, et leurs faux) s'essaie au plus près dans
tests/test_bluetooth_transport.py.

    python3 -m pytest tests/test_gatt.py
"""
import json
import math
import os
import shutil

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_bluetooth import construit, execute, flottant, sans_bus
from test_bluetooth_transport import CARDIO, NUS_TX, bluez, bus, discipline_gatt, gatt_cardio, scene_gatt  # noqa: F401 (bus, bluez : les fixtures)
from test_core import cli, make_project, node, wire
from test_variables import rd, var, wr
from test_web import Plan, essai, lance, valeurs

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)

GATT = ["bt.connect", "bt.characteristics", "bt.read", "bt.write", "bt.notify", "bt.wait", "bt.disconnect"]
MESURES = ["bt.heart_rate", "bt.ieee11073"]
BLOCS = {b["id"]: b for b in _DATA["blocks"]}


def noms(bloc, cote):
    return [p["name"] for p in BLOCS[bloc].get(cote, [])]


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """Deux groupes de plus dans la famille Bluetooth, après les annonces : « Connexion GATT » (sept blocs, dans l'ordre où
    l'on s'en sert) et « Mesures standard » (deux). Chaque bloc demande fl_bluetooth.h, se décrit et dit son erreur (−19),
    sauf « Déconnecter », qui n'en lève jamais ;
    ceux qui parlent à l'appareil attendent ; chacun rend l'appareil qu'il reçoit, sauf « Déconnecter », pour ordonner la
    suite par un fil. Les valeurs sont des octets, dans une chaîne, comme ceux des liaisons."""
    famille = [b for b in _DATA["blocks"] if b["category"] == "Bluetooth"]
    ids = [b["id"] for b in famille]
    assert ids[-len(GATT) - len(MESURES):] == GATT + MESURES
    assert [BLOCS[i]["group"] for i in GATT] == ["Connexion GATT"] * len(GATT) and [BLOCS[i]["group"] for i in MESURES] == ["Mesures standard"] * 2
    for i in GATT + MESURES:
        b = BLOCS[i]
        assert b["includes"] == ['"fl_bluetooth.h"'] and b["description"] and b["keywords"], i
        assert ("(code −19)" in b["description"]) == (i != "bt.disconnect"), i   # déconnecter ne lève jamais d'erreur
        assert all(p["id"] != "interface" for p in b.get("inputs", []) + b.get("outputs", [])), i
        assert len(b["name"]) <= 30, i
    assert [i for i in GATT + MESURES if BLOCS[i].get("waits")] == ["bt.connect", "bt.read", "bt.write", "bt.notify", "bt.wait"]
    assert (noms("bt.connect", "inputs"), noms("bt.connect", "outputs")) == (["adaptateur", "appareil", "délai (ms)"], ["appareil BLE", "nom", "adresse"])
    assert noms("bt.characteristics", "outputs") == ["appareil BLE", "services", "caractéristiques", "noms", "propriétés"]
    assert (noms("bt.read", "inputs"), noms("bt.read", "outputs")) == (["appareil BLE", "caractéristique", "service"], ["appareil BLE", "valeur"])
    assert noms("bt.write", "inputs") == ["appareil BLE", "caractéristique", "valeur", "avec réponse ?", "service"]
    assert noms("bt.notify", "inputs") == ["appareil BLE", "caractéristique", "activer ?", "service"]
    assert (noms("bt.wait", "inputs"), noms("bt.wait", "outputs")) == (["appareil BLE", "caractéristique", "délai (ms)", "service"],
                                                                       ["appareil BLE", "valeur", "reçue ?"])
    assert (noms("bt.disconnect", "inputs"), noms("bt.disconnect", "outputs")) == (["appareil BLE"], [])
    assert noms("bt.heart_rate", "outputs") == ["battements/min", "contact ?", "contact mesuré ?", "énergie (kJ)", "intervalles RR (s)"]
    assert (noms("bt.ieee11073", "inputs"), noms("bt.ieee11073", "outputs")) == (["valeur", "position", "sur 16 bits ?"], ["nombre"])
    for i in ("bt.read", "bt.wait"):
        assert next(p for p in BLOCS[i]["outputs"] if p["id"] == "value")["type"] == "string", i
    assert next(p for p in BLOCS["bt.write"]["inputs"] if p["id"] == "value")["type"] == "string"
    for i in GATT[1:]:
        assert BLOCS[i]["inputs"][0]["type"] == "ble", i
    for i in GATT[:-1]:
        assert BLOCS[i]["outputs"][0]["type"] == "ble", i


# --- les mesures standard ------------------------------------------------------------------------------------------------

def test_mesures_standard(tmp_path):
    """Une mesure de fréquence cardiaque, tous ses champs (« Hexadécimal en octets » l'écrit), et sans les champs
    facultatifs ; une température d'un thermomètre (IEEE 11073 FLOAT à la position 1, après ses drapeaux), un SFLOAT, un NaN,
    un infini négatif."""
    p = Plan()
    octets = lambda h: (p.bloc("bytes.from_hex", text=h), "out")   # noqa: E731
    for nom, hexa in (("complète", "1d4801f40100020004"), ("simple", "0048")):
        c = p.bloc("bt.heart_rate", value=octets(hexa))
        for pin in ("bpm", "contact", "supported", "energy", "rr"):
            p.sortie(f"{nom} {pin}", (c, pin))
    for nom, hexa, position, court in (("température", "006d0100ff", 1, False), ("sfloat", "6df1", 0, True), ("nan", "ffff7f00", 0, False),
                                       ("moins l'infini", "0208", 0, True)):
        p.sortie(nom, (p.bloc("bt.ieee11073", value=octets(hexa), offset=position, short=court), "out"))
    d, exe = construit(tmp_path, p)
    lignes, out = execute(exe)
    v = valeurs(lignes)
    assert [v[f"complète {x}"] for x in ("bpm", "contact", "supported", "energy", "rr")] == ["328", "false", "true", "500", "[0.5, 1]"], out
    assert [v[f"simple {x}"] for x in ("bpm", "contact", "supported", "energy", "rr")] == ["72", "false", "false", "-1", "[]"], out
    assert flottant(v["température"]) == 36.5 and flottant(v["sfloat"]) == 36.5, out
    assert math.isnan(flottant(v["nan"].lower())) and flottant(v["moins l'infini"].lower()) == -math.inf, out
    strict(d)


# --- les erreurs ---------------------------------------------------------------------------------------------------------

def test_erreurs(tmp_path, monkeypatch):
    """Les erreurs des blocs : −19, et le message dit ce qui ne va pas ; sans bus système D-Bus, « Connecter » le dit. Un
    fil « appareil BLE » qui n'a jamais été connecté (une variable jamais écrite) : chaque bloc le dit."""
    monkeypatch.setenv("DBUS_SYSTEM_BUS_ADDRESS", f"unix:path={tmp_path}/absent")
    cas = []

    def un(attendu, construit_):
        plan = Plan(f"p{len(cas)}_")
        construit_(plan)
        cas.append(("-19", attendu, essai(len(cas), plan)))

    un("l'appareil à connecter n'est pas désigné : son adresse (« C0:FF:EE:00:00:01 ») ou son nom", lambda p: p.bloc("bt.connect", device=" "))
    un("le délai de connexion va de 1 à 3600000 ms (une heure), ou −1 pour une heure (pas 0)", lambda p: p.bloc("bt.connect", device="Cardio", timeout=0))
    un("le délai de connexion va de 1 à 3600000 ms (une heure), ou −1 pour une heure (pas -2)", lambda p: p.bloc("bt.connect", device="Cardio", timeout=-2))
    un(f"pas de bus système D-Bus ({tmp_path}/absent) : sans lui, pas de BlueZ, le service Bluetooth de Linux",
       lambda p: p.bloc("bt.connect", device="Cardio", timeout=500))
    un("la mesure de fréquence cardiaque est vide : au moins 2 octets (les drapeaux, puis les battements par minute)", lambda p: p.bloc("bt.heart_rate", value=""))
    un("la position d'un nombre IEEE 11073 ne peut pas être négative (-1)", lambda p: p.bloc("bt.ieee11073", value="abcd", offset=-1))
    un("pas assez d'octets pour un nombre IEEE 11073 sur 32 bits à la position 0 : la valeur en a 2", lambda p: p.bloc("bt.ieee11073", value="ab"))
    nodes = [c[2] for c in cas]
    # un appareil jamais connecté : une variable « appareil BLE » jamais écrite, lue par chaque bloc qui s'en sert
    variables = [var("vb", "capteur", "ble")]
    jamais = []
    for k, (bloc, pins) in enumerate((("bt.characteristics", {}), ("bt.read", {"characteristic": "2a19"}), ("bt.write", {"characteristic": "2a39"}),
                                      ("bt.notify", {"characteristic": "2a37"}), ("bt.wait", {"characteristic": "2a37"}))):
        plan = Plan(f"q{k}_")
        lecture = plan.pose(rd(plan.suivant(), "vb", 0, 0))
        plan.bloc(bloc, ble=(lecture, "out"), **pins)
        jamais.append(essai(len(cas) + k, plan))
    d = make_project(str(tmp_path), {"Main": (nodes + jamais, [], variables)})
    lignes, out = lance(d)
    assert len(lignes) == 2 * (len(cas) + len(jamais)), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    for k in range(len(jamais)):
        i = 2 * (len(cas) + k)
        assert lignes[i:i + 2] == ["-19", "aucun appareil BLE sur ce fil : « Connecter un appareil BLE » en connecte un"] or \
            lignes[i + 1].startswith("aucun appareil BLE sur ce fil"), (k, lignes[i:i + 2])
    strict(d)


# --- contre le faux BlueZ ------------------------------------------------------------------------------------------------

def test_faux_bluez(tmp_path, bus, bluez):
    """Un programme contre le faux BlueZ : se connecter par le nom ; les caractéristiques en tableaux parallèles (UUID
    courts, noms, propriétés) ; lire un nom et la batterie (« Octet ») ; écrire une commande (« Hexadécimal en octets ») et
    un texte sur le port série BLE, dont la réponse arrive en indication ; trois mesures de fréquence cardiaque par
    notification, décodées ; une attente sans valeur (« reçue ? » faux) ; se déconnecter, puis une lecture qui le dit.
    Sans faute pour le faux : les notifications arrêtées, l'appareil rendu."""
    p = Plan()
    c = p.bloc("bt.connect", device="cardio", timeout=3000)
    p.sortie("nom", (c, "name"))
    p.sortie("adresse", (c, "address"))
    l = p.bloc("bt.characteristics", ble=(c, "out"))
    for pin in ("services", "uuids", "names", "properties"):
        p.sortie(pin, (l, pin))
    r1 = p.bloc("bt.read", ble=(l, "out"), characteristic="2a00")
    p.sortie("nom lu", (r1, "value"))
    r2 = p.bloc("bt.read", ble=(r1, "out"), characteristic="2A19", service="0x180f")
    p.sortie("batterie", (p.bloc("bytes.at", bytes=(r2, "value"), index=0), "out"))
    w1 = p.bloc("bt.write", ble=(r2, "out"), characteristic="2a39", value=(p.bloc("bytes.from_hex", text="01"), "out"))
    n1 = p.bloc("bt.notify", ble=(w1, "out"), characteristic=NUS_TX)
    w2 = p.bloc("bt.write", ble=(n1, "out"), characteristic="6e400002-b5a3-f393-e0a9-e50e24dcca9e", value="AT\r", response=False)
    a0 = p.bloc("bt.wait", ble=(w2, "out"), characteristic=NUS_TX, timeout=2000)
    p.sortie("réponse", (a0, "value"))
    n2 = p.bloc("bt.notify", ble=(a0, "out"), characteristic="2a37")
    precedent = (n2, "out")
    for k in range(3):
        a = p.bloc("bt.wait", ble=precedent, characteristic="2a37", timeout=2000)
        p.sortie(f"bpm {k}", (p.bloc("bt.heart_rate", value=(a, "value")), "bpm"))
        p.sortie(f"reçue {k}", (a, "received"))
        precedent = (a, "out")
    a4 = p.bloc("bt.wait", ble=precedent, characteristic="2a37", timeout=150)
    p.sortie("rien", (a4, "value"))
    p.sortie("reçue 3", (a4, "received"))
    nodes, wires, variables = p.vi()
    # dans une gestion d'erreur, de gauche à droite : se déconnecter, puis lire sur le même fil
    apres = Plan("z")
    apres.bloc("bt.disconnect", ble=("e9", "tb"))
    apres.bloc("bt.read", ble=("e9", "tb"), characteristic="2a19")
    t = essai(9, apres)
    t["tunnels"] = [{"id": "tb", "kind": "in", "y": 60}]
    wires.append(wire(99, (a4, "out"), ("e9", "tb")))
    d = make_project(str(tmp_path), {"Main": (nodes + [t], wires, variables)})
    code, out = cli("build", d)
    assert code == 0, out
    f = bluez(scene_gatt())
    lignes, out = execute(os.path.join(d, "build", "bin", "P"), env=bus.env)
    v = valeurs(lignes)
    assert (v["nom"], v["adresse"], v["nom lu"], v["batterie"]) == ("Cardio", "C0:FF:EE:00:00:02", "Cardio", "87"), out
    assert json.loads(v["uuids"]) == ["2a00", "2a19", "2a37", "2a39", "2a38", "6e400002-b5a3-f393-e0a9-e50e24dcca9e", NUS_TX], out
    assert json.loads(v["services"])[:3] == ["1800", "180f", "180d"] and json.loads(v["names"])[2] == "Mesure de fréquence cardiaque", out
    assert json.loads(v["properties"])[1] == "lecture, notification", out
    assert v["réponse"] == "OK", out
    assert [v[f"bpm {k}"] for k in range(3)] == ["72", "73", "74"] and [v[f"reçue {k}"] for k in range(4)] == ["true"] * 3 + ["false"], out
    assert v["rien"] == "", out
    k = lignes.index("-19")
    assert lignes[k:k + 2] == ["-19", "l'appareil BLE « Cardio » est déconnecté : « Connecter un appareil BLE » le reconnecte"], out
    j = f.journal()
    assert "appel WriteValue 2a39 01 request" in j and "appel WriteValue 6e400002-b5a3-f393-e0a9-e50e24dcca9e 41540d command" in j, j
    assert "appel StopNotify 2a37" in j and f"appel StopNotify {NUS_TX}" in j and "appel Disconnect " + CARDIO in j, j
    discipline_gatt(j)


def test_deconnexion_a_la_fin(tmp_path, bus, bluez):
    """Un programme qui ne déconnecte pas son appareil : il se déconnecte quand plus rien ne s'en sert (le fil et ses copies
    disparus), ses notifications arrêtées ; un appareil gardé dans une variable globale, à la fin du programme."""
    p = Plan()
    c = p.bloc("bt.connect", device="Cardio", timeout=3000)
    n = p.bloc("bt.notify", ble=(c, "out"), characteristic="2a37")
    p.sortie("bpm", (p.bloc("bt.heart_rate", value=(p.bloc("bt.wait", ble=(n, "out"), characteristic="2a37", timeout=2000), "value")), "bpm"))
    _, exe = construit(tmp_path / "local", p)
    f = bluez(scene_gatt())
    lignes, out = execute(exe, env=bus.env)
    assert valeurs(lignes)["bpm"] == "72", out
    j = f.journal()
    assert "appel StopNotify 2a37" in j and "appel Disconnect " + CARDIO in j, j
    discipline_gatt(j)
    f.stop()
    # dans une variable globale
    nodes = [node("c", "bt.connect", 0, 0), node("k", "const.string", 0, 0, value="Cardio"), wr("g", "g1", 200, 0)]
    wires = [wire(1, ("k", "out"), ("c", "device")), wire(2, ("c", "out"), ("g", "in"))]
    d = make_project(str(tmp_path / "global"), {"Main": (nodes, wires)}, globals=[{"id": "g1", "name": "capteur", "type": "ble"}])
    code, out = cli("build", d)
    assert code == 0, out
    f2 = bluez(scene_gatt())
    execute(os.path.join(d, "build", "bin", "P"), env=bus.env)
    j = f2.journal()
    assert "appel Disconnect " + CARDIO in j, j
    discipline_gatt(j)


def test_attente_dans_une_tache_arretee(tmp_path, bus, bluez):
    """« Attendre une notification » sans fin (−1), dans une boucle que le programme arrête par son délai : l'attente
    tourne court, « reçue ? » faux. (Le jeton d'arrêt de la tâche, comme pour une caméra.)"""
    p = Plan()
    c = p.bloc("bt.connect", device="Cardio", timeout=3000)
    a = p.bloc("bt.wait", ble=(p.bloc("bt.notify", ble=(c, "out"), characteristic="2a19"), "out"), characteristic="2a19", timeout=300)
    p.sortie("reçue", (a, "received"))
    p.sortie("valeur", (a, "value"))
    _, exe = construit(tmp_path, p)
    f = bluez(scene_gatt())
    lignes, out = execute(exe, env=bus.env)
    assert valeurs(lignes) == {"reçue": "false", "valeur": ""}, out
    discipline_gatt(f.journal())


# --- l'exemple ----------------------------------------------------------------------------------------------------------

def test_demo_gatt(tmp_path, bus, bluez):
    """DemoGatt sans Bluetooth : « En cas d'erreur » dit pourquoi. Contre le faux BlueZ : l'appareil, ses caractéristiques,
    son nom et sa batterie, dix mesures, puis la déconnexion, sans faute."""
    d = tmp_path / "DemoGatt"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoGatt"), d)
    code, out = cli("build", str(d))
    assert code == 0, out
    exe = os.path.join(str(d), "build", "bin", "DemoGatt")
    lignes, out = execute(exe, env=sans_bus(tmp_path))
    v = valeurs(lignes)
    assert list(v) == ["appareil", "caractéristiques", "nom lu", "batterie (%)", "battements/min", "BLE"], out
    assert v["BLE"] == f"pas de mesure : pas de bus système D-Bus ({tmp_path}/absent) : sans lui, pas de BlueZ, le service Bluetooth de Linux", out
    mesures = [{"t": 0.04 * (k + 1), "value": "10%02x%04x" % (70 + k, 0x0400 + k)} for k in range(12)]
    g = gatt_cardio()
    g["services"][2]["chars"][0]["notifications"] = mesures
    f = bluez(scene_gatt(gatt=g))
    lignes, out = execute(exe, env=bus.env)
    v = valeurs(lignes)
    assert v == {"appareil": "Cardio (C0:FF:EE:00:00:02)", "caractéristiques": "7", "nom lu": "Cardio", "batterie (%)": "87",
                 "battements/min": "[70, 71, 72, 73, 74, 75, 76, 77, 78, 79]", "BLE": "dix mesures reçues, puis déconnecté"}, out
    discipline_gatt(f.journal())


# --- le type, l'analyse, le format -----------------------------------------------------------------------------------------

def test_format_41(tmp_path):
    """Enregistré par l'outil, un VI qui a une variable « appareil BLE » passe au format 41 ; un VI qui n'a que les blocs
    garde le format de ce qu'il contient d'autre."""
    nodes = [node("c", "bt.connect", 0, 0), node("k", "const.string", 0, 0, value="Cardio"), node("w", "var", 300, 0, var="v1", access="write")]
    wires = [wire(1, ("k", "out"), ("c", "device")), wire(2, ("c", "out"), ("w", "in"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("v1", "capteur", "ble")]),
                                     "Blocs": ([node("c", "bt.connect", 0, 0), node("d", "bt.disconnect", 300, 0)], [wire(1, ("c", "out"), ("d", "ble"))])})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Blocs"):
            st, data = srv.get(f"/api/vi?project=P&vi={vi}")
            assert st == 200, data
            st, res = srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": data})
            assert st == 200, res
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 41
    with open(os.path.join(d, "Blocs.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] < 41


def test_sous_vi_et_code_genere(tmp_path):
    """Un sous-VI qui reçoit un appareil BLE et le rend : son en-tête l'annonce (class BleDevice), son code inclut
    fl_bluetooth.h ; le tout se compile sans le moindre avertissement, avec g++ et clang++, et après les macros de
    <windows.h>."""
    sous = ([var("e", "appareil", "ble", "in"), var("s", "même appareil", "ble", "out"), var("n", "caractéristiques", "auto", "out")],
            [rd("r", "e", 0, 0), node("l", "bt.characteristics", 200, 0), wr("w", "s", 500, 0), wr("w2", "n", 500, 80), node("t", "arr.size", 400, 80)],
            [wire(1, ("r", "out"), ("l", "ble")), wire(2, ("l", "out"), ("w", "in")), wire(3, ("l", "uuids"), ("t", "a")), wire(4, ("t", "out"), ("w2", "in"))])
    main = ([node("c", "bt.connect", 0, 0), node("k", "const.string", 0, 0, value="Cardio"), node("u", "subvi", 300, 0, vi="Lister"),
             node("d", "bt.disconnect", 600, 0)],
            [wire(1, ("k", "out"), ("c", "device")), wire(2, ("c", "out"), ("u", "e")), wire(3, ("u", "s"), ("d", "ble"))])
    d = make_project(str(tmp_path), {"Main": main, "Lister": (sous[1], sous[2], sous[0])})
    code, out = cli("build", d)
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    entete = open(os.path.join(gen, "vi_Lister.h"), encoding="utf-8").read()
    assert "namespace flrt { class BleDevice; }" in entete and "flrt::BleDevice" in entete, entete
    assert '#include "fl_bluetooth.h"' in open(os.path.join(gen, "vi_Lister.cpp"), encoding="utf-8").read()
    strict(d)


@pytest.mark.parametrize("cas,attendu", [
    ("afficher", "« Afficher » ne prend pas d'appareil BLE : seuls les blocs de la famille Bluetooth s'en servent."),
    ("tableau", "Un appareil BLE ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de la boucle For."),
    ("constante", "La variable globale « capteur » ne peut pas être une constante : un appareil BLE se connecte pendant l'exécution, par "
                  "« Connecter un appareil BLE »."),
])
def test_ce_que_l_analyse_refuse(tmp_path, cas, attendu):
    """Un appareil BLE n'est pas une valeur : « Afficher » ne le prend pas, il ne forme pas de tableau, une variable globale
    constante ne peut pas en être un."""
    globals_ = None
    if cas == "afficher":
        nodes = [node("c", "bt.connect", 0, 0), node("p", "console.print", 300, 0)]
        wires = [wire(1, ("c", "out"), ("p", "x"))]
    elif cas == "tableau":
        boucle = {"id": "l", "type": "for", "x": 0, "y": 0, "w": 500, "h": 200,
                  "tunnels": [{"id": "t", "kind": "out", "y": 40, "mode": "index"}],
                  "frames": [{"nodes": [node("c", "bt.connect", 40, 20)], "wires": [wire(1, ("c", "out"), ("l", "t"))]}]}
        nodes, wires = [node("n", "const.i32", 0, 0, value=2), boucle], [wire(2, ("n", "out"), ("l", "n"))]
    else:
        nodes, wires = [node("k", "const.i32", 0, 0, value=1)], []
        globals_ = [{"id": "g1", "name": "capteur", "type": "ble", "const": True}]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)}, globals=globals_)
    code, out = cli("check", d)
    assert code == 1 and attendu in out, out


def test_champ_et_attribut(tmp_path):
    """Un champ de cluster, un attribut de classe ne peuvent pas être un appareil BLE (pas encore pour l'attribut)."""
    d = make_project(str(tmp_path), {"Main": ([node("k", "const.i32", 0, 0, value=1)], [])})
    types = {"format": 1, "types": [
        {"id": "t1", "kind": "cluster", "name": "Mesure", "fields": [{"id": "f1", "name": "capteur", "type": "ble"}]},
        {"id": "t2", "kind": "class", "name": "Banc", "fields": [{"id": "f1", "name": "capteur", "type": "ble"}]}]}
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump(types, f, ensure_ascii=False)
    code, out = cli("check", d)
    assert code == 1, out
    assert "un appareil BLE ne se range pas dans un cluster, dont les champs sont des valeurs." in out, out
    assert "un appareil BLE n'est pas encore permis comme attribut, qui est une valeur ou un objet." in out, out
