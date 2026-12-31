"""La face-avant d'un VI, dans le cœur (0.59) : ce qu'un VI en enregistre (« panel », le format 42) ; le programme d'un VI
exécuté seul (« --face <VI> » : build/bin/face_<VI>), dont les entrées sont des commandes et les sorties des indicateurs ;
ses valeurs lues et réglées pendant qu'il tourne ; chaque type sur une face-avant ; les variables locales qu'on y pose ; ce
qui n'a pas d'élément, et ce qui ne s'exécute pas seul ; l'exécution depuis l'outil (/api/face/run, /state, /set) ; l'exemple
DemoFaceAvant.

Le serveur local du programme s'essaie au plus près dans tests/test_panel_transport.py.

    python3 -m pytest tests/test_face_avant.py
"""
import json
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import ROOT, Server, ecrit
from test_core import cli, node, program_output, wire
from test_formes_variadiques import somme
from test_panel_transport import OUI, Essai
from test_variables import rd, var, wr

EXEMPLE = os.path.join(ROOT, "examples", "DemoFaceAvant")

TYPES = [
    {"id": "t1", "kind": "enum", "name": "Couleur", "values": [{"id": "v1", "name": "Rouge", "value": 0}, {"id": "v2", "name": "Vert", "value": 5},
                                                             {"id": "v3", "name": "Bleu", "value": -2}]},
    {"id": "t2", "kind": "cluster", "name": "Point", "fields": [{"id": "f1", "name": "x", "type": "f64"}, {"id": "f2", "name": "y", "type": "f64", "default": 1.5}]},
    {"id": "t3", "kind": "cluster", "name": "Relevé", "fields": [
        {"id": "f1", "name": "voie", "type": "string", "default": "U1"}, {"id": "f7", "name": "où", "type": "Point"}, {"id": "f3", "name": "couleur", "type": "Couleur"},
        {"id": "f4", "name": "points", "type": "i32[]"}, {"id": "f5", "name": "matrice", "type": "mat", "default": []}, {"id": "f6", "name": "notes", "type": "dict<string,f64>"}]},
]

# Chaque type qui a un élément : (nom, type, valeur envoyée, valeur relue).
ECHOS = [
    ("b", "bool", True, True), ("i8", "i8", -128, -128), ("u8", "u8", 255, 255), ("i16", "i16", -32768, -32768), ("u16", "u16", 65535, 65535),
    ("i32", "i32", -2 ** 31, -2 ** 31), ("u32", "u32", 2 ** 32 - 1, 2 ** 32 - 1), ("i64", "i64", str(-2 ** 63), str(-2 ** 63)), ("u64", "u64", str(2 ** 64 - 1), str(2 ** 64 - 1)),
    ("f32", "f32", 0.1, 0.1), ("f64", "f64", "NaN", "NaN"), ("s", "string", "été \"x\"\n", "été \"x\"\n"), ("c", "c64", [1.5, -2], [1.5, -2]),
    ("m", "mat", [[1, 2], [3, 4.5]], [[1, 2], [3, 4.5]]), ("af", "f64[]", [1, "Infinity", -0.5], [1, "Infinity", -0.5]), ("as", "string[]", ["a", ""], ["a", ""]),
    ("a2", "i32[][]", [[1, 2], [], [3]], [[1, 2], [], [3]]), ("ab", "bool[]", [True, False], [True, False]),
    ("ds", "dict<string,f64>", {"b": 2, "a": 1}, {"a": 1, "b": 2}), ("di", "dict<i32,string>", {"10": "dix", "-1": "moins"}, {"-1": "moins", "10": "dix"}),
    ("e", "Couleur", -2, -2), ("p", "Point", {"f1": 3}, {"f1": 3, "f2": 1.5}),
    ("r", "Relevé", {"f7": {"f2": 9}, "f3": 5, "f4": [1, 2], "f5": [[1]], "f6": {"k": 0.5}},
     {"f1": "U1", "f7": {"f1": 0, "f2": 9}, "f3": 5, "f4": [1, 2], "f5": [[1]], "f6": {"k": 0.5}}),
    ("ar", "Point[]", [{"f1": 1, "f2": 2}, {}], [{"f1": 1, "f2": 2}, {"f1": 0, "f2": 1.5}]), ("ae", "Couleur[]", [0, 5], [0, 5]),
]


def projet(root, vis, types=None, main="Main", nom="P"):
    """Écrit un projet. vis : {nom: (nœuds, fils, variables[, éléments de la face-avant])}."""
    d = os.path.join(str(root), nom)
    os.makedirs(d, exist_ok=True)
    ecrit(os.path.join(d, "project.json"), {"format": 1, "name": nom, "type": "exe", "main": main})
    if types is not None:
        ecrit(os.path.join(d, "types.json"), {"format": 1, "types": types})
    for vi, contenu in vis.items():
        data = {"format": 7, "description": "", "variables": contenu[2], "diagram": {"nodes": contenu[0], "wires": contenu[1]}}
        if len(contenu) > 3:
            data["panel"] = {"items": contenu[3]}
        ecrit(os.path.join(d, vi + ".vi.json"), data)
    return d


def echo():
    """Un VI qui recopie chaque entrée dans une sortie du même type."""
    noeuds, fils, variables = [], [], []
    for k, (nom, typ, _, _) in enumerate(ECHOS):
        defaut = [] if typ == "mat" else None          # une matrice dit toujours sa valeur initiale
        variables += [var("a" + nom, "e " + nom, typ, "in", defaut), var("s" + nom, "s " + nom, typ, "out", defaut)]
        noeuds += [rd(f"r{k}", "a" + nom, 40, 40 + 60 * k), wr(f"w{k}", "s" + nom, 300, 40 + 60 * k)]
        fils.append(wire(k, (f"r{k}", "out"), (f"w{k}", "in")))
    return noeuds, fils, variables


