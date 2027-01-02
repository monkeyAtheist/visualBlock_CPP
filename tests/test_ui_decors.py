"""Des traits, des formes, des cadres dessinés (après la 0.62), à l'écran, joués par Chromium.

Dans la fenêtre d'un programme : ce que peint chaque figure, ses facettes, son dégradé, son ombre ; un titre qui interrompt le
trait d'un cadre ; ce que le diagramme règle pendant que le programme tourne ; la souris qui passe au travers, sauf où un clic est
attendu ; d'autres fenêtres, dont les dessins naissent cachés. Dans la fenêtre d'une face-avant. Dans l'onglet « IHM » : la
famille « Traits et formes » de la palette, la fiche d'un trait, d'une forme, d'un cadre, celle de plusieurs, un trait qu'on
tourne ou qu'on allonge, un cadre posé sur une plaque, une page reprise à la main. Sur la face-avant d'un VI. L'aide.

Le programme de ces essais, et les mêmes planches dans la page et dans la fenêtre de bureau : tests/test_vue_bureau_decors.py ; les
calculs, sous Node : tests/editeur.test.mjs ; le modèle et sa vérification : tests/test_decors.py.

    python3 -m pytest tests/test_ui_decors.py
"""
import io
import json
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli, wire
from test_face_avant import boucle, projet
from test_ihm import avec_ihm
from test_proprietes import prop
from test_ui import app, box_of, browser, saved_vi  # noqa: F401
from test_ui_face_avant import ecrit, execute, face, item, modifier, utiliser
from test_ui_structures import save
from test_ui_vue_apercu import apercu
from test_ui_vue_dessinee import (
    canevas, choisit, choisit_aussi, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, glisse, pose, regle, sur_le_disque,
)
from test_ui_vue_reprise import reprend
from test_ui_vue_style import montre
from test_ui_vue_web import atelier, fenetre, sans_fenetre  # noqa: F401
from test_vue_bureau_decors import A_CLIQUER, FIGURES, LES_TROIS, cadre, forme, programme_des_decors, trait

Photo = pytest.importorskip("PIL.Image")

BLEU, GRIS = (0x21, 0x60, 0xC4), (0x80, 0x80, 0x80)

# --- le programme de ces essais ------------------------------------------------------------------------------------------------

PLAQUE = {"fill": "#808080", "borderWidth": 4}
ELEMENTS = [
    forme("socle", 10, 212, 205, 116, fill="#808080", borderWidth=0), *LES_TROIS, *A_CLIQUER, *(forme("fig_" + f, 10 + 100 * k, 330, 90, 60, figure=f, fill="#2160c4", borderWidth=0) for k, f in enumerate(FIGURES)),
    forme("sort", 10, 410, 90, 60, relief="raised", **PLAQUE), forme("creux", 110, 410, 90, 60, relief="sunken", **PLAQUE), forme("grave", 210, 410, 90, 60, relief="etched", **PLAQUE),
    forme("degrade", 310, 410, 90, 60, fill="#ff0000", fade="#0000ff", borderWidth=0), forme("ombre", 410, 410, 90, 60, fill="#808080", borderWidth=0, shadow=True), forme("vide", 510, 410, 90, 60, hollow=True, borderWidth=3),
    trait("tirets", 10, 490, w=90, thick=4, dash="dash", color="#2160c4"), trait("points", 110, 490, w=90, thick=4, dash="dot", color="#2160c4"), trait("double", 210, 490, w=90, thick=6, dash="double", color="#2160c4"),
    forme("filets", 640, 10, 90, 60, dash="double", borderWidth=6, border="#2160c4", hollow=True), trait("saillant", 640, 90, w=100, thick=6, relief="raised"),
    forme("creuse", 640, 110, 90, 60, hollow=True, relief="raised", borderWidth=6, border="#2160c4"), forme("creusee", 640, 180, 90, 60, hollow=True, relief="sunken", borderWidth=6),
    cadre("nuit", 440, 100, 150, 60, "Nuit", relief="raised", fill="#203040"), cadre("jour", 440, 180, 150, 60, "Jour", relief="raised", fill="#fff8e0"),
    trait("biais", 310, 480, way="down", w=90, h=50, thick=4, color="#2160c4"), forme("plaque", 430, 480, 170, 55, fill="#808080", borderWidth=0), cadre("dessus", 440, 490, 150, 40, "Titre", border="#2160c4", borderWidth=2),
    {"id": "va_dedans", "kind": "goto", "to": "#Dedans", "text": "Dedans", "x": 620, "y": 350, "w": 80}, {"id": "va_apart", "kind": "goto", "to": "#Apart", "text": "À part", "x": 710, "y": 350, "w": 80},
    *[e for nom, parent in (("Dedans", {"parent": "!main"}), ("Apart", {})) for e in (
        {"id": nom, "kind": "popup", **parent, "x": 0, "y": 700 if parent else 900, "w": 200, "h": 130},
        forme("forme_" + nom, 10, 10, 90, 60, relief="raised", **{"in": nom}, **PLAQUE), trait("trait_" + nom, 10, 90, w=120, thick=4, ends="end", color="#2160c4", **{"in": nom}))]]


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    d = programme_des_decors(tmp_path_factory.mktemp("decors"), "Decors", "web", ELEMENTS)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Decors")


@pytest.fixture
def ouvre(programme, fenetre):  # noqa: F811
    """Ouvre la page du programme, dans une fenêtre où tout tient."""
    def ouvrir(*args):
        i, page, problemes = fenetre(programme, *args, largeur=800, hauteur=540)
        expect(element(page, "fig_rect").locator(".fd-face")).to_have_count(1)
        page.evaluate("filaire.ready.then(() => null)")
        return i, page, problemes
    return ouvrir


class Vue:
    """Ce que la page montre, en couleurs qu'on lit point par point ; un point se compte du coin d'un élément."""

    def __init__(self, page, ou=None):
        self.image = Photo.open(io.BytesIO(page.screenshot())).convert("RGB")
        self.page, self.ou = page, ou

    def pixel(self, x, y):
        return self.image.getpixel((int(x), int(y)))

    def dans(self, nom, *points):
        b = element(self.page, nom).bounding_box()
        return [self.pixel(b["x"] + x, b["y"] + y) for x, y in points]


def traces(page, nom):
    """Ce que trace le dessin d'un élément : pour chaque ligne du SVG, sa classe et son tracé."""
    return element(page, nom).locator(".fd-art path").evaluate_all("(l) => l.map((e) => [e.getAttribute('class') || '', e.getAttribute('d')])")


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

# Des points de chaque figure, dans sa boîte de 90 sur 60 : ce qu'elle peint, et ce qu'elle laisse.
PEINTS = {
    "rect": [(2, 2), (87, 57), (45, 30)], "ellipse": [(45, 2), (3, 30), (45, 57), (45, 30)], "triangle": [(45, 6), (5, 57), (84, 57)],
    "diamond": [(45, 3), (4, 30), (85, 30), (45, 56)], "hexagon": [(4, 30), (24, 2), (66, 57), (86, 30)], "arrow": [(86, 30), (3, 30), (3, 17), (57, 5), (57, 54)]}
