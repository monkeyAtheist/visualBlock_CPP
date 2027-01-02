"""Viser un élément de l'IHM par l'ID qui arrive sur un fil (format 54 des VI), dans le cœur : ce qu'un VI en enregistre
(« wired », et la sorte attendue, « kind ») ; ce que l'analyse en dit, en refuse et en signale, et les noms qu'elle donne à
l'éditeur ; le C++ généré (l'ID cherché dans la table du programme, fl_elements.cpp, que lui seul a) ; et le programme qui
tourne : un même sous-VI règle un élément puis un autre, une boucle les règle tour à tour, un ID que rien ne porte est une
erreur qu'on attrape — sur la face-avant d'un VI exécuté seul, sur celle du programme, sur une vue web, sans IHM.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. Ce que fait fl_elements.h s'essaie au plus près dans
tests/test_element_recu_transport.py ; l'éditeur, dans tests/test_ui_element_recu.py.

    python3 -m pytest tests/test_element_recu.py
"""
import json
import os
import re
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_evenements import FERMEE, STOP, cadre, change, fin, structure, tourne
from test_face_avant import fini, genere, lance as lance_seul, projet
from test_gestes import bilan
from test_globales_ihm import globales
from test_ihm import ZONE, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_methodes import attend_ordre
from test_panel_transport import OUI
from test_rappels import messages
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_web import lit, verifie, vue

IHM = {"on": True, "title": "Banc des éléments reçus", "zone": ZONE, "stop": "stop"}
RECU = {"wired": True}
VOIES = [var("a", "Voie1", "f64", "out", 0), var("b", "Voie2", "f64", "out", 0), var("c", "Voie3", "f64", "out", 0)]
# La face-avant du banc : trois voies de formes différentes, un journal, un graphe, une consigne dans un panneau, un titre.
FACE = [{"var": "a", "style": "gauge", "x": 300, "y": 40, "min": 0, "max": 100, "unit": "V"}, {"var": "b", "style": "bar", "x": 300, "y": 200, "max": 20, "color": "amber"},
        {"var": "c", "style": "big", "x": 300, "y": 260, "digits": 3}, {"var": "journal", "x": 300, "y": 320, "lines": 4},
        {"var": "trace", "style": "chart", "x": 520, "y": 40}, {"id": "d1", "kind": "panel", "name": "Reglages", "x": 40, "y": 400, "w": 240, "h": 120},
        {"var": "consigne", "in": "d1", "x": 10, "y": 10}, {"id": "d2", "kind": "text", "name": "Titre", "x": 40, "y": 4, "text": "Banc"}]
AUTRES = [var("journal", "journal", "string", "out", "un\ndeux"), var("trace", "trace", "f64", "out", 0), var("consigne", "consigne", "i32", "in", 7)]


def vise(nid, x, y, lignes, sorte=None):
    """Un nœud « Propriétés » dont l'élément arrive sur un fil, à son entrée « id »."""
    return node(nid, "ihmprop", x, y, items=list(lignes), **RECU, **({"kind": sorte} if sorte else {}))


def fait(nid, x, y, methode, sorte=None):
    """Un nœud « Méthode », de même."""
    return node(nid, "ihmcall", x, y, method=methode, **RECU, **({"kind": sorte} if sorte else {}))


# Le sous-VI des essais : il écrit le maximum et la couleur de l'élément dont il reçoit l'ID, puis en relit quatre réglages.
REGLER = ([rd("e1", "element", 20, 20), rd("m", "maxi", 20, 80), rd("k", "couleur", 20, 140), vise("P1", 160, 40, ["=max", "=color"]),
           rd("e2", "element", 340, 20), vise("P2", 440, 40, ["max", "unit", "digits", "hideLabel"]), wr("w1", "lu", 640, 40), wr("w2", "unite", 640, 100),
           wr("w3", "chiffres", 640, 160), wr("w4", "cache", 640, 220)],
          [wire(1, ("e1", "out"), ("P1", "id")), wire(2, ("m", "out"), ("P1", "=max")), wire(3, ("k", "out"), ("P1", "=color")), wire(4, ("e2", "out"), ("P2", "id")),
           wire(5, ("P2", "max"), ("w1", "in")), wire(6, ("P2", "unit"), ("w2", "in")), wire(7, ("P2", "digits"), ("w3", "in")), wire(8, ("P2", "hideLabel"), ("w4", "in"))],
          [var("element", "élément", "string", "in", ""), var("maxi", "maxi", "f64", "in", 0), var("couleur", "couleur", "string", "in", ""), var("lu", "lu", "f64", "out", 0),
           var("unite", "unité", "string", "out", ""), var("chiffres", "chiffres", "i32", "out", 0), var("cache", "caché", "bool", "out", False)])


def essaie(noeuds, fils):
    """Une gestion d'erreur autour de ces nœuds, qui finissent par écrire 0 dans « faute » : elle y met le code de l'erreur, et son
    message dans « quoi »."""
    return struct("T", "try", 20, 20, 700, 320, frames=[
        (noeuds, fils), ([wr("wf", "faute", 200, 40), wr("wq", "quoi", 200, 100)], [wire(40, ("T", "code"), ("wf", "in")), wire(41, ("T", "message"), ("wq", "in"))]), ([], [])])


