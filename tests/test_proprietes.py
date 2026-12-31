"""Le nœud « Propriétés » de l'IHM, dans le cœur (format 47 des VI) : ce qu'un VI en enregistre (« ihmprop », sa cible et
ses lignes) ; ce que l'analyse en dit, en refuse et en signale, et ce qu'elle dit à l'éditeur des éléments qui montrent
chaque cible ; le C++ généré (une propriété du runtime là où l'IHM du programme montre la cible, rien ailleurs) ; et le
programme qui tourne : un réglage écrit par le diagramme arrive à la fenêtre avec l'état, une lecture rend le réglage de la
fiche tant que rien ne l'a écrit — sur la face-avant d'un VI exécuté seul, sur celle du programme, sur une vue web
dessinée, depuis un sous-VI par une variable globale.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La propriété elle-même s'essaie au plus près dans
tests/test_proprietes_transport.py ; ce que la fenêtre en fait, dans tests/test_ui_proprietes.py.

    python3 -m pytest tests/test_proprietes.py
"""
import json
import os
import re
import shutil
import subprocess

from harness import ROOT, Server
from test_core import cli, node, wire
from test_arrays import strict
from test_evenements import sorties_de
from test_face_avant import fini, genere, lance as lance_seul, projet
from test_globales_ihm import globales
from test_ihm import ZONE, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_web import vue

EXEMPLE = os.path.join(ROOT, "examples", "DemoProprietes")
JAUGE = {"var": "jauge"}
# La face-avant du VI d'essai : « jauge » est un cadran, de 0 à 100 volts.
CADRAN = {"var": "jauge", "style": "gauge", "x": 300, "y": 40, "min": 0, "max": 100, "unit": "V"}
IHM = {"on": True, "title": "Banc des propriétés", "zone": ZONE, "stop": "stop"}
# La vue web du projet d'essai : « jauge » y est un cadran et une barre ; un texte et un cadre la décorent.
VUE = {"format": 2, "window": {"title": "Banc", "w": 640, "h": 480, "stop": "stop"}, "items": [
    {"id": "cadran", "kind": "gauge", "var": "jauge", "x": 300, "y": 40, "min": 0, "max": 100, "unit": "V"},
    {"id": "barre", "kind": "bar", "var": "jauge", "x": 300, "y": 260, "w": 200, "max": 20, "color": "amber", "dir": "v"},
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc", "size": 18},
    {"id": "cadre", "kind": "frame", "x": 10, "y": 60, "w": 200, "h": 100},
]}


def prop(nid, x, y, lignes, cible):
    """Un nœud « Propriétés » : sa cible ({"var": …}, {"global": …}, {"element": …} ou {"decor": …}) et ses lignes, « clé »
    pour une lecture, « =clé » pour une écriture."""
    return node(nid, "ihmprop", x, y, items=list(lignes), **cible)


def tourne(dedans, fils, nid="L"):
    """Une boucle While : cinq millisecondes par tour, « tours » compte, « stop » la finit."""
    noeuds = list(dedans) + [node("inc", "num.inc", 400, 420), wr("wt", "tours", 520, 424), const("c5", "i32", 5, 400, 480), node("at", "time.wait", 520, 470),
                             rd("rs", "stop", 400, 540)]
    liens = list(fils) + [wire(90, (nid, "i"), ("inc", "x")), wire(91, ("inc", "out"), ("wt", "in")), wire(92, ("c5", "out"), ("at", "ms")),
                          wire(93, ("rs", "out"), (nid, "stop"))]
    return {"id": nid, "type": "while", "x": 40, "y": 40, "w": 760, "h": 620, "tunnels": [], "frames": [{"nodes": noeuds, "wires": liens}]}


def banc(cible=None, lues=("max", "unit", "digits", "hideLabel"), ecrites=("max", "label", "digits"), elements=None):
    """Le VI d'essai. À chaque tour : si « écrire » est vrai, un nœud « Propriétés » écrit le maximum (« maxi »), le libellé
    (« texte ») et les décimales (« chiffres ») de sa cible ; puis un autre nœud, à sa droite, en lit des réglages, que
    quatre indicateurs montrent. La cible, à défaut : la sortie « jauge », un cadran de la face-avant."""
    cible = JAUGE if cible is None else cible
    sources = {"max": "maxi", "label": "texte", "digits": "chiffres", "text": "texte", "color": "texte", "design": "texte", "unit": "texte", "w": "chiffres", "x": "chiffres",
               "step": "maxi", "history": "chiffres"}
    lus = [rd("r" + k, sources[k], 20, 20 + 60 * n) for n, k in enumerate(ecrites)]
    ecrit = struct("C", "case", 40, 60, 320, 260, frames=[
        (lus + [prop("PE", 160, 20, ["=" + k for k in ecrites], cible)], [wire(30 + n, ("r" + k, "out"), ("PE", "=" + k)) for n, k in enumerate(ecrites)]),
        ([], []),
    ])
    sorties = {"max": "lu_max", "unit": "lu_unite", "digits": "lu_chiffres", "hideLabel": "lu_cache", "text": "lu_unite", "size": "lu_chiffres", "bold": "lu_cache",
               "x": "lu_place", "w": "lu_place", "color": "lu_unite", "design": "lu_unite", "dir": "lu_unite", "mark": "lu_max", "label": "lu_unite", "readout": "lu_cache",
               "history": "lu_chiffres", "tab": "lu_chiffres"}
    lit = prop("PL", 420, 60, lues, cible)
    dedans = [rd("re", "ecrire", 10, 10), ecrit, lit] + [wr("w" + k, sorties[k], 620, 60 + 60 * n) for n, k in enumerate(lues)]
    fils = [wire(1, ("re", "out"), ("C", "sel"))] + [wire(10 + n, ("PL", k), ("w" + k, "in")) for n, k in enumerate(lues)]
    variables = [var("ecrire", "écrire", "bool", "in", False), var("maxi", "maxi", "f64", "in", 50), var("texte", "texte", "string", "in", "Tension"),
                 var("chiffres", "chiffres", "i32", "in", 2), var("stop", "stop", "bool", "in", False), var("jauge", "jauge", "f64", "out", 0),
                 var("lu_max", "lu max", "f64", "out", 0), var("lu_unite", "lu unité", "string", "out", "?"), var("lu_chiffres", "lu chiffres", "i32", "out", 0),
                 var("lu_cache", "lu caché", "bool", "out", True), var("lu_place", "lu place", "i32", "out", 0), var("tours", "tours", "i32", "out", 0)]
    return [tourne(dedans, fils)], [], variables, [CADRAN] if elements is None else elements


def verifie(d, attendu=0):
    code, out = cli("check", d)
    assert code == attendu, out
    return out


def analyse(tmp_path, nom="P"):
    """Ce que l'analyse du projet dit à l'éditeur."""
    with Server(workspace=str(tmp_path)) as srv:
        code, res = srv.post("/api/check", {"project": nom, "overrides": {}})
    assert code == 200, res
    return res


def seul(lignes, cible, variables=(), elements=None):
    """Un VI qui n'a qu'un nœud « Propriétés », ses écritures câblées à des constantes de leur type."""
    noeuds, fils = [prop("P", 300, 40, lignes, cible)], []
    for n, ligne in enumerate(lignes):
        if not ligne.startswith("=") or ligne in lignes[:n]:
            continue
        cle = ligne[1:]
        typ = "f64" if cle in ("max", "min", "step", "mark") else "i32" if cle in ("digits", "x", "y", "w", "h", "history", "tab", "size") else "bool" if cle in ("hideLabel", "bold") else "string"
        noeuds.append(const(f"c{n}", typ, {"f64": 1.5, "i32": 3, "bool": True, "string": "abc"}[typ], 40, 40 + 60 * n))
        fils.append(wire(n, (f"c{n}", "out"), ("P", ligne)))
    return (noeuds, fils, list(variables)) + (() if elements is None else (elements,))