LAISSES = {
    "rect": [(-3, 30), (92, 30)], "ellipse": [(3, 3), (86, 56)], "triangle": [(12, 12), (78, 12)], "diamond": [(12, 9), (78, 9), (12, 51), (78, 51)],
    "hexagon": [(3, 5), (87, 55)], "arrow": [(6, 10), (6, 50), (84, 8), (84, 52)]}


def test_ce_que_peint_chaque_figure(ouvre):
    """Un rectangle, une ellipse, un triangle, un losange, un hexagone, une flèche remplissent leur boîte à leur façon. Un trait en
    tirets commence et finit par un tiret ; en points, par un point ; double, il laisse son milieu. En diagonale, il va d'un coin à
    l'autre."""
    _, page, _ = ouvre()
    vu = Vue(page)
    papier = vu.pixel(4, 4)
    for figure in FIGURES:
        assert vu.dans("fig_" + figure, *PEINTS[figure]) == [BLEU] * len(PEINTS[figure]), figure
        assert vu.dans("fig_" + figure, *LAISSES[figure]) == [papier] * len(LAISSES[figure]), figure
    assert vu.dans("tirets", (2, 2), (9, 2), (87, 2)) == [BLEU] * 3 and papier in vu.dans("tirets", *((x, 2) for x in range(10, 30)))
    # Des points ronds : le milieu du premier et celui du dernier sont aux deux bouts du trait.
    assert vu.dans("points", (0, 2), (89, 2), (90, 2)) == [BLEU] * 3 and vu.dans("points", (4, 2)) == [papier]
    assert vu.dans("double", (40, 0), (40, 1), (40, 2), (40, 3), (40, 4), (40, 5)) == [BLEU, BLEU, papier, papier, BLEU, BLEU]
    assert vu.dans("filets", *((45, y) for y in range(7))) == [BLEU, BLEU, papier, papier, BLEU, BLEU, papier]
    assert vu.dans("biais", (3, 3), (45, 25), (86, 46)) == [BLEU] * 3 and vu.dans("biais", (60, 12), (20, 38)) == [papier] * 2


def test_le_relief_le_degrade_et_l_ombre(ouvre):
    """La lumière vient d'en haut à gauche : une plaque en relief a ses bords du haut et de gauche plus clairs qu'elle, les deux
    autres plus sombres ; en creux, l'inverse ; gravée, l'un puis l'autre. Un dégradé va du haut vers le bas ; une ombre dépasse
    en bas ; sans fond, on voit au travers. Le thème sombre garde le sens de la lumière."""
    _, page, _ = ouvre()
    clair = lambda c: sum(c) - sum(GRIS)                                                                   # noqa: E731
    for theme in ("light", "dark"):
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
        vu = Vue(page)
        papier = vu.pixel(4, 4)
        bords = {nom: [clair(c) for c in vu.dans(nom, (45, 2), (2, 30), (45, 57), (87, 30), (45, 30))] for nom in ("sort", "creux")}
        assert all(c > 40 for c in bords["sort"][:2]) and all(c < -40 for c in bords["sort"][2:4]) and bords["sort"][4] == 0, (theme, bords)
        assert all(c < -40 for c in bords["creux"][:2]) and all(c > 40 for c in bords["creux"][2:4]) and bords["creux"][4] == 0, (theme, bords)
        # Un filet sombre détache du fond une plaque qui en sort ou s'y enfonce ; pas ce qui est gravé.
        assert clair(vu.dans("sort", (45, 0))[0]) < bords["sort"][0] - 20 and [c for c, _ in traces(page, "sort")].count("fd-rim fd-hair") == 1, theme
        assert not any("fd-hair" in c for c, _ in traces(page, "grave"))
        haut = [clair(c) for c in vu.dans("grave", (45, 1), (45, 2), (45, 56), (45, 58))]
        assert haut[0] < -20 and haut[1] > 20 and haut[2] < -20 and haut[3] > 20, (theme, haut)
        d = vu.dans("degrade", (45, 1), (45, 30), (45, 58))
        assert d[0][0] > 245 and d[0][2] < 10 and d[2][0] < 10 and d[2][2] > 245 and all(abs(c - 127) < 6 for c in (d[1][0], d[1][2])), d
        assert vu.dans("vide", (45, 30)) == [papier] != vu.dans("vide", (1, 30))
        sous = vu.dans("ombre", (45, 62), (45, -4))
        assert sum(sous[0]) < sum(papier) - (30 if theme == "light" else 3) and sum(sous[1]) > sum(papier) - 6, (theme, sous, papier)
        # Sans fond, un relief est au ton de sa bordure si elle en a un, sinon du papier — comme un trait en relief, dont la moitié du
        # bas est dans l'ombre. Un trait sans couleur est à l'encre.
        haut, bas, milieu = vu.dans("creuse", (45, 3), (45, 57), (45, 30))
        assert sum(haut) > sum(BLEU) + 40 > sum(bas) + 80 and haut[2] > haut[0] and bas[2] > 2 * bas[0] and milieu == papier, (theme, haut, bas, milieu)
        ombres = [vu.dans("creusee", (45, 3))[0], vu.dans("saillant", (50, 4))[0]]
        assert max(abs(x - y) for x, y in zip(*ombres)) <= 2 and sum(papier) - 330 < sum(ombres[0]) < sum(papier) - 25, (theme, ombres, papier)
        assert sum(vu.dans("saillant", (50, 1))[0]) >= sum(papier), theme
        encre = page.evaluate("() => { const e = document.body.appendChild(document.createElement('i')); e.style.color = 'var(--ink)'; const c = getComputedStyle(e).color; e.remove(); return c.match(/[0-9]+/g).map(Number); }")
        assert vu.dans("trait", (100, 0), (100, 1)) == [tuple(encre[:3])] * 2, (theme, encre)