def banc(elements=None, variables=()):
    """Le VI d'essai. Dans une boucle, une structure d'événements, un cadre par bouton : « regle » appelle « Regler » pour l'élément
    « cible », dans une gestion d'erreur ; « colore » met les trois voies au vert, « Voie » et le numéro du tour ; « clavier »,
    « ligne », « efface », « remet » donnent une méthode à « cible » ; « stop » ou la fenêtre fermée finit."""
    regle = essaie([rd("rc", "cible", 20, 20), rd("rm", "maxi", 20, 80), rd("rk", "couleur", 20, 140), node("s", "subvi", 200, 40, vi="Regler"), wr("w1", "lu_max", 420, 20),
                    wr("w2", "lu_unite", 420, 80), wr("w3", "lu_chiffres", 420, 140), wr("w5", "lu_cache", 420, 200), const("zero", "i32", 0, 420, 260), wr("w4", "faute", 540, 260)],
                   [wire(20, ("rc", "out"), ("s", "element")), wire(21, ("rm", "out"), ("s", "maxi")), wire(22, ("rk", "out"), ("s", "couleur")), wire(23, ("s", "lu"), ("w1", "in")),
                    wire(24, ("s", "unite"), ("w2", "in")), wire(25, ("s", "chiffres"), ("w3", "in")), wire(26, ("s", "cache"), ("w5", "in")), wire(27, ("zero", "out"), ("w4", "in"))])
    colore = struct("F", "for", 160, 40, 420, 160, tunnels=[], frames=[(
        [node("un", "num.inc", 40, 40), node("txt", "str.from_int", 110, 40), const("voie", "string", "Voie", 40, 100), node("nom", "str.concat", 190, 60),
         const("vert", "string", "green", 190, 120), vise("P3", 300, 60, ["=color"])],
        [wire(30, ("F", "i"), ("un", "x")), wire(31, ("un", "out"), ("txt", "x")), wire(32, ("voie", "out"), ("nom", "a")), wire(33, ("txt", "out"), ("nom", "b")),
         wire(34, ("nom", "out"), ("P3", "id")), wire(35, ("vert", "out"), ("P3", "=color"))])])
    cadres = [cadre([change("regle")], [regle], []), cadre([change("colore")], [const("n3", "i32", 3, 40, 60), colore], [wire(36, ("n3", "out"), ("F", "n"))])]
    for k, (commande, methode) in enumerate(METHODES.items()):
        noeuds, fils = [rd(f"rc{k}", "cible", 40, 40), fait(f"M{k}", 200, 40, methode)], [wire(50 + k, (f"rc{k}", "out"), (f"M{k}", "id"))]
        if methode == "scroll":
            noeuds.append(const("l", "i32", 3, 40, 100))
            fils.append(wire(60, ("l", "out"), (f"M{k}", "line")))
        cadres.append(cadre([change(commande)], noeuds, fils))
    cadres.append(cadre([change("stop"), FERMEE], *fin(0)))
    boutons = [var(c, c, "bool", "in", False) for c in ("regle", "colore", *METHODES)]
    return ([tourne([structure(cadres)], [])], [],
            [STOP, var("cible", "cible", "string", "in", "Voie1"), var("maxi", "maxi", "f64", "in", 50), var("couleur", "couleur", "string", "in", "red"), *boutons, *VOIES, *AUTRES,
             var("lu_max", "lu max", "f64", "out", 0), var("lu_unite", "lu unité", "string", "out", "?"), var("lu_chiffres", "lu chiffres", "i32", "out", 0),
             var("lu_cache", "lu caché", "bool", "out", True), var("faute", "faute", "i32", "out", 9), var("quoi", "quoi", "string", "out", ""), *variables],
            FACE if elements is None else list(elements))


METHODES = {"clavier": "focus", "ligne": "scroll", "efface": "clear", "remet": "reset"}


def analyse(racine, nom="P"):
    """Ce que l'analyse du projet dit à l'éditeur."""
    with Server(workspace=str(racine)) as srv:
        code, res = srv.post("/api/check", {"project": nom, "overrides": {}})
    assert code == 200, res
    return res


# --- ce qu'un VI enregistre -------------------------------------------------------------------------------------------------

def test_format_54_et_modele(tmp_path):
    """Un nœud « Propriétés » ou « Méthode » dont l'élément arrive sur un fil dit « wired » à la place d'une cible, et peut dire
    « kind », la sorte qu'il attend. Le VI qui en a un passe au format 54, et seulement lui. À la lecture, une cible choisie
    passe avant ; « wired » n'est que vrai ; « kind » ne va qu'avec lui, et n'est qu'un texte. Une sorte que l'outil ne connaît
    pas se garde : c'est l'analyse qui la refuse. Un format à venir est refusé."""
    vrac = [node("A", "ihmprop", 40, 40, items=["max"], wired=True, kind="gauge"), node("B", "ihmprop", 40, 100, items=["max"], wired=True, kind="gauge", var="a"),
            node("C", "ihmprop", 40, 160, items=["max"], wired="oui", kind="gauge"), node("D", "ihmprop", 40, 220, items=["max"], wired=True, kind=3),
            node("E", "ihmcall", 40, 280, method="focus", wired=True, kind="licorne"), node("F", "ihmcall", 40, 340, method="focus", wired=True, window=True),
            node("G", "ihmcall", 40, 400, method="focus", wired=False, kind="", element="titre")]
    d = projet(tmp_path, {"Main": (vrac, [], VOIES), "Sans": ([node("A", "ihmprop", 40, 40, items=["max"], var="a")], [], VOIES)})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans"):
            code, lu = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, lu
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": lu})[0] == 200
        lu = srv.get("/api/vi?project=P&vi=Main")[1]
    assert [n["props"] for n in lu["diagram"]["nodes"]] == [
        {"items": ["max"], "wired": True, "kind": "gauge"}, {"items": ["max"], "var": "a"}, {"items": ["max"]}, {"items": ["max"], "wired": True},
        {"method": "focus", "wired": True, "kind": "licorne"}, {"method": "focus", "wired": True}, {"method": "focus", "element": "titre"}], lu["diagram"]["nodes"]
    texte = {vi: lit(d, vi + ".vi.json") for vi in ("Main", "Sans")}
    assert json.loads(texte["Main"])["format"] == 54 and json.loads(texte["Sans"])["format"] == 47
    assert '      {"id": "A", "type": "ihmprop", "x": 40, "y": 40, "props": {"items": ["max"], "wired": true, "kind": "gauge"}},\n' in texte["Main"], texte["Main"]
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 58, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 57 : un cadre web sans variable sur la face-avant
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out


# --- ce que l'analyse en dit ------------------------------------------------------------------------------------------------

