"""Les variables globales du projet sur une IHM, dans le cœur : la face-avant d'un VI (un élément « global », le format 45)
et la vue web (un élément, ou « vars », qui nomme une globale). Ce que le VI en enregistre ; le code généré — la globale
devient une commande ou un indicateur de l'espace flg, que tous les VI lisent et écrivent à travers l'IHM — et le programme
qui tourne : une valeur réglée dans la fenêtre lue par un sous-VI, une valeur écrite par un sous-VI montrée, chaque
écriture d'une globale tracée, la commande d'arrêt ; une constante ; une globale que des tâches se partagent ; ce que
l'analyse ignore, refuse et signale ; et, sans IHM, un code qui ne change pas.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. L'éditeur est dans tests/test_ui_globales_ihm.py.

    python3 -m pytest tests/test_globales_ihm.py
"""
import json
import os
import shutil

from harness import ROOT, Server
from test_arrays import strict
from test_bibliotheque import manifeste
from test_code import code
from test_core import cli, node, wire
from test_face_avant import TYPES, attend_etat, fini, genere, lance as lance_seul, projet
from test_fichiers_code import ecrit as code_libre
from test_ihm import avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_macros import write_macros
from test_panel_transport import OUI
from test_parallele import parallel, section, sequence
from test_registres import loop, reg
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_web import lit, ressource, verifie, vue, vue_json

GLOBALES = [
    {"id": "g1", "name": "consigne", "type": "f64", "default": 2.5, "description": "ce que la fenêtre règle"},
    {"id": "g2", "name": "mesure", "type": "f64"},
    {"id": "g3", "name": "arrêt", "type": "bool"},
    {"id": "g4", "name": "limite", "type": "f64", "default": 10, "const": True},
    {"id": "g5", "name": "tours", "type": "i32"},
    {"id": "g6", "name": "titre", "type": "string", "default": "banc"},
]
# Sur la face-avant du VI principal : la consigne et l'arrêt en commandes, le reste en indicateurs.
POSEES = [{"global": "g1", "role": "control", "x": 40, "y": 40, "style": "slider", "max": 10}, {"global": "g2", "x": 40, "y": 100}, {"global": "g3", "role": "control", "x": 40, "y": 160},
          {"global": "g4", "x": 40, "y": 220}, {"global": "g5", "x": 40, "y": 280}]
EXEMPLE = os.path.join(ROOT, "examples", "DemoGlobalesIHM")
# Ce que le générateur écrit pour un VI exécuté seul, hors la bibliothèque d'exécution et ses transports.
SOURCES = ("face_Main_main.cpp", "face_Main.cpp", "vi_Mesurer.cpp", "fl_globals.cpp")


def globales(d, variables=None):
    """Donne au projet ses variables globales (globals.json)."""
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "variables": GLOBALES if variables is None else variables}, f, ensure_ascii=False)
    return d


def mesurer():
    """Le sous-VI : mesure = consigne × 2, et un tour de plus. Il n'a ni entrée ni sortie : tout passe par les globales."""
    return ([rd("r1", "g1", 40, 40), const("c2", "f64", 2, 40, 100), node("mu", "num.mul", 200, 40), wr("w2", "g2", 340, 44),
             rd("r5", "g5", 40, 180), node("inc", "num.inc", 200, 180), wr("w5", "g5", 340, 184)],
            [wire(1, ("r1", "out"), ("mu", "x")), wire(2, ("c2", "out"), ("mu", "y")), wire(3, ("mu", "out"), ("w2", "in")),
             wire(4, ("r5", "out"), ("inc", "x")), wire(5, ("inc", "out"), ("w5", "in"))], [])


def banc(elements=None, variables=()):
    """Le VI principal appelle « Mesurer » toutes les 5 ms, jusqu'à ce que la globale « arrêt » soit vraie."""
    dedans = ([node("s", "subvi", 40, 40, vi="Mesurer"), const("c5", "i32", 5, 40, 140), node("at", "time.wait", 200, 130), rd("ra", "g3", 200, 220)],
              [wire(1, ("c5", "out"), ("at", "ms")), wire(2, ("ra", "out"), ("L", "stop"))])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 520, "h": 320, "tunnels": [], "frames": [{"nodes": dedans[0], "wires": dedans[1]}]}
    principal = ([boucle], [], list(variables)) + (() if elements is None else (elements,))
    return {"Main": principal, "Mesurer": mesurer()}


# --- ce qu'un VI enregistre ------------------------------------------------------------------------------------------------

