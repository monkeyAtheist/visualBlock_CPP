"""Les familles de design des éléments d'une IHM (après la 0.62) — Encre, Moderne, Relief, Pupitre, Néon —, dans le cœur et dans le
programme : la table qui les offre, et les trois endroits qui en ont la liste ; ce qui s'en enregistre, sans qu'aucun format monte ; les
entrées et les sorties d'une face-avant où l'on n'a rien posé, quand le projet en fait son IHM ; le diagramme qui change la famille d'un
élément pendant que le programme tourne.

Leur dessin, et ce que l'éditeur en fait : tests/test_ui_familles.py ; dans une fenêtre de bureau : tests/test_vue_bureau_familles.py.

    python3 -m pytest tests/test_familles.py
"""
import json
import os
import re
import subprocess

from harness import ROOT, Server
from test_arrays import strict
from test_core import cli
from test_evenements import STOP
from test_face_avant import genere, projet
from test_fenetres_ihm import choisit_bureau
from test_gestes import bilan
from test_ihm import avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_proprietes import banc, seul
from test_variables import var
from test_vue_web import lit, verifie, vue, vue_json

with open(os.path.join(ROOT, "resources", "ihm.elements.json"), encoding="utf-8") as f:
    TABLE = json.load(f)
FAMILLES = ["ink", "soft", "relief", "desk", "neon"]
SANS_FAMILLE = ["label", "frame", "line", "shape", "image", "html"]       # un texte, ce qu'on dessine soi-même


def module(nom, corps, *valeurs):
    """Ce que rend du JavaScript de l'éditeur, joué par Node : « corps » lit ses valeurs dans « a »."""
    script = f"import * as m from './web/js/{nom}.js'; const a = JSON.parse(process.argv[1]); process.stdout.write(JSON.stringify({corps}));"
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(valeurs)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


# --- la liste, partout la même ------------------------------------------------------------------------------------------------

def test_la_table_les_offre():
    """« Design » est un choix entre cinq familles, « Encre » d'office : un élément d'avant garde son dessin. Toutes les formes l'ont, et ce
    qui a des boutons, une barre, un titre ; pas un texte, ni ce qu'on dessine soi-même. Il vient avant les lettres et les couleurs, qui
    s'y ajoutent."""
    cle = TABLE["keys"]["design"]
    assert (cle["name"], cle["type"], cle["default"]) == ("Design", "choice", "ink")
    assert cle["values"] == [["ink", "Encre"], ["soft", "Moderne"], ["relief", "Relief"], ["desk", "Pupitre"], ["neon", "Néon"]]
    sans = [k for k, f in {**TABLE["forms"], **TABLE["decors"]}.items() if "design" not in f["keys"]]
    assert sans == SANS_FAMILLE and "design" not in TABLE["common"]
    apres = {"font", "bold", "italic", "ink", "fill", "border", "borderWidth", "radius"}
    for nom, forme in {**TABLE["forms"], **TABLE["decors"]}.items():
        cles = forme["keys"]
        if "design" in cles:
            assert not apres & set(cles[:cles.index("design")]), (nom, cles)


def test_la_page_et_la_fenetre_ont_la_meme_liste():
    """La page (web/js/scale.js), sa feuille de style et la fenêtre de bureau nomment les familles de la table, et prennent pour « Encre »
    un nom qu'elles ne connaissent pas. Un élément neuf naît en « Moderne » : l'éditeur et l'outil le disent du même nom."""
    connues, neuve, lues, classes = module("scale", "[m.DESIGNS, m.NEW_DESIGN, a[0].map((design) => m.designOf({ design })), m.DESIGNS.map(m.designClasses)]",
                                           [*FAMILLES, "", "bois", None, "Soft"])
    assert connues == FAMILLES and neuve == "soft"
    assert lues == [*FAMILLES, "ink", "ink", "ink", "ink"] and module("scale", "[m.designOf(undefined), m.designOf({})]") == ["ink", "ink"]
    assert classes == [[], *(["fk", "fk-" + f] for f in FAMILLES[1:])]
    with open(os.path.join(ROOT, "web", "style.css"), encoding="utf-8") as f:
        posees = set(re.findall(r"\.fk-([a-z]+)\b", f.read()))
    assert posees == set(FAMILLES[1:])
    with open(os.path.join(ROOT, "resources", "desktop_transport.cpp"), encoding="utf-8") as f:
        source = f.read()
    assert re.search(r"enum class Design \{ (.+?) \};", source).group(1).split(", ") == FAMILLES
    assert re.findall(r'\{"(\w+)", Design::(\w+)\}', source) == [(f, f) for f in FAMILLES[1:]]
    with open(os.path.join(ROOT, "src", "workspace.cpp"), encoding="utf-8") as f:
        assert re.findall(r'set\("design", "(\w+)"\)', f.read()) == [neuve]