def test_le_titre_d_un_cadre_pose_sur_une_plaque(ouvre):
    """Le titre d'un cadre a derrière lui le papier de la feuille ; posé sur une plaque, il la laisse voir : c'est le trait du cadre
    qui s'interrompt, en haut seulement, et sur la largeur qu'a le titre à cet instant. Sur un fond qui rendrait ses lettres
    illisibles — sombre dans le thème clair, clair dans le sombre —, un cadre dessiné lui rend le papier."""
    _, page, _ = ouvre()
    vu = Vue(page)
    titre = element(page, "dessus").locator(".fd-title").bounding_box()
    y = element(page, "dessus").bounding_box()["y"]
    au_bord = [vu.pixel(x, y + 1) for x in (titre["x"] + 1, titre["x"] + titre["width"] - 2, titre["x"] - 3, titre["x"] + titre["width"] + 3)]
    assert au_bord == [GRIS, GRIS, BLEU, BLEU], au_bord
    assert element(page, "dessus").locator(".fd-art").get_attribute("aria-hidden") == "true" and element(page, "dessus").inner_text() == "Titre"
    assert vu.dans("dessus", *((x, 39) for x in range(0, 150, 7))) == [BLEU] * 22
    assert vu.pixel(titre["x"] + titre["width"] + 25, y + 1) == BLEU
    # Ses lettres s'élargissent, sans que le cadre change de taille : le trait s'interrompt plus loin.
    coupe = "() => document.querySelector('#dessus clipPath path').getAttribute('d')"
    avant = page.evaluate(coupe)
    element(page, "dessus").locator(".fd-title").evaluate("(e) => { e.style.letterSpacing = '8px'; }")
    page.wait_for_function(f"(avant) => ({coupe})() !== avant", arg=avant)
    vu, large = Vue(page), element(page, "dessus").locator(".fd-title").bounding_box()
    assert large["width"] > titre["width"] + 30 and [vu.pixel(large["x"] + large["width"] + x, y + 1) for x in (-3, 3)] == [GRIS, BLEU]
    fonds = lambda: [element(page, n).locator(".fd-title").evaluate("(e) => getComputedStyle(e).backgroundColor") != "rgba(0, 0, 0, 0)" for n in ("nuit", "jour")]      # noqa: E731
    assert fonds() == [True, False]
    page.evaluate("() => { document.documentElement.dataset.theme = 'dark'; }")
    assert fonds() == [False, True]


def test_un_reglage_que_le_diagramme_ecrit(ouvre):
    """Le nœud « Propriétés » change une figure, sa bordure, un sens, des pointes, un relief : la page redessine ; un texte vide rend
    le réglage d'office."""
    _, page, _ = ouvre()
    avant = {n: traces(page, n) for n in ("forme", "trait", "cadre")}
    assert len(avant["forme"]) == 2 and avant["trait"] == [["fd-stroke", "M0 1L200 1"]]
    ecrire = lambda **v: page.evaluate("(v) => Promise.all(Object.entries(v).map(([nom, x]) => filaire.set(nom, x)))", v)      # noqa: E731
    ecrire(figure="arrow", pointe="up", fond="#2160c4", epais=0, large=120, bouts="both", couleur="#2160c4", relief="etched")
    ecrire(écrire=True)
    expect(element(page, "forme")).to_have_css("width", "120px")
    page.wait_for_function("document.querySelectorAll('#forme .fd-art path').length === 1")
    vu = Vue(page)
    assert vu.dans("forme", (60, 8), (60, 100), (10, 62), (6, 100)) == [BLEU, BLEU, BLEU, vu.pixel(4, 4)]      # la pointe en haut, le fût dessous
    expect(element(page, "trait").locator(".fd-head")).to_have_count(2)
    assert element(page, "trait").locator(".fd-stroke").count() == 1                                      # une flèche reste à plat
    ecrire(bouts="", sens="v", large=-1, epais=4)
    expect(element(page, "trait").locator(".fd-stroke")).to_have_count(2)                                 # sans pointes, le voilà gravé : ses deux moitiés
    page.wait_for_function("(n) => document.querySelectorAll('#cadre .fd-art path').length > n", arg=len(avant["cadre"]))      # et le cadre, qui a retrouvé une bordure
    assert [element(page, "trait").evaluate(f"(e) => e.{c}") for c in ("offsetWidth", "offsetHeight")] == [4, 200]
    ecrire(figure="", pointe="", fond="", epais=-1, relief="", sens="", couleur="")
    page.wait_for_function("document.querySelector('#trait .fd-art path')?.getAttribute('d') === 'M0 1L200 1'")
    page.wait_for_function("(n) => document.querySelectorAll('#cadre .fd-art path').length === n", arg=len(avant["cadre"]))
    assert traces(page, "trait") == avant["trait"] and [[c for c, _ in traces(page, n)] for n in ("forme", "cadre")] == [[c for c, _ in avant[n]] for n in ("forme", "cadre")]
    # Le cadre est posé sur une plaque : redessiné, il l'est toujours, et son titre la laisse voir.
    assert avant["cadre"] and element(page, "cadre").locator(".fd-art").count() == 1


def test_la_souris_passe_au_travers(ouvre):
    """Une forme, un trait, un cadre devant une commande laissent la souris l'atteindre ; celui dont un clic est attendu le prend, et
    son VI de rappel apprend de qui il vient."""
    _, page, _ = ouvre()
    centre = lambda nom: page.mouse.click(*(lambda b: (b["x"] + b["width"] / 2, b["y"] + b["height"] / 2 + 6))(element(page, nom).bounding_box()))      # noqa: E731
    centre("muette")
    expect(element(page, "dessous").locator("input")).to_be_focused()
    assert element(page, "clics").inner_text().strip() == "0"
    for n, nom in enumerate(("cible", "fleche", "encadre"), 1):
        assert element(page, nom).evaluate("(e) => getComputedStyle(e.firstElementChild).cursor") == "pointer", nom
        centre(nom)
        expect(element(page, "clics")).to_contain_text(str(n))
        expect(element(page, "source")).to_contain_text(nom)
    expect(element(page, "dessous2").locator("input")).not_to_be_focused()


def test_dans_d_autres_fenetres(ouvre):
    """Un dessin prend la taille de sa boîte : celui d'une fenêtre fermée n'en a pas encore, et se fait quand elle s'ouvre, dans la
    page ou dans une page à elle."""
    _, page, _ = ouvre()
    assert element(page, "forme_Dedans").locator(".fd-art path").count() == 0
    element(page, "va_dedans").click()
    with page.expect_popup() as ouverte:
        element(page, "va_apart").click()
    for ou, nom in ((page, "Dedans"), (ouverte.value, "Apart")):
        expect(element(ou, "forme_" + nom).locator(".fd-face")).to_have_count(1)
        expect(element(ou, "trait_" + nom).locator(".fd-head")).to_have_count(1)
        vu = Vue(ou)
        plaque = vu.dans("forme_" + nom, (45, 30), (45, 2), (45, 57))
        assert plaque[0] == GRIS and sum(plaque[1]) > sum(GRIS) + 40 and sum(plaque[2]) < sum(GRIS) - 40, (nom, plaque)
        haut = element(ou, "trait_" + nom).bounding_box()["height"] / 2
        assert vu.dans("trait_" + nom, (3, haut), (112, haut), (116, haut - 4)) == [BLEU, BLEU, vu.pixel(4, 100)], nom


