"""Une barre de menus sur la face-avant d'un VI, dans le cœur (après la 0.62) : ce qu'un VI en enregistre — un décor
(« menu ») qui dit ses menus et leurs articles (« menus »), le bord où il se colle (« dock ») et la variable qui reçoit le
nom de l'article choisi (« menuVar »), le format 49 — ; ce que le cœur écarte à la lecture, et l'éditeur de même ; ce que
le programme à IHM en porte à sa page (panel.json), et qu'il s'exécute comme avant ; le choix qui arrive au diagramme,
qu'il relise la variable à chaque tour ou qu'une structure d'événements l'attende.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. Le dessin, les menus qui se déroulent et les gestes de l'éditeur
sont dans tests/test_ui_face_menus.py ; la même barre dans une vue web, dans tests/test_vue_menus.py.

    python3 -m pytest tests/test_face_menus.py
"""
import json
import re

from harness import Server
from test_core import cli, node as noeud, program_output, wire
from test_evenements import FERMEE, cadre, change, fin, plus_un, sorties_de, structure, tourne
from test_face_avant import genere, projet
from test_face_conteneurs import fichier, relu
from test_globales_ihm import globales
from test_ihm import OUI, PAGE, avec_ihm, construit, lance, panel_de, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI as PRIS
from test_variables import rd, var, wr
from test_vue_menus import MENUS, node

ZONE = {"x": 0, "y": 0, "w": 640, "h": 360}
# Une face-avant à deux barres : l'une en haut de la fenêtre du programme, l'autre debout, à gauche dans un panneau. Toutes
# deux disent l'article choisi à « choix », une variable locale que la feuille ne montre pas.
BARRE = {"id": "d1", "kind": "menu", "name": "Menu1", "x": 0, "y": 0, "w": 640, "h": 30, "menus": MENUS, "menuVar": "choix"}
COTE = {"id": "d2", "kind": "menu", "name": "Menu2", "in": "d3", "x": 0, "y": 0, "w": 160, "h": 170, "dock": "left", "menus": [{"id": "plus", "title": "Plus"}, {"id": "moins"}],
        "menuVar": "choix"}
ELEMENTS = [
    {"id": "d3", "kind": "panel", "name": "Panneau1", "x": 20, "y": 60, "w": 260, "h": 200, "text": "Réglages"}, BARRE, COTE, {"var": "choix", "role": "control", "hidden": True},
    {"var": "vu", "x": 320, "y": 60}, {"var": "arreter", "x": 320, "y": 140},
]


def redit(elements=None):
    """Un VI qui tourne jusqu'à « arrêter », cinq millisecondes par tour : « vu », un texte, redit « choix », une variable
    locale — ce qu'une barre de menus y a écrit — ; « tours » compte."""
    interieur = ([
        rd("rc", "choix", 40, 40), wr("wv", "vu", 200, 44), noeud("inc", "num.inc", 40, 120), wr("wt", "tours", 200, 124), rd("ra", "arreter", 40, 200),
        noeud("c5", "const.i32", 40, 280, value=5), noeud("at", "time.wait", 200, 270),
    ], [
        wire(1, ("rc", "out"), ("wv", "in")), wire(2, ("L", "i"), ("inc", "x")), wire(3, ("inc", "out"), ("wt", "in")), wire(4, ("ra", "out"), ("L", "stop")),
        wire(5, ("c5", "out"), ("at", "ms")),
    ])
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 420, "h": 360, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("arreter", "arrêter", "bool", "in", False), var("vu", "vu", "string", "out", ""), var("tours", "tours", "i32", "out", 0), var("choix", "choix", "string", "local", "")]
    return [L], [], variables, ELEMENTS if elements is None else elements


def dans_l_editeur(donnees):
    """Ce que l'éditeur garde d'une face-avant, du même fichier que le cœur (Doc, web/js/doc.js)."""
    script = "import { Doc } from './web/js/doc.js'; process.stdout.write(JSON.stringify(new Doc('P', 'Main', JSON.parse(process.argv[1])).panel));"
    return node(script, donnees)