def boucle(elements=None):
    """Un VI qui tourne : produit = gain × tours ; « seuil » et « mémo » sont deux variables locales ; « total », une
    entrée et sortie, grandit de « pas » à chaque tour ; la boucle finit quand « arrêter » est vrai ou que tours ≥ seuil."""
    interieur = ([
        rd("g", "gain", 40, 40), node("mu", "num.mul", 200, 40), wr("wp", "produit", 340, 44),
        node("inc", "num.inc", 40, 120), wr("wt", "tours", 200, 124), wr("wm", "memo", 340, 124),
        rd("rt", "total", 40, 200), rd("rp", "pas", 40, 250), node("ad", "num.add", 200, 210), wr("wtot", "total", 340, 214),
        rd("rs", "seuil", 40, 320), node("ge", "cmp.ge", 200, 310), rd("ra", "arreter", 200, 380), node("ou", "bool.or", 340, 330),
        node("c5", "const.i32", 40, 440, value=5), node("at", "time.wait", 200, 430),
    ], [
        wire(1, ("g", "out"), ("mu", "x")), wire(2, ("L", "i"), ("mu", "y")), wire(3, ("mu", "out"), ("wp", "in")),
        wire(4, ("L", "i"), ("inc", "x")), wire(5, ("inc", "out"), ("wt", "in")), wire(6, ("inc", "out"), ("wm", "in")),
        wire(7, ("rt", "out"), ("ad", "x")), wire(8, ("rp", "out"), ("ad", "y")), wire(9, ("ad", "out"), ("wtot", "in")),
        wire(10, ("inc", "out"), ("ge", "x")), wire(11, ("rs", "out"), ("ge", "y")), wire(12, ("ge", "out"), ("ou", "x")), wire(13, ("ra", "out"), ("ou", "y")),
        wire(14, ("ou", "out"), ("L", "stop")), wire(15, ("c5", "out"), ("at", "ms")),
    ])
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 520, "h": 520, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("gain", "gain", "f64", "in", 2), var("arreter", "arrêter", "bool", "in", False), var("pas", "pas", "i32", "in", 1),
                 var("total", "total", "i32", "inout", 100), var("produit", "produit", "f64", "out", 0), var("tours", "tours", "i32", "out", 0),
                 var("seuil", "seuil", "i32", "local", 1000000), var("memo", "mémo", "i32", "local", 0)]
    return [L], [], variables, elements if elements is not None else [{"var": "seuil", "role": "control", "x": 40, "y": 300}, {"var": "memo", "x": 340, "y": 300}]


def construit(d, vi):
    code, out = cli("build", d, "--face", vi)
    assert code == 0, out[-3000:]
    return out


def lance(d, vi, *args, **kw):
    """Compile le VI exécuté seul, puis le lance avec sa face-avant : rend l'essai (son port, ses valeurs)."""
    construit(d, vi)
    exe = os.path.join(d, "build", "bin", "face_" + vi)
    return Essai(exe, os.path.join(d, "build", "face", "face_" + vi), *args, **kw)


def fini(e, delai=30):
    """Attend la fin d'un VI qui finit de lui-même : rend ses dernières valeurs (final.json, que la page lit quand le
    programme ne répond plus), son code, sa sortie et ses erreurs."""
    code, out, err = e.finit(delai=delai, commande=None)
    with open(os.path.join(e.dir, "final.json"), encoding="utf-8") as f:
        final = json.load(f)
    assert final["done"] is True and final["code"] == code, (final["code"], code)
    return final["values"], code, out, err


def genere(d, fichier):
    with open(os.path.join(d, "build", "gen", fichier), encoding="utf-8") as f:
        return f.read()


# --- ce qu'un VI enregistre de sa face-avant -------------------------------------------------------------------------------

def test_format_42_et_modele(tmp_path):
    """Un VI garde sa face-avant sous « panel » : un élément par ligne, tel qu'on l'a réglé. Il passe alors au format 42 ;
    sans élément enregistré, il garde le sien. Un élément dont la variable n'existe pas, ou donné deux fois, est écarté à
    la lecture ; un décor se reconnaît à son identifiant, et reçoit l'ID qu'il n'avait pas, « Cadre1 » (« name »). Le
    projet se vérifie et s'exécute comme avant."""
    noeuds, fils, variables, _ = boucle()
    elements = [{"var": "gain", "x": 40, "y": 30, "style": "slider", "min": 0, "max": 10, "unit": "V", "inconnu": [1, {"a": None}]},
                {"var": "fantome", "x": 1, "y": 2}, {"var": "gain", "x": 99, "y": 99}, {"id": "d1", "kind": "frame", "x": 10, "y": 10, "w": 200, "h": 100, "text": "Cadre"},
                {"id": "d1", "kind": "text", "x": 0, "y": 0}, {"kind": "text"}, "texte", 12, {"var": "memo"}, {"var": "arreter", "action": "latch-release", "hidden": True}]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables, elements), "Sans": (noeuds, fils, variables, []), "Rien": (noeuds, fils, variables)})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans", "Rien"):
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            code, saved = srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})
            assert code == 200, saved
        code, res = srv.get("/api/vi?project=P&vi=Main")
        assert res["panel"] == {"items": [elements[0], {**elements[3], "name": "Cadre1"}, elements[8], elements[9]]}
        assert "panel" not in srv.get("/api/vi?project=P&vi=Sans")[1]
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        texte = f.read()
    assert json.loads(texte)["format"] == 42
    assert ('  "panel": {"items": [\n    {"var": "gain", "x": 40, "y": 30, "style": "slider", "min": 0, "max": 10, "unit": "V", "inconnu": [1, {"a": null}]},\n'
            '    {"id": "d1", "kind": "frame", "x": 10, "y": 10, "w": 200, "h": 100, "text": "Cadre", "name": "Cadre1"},\n    {"var": "memo"},\n'
            '    {"var": "arreter", "action": "latch-release", "hidden": true}\n  ]},\n  "diagram": {') in texte
    for vi in ("Sans", "Rien"):
        with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
            data = json.load(f)
        assert data["format"] < 42 and "panel" not in data, (vi, data["format"])
    code, out = cli("check", d)
    assert code == 0 and "3 VI, aucune erreur" in out, out


# --- le programme d'un VI exécuté seul --------------------------------------------------------------------------------------