# La face-avant du VI principal, dans la fenêtre du programme : des traits — la hauteur qu'un fichier donne à un trait couché, la
# largeur d'un trait debout ne comptent pas —, des formes, l'une sous un indicateur, une horloge que rien ne met à l'heure ; dans un
# panneau, une plaque et son cadre.
SUR_LA_FACE = [
    {"var": "tours", "x": 60, "y": 60}, {"id": "d1", "kind": "line", "name": "Trait1", "x": 40, "y": 420, "w": 300, "h": 90, "thick": 4, "color": "#2160c4"},
    {"id": "d2", "kind": "shape", "name": "Forme1", "x": 460, "y": 40, "w": 120, "h": 80, "relief": "raised", **PLAQUE}, {"id": "d3", "kind": "frame", "name": "Cadre1", "x": 470, "y": 60, "w": 100, "h": 50, "text": "Marche"},
    {"id": "d4", "kind": "clock", "name": "Horloge1", "x": 460, "y": 150, "w": 110, "hideLabel": True}, {"id": "d5", "kind": "shape", "name": "Forme2", "x": 40, "y": 40, "w": 220, "h": 90, "fill": "#808080"},
    {"id": "d6", "kind": "line", "name": "Trait2", "x": 440, "y": 40, "w": 70, "h": 200, "way": "v"}, {"id": "d7", "kind": "clock", "name": "Horloge2", "x": 280, "y": 40, "dial": "digits"},
    {"id": "d8", "kind": "panel", "name": "Panneau1", "x": 460, "y": 290, "w": 150, "h": 120}, {"id": "d9", "kind": "shape", "name": "Forme3", "x": 10, "y": 10, "w": 120, "h": 90, "in": "d8", **PLAQUE},
    {"id": "d10", "kind": "frame", "name": "Cadre2", "x": 20, "y": 30, "w": 90, "h": 50, "text": "Zone", "in": "d8"}, {"id": "d11", "kind": "clock", "name": "Horloge3", "x": 280, "y": 130}]


def sur_la_face():
    """La boucle de tests/test_face_avant.py et ces éléments ; à chaque tour, « pas » règle l'épaisseur de la bordure de Cadre1."""
    noeuds, fils, variables, elements = boucle(SUR_LA_FACE)
    noeuds[0]["frames"][0]["nodes"].append(prop("P", 200, 480, ["=borderWidth"], {"decor": "d3"}))
    noeuds[0]["frames"][0]["wires"].append(wire(50, ("rp", "out"), ("P", "=borderWidth")))
    return noeuds, fils, variables, elements