# --- ce qu'un VI enregistre -------------------------------------------------------------------------------------------------

def test_format_47_et_modele(tmp_path):
    """Un nœud « Propriétés » de l'IHM est un nœud « ihmprop » : sa cible sous « var », « global », « element » ou
    « decor », ses lignes sous « items ». Le VI qui en a un passe au format 47, et seulement lui. À la lecture, la cible est
    la première dite, les autres sont écartées, comme une cible vide ou qui n'est pas un texte ; une ligne qui n'est pas un
    texte, ou vide, aussi. Ce que le nœud vise et montre n'est pas vérifié ici : le VI ne connaît ni la table des éléments
    ni l'IHM. Un format à venir est refusé."""
    vrac = node("P", "ihmprop", 40, 40, items=["max", "=max", "", 3, None, "=", ["x"], "inconnu", "=label"], var="jauge", element="titre", decor=5, **{"global": ""})
    autre = node("Q", "ihmprop", 40, 200, items="max", var="", element="titre", decor="d1")
    sans = node("R", "ihmprop", 40, 360, var=12)
    variables = [var("jauge", "jauge", "f64", "out", 0)]
    d = projet(tmp_path, {"Main": ([vrac, autre, sans], [], variables), "Sans": ([], [], variables)})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans"):
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})[0] == 200
        lu = srv.get("/api/vi?project=P&vi=Main")[1]
    assert [n["props"] for n in lu["diagram"]["nodes"]] == [{"items": ["max", "=max", "inconnu", "=label"], "var": "jauge"}, {"items": [], "element": "titre"}, {"items": []}]
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        texte = f.read()
    assert json.loads(texte)["format"] == 47
    assert '      {"id": "P", "type": "ihmprop", "x": 40, "y": 40, "props": {"items": ["max", "=max", "inconnu", "=label"], "var": "jauge"}},\n' in texte, texte
    with open(os.path.join(d, "Sans.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] < 46
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 58, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 57 : un cadre web sans variable sur la face-avant
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out


# --- ce que l'analyse en dit ------------------------------------------------------------------------------------------------

def test_les_broches_du_noeud(tmp_path):
    """Chaque ligne est une broche : une sortie pour une lecture, une entrée pour une écriture, du type du réglage dans
    la table des éléments — un nombre, un entier, un booléen, un texte (un choix, une couleur). Le type ne dépend pas de
    l'élément visé. Une entrée propose à la constante qu'on y câble les valeurs du choix, les noms des couleurs."""
    lignes = ["max", "digits", "hideLabel", "label", "dir", "color", "=max", "=digits", "=hideLabel", "=unit", "=dir", "=color", "x", "names"]
    projet(tmp_path, {"Main": seul(lignes, JAUGE, [var("jauge", "jauge", "f64", "out", 0)], [CADRAN])})
    res = analyse(tmp_path)
    assert [d for d in res["diagnostics"] if d["severity"] == "error"] == [], res["diagnostics"]
    pins = res["vis"]["Main"]["pins"]
    assert {k: pins["P." + k] for k in lignes} == {"max": "f64", "digits": "i32", "hideLabel": "bool", "label": "string", "dir": "string", "color": "string", "=max": "f64",
                                                    "=digits": "i32", "=hideLabel": "bool", "=unit": "string", "=dir": "string", "=color": "string", "x": "i32", "names": "string"}


def test_ce_que_l_analyse_refuse(tmp_path):
    """Un nœud sans cible ; une variable, une variable globale, un décor que le VI ou le projet n'a pas ; un élément que la
    vue web dessinée du projet n'a pas ; un réglage inconnu de la table, ou qui ne se lit pas depuis un diagramme (les zones
    de couleur, « Tracer aussi ») ; une ligne dite deux fois ; l'écriture d'un réglage fixé quand la fenêtre se dessine
    (l'historique d'un graphe déroulant, le rang de tabulation) ; un nœud sans ligne — s'il n'a pas non plus de cible, on ne
    lui reproche que cela — ; une écriture sans fil."""
    jauge = [var("jauge", "jauge", "f64", "out", 0)]
    cas = {
        "SansCible": (seul(["max"], {}, jauge), "Ce nœud ne vise aucun élément de l'IHM : choisissez sa cible dans sa fiche — une variable que l'IHM montre, un élément de "
                                                  "l'IHM du projet, un décor de la face-avant, un élément reçu sur un fil."),
        "Variable": (seul(["max"], {"var": "v9"}, jauge), "Ce nœud vise une variable que le VI n'a pas, ou n'a plus (« v9 »). Choisissez la cible de ce nœud dans sa fiche, ou supprimez-le."),
        "Globale": (seul(["max"], {"global": "g9"}, jauge), "Ce nœud vise une variable globale que le projet n'a pas, ou n'a plus (« g9 »). Choisissez la cible de ce nœud dans sa "
                                                            "fiche, ou supprimez-le."),
        "Decor": (seul(["text"], {"decor": "d9"}, jauge, [{"id": "d1", "kind": "text", "x": 1, "y": 1, "text": "Titre"}]),
                  "Le décor que vise ce nœud n'est pas, ou n'est plus, sur la face-avant de ce VI. Choisissez la cible de ce nœud dans sa fiche, ou supprimez-le."),
        "Element": (seul(["text"], {"element": "fantome"}, jauge), "L'IHM « principale » n'a pas, ou n'a plus, d'élément « fantome ». Choisissez la cible de ce nœud dans "
                                                                   "sa fiche, ou supprimez-le. Ou redonnez cet ID à l'élément, dans l'éditeur de la vue."),
        "Inconnu": (seul(["max", "couleur"], JAUGE, jauge), "Ce nœud montre un réglage que les éléments d'une IHM n'ont pas, ou qui ne se lit pas depuis un diagramme (« couleur ») "
                                                            ": retirez cette ligne."),
        "Zones": (seul(["zones"], JAUGE, jauge), "qui ne se lit pas depuis un diagramme (« zones ») : retirez cette ligne."),
        "Aussi": (seul(["more"], JAUGE, jauge), "qui ne se lit pas depuis un diagramme (« more ») : retirez cette ligne."),
        "Double": (seul(["max", "=max", "max"], JAUGE, jauge), "« Maximum » est lu deux fois par ce nœud : retirez l'une des deux lignes."),
        "DoubleEcrit": (seul(["=unit", "=unit"], JAUGE, jauge), "« Unité » est écrit deux fois par ce nœud : retirez l'une des deux lignes."),
        "Historique": (seul(["history", "=history"], JAUGE, jauge), "« Historique » se lit, sans s'écrire : ce réglage est fixé quand la fenêtre se dessine. Passez cette ligne en "
                                                                    "lecture, ou retirez-la."),
        "Tabulation": (seul(["=tab"], JAUGE, jauge), "« Rang de tabulation » se lit, sans s'écrire"),
        "Vide": (seul([], JAUGE, jauge), "Ce nœud ne montre aucun réglage : choisissez-en un dans sa fiche."),
        "Nu": (seul([], {}, jauge), "Ce nœud ne vise aucun élément de l'IHM"),          # tel qu'on le pose là où rien ne se vise : sa cible d'abord
    }
    d = vue(projet(tmp_path, {"Main": ([], [], jauge + [var("stop", "stop", "bool", "in", False)]), **{nom: contenu for nom, (contenu, _) in cas.items()},
                              "SansFil": ([prop("P", 300, 40, ["=max"], JAUGE)], [], jauge)}), VUE)
    out = verifie(d, 1)
    for nom, (_, message) in cas.items():
        assert any(message in ligne and nom in ligne for ligne in out.splitlines()), (nom, message, out)
    assert any("SansFil" in ligne and "Maximum" in ligne and "câbl" in ligne for ligne in out.splitlines()), out
    # Une faute par cas, et pas davantage ; « Historique » garde sa broche : le fil qui y arrive n'est pas en cause.
    res = analyse(tmp_path)
    par_vi = {}
    for diag in res["diagnostics"]:
        if diag["severity"] == "error":
            par_vi[diag["vi"]] = par_vi.get(diag["vi"], 0) + 1
    assert par_vi == {**{nom: 1 for nom in cas}, "SansFil": 1}, par_vi


def test_ce_que_l_analyse_signale(tmp_path):
    """Des avertissements, qui n'empêchent pas de construire : la variable que ni la face-avant du VI ni la vue web ne
    montrent (une variable locale qu'on n'y a pas posée, un élément retiré de la face-avant) ; la variable globale
    qu'aucune IHM ne montre ; l'élément d'une vue quand le projet n'en a pas ; le réglage qu'aucun des éléments visés n'a.
    Un nœud dont la cible se voit et dont les réglages sont ceux de ses éléments ne dit rien."""
    jauge = var("jauge", "jauge", "f64", "out", 0)
    locale = var("mem", "mémoire", "f64", "local", 0)
    d = globales(projet(tmp_path, {
        "Main": seul(["max", "=unit"], JAUGE, [jauge], [CADRAN]),
        "Locale": seul(["max"], {"var": "mem"}, [jauge, locale]),
        "Retiree": seul(["max"], JAUGE, [jauge], [{**CADRAN, "hidden": True}]),
        "Globale": seul(["max"], {"global": "g1"}, [jauge]),
        "Element": seul(["text"], {"element": "titre"}, [jauge]),
        "Reglage": seul(["max", "=onText", "action"], JAUGE, [jauge], [CADRAN]),
        "Decor": seul(["text", "size", "max"], {"decor": "d1"}, [jauge], [{"id": "d1", "kind": "text", "x": 1, "y": 1, "text": "Titre"}]),
        "Onglets": seul(["side", "text"], {"decor": "d1"}, [jauge], [{"id": "d1", "kind": "tabs", "x": 1, "y": 1, "pages": [{"id": "un"}]}]),
    }), [{"id": "g1", "name": "niveau", "type": "f64"}])   # le décor se dit par son ID, pas par son texte
    out = verifie(d)
    res = analyse(tmp_path)
    assert [x for x in res["diagnostics"] if x["severity"] == "error"] == []
    dits = {}
    for diag in res["diagnostics"]:
        dits.setdefault(diag["vi"], []).append((diag["node"], diag["message"]))
    absent = " Ce nœud ne change rien, et ses lectures rendent le réglage absent."
    assert dits == {
        "Locale": [("P", "La face-avant de ce VI ne montre pas « mémoire »." + absent + " Posez la variable sur l'IHM, ou retirez ce nœud.")],
        "Retiree": [("P", "La face-avant de ce VI ne montre pas « jauge »." + absent + " Posez la variable sur l'IHM, ou retirez ce nœud.")],
        "Globale": [("P", "Aucune IHM ne montre la variable globale « niveau » : ni une face-avant, ni l'IHM du projet." + absent + " Posez-la sur l'IHM, ou retirez ce nœud.")],
        "Element": [("P", "Ce nœud vise l'élément « titre » d'une IHM dessinée, et le projet n'en a pas : il ne change rien, et ses lectures rendent le réglage absent. "
                          "Choisissez « IHM du projet » dans les propriétés du projet, ou donnez une autre cible à ce nœud.")],
        "Reglage": [("P", "« Texte à vrai » n'est pas un réglage de « jauge » (un cadran) : cette ligne ne change rien, et sa lecture rend le réglage absent. Retirez-la, ou "
                          "choisissez un autre réglage."),
                    ("P", "« Action mécanique » n'est pas un réglage de « jauge » (un cadran) : cette ligne ne change rien, et sa lecture rend le réglage absent. Retirez-la, ou "
                          "choisissez un autre réglage.")],
        "Decor": [("P", "« Maximum » n'est pas un réglage du décor « Texte1 » (un décor de face-avant) : cette ligne ne change rien, et sa lecture rend le réglage "
                        "absent. Retirez-la, ou choisissez un autre réglage.")],
        "Onglets": [("P", "« Texte » n'est pas un réglage du décor « Onglets1 » (un décor de face-avant) : cette ligne ne change rien, et sa lecture rend le réglage "
                          "absent. Retirez-la, ou choisissez un autre réglage.")],
    }, dits
    assert "avertissement" in out


def test_ce_que_l_analyse_dit_a_l_editeur(tmp_path):
    """Pour offrir les réglages d'une cible, l'éditeur reçoit avec l'analyse les sortes — formes et décors de la table des
    éléments — des éléments qui la montrent : par VI, celles de chaque variable sur sa face-avant (la forme demandée si
    elle convient, sinon celle d'office ; rien pour un élément qui en est retiré), puis sur la vue web dessinée pour le VI
    principal, et la sorte de chaque décor de sa face-avant ; pour le projet, celles de chaque variable globale, et les
    éléments de la vue dans son ordre, avec la variable que chacun montre. Leurs méthodes sont dans tests/test_methodes.py."""
    noeuds, fils, variables, _ = banc()
    locales = [var("mem", "mémoire", "f64", "local", 0), var("pose", "posée", "bool", "local", False)]
    elements = [CADRAN, {"var": "pose", "role": "control", "x": 1, "y": 1}, {"var": "maxi", "style": "led", "x": 1, "y": 60}, {"var": "texte", "hidden": True},
                {"global": "g1", "style": "tank", "x": 1, "y": 200}, {"id": "d1", "kind": "text", "x": 1, "y": 1, "text": "Titre"}, {"id": "d2", "kind": "frame", "x": 1, "y": 1},
                {"id": "d3", "kind": "panel", "x": 1, "y": 1}, {"id": "d4", "kind": "tabs", "x": 1, "y": 1, "pages": [{"id": "un"}]}]
    modele = {**VUE, "items": VUE["items"] + [{"id": "niveau", "kind": "thermo", "var": "g1", "x": 1, "y": 300}, {"id": "seuil", "kind": "knob", "var": "g2", "role": "control", "x": 1, "y": 380},
                                                {"id": "libre", "kind": "slider", "x": 1, "y": 420}]}
    d = globales(vue(projet(tmp_path, {"Main": (noeuds, fils, variables + locales, elements), "Autre": ([], [], [var("jauge", "jauge", "i32", "in", 0)], [{"global": "g2", "role": "control"}])}),
                     modele), [{"id": "g1", "name": "niveau", "type": "f64"}, {"id": "g2", "name": "seuil", "type": "f64"}, {"id": "g3", "name": "seule", "type": "f64"}])
    verifie(d)
    res = analyse(tmp_path)
    sortes = lambda ihm: {cle: ce for cle, ce in ihm.items() if cle != "methods"}      # noqa: E731
    assert sortes(res["vis"]["Main"]["ihm"]) == {"vars": {"chiffres": ["field"], "ecrire": ["button"], "jauge": ["gauge", "bar"], "lu_cache": ["led"], "lu_chiffres": ["field"],
                                                          "lu_max": ["field"], "lu_place": ["field"], "lu_unite": ["text"], "maxi": ["field"], "pose": ["button"], "stop": ["button"], "tours": ["field"]},
                                                 "decors": {"d1": "label", "d2": "frame", "d3": "panel", "d4": "tabs"}}
    assert sortes(res["vis"]["Autre"]["ihm"]) == {"vars": {"jauge": ["field"]}, "decors": {}}
    assert sortes(res["ihm"]) == {"globals": {"g1": ["tank", "thermo"], "g2": ["field", "knob"]},
                                  "elements": [{"id": "cadran", "kind": "gauge", "var": "jauge"}, {"id": "barre", "kind": "bar", "var": "jauge"}, {"id": "titre", "kind": "label"},
                                               {"id": "cadre", "kind": "frame"}, {"id": "niveau", "kind": "thermo", "var": "g1"}, {"id": "seuil", "kind": "knob", "var": "g2"},
                                               {"id": "libre", "kind": "slider"}]}
    # Un projet sans IHM d'aucune sorte ne dit rien de plus qu'avant.
    autre = tmp_path / "nu"
    projet(autre, {"Main": ([], [], [var("mem", "mémoire", "f64", "local", 0)])})
    nu = analyse(autre)
    assert "ihm" not in nu and "ihm" not in nu["vis"]["Main"]


def test_les_vi_qui_visent_un_element_de_la_vue(tmp_path):
    """Pour qu'un élément de la vue web qui change d'ID entraîne les nœuds qui le visent, l'analyse nomme, pour chacun, les VI
    qui le visent par son ID : chacun une fois, dans l'ordre des VI. Un élément que nul ne vise n'en dit rien ; viser la
    variable qu'il montre n'est pas le viser."""
    deux = seul(["text"], {"element": "titre"})
    deux = (deux[0] + [prop("Q", 300, 200, ["w"], {"element": "titre"}), prop("R", 300, 260, ["max"], {"element": "barre"})], *deux[1:])
    projet(tmp_path, {"Main": seul(["max", "unit"], JAUGE, [var("jauge", "jauge", "f64", "out", 0), var("stop", "stop", "bool", "in", False)]), "Zone": deux,
                      "Autre": seul(["x"], {"element": "titre"}), "Tiers": seul(["max"], {"element": "absent"})})
    vue(os.path.join(tmp_path, "P"), VUE)
    res = analyse(tmp_path)
    assert {e["id"]: e.get("aimed") for e in res["ihm"]["elements"]} == {"cadran": None, "barre": ["Zone"], "titre": ["Autre", "Zone"], "cadre": None}, res["ihm"]["elements"]


# Des IDs, et s'ils conviennent : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ » ; quarante au plus ;
# pas « filaire… », le nom de ce que la page du programme pose elle-même.
IDS = {"etat": True, "Texte1": True, "mes-ure_2": True, "x" * 40: True, "FILtre": True, "": False, "été": False, "deux mots": False, "2e": False, "_a": False, "filaire-1": False,
       "x" * 41: False, "a.b": False, "a#b": False}


def decors_lus(srv, panel, nom="P"):
    """L'ID que le cœur donne à chaque décor d'une face-avant écrite ainsi, dans son ordre, et le VI qu'il rend."""
    with open(os.path.join(srv.workspace, nom, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 42, "description": "", "panel": {"items": panel}, "diagram": {"nodes": [], "wires": []}}, f)
    code, lu = srv.get(f"/api/vi?project={nom}&vi=Main")
    assert code == 200, lu
    return [(it["id"], it["name"]) for it in lu["panel"]["items"] if "id" in it], lu


def test_l_id_d_un_decor(tmp_path):
    """Un décor de face-avant a un ID, « name », que l'utilisateur voit et règle, et que lui seul porte ; « id », que visent
    les nœuds et que nomme ce qui voyage, ne se voit pas. Le cœur en donne un à qui n'en a pas de bon — un fichier
    d'avant, un nom refusé, un nom déjà pris — : le nom de sa sorte et le premier numéro libre, dans l'ordre du fichier. Un
    bon reste, où qu'il soit. Enregistré, il est dans le fichier, dont le format ne monte pas ; relu, il est le même.
    L'éditeur a la même règle et les mêmes noms d'office (idProblem, DECOR_STEMS, web/js/doc.js)."""
    d = projet(tmp_path, {"Main": ([], [], [])})
    decor = lambda i, kind="text", **reste: {"id": i, "kind": kind, "x": 10, "y": 10, **reste}  # noqa: E731
    with Server(workspace=str(tmp_path)) as srv:
        # Un fichier d'avant : aucun n'en a.
        assert decors_lus(srv, [decor("d3"), decor("d1", "frame"), decor("d7")])[0] == [("d3", "Texte1"), ("d1", "Cadre1"), ("d7", "Texte2")]
        # Des bons, qui restent ; un nom pris deux fois, des noms refusés : les premiers numéros que nul n'a pris.
        noms, lu = decors_lus(srv, [decor("a"), decor("b", "frame", name="Texte1"), decor("c", name="Texte1"), decor("d", name="été"), decor("e", "frame", name=""),
                                    decor("f", name=12), decor("g", name="etat"), decor("h", "frame", name="Cadre1"), decor("i", name="texte1")])
        assert noms == [("a", "Texte2"), ("b", "Texte1"), ("c", "Texte3"), ("d", "Texte4"), ("e", "Cadre2"), ("f", "Texte5"), ("g", "etat"), ("h", "Cadre1"), ("i", "texte1")]
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": lu})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            ecrit = json.load(f)
        assert ecrit["format"] < 47 and [(it["id"], it["name"]) for it in ecrit["panel"]["items"]] == noms
        assert decors_lus(srv, ecrit["panel"]["items"])[0] == noms
        # La règle, nom par nom.
        assert {nom: decors_lus(srv, [decor("a", name=nom)])[0] == [("a", nom)] for nom in IDS} == IDS
        # L'élément d'une variable n'en a pas : le sien est le nom de la variable.
        _, lu = decors_lus(srv, [{"global": "g1", "x": 1, "y": 1}, decor("a")])
        assert "name" not in lu["panel"]["items"][0]
    if not shutil.which("node"):
        return
    js = ("const m = await import(process.argv[1]); const ids = JSON.parse(process.argv[2]);"
          "console.log(JSON.stringify({ stems: m.DECOR_STEMS, bons: Object.fromEntries(ids.map((i) => [i, !m.idProblem(i, [])])), pris: m.idProblem('etat', ['titre', 'etat']) }));")
    r = subprocess.run(["node", "--input-type=module", "-e", js, os.path.join(ROOT, "web", "js", "doc.js"), json.dumps(list(IDS))], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    editeur = json.loads(r.stdout)
    assert editeur["bons"] == IDS and editeur["pris"] == "Un autre élément a déjà l'ID « etat »."
    with open(os.path.join(ROOT, "src", "model.cpp"), encoding="utf-8") as f:
        liste = re.search(r"std::map<std::string, std::string> stems = \{(.*?)\};", f.read(), re.S).group(1)
    assert editeur["stems"] == dict(re.findall(r'\{"(\w+)", "(\w+)"\}', liste)) and {"text", "frame"} <= set(editeur["stems"])


def test_une_globale_visee_ne_se_retire_pas(tmp_path):
    """Un nœud « Propriétés » qui vise une variable globale s'en sert, qu'une IHM la montre ou non : l'analyse dit quels VI
    la visent — chacun une fois, la page « Variables globales » le montre —, sans la compter lue ni écrite. Tant qu'un VI
    enregistré la vise, le projet refuse de la retirer, comme pour un accès. Une globale que rien ne vise se retire."""
    variables = [{"id": "g1", "name": "niveau", "type": "f64"}, {"id": "g2", "name": "seuil", "type": "f64"}, {"id": "g3", "name": "libre", "type": "f64"}]
    deux = seul(["label"], {"global": "g2"})
    deux = (deux[0] + [prop("Q", 300, 200, ["=label", "max"], {"global": "g2"}), const("ct", "string", "Seuil", 40, 200)], [wire(1, ("ct", "out"), ("Q", "=label"))], deux[2])
    d = globales(projet(tmp_path, {"Main": seul(["max"], {"global": "g1"}, elements=[{"global": "g1", "style": "tank"}]), "Autre": deux,
                                   "Tiers": seul(["label"], {"global": "g2"})}), variables)
    verifie(d)
    with Server(workspace=str(tmp_path)) as srv:
        res = srv.post("/api/check", {"project": "P", "overrides": {}})[1]
        assert {g: v.get("aimed") for g, v in res["globals"].items()} == {"g1": ["Main"], "g2": ["Autre", "Tiers"], "g3": None}
        assert res["globals"]["g2"] == {"name": "seuil", "scope": "global", "type": "f64", "ident": "flg::seuil", "reads": 0, "writes": 0, "aimed": ["Autre", "Tiers"]}
        retire = lambda gid: srv.post("/api/project/globals", {"project": "P", "globals": [g for g in variables if g["id"] != gid]})  # noqa: E731
        # « niveau » est aussi posée sur la face-avant de « Main » : le nœud est dit d'abord, comme un accès le serait.
        assert retire("g1") == (400, {"error": "La variable globale « niveau » est encore utilisée par le VI « Main »."})
        assert retire("g2") == (400, {"error": "La variable globale « seuil » est encore utilisée par le VI « Autre »."})
        assert retire("g3")[0] == 200
        with open(os.path.join(d, "globals.json"), encoding="utf-8") as f:
            assert [g["id"] for g in json.load(f)["variables"]] == ["g1", "g2"]


# --- le C++ généré ----------------------------------------------------------------------------------------------------------

def test_le_code_d_un_vi_execute_seul(tmp_path):
    """Exécuté depuis sa face-avant, le VI écrit chaque réglage dans une propriété du runtime, nommée par la variable et
    le réglage ; sa valeur de départ est celle de la fiche — le maximum et l'unité du cadran —, sinon celle d'office de la
    table, sinon le réglage absent (−1 pour un entier). Un entier écrit est ramené dans les bornes de la table. La même
    fonction, pour un programme sans IHM, n'écrit rien : une lecture rend le réglage absent, une écriture n'évalue que sa
    valeur ; et son source ne demande rien à fl_panel.h. Le tout se compile sans avertissement."""
    d = projet(tmp_path, {"Main": banc()})
    verifie(d)
    assert cli("gen", d, "--face", "Main")[0] == 0
    cpp = genere(d, "face_Main.cpp")
    for attendu in ('flrt::property<double>("jauge.max", "Maximum de « jauge »", 100.0).set(flrt::property_number(maxi_rmax));',
                    'flrt::property<std::string>("jauge.label", "Libellé de « jauge »", "").set(texte_rlabel);',
                    'flrt::property<int32_t>("jauge.digits", "Décimales de « jauge »", -1).set(flrt::property_int(chiffres_rdigits, 0, 12));',
                    'const double max_PL = flrt::property<double>("jauge.max", "Maximum de « jauge »", 100.0).get();',
                    'const std::string unit_PL = flrt::property<std::string>("jauge.unit", "Unité de « jauge »", "V").get();',
                    'const int32_t digits_PL = flrt::property<int32_t>("jauge.digits", "Décimales de « jauge »", -1).get();',
                    'const bool hideLabel_PL = flrt::property<bool>("jauge.hideLabel", "Libellé caché de « jauge »", false).get();'):
        assert attendu in cpp, (attendu, cpp)
    assert cpp.index("// Propriétés de « jauge » [PE]") < cpp.index("// Propriétés de « jauge » [PL]")      # sans fil entre eux : de gauche à droite
    strict(d, only=("face_Main.cpp", "face_Main_main.cpp"))
    assert cli("gen", d)[0] == 0
    cpp = genere(d, "vi_Main.cpp")
    for attendu in ("    // L'IHM de ce programme ne montre pas sa cible : rien ne voyage.\n", "(void)(maxi);", "(void)(texte);", "(void)(chiffres);",
                    "const double max_PL = std::numeric_limits<double>::quiet_NaN();", "const std::string unit_PL = std::string();", "const int32_t digits_PL = -1;",
                    "const bool hideLabel_PL = false;"):
        assert attendu in cpp, (attendu, cpp)
    assert "flrt::property" not in cpp and "fl_panel.h" not in cpp
    strict(d, only=("vi_Main.cpp", "main.cpp"))


def test_les_bornes_d_un_reglage(tmp_path):
    """Ce que la table dit d'un réglage se retrouve dans le code, qui ramène une écriture à ce que le réglage admet : un
    entier entre ses bornes (une largeur, de 10 à 10 000 pixels) ; un nombre qui doit dépasser un plancher (un pas,
    strictement positif), sinon c'est le réglage absent ; un nombre fini ; un choix parmi ses valeurs ; une couleur parmi
    les noms de la table, ou écrite « #c00000 ». Un texte et un booléen passent tels quels."""
    lignes = ["=w", "=step", "=min", "=unit", "=hideLabel", "=x", "=dir"]
    jauge = var("jauge", "jauge", "f64", "in", 0)
    d = projet(tmp_path, {"Main": seul(lignes, JAUGE, [jauge], [{"var": "jauge", "style": "slider", "x": 12, "y": 34, "step": 0.5}]),
                          "Couleur": seul(["=color", "=base"], JAUGE, [var("jauge", "jauge", "i32", "out", 0)], [{**CADRAN, "color": "amber"}])})
    verifie(d)
    assert cli("gen", d, "--face", "Main")[0] == 0
    cpp = genere(d, "face_Main.cpp")
    for attendu in ('flrt::property<int32_t>("jauge.w", "Largeur de « jauge »", -1).set(flrt::property_int(3, 10, 10000));',
                    'flrt::property<double>("jauge.step", "Pas de « jauge »", 0.5).set(flrt::property_above(1.5, 0.0));',
                    'flrt::property<double>("jauge.min", "Minimum de « jauge »", std::numeric_limits<double>::quiet_NaN()).set(flrt::property_number(1.5));',
                    'flrt::property<std::string>("jauge.unit", "Unité de « jauge »", "").set(std::string("abc"));',
                    'flrt::property<bool>("jauge.hideLabel", "Libellé caché de « jauge »", false).set(true);',
                    'flrt::property<int32_t>("jauge.x", "Gauche de « jauge »", 12).set(flrt::property_int(3, 0, 100000));',
                    'flrt::property<std::string>("jauge.dir", "Sens de « jauge »", "h").set(flrt::property_choice(std::string("abc"), {"h", "v"}));'):
        assert attendu in cpp, (attendu, cpp)
    strict(d, only=("face_Main.cpp",))
    assert cli("gen", d, "--face", "Couleur")[0] == 0
    cpp = genere(d, "face_Couleur.cpp")
    for attendu in ('flrt::property<std::string>("jauge.color", "Couleur de « jauge »", "amber").set(flrt::property_color(std::string("abc"), {"green", "red", "amber", "blue"}));',
                    'flrt::property<std::string>("jauge.base", "Base de « jauge »", "").set(flrt::property_choice(std::string("abc"), {"", "hex", "bin"}));'):
        assert attendu in cpp, (attendu, cpp)
    strict(d, only=("face_Couleur.cpp",))


# --- le programme qui tourne ------------------------------------------------------------------------------------------------

def joue(e, lit, ecrit):
    """Le déroulé commun à chaque IHM : lit(clé) rend la valeur d'une variable ou d'une propriété telle que la fenêtre l'a
    reçue (None : pas reçue), ecrit(variable, valeur) règle une commande."""
    # Avant toute écriture : rien ne part vers la fenêtre, et une lecture rend la fiche.
    lit.attend(lambda: lit("tours") is not None and lit("tours") >= 3)
    assert [k for k in lit.tout() if "." in k] == []
    assert (lit("lu_max"), lit("lu_unite"), lit("lu_chiffres"), lit("lu_cache")) == (100, "V", -1, False)
    # Le diagramme écrit : la fenêtre reçoit les réglages avec l'état, et la lecture qui suit les rend.
    ecrit("ecrire", True)
    lit.attend(lambda: lit("jauge.max") == 50 and lit("jauge.label") == "Tension" and lit("jauge.digits") == 2 and lit("lu_max") == 50 and lit("lu_chiffres") == 2)
    assert [k for k in lit.tout() if "." in k] == ["jauge.digits", "jauge.label", "jauge.max"]
    # Il change un réglage : celui-là seul repart. Un entier reste dans ses bornes, et un négatif est le réglage absent.
    ecrit("maxi", 12.5)
    ecrit("chiffres", 99)
    lit.attend(lambda: lit("jauge.max") == 12.5 and lit("jauge.digits") == 12 and lit("lu_chiffres") == 12)
    ecrit("chiffres", -7)
    ecrit("texte", "")
    ecrit("maxi", "NaN")
    # Un réglage retiré part « null » : la fenêtre rend alors à l'élément son réglage d'office. Le diagramme le relit absent.
    lit.attend(lambda: lit.absent("jauge.digits") and lit("jauge.label") == "" and lit.absent("jauge.max") and lit("lu_chiffres") == -1 and lit("lu_max") == "NaN")
    assert lit("lu_unite") == "V" and lit("lu_cache") is False
    # L'infini n'est le réglage de rien : absent lui aussi.
    ecrit("maxi", 7)
    lit.attend(lambda: lit("jauge.max") == 7 and lit("lu_max") == 7)
    ecrit("maxi", "Infinity")
    lit.attend(lambda: lit.absent("jauge.max") and lit("lu_max") == "NaN")


class Lecteur:
    """Ce que la fenêtre a reçu d'un programme d'essai, lu d'une même façon pour un VI exécuté seul (Essai, ses
    « values ») et pour un programme (Ihm, ses « valeurs »)."""

    def __init__(self, essai):
        self.e = essai
        self.recu = essai.values if hasattr(essai, "values") else essai.valeurs

    def tout(self):
        return sorted(self.recu)

    def __call__(self, cle):
        return self.recu.get(cle)

    def absent(self, cle):
        """La fenêtre a-t-elle reçu ce réglage retiré (« null ») ?"""
        return cle in self.recu and self.recu[cle] is None

    def attend(self, condition, delai=15):
        self.e.attend(lambda _: condition(), delai)


def regle_seul(e):
    """Régler une commande d'un VI exécuté seul : la face-avant la prend."""
    def regle(ident, valeur):
        assert e.regle(ident, valeur) == OUI, (ident, valeur)
    return regle


def regle_fenetre(i):
    """Régler une commande d'un programme : sa fenêtre la prend."""
    def regle(ident, valeur):
        assert i.regle(ident, valeur) == (200, OUI), (ident, valeur)
    return regle


def test_sur_la_face_avant_d_un_vi_execute_seul(tmp_path):
    """Un VI exécuté depuis sa face-avant, comme le fait l'éditeur. Tant que le diagramme n'a rien écrit, aucun réglage ne
    part, et une lecture rend la fiche du cadran. Une écriture arrive avec l'état, une seule fois par changement ; la
    lecture d'après la rend. La fenêtre ne règle pas une propriété : c'est le diagramme qui l'écrit."""
    d = projet(tmp_path, {"Main": banc()})
    e = lance_seul(d, "Main")
    try:
        joue(e, Lecteur(e), regle_seul(e))
        refus = e.regle("jauge.max", 3)
        assert refus["ok"] is False and "ne se règle pas" in refus["error"], refus
        assert e.regle("stop", True) == OUI
        valeurs, code, _, err = fini(e)
        assert code == 0 and err == "", err
        assert valeurs["jauge.digits"] is None and valeurs["jauge.max"] is None and valeurs["lu_max"] == "NaN"       # la face-avant garde les derniers réglages
    finally:
        if e.p.poll() is None:
            e.p.kill()


def test_dans_le_programme_a_face_avant(tmp_path, lance):
    """Le programme dont l'IHM est la face-avant de son VI principal : le même déroulé, dans sa fenêtre. Sans IHM
    (--sans-ihm), le programme se construit et tourne : il n'écrit rien, et lit le réglage absent."""
    d = avec_ihm(projet(tmp_path, {"Main": banc()}), IHM)
    construit(d)
    i = lance(programme(d), env=VITE)
    joue(i, Lecteur(i), regle_fenetre(i))
    code, refus = i.regle("jauge.max", 3)
    assert refus["ok"] is False and "ne se règle pas" in refus["error"], (code, refus)
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda x: x.fini)
    # Le même projet, construit sans IHM : un programme console.
    construit(d, "--sans-ihm")
    cpp = genere(d, "vi_Main.cpp")
    assert "flrt::property" not in cpp and "const double max_PL = std::numeric_limits<double>::quiet_NaN();" in cpp
    r = subprocess.run([programme(d), "--ecrire=true", "--stop=true"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines()[:4] == ["lu max = nan", "lu unité = ", "lu chiffres = -1", "lu caché = false"], r.stdout      # le réglage absent


def test_dans_un_programme_a_vue_web(tmp_path, lance):
    """Le programme dont l'IHM est une vue web dessinée. Une variable que plusieurs éléments montrent a une propriété par
    réglage, pour eux tous : sa valeur de départ est la fiche du premier élément qui a ce réglage, qu'il l'ait réglé ou
    non — le maximum du cadran, sa couleur, qu'il n'a pas choisie ; le sens de la barre, que le cadran n'a pas. Un élément
    se vise aussi par son nom : un décor, son texte, sa taille ; et le même déroulé."""
    noeuds, fils, variables, _ = banc()
    d = vue(projet(tmp_path, {"Main": (noeuds, fils, variables), "Decor": banc({"element": "titre"}, lues=("text", "size", "bold", "x"), ecrites=("text",)),
                              "Barre": banc(lues=("color", "dir", "mark", "w"), ecrites=("color",))}, nom="Vue"), VUE, fichiers={})
    # « Barre » n'est pas encore le VI principal : sa « jauge » n'est que sur sa face-avant, un cadran, qui n'a pas de sens.
    assert verifie(d) == ("avertissement [Barre / PL] : « Sens » n'est pas un réglage de « jauge » (un cadran) : cette ligne ne change rien, et sa lecture rend le "
                          "réglage absent. Retirez-la, ou choisissez un autre réglage.\nProjet « Vue » : 3 VI, aucune erreur.\n")
    construit(d)
    cpp = genere(d, "face_Main.cpp")
    assert 'flrt::property<double>("jauge.max", "Maximum de « jauge »", 100.0).get()' in cpp and 'flrt::property<std::string>("jauge.unit", "Unité de « jauge »", "V")' in cpp
    i = lance(programme(d), env=VITE)
    joue(i, Lecteur(i), regle_fenetre(i))
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda x: x.fini)
    # Le premier élément qui a le réglage : le cadran pour la couleur (il n'en a pas choisi), le repère et la largeur ; la
    # barre pour le sens.
    for vi, attendus in (("Barre", ('flrt::property<std::string>("jauge.color", "Couleur de « jauge »", "")', 'flrt::property<std::string>("jauge.dir", "Sens de « jauge »", "v")',
                                    'flrt::property<double>("jauge.mark", "Repère de « jauge »", std::numeric_limits<double>::quiet_NaN())',
                                    'flrt::property<int32_t>("jauge.w", "Largeur de « jauge »", -1)')),
                         ("Decor", ('flrt::property<std::string>("#titre.text", "Texte de l\'élément « titre »", "Banc").set(texte_rtext);',
                                    'flrt::property<int32_t>("#titre.size", "Taille des lettres de l\'élément « titre »", 18).get()',
                                    'flrt::property<bool>("#titre.bold", "Gras de l\'élément « titre »", true).get()',
                                    'flrt::property<int32_t>("#titre.x", "Gauche de l\'élément « titre »", 20).get()'))):
        with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
            manifeste = json.load(f)
        manifeste["main"] = vi
        with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
            json.dump(manifeste, f, ensure_ascii=False)
        assert cli("gen", d)[0] == 0
        cpp = genere(d, f"face_{vi}.cpp")
        for attendu in attendus:
            assert attendu in cpp, (attendu, cpp)
    # Le décor, dans sa fenêtre : son texte part quand le diagramme l'écrit, et se relit.
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda x: x.valeurs.get("tours", 0) >= 3)
    assert (i.valeurs["lu_unite"], i.valeurs["lu_chiffres"], i.valeurs["lu_cache"], i.valeurs["lu_place"]) == ("Banc", 18, True, 20) and not [k for k in i.valeurs if "." in k]
    assert i.regle("ecrire", True) == (200, OUI)
    i.attend(lambda x: x.valeurs.get("#titre.text") == "Tension" and x.valeurs.get("lu_unite") == "Tension")
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda x: x.fini)


def test_une_globale_depuis_un_sous_vi(tmp_path, lance):
    """Une variable globale que l'IHM montre se vise de n'importe quel VI du programme : un sous-VI écrit le maximum de
    son réservoir, le VI principal le relit. Le source du sous-VI inclut alors fl_panel.h, avec les définitions de la
    face-avant. La variable d'un sous-VI, elle, ne se voit pas dans le programme : son nœud n'y écrit rien."""
    regler = ([rd("rm", "maxi", 40, 40), prop("PG", 220, 40, ["=max", "=unit"], {"global": "g1"}), const("u", "string", "L", 40, 120),
               prop("PV", 220, 200, ["=max", "max"], {"var": "interne"}), wr("wl", "lu", 420, 204)],
              [wire(1, ("rm", "out"), ("PG", "=max")), wire(2, ("u", "out"), ("PG", "=unit")), wire(3, ("rm", "out"), ("PV", "=max")), wire(4, ("PV", "max"), ("wl", "in"))],
              [var("maxi", "maxi", "f64", "in", 0), var("interne", "interne", "f64", "local", 0), var("lu", "lu", "f64", "out", 0)], [{"var": "interne", "style": "bar", "max": 7}])
    dedans = [rd("rm", "maxi", 20, 60), node("s", "subvi", 200, 60, vi="Regler"), wr("wi", "lu_interne", 420, 64), prop("PL", 420, 200, ["max", "unit"], {"global": "g1"}),
              wr("w1", "lu_max", 620, 200), wr("w2", "lu_unite", 620, 260)]
    fils = [wire(1, ("rm", "out"), ("s", "maxi")), wire(2, ("s", "lu"), ("wi", "in")), wire(3, ("PL", "max"), ("w1", "in")), wire(4, ("PL", "unit"), ("w2", "in"))]
    variables = [var("maxi", "maxi", "f64", "in", 50), var("stop", "stop", "bool", "in", False), var("lu_max", "lu max", "f64", "out", 0), var("lu_unite", "lu unité", "string", "out", "?"),
                 var("lu_interne", "lu interne", "f64", "out", 0), var("tours", "tours", "i32", "out", 0)]
    d = globales(projet(tmp_path, {"Main": ([tourne(dedans, fils)], [], variables, [{"global": "g1", "style": "tank", "x": 300, "y": 40, "max": 10}]), "Regler": regler}),
                 [{"id": "g1", "name": "niveau", "type": "f64"}])
    avec_ihm(d, IHM)
    out = verifie(d)
    assert "avertissement" not in out, out
    construit(d)
    cpp = genere(d, "vi_Regler.cpp")
    assert '#include "fl_runtime.h"\n#include "fl_panel.h"\n' in cpp
    assert 'flrt::property<double>("g1.max", "Maximum de « niveau »", 10.0).set(flrt::property_number(maxi));' in cpp and 'flrt::property<std::string>("g1.unit", "Unité de « niveau »", "").set(std::string("L"));' in cpp
    assert "(void)(maxi);" in cpp and "const double max_PV = std::numeric_limits<double>::quiet_NaN();" in cpp and '"interne.max"' not in cpp
    i = lance(programme(d), env=VITE)
    i.attend(lambda x: x.valeurs.get("g1.max") == 50 and x.valeurs.get("g1.unit") == "L" and x.valeurs.get("lu_max") == 50 and x.valeurs.get("lu_unite") == "L")
    assert i.valeurs["lu_interne"] == "NaN"
    assert i.regle("maxi", 8) == (200, OUI)
    i.attend(lambda x: x.valeurs.get("g1.max") == 8 and x.valeurs.get("lu_max") == 8)
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda x: x.fini)
    # Exécuté seul, le sous-VI a sa face-avant : sa variable s'y voit, et son nœud y écrit.
    assert cli("gen", d, "--face", "Regler")[0] == 0
    cpp = genere(d, "face_Regler.cpp")
    assert 'flrt::property<double>("interne.max", "Maximum de « interne »", 7.0).set(flrt::property_number(maxi_rm));' in cpp, cpp
    assert '"g1.max"' not in cpp and "(void)(maxi_rm);" in cpp, cpp      # la globale n'est pas sur cette face-avant : rien ne voyage