def test_aucun_reglage_ne_s_appelle_comme_l_entree():
    """L'entrée qui prend l'ID s'appelle « id » : une broche à côté de celles des réglages et des entrées d'une méthode, dont
    aucune ne porte ce nom dans la table des éléments."""
    table = json.loads(lit(ROOT, "resources", "ihm.elements.json"))
    cles = set(table["keys"]) | {e for m in table["methods"].values() for e in m.get("inputs", {})}
    assert {"max", "line"} <= cles and "id" not in cles, sorted(cles)


def test_les_broches_du_noeud(tmp_path):
    """Une entrée de plus, la première : « ID », un texte, qu'il faut câbler. Puis celles des lignes, ou de la méthode, comme pour une
    cible choisie ; leur type ne dépend pas de l'élément qui arrivera."""
    noeuds = [const("k", "string", "Voie1", 20, 20), vise("P", 200, 20, ["max", "=max", "=color", "digits"]), const("n", "f64", 5, 20, 80), const("r", "string", "red", 20, 140),
              fait("M", 200, 200, "scroll")]
    fils = [wire(1, ("k", "out"), ("P", "id")), wire(2, ("n", "out"), ("P", "=max")), wire(3, ("r", "out"), ("P", "=color")), wire(4, ("k", "out"), ("M", "id"))]
    projet(tmp_path, {"Main": (noeuds, fils, [*VOIES, *AUTRES], FACE)})
    res = analyse(tmp_path)
    assert res["diagnostics"] == [], res["diagnostics"]
    pins = {k: t for k, t in res["vis"]["Main"]["pins"].items() if k[0] in "PM"}
    assert pins == {"P.id": "string", "P.max": "f64", "P.=max": "f64", "P.=color": "string", "P.digits": "i32", "M.id": "string", "M.line": "i32"}, pins


def test_ce_que_l_analyse_refuse(tmp_path):
    """L'entrée « ID » sans fil, ou qui reçoit autre chose qu'un texte ; une sorte d'élément que la table n'a pas ; un nœud sans
    ligne, sans méthode. Une erreur par nœud, et pas davantage."""
    nom, nombre = const("k", "string", "Voie1", 20, 20), const("k", "f64", 3, 20, 20)
    cable = lambda n: [wire(1, ("k", "out"), (n, "id"))]  # noqa: E731
    cas = {
        "SansFil": ([vise("P", 200, 20, ["max"])], [], "P", "câblée"),
        "SansFilMethode": ([fait("M", 200, 20, "focus")], [], "M", "câblée"),
        "Nombre": ([nombre, vise("P", 200, 20, ["max"])], cable("P"), "P", "chaîne"),
        "Sorte": ([nom, vise("P", 200, 20, ["max"], "licorne")], cable("P"), "P",
                  "Ce nœud attend une sorte d'élément qu'une IHM n'a pas (« licorne ») : choisissez-en une autre dans sa fiche."),
        "SansLigne": ([nom, vise("P", 200, 20, [])], cable("P"), "P", "Ce nœud ne montre aucun réglage : choisissez-en un dans sa fiche."),
        "SansMethode": ([nom, node("M", "ihmcall", 200, 20, **RECU)], cable("M"), "M", "Ce nœud n'appelle aucune méthode : choisissez-en une dans sa fiche."),
    }
    projet(tmp_path, {"Main": ([], [], [*VOIES, *AUTRES], FACE), **{vi: (noeuds, fils, []) for vi, (noeuds, fils, _, _) in cas.items()}})
    dits = [(x["vi"], x.get("node"), x["message"]) for x in analyse(tmp_path)["diagnostics"] if x["severity"] == "error"]
    assert sorted(vi for vi, _, _ in dits) == sorted(cas), dits
    for vi, noeud, message in dits:
        assert noeud == cas[vi][2] and cas[vi][3] in message, (vi, noeud, message)


CONSTANTE = ("Cette constante donne l'ID d'un élément de l'IHM, et rien ne s'appelle « {} » dans le projet, ni un élément d'une IHM, ni une variable qu'elle montre : le nœud qui la "
             "reçoit ne trouvera pas son élément. Choisissez-y un autre ID.")


def test_ce_que_l_analyse_signale(tmp_path):
    """Des avertissements, sans empêcher de construire. La constante qui nomme un élément que rien ne porte : câblée sur le nœud, ou
    sur l'appel du sous-VI qui l'y mène, à travers une structure ou dans son cadre. Pas une constante vide, ni celle qui nomme une variable
    que l'IHM ne montre pas mais qu'une autre face-avant montre. Le réglage et la méthode que n'a pas la sorte attendue ; sans
    sorte, rien n'en est dit : l'élément qui arrivera le dira. « Fermer la fenêtre » vaut pour une fenêtre de plus, que l'ID peut
    désigner, pas pour un cadran."""
    def donne(texte, cible="P", noeud=None):
        return [const("k", "string", texte, 20, 20), noeud or vise("P", 300, 20, ["max"])], [wire(1, ("k", "out"), (cible, "id"))], []
    dans = struct("F", "for", 100, 20, 300, 160, tunnels=[("t1", "in", 60)], frames=[([vise("P", 60, 40, ["max"])], [wire(2, ("F", "t1"), ("P", "id"))])])
    dedans = struct("F", "for", 100, 20, 300, 160, tunnels=[], frames=[([const("k", "string", "Voie6", 20, 40), vise("P", 160, 40, ["max"])], [wire(2, ("k", "out"), ("P", "id"))])])
    vis = {
        "Bon": donne("Voie1"), "Decor": donne("Titre"), "Vide": donne(""), "Ailleurs": donne("jauge"),
        "Perdu": donne("Voie9"),
        "Appel": ([const("k", "string", "Voie8", 20, 20), node("s", "subvi", 300, 20, vi="Regler")], [wire(1, ("k", "out"), ("s", "element"))], []),
        "Boucle": ([const("k", "string", "Voie7", 20, 20), const("n", "i32", 2, 20, 80), dans], [wire(1, ("k", "out"), ("F", "t1")), wire(3, ("n", "out"), ("F", "n"))], []),
        "Dedans": ([const("n", "i32", 2, 20, 80), dedans], [wire(3, ("n", "out"), ("F", "n"))], []),
        "Sorte": donne("Voie1", noeud=vise("P", 300, 20, ["max", "onText"], "gauge")),
        "Methode": donne("Voie1", cible="M", noeud=fait("M", 300, 20, "clear", "gauge")),
        "SansSorte": donne("Voie1", noeud=vise("P", 300, 20, ["onText"])),
        "Ferme": donne("Voie1", cible="M", noeud=fait("M", 300, 20, "close", "gauge")),
        "FermeUneAutre": donne("Voie1", cible="M", noeud=fait("M", 300, 20, "close", "popup")), "FermeSansSorte": donne("Voie1", cible="M", noeud=fait("M", 300, 20, "close")),
    }
    d = projet(tmp_path, {"Main": ([], [], [*VOIES, *AUTRES], FACE), "Regler": REGLER, "Seul": ([], [], [var("j", "jauge", "f64", "out", 0)], [{"var": "j", "x": 1, "y": 1}]), **vis})
    code, lignes = bilan(d)
    assert code == 0 and sorted(lignes) == sorted([
        "avertissement [Perdu / k] : " + CONSTANTE.format("Voie9"), "avertissement [Appel / k] : " + CONSTANTE.format("Voie8"), "avertissement [Boucle / k] : " + CONSTANTE.format("Voie7"),
        "avertissement [Dedans / k] : " + CONSTANTE.format("Voie6"),
        "avertissement [Sorte / P] : « Texte à vrai » n'est pas un réglage de l'élément reçu (un cadran) : cette ligne ne change rien, et sa lecture rend le réglage absent. Retirez-la, ou "
        "choisissez un autre réglage.",
        *(f"avertissement [{vi} / M] : « {methode} » n'est pas une méthode de l'élément reçu (un cadran). Ce nœud ne fait rien. Choisissez une autre méthode, ou une autre cible."
          for vi, methode in (("Methode", "Effacer le graphe"), ("Ferme", "Fermer la fenêtre")))]), lignes


