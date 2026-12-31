"""Ce que l'utilisateur fait d'un élément de l'IHM sans rien y régler, dans le cœur (format 51 des VI, format 9 des vues) :
un clic, un double clic, une touche, le clavier qui vient à l'élément ou qui s'en va. Ce qu'un cadre d'une structure
d'événements et un élément (« onClick », « onKey »…) en enregistrent ; ce que l'analyse en refuse et en signale ; le C++
généré ; et le programme qui tourne : ce qu'il dit attendre (« hears »), et le geste qu'on lui annonce, qui exécute un cadre
ou appelle un VI de rappel avec sa source, l'endroit du clic, la touche.

Aucune fenêtre ne s'ouvre ici : l'essai annonce les gestes lui-même, comme une page. Les pages qui les prennent s'essaient
dans tests/test_ui_gestes.py, la fenêtre de bureau dans tests/test_vue_bureau.py, la file et la table au plus près dans
tests/test_evenements_transport.py et tests/test_rappels_transport.py.

    python3 -m pytest tests/test_gestes.py
"""
import json
import os
import re
import shutil

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli, node, wire
from test_evenements import STOP, cadre, change, fin, sorties_de, structure, tourne
from test_face_avant import genere, lance as lance_seul, projet
from test_globales_ihm import globales
from test_ihm import OUI, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_rappels import ARRET, CHOISIES, EN_COMMANDE, FENETRE, GLOBALES, MENUS, PAGES, dessin, execute, messages, quitter
from test_variables import const, rd, var, wr
from test_vue_web import lit, verifie, vue

EXEMPLE = os.path.join(ROOT, "examples", "DemoGestes")
VUE = "La vue web « principale »"
# Chaque geste : son mot dans un cadre et entre le programme et sa fenêtre, la clé de son VI de rappel, comme on le dit. Quatre
# ne se font que dans un tableur, que dans un arbre (format 53) : tests/test_gestes_cases.py ; le dernier, que d'une fenêtre de
# plus de l'IHM (format 56) : tests/test_fenetres_ihm.py.
GESTES = [("click", "onClick", "clic"), ("double", "onDouble", "double clic"), ("key", "onKey", "touche"), ("focus", "onFocus", "focus reçu"), ("blur", "onBlur", "focus perdu"),
          ("cell", "onCell", "case changée"), ("pick", "onPick", "case choisie"), ("open", "onOpen", "branche ouverte"), ("fold", "onFold", "branche refermée"), ("shut", "onClose", "fenêtre fermée")]
PRIS = {"ok": True}
FERMEE = {"event": "closed"}
BOUTON = {k: v for k, v in ARRET.items() if k != "on"}       # le bouton « Quitter » d'une vue, sans VI de rappel


def geste(sorte, **cible):
    """L'événement d'un geste, dans un cadre : sa sorte, et sa cible — « var », « element » ou « decor » ; sans elle, la
    fenêtre."""
    return {"event": sorte, **cible}


def note(k, *bornes):
    """Les nœuds et les fils du cadre k, qui écrit des bornes de la structure dans les sorties du même nom, et compte ses
    passages dans « compte »."""
    noeuds = [wr(f"w{k}{borne}", borne, 220, 20 + 40 * j) for j, borne in enumerate(bornes)]
    fils = [wire(100 * k + 100 + j, ("E", borne), (f"w{k}{borne}", "in")) for j, borne in enumerate(bornes)]
    return (noeuds + [rd(f"r{k}", "compte", 40, 240), node(f"i{k}", "num.inc", 140, 240), wr(f"c{k}", "compte", 240, 244)],
            fils + [wire(100 * k + 190, (f"r{k}", "out"), (f"i{k}", "x")), wire(100 * k + 191, (f"i{k}", "out"), (f"c{k}", "in"))])


# Ce que les cadres lisent d'un geste, une sortie par borne ; et combien il en est venu.
LUES = [var("source", "source", "string", "out", "rien"), var("what", "quoi", "string", "out", ""), var("x", "x", "i32", "out", -1), var("y", "y", "i32", "out", -1),
        var("key", "touche", "string", "out", ""), var("compte", "compte", "i32", "out", 0)]
COMMANDES = [var("niveau", "niveau", "i32", "in", 7), var("nom", "nom", "string", "in", "banc"), STOP]
# La face-avant du banc : ses commandes, un texte (« Titre ») et un panneau (« Reglages »).
FACE = [{"var": "niveau", "x": 40, "y": 40}, {"var": "nom", "x": 40, "y": 100}, {"var": "stop", "x": 40, "y": 160},
        {"id": "d1", "kind": "text", "name": "Titre", "x": 300, "y": 20, "text": "Banc"},
        {"id": "d2", "kind": "panel", "name": "Reglages", "x": 300, "y": 60, "w": 240, "h": 160}]


def ecoute(elements=None, cadres=None, variables=()):
    """Le VI d'essai : dans une boucle, une structure d'événements. Un clic sur « niveau », un clic ou un double clic sur le
    texte ; une touche dans « nom », ou dans la fenêtre ; le clavier qui vient au panneau ou le quitte ; « stop » réglé ou
    la fenêtre fermée, qui finit la boucle."""
    if cadres is None:
        cadres = [cadre([geste("click", var="niveau"), geste("click", decor="d1"), geste("double", decor="d1")], *note(0, "source", "what", "x", "y")),
                  cadre([geste("key", var="nom"), geste("key")], *note(1, "source", "what", "key")),
                  cadre([geste("focus", decor="d2"), geste("blur", decor="d2")], *note(2, "source", "what"))]
    L = tourne([structure([*cadres, cadre([change("stop"), FERMEE], *fin(0))])], [])
    return [L], [], [*COMMANDES, *variables, *LUES], FACE if elements is None else elements


def annonce(e, cible, sorte, **quoi):
    """Annonce un geste au programme, comme sa page : rend sa réponse."""
    demande, jeton = (e.demande, e.token) if hasattr(e, "token") else (e.demande, e.jeton)
    code, res = demande("POST", f"/set?t={jeton}", {"id": cible, "event": sorte, **quoi})
    assert code == 200, (code, res)
    return res


# --- ce qui s'en enregistre --------------------------------------------------------------------------------------------------

def test_les_listes_des_gestes_sont_d_accord():
    """Les dix gestes sont écrits en quatre endroits, dans le même ordre et sous les mêmes mots : le cœur (ihmGestures), la
    bibliothèque d'exécution (panel_events.h, fl_events.h), la table des éléments (« events »), l'éditeur (GESTURES). De même
    la seule forme d'élément où l'un se fait, un tableur, un arbre ou une fenêtre."""
    source = lit(ROOT, "src", "model.cpp")
    coeur = re.findall(r'^        \{"(\w+)", "(on\w+)", "([^"]+)", "(kEvent\w+)", (true|false), "(\w*)"\},$', source, re.M)
    assert [t[:3] for t in coeur] == GESTES, coeur
    assert [t[4] for t in coeur] == ["true"] * 3 + ["false"] * 7      # la fenêtre a un clic, une touche ; ni le clavier, ni une case, ni une branche
    assert [t[5] for t in coeur] == [""] * 5 + ["table"] * 2 + ["tree"] * 2 + ["popup"]
    runtime = lit(ROOT, "resources", "panel_events.h")
    sortes = {nom: int(rang) for nom, rang in re.findall(r"^constexpr int (kEvent\w+) = (-?\d+);", runtime, re.M)}
    assert [sortes[t[3]] for t in coeur] == [3, 4, 5, 6, 7, 8, 9, 10, 11, 12], sortes
    assert re.findall(r'case (kEvent\w+): return "(\w+)";', runtime) == [(t[3], t[0]) for t in coeur]
    dits = dict(re.findall(r'case fl::panel::(kEvent\w+): return "([^"]+)";', lit(ROOT, "resources", "fl_events.h")))
    assert [dits[t[3]] for t in coeur] == [t[2] for t in coeur], dits
    evenements = json.loads(lit(ROOT, "resources", "ihm.elements.json"))["events"]
    assert list(evenements) == ["on"] + [t[1] for t in GESTES]
    assert [(e["event"], cle, e["said"]) for cle, e in evenements.items() if cle != "on"] == GESTES
    assert all(e["name"] and e["hint"].endswith(".") for e in evenements.values())
    assert [evenements[t[1]].get("of", []) for t in coeur] == [[t[5]] if t[5] else [] for t in coeur]
    editeur = re.findall(r"^  \['(\w+)', '(on\w+)', '([^']+)', (true|false), '(\w*)', '", lit(ROOT, "web", "js", "structures.js"), re.M)
    assert editeur == [(t[0], t[1], t[2], t[4], t[5]) for t in coeur], editeur


