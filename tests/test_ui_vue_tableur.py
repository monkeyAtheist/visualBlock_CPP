"""Un tableur, à l'écran. Dans la fenêtre du programme, jouée par Chromium : ce qu'il dessine d'un tableau de clusters,
d'une grille, d'un dictionnaire — ses titres, ses rangs, une valeur par case, et rien que les lignes qu'on voit — ; la
saisie, au clavier comme dans un tableur ; les lignes et les colonnes qu'on ajoute, qu'on retire et qu'on déplace ; ce
qu'on choisit, à la souris et au clavier ; copier et coller ; les colonnes que règle sa fiche ; un tableau que le
programme change pendant une saisie ; un long tableau ; une fenêtre mise à l'échelle ; un onglet caché.

Puis dans l'éditeur, onglet « IHM » : la palette, la fiche et ses colonnes, « Aperçu », la page reprise à la main ;
la face-avant d'un VI, avant, pendant et après son exécution ; l'aide ; l'exemple DemoVueTableur.

Ce que calcule le tableur sans la page est dans tests/editeur.test.mjs ; ce que le cœur en lit et ce que le programme en
reçoit, dans tests/test_vue_tableur.py ; l'arbre, dans tests/test_ui_vue_arbre.py.

    python3 -m pytest tests/test_ui_vue_tableur.py
"""
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

from harness import chromium_des_essais
from test_core import cli
from test_ihm_transport import Ihm
from test_ui import app, browser  # noqa: F401
from test_ui_face_avant import ecrit, face, modifier
from test_ui_face_conteneurs import boite, champ, elements, options, prend
from test_ui_face_conteneurs import regle as regle_la_face
from test_ui_ihm import voit
from test_ui_vue_apercu import apercu, journal
from test_ui_vue_apercu import ligne as ligne_simulee
from test_ui_vue_arbre import ligne as branche
from test_ui_vue_arbre import lu as arbre_lu
from test_ui_vue_dessinee import (
    canevas, choisit, choix_de, dessine_dans, enregistre, fiche, fiche_lue, fiche_refaite, pose, regle, sur_le_disque, verifie_le_projet,
)
from test_ui_vue_dessinee import ouvre_la_vue as ouvre_l_onglet
from test_ui_vue_ecrans import aide_de
from test_ui_vue_style import fichier
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_tableur import ELEMENTS, EXEMPLE, TYPES, VOIES, modele, releve, tableurs

# Les colonnes que la fiche de « lues » règle : l'état d'abord, sous un autre titre ; la valeur à deux décimales, étroite ;
# l'origine, qu'on ne voit pas ; les autres suivent.
COLONNES = [{"id": "act", "title": "En service"}, {"id": "val", "w": 60, "digits": 2}, {"id": "or", "hidden": True}]
# La fenêtre d'essai : celle de tests/test_vue_tableur.py ; « lues » règle ses colonnes, sans rang, une ligne sur deux rayée ;
# « grille » ne montre pas de titres ; un tableur dont on ne peut pas changer le nombre de lignes ; un autre, grisé.
FENETRE = [{**e, **({"cols": COLONNES, "rowNums": False, "stripes": True} if e["id"] == "lues" else {})} for e in ELEMENTS if e["id"] not in ("plan", "suivi")] + [
    {"id": "fixe", "kind": "table", "var": "mots", "x": 500, "y": 10, "w": 240, "h": 90, "addRows": False, "head": False},
    {"id": "gris", "kind": "table", "var": "mots", "x": 500, "y": 110, "w": 240, "h": 90, "dimmed": True},
    {"id": "fin", "kind": "table", "var": "luchemins", "x": 500, "y": 340, "w": 240, "h": 120, "follow": True},
]


class Programmes:
    """Les programmes à tableur de ces essais, chacun compilé la première fois qu'un essai le demande."""

    VUES = {
        "Releve": lambda racine: tableurs(racine, FENETRE, nom="Releve"),
        "Echelle": lambda racine: tableurs(racine, FENETRE, nom="Echelle", window={"fit": "scale"}),
        "Onglets": lambda racine: tableurs(racine, [
            {"id": "vues", "kind": "tabs", "x": 10, "y": 10, "w": 500, "h": 300, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
            {"id": "voies", "kind": "table", "var": "voies", "in": "vues", "page": "deux", "x": 10, "y": 10, "w": 460, "h": 200}, ELEMENTS[-1]], nom="Onglets"),
    }

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = self.VUES[nom](self.racine)
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]

    def exemple(self):
        """DemoVueTableur, tel qu'il est livré."""
        nom = os.path.basename(EXEMPLE)
        if nom not in self.faits:
            d = os.path.join(self.racine, nom)
            shutil.copytree(EXEMPLE, d)
            code, out = cli("build", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("tableurs"))


# Un tableur qu'on vient de refaire se dessine quand la page le met en place (ResizeObserver) : on le lit après cette image.
LU = """async (boite) => { await new Promise((f) => requestAnimationFrame(() => setTimeout(f, 0)));
    const g = boite.querySelector('.fe-table');
    const par = (nom) => (a, b) => a.dataset[nom] - b.dataset[nom];
    return { titres: [...g.querySelectorAll('.ft-th')].sort(par('c')).map((n) => n.querySelector('.ft-title').textContent + (n.classList.contains('picked') ? ' ■' : '')), rangs: [...g.querySelectorAll('.ft-num')].map((n) => n.textContent),
             lignes: [...g.querySelectorAll('.ft-row')].sort(par('r')).map((l) => [...l.querySelectorAll('.ft-td')].sort(par('c')).map((c) => {
               const coche = c.querySelector('.ft-check'); return coche ? (coche.hidden ? null : coche.classList.contains('on')) : c.textContent; })),
             pied: [...g.querySelectorAll('.ft-foot > *')].map((n) => n.textContent) }; }"""
CHOIX = """(selecteur) => { const g = document.querySelector(`${selecteur} .fe-table`); const case_ = (c) => `${c.dataset.r}.${c.dataset.c}`;
    return { choisies: [...g.querySelectorAll('.ft-td.sel')].map(case_).sort(), la: [...g.querySelectorAll('.ft-td.cur')].map(case_).join(), clavier: document.activeElement === g }; }"""


def lu(page, nom):
    """Ce que montre un tableur, lu en une fois : ses titres — « ■ », dans un éditeur : la colonne que règle la fiche —, ses
    rangs, ses cases — vrai ou faux pour une case à cocher, rien pour celle qu'une ligne trop courte n'a pas —, et ce qui
    suit la dernière ligne."""
    return page.locator("#" + nom).evaluate(LU)


def lignes(page, nom):
    return lu(page, nom)["lignes"]


def choix(page, nom):
    """Ce qu'on a choisi : les cases (« ligne.colonne »), celle où est le repère, et si le tableur a le clavier."""
    return page.evaluate(CHOIX, "#" + nom)


def case(page, nom, r, c):
    return page.locator(f'#{nom} .ft-row[data-r="{r}"] .ft-td[data-c="{c}"]')


def titre(page, nom, c):
    return page.locator(f'#{nom} .ft-th[data-c="{c}"]')


def saisie(page):
    """La saisie ouverte : [sa balise, ce qu'elle contient, refusée ?], ou rien."""
    return page.evaluate("(() => { const e = document.querySelector('.ft-edit'); return e && [e.tagName, e.value, e.classList.contains('invalid')]; })()")


def tape(page, *touches):
    """Des touches, l'une après l'autre : un nom de touche entre « < » et « > », sinon un texte."""
    for t in touches:
        page.keyboard.press(t[1:-1]) if t.startswith("<") else page.keyboard.type(t)


def attend(i, ident, valeur):
    """Attend que le diagramme ait lu et recopié ce que la fenêtre a réglé."""
    voit(i, lambda p: p.valeurs.get("lu" + ident) == valeur)


def ouvre(programmes, fenetre, nom="Releve", voies=VOIES, **options):  # noqa: F811
    """La fenêtre d'essai, une fois que le diagramme a lu les voies qu'on lui donne par la page."""
    i, page, problemes = fenetre(programmes[nom], largeur=options.pop("largeur", 760), hauteur=options.pop("hauteur", 520), **options)
    expect(page.locator("#voies .fe-table")).to_have_count(1)
    if voies:
        page.evaluate("(v) => filaire.ecrire('voies', v)", voies)
        page.evaluate("(n) => essai.jusqua('voies lu', (v) => v.length === n)", len(voies))
        expect(page.locator("#voies .ft-row")).to_have_count(len(voies))
    return i, page, problemes