# Une vue web dessinée : deux éléments montrent « Voie1 », un texte la décore ; « consigne » y est aussi le nom d'un élément.
DESSIN = {"format": 9, "window": {"title": "Banc", "w": 640, "h": 480, "stop": "stop"}, "items": [
    {"id": "Cadran1", "kind": "gauge", "var": "a", "x": 20, "y": 20, "max": 40, "unit": "bar"}, {"id": "Barre1", "kind": "bar", "var": "a", "x": 20, "y": 200, "w": 200, "max": 10},
    {"id": "consigne", "kind": "field", "var": "consigne", "role": "control", "x": 300, "y": 20}, {"id": "Texte1", "kind": "label", "x": 300, "y": 80, "text": "Banc"},
    {"id": "arret", "kind": "button", "var": "stop", "role": "control", "x": 300, "y": 400}]}


def test_ce_que_l_analyse_dit_a_l_editeur(tmp_path):
    """L'éditeur reçoit ce qu'un ID peut désigner : les éléments de la vue web dessinée, puis les décors et les variables de la
    face-avant du VI principal, puis ceux des autres faces-avant du projet ; chacun une fois. Il reçoit aussi, par VI, les
    constantes qui sont un tel ID, et l'entrée d'un sous-VI qui en attend un ; un élément que nomme une constante a son VI parmi
    ceux qui le visent. Dans un projet où aucun nœud ne vise ainsi, rien de tout cela."""
    noeuds = [const("k1", "string", "Barre1", 20, 20), const("k2", "string", "autre chose", 20, 80), node("s", "subvi", 200, 20, vi="Regler"),
              const("k3", "string", "red", 20, 140), const("k4", "string", "Barre1", 400, 200), node("p", "console.print", 560, 200)]
    fils = [wire(1, ("k1", "out"), ("s", "element")), wire(2, ("k3", "out"), ("s", "couleur")), wire(3, ("k4", "out"), ("p", "x"))]
    autre = ([], [], [var("j", "jauge", "f64", "out", 0)], [{"var": "j", "x": 1, "y": 1}, {"id": "d1", "kind": "frame", "name": "Cadre1", "x": 1, "y": 1}, {"global": "g1", "x": 1, "y": 9}])
    vis = {"Main": (noeuds, fils, [STOP, *VOIES, *AUTRES], FACE), "Regler": REGLER, "Autre": autre}
    d = globales(vue(projet(tmp_path, vis), DESSIN, {}), [{"id": "g1", "name": "seuil", "type": "f64"}])
    assert bilan(d) == (0, []), bilan(d)
    res = analyse(tmp_path)
    assert res["ihm"]["names"] == ["Cadran1", "Barre1", "consigne", "Texte1", "arret", "stop", "Voie1", "Reglages", "Titre", "Voie2", "Voie3", "journal", "trace", "Cadre1", "jauge",
                                   "seuil"], res["ihm"]["names"]
    assert res["vis"]["Main"]["ihm"]["ids"] == ["k1"] and all("ids" not in v.get("ihm", {}) for k, v in res["vis"].items() if k != "Main")
    entrees = {t["id"]: t for t in res["vis"]["Regler"]["interface"]["inputs"]}
    assert entrees["element"].get("ihm") is True and "ihm" not in entrees["maxi"] and "ihm" not in entrees["couleur"], entrees
    # Une entrée qui mène à un réglage au choix, à une couleur : ses valeurs, comme l'écriture elle-même.
    assert "green" in entrees["couleur"]["values"] and "values" not in entrees["element"], entrees
    assert {e["id"]: e["aimed"] for e in res["ihm"]["elements"] if "aimed" in e} == {"Barre1": ["Main"]}, res["ihm"]["elements"]
    fixe = tmp_path / "fixe"
    projet(fixe, {"Main": ([node("P", "ihmprop", 40, 40, items=["max"], var="a")], [], [*VOIES, *AUTRES], FACE)})
    nu = analyse(fixe)
    assert "names" not in nu["ihm"] if "ihm" in nu else True
    assert "ids" not in nu["vis"]["Main"]["ihm"], nu["vis"]["Main"]["ihm"]


# --- le C++ généré ----------------------------------------------------------------------------------------------------------