def test_dans_la_fenetre_d_une_face_avant(tmp_path, fenetre):  # noqa: F811
    """La fenêtre d'un programme qui montre la face-avant de son VI : ses traits, ses formes — une plaque reste sous l'indicateur
    qu'elle porte —, un cadre sur sa plaque, qu'un nœud « Propriétés » redessine, et une horloge sans variable, qui marche."""
    d = avec_ihm(projet(str(tmp_path), {"Main": sur_la_face()}, nom="Face"), {"on": True, "title": "Face", "zone": {"x": 0, "y": 0, "w": 620, "h": 480}, "stop": "arreter"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    _, page, _ = fenetre(os.path.join(d, "build", "bin", "Face"), largeur=640, hauteur=500)
    boite = lambda nom: page.locator(f'.face-item[data-key="d:{nom}"]')                                     # noqa: E731
    expect(boite("d1").locator(".fd-stroke")).to_have_count(1)
    for nom in ("d3", "d10"):
        expect(boite(nom).locator(".fd-art")).to_have_count(1)
    vu, b, t = Vue(page), boite("d2").bounding_box(), boite("d1").bounding_box()
    tours = page.locator('.face-item[data-key="v:tours"] output').bounding_box()
    assert vu.pixel(tours["x"] + 3, tours["y"] + 3) != GRIS == vu.pixel(tours["x"] - 6, tours["y"] + 3)
    assert [boite("d6").bounding_box()[c] for c in ("width", "height")] == [2, 200]
    assert [vu.pixel(b["x"] + x, b["y"] + y) for x, y in ((60, 60), (5, 70))] == [GRIS] * 2 and vu.pixel(t["x"] + 150, t["y"] + 1) == BLEU and [t["width"], t["height"]] == [300, 4]
    heure = boite("d4").locator("svg")
    dite = heure.get_attribute("aria-label")
    assert re.search(r"\d\d:\d\d:\d\d$", dite), dite
    expect(heure).not_to_have_attribute("aria-label", dite)
    pas = page.locator('.face-item[data-key="v:pas"] input')
    pas.fill("5")
    pas.press("Enter")
    expect(boite("d3").locator(".fd-rim")).to_have_attribute("stroke-width", "5")


# --- dans l'éditeur : l'onglet « IHM » --------------------------------------------------------------------------------------

def cles(page):
    """Les réglages que la fiche montre d'un dessin, dans l'ordre : ce qu'il dessine, puis son apparence."""
    lues = page.evaluate("() => [...document.querySelectorAll('#inspector [data-key]')].map((e) => e.dataset.key)")
    voulues = "figure turn way ends dash thick color relief shadow font size bold italic ink fill fade hollow border borderWidth radius".split()
    return [k[3:] for k in lues if k[3:] in voulues]


def place(page, nom):
    return canevas(page)["places"][nom]


# Ce que pose chaque ligne de « Traits et formes » : (sa marque, l'élément qui en naît, sa taille sur le canevas, ce qu'il enregistre).
POSES = [("line", "trait1", [200, 2], {}), ("line-v", "trait2", [2, 200], {"way": "v"}), ("line-end", "trait3", [200, 10], {"ends": "end"}),
         ("shape", "forme1", [140, 90], {}), ("shape-round", "forme2", [140, 90], {"radius": 12}), ("shape-ellipse", "forme3", [140, 90], {"figure": "ellipse"}),
         ("shape-triangle", "forme4", [140, 90], {"figure": "triangle"}), ("shape-raised", "forme5", [140, 90], {"relief": "raised"}), ("shape-sunken", "forme6", [140, 90], {"relief": "sunken"}),
         ("frame-etched", "cadre1", [240, 160], {"relief": "etched"})]


def test_la_palette_et_la_fiche(atelier):  # noqa: F811
    """« Traits et formes » a dix lignes, qui posent chacune un dessin tout fait. Sa fiche le règle d'après des images : la figure, où
    elle pointe, le sens d'un trait, ses pointes, son style, son relief ; ce qui n'a pas d'effet ne se montre pas. Rien n'est à lier."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 900, "h": 700}, "items": []})
    # Chaque ligne montre ce qu'elle pose, chaque choix de la fiche ce qu'il donne : un dessin, pas une boîte vide.
    signes = lambda ou: page.locator(ou).evaluate_all("(l) => l.map((e) => e.querySelectorAll('.fd-art path').length)")      # noqa: E731
    assert len(signes('.vd-side [data-key="sec-pal-drawings"] .vd-pal')) == 10 and min(signes('.vd-side [data-key="sec-pal-drawings"] .vd-pal')) > 0
    for marque, nom, taille, _ in POSES:
        page.locator(f'.vd-pal[data-kind="{marque}"]').click()
        expect(fiche(page, "vi-id")).to_have_value(nom)
        assert place(page, nom)[2:] == taille, nom
        expect(page.locator("#inspector .insp-kind")).to_have_text("Décor de la vue")
        expect(pose(page, nom).locator(".fd-art")).to_have_count(1)
    enregistre(page)
    ecrits = sur_le_disque(d)
    assert ecrits["format"] == 14 and {e["id"]: {k: v for k, v in e.items() if k not in ("id", "kind", "x", "y", "text")} for e in ecrits["items"]} == {n: r for _, n, _, r in POSES}, ecrits
    # Une forme arrive derrière tout ce qui n'en est pas une, et devant les autres : elle ne cache rien de ce qu'on a posé.
    assert [e["id"] for e in ecrits["items"]] == [n for _, n, _, _ in POSES if n.startswith("forme")] + [n for _, n, _, _ in POSES if not n.startswith("forme")], ecrits
    # Une forme.
    choisit(page, "forme1")
    assert cles(page) == ["figure", "dash", "relief", "shadow", "fill", "fade", "hollow", "border", "borderWidth", "radius"], cles(page)
    assert signes('#inspector [data-key^="vi-figure-"]') == [2] * 6
    fiche(page, "vi-figure-arrow").click()
    expect(fiche(page, "vi-turn")).to_have_count(1)
    assert "radius" not in cles(page) and fiche(page, "vi-turn-right").get_attribute("class").split()[-1] == "on"
    un = lambda: next(e for e in sur_le_disque(d)["items"] if e["id"] == "forme1")                         # noqa: E731
    fiche(page, "vi-turn-down").click()
    expect(fiche(page, "vi-turn-down")).to_have_class(re.compile(r"\bon\b"))
    fiche(page, "vi-turn-right").click()                                                         # vers la droite, comme d'office : rien à écrire
    expect(fiche(page, "vi-turn-right")).to_have_class(re.compile(r"\bon\b"))
    enregistre(page)
    assert un()["figure"] == "arrow" and "turn" not in un(), un()
    fiche(page, "vi-turn-down").click()
    fiche(page, "vi-relief-raised").click()
    expect(fiche(page, "vi-dash")).to_have_count(0)                                              # en relief, la bordure est pleine
    regle(page, "vi-hollow", "1")
    expect(fiche(page, "vi-fill")).to_have_count(0)
    regle(page, "vi-hollow", "0")
    fiche(page, "vi-relief-flat").click()
    fiche(page, "vi-dash-dot").click()
    expect(pose(page, "forme1").locator(".fd-rim.dots")).to_have_count(1)
    assert choix_de(page, "vi-fade")[0] == "Aucun" and choix_de(page, "vi-fill")[0] == "D'office"
    regle(page, "vi-fade", "green")
    expect(pose(page, "forme1").locator("linearGradient")).to_have_count(1)
    regle(page, "vi-shadow", "1")
    expect(pose(page, "forme1").locator(".fd-art")).to_have_class(re.compile(r"\bfd-cast\b"))
    # Une ellipse ne pointe nulle part : son réglage s'en va avec la flèche.
    enregistre(page)
    assert {k: v for k, v in un().items() if k not in ("x", "y")} == {"id": "forme1", "kind": "shape", "figure": "arrow", "turn": "down", "dash": "dot", "shadow": True, "fade": "green"}, un()
    fiche(page, "vi-figure-ellipse").click()
    expect(fiche(page, "vi-turn")).to_have_count(0)
    enregistre(page)
    assert "turn" not in un() and un()["figure"] == "ellipse"
    # Un trait : une flèche reste à plat ; un trait en relief n'a que deux façons de l'être.
    choisit(page, "trait1")
    assert cles(page) == ["way", "ends", "dash", "thick", "color", "relief", "shadow"], cles(page)
    assert fiche(page, "vi-relief").locator("[data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)") == ["vi-relief-flat", "vi-relief-raised", "vi-relief-etched"]
    assert fiche(page, "vi-ends-end").locator(".fd-head").evaluate("(e) => getComputedStyle(e).stroke") == "none"      # une pointe est pleine, sans contour
    fiche(page, "vi-ends-both").click()
    expect(fiche(page, "vi-relief")).to_have_count(0)
    assert place(page, "trait1")[2:] == [200, 10]
    regle(page, "vi-thick", 6)
    expect(pose(page, "trait1")).to_have_css("height", "22px")
    regle(page, "vi-thick", 900)
    expect(fiche(page, "vi-thick")).to_have_value("60")
    regle(page, "vi-thick", "")
    regle(page, "vi-color", "red")
    fiche(page, "vi-ends-none").click()
    fiche(page, "vi-relief-etched").click()
    expect(pose(page, "trait1").locator(".fd-stroke")).to_have_count(2)
    # Un cadre a son titre et ses lettres en plus.
    choisit(page, "cadre1")
    assert cles(page) == ["dash", "relief", "shadow", "font", "size", "bold", "italic", "ink", "fill", "fade", "border", "borderWidth", "radius"] or cles(page)[:2] == ["relief", "shadow"], cles(page)
    fiche(page, "vi-relief-flat").click()
    expect(pose(page, "cadre1").locator(".fd-frame")).to_have_count(1)                             # à plat, c'est le cadre d'avant
    enregistre(page)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-2000:]


def test_un_trait_se_tourne_et_s_allonge(atelier):  # noqa: F811
    """Un trait couché n'a qu'une poignée, à son bout : tirer règle sa longueur ; sa fiche dit « Longueur ». Tourné, il la garde ; en
    diagonale, il prend une boîte, qu'on tire par son coin. Ctrl+Z revient d'un pas. Ce qu'un fichier dit de sa taille en travers ne
    compte pas ; « Même largeur », « Même hauteur » lui laissent la sienne. Enfoncé, il est ce que la fiche nomme gravé."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 14, "window": {"w": 640, "h": 480}, "items": [
        trait("t", 40, 60, w=160, h=90), forme("f", 300, 60, 100, 80), trait("v", 460, 60, way="v", w=70, h=120), trait("c", 300, 300, w=100, thick=6, relief="sunken")]})
    poignees = lambda nom: pose(page, nom).locator(".face-grip").evaluate_all("(l) => l.map((g) => g.dataset.grip)")      # noqa: E731

    def tire(nom, laquelle, dx, dy):
        g = box_of(pose(page, nom).locator(f'.face-grip[data-grip="{laquelle}"]'))
        glisse(page, g["x"] + g["width"] / 2, g["y"] + g["height"] / 2, dx, dy)
    choisit(page, "t")
    assert poignees("t") == ["e", "turn"] and poignees("f") == ["e", "se", "turn"]      # l'une tire, l'autre tourne
    tire("t", "e", 60, 30)
    assert place(page, "t") == [40, 60, 220, 2]
    expect(fiche(page, "vi-w")).to_have_value("220")
    assert "Longueur" in page.locator("#inspector").inner_text() and fiche(page, "vi-h").count() == 0
    fiche(page, "vi-way-v").click()
    expect(fiche(page, "vi-h")).to_have_value("220")
    assert place(page, "t") == [40, 60, 2, 220] and poignees("t") == ["s", "turn"] and fiche(page, "vi-w").count() == 0
    g, b = box_of(pose(page, "t").locator('.face-grip[data-grip="s"]')), box_of(pose(page, "t"))
    assert abs(g["y"] + g["height"] / 2 - b["y"] - b["height"]) < 8, (g, b)                         # sa poignée est à son pied
    tire("t", "s", 40, -60)
    assert place(page, "t") == [40, 60, 2, 160]
    enregistre(page)
    assert sur_le_disque(d)["items"][0] == {"id": "t", "kind": "line", "x": 40, "y": 60, "way": "v", "h": 160}, sur_le_disque(d)["items"][0]
    fiche(page, "vi-way-down").click()
    expect(fiche(page, "vi-w")).to_have_count(1)
    assert place(page, "t") == [40, 60, 100, 160] and poignees("t") == ["e", "se", "turn"]
    tire("t", "se", 20, 30)
    assert place(page, "t") == [40, 60, 120, 190]
    fiche(page, "vi-way-h").click()
    expect(fiche(page, "vi-h")).to_have_count(0)
    assert place(page, "t") == [40, 60, 120, 2]
    page.keyboard.press("Escape")
    page.keyboard.press("Control+z")
    assert place(page, "t") == [40, 60, 120, 190]
    enregistre(page)
    assert sur_le_disque(d)["items"][0] == {"id": "t", "kind": "line", "x": 40, "y": 60, "w": 120, "h": 190, "way": "down"}, sur_le_disque(d)["items"][0]
    # Un trait debout et une forme : la même hauteur, la sienne d'abord ; pas la même largeur.
    choisit(page, "f")
    choisit_aussi(page, "v")
    for cle in ("w", "h"):
        page.locator(f'#inspector [data-key="vw-size-{cle}"]').click()
    enregistre(page)
    apres = {e["id"]: e for e in sur_le_disque(d)["items"]}
    assert [apres["f"][c] for c in "wh"] == [100, 120] and [apres["v"].get(c) for c in "wh"] == [70, 120], apres      # le fichier disait 70 : on n'y touche pas
    choisit(page, "c")
    expect(fiche(page, "vi-relief-etched")).to_have_class(re.compile(r"\bon\b"))