CASES = [["Moteur", "12.5", True, "Auto", "1", "{x: 1, y: 2}"], ["Pompe", "-3.25", False, "Manuel", "2", "{x: 0, y: 0}"], ["Vanne", "1000", True, "Arrêt", "3", "{x: 5, y: -1}"]]
TITRES = ["nom", "valeur", "active", "mode", "rang", "origine"]


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_la_fenetre_dessine_un_tableur(programmes, fenetre):  # noqa: F811
    """Un tableau de clusters : une colonne par champ, sous son nom ; une ligne par élément, son rang devant, à partir de 0 ;
    une case à cocher pour un booléen, le nom d'une énumération, un cluster du cluster sur une ligne. Une grille : ses
    colonnes par leur rang ; un tableau : une colonne, « Valeur » ; un dictionnaire : ses clés, puis ses valeurs, sans
    rang. Une commande a de quoi ajouter une ligne, une colonne ; un indicateur, non : vide, il le dit. La fiche règle ses
    colonnes : leur ordre, leur titre, leur largeur, leurs décimales, celles qu'on ne voit pas ; pas de rang, pas de
    titres. Les nombres se rangent à droite, titre compris."""
    i, page, _ = ouvre(programmes, fenetre, voies=None)
    assert lu(page, "voies") == {"titres": TITRES, "rangs": [], "lignes": [], "pied": ["+ Ligne", "tableau vide"]}
    assert lu(page, "lues") == {"titres": ["En service", "valeur", "nom", "mode", "rang"], "rangs": [], "lignes": [], "pied": ["tableau vide"]}
    page.evaluate("(v) => filaire.ecrire('voies', v)", VOIES)
    expect(page.locator("#lues .ft-row")).to_have_count(3)
    assert lu(page, "voies") == {"titres": TITRES, "rangs": ["0", "1", "2"], "lignes": CASES, "pied": ["+ Ligne"]}
    assert lu(page, "lues") == {"titres": ["En service", "valeur", "nom", "mode", "rang"], "rangs": [], "pied": [],
                                "lignes": [[True, "12.50", "Moteur", "Auto", "1"], [False, "-3.25", "Pompe", "Manuel", "2"], [True, "1000.00", "Vanne", "Arrêt", "3"]]}
    assert lu(page, "grille") == {"titres": ["0", "1", "2"], "rangs": ["0", "1"], "lignes": [["1", "2", "3"], ["4", "5.5", "6"]], "pied": ["+ Ligne"]}
    assert lu(page, "seuils") == {"titres": ["Clé", "Valeur"], "rangs": [], "lignes": [["bas", "1"], ["haut", "9.5"]], "pied": ["+ Clé"]}
    assert lu(page, "fixe") == {"titres": [], "rangs": ["0", "1"], "lignes": [["un"], ["deux"]], "pied": []}
    # Ce qu'un lecteur d'écran en sait.
    dit = page.evaluate("""() => { const g = document.querySelector('#voies .fe-table'), i = document.querySelector('#lues .fe-table'); const de = (n, ...a) => a.map((x) => n.getAttribute(x));
        return { grille: de(g, 'role', 'aria-label', 'aria-rowcount', 'aria-colcount', 'aria-readonly', 'tabindex'), indicateur: de(i, 'aria-readonly', 'aria-colcount'),
                 titre: de(g.querySelector('.ft-th[data-c="1"]'), 'role', 'aria-colindex'), ligne: de(g.querySelector('.ft-row[data-r="1"]'), 'role', 'aria-rowindex'),
                 rang: g.querySelector('.ft-num').getAttribute('role'), case: de(g.querySelector('.ft-row[data-r="1"] .ft-td[data-c="1"]'), 'role', 'aria-colindex', 'aria-selected'),
                 coche: de(g.querySelector('.ft-row[data-r="1"] .ft-check'), 'role', 'aria-checked') }; }""")
    assert dit == {"grille": ["grid", "voies", "4", "6", None, "0"], "indicateur": ["true", "5"], "titre": ["columnheader", "2"], "ligne": ["row", "3"], "rang": "rowheader",
                   "case": ["gridcell", "2", "false"], "coche": ["checkbox", "false"]}
    # Ses mesures : 24 px par ligne, titres compris ; 32 px pour les rangs, 24 pour la croix ; la colonne réglée à 60 px ;
    # les autres se partagent ce qui reste, au pixel près.
    mesures = page.evaluate("""() => { const de = (s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
        const g = document.querySelector('#lues .fe-table'); const pris = [...g.querySelectorAll('.ft-row[data-r="0"] .ft-td')].map((c) => c.offsetWidth);
        return { titres: de('#voies .ft-head')[3], ligne: de('#voies .ft-row')[3], rang: de('#voies .ft-num')[2], croix: de('#voies .ft-del')[2], pas: de('#voies .ft-row[data-r="1"]')[1] - de('#voies .ft-row[data-r="0"]')[1],
                 valeur: g.querySelector('.ft-th[data-c="1"]').offsetWidth, reste: g.clientWidth - pris.reduce((a, b) => a + b, 0) }; }""")
    assert mesures == {"titres": 24, "ligne": 24, "rang": 32, "croix": 24, "pas": 24, "valeur": 60, "reste": 0}
    cote = page.evaluate("[...document.querySelectorAll('#voies .ft-th')].map((t) => [getComputedStyle(t).textAlign, getComputedStyle(document.querySelector(`#voies .ft-row .ft-td[data-c=\"${t.dataset.c}\"]`)).textAlign])")
    assert cote == [["start", "start"], ["right", "right"], ["center", "center"], ["start", "start"], ["right", "right"], ["start", "start"]]
    # Une ligne sur deux est rayée là où la fiche le demande, et là seulement.
    fond = lambda nom: page.evaluate("(n) => [0, 1].map((r) => getComputedStyle(document.querySelector(`#${n} .ft-row[data-r=\"${r}\"]`)).backgroundColor)", nom)  # noqa: E731
    assert fond("lues")[0] != fond("lues")[1] and fond("voies")[0] == fond("voies")[1]
    # Son libellé reste entier, aussi long que soit le tableau.
    page.evaluate("filaire.ecrire('mots', Array.from({ length: 300 }, (_, k) => 'mot ' + k))")
    expect(page.locator('#gris .ft-row[data-r="3"]')).to_have_count(1)
    assert page.evaluate("(() => { const l = document.querySelector('#gris .fe-label'); return [l.scrollHeight <= l.clientHeight, l.clientHeight >= 14, document.querySelector('#gris .fe-table').getBoundingClientRect().bottom <= document.querySelector('#gris').getBoundingClientRect().bottom]; })()") == [True, True, True]


def test_saisir_dans_une_case(programmes, fenetre):  # noqa: F811
    """Comme dans un tableur : taper sur une case remplace ce qu'elle dit ; Entrée valide et descend, Tab valide et va à
    droite, Échap abandonne. Entrée, F2 ou un double-clic l'ouvrent avec ce qu'elle dit. La virgule vaut le point. Ce qui
    ne convient pas reste ouvert, marqué, avec de quoi le corriger. Espace, ou un clic, coche ; une énumération se choisit
    dans une liste, où chaque flèche change la valeur sans la valider, comme les lettres ; choisie à la souris, elle vaut
    aussitôt. Une case vide se règle comme une autre. Le diagramme reçoit la valeur entière, à chaque fois."""
    i, page, _ = ouvre(programmes, fenetre)
    # Taper remplace ; Entrée descend.
    case(page, "voies", 0, 0).click()
    tape(page, "Turbine", "<Enter>")
    expect(case(page, "voies", 0, 0)).to_have_text("Turbine")
    assert choix(page, "voies") == {"choisies": ["1.0"], "la": "1.0", "clavier": True} and saisie(page) is None
    # Entrée ouvre avec le texte, le curseur au bout ; Tab va à droite ; la virgule.
    tape(page, "<Enter>", "<End>", " 2")
    assert saisie(page) == ["TEXTAREA", "Pompe 2", False]
    tape(page, "<Tab>", "7,5", "<Tab>")
    assert choix(page, "voies")["la"] == "1.2" and lignes(page, "voies")[1] == ["Pompe 2", "7.5", False, "Manuel", "2", "{x: 0, y: 0}"]
    # Une case à cocher : espace, puis un clic sur la coche ; un clic à côté la choisit seulement.
    tape(page, "<Space>")
    assert lignes(page, "voies")[1][2] is True
    tape(page, "f")                                               # une lettre n'y fait rien
    assert lignes(page, "voies")[1][2] is True and saisie(page) is None
    case(page, "voies", 2, 2).locator(".ft-check").click()
    assert lignes(page, "voies")[2][2] is False
    case(page, "voies", 0, 2).click(position={"x": 3, "y": 3})
    assert lignes(page, "voies")[0][2] is True and choix(page, "voies")["la"] == "0.2"
    # Une énumération, au clavier : la liste s'ouvre, les flèches y choisissent, Entrée valide ; Échap laisse tout.
    case(page, "voies", 2, 3).click()
    tape(page, "<F2>", "<ArrowDown>")
    assert saisie(page) == ["SELECT", "m1", False]
    tape(page, "<ArrowDown>")
    assert saisie(page) == ["SELECT", "m2", False] and lignes(page, "voies")[2][3] == "Arrêt"
    tape(page, "<Enter>")
    assert lignes(page, "voies")[2][3] == "Auto" and saisie(page) is None
    case(page, "voies", 0, 3).click()
    tape(page, "m")
    assert saisie(page) == ["SELECT", "m1", False]
    tape(page, "<Escape>")
    assert lignes(page, "voies")[0][3] == "Auto" and choix(page, "voies") == {"choisies": ["0.3"], "la": "0.3", "clavier": True}
    # À la souris : le choix vaut aussitôt.
    case(page, "voies", 1, 3).dblclick()
    page.locator("#voies .ft-edit").select_option("Arrêt")
    assert saisie(page) is None and lignes(page, "voies")[1][3] == "Arrêt"
    # Ce qui ne convient pas : la saisie reste, marquée ; une autre touche lève la marque ; Échap l'abandonne.
    case(page, "voies", 0, 4).dblclick()
    tape(page, "abc", "<Enter>")
    assert saisie(page) == ["TEXTAREA", "abc", True] and page.locator(".ft-edit").get_attribute("title") == "Un nombre."
    tape(page, "<Backspace>")
    assert saisie(page) == ["TEXTAREA", "ab", False]
    tape(page, "<Escape>")
    assert saisie(page) is None and lignes(page, "voies")[0][4] == "1"
    # Quitter la saisie d'un clic ailleurs la valide ; ce qui ne convient pas est alors abandonné.
    case(page, "voies", 0, 1).dblclick()
    tape(page, "1e3")
    case(page, "voies", 1, 1).click()
    assert lignes(page, "voies")[0][1] == "1000"
    tape(page, "rien")
    page.locator("#seuils .ft-corner, #seuils .ft-head").first.click()
    assert saisie(page) is None and lignes(page, "voies")[1][1] == "7.5"
    # Un cluster du cluster se montre et ne se règle pas.
    case(page, "voies", 0, 5).dblclick()
    tape(page, "x")
    assert saisie(page) is None
    expect(case(page, "voies", 0, 5)).to_have_text("{x: 1, y: 2}")
    voulu = [{"nom": "Turbine", "val": 1000, "act": True, "mode": 2, "rang": 1, "or": {"x": 1, "y": 2}}, {"nom": "Pompe 2", "val": 7.5, "act": True, "mode": 0, "rang": 2, "or": {"x": 0, "y": 0}},
             {"nom": "Vanne", "val": 1000, "act": False, "mode": 2, "rang": 3, "or": {"x": 5, "y": -1}}]
    attend(i, "voies", voulu)
    # Une case vide d'un tableau de textes ; un texte de plusieurs lignes (Alt+Entrée), que la case dit sur une.
    page.locator("#chemins .ft-add").click()
    assert lu(page, "chemins")["lignes"] == [[""]] and choix(page, "chemins") == {"choisies": ["0.0"], "la": "0.0", "clavier": True}
    tape(page, "Four", "<Alt+Enter>", "Zone 1", "<Enter>")
    assert lignes(page, "chemins") == [["Four ↵ Zone 1"]]
    attend(i, "chemins", ["Four\nZone 1"])
    # Les flèches, quand on vient de commencer à taper, valident et se déplacent ; dans une saisie ouverte, elles vont dans le texte.
    case(page, "grille", 0, 0).click()
    tape(page, "7", "<ArrowRight>", "8", "<ArrowDown>")
    assert lignes(page, "grille") == [["7", "8", "3"], ["4", "5.5", "6"]] and choix(page, "grille")["la"] == "1.1"
    tape(page, "<F2>", "<ArrowLeft>")
    assert saisie(page)[1] == "5.5"
    tape(page, "<Escape>")
    attend(i, "grille", [[7, 8, 3], [4, 5.5, 6]])