# --- ce qui s'en enregistre -----------------------------------------------------------------------------------------------------

def test_aucun_format_ne_monte(tmp_path):
    """Une famille est un réglage de plus, qu'un outil plus ancien garde sans le dessiner : une vue, un VI gardent leur format. Elle arrive
    telle quelle à la page du programme, et à sa fenêtre de bureau, qui la dessine : il n'y a rien à redire."""
    elements = [{"id": "vitesse", "kind": "slider", "var": "v", "role": "control", "x": 20, "y": 20, "design": "desk"},
                {"id": "aller", "kind": "goto", "to": "deux", "x": 20, "y": 80, "design": "neon"}, {"id": "barre", "kind": "nav", "x": 20, "y": 120, "design": "ink"}]
    ecrans = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]
    depart = {"format": 3, "window": {"w": 500, "h": 360, "stop": "stop"}, "screens": ecrans, "items": []}
    d = vue(projet(tmp_path, {"Main": ([], [], [STOP, var("v", "v", "i32", "in", 0)])}, nom="P"), depart, {})
    with Server(workspace=str(tmp_path)) as srv:
        def ecrit(liste, **autres):
            code, res = srv.post("/api/view/save", {"project": "P", "model": {"window": {"w": 500, "h": 360}, "items": liste, **autres}, "digest": ""})
            assert code == 200, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
        assert ecrit([{k: v for k, v in elements[0].items() if k != "design"}])["format"] == ecrit(elements[:1])["format"] == 2
        assert ecrit(elements, screens=ecrans) == {"format": 3, "window": {"w": 500, "h": 360}, "screens": ecrans, "items": elements}
    for genre in ("web", "desktop"):
        if genre == "desktop":
            choisit_bureau(d)
        assert verifie(d) == (0, [], []) and cli("gen", d)[0] == 0, verifie(d)
        assert [(e["id"], e.get("design")) for e in vue_json(d)["items"]] == [("vitesse", "desk"), ("aller", "neon"), ("barre", "ink")], genre
    face = [{"var": "v", "x": 20, "y": 20, "design": "relief"}, {"id": "d1", "kind": "panel", "name": "Boite", "x": 0, "y": 100, "w": 200, "h": 100, "design": "soft"}]
    with Server(workspace=str(tmp_path)) as srv:
        srv.post("/api/project/create", {"name": "Q"})
        for liste, voulu in ((face[:1], 42), (face, 48)):
            vi = {"name": "Main", "variables": [var("v", "v", "i32", "in", 0)], "nodes": [], "wires": [], "panel": {"items": liste}}
            code, res = srv.post("/api/vi/save", {"project": "Q", "vi": "Main", "data": vi})
            assert code == 200, res
            enregistre = json.loads(lit(os.path.join(str(tmp_path), "Q"), "Main.vi.json"))
            assert (enregistre["format"], enregistre["panel"]["items"]) == (voulu, liste)


# --- la face-avant d'un projet ------------------------------------------------------------------------------------------------------