def test_format_51_et_modele(tmp_path):
    """Un cadre d'une structure d'événements traite un geste sur l'élément qui montre une variable (« var »), sur un élément
    de la vue web (« element »), sur un décor de la face-avant (« decor »), ou dans la fenêtre. Un élément de la face-avant,
    décor compris, nomme un VI de rappel par geste (« onClick »…). Le VI qui a l'un ou l'autre passe au format 51, et lui
    seul : une version antérieure écarterait l'événement. Ce que le cœur ne connaît pas est écarté à la lecture : une
    seconde cible, le clavier qui viendrait à la fenêtre entière, un événement dit deux fois, un nom qu'un VI ne porte pas.
    Un format à venir ne se lit pas."""
    vrac = [{"event": "click", "var": "stop", "x": 3}, {"event": "click", "var": "stop"}, {"event": "click", "element": "Texte1", "decor": "d1"}, {"event": "click", "decor": "d1"},
            {"event": "click"}, {"event": "click", "last": True}, {"event": "clic"}, {"event": "focus"}, {"event": "blur", "var": 3}, {"event": "key", "element": ""},
            {"event": "double", "var": "", "decor": "d1"}, {"event": "focus", "var": "stop"}]
    d = projet(tmp_path, {"Main": ([tourne([structure([cadre(vrac, *fin(0))])], [])], [], [STOP], FACE[2:]),
                          "Rappel": ([], [], [STOP], [{"var": "stop", "x": 40, "y": 40, "onKey": " Noter ", "on": "Noter", "onFocus": "a/b", "onBlur": 3},
                                                      {"id": "d1", "kind": "text", "name": "Titre", "x": 40, "y": 100, "text": "Banc", "on": "Noter", "onClick": "Noter"}]),
                          "Valeur": ([], [], [STOP], [{"var": "stop", "x": 40, "y": 40, "on": "Noter"}]), "Sans": ([], [], [STOP], [{"var": "stop", "x": 40, "y": 40}]), "Noter": ([], [], [])})
    lus = {}
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Rappel", "Valeur", "Sans"):
            code, lus[vi] = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, lus[vi]
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": lus[vi]})[0] == 200
    assert lus["Main"]["diagram"]["nodes"][0]["frames"][0]["nodes"][0]["frames"][0]["values"] == [
        {"event": "click", "var": "stop"}, {"event": "click", "element": "Texte1"}, {"event": "click", "decor": "d1"}, {"event": "click"}, {"event": "key"}, {"event": "double", "decor": "d1"},
        {"event": "focus", "var": "stop"}]
    assert [{k: v for k, v in e.items() if k.startswith("on")} for e in lus["Rappel"]["panel"]["items"]] == [{"onKey": "Noter", "on": "Noter"}, {"onClick": "Noter"}]
    texte = {vi: lit(d, vi + ".vi.json") for vi in lus}
    assert {vi: json.loads(t)["format"] for vi, t in texte.items() if vi != "Sans"} == {"Main": 51, "Rappel": 51, "Valeur": 50} and json.loads(texte["Sans"])["format"] < 46
    assert ('"values": [{"event": "click", "var": "stop"}, {"event": "click", "element": "Texte1"}, {"event": "click", "decor": "d1"}, {"event": "click"}, {"event": "key"}, '
            '{"event": "double", "decor": "d1"}, {"event": "focus", "var": "stop"}],\n') in texte["Main"], texte["Main"]
    assert '    {"var": "stop", "x": 40, "y": 40, "onKey": "Noter", "on": "Noter"},\n' in texte["Rappel"], texte["Rappel"]
    assert '    {"id": "d1", "kind": "text", "name": "Titre", "x": 40, "y": 100, "text": "Banc", "onClick": "Noter"}\n' in texte["Rappel"], texte["Rappel"]
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 58, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 57 : un cadre web sans variable sur la face-avant
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out


TITRE = {"id": "Titre", "kind": "label", "x": 20, "y": 140, "text": "Banc"}


def test_format_9_des_vues(tmp_path):
    """Un élément d'une vue dessinée nomme de même un VI de rappel par geste, un décor ou un indicateur aussi : la vue s'écrit
    alors au format 9 ; au format 7 quand seul le changement d'une commande en a un — au 8, celui du tableur et de l'arbre,
    si elle en a un. Un nom qu'un VI ne peut pas porter est écarté, et l'outil le dit. Un format à venir ne se lit pas."""
    d = vue(projet(tmp_path, {"Main": ([], [], [STOP]), "Noter": ([], [], [])}), dessin([{**ARRET, "on": "Noter"}, {**TITRE, "onClick": " Noter ", "onKey": "a:b", "on": "Noter"}]), {})
    chemin = ("ihm", "principale", "vue.ihm.json")
    ignore = "ihm/principale/vue.ihm.json : le VI de rappel de l'élément « Titre » (« %s ») est ignoré : %s"
    assert verifie(d)[2][:2] == [ignore % ("on", "ce décor ne règle aucune commande."), ignore % ("onKey", "ce n'est pas le nom d'un VI.")], verifie(d)
    with Server(workspace=str(tmp_path)) as srv:
        lue = srv.get("/api/view?project=P")[1]
        assert srv.post("/api/view/save", {"project": "P", "model": lue["model"], "digest": lue["digest"]})[0] == 200
        texte = lit(d, *chemin)
        assert json.loads(texte)["format"] == 9 and '"text": "Banc", "onClick": "Noter"}' in texte and texte.count("Noter") == 2, texte
        sans = json.loads(json.dumps(lue["model"]))
        for e in sans["items"]:
            e.pop("onClick", None)
        assert srv.post("/api/view/save", {"project": "P", "model": sans, "digest": ""})[0] == 200
        assert json.loads(lit(d, *chemin))["format"] == 7
        arbre = {"id": "Plan", "kind": "tree", "x": 20, "y": 80, "w": 200, "h": 120, "var": "nom"}
        for encore, format_ in (({}, 8), ({"onClick": "Noter"}, 9)):
            assert srv.post("/api/view/save", {"project": "P", "model": {**sans, "items": [*sans["items"], {**arbre, **encore}]}, "digest": ""})[0] == 200
            assert json.loads(lit(d, *chemin))["format"] == format_
        assert srv.post("/api/view/save", {"project": "P", "model": {**sans, "format": 16}, "digest": ""}) == (400, {"error": "Le modèle de la vue ne se lit pas."})
    vue(d, {**dessin([ARRET]), "format": 16}, {})
    assert verifie(d)[:2] == (1, ["ihm/principale/vue.ihm.json : format plus récent que cette version de l'outil."])


# --- ce que l'analyse refuse et signale ---------------------------------------------------------------------------------------

def bilan(d):
    """Ce que dit la vérification : son code, ses erreurs et ses avertissements, avec le VI et le nœud qu'ils nomment."""
    code, out = cli("check", d)
    return code, [x for x in out.splitlines() if x.startswith(("erreur", "avertissement"))]