def test_le_code_genere(tmp_path):
    """Le nœud cherche d'abord ce que désigne l'ID, puis chaque ligne passe par lui, bornée comme pour une cible choisie. La table
    du programme dit ce que son IHM montre : chaque décor, chaque variable, avec la fiche des seuls réglages et les seules
    méthodes dont ces nœuds se servent. Le tout se compile sans avertissement, comme les fichiers d'un programme sans IHM : là,
    ni table ni fl_elements.h, l'ID est quand même évalué, une lecture rend le réglage absent."""
    d = projet(tmp_path, {"Main": banc(), "Regler": REGLER})
    assert bilan(d) == (0, []), bilan(d)
    assert cli("gen", d, "--face", "Main")[0] == 0
    cpp, table = genere(d, "vi_Regler.cpp"), genere(d, "fl_elements.cpp")
    assert '''    // Propriétés de l'élément reçu [P1]
    const flrt::Aimed& target_P1 = flrt::aimed(element, "VI « Regler », bloc P1");
    flrt::aimed_set<double>(target_P1, "max", "Maximum", flrt::property_number(maxi));
    flrt::aimed_set<std::string>(target_P1, "color", "Couleur", flrt::property_color(couleur, {"green", "red", "amber", "blue"}));

    // Propriétés de l'élément reçu [P2]
    const flrt::Aimed& target_P2 = flrt::aimed(element, "VI « Regler », bloc P2");
    const double max_P2 = flrt::aimed_get<double>(target_P2, "max", "Maximum", std::numeric_limits<double>::quiet_NaN());
    const std::string unit_P2 = flrt::aimed_get<std::string>(target_P2, "unit", "Unité", std::string());
    const int32_t digits_P2 = flrt::aimed_get<int32_t>(target_P2, "digits", "Décimales", -1);
    const bool hideLabel_P2 = flrt::aimed_get<bool>(target_P2, "hideLabel", "Libellé caché", false);
''' in cpp and '#include "fl_elements.h"\n' in cpp, cpp
    lignes = dict(re.findall(r'^    \{"([^"]*)", (.*)\},?$', table, re.M))
    dit = lambda nom: re.sub(r"std::numeric_limits<double>::quiet_NaN\(\)", "NaN", lignes[nom])   # noqa: E731
    assert list(lignes) == ["Reglages", "Titre", "stop", "cible", "maxi", "couleur", "regle", "colore", *METHODES, "Voie1", "Voie2", "Voie3", "journal", "trace", "consigne",
                            "lu max", "lu unité", "lu chiffres", "lu caché", "faute", "quoi"], table
    # Un panneau n'a aucun de ces réglages ; ses méthodes vont à ce qu'il contient. Un titre n'a que sa couleur, et pas de méthode.
    assert dit("Reglages") == '"#d1", "du décor « Reglages »", {}, {"focus", "reset"}, {}, {"consigne"}', table
    assert dit("Titre") == '"#d2", "du décor « Titre »", {{"color", 0.0, ""}}, {}, {}, {}', table
    # Une voie : la fiche de chacune, ce qu'elle a de réglages parmi ceux que ces nœuds demandent.
    assert dit("Voie1") == '"a", "de « Voie1 »", {{"color", 0.0, ""}, {"digits", (-1.0), nullptr}, {"hideLabel", 0.0, nullptr}, {"max", 100.0, nullptr}, {"unit", 0.0, "V"}}, {"reset"}, {}, {"a"}', table
    assert dit("Voie2").count('{"color", 0.0, "amber"}') == 1 == dit("Voie2").count('{"max", 20.0, nullptr}'), table
    assert '{"digits", 3.0, nullptr}' in dit("Voie3") and '"max"' not in dit("Voie3"), table
    # Un graphe s'efface, un journal défile ; un champ de texte a les deux autres, un nombre sans maximum le dit.
    assert dit("trace").endswith('{"clear", "focus", "reset"}, {"trace"}, {"trace"}') and dit("journal").endswith('{"reset", "scroll"}, {}, {"journal"}'), table
    assert '{"max", NaN, nullptr}' in dit("consigne") and dit("consigne").endswith('{"focus", "reset"}, {}, {"consigne"}'), table
    strict(d, only=("vi_Regler.cpp", "fl_elements.cpp", "face_Main.cpp", "face_Main_main.cpp"))
    # Un nœud dont rien n'est lu vérifie quand même l'ID qu'il reçoit.
    muet = projet(tmp_path, {"Main": ([const("k", "string", "Voie9", 20, 20), vise("P", 200, 20, ["max"])], [wire(1, ("k", "out"), ("P", "id"))], VOIES, FACE[:3])}, nom="Muet")
    assert cli("gen", muet, "--face", "Main")[0] == 0
    cpp = genere(muet, "face_Main.cpp")
    assert '''    // Propriétés de l'élément reçu [P]
    flrt::aimed(std::string("Voie9"), "VI « Main », bloc P");
''' in cpp, cpp
    strict(muet, only=("face_Main.cpp", "fl_elements.cpp"))
    # Sans IHM : aucun des deux fichiers, l'entrée est quand même évaluée.
    assert cli("gen", d)[0] == 0
    cpp = genere(d, "vi_Regler.cpp")
    assert '''    // Propriétés de l'élément reçu [P1]
    // Ce programme n'a pas d'IHM : rien ne voyage.
    (void)(element);
    (void)(maxi);
    (void)(couleur);

    // Propriétés de l'élément reçu [P2]
    // Ce programme n'a pas d'IHM : rien ne voyage.
    (void)(element);
    const double max_P2 = std::numeric_limits<double>::quiet_NaN();
    const std::string unit_P2 = std::string();
    const int32_t digits_P2 = -1;
    const bool hideLabel_P2 = false;
''' in cpp and "fl_elements" not in cpp, cpp
    assert not [f for f in os.listdir(os.path.join(d, "build", "gen")) if f.startswith("fl_elements")], os.listdir(os.path.join(d, "build", "gen"))
    strict(d, only=("vi_Regler.cpp", "vi_Main.cpp", "main.cpp"))


