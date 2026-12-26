"""La famille Wi-Fi dans les VI (0.53) : les douze blocs des groupes « Réseaux », « Puissance et lissage » et « Distance et
position » ; leurs calculs, comparés aux formules ; les erreurs −18 ; les réseaux que lit un programme, contre le vrai
noyau (sans Wi-Fi) et contre un faux (tests/faux_nl80211.cpp, mis en tête par LD_PRELOAD) ; l'exemple DemoWifi ; le
CMakeLists.txt du code généré.

Native Wifi, la branche Windows, s'essaie au plus près dans tests/test_wifi_transport.py.

    python3 -m pytest tests/test_wifi.py
"""
import json
import math
import os
import shutil
import subprocess

import pytest

from harness import ROOT
from test_arrays import strict
from test_core import cli, make_project, node, wire
from test_web import Plan, essai, lance, valeurs
from test_wifi_transport import discipline, faux, journal, scene  # noqa: F401 (faux : la fixture du faux noyau)

np = pytest.importorskip("numpy")

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)

FAMILLE = [b for b in _DATA["blocks"] if b["category"] == "Wi-Fi"]
GROUPES = {
    "Réseaux": ["wifi.interfaces", "wifi.scan", "wifi.connection", "wifi.rssi"],
    "Puissance et lissage": ["wifi.dbm_to_mw", "wifi.mw_to_dbm", "wifi.smooth", "wifi.smooth_step"],
    "Distance et position": ["wifi.distance", "wifi.rssi_at", "wifi.calibrate", "wifi.trilaterate"],
}


def flottant(texte):
    return float(texte.replace("−", "-").replace("∞", "inf"))


def tableau(texte):
    return [float(v) if isinstance(v, (int, float)) else float(v.replace("∞", "inf")) for v in json.loads(texte.replace("NaN", '"nan"').replace("nan,", '"nan",'))]


def kf(p, valeurs_):
    """Une constante tableau de flottants."""
    nid = p.suivant()
    p.nodes.append(node(nid, "const.f64_array", 0, 0, value=list(valeurs_)))
    return (nid, "out")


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


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """La famille, entre Son et Bluetooth (0.54) : trois groupes, dans l'ordre de la palette ; chaque bloc demande fl_wifi.h et
    se décrit, et ce qui peut échouer le dit (−18). Les balayages attendent ; les conversions et le modèle valent élément
    par élément. Aucune broche ne s'appelle « interface » (une macro de <windows.h>)."""
    categories = _DATA["categories"]
    assert categories[categories.index("Son") + 1] == "Wi-Fi" and categories[categories.index("Wi-Fi") + 1] == "Bluetooth"
    assert [b["id"] for b in FAMILLE] == [i for g in GROUPES.values() for i in g]
    assert list(dict.fromkeys(b["group"] for b in FAMILLE)) == list(GROUPES)
    for b in FAMILLE:
        assert b["includes"] == ['"fl_wifi.h"'], b["id"]
        assert b["description"] and b["keywords"], b["id"]
        assert ("(code −18)" in b["description"]) == (b["id"] not in ("wifi.dbm_to_mw", "wifi.mw_to_dbm")), b["id"]
        assert all(p["id"] != "interface" for p in b.get("inputs", []) + b.get("outputs", [])), b["id"]
    assert [b["id"] for b in FAMILLE if b.get("waits")] == ["wifi.scan", "wifi.rssi"]
    assert [b["id"] for b in FAMILLE if b.get("map")] == ["wifi.dbm_to_mw", "wifi.mw_to_dbm", "wifi.distance", "wifi.rssi_at"]
    lisser = next(b for b in FAMILLE if b["id"] == "wifi.smooth")
    assert lisser["inputs"][1]["values"] == ["moyenne glissante", "médiane glissante", "exponentielle"]
    balayer = next(b for b in FAMILLE if b["id"] == "wifi.scan")
    assert [p["name"] for p in balayer["outputs"]] == ["noms", "BSSID", "RSSI (dBm)", "canaux", "bandes", "sécurités", "âges (s)"]