def test_une_face_avant_neuve_devient_l_ihm(tmp_path):
    """Sur une face-avant où l'on n'a rien posé ni réglé, l'éditeur montre les entrées et les sorties en « Moderne » sans rien écrire. Que le
    projet en fasse son IHM lui écrit une zone : les entrées et les sorties gardent alors la famille qu'elles montraient, et le programme les
    dessine comme l'éditeur ; une variable locale, qu'on n'y voit pas, n'y gagne rien. Une face-avant qui a déjà un élément ou un réglage
    n'est pas redessinée, ni une seconde fois celle qui ne sert plus d'IHM et y revient."""
    variables = [STOP, var("consigne", "consigne", "f64", "in", 0), var("vu", "vu", "f64", "out"), var("coin", "coin", "i32", "local", 0)]
    neuves = [{"var": v, "design": "soft"} for v in ("stop", "consigne", "vu")]
    posee = [{"var": "vu", "x": 40, "y": 40, "style": "gauge"}]
    d = projet(tmp_path, {"Main": ([], [], variables)}, nom="Neuve")
    faite = projet(tmp_path, {"Main": ([], [], variables, posee)}, nom="Faite")
    reglee = avec_ihm(projet(tmp_path, {"Main": ([], [], variables)}, nom="Reglee"), {"on": False, "zone": {"x": 0, "y": 0, "w": 320, "h": 200}})
    ihm = {"on": True, "zone": {"x": 0, "y": 0, "w": 640, "h": 480}}
    with Server(workspace=str(tmp_path)) as srv:
        def choisit(nom, genre):
            code, res = srv.post("/api/project/ihm", {"project": nom, "kind": genre})
            assert code == 200, res
            face = json.loads(lit(os.path.join(str(tmp_path), nom), "Main.vi.json"))["panel"]
            return face.get("items", []), face["ihm"]
        assert choisit("Neuve", "panel") == (neuves, ihm)
        assert choisit("Neuve", "none") == (neuves, {**ihm, "on": False})
        assert choisit("Neuve", "panel") == (neuves, ihm)
        assert choisit("Faite", "panel") == (posee, ihm)
        assert choisit("Reglee", "panel") == ([], {"on": True, "zone": {"x": 0, "y": 0, "w": 320, "h": 200}})
    for projet_, voulu in ((d, neuves), (faite, posee), (reglee, [])):
        assert cli("gen", projet_)[0] == 0 and panel_de(genere(projet_, "main.cpp")).get("items", []) == voulu, projet_


# --- le diagramme ------------------------------------------------------------------------------------------------------------------------

def test_le_diagramme_change_de_famille(tmp_path, lance):  # noqa: F811
    """« Design » se lit et s'écrit par un nœud « Propriétés », comme les autres choix : le nom d'une famille, « ink » tant que rien n'en est dit.
    Écrit pendant que le programme tourne, il part à la fenêtre avec l'état. Une forme dessinée n'en a pas : la ligne se signale. Il en va de
    même sur une face-avant."""
    jauge = {"id": "jauge", "kind": "gauge", "var": "lu_place", "x": 300, "y": 20}
    noeuds, fils, variables, _ = banc({"element": "jauge"}, lues=("design", "x", "w"), ecrites=("design", "w"))
    fenetre = {"w": 500, "h": 360, "stop": "stop"}
    vues = {"Vue": (vue(projet(tmp_path, {"Main": (noeuds, fils, variables)}, nom="Vue"), {"format": 4, "window": fenetre, "items": [{**jauge, "design": "desk"}]}, {}),
                    "#jauge", "desk")}
    noeuds, fils, variables, _ = banc({"decor": "d1"}, lues=("design", "x", "w"), ecrites=("design", "w"))
    face = [{"id": "d1", "kind": "panel", "name": "Boite", "x": 300, "y": 0, "w": 160, "h": 100},
            *({"var": v["id"], "x": 0, "y": 40 * k} for k, v in enumerate(variables))]
    zone = {"on": True, "zone": {"x": 0, "y": 0, "w": 500, "h": 1000}, "stop": "stop"}
    vues["Face"] = (avec_ihm(projet(tmp_path, {"Main": (noeuds, fils, variables, face)}, nom="Face"), zone), "#d1", "ink")
    for nom, (d, cible, depart) in vues.items():
        assert bilan(d)[0] == 0, bilan(d)
        construit(d)
        strict(d, only=("face_Main.cpp",))
        assert f'"{cible}.design"' in genere(d, "face_Main.cpp")
        i = lance(programme(d), env=VITE)
        i.attend(lambda x: x.valeurs.get("tours", 0) >= 3)
        assert i.valeurs["lu_unite"] == depart and not [k for k in i.valeurs if "." in k], (nom, i.valeurs)
        for cle, valeur in (("texte", "neon"), ("chiffres", 120), ("ecrire", True)):
            assert i.regle(cle, valeur)[1]["ok"] is True, (nom, cle)
        i.attend(lambda x: (x.valeurs.get(cible + ".design"), x.valeurs.get("lu_unite")) == ("neon", "neon"))
        assert i.regle("stop", True)[1]["ok"] is True
        i.attend(lambda x: x.fini)
    noeuds, fils, variables = seul(["=design"], {"element": "rond"})
    rond = {"format": 14, "window": fenetre, "items": [{"id": "rond", "kind": "shape", "x": 0, "y": 0}]}
    d = vue(projet(tmp_path, {"Main": (noeuds, fils, [STOP, *variables])}, nom="Rond"), rond, {})
    code, dits = bilan(d)
    assert code == 0 and len(dits) == 1 and "« Design » n'est pas un réglage de l'élément « rond » (une forme) : cette ligne ne change rien" in dits[0], dits