def test_un_cadre_devant_sa_plaque(atelier):  # noqa: F811
    """Un cadre se dessine derrière ce qu'il entoure, mais devant la plaque posée avant lui : il se voit, se choisit d'un clic, et la
    plaque laisse voir ce qui est derrière son titre. « Mettre derrière » le remet sous elle."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {"format": 14, "window": {"w": 640, "h": 480}, "items": [
        forme("plaque", 40, 40, 300, 200, fill="#808080"), cadre("reglages", 60, 70, 200, 120, "Réglages"), {"id": "gain", "kind": "field", "var": "gain", "x": 80, "y": 100}]})
    assert list(canevas(page)["places"]) == ["plaque", "reglages", "gain"]
    devant = lambda x, y: page.evaluate("""([x, y]) => { const f = document.querySelector('.vd-page').shadowRoot; const s = f.querySelector('.vd-sheet').getBoundingClientRect();
        return f.elementFromPoint(s.left + x, s.top + y)?.closest('.vue-item')?.dataset.key ?? null; }""", [x, y])                       # noqa: E731
    assert [devant(61, 150), devant(300, 60), devant(100, 125)] == ["reglages", "plaque", "gain"]
    expect(pose(page, "reglages").locator(".fd-art")).to_have_count(1)
    pose(page, "reglages").click(position={"x": 2, "y": 60})
    expect(fiche(page, "vi-id")).to_have_value("reglages")
    page.locator('.vd-bar [data-key="vd-back"]').click()
    assert list(canevas(page)["places"]) == ["reglages", "plaque", "gain"]
    expect(pose(page, "reglages").locator(".fd-art")).to_have_count(0)
    assert devant(61, 150) == "plaque"


def test_une_forme_lachee_dans_un_panneau(atelier):  # noqa: F811
    """Une forme se range sous les éléments qui l'entourent : ceux de son panneau quand on l'y lâche, pas ceux de la feuille."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 5, "window": {"w": 640, "h": 480}, "items": [
        {"id": "tours", "kind": "field", "var": "tours", "x": 20, "y": 20}, {"id": "p", "kind": "panel", "x": 260, "y": 40, "w": 300, "h": 260, "text": "Panneau"},
        {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 20, "in": "p"}]})
    page.locator('.vd-pal[data-kind="shape"]').drag_to(page.locator(".vd-sheet"), target_position={"x": 400, "y": 220})
    expect(fiche(page, "vi-id")).to_have_value("forme1")
    enregistre(page)
    assert [(e["id"], e.get("in")) for e in sur_le_disque(d)["items"]] == [("tours", None), ("p", None), ("forme1", "p"), ("gain", "p")]


