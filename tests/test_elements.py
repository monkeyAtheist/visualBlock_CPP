"""La table des éléments d'une IHM (resources/ihm.elements.json) et les formes à échelle, dans le cœur : la table se
tient — chaque forme, chaque décor, chaque réglage y est décrit — ; l'éditeur offre et dessine ce qu'elle dit (les formes
de chaque type, leur nom, leur taille d'office, leurs couleurs) ; le cœur la lit, la donne à l'éditeur, et dit quand elle
ne se lit pas ; une vue qui se sert d'une forme arrivée au format 4 de vue.ihm.json est écrite à ce format, les autres
gardent le leur ; les réglages d'une échelle (bornes, graduations, zones de couleur, repère) vont tels quels jusqu'à la
page du programme ; une face-avant garde ces formes sans que le format des VI monte ; l'état et l'apparence d'un
élément — grisé, invisible, ses lettres, son fond, sa bordure — sont dans la table, l'éditeur pose ce qu'elle dit, et le
cœur les garde sans qu'aucun format monte ; les conteneurs, la barre de menus, le tableur et l'arbre, l'afficheur 7 segments,
l'horloge, l'afficheur d'image, l'explorateur de fichiers et la fenêtre de plus, chacun au format où il arrive ; l'exemple DemoTableauDeBord.

Ce que l'échelle et l'apparence calculent (web/js/scale.js), les chiffres à segments et l'heure (web/js/shapes.js) sont
essayés sous Node par tests/editeur.test.mjs ; les éléments à l'écran, dans la fenêtre d'un programme et dans l'éditeur,
par tests/test_ui_elements.py et tests/test_ui_apparence.py.

    python3 -m pytest tests/test_elements.py
"""
import json
import os
import re
import shutil
import subprocess

import pytest

from harness import BINARY, ROOT, Server
from test_core import cli
from test_face_avant import genere, projet
from test_ihm import OUI, avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_variables import var
from test_vue_dessinee import TRACES
from test_vue_web import lit, ressource, verifie, vue, vue_json

TABLE = json.loads(ressource("resources/ihm.elements.json").decode("utf-8"))
EXEMPLE = os.path.join(ROOT, "examples", "DemoTableauDeBord")
# Les formes qui tracent : elles conviennent à ce qui se trace (« plots »), et non à une classe de types. De même le tableur :
# à ce qui se range en lignes et en colonnes (« tables »).
TRACES_FORMES = ["chart", "graph", "xy"]
A_PART = [*TRACES_FORMES, "table"]
# Les types de ces essais, et leur classe dans « fits » : celle d'une commande, celle d'un indicateur.
CLASSES = {"bool": ("bool", "bool"), "u8": ("number", "number"), "i32": ("number", "number"), "i64": ("number", "number"), "f32": ("number", "number"),
           "f64": ("number", "number"), "Couleur": ("enum", "enum"), "Point": ("cluster", "cluster"), "Signal": ("cluster", "cluster"), "string": ("string", "string"),
           "image": ("image", "image"), "f64[]": ("other", "list"), "string[]": ("other", "list"), "Point[]": ("other", "list"), "c64": ("other", "other"), "mat": ("other", "other"),
           "i32[][]": ("other", "other"), "dict<string,f64>": ("other", "other")}
ROLES = ("control", "indicator")
EN_LIGNES = ["f64[]", "string[]", "Point[]", "mat", "i32[][]", "dict<string,f64>"]          # ceux qu'un tableur montre


def premiere_classe(forme):
    """La première classe de « fits » où une forme convient, et son rôle : celle dont « size » dit la taille."""
    for classe, ligne in TABLE["fits"].items():
        for role in ROLES:
            if forme in [f for f, _ in ligne.get(role, [])]:
                return classe, role
    return None


# --- la table ---------------------------------------------------------------------------------------------------------------

def test_la_table_se_tient():
    """Chaque forme et chaque décor dit son nom, son nom avec l'article (celui des messages de l'outil), le format de
    vue.ihm.json où il arrive, et ses réglages ; chaque réglage nommé est décrit, et chaque réglage décrit sert. Un réglage
    dit son type ; un choix, ses valeurs ; une valeur d'office est une valeur qui convient ; celui qu'un diagramme lit sans
    pouvoir l'écrire, parce qu'il est fixé quand la fenêtre se dessine, le dit (« live » : false). Une forme arrivée au format 4,
    ou après lui, nomme une forme plus ancienne qui convient aux mêmes variables (« fallback ») : c'est elle qu'une fenêtre
    qui ne sait pas la dessiner montre à sa place. Chaque forme convient à quelque chose. « events » : ce que fait
    l'utilisateur d'un élément, et la clé qui nomme alors son VI de rappel ; un geste dit aussi sa sorte (« event »), celle
    des événements d'une structure, son nom court (« said »), et la forme où il se fait s'il ne se fait que là (« of ») ; ce
    n'est pas un réglage, et aucune clé ne porte le nom d'un réglage. Un décor peut ne pas prendre toutes les clés communes : il
    dit celles qu'il n'a pas (« without »). « methods » : ce qu'un diagramme fait faire à un élément, ou à la fenêtre ; à qui chacune s'adresse (« of »), et ses
    entrées, chacune avec ce qu'elle vaut sans fil (la liste en entier : tests/test_methodes.py). « code » : ce qu'en prend un projet
    textuel (test_ce_que_la_table_dit_au_code)."""
    assert TABLE["format"] == 1 and set(TABLE) == {"format", "about", "colors", "keys", "common", "events", "methods", "forms", "decors", "fits", "code"}
    gestes = dict(TABLE["events"])
    assert list(gestes) == ["on", "onClick", "onDouble", "onKey", "onFocus", "onBlur", "onCell", "onPick", "onOpen", "onFold", "onClose"]
    assert gestes.pop("on") == {"name": "Au changement", "hint": "Le VI du projet appelé à chaque fois que l'utilisateur règle cette commande, ou choisit ici un onglet, un article, "
                                                                 "pendant que le diagramme exécute l'IHM (« Exécuter l'IHM », « Traiter les événements ») : son VI de rappel."}
    assert [(g["name"], g["event"], g["said"]) for g in gestes.values()] == [
        ("Au clic", "click", "clic"), ("Au double clic", "double", "double clic"), ("À une touche", "key", "touche"),
        ("Au focus reçu", "focus", "focus reçu"), ("Au focus perdu", "blur", "focus perdu"), ("À une case changée", "cell", "case changée"), ("À une case choisie", "pick", "case choisie"),
        ("À une branche ouverte", "open", "branche ouverte"), ("À une branche refermée", "fold", "branche refermée"), ("À la fermeture", "shut", "fenêtre fermée")]
    assert {cle: g["of"] for cle, g in gestes.items() if "of" in g} == {"onCell": ["table"], "onPick": ["table"], "onOpen": ["tree"], "onFold": ["tree"], "onClose": ["popup"]}
    assert all(set(g) - {"of"} == {"name", "event", "said", "hint"} and g["hint"].startswith("Le VI du projet appelé ") and g["hint"].endswith(".") for g in gestes.values())
    assert not set(TABLE["events"]) & (set(TABLE["keys"]) | set(TABLE["common"]) | {"id", "kind", "var", "global", "role", "style"})
    assert TABLE["colors"] == [["green", "Vert"], ["red", "Rouge"], ["amber", "Orange"], ["blue", "Bleu"]]
    cles, formes, decors = TABLE["keys"], TABLE["forms"], TABLE["decors"]
    for nom, methode in TABLE["methods"].items():
        assert set(methode) <= {"name", "of", "hint", "inputs"} and methode["name"] and methode["hint"].endswith("."), nom
        assert methode["of"] and set(methode["of"]) <= {"keyboard", "value", "window", *formes, *decors}, nom
        for entree in methode.get("inputs", {}).values():
            assert set(entree) == {"name", "type", "default", "hint"} and entree["type"] in ("bool", "number", "int", "string") and entree["hint"].endswith("."), nom
    assert not set(formes) & set(decors)
    servent = set(TABLE["common"])
    for nom, ligne in {**formes, **decors}.items():
        assert set(ligne) <= {"name", "a", "since", "focus", "fallback", "alone", "size", "upright", "keys", "defaults", "without"} and ligne.get("focus", True) is True, nom
        assert set(ligne.get("without", [])) <= set(TABLE["common"]) and ("without" not in ligne or nom in decors), nom
        assert ligne["name"] and ligne["a"].split(" ", 1)[0] in ("un", "une", "des") and ligne["since"] in (2, 3, 4, 5, 6, 8, 11, 12, 13, 14, 15), nom
        assert ligne.get("alone", True) is True and ("alone" not in ligne or nom in formes), nom        # « alone » : la forme vit sans variable
        assert len(ligne["keys"]) == len(set(ligne["keys"])) and set(ligne["keys"]) <= set(cles) and not set(ligne["keys"]) & set(TABLE["common"]), nom
        servent |= set(ligne["keys"])
        for taille in ("size", "upright"):
            assert taille not in ligne or (len(ligne[taille]) == 2 and all(isinstance(n, int) and n >= 0 for n in ligne[taille])), nom
        assert "upright" not in ligne or "dir" in ligne["keys"], nom
        for cle, valeur in ligne.get("defaults", {}).items():
            assert cle in ligne["keys"], (nom, cle)
            assert cles[cle]["type"] != "choice" or valeur in [v for v, _ in cles[cle]["values"]], (nom, cle)
            assert cles[cle]["type"] != "bool" or isinstance(valeur, bool), (nom, cle)
    assert servent == set(cles), sorted(set(cles) ^ servent)
    for nom, cle in cles.items():
        assert set(cle) <= {"name", "type", "min", "max", "above", "values", "of", "sets", "default", "live", "hint"} and cle["name"] and cle["hint"].endswith("."), nom
        assert cle.get("live", False) is False, nom        # « live » ne se dit que pour refuser : un réglage fixé quand la fenêtre se dessine
        assert cle["type"] in ("bool", "number", "int", "string", "text", "choice", "color", "list", "vars", "place"), nom
        assert ("values" in cle) == (cle["type"] == "choice") and ("of" in cle) == (cle["type"] == "list"), nom
        if cle["type"] == "choice":
            assert cle["default"] in [v for v, _ in cle["values"]] and all(texte for _, texte in cle["values"]), nom
    assert set(cles["zones"]["of"]) == {"from", "color"} and set(cles["pages"]["of"]) == {"id", "title"}
    # Les jeux de couleurs tout faits (« sets ») : ceux des zones, et d'elles seules. Le titre de chacun dit ses couleurs ; ses
    # zones partent du bas de l'échelle et montent, en parts de sa hauteur.
    assert [nom for nom, cle in cles.items() if "sets" in cle] == ["zones"]
    jeux, dites = cles["zones"]["sets"], dict(TABLE["colors"])
    assert [nom for nom, _, _ in jeux] == ["rise", "fall", "cold", "band"]
    for nom, titre, zones in jeux:
        parts = [part for part, _ in zones]
        assert titre.lower() == ", ".join(dites[couleur] for _, couleur in zones).lower(), nom
        assert parts[0] == 0 and parts[-1] < 1 and all(a < b for a, b in zip(parts, parts[1:])), nom
    assert set(cles["menus"]["of"]) == {"id", "title", "dimmed", "to", "items"} and set(cles["menus"]["of"]["items"]["of"]) == {"id", "title", "dimmed", "to", "sep"}
    # Ce qui convient à quoi : des formes de la table, sans redite ; et chaque forme convient à quelque chose.
    assert list(TABLE["fits"]) == ["bool", "number", "enum", "cluster", "string", "image", "list", "other"]
    conviennent = set(A_PART)
    for classe, ligne in TABLE["fits"].items():
        assert set(ligne) <= {"control", "indicator", "plots", "tables"} and isinstance(ligne["plots"], bool) and ligne.get("tables", True) is True, classe
        for role in ROLES:
            noms = [f for f, _ in ligne.get(role, [])]
            assert len(noms) == len(set(noms)) and set(noms) <= set(formes) - set(A_PART) and all(texte for _, texte in ligne.get(role, [])), (classe, role)
            conviennent |= set(noms)
    assert "control" not in TABLE["fits"]["list"]          # un tableau à une dimension qu'on règle est de la classe « other »
    assert conviennent == set(formes)
    # La forme de repli : pour les formes arrivées depuis le format 4, et elles seules ; plus ancienne, et bonne partout où la
    # forme l'est.
    for nom, ligne in formes.items():
        assert ("fallback" in ligne) == (ligne["since"] >= 4), nom
        if "fallback" in ligne:
            repli = ligne["fallback"]
            assert formes[repli]["since"] < 4, nom
            for classe, fit in TABLE["fits"].items():
                for role in ROLES:
                    noms = [f for f, _ in fit.get(role, [])] + (["table"] if fit.get("tables") and role in fit else [])
                    assert nom not in noms or repli in noms, (nom, repli, classe, role)
    # Les décors n'en ont pas : la fenêtre de bureau les dessine tous, sauf le bloc de HTML, que rien ne remplace.
    assert all("fallback" not in ligne for ligne in decors.values())