def test_cli_face(tmp_path):
    """« gen --face <VI> » écrit la variante du VI (face_<VI>.h, .cpp, _main.cpp) et ce qu'il lui faut (fl_panel.h, le
    serveur local, les liaisons) ; « build --face » compile build/bin/face_<VI>, à côté du programme du projet, qui ne
    change pas ; « run --face » l'exécute. Sans page, il se conduit comme un programme : ses entrées sont des options, ses
    sorties s'écrivent à la fin. Sa fonction est dans l'espace « flp » ; celle du VI ordinaire n'est pas compilée avec."""
    d = projet(tmp_path, {"Main": ([node("p", "console.print", 200, 40), node("c", "const.string", 40, 40, value="le programme du projet")],
                                   [wire(1, ("c", "out"), ("p", "x"))], []), "Boucle": boucle()})
    code, out = cli("gen", d, "--face", "Boucle")
    assert code == 0, out
    fichiers = set(os.listdir(os.path.join(d, "build", "gen")))
    assert {"face_Boucle.h", "face_Boucle.cpp", "face_Boucle_main.cpp", "fl_panel.h", "panel_transport.h", "panel_events.h", "panel_transport.cpp", "ihm_transport.h",
            "ihm_transport.cpp", "link_transport.h", "link_transport.cpp", "fl_link.h", "fl_runtime.h", "CMakeLists.txt"} <= fichiers
    assert not {"main.cpp", "vi_Boucle.cpp", "vi_Main.cpp", "fl_panel_types.h", "fl_ihm_page.cpp", "fl_dialog.h", "fl_events.h"} & fichiers, fichiers
    entete, corps, principal = genere(d, "face_Boucle.h"), genere(d, "face_Boucle.cpp"), genere(d, "face_Boucle_main.cpp")
    assert ("namespace flp {\nvoid vi_Boucle(flrt::Control<double>& gain, flrt::Control<int32_t>& total, flrt::Control<int32_t>& pas, flrt::Control<bool>& arreter, "
            "flrt::Indicator<double>& produit, flrt::Indicator<int32_t>& tours);\n}") in entete      # dans l'ordre du connecteur
    assert "#include \"fl_panel.h\"" in entete and "fl_panel_types.h" not in entete
    # Les deux locales posées : une commande et un indicateur, déclarés dans la fonction avec leur valeur initiale.
    assert "    flrt::Control<int32_t> seuil(\"seuil\", \"seuil\", 1000000);\n" in corps and "    flrt::Indicator<int32_t> memo(\"memo\", \"mémo\", 0);\n" in corps
    # Une lecture prend une copie, une écriture affecte.
    assert "const double gain_g = gain;" in corps and "produit = mul_mu;" in corps and "total = add_ad;" in corps
    for ligne in ("    flrt::panel_open(argc, argv);\n", "    flrt::Control<double> gain(\"gain\", \"gain\", args.get_f64(\"gain\", 2.0));\n",
                  "    flrt::Control<int32_t> total(\"total\", \"total\", args.get_i32(\"total\", 100));\n", "    flrt::Indicator<int32_t> tours(\"tours\", \"tours\", 0);\n", "    flrt::Indicator<double> produit(\"produit\", \"produit\", 0.0);\n",
                  "    flrt::panel_start();", "        flp::vi_Boucle(gain, total, pas, arreter, produit, tours);\n", "        flrt::panel_finish(code);\n",
                  "    flrt::panel_finish(0);", "    flrt::show(\"total\", total.get());\n", "    flrt::show(\"tours\", tours.get());\n"):
        assert ligne in principal, ligne
    assert "CMakeLists.txt" in fichiers and "face_Boucle" in genere(d, "CMakeLists.txt")
    out = construit(d, "Boucle")
    assert "Exécutable : " + os.path.join(d, "build", "bin", "face_Boucle") in out
    # Cinq fichiers : le point d'entrée, le VI, le serveur de la face-avant, la fenêtre qu'il sait ouvrir (0.61 : elle ne
    # sert qu'à un programme à IHM, mais le serveur est le même), les liaisons.
    assert out.count(" -c ") == 5 and "face_Boucle.cpp" in out and "panel_transport.cpp" in out and "ihm_transport.cpp" in out and "link_transport.cpp" in out and "vi_Boucle.cpp" not in out
    # Sans page : un programme comme un autre. « --arreter=true » finit la boucle au premier tour.
    exe = os.path.join(d, "build", "bin", "face_Boucle")
    r = subprocess.run([exe, "--arreter=true", "--gain=1.5", "--total=7", "--pas=3"], capture_output=True, text=True, timeout=30, cwd=d)
    assert r.returncode == 0 and r.stdout.splitlines() == ["produit = 0", "tours = 1", "total = 10"] and r.stderr == ""
    r = subprocess.run([exe, "--help"], capture_output=True, text=True, timeout=30, cwd=d)
    assert r.returncode == 0 and r.stdout.startswith("Usage : face_Boucle [--gain=<nombre>] [--total=<entier>] [--pas=<entier>] [--arreter=<true|false>]")
    r = subprocess.run([exe, "--gain=x"], capture_output=True, text=True, timeout=30, cwd=d)
    assert r.returncode == 2 and "gain" in r.stderr
    assert not os.path.exists(os.path.join(d, "build", "face"))
    # Le programme du projet se compile à côté, et ne prend rien de la face-avant ; les deux restent à jour.
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["le programme du projet"], out
    assert "face_Boucle" not in out.split("Exécutable")[0] and "panel_transport" not in out
    assert {"main.cpp", "vi_Main.cpp", "face_Boucle.cpp", "face_Boucle_main.cpp", "panel_transport.cpp"} <= set(os.listdir(os.path.join(d, "build", "gen")))
    assert "Déjà compilé" in construit(d, "Boucle")
    code, out = cli("build", d)
    assert code == 0 and "Déjà compilé" in out, out
    code, out = cli("run", d, "--face", "Boucle", "--", "--arreter=true")
    assert code == 0 and program_output(out) == ["produit = 0", "tours = 1", "total = 101"], out
    # Un VI qui n'existe pas : dit, sans rien écrire.
    code, out = cli("build", d, "--face", "Absent")
    assert code != 0 and "Le VI « Absent » n'existe pas dans ce projet." in out, out
    code, out = cli("gen", d, "--face")
    assert code != 0, out