# --- le programme qui tourne ------------------------------------------------------------------------------------------------

class Lecteur:
    """Ce que la fenêtre a reçu d'un programme d'essai, lu d'une même façon pour un VI exécuté seul (ses « values ») et pour un
    programme (ses « valeurs »)."""

    def __init__(self, essai):
        self.e = essai
        self.recu = essai.values if hasattr(essai, "values") else essai.valeurs

    def __call__(self, cle):
        return self.recu.get(cle)

    def reglages(self):
        """Les réglages écrits par le diagramme : les valeurs dont l'identifiant porte un point."""
        return {k: v for k, v in self.recu.items() if "." in k}

    def attend(self, condition, delai=15):
        self.e.attend(lambda _: condition(), delai)


def joue(e, lu, regle):
    """Le déroulé commun à chaque IHM : regle(commande, valeur) règle une commande."""
    assert e.etat(since=0) is not None and lu.reglages() == {}
    presse = {"n": 0}

    def appuie(bouton):
        presse[bouton] = not presse.get(bouton, False)
        regle(bouton, presse[bouton])
    # Le même sous-VI, un élément puis un autre : le réglage part sous l'identifiant de chacun, la lecture rend sa fiche.
    appuie("regle")
    lu.attend(lambda: lu("a.max") == 50 and lu("a.color") == "red" and lu("lu_max") == 50 and lu("lu_unite") == "V" and lu("faute") == 0)
    assert lu("lu_chiffres") == -1 and lu("lu_cache") is False and set(lu.reglages()) == {"a.max", "a.color"}, lu.recu
    regle("cible", "Voie2")
    regle("maxi", 12)
    appuie("regle")
    lu.attend(lambda: lu("b.max") == 12 and lu("lu_max") == 12 and lu("lu_unite") == "")
    assert lu("a.max") == 50 and lu("b.color") == "red", lu.recu
    # « Voie3 », un grand afficheur sans maximum : ses décimales, celles de sa fiche ; un titre n'a pas de maximum, l'écrire ne fait rien, sa couleur, si.
    regle("cible", "Voie3")
    appuie("regle")
    lu.attend(lambda: lu("lu_chiffres") == 3)
    regle("cible", "Titre")
    appuie("regle")
    lu.attend(lambda: lu("#d2.color") == "red" and lu("lu_max") == "NaN" and lu("lu_chiffres") == -1)
    assert "#d2.max" not in lu.recu, lu.recu
    # Un ID que rien ne porte : l'erreur s'attrape, et le programme continue. Un texte vide n'en est pas une.
    regle("cible", "Voie9")
    appuie("regle")
    lu.attend(lambda: lu("faute") == -22)
    assert lu("quoi") == "aucun élément de l'IHM n'a pour ID « Voie9 », et aucune variable de ce nom n'y est montrée", lu("quoi")
    regle("cible", "")
    appuie("regle")
    lu.attend(lambda: lu("faute") == 0)
    # La boucle règle les trois voies.
    appuie("colore")
    lu.attend(lambda: [lu(v + ".color") for v in "abc"] == ["green"] * 3)
    # Les méthodes, à l'élément que l'ID désigne ; celle qu'il n'a pas n'est rien.
    regle("cible", "consigne")
    appuie("clavier")
    assert attend_ordre(e) == [{"id": "consigne", "do": "focus"}]
    regle("consigne", 42)
    appuie("remet")
    lu.attend(lambda: lu("consigne") == 7)
    regle("cible", "Reglages")
    regle("consigne", 43)
    lu.attend(lambda: lu("consigne") == 43)
    appuie("remet")                                              # un panneau : les commandes qu'il contient
    lu.attend(lambda: lu("consigne") == 7)
    regle("cible", "journal")
    appuie("efface")                                             # un journal n'est pas un graphe : aucun ordre
    appuie("ligne")
    assert attend_ordre(e) == [{"id": "journal", "do": "scroll", "line": 3}]
    regle("cible", "trace")
    appuie("efface")
    ordre, = attend_ordre(e)
    assert (ordre["id"], ordre["do"], list(ordre["trails"])) == ("trace", "clear", ["trace"]), ordre


def test_sur_la_face_avant_d_un_vi_execute_seul(tmp_path):
    """Un VI exécuté depuis sa face-avant, comme le fait l'éditeur : ce que nomme l'ID est ce que cette face-avant montre."""
    d = projet(tmp_path, {"Main": banc(), "Regler": REGLER})
    e = lance_seul(d, "Main", traced={"trace": 16})
    try:
        def regle(ident, valeur):
            assert e.regle(ident, valeur) == OUI, (ident, valeur)
        joue(e, Lecteur(e), regle)
        regle("stop", True)
        _, code, _, err = fini(e)
        assert code == 0 and err == "", err
    finally:
        if e.p.poll() is None:
            e.p.kill()


def test_dans_le_programme_a_face_avant(tmp_path, lance):
    """Le programme dont l'IHM est la face-avant de son VI principal : le même déroulé, dans sa fenêtre."""
    d = avec_ihm(projet(tmp_path, {"Main": banc(), "Regler": REGLER}), IHM)
    construit(d)
    i = lance(programme(d), env=VITE, traced={"trace": 16})

    def regle(ident, valeur):
        assert i.regle(ident, valeur) == (200, OUI), (ident, valeur)
    joue(i, Lecteur(i), regle)
    regle("stop", True)
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0, i.erreurs


