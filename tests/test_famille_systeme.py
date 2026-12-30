"""La famille Système dans les VI (0.48) : ce PC, son écran, son clavier et sa souris, les fenêtres de Windows, le
clavier et la souris simulés ; le type « fenêtre », ses variables et le format 34 ; le code généré et son programme.

Ces essais tournent sous Linux : ce PC s'y lit (son nom, le compte, le système, la mémoire, le processeur, les
disques…) et se compare à ce qu'en dit Python ; l'écran, le clavier, la souris, les fenêtres et la simulation y lèvent
l'erreur −13, que les essais attrapent. La branche Windows s'exécute contre un faux Windows, dans
tests/test_systeme_transport.py.

    python3 -m pytest tests/test_famille_systeme.py
"""
import json
import os
import pwd
import shutil
import socket
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_core import check, cli, make_project, node, wire
from test_structures import generated, struct
from test_variables import const, rd, show, var, wr
from test_web import Plan, essai, lance, valeurs

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)
CATALOGUE = {b["id"]: b for b in _DATA["blocks"]}

FAMILLE = [b for b in _DATA["blocks"] if b["category"] == "Système"]
GROUPES = {
    "Ce PC": ["system.pc", "system.memory", "system.cpu", "system.disk", "system.battery", "system.uptime", "system.screen"],
    "Clavier et souris": ["system.key_down", "system.keys_down", "system.key_wait", "system.mouse"],
    "Fenêtres": ["system.windows", "system.window_find", "system.window_wait", "system.window_active", "system.window_title",
                 "system.window_place", "system.window_state", "system.window_move", "system.window_resize", "system.window_show",
                 "system.window_front", "system.window_rename", "system.window_close"],
    "Simulation": ["system.type", "system.press", "system.mouse_move", "system.click", "system.wheel"],
}
# Ce qui ne se fait que sous Windows, et le dit ; les blocs qui agissent sur une fenêtre en demandent une, que seul
# Windows sait trouver.
WINDOWS_SEUL = {"system.screen", "system.key_down", "system.keys_down", "system.key_wait", "system.mouse", "system.windows", "system.window_find",
                "system.window_wait", "system.window_active", "system.type", "system.press", "system.mouse_move", "system.click", "system.wheel"}
SANS_ERREUR = {"system.pc", "system.memory", "system.cpu", "system.battery", "system.uptime", "system.window_state"}


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """La famille, après la Console et l'IHM : quatre groupes, dans l'ordre de la palette ; chaque bloc demande fl_system.h et
    dit, s'il ne se fait que sous Windows, l'erreur qu'il lève ailleurs. Le groupe de la Console qui lance des
    commandes et lit l'environnement a pris le nom « Commandes et environnement »."""
    categories = _DATA["categories"]
    assert categories[categories.index("Console"):][:3] == ["Console", "IHM", "Système"]
    assert [b["id"] for b in FAMILLE] == [i for g in GROUPES.values() for i in g]
    assert list(dict.fromkeys(b["group"] for b in FAMILLE)) == list(GROUPES)
    for b in FAMILLE:
        assert b["group"] in GROUPES and b["id"] in GROUPES[b["group"]], b["id"]
        assert b["includes"] == ['"fl_system.h"'], b["id"]
        assert b["description"] and b["keywords"], b["id"]
        assert ("Sous Windows seulement : ailleurs" in b["description"]) == (b["id"] in WINDOWS_SEUL), b["id"]
        assert ("(code −13)" in b["description"]) == (b["id"] not in SANS_ERREUR), b["id"]
    console = [b for b in _DATA["blocks"] if b["category"] == "Console"]
    assert not [b["id"] for b in console if b["group"] == "Système"]
    assert sorted(b["id"] for b in console if b["group"] == "Commandes et environnement") == [
        "sys.args", "sys.exec", "sys.getenv", "sys.run", "sys.setenv"]
    # Les attentes le disent : une tâche priée de s'arrêter les écourte.
    assert sorted(b["id"] for b in FAMILLE if b.get("waits")) == ["system.key_wait", "system.type", "system.window_close", "system.window_wait"]
    # Les choix montrés sur le bloc
    assert {b["id"]: b.get("caption") for b in FAMILLE if b.get("caption")} == {
        "system.window_show": "how", "system.press": "action", "system.click": "click"}


# --- ce PC ----------------------------------------------------------------------------------------------------------------