def test_des_lignes_et_des_colonnes(programmes, fenetre):  # noqa: F811
    """« + Ligne » ajoute une ligne à la fin, aux valeurs de départ du type, et la choisit ; Tab, au bout de la dernière
    ligne, aussi ; Inser en met une au-dessus ; Ctrl+Suppr, ou la croix, la retire ; Alt et une flèche la déplacent. Suppr
    rend leur valeur de départ aux cases. Une grille a de même ses colonnes : « + », et leur croix. Un dictionnaire ajoute
    une clé, dont on saisit aussitôt le nom : ses clés se rangent, et ne servent qu'une fois. Un tableur dont la fiche
    fixe les lignes n'en ajoute ni n'en retire."""
    i, page, _ = ouvre(programmes, fenetre)
    neuve = ["voie", "0", True, "Arrêt", "0", "{x: 0, y: 0}"]
    noms = lambda: [x[0] for x in lignes(page, "voies")]  # noqa: E731
    page.locator("#voies .ft-add").click()
    assert lignes(page, "voies") == CASES + [neuve] and choix(page, "voies")["la"] == "3.0"
    # Tab, tout au bout : l'origine ne se saisit pas, le rang est la dernière case qui se règle.
    case(page, "voies", 3, 4).click()
    tape(page, "9", "<Tab>")
    assert choix(page, "voies")["la"] == "3.5"
    tape(page, "<Home>")                                          # la première colonne revient en vue
    page.locator("#chemins .ft-add").click()
    tape(page, "un", "<Tab>", "deux", "<Tab>")
    assert lignes(page, "chemins") == [["un"], ["deux"], [""]] and choix(page, "chemins")["la"] == "2.0"
    # Inser, Suppr, Ctrl+Suppr, la croix, Alt et une flèche.
    case(page, "voies", 1, 0).click()
    tape(page, "<Insert>")
    assert noms() == ["Moteur", "voie", "Pompe", "Vanne", "voie"] and choix(page, "voies")["la"] == "1.0"
    tape(page, "<Delete>")
    assert noms() == ["Moteur", "", "Pompe", "Vanne", "voie"]                        # la case, pas la ligne : la valeur de départ d'un texte est vide
    tape(page, "<Control+Delete>")
    assert noms() == ["Moteur", "Pompe", "Vanne", "voie"] and choix(page, "voies")["la"] == "1.0"
    tape(page, "<Alt+ArrowUp>")
    assert noms() == ["Pompe", "Moteur", "Vanne", "voie"] and choix(page, "voies")["la"] == "0.0"
    tape(page, "<Alt+ArrowUp>")
    assert noms() == ["Pompe", "Moteur", "Vanne", "voie"]                            # déjà en haut
    page.locator('#voies .ft-row[data-r="2"]').hover()
    page.locator('#voies .ft-row[data-r="2"] .ft-del').click()
    assert noms() == ["Pompe", "Moteur", "voie"]
    voit(i, lambda p: [v["nom"] for v in p.valeurs.get("luvoies", [])] == ["Pompe", "Moteur", "voie"])
    # Une grille : une colonne de plus, une de moins.
    page.locator("#grille .ft-newcol").click()
    attend(i, "grille", [[1, 2, 3, 0], [4, 5.5, 6, 0]])
    titre(page, "grille", 1).hover()
    titre(page, "grille", 1).locator(".ft-delcol").click()
    attend(i, "grille", [[1, 3, 0], [4, 6, 0]])
    titre(page, "grille", 0).locator(".ft-title").click()
    tape(page, "<Control+Delete>")
    attend(i, "grille", [[3, 0], [6, 0]])
    # Un dictionnaire.
    page.locator("#seuils .ft-add").click()
    assert saisie(page) == ["TEXTAREA", "clé", False]
    tape(page, "milieu", "<Tab>", "4,2", "<Enter>")
    assert lignes(page, "seuils") == [["bas", "1"], ["haut", "9.5"], ["milieu", "4.2"]]
    # Tab, au bout de la dernière valeur, ajoute une clé du même geste ; Échap la laisse sous le nom qu'elle a reçu.
    case(page, "seuils", 2, 1).click()
    tape(page, "5", "<Tab>")
    assert saisie(page) == ["TEXTAREA", "clé", False] and lignes(page, "seuils") == [["bas", "1"], ["clé", "0"], ["haut", "9.5"], ["milieu", "5"]]
    attend(i, "seuils", {"bas": 1, "clé": 0, "haut": 9.5, "milieu": 5})
    assert saisie(page) == ["TEXTAREA", "clé", False]
    tape(page, "<Escape>", "<Control+Delete>")
    assert lignes(page, "seuils") == [["bas", "1"], ["haut", "9.5"], ["milieu", "5"]]
    case(page, "seuils", 0, 0).dblclick()
    tape(page, "haut", "<Enter>")
    assert saisie(page) == ["TEXTAREA", "haut", True] and page.locator(".ft-edit").get_attribute("title") == "Cette clé sert déjà."
    tape(page, "<Control+a>", "zéro", "<Enter>")
    assert lignes(page, "seuils") == [["haut", "9.5"], ["milieu", "5"], ["zéro", "1"]]
    attend(i, "seuils", {"haut": 9.5, "milieu": 5, "zéro": 1})
    # Des lignes fixes : rien n'en ajoute, rien n'en retire ; les cases se règlent.
    assert page.locator("#fixe :is(.ft-add, .ft-del)").count() == 0
    case(page, "fixe", 1, 0).click()
    tape(page, "<Insert>", "<Control+Delete>", "<Alt+ArrowUp>", "DEUX", "<Tab>")
    assert lignes(page, "fixe") == [["un"], ["DEUX"]] and choix(page, "fixe")["la"] == "1.0"
    attend(i, "mots", ["un", "DEUX"])
    # Un tableur grisé montre, et ne se règle pas : ni souris, ni clavier.
    expect(case(page, "gris", 1, 0)).to_have_text("DEUX")
    assert page.evaluate("document.querySelector('#gris .fe').inert") is True


def test_choisir_des_cases(programmes, fenetre):  # noqa: F811
    """Un clic choisit une case ; tirer, Maj et un clic, Maj et une flèche étendent le choix ; un rang, un titre choisissent
    leur ligne, leur colonne ; le coin et Ctrl+A, tout. Les flèches s'arrêtent aux bords, Ctrl et une flèche y mènent,
    comme Origine, Fin, Page précédente et Page suivante. Ce qu'on a choisi reste en vue, et reste choisi quand le
    programme change le tableau. Un indicateur se parcourt de même, et ne se règle pas."""
    i, page, _ = ouvre(programmes, fenetre)
    colonnes = lambda r, *cs: [f"{r}.{c}" for c in cs]  # noqa: E731
    case(page, "voies", 1, 1).click()
    assert choix(page, "voies") == {"choisies": ["1.1"], "la": "1.1", "clavier": True}
    case(page, "voies", 2, 2).click(modifiers=["Shift"], position={"x": 3, "y": 3})
    assert choix(page, "voies") == {"choisies": ["1.1", "1.2", "2.1", "2.2"], "la": "1.1", "clavier": True}
    tape(page, "<Shift+ArrowUp>", "<Shift+ArrowUp>", "<Shift+ArrowLeft>")
    assert choix(page, "voies")["choisies"] == ["0.1", "1.1"]
    tape(page, "<Escape>")
    assert choix(page, "voies")["choisies"] == ["1.1"]
    # Tirer, des cases puis des rangs.
    milieu = lambda selecteur: page.locator(selecteur).evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")  # noqa: E731

    def tire(de, a):
        page.mouse.move(*milieu(de))
        page.mouse.down()
        page.mouse.move(*milieu(a), steps=4)
        page.mouse.up()

    tire('#voies .ft-row[data-r="0"] .ft-td[data-c="0"]', '#voies .ft-row[data-r="1"] .ft-td[data-c="1"]')
    assert choix(page, "voies") == {"choisies": ["0.0", "0.1", "1.0", "1.1"], "la": "0.0", "clavier": True}
    tire('#voies .ft-num[data-r="1"]', '#voies .ft-num[data-r="2"]')
    assert choix(page, "voies")["choisies"] == colonnes(1, *range(6)) + colonnes(2, *range(6))
    titre(page, "voies", 3).locator(".ft-title").click()
    assert choix(page, "voies")["choisies"] == ["0.3", "1.3", "2.3"]
    titre(page, "voies", 4).locator(".ft-title").click(modifiers=["Shift"])
    assert choix(page, "voies")["choisies"] == ["0.3", "0.4", "1.3", "1.4", "2.3", "2.4"]
    page.locator("#voies .ft-corner").click()
    assert len(choix(page, "voies")["choisies"]) == 18
    case(page, "voies", 1, 1).click()
    tape(page, "<Control+a>")
    assert len(choix(page, "voies")["choisies"]) == 18
    # Le repère, au clavier : il s'arrête aux bords.
    case(page, "voies", 1, 1).click()
    for touche, la in (("ArrowLeft", "1.0"), ("ArrowLeft", "1.0"), ("End", "1.5"), ("ArrowRight", "1.5"), ("Home", "1.0"), ("Control+ArrowDown", "2.0"), ("ArrowDown", "2.0"),
                       ("Control+ArrowRight", "2.5"), ("Control+ArrowUp", "0.5"), ("Control+Home", "0.0"), ("Control+End", "2.5"), ("PageUp", "0.5"), ("PageDown", "2.5")):
        page.keyboard.press(touche)
        assert choix(page, "voies")["la"] == la, touche
    # « origine », tout à droite, est venue en vue ; et le défilement suit le retour.
    assert page.evaluate("document.querySelector('#voies .fe-table').scrollLeft") > 0
    page.keyboard.press("Control+Home")
    assert page.evaluate("document.querySelector('#voies .fe-table').scrollLeft") == 0
    # Le programme change le tableau : ce qu'on avait choisi reste sur ce qui existe encore.
    case(page, "voies", 2, 1).click()
    page.evaluate("(v) => filaire.ecrire('voies', v)", VOIES[:2])
    expect(page.locator("#voies .ft-row")).to_have_count(2)
    expect(page.locator("#lues .ft-row")).to_have_count(2)
    assert choix(page, "voies") == {"choisies": ["1.1"], "la": "1.1", "clavier": True}
    # La touche Tab passe le tableur d'un pas ; il montre alors où est le repère. Un indicateur se parcourt aussi, et ne
    # se règle pas.
    page.locator("#lues .fe-table").focus()
    assert choix(page, "lues") == {"choisies": ["0.0"], "la": "0.0", "clavier": True}
    tape(page, "<ArrowRight>", "x", "<Delete>", "<Insert>", "<Enter>", "<Control+Delete>")
    assert saisie(page) is None and choix(page, "lues")["la"] == "0.1" and [x[2] for x in lignes(page, "lues")] == ["Moteur", "Pompe"]
    tape(page, "<Tab>")
    assert choix(page, "grille")["clavier"] is True
    attend(i, "grille", [[1, 2, 3], [4, 5.5, 6]])