def test_valeurs_en_direct(tmp_path):
    """Pendant que le VI tourne, chaque lecture d'une commande prend la valeur du moment, et chaque écriture d'un
    indicateur se voit : les entrées, l'entrée et sortie (réglée par la page, écrite par le diagramme), les deux locales
    posées. Les valeurs de départ viennent de la page ; un bouton armé (« arrêter ») est lu une fois et finit la boucle."""
    d = projet(tmp_path, {"Main": boucle()})
    e = lance(d, "Main", values={"gain": 3, "pas": 0, "total": 50, "inconnue": 1, "memo": 77, "seuil": 2000000})
    try:
        e.etat(0)
        assert set(e.values) == {"gain", "arreter", "pas", "total", "produit", "tours", "seuil", "memo"}
        assert e.values["gain"] == 3 and e.values["pas"] == 0 and e.values["seuil"] == 2000000 and e.values["arreter"] is False
        v = e.attend(lambda x: x["tours"] >= 4)
        # Un état se prend au milieu d'un tour : les indicateurs s'y suivent à un tour près.
        assert v["total"] == 50 and abs(v["memo"] - v["tours"]) <= 1 and abs(v["produit"] - 3 * v["tours"]) <= 6 and v["produit"] % 3 == 0
        # Le gain change : le produit le suit au tour d'après.
        assert e.regle("gain", -1.5) == OUI
        v = e.attend(lambda x: x["produit"] < 0)
        assert abs(v["produit"] + 1.5 * v["tours"]) <= 3 and v["produit"] % 1.5 == 0
        # L'entrée et sortie : sa valeur de départ vient de la page, puis le diagramme l'écrit à chaque tour, et la page
        # le voit. (Ce que la page y règlerait entre une lecture et une écriture du diagramme serait recouvert.)
        assert e.regle("pas", 10) == OUI
        v = e.attend(lambda x: x["total"] >= 80)
        assert (v["total"] - 50) % 10 == 0
        assert e.regle("pas", 0) == OUI
        t = e.attend(lambda x: x["pas"] == 0)["tours"]
        total = e.attend(lambda x: x["tours"] >= t + 3)["total"]
        assert e.attend(lambda x: x["tours"] >= t + 8)["total"] == total and (total - 50) % 10 == 0
        # Un indicateur ne se règle pas ; une locale posée en commande, si : le seuil finit la boucle.
        assert e.regle("memo", 5)["ok"] is False and e.regle("tours", 5)["ok"] is False
        assert e.regle("seuil", 1) == OUI
        e.attend(lambda x: e.done)
        assert e.code == 0 and e.values["seuil"] == 1
    finally:
        code, out, err = e.finit()
    assert code == 0 and err == ""
    assert [ligne.split(" = ")[0] for ligne in out.splitlines()] == ["produit", "tours", "total"]
    # Armé au départ : lu au premier tour, il revient à faux, et la boucle a fini.
    valeurs, code, out, err = fini(lance(d, "Main", values={"arreter": True}, latched=["arreter"]))
    assert code == 0 and "tours = 1" in out and valeurs["tours"] == 1 and valeurs["memo"] == 1 and valeurs["arreter"] is False


def test_chaque_type(tmp_path):
    """Chaque type qui a un élément, d'un bout à l'autre d'un VI généré : booléen, entiers, flottants, texte, complexe,
    matrice, tableaux, dictionnaires, énumération (son entier, contrôlé), clusters (par l'identifiant des champs, emboîtés,
    en tableau ; un champ absent prend sa valeur par défaut). Les types du projet ont leur fichier (fl_panel_types.h)."""
    d = projet(tmp_path, {"Main": echo()}, types=TYPES)
    construit(d, "Main")
    types = genere(d, "fl_panel_types.h")
    for ligne in ("// « Couleur », une énumération : par son entier.", "        case -2:\n        case 0:\n        case 5:\n            break;",
                  "            why = \"ce n'est pas une valeur de « Couleur »\";", "// « Relevé », un cluster : un objet, un champ par identifiant.", "        why = \"champ « où » : \" + why;",
                  "inline void panel_put(std::string& o, const Releve& v);", "inline bool panel_get(const flrt::JsonValue& j, Point& v, std::string& why);"):
        assert ligne in types, ligne
    principal = genere(d, "face_Main_main.cpp")
    assert principal.index("#define FLRT_PANEL_MATRIX") < principal.index("#include \"fl_runtime.h\"")
    assert "#include \"fl_panel_types.h\"" in genere(d, "face_Main.h")
    exe = os.path.join(d, "build", "bin", "face_Main")
    valeurs, code, out, err = fini(Essai(exe, os.path.join(d, "build", "face", "face_Main"), values={"a" + nom: envoi for nom, _, envoi, _ in ECHOS}))
    for nom, _, _, relu in ECHOS:
        assert valeurs["a" + nom] == relu and valeurs["s" + nom] == relu, (nom, valeurs["a" + nom], valeurs["s" + nom], relu)
    assert len(valeurs) == 2 * len(ECHOS)
    assert code == 0 and err == "", err
    # Ce que le programme écrit à la fin : les sorties, comme toujours.
    assert "s e = Bleu" in out.splitlines() and "s i64 = -9223372036854775808" in out.splitlines() and "s b = true" in out.splitlines()
    # Une valeur de départ qui ne convient pas : dite, et la commande garde la sienne.
    v, code, out, err = fini(Essai(exe, os.path.join(d, "build", "face", "face_Main"), values={"ae": 3, "au8": 256, "ap": {"f1": "x"}, "ar": {"f3": 5}, "ab": True}))
    assert v["se"] == 0 and v["su8"] == 0 and v["sp"] == {"f1": 0, "f2": 1.5} and v["sb"] is True
    assert v["sr"] == {"f1": "U1", "f7": {"f1": 0, "f2": 1.5}, "f3": 5, "f4": [], "f5": [], "f6": {}}
    assert code == 0
    assert [ligne.split(" (")[0] for ligne in err.splitlines()] == ["Face-avant : la valeur donnée à « e u8 » ne convient pas", "Face-avant : la valeur donnée à « e e » ne convient pas",
                                                                   "Face-avant : la valeur donnée à « e p » ne convient pas"], err
    assert "ce n'est pas une valeur de « Couleur »" in err and "de 0 à 255" in err and "champ « x » : un nombre est attendu" in err