# --- ce qu'un VI enregistre ---------------------------------------------------------------------------------------------------

def test_format_49_et_modele(tmp_path):
    """Une barre de menus s'enregistre avec la face-avant, sur sa ligne, telle qu'on l'a réglée : ses menus et leurs
    articles dans l'ordre, son bord s'il n'est pas en haut, sa variable. Le VI passe alors au format 49, et seulement lui :
    une barre vide y suffit ; un panneau reste au 48, un cadre au 42. Une barre sans ID en reçoit un, « Menu1 », comme tout
    décor. Le projet se vérifie comme avant : une barre ne change rien au diagramme."""
    noeuds, fils, variables, _ = redit()
    d = projet(tmp_path, {"Main": redit(), "Vide": (noeuds, fils, variables, [{"id": "d1", "kind": "menu"}]), "Panneau": (noeuds, fils, variables, [ELEMENTS[0]]),
                          "Cadre": (noeuds, fils, variables, [{"id": "d1", "kind": "frame", "x": 1, "y": 2, "w": 80, "h": 60, "text": "Cadre"}])})
    with Server(workspace=str(tmp_path)) as srv:
        assert relu(srv, "Main") == ELEMENTS and relu(srv, "Vide") == [{"id": "d1", "kind": "menu", "name": "Menu1"}]
        assert relu(srv, "Panneau") == [ELEMENTS[0]] and len(relu(srv, "Cadre")) == 1
    texte = fichier(d, "Main")
    assert json.loads(texte)["format"] == 49
    assert ('    {"id": "d1", "kind": "menu", "name": "Menu1", "x": 0, "y": 0, "w": 640, "h": 30, "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…"}, '
            '{"id": "enregistrer", "title": "Enregistrer", "dimmed": true}, {"sep": true}, {"id": "quitter", "title": "Quitter"}]}, {"id": "affichage", "title": "Affichage", '
            '"items": [{"id": "grand"}, {"id": "petit", "title": "Petit"}]}, {"id": "aide", "title": "Aide"}], "menuVar": "choix"},\n'
            '    {"id": "d2", "kind": "menu", "name": "Menu2", "in": "d3", "x": 0, "y": 0, "w": 160, "h": 170, "dock": "left", "menus": [{"id": "plus", "title": "Plus"}, {"id": "moins"}], '
            '"menuVar": "choix"},\n'
            '    {"var": "choix", "role": "control", "hidden": true},\n') in texte, texte
    assert [json.loads(fichier(d, vi))["format"] for vi in ("Vide", "Panneau", "Cadre")] == [49, 48, 42]
    code, out = cli("check", d)
    assert code == 0 and "4 VI, aucune erreur" in out and "avertissement" not in out, out