def test_ce_que_la_table_dit_au_code():
    """« code » : ce qu'un projet textuel, qui n'a pas de variables, prend de la table (src/codeui.h). Chaque forme y dit les types
    qu'elle porte, celui d'office en premier ; hors le groupe, qui ne montre qu'un cluster. Chaque geste, l'événement que reçoit
    une fonction. Les noms qui s'écrivent dans du code, en anglais : ceux des éléments neufs, et ceux des réglages quand la
    clé n'en est pas un. Et l'aide d'un réglage, quand l'autre parle de variables, de VI ou du diagramme : il n'y en a pas."""
    code = TABLE["code"]
    assert set(code) == {"values", "ids", "hints", "events", "names"}
    mots = re.compile(r"diagramme|variable|\bVIs?\b")
    parlent = {cle for cle, ligne in TABLE["keys"].items() if mots.search(ligne.get("hint", ""))}
    assert set(code["hints"]) == parlent | set(TABLE["events"])
    assert all(texte and not mots.search(texte) for texte in code["hints"].values())
    assert set(code["values"]) == set(TABLE["forms"]) - {"group"}
    connus = {"bool", "f64", "i32", "enum", "string", "string[]", "f64[]", "f64[][]", "string[][]", "c64[][]", "image"}
    for forme, types in code["values"].items():
        assert types and len(types) == len(set(types)) and set(types) - {""} <= connus, forme
        assert ("" in types) == (forme == "clock"), "seule l'horloge vit d'office sans valeur : elle montre l'heure du poste"
    api = lit(ROOT, "resources", "ui_api.h")
    assert set(code["events"]) == set(TABLE["events"])
    assert all(f"UI_EVENT_{nom} = " in api for nom in code["events"].values())
    elements = [*TABLE["forms"], *TABLE["decors"]]
    neufs = [code["ids"].get(x, x.capitalize()) for x in elements if x != "group"]
    assert set(code["ids"]) <= set(elements) and len(neufs) == len(set(neufs)) and all(re.fullmatch(r"[A-Z][A-Za-z]+", x) for x in neufs), neufs
    assert set(code["names"]) <= set(TABLE["keys"]) and len(set(code["names"].values())) == len(code["names"])
    assert all(re.fullmatch(r"[A-Z][A-Z_]+", x) and x != cle.upper() for cle, x in code["names"].items())


def de_l_editeur():
    """Ce que l'éditeur sait de ses éléments (web/js/elements.js, viewsheet.js, scale.js), demandé à Node."""
    script = """
import { stylesFor, defaultSize, hasScale, scaleShown, isKey, isTinted, isUpright, actionOf } from './web/js/elements.js';
import { FORMS, DECORS, sizeOf, viewItems } from './web/js/viewsheet.js';
import { COLORS } from './web/js/scale.js';
import { setNamedTypes } from './web/js/types.js';
const { types, list, forms, decors, sized } = JSON.parse(process.argv[1]);
setNamedTypes(() => types);
const fields = (name) => (types.find((t) => t.kind === 'cluster' && t.name === name) || {}).fields || [];
const out = { fits: {}, FORMS, DECORS, colors: Object.keys(COLORS), forms: {}, decors: {} };
for (const type of list) out.fits[type] = { control: stylesFor(type, true, fields), indicator: stylesFor(type, false, fields) };
for (const f of forms) {
  const [type, control] = sized[f];
  out.forms[f] = { size: defaultSize(type, control, f, {}), upright: defaultSize(type, control, f, { dir: 'v' }), isUpright: [isUpright(f, {}), isUpright(f, { dir: 'v' })],
                   hasScale: hasScale(f), scaleShown: scaleShown(f, {}), isKey: isKey(f), isTinted: isTinted(f), action: actionOf({}, f) };
}
for (const d of decors) out.decors[d] = sizeOf({ decor: d, item: {}, props: {} });
out.alone = forms.filter((kind) => viewItems([{ id: 'x', kind }], [], fields)[0].alone);
console.log(JSON.stringify(out));
"""
    exemple = {"bool": "bool", "number": "f64", "enum": "Couleur", "cluster": "Point", "string": "string", "image": "image", "list": "f64[]", "other": "c64"}
    taille = {}
    for forme in TABLE["forms"]:
        classe, role = premiere_classe(forme) or ("number", "indicator")
        taille[forme] = [exemple[classe], role == "control"]
    taille["table"] = ["f64[]", True]
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps({"types": TRACES, "list": list(CLASSES), "forms": list(TABLE["forms"]), "decors": list(TABLE["decors"]),
                                                                                  "sized": taille})], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_l_editeur_dessine_ce_que_dit_la_table():
    """Ce que l'éditeur écrit à la main dans son JavaScript — parce que la page d'un programme le dessine sans rien
    demander à personne — est ce que dit la table : pour chaque type et chaque rôle, les formes offertes, dans l'ordre et
    sous leur nom, la forme d'office en premier ; puis le tableur, pour ce qui se range en lignes et en colonnes, là où
    « tables » le permet ; ce qui se trace en plus, là où « plots » le permet ; le nom de chaque forme et de chaque décor
    dans la palette ; la taille d'office, couchée et debout ; les formes à échelle, celles qui sont graduées d'office,
    celles qui prennent une couleur, celles qui portent leur texte, celles qui vivent sans variable ; l'action mécanique
    d'office d'un bouton, d'un interrupteur ; les couleurs qui ont un nom."""
    if not shutil.which("node"):
        pytest.skip("node n'est pas installé")
    editeur = de_l_editeur()
    tracent = {classe: False for classe in TABLE["fits"]}
    for typ, classes in CLASSES.items():
        for role, classe in zip(ROLES, classes):
            offertes = editeur["fits"][typ][role]
            tableur = [["table", "Tableur"]] if typ in EN_LIGNES else []
            en_plus = [f for f, _ in offertes if f in TRACES_FORMES]
            assert offertes[:len(offertes) - len(en_plus)] == TABLE["fits"][classe][role] + tableur, (typ, role)
            assert not tableur or TABLE["fits"][classe].get("tables"), (typ, role)
            assert not en_plus or (role == "indicator" and TABLE["fits"][classe]["plots"]), (typ, role, en_plus)
            tracent[classe] = tracent[classe] or bool(en_plus)
    assert tracent == {classe: ligne["plots"] for classe, ligne in TABLE["fits"].items()}
    assert editeur["FORMS"] == {f: ligne["name"] for f, ligne in TABLE["forms"].items()}
    assert editeur["DECORS"] == {d: ligne["name"] for d, ligne in TABLE["decors"].items()}
    assert editeur["colors"] == [c for c, _ in TABLE["colors"]]
    assert editeur["alone"] == [f for f, ligne in TABLE["forms"].items() if ligne.get("alone")] == ["clock", "web"]
    cle = TABLE["keys"]
    for forme, ligne in TABLE["forms"].items():
        e = editeur["forms"][forme]
        assert [e["size"]["w"], e["size"]["h"]] == ligne["size"], forme
        assert e["isUpright"][1] == ("upright" in ligne or e["isUpright"][0]), forme
        if "upright" in ligne:
            assert [e["upright"]["w"], e["upright"]["h"]] == ligne["upright"] and e["isUpright"] == [False, True], forme
        else:
            assert e["upright"] == e["size"], forme
        assert e["hasScale"] == ("scale" in ligne["keys"]) == ("ticks" in ligne["keys"]) == ("zones" in ligne["keys"]) == ("mark" in ligne["keys"]), forme
        if e["hasScale"]:
            assert {"min", "max", "readout"} <= set(ligne["keys"]) and e["scaleShown"] == ligne.get("defaults", {}).get("scale", cle["scale"]["default"]), forme
        assert e["isKey"] == ("text" in ligne["keys"] and "label" not in ligne["keys"]), forme
        if "action" in ligne["keys"]:
            assert e["action"] == ligne.get("defaults", {}).get("action", cle["action"]["default"]), forme
        # Une couleur se règle sur ce qui la prend à la place de celle du type, sur ce qui s'allume, sur l'aiguille d'une horloge.
        assert ("color" in ligne["keys"]) == (e["isTinted"] or forme in ("led", "lit", "clock")), forme
    for decor, ligne in TABLE["decors"].items():
        assert [editeur["decors"][decor]["w"], editeur["decors"][decor]["h"]] == ligne.get("size", [0, 0]), decor