def test_sans_element_et_registre(tmp_path):
    """Une référence (une file d'attente) n'a pas d'élément : exécuté seul, le VI la reçoit non créée, et le reste de sa
    face-avant vit. Un registre à décalage sur une commande et un indicateur : chaque tour relit la commande. Une entrée
    répétable sans forme (un tableau) a sa commande."""
    interieur = ([node("ad", "num.add", 200, 40), rd("rp", "pas", 40, 100), wr("ws", "somme", 340, 60), node("c5", "const.i32", 40, 200, value=5),
                  node("at", "time.wait", 200, 190), rd("ra", "arreter", 200, 260)],
                 [wire(1, ("L", "t1"), ("ad", "x")), wire(2, ("rp", "out"), ("ad", "y")), wire(3, ("ad", "out"), ("L", "t1")), wire(4, ("ad", "out"), ("ws", "in")),
                  wire(5, ("c5", "out"), ("at", "ms")), wire(6, ("ra", "out"), ("L", "stop"))])
    L = {"id": "L", "type": "while", "x": 200, "y": 40, "w": 480, "h": 340, "tunnels": [{"id": "t1", "kind": "shift", "y": 60}],
         "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    noeuds = [rd("rd", "depart", 40, 100), L, wr("wf", "fin", 760, 100), rd("rq", "file", 40, 400)]
    fils = [wire(10, ("rd", "out"), ("L", "t1")), wire(11, ("L", "t1"), ("wf", "in"))]
    variables = [var("depart", "départ", "i32", "in", 10), var("pas", "pas", "i32", "in", 1), var("arreter", "arrêter", "bool", "in", False),
                 var("file", "file", "queue<i32>", "in"), var("somme", "somme", "i32", "out", 0), var("fin", "fin", "i32", "out", 0)]
    # « Ref » lit l'état de sa file : exécuté seul, il la reçoit non créée, et finit sur l'erreur que cela lève.
    ref = ([rd("rq", "file", 40, 40), node("st", "sync.queue_status", 200, 40), wr("wn", "n", 420, 60), rd("rx", "x", 40, 140), wr("wy", "y", 420, 140)],
           [wire(1, ("rq", "out"), ("st", "queue")), wire(2, ("st", "count"), ("wn", "in")), wire(3, ("rx", "out"), ("wy", "in"))],
           [var("file", "file", "queue<i32>", "in"), var("x", "x", "i32", "in", 3), var("n", "n", "i32", "out", -1), var("y", "y", "i32", "out", 0)])
    d = projet(tmp_path, {"Main": (noeuds, fils, variables), "Somme": somme(), "Ref": ref})
    code, out = cli("check", d)
    assert code == 0, out
    e = lance(d, "Main", values={"depart": 1000, "pas": 0, "file": 3})
    try:
        e.etat(0)
        assert set(e.values) == {"depart", "pas", "arreter", "somme", "fin"}                    # la file n'y est pas
        v = e.attend(lambda x: x["somme"] == 1000)
        assert e.regle("pas", 7) == OUI
        v = e.attend(lambda x: x["somme"] >= 1021)
        assert (v["somme"] - 1000) % 7 == 0
        assert e.regle("file", 1) == {"ok": False, "error": "cette commande n'existe pas, ou n'existe plus"}
        assert e.regle("arreter", True, latch=True) == OUI
        e.attend(lambda x: e.done)
        assert e.values["fin"] == e.values["somme"]
    finally:
        code, out, err = e.finit()
    assert code == 0 and err == "" and out.splitlines()[0].startswith("somme = ")
    corps = genere(d, "face_Main.cpp")
    assert "flrt::Control<int32_t>& depart" in corps
    # L'entrée répétable, sans forme du C++ : un tableau, donc une commande.
    v, code, out, err = fini(lance(d, "Somme", values={"vals": [1.5, 2, 3]}))
    assert v["tot"] == 6.5 and v["nb"] == 3 and v["vals"] == [1.5, 2, 3]
    assert code == 0 and out.splitlines() == ["total = 6.5", "nombre = 3"]
    # La file non créée : « Ref » finit sur l'erreur, que la face-avant apprend par le code ; ce qu'il avait écrit reste.
    v, code, out, err = fini(lance(d, "Ref", values={"x": 8, "file": 3}))
    assert code != 0 and set(v) == {"x", "n", "y"} and v["x"] == 8 and v["n"] == -1, (code, v, err)
    assert "    const flrt::Queue<int32_t> file{};\n" in genere(d, "face_Ref_main.cpp") and out == ""
    assert err == "Erreur -8 : file d'attente non créée : « Obtenir une file d'attente » la crée (VI « Ref », bloc st)\n"


def test_ce_qui_ne_s_execute_pas_seul(tmp_path):
    """Un membre de classe (il lui faut un objet), un VI générique (son type vient de l'appel), un VI qui reçoit ses
    valeurs sous une forme variadique du C++ : refusés, avec la raison, par « --face » comme par l'outil, sans rien
    écrire. Un VI en erreur : comme toute compilation."""
    for exemple, vi, raison in (("DemoClasses", "Capteur:corriger", "« corriger » est un membre de la classe « Capteur » : il lui faut un objet, et ne s'exécute pas seul."),
                                ("DemoGenerique", "Borner", "« Borner » est un VI générique : il ne s'exécute pas seul, son type T venant de chaque appel.")):
        d = os.path.join(str(tmp_path), exemple)
        shutil.copytree(os.path.join(ROOT, "examples", exemple), d)
        for commande in ("gen", "build", "run"):
            code, out = cli(commande, d, "--face", vi)
            assert code != 0 and raison in out, (commande, out)
        assert not os.path.exists(os.path.join(d, "build"))
    d = projet(tmp_path, {"Main": ([], [], []), "C": somme("c"), "T": somme("template"), "Faux": ([node("a", "num.add", 40, 40), wr("w", "s", 200, 40)],
                                                                                              [wire(1, ("a", "out"), ("w", "in"))], [var("s", "s", "string", "out")])})
    for vi in ("C", "T"):
        code, out = cli("build", d, "--face", vi)
        assert code != 0 and f"« {vi} » reçoit ses valeurs sous une forme variadique du C++ : il ne s'exécute pas seul. Appelez-le depuis un VI." in out, out
    code, out = cli("build", d, "--face", "Faux")
    assert code != 0 and "Le VI « Faux » contient des erreurs" in out, out
    with Server(workspace=str(tmp_path)) as srv:
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "C", "values": {}})
        assert code == 200 and res["ok"] is False and "forme variadique" in res["error"], res
        code, res = srv.post("/api/face/run", {"project": "DemoClasses", "vi": "Capteur:corriger"})
        assert code == 200 and res["ok"] is False and "membre de la classe" in res["error"], res
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Absent"})
        assert code == 200 and res["ok"] is False and res["error"] == "Le VI « Absent » n'existe pas dans ce projet.", res
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Faux"})
        assert code == 200 and res["ok"] is False and "contient des erreurs" in res["error"] and res["diagnostics"], res
        code, res = srv.post("/api/face/run", {"project": "Absent", "vi": "Main"})
        assert code == 404, res
        assert srv.get("/api/face/state?since=0")[1] == {"waiting": True, "active": False}
        assert srv.post("/api/face/set", {"id": "x", "value": 1})[1] == {"ok": False, "error": "Le programme ne tourne pas : la valeur sera donnée à la prochaine exécution.", "idle": True}


# --- depuis l'outil ---------------------------------------------------------------------------------------------------------