def test_dans_un_programme_a_vue_web(tmp_path, lance):
    """Dans une vue web dessinée, l'ID d'un élément ne vise que lui, quand le nom de sa variable vise tous ceux qui la montrent. Un
    élément passe devant une variable du même nom. Ce qu'une autre face-avant montre se connaît, sans erreur : l'IHM de ce
    programme ne le montre pas, rien n'y change."""
    seul = ([], [], [var("j", "jauge", "f64", "out", 0)], [{"var": "j", "x": 1, "y": 1}])
    d = vue(projet(tmp_path, {"Main": banc([]), "Regler": REGLER, "Seul": seul}), {**DESSIN, "items": [*DESSIN["items"], *(
        {"id": c, "kind": "button", "var": c, "role": "control", "x": 500, "y": 20 + 40 * k} for k, c in enumerate(("regle", "colore", *METHODES)))]}, {})
    assert bilan(d) == (0, []), bilan(d)
    construit(d)
    noms = re.findall(r'^    \{"([^"]*)", "([^"]*)"', genere(d, "fl_elements.cpp"), re.M)
    assert dict(noms)["consigne"] == "#consigne" and len(noms) == len({nom for nom, _ in noms}), noms    # une ligne par nom
    i = lance(programme(d), env=VITE)
    lu = Lecteur(i)
    presse = {}

    def essaie_sur(cible, maxi):
        assert i.regle("cible", cible) == (200, OUI) and i.regle("maxi", maxi) == (200, OUI)
        presse["regle"] = not presse.get("regle", False)
        assert i.regle("regle", presse["regle"]) == (200, OUI)
        lu.attend(lambda: lu("faute") == 0 and (lu("lu_max") == maxi or cible == "jauge" and lu("lu_max") == "NaN"))
    essaie_sur("Barre1", 11)
    assert lu.reglages() == {"#Barre1.max": 11, "#Barre1.color": "red"} and lu("lu_unite") == "", lu.recu
    essaie_sur("Voie1", 12)
    assert lu("a.max") == 12 and lu("#Barre1.max") == 11 and lu("lu_unite") == "bar", lu.recu
    essaie_sur("consigne", 13)
    assert lu("#consigne.max") == 13 and "consigne.max" not in lu.recu, lu.recu
    avant = dict(lu.reglages())
    essaie_sur("jauge", 14)
    assert lu.reglages() == avant, lu.recu
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0, i.erreurs


def test_une_variable_qui_n_a_pas_d_element(tmp_path, lance):
    """Une page écrite à la main n'a pas d'élément, et ne reçoit aucun réglage. Le nom d'une variable qu'elle lie, celui que
    « source » donne quand l'utilisateur la change, n'est pourtant pas une erreur : rien ne s'écrit, une lecture rend le réglage
    absent. De même pour la variable qui reçoit l'article d'un menu, l'onglet ou l'écran montré, quand aucun élément ne la montre.
    Celui d'une variable globale que l'IHM ne lie pas reste une erreur."""
    globales_ = [{"id": f"g{k}", "name": nom, "type": t} for k, (nom, t) in enumerate((("seuil", "f64"), ("article", "string"), ("onglet", "i32"), ("écran", "i32"), ("ailleurs", "f64")))]
    page = {"index.html": "<!DOCTYPE html>\n<title>Banc</title>\n<script src=\"filaire.js\"></script>\n"}
    d = vue(globales(projet(tmp_path, {"Main": banc([]), "Regler": REGLER}), globales_), {"page": "index.html", "vars": [{"var": "seuil", "role": "control"}]}, page)
    assert verifie(d)[:2] == (0, []), verifie(d)
    construit(d)
    i = lance(programme(d), env=VITE)
    lu = Lecteur(i)
    for k, (cible, faute) in enumerate((("consigne", 0), ("Voie9", -22), ("seuil", 0), ("ailleurs", -22), ("trace", 0))):
        assert i.regle("faute", 9)[0] == 200 and i.regle("cible", cible) == (200, OUI) and i.regle("regle", k % 2 == 0) == (200, OUI)
        lu.attend(lambda: lu("faute") == faute and lu("lu_max") == "NaN")
        assert lu.reglages() == {}, lu.recu
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0, i.erreurs
    # Une vue dessinée, une face-avant : ces variables-là, sans cible, à la suite de ce qui se montre.
    def sans_cible(racine, *options):
        assert cli("gen", racine, *options)[0] == 0
        return re.findall(r'^    \{"([^"]*)", "", "", \{\}, \{\}, \{\}, \{\}\},?$', genere(racine, "fl_elements.cpp"), re.M)
    montre = [{"id": "stop", "kind": "button", "var": "stop", "role": "control", "x": 20, "y": 20},
              {"id": "Menu1", "kind": "menu", "var": "article", "x": 0, "y": 0, "w": 400, "h": 30, "menus": [{"id": "Fichier", "items": [{"id": "Ouvrir"}]}]},
              {"id": "Onglets1", "kind": "tabs", "var": "onglet", "x": 20, "y": 60, "w": 300, "h": 200, "pages": [{"id": "a"}, {"id": "b"}]}]
    d = vue(globales(projet(tmp_path, {"Main": banc([]), "Regler": REGLER}, nom="Vue"), globales_),
            {"format": 8, "window": {"screen": "écran"}, "screens": [{"id": "un"}, {"id": "deux"}], "vars": [{"var": "article", "role": "control"}], "items": montre}, {})
    assert verifie(d)[:2] == (0, []), verifie(d)
    assert sans_cible(d)[:4] == ["écran", "onglet", "article", "cible"] and "ailleurs" not in sans_cible(d), genere(d, "fl_elements.cpp")
    changent = [var("article", "article", "string", "in", ""), var("onglet", "onglet", "i32", "in", 0), var("seule", "seule", "f64", "in", 0)]
    face = [{"var": "article", "hidden": True}, {"var": "onglet", "hidden": True}, {"var": "seule", "hidden": True},
            {"id": "d1", "kind": "menu", "name": "Menu1", "x": 0, "y": 0, "w": 400, "h": 30, "menus": [{"id": "Fichier", "items": [{"id": "Ouvrir"}]}], "menuVar": "article"},
            {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 20, "y": 60, "w": 300, "h": 200, "pages": [{"id": "a"}, {"id": "b"}], "pageVar": "onglet"}]
    d = projet(tmp_path, {"Main": banc(face, changent), "Regler": REGLER}, nom="Face")
    assert sans_cible(d, "--face", "Main") == ["article", "onglet"], genere(d, "fl_elements.cpp")