def test_format_45_et_modele(tmp_path):
    """Un élément de la face-avant nomme une variable globale par « global » : le VI passe alors au format 45, et seulement
    alors. Le VI garde l'élément tel qu'on l'a réglé, même si la globale n'existe pas (il ne connaît pas le projet) ; donné
    deux fois, il est écarté ; avec « var », c'est la variable du VI qui compte. La commande d'arrêt de l'IHM peut être une
    globale posée. Un format à venir est refusé."""
    elements = [{"global": "g1", "role": "control", "x": 40, "y": 40, "style": "slider", "inconnu": [1]}, {"global": "g1", "x": 1, "y": 2}, {"global": "g9", "x": 5, "y": 6},
                {"var": "v1", "global": "g2", "x": 7, "y": 8}, {"global": "g3", "role": "control"}, {"global": ""}, {"global": 12}]
    v1 = var("v1", "sortie", "f64", "out", 0)
    d = globales(projet(tmp_path, {"Main": ([], [], [v1], elements), "Sans": ([], [], [v1], [{"var": "v1", "x": 1, "y": 1}])}))
    for vi, ihm in (("Main", {"on": True, "stop": "g3"}), ("Sans", {"on": True, "stop": "g3"})):
        avec_ihm(d, ihm, vi)
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans"):
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})[0] == 200
        res = srv.get("/api/vi?project=P&vi=Main")[1]
        assert res["panel"]["items"] == [elements[0], elements[2], {"var": "v1", "x": 7, "y": 8}, elements[4]]
        assert res["panel"]["ihm"]["stop"] == "g3"
        assert "stop" not in srv.get("/api/vi?project=P&vi=Sans")[1]["panel"]["ihm"]      # elle n'y est pas posée
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        texte = f.read()
    assert json.loads(texte)["format"] == 45
    assert '    {"global": "g1", "role": "control", "x": 40, "y": 40, "style": "slider", "inconnu": [1]},\n    {"global": "g9", "x": 5, "y": 6},\n' in texte
    with open(os.path.join(d, "Sans.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 43
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out


def test_une_globale_montree_ne_se_retire_pas(tmp_path):
    """L'analyse dit, pour chaque globale, les VI dont la face-avant la montre et si la vue web la lie : la page « Variables
    globales » le montre. Tant qu'elle a un élément sur une face-avant, ou que la vue web la nomme — par un élément, par ce
    qu'un graphe trace en plus, par « vars », par sa commande d'arrêt —, une globale ne se retire pas du projet : on en
    retire d'abord l'élément. Les autres se retirent."""
    variables = GLOBALES + [{"id": "g7", "name": "canal", "type": "queue<f64>"}, {"id": "g8", "name": "libre", "type": "f64"}]
    vis = {"Main": ([], [], [], [{"global": "g1", "role": "control"}, {"global": "g2"}]), "Autre": ([], [], [], [{"global": "g2"}, {"global": "g7"}])}
    modele = {"format": 2, "window": {"w": 400, "h": 300, "stop": "arrêt"}, "vars": [{"var": "titre"}], "items": [
        {"id": "a", "kind": "button", "var": "g3", "role": "control", "x": 0, "y": 0}, {"id": "b", "kind": "chart", "var": "g5", "more": ["mesure"], "x": 0, "y": 60}]}
    d = vue(globales(projet(tmp_path, vis), variables), modele, {})
    with Server(workspace=str(tmp_path)) as srv:
        res = srv.post("/api/check", {"project": "P", "overrides": {}})[1]
        montrees = {g: (v.get("faces"), v.get("view")) for g, v in res["globals"].items()}
        assert montrees == {"g1": (["Main"], None), "g2": (["Autre", "Main"], True), "g3": (None, True), "g4": (None, None), "g5": (None, True), "g6": (None, True),
                            "g7": (["Autre"], None), "g8": (None, None)}
        # Rien de plus pour une globale qui n'est sur aucune IHM.
        assert res["globals"]["g8"] == {"name": "libre", "scope": "global", "type": "f64", "ident": "flg::libre", "reads": 0, "writes": 0}
        retire = lambda gid: srv.post("/api/project/globals", {"project": "P", "globals": [g for g in variables if g["id"] != gid]})  # noqa: E731
        for gid, pourquoi in (("g1", "La variable globale « consigne » est encore posée sur la face-avant du VI « Main » : retirez-en d'abord son élément."),
                              ("g7", "La variable globale « canal » est encore posée sur la face-avant du VI « Autre » : retirez-en d'abord son élément."),
                              ("g2", "La variable globale « mesure » est encore posée sur la face-avant du VI « Autre » : retirez-en d'abord son élément."),
                              ("g3", "La variable globale « arrêt » est encore liée par la vue web « principale » : retirez-en d'abord ses éléments."),
                              ("g5", "La variable globale « tours » est encore liée par la vue web « principale » : retirez-en d'abord ses éléments."),
                              ("g6", "La variable globale « titre » est encore liée par la vue web « principale » : retirez-en d'abord ses éléments.")):
            assert retire(gid) == (400, {"error": pourquoi}), gid
        assert retire("g8")[0] == 200
        variables = [g for g in variables if g["id"] != "g8"]
        assert retire("g4")[0] == 200
    with open(os.path.join(d, "globals.json"), encoding="utf-8") as f:
        assert [g["id"] for g in json.load(f)["variables"]] == ["g1", "g2", "g3", "g5", "g6", "g7"]


# --- la face-avant d'un VI exécuté seul --------------------------------------------------------------------------------------

def test_des_globales_sur_la_face_avant(tmp_path):
    """Posée sur la face-avant du VI d'où part le programme, une globale est une commande ou un indicateur de l'espace flg,
    inscrite sous son identifiant : fl_globals.h la déclare ainsi, avec fl_panel.h. Tous les VI la lisent et l'écrivent à
    travers elle : le sous-VI qui lit la consigne prend une copie sous son verrou, celui qui écrit la mesure la montre. Une
    constante reste une constante, qu'un indicateur montre. Une globale qui n'est pas posée reste une variable ordinaire."""
    d = globales(projet(tmp_path, banc(POSEES)))
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    entete, source, sous_vi, face = genere(d, "fl_globals.h"), genere(d, "fl_globals.cpp"), genere(d, "vi_Mesurer.cpp"), genere(d, "face_Main.cpp")
    assert '#include <string>\n\n#include "fl_panel.h"\n\nnamespace flg {\n' in entete
    assert entete.split("namespace flg {")[1] == (
        "\n\n// Constantes du projet.\ninline constexpr double limite = 10.0;   // « limite »\n"
        "\n// Communes à tous les VI du projet ; chacune part de sa valeur initiale au lancement du programme.\n"
        "extern std::string titre;   // « titre »\n"
        "\n// Sur l'IHM du programme : une commande, que la fenêtre règle, ou un indicateur, qu'elle montre. Chacune a son verrou :\n"
        "// une lecture en prend la valeur du moment, une écriture la remplace et la fenêtre la voit.\n"
        "extern flrt::Control<double> consigne;   // « consigne » : ce que la fenêtre règle\n"
        "extern flrt::Indicator<double> mesure;   // « mesure »\n"
        "extern flrt::Control<bool> arret;   // « arrêt »\n"
        "extern flrt::Indicator<int32_t> tours;   // « tours »\n"
        "\n}  // namespace flg\n")
    assert source.split('#include "fl_globals.h"')[1] == (
        "\n\nnamespace flg {\n\nstd::string titre = \"banc\";\n"
        "\n// Sur l'IHM du programme : chacune s'y inscrit sous son identifiant, avant que main commence.\n"
        'flrt::Control<double> consigne("g1", "consigne", 2.5, flrt::PanelScope::Project);\nflrt::Indicator<double> mesure("g2", "mesure", 0.0, flrt::PanelScope::Project);\n'
        'flrt::Control<bool> arret("g3", "arrêt", false, flrt::PanelScope::Project);\nflrt::Indicator<int32_t> tours("g5", "tours", 0, flrt::PanelScope::Project);\n'
        "\n}  // namespace flg\n"
        "\nnamespace {\n\n// Les constantes que l'IHM montre : un indicateur chacune, qui garde sa valeur.\n"
        'flrt::Indicator<double> montre_1("g4", "limite", flg::limite, flrt::PanelScope::Project);\n\n}  // namespace\n')
    # Le sous-VI : fl_panel.h avec la bibliothèque d'exécution, puis les globales ; une copie à chaque lecture.
    assert '#include "fl_runtime.h"\n#include "fl_panel.h"\n#include "fl_globals.h"\n' in sous_vi
    for ligne in ("    // Lecture de la commande « consigne », une variable globale que l'IHM montre [r1]\n    const double consigne_r1 = flg::consigne;\n",
                  "    // Écriture de l'indicateur « mesure », une variable globale que l'IHM montre [w2]\n    flg::mesure = mul_mu;\n",
                  "    const int32_t tours_r5 = flg::tours;\n", "    flg::tours = inc_inc;\n"):
        assert ligne in sous_vi, ligne
    assert "        const bool arret_ra = flg::arret;\n" in face
    strict(d, only=SOURCES)      # le serveur de la face-avant a ses propres bancs (tests/test_panel_transport.py)


def test_la_fenetre_regle_un_sous_vi_ecrit(tmp_path):
    """Le VI exécuté seul : la valeur de départ que donne l'éditeur arrive à la globale, qui existe pourtant avant main ;
    le sous-VI lit ce que la fenêtre règle ; ce qu'il écrit se lit ; une globale tracée garde chacune de ses écritures ; la
    constante se lit ; un indicateur ne se règle pas ; un bouton ne s'arme pas sur une globale, ni au départ ni ensuite ; la
    globale « arrêt » finit la boucle, et les dernières valeurs restent dans final.json."""
    d = globales(projet(tmp_path, banc(POSEES)))
    e = lance_seul(d, "Main", values={"g1": 4.0, "g2": 99.0}, traced={"g5": 64}, latched=["g3"])
    try:
        e.attend(lambda v: v.get("g5", 0) >= 3)
        assert e.values["g1"] == 4 and e.values["g2"] == 8 and e.values["g3"] is False and e.values["g4"] == 10        # 99, donné à un indicateur, est ignoré
        assert e.regle("g1", 7.5) == OUI
        e.attend(lambda v: v["g2"] == 15)
        e.refuse("g2", 1, "indicateur")
        e.refuse("g4", 1, "indicateur")
        # Un bouton ne s'arme pas sur une globale : la demande est refusée, et la globale garde sa valeur.
        res = e.regle("g3", True, latch=True)
        assert res["ok"] is False and res["error"].startswith("« arrêt » est une variable globale : un bouton ne s'y arme pas, plusieurs VI la lisent."), res
        e.etat()
        assert e.values["g3"] is False and e.done is False
        # La trace : chaque écriture de « tours », une par tour, sans trou.
        st = e.etat(since=0)
        points = st["trails"]["g5"]["p"][1::2]
        assert len(points) >= 3 and points == list(range(points[0], points[0] + len(points))), points
        assert e.regle("g3", True) == OUI
        valeurs, code, out, err = fini(e)
    finally:
        e.tue()
    assert code == 0 and out == "" and err == "", (code, out, err)
    assert valeurs["g1"] == 7.5 and valeurs["g2"] == 15 and valeurs["g3"] is True and valeurs["g4"] == 10 and valeurs["g5"] >= 3


def test_sans_ihm_le_code_ne_change_pas(tmp_path):
    """Sans IHM, rien ne change : le programme console d'un projet dont la face-avant montre des globales est, à l'octet
    près, celui du même projet sans face-avant — que l'IHM soit éteinte, ou écartée par « --sans-ihm ». Il en va de même
    d'une DLL et d'une bibliothèque statique, que l'IHM soit la face-avant ou une vue web. Et un VI exécuté seul dont la
    face-avant ne montre aucune globale garde des globales ordinaires."""
    sans = globales(projet(tmp_path / "sans", banc()))
    avec = globales(projet(tmp_path / "avec", banc(POSEES)))
    allumee = avec_ihm(globales(projet(tmp_path / "allumee", banc(POSEES))), {"on": True, "stop": "g3"})
    for d, options in ((sans, ()), (avec, ()), (allumee, ("--sans-ihm",))):
        code, out = cli("gen", d, *options)
        assert code == 0, out
    fichiers = sorted(os.listdir(os.path.join(sans, "build", "gen")))
    assert "fl_panel.h" not in fichiers and "fl_globals.cpp" in fichiers
    for d in (avec, allumee):
        assert sorted(os.listdir(os.path.join(d, "build", "gen"))) == fichiers
        for f in fichiers:
            assert genere(d, f) == genere(sans, f), f
    assert "extern double consigne;" in genere(sans, "fl_globals.h") and "flrt::" not in genere(sans, "fl_globals.h")
    # Une bibliothèque n'a pas d'IHM : la DLL et la .lib du projet sont les mêmes, que ses globales soient montrées ou non.
    dessinee = vue(globales(projet(tmp_path / "dessinee", banc())), DESSIN, {})
    for d in (sans, allumee, dessinee):
        manifeste(d, exports=["Mesurer"])
    for sortie in ("dll", "lib"):
        for d in (sans, allumee, dessinee):
            code, out = cli("gen", d, "--sortie", sortie)
            assert code == 0, out
        fichiers = sorted(os.listdir(os.path.join(sans, "build", "gen")))
        assert "fl_panel.h" not in fichiers and "bib_P.cpp" in fichiers
        for d in (allumee, dessinee):
            assert sorted(os.listdir(os.path.join(d, "build", "gen"))) == fichiers, sortie
            for f in fichiers:
                assert genere(d, f) == genere(sans, f), (sortie, f)
    # Exécuté seul, « Mesurer » n'a pas de globale sur sa face-avant : des variables ordinaires, là aussi.
    code, out = cli("gen", avec, "--face", "Mesurer")
    assert code == 0, out
    assert genere(avec, "fl_globals.h") == genere(sans, "fl_globals.h") and genere(avec, "fl_globals.cpp") == genere(sans, "fl_globals.cpp")
    assert "const double mul_mu = flg::consigne * 2.0;" in genere(avec, "face_Mesurer.cpp")


def test_ce_que_la_face_avant_ignore_et_signale(tmp_path):
    """L'élément d'une globale qui n'existe plus, qui n'a pas d'élément sur une IHM (une file d'attente), ou dont l'identifiant
    est aussi celui d'une variable du VI, est ignoré : l'analyse le dit par un avertissement du VI, et le programme se
    construit sans lui. Une constante posée en commande reste un indicateur. Une commande que le diagramme écrit, lui-même
    ou par un sous-VI, est signalée : le réglage de la fenêtre et l'écriture du diagramme se défont l'un l'autre. Un bouton
    armé posé sur une globale l'est aussi : il commute."""
    variables = GLOBALES + [{"id": "g7", "name": "canal", "type": "queue<f64>"}, {"id": "v9", "name": "homonyme", "type": "i32"}]
    elements = [{"global": "g2", "role": "control", "x": 40, "y": 40},        # « mesure », que « Mesurer » écrit
                {"global": "g4", "role": "control", "x": 40, "y": 100},      # une constante
                {"global": "g7", "x": 40, "y": 160}, {"global": "g99", "x": 40, "y": 220}, {"global": "v9", "x": 40, "y": 280},
                {"global": "g3", "role": "control", "x": 40, "y": 340, "style": "button", "action": "latch-release"}]
    d = globales(projet(tmp_path, banc(elements, variables=[var("v9", "locale", "i32", "local", 0)])), variables)
    code, out = cli("check", d)
    assert code == 0 and "erreur" not in out.replace("aucune erreur", ""), out
    debut = "avertissement [Main] : La face-avant montre "
    assert out.splitlines()[:-1] == [
        debut + "la variable globale « mesure » en commande, et le diagramme l'écrit (VI « Mesurer ») : une écriture du diagramme remplace ce qu'on vient de régler dans la "
                "fenêtre, et un réglage fait entre une lecture et l'écriture qui la suit se perd. Posez-la en indicateur si seul le diagramme doit l'écrire.",
        debut + "la variable globale « canal » (file d'attente de flottants (DBL)) : ce type ne se montre pas sur une IHM. Son élément est ignoré.",
        debut + "une variable globale qui n'existe plus (« g99 ») : son élément est ignoré. Ouvrez le VI dans l'éditeur et enregistrez-le : l'élément en est retiré.",
        debut + "la variable globale « homonyme », dont l'identifiant (« v9 ») est aussi celui d'une variable du VI : la fenêtre ne les distinguerait pas. Son élément est ignoré.",
        debut + "la variable globale « arrêt » sous un bouton armé (« latch-release ») : sur une globale, un bouton commute — plusieurs VI la lisent, et le premier désarmerait "
                "le bouton pour les autres. Choisissez une action de commutation.",
    ], out
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    entete, source = genere(d, "fl_globals.h"), genere(d, "fl_globals.cpp")
    assert "extern flrt::Control<double> mesure;" in entete and "extern flrt::Control<bool> arret;" in entete
    assert "inline constexpr double limite = 10.0;" in entete and 'flrt::Indicator<double> montre_1("g4", "limite", flg::limite, flrt::PanelScope::Project);' in source
    assert "extern int32_t homonyme;" in entete and "canal;" in entete and "flrt::Control<flrt::Queue" not in entete and "g99" not in source
    # La commande d'arrêt nommée par l'IHM : une globale posée en commande, booléenne — pas un indicateur, pas un nombre.
    for stop, attendue in (("g3", True), ("g2", False), ("g5", False), ("g99", False)):
        avec_ihm(globales(projet(tmp_path / stop, banc(POSEES + [{"global": "g99"}]))), {"on": True, "stop": stop})
        assert cli("gen", str(tmp_path / stop / "P"))[0] == 0
        assert ('    ihm.stop = "g3";' in genere(str(tmp_path / stop / "P"), "main.cpp")) is attendue, stop


def test_un_registre_sur_une_globale_montree(tmp_path):
    """Un registre de boucle posé sur une globale que la face-avant montre : la boucle en prend la valeur du moment au début
    de chaque tour, et l'écrit à la fin, à travers l'indicateur — chaque tour se voit dans la fenêtre."""
    dedans = ([node("n4", "num.inc", 30, 60)], [wire(10, ("n2", "t1"), ("n4", "x")), wire(11, ("n4", "out"), ("n2", "t1"))])
    principal = ([const("c1", "i32", 5, 20, 60), loop("n2", "for", 160, 20, 360, 200, [reg("t1", 60, "g5")], [dedans])],
                 [wire(1, ("c1", "out"), ("n2", "n"))], [], [{"global": "g5", "x": 40, "y": 40}])
    d = globales(projet(tmp_path, {"Main": principal}))
    assert verifie(d) == (0, [], [])
    e = lance_seul(d, "Main", traced={"g5": 16})
    assert ("    // Registre sur « tours » : la boucle la lit au début de chaque tour, et l'écrit à la fin\n    for (int32_t i_n2 = 0; i_n2 < 5; ++i_n2) {\n"
            "        const int32_t tours_n2 = flg::tours;   // valeur au début du tour\n") in genere(d, "face_Main.cpp")
    assert "        flg::tours = inc_n4;\n" in genere(d, "face_Main.cpp")
    assert fini(e) == ({"g5": 5}, 0, "", "")
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp", "fl_globals.cpp"))


def test_un_vi_generique_et_du_code_ecrit_a_la_main(tmp_path):
    """Tout ce qui nomme une globale liée la voit comme la commande ou l'indicateur qu'elle est devenue : un VI générique,
    dans chacune de ses spécialisations ; un nœud de code, dans un VI qui accède à une globale ; un fichier libre de code/, qui
    inclut fl_globals.h — et reçoit fl_panel.h avec lui. Un projet qui a des macros se compile de même."""
    generique = ([rd("r1", "x", 0, 0), rd("rg", "g1", 0, 60), node("m", "num.mul", 120, 0), wr("w1", "y", 240, 0), const("c7", "i32", 7, 0, 140), wr("wt", "g5", 240, 140)],
                 [wire(1, ("r1", "out"), ("m", "x")), wire(2, ("rg", "out"), ("m", "y")), wire(3, ("m", "out"), ("w1", "in")), wire(4, ("c7", "out"), ("wt", "in"))],
                 [var("x", "x", "num", "in"), var("y", "y", "auto", "out")])
    sorties = [var("v1", "a", "f64", "out", 0), var("v2", "b", "f64", "out", 0), var("v3", "c", "f64", "out", 0), var("v4", "d", "f64", "out", 0), var("v5", "e", "string", "out", "")]
    principal = ([const("k1", "f64", 3, 20, 20), node("a1", "subvi", 160, 20, vi="Fois"), wr("o1", "v1", 320, 20),
                  const("k2", "i32", 4, 20, 120), node("a2", "subvi", 160, 120, vi="Fois"), wr("o2", "v2", 320, 120),
                  code("cd", 20, 240, "flg::mesure = flg::consigne + 1;\nlu = flg::mesure;", (), (("p1", "lu", "f64"),)), wr("o3", "v3", 360, 240),
                  node("fb", "fn.outil.doubler", 20, 420), wr("o4", "v4", 360, 420), rd("rz", "g6", 20, 520), wr("o5", "v5", 360, 520)],
                 [wire(1, ("k1", "out"), ("a1", "x")), wire(2, ("a1", "y"), ("o1", "in")), wire(3, ("k2", "out"), ("a2", "x")), wire(4, ("a2", "y"), ("o2", "in")),
                  wire(5, ("cd", "p1"), ("o3", "in")), wire(6, ("fb", "result"), ("o4", "in")), wire(7, ("rz", "out"), ("o5", "in"))],
                 sorties, POSEES + [{"var": v["id"], "x": 300, "y": 40 + 60 * i} for i, v in enumerate(sorties)])
    d = globales(projet(tmp_path, {"Main": principal, "Fois": generique}))
    write_macros(d, [{"name": "ESSAI", "value": "1"}])
    code_libre(d, outil_h="#pragma once\n\nnamespace outil {\n// Le double de la consigne du projet.\ndouble doubler();\n}\n",
               outil_cpp='#include "outil.h"\n\n#include "fl_globals.h"\n\nnamespace outil {\ndouble doubler()\n{\n    const double c = flg::consigne;\n'
                         "    flg::tours = 12;\n    return c * 2;\n}\n}\n")
    assert verifie(d) == (0, [], [])
    e = lance_seul(d, "Main", values={"g1": 4.0})
    fois = genere(d, "vi_Fois.cpp")
    assert '#include "fl_runtime.h"\n#include "fl_panel.h"\n#include "fl_macros.h"\n#include "fl_globals.h"\n' in fois
    assert fois.count("    const double consigne_rg = flg::consigne;\n") == 2 and fois.count("    flg::tours = 7;\n") == 2
    # Le nœud de code : consigne + 1 ; le fichier libre : consigne × 2 ; le VI générique : x × consigne, et le dernier à écrire « tours ».
    assert fini(e) == ({"g1": 4, "g2": 5, "g3": False, "g4": 10, "g5": 7, "v1": 12, "v2": 16, "v3": 5, "v4": 8, "v5": "banc"}, 0, "a = 12\nb = 16\nc = 5\nd = 8\ne = banc\n", "")
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp", "vi_Fois.cpp", "fl_globals.cpp"))


def test_depuis_l_outil(tmp_path):
    """L'éditeur exécute un VI seul par /api/face/run : la valeur de départ d'une globale posée en commande lui est donnée
    comme celle d'une variable du VI, /api/face/set la règle pendant que le VI tourne, et refuse d'y armer un bouton."""
    d = globales(projet(tmp_path, banc(POSEES)))
    with Server(workspace=str(tmp_path)) as srv:
        code_, res = srv.post("/api/face/run", {"project": "P", "vi": "Main", "values": {"g1": 4}, "latched": ["g3"], "traced": {"g5": 16}})
        assert code_ == 200 and res["job"] > 0, res
        valeurs, etat = attend_etat(srv, lambda s, v: v.get("g5", 0) >= 3)
        assert valeurs["g1"] == 4 and valeurs["g2"] == 8 and valeurs["g4"] == 10 and valeurs["g3"] is False and etat["done"] is False
        assert srv.post("/api/face/set", {"id": "g1", "value": 6})[1]["ok"] is True
        attend_etat(srv, lambda s, v: v.get("g2") == 12)
        res = srv.post("/api/face/set", {"id": "g3", "value": True, "latch": True})[1]
        assert res["ok"] is False and "un bouton ne s'y arme pas" in res["error"], res
        assert srv.post("/api/face/set", {"id": "g3", "value": True})[1]["ok"] is True
        valeurs, etat = attend_etat(srv, lambda s, v: s.get("done") is True)
        assert etat["code"] == 0 and valeurs["g3"] is True and valeurs["g2"] == 12
        assert srv.wait_job()[0]["ok"]
    with open(os.path.join(d, "build", "face", "face_Main", "init.json"), encoding="utf-8") as f:
        init = json.load(f)
    assert init["values"] == {"g1": 4} and init["latched"] == ["g3"] and init["traced"] == {"g5": 16}


# --- l'IHM du programme ----------------------------------------------------------------------------------------------------

def test_l_ihm_du_programme(tmp_path, lance):
    """La face-avant du VI principal est l'IHM du programme : panel.json donne à la page les globales posées, avec leur type,
    et leurs éléments. Le programme vit par ses globales : la fenêtre règle la consigne, que le sous-VI lit ; il écrit la
    mesure, qu'elle montre ; chaque écriture d'une globale tracée lui arrive. La fenêtre se ferme : la globale « arrêt »
    passe à vrai, et le diagramme finit de lui-même."""
    d = avec_ihm(globales(projet(tmp_path, banc(POSEES + [{"global": "g99", "x": 1, "y": 1}]), nom="Banc")), {"on": True, "zone": {"x": 0, "y": 0, "w": 400, "h": 360}, "stop": "g3"})
    construit(d)
    principal = genere(d, "main.cpp")
    assert '    ihm.stop = "g3";   // la commande que la fermeture de la fenêtre met à vrai\n' in principal and "flg::" not in principal
    panel = panel_de(principal)
    assert panel["variables"] == [] and panel["items"] == POSEES                    # l'élément d'une globale disparue n'y est pas
    assert [(g["id"], g["name"], g["type"], g.get("const", False), g.get("default")) for g in panel["globals"]] == [
        ("g1", "consigne", "f64", False, 2.5), ("g2", "mesure", "f64", False, None), ("g3", "arrêt", "bool", False, None), ("g4", "limite", "f64", True, 10), ("g5", "tours", "i32", False, None)]
    i = lance(programme(d), bonjour=False, env=VITE)
    assert i.bonjour("p1", traced={"g5": 32}) == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("g5", 0) >= 3)
    assert i.valeurs["g1"] == 2.5 and i.valeurs["g2"] == 5 and i.valeurs["g4"] == 10 and i.valeurs["g3"] is False
    assert i.regle("g1", 4)[1]["ok"] is True and i.regle("g2", 1)[1]["ok"] is False and i.regle("g4", 1)[1]["ok"] is False
    i.attend(lambda p: p.valeurs.get("g2") == 8)
    trace = i.etat(0)["trails"]["g5"]
    assert trace["p"][1::2] == list(range(trace["at"] + 1, trace["at"] + 1 + len(trace["p"]) // 2)) and len(trace["p"]) >= 6
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0 and i.sorties == []
    assert i.erreurs == [i.erreurs[0]] and i.erreurs[0].startswith("IHM : http://127.0.0.1:")


# --- des tâches -------------------------------------------------------------------------------------------------------------

def test_une_globale_que_des_taches_se_partagent(tmp_path):
    """Une globale que l'IHM montre et que des tours parallèles se partagent garde le verrou commun des variables
    partagées, en plus du sien : la section exclusive du sous-VI protège toujours « lire, ajouter, écrire », et rien ne se
    perd. Le VI s'exécute seul, depuis sa face-avant, et son total est exact."""
    ajouter = ([section("s1", 40, 20, 300, 110, [rd("r1", "g1", 10, 30), rd("r2", "v1", 10, 70), node("a1", "num.add", 110, 40), wr("w1", "g1", 200, 40)],
                        [wire(1, ("r1", "out"), ("a1", "x")), wire(2, ("r2", "out"), ("a1", "y")), wire(3, ("a1", "out"), ("w1", "in"))])],
               [], [var("v1", "x", "i32", "in", 0)])
    boucle = parallel(struct("f1", "for", 100, 20, 300, 140, frames=[([node("c1", "subvi", 100, 40, vi="Ajouter")], [wire(10, ("f1", "i"), ("c1", "v1"))])]), 4)
    principal = ([sequence("q1", 10, 10, 640, 220, [([const("n1", "i32", 400, 10, 40), boucle], [wire(1, ("n1", "out"), ("f1", "n"))]),
                                                   ([rd("r9", "g1", 20, 40), wr("w9", "v2", 120, 40)], [wire(2, ("r9", "out"), ("w9", "in"))])])],
                 [], [var("v2", "somme", scope="out")], [{"global": "g1", "x": 40, "y": 40}])
    d = globales(projet(tmp_path, {"Main": principal, "Ajouter": ajouter}), [{"id": "g1", "name": "total", "type": "i32", "default": 0}])
    assert verifie(d) == (0, [], [])
    for _ in range(3):
        e = lance_seul(d, "Main", traced={"g1": 1024})
        try:
            valeurs, code, out, err = fini(e)
        finally:
            e.tue()
        assert code == 0 and err == "" and out == "somme = 79800\n" and valeurs["g1"] == 79800 and valeurs["v2"] == 79800, (code, out, err, valeurs)
    sous_vi = genere(d, "vi_Ajouter.cpp")
    assert "#define FLRT_TASKS" in sous_vi and '#include "fl_panel.h"\n' in sous_vi
    assert 'const flrt::Guard section_s1(flrt::Lock::Shared, "VI « Ajouter », section exclusive s1");' in sous_vi
    assert ("        // Lecture de l'indicateur « total », une variable globale que l'IHM montre, partagée entre des tâches [r1]\n"
            "        const int32_t total_r1 = flrt::shared_get(flg::total);\n") in sous_vi
    assert "        flrt::shared_set(flg::total, add_a1);\n" in sous_vi
    assert "const int32_t total_r9 = flrt::shared_get(flg::total);" in genere(d, "face_Main.cpp")
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp", "vi_Ajouter.cpp", "fl_globals.cpp"))


# --- chaque type ----------------------------------------------------------------------------------------------------------

def test_les_types_d_une_globale(tmp_path):
    """Les types qui vont sur une face-avant vont aussi sur une globale montrée : un texte, un tableau, une matrice (tous les
    fichiers qui incluent fl_panel.h la demandent de même), une énumération et un cluster du projet (fl_panel_types.h), un
    entier en hexadécimal. Le sous-VI recopie chaque commande dans son indicateur."""
    # (nom, type, valeur initiale écrite dans globals.json, valeur lue au départ, valeur réglée) : une énumération part de sa
    # première valeur, un cluster de celles de ses champs.
    sortes = [("s", "string", "été", "été", "Noël \"x\""), ("t", "f64[]", [1, 2.5], [1, 2.5], [3, "Infinity"]), ("m", "mat", [[1, 2], [3, 4]], [[1, 2], [3, 4]], [[5]]),
              ("e", "Couleur", None, 0, -2), ("p", "Point", None, {"f1": 0, "f2": 1.5}, {"f1": 3, "f2": 1.5}), ("h", "u8", 255, 255, 16), ("b", "bool", False, False, True)]
    variables, noeuds, fils, elements = [], [], [], []
    for k, (nom, typ, depart, _, _) in enumerate(sortes):
        variables += [{"id": "c" + nom, "name": "commande " + nom, "type": typ, **({} if depart is None else {"default": depart}), **({"base": "hex"} if nom == "h" else {})},
                      {"id": "i" + nom, "name": "indicateur " + nom, "type": typ, **({"default": []} if typ == "mat" else {})}]
        noeuds += [rd(f"r{k}", "c" + nom, 40, 40 + 60 * k), wr(f"w{k}", "i" + nom, 300, 40 + 60 * k)]
        fils.append(wire(k, (f"r{k}", "out"), (f"w{k}", "in")))
        elements += [{"global": "c" + nom, "role": "control", "x": 40, "y": 40 + 60 * k}, {"global": "i" + nom, "x": 300, "y": 40 + 60 * k}]
    variables.append({"id": "fin", "name": "fin", "type": "bool"})
    elements.append({"global": "fin", "role": "control", "x": 40, "y": 600})
    dedans = ([node("s", "subvi", 40, 40, vi="Copier"), const("c5", "i32", 5, 40, 140), node("at", "time.wait", 200, 130), rd("ra", "fin", 200, 220)],
              [wire(1, ("c5", "out"), ("at", "ms")), wire(2, ("ra", "out"), ("L", "stop"))])
    boucle = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 520, "h": 320, "tunnels": [], "frames": [{"nodes": dedans[0], "wires": dedans[1]}]}
    d = globales(projet(tmp_path, {"Main": ([boucle], [], [], elements), "Copier": (noeuds, fils, [])}, types=TYPES), variables)
    assert verifie(d) == (0, [], [])
    e = lance_seul(d, "Main")
    try:
        e.attend(lambda v: all(v.get("i" + nom) == lue for nom, _, _, lue, _ in sortes))
        for nom, _, _, _, valeur in sortes:
            assert e.regle("c" + nom, valeur) == OUI, nom
        e.attend(lambda v: all(v.get("i" + nom) == valeur for nom, _, _, _, valeur in sortes))
        e.refuse("ce", 7, "ce n'est pas une valeur de « Couleur »")
        assert e.regle("fin", True) == OUI
        valeurs, code, out, err = fini(e)
    finally:
        e.tue()
    assert code == 0 and err == "", (code, err)
    entete, source, sous_vi = genere(d, "fl_globals.h"), genere(d, "fl_globals.cpp"), genere(d, "vi_Copier.cpp")
    matrice = "#define FLRT_PANEL_MATRIX   // face-avant : une matrice y est posée (fl_panel.h)\n"
    assert "#ifndef FLRT_PANEL_MATRIX\n" + matrice + '#endif\n#include "fl_panel.h"\n#include "fl_panel_types.h"\n' in entete
    assert matrice + '#include "fl_runtime.h"\n#include "fl_panel.h"\n#include "fl_algebra.h"\n#include "fl_types.h"\n#include "fl_panel_types.h"\n#include "fl_globals.h"\n' in sous_vi
    assert matrice in source and matrice in genere(d, "face_Main.cpp") and matrice in genere(d, "face_Main_main.cpp")
    assert "extern flrt::Control<flrt::Matrix> commande_m;" in entete and "extern flrt::Indicator<flt::Point> indicateur_p;" in entete
    assert 'flrt::Control<uint8_t> commande_h("ch", "commande h", ' in source
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp", "vi_Copier.cpp", "fl_globals.cpp"))


# --- la vue web -------------------------------------------------------------------------------------------------------------

DESSIN = {"format": 2, "window": {"title": "Banc", "w": 400, "h": 300, "stop": "arrêt"}, "items": [
    {"id": "consigne", "kind": "slider", "var": "consigne", "role": "control", "x": 20, "y": 20, "w": 200, "max": 10},
    {"id": "mesure", "kind": "field", "var": "g2", "x": 20, "y": 80},
    {"id": "arret", "kind": "switch", "var": "arrêt", "role": "control", "x": 20, "y": 140},
    {"id": "limite", "kind": "field", "var": "limite", "role": "control", "x": 20, "y": 200},
    {"id": "courbe", "kind": "chart", "var": "g2", "x": 240, "y": 20, "w": 150, "h": 100, "more": ["tours"]},
]}


def dessine(root, modele=None, elements=None, nom="Banc", variables=None, vi_variables=()):
    """Le banc, dont l'IHM est une vue web dessinée."""
    return vue(globales(projet(root, banc(elements, variables=vi_variables), nom=nom), variables), DESSIN if modele is None else modele, {})


def test_une_vue_lie_des_globales(tmp_path):
    """Un élément d'une vue dessinée montre une globale, nommée par son nom ou par son identifiant, avec le rôle qu'il lui
    donne ; un graphe en trace une autre. vue.json les donne à la page après les variables du VI principal, dans l'ordre du
    projet : leur portée (« global »), leur rôle, leur type, leur valeur initiale — une constante est toujours un
    indicateur. La commande d'arrêt de la fenêtre est une globale liée en commande. Le code est celui d'une face-avant : des
    commandes et des indicateurs de l'espace flg."""
    d = dessine(tmp_path)
    assert verifie(d) == (0, [], [])
    code, out = cli("gen", d)
    assert code == 0, out
    v = vue_json(d)
    assert v["stop"] == "g3"
    assert [(x["id"], x["name"], x["scope"], x["role"], x["type"], x.get("default"), x.get("const", False)) for x in v["variables"]] == [
        ("g1", "consigne", "global", "control", "f64", 2.5, False), ("g2", "mesure", "global", "indicator", "f64", None, False), ("g3", "arrêt", "global", "control", "bool", None, False),
        ("g4", "limite", "global", "indicator", "f64", 10, True), ("g5", "tours", "global", "indicator", "i32", None, False)]
    assert v["variables"][0]["shape"] == "n" and v["variables"][2]["shape"] == "b"
    elements = {x["id"]: x for x in v["items"]}
    assert elements["consigne"]["var"] == "g1" and elements["arret"]["var"] == "g3" and elements["courbe"] == {**DESSIN["items"][4], "more": ["g5"]}
    entete, principal = genere(d, "fl_globals.h"), genere(d, "main.cpp")
    for ligne in ("extern flrt::Control<double> consigne;", "extern flrt::Indicator<double> mesure;", "extern flrt::Control<bool> arret;", "extern flrt::Indicator<int32_t> tours;",
                  "extern std::string titre;", "inline constexpr double limite = 10.0;"):
        assert ligne in entete, ligne
    assert 'flrt::Indicator<double> montre_1("g4", "limite", flg::limite, flrt::PanelScope::Project);' in genere(d, "fl_globals.cpp")
    assert '    ihm.stop = "g3";   // la commande que la fermeture de la fenêtre met à vrai\n' in principal
    assert "const double consigne_r1 = flg::consigne;" in genere(d, "vi_Mesurer.cpp")
    # Une vue écrite à la main : « vars » nomme les globales, avec leur rôle.
    main = dessine(tmp_path / "main", {"format": 1, "window": {"stop": "g3"}, "page": "index.html",
                                       "vars": [{"var": "consigne", "role": "control"}, {"var": "g3", "role": "control"}, {"var": "tours"}, {"var": "limite", "role": "control"}]})
    with open(os.path.join(main, "ihm", "principale", "index.html"), "w", encoding="utf-8") as f:
        f.write("<!doctype html><title>Banc</title><script src=\"filaire.js\"></script>")
    assert verifie(main) == (0, [], [])
    assert cli("gen", main)[0] == 0
    assert [(x["id"], x["scope"], x["role"]) for x in vue_json(main)["variables"]] == [("g1", "global", "control"), ("g3", "global", "control"), ("g4", "global", "indicator"),
                                                                                         ("g5", "global", "indicator")]
    assert "extern double mesure;" in genere(main, "fl_globals.h") and "extern flrt::Indicator<int32_t> tours;" in genere(main, "fl_globals.h")
    # Sans IHM, le même programme console que sans vue.
    sans = globales(projet(tmp_path / "sans", banc(), nom="Banc"))
    assert cli("gen", sans)[0] == 0 and cli("gen", d, "--sans-ihm")[0] == 0
    for f in sorted(os.listdir(os.path.join(sans, "build", "gen"))):
        assert genere(d, f) == genere(sans, f), f


def test_ce_que_la_vue_refuse_et_signale(tmp_path):
    """Une globale liée par une vue n'a qu'un rôle ; son type doit se montrer ; elle ne porte pas l'identifiant d'une
    variable du VI principal ; la commande d'arrêt doit être liée en commande. Une variable que la vue nomme et qui n'est ni
    au VI principal ni parmi les globales est refusée. Une globale réglée par la fenêtre et écrite par le diagramme est
    signalée, comme un bouton armé (« latch ») posé sur une globale."""
    def avec(items, window=None, **k):
        return verifie(dessine(tmp_path / str(len(os.listdir(tmp_path))), {"format": 2, "window": window or {}, "items": items}, **k))
    champ = {"id": "a", "kind": "field", "x": 0, "y": 0}
    v = "La vue web « principale »"
    assert avec([{**champ, "var": "consigne", "role": "control"}, {**champ, "id": "b", "var": "g1"}]) == (
        1, [v + " montre « consigne » une fois en commande et une fois en indicateur (l'élément « b ») : une variable globale n'a qu'un rôle."], [])
    assert avec([{**champ, "var": "canal"}], variables=GLOBALES + [{"id": "g7", "name": "canal", "type": "queue<f64>"}]) == (
        1, [v + " : l'élément « a » (un champ) montre « canal » (file d'attente de flottants (DBL)) : ce type ne se montre pas sur une IHM."], [])
    assert avec([{**champ, "var": "homonyme"}], variables=GLOBALES + [{"id": "v9", "name": "homonyme", "type": "i32"}], vi_variables=[var("v9", "locale", "i32", "local", 0)]) == (
        1, [v + " : l'élément « a » (un champ) montre « homonyme » : l'identifiant de cette variable globale (« v9 ») est aussi celui d'une variable du VI principal « Main » : "
            "la fenêtre ne les distinguerait pas."], [])
    assert avec([{**champ, "var": "inconnue"}]) == (
        1, [v + " : l'élément « a » (un champ) montre « inconnue » : le VI principal « Main » n'a pas de variable « inconnue », et le projet n'a pas de variable globale de ce "
            "nom (ni de cet identifiant)."], [])
    assert avec([{**champ, "kind": "led", "var": "arrêt"}], {"stop": "arrêt"}) == (
        1, ["La commande d'arrêt de la vue web « principale » (« stop » : « arrêt ») n'est pas une commande booléenne de la vue : une variable globale se lie en commande par un "
            "élément, ou par « vars »."], [])
    assert avec([{**champ, "var": "mesure", "role": "control"}]) == (
        0, [], [v + " règle la variable globale « mesure », une commande, et le diagramme l'écrit (VI « Mesurer ») : une écriture du diagramme remplace ce qu'on vient de régler "
                "dans la fenêtre, et un réglage fait entre une lecture et l'écriture qui la suit se perd. Liez-la en indicateur si seul le diagramme doit l'écrire."])
    assert avec([{**champ, "kind": "button", "var": "arrêt", "role": "control", "action": "latch-press"}]) == (
        0, [], [v + " : l'élément « a » (un bouton) arme un bouton (« latch-press ») sur la variable globale « arrêt » : sur une globale, un bouton commute — plusieurs VI la "
                "lisent, et le premier désarmerait le bouton pour les autres. Choisissez une action de commutation."])
    # Une constante dite « commande » : un indicateur, sans rien dire — son rôle ne se choisit pas.
    d = dessine(tmp_path / "constante", {"format": 2, "items": [{**champ, "var": "limite", "role": "control"}]})
    assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0
    assert [(x["id"], x["role"]) for x in vue_json(d)["variables"]] == [("g4", "indicator")]


def test_le_programme_d_une_vue(tmp_path, lance):
    """Le programme d'une vue qui lie des globales : la page règle la consigne, que le sous-VI lit ; elle lit la mesure qu'il
    écrit, et la constante ; elle trace chaque écriture de « tours ». La fenêtre se ferme : la globale d'arrêt passe à vrai,
    et le programme finit."""
    d = dessine(tmp_path)
    construit(d)
    i = lance(programme(d), bonjour=False, env=VITE)
    assert i.bonjour("p1", traced={"g5": 32}) == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("g5", 0) >= 3)
    assert i.valeurs["g1"] == 2.5 and i.valeurs["g2"] == 5 and i.valeurs["g4"] == 10 and i.valeurs["g3"] is False
    assert i.regle("g1", 4)[1]["ok"] is True and i.regle("g2", 1)[1]["ok"] is False and i.regle("g4", 1)[1]["ok"] is False
    i.attend(lambda p: p.valeurs.get("g2") == 8)
    trace = i.etat(0)["trails"]["g5"]
    assert trace["p"][1::2] == list(range(trace["at"] + 1, trace["at"] + 1 + len(trace["p"]) // 2)) and len(trace["p"]) >= 6
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0 and i.sorties == []


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoGlobalesIHM, un banc de mesure qui vit par les globales du projet : son VI principal n'a pas une variable, sa vue
    dessinée ne lie que des globales. Le projet se vérifie sans une remarque. La fenêtre règle la consigne, que le sous-VI
    Mesurer lit ; elle montre la tension qu'il écrit, le voyant que Juger allume deux niveaux plus bas, le compte des
    mesures et la tolérance, une constante ; son bouton « Arrêter » commute la globale que la boucle lit, et la fenêtre se
    ferme. Chaque VI a sa face-avant, où les mêmes globales sont posées : Juger s'exécute seul, sa consigne réglée."""
    d = str(tmp_path / "DemoGlobalesIHM")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoGlobalesIHM", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert sorted(os.listdir(os.path.join(d, "ihm", "principale"))) == ["vue.ihm.json"]
    vis = {nom: json.loads(lit(d, nom + ".vi.json")) for nom in ("Main", "Mesurer", "Juger")}
    assert [vi["format"] for vi in vis.values()] == [45, 45, 45]
    assert [[v["name"] for v in vi.get("variables", [])] for vi in vis.values()] == [[], [], ["valeur"]]
    assert [[i.get("global", i.get("var")) for i in vi["panel"]["items"]] for vi in vis.values()] == [["g1", "g2", "g6", "g3", "g4", "g5"], ["g1", "g3", "g4", "g5"], ["v1", "g1", "g2", "g4"]]
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    assert i.brut("GET", "/")[2] == ressource("web/vue.html")
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["fit"], v["end"], v["stop"], v["drawn"]) == ("Banc de mesure", 760, 440, "scale", "close", "g6", True)
    assert [(x["id"], x["name"], x["scope"], x["role"]) for x in v["variables"]] == [
        ("g1", "consigne", "global", "control"), ("g2", "tolérance", "global", "indicator"), ("g3", "tension", "global", "indicator"),
        ("g4", "dans la tolérance", "global", "indicator"), ("g5", "mesures", "global", "indicator"), ("g6", "arrêter", "global", "control")]
    assert [(x["id"], x["kind"], x.get("var")) for x in v["items"]] == [
        ("titre", "label", None), ("commandes", "frame", None), ("mesures", "frame", None), ("consigne", "slider", "g1"), ("saisie", "field", "g1"), ("tolerance", "field", "g2"),
        ("arreter", "button", "g6"), ("tension", "field", "g3"), ("voyant", "led", "g4"), ("compte", "field", "g5"), ("courbe", "chart", "g3")]
    pres = lambda x, consigne: abs(x - consigne) <= 0.3001            # la tension : la consigne, à 0,3 V près
    assert i.bonjour("p1", traced={"g3": 300}) == (200, {"ok": True})
    i.attend(lambda p: p.valeurs.get("g5", 0) >= 3)
    assert pres(i.valeurs["g3"], 5) and i.valeurs["g2"] == 0.2 and i.valeurs["g1"] == 5
    assert i.regle("g1", 8)[1]["ok"] is True and i.regle("g2", 1)[1]["ok"] is False and i.regle("g3", 1)[1]["ok"] is False
    i.attend(lambda p: pres(p.valeurs["g3"], 8))
    # Le voyant suit la tension : vrai dans la tolérance, faux en dehors — les deux se voient en quelques dizaines de mesures.
    # (Un état lu entre l'écriture de la tension et celle du voyant montre l'une sans l'autre : on n'attend que les deux cas.)
    vus = set()

    def juge(p):
        if pres(p.valeurs["g3"], 8):
            vus.add((abs(p.valeurs["g3"] - 8) <= 0.2, p.valeurs["g4"]))
        return {(True, True), (False, False)} <= vus
    i.attend(juge, delai=30)
    trace = i.etat(0)["trails"]["g3"]
    assert len(trace["p"]) >= 6 and all(pres(y, 8) or pres(y, 5) for y in trace["p"][1::2])
    # Un bouton ne s'arme pas sur une globale : celui de la fenêtre commute.
    arme = i.demande("POST", f"/set?t={i.jeton}", {"id": "g6", "value": True, "latch": True})[1]
    assert arme["ok"] is False and arme["error"].startswith("« arrêter » est une variable globale : un bouton ne s'y arme pas"), arme
    assert i.regle("g6", True)[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0 and i.sorties == []
    # Un sous-VI exécuté seul, sa face-avant : la consigne réglée avant de partir, la valeur à juger, le voyant.
    for valeur, attendu in ((7.1, True), (7.3, False)):
        valeurs, code, out, err = fini(lance_seul(d, "Juger", values={"v1": valeur, "g1": 7.0}))
        assert code == 0 and out == "" and err == "", (code, out, err)
        assert valeurs == {"v1": valeur, "g1": 7.0, "g2": 0.2, "g4": attendu}, valeurs


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : ses VI, ses globales et son modèle, relus puis enregistrés par
    l'outil, ne changent pas d'un octet ; choisir à nouveau la vue web n'y touche pas."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoGlobalesIHM")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "Mesurer.vi.json", "Juger.vi.json", "globals.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        for vi in ("Main", "Mesurer", "Juger"):
            code, res = srv.post("/api/vi/save", {"project": "DemoGlobalesIHM", "vi": vi, "data": json.loads(avant[vi + ".vi.json"])})
            assert code == 200, res
        assert srv.post("/api/project/globals", {"project": "DemoGlobalesIHM", "globals": json.loads(avant["globals.json"])["variables"]})[0] == 200
        code, lue = srv.get("/api/view?project=DemoGlobalesIHM")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoGlobalesIHM", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoGlobalesIHM", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
        res = srv.post("/api/check", {"project": "DemoGlobalesIHM", "overrides": {}})[1]
        assert {g: (v.get("faces"), v.get("view")) for g, v in res["globals"].items()} == {
            "g1": (["Juger", "Main", "Mesurer"], True), "g2": (["Juger", "Main"], True), "g3": (["Main", "Mesurer"], True), "g4": (["Juger", "Main", "Mesurer"], True),
            "g5": (["Main", "Mesurer"], True), "g6": (["Main"], True)}
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