# --- le cœur ----------------------------------------------------------------------------------------------------------------

VARIABLES = [var("c", "consigne", "f64", "in", 5), var("m", "marche", "bool", "in", False), var("r", "régime", "f64", "out", 0), var("n", "niveau", "i32", "out", 0),
             var("a", "alarme", "bool", "out", False)]
ECHELLE = {"min": 0, "max": 55, "unit": "RPS", "digits": 1, "color": "#2a8f5f", "ticks": 4, "mark": 50, "zones": [{"from": 30, "color": "amber"}, {"from": 45, "color": "red"}]}
# Une vue qui se sert de chaque forme arrivée au format 4, et des réglages nouveaux d'une forme ancienne.
NOUVELLES = [
    {"id": "cadran", "kind": "gauge", "var": "r", "x": 20, "y": 20, **ECHELLE},
    {"id": "rotatif", "kind": "knob", "var": "c", "x": 240, "y": 20, "min": 0, "max": 55, "step": 0.5, "scale": False, "readout": False},
    {"id": "cuve", "kind": "tank", "var": "n", "x": 420, "y": 20, "zones": [{"from": 0, "color": "red"}, {"from": 20, "color": "blue"}]},
    {"id": "thermo", "kind": "thermo", "var": "r", "x": 560, "y": 20, "max": 120, "mark": 95},
    {"id": "grand", "kind": "big", "var": "r", "x": 20, "y": 240, "size": 60, "color": "blue", "unit": "m/s"},
    {"id": "bascule", "kind": "rocker", "var": "m", "x": 240, "y": 240},
    {"id": "levier", "kind": "toggle", "var": "m", "x": 420, "y": 240, "onText": "en marche", "offText": "à l'arrêt"},
    {"id": "lumineux", "kind": "lit", "var": "m", "x": 560, "y": 240, "text": "Marche", "color": "amber"},
]
ANCIENNES = [
    {"id": "barre", "kind": "bar", "var": "r", "x": 20, "y": 340, "dir": "v", "scale": True, **ECHELLE},
    {"id": "glissiere", "kind": "slider", "var": "c", "x": 140, "y": 340, "dir": "v"},
    {"id": "voyant", "kind": "led", "var": "a", "x": 240, "y": 340, "color": "#c00", "shape": "square"},
    {"id": "titre", "kind": "label", "x": 420, "y": 340, "text": "Moteur", "color": "red"},
]


def moteur(root, items, nom="Moteur", **modele):
    """Un projet dont le VI principal n'a que des variables, et dont l'IHM est une vue web dessinée de ces éléments."""
    return vue(projet(root, {"Main": ([], [], VARIABLES)}, nom=nom), {"format": 4, "window": {"w": 700, "h": 560}, "items": items, **modele}, {})