def test_ce_qu_une_barre_enregistre(tmp_path):
    """Une barre garde ses menus et leurs articles : chacun un nom qui convient — une lettre, puis des lettres sans accent,
    des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire » —, une seule fois dans la barre, son titre
    s'il dit quelque chose, et « dimmed » s'il est grisé ; et les séparateurs. Un article n'a pas les siens, et ne mène à
    aucun écran : une face-avant n'en a pas. Deux cents lignes au plus. Son bord ne s'écrit que s'il n'est pas en haut. Sa
    variable doit être une variable du VI, ou une variable globale posée sur sa face-avant. Le reste est écarté, par
    l'éditeur comme par le cœur ; ce qui n'est pas une barre garde ses réglages tels quels, même de ces noms. Chaque barre
    sans ID en reçoit un, dans l'ordre du fichier : « Menu1 », « Menu2 »…"""
    menus = [
        {"title": "Sans nom", "items": [{"id": "perdu"}]}, "texte", 7, None,
        {"id": "fichier", "title": "Fichier", "dimmed": False, "to": "ailleurs", "inconnu": 1, "items": [
            {"title": "Sans nom"}, 12, {"id": "é1"}, {"id": "filaire-article"}, {"id": "ouvrir", "title": "Ouvrir…", "to": "+1", "dimmed": True}, {"id": "ouvrir", "title": "Encore"},
            {"id": "fichier", "title": "Comme son menu"}, {"sep": True, "id": "trait"}, {"sep": "oui"}, {"id": "recents", "title": "", "items": [{"id": "dernier"}]}]},
        {"id": "9b"}, {"id": "ouvrir", "title": "Comme un article", "items": [{"id": "sous"}]}, {"id": "x" * 41}, {"id": "aide", "title": 12, "items": []}, {"id": "x" * 40, "items": "texte"},
    ]
    gardes = [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…", "dimmed": True}, {"sep": True}, {"id": "recents"}]}, {"id": "aide"}, {"id": "x" * 40}]
    lignes = lambda n: [{"id": "m", "items": [{"sep": True} if k % 10 == 9 else {"id": f"a{k}"} for k in range(n - 1)]}]              # noqa: E731
    b = lambda n, **k: {"id": f"b{n}", "kind": "menu", **k}                                                                            # noqa: E731
    noeuds, fils, variables, _ = redit()
    elements = [
        b(1, menus=menus, dock="top", menuVar="choix"), b(2, menus=lignes(203), dock="bottom", menuVar="inconnue"), b(3, menus="texte", dock="diagonal", menuVar=12),
        b(4, menus=[], dock="right", menuVar=""), b(5, dock="left", menuVar="g1"), b(6, menuVar="g2"), b(7, menus=[{"title": "Rien"}], menuVar="tours"),
        b(8, menus=[*lignes(199), {"id": "dernier", "items": [{"id": "trop"}, {"sep": True}]}, {"id": "encore"}]),
        {"global": "g1", "x": 1, "y": 2}, {"id": "c1", "kind": "frame", "menus": [1], "dock": "top", "menuVar": "rien"}, {"var": "vu", "menus": "x", "dock": "top", "menuVar": 4},
    ]
    d = globales(projet(tmp_path, {"Main": (noeuds, fils, variables, elements)}),
                 [{"id": "g1", "name": "consigne", "type": "string", "default": ""}, {"id": "g2", "name": "autre", "type": "string", "default": ""}])
    brut = json.loads(fichier(d, "Main"))
    with Server(workspace=str(tmp_path)) as srv:
        lus = relu(srv, "Main")
    assert [it.pop("name", None) for it in lus] == [*(f"Menu{k}" for k in range(1, 9)), None, "Cadre1", None]
    attendus = [
        b(1, menus=gardes, menuVar="choix"), b(2, menus=lignes(200), dock="bottom"), b(3), b(4, dock="right"), b(5, dock="left", menuVar="g1"), b(6), b(7, menuVar="tours"),
        b(8, menus=[*lignes(199), {"id": "dernier"}]), *elements[8:],                                              # « g2 » n'est pas posée ; 199 lignes et une, la deux-centième
    ]
    assert lus == attendus, [(a, b_) for a, b_ in zip(lus, attendus) if a != b_]
    assert dans_l_editeur(brut) == lus                                             # l'éditeur lit le même fichier de même
    assert json.loads(fichier(d, "Main"))["format"] == 49


def test_une_barre_dans_un_conteneur(tmp_path):
    """Une barre de menus se pose dans un panneau, ou sur un onglet, comme tout élément ; elle ne contient rien : ce qui se
    dit dedans revient sur la feuille. Des onglets et une barre peuvent dire la même variable."""
    onglets = {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 340, "y": 40, "w": 260, "h": 200, "pages": [{"id": "un"}, {"id": "deux"}], "pageVar": "choix"}
    elements = [
        ELEMENTS[0], {**COTE, "id": "d1"}, onglets,
        {"id": "d4", "kind": "menu", "name": "Menu1", "in": "d2", "page": "deux", "x": 0, "y": 0, "w": 258, "h": 30, "menus": [{"id": "un"}], "menuVar": "choix"},
        {"id": "d5", "kind": "menu", "name": "Menu3", "in": "d2", "page": "ailleurs"}, {"var": "vu", "in": "d1", "x": 5, "y": 6},
        {"id": "d6", "kind": "text", "name": "Texte1", "in": "d4", "page": "deux", "text": "Dehors"},
    ]
    d = projet(tmp_path, {"Main": redit(elements)})
    brut = json.loads(fichier(d, "Main"))
    with Server(workspace=str(tmp_path)) as srv:
        lus = relu(srv, "Main")
    assert lus == [*elements[:4], {"id": "d5", "kind": "menu", "name": "Menu3", "in": "d2"}, {"var": "vu", "x": 5, "y": 6}, {"id": "d6", "kind": "text", "name": "Texte1", "text": "Dehors"}]
    assert dans_l_editeur(brut) == lus


# --- le programme -------------------------------------------------------------------------------------------------------------

def test_le_programme_la_porte_a_sa_page(tmp_path):
    """Le programme dont cette face-avant est l'IHM en porte les barres à sa page telles que le cœur les a lues
    (panel.json) : c'est elle qui déroule leurs menus — aucun module de plus pour cela. La variable de l'article choisi, une
    locale posée en commande, est de celles que la fenêtre règle, même retirée de la feuille. Le VI se compile et s'exécute
    comme avant, seul ou dans son programme."""
    d = projet(tmp_path, {"Main": redit()}, nom="Menus")
    avec_ihm(d, {"on": True, "title": "Menus", "zone": ZONE, "stop": "arreter"})
    assert cli("gen", d)[0] == 0
    panel = panel_de(genere(d, "main.cpp"))
    assert panel["items"] == ELEMENTS
    assert re.findall(r"^// (\S+)$", genere(d, "fl_ihm_page.cpp"), re.M) == PAGE     # les fichiers de la page : ceux d'avant
    # Le même VI sans ses barres : le même C++, à ce que la page en dit près.
    sans = projet(tmp_path / "sans", {"Main": redit([e for e in ELEMENTS if e.get("kind") != "menu"])}, nom="Menus")
    avec_ihm(sans, {"on": True, "title": "Menus", "zone": ZONE, "stop": "arreter"})
    assert cli("gen", sans)[0] == 0 and genere(sans, "face_Main.cpp") == genere(d, "face_Main.cpp") and genere(sans, "face_Main.h") == genere(d, "face_Main.h")
    code, out = cli("run", d, "--sans-ihm", "--", "--arreter=true")
    assert code == 0 and program_output(out) == ["vu = ", "tours = 1"], out
    code, out = cli("run", d, "--face", "Main", "--", "--arreter=true")
    assert code == 0 and program_output(out) == ["vu = ", "tours = 1"], out


def test_le_choix_arrive_au_diagramme(tmp_path, lance):  # noqa: F811
    """Choisir un article règle la variable de la barre, comme un champ réglerait une commande. Le programme joué ici sans
    fenêtre : chaque nom écrit dans « choix », que la feuille ne montre pas, est ce que le diagramme y lit au tour suivant."""
    d = projet(tmp_path, {"Main": redit()}, nom="Menus")
    avec_ihm(d, {"on": True, "title": "Menus", "zone": ZONE, "stop": "arreter"})
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("choix") == "" and p.valeurs.get("vu") == "")
    for article in ("ouvrir", "aide", "plus"):
        assert i.regle("choix", article) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("vu") == article)
    assert i.regle("arreter", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties)["vu"] == "plus", i.sorties