def test_ce_qu_un_cadre_peut_attendre(tmp_path):
    """Le geste qu'un cadre attend vise un élément qui existe : une variable du VI ou du projet, un décor de la face-avant de
    ce VI, un élément de la vue web du projet. Un même geste n'est traité que par un cadre ; deux gestes, ou deux éléments,
    en ont chacun un. Une sortie du VI, une constante du projet se cliquent comme le reste : rien n'y est réglé."""
    E = "erreur [Main / E] : Un cadre de la structure d'événements attend "
    cure = " : retirez cet événement du cadre."
    cas = [([geste("click", var="perdue")], E + "« clic » d'une variable qui n'existe plus" + cure),
           ([geste("blur", decor="d9")], E + "« focus perdu » d'un décor qui n'est pas, ou n'est plus, sur la face-avant de ce VI" + cure)]
    for k, (evenements, dit) in enumerate(cas):
        d = projet(tmp_path, {"Main": ecoute(cadres=[cadre(evenements)])}, nom=f"Cas{k}")
        assert bilan(d) == (1, [dit]), bilan(d)
    # Un élément que la vue web n'a pas. Sans vue web dessinée, l'analyse ne peut que prévenir (plus bas).
    d = vue(projet(tmp_path, {"Main": ecoute(elements=[], cadres=[cadre([geste("key", element="Texte9")])])}, nom="Vue"), dessin([BOUTON, TITRE]), {})
    assert bilan(d) == (1, [E + "« touche » de « Texte9 », un élément que la vue web « principale » n'a pas, ou n'a plus : retirez cet événement du cadre, ou redonnez cet ID à "
                                "l'élément, dans l'éditeur de la vue."]), bilan(d)
    deux = [cadre([geste("click", decor="d1"), geste("click"), geste("double", decor="d1")]), cadre([geste("click", decor="d1"), geste("click"), geste("click", var="nom")])]
    d = projet(tmp_path, {"Main": ecoute(cadres=deux)}, nom="Deux")
    traite = "erreur [Main / E] : L'événement %s est traité par deux cadres de la structure d'événements : un seul peut le recevoir."
    assert bilan(d) == (1, [traite % "« clic » de « Titre »", traite % "« clic » de la fenêtre"]), bilan(d)
    d = projet(tmp_path, {"Main": ecoute(elements=[*FACE, {"var": "compte", "x": 40, "y": 220}, {"global": "g4", "x": 40, "y": 280}],
                                         cadres=[cadre([geste("click", var="compte"), geste("double", var="g4")])])}, nom="Bon")
    globales(d, [{"id": "g4", "name": "limite", "type": "f64", "default": 10, "const": True}])
    assert bilan(d) == (0, []), bilan(d)


def test_ce_qu_un_cadre_lit_d_un_geste(tmp_path):
    """« événement » se lit dans un cadre qui attend au moins un geste, « x » et « y » s'il attend un clic, « touche » s'il
    attend une touche. Un clic, une touche ne changent aucune valeur : « valeur » et « valeur d'avant » ne s'y lisent pas, la variable
    elle-même se lit. La source et l'instant se lisent partout."""
    E = "erreur [Main / E] : "
    ou = " ne se lit pas dans le cadre 1 de la structure d'événements : ce cadre "

    def lire(evenements, *bornes):
        d = projet(tmp_path, {"Main": ecoute(cadres=[cadre(evenements, *note(0, *bornes))])}, nom="Lire")
        return bilan(d)

    assert lire([change("niveau")], "what") == (1, [E + "« événement »" + ou + "n'attend aucun geste."])
    assert lire([geste("key", var="nom")], "x", "y") == (1, 2 * [E + "L'endroit du clic" + ou + "n'en attend aucun."])
    assert lire([geste("click", var="nom")], "key") == (1, [E + "La touche" + ou + "n'en attend aucune."])
    code, dites = lire([geste("click", var="niveau")], "source", "what", "x", "y")
    assert (code, dites) == (0, []), dites
    assert lire([geste("click", var="niveau"), geste("key"), change("nom")], "source", "what", "x", "y", "key") == (0, [])
    d = projet(tmp_path, {"Main": ecoute(cadres=[cadre([geste("click", var="niveau")], [wr("w", "x", 220, 20)], [wire(100, ("E", "value"), ("w", "in"))])])}, nom="Valeur")
    assert bilan(d) == (1, [E + "La valeur de l'événement" + ou + "ne traite aucun « valeur changée »."]), bilan(d)


def test_ce_qui_ne_viendra_jamais(tmp_path):
    """Sans empêcher de construire, l'analyse dit le geste qui n'arrivera pas : l'élément n'est montré par aucune IHM — ni la
    face-avant de ce VI, ni la vue web si c'est le VI principal, ni aucune IHM pour une variable globale — ; ou bien il ne
    prend jamais le clavier : un texte, un voyant. Un graphe, une liste, un tableur, un arbre, un panneau le prennent."""
    A = "avertissement [%s / E] : Un cadre de la structure d'événements attend « %s » de « %s », qui ne viendra jamais : "
    clavier = "cet élément ne prend pas le clavier. Attendez "
    plus = [var("trace", "trace", "f64[]", "out"), var("interne", "interne", "i32", "local", 0), var("lignes", "lignes", "f64[]", "out"), var("branche", "branche", "string", "out")]
    montres = [{"var": "trace", "x": 40, "y": 240, "style": "graph"}, {"var": "lignes", "x": 40, "y": 480, "style": "table"}, {"var": "branche", "x": 400, "y": 480, "style": "tree"}]
    cadres = [cadre([geste("click", var="interne"), geste("click", var="g1"), geste("click", element="Texte1"), geste("key", decor="d1"), geste("focus", decor="d1"), geste("focus", decor="d2"),
                     geste("key", var="trace"), geste("blur", var="niveau"), geste("key", var="lignes"), geste("focus", var="branche")])]
    d = globales(projet(tmp_path, {"Main": ecoute(elements=[*FACE, *montres], cadres=cadres, variables=plus)}), GLOBALES)
    assert bilan(d) == (0, [
        A % ("Main", "clic", "interne") + "la face-avant de ce VI ne montre pas cette variable.",
        A % ("Main", "clic", "consigne") + "aucune IHM ne montre cette variable globale : ni une face-avant, ni la vue web du projet.",
        A % ("Main", "clic", "Texte1") + "c'est un élément d'une vue web dessinée, et le projet n'en a pas.",
        A % ("Main", "touche", "Titre") + clavier + "la touche de la fenêtre, ou celle d'une commande.",
        A % ("Main", "focus reçu", "Titre") + clavier + "le clavier d'une commande.",
    ]), bilan(d)
    # Avec une vue web, celle du VI principal : elle seule montre « jauge », qui est à ce VI, et la variable globale g4 ; la
    # face-avant d'un autre VI montre la consigne.
    texte = {"id": "Texte1", "kind": "label", "x": 20, "y": 200, "text": "Un"}
    vus = [{"id": "niveaux", "kind": "field", "var": "jauge", "x": 200, "y": 20}, {"id": "passages", "kind": "field", "var": "g4", "x": 200, "y": 60}]
    d = projet(tmp_path, {"Main": ecoute(elements=[], cadres=[cadre([geste("click", var="jauge"), geste("click", var="g1"), geste("click", var="g4"), geste("click", element="Texte1"),
                                                                     geste("click", var="interne")])], variables=[plus[1], var("jauge", "jauge", "i32", "local", 0)]),
                          "Autre": ([], [], [STOP], [{"global": "g1", "x": 40, "y": 40}, {"var": "stop", "x": 40, "y": 100}])}, nom="AvecVue")
    vue(globales(d, GLOBALES), dessin([BOUTON, texte, *vus]), {})
    code, dites = bilan(d)
    assert code == 0 and [x for x in dites if "/ E]" in x] == [
        A % ("Main", "clic", "interne") + "ni la face-avant de ce VI ni la vue web « principale » ne montrent cette variable."], dites


# --- le C++ généré ----------------------------------------------------------------------------------------------------------