def test_le_coeur_lit_la_table(tmp_path):
    """L'outil donne la table à l'éditeur telle qu'elle est écrite (/api/elements). Il la lit lui-même pour reconnaître
    les éléments d'une vue : avec une table qui ne se lit pas — ici celle d'un dossier donné à « --dev » —, la vue le dit,
    au lieu d'écarter tous ses éléments ; une vue écrite à la main, qui n'a pas d'élément, n'en souffre pas."""
    with Server(workspace=str(tmp_path / "ws")) as srv:
        assert srv.get("/api/elements") == (200, TABLE)
    d = moteur(tmp_path, NOUVELLES)
    assert verifie(d) == (0, [], [])
    for texte, dit in (("{ \"format\": 1,", "ihm.elements.json : "), (json.dumps({"format": 1, "forms": {}}), "ihm.elements.json : « forms », « decors » et « fits » sont attendus.")):
        faux = tmp_path / ("faux" + str(len(texte)))
        os.makedirs(faux / "resources")
        (faux / "resources" / "ihm.elements.json").write_text(texte, encoding="utf-8")
        r = subprocess.run([BINARY, "check", "--dev", str(faux), d], capture_output=True, text=True, timeout=120)
        erreurs = [x for x in (r.stdout + r.stderr).splitlines() if x.startswith("erreur : ")]
        assert r.returncode == 1 and len(erreurs) == 1 and erreurs[0].startswith("erreur : ihm/principale/vue.ihm.json : " + dit), r.stdout + r.stderr
        vide = vue(projet(tmp_path / ("vide" + str(len(texte))), {"Main": ([], [], VARIABLES)}, nom="Vide"), {"format": 1, "window": {"w": 300, "h": 200}, "page": "index.html"}, None)
        r = subprocess.run([BINARY, "check", "--dev", str(faux), vide], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stdout + r.stderr


def test_le_format_4_d_une_vue(tmp_path):
    """Une vue qui se sert d'une forme arrivée au format 4 est écrite à ce format : un outil plus ancien refuse alors de
    la lire, au lieu d'en écarter des éléments. Les réglages nouveaux d'une forme ancienne — une barre debout, graduée, à
    zones ; un voyant carré — ne le demandent pas : un outil plus ancien les garde sans s'en servir. Avec des écrans, le
    format est au moins 3. Les réglages d'un élément sont écrits tels quels, après ses clés connues."""
    d = moteur(tmp_path / "ws", ANCIENNES)
    with Server(workspace=str(tmp_path / "ws")) as srv:
        def enregistre(items, **modele):
            code, lue = srv.get("/api/view?project=Moteur")
            assert code == 200
            code, res = srv.post("/api/view/save", {"project": "Moteur", "model": {"window": {"w": 700, "h": 560}, "items": items, **modele}, "digest": lue["digest"]})
            assert code == 200 and res["ok"] is True, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))

        assert enregistre(ANCIENNES) == {"format": 2, "window": {"w": 700, "h": 560}, "items": ANCIENNES}
        for element in NOUVELLES:
            assert enregistre(ANCIENNES + [element])["format"] == 4, element["kind"]
        ecrans = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]
        assert enregistre(ANCIENNES, screens=ecrans)["format"] == 3 and enregistre(ANCIENNES + NOUVELLES[:1], screens=ecrans)["format"] == 4
        assert enregistre(NOUVELLES + ANCIENNES) == {"format": 4, "window": {"w": 700, "h": 560}, "items": NOUVELLES + ANCIENNES}
        texte = lit(d, "ihm", "principale", "vue.ihm.json")
        assert texte.startswith("""{
  "format": 4,
  "window": {"w": 700, "h": 560},
  "items": [
    {"id": "cadran", "kind": "gauge", "var": "r", "x": 20, "y": 20, "min": 0, "max": 55, "unit": "RPS", "digits": 1, "color": "#2a8f5f", "ticks": 4, "mark": 50, "zones": [{"from": 30, "color": "amber"}, {"from": 45, "color": "red"}]},
    {"id": "rotatif", "kind": "knob", "var": "c", "x": 240, "y": 20, "min": 0, "max": 55, "step": 0.5, "scale": false, "readout": false},
""")
        # Relu puis enregistré, il ne change pas d'un octet.
        code, lue = srv.get("/api/view?project=Moteur")
        assert srv.post("/api/view/save", {"project": "Moteur", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert lit(d, "ihm", "principale", "vue.ihm.json") == texte
    # Le projet se vérifie sans une remarque, et la page du programme reçoit chaque élément avec ses réglages.
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    v = vue_json(d)
    assert v["items"] == NOUVELLES + ANCIENNES and v["drawn"] is True
    assert [(x["name"], x["role"]) for x in v["variables"]] == [("consigne", "control"), ("marche", "control"), ("régime", "indicator"), ("niveau", "indicator"), ("alarme", "indicator")]


def test_une_forme_qui_ne_convient_pas(tmp_path):
    """Une forme nouvelle ne convient qu'aux types que dit la table : un cadran pour un booléen, un bouton lumineux pour un
    nombre, un bouton rotatif pour un indicateur sont signalés, et dessinés sous la forme d'office — comme toute forme qui
    ne convient pas."""
    d = moteur(tmp_path, [{"id": "a", "kind": "gauge", "var": "m", "x": 0, "y": 0}, {"id": "b", "kind": "lit", "var": "c", "x": 0, "y": 80},
                          {"id": "c", "kind": "knob", "var": "r", "x": 0, "y": 160}, {"id": "e", "kind": "rocker", "var": "a", "x": 0, "y": 240}])
    code, erreurs, avis = verifie(d)
    suite = " Choisissez sa forme dans l'éditeur de la vue."
    assert code == 0 and erreurs == [] and avis == [
        "L'IHM « principale » : l'élément « a » (un cadran) ne convient pas à « marche » (booléen, une commande) : il est dessiné comme un bouton." + suite,
        "L'IHM « principale » : l'élément « b » (un bouton lumineux) ne convient pas à « consigne » (flottant (DBL), une commande) : il est dessiné comme un champ." + suite,
        "L'IHM « principale » : l'élément « c » (un bouton rotatif) ne convient pas à « régime » (flottant (DBL), un indicateur) : il est dessiné comme un afficheur." + suite,
        "L'IHM « principale » : l'élément « e » (un interrupteur à bascule) ne convient pas à « alarme » (booléen, un indicateur) : il est dessiné comme un voyant." + suite,
    ], avis


def test_les_formes_nouvelles_sur_une_face_avant(tmp_path):
    """La face-avant d'un VI prend les mêmes formes (« style ») et les mêmes réglages : l'outil garde chaque élément tel
    quel, le format du VI ne monte pas pour eux, et le programme dont la face-avant est l'IHM les porte dans panel.json."""
    elements = [{"var": "r", "x": 20, "y": 20, "style": "gauge", **ECHELLE}, {"var": "c", "x": 240, "y": 20, "style": "knob", "min": 0, "max": 55},
                {"var": "n", "x": 420, "y": 20, "style": "tank", "mark": 20}, {"var": "m", "x": 20, "y": 240, "style": "toggle"},
                {"var": "a", "x": 240, "y": 240, "color": "red", "shape": "square"}]
    d = projet(tmp_path / "ws", {"Main": ([], [], VARIABLES, elements)}, nom="Face")
    assert cli("check", d) == (0, "Projet « Face » : 1 VI, aucune erreur.\n")
    with Server(workspace=str(tmp_path / "ws")) as srv:
        code, vi = srv.get("/api/vi?project=Face&vi=Main")
        assert code == 200 and srv.post("/api/vi/save", {"project": "Face", "vi": "Main", "data": vi})[0] == 200
    ecrit = json.loads(lit(d, "Main.vi.json"))
    assert ecrit["panel"]["items"] == elements and ecrit["format"] < 43, ecrit["format"]
    avec_ihm(d, {"on": True, "zone": {"x": 0, "y": 0, "w": 700, "h": 400}})
    assert cli("gen", d)[0] == 0
    assert panel_de(genere(d, "main.cpp"))["items"] == elements


# --- l'état et l'apparence ----------------------------------------------------------------------------------------------------

# Les réglages d'état et d'apparence d'un élément, dans l'ordre où sa fiche les montre.
ETAT = ["dimmed", "invisible"]
APPARENCE = ["font", "size", "bold", "italic", "ink", "labelInk", "fill", "border", "borderWidth", "radius"]


def test_l_etat_et_l_apparence_dans_la_table():
    """Tout élément, lié à une variable ou de décor, peut être grisé ou rendu invisible : « dimmed » et « invisible » sont
    de ses clés communes, à faux d'office. Les réglages d'apparence sont décrits — leur type, leurs bornes — et chaque forme
    dit ceux qu'elle prend : qui règle ses lettres règle leur police ; un libellé a sa couleur, pour toute forme qui en a un,
    et pour elle seule ; une épaisseur de bordure ne va pas sans sa couleur ; ce qui écrit ses lettres de sa couleur — un
    grand afficheur, un texte — n'a pas d'autre couleur de lettres ; un bloc de HTML n'a que son état. « Gras » est à faux
    d'office, et les formes aux lettres grasses le disent à vrai : la fiche n'écrit pas ce qu'une forme vaut d'office."""
    cles, formes, decors = TABLE["keys"], TABLE["forms"], TABLE["decors"]
    assert TABLE["common"] == ["x", "y", "w", "h", "tab"] + ETAT + ["in", "page"]
    assert all(cles[c]["type"] == "bool" and cles[c]["default"] is False for c in ETAT + ["bold", "italic"])
    assert {c: cles[c]["type"] for c in APPARENCE} == {"font": "string", "size": "int", "bold": "bool", "italic": "bool", "ink": "color", "labelInk": "color", "fill": "color",
                                                       "border": "color", "borderWidth": "int", "radius": "int"}
    assert {c: [cles[c]["min"], cles[c]["max"]] for c in ("size", "borderWidth", "radius")} == {"size": [6, 400], "borderWidth": [0, 20], "radius": [0, 100]}
    for nom, ligne in {**formes, **decors}.items():
        prises = set(ligne["keys"])
        assert not prises & {"size", "bold", "italic", "ink"} or "font" in prises, nom
        assert ("labelInk" in prises) == ("label" in prises), nom
        assert "borderWidth" not in prises or "border" in prises, nom
    assert not {"ink"} & set(formes["big"]["keys"]) and not {"ink"} & set(decors["label"]["keys"]) and {"color", "font"} <= set(formes["big"]["keys"]) & set(decors["label"]["keys"])
    assert not set(decors["html"]["keys"]) & set(APPARENCE)
    assert sorted(nom for nom, ligne in {**formes, **decors}.items() if ligne.get("defaults", {}).get("bold") is True) == ["big", "button", "frame", "gauge", "goto", "label", "lit", "nav", "panel", "popup", "tabs"]
    assert all(ligne.get("defaults", {}).get("bold", True) is True for ligne in {**formes, **decors}.values())
    # Ce que chaque forme prend de l'apparence, dans l'ordre de la fiche. Les formes dont le dessin a ses mesures — un
    # interrupteur, une case, un réservoir — n'ont pas d'épaisseur de bordure ; un cadran, un voyant, une glissière, pas de fond.
    lettres, bord = ["font", "size", "bold", "italic", "ink", "labelInk"], ["fill", "border", "borderWidth", "radius"]
    sans_libelle = [c for c in lettres if c != "labelInk"]
    attendu = {
        "button": sans_libelle + bord, "lit": sans_libelle + bord, "field": lettres + bord, "select": lettres + bord, "text": lettres + bord, "list": lettres + bord, "group": lettres + bord,
        "bar": lettres + bord, "switch": lettres + ["fill", "border", "radius"], "check": lettres + ["fill", "border", "radius"], "rocker": lettres + ["fill", "border", "radius"],
        "toggle": lettres + ["fill", "border", "radius"], "led": lettres, "slider": lettres, "tank": lettres + ["fill", "border"], "thermo": lettres + ["fill", "border"],
        "knob": ["font", "bold", "italic", "ink", "labelInk", "fill", "border"], "gauge": ["font", "bold", "italic", "ink", "labelInk"],
        "seven": ["font", "labelInk"] + bord, "clock": ["font", "ink", "labelInk", "fill", "border"], "picture": ["font", "labelInk"] + bord,
        "big": ["font", "size", "bold", "italic", "labelInk"] + bord, "chart": ["font", "ink", "labelInk"] + bord, "graph": ["font", "ink", "labelInk"] + bord, "xy": ["font", "ink", "labelInk"] + bord,
        "label": ["font", "size", "bold", "italic"] + bord, "frame": sans_libelle + bord, "nav": sans_libelle + bord, "goto": sans_libelle + bord, "image": ["border", "borderWidth", "radius"], "html": [],
        "panel": sans_libelle + bord, "tabs": sans_libelle + bord, "menu": sans_libelle + bord, "popup": sans_libelle + bord, "table": lettres + bord, "tree": lettres + bord,
        "files": lettres + bord, "web": lettres + bord, "line": [], "shape": bord,
    }
    assert {nom: [c for c in APPARENCE if c in ligne["keys"]] for nom, ligne in {**formes, **decors}.items()} == attendu


# Ce qu'un cadre dit de son dessin depuis qu'il y a des traits et des formes, et qu'aucun autre décor d'avant ne dit.
DESSIN = ("fade", "dash", "relief", "shadow")


def test_les_conteneurs_dans_la_table():
    """Un panneau et des onglets sont deux décors arrivés au format 5 de vue.ihm.json, avec leur taille d'office. Tout
    élément peut dire ce qui le contient (« in ») et, dans des onglets, son onglet (« page ») : ce sont des clés communes.
    Des onglets disent leur liste (« pages » : un nom et un titre par onglet) et la place de leur barre (« side » : en
    haut d'office, en bas, sur un côté, ou cachée) ; un panneau, son titre, et s'il est sans fond (« hollow »). L'un et
    l'autre prennent l'état et l'apparence d'un cadre, lettres grasses d'office, et une famille de design, qu'un cadre n'a
    pas. Aucune forme n'est arrivée avec eux."""
    cles, decors = TABLE["keys"], TABLE["decors"]
    cadre = [c for c in decors["frame"]["keys"] if c not in DESSIN]
    assert {d: [ligne["since"], ligne["size"]] for d, ligne in decors.items() if ligne["since"] == 5} == {"panel": [5, [240, 160]], "tabs": [5, [320, 200]]}
    assert all(ligne["since"] != 5 for ligne in TABLE["forms"].values())
    assert [decors["panel"]["keys"][0], decors["tabs"]["keys"][:2]] == ["text", ["pages", "side"]] and "hollow" in decors["panel"]["keys"]
    assert [c for c in decors["panel"]["keys"][1:] if c != "hollow"] == decors["tabs"]["keys"][2:] == ["design", *cadre[1:]]
    assert {c: cles[c]["type"] for c in ("in", "page", "pages", "side")} == {"in": "string", "page": "string", "pages": "list", "side": "choice"}
    assert [v for v, _ in cles["side"]["values"]] == ["top", "bottom", "left", "right", "none"] and cles["side"]["default"] == "top"
    assert {c for c, cle in cles.items() if c in decors["tabs"]["keys"] and c not in decors["frame"]["keys"]} == {"pages", "side", "design"}


def test_la_barre_de_menus_dans_la_table():
    """Une barre de menus est un décor arrivé au format 6 de vue.ihm.json, avec sa taille d'office, couchée. Elle dit ses
    menus (« menus » : pour chacun son nom, son titre, s'il est grisé, l'écran où il mène, et ses articles — de même, ou
    un séparateur) et le bord où elle se colle (« dock » : en haut d'office, en bas, à gauche, à droite). Elle prend l'état
    et l'apparence d'un cadre, sans lettres grasses d'office, et une famille de design. Aucune forme n'est arrivée avec elle."""
    cles, decors = TABLE["keys"], TABLE["decors"]
    cadre = [c for c in decors["frame"]["keys"] if c not in DESSIN]
    assert {d: [ligne["since"], ligne["size"]] for d, ligne in decors.items() if ligne["since"] == 6} == {"menu": [6, [320, 30]]}
    assert decors["menu"]["keys"][:2] == ["menus", "dock"] and decors["menu"]["keys"][2:] == ["design", *cadre[1:]] and "defaults" not in decors["menu"]
    assert {c: cles[c]["type"] for c in ("menus", "dock")} == {"menus": "list", "dock": "choice"}
    assert [v for v, _ in cles["dock"]["values"]] == ["top", "bottom", "left", "right"] and cles["dock"]["default"] == "top"
    assert {c: x["type"] for c, x in cles["menus"]["of"].items()} == {"id": "string", "title": "string", "dimmed": "bool", "to": "string", "items": "list"}
    assert {c: x["type"] for c, x in cles["menus"]["of"]["items"]["of"].items()} == {"id": "string", "title": "string", "dimmed": "bool", "to": "string", "sep": "bool"}
    assert {c for c in cles if c in decors["menu"]["keys"] and c not in decors["frame"]["keys"]} == {"menus", "dock", "design"}
    assert all(ligne["since"] != 6 for ligne in TABLE["forms"].values())


def test_le_tableur_et_l_arbre_dans_la_table():
    """Un tableur et un arbre sont deux formes arrivées au format 8 de vue.ihm.json, avec leur taille d'office ; une fenêtre
    qui ne les dessine pas montre un champ de texte. Le tableur va à ce qui se range en lignes et en colonnes — un tableau,
    une grille, une matrice, un dictionnaire —, et dit ses colonnes (« cols » : un nom, un titre, une largeur, des décimales,
    si on la voit), ses titres, le rang de ses lignes, une ligne sur deux rayée, si l'on y ajoute des lignes, s'il suit la
    fin. L'arbre va à un texte, le nom de la branche choisie, et dit ses branches (« nodes » : un nom, un titre, si elle est
    grisée, si elle est ouverte au départ, et les siennes), ou la variable qui les donne (« more ») et ce qui en sépare les
    morceaux (« sep »)."""
    cles, formes, fits = TABLE["keys"], TABLE["forms"], TABLE["fits"]
    assert {f: [ligne["since"], ligne["fallback"], ligne["size"]] for f, ligne in formes.items() if ligne["since"] == 8} == {"table": [8, "text", [320, 180]], "tree": [8, "text", [220, 200]]}
    assert [classe for classe, ligne in fits.items() if ligne.get("tables")] == ["list", "other"]
    assert [(classe, role) for classe, ligne in fits.items() for role in ROLES if "tree" in dict(ligne.get(role, []))] == [("string", "control"), ("string", "indicator")]
    propres = {"table": ["cols", "head", "rowNums", "stripes", "addRows", "follow"], "tree": ["nodes", "sep", "unfolded"]}
    for forme, attendues in propres.items():
        assert [c for c in cles if c in formes[forme]["keys"] and not any(c in ligne["keys"] for autre, ligne in {**formes, **TABLE["decors"]}.items() if autre != forme)] == attendues, forme
    assert "more" in formes["tree"]["keys"] and cles["more"]["type"] == "vars" and {"digits", "base"} <= set(formes["table"]["keys"])
    assert {c: x["type"] for c, x in cles["cols"]["of"].items()} == {"id": "string", "title": "string", "w": "int", "digits": "int", "hidden": "bool"}
    assert {c: x["type"] for c, x in cles["nodes"]["of"].items()} == {"id": "string", "title": "string", "dimmed": "bool", "open": "bool", "items": "list"}
    assert {c: cles[c]["default"] for c in ("head", "rowNums", "stripes", "addRows", "follow", "sep", "unfolded")} == {
        "head": True, "rowNums": True, "stripes": False, "addRows": True, "follow": False, "sep": "/", "unfolded": False}


def test_la_fenetre_dans_la_table():
    """Une autre fenêtre du programme est un décor, seul arrivé au format 12 de vue.ihm.json, avec sa taille d'office. Elle dit
    son titre (« text »), celle dont elle dépend (« parent »), où elle s'ouvre (« at »), si elle est ouverte au départ
    (« shown »), ce que l'utilisateur en fait — la fermer, la déplacer, la retailler —, si elle retient les autres (« modal »)
    ou reste devant (« top »). Le diagramme n'en change, le programme lancé, que l'ouverture, le titre et
    l'apparence, celle d'un cadre aux lettres grasses et d'une famille de design. Rien ne la contient, et la touche Tab n'y a pas de rang : de ce que tout
    élément a, il lui manque le rang, le conteneur, l'onglet et « invisible », puisqu'elle s'ouvre et se ferme."""
    cles, decors = TABLE["keys"], TABLE["decors"]
    fenetre = decors["popup"]
    assert {d for d, ligne in {**TABLE["forms"], **decors}.items() if ligne["since"] == 12} == {"popup"}
    assert (fenetre["name"], fenetre["a"], fenetre["since"], fenetre["size"], fenetre["focus"], fenetre["defaults"]) == ("Fenêtre", "une fenêtre", 12, [320, 240], True, {"bold": True})
    propres = ["parent", "at", "shown", "modal", "closable", "movable", "resizable", "top"]
    assert fenetre["keys"] == ["text", *propres, "design", *[c for c in decors["frame"]["keys"][1:] if c not in DESSIN]] and fenetre["without"] == ["tab", "invisible", "in", "page"]
    assert [c for c in cles if c in fenetre["keys"] and not any(c in ligne["keys"] for d, ligne in {**TABLE["forms"], **decors}.items() if d != "popup")] == propres
    assert {c: cles[c]["type"] for c in propres} == {"parent": "string", "at": "place", **{c: "bool" for c in propres[2:]}}
    assert {c: cles[c]["default"] for c in propres[2:]} == {"shown": False, "modal": False, "closable": True, "movable": True, "resizable": True, "top": False}
    assert [c for c in propres if cles[c].get("live", True)] == ["shown"]


def test_les_indicateurs_du_format_11_dans_la_table():
    """Trois indicateurs sont arrivés au format 11 de vue.ihm.json, avec leur taille d'office ; une fenêtre qui ne les dessine
    pas montre un champ, un texte. Un afficheur 7 segments et une horloge vont à un nombre, un afficheur d'image à une image,
    dont il est la première forme. L'afficheur dit son nombre de chiffres, de 1 à 16, s'il met des zéros devant, et si ses
    segments éteints se devinent ; l'horloge, comment elle montre l'heure — des aiguilles d'office, des chiffres, des segments
    —, ses secondes, sa date, les chiffres de son cadran, et elle vit sans variable ; l'image, comment elle tient dans son
    cadre — entière d'office —, et si ses pixels restent nets."""
    cles, formes, fits = TABLE["keys"], TABLE["forms"], TABLE["fits"]
    assert {f: [ligne["fallback"], ligne["size"], ligne.get("alone", False)] for f, ligne in formes.items() if ligne["since"] == 11} == {
        "seven": ["field", [180, 0], False], "clock": ["field", [130, 150], True], "picture": ["text", [240, 190], False]}
    for forme, classe in (("seven", "number"), ("clock", "number"), ("picture", "image")):
        assert [(c, role) for c, ligne in fits.items() for role in ROLES if forme in dict(ligne.get(role, []))] == [(classe, "indicator")], forme
    assert fits["image"] == {"control": [["text", "Saisie"]], "indicator": [["picture", "Afficheur d'image"], ["text", "Texte"]], "plots": False}
    propres = {"seven": ["places", "zeros"], "clock": ["dial", "seconds", "date", "numerals"], "picture": ["fit", "sharp"]}
    for forme, attendues in propres.items():
        assert [c for c in cles if c in formes[forme]["keys"] and not any(c in ligne["keys"] for autre, ligne in {**formes, **TABLE["decors"]}.items() if autre != forme)] == attendues, forme
    assert [f for f, ligne in formes.items() if "ghost" in ligne["keys"]] == ["seven", "clock"]
    assert {c: cles[c]["default"] for c in ("zeros", "ghost", "seconds", "date", "numerals", "sharp")} == {
        "zeros": False, "ghost": True, "seconds": True, "date": False, "numerals": False, "sharp": False}
    assert [cles["places"][c] for c in ("type", "min", "max")] == ["int", 1, 16]
    assert {c: [cles[c]["default"], [v for v, _ in cles[c]["values"]]] for c in ("dial", "fit")} == {
        "dial": ["hands", ["hands", "digits", "seven"]], "fit": ["whole", ["whole", "cover", "stretch", "real"]]}


# Une vue qui se sert de chaque forme arrivée au format 11 ; une image va dans la variable « caméra ».
INDICATEURS = [
    {"id": "afficheur", "kind": "seven", "var": "r", "x": 20, "y": 20, "w": 200, "h": 80, "digits": 1, "places": 5, "zeros": True, "ghost": False, "color": "red", "fill": "#101418"},
    {"id": "horloge", "kind": "clock", "x": 240, "y": 20, "dial": "seven", "seconds": False, "date": True},
    {"id": "instant", "kind": "clock", "var": "r", "x": 420, "y": 20, "numerals": True},
    {"id": "camera", "kind": "picture", "var": "im", "x": 20, "y": 200, "fit": "cover", "sharp": True, "radius": 8},
]


def test_le_format_11_d_une_vue(tmp_path):
    """Une vue qui se sert d'une des trois formes est écrite au format 11, ses réglages tels quels, et la page du programme
    les reçoit. Une horloge sans variable montre l'heure du poste : rien n'est à redire, quand un autre élément sans variable
    est signalé. Une horloge pour un booléen, une image pour un nombre ne conviennent pas. Sur la face-avant d'un VI, les
    mêmes formes (« style ») ne montent pas le format du VI."""
    variables = VARIABLES + [var("im", "caméra", "image", "out")]
    d = vue(projet(tmp_path / "ws", {"Main": ([], [], variables)}, nom="Moteur"), {"format": 2, "window": {"w": 700, "h": 560}, "items": ANCIENNES}, {})
    elements = [{**{c: v for c, v in x.items() if c not in ("id", "kind")}, "style": x["kind"]} for x in INDICATEURS if x["id"] in ("afficheur", "camera")]
    face = projet(tmp_path / "ws", {"Main": ([], [], variables, elements)}, nom="Face")
    nue = projet(tmp_path / "ws", {"Main": ([], [], variables, [{"var": "r", "x": 20, "y": 20}])}, nom="Nue")
    with Server(workspace=str(tmp_path / "ws")) as srv:
        def enregistre(items):
            code, lue = srv.get("/api/view?project=Moteur")
            assert code == 200
            code, res = srv.post("/api/view/save", {"project": "Moteur", "model": {"window": {"w": 700, "h": 560}, "items": items}, "digest": lue["digest"]})
            assert code == 200 and res["ok"] is True, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))

        assert enregistre(ANCIENNES)["format"] == 2
        for element in INDICATEURS:
            assert enregistre(ANCIENNES + [element])["format"] == 11, element["id"]
        assert enregistre(INDICATEURS) == {"format": 11, "window": {"w": 700, "h": 560}, "items": INDICATEURS}
        for nom in ("Face", "Nue"):
            code, vi = srv.get(f"/api/vi?project={nom}&vi=Main")
            assert code == 200 and srv.post("/api/vi/save", {"project": nom, "vi": "Main", "data": vi})[0] == 200
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    assert vue_json(d)["items"] == INDICATEURS
    ecrits = [json.loads(lit(x, "Main.vi.json")) for x in (face, nue)]
    assert ecrits[0]["panel"]["items"] == elements and ecrits[0]["format"] == ecrits[1]["format"]
    assert cli("check", face) == (0, "Projet « Face » : 1 VI, aucune erreur.\n")
    vue(d, {"format": 11, "window": {"w": 700, "h": 560}, "items": [
        {"id": "a", "kind": "seven", "x": 0, "y": 0}, {"id": "b", "kind": "clock", "x": 200, "y": 0}, {"id": "c", "kind": "clock", "var": "a", "x": 400, "y": 0},
        {"id": "e", "kind": "picture", "var": "r", "x": 0, "y": 200}, {"id": "f", "kind": "gauge", "var": "im", "x": 300, "y": 200}]}, {})
    suite = " Choisissez sa forme dans l'éditeur de la vue."
    assert verifie(d) == (0, [], [
        "L'IHM « principale » : l'élément « a » (un afficheur 7 segments) n'est lié à aucune variable : il est dessiné, et ne fait rien.",
        "L'IHM « principale » : l'élément « c » (une horloge) ne convient pas à « alarme » (booléen, un indicateur) : il est dessiné comme un voyant." + suite,
        "L'IHM « principale » : l'élément « e » (un afficheur d'image) ne convient pas à « régime » (flottant (DBL), un indicateur) : il est dessiné comme un afficheur." + suite,
        "L'IHM « principale » : l'élément « f » (un cadran) ne convient pas à « caméra » (image, un indicateur) : il est dessiné comme un afficheur d'image." + suite])