def test_ce_pc(tmp_path):
    """Les blocs de « Ce PC » qui se lisent partout, câblés à des sorties : ce que le programme en dit est ce qu'en
    dit Python."""
    p = Plan()
    pc = p.bloc("system.pc")
    for pin, nom in (("name", "nom"), ("user", "utilisateur"), ("os", "système"), ("windows", "Windows ?")):
        p.sortie(nom, (pc, pin))
    m = p.bloc("system.memory")
    p.sortie("mémoire", (m, "total"))
    p.sortie("utilisée", (m, "used"))
    c = p.bloc("system.cpu")
    p.sortie("cœurs", (c, "cores"))
    p.sortie("architecture", (c, "arch"))
    k = p.bloc("system.disk", path="/")
    p.sortie("disque", (k, "total"))
    b = p.bloc("system.battery")
    p.sortie("niveau", (b, "level"))
    p.sortie("démarré depuis", (p.bloc("system.uptime"), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert v["nom"] == socket.gethostname() and v["utilisateur"] == pwd.getpwuid(os.geteuid()).pw_name, out
    assert v["Windows ?"] == "false" and v["système"], out
    with open("/proc/meminfo", encoding="utf-8") as f:
        total = float(next(line for line in f if line.startswith("MemTotal:")).split()[1]) / 1024
    assert abs(float(v["mémoire"]) - total) < 0.01 and 0 < float(v["utilisée"]) < 100, out
    assert int(v["cœurs"]) == os.sysconf("SC_NPROCESSORS_ONLN") and v["architecture"] in ("x64", "ARM64", "x86", "ARM"), out
    s = os.statvfs("/")
    assert abs(float(v["disque"]) - s.f_blocks * s.f_frsize / 2 ** 30) < 0.01, out
    assert int(v["niveau"]) >= -1 and float(v["démarré depuis"]) > 0, out
    # Le transport rejoint le code généré, et sa bibliothèque de Windows le CMakeLists.
    cmake = generated(d, "CMakeLists.txt")
    assert "system_transport.cpp" in cmake and "if(WIN32)\n  target_link_libraries(P PRIVATE user32 advapi32)\nendif()\n" in cmake, cmake
    assert os.path.exists(os.path.join(d, "build", "gen", "fl_system.h"))
    strict(d)


def test_sans_la_famille_rien_ne_change(tmp_path):
    """Un projet qui ne s'en sert pas n'a ni fl_system.h, ni le transport, ni user32."""
    d = make_project(str(tmp_path), {"Main": ([const("n1", "i32", 2, 0, 0), show("n2", 120, 0)], [wire(1, ("n1", "out"), ("n2", "x"))])})
    code, out = cli("build", d)
    assert code == 0, out
    gen = os.path.join(d, "build", "gen")
    assert not os.path.exists(os.path.join(gen, "fl_system.h")) and not os.path.exists(os.path.join(gen, "system_transport.cpp"))
    assert "user32" not in generated(d, "CMakeLists.txt") and "system_transport" not in out


# --- hors de Windows -----------------------------------------------------------------------------------------------------

def test_hors_de_windows_l_erreur_13(tmp_path):
    """L'écran, les touches, la souris, les fenêtres, la simulation : sous Linux, l'erreur −13, qu'une gestion d'erreur
    attrape, avec son message ; un nom de touche inconnu se dit d'abord, partout."""
    cas = [
        ("system.screen", {}, {}),
        ("system.key_down", {}, {"key": "Échap"}),
        ("system.key_down", {}, {"key": "Bidule"}),
        ("system.mouse", {}, {}),
        ("system.windows", {}, {}),
        ("system.window_find", {"by": "program"}, {"text": "notepad.exe"}),
        ("system.window_active", {}, {}),
        ("system.type", {}, {"text": "Bonjour"}),
        ("system.press", {"action": "Appuyer"}, {"keys": "Ctrl+S"}),
        ("system.click", {"click": "Double-clic"}, {}),
    ]
    vis = []
    for k, (typ, props, pins) in enumerate(cas):
        p = Plan(f"p{k}")
        p.bloc(typ, props, **pins)
        vis.append(essai(k, p))
    d = make_project(str(tmp_path), {"Main": (vis, [])})
    lignes, out = lance(d)
    assert lignes == [
        "-13", "l'écran ne se lit que sous Windows",
        "-13", "le clavier ne se lit que sous Windows",
        "-13", "touche inconnue : « Bidule » (une lettre, un chiffre, F1 à F24, Entrée, Échap, Espace, Tab, Retour arrière, Suppr, Ctrl, Maj, "
               "Alt, Win, Haut, Bas, Gauche, Droite, Début, Fin, Page préc., Page suiv., Pavé 0 à Pavé 9…)",
        "-13", "la souris ne se lit que sous Windows",
        "-13", "les fenêtres ne se gèrent que sous Windows",
        "-13", "les fenêtres ne se gèrent que sous Windows",
        "-13", "les fenêtres ne se gèrent que sous Windows",
        "-13", "le clavier et la souris ne se simulent que sous Windows",
        "-13", "le clavier et la souris ne se simulent que sous Windows",
        "-13", "le clavier et la souris ne se simulent que sous Windows",
    ], out
    strict(d)


def test_une_erreur_non_traitee_arrete_le_programme(tmp_path):
    """Sans gestion d'erreur, l'erreur −13 arrête le programme et dit le bloc qui l'a levée."""
    p = Plan()
    p.bloc("system.window_find", text="Bloc-notes")
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("run", d)
    assert code != 0 and "Erreur -13 : les fenêtres ne se gèrent que sous Windows (VI « Main », bloc n2)" in out, out


# --- le type « fenêtre » -------------------------------------------------------------------------------------------------

def test_une_fenetre_dans_les_variables_et_les_sous_vi(tmp_path):
    """Une fenêtre est une référence : elle se range dans une variable, locale ou globale, passe par une borne à un
    sous-VI. Une fenêtre jamais trouvée n'est « aucune fenêtre » : « État de la fenêtre » le dit sans erreur, et une
    sortie du VI principal l'affiche."""
    enfant = Plan("c")
    e = enfant.bloc("system.window_state", window=(enfant.pose(rd("cin", "f", 0, 0)), "out"))
    enfant.fil((e, "exists"), (enfant.pose(wr("co", "x", 0, 0)), "in"))
    nodes, wires, _ = enfant.vi()
    child = (nodes, wires, [var("f", "Fenêtre", "window", "in"), var("x", "Existe", "bool", "out")])
    p = Plan()
    appel = p.bloc("subvi", {"vi": "État"}, f=(p.pose(rd("g1", "gf", 0, 0)), "out"))
    p.sortie("existe", (appel, "x"))
    p.fil((p.pose(rd("g2", "gf", 0, 0)), "out"), (p.pose(wr("l1", "lf", 0, 0)), "in"))
    nodes, wires, variables = p.vi()
    main = (nodes, wires, variables + [var("lf", "fenêtre", "window", "out")])
    d = make_project(str(tmp_path), {"Main": main, "État": child}, globals=[{"id": "gf", "name": "bloc-notes", "type": "window"}])
    lignes, out = lance(d)
    assert lignes == ["existe = false", "fenêtre = aucune fenêtre"], out
    # L'en-tête du sous-VI annonce le type sans inclure fl_system.h ; la globale est une fenêtre vide.
    header = generated(d, "vi_Etat.h")
    assert "class Window;" in header and '#include "fl_system.h"' not in header and "const flrt::Window& " in header, header
    assert "flrt::Window bloc_notes;" in generated(d, "fl_globals.cpp")
    strict(d)


def test_ce_que_l_analyse_refuse(tmp_path):
    """Une fenêtre ne forme pas de tableau, ne passe que par les blocs de la famille, et une globale de ce type n'est
    pas une constante. Une entrée « fenêtre » sans fil est une erreur."""
    boucle = struct("n2", "for", 100, 0, 300, 140, tunnels=[("t1", "out", 40, "index")],
                    frames=[([node("n3", "system.window_active", 20, 20)], [wire(10, ("n3", "out"), ("n2", "t1"))])])
    code, out = check(tmp_path / "a", {"Main": ([const("n1", "i32", 2, 0, 0), boucle, node("n4", "system.window_title", 40, 300),
                                                 node("n5", "system.window_active", 300, 300), show("n6", 520, 300)],
                                                [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n5", "out"), ("n6", "x"))])},
                      globals=[{"id": "gf", "name": "outil", "type": "window", "const": True}])
    assert code == 1
    assert "Une fenêtre ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de la boucle For." in out, out
    assert ("La variable globale « outil » ne peut pas être une constante : une fenêtre se trouve pendant l'exécution, par un bloc de la "
            "famille Système (« Trouver une fenêtre »).") in out, out
    assert "« Afficher » ne prend pas de fenêtre : seuls les blocs de la famille Système s'en servent." in out, out
    assert "L'entrée « fenêtre » de « Titre de la fenêtre » n'est pas câblée." in out, out


def test_format_34(tmp_path):
    """Une variable de type fenêtre, ou la broche d'un nœud de code qui en est une, fait un VI au format 34 ; les
    blocs de la famille seuls ne changent pas le format."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    lit = lambda: json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))["format"]   # noqa: E731
    with Server(workspace=str(tmp_path)) as srv:
        data = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}, "variables": [var("v1", "outil", "window")]}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert lit() == 34
        code = node("c1", "code", 0, 0, text="", inputs=[{"id": "a", "name": "f", "type": "window"}], outputs=[])
        data = {"format": 18, "description": "", "diagram": {"nodes": [code], "wires": []}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert lit() == 34
        data = {"format": 18, "description": "", "diagram": {"nodes": [node("n1", "system.window_active", 0, 0), node("n2", "system.window_title", 200, 0)],
                                                             "wires": [wire(1, ("n1", "out"), ("n2", "window"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert lit() < 34
    # Un fichier d'une version à venir n'est pas lu.
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code_, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- tous les blocs -----------------------------------------------------------------------------------------------------------

def test_chaque_bloc_se_compile(tmp_path):
    """Le code de chaque bloc, tel que le catalogue l'écrit, se compile sans le moindre avertissement avec g++ et
    clang++, et après les macros de <windows.h> : un VI qui les contient tous, câblés au plus simple, et que l'on
    n'exécute pas. Les fenêtres passent d'un bloc à l'autre."""
    nodes, wires = [node("src", "system.window_active", 0, 0)], []
    for i, b in enumerate(FAMILLE):
        nid = f"b{i}"
        nodes.append(node(nid, b["id"], 300 + 240 * (i % 4), 40 + 160 * (i // 4)))
        for pin in b.get("inputs", []):
            if pin["type"] == "window":
                wires.append(wire(f"w{i}{pin['id']}", ("src", "out"), (nid, pin["id"])))
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = cli("build", d)
    assert code == 0, out
    strict(d)


# --- l'exemple ------------------------------------------------------------------------------------------------------------------

def test_exemple_demosysteme(tmp_path):
    """DemoSysteme : ce PC en clair, partout ; sous Windows seulement, l'écran, les fenêtres ouvertes, celle du premier
    plan, et le Bloc-notes où le clavier simulé tape un texte si l'on coche l'entrée « simuler ». Sous Linux, le cas
    « Windows ? » faux le dit ; cochée, l'entrée n'y change rien."""
    d = tmp_path / "DemoSysteme"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSysteme"), d)
    lignes, out = lance(str(d))
    noms = [l.split(" = ", 1)[0] for l in lignes]
    assert noms == ["PC", "système", "processeur", "mémoire", "disque", "batterie (%)", "démarré depuis", "écran", "fenêtres", "au premier plan",
                    "simulation"], out
    v = valeurs(lignes)
    assert v["PC"] == f"{socket.gethostname()} ({pwd.getpwuid(os.geteuid()).pw_name})", out
    assert v["processeur"].endswith(f", {os.sysconf('SC_NPROCESSORS_ONLN')} cœurs, x64") or "ARM" in v["processeur"], out
    assert v["mémoire"].endswith(" % utilisés") and " Mo, dont " in v["mémoire"], out
    assert " Go, dont " in v["disque"] and v["disque"].endswith(" libres") and v["démarré depuis"].endswith(" h"), out
    assert [v[k] for k in ("écran", "fenêtres", "au premier plan", "simulation")] == ["sous Windows seulement"] * 4, out
    lignes, out = lance(str(d), "--simuler=true")
    assert valeurs(lignes)["simulation"] == "sous Windows seulement" and "Déjà compilé" in out, out
    cpp = generated(str(d), "vi_Main.cpp")
    assert 'flrt::system_window_wait(std::string("notepad.exe"), 10000, std::string("program"), std::string("exact"), false, ' in cpp, cpp
    assert "flrt::system_type(" in cpp and 'flrt::system_press(std::string("Ctrl+Début"), std::string("Appuyer"), ' in cpp, cpp
    strict(str(d))


def test_cmake_du_code_genere(tmp_path):
    """Le CMakeLists.txt généré suffit à compiler l'exemple sans l'outil : le transport est dans ses sources, et
    user32 et advapi32, sous Windows seulement, dans ses bibliothèques."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    d = tmp_path / "DemoSysteme"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSysteme"), d)
    code, out = cli("gen", str(d))
    assert code == 0, out
    gen = d / "build" / "gen"
    subprocess.run(["cmake", "-S", str(gen), "-B", str(gen / "out")], check=True, capture_output=True, timeout=300)
    subprocess.run(["cmake", "--build", str(gen / "out")], check=True, capture_output=True, timeout=600)
    r = subprocess.run([str(gen / "out" / "DemoSysteme")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "écran = sous Windows seulement" in r.stdout, r.stdout + r.stderr