def test_le_code_genere(tmp_path):
    """La file de la structure dit chaque geste attendu : le cadre, la sorte, la cible telle que la fenêtre la nomme — la
    variable, « # » et le décor, ou rien pour la fenêtre —, l'ID que l'événement rend. Le cadre lit de l'événement ce qui est
    arrivé, l'endroit, la touche. Dans le programme sans fenêtre, il ne reste rien à attendre, et le code le dit. Il se
    compile sans avertissement."""
    d = projet(tmp_path, {"Main": ecoute(cadres=None)})
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    face = genere(d, "face_Main.cpp")
    assert ("flrt::EventPort evenements_E({\n"
            '    {0, flrt::kEventClick, "niveau", false, "niveau"},   // « niveau » : clic\n'
            '    {0, flrt::kEventClick, "#d1", false, "Titre"},       // « Titre » : clic\n'
            '    {0, flrt::kEventDouble, "#d1", false, "Titre"},      // « Titre » : double clic\n'
            '    {1, flrt::kEventKey, "nom", false, "nom"},           // « nom » : touche\n'
            '    {1, flrt::kEventKey, "", false, ""},                 // la fenêtre : touche\n'
            '    {2, flrt::kEventFocus, "#d2", false, "Reglages"},    // « Reglages » : focus reçu\n'
            '    {2, flrt::kEventBlur, "#d2", false, "Reglages"},     // « Reglages » : focus perdu\n'
            '    {3, flrt::kEventValue, "stop", false},               // « stop » : valeur changée\n'
            '    {3, flrt::kEventClosed, "", false}                   // fenêtre fermée\n'
            "});\n") in face, face[:2600]
    assert "                case 0: {   // « niveau » : clic ; « Titre » : clic ; « Titre » : double clic\n" in face, face
    assert ("                    // Écriture de l'indicateur « source » [w0source]\n"
            "                    source = evenement_E.source();\n\n"
            "                    // Écriture de l'indicateur « quoi » [w0what]\n"
            "                    quoi = evenement_E.what();\n\n"
            "                    // Écriture de l'indicateur « x » [w0x]\n"
            "                    x = evenement_E.x();\n\n"
            "                    // Écriture de l'indicateur « y » [w0y]\n"
            "                    y = evenement_E.y();\n") in face, face
    assert "                    touche = evenement_E.key();\n" in face, face
    strict(d, only={"face_Main.cpp"})
    # Le même VI, dans un programme sans fenêtre : ni ses commandes, ni ses décors.
    seule = ecoute(cadres=[cadre([geste("click", decor="d1"), geste("key"), geste("click", var="niveau")], *note(0, "source"))])
    d = projet(tmp_path, {"Main": seule}, nom="Console")
    code, out = cli("gen", d)
    assert code == 0, out
    assert ("flrt::EventPort evenements_E({\n"
            '    {1, flrt::kEventClosed, "", false}   // fenêtre fermée\n'
            "});\n") in genere(d, "vi_Main.cpp"), genere(d, "vi_Main.cpp")[:1500]
    # Et quand il n'attend que cela.
    rien = [tourne([structure([cadre([geste("click", decor="d1")], *fin(0))])], [])], [], [STOP], FACE[2:]
    d = projet(tmp_path, {"Main": rien}, nom="Rien")
    code, out = cli("gen", d)
    assert code == 0 and "flrt::EventPort evenements_E({});   // rien de ce qu'elle attend n'est sur l'IHM de ce programme\n" in genere(d, "vi_Main.cpp"), out
    strict(d, only={"vi_Main.cpp"})


def test_un_sous_vi_qui_attend_un_geste(tmp_path, lance):
    """Une structure d'événements dans un sous-VI : la face-avant de ce sous-VI n'est pas l'IHM du programme, donc ni ses
    variables ni ses décors — même si la vue montre une variable du VI principal qui a le même identifiant — ; une variable
    globale que montre l'IHM, un élément de la vue web et la fenêtre, si. Exécuté seul, depuis sa face-avant, c'est
    l'inverse : ses variables et ses décors, pas l'élément de la vue."""
    dedans = [cadre([geste("click", var="niveau"), geste("click", decor="d1"), geste("double", element="Titre"), geste("click", var="g1"), geste("key")], *note(0, "source", "what")), cadre([FERMEE], *fin(0))]
    sous = ([tourne([structure(dedans)], [])], [], [*COMMANDES, *LUES], FACE)
    dehors = [node("s", "subvi", 40, 40, vi="Sous"), *(wr(f"w{k}", k, 300, 40 + 60 * j) for j, k in enumerate(("source", "what", "compte")))]
    principal = (dehors, [wire(k, ("s", b), (f"w{b}", "in")) for k, b in enumerate(("source", "what", "compte"), 1)], [COMMANDES[0], *(v for v in LUES if v["id"] in ("source", "what", "compte"))])
    vus = [TITRE, {"id": "consigne", "kind": "field", "var": "g1", "x": 20, "y": 20}, {"id": "jauge", "kind": "field", "var": "niveau", "x": 20, "y": 60}]
    d = vue(globales(projet(tmp_path, {"Main": principal, "Sous": sous}), GLOBALES), dessin(vus), {})
    assert messages(d)[:2] == (0, []), messages(d)
    construit(d)
    assert ("flrt::EventPort evenements_E({\n"
            '    {0, flrt::kEventDouble, "#Titre", false, "Titre"},   // « Titre » : double clic\n'
            '    {0, flrt::kEventClick, "g1", false, "consigne"},     // « consigne » : clic\n'
            '    {0, flrt::kEventKey, "", false, ""},                 // la fenêtre : touche\n'
            '    {1, flrt::kEventClosed, "", false}                   // fenêtre fermée\n'
            "});\n") in genere(d, "vi_Sous.cpp"), genere(d, "vi_Sous.cpp")[:2000]
    i = lance(programme(d), env=VITE)
    assert i.demande("GET", f"/state?since=0&t={i.jeton}")[1]["hears"] == {"#Titre": ["double"], "g1": ["click"], "": ["key"]}
    assert annonce(i, "g1", "click") == PRIS
    assert annonce(i, "#Titre", "double") == PRIS
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties) == {"source": "Titre", "quoi": "double clic", "compte": "2"}, i.sorties
    code, out = cli("gen", d, "--face", "Sous")
    assert code == 0 and ("flrt::EventPort evenements_E({\n"
                          '    {0, flrt::kEventClick, "niveau", false, "niveau"},   // « niveau » : clic\n'
                          '    {0, flrt::kEventClick, "#d1", false, "Titre"},       // « Titre » : clic\n'
                          '    {0, flrt::kEventKey, "", false, ""},                 // la fenêtre : touche\n'
                          '    {1, flrt::kEventClosed, "", false}                   // fenêtre fermée\n'
                          "});\n") in genere(d, "face_Sous.cpp"), out or genere(d, "face_Sous.cpp")[:2000]


def test_ce_qui_ne_change_pas(tmp_path):
    """Un programme dont rien n'attend un geste n'en dit rien : ni sa file, ni sa table, ni ce que sa fenêtre apprend."""
    d = projet(tmp_path, {"Main": ecoute(cadres=[cadre([change("niveau")], *note(0, "source"))])})
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0 and '    {0, flrt::kEventValue, "niveau", false},   // « niveau » : valeur changée\n' in genere(d, "face_Main.cpp"), out
    e = lance_seul(d, "Main")
    try:
        assert "hears" not in e.etat(since=0)
        assert annonce(e, "niveau", "click") == {"ok": False, "error": "rien n'attend ce geste"}
        assert e.regle("stop", True)["ok"] is True
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert (code, err) == (0, "") and sorties_de(out.splitlines())["compte"] == "0", out


# --- le programme qui tourne ------------------------------------------------------------------------------------------------