def test_les_fichiers_dans_la_table():
    """L'explorateur de fichiers est arrivé au format 13 de vue.ihm.json : une forme d'une commande de texte, après le champ et
    l'arbre ; une fenêtre qui ne le dessine pas montre un champ de texte. Il dit d'où il part, si l'on peut aller ailleurs, si
    l'on y choisit un fichier ou un dossier, s'il montre la date et la taille. Un champ de texte dit si un petit dossier, à son
    bout, ouvre la boîte où choisir : selon le diagramme d'office. L'un et l'autre disent les sortes de fichiers proposées."""
    cles, formes, fits = TABLE["keys"], TABLE["forms"], TABLE["fits"]
    assert {f: [ligne["fallback"], ligne["size"], ligne["focus"], ligne.get("alone", False)] for f, ligne in formes.items() if ligne["since"] == 13} == {
        "files": ["text", [320, 240], True, False]}
    assert [(c, role) for c, ligne in fits.items() for role in ROLES if "files" in dict(ligne.get(role, []))] == [("string", "control")]
    assert [f for f, _ in fits["string"]["control"]] == ["text", "tree", "files"] and [f for f, _ in fits["string"]["indicator"]] == ["text", "tree", "web"]
    toutes = {**formes, **TABLE["decors"]}
    assert {c: [nom for nom, ligne in toutes.items() if c in ligne["keys"]] for c in ("browse", "files", "root", "above", "pick", "details")} == {
        "browse": ["text"], "files": ["text", "files"], "root": ["files"], "above": ["files"], "pick": ["files"], "details": ["files"]}
    assert {c: [cles[c]["type"], cles[c].get("default")] for c in ("browse", "files", "root", "above", "pick", "details")} == {
        "browse": ["choice", ""], "files": ["string", None], "root": ["string", None], "above": ["bool", True], "pick": ["choice", "file"], "details": ["bool", True]}
    assert {c: [v for v, _ in cles[c]["values"]] for c in ("browse", "pick")} == {"browse": ["", "open", "save", "folder", "none"], "pick": ["file", "folder"]}