def test_chaque_bloc_se_compile(tmp_path):
    """Le code de chaque bloc, tel que le catalogue l'écrit, se compile sans le moindre avertissement avec g++ et
    clang++, et après les macros de <windows.h> : un VI qui les contient tous, câblés au plus simple, et que l'on
    n'exécute pas."""
    nodes = [node("k1", "const.f64_array", 0, 0, value=[1.0, 2.0, 4.0]), node("k2", "const.f64_array", 0, 100, value=[-40.0, -46.0, -52.0])]
    wires = []
    for i, b in enumerate(FAMILLE):
        nid = f"b{i}"
        nodes.append(node(nid, b["id"], 300 + 240 * (i % 4), 40 + 200 * (i // 4)))
        tableaux = [p for p in b.get("inputs", []) if p["type"] == "f64[]"]
        for k, pin in enumerate(tableaux):
            wires.append(wire(f"w{i}{pin['id']}", ("k1" if k != 1 else "k2", "out"), (nid, pin["id"])))
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = cli("build", d)
    assert code == 0, out
    strict(d)


# --- les calculs ---------------------------------------------------------------------------------------------------------

def test_calculs(tmp_path):
    """dBm et mW, sur un tableau et sur un nombre ; le lissage (médiane, moyenne, exponentielle) et son pas à pas (NaN ou
    « recommencer ? » : la mesure) ; le modèle dans les deux sens, sur un nombre et sur un tableau ; le calibrage sur des
    mesures exactes ; la trilatération de distances exactes."""
    p = Plan()
    p.sortie("mW", (p.bloc("wifi.dbm_to_mw", dbm=kf(p, [-30, 0, 20])), "out"))
    p.sortie("dBm", (p.bloc("wifi.mw_to_dbm", mw=0.001), "out"))
    serie = kf(p, [-60, -61, -95, -62, -60])
    for methode in ("médiane glissante", "moyenne glissante", "exponentielle"):
        p.sortie(methode, (p.bloc("wifi.smooth", rssi=serie, method=methode, window=3), "out"))
    p.sortie("pas", (p.bloc("wifi.smooth_step", previous=-60.0, measure=-66.0, restart=False, window=5), "out"))
    p.sortie("pas recommencé", (p.bloc("wifi.smooth_step", previous=-60.0, measure=-66.0, restart=True, window=5), "out"))
    p.sortie("distance", (p.bloc("wifi.distance", rssi=-60.0, at1m=-40.0, n=2.0), "out"))
    p.sortie("distances", (p.bloc("wifi.distance", rssi=kf(p, [-40, -60, -80]), at1m=-40.0, n=2.0), "out"))
    p.sortie("attendu", (p.bloc("wifi.rssi_at", d=10.0, at1m=-40.0, n=2.0), "out"))
    p.sortie("attendus", (p.bloc("wifi.rssi_at", d=kf(p, [1, 100]), at1m=-41.0, n=3.0), "out"))
    m = p.bloc("wifi.calibrate", d=kf(p, [1, 2, 4, 8]), rssi=kf(p, [-40 - 20 * math.log10(x) for x in (1, 2, 4, 8)]))
    for pin in ("at1m", "n", "sigma"):
        p.sortie("modèle " + pin, (m, pin))
    t = p.bloc("wifi.trilaterate", x=kf(p, [0, 10, 0]), y=kf(p, [0, 0, 10]), d=kf(p, [5, math.hypot(7, 4), math.hypot(3, 6)]))
    for pin in ("px", "py", "residual"):
        p.sortie("position " + pin, (t, pin))
    d, exe = construit(tmp_path, p)
    lignes, out = execute(exe)
    v = valeurs(lignes)
    assert np.allclose(json.loads(v["mW"]), [0.001, 1, 100], rtol=1e-14) and flottant(v["dBm"]) == pytest.approx(-30, abs=1e-12), out
    assert json.loads(v["médiane glissante"]) == [-60, -60.5, -61, -62, -62], out
    assert np.allclose(json.loads(v["moyenne glissante"]), [-60, -60.5, -72, -72.66666666666667, -72.33333333333333]), out
    assert np.allclose(json.loads(v["exponentielle"]), [-60, -60.5, -77.75, -69.875, -64.9375]), out
    assert (flottant(v["pas"]), flottant(v["pas recommencé"])) == (pytest.approx(-62), -66), out
    assert flottant(v["distance"]) == pytest.approx(10) and np.allclose(json.loads(v["distances"]), [1, 10, 100]), out
    assert flottant(v["attendu"]) == pytest.approx(-60) and np.allclose(json.loads(v["attendus"]), [-41, -101]), out
    assert (flottant(v["modèle at1m"]), flottant(v["modèle n"]), flottant(v["modèle sigma"])) == (pytest.approx(-40), pytest.approx(2), pytest.approx(0, abs=1e-9)), out
    assert (flottant(v["position px"]), flottant(v["position py"])) == (pytest.approx(3, abs=1e-9), pytest.approx(4, abs=1e-9)), out
    assert flottant(v["position residual"]) < 1e-9, out
    strict(d)


def test_erreurs(tmp_path):
    """Les erreurs d'un bloc Wi-Fi : −18, et le message dit ce qui ne va pas. Ici, sans Wi-Fi : la liste des interfaces est
    vide, sans erreur ; un balayage, la connexion, une mesure le disent."""
    cas = []

    def un(attendu, construit_):
        plan = Plan(f"p{len(cas)}_")
        construit_(plan)
        cas.append(("-18", attendu, essai(len(cas), plan)))

    un("la fenêtre est un nombre de mesures, de 1 à 1 000 000 (ici : 0)", lambda p: p.bloc("wifi.smooth", rssi=kf(p, [-60]), window=0))
    un("méthode de lissage inconnue : « moyenne » (exponentielle, moyenne glissante, médiane glissante)",
       lambda p: p.bloc("wifi.smooth", rssi=kf(p, [-60]), method="moyenne", window=3))
    un("la fenêtre est un nombre de mesures, de 1 à 1 000 000 (ici : -1)", lambda p: p.bloc("wifi.smooth_step", measure=-60.0, window=-1))
    un("l'exposant n doit être un nombre positif : 2 en espace libre, de 2,5 à 4 dans un bâtiment (ici : 0)",
       lambda p: p.bloc("wifi.distance", rssi=-60.0, n=0.0))
    un("la distance doit être positive, en mètres (ici : 0)", lambda p: p.bloc("wifi.rssi_at", d=0.0))
    un("il faut autant de distances que de RSSI (ici : 2 distances et 1 RSSI)", lambda p: p.bloc("wifi.calibrate", d=kf(p, [1, 2]), rssi=kf(p, [-40])))
    un("il faut des mesures à au moins deux distances différentes (ici : 1)", lambda p: p.bloc("wifi.calibrate", d=kf(p, [2, 2]), rssi=kf(p, [-40, -41])))
    un("les points d'accès sont alignés : la position aurait deux solutions",
       lambda p: p.bloc("wifi.trilaterate", x=kf(p, [0, 5, 10]), y=kf(p, [0, 0, 0]), d=kf(p, [3, 3, 3])))
    un("il faut au moins trois points d'accès dont la distance est connue (ici : 2)",
       lambda p: p.bloc("wifi.trilaterate", x=kf(p, [0, 5]), y=kf(p, [0, 1]), d=kf(p, [3, 3])))
    un("le réseau à mesurer n'est pas désigné : son BSSID (« 3c:a6:2f:12:34:56 ») ou son nom", lambda p: p.bloc("wifi.rssi", network=" "))
    sans = "aucune interface Wi-Fi : le noyau n'a pas nl80211 (pas de carte Wi-Fi, ou pas de pilote pour elle)"
    un(sans, lambda p: p.bloc("wifi.scan"))
    un(sans, lambda p: p.bloc("wifi.connection", itf="wlan0"))
    un(sans, lambda p: p.bloc("wifi.rssi", network="Livebox-1234", fresh=False))
    d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
    lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    strict(d)
    p = Plan()
    p.sortie("interfaces", (p.bloc("wifi.interfaces"), "out"))
    _, exe = construit(tmp_path / "liste", p)
    assert valeurs(execute(exe)[0])["interfaces"] == "[]"


# --- contre le faux noyau ------------------------------------------------------------------------------------------------

def test_faux_noyau(tmp_path, faux):
    """Un programme contre le faux noyau : l'interface ; les réseaux, du plus fort au plus faible, en tableaux parallèles ;
    le réseau connecté, son signal et son débit ; le RSSI d'un point d'accès désigné par son BSSID (écrit avec des
    tirets), d'un réseau désigné par son nom (son point d'accès le plus fort), d'un réseau absent (NaN, « trouvé ? »
    faux). Chaque socket est refermée, sans faute."""
    p = Plan()
    p.sortie("interfaces", (p.bloc("wifi.interfaces"), "out"))
    s = p.bloc("wifi.scan", itf="wlan", fresh=True)
    for pin in ("names", "bssids", "rssi", "channels", "bands", "security", "ages"):
        p.sortie(pin, (s, pin))
    c = p.bloc("wifi.connection")
    for pin in ("connected", "name", "bssid", "rssi", "channel", "band", "security", "rate"):
        p.sortie("connexion " + pin, (c, pin))
    for k, reseau in enumerate(("3C-A6-2F-12-34-57", "Livebox-1234", "Inconnu")):
        m = p.bloc("wifi.rssi", network=reseau, fresh=False)
        p.sortie(f"mesure {k}", (m, "rssi"))
        p.sortie(f"trouvé {k}", (m, "found"))
    _, exe = construit(tmp_path, p)
    lignes, out = execute(exe, env=scene(faux, tmp_path))
    v = valeurs(lignes)
    assert json.loads(v["interfaces"]) == ["wlan0"], out
    # Le texte d'un tableau de chaînes garde la barre oblique telle quelle : « Vieux\xff ».
    assert json.loads(v["names"].replace("\\", "\\\\")) == ["Livebox-1234", "Livebox-1234", "Labo", "", "", "Café du coin", "Ancien", "Vieux\\xff", "SansSignal"], out
    assert json.loads(v["bssids"])[:2] == ["3c:a6:2f:12:34:56", "3c:a6:2f:12:34:57"], out
    assert json.loads(v["channels"]) == [6, 100, 1, 36, 3, 1, 14, 11, 149], out
    assert json.loads(v["bands"]) == ["2,4 GHz", "5 GHz", "6 GHz", "5 GHz", "2,4 GHz", "2,4 GHz", "2,4 GHz", "2,4 GHz", "5 GHz"], out
    assert json.loads(v["security"]) == ["WPA2/WPA3", "WPA2/WPA3", "WPA3-Entreprise 192 bits", "WPA2", "WEP", "ouvert", "WPA/WPA2", "WEP", "OWE"], out
    rssi = v["rssi"].strip("[]").split(", ")
    assert [float(x) for x in rssi[:-1]] == [-48, -61.5, -66, -70.25, -75, -80, -85.5, -90] and math.isnan(flottant(rssi[-1].lower())), out
    assert np.allclose(json.loads(v["ages"]), [0.12, 0.3, 0.05, 1, 0.9, 4, 2.5, 1.5, 0.7], atol=0.05), out
    assert (v["connexion connected"], v["connexion name"], v["connexion bssid"]) == ("true", "Livebox-1234", "3c:a6:2f:12:34:56"), out
    assert (flottant(v["connexion rssi"]), v["connexion channel"], v["connexion band"], v["connexion security"]) == (-52, "6", "2,4 GHz", "WPA2/WPA3"), out
    assert flottant(v["connexion rate"]) == pytest.approx(866.7), out
    assert (flottant(v["mesure 0"]), v["trouvé 0"], flottant(v["mesure 1"]), v["trouvé 1"]) == (-61.5, "true", -48, "true"), out
    assert math.isnan(flottant(v["mesure 2"].lower())) and v["trouvé 2"] == "false", out
    j = journal(tmp_path)
    discipline(j)
    assert j.count("requete TRIGGER_SCAN ifindex=3") == 1, j


# --- l'exemple, et le code généré -----------------------------------------------------------------------------------------

def test_demo_wifi(tmp_path, faux):
    """DemoWifi, sans Wi-Fi : le modèle calibré (comme numpy.polyfit), la médiane qui ignore la mesure aberrante, le lissé
    pas à pas de la boucle, les distances, les puissances, la position (près de (5, 4)) ; puis « pas de Wi-Fi », que dit
    « En cas d'erreur ». Contre le faux noyau : l'interface, neuf réseaux, le plus fort et la connexion."""
    d = tmp_path / "DemoWifi"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoWifi"), d)
    code, out = cli("build", str(d))
    assert code == 0, out
    exe = os.path.join(str(d), "build", "bin", "DemoWifi")
    lignes, out = execute(exe)
    v = valeurs(lignes)
    assert list(v) == ["RSSI à 1 m (dBm)", "exposant n", "écart type (dB)", "médiane glissante", "lissé pas à pas (dBm)", "distances (m)",
                       "puissances reçues (mW)", "position x (m)", "position y (m)", "écart (m)", "interfaces", "réseaux vus", "Wi-Fi"], out
    d_cal = np.repeat([1.0, 2.0, 4.0, 8.0], 3)
    r_cal = np.array([-42.2, -40.6, -43.8, -46.7, -47.9, -49.3, -57.1, -56.2, -57.1, -64.8, -63.4, -63.7])
    pente, origine = np.polyfit(np.log10(d_cal), r_cal, 1)
    assert flottant(v["RSSI à 1 m (dBm)"]) == pytest.approx(origine, abs=1e-9) and flottant(v["exposant n"]) == pytest.approx(-pente / 10, abs=1e-9), out
    assert json.loads(v["médiane glissante"]) == [-61.2, -61, -61.2, -61.6, -61.5, -61.5, -61.8, -61.5, -61.5, -61.1], out
    s = math.nan
    for x in [-61.2, -60.8, -62.0, -95.0, -61.5, -60.9, -61.8, -61.1, -62.3, -61.0]:
        s = x if math.isnan(s) else (2 / 3) * s + x / 3
    assert flottant(v["lissé pas à pas (dBm)"]) == pytest.approx(s, abs=1e-9), out
    distances = [10 ** ((origine - r) / (-pente)) for r in (-62.0, -64.0, -59.9)]
    assert np.allclose(json.loads(v["distances (m)"]), distances, rtol=1e-9), out
    assert np.allclose(json.loads(v["puissances reçues (mW)"]), [10 ** (r / 10) for r in (-62.0, -64.0, -59.9)], rtol=1e-12), out
    assert math.hypot(flottant(v["position x (m)"]) - 5, flottant(v["position y (m)"]) - 4) < 0.5 and flottant(v["écart (m)"]) < 0.5, out
    assert (v["interfaces"], v["réseaux vus"]) == ("[]", "0"), out
    assert v["Wi-Fi"] == "pas de Wi-Fi : aucune interface Wi-Fi : le noyau n'a pas nl80211 (pas de carte Wi-Fi, ou pas de pilote pour elle)", out
    lignes, out = execute(exe, env=scene(faux, tmp_path))
    v = valeurs(lignes)
    assert (v["interfaces"], v["réseaux vus"]) == ('["wlan0"]', "9"), out
    assert v["Wi-Fi"] == "le plus fort : « Livebox-1234 », -48 dBm, canal 6 (2,4 GHz), WPA2/WPA3 ; connecté à « Livebox-1234 » (-52 dBm, 867 Mbit/s)", out
    discipline(journal(tmp_path))


def test_cmakelists(tmp_path):
    """Un projet qui se sert du Wi-Fi compile wifi_calc.cpp et wifi_transport.cpp avec lui, sans bibliothèque de plus ;
    un projet qui ne s'en sert pas n'en a rien."""
    p = Plan()
    p.sortie("mW", (p.bloc("wifi.dbm_to_mw", dbm=-30.0), "out"))
    d, _ = construit(tmp_path / "avec", p)
    gen = os.path.join(d, "build", "gen")
    cmake = open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8").read()
    assert "wifi_calc.cpp" in cmake and "wifi_transport.cpp" in cmake, cmake
    assert "Threads" not in cmake and "CMAKE_DL_LIBS" not in cmake and "wlanapi" not in cmake, cmake
    for f in ("fl_wifi.h", "wifi_transport.h", "wifi_calc.cpp", "wifi_transport.cpp"):
        assert os.path.exists(os.path.join(gen, f)), f
    q = Plan()
    q.sortie("x", (q.bloc("num.add", x=1.0, y=2.0), "out"))
    e, _ = construit(tmp_path / "sans", q)
    assert not any(f.startswith(("wifi_", "fl_wifi")) for f in os.listdir(os.path.join(e, "build", "gen")))