def test_les_gestes_arrivent_au_diagramme(tmp_path):
    """Un VI exécuté depuis sa face-avant dit ce qu'il attend de chaque élément, une fois, dans son premier état. Un geste
    annoncé exécute le cadre qui l'attend : il lit l'ID de l'élément — le nom de sa variable, celui du décor —, ce qui est
    arrivé, l'endroit du clic, la touche. Un geste dans la fenêtre n'a pas de source. Ce que rien n'attend est refusé, et dit."""
    d = projet(tmp_path, {"Main": ecoute()})
    assert bilan(d) == (0, []), bilan(d)
    e = lance_seul(d, "Main")
    try:
        assert e.etat(since=0)["hears"] == {"niveau": ["click"], "#d1": ["click", "double"], "nom": ["key"], "": ["key"], "#d2": ["focus", "blur"]}
        assert "hears" not in e.etat()                            # une fois suffit : la réponse ne change pas
        attendus = [
            (("niveau", "click", {"x": 12, "y": 5}), {"source": "niveau", "what": "clic", "x": 12, "y": 5}),
            (("#d1", "click", {"x": 3.0, "y": -2}), {"source": "Titre", "what": "clic", "x": 3, "y": -2}),
            (("#d1", "double", {"x": 4, "y": 6}), {"source": "Titre", "what": "double clic", "x": 4, "y": 6}),
            (("nom", "key", {"key": "Ctrl+S"}), {"source": "nom", "what": "touche", "key": "Ctrl+S"}),
            (("", "key", {"key": "Échap"}), {"source": "", "what": "touche", "key": "Échap"}),
            (("#d2", "focus", {}), {"source": "Reglages", "what": "focus reçu"}),
            (("#d2", "blur", {}), {"source": "Reglages", "what": "focus perdu"}),
        ]
        for k, ((cible, sorte, quoi), lu) in enumerate(attendus, 1):
            assert annonce(e, cible, sorte, **quoi) == PRIS, cible
            v = e.attend(lambda v, k=k: v.get("compte") == k)
            assert {b: v[b] for b in lu} == lu, (cible, sorte, v)
        refuses = [("nom", "click", {}, "rien n'attend ce geste"), ("d1", "click", {}, "rien n'attend ce geste"), ("", "click", {}, "rien n'attend ce geste"),
                   ("#d1", "clic", {}, "la demande annonce un geste inconnu"), ("#d1", "value", {}, "la demande annonce un geste inconnu"),
                   ("nom", "key", {"key": 3}, "la demande ne dit pas quelle touche")]
        for cible, sorte, quoi, dit in refuses:
            assert annonce(e, cible, sorte, **quoi) == {"ok": False, "error": dit}, (cible, sorte)
        assert e.regle("stop", True)["ok"] is True
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert (code, err) == (0, "") and sorties_de(out.splitlines())["compte"] == str(len(attendus)), out


def rappel():
    """Un VI de rappel qui prend tout ce que l'IHM sait dire d'un geste, et l'écrit dans une variable globale (« texte »), une
    ligne par appel : événement|source|valeur|avant|x|y|touche. Il compte ses appels dans « gestes »."""
    entrees = [("quoi", "Événement", "string", "?"), ("source", "source", "string", "?"), ("valeur", "valeur", "string", "?"), ("avant", "avant", "string", "?"),
               ("x", "x", "f64", 0.5), ("y", "Y", "i32", -1), ("touche", "touche", "string", "?")]
    noeuds, fils = [rd("t", "g5", 20, 20)], []
    precedent = ("t", "out")
    for k, (nom, _, typ, _) in enumerate(entrees):
        noeuds += [rd(f"r{k}", nom, 20, 80 + 60 * k), node(f"a{k}", "str.concat", 260 + 120 * k, 40), const(f"c{k}", "string", "\n" if k == 0 else "|", 200 + 120 * k, 120), node(f"b{k}", "str.concat", 320 + 120 * k, 80)]
        lu = (f"r{k}", "out")
        if typ != "string":
            noeuds.append(node(f"n{k}", "str.from_num", 140, 80 + 60 * k))
            fils.append(wire(40 + k, lu, (f"n{k}", "x")))
            lu = (f"n{k}", "out")
        fils += [wire(100 + 10 * k, precedent, (f"a{k}", "a")), wire(101 + 10 * k, (f"c{k}", "out"), (f"a{k}", "b")), wire(102 + 10 * k, (f"a{k}", "out"), (f"b{k}", "a")), wire(103 + 10 * k, lu, (f"b{k}", "b"))]
        precedent = (f"b{k}", "out")
    noeuds += [wr("w", "g5", 1200, 40), rd("rg", "g4", 20, 600), node("inc", "num.inc", 140, 600), wr("wg", "g4", 260, 604)]
    fils += [wire(1, precedent, ("w", "in")), wire(2, ("rg", "out"), ("inc", "x")), wire(3, ("inc", "out"), ("wg", "in"))]
    return noeuds, fils, [var(i, nom, typ, "in", d) for i, nom, typ, d in entrees]


NOTE = "Noter"
# Une vue dessinée dont chaque geste appelle « Noter », qui écrit ce qu'il en reçoit, une ligne par geste, dans une variable
# globale que la vue montre. « Muet » et « Fige » sont grisés. L'ID d'un élément n'y est pas le nom de ce qu'il montre. Une
# page la joue dans tests/test_ui_gestes.py, la fenêtre de bureau dans tests/test_vue_bureau.py.
DESSINE = [{"id": "Titre", "kind": "label", "text": "Banc", "x": 20, "y": 20, "w": 120, "h": 24, "onClick": NOTE, "onDouble": NOTE},
           {"id": "Muet", "kind": "label", "text": "Grisé", "dimmed": True, "x": 160, "y": 20, "w": 90, "h": 24, "onClick": NOTE},
           {"id": "Bascule", "kind": "button", "var": "marche", "action": "switch-press", "x": 20, "y": 60, "w": 100, "on": NOTE, "onClick": NOTE},
           {"id": "Fige", "kind": "button", "var": "fige", "dimmed": True, "x": 150, "y": 60, "w": 100, "on": NOTE, "onClick": NOTE},
           {"id": "Reglages", "kind": "panel", "text": "Réglages", "x": 20, "y": 130, "w": 280, "h": 200, "onClick": NOTE, "onKey": NOTE, "onFocus": NOTE, "onBlur": NOTE},
           {"id": "Saisie", "kind": "text", "var": "nom", "when": "input", "in": "Reglages", "x": 20, "y": 10, "onKey": NOTE},
           {"id": "Glissiere", "kind": "slider", "var": "niveau", "min": 0, "max": 10, "in": "Reglages", "x": 20, "y": 80, "w": 200, "onClick": NOTE},
           {"id": "Fin", "kind": "button", "var": "stop", "action": "latch-release", "text": "Quitter", "x": 20, "y": 350, "on": "Quitter"},
           {"id": "Journal", "kind": "text", "var": "g5", "x": 340, "y": 20, "w": 320, "h": 300}, {"id": "Compte", "kind": "field", "var": "g4", "x": 340, "y": 350},
           {"id": "Feuillets", "kind": "tabs", "x": 20, "y": 420, "w": 280, "h": 100, "pages": PAGES, "var": "onglet", "onClick": NOTE},
           {"id": "Barre", "kind": "menu", "x": 340, "y": 420, "w": 320, "h": 30, "menus": MENUS, "var": "choix", "onClick": NOTE}]
REGLEES = [var("marche", "marche", "bool", "in", False), var("fige", "fige", "bool", "in", False), var("nom", "nom", "string", "in", "banc"), var("niveau", "niveau", "i32", "in", 0)]


def principal(elements):
    """Le VI d'où part le programme : il exécute l'IHM ; ses commandes n'ont aucun accès sur son diagramme."""
    return execute(elements, [*REGLEES, *CHOISIES])


def banc_dessine(**fenetre):
    """Le modèle de cette vue."""
    return {**dessin(DESSINE, w=700, h=560, **fenetre), "vars": EN_COMMANDE}


def attentif(*encore, lit=False):
    """Le VI qui attend, par une structure d'événements, ce qui se fait dans la fenêtre : un clic et une touche, où que ce
    soit ; une touche dans « nom » ; et ce qu'on y ajoute. lit : il note aussi, dans « lu », le texte que le geste trouve
    dans « nom »."""
    noeuds, fils = note(0, "source", "what", "x", "y", "key")
    if lit:
        noeuds, fils = [*noeuds, rd("ln", "nom", 40, 300), wr("wl", "lu", 220, 304)], [*fils, wire(70, ("ln", "out"), ("wl", "in"))]
    cadres = [cadre([geste("click"), geste("key"), geste("key", var="nom"), *encore], noeuds, fils)]
    return ecoute([{"var": "nom", "x": 40, "y": 40}, {"var": "stop", "style": "button", "x": 40, "y": 120}, {"var": "key", "x": 300, "y": 40}], cadres,
                  [var("lu", "lu", "string", "out", "")] if lit else ())