def test_le_cadre_web_dans_la_table():
    """Le cadre web est arrivé au format 15 de vue.ihm.json, le dernier : une forme d'un indicateur de texte, qui se pose aussi sans
    variable ; il dit alors la page qu'il montre, et ce réglage n'est qu'à lui. Une fenêtre qui ne le connaît pas montre un
    afficheur de texte. Il prend la famille de design, les lettres et la boîte des autres : du HTML sans page à lui s'en habille."""
    cles, formes, fits = TABLE["keys"], TABLE["forms"], TABLE["fits"]
    toutes = {**formes, **TABLE["decors"]}
    assert {f: ligne for f, ligne in toutes.items() if ligne["since"] == max(x["since"] for x in toutes.values())} == {
        "web": {"name": "Cadre web", "a": "un cadre web", "since": 15, "focus": True, "fallback": "text", "alone": True, "size": [360, 260],
                "keys": ["label", "hideLabel", "labelInk", "url", "design", *(c for c in APPARENCE if c != "labelInk")]}}
    assert [(c, role) for c, ligne in fits.items() for role in ROLES if "web" in dict(ligne.get(role, []))] == [("string", "indicator")]
    assert [nom for nom, ligne in toutes.items() if "url" in ligne["keys"]] == ["web"] and [cles["url"]["name"], cles["url"]["type"]] == ["Page", "string"]