@pytest.fixture
def presse_papiers(browser):  # noqa: F811
    """Une page qui a le droit de lire et d'écrire le presse-papiers, comme la fenêtre d'un programme après un geste."""
    def permet(page):
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    return permet


def test_copier_et_coller(programmes, fenetre, presse_papiers):  # noqa: F811
    """Ctrl+C met au presse-papiers ce qu'on a choisi, une ligne par ligne et une tabulation entre deux cases : un tableur
    ordinaire le lit, et Filaire lit le sien. Coller écrit à partir de la case où l'on est ; des lignes s'ajoutent s'il en
    faut. Une case qui ne prend pas ce qu'on y colle garde sa valeur, et le pied du tableur les compte. Ctrl+X copie, puis
    rend aux cases leur valeur de départ."""
    i, page, _ = ouvre(programmes, fenetre, avant=presse_papiers)
    papier = lambda: page.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n")  # noqa: E731
    mets = lambda texte: page.evaluate("(t) => navigator.clipboard.writeText(t)", texte)  # noqa: E731
    case(page, "voies", 0, 0).click()
    case(page, "voies", 1, 3).click(modifiers=["Shift"])
    tape(page, "<Control+c>")
    assert papier() == "Moteur\t12.5\tvrai\tAuto\nPompe\t-3.25\tfaux\tManuel"
    # Collé une ligne plus bas, puis au bout : le tableau grandit.
    case(page, "voies", 2, 0).click()
    tape(page, "<Control+v>")
    assert lignes(page, "voies") == CASES[:2] + [["Moteur", "12.5", True, "Auto", "3", "{x: 5, y: -1}"], ["Pompe", "-3.25", False, "Manuel", "0", "{x: 0, y: 0}"]]
    assert choix(page, "voies")["choisies"] == [f"{r}.{c}" for r in (2, 3) for c in range(4)]
    voit(i, lambda p: len(p.valeurs.get("luvoies", [])) == 4)
    # Ce qui ne convient pas : compté, un moment, au pied.
    mets("Four\tbeaucoup\toui\tArrêt\n« deux »\t1 234,5\tpeut-être\tEn panne")
    case(page, "voies", 0, 0).click()
    tape(page, "<Control+v>")
    assert lignes(page, "voies")[:2] == [["Four", "12.5", True, "Arrêt", "1", "{x: 1, y: 2}"], ["« deux »", "1234.5", False, "Manuel", "2", "{x: 0, y: 0}"]]
    expect(page.locator("#voies .ft-said")).to_have_text("3 cases n'ont pas pris ce qu'on y collait.")
    # Couper.
    case(page, "voies", 0, 0).click()
    case(page, "voies", 0, 1).click(modifiers=["Shift"])
    tape(page, "<Control+x>")
    assert papier() == "Four\t12.5" and lignes(page, "voies")[0] == ["", "0", True, "Arrêt", "1", "{x: 1, y: 2}"]
    # Une colonne copiée, collée dans un autre tableur ; celui dont les lignes sont fixes garde les siennes, et le dit.
    mets("trois\nquatre\ncinq")
    case(page, "fixe", 0, 0).click()
    tape(page, "<Control+v>")
    assert lignes(page, "fixe") == [["trois"], ["quatre"]]
    expect(page.locator("#fixe .ft-said")).to_have_text("1 ligne de trop : ce tableau garde les siennes.")
    attend(i, "mots", ["trois", "quatre"])
    # Un texte de plusieurs lignes tient dans sa case, copié puis collé.
    page.evaluate("filaire.ecrire('chemins', ['une\\ndeux', 'a\\tb'])")
    expect(page.locator("#chemins .ft-row")).to_have_count(2)
    case(page, "chemins", 0, 0).click()
    tape(page, "<Control+a>", "<Control+c>")
    case(page, "fixe", 0, 0).click()
    tape(page, "<Control+v>")
    attend(i, "mots", ["une\ndeux", "a\tb"])
    # Dans une saisie, c'est son texte qui se copie ; un indicateur se copie, et ne se colle pas.
    case(page, "grille", 0, 1).dblclick()
    tape(page, "<Control+a>", "<Control+c>", "<Escape>")
    assert papier() == "2"
    case(page, "lues", 0, 2).click()
    tape(page, "<Control+v>")
    assert lignes(page, "lues")[0][2] == ""
    attend(i, "grille", [[1, 2, 3], [4, 5.5, 6]])