# Trois éléments d'une fenêtre dont le contenu suit la taille : dans une vue, leur ID n'est pas le nom de ce qu'ils montrent.
AVERTIS = [{"id": "Saisie", "kind": "text", "var": "nom", "lines": 3, "when": "input", "x": 40, "y": 40, "w": 200, "h": 80},
           {"id": "Avis", "kind": "button", "var": "avertir", "action": "latch-release", "text": "Avertir", "x": 40, "y": 160, "w": 100},
           {"id": "Fin", "kind": "button", "var": "stop", "action": "latch-release", "text": "Quitter", "x": 200, "y": 160, "w": 100}]
AVERTIS_FACE = [{"style": e["kind"], **{k: v for k, v in e.items() if k not in ("id", "kind")}} for e in AVERTIS]


def avertit(elements=(), encore=(), variables=()):
    """Le VI de ces éléments. Un cadre attend un clic et une touche de toute la fenêtre ; un autre, ceux de « nom », et note
    aussi le texte que la frappe trouve ; « avertir » ouvre une boîte de dialogue, que son cadre attend. encore, variables :
    d'autres cadres, et ce qu'ils écrivent."""
    lues = [("source", "qui", "string", ""), ("x", "ex", "i32", -1), ("y", "ey", "i32", -1), ("key", "frappe", "string", "")]
    cadres = [cadre([geste("click"), geste("key")], *note(0, "source", "what", "x", "y", "key")),
              cadre([geste("click", var="nom"), geste("key", var="nom")], [*(wr("w" + nom, nom, 220, 20 + 40 * k) for k, (_, nom, _, _) in enumerate(lues)), rd("ln", "nom", 40, 200), wr("wl", "lu", 220, 204)],
                    [*(wire(60 + k, ("E", borne), ("w" + nom, "in")) for k, (borne, nom, _, _) in enumerate(lues)), wire(70, ("ln", "out"), ("wl", "in"))]),
              cadre([change("avertir")], [const("ct", "string", "Attention", 40, 40), node("dm", "dialog.message", 220, 40)], [wire(71, ("ct", "out"), ("dm", "text"))]), *encore]
    return ecoute(list(elements), cadres, [var("avertir", "avertir", "bool", "in", False), *(var(nom, nom, typ, "out", d) for _, nom, typ, d in lues), var("lu", "lu", "string", "out", ""), *variables])


def test_un_vi_de_rappel_par_geste(tmp_path):
    """Un élément, un décor aussi, nomme un VI de rappel par geste, le même s'il veut. Le VI reçoit ce que ce geste-là
    apprend — la source, ce qui est arrivé, l'endroit, la touche, la valeur que montre l'élément, la même avant et après — ;
    une entrée que ce geste ne remplit pas garde sa valeur initiale. Un VI sert donc à la fois un changement, un clic et une
    touche. Une variable dont le diagramme ne se sert pas donne sa valeur comme une autre. Ils sont appelés dans l'ordre des
    gestes, par « Exécuter l'IHM »."""
    elements = [{"var": "niveau", "x": 40, "y": 40, "on": "Noter", "onClick": "Noter", "onKey": "Noter"}, {"var": "stop", "x": 40, "y": 100, "onDouble": "Quitter"},
                {"id": "d1", "kind": "text", "name": "Titre", "x": 300, "y": 20, "text": "Banc", "onClick": "Noter"},
                {"id": "d2", "kind": "panel", "name": "Reglages", "x": 300, "y": 60, "w": 240, "h": 160, "onFocus": "Noter", "onBlur": "Noter"},
                {"global": "g5", "x": 300, "y": 300}, {"global": "g4", "x": 300, "y": 360, "onClick": "Noter"}, {"var": "repere", "x": 40, "y": 160, "onClick": "Noter"}]
    d = globales(projet(tmp_path, {"Main": execute(elements, [var("niveau", "niveau", "i32", "in", 7), var("repere", "repère", "i32", "local", 5)]), "Noter": rappel(), "Quitter": quitter()}), GLOBALES)
    assert messages(d) == (0, [], []), messages(d)
    e = lance_seul(d, "Main")
    try:
        texte = genere(d, "fl_rappels.cpp")
        assert ("// « niveau » : clic. VI de rappel : « Noter ».\n"
                "void rappel_2(const flrt::EventTaken& evenement)\n"
                "{\n"
                "    const int32_t valeur = flrt::event_value<int32_t>(evenement.shown());\n"
                '    vi_Noter(evenement.what(), evenement.source(), flrt::text_of(valeur), flrt::text_of(valeur), static_cast<double>(evenement.x()), evenement.y(), std::string("?"));\n'
                "}\n") in texte, texte
        assert ("// « Titre » : clic. VI de rappel : « Noter ».\n" in texte
                and '    vi_Noter(evenement.what(), evenement.source(), std::string("?"), std::string("?"), static_cast<double>(evenement.x()), evenement.y(), std::string("?"));\n' in texte), texte
        assert ("// La table des VI de rappel : une ligne par événement." in texte
                and '    {"niveau", rappel_2, flrt::kEventClick, "niveau"},' in texte and '    {"#d1", rappel_5, flrt::kEventClick, "Titre"},' in texte), texte
        strict(d, only={"fl_rappels.cpp"})
        assert e.etat(since=0)["hears"] == {"niveau": ["click", "key"], "stop": ["double"], "#d1": ["click"], "#d2": ["focus", "blur"], "g4": ["click"], "repere": ["click"]}
        assert e.regle("niveau", 9)["ok"] is True
        for cible, sorte, quoi in (("niveau", "click", {"x": 12, "y": 5}), ("niveau", "key", {"key": "Haut"}), ("#d1", "click", {"x": 1, "y": 2}), ("#d2", "focus", {}), ("#d2", "blur", {}),
                                   ("repere", "click", {"x": 3, "y": 4}), ("g4", "click", {"x": 7, "y": 8})):
            assert annonce(e, cible, sorte, **quoi) == PRIS, cible
        v = e.attend(lambda v: v.get("g4") == 8 and v["g5"].count("\n") == 8)
        lignes = v["g5"].strip().split("\n")
        assert lignes[:7] == ["changement|niveau|9|7|0.5|-1|?", "clic|niveau|9|9|12|5|?", "touche|niveau|9|9|0.5|-1|Haut", "clic|Titre|?|?|1|2|?", "focus reçu|Reglages|?|?|0.5|-1|?",
                              "focus perdu|Reglages|?|?|0.5|-1|?", "clic|repère|5|5|3|4|?"], lignes
        m = re.fullmatch(r"clic\|gestes\|(\d)\|(\d)\|7\|8\|\?", lignes[7])     # la globale valait ce qu'elle valait quand le clic est arrivé
        assert m and m[1] == m[2], lignes
        assert annonce(e, "stop", "double", x=1, y=1) == PRIS
        code, out, err = e.finit(commande=None)
    finally:
        e.tue()
    assert (code, err) == (0, "") and sorties_de(out.splitlines()) == {"code": "7", "fermée": "false"}, out