def attend_etat(srv, condition, delai=60):
    """Relit /api/face/state jusqu'à ce que la condition soit vraie de l'état reçu ; rend les valeurs amassées et l'état."""
    valeurs, since = {}, 0
    limite = time.time() + delai
    while time.time() < limite:
        code, st = srv.get(f"/api/face/state?since={since}")
        assert code == 200, st
        if "values" in st:
            valeurs.update(st["values"])
            since = st["version"]
        if condition(st, valeurs):
            return valeurs, st
    raise AssertionError(("l'état attendu n'est jamais venu", valeurs))


def test_un_long_etat_n_attend_pas(tmp_path):
    """Un état de plus de 32 Ko : le programme attend que l'outil l'ait lu pour fermer la liaison, et l'outil le lit jusqu'à la
    longueur qu'il annonce, sans attendre cette fermeture."""
    noeuds, fils, variables, _ = boucle()
    projet(tmp_path, {"Main": ([], [], []), "Long": (noeuds, fils, [*variables, var("texte", "texte", "string", "in", "é" * 40000)])})
    with Server(workspace=str(tmp_path)) as srv:
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Long", "values": {}})
        assert code == 200, res
        attend_etat(srv, lambda s, v: v.get("tours", 0) >= 1)
        debut = time.time()
        code, st = srv.get("/api/face/state?since=0")
        assert st["values"]["texte"] == "é" * 40000 and time.time() - debut < 1
        assert srv.post("/api/face/set", {"id": "arreter", "value": True, "latch": True})[1] == OUI
        assert srv.wait_job()[0]["ok"]


def test_depuis_l_outil(tmp_path):
    """/api/face/run compile le VI s'il le faut et le lance avec les valeurs de ses commandes ; /api/face/state relaie ce
    qui change, et attend tant que le programme se compile ; /api/face/set règle une commande pendant qu'il tourne. Un VI
    qui finit avant qu'on l'interroge laisse ses dernières valeurs ; arrêté, il n'en laisse pas. Une autre tâche ne part
    pas pendant ce temps, et la face-avant d'une exécution ordinaire n'existe pas."""
    d = projet(tmp_path, {"Main": ([node("p", "console.print", 200, 40), node("c", "const.string", 40, 40, value="bonjour du programme")], [wire(1, ("c", "out"), ("p", "x"))], []),
                          "Boucle": boucle(), "Echo": echo()}, types=TYPES)
    with Server(workspace=str(tmp_path)) as srv:
        # Le jeton de l'outil garde ces adresses comme les autres.
        assert srv.request("GET", "/api/face/state?since=0", token=False)[0] in (401, 403)
        assert srv.request("POST", "/api/face/set", {"id": "gain", "value": 1}, token=False)[0] in (401, 403)
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Boucle", "values": {"gain": 4, "pas": 2}, "latched": []})
        assert code == 200 and res["job"] > 0 and res["toolchain"], res
        assert srv.post("/api/face/run", {"project": "P", "vi": "Boucle"})[0] == 409
        assert srv.post("/api/build", {"project": "P", "run": True})[0] == 409
        code, st = srv.get("/api/face/state?since=0")
        assert code == 200 and (st.get("waiting") is True and st["active"] is True or "values" in st), st
        valeurs, st = attend_etat(srv, lambda s, v: v.get("tours", 0) >= 3)
        assert valeurs["gain"] == 4 and valeurs["pas"] == 2 and st["done"] is False
        assert srv.get("/api/face/state?since=abc")[0] == 400
        assert srv.post("/api/face/set", {"id": "gain", "value": 10})[1] == OUI
        assert srv.post("/api/face/set", {"id": "gain", "value": "x"})[1] == {"ok": False, "error": "un nombre est attendu"}
        assert srv.post("/api/face/set", {"id": "tours", "value": 1})[1]["ok"] is False
        valeurs, _ = attend_etat(srv, lambda s, v: v.get("gain") == 10 and v.get("produit", 0) >= 100 and v["produit"] % 10 == 0)
        _, job = srv.get("/api/job?since=0")
        assert job["running"] and job["phase"] == "run", {k: job[k] for k in job if k != "entries"}
        assert srv.post("/api/face/set", {"id": "arreter", "value": True, "latch": True})[1] == OUI
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        assert st["code"] == 0 and valeurs["arreter"] is False and valeurs["total"] == 100 + 2 * valeurs["tours"]
        job, sortie = srv.wait_job()
        texte = "\n".join(e["t"] for e in sortie)
        assert job["ok"] and "Exécution de face_Boucle --filaire-face=build/face/face_Boucle" in texte and f"tours = {valeurs['tours']}" in texte
        # Après la fin : les dernières valeurs restent lisibles ; un réglage attendra la prochaine exécution.
        code, st = srv.get("/api/face/state?since=0")
        assert st["done"] is True and st["values"]["tours"] == valeurs["tours"]
        assert srv.post("/api/face/set", {"id": "gain", "value": 1})[1]["idle"] is True
        dossier = os.path.join(d, "build", "face", "face_Boucle")
        assert sorted(os.listdir(dossier)) == ["final.json", "init.json"]
        with open(os.path.join(dossier, "init.json"), encoding="utf-8") as f:
            init = json.load(f)
        assert init["values"] == {"gain": 4, "pas": 2} and init["latched"] == [] and len(init["token"]) == 32 and set(init["token"]) <= set("0123456789abcdef")

        # Un VI qui ne fait que passer : ses valeurs sont là quand on les demande. Déjà compilé, il repart sans compiler.
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Echo", "values": {"a" + nom: envoi for nom, _, envoi, _ in ECHOS}})
        assert code == 200 and res.get("job"), res
        job, _ = srv.wait_job(timeout=180)
        assert job["ok"], job
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        for nom, _, _, relu in ECHOS:
            assert valeurs["s" + nom] == relu, nom
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Echo", "values": {"ai32": 5}})
        job, sortie = srv.wait_job()
        assert job["ok"] and any("Déjà compilé" in e["t"] for e in sortie)
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        assert valeurs["si32"] == 5 and valeurs["sf64"] == 0 and valeurs["sp"] == {"f1": 0, "f2": 1.5}

        # Interrogé sans relâche pendant qu'il passe : jamais « la tâche a fini et n'a rien laissé » (il écrit ses dernières
        # valeurs avant de sortir, et l'outil les relit si le programme a fini pendant qu'il attendait).
        for tour in range(6):
            code, res = srv.post("/api/face/run", {"project": "P", "vi": "Echo", "values": {"ai32": tour}})
            assert code == 200 and res.get("job"), res
            while True:
                code, st = srv.get("/api/face/state?since=0")
                assert code == 200 and ("values" in st or st["active"] is True), (tour, st)
                if st.get("done"):
                    assert st["values"]["si32"] == tour
                    break
            srv.wait_job()

        # Arrêté : plus d'état, la tâche a fini ; l'exécution ordinaire du projet n'a pas de face-avant.
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Boucle", "values": {"arreter": True}, "latched": ["arreter"]})
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        assert valeurs["tours"] == 1                                   # armé au départ : un tour
        srv.wait_job()
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Boucle", "values": {}})
        attend_etat(srv, lambda s, v: v.get("tours", 0) >= 2)
        assert srv.post("/api/job/stop", {})[0] == 200
        job, _ = srv.wait_job()
        valeurs, st = attend_etat(srv, lambda s, v: s.get("waiting") is True and s["active"] is False)
        assert not os.path.exists(os.path.join(dossier, "final.json"))
        code, res = srv.post("/api/build", {"project": "P", "run": True})
        assert code == 200, res
        job, sortie = srv.wait_job()
        assert job["ok"] and any("bonjour du programme" in e["t"] for e in sortie)
        assert srv.get("/api/face/state?since=0")[1] == {"waiting": True, "active": False}
        assert srv.post("/api/face/set", {"id": "gain", "value": 1})[1]["idle"] is True