def test_plusieurs_dessins_a_la_fois(atelier):  # noqa: F811
    """La fiche de plusieurs éléments choisis règle ce qu'ils ont en commun, d'après les mêmes images ; elle dit ce qui diffère. Un
    seul geste, une seule annulation."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 14, "window": {"w": 640, "h": 480}, "items": [
        trait("t", 40, 40), forme("a", 40, 80, 100, 60), forme("b", 200, 80, 100, 60, figure="triangle", relief="raised"), cadre("c", 40, 200, 100, 60, "Titre")]})
    choisit(page, "a")
    choisit_aussi(page, "b")
    expect(fiche(page, "vw-figure")).to_have_count(1)
    assert fiche(page, "vw-figure").locator(".on").count() == 0 and fiche(page, "vw-turn").count() == 0
    fiche(page, "vw-figure-hexagon").click()
    fiche(page, "vw-relief-sunken").click()
    enregistre(page)
    lus = lambda: {e["id"]: {k: v for k, v in e.items() if k not in ("id", "kind", "x", "y", "w", "h", "text")} for e in sur_le_disque(d)["items"]}      # noqa: E731
    assert lus() == {"t": {}, "a": {"figure": "hexagon", "relief": "sunken"}, "b": {"figure": "hexagon", "relief": "sunken"}, "c": {}}, lus()
    choisit_aussi(page, "c")
    expect(fiche(page, "vw-figure")).to_have_count(0)                                             # un cadre n'a pas de figure
    choisit_aussi(page, "t")
    expect(fiche(page, "vw-shadow")).to_have_count(1)
    assert fiche(page, "vw-fill").count() == 0                                                    # un trait n'a pas de fond
    regle(page, "vw-shadow", "1")
    enregistre(page)
    assert all(r.get("shadow") is True for r in lus().values()), lus()
    page.keyboard.press("Control+z")
    enregistre(page)
    assert not any("shadow" in r for r in lus().values()), lus()


REPRISE = {"format": 14, "window": {"w": 520, "h": 380}, "items": [
    forme("plaque", 20, 20, 300, 200, fill="#808080", radius=12, shadow=True), cadre("reglages", 40, 50, 200, 120, "Réglages"), trait("t", 20, 250, w=300, thick=5, ends="both", color="red"),
    forme("fleche", 340, 40, 120, 80, figure="arrow", relief="raised", borderWidth=4), trait("v", 480, 20, way="v", h=200, dash="dash"), {"id": "tours", "kind": "field", "var": "tours", "x": 60, "y": 90}]}
DESSINS = """() => Object.fromEntries([...document.querySelectorAll('#filaire-feuille > .vue-item')].map((b) => [b.id, [b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight, getComputedStyle(b).zIndex,
    [...b.querySelectorAll('.fd-art path')].map((p) => (p.getAttribute('class') || '') + ' ' + p.getAttribute('d') + ' ' + getComputedStyle(p).fill.replace(/fade-\\d+/, 'fade') + ' ' + getComputedStyle(p).stroke)]]))"""


def test_une_page_reprise_a_la_main(atelier):  # noqa: F811
    """« Reprendre la page à la main… » écrit chaque trait, chaque forme en une boîte qui dit ce qu'elle dessine ; le module de Filaire
    l'y dessine comme la page dessinée le faisait."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, REPRISE)
    cadre_ = apercu(page)
    cadre_.wait_for_function("document.querySelectorAll('#filaire-feuille .fd-art path').length > 12")
    dessinee = cadre_.evaluate(DESSINS)
    assert [len(dessinee[n][5]) for n in ("plaque", "reglages", "t", "v")] == [2, 2, 3, 1] and len(dessinee["fleche"][5]) > 5, {n: len(b[5]) for n, b in dessinee.items()}
    assert dessinee["reglages"][4] == "1"                                                         # le cadre est devant sa plaque, au rang des autres éléments
    montre(page, "Dessin")
    reprend(page)
    with open(os.path.join(d, "ihm", "principale", "index.html"), encoding="utf-8") as f:
        ecrite = f.read()
    assert """data-filaire='{"kind":"line","ends":"both","thick":5,"color":"red"}'""" in ecrite or '"kind":"line"' in ecrite, ecrite[-3000:]
    assert ecrite.count('"kind":"shape"') == 2 and ecrite.count('"kind":"line"') == 2 and "<svg" not in ecrite, ecrite[-3000:]
    cadre_ = apercu(page)
    cadre_.wait_for_function("document.querySelectorAll('#filaire-feuille .fd-art path').length > 12")
    assert cadre_.evaluate(DESSINS) == dessinee


# --- sur la face-avant d'un VI --------------------------------------------------------------------------------------------------

def decor(page, nom):
    return page.locator(f'.face-item[data-key="d:{nom}"]')


def fa(page, cle):
    return page.locator(f'#inspector [data-key="fa-{cle}"]')