def test_ce_qu_un_vi_de_rappel_d_un_geste_ne_peut_pas_etre(tmp_path):
    """Les règles des VI de rappel valent pour chaque geste, et l'analyse nomme le champ : « Au clic », « À une touche ». Une
    entrée au nom convenu a un type qui s'y prête, pour les seuls événements qui la remplissent : un VI dont « x » est un
    texte convient à une touche, et pas à un double clic. Chaque raison d'écarter un VI se dit une fois. Le clavier d'un
    élément qui ne le prend pas se signale ; le clic d'un indicateur, non. Rien n'est dit d'un élément retiré de la
    face-avant."""
    seul = lambda *v: ([], [], list(v))                                                                       # noqa: E731
    vis = {"X": seul(var("x", "x", "string", "in", "")), "Touche": seul(var("t", "touche", "i32", "in", 0)), "Quoi": seul(var("e", "événement", "bool", "in", False)),
           "Valeur": seul(var("v", "valeur", "f64", "in", 0)), "Vide": seul(), "Scrute": ([node("t", "ihm.process", 40, 40)], [], []),
           "Deux": seul(var("x", "x", "string", "in", ""), var("t", "touche", "i32", "in", 0))}
    elements = [{"var": "stop", "x": 40, "y": 40, "onKey": "X"}, {"var": "gain", "hidden": True, "onClick": "Absent"}, {"var": "code", "x": 40, "y": 100, "onClick": "Absent", "onDouble": "Vide", "on": "Vide"},
                {"id": "d1", "kind": "text", "name": "Titre", "x": 300, "y": 20, "text": "Banc", "onClick": "Valeur", "onKey": "Touche", "onDouble": "Quoi", "onFocus": "Vide"},
                {"id": "d2", "kind": "panel", "name": "Reglages", "x": 300, "y": 60, "w": 240, "h": 160, "onKey": "Touche", "onFocus": "Scrute", "onBlur": "Vide"},
                {"id": "d3", "kind": "panel", "name": "Sortie", "x": 300, "y": 240, "w": 240, "h": 160, "onClick": "Deux", "onDouble": "Deux", "onKey": "Deux"},
                {"var": "fermee", "x": 40, "y": 160, "onClick": "Valeur", "onDouble": "X"}]
    d = projet(tmp_path, {"Main": execute(elements, [var("gain", "gain", "f64", "in", 0)]), **vis})
    dit = lambda quoi, vi, champ: f"{quoi} nomme le VI de rappel « {vi} » (« {champ} »)"                      # noqa: E731
    code, erreurs, avertissements = messages(d)
    assert code == 1 and erreurs == [
        dit("« code »", "Absent", "Au clic") + ", qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche, ou retirez-le.",
        dit("Le décor « Titre »", "Quoi", "Au double clic") + " : son entrée « événement » (booléen) reçoit ce qui est arrivé, en un mot : il lui faut le type texte.",
        dit("Le décor « Reglages »", "Touche", "À une touche") + " : son entrée « touche » (entier (I32)) reçoit la touche frappée : il lui faut le type texte.",
        dit("Le décor « Sortie »", "Deux", "Au clic") + " : son entrée « x » (chaîne) reçoit l'endroit du clic, en pixels : il lui faut un type de nombre.",
        dit("Le décor « Sortie »", "Deux", "À une touche") + " : son entrée « touche » (entier (I32)) reçoit la touche frappée : il lui faut le type texte.",
        dit("« fermée »", "Valeur", "Au clic") + ", dont l'entrée « valeur » (flottant (DBL)) ne reçoit pas sa valeur (booléen) : donnez à cette entrée ce type, un type où il se convertit, "
                                                 "ou le type texte, qui reçoit toute valeur écrite comme par « Afficher ».",
        dit("« fermée »", "X", "Au double clic") + " : son entrée « x » (chaîne) reçoit l'endroit du clic, en pixels : il lui faut un type de nombre.",
    ], erreurs
    assert avertissements == [
        "« code » nomme le VI de rappel « Vide », qui ne sera jamais appelé : c'est un indicateur, que l'utilisateur ne règle pas.",
        dit("Le décor « Titre »", "Touche", "À une touche") + ", qui ne sera jamais appelé : cet élément ne prend pas le clavier.",
        dit("Le décor « Titre »", "Vide", "Au focus reçu") + ", qui ne sera jamais appelé : cet élément ne prend pas le clavier.",
        dit("Le décor « Reglages »", "Scrute", "Au focus reçu") + ", qui traite les événements (bloc « Traiter les événements ») : dans un VI de rappel, ce bloc ne traite rien — les "
                                                                  "événements attendent que le VI ait fini.",
    ], avertissements


def test_dans_une_vue_web(tmp_path, lance):
    """Le programme d'une vue dessinée : ses éléments s'y nomment par leur ID, qu'ils montrent une variable ou non. Un cadre
    attend le geste de l'élément (« element ») ou de tous ceux qui montrent une variable (« var ») ; un VI de rappel n'est
    que pour l'élément qui le nomme. La fenêtre annonce les cibles d'un même geste une à une, avec la variable montrée."""
    total = {"id": "total", "kind": "field", "var": "compte", "x": 200, "y": 20, "onClick": "Noter"}
    elements = [BOUTON, {**TITRE, "onClick": "Noter"}, total, {"id": "texte", "kind": "text", "var": "g5", "x": 200, "y": 60}, {"id": "gestes", "kind": "field", "var": "g4", "x": 200, "y": 100}]
    principal = ecoute(elements=[], cadres=[cadre([geste("click", element="Titre"), geste("click", var="compte"), geste("double", element="total")], *note(0, "source", "what"))])
    # La boucle attend au plus vingt millisecondes un geste pour elle, puis laisse les VI de rappel servir les leurs.
    tour = principal[0][0]["frames"][0]
    tour["nodes"] += [node("tr", "ihm.process", 40, 320), const("d", "i32", 20, 10, 40)]
    tour["wires"] += [wire(9, ("d", "out"), ("E", "timeout"))]
    d = vue(globales(projet(tmp_path, {"Main": principal, "Noter": rappel()}), GLOBALES), dessin(elements), {})
    assert messages(d) == (0, [], []), messages(d)
    construit(d)
    texte = genere(d, "fl_rappels.cpp")
    assert '    {"#Titre", rappel_1, flrt::kEventClick, "Titre"},' in texte and '    {"#total", rappel_2, flrt::kEventClick, "total"} ' in texte, texte
    i = lance(programme(d), env=VITE)
    attendu = i.demande("GET", f"/state?since=0&t={i.jeton}")[1]["hears"]
    assert {cible: sorted(sortes) for cible, sortes in attendu.items()} == {"#Titre": ["click"], "compte": ["click"], "#total": ["click", "double"]}, attendu
    assert annonce(i, "#Titre", "click", x=2, y=3) == PRIS
    i.attend(lambda p: p.valeurs.get("compte") == 1 and p.valeurs.get("g4") == 1)
    # Un clic sur « total » : pour lui, puis pour la variable qu'il montre.
    assert annonce(i, "#total", "click", shown="compte", x=4, y=5) == PRIS and annonce(i, "compte", "click", shown="compte", x=4, y=5) == PRIS
    i.attend(lambda p: p.valeurs.get("compte") == 2 and p.valeurs.get("g4") == 2 and p.valeurs["g5"].count("\n") == 2)
    assert i.valeurs["g5"].strip().split("\n") == ["clic|Titre|?|?|2|3|?", "clic|total|1|1|4|5|?"], i.valeurs["g5"]
    assert annonce(i, "#total", "click", shown=3) == {"ok": False, "error": "la demande ne dit pas quelle variable montre l'élément"}
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    sorties = sorties_de(i.sorties)
    assert (sorties["source"], sorties["quoi"], sorties["compte"]) == ("compte", "clic", "2"), i.sorties


# --- renommer, et ce que l'éditeur en apprend --------------------------------------------------------------------------------