def test_sans_ihm(tmp_path):
    """Un tel nœud dans un programme de console, sans IHM ni table. Une lecture rend le réglage absent, un ID que rien ne porte
    n'est pas une erreur ; l'ID et les entrées d'une méthode sont évalués quand même."""
    lire = ([const("k", "string", "Voie9", 20, 20), vise("P", 200, 20, ["max", "digits", "unit", "hideLabel", "=max"]), const("n", "f64", 4, 20, 80), fait("M", 200, 260, "scroll"),
             const("l", "i32", 3, 20, 140), *(node(f"p{k}", "console.print", 420, 20 + 60 * k) for k in range(4))],
            [wire(1, ("k", "out"), ("P", "id")), wire(2, ("n", "out"), ("P", "=max")), wire(3, ("k", "out"), ("M", "id")), wire(4, ("l", "out"), ("M", "line")),
             *(wire(10 + k, ("P", cle), (f"p{k}", "x")) for k, cle in enumerate(("max", "digits", "unit", "hideLabel")))], [])
    d = projet(tmp_path, {"Main": lire})
    construit(d)
    assert "fl_elements" not in " ".join(os.listdir(os.path.join(d, "build", "gen"))), os.listdir(os.path.join(d, "build", "gen"))
    r = subprocess.run([programme(d)], capture_output=True, text=True, timeout=30)
    assert (r.returncode, r.stdout.splitlines(), r.stderr) == (0, ["nan", "-1", "", "false"], ""), (r.returncode, r.stdout, r.stderr)
    assert '''    // Méthode « Montrer une ligne » de l'élément reçu [M]
    // Ce programme n'a pas d'IHM : rien à faire.
    (void)(std::string("Voie9"));
    (void)(3);
''' in genere(d, "vi_Main.cpp"), genere(d, "vi_Main.cpp")


def test_sans_un_tel_noeud_rien_ne_change(tmp_path):
    """Un programme dont aucun nœud ne vise ainsi n'a ni table ni fl_elements.h, quand bien même un VI du projet en a un, qu'il
    n'appelle pas."""
    main = ([node("P", "ihmprop", 40, 40, items=["max"], var="a")], [], [*VOIES, *AUTRES], FACE)
    for nom, vis in (("Sans", {"Main": main}), ("Avec", {"Main": main, "Regler": REGLER})):
        d = avec_ihm(projet(tmp_path, vis, nom=nom), IHM)
        assert cli("gen", d)[0] == 0
        fichiers = sorted(os.listdir(os.path.join(d, "build", "gen")))
        assert not any("fl_elements" in f for f in fichiers), fichiers
        assert not re.search(r"flrt::(aimed|Aimed|Elements)", genere(d, "face_Main.cpp")), nom


# --- l'exemple --------------------------------------------------------------------------------------------------------------

EXEMPLE = os.path.join(ROOT, "examples", "DemoVoies")
NOMS = ["cœur", "mémoire", "entrées", "logique", "bus", "relais", "moteur", "télécom"]
NOMINALES = [1.2, 1.8, 2.5, 3.3, 5, 12, 24, 48]
COULEURS = lambda p: [p.valeurs.get(f"v{k}.color") for k in range(1, 9)]                                     # noqa: E731


def test_exemple(tmp_path, lance):
    """DemoVoies, un banc à huit voies dont la face-avant est l'IHM du programme. La boucle du VI principal prépare les huit
    boutons rotatifs : un nom, un maximum, un repère à chacun, par le même sous-VI. Tourner l'un d'eux appelle « Surveiller »,
    le même pour tous, qui lit les réglages de celui-là, le colore et en parle : vert à moins de 5 % de son repère, rouge
    ailleurs. « Tout remettre à zéro » remet les huit et leur rend leur couleur d'origine ; « Quitter » finit. Sans IHM, le
    même projet est un programme de console, où rien ne se règle, et qui finit aussitôt."""
    d = str(tmp_path / "DemoVoies")
    shutil.copytree(EXEMPLE, d)
    assert messages(d) == (0, [], [])
    formats = {}
    for nom in ("Main", "Préparer une voie", "Surveiller", "Remettre", "Quitter"):
        with open(os.path.join(d, nom + ".vi.json"), encoding="utf-8") as f:
            formats[nom] = json.load(f)["format"]
    assert formats == {"Main": 50, "Préparer une voie": 54, "Surveiller": 54, "Remettre": 54, "Quitter": 1}
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: "v8.mark" in p.valeurs)
    for k, (nom, nominale) in enumerate(zip(NOMS, NOMINALES), 1):
        assert [i.valeurs[f"v{k}.{cle}"] for cle in ("label", "max", "mark")] == [nom, 2 * nominale, nominale], (k, i.valeurs)
    assert COULEURS(i) == [None] * 8 and i.valeurs["g1"] == "" and i.fini is False, i.valeurs
    # Une voie près de sa tension nominale, une autre qui en est loin, puis la première qui s'en écarte.
    for k, tension, couleur, dit in ((5, 5.1, "green", "bus : 5.10 V, bonne"), (1, 0.6, "red", "cœur : 0.60 V, hors tolérance"), (5, 6, "red", "bus : 6.00 V, hors tolérance")):
        assert i.regle(f"v{k}", tension) == (200, OUI)
        i.attend(lambda p, dit=dit: p.valeurs["g1"] == dit)
        assert COULEURS(i)[k - 1] == couleur, i.valeurs
    assert COULEURS(i) == ["red", None, None, None, "red", None, None, None], i.valeurs
    presse = lambda ident: i.demande("POST", f"/set?t={i.jeton}", {"id": ident, "value": True, "latch": True})[1]["ok"]     # noqa: E731 — un bouton armé
    assert presse("v9") is True
    i.attend(lambda p: p.valeurs["g1"] == "Toutes les voies sont à zéro.")
    assert [i.valeurs[f"v{k}"] for k in range(1, 9)] == [0] * 8 and set(COULEURS(i)) == {""}, i.valeurs
    assert presse("v10") is True
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.au_revoir()[0] == 200 and i.sortie() == 0
    code, out = cli("run", d, "--sans-ihm")
    assert code == 0 and "error" not in out.lower() and "erreur" not in out.lower(), out