MORT = "#include <cstdio>\n#include <cstdlib>\nnamespace {\nstruct Mort {\n    Mort()\n    {\n        std::fputs(\"Erreur : argument inconnu : --filaire-face\\n\", stderr);\n        std::_Exit(2);\n    }\n} mort;\n}\n"


def test_programme_qui_s_arrete_avant_sa_face_avant(tmp_path):
    """Le programme du VI s'arrête de lui-même avant d'avoir ouvert sa face-avant (sous Windows, la 0.59 et la 0.60 : « argument
    inconnu », code 2 ; ici, un bloc C++ du projet qui arrête tout avant même le point d'entrée) : l'outil dit qu'il est
    parti, qu'on ne l'a pas arrêté, et son code de sortie — la page n'a pas à croire que le VI contient des erreurs. Arrêté,
    ou jamais lancé faute de compiler : il le dit aussi."""
    d = projet(tmp_path, {"Main": boucle()})
    with Server(workspace=str(tmp_path)) as srv:
        # Arrêté pendant qu'il tourne.
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Main", "values": {}})
        assert code == 200 and res.get("job"), res
        attend_etat(srv, lambda s, v: v.get("tours", 0) >= 2, delai=120)
        assert srv.post("/api/job/stop", {})[0] == 200
        srv.wait_job()
        _, st = attend_etat(srv, lambda s, v: s.get("waiting") is True and s["active"] is False)
        assert st["ran"] is True and st["stopped"] is True
        # Il refuse de partir.
        os.makedirs(os.path.join(d, "blocs"))
        with open(os.path.join(d, "blocs", "mort.cpp"), "w", encoding="utf-8") as f:
            f.write(MORT)
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Main", "values": {}})
        assert code == 200 and res.get("job"), res
        job, sortie = srv.wait_job(timeout=120)
        assert not job["ok"] and job["exitCode"] == 2 and any("argument inconnu" in e["t"] for e in sortie), [e["t"] for e in sortie][-5:]
        assert srv.get("/api/face/state?since=0")[1] == {"waiting": True, "active": False, "ran": True, "stopped": False, "exitCode": 2}
        # Jamais lancé : il ne se compile pas.
        with open(os.path.join(d, "blocs", "mort.cpp"), "w", encoding="utf-8") as f:
            f.write("ceci ne se compile pas;\n")
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Main", "values": {}})
        assert code == 200 and res.get("job"), res
        job, _ = srv.wait_job(timeout=120)
        _, st = attend_etat(srv, lambda s, v: s.get("waiting") is True and s["active"] is False)
        assert not job["ok"] and st["ran"] is False and st["stopped"] is False


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path):
    """DemoFaceAvant : le programme du projet écrit 1,5 V en trois unités, par le sous-VI « Convertir » ; « Convertir »
    s'exécute seul depuis sa face-avant ; « Banc » tourne jusqu'à ce qu'on l'arrête, et se pilote : la tension suit la
    consigne, l'unité change son écriture, « Relever » note la tension, le voyant s'allume au-dessus de 9 V."""
    d = os.path.join(str(tmp_path), "DemoFaceAvant")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "3 VI, aucune erreur" in out, out
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["1.500 V", "1500 mV", "1500000 µV"], out
    for vi, format_ in (("Banc", 42), ("Convertir", 42)):
        with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
            data = json.load(f)
        assert data["format"] == format_ and data["panel"]["items"], vi
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert "panel" not in json.load(f)
    v, code, out, err = fini(lance(d, "Convertir", values={"v1": 0.25, "v2": 1}))
    assert v["v3"] == 250 and v["v4"] == "250 mV" and v["v1"] == 0.25 and v["v2"] == 1
    assert code == 0 and out.splitlines() == ["valeur = 250", "texte = 250 mV"]
    e = lance(d, "Banc", values={"v1": True, "v2": 5, "v3": 0, "v4": False, "v5": False})
    try:
        v = e.attend(lambda x: x.get("v10", 0) >= 3)
        assert abs(v["v6"] - 5) <= 0.051 and v["v7"].endswith(" V") and v["v8"] is False and v["v9"] == []
        assert e.regle("v2", 9.5) == OUI and e.regle("v3", 1) == OUI
        v = e.attend(lambda x: x["v8"] is True and x["v7"].endswith(" mV"))
        assert abs(v["v6"] - 9.5) <= 0.051 and 9440 <= float(v["v7"].split(" ")[0]) <= 9560
        for n in (1, 2):
            assert e.regle("v4", True, latch=True) == OUI
            v = e.attend(lambda x: len(x["v9"]) == n and x["v4"] is False)
        assert all(abs(x - 9.5) <= 0.051 for x in v["v9"])
        assert e.regle("v1", False) == OUI
        v = e.attend(lambda x: x["v6"] == 0 and x["v8"] is False)
        assert v["v7"] == "0 mV"
        assert e.regle("v3", 3)["ok"] is False                      # l'unité n'a que trois valeurs
        assert e.regle("v5", True, latch=True) == OUI
        e.attend(lambda x: e.done)
        assert e.code == 0 and len(e.values["v9"]) == 2
    finally:
        code, out, err = e.finit()
    assert code == 0 and err == "" and out.splitlines()[0] == "tension = 0" and out.splitlines()[-1].startswith("tours = ")


# ----------------------------------------------------------------------------------------------------------------------
# Sous Windows (0.60.1)
# ----------------------------------------------------------------------------------------------------------------------