def test_ce_qui_suit_un_renommage(tmp_path):
    """Renommer un VI de rappel : chaque clé qui le nomme le suit, sur une face-avant et dans la vue, sans rien changer
    d'autre. Une variable globale dont un cadre attend un geste sert : elle ne se retire pas du projet."""
    elements = [{"var": "stop", "x": 40, "y": 40, "on": "Noter", "onClick": "Noter", "onKey": "Vide"}, {"id": "d1", "kind": "text", "name": "Titre", "x": 40, "y": 100, "text": "Noter", "onDouble": "Noter"},
                {"global": "g1", "x": 300, "y": 40}]
    vis = {"Main": ecoute(elements=elements, cadres=[cadre([geste("click", var="g1")])]), "Noter": ([], [], []), "Vide": ([], [], [])}
    d = vue(globales(projet(tmp_path, vis), GLOBALES), dessin([{**ARRET, "on": "Vide", "onClick": "Noter"}, {**TITRE, "onBlur": "Noter"}]), {})
    fichiers = ("Main.vi.json", "ihm/principale/vue.ihm.json")
    with Server(workspace=str(tmp_path)) as srv:
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": srv.get("/api/vi?project=P&vi=Main")[1]})[0] == 200
        lue = srv.get("/api/view?project=P")[1]
        assert srv.post("/api/view/save", {"project": "P", "model": lue["model"], "digest": lue["digest"]})[0] == 200
        avant = {f: lit(d, *f.split("/")) for f in fichiers}
        assert srv.post("/api/vi/rename", {"project": "P", "vi": "Noter", "newName": "Journal"})[0] == 200
        for f, texte in avant.items():
            assert lit(d, *f.split("/")) == re.sub(r'("on\w*": )"Noter"', r'\1"Journal"', texte) != texte, f
        assert lit(d, "Main.vi.json").count('"Journal"') == 3 and lit(d, "Main.vi.json").count('"Noter"') == 1     # le texte affiché n'est pas un nom de VI
        code, res = srv.post("/api/project/globals", {"project": "P", "globals": GLOBALES[1:]})
        assert (code, res["error"]) == (400, "La variable globale « consigne » est encore utilisée par le VI « Main »."), res


def test_ce_que_l_editeur_en_apprend(tmp_path):
    """L'état du workspace compte parmi les VI de rappel d'une face-avant et de la vue ceux d'un geste, avec sa clé. L'analyse
    dit quels VI visent chaque élément de la vue et chaque variable globale, par un cadre comme par un nœud « Propriétés » :
    l'éditeur y fait suivre un ID qu'on change."""
    elements = [{"var": "stop", "x": 40, "y": 40, "onClick": "Noter", "onKey": "Absent"}, {"id": "d1", "kind": "text", "name": "Titre", "x": 40, "y": 100, "text": "Banc", "onDouble": "Vide"}]
    vis = {"Main": ecoute(elements=elements, cadres=[cadre([geste("click", element="Titre"), geste("click", var="g1")])]), "Noter": ([], [], []), "Vide": ([], [], []),
           "Autre": ([tourne([structure([cadre([geste("double", element="Titre"), FERMEE], *fin(0))])], [])], [], [])}
    vue(globales(projet(tmp_path, vis), GLOBALES), dessin([{**ARRET, "on": "Vide", "onKey": "Noter"}, {**TITRE, "onClick": "Vide"}]), {})
    with Server(workspace=str(tmp_path)) as srv:
        etat = next(p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "P")
        assert etat["callbacks"] == {"Main": ["Absent", "Noter", "Vide"]}, etat["callbacks"]
        assert etat["viewCallbacks"] == [{"element": "arret", "var": "stop", "on": "Vide"}, {"element": "arret", "var": "stop", "on": "Noter", "key": "onKey"},
                                         {"element": "Titre", "var": "", "on": "Vide", "key": "onClick"}], etat["viewCallbacks"]
        analyse = srv.post("/api/check", {"project": "P", "overrides": {}})[1]
    assert {e["id"]: e.get("aimed", []) for e in analyse["ihm"]["elements"]} == {"arret": [], "Titre": ["Autre", "Main"]}, analyse["ihm"]
    assert analyse["globals"]["g1"]["aimed"] == ["Main"], analyse["globals"]


# --- la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_dans_la_fenetre_du_programme(tmp_path, lance):
    """Un programme dont l'IHM est la face-avant du VI principal : ses gestes arrivent au diagramme de même, dans la fenêtre,
    et la fermer finit la boucle."""
    d = avec_ihm(projet(tmp_path, {"Main": ecoute()}), {**FENETRE, "stop": "stop"})
    construit(d)
    i = lance(programme(d), env=VITE)
    assert i.demande("GET", f"/state?since=0&t={i.jeton}")[1]["hears"]["#d1"] == ["click", "double"]
    assert annonce(i, "#d1", "click", x=9, y=8) == PRIS
    i.attend(lambda p: p.valeurs.get("compte") == 1)
    assert [i.valeurs[k] for k in ("source", "what", "x", "y")] == ["Titre", "clic", 9, 8], i.valeurs
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties)["compte"] == "1", i.sorties


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoGestes, un robot sur un plan, dont la face-avant est l'IHM du programme. Aucune commande ne le règle : un clic sur
    le plan lui donne sa cible, un double clic le ramène au centre, après les deux clics qui le font, une flèche frappée où
    que ce soit déplace sa cible de vingt pixels, une autre touche non. À chaque délai écoulé, un nœud « Propriétés » l'en
    approche d'un pas. « Quitter », ou la fenêtre fermée, finit la boucle. Sans IHM, le même projet est un programme de
    console, qui finit aussitôt."""
    d = str(tmp_path / "DemoGestes")
    shutil.copytree(EXEMPLE, d)
    assert messages(d) == (0, [], [])
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    boucle = next(n for n in vi["diagram"]["nodes"] if n["type"] == "while")
    evt = next(n for n in boucle["frames"][0]["nodes"] if n["type"] == "event")
    assert vi["format"] == 51 and [f["values"] for f in evt["frames"]] == [
        [geste("click", decor="d1")], [geste("double", decor="d1")], [geste("key")], [change("v1"), FERMEE], [{"event": "timeout"}]]
    construit(d)
    i = lance(programme(d), env=VITE)
    ou = lambda p: (p.valeurs.get("#d2.x"), p.valeurs.get("#d2.y"))                                          # noqa: E731 — le coin du robot, à douze pixels de son centre
    i.attend(lambda p: ou(p) == (148, 113))
    assert i.dernier["done"] is False and i.demande("GET", f"/state?since=0&t={i.jeton}")[1]["hears"] == {"": ["key"], "#d1": ["click", "double"]}
    # Un clic : il s'y rend, pas à pas.
    assert annonce(i, "#d1", "click", x=60, y=200) == PRIS
    i.attend(lambda p: 48 < p.valeurs["#d2.x"] < 148)
    i.attend(lambda p: ou(p) == (48, 188))
    assert (i.valeurs["v2"], i.valeurs["v3"], i.valeurs["v4"]) == (60, 200, "clic"), i.valeurs
    # Un double clic : deux clics, puis lui.
    for sorte in ("click", "click", "double"):
        assert annonce(i, "#d1", sorte, x=250, y=40) == PRIS
    i.attend(lambda p: ou(p) == (148, 113))
    assert (i.valeurs["v2"], i.valeurs["v3"], i.valeurs["v4"]) == (160, 125, "double clic"), i.valeurs
    for touche, cible in (("Gauche", (140, 125)), ("Haut", (140, 105)), ("A", (140, 105)), ("Droite", (160, 105)), ("Bas", (160, 125))):
        assert annonce(i, "", "key", key=touche) == PRIS
        i.attend(lambda p: p.valeurs["v5"] == touche and (p.valeurs["v2"], p.valeurs["v3"]) == cible)
    assert i.valeurs["v4"] == "touche", i.valeurs
    assert i.demande("POST", f"/set?t={i.jeton}", {"id": "v1", "value": True, "latch": True})[1]["ok"] is True      # « Quitter », un bouton armé
    i.attend(lambda p: p.fini)
    assert i.code == 0 and i.au_revoir() == (200, OUI) and i.sortie() == 0
    # La fenêtre fermée ; puis sans IHM : un programme de console, sans fenêtre à attendre.
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: ou(p) == (148, 113))
    assert i.au_revoir() == (200, OUI) and i.sortie() == 0
    code, out = cli("run", d, "--sans-ihm")
    assert code == 0 and sorties_de(out.splitlines()[-4:]) == {"cible x": "160", "cible y": "125", "dernier geste": "", "touche": ""}, out