def test_les_traits_et_les_formes_dans_la_table():
    """Un trait et une forme sont deux décors arrivés au format 14 de vue.ihm.json, avec leur taille d'office. Un trait dit sa
    direction, ses pointes, sa couleur, son épaisseur ; une forme, ce qu'elle est, où elle pointe, et l'apparence d'une boîte :
    son fond, uni, en dégradé ou absent, sa bordure, ses coins. L'un et l'autre disent le style du trait, le relief et l'ombre ;
    un cadre aussi, et son dégradé — sans que son format change."""
    cles, decors = TABLE["keys"], TABLE["decors"]
    toutes = {**TABLE["forms"], **decors}
    assert {d: [ligne["name"], ligne["a"], ligne["size"]] for d, ligne in toutes.items() if ligne["since"] == 14} == {
        "line": ["Trait", "un trait", [200, 2]], "shape": ["Forme", "une forme", [140, 90]]}
    assert decors["frame"]["since"] == 2
    propres = ("figure", "turn", "way", "ends", "thick", "dash", "relief", "shadow", "fade", "hollow")
    assert {c: [nom for nom, ligne in toutes.items() if c in ligne["keys"]] for c in propres} == {
        "figure": ["shape"], "turn": ["shape"], "way": ["line"], "ends": ["line"], "thick": ["line"], "hollow": ["shape", "panel"], "fade": ["frame", "shape"],
        "dash": ["frame", "line", "shape"], "relief": ["frame", "line", "shape"], "shadow": ["frame", "line", "shape"]}
    assert {c: [cles[c]["type"], cles[c].get("default")] for c in propres} == {
        "figure": ["choice", "rect"], "turn": ["choice", ""], "way": ["choice", "h"], "ends": ["choice", "none"], "thick": ["int", 2], "dash": ["choice", "solid"], "relief": ["choice", "flat"],
        "shadow": ["bool", False], "fade": ["color", None], "hollow": ["bool", False]}
    assert [cles["thick"]["min"], cles["thick"]["max"]] == [1, 60]
    assert {c: [v for v, _ in cles[c]["values"]] for c in propres if cles[c]["type"] == "choice"} == {
        "figure": ["rect", "ellipse", "triangle", "diamond", "hexagon", "arrow"], "turn": ["", "up", "right", "down", "left"], "way": ["h", "v", "down", "up"],
        "ends": ["none", "end", "start", "both"], "dash": ["solid", "dash", "dot", "dashdot", "double"], "relief": ["flat", "raised", "sunken", "etched"]}


# Une vue qui se sert de l'explorateur, et de tout ce qu'il règle ; un champ de texte et son petit dossier.
EXPLORATEUR = {"id": "mesures", "kind": "files", "var": "s", "x": 20, "y": 20, "w": 400, "h": 260, "root": "Mesures", "above": False, "pick": "folder", "files": "Mesures|*.csv;*.txt",
               "details": False, "fill": "#fff3b0"}
PETIT_DOSSIER = {"id": "rapport", "kind": "text", "var": "s", "x": 20, "y": 300, "w": 300, "browse": "save", "files": "*.csv"}


def test_le_format_13_d_une_vue(tmp_path):
    """Une vue qui a un explorateur de fichiers est écrite au format 13, ses réglages tels quels, et la page du programme les
    reçoit ; le petit dossier d'un champ de texte, un réglage de plus, ne monte rien. Un explorateur sans variable, lié à un
    indicateur ou à un nombre est signalé, et dessiné comme la forme d'office. Sur la face-avant d'un VI, un explorateur
    (« style ») ne monte pas le format du VI."""
    variables = VARIABLES + [var("s", "fichier", "string", "in", ""), var("t", "dit", "string", "out", "")]
    d = vue(projet(tmp_path / "ws", {"Main": ([], [], variables)}, nom="Moteur"), {"format": 2, "window": {"w": 700, "h": 560}, "items": ANCIENNES}, {})
    elements = [{**{c: v for c, v in x.items() if c not in ("id", "kind")}, "style": x["kind"]} for x in (EXPLORATEUR,)]
    face = projet(tmp_path / "ws", {"Main": ([], [], variables, elements)}, nom="Face")
    nue = projet(tmp_path / "ws", {"Main": ([], [], variables, [{"var": "s", "x": 20, "y": 20}])}, nom="Nue")
    with Server(workspace=str(tmp_path / "ws")) as srv:
        def enregistre(items):
            code, lue = srv.get("/api/view?project=Moteur")
            assert code == 200
            code, res = srv.post("/api/view/save", {"project": "Moteur", "model": {"window": {"w": 700, "h": 560}, "items": items}, "digest": lue["digest"]})
            assert code == 200 and res["ok"] is True, res
            return json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))

        assert enregistre(ANCIENNES)["format"] == 2 and enregistre(ANCIENNES + [PETIT_DOSSIER])["format"] == 2
        assert enregistre([EXPLORATEUR, PETIT_DOSSIER]) == {"format": 13, "window": {"w": 700, "h": 560}, "items": [EXPLORATEUR, PETIT_DOSSIER]}
        for nom in ("Face", "Nue"):
            code, vi = srv.get(f"/api/vi?project={nom}&vi=Main")
            assert code == 200 and srv.post("/api/vi/save", {"project": nom, "vi": "Main", "data": vi})[0] == 200
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    assert vue_json(d)["items"] == [EXPLORATEUR, PETIT_DOSSIER]
    ecrits = [json.loads(lit(x, "Main.vi.json")) for x in (face, nue)]
    assert ecrits[0]["panel"]["items"] == elements and ecrits[0]["format"] == ecrits[1]["format"]
    assert cli("check", face) == (0, "Projet « Face » : 1 VI, aucune erreur.\n")
    vue(d, {"format": 13, "window": {"w": 700, "h": 560}, "items": [
        {"id": "a", "kind": "files", "x": 0, "y": 0}, {"id": "b", "kind": "files", "var": "t", "x": 0, "y": 200}, {"id": "c", "kind": "files", "var": "c", "x": 300, "y": 200}]}, {})
    suite = " Choisissez sa forme dans l'éditeur de la vue."
    assert verifie(d) == (0, [], [
        "L'IHM « principale » : l'élément « a » (un explorateur de fichiers) n'est lié à aucune variable : il est dessiné, et ne fait rien.",
        "L'IHM « principale » : l'élément « b » (un explorateur de fichiers) ne convient pas à « dit » (chaîne, un indicateur) : il est dessiné comme un afficheur de texte." + suite,
        "L'IHM « principale » : l'élément « c » (un explorateur de fichiers) ne convient pas à « consigne » (flottant (DBL), une commande) : il est dessiné comme un champ." + suite])


def test_l_editeur_pose_l_apparence_que_dit_la_table():
    """Ce que l'éditeur et la page d'un programme posent sur un élément (lookOf, web/js/scale.js) est ce que dit la table :
    un réglage d'état ou d'apparence pose au moins une classe, aucun autre réglage n'en pose. La feuille de style a une
    règle pour chaque classe, lit chaque variable, et n'en connaît pas d'autres."""
    if not shutil.which("node"):
        pytest.skip("node n'est pas installé")
    script = """
import { lookOf, LOOK_CLASSES, LOOK_VARS } from './web/js/scale.js';
const essais = JSON.parse(process.argv[1]);
console.log(JSON.stringify({ classes: LOOK_CLASSES, vars: LOOK_VARS, posent: Object.entries(essais).filter(([cle, valeurs]) => valeurs.some((v) => lookOf({ [cle]: v }).classes.length)).map(([cle]) => cle) }));
"""
    exemple = {"bool": [True, False], "int": [10], "number": [10], "string": ["serif"], "text": ["serif"], "color": ["red"], "list": [[{"from": 1, "color": "red"}]], "vars": [["a"]], "place": [[10, 20]]}
    essais = {nom: [v for v, _ in cle["values"]] if cle["type"] == "choice" else exemple[cle["type"]] for nom, cle in TABLE["keys"].items()}
    r = subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(essais)], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    editeur = json.loads(r.stdout)
    assert editeur["posent"] == [c for c in TABLE["keys"] if c in ETAT + APPARENCE] and len(editeur["posent"]) == len(ETAT + APPARENCE)
    feuille = ressource("web/style.css").decode("utf-8")
    assert sorted(set(re.findall(r"\.(fl-[a-z-]+)", feuille))) == sorted(editeur["classes"])
    assert sorted(set(re.findall(r"var\((--fl-[a-z-]+)\)", feuille))) == sorted(editeur["vars"]) == sorted(set(re.findall(r"--fl-[a-z-]+", feuille)))