def test_chaque_choix_est_un_evenement(tmp_path, lance):  # noqa: F811
    """Une structure d'événements reçoit chaque article choisi : c'est une « valeur changée » de la variable de la barre,
    une par choix, et deux quand on choisit deux fois de suite le même. Le diagramme, qui attend sans délai, n'a rien à
    relire ni à vider."""
    choisi = plus_un("reçus", 1)
    E = structure([
        cadre([change("choix")], [*choisi[0], wr("wa", "article", 240, 120), wr("wv", "venu", 240, 180)],
              [*choisi[1], wire(20, ("E", "value"), ("wa", "in")), wire(21, ("E", "source"), ("wv", "in"))]),
        cadre([change("arreter"), FERMEE], *fin(2)),
    ])
    variables = [var("arreter", "arrêter", "bool", "in", False), var("choix", "choix", "string", "local", ""), var("reçus", "reçus", "i32", "out", 0),
                 var("article", "article", "string", "out", ""), var("venu", "venu", "string", "out", "")]
    d = projet(tmp_path, {"Main": ([tourne([E], [])], [], variables, [BARRE, ELEMENTS[3], {"var": "article", "x": 20, "y": 60}])}, nom="Menus")
    avec_ihm(d, {"on": True, "title": "Menus", "zone": ZONE, "stop": "arreter"})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("choix") == "")                                # la locale est là quand le diagramme part
    for nieme, article in enumerate(("ouvrir", "quitter", "quitter", "aide"), 1):
        assert i.regle("choix", article) == (200, PRIS)
        i.attend(lambda p: p.valeurs.get("reçus") == nieme and p.valeurs.get("article") == article)
    assert i.valeurs["venu"] == "choix"
    assert i.regle("arreter", True) == (200, PRIS)
    i.attend(lambda p: p.fini)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties)["reçus"] == "4", i.sorties