# Le point d'entrée d'un VI exécuté depuis sa face-avant, lu comme sous Windows : là, flrt::Args ne lit pas argv, mais la
# ligne de commande entière, telle que Windows l'a reçue (GetCommandLineW). Les doublures la rendent telle quelle, quoi que
# la face-avant ait retiré d'argv.
BANC_WINDOWS = r"""
@INCLUDES@
#include <unistd.h>

// Ce que déclarent <stdio.h> et <stdlib.h> sous Windows.
FILE* _wfopen(const wchar_t* path, const wchar_t* mode);
wchar_t* _wgetenv(const wchar_t* name);
int _wputenv(const wchar_t* assignment);

#include "macros_hostiles.h"
#define _WIN32 1
#define __declspec(x)
#define __stdcall
#define FLRT_MAIN
#include "fl_runtime.h"
#include "fl_panel.h"
#undef _WIN32

static std::vector<std::wstring> g_line;
extern "C" int SetConsoleOutputCP(unsigned int) { return 1; }
extern "C" int SetConsoleCP(unsigned int) { return 1; }
extern "C" wchar_t* GetCommandLineW(void) { static wchar_t line[] = L"face_Main.exe ..."; return line; }
extern "C" wchar_t** CommandLineToArgvW(const wchar_t*, int* count)
{
    *count = static_cast<int>(g_line.size());
    wchar_t** list = new wchar_t*[g_line.size()];
    for (std::size_t k = 0; k < g_line.size(); ++k) list[k] = &g_line[k][0];
    return list;
}
extern "C" void* LocalFree(void* p)
{
    delete[] static_cast<wchar_t**>(p);
    return nullptr;
}

int main(int argc, char** argv)
{
    for (int k = 0; k < argc; ++k) g_line.push_back(std::wstring(argv[k], argv[k] + std::strlen(argv[k])));
    flrt::init_console();
    const bool face = flrt::panel_open(argc, argv);
    flrt::Args args(argc, argv, std::getenv("BANC_SIENS") != nullptr);
    const double gain = args.get_f64("gain", 1.0);
    const bool ok = args.ok();
    std::printf("face=%d ok=%d gain=%g argc=%d\n", face ? 1 : 0, ok ? 1 : 0, gain, argc);
    for (const std::string& a : flrt::program_arguments()) std::printf("argument %s\n", a.c_str());
    return ok ? 0 : 2;
}
"""


@pytest.mark.skipif(os.name == "nt", reason="le faux Windows remplace le vrai : sans objet sous Windows")
def test_sous_windows_l_option_de_la_face_avant_ne_revient_pas_au_programme(tmp_path):
    """Le bogue de la 0.59 et de la 0.60 sous Windows : « Erreur : argument inconnu : --filaire-face », et aucun VI ne
    s'exécutait depuis sa face-avant. L'option que la face-avant prend sur la ligne de commande n'est ni une option du
    programme, ni l'un de ses arguments, d'où qu'il les lise."""
    if not shutil.which("g++"):
        pytest.skip("g++ absent")
    resources = os.path.join(ROOT, "resources")
    # Les en-têtes de la bibliothèque standard, lus avant que _WIN32 soit défini : ils sont ceux de Linux.
    standard = set()
    for nom in ("fl_runtime.h", "fl_files.h", "fl_json.h", "fl_panel.h", "panel_transport.h", "panel_events.h"):
        with open(os.path.join(resources, nom), encoding="utf-8") as f:
            standard |= set(re.findall(r"^#include <([a-z_]+)>", f.read(), flags=re.M))
    source = tmp_path / "banc.cpp"
    source.write_text(BANC_WINDOWS.replace("@INCLUDES@", "\n".join(f"#include <{h}>" for h in sorted(standard))), encoding="utf-8")
    exe = tmp_path / "face_Main"
    transports = [os.path.join(resources, n) for n in ("panel_transport.cpp", "link_transport.cpp", "ihm_transport.cpp") if os.path.exists(os.path.join(resources, n))]
    objets = []
    for src in transports:      # le serveur et ses liaisons : compilés pour ce système, eux
        objets.append(str(tmp_path / (os.path.basename(src) + ".o")))
        r = subprocess.run(["g++", "-std=c++17", "-O1", "-I", resources, "-c", src, "-o", objets[-1]], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[:3000]
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror", "-I", resources, "-I", os.path.join(ROOT, "tests", "winstub"),
                        str(source), *objets, "-o", str(exe), "-pthread"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]

    dossier = tmp_path / "build" / "face" / "face_Main"
    dossier.mkdir(parents=True)
    (dossier / "init.json").write_text(json.dumps({"token": "jeton", "values": {}, "latched": []}), encoding="utf-8")
    face = "--filaire-face=build/face/face_Main"

    def lance(*args, siens=False):
        env = dict(os.environ)
        env.pop("BANC_SIENS", None)
        if siens:
            env["BANC_SIENS"] = "1"
        p = subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=60, cwd=str(tmp_path), env=env)
        return p.returncode, p.stdout.splitlines(), p.stderr.splitlines()

    # Comme l'éditeur lance le VI : l'option seule, puis avec les arguments du programme, où qu'elle soit.
    assert lance(face) == (0, ["face=1 ok=1 gain=1 argc=1"], [])
    assert lance(face, "--gain=2.5") == (0, ["face=1 ok=1 gain=2.5 argc=2", "argument --gain=2.5"], [])
    assert lance("--gain=2.5", face) == (0, ["face=1 ok=1 gain=2.5 argc=2", "argument --gain=2.5"], [])
    assert lance("--gain=0.5", face, face) == (0, ["face=1 ok=1 gain=0.5 argc=2", "argument --gain=0.5"], [])
    # Une option que le programme ne connaît pas reste refusée, et sans face-avant rien ne change.
    assert lance(face, "--bruit=3") == (2, ["face=1 ok=0 gain=1 argc=2", "argument --bruit=3"], ["Erreur : argument inconnu : --bruit"])
    assert lance("--gain=4") == (0, ["face=0 ok=1 gain=4 argc=2", "argument --gain=4"], [])
    assert lance() == (0, ["face=0 ok=1 gain=1 argc=1"], [])
    # Un programme qui lit lui-même ses arguments (« Arguments du programme ») ne voit pas l'option non plus.
    assert lance("un", face, "--gain=2", "deux", siens=True) == (0, ["face=1 ok=1 gain=2 argc=4", "argument un", "argument --gain=2", "argument deux"], [])