REGLES = {"dimmed": True, "font": "Segoe UI", "size": 18, "bold": True, "italic": True, "ink": "blue", "labelInk": "#102030", "fill": "#fff3b0", "border": "red", "borderWidth": 2, "radius": 6}
# Des éléments de formes anciennes, tous réglés : un champ, un bouton, un texte, un cadre.
REGLES_VUE = [
    {"id": "champ", "kind": "field", "var": "c", "x": 20, "y": 20, **REGLES},
    {"id": "bouton", "kind": "button", "var": "m", "x": 20, "y": 100, "text": "Marche", "bold": False, "fill": "green", "invisible": True},
    {"id": "titre", "kind": "label", "x": 20, "y": 180, "text": "Moteur", "font": "serif", "italic": True, "fill": "#101820", "radius": 4, "dimmed": True},
    {"id": "cadre", "kind": "frame", "x": 10, "y": 10, "w": 300, "h": 240, "text": "Zone", "ink": "blue", "border": "blue", "borderWidth": 2},
]


def test_l_outil_garde_l_etat_et_l_apparence(tmp_path):
    """L'état et l'apparence d'un élément sont des réglages comme les autres : l'outil les écrit tels quels, le projet se
    vérifie sans une remarque, et la page du programme les reçoit. Aucun format ne monte pour eux — une vue de formes
    anciennes reste au format 2, un VI garde le sien — : un outil plus ancien les garde sans s'en servir."""
    d = moteur(tmp_path / "ws", REGLES_VUE)
    elements = [{"var": "c", "x": 20, "y": 20, **REGLES}, {"var": "m", "x": 20, "y": 100, "style": "button", "invisible": True, "fill": "green"},
                {"id": "t1", "kind": "text", "name": "Texte1", "x": 20, "y": 180, "text": "Moteur", "size": 20, "align": "center", "color": "red", "font": "mono", "dimmed": True},
                {"id": "c1", "kind": "frame", "name": "Cadre1", "x": 10, "y": 10, "w": 300, "h": 240, "text": "Zone", "fill": "#fff3b0", "radius": 8}]
    face = projet(tmp_path / "ws", {"Main": ([], [], VARIABLES, elements)}, nom="Face")
    with Server(workspace=str(tmp_path / "ws")) as srv:
        code, lue = srv.get("/api/view?project=Moteur")
        assert code == 200 and lue["model"]["items"] == REGLES_VUE
        code, res = srv.post("/api/view/save", {"project": "Moteur", "model": {"window": {"w": 700, "h": 560}, "items": REGLES_VUE}, "digest": lue["digest"]})
        assert code == 200 and res["ok"] is True, res
        code, vi = srv.get("/api/vi?project=Face&vi=Main")
        assert code == 200 and srv.post("/api/vi/save", {"project": "Face", "vi": "Main", "data": vi})[0] == 200
    assert json.loads(lit(d, "ihm", "principale", "vue.ihm.json")) == {"format": 2, "window": {"w": 700, "h": 560}, "items": REGLES_VUE}
    assert '    {"id": "champ", "kind": "field", "var": "c", "x": 20, "y": 20, "dimmed": true, "font": "Segoe UI", "size": 18, "bold": true, "italic": true, "ink": "blue", ' \
           '"labelInk": "#102030", "fill": "#fff3b0", "border": "red", "borderWidth": 2, "radius": 6},\n' in lit(d, "ihm", "principale", "vue.ihm.json")
    assert verifie(d) == (0, [], [])
    assert cli("gen", d)[0] == 0
    assert vue_json(d)["items"] == REGLES_VUE
    ecrit = json.loads(lit(face, "Main.vi.json"))
    assert ecrit["panel"]["items"] == elements and ecrit["format"] < 43, ecrit["format"]
    assert cli("check", face) == (0, "Projet « Face » : 1 VI, aucune erreur.\n")
    avec_ihm(face, {"on": True, "zone": {"x": 0, "y": 0, "w": 700, "h": 400}})
    assert cli("gen", face)[0] == 0
    assert panel_de(genere(face, "main.cpp"))["items"] == elements


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoTableauDeBord, le tableau de bord d'un moteur simulé. Le projet se vérifie sans une remarque ; sa vue, au thème
    sombre, est au format 4 : un cadran, deux grands afficheurs, une barre à seuil, un réservoir, un bouton rotatif, un
    bouton lumineux, un interrupteur à bascule, un voyant carré. Le programme vit : le régime rejoint la consigne, la
    vitesse le suit, la température monte et passe le seuil — le voyant s'allume —, le ventilateur la fait retomber, le
    moteur coupé ralentit, « Arrêter » finit la boucle."""
    d = str(tmp_path / "DemoTableauDeBord")
    shutil.copytree(EXEMPLE, d)
    assert verifie(d) == (0, [], [])
    assert json.loads(lit(d, "project.json")) == {"format": 2, "name": "DemoTableauDeBord", "type": "exe", "main": "Main", "ihm": {"kind": "web", "view": "principale"}}
    assert os.listdir(os.path.join(d, "ihm", "principale")) == ["vue.ihm.json"]
    modele = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
    assert modele["format"] == 4 and modele["window"] == {"title": "Tableau de bord", "w": 1000, "h": 520, "fit": "scale", "end": "close", "stop": "v5", "theme": "dark"}
    construit(d)
    i = lance(programme(d), env=VITE, bonjour=False)
    v = json.loads(i.brut("GET", "/vue.json")[2])
    assert (v["title"], v["w"], v["h"], v["theme"], v["stop"], v["drawn"], v["own"]) == ("Tableau de bord", 1000, 520, "dark", "v5", True, [])
    assert v["items"] == modele["items"]
    assert [(x["id"], x["kind"], x.get("var")) for x in v["items"]] == [
        ("titre", "label", None), ("carte1", "frame", None), ("regime", "gauge", "v6"), ("carte2", "frame", None), ("vitesse", "big", "v7"), ("carte3", "frame", None),
        ("temperature", "big", "v8"), ("seuil", "bar", "v8"), ("carte4", "frame", None), ("niveau", "tank", "v9"), ("carte5", "frame", None), ("consigne", "knob", "v1"),
        ("marche", "lit", "v2"), ("plein", "button", "v4"), ("ventilateur", "rocker", "v3"), ("surchauffe", "led", "v10"), ("arreter", "button", "v5")]
    assert [(x["name"], x["role"]) for x in v["variables"]] == [
        ("consigne", "control"), ("marche", "control"), ("ventilateur", "control"), ("plein", "control"), ("arrêter", "control"), ("régime", "indicator"), ("vitesse", "indicator"),
        ("température", "indicator"), ("niveau", "indicator"), ("surchauffe", "indicator")]
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})
    assert i.bonjour("p1") == (200, OUI)
    i.attend(lambda p: p.valeurs.get("v6", 0) > 29)                              # le régime rejoint la consigne : 30 tours par seconde
    assert abs(i.valeurs["v7"] - i.valeurs["v6"] * 0.478) < 0.5 and i.valeurs["v10"] is False and i.valeurs["v9"] < 100
    assert i.regle("v1", 55)[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v8"] > 95 and p.valeurs["v10"] is True)       # à fond, la température passe le seuil
    assert i.regle("v3", True)[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v8"] < 95 and p.valeurs["v10"] is False)      # le ventilateur la fait retomber
    assert i.regle("v2", False)[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v6"] < 1)                                      # moteur coupé
    assert i.valeurs["v9"] < 99.9 and appuie(i, "v4")[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v9"] > 99.9)                                   # le plein
    assert appuie(i, "v5")[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0


def test_exemple_tel_que_l_outil_l_ecrit(tmp_path):
    """L'exemple est tel que l'éditeur l'enregistrerait : son VI et son modèle, relus puis enregistrés par l'outil, ne
    changent pas d'un octet. Son VI ne demande pas un format récent : les formes de sa face-avant n'en veulent pas."""
    ws = tmp_path / "ws"
    d = str(ws / "DemoTableauDeBord")
    shutil.copytree(EXEMPLE, d)
    avant = {f: lit(d, *f.split("/")) for f in ("Main.vi.json", "project.json", "ihm/principale/vue.ihm.json")}
    with Server(workspace=str(ws)) as srv:
        code, res = srv.post("/api/vi/save", {"project": "DemoTableauDeBord", "vi": "Main", "data": json.loads(avant["Main.vi.json"])})
        assert code == 200, res
        code, lue = srv.get("/api/view?project=DemoTableauDeBord")
        assert code == 200 and srv.post("/api/view/save", {"project": "DemoTableauDeBord", "model": lue["model"], "digest": lue["digest"]})[1]["digest"] == lue["digest"]
        assert srv.post("/api/project/ihm", {"project": "DemoTableauDeBord", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert {f: lit(d, *f.split("/")) for f in avant} == avant
    vi = json.loads(avant["Main.vi.json"])
    assert vi["format"] == 42 and sorted({x.get("style", "") for x in vi["panel"]["items"] if "var" in x}) == ["", "big", "button", "gauge", "knob", "rocker", "tank", "thermo", "toggle"]