# --- la place d'une barre -----------------------------------------------------------------------------------------------------

def test_la_piece_d_une_barre():
    """La pièce d'où une barre se colle à son bord (eachBarRoom, web/js/sheet.js) : la fenêtre du programme est une zone de
    la feuille, qui ne part pas de son coin — la barre s'y colle là où elle est, et la suivante à côté d'elle. Une
    face-avant qui n'est pas l'IHM du programme n'a pas de bord : la barre y reste où elle est, sans pièce, et ne prend
    rien aux autres — celle d'un panneau a la sienne."""
    script = """
import { dockedRect, isDocked, eachBarRoom } from './web/js/sheet.js';
const [barres, pieces] = JSON.parse(process.argv[1]);
const vues = [];
eachBarRoom(barres, (b) => pieces[b.in || ''], (a, b) => a.in === b.in, (barre, piece) => {
  vues.push([barre.id, piece && Object.values(piece), piece && Object.values(dockedRect(barre, piece))]);
  return !!piece && isDocked(barre, piece);
});
process.stdout.write(JSON.stringify(vues));
"""
    b = lambda nom, bord, x, y, w, h, **k: {"id": nom, "kind": "menu", "dock": bord, "x": x, "y": y, "w": w, "h": h, **k}             # noqa: E731
    barres = [b("haut", "top", 300, 40, 660, 30), b("gauche", "left", 300, 70, 160, 350), b("dedans", "bottom", 0, 0, 200, 30, **{"in": "p"})]
    assert node(script, [barres, {"": {"x": 300, "y": 40, "w": 660, "h": 380}, "p": {"w": 258, "h": 171}}]) == [
        ["haut", [300, 40, 660, 380], [300, 40, 660, 30]], ["gauche", [300, 70, 660, 350], [300, 70, 160, 350]], ["dedans", [0, 0, 258, 171], [0, 141, 258, 30]]]
    assert node(script, [barres, {"": None, "p": {"w": 258, "h": 171}}]) == [["haut", None, None], ["gauche", None, None], ["dedans", [0, 0, 258, 171], [0, 141, 258, 30]]]