def test_dans_un_vi_generique(tmp_path, lance):
    """Un VI générique vise une variable globale comme un autre VI : la propriété qu'il nomme est la même pour tous les
    types qu'il prend. « Regler », dont le C++ change d'un type à l'autre, a une spécialisation par type ; « Marquer »,
    dont le C++ est le même, un seul modèle de fonction et une instance par type. Leur source inclut fl_panel.h. Appelés
    avec un entier puis avec un flottant, ils écrivent le maximum et l'unité du réservoir, que le VI principal relit."""
    regler = ([rd("rx", "x", 40, 40), node("c", "num.to_f64", 180, 40), prop("PG", 340, 40, ["=max"], {"global": "g1"}), wr("wy", "y", 340, 140)],
              [wire(1, ("rx", "out"), ("c", "x")), wire(2, ("c", "out"), ("PG", "=max")), wire(3, ("rx", "out"), ("wy", "in"))],
              [var("x", "x", "num", "in", 0), var("y", "y", "num", "out", 0)])
    marquer = ([rd("rx", "x", 40, 40), wr("wy", "y", 340, 40), const("u", "string", "L", 40, 140), prop("PG", 340, 140, ["=unit"], {"global": "g1"})],
               [wire(1, ("rx", "out"), ("wy", "in")), wire(2, ("u", "out"), ("PG", "=unit"))],
               [var("x", "x", "num", "in", 0), var("y", "y", "num", "out", 0)])
    dedans = [rd("re", "entier", 20, 40), node("s1", "subvi", 160, 40, vi="Regler"), node("m1", "subvi", 300, 40, vi="Marquer"), wr("w1", "rendu", 440, 44),
              rd("rm", "maxi", 20, 160), node("s2", "subvi", 160, 160, vi="Regler"), node("m2", "subvi", 300, 160, vi="Marquer"), wr("w2", "rendu_dbl", 440, 164),
              prop("PL", 620, 160, ["max", "unit"], {"global": "g1"}), wr("w3", "lu_max", 800, 164), wr("w4", "lu_unite", 800, 224)]
    fils = [wire(1, ("re", "out"), ("s1", "x")), wire(2, ("s1", "y"), ("m1", "x")), wire(3, ("m1", "y"), ("w1", "in")),
            wire(4, ("rm", "out"), ("s2", "x")), wire(5, ("s2", "y"), ("m2", "x")), wire(6, ("m2", "y"), ("w2", "in")),
            wire(7, ("PL", "max"), ("w3", "in")), wire(8, ("PL", "unit"), ("w4", "in"))]
    variables = [var("entier", "entier", "i32", "in", 3), var("maxi", "maxi", "f64", "in", 50), var("stop", "stop", "bool", "in", False),
                 var("rendu", "rendu", "i32", "out", 0), var("rendu_dbl", "rendu dbl", "f64", "out", 0), var("lu_max", "lu max", "f64", "out", 0),
                 var("lu_unite", "lu unité", "string", "out", "?"), var("tours", "tours", "i32", "out", 0)]
    boucle = tourne(dedans, fils)
    boucle["w"] = 960
    d = globales(projet(tmp_path, {"Main": ([boucle], [], variables, [{"global": "g1", "style": "tank", "x": 300, "y": 40, "max": 10}]),
                                   "Regler": regler, "Marquer": marquer}), [{"id": "g1", "name": "niveau", "type": "f64"}])
    avec_ihm(d, IHM)
    out = verifie(d)
    assert "avertissement" not in out, out
    construit(d)
    # « Regler » : une spécialisation par type, dans son source.
    source = genere(d, "vi_Regler.cpp")
    assert "template <>\nvoid vi_Regler<int32_t>(" in source and "template <>\nvoid vi_Regler<double>(" in source, source
    assert source.count('flrt::property<double>("g1.max", "Maximum de « niveau »", 10.0).set(flrt::property_number(') == 2 and '#include "fl_panel.h"' in source, source
    # « Marquer » : un seul corps, et ses instances.
    source = genere(d, "vi_Marquer.cpp")
    assert "template <typename T>\nvoid vi_Marquer(const T& x, T& y)\n{" in source and '#include "fl_panel.h"' in source, source
    assert source.count('flrt::property<std::string>("g1.unit", "Unité de « niveau »", "").set(std::string("L"));') == 1, source
    assert "template void vi_Marquer<int32_t>(" in source and "template void vi_Marquer<double>(" in source, source
    i = lance(programme(d), env=VITE)
    # Dans un tour, « Regler » écrit 3 puis 50 : le second appel est sous le premier, et la lecture à leur droite.
    i.attend(lambda x: x.valeurs.get("rendu") == 3 and x.valeurs.get("rendu_dbl") == 50 and x.valeurs.get("g1.unit") == "L" and x.valeurs.get("lu_unite") == "L")
    assert i.valeurs["g1.max"] in (3, 50) and i.valeurs["lu_max"] in (3, 50), i.valeurs
    assert i.regle("stop", True) == (200, OUI)
    i.attend(lambda x: x.fini)


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoProprietes, un voltmètre à deux calibres dont la face-avant est l'IHM du programme. Son diagramme règle le
    cadran : le calibre lui donne son maximum, le seuil son repère, le dépassement sa couleur et le texte d'un décor ; un
    autre nœud, à droite, relit le maximum. « Quitter » finit la boucle. Sans IHM, le même projet est un programme de
    console : ses nœuds n'y écrivent rien, et le maximum relu est le réglage absent."""
    d = str(tmp_path / "DemoProprietes")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    boucle = [n for n in vi["diagram"]["nodes"] if n["type"] == "while"][0]
    noeuds = {n["id"]: n["props"] for n in boucle["frames"][0]["nodes"] if n["type"] == "ihmprop"}
    assert vi["format"] == 47 and vi["panel"]["ihm"]["stop"] == "v3"
    assert noeuds == {"P1": {"var": "v4", "items": ["=max", "=mark", "=color"]}, "P2": {"decor": "d3", "items": ["=text"]}, "P3": {"var": "v4", "items": ["max"]}}, noeuds
    construit(d)
    cpp = genere(d, "face_Main.cpp")
    for ligne in ('flrt::property<double>("v4.max", "Maximum de « tension »", 10.0).set(flrt::property_number(',
                  'flrt::property<double>("v4.mark", "Repère de « tension »", std::numeric_limits<double>::quiet_NaN()).set(flrt::property_number(',
                  'flrt::property<std::string>("v4.color", "Couleur de « tension »", "green").set(flrt::property_color(',
                  'flrt::property<std::string>("#d3.text", "Texte du décor « etat »", "Dans la plage").set(',
                  ' = flrt::property<double>("v4.max", "Maximum de « tension »", 10.0).get();'):
        assert cpp.count(ligne) == 1, (ligne, cpp)
    exe = programme(d)
    i = lance(exe, env=VITE)
    # Au départ : le calibre de 10 V, le repère à 70 % de la pleine échelle.
    i.attend(lambda p: p.valeurs.get("v4.max") == 10 and p.valeurs.get("v4.mark") == 7 and p.valeurs.get("v5") == 10)
    assert i.valeurs["v4.color"] in ("red", "green") and i.valeurs["#d3.text"] in ("Au-dessus du seuil", "Dans la plage"), i.valeurs
    # Le seuil à zéro : la tension est au-dessus. À cent pour cent : elle ne le dépasse jamais.
    assert i.regle("v2", 0) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v4.mark") == 0 and p.valeurs.get("v4.color") == "red" and p.valeurs.get("#d3.text") == "Au-dessus du seuil")
    assert i.regle("v2", 100) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v4.mark") == 10 and p.valeurs.get("v4.color") == "green" and p.valeurs.get("#d3.text") == "Dans la plage")
    # Le calibre de 100 V : le maximum du cadran, son repère, et le maximum relu.
    assert i.regle("v1", True) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v4.max") == 100 and p.valeurs.get("v4.mark") == 100 and p.valeurs.get("v5") == 100)
    assert i.regle("v2", 50) == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v4.mark") == 50)
    assert 0 <= i.valeurs["v4"] <= 100, i.valeurs
    assert i.demande("POST", f"/set?t={i.jeton}", {"id": "v3", "value": True, "latch": True})[1]["ok"] is True      # « Quitter », un bouton armé
    i.attend(lambda p: p.fini)
    assert i.code == 0
    assert i.au_revoir() == (200, {"ok": True})
    assert i.sortie() == 0
    # Sans IHM : un programme de console. Un tour de boucle, « quitter » donné en argument ; rien ne voyage.
    construit(d, "--sans-ihm")
    cpp = genere(d, "vi_Main.cpp")
    assert "flrt::property" not in cpp and "// L'IHM de ce programme ne montre pas sa cible : rien ne voyage." in cpp, cpp
    r = subprocess.run([exe, "--quitter=true"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == "", (r.stdout, r.stderr)
    assert sorties_de(r.stdout.splitlines()) == {"tension": "5", "pleine échelle lue": "nan"}, r.stdout