@pytest.mark.parametrize("nom, echelle", [("Releve", 1), ("Echelle", 1.5)])
def test_la_largeur_d_une_colonne(programmes, fenetre, nom, echelle):  # noqa: F811
    """Tirer le bord d'un titre règle la largeur de sa colonne ; deux appuis de suite la lui rendent. Une fenêtre qui met sa
    vue à l'échelle n'y change rien : la souris règle ce qu'on voit, et choisit la case qu'elle touche."""
    i, page, _ = ouvre(programmes, fenetre, nom, largeur=int(760 * echelle), hauteur=int(520 * echelle))
    largeurs = lambda: page.evaluate("[...document.querySelectorAll('#voies .ft-th')].sort((a, b) => a.dataset.c - b.dataset.c).slice(0, 3).map((t) => t.offsetWidth)")  # noqa: E731
    depart = largeurs()
    b = page.locator('#voies .ft-th[data-c="0"] .ft-size').bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60 * echelle, y, steps=4)
    page.mouse.up()
    assert largeurs()[0] == depart[0] + 60
    # Le programme change le tableau : la largeur tirée reste.
    page.evaluate("(v) => filaire.ecrire('voies', v)", VOIES[:2])
    expect(page.locator("#voies .ft-row")).to_have_count(2)
    assert largeurs()[0] == depart[0] + 60
    page.wait_for_timeout(550)                                   # au-delà d'un double-clic : l'appui d'avant ne compte plus
    b = page.locator('#voies .ft-th[data-c="0"] .ft-size').bounding_box()
    page.mouse.dblclick(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    assert largeurs() == depart
    # La case que touche la souris, tirée d'un bout à l'autre.
    milieu = lambda r, c: case(page, "voies", r, c).evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")  # noqa: E731
    page.mouse.move(*milieu(0, 1))
    page.mouse.down()
    page.mouse.move(*milieu(1, 3), steps=4)
    page.mouse.up()
    assert choix(page, "voies")["choisies"] == ["0.1", "0.2", "0.3", "1.1", "1.2", "1.3"]


def test_a_l_echelle_de_l_ecran(programmes, browser):  # noqa: F811
    """Sur un écran à 150 %, la largeur d'un tableur a une fraction de pixel : ses colonnes y tiennent sans qu'il défile de travers.
    Seuls le font ceux dont les colonnes sont plus larges qu'eux. L'échelle est celle du navigateur : celle que simule un contexte de
    Playwright n'arrondit pas les bords."""
    for echelle in (1.25, 1.5, 1.75):
        i = Ihm(programmes["Releve"], bonjour=False, env={"FILAIRE_IHM_GRACE_MS": "400"})
        navigateur = browser.browser_type.launch(executable_path=chromium_des_essais(), args=[f"--force-device-scale-factor={echelle}"])
        try:
            page = navigateur.new_context(no_viewport=True).new_page()
            page.goto(f"http://127.0.0.1:{i.port}/?t={i.jeton}")
            page.wait_for_function("() => { const t = [...document.querySelectorAll('.fe-table')]; return t.length === 8 && t.every((g) => g.style.getPropertyValue('--ft-w')); }")
            defilent = page.evaluate("[...document.querySelectorAll('.fe-table')].filter((g) => { g.scrollLeft = 50; return g.scrollLeft > 0; }).map((g) => g.closest('[id]').id)")
            assert defilent == ["voies", "grille"], echelle
        finally:
            navigateur.close()
            i.tue()


def test_une_saisie_tient_quand_le_programme_change_le_tableau(programmes, fenetre):  # noqa: F811
    """Le programme écrit dans la variable qu'on est en train de régler : la saisie reste ouverte sur sa case, ce qu'elle
    contient avec ; validée, elle ne change que sa case, dans le tableau du moment. Sa ligne n'est plus là : la saisie est
    abandonnée, et le tableau reste ce que le programme en a fait. Dans un dictionnaire, elle suit sa clé."""
    i, page, _ = ouvre(programmes, fenetre)
    case(page, "voies", 1, 1).click()
    tape(page, "9")
    page.evaluate("(v) => filaire.ecrire('voies', v)", [*VOIES, {**VOIES[0], "nom": "Four"}])
    expect(page.locator("#voies .ft-row")).to_have_count(4)
    assert saisie(page) == ["TEXTAREA", "9", False]
    tape(page, "5", "<Enter>")
    assert [x[:2] for x in lignes(page, "voies")] == [["Moteur", "12.5"], ["Pompe", "95"], ["Vanne", "1000"], ["Four", "12.5"]]
    voit(i, lambda p: [v["val"] for v in p.valeurs.get("luvoies", [])] == [12.5, 95, 1000, 12.5])
    case(page, "voies", 3, 0).dblclick()
    page.evaluate("(v) => filaire.ecrire('voies', v)", VOIES[:1])
    expect(page.locator("#voies .ft-row")).to_have_count(1)
    assert saisie(page) is None and choix(page, "voies") == {"choisies": ["0.0"], "la": "0.0", "clavier": True}
    voit(i, lambda p: [v["nom"] for v in p.valeurs.get("luvoies", [])] == ["Moteur"])
    # Un dictionnaire : une clé qui se range avant celle qu'on règle ne lui prend pas la saisie.
    case(page, "seuils", 1, 1).click()
    tape(page, "7")
    page.evaluate("filaire.ecrire('seuils', { alpha: 0, bas: 1, haut: 9.5 })")
    expect(page.locator("#seuils .ft-row")).to_have_count(3)
    tape(page, "<Enter>")
    attend(i, "seuils", {"alpha": 0, "bas": 1, "haut": 7})


def test_le_programme_ecrit_pendant_un_clic(programmes, fenetre):  # noqa: F811
    """Un diagramme peut écrire à chaque tour le tableau que l'IHM montre en commande. Un clic ne s'y perd pas : le bouton qui
    ajoute une ligne, la croix qui en retire une sont les mêmes à l'appui et au relâchement, le tableau récrit entre les deux."""
    _, page, _ = ouvre(programmes, fenetre, voies=None)

    def clic(cible, ecrit):
        ou = page.locator(cible).bounding_box()
        page.mouse.move(ou["x"] + ou["width"] / 2, ou["y"] + ou["height"] / 2)
        page.mouse.down()
        page.evaluate("(v) => filaire.ecrire('chemins', v)", ecrit)
        assert lignes(page, "chemins") == [[x] for x in ecrit]
        page.mouse.up()

    page.evaluate("filaire.ecrire('chemins', ['un'])")
    assert lignes(page, "chemins") == [["un"]]
    clic("#chemins .ft-add", ["deux"])
    assert lignes(page, "chemins") == [["deux"], [""]]
    clic('#chemins .ft-row[data-r="0"] .ft-del', ["trois", "quatre"])
    assert lignes(page, "chemins") == [["quatre"]]


def test_un_long_tableau(programmes, fenetre):  # noqa: F811
    """Vingt mille lignes : la page n'en dessine que celles qu'on voit, et deux de plus de chaque côté ; Ctrl+Fin mène à la
    dernière, une case s'y règle, et le défilement garde sa place quand le programme change le tableau. Un indicateur
    réglé pour suivre la dernière ligne la garde en vue quand le programme en ajoute, tant qu'on ne l'a pas fait défiler
    vers le haut."""
    i, page, _ = ouvre(programmes, fenetre, voies=None)
    page.evaluate("filaire.ecrire('grille', Array.from({ length: 20000 }, (_, r) => [r, r / 2]))")
    page.evaluate("essai.jusqua('grille lu', (v) => v.length === 20000)")
    dessinees = lambda nom: page.evaluate("(n) => [...document.querySelectorAll(`#${n} .ft-row`)].map((l) => +l.dataset.r).sort((a, b) => a - b)", nom)  # noqa: E731
    assert dessinees("grille") == list(range(len(dessinees("grille")))) and len(dessinees("grille")) <= 8
    case(page, "grille", 0, 1).click()
    tape(page, "<Control+End>")
    expect(case(page, "grille", 19999, 1)).to_have_text("9999.5")
    assert len(dessinees("grille")) <= 8 and dessinees("grille")[-1] == 19999 and choix(page, "grille")["la"] == "19999.1"
    assert page.evaluate("document.querySelector('#grille .ft-num').offsetWidth") == 54            # cinq chiffres
    tape(page, "3", "<Enter>")
    page.evaluate("essai.jusqua('grille lu', (v) => v[19999][1] === 3)")
    haut = page.evaluate("document.querySelector('#grille .fe-table').scrollTop")
    assert haut > 470000 and page.evaluate("document.querySelector('#grille .fe-table').scrollTop") == haut
    # Suivre la dernière ligne.
    page.evaluate("filaire.ecrire('chemins', Array.from({ length: 40 }, (_, k) => 'ligne ' + k))")
    expect(case(page, "fin", 39, 0)).to_have_text("ligne 39")
    en_bas = "(() => { const g = document.querySelector('#fin .fe-table'); return Math.abs(g.scrollTop + g.clientHeight - g.scrollHeight) <= 1; })()"
    assert page.evaluate(en_bas)
    page.evaluate("document.querySelector('#fin .fe-table').scrollTop = 100")
    expect(case(page, "fin", 5, 0)).to_have_text("ligne 5")
    page.evaluate("filaire.ecrire('chemins', Array.from({ length: 50 }, (_, k) => 'ligne ' + k))")
    page.evaluate("essai.jusqua('chemins lu', (v) => v.length === 50)")
    expect(page.locator("#fin .fe-table")).to_have_attribute("aria-rowcount", "51")
    assert page.evaluate("document.querySelector('#fin .fe-table').scrollTop") == 100


def test_dans_un_onglet_cache(programmes, fenetre):  # noqa: F811
    """Un tableur dans un onglet qu'on ne voit pas encore se remplit quand même ; il se dessine quand on montre son onglet,
    et y retrouve sa place quand on y revient."""
    i, page, _ = ouvre(programmes, fenetre, "Onglets", voies=None)
    beaucoup = [{**VOIES[0], "rang": k} for k in range(60)]
    page.evaluate("(v) => filaire.ecrire('voies', v)", beaucoup)
    page.evaluate("essai.jusqua('voies lu', (v) => v.length === 60)")
    assert page.locator("#voies .ft-row").count() == 0
    onglet = lambda nom: page.locator(f'#vues .fd-tab[data-onglet="{nom}"]')  # noqa: E731
    onglet("deux").click()
    expect(case(page, "voies", 0, 4)).to_have_text("0")
    case(page, "voies", 0, 4).click()
    tape(page, "<Control+ArrowDown>")
    expect(case(page, "voies", 59, 4)).to_have_text("59")
    haut = page.evaluate("document.querySelector('#voies .fe-table').scrollTop")
    onglet("un").click()
    expect(page.locator("#voies")).to_be_hidden()
    onglet("deux").click()
    expect(case(page, "voies", 59, 4)).to_have_text("59")
    assert page.evaluate("document.querySelector('#voies .fe-table').scrollTop") == haut and choix(page, "voies")["la"] == "59.4"


# --- dans l'éditeur, onglet « IHM » ------------------------------------------------------------------------------------------

LE_CANEVAS = " Le canevas cerne son titre ; un clic sur un autre, dans le tableur choisi, la règle."


def ouvre_la_vue(srv, page, elements_, nom="Releve"):
    """Ouvre dans l'éditeur la vue d'un projet dont le VI principal est « releve » : rend son dossier."""
    return dessine_dans(srv, page, modele(elements_), nom=nom, vis={"Main": releve()}, types=TYPES)


def dessine(page, nom):
    """Ce que le canevas montre d'un tableur."""
    return pose(page, nom).evaluate(LU)


def eteints(page, *cles):
    """Ceux de ces boutons de la fiche qui ne servent pas en ce moment."""
    return page.evaluate("""(cles) => cles.filter((c) => document.querySelector(`#inspector [data-key="${c}"]`)?.disabled)""", list(cles))


def clique_le_titre(page, nom, colonne):
    """Clique, sur le canevas, le titre d'une colonne : c'est la boîte de l'élément qui reçoit la souris."""
    titre_ = pose(page, nom).locator(f'.ft-th[data-col="{colonne}"]')
    expect(titre_).to_have_count(1)
    b = titre_.bounding_box()
    page.mouse.click(b["x"] + 8, b["y"] + b["height"] / 2)
    expect(fiche(page, "vi-col")).to_have_value(colonne)


def test_poser_un_tableur(atelier):  # noqa: F811
    """La palette a son tableur, parmi les commandes et parmi les indicateurs. Posé d'un clic, il est vide et n'a pas encore
    de colonnes à régler. Lié à un tableau de clusters, il en a une par champ ; à un tableau à deux dimensions, à un
    tableau, à un dictionnaire, il montre leur valeur de départ. « Forme » l'offre à ces valeurs et à elles seules : un
    nombre, un texte n'en ont pas. Le modèle enregistré est au format 8, et l'outil n'y trouve rien à redire."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [])
    palette = page.locator('.vd-pal[data-kind="table"]')
    assert palette.evaluate_all("(l) => l.map((e) => [e.dataset.role, e.querySelector('.pal-name').textContent])") == [["control", "Tableur"], ["indicator", "Tableur"]]
    palette.first.click()
    expect(fiche(page, "vi-id")).to_have_value("tableur1")
    vu = canevas(page)
    assert vu["places"]["tableur1"] == [20, 20, 320, 180] and (vu["choisis"], vu["titre"], vu["sorte"], vu["modifie"]) == (["tableur1"], "Tableur", "Commande — sans variable", True)
    assert dessine(page, "tableur1") == {"titres": [], "rangs": [], "lignes": [], "pied": ["+ Ligne", "tableau vide"]}
    assert fiche(page, "vi-cols").count() == 0 and fiche_lue(page, "vi-head", "vi-rowNums", "vi-stripes", "vi-addRows") == ["1", "1", "0", "1"]
    # Lié : ce qu'il montre dépend de sa variable, et sa fiche aussi.
    lu_ = {}
    for var in ("voies", "grille", "mots", "seuils", "luseuils"):
        fiche_refaite(page, lambda: regle(page, "vi-var", var))
        vu = dessine(page, "tableur1")
        lu_[var] = [canevas(page)["sorte"], choix_de(page, "vi-kind"), choix_de(page, "vi-col"), vu["rangs"], vu["lignes"], vu["pied"], fiche(page, "vi-rowNums").count(), fiche(page, "vi-addRows").count()]
    assert lu_ == {
        "voies": ["Commande — tableau de clusters « Voie »", ["Saisie", "Tableur"], ["1. nom", "2. valeur", "3. active", "4. mode", "5. rang", "6. origine"], [], [], ["+ Ligne", "tableau vide"], 1, 1],
        "grille": ["Commande — tableau à 2 dimensions de flottants (DBL)", ["Saisie", "Tableur"], ["1. 0", "2. 1", "3. 2"], ["0", "1"], [["1", "2", "3"], ["4", "5.5", "6"]], ["+ Ligne"], 1, 1],
        "mots": ["Commande — tableau de chaînes", ["Saisie", "Tableur"], ["1. Valeur"], ["0", "1"], [["un"], ["deux"]], ["+ Ligne"], 1, 1],
        "seuils": ["Commande — dictionnaire chaîne → flottant (DBL)", ["Saisie", "Tableur"], ["1. Clé", "2. Valeur"], [], [["bas", "1"], ["haut", "9.5"]], ["+ Clé"], 0, 1],
        "luseuils": ["Indicateur — dictionnaire chaîne → flottant (DBL)", ["Texte", "Tableur"], ["1. Clé", "2. Valeur"], [], [], ["dictionnaire vide"], 0, 0]}
    # Une variable posée par la palette prend sa forme d'office, et « Forme » en fait un tableur, à sa taille.
    page.locator('.vd-pal[data-var="luvoies"]').click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — tableau de clusters « Voie »")
    nom = fiche(page, "vi-id").input_value()
    assert choix_de(page, "vi-kind") == ["Liste", "Texte", "Tableur"]
    fiche_refaite(page, lambda: regle(page, "vi-kind", "table"))
    assert canevas(page)["places"][nom][2:] == [320, 180] and dessine(page, nom)["pied"] == ["tableau vide"]
    page.locator('.vd-pal[data-var="choix"]').click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — chaîne")
    assert "Tableur" not in choix_de(page, "vi-kind")
    enregistre(page)
    ecrit_ = sur_le_disque(d)
    assert ecrit_["format"] == 8 and ecrit_["items"][0] == {"id": "tableur1", "kind": "table", "var": "luseuils", "x": 20, "y": 20, "design": "soft"} and verifie_le_projet(srv, "Releve") == []


def test_regler_les_colonnes(atelier):  # noqa: F811
    """La fiche d'un tableur règle une colonne à la fois, choisie dans la liste « Colonne » ou d'un clic sur son titre, que le
    canevas cerne. Son titre, sa largeur, les décimales d'un flottant ; cachée, elle reste dans la liste, et le tableur ne la
    montre plus ; « Vers le début » et « Vers la fin » la déplacent. Le modèle nomme alors toutes les colonnes, dans leur
    ordre ; tout remis comme au départ, il n'en dit plus rien. Une largeur hors de ses bornes y est ramenée."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[0]])
    assert dessine(page, "voies")["titres"] == TITRES                                           # rien n'est choisi : rien n'est cerné
    choisit(page, "voies")
    assert dessine(page, "voies")["titres"] == ["nom ■"] + TITRES[1:] and not canevas(page)["modifie"]
    assert fiche_lue(page, "vi-col", "vi-col-title", "vi-col-w", "vi-col-hidden") == ["nom", "", "", "0"]
    assert aide_de(page, "vi-col") == "La colonne que règlent les champs qui suivent." + LE_CANEVAS
    assert fiche(page, "vi-col-digits").count() == 0 and eteints(page, "vi-col-first", "vi-col-last") == ["vi-col-first"]
    # Un clic sur un titre règle sa colonne : un flottant a des décimales.
    clique_le_titre(page, "voies", "val")
    fiche_refaite(page, lambda: regle(page, "vi-col-title", "Valeur (V)"))
    fiche_refaite(page, lambda: regle(page, "vi-col-w", "5"))
    assert fiche_lue(page, "vi-col-w") == ["20"]
    fiche_refaite(page, lambda: regle(page, "vi-col-w", "60"))
    fiche_refaite(page, lambda: regle(page, "vi-col-digits", "2"))
    assert dessine(page, "voies")["titres"] == ["nom", "Valeur (V) ■", "active", "mode", "rang", "origine"]
    assert pose(page, "voies").locator('.ft-th[data-col="val"]').evaluate("(n) => n.offsetWidth") == 60
    # Déplacée, puis une autre cachée : elle n'est plus sur le canevas, et la fiche la règle toujours.
    fiche_refaite(page, lambda: fiche(page, "vi-col-first").click())
    assert dessine(page, "voies")["titres"][:2] == ["Valeur (V) ■", "nom"] and eteints(page, "vi-col-first", "vi-col-last") == ["vi-col-first"]
    regle(page, "vi-col", "or")
    expect(fiche(page, "vi-col")).to_have_value("or")
    assert dessine(page, "voies")["titres"][-1] == "origine ■" and eteints(page, "vi-col-first", "vi-col-last") == ["vi-col-last"]
    fiche_refaite(page, lambda: regle(page, "vi-col-hidden", "1"))
    assert dessine(page, "voies")["titres"] == ["Valeur (V)", "nom", "active", "mode", "rang"]
    assert choix_de(page, "vi-col") == ["1. Valeur (V) (valeur)", "2. nom", "3. active", "4. mode", "5. rang", "6. origine — cachée"] and fiche_lue(page, "vi-col") == ["or"]
    enregistre(page)
    assert sur_le_disque(d)["items"][0]["cols"] == [{"id": "val", "title": "Valeur (V)", "w": 60, "digits": 2}, {"id": "nom"}, {"id": "act"}, {"id": "mode"}, {"id": "rang"}, {"id": "or", "hidden": True}]
    assert verifie_le_projet(srv, "Releve") == []
    # Tout remis comme au départ : le modèle ne dit plus rien des colonnes.
    fiche_refaite(page, lambda: regle(page, "vi-col-hidden", "0"))
    regle(page, "vi-col", "val")                                                                # le canevas a défilé jusqu'à « origine » : son titre n'y est plus
    expect(fiche(page, "vi-col-w")).to_have_value("60")
    for cle in ("vi-col-title", "vi-col-w", "vi-col-digits"):
        fiche_refaite(page, lambda: regle(page, cle, ""))
    fiche_refaite(page, lambda: fiche(page, "vi-col-last").click())
    assert dessine(page, "voies")["titres"] == ["nom", "valeur ■"] + TITRES[2:]
    enregistre(page)
    assert sur_le_disque(d)["items"][0] == ELEMENTS[0]
    page.keyboard.press("Control+z")
    expect(pose(page, "voies").locator(".ft-th").first).to_have_text("valeur")


def test_les_colonnes_d_une_grille(atelier):  # noqa: F811
    """Un tableau à deux dimensions a les colonnes de sa valeur, sous leur rang, et celles que la fiche nomme : « Ajouter une
    colonne » en montre une de plus, même vide, « Retirer la dernière » la reprend. Elles gardent leur rang : la fiche
    n'offre pas de les déplacer."""
    srv, page, _ = atelier
    grille = {**ELEMENTS[2], "w": 460}
    d = ouvre_la_vue(srv, page, [grille])
    choisit(page, "grille")
    assert dessine(page, "grille")["titres"] == ["0 ■", "1", "2"] and eteints(page, "vi-col-add", "vi-col-del") == ["vi-col-del"] and fiche(page, "vi-col-first").count() == 0
    clique_le_titre(page, "grille", "1")
    fiche_refaite(page, lambda: regle(page, "vi-col-title", "Tension"))
    fiche_refaite(page, lambda: fiche(page, "vi-col-add").click())
    assert fiche_lue(page, "vi-col") == ["3"] and dessine(page, "grille")["lignes"] == [["1", "2", "3", ""], ["4", "5.5", "6", ""]]
    fiche_refaite(page, lambda: regle(page, "vi-col-title", "Remarque"))
    assert choix_de(page, "vi-col") == ["1. 0", "2. Tension (1)", "3. 2", "4. Remarque (3)"]
    enregistre(page)
    assert sur_le_disque(d)["items"][0] == {**grille, "cols": [{"id": "0"}, {"id": "1", "title": "Tension"}, {"id": "2"}, {"id": "3", "title": "Remarque"}]}
    assert verifie_le_projet(srv, "Releve") == []
    fiche_refaite(page, lambda: fiche(page, "vi-col-del").click())
    assert fiche_lue(page, "vi-col") == ["0"] and dessine(page, "grille")["titres"] == ["0 ■", "Tension", "2"]
    fiche_refaite(page, lambda: fiche(page, "vi-col-del").click())
    fiche_refaite(page, lambda: fiche(page, "vi-col-del").click())
    fiche_refaite(page, lambda: fiche(page, "vi-col-del").click())
    assert eteints(page, "vi-col-del") == ["vi-col-del"] and dessine(page, "grille")["titres"] == ["0 ■", "1", "2"]
    enregistre(page)
    assert sur_le_disque(d)["items"][0] == grille


def test_les_reglages_d_un_tableur(atelier):  # noqa: F811
    """Ses titres, le rang de ses lignes, une ligne sur deux rayée ; d'une commande, si l'on peut ajouter et retirer des
    lignes ; d'un indicateur, s'il suit la fin ; les décimales de tous ses flottants ; ses lettres, dont ses lignes suivent
    la taille. Le canevas les montre aussitôt."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[2], {"id": "lue", "kind": "table", "var": "lugrille", "x": 260, "y": 330}])
    choisit(page, "grille")
    vu = lambda: pose(page, "grille").evaluate("""(b) => { const g = b.querySelector('.fe-table'), n = (s) => g.querySelectorAll(s).length;  # noqa: E731
        return [n('.ft-th'), n('.ft-num'), n('.ft-del'), n('.ft-delcol'), n('.ft-add'), n('.ft-newcol'), g.classList.contains('ft-striped'), g.querySelector('.ft-row').offsetHeight]; }""".replace("  # noqa: E731", ""))
    assert vu() == [3, 2, 2, 3, 1, 1, False, 24]
    fiche_refaite(page, lambda: regle(page, "vi-stripes", "1"))
    fiche_refaite(page, lambda: regle(page, "vi-digits", "1"))
    assert vu() == [3, 2, 2, 3, 1, 1, True, 24] and dessine(page, "grille")["lignes"] == [["1.0", "2.0", "3.0"], ["4.0", "5.5", "6.0"]]
    fiche_refaite(page, lambda: regle(page, "vi-addRows", "0"))
    fiche_refaite(page, lambda: regle(page, "vi-rowNums", "0"))
    fiche_refaite(page, lambda: regle(page, "vi-size", "20"))
    assert vu() == [3, 0, 0, 0, 0, 0, True, 34]
    fiche_refaite(page, lambda: regle(page, "vi-head", "0"))
    assert vu()[0] == 0 and aide_de(page, "vi-col") == "La colonne que règlent les champs qui suivent."            # sans titre, il n'y a rien à cerner
    assert fiche(page, "vi-follow").count() == 0 and fiche(page, "vi-when").count() == 0
    choisit(page, "lue")
    assert fiche(page, "vi-addRows").count() == 0
    fiche_refaite(page, lambda: regle(page, "vi-follow", "1"))
    enregistre(page)
    assert sur_le_disque(d)["items"] == [{**ELEMENTS[2], "stripes": True, "digits": 1, "addRows": False, "rowNums": False, "size": 20, "head": False},
                                         {"id": "lue", "kind": "table", "var": "lugrille", "x": 260, "y": 330, "follow": True}]
    assert verifie_le_projet(srv, "Releve") == []


def test_l_apercu_et_la_page_reprise(atelier, fenetre):  # noqa: F811
    """« Aperçu » joue les tableurs sans compiler : ce qu'on y saisit arrive au programme simulé. Un indicateur, tableau de
    clusters, se règle dans le panneau du programme par un tableur lui aussi. « Reprendre la page à la main » écrit chaque
    tableur comme une boîte qui dit ses réglages (data-filaire), sa variable par son nom, ses colonnes par l'identifiant de
    leur champ ; l'aperçu, puis le programme compilé jouent cette page de même."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[0], {**ELEMENTS[1], "cols": COLONNES}, ELEMENTS[7]])
    vue = apercu(page)
    vue.locator("#voies .ft-add").click()
    page.keyboard.type("Four")
    page.keyboard.press("Tab")
    page.keyboard.type("21,5")
    page.keyboard.press("Enter")
    assert lignes(vue, "voies") == [["Four", "21.5", True, "Arrêt", "0", "{x: 0, y: 0}"]]
    expect(page.locator(".vp-log li").last).to_contain_text("« voies » ←")
    assert journal(page)[-1][0] == "info"
    rang = ligne_simulee(page, "voies lu")
    rang.locator(".ft-add").click()
    page.keyboard.type("Vanne")
    page.keyboard.press("Enter")
    expect(case(vue, "lues", 0, 2)).to_have_text("Vanne")   # la ligne neuve arrive d'abord, avec le nom d'office de son champ
    assert lu(vue, "lues")["titres"] == ["En service", "valeur", "nom", "mode", "rang"] and lignes(vue, "lues") == [[True, "0.00", "Vanne", "Arrêt", "0"]]
    # Reprise à la main.
    page.locator(".vd-tabs .tb", has_text=re.compile("^Dessin$")).click()
    fiche(page, "vw-take").click()
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    ecrite = re.sub(r"[\s ]+", " ", fichier(d, "index.html"))
    assert '"kind":"table"' in ecrite.replace('": ', '":') and "En service" in ecrite, ecrite[:200]
    vue = apercu(page)
    expect(vue.locator("#lues .ft-th")).to_have_count(5)
    page.locator(".vd-tabs .tb", has_text=re.compile("^Vue$")).click()
    enregistre(page)
    assert verifie_le_projet(srv, "Releve") == []
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, fen, _ = fenetre(os.path.join(d, "build", "bin", "Releve"))
    fen.locator("#voies .ft-add").click()
    tape(fen, "Four", "<Tab>", "21,5", "<Enter>")
    expect(fen.locator("#lues .ft-row")).to_have_count(1)
    expect(case(fen, "lues", 0, 1)).to_have_text("21.50")
    assert lu(fen, "lues")["titres"] == ["En service", "valeur", "nom", "mode", "rang"] and lignes(fen, "lues") == [[True, "21.50", "Four", "Arrêt", "0"]]


# --- sur la face-avant d'un VI ---------------------------------------------------------------------------------------------------

SUR_LA_FEUILLE = [
    {"var": "voies", "style": "table", "x": 20, "y": 20, "w": 460, "h": 150}, {"var": "luvoies", "style": "table", "x": 20, "y": 190, "w": 460, "h": 130},
    {"var": "grille", "style": "table", "x": 20, "y": 340, "w": 220, "h": 130}, {"var": "lugrille", "style": "table", "x": 260, "y": 340, "w": 220, "h": 130},
    {"var": "arreter", "x": 500, "y": 20}, {"var": "tours", "x": 500, "y": 100},
]


def ouvre_la_face(srv, page, panneau, mode="edit"):
    """Ouvre la face-avant d'un projet dont le VI principal est « releve », en « Modifier » d'office : rend ce que la page dit
    d'erreurs, liste qui se remplit."""
    ecrit(srv, page, "Releve", {"Main": (*releve(), panneau)}, types=TYPES)
    face(page)
    if mode == "edit":
        modifier(page)
    erreurs = []
    page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    return erreurs


def sur_la_face(page, vid):
    """Ce que la feuille montre d'un tableur."""
    return boite(page, "v:" + vid).evaluate(LU)


def case_de(page, vid, r, c):
    return boite(page, "v:" + vid).locator(f'.ft-row[data-r="{r}"] .ft-td[data-c="{c}"]')


def test_un_tableur_sur_une_face_avant(app):  # noqa: F811
    """Sur la face-avant d'un VI, « Utiliser » : on remplit un tableau de clusters et une grille avant de lancer, et le VI
    part avec eux ; ce qu'on y change pendant qu'il tourne lui arrive, et ses sorties le montrent. Arrêté, chacun garde ce
    qu'il montre. « Prendre les valeurs actuelles comme valeurs initiales » garde la grille dans le VI ; un tableau de
    clusters n'a pas de valeur initiale : il part toujours vide."""
    srv, page = app
    erreurs = ouvre_la_face(srv, page, SUR_LA_FEUILLE, mode="use")
    boite(page, "v:voies").locator(".ft-add").click()
    tape(page, "Moteur", "<Tab>", "3,5", "<Enter>")
    boite(page, "v:voies").locator(".ft-add").click()
    tape(page, "Pompe", "<Enter>")
    case_de(page, "grille", 0, 1).dblclick()
    tape(page, "<Control+a>", "20", "<Enter>")
    attendues = [["Moteur", "3.5", True, "Arrêt", "0", "{x: 0, y: 0}"], ["Pompe", "0", True, "Arrêt", "0", "{x: 0, y: 0}"]]
    assert sur_la_face(page, "voies")["lignes"] == attendues and sur_la_face(page, "luvoies")["lignes"] == []
    page.locator("#face-run").click()
    expect(boite(page, "v:luvoies").locator(".ft-row")).to_have_count(2, timeout=120000)
    assert sur_la_face(page, "luvoies")["lignes"] == attendues
    expect(case_de(page, "lugrille", 0, 1)).to_have_text("20")
    # Pendant qu'il tourne : une case, une case à cocher, une ligne de plus.
    case_de(page, "voies", 1, 1).click()
    tape(page, "-2", "<Enter>")
    case_de(page, "voies", 0, 2).locator(".ft-check").click()
    boite(page, "v:grille").locator(".ft-add").click()
    expect(boite(page, "v:lugrille").locator(".ft-row")).to_have_count(3)
    expect(case_de(page, "luvoies", 1, 1)).to_have_text("-2")
    apres = [["Moteur", "3.5", False, "Arrêt", "0", "{x: 0, y: 0}"], ["Pompe", "-2", True, "Arrêt", "0", "{x: 0, y: 0}"]]
    expect(case_de(page, "luvoies", 0, 2).locator(".ft-check.on")).to_have_count(0)
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté")
    assert sur_la_face(page, "voies")["lignes"] == apres == sur_la_face(page, "luvoies")["lignes"]
    assert sur_la_face(page, "grille")["lignes"] == [["1", "20", "3"], ["4", "5.5", "6"], ["0", "0", "0"]] == sur_la_face(page, "lugrille")["lignes"]
    # Les valeurs initiales du VI : la grille, pas les voies.
    page.locator("#face-defaults").click()
    page.get_by_role("menuitem", name="Prendre les valeurs actuelles comme valeurs initiales").click()
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    departs = {v["id"]: v.get("default") for v in srv.get("/api/vi?project=Releve&vi=Main")[1]["variables"]}
    assert departs["grille"] == [[1, 20, 3], [4, 5.5, 6], [0, 0, 0]] and departs["voies"] is None
    assert verifie_le_projet(srv, "Releve") == [] and erreurs == []


def test_regler_un_tableur_sur_la_feuille(app):  # noqa: F811
    """« Modifier » : un tableau de clusters prend la forme d'un tableur par sa fiche. Un clic sur le titre d'une colonne,
    dans le tableur choisi, la règle : la même fiche que dans une vue web. Le VI reste au format de toute face-avant (42) :
    une forme n'est pas une donnée de plus. Tout s'annule."""
    srv, page = app
    erreurs = ouvre_la_face(srv, page, [{"var": "voies", "x": 20, "y": 20}, {"var": "luvoies", "x": 20, "y": 260}])
    prend(page, "v:voies")
    assert [t for _, t in options(page, "style")] == ["Saisie", "Tableur"]
    regle_la_face(page, "style", "table")
    assert sur_la_face(page, "voies")["titres"][:3] == ["nom ■", "valeur", "active"]
    assert aide_de(page, "fa-col").endswith("La feuille cerne son titre ; un clic sur un autre, dans le tableur choisi, la règle.")
    b = boite(page, "v:voies").locator('.ft-th[data-col="val"]').bounding_box()
    page.mouse.click(b["x"] + 8, b["y"] + b["height"] / 2)
    expect(champ(page, "col")).to_have_value("val")
    regle_la_face(page, "col-title", "Valeur (V)")
    regle_la_face(page, "col-digits", "2")
    assert sur_la_face(page, "voies")["titres"][:3] == ["nom", "Valeur (V) ■", "active"]
    prend(page, "v:luvoies")
    assert sur_la_face(page, "voies")["titres"][1] == "Valeur (V)"                              # un autre est choisi : plus rien n'y est cerné
    assert [t for _, t in options(page, "style")] == ["Liste", "Texte", "Tableur"]
    regle_la_face(page, "style", "table")
    regle_la_face(page, "follow", "1")
    forme, lus = elements(page, srv, "Releve")
    assert forme == 42 and lus["voies"] == {"var": "voies", "x": 20, "y": 20, "style": "table", "cols": [
        {"id": "nom"}, {"id": "val", "title": "Valeur (V)", "digits": 2}, {"id": "act"}, {"id": "mode"}, {"id": "rang"}, {"id": "or"}]}
    assert lus["luvoies"] == {"var": "luvoies", "x": 20, "y": 260, "style": "table", "follow": True}
    for _ in range(4):
        page.keyboard.press("Control+z")
    expect(boite(page, "v:luvoies").locator(".fe-table")).to_have_count(0)
    expect(boite(page, "v:voies").locator('.ft-th[data-col="val"] .ft-title')).to_have_text("valeur")
    assert erreurs == []


# --- l'exemple -------------------------------------------------------------------------------------------------------------------

DEVIS = [["Visserie/Vis M4", "100", "0.12"], ["Main-d'œuvre", "2", "45.00"]]
CATALOGUE = ["· Main-d'œuvre", "▾ Visserie", "  · Vis M4", "  · Vis M6", "  · Écrou M4", "▾ Électricité", "  · Câble", "  · Relais"]


def test_l_exemple_dans_sa_fenetre(programmes, fenetre):  # noqa: F811
    """DemoVueTableur, tel qu'il est livré : un devis. Son catalogue est un arbre, tout ouvert, dont les branches sont les
    articles du tarif, rangés par famille ; le devis et le tarif, deux tableurs qu'on règle ; les montants, un troisième,
    que le diagramme calcule, comme le total. Un article choisi dans l'arbre, « Ajouter au devis » en fait une ligne, au
    prix du tarif ; sa quantité se règle dans sa case, et le montant suit. Une clé de plus au tarif — « + Clé », son nom, sa
    valeur — est une branche de plus dans sa famille, que l'on choisit aussitôt. « × » retire une ligne du devis, et ses
    montants avec elle. « Arrêter » finit le programme."""
    i, page, _ = fenetre(programmes.exemple(), largeur=960, hauteur=540)
    total = lambda dit: expect(page.locator("#total")).to_contain_text(dit)  # noqa: E731
    total("102.00")
    expect(page.locator("#catalogue .fn-line")).to_have_count(8)
    assert arbre_lu(page, "catalogue") == CATALOGUE
    assert lu(page, "devis") == {"titres": ["Article", "Quantité", "Prix (€)"], "rangs": ["0", "1"], "lignes": DEVIS, "pied": ["+ Ligne"]}
    assert lu(page, "montants") == {"titres": ["Article", "Montant (€)"], "rangs": ["0", "1"], "lignes": [["Visserie/Vis M4", "12.00"], ["Main-d'œuvre", "90.00"]], "pied": []}
    assert lu(page, "tarif") == {"titres": ["Article", "Prix (€)"], "rangs": [], "pied": ["+ Clé"], "lignes": [
        ["Main-d'œuvre", "45.00"], ["Visserie/Vis M4", "0.12"], ["Visserie/Vis M6", "0.18"], ["Visserie/Écrou M4", "0.05"], ["Électricité/Câble", "0.90"], ["Électricité/Relais", "6.40"]]}
    # Un article, une ligne ; sa quantité.
    branche(page, "catalogue", "Électricité/Relais").click()
    page.locator("#ajouter").get_by_role("button").click()
    total("108.40")
    assert lignes(page, "devis") == [*DEVIS, ["Électricité/Relais", "1", "6.40"]]
    case(page, "devis", 2, 1).click()
    tape(page, "5", "<Enter>")
    total("134.00")
    expect(case(page, "montants", 2, 1)).to_have_text("32.00")
    # Une clé de plus au tarif, une branche de plus.
    page.locator("#tarif .ft-add").click()
    tape(page, "Électricité/Fusible", "<Tab>", "0,5", "<Enter>")
    expect(branche(page, "catalogue", "Électricité/Fusible")).to_have_count(1)
    assert arbre_lu(page, "catalogue") == [*CATALOGUE[:7], "  · Fusible", "  · Relais ● ◻"]
    branche(page, "catalogue", "Électricité/Fusible").click()
    page.locator("#ajouter").get_by_role("button").click()
    total("134.50")
    assert lignes(page, "devis")[3] == ["Électricité/Fusible", "1", "0.50"]
    # Une ligne de moins.
    page.locator('#devis .ft-row[data-r="1"] .ft-del').click()
    total("44.50")
    assert [ligne_[0] for ligne_ in lignes(page, "montants")] == ["Visserie/Vis M4", "Électricité/Relais", "Électricité/Fusible"]
    page.locator("#arreter").get_by_role("button").click()
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    ferme(page)
    assert i.sortie() == 0


def test_l_exemple_dans_l_editeur(atelier):  # noqa: F811
    """L'exemple DemoVueTableur, tel qu'un workspace neuf le reçoit : sa ligne « IHM » ouvre le canevas, qui montre
    chaque élément tel que la fenêtre s'ouvrira — le tarif et ses clés, un arbre et des tableaux encore vides, que le
    diagramme remplira. Un clic sur un titre du tarif, choisi, règle sa colonne. L'onglet n'est pas modifié, et l'outil n'y
    trouve rien à redire."""
    srv, page, _ = atelier
    ouvre_l_onglet(page, "DemoVueTableur")
    lu_ = sur_le_disque(os.path.join(srv.workspace, "DemoVueTableur"))
    assert lu_["format"] == 8 and [(e["id"], e["kind"]) for e in lu_["items"] if "var" in e] == [
        ("catalogue", "tree"), ("ajouter", "button"), ("devis", "table"), ("montants", "table"), ("tarif", "table"), ("total", "big"), ("arreter", "button")]
    vues = canevas(page)["places"]
    assert {n: v[:2] for n, v in vues.items()} == {e["id"]: [e["x"], e["y"]] for e in lu_["items"]}
    assert page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    assert pose(page, "catalogue").evaluate("(b) => b.querySelector('.fe-tree').innerText") == "aucune branche"
    assert [dessine(page, nom)["pied"] for nom in ("devis", "montants", "tarif")] == [["+ Ligne", "tableau vide"], ["tableau vide"], ["+ Clé"]]
    assert dessine(page, "tarif")["lignes"][0] == ["Main-d'œuvre", "45.00"] and len(dessine(page, "tarif")["lignes"]) == 6
    choisit(page, "devis")
    assert canevas(page)["sorte"] == "Commande — tableau de clusters « Ligne »" and choix_de(page, "vi-col") == ["1. Article (article)", "2. Quantité (quantité)", "3. Prix (€) (prix)"]
    choisit(page, "tarif")
    clique_le_titre(page, "tarif", "0")
    assert fiche_lue(page, "vi-col-title", "vi-col-w", "vi-col-digits") == ["Prix (€)", "80", "2"] and dessine(page, "tarif")["titres"] == ["Article", "Prix (€) ■"]
    assert not canevas(page)["modifie"] and verifie_le_projet(srv, "DemoVueTableur") == []


# --- l'aide ----------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_un_tableur(atelier):  # noqa: F811
    """« ? », dans la fiche d'un tableur, mène au sujet « Dessiner l'IHM », qui dit la forme et renvoie à « Face-avant » : ce qu'il
    montre de chaque sorte de valeur, et qu'un tableau de clusters commence vide ; comment on règle une case ; ses lignes,
    ses clés, ses colonnes ; choisir, copier et coller ; ses colonnes, dans la fiche ; ses autres réglages. Le sujet « Vue
    web » dit aussi l'exemple, et que la fenêtre de bureau les dessine et les joue de même."""
    srv, page, _ = atelier
    ouvre_la_vue(srv, page, ELEMENTS)
    choisit(page, "voies")
    page.locator('#inspector .insp-title-line .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    corps = aide.locator(".help-body")
    for texte in ("Un tableur, un arbre", "deux formes de la palette : l'une pour un tableau, une matrice, un dictionnaire, l'autre pour un texte", "sont dans « Face-avant »",
                  "un clic sur le titre d'une colonne, ou sur une branche, de l'élément choisi seul la désigne dans sa fiche", "Un script de la page lit et règle la valeur entière",
                  "« DemoVueTableur » : un devis — un arbre, le catalogue, et trois tableurs", "une clé de plus au tarif est une branche de plus",
                  "Le tableur et l'arbre dans une fenêtre de bureau", "elle les dessine et les joue comme la page : on saisit dans une case", "échangent les mêmes cases avec un tableur du bureau",
                  "Du doigt, un appui choisit et un glissement fait défiler"):
        expect(corps).to_contain_text(texte)
    assert corps.locator("dd code", has_text="filaire.lire('devis')").count() == 1 and "`" not in corps.inner_text()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("un afficheur, un grand afficheur, un afficheur 7 segments, une barre, un cadran, un réservoir, un thermomètre, une horloge ; un tableur, un arbre, un explorateur de fichiers ; un afficheur d'image",
                  "Un tableau de clusters : une ligne par élément, une colonne par champ", "un tableau à deux dimensions, une matrice : une case par valeur", "un dictionnaire : ses clés, puis leur valeur",
                  "Un tableau de clusters commence vide : on le remplit à la main, ou le diagramme écrit ses premières lignes dans une variable locale",
                  "Régler une case d'un tableur", "double-clic, Entrée ou F2, ou se mettre à taper", "Entrée valide et descend, Tab valide et va à droite, Échap rend ce qu'il y avait",
                  "Suppr vide les cases choisies", "Un cluster dans une case se lit, et ne s'y règle pas",
                  "« + Ligne » en ajoute une au bout, comme Tab dans la dernière case ; Inser, au-dessus", "comme Ctrl+Suppr ; Alt+↑ et Alt+↓ la déplacent", "« + Clé » en ajoute une, dont on tape aussitôt le nom",
                  "« Ajouter des lignes », dans la fiche, à « Non » : seules ses cases se règlent",
                  "Choisir, copier, coller dans un tableur", "Ctrl+C, Ctrl+X et Ctrl+V échangent des cases avec un tableur du bureau", "ce qu'une case n'a pas pu prendre est compté au pied du tableur",
                  "« Colonnes », dans la fiche d'un tableur", "« Titre », « Largeur », « Décimales » pour des nombres à virgule, « Cachée »", "un double-clic lui rend sa largeur",
                  "« Titres des colonnes », « Rang des lignes », « Lignes rayées », « Suivre la fin »", "tant qu'on ne remonte pas"):
        expect(corps).to_contain_text(texte)
    assert "`" not in corps.inner_text()
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