def test_sur_la_face_avant(app):  # noqa: F811
    """La palette d'une face-avant a les mêmes traits et les mêmes formes, sous leur ID ; ils se règlent par les mêmes images, et se
    tirent de même. Une horloge s'y pose sans variable, et montre l'heure du PC. Le VI passe au format 55, et s'exécute seul."""
    srv, page = app
    ecrit(srv, page, "Face", {"Main": boucle([])})
    face(page)
    modifier(page)
    avant = page.locator(".face-item").count()
    dessins = page.locator('.vd-side [data-key="sec-pal-drawings"] .vd-pal')
    assert dessins.all_inner_texts() == ["Trait horizontal", "Trait vertical", "Flèche", "Rectangle", "Rectangle arrondi", "Ellipse", "Triangle", "Plaque en relief", "Plaque en creux", "Cadre gravé"]
    for n, (nom, ident, titre) in enumerate((("d1", "Trait1", "Trait"), ("d2", "Trait2", "Trait"), ("d3", "Trait3", "Trait"), ("d4", "Forme1", "Forme")), 1):
        dessins.nth(n - 1).click()
        expect(page.locator(".face-item")).to_have_count(avant + n)
        expect(fa(page, "id")).to_have_value(ident)
        expect(page.locator("#inspector .insp-title")).to_have_text(titre)
        assert page.locator("#inspector .insp-kind").inner_text() == "Décor de la face-avant"
    fa(page, "figure-ellipse").click()
    fa(page, "relief-raised").click()
    expect(decor(page, "d4").locator(".fd-art path").nth(4)).to_be_attached()
    page.locator('.vd-side [data-key="sec-pal-indicators"] .vd-pal[data-kind="clock"]').click()
    expect(fa(page, "id")).to_have_value("Horloge1")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — l'heure du PC")
    horloge = decor(page, "d5").locator("svg")
    assert re.search(r"\d\d:\d\d:\d\d$", horloge.get_attribute("aria-label"))
    dite = horloge.get_attribute("aria-label")
    expect(horloge).not_to_have_attribute("aria-label", dite)
    # Devant, derrière : dans l'ordre de la face-avant, par la fiche ou au clic droit.
    ordre = lambda: page.locator('.face-item[data-key^="d:"]').evaluate_all("(l) => l.map((e) => e.dataset.key.slice(2))")      # noqa: E731
    fa(page, "back").click()
    assert ordre() == ["d5", "d1", "d2", "d3", "d4"]
    fa(page, "front").click()
    assert ordre() == ["d1", "d2", "d3", "d4", "d5"]
    decor(page, "d4").click(button="right")
    page.locator(".menu button", has_text="Mettre derrière").click()
    assert ordre() == ["d4", "d1", "d2", "d3", "d5"]
    page.keyboard.press("Control+z")
    assert ordre() == ["d1", "d2", "d3", "d4", "d5"]
    # Un trait : sa poignée, sa longueur, son sens.
    b = decor(page, "d1").bounding_box()
    page.mouse.click(b["x"] + 5, b["y"] + 1)
    expect(fa(page, "id")).to_have_value("Trait1")
    assert decor(page, "d1").locator(".face-grip").evaluate_all("(l) => l.map((g) => g.dataset.grip)") == ["e", "turn"]
    fa(page, "w").fill("260")
    fa(page, "w").press("Enter")
    expect(decor(page, "d1")).to_have_css("width", "260px")
    fa(page, "dash-dot").click()
    expect(decor(page, "d1").locator(".fd-stroke.dots")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Face", "Main")
    assert vi["format"] == 55 and [{k: v for k, v in i.items() if k not in ("x", "y")} for i in vi["panel"]["items"] if "kind" in i] == [
        {"id": "d1", "kind": "line", "name": "Trait1", "w": 260, "dash": "dot"}, {"id": "d2", "kind": "line", "name": "Trait2", "way": "v"}, {"id": "d3", "kind": "line", "name": "Trait3", "ends": "end"},
        {"id": "d4", "kind": "shape", "name": "Forme1", "figure": "ellipse", "relief": "raised"}, {"id": "d5", "kind": "clock", "name": "Horloge1", "design": "soft", "hideLabel": True}], vi["panel"]["items"]
    utiliser(page)
    expect(decor(page, "d1").locator(".face-grip")).to_have_count(0)
    execute(page, "En cours…")
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    dite = horloge.get_attribute("aria-label")
    expect(horloge).not_to_have_attribute("aria-label", dite)
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


def test_une_face_avant_qu_on_rouvre(app):  # noqa: F811
    """Un VI qu'on rouvre a ses traits, ses formes, ses horloges : chacun à sa taille, avec ses poignées et sa fiche. Un trait debout se
    tire par son pied, et n'a pas de largeur à régler ; celui qu'on raccourcit va jusqu'à deux carreaux."""
    srv, page = app
    ecrit(srv, page, "Rouverte", {"Main": sur_la_face()})
    face(page)
    modifier(page)
    tailles = page.locator('.face-item[data-key^="d:"]').evaluate_all("(l) => Object.fromEntries(l.map((e) => [e.dataset.key.slice(2), [e.offsetWidth, e.offsetHeight]]))")
    assert {n: tailles[n] for n in ("d1", "d2", "d5", "d6", "d9")} == {"d1": [300, 4], "d2": [120, 80], "d5": [220, 90], "d6": [2, 200], "d9": [120, 90]}, tailles
    assert tailles["d4"][0] == 110 and tailles["d7"][0] == 180 and tailles["d11"] == [130, 150], tailles      # une horloge a la taille qu'elle a quand elle montre une variable
    poignees = lambda nom: decor(page, nom).locator(":scope > .face-grip").evaluate_all("(l) => l.map((g) => g.dataset.grip)")      # noqa: E731
    assert {n: poignees(n) for n in ("d1", "d2", "d4", "d6", "d7")} == {
        "d1": ["e", "turn"], "d2": ["e", "se", "turn"], "d4": ["e", "se"], "d6": ["s", "turn"], "d7": ["e", "se"]}
    assert [decor(page, n).locator(".fd-art").count() for n in ("d3", "d10")] == [1, 1]            # un cadre est devant sa plaque, sur la feuille et dans un panneau

    def prend(nom, touche=None):
        """Choisit un décor d'un clic sur son bord : ce qui est dedans, ou dessus, prendrait le clic ailleurs."""
        if touche:
            page.keyboard.down(touche)
        decor(page, nom).dispatch_event("pointerdown", {"button": 0, "buttons": 1, "ctrlKey": bool(touche), "pointerId": 1, "bubbles": True})
        page.mouse.up()
        if touche:
            page.keyboard.up(touche)
        expect(decor(page, nom)).to_have_class(re.compile(r"\bselected\b"))
    prend("d7")
    expect(fa(page, "id")).to_have_value("Horloge2")
    expect(fa(page, "alone")).to_have_text("Montre l'heure du PC")
    assert all(fa(page, cle).count() == 1 for cle in ("label", "hideLabel", "dial", "dimmed", "ink", "w", "h"))
    # Un nœud « Propriétés » qui la vise offre les réglages d'une horloge, avant même que l'analyse l'ait vue.
    assert page.evaluate("""async () => { const { possibleKinds, ihmChoices } = await import('/js/ihmprops.js'); const { activeDoc } = await import('/js/store.js');
        return [possibleKinds({ sort: 'decor', id: 'x' }, { panel: [{ id: 'x', kind: 'clock' }] }), ihmChoices({ props: { decor: 'd7' } }, activeDoc()).some((c) => c.id === 'dial')]; }""") == [["clock"], True]
    prend("d6")
    expect(fa(page, "id")).to_have_value("Trait2")
    assert [fa(page, cle).count() for cle in ("w", "h")] == [0, 1]
    ecrits = lambda: {i["id"]: i for i in saved_vi(srv, "Rouverte", "Main")["panel"]["items"] if "kind" in i}      # noqa: E731

    def tire(nom, laquelle, dx, dy):
        g = box_of(decor(page, nom).locator(f':scope > .face-grip[data-grip="{laquelle}"]'))
        glisse(page, g["x"] + g["width"] / 2, g["y"] + g["height"] / 2, dx, dy)
    tire("d6", "s", 30, -80)
    expect(fa(page, "h")).to_have_value("120")
    prend("d1")
    expect(fa(page, "id")).to_have_value("Trait1")
    assert [fa(page, cle).count() for cle in ("w", "h")] == [1, 0]
    tire("d1", "e", -270, 30)
    expect(fa(page, "w")).to_have_value("30")
    save(page)
    assert {c: ecrits()["d6"].get(c) for c in "wh"} == {"w": 70, "h": 120} and {c: ecrits()["d1"].get(c) for c in "wh"} == {"w": 30, "h": 90}, ecrits()      # en travers, ce que le fichier disait
    # Plusieurs à la fois : ce qu'ils dessinent se règle ensemble ; la même largeur laisse un trait debout comme il est.
    prend("d2")
    prend("d6", "Control")
    expect(fa(page, "relief")).to_have_count(1)
    assert fa(page, "figure").count() == 0 and fa(page, "shadow").count() == 1
    fa(page, "size-w").click()
    fa(page, "size-h").click()
    save(page)
    assert [[ecrits()[n].get(c) for c in "wh"] for n in ("d2", "d6")] == [[120, 120], [70, 120]], ecrits()
    # Au travail, le diagramme règle la bordure de Cadre1, qui reste devant sa plaque.
    utiliser(page)
    execute(page, "En cours…")
    pas = item(page, "pas").locator("input")
    pas.fill("5")
    pas.press("Enter")
    expect(decor(page, "d3").locator(".fd-rim")).to_have_attribute("stroke-width", "5")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- l'aide ---------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_les_traits_et_les_formes(app):  # noqa: F811
    """« Face-avant » dit ce qu'on pose et comment cela se règle ; « Dessiner l'IHM » y renvoie."""
    _, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("« Traits et formes »", "« Direction »", "« Pointes de flèche »", "« Style du trait »", "« Dégradé vers »", "« Sans fond »", "« Relief », « Ombre »", "« Devant », « Derrière »"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    expect(aide.locator(".help-body")).to_contain_text("Traits et formes")
    assert json.dumps(aide.locator(".help-body").inner_text()).count("`") == 0
