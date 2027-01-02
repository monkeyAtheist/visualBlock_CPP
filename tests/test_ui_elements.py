"""Les formes à échelle et les interrupteurs d'une IHM, à l'écran. Dans la fenêtre d'un programme, jouée par Chromium : un
cadran — son aiguille, ses graduations, ses zones de couleur, son repère —, une barre graduée, une barre debout, un
réservoir, un thermomètre, un grand afficheur, une glissière debout ; tous suivent le programme ; le bouton rotatif se
tourne au clavier et à la souris, et sa valeur est prise à chaque pas ou au relâchement ; l'interrupteur à bascule,
l'interrupteur à levier, le bouton lumineux, le voyant carré et sa couleur ; l'exemple DemoTableauDeBord ; la hauteur
réglée, qui est celle du dessin ; ce que les zones peignent sur ce qui est rempli ; le couvercle d'un réservoir. Dans
l'éditeur : la palette de l'onglet « IHM » et la fiche d'un élément gradué — couleur, graduations, repère, zones de
couleur et jeux tout faits, remplissage, couvercle, sens, taille des lettres —, le format du modèle qui en résulte ; ce qu'on
tape dans une liste de la fiche, puis un clic aussitôt ; les mêmes formes et la même fiche sur la face-avant d'un VI, qui
s'exécute avec elles, la place et la taille au pixel ; l'aide.

Ce que la table des éléments dit, ce que le cœur en lit et le format 4 de vue.ihm.json sont dans tests/test_elements.py ;
le calcul d'une échelle (web/js/scale.js), dans tests/editeur.test.mjs.

    python3 -m pytest tests/test_ui_elements.py
"""
import os
import re
import shutil

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from test_core import cli, node, wire
from test_elements import EXEMPLE
from test_face_avant import projet
from test_ui import app, box_of, browser, saved_vi  # noqa: F401
from test_ui_face_avant import choisit as choisit_sur_la_face
from test_ui_face_avant import ecrit, execute, face, item, modifier, sans_famille, utiliser
from test_ui_interface import clic_pose, tape
from test_ui_structures import save
from test_ui_variables import count_requests, idle
from test_ui_vue_dessinee import ARBRE, canevas, choisit, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, glisse, pose, regle, sur_le_disque
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_variables import rd, var, wr
from test_vue_web import vue

# La famille de design ouvre l'« Apparence » de la fiche, et y montre un échantillon de chacune (tests/test_ui_familles.py).
DESIGN = ["design", *("design-" + f for f in ("ink", "soft", "relief", "desk", "neon"))]

# --- les programmes de ces essais ------------------------------------------------------------------------------------------------


def recopie():
    """Un VI qui tourne jusqu'à « arrêter » : à chaque tour, « régime » prend « consigne », « niveau » prend « pas » et
    « alarme » prend « marche »."""
    interieur = ([rd("rc", "consigne", 40, 40), wr("wr", "regime", 300, 40), rd("rk", "pas", 40, 110), wr("wn", "niveau", 300, 110), rd("rm", "marche", 40, 180),
                  wr("wa", "alarme", 300, 180), rd("rs", "arreter", 40, 260), node("c5", "const.i32", 40, 340, value=5), node("at", "time.wait", 200, 330)],
                 [wire(1, ("rc", "out"), ("wr", "in")), wire(2, ("rk", "out"), ("wn", "in")), wire(3, ("rm", "out"), ("wa", "in")), wire(4, ("rs", "out"), ("L", "stop")),
                  wire(5, ("c5", "out"), ("at", "ms"))])
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 520, "h": 440, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("consigne", "consigne", "f64", "in", 12.5), var("pas", "pas", "i32", "in", 3), var("marche", "marche", "bool", "in", False),
                 var("arreter", "arrêter", "bool", "in", False), var("regime", "régime", "f64", "out", 0), var("niveau", "niveau", "i32", "out", 0),
                 var("alarme", "alarme", "bool", "out", False)]
    return [L], [], variables


# Chaque forme à échelle : « régime » suit « consigne » (12,5 au départ), « niveau » suit « pas » (3).
CADRANS = {"format": 4, "window": {"w": 780, "h": 600, "stop": "arreter"}, "items": [
    {"id": "consigne", "kind": "knob", "var": "consigne", "x": 20, "y": 20, "min": 0, "max": 50, "step": 0.5, "unit": "V", "digits": 1},
    {"id": "pas", "kind": "knob", "var": "pas", "x": 200, "y": 20, "min": 0, "max": 10, "when": "commit", "zones": [{"from": 8, "color": "red"}], "mark": 5},
    {"id": "cadran", "kind": "gauge", "var": "regime", "x": 380, "y": 20, "min": 0, "max": 50, "unit": "V", "digits": 1, "color": "green", "mark": 40,
     "zones": [{"from": 30, "color": "amber"}, {"from": 45, "color": "red"}]},
    {"id": "nu", "kind": "gauge", "var": "regime", "x": 600, "y": 20, "w": 160, "h": 150, "max": 50, "scale": False, "readout": False},
    {"id": "barre", "kind": "bar", "var": "regime", "x": 20, "y": 240, "max": 50, "scale": True, "ticks": 2, "mark": 40, "readout": False, "zones": [{"from": 25, "color": "red"}]},
    {"id": "simple", "kind": "bar", "var": "regime", "x": 20, "y": 330, "max": 50},
    {"id": "debout", "kind": "bar", "var": "regime", "x": 260, "y": 240, "dir": "v", "max": 50, "color": "#2060c0"},
    {"id": "cuve", "kind": "tank", "var": "niveau", "x": 380, "y": 240, "max": 10, "unit": "L"},
    {"id": "thermo", "kind": "thermo", "var": "niveau", "x": 520, "y": 240, "max": 10, "mark": 8},
    {"id": "grand", "kind": "big", "var": "regime", "x": 620, "y": 240, "w": 150, "unit": "V", "digits": 2, "size": 30, "color": "blue"},
    {"id": "glissiere", "kind": "slider", "var": "consigne", "x": 20, "y": 400, "dir": "v", "min": 0, "max": 50},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 620, "y": 520, "text": "Arrêter"},
]}
# Les interrupteurs : « alarme » suit « marche », que quatre éléments règlent.
INTERRUPTEURS = {"format": 4, "window": {"w": 560, "h": 320, "stop": "arreter"}, "items": [
    {"id": "bascule", "kind": "rocker", "var": "marche", "x": 20, "y": 20},
    {"id": "levier", "kind": "toggle", "var": "marche", "x": 200, "y": 20, "onText": "en marche", "offText": "à l'arrêt"},
    {"id": "lumineux", "kind": "lit", "var": "marche", "x": 20, "y": 120, "text": "Marche", "color": "amber"},
    {"id": "tenu", "kind": "lit", "var": "marche", "x": 200, "y": 120, "action": "switch-hold"},
    {"id": "voyant", "kind": "led", "var": "alarme", "x": 380, "y": 20, "color": "#c00", "shape": "square"},
    {"id": "rond", "kind": "led", "var": "alarme", "x": 380, "y": 120, "color": "blue"},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 380, "y": 240, "text": "Arrêter"},
]}
# Des hauteurs réglées, à côté de ce qui n'en a pas ; des zones peintes à leur place ou fondues ; un couvercle.
JEU = [{"from": 0, "color": "green"}, {"from": 30, "color": "amber"}, {"from": 40, "color": "red"}]
TAILLES = {"format": 4, "window": {"w": 1000, "h": 640, "stop": "arreter"}, "items": [
    {"id": "mince", "kind": "bar", "var": "regime", "x": 20, "y": 20, "max": 50, "scale": True},
    {"id": "epaisse", "kind": "bar", "var": "regime", "x": 240, "y": 20, "h": 90, "max": 50, "scale": True, "zones": JEU, "paint": "zones"},
    {"id": "nue", "kind": "bar", "var": "regime", "x": 460, "y": 20, "h": 60, "max": 50, "hideLabel": True, "zones": JEU[1:], "paint": "blend"},
    {"id": "etroite", "kind": "bar", "var": "regime", "x": 680, "y": 20, "dir": "v", "max": 50},
    {"id": "large", "kind": "bar", "var": "regime", "x": 780, "y": 20, "w": 140, "h": 180, "dir": "v", "max": 50, "zones": JEU, "paint": "blend"},
    {"id": "ouverte", "kind": "tank", "var": "niveau", "x": 20, "y": 220, "max": 10},
    {"id": "plate", "kind": "tank", "var": "niveau", "x": 140, "y": 220, "max": 10, "lid": "flat"},
    {"id": "dome", "kind": "tank", "var": "niveau", "x": 260, "y": 220, "max": 10, "lid": "dome"},
    {"id": "fin", "kind": "thermo", "var": "niveau", "x": 380, "y": 220, "max": 10},
    {"id": "gros", "kind": "thermo", "var": "niveau", "x": 480, "y": 220, "w": 114, "h": 270, "max": 10},
    {"id": "voyant", "kind": "led", "var": "alarme", "x": 620, "y": 220, "h": 90},
    {"id": "muet", "kind": "led", "var": "alarme", "x": 780, "y": 220, "w": 150, "h": 90, "hideText": True},
    {"id": "bascule", "kind": "rocker", "var": "marche", "x": 620, "y": 320, "h": 80},
    {"id": "case", "kind": "check", "var": "marche", "x": 780, "y": 320, "w": 60, "h": 100},
    {"id": "lumineux", "kind": "lit", "var": "marche", "x": 620, "y": 420, "h": 70},
    {"id": "champ", "kind": "field", "var": "consigne", "x": 780, "y": 430, "h": 80},
    {"id": "glissiere", "kind": "slider", "var": "consigne", "x": 20, "y": 430, "h": 90, "max": 50},
    {"id": "grand", "kind": "big", "var": "regime", "x": 240, "y": 510, "w": 300, "h": 110, "digits": 1},
    {"id": "arret", "kind": "button", "var": "arreter", "x": 620, "y": 530, "w": 200, "h": 80, "text": "Arrêter"},
]}
VUES = {"Cadrans": CADRANS, "Interrupteurs": INTERRUPTEURS, "Tailles": TAILLES}


class Programmes:
    """Les programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = os.path.join(self.racine, nom)
            if nom == "DemoTableauDeBord":
                shutil.copytree(EXEMPLE, d)
            else:
                vue(projet(self.racine, {"Main": recopie()}, nom=nom), VUES[nom], {})
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("elements"))


# Ce qu'un élément gradué dessine, lu dans la page : les textes, le nombre, un style ou un attribut de ce qu'un sélecteur
# désigne dans sa boîte. « racine » : là où chercher la boîte de ce nom.
LIT = """
const lit = (boite) => ({
  textes: (sel) => [...boite.querySelectorAll(sel)].map((e) => e.textContent),
  compte: (sel) => boite.querySelectorAll(sel).length,
  style: (sel, prop) => boite.querySelector(sel)?.style.getPropertyValue(prop) ?? null,
  attribut: (sel, nom) => boite.querySelector(sel)?.getAttribute(nom) ?? null,
  classes: (sel) => [...(boite.querySelector(sel)?.classList ?? [])],
});
"""


def gradues(page):
    """Ce que montrent les éléments de la vue « Cadrans », lu en une fois."""
    return page.evaluate("() => {" + LIT + """
        const de = (id) => lit(document.getElementById(id));
        const c = de('cadran'), nu = de('nu'), b = de('barre'), s = de('simple'), d = de('debout'), cuve = de('cuve'), t = de('thermo'), g = de('grand'), gl = de('glissiere');
        return {
          cadran: { aiguille: c.attribut('.fe-needle', 'transform'), chiffres: c.textes('.fe-dial-value'), unite: c.textes('.fe-dial-unit'), echelle: c.textes('.fe-dial-text'),
                    traits: [c.compte('.fe-dial-tick:not(.minor)'), c.compte('.fe-dial-tick.minor')], zones: [c.compte('.fe-zone'), c.compte('.fe-zone-cap')],
                    repere: c.compte('.fe-dial-mark'), dit: c.attribut('svg', 'aria-label'), couleur: c.style('.fe', '--tc') },
          nu: { aiguille: nu.attribut('.fe-needle', 'transform'), echelle: nu.compte('.fe-dial-text') + nu.compte('.fe-dial-tick'), chiffres: nu.compte('.fe-dial-value'),
                dit: nu.attribut('svg', 'aria-label') },
          barre: { piste: b.classes('.fe-track'), echelle: b.textes('.fe-tick-text'), plein: b.style('.fe-fill', 'width'), repere: [b.style('.fe-mark', 'left'), b.attribut('.fe-mark', 'title')],
                   chiffres: b.compte('.fe-readout'), teinte: b.style('.fe-fill', 'background') },
          simple: { corps: [...document.querySelector('#simple .fe-body').children].map((e) => e.className), plein: s.style('.fe-fill', 'width'), chiffres: s.textes('.fe-readout') },
          debout: { debout: d.classes('.fe').filter((x) => x === 'fe-upright' || x === 'fe-tall'), plein: [d.style('.fe-fill', 'height'), d.style('.fe-fill', 'width')],
                    echelle: d.compte('.fe-scale'), chiffres: d.textes('.fe-readout'), couleur: d.style('.fe', '--tc') },
          cuve: { plein: cuve.style('.fe-fill', 'height'), echelle: cuve.textes('.fe-tick-text'), petits: cuve.compte('.fe-tick.minor'), chiffres: cuve.textes('.fe-readout') },
          thermo: { plein: t.style('.fe-fill', 'height'), boule: t.compte('.fe-bulb'), repere: t.style('.fe-mark', 'bottom') },
          grand: { chiffres: g.textes('.fe-big-value'), unite: g.textes('.fe-big-unit'), lettres: g.style('.fe-big', 'font-size'), couleur: g.style('.fe', '--tc') },
          glissiere: [gl.attribut('.fe-range', 'orient'), document.querySelector('#glissiere .fe-range').value, gl.textes('.fe-readout')],
        }; }""")


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_les_formes_a_echelle_dans_la_fenetre(programmes, fenetre):
    """Chaque forme à échelle dessine sa valeur : l'aiguille d'un cadran à son angle — l'arc tourne de 240° —, ses
    graduations, ses petits traits, ses zones de couleur, son repère, sa valeur et son unité au centre ; un cadran nu ; une
    barre graduée à trois valeurs, son repère, sans chiffres ; une barre sans rien de plus, qui reste ce qu'elle était ; une
    barre debout, à sa couleur ; un réservoir d'entiers, ses petits traits ; un thermomètre et sa boule ; un grand
    afficheur, son unité, la taille de ses lettres ; une glissière debout. Tous suivent le programme, et ce qui est rempli
    prend la couleur de la zone où est la valeur."""
    i, page, _ = fenetre(programmes["Cadrans"], largeur=780, hauteur=600)
    expect(element(page, "cadran").locator(".fe-dial-value")).to_have_text("12.5")
    expect(element(page, "cuve").locator(".fe-readout")).to_have_text("3 L")
    vu = gradues(page)
    assert vu["cadran"] == {"aiguille": "translate(100 96) rotate(-60.00)", "chiffres": ["12.5"], "unite": ["V"], "echelle": ["0", "10", "20", "30", "40", "50"], "traits": [6, 20],
                            "zones": [2, 1], "repere": 1, "dit": "12.5 V", "couleur": "var(--t-bool)"}
    assert vu["nu"] == {"aiguille": "translate(100 96) rotate(-60.00)", "echelle": 0, "chiffres": 0, "dit": "12.5"}
    assert vu["barre"] == {"piste": ["fe-track", "scaled"], "echelle": ["0", "25", "50"], "plein": "25%", "repere": ["80%", "Repère : 40"], "chiffres": 0, "teinte": ""}
    assert vu["simple"] == {"corps": ["fe-bar", "fe-readout"], "plein": "25%", "chiffres": ["12.5"]}
    assert vu["debout"] == {"debout": ["fe-upright", "fe-tall"], "plein": ["25%", ""], "echelle": 0, "chiffres": ["12.5"], "couleur": "#2060c0"}
    assert vu["cuve"] == {"plein": "30%", "echelle": ["0", "2", "4", "6", "8", "10"], "petits": 5, "chiffres": ["3 L"]}
    assert vu["thermo"] == {"plein": "30%", "boule": 1, "repere": "80%"}
    assert vu["grand"] == {"chiffres": ["12.50"], "unite": ["V"], "lettres": "30px", "couleur": "var(--t-i32)"}
    assert vu["glissiere"] == ["vertical", "12.5", ["12.5"]]
    # Leur taille d'office, et celle qu'on leur donne ; debout, une barre et une glissière sont plus hautes que larges.
    tailles = page.evaluate("""() => Object.fromEntries(['cadran', 'nu', 'consigne', 'cuve', 'thermo', 'debout', 'glissiere', 'grand'].map((id) => {
        const b = document.getElementById(id); return [id, [b.offsetWidth, b.offsetHeight]]; }))""")
    assert tailles == {"cadran": [200, 172], "nu": [160, 150], "consigne": [150, 150], "cuve": [110, 190], "thermo": [90, 200], "debout": [80, 180], "glissiere": [80, 180],
                       "grand": [150, tailles["grand"][1]]}, tailles
    # Le programme change : tout suit. Au-dessus de 25, la barre graduée prend la couleur de sa zone.
    page.evaluate("filaire.set('consigne', 47)")
    expect(element(page, "cadran").locator(".fe-dial-value")).to_have_text("47.0")
    expect(element(page, "grand").locator(".fe-big-value")).to_have_text("47.00")
    vu = gradues(page)
    assert (vu["cadran"]["aiguille"], vu["cadran"]["dit"], vu["nu"]["aiguille"]) == ("translate(100 96) rotate(105.60)", "47.0 V", "translate(100 96) rotate(105.60)")
    assert (vu["barre"]["plein"], vu["barre"]["teinte"], vu["simple"]["plein"], vu["simple"]["chiffres"], vu["debout"]["plein"]) == ("94%", "var(--err)", "94%", ["47"], ["94%", ""])
    page.evaluate("filaire.set('pas', 9)")
    expect(element(page, "cuve").locator(".fe-readout")).to_have_text("9 L")
    vu = gradues(page)
    assert (vu["cuve"]["plein"], vu["thermo"]["plein"]) == ("90%", "90%")
    # Hors de l'échelle, une valeur reste au bout : l'aiguille ne fait pas le tour.
    page.evaluate("filaire.set('consigne', 400)")
    expect(element(page, "grand").locator(".fe-big-value")).to_have_text("400.00")
    vu = gradues(page)
    assert (vu["cadran"]["aiguille"], vu["cadran"]["chiffres"], vu["barre"]["plein"]) == ("translate(100 96) rotate(120.00)", ["400.0"], "100%")


def rotatif(page, nom):
    """Ce que dit un bouton rotatif, lu en une fois : sa valeur écrite, ce qu'il annonce, l'angle de son repère, son arc
    rempli, et s'il est tenu."""
    return page.evaluate("""(nom) => { const b = document.getElementById(nom); const s = b.querySelector('.fe-rotary'); return {
        ecrit: b.querySelector('.fe-dial-value')?.textContent ?? null, annonce: ['role', 'aria-valuemin', 'aria-valuemax', 'aria-valuenow', 'aria-valuetext'].map((a) => s.getAttribute(a)),
        angle: b.querySelector('.fe-pointer').getAttribute('transform'), arc: b.querySelector('.fe-reach').getAttribute('d'), tenu: b.querySelector('.fe').classList.contains('down') }; }""", nom)


def autour(page, nom, degres, rayon=40):
    """Un point de l'écran autour du centre d'un bouton rotatif : à cet angle (0 vers le haut, dans le sens des aiguilles
    d'une montre), à ce rayon dans les mesures de son dessin (150 × 132, son centre en 75, 70 : KNOB, web/js/elements.js)."""
    return page.evaluate("""([nom, degres, rayon]) => { const r = document.querySelector(`#${nom} .fe-rotary`).getBoundingClientRect(); const k = Math.min(r.width / 150, r.height / 132);
        const a = degres * Math.PI / 180; return [r.left + r.width / 2 + rayon * k * Math.sin(a), r.top + r.height / 2 + 4 * k - rayon * k * Math.cos(a)]; }""", [nom, degres, rayon])


def test_le_bouton_rotatif(programmes, fenetre):
    """Un bouton rotatif se tourne au clavier — les flèches d'un pas, Page précédente et Page suivante de dix, Début et
    Fin aux bornes — et à la souris : là où on le prend, puis là où on le mène, au pas près. Sa valeur part à chaque pas ;
    réglé « à la validation », elle ne part qu'au relâchement — mais une touche la valide. Dans l'ouverture du bas, on ne
    le prend pas, et l'on ne saute pas d'un bout de l'échelle à l'autre ; d'où que parte le geste, il ne choisit pas le
    texte des graduations. Il annonce sa valeur comme une glissière."""
    i, page, _ = fenetre(programmes["Cadrans"], largeur=780, hauteur=600)
    chiffres = element(page, "consigne").locator(".fe-dial-value")
    suit = element(page, "cadran").locator(".fe-dial-value")
    expect(suit).to_have_text("12.5")
    assert rotatif(page, "consigne") == {"ecrit": "12.5 V", "annonce": ["slider", "0", "50", "12.5", "12.5 V"], "angle": "translate(75 70) rotate(-60.00)",
                                         "arc": "M35.16 93A46 46 0 0 1 35.16 47", "tenu": False}
    assert element(page, "consigne").locator(".fe-dial-text").all_text_contents() == ["0", "10", "20", "30", "40", "50"]
    # Au clavier.
    element(page, "consigne").locator(".fe-rotary").focus()
    for touche, voulu in (("ArrowUp", "13.0"), ("PageUp", "18.0"), ("ArrowLeft", "17.5"), ("ArrowDown", "17.0"), ("ArrowRight", "17.5"), ("End", "50.0"), ("ArrowUp", "50.0"),
                          ("Home", "0.0"), ("PageDown", "0.0")):
        page.keyboard.press(touche)
        expect(chiffres).to_have_text(voulu + " V")
        expect(suit).to_have_text(voulu)                                          # le programme l'a reçue
    vu = rotatif(page, "consigne")
    assert (vu["annonce"][3:], vu["angle"], vu["arc"]) == (["0", "0.0 V"], "translate(75 70) rotate(-120.00)", None)
    # À la souris : pris en haut du cadran, c'est le milieu de l'échelle ; mené à droite, un peu sous l'horizontale, 44 V.
    # Les angles visés tombent sur un pas : à l'horizontale même, 43,75 V, entre deux pas, un rien ferait lire l'un ou l'autre.
    page.mouse.move(*autour(page, "consigne", 0))
    page.mouse.down()
    expect(chiffres).to_have_text("25.0 V")
    assert rotatif(page, "consigne")["tenu"] is True
    expect(suit).to_have_text("25.0")                                             # à chaque pas, sans attendre le relâchement
    page.mouse.move(*autour(page, "consigne", 91.2))
    expect(chiffres).to_have_text("44.0 V")
    page.mouse.up()
    expect(suit).to_have_text("44.0")
    assert rotatif(page, "consigne")["tenu"] is False
    # Dans l'ouverture du bas, et en son centre, on ne le prend pas.
    for point in (autour(page, "consigne", 180), autour(page, "consigne", 0, rayon=2)):
        page.mouse.move(*point)
        page.mouse.down()
        assert rotatif(page, "consigne") == {**rotatif(page, "consigne"), "ecrit": "44.0 V", "tenu": False}
        page.mouse.move(*autour(page, "consigne", -100, rayon=62))
        assert page.evaluate("() => String(getSelection())") == ""
        page.mouse.up()
    # Pris au bas de l'échelle, il n'en saute pas le haut par l'ouverture.
    page.mouse.move(*autour(page, "consigne", -115))
    page.mouse.down()
    expect(chiffres).to_have_text("1.0 V")
    page.mouse.move(*autour(page, "consigne", 115))
    page.mouse.move(*autour(page, "consigne", -100))
    expect(chiffres).to_have_text("4.0 V")
    page.mouse.up()
    expect(suit).to_have_text("4.0")
    # « À la validation » : des entiers, une zone, un repère ; la valeur ne part qu'au relâchement.
    assert rotatif(page, "pas")["ecrit"] == "3" and element(page, "pas").locator(".fe-dial-text").all_text_contents() == ["0", "2", "4", "6", "8", "10"]
    assert (element(page, "pas").locator(".fe-zone").count(), element(page, "pas").locator(".fe-dial-mark").count()) == (1, 1)
    niveau = element(page, "cuve").locator(".fe-readout")
    page.mouse.move(*autour(page, "pas", 0))
    page.mouse.down()
    expect(element(page, "pas").locator(".fe-dial-value")).to_have_text("5")
    page.mouse.move(*autour(page, "pas", 72))
    expect(element(page, "pas").locator(".fe-dial-value")).to_have_text("8")
    assert page.evaluate("filaire.get('pas')") == 3 and niveau.inner_text() == "3 L"      # rien n'est parti
    page.mouse.up()
    expect(niveau).to_have_text("8 L")
    assert page.evaluate("filaire.get('pas')") == 8
    element(page, "pas").locator(".fe-rotary").focus()
    page.keyboard.press("ArrowDown")                                              # une touche valide
    expect(niveau).to_have_text("7 L")


def bascules(page):
    """Ce que montrent les éléments de la vue « Interrupteurs », lu en une fois."""
    return page.evaluate("() => {" + LIT + """
        const de = (id) => lit(document.getElementById(id));
        const allume = (id) => document.querySelector(`#${id} .fe`).classList.contains('on');
        const b = de('bascule'), l = de('levier'), m = de('lumineux'), t = de('tenu'), v = de('voyant'), r = de('rond');
        return {
          bascule: [b.attribut('.fe-rocker', 'role'), b.attribut('.fe-rocker', 'aria-checked'), b.textes('.fe-rock'), b.textes('.fe-state'), b.textes('.fe-label'), allume('bascule')],
          levier: [l.attribut('.fe-toggle', 'role'), l.attribut('.fe-toggle', 'aria-checked'), l.compte('.fe-lever'), l.textes('.fe-state'), allume('levier')],
          lumineux: [m.textes('.fe-key-text'), m.classes('.fe-lamp'), m.attribut('.fe-lit', 'aria-pressed'), m.compte('.fe-label') + m.compte('.fe-state'), allume('lumineux')],
          tenu: [t.textes('.fe-key-text'), t.classes('.fe-lamp'), allume('tenu')],
          voyant: [v.classes('.fe-led'), v.style('.fe-led', '--led'), v.textes('.fe-state'), allume('voyant')],
          rond: [r.classes('.fe-led'), allume('rond')],
        }; }""")


def test_les_interrupteurs_et_le_bouton_lumineux(programmes, fenetre):
    """Un interrupteur à bascule et un interrupteur à levier sont des interrupteurs : ils disent leur état, basculent à
    l'appui, à la souris comme au clavier. Un bouton lumineux porte son texte — à défaut, le nom de sa variable — et une
    lampe qui s'allume quand la valeur est vraie, à sa couleur ; il prend l'action mécanique qu'on lui règle. Un voyant
    est rond ou carré, d'une couleur qui a un nom ou qu'on écrit. Quatre éléments règlent ici la même variable : tous la
    suivent."""
    i, page, _ = fenetre(programmes["Interrupteurs"], largeur=560, hauteur=320)
    expect(element(page, "levier").locator(".fe-state")).to_have_text("à l'arrêt")
    assert bascules(page) == {
        "bascule": ["switch", "false", ["O", "I"], ["faux"], ["marche"], False], "levier": ["switch", "false", 1, ["à l'arrêt"], False],
        "lumineux": [["Marche"], ["fe-lamp", "led-amber"], "false", 0, False], "tenu": [["marche"], ["fe-lamp"], False],
        "voyant": [["fe-led", "led-square"], "#c00", ["faux"], False], "rond": [["fe-led", "led-blue"], False]}
    eteint = page.evaluate("getComputedStyle(document.querySelector('#voyant .fe-led')).backgroundColor")
    # La bascule : tout s'allume, et « alarme », qui suit « marche », allume les voyants.
    element(page, "bascule").locator(".fe-rocker").click()
    expect(element(page, "voyant").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    expect(element(page, "levier").locator(".fe-state")).to_have_text("en marche")
    vu = bascules(page)
    assert (vu["bascule"][1], vu["bascule"][3], vu["bascule"][5], vu["levier"][1], vu["levier"][4], vu["lumineux"][2], vu["lumineux"][4], vu["tenu"][2], vu["rond"][1]) == (
        "true", ["vrai"], True, "true", True, "true", True, True, True)
    couleurs = page.evaluate("""() => ['#voyant .fe-led', '#lumineux .fe-lamp', '#tenu .fe-lamp', '#rond .fe-led'].map((s) => getComputedStyle(document.querySelector(s)).backgroundColor)""")
    assert couleurs[0] == "rgb(204, 0, 0)" != eteint and len(set(couleurs)) == 4, couleurs      # la couleur écrite, et trois couleurs qui ont un nom
    assert page.evaluate("getComputedStyle(document.querySelector('#voyant .fe-led')).borderRadius") == "0px"
    # Le bouton lumineux commute à l'appui, comme un interrupteur.
    element(page, "lumineux").locator(".fe-lit").click()
    expect(element(page, "voyant").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))
    assert bascules(page)["bascule"][1] == "false"
    # Le levier, au clavier.
    element(page, "levier").locator(".fe-toggle").focus()
    page.keyboard.press("Space")
    expect(element(page, "rond").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    page.keyboard.press("Enter")
    expect(element(page, "rond").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))
    # « Commutation jusqu'au relâchement » : vraie tant qu'on tient le bouton.
    tenu = element(page, "tenu").locator(".fe-lit")
    assert tenu.get_attribute("title") == "Commutation jusqu'au relâchement"
    boite = tenu.bounding_box()
    page.mouse.move(boite["x"] + boite["width"] / 2, boite["y"] + boite["height"] / 2)
    page.mouse.down()
    expect(element(page, "voyant").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    page.mouse.up()
    expect(element(page, "voyant").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))


def dessins(page):
    """La taille de chaque élément de la vue « Tailles », et celle de ce qu'il dessine, au pixel : {nom: [largeur, hauteur,
    largeur du dessin, hauteur du dessin, ce qui reste sous le dessin dans la boîte]}."""
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.vue-item')].map((b) => {
        const d = b.querySelector('.fe-bar, .fe-key, .fe-led, .fe-check, .fe-rocker, .fe-range, .fe-big, .fe-box');
        const [r, q] = [b, d].map((e) => e.getBoundingClientRect());
        return [b.id, [r.width, r.height, q.width, q.height, r.bottom - q.bottom].map((n) => Math.round(n * 10) / 10)]; }))""")


def test_la_hauteur_reglee_est_celle_du_dessin(programmes, fenetre):
    """La hauteur qu'on règle à un élément est celle de ce qu'il dessine. Couchée, une barre s'épaissit : la hauteur moins
    son nom et son échelle ; debout, son épaisseur vient de sa largeur. Un bouton, un bouton lumineux remplissent la leur,
    ombre comprise ; la case d'un champ aussi. Un voyant, une case, un interrupteur grandissent en gardant leurs
    proportions, tant que la largeur le permet, et laissent sa place au texte qui dit leur état — « hideText » la leur
    rend. Un thermomètre grossit, sa boule avec lui ; un grand afficheur a des chiffres plus hauts. Une glissière couchée
    garde son dessin. Sans hauteur réglée, rien ne change : 14 px pour une barre, 32 pour un bouton."""
    i, page, _ = fenetre(programmes["Tailles"], largeur=1000, hauteur=640)
    expect(element(page, "grand").locator(".fe-big-value")).to_have_text("12.5")
    expect(element(page, "ouverte").locator(".fe-readout")).to_have_text("3")
    vu = dessins(page)
    nom, echelle = 19.8, 17                                                       # ce que prennent le nom d'un élément et l'échelle sous une barre
    assert vu["mince"][3] == 14 and vu["etroite"][2] == 14
    assert vu["epaisse"][:2] == [200, 90] and vu["epaisse"][3] == pytest.approx(90 - nom - echelle, abs=0.3), vu["epaisse"]
    assert vu["nue"][3:] == [60, 0], vu["nue"]
    assert vu["large"][:3] == [140, 180, 140 - 66], vu["large"]
    # Le bouton et le bouton lumineux : toute la boîte, sauf les 3 px de leur ombre. Le champ : tout ce que son nom laisse.
    assert vu["lumineux"] == [150, 70, 150, 67, 3], vu["lumineux"]
    assert vu["arret"] == [200, 80, 200, 77, 3], vu["arret"]
    assert vu["champ"][3:] == [pytest.approx(80 - nom, abs=0.3), 0], vu["champ"]
    # Un voyant rond le reste : 70,2 px, ce que la hauteur laisse, quand la largeur le permet ; avec « faux » à côté, aussi.
    assert vu["muet"][2] == vu["muet"][3] == pytest.approx(90 - nom, abs=0.3) and vu["voyant"][2:4] == vu["muet"][2:4], (vu["muet"], vu["voyant"])
    assert element(page, "muet").locator(".fe-state").count() == 0 and element(page, "voyant").locator(".fe-state").inner_text() == "faux"
    # La bascule garde sa forme, 58 sur 28, et le texte tient à côté ; la case, ici, est bornée par sa largeur : la moitié en
    # reste au texte.
    assert vu["bascule"][2] / vu["bascule"][3] == pytest.approx(58 / 28, abs=0.02) and vu["bascule"][3] > 40, vu["bascule"]
    assert page.evaluate("""() => { const [d, t, b] = ['.fe-rocker', '.fe-state', '.fe-body'].map((s) => document.querySelector('#bascule ' + s).getBoundingClientRect());
        return t.left >= d.right && t.right <= b.right + 0.5; }""")
    assert vu["case"][2] == vu["case"][3] == pytest.approx(30, abs=0.3), vu["case"]
    # Le thermomètre : deux fois plus large de ce qu'on lui ajoute, sa boule aussi.
    boules = page.evaluate("() => ['fin', 'gros'].map((id) => Math.round(document.querySelector(`#${id} .fe-bulb`).getBoundingClientRect().width * 10) / 10)")
    assert boules == [24, 48] and vu["gros"][2] == 2 * vu["fin"][2], (boules, vu["fin"], vu["gros"])
    # Le grand afficheur : 40 px d'office ; ici sept chiffres tiennent dans 300 px.
    lettres = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#grand .fe-big')).fontSize)")
    assert lettres == pytest.approx(300 / 4.25, abs=0.5), lettres
    assert vu["glissiere"][:2] == [200, 90] and vu["glissiere"][3] == 28, vu["glissiere"]
    # Ils se règlent comme avant : la bascule, puis la case, le bouton d'arrêt.
    element(page, "bascule").locator(".fe-rocker").click()
    expect(element(page, "muet").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    element(page, "case").locator(".fe-check").click()
    expect(element(page, "muet").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")


def peint(page, nom):
    """Ce qui est rempli d'une barre, d'un réservoir : son arrêt au bout, et le dégradé qui le peint, tel qu'il est écrit."""
    return page.evaluate("""(nom) => { const f = document.querySelector(`#${nom} .fe-fill`); return [f.classList.contains('fe-painted'), f.style.getPropertyValue('--part'),
        f.style.getPropertyValue('--paint'), f.style.background]; }""", nom)


def points(page, nom, parts, debout=False):
    """La couleur que l'écran montre d'une barre, à ces parts de sa longueur : [(rouge, vert, bleu)], lue dans une image."""
    import io
    import struct
    import zlib
    b = page.locator(f"#{nom} .fe-bar").bounding_box()
    vus = []
    for part in parts:
        x, y = (b["x"] + b["width"] / 2, b["y"] + b["height"] * (1 - part)) if debout else (b["x"] + b["width"] * part, b["y"] + b["height"] / 2)
        png = page.screenshot(clip={"x": int(x), "y": int(y), "width": 1, "height": 1})
        morceaux, k = b"", 8
        while k < len(png):
            n, sorte = struct.unpack(">I4s", png[k:k + 8])
            morceaux += png[k + 8:k + 8 + n] if sorte == b"IDAT" else b""
            k += 12 + n
        vus.append(tuple(io.BytesIO(zlib.decompress(morceaux)).read()[1:4]))
    return vus


def test_ce_que_les_zones_peignent_et_le_couvercle(programmes, fenetre):
    """« Remplissage » : sans lui, ce qui est rempli prend la couleur de la zone où est la valeur. « Chaque zone la
    sienne » : la barre montre le vert, l'orange et le rouge à leur place, jusqu'où la valeur va ; « En dégradé » : ils se
    fondent l'un dans l'autre, et sous la première zone reste la couleur de l'élément. Le couvercle d'un réservoir, plat ou
    en dôme, se pose au-dessus de sa cuve, dont l'échelle commence dessous."""
    i, page, _ = fenetre(programmes["Tailles"], largeur=1000, hauteur=640)
    page.evaluate("filaire.set('consigne', 45)")
    expect(element(page, "grand").locator(".fe-big-value")).to_have_text("45.0")
    assert peint(page, "epaisse") == [True, "0.9", "linear-gradient(to right, var(--t-bool) 0.00%, var(--t-bool) 60.00%, var(--led-amber) 60.00%, var(--led-amber) 80.00%, "
                                                   "var(--err) 80.00%, var(--err) 100.00%)", ""]
    assert peint(page, "nue")[2] == "linear-gradient(to right, var(--tc) 0.00%, var(--led-amber) 60.00%, var(--err) 80.00%, var(--err) 100.00%)"
    assert peint(page, "large")[2] == "linear-gradient(to top, var(--t-bool) 0.00%, var(--led-amber) 60.00%, var(--err) 80.00%, var(--err) 100.00%)"
    couleurs = page.evaluate("""() => ['--t-bool', '--led-amber', '--err', '--surface', '--t-f64'].map((v) => { const e = document.createElement('i'); e.style.color = `var(${v})`;
        document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return c.match(/\\d+/g).map(Number); })""")
    vert, orange, rouge, fond, type_ = (tuple(c) for c in couleurs)
    assert points(page, "epaisse", (0.1, 0.5, 0.7, 0.85, 0.95)) == [vert, vert, orange, rouge, fond]
    # Fondues : au premier arrêt la couleur de l'élément, au deuxième l'orange, au troisième le rouge ; entre deux, un mélange.
    debut, milieu, passage, bout, apres = points(page, "nue", (0.01, 0.3, 0.6, 0.85, 0.95))
    proche = lambda a, b, ecart=6: all(abs(x - y) <= ecart for x, y in zip(a, b))
    assert proche(debut, type_) and proche(passage, orange) and bout == rouge and apres == fond, (debut, passage, bout, apres)
    assert proche(milieu, tuple((x + y) / 2 for x, y in zip(type_, orange))), milieu
    assert proche(points(page, "large", (0.6,), debout=True)[0], orange)
    # Moins haut, le dégradé garde sa place : il ne se tasse pas dans ce qui est rempli.
    page.evaluate("filaire.set('consigne', 20)")
    expect(element(page, "grand").locator(".fe-big-value")).to_have_text("20.0")
    assert peint(page, "epaisse")[1] == "0.4" and points(page, "epaisse", (0.3, 0.5, 0.9)) == [vert, fond, fond]
    assert proche(points(page, "nue", (0.3,))[0], milieu, 2)
    # Le couvercle : au ras du haut de la cuve, qui est plus basse d'autant ; l'échelle suit la cuve.
    vu = page.evaluate("""() => Object.fromEntries(['ouverte', 'plate', 'dome'].map((id) => { const b = document.getElementById(id).getBoundingClientRect();
        const r = (s) => document.querySelector(`#${id} ${s}`)?.getBoundingClientRect(); const [c, l, e] = [r('.fe-bar'), r('.fe-lid'), r('.fe-scale')];
        return [id, { cuve: Math.round((c.top - b.top) * 10) / 10, bas: Math.round((b.bottom - c.bottom) * 10) / 10, haut: l ? Math.round(l.height) : 0,
                      jointif: !l || Math.abs(l.bottom - c.top) < 0.6, echelle: Math.abs(e.top - c.top) < 0.6 && Math.abs(e.bottom - c.bottom) < 0.6 }]; }))""")
    assert (vu["ouverte"]["haut"], vu["plate"]["haut"], vu["dome"]["haut"]) == (0, 10, 16) and all(v["jointif"] and v["echelle"] for v in vu.values()), vu
    assert vu["plate"]["cuve"] - vu["ouverte"]["cuve"] == pytest.approx(10, abs=0.2) and vu["dome"]["cuve"] - vu["ouverte"]["cuve"] == pytest.approx(16, abs=0.2), vu
    assert vu["ouverte"]["bas"] == vu["plate"]["bas"] == vu["dome"]["bas"], vu


def test_l_exemple_dans_sa_fenetre(programmes, fenetre):
    """DemoTableauDeBord dans sa fenêtre, au thème sombre : le cadran du régime rejoint la consigne, les grands afficheurs
    suivent ; la consigne poussée à fond par le bouton rotatif, la température passe le repère de sa barre, qui change de
    couleur, et le voyant s'allume ; l'interrupteur à bascule lance le ventilateur, et elle retombe ; le bouton lumineux
    coupe le moteur ; « Arrêter » finit le programme."""
    i, page, _ = fenetre(programmes["DemoTableauDeBord"], largeur=1000, hauteur=520)
    expect(page).to_have_title("Tableau de bord")
    expect(page.locator(":root")).to_have_attribute("data-theme", "dark")
    expect(page.locator(".vue-item")).to_have_count(17)
    expect(element(page, "regime").locator(".fe-dial-value")).to_have_text(re.compile(r"^(29\.\d|30\.0)$"), timeout=15000)
    vu = page.evaluate("() => {" + LIT + """
        const de = (id) => lit(document.getElementById(id));
        return { cadran: [de('regime').textes('.fe-dial-text'), de('regime').textes('.fe-dial-unit'), de('regime').compte('.fe-zone'), de('regime').style('.fe', '--tc')],
                 vitesse: [de('vitesse').textes('.fe-big-unit'), de('vitesse').style('.fe-big', 'font-size')],
                 seuil: [de('seuil').textes('.fe-tick-text'), de('seuil').style('.fe-mark', 'left'), de('seuil').compte('.fe-readout'), de('seuil').style('.fe-fill', 'background')],
                 niveau: [de('niveau').style('.fe-fill', 'background'), de('niveau').style('.fe', '--tc')],
                 marche: [de('marche').textes('.fe-key-text'), document.querySelector('#marche .fe').classList.contains('on')],
                 ventilateur: de('ventilateur').textes('.fe-state'), surchauffe: [de('surchauffe').classes('.fe-led'), de('surchauffe').textes('.fe-state')] }; }""")
    assert vu == {"cadran": [["0", "13.8", "27.5", "41.3", "55"], ["RPS"], 1, "var(--t-bool)"], "vitesse": [["m/s"], "60px"], "seuil": [["0", "120"], "79.17%", 0, ""],
                  "niveau": ["var(--t-i32)", "var(--t-i32)"], "marche": [["Marche"], True], "ventilateur": ["à l'arrêt"], "surchauffe": [["fe-led", "led-red", "led-square"], ["non"]]}
    assert page.evaluate("Math.abs(filaire.get('vitesse') - filaire.get('régime') * 0.478) < 0.5")
    # À fond : la température passe le seuil.
    element(page, "consigne").locator(".fe-rotary").focus()
    page.keyboard.press("End")
    expect(element(page, "consigne").locator(".fe-dial-value")).to_have_text("55.0 RPS")
    expect(element(page, "surchauffe").locator(".fe")).to_have_class(re.compile(r"\bon\b"), timeout=20000)
    expect(element(page, "surchauffe").locator(".fe-state")).to_have_text("oui")
    assert page.evaluate("document.querySelector('#seuil .fe-fill').style.background") == "var(--err)" and page.evaluate("filaire.get('température')") > 95
    # Le ventilateur la fait retomber ; le moteur coupé ralentit.
    element(page, "ventilateur").locator(".fe-rocker").click()
    expect(element(page, "ventilateur").locator(".fe-state")).to_have_text("tourne")
    expect(element(page, "surchauffe").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"), timeout=20000)
    element(page, "marche").locator(".fe-lit").click()
    expect(element(page, "regime").locator(".fe-dial-value")).to_have_text("0.0", timeout=20000)
    element(page, "arreter").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    ferme(page)
    assert i.sortie() == 0


# --- dans l'éditeur : l'onglet « IHM » --------------------------------------------------------------------------------------

def dessine(page, nom):
    """Ce que le canevas dessine d'un élément gradué, lu en une fois."""
    return page.evaluate("(nom) => {" + LIT + """
        const b = lit(%s.querySelector(`.vd-sheet .vue-item[data-key="${nom}"]`));
        return { echelle: b.textes('.fe-dial-text').concat(b.textes('.fe-tick-text')), zones: [...%s.querySelectorAll(`.vd-sheet .vue-item[data-key="${nom}"] .fe-zone`)].map((z) => z.style.stroke),
                 repere: b.compte('.fe-dial-mark') + b.compte('.fe-mark'), chiffres: b.compte('.fe-dial-value') + b.compte('.fe-readout'), couleur: b.style('.fe', '--tc'),
                 forme: b.attribut('.fe', 'data-style'), debout: b.classes('.fe').includes('fe-upright') }; }""" % (ARBRE, ARBRE), nom)


def cles(page):
    """Les champs que la fiche montre, dans l'ordre."""
    return page.evaluate("() => [...document.querySelectorAll('#inspector [data-key]')].map((e) => e.dataset.key)")


def test_la_palette_et_la_fiche_d_un_element_gradue(atelier):
    """Les formes nouvelles sont dans la palette de l'onglet « IHM » ; posées, elles ont leur taille d'office et un nom
    libre. La fiche d'un cadran règle sa couleur, ses graduations et leur nombre, la valeur en chiffres, son repère et ses
    zones de couleur — ajoutées à 80 % de l'échelle puis à mi-chemin du haut, rangées par leur début, d'une couleur qui a
    un nom ou qu'on écrit — ; le canevas suit chaque réglage. La vue enregistrée est au format 4 ; le cadran changé en
    barre, elle revient au format 2, et garde ses réglages. « Sens » dresse une barre ; un grand afficheur a la taille de
    ses lettres ; un bouton lumineux, sa couleur ; un bouton rotatif prend sa valeur pendant qu'on le tourne."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page)
    page.locator('.vd-pal[data-kind="gauge"]').click()
    expect(fiche(page, "vi-id")).to_have_value("cadran1")
    vu = canevas(page)
    assert vu["places"] == {"cadran1": [20, 20, 200, 172]} and (vu["titre"], vu["sorte"]) == ("Cadran", "Indicateur — sans variable")
    regle(page, "vi-var", "produit")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    assert cles(page) == ["vi-id", "vi-var", "vi-kind", "vi-label", "vi-hideLabel", "vi-min", "vi-max", "vi-unit", "vi-digits", "vi-color", "vi-readout", "vi-scale", "vi-ticks", "vi-mark",
                          "vi-zones", "vi-zone-set", "vi-zone-set-none", "vi-zone-set-rise", "vi-zone-set-fall", "vi-zone-set-cold", "vi-zone-set-band", "vi-zone-add",
                          "vi-onClick", "vi-events",   # ses VI de rappel : tests/test_ui_gestes.py
                          "vi-state", "vi-dimmed", "vi-invisible", "vi-look", *("vi-" + c for c in DESIGN), "vi-font", "vi-bold", "vi-italic", "vi-ink", "vi-labelInk",   # tests/test_ui_apparence.py
                          "vi-rules", "vi-rule-add",   # ce qui y suit une valeur : tests/test_ui_regles.py
                          "vi-place", "vi-x", "vi-y", "vi-w", "vi-h", "vi-dup", "vi-front", "vi-back", "vi-del"]
    assert fiche_lue(page, "vi-kind", "vi-min", "vi-max", "vi-color", "vi-readout", "vi-scale", "vi-ticks", "vi-mark") == ["gauge", "", "", "", "1", "1", "", ""]
    assert choix_de(page, "vi-color") == ["D'office", "Vert", "Rouge", "Orange", "Bleu", "Autre…"] and choix_de(page, "vi-scale") == ["Oui", "Non"]
    assert dessine(page, "cadran1") == {"echelle": ["0", "20", "40", "60", "80", "100"], "zones": [], "repere": 0, "chiffres": 1, "couleur": "", "forme": "gauge", "debout": False}
    # L'échelle, sa couleur, son repère.
    regle(page, "vi-max", 50)
    expect(pose(page, "cadran1").locator(".fe-dial-text")).to_have_text(["0", "10", "20", "30", "40", "50"])
    regle(page, "vi-ticks", 2)
    expect(pose(page, "cadran1").locator(".fe-dial-text")).to_have_text(["0", "25", "50"])
    regle(page, "vi-color", "green")
    regle(page, "vi-mark", 40)
    expect(pose(page, "cadran1").locator(".fe-dial-mark")).to_have_count(1)
    assert dessine(page, "cadran1")["couleur"] == "var(--t-bool)"
    # Les zones : la première à 80 % de l'échelle, la suivante à mi-chemin du haut ; rouges d'abord.
    fiche(page, "vi-zone-add").click()
    expect(fiche(page, "vi-zone-from-0")).to_have_value("40")
    assert fiche_lue(page, "vi-zone-color-0") == ["red"] and choix_de(page, "vi-zone-color-0") == ["Vert", "Rouge", "Orange", "Bleu", "Autre…"]
    expect(pose(page, "cadran1").locator(".fe-zone")).to_have_count(1)
    regle(page, "vi-zone-from-0", 30)
    regle(page, "vi-zone-color-0", "amber")
    fiche(page, "vi-zone-add").click()
    expect(fiche(page, "vi-zone-from-1")).to_have_value("40")
    # Une couleur qu'on écrit ; ce qui n'en est pas une est refusé, et le champ revient.
    regle(page, "vi-zone-color-1", "#")
    expect(fiche(page, "vi-zone-color-1-hex")).to_have_value("#808080")
    regle(page, "vi-zone-color-1-hex", "#123456")
    expect(pose(page, "cadran1").locator(".fe-zone")).to_have_count(2)
    assert dessine(page, "cadran1")["zones"] == ["var(--led-amber)", "rgb(18, 52, 86)"]
    regle(page, "vi-zone-color-1-hex", "bleu")
    expect(page.locator(".toast").last).to_have_text("Une couleur s'écrit « #c00000 », ou « #c00 ».")
    expect(fiche(page, "vi-zone-color-1-hex")).to_have_value("#123456")
    # Rangées par leur début : la seconde, ramenée sous la première, passe devant.
    regle(page, "vi-zone-from-1", 10)
    expect(fiche(page, "vi-zone-from-0")).to_have_value("10")
    assert fiche_lue(page, "vi-zone-from-0", "vi-zone-color-0", "vi-zone-color-0-hex", "vi-zone-from-1", "vi-zone-color-1") == ["10", "#", "#123456", "30", "amber"]
    fiche(page, "vi-zone-del-0").click()
    expect(fiche(page, "vi-zone-from-1")).to_have_count(0)
    assert fiche_lue(page, "vi-zone-from-0", "vi-zone-color-0") == ["30", "amber"] and dessine(page, "cadran1")["zones"] == ["var(--led-amber)"]
    # Sans graduations, « Divisions » n'a plus rien à régler ; sans chiffres, le cadran ne montre que son aiguille.
    regle(page, "vi-scale", "0")
    expect(fiche(page, "vi-ticks")).to_have_count(0)
    regle(page, "vi-readout", "0")
    expect(pose(page, "cadran1").locator(".fe-dial-value")).to_have_count(0)
    assert dessine(page, "cadran1") == {"echelle": [], "zones": ["var(--led-amber)"], "repere": 1, "chiffres": 0, "couleur": "var(--t-bool)", "forme": "gauge", "debout": False}
    enregistre(page)
    cadran = {"id": "cadran1", "kind": "gauge", "var": "produit", "x": 20, "y": 20, "design": "soft", "max": 50, "ticks": 2, "color": "green", "mark": 40, "zones": [{"from": 30, "color": "amber"}],
              "scale": False, "readout": False}
    assert sur_le_disque(d) == {"format": 4, "window": {"w": 640, "h": 480}, "items": [cadran]}
    # En barre : mêmes réglages, et le modèle n'a plus besoin du format 4. Debout, elle reprend sa taille d'office.
    regle(page, "vi-kind", "bar")
    expect(fiche(page, "vi-dir")).to_have_value("h")
    assert fiche_lue(page, "vi-scale", "vi-readout", "vi-mark", "vi-zone-from-0") == ["0", "0", "40", "30"] and canevas(page)["places"]["cadran1"][2] == 200
    regle(page, "vi-scale", "1")
    expect(pose(page, "cadran1").locator(".fe-tick-text")).to_have_text(["0", "25", "50"])
    regle(page, "vi-dir", "v")
    expect(pose(page, "cadran1").locator(".fe")).to_have_class(re.compile(r"\bfe-upright\b"))
    assert canevas(page)["places"]["cadran1"][2:] == [80, 180] and dessine(page, "cadran1")["forme"] == "bar"
    enregistre(page)
    barre = {**cadran, "kind": "bar", "scale": True, "dir": "v"}
    assert sur_le_disque(d) == {"format": 2, "window": {"w": 640, "h": 480}, "items": [barre]}
    # Un bouton rotatif : sa valeur est prise pendant qu'on le tourne, sauf si l'on règle autrement.
    page.locator('.vd-pal[data-kind="knob"]').click()
    expect(fiche(page, "vi-id")).to_have_value("rotatif1")
    regle(page, "vi-var", "gain")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    assert fiche_lue(page, "vi-kind", "vi-when", "vi-step") == ["knob", "input", ""] and canevas(page)["places"]["rotatif1"][2:] == [150, 150]
    assert pose(page, "rotatif1").locator(".fe-rotary").count() == 1
    # Un bouton lumineux : son texte, sa couleur — verte d'office, comme un voyant.
    page.locator('.vd-pal[data-kind="lit"]').click()
    expect(fiche(page, "vi-id")).to_have_value("bouton1")
    regle(page, "vi-var", "arreter")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — booléen")
    assert choix_de(page, "vi-color") == ["Vert", "Rouge", "Orange", "Bleu", "Autre…"] and fiche_lue(page, "vi-kind", "vi-color", "vi-action") == ["lit", "", "switch-press"]
    regle(page, "vi-color", "red")
    expect(pose(page, "bouton1").locator(".fe-lamp")).to_have_class(re.compile(r"\bled-red\b"))
    regle(page, "vi-text", "Stop")
    expect(pose(page, "bouton1").locator(".fe-key-text")).to_have_text("Stop")
    # Un grand afficheur : la taille de ses lettres, entre ses bornes.
    page.locator('.vd-pal[data-kind="big"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    regle(page, "vi-var", "tours")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — entier (I32)")
    assert fiche_lue(page, "vi-kind", "vi-size") == ["big", ""]
    regle(page, "vi-size", 60)
    expect(pose(page, "afficheur1").locator(".fe-big")).to_have_attribute("style", re.compile(r"font-size: 60px"))
    regle(page, "vi-size", "abc")
    expect(fiche(page, "vi-size")).to_have_value("60")
    regle(page, "vi-size", 9999)
    expect(fiche(page, "vi-size")).to_have_value("400")
    enregistre(page)
    ecrit_ = sur_le_disque(d)
    assert ecrit_["format"] == 4 and [(x["id"], x["kind"], x["var"]) for x in ecrit_["items"]] == [
        ("cadran1", "bar", "produit"), ("rotatif1", "knob", "gain"), ("bouton1", "lit", "arreter"), ("afficheur1", "big", "tours")]
    assert ecrit_["items"][2]["color"] == "red" and ecrit_["items"][2]["text"] == "Stop" and ecrit_["items"][3]["size"] == 400 and "when" not in ecrit_["items"][1]
    assert cli("check", d)[0] == 0


def zones_de(page):
    """Les lignes de « Zones de couleur » de la fiche : [(à partir de, couleur)]."""
    return page.evaluate("""() => [...document.querySelectorAll('#inspector [data-key^="vi-zone-from-"]')].map((e, k) =>
        [Number(e.value), document.querySelector(`#inspector [data-key="vi-zone-color-${k}"]`).value])""")


def coche(page, cle, coches, arret=None):
    """Un choix par images montre choisis ces boutons-là, par leur nom, et c'est au dernier que Tab s'arrête — à arret, s'il
    est dit. La fiche se redessine peu après le geste : on l'attend, puis on dit ce qu'elle montre."""
    lu = """(cle) => { const l = [...document.querySelectorAll(`#inspector [data-key="${cle}"] [role=radio]`)];
        return [l.filter((b) => b.getAttribute('aria-checked') === 'true').map((b) => b.title), l.filter((b) => b.tabIndex === 0).map((b) => b.title)]; }"""
    voulu = [coches, [arret or coches[-1]]]
    try:
        page.wait_for_function(f"([cle, voulu]) => JSON.stringify(({lu})(cle)) === JSON.stringify(voulu)", arg=[cle, voulu], timeout=5000)
    except PlaywrightTimeout:
        assert page.evaluate(lu, cle) == voulu, cle
    return True


# Des éléments dont la fiche a une liste : des zones, des colonnes, des branches, des onglets, des règles.
A_LISTES = [
    {"id": "cadran", "kind": "gauge", "var": "regime", "x": 20, "y": 20, "w": 180, "h": 150, "max": 10, "zones": [{"from": 5, "color": "red"}, {"from": 8, "color": "blue"}]},
    {"id": "grille", "kind": "table", "var": "grille", "x": 220, "y": 20, "w": 300, "h": 120, "cols": [{"id": "0", "title": "A"}, {"id": "1", "title": "B"}]},
    {"id": "arbre", "kind": "tree", "x": 20, "y": 200, "w": 180, "h": 120, "nodes": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
    {"id": "onglets", "kind": "tabs", "x": 220, "y": 200, "w": 300, "h": 120, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
    {"id": "volet", "kind": "shape", "x": 20, "y": 350, "w": 90, "h": 60, "rules": [{"key": "angle", "var": "regime", "map": [[0, 0], [100, 90]]}]}]


def test_ce_qu_on_vient_de_taper_compte_pour_le_clic_qui_suit(atelier):
    """Un seuil, un titre, un nom tapé dans une liste de la fiche, puis, sans quitter le champ, un clic sur un bouton de cette
    liste : l'appui valide le texte, et la fiche attend que la souris relâche pour se redessiner. Le clic part de ce qu'on vient
    de taper : « Zone » ne rend pas l'ancien seuil, « Retirer » retire la ligne qu'on visait même si ce seuil l'a rangée
    ailleurs, et la branche, l'onglet qu'on vient de renommer sont ceux qu'on complète, qu'on déplace."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {"format": 17, "window": {"w": 640, "h": 480}, "items": A_LISTES},
                     vis={"Main": ([], [], [var("regime", "régime", "f64", "out", 0), var("grille", "grille", "f64[][]", "out", [])])})
    count_requests(page)

    def aussitot(champ, texte, bouton):
        idle(page)   # l'analyse que le geste d'avant a demandée redessine la fiche en finissant, et ses boutons avec
        champ, bouton = (f'#inspector [data-key="{cle}"]' for cle in (champ, bouton))
        tape(page, champ, texte)
        page.locator(bouton).scroll_into_view_if_needed()
        clic_pose(page, bouton)
        idle(page)
    choisit(page, "cadran")
    aussitot("vi-zone-from-0", "6", "vi-zone-add")
    expect(fiche(page, "vi-zone-from-2")).to_have_value("9")
    aussitot("vi-zone-from-0", "9.5", "vi-zone-del-1")
    expect(fiche(page, "vi-zone-from-2")).to_have_count(0)
    # La couleur de la même zone, dans sa liste, au clavier.
    tape(page, '#inspector [data-key="vi-zone-from-0"]', "7")
    clic_pose(page, '#inspector [data-key="vi-zone-color-0"]')
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(fiche(page, "vi-zone-from-0")).to_have_value("7")
    choisit(page, "grille")
    aussitot("vi-col-title", "Débit", "vi-col-add")
    choisit(page, "arbre")
    aussitot("vi-node-id", "moteur", "vi-node-child")
    choisit(page, "onglets")
    aussitot("vi-pages-id", "reglages", "vi-pages-last")
    choisit(page, "volet")
    aussitot("vi-rule-to-0-1", "45", "vi-rule-more-0")
    aussitot("vi-rule-at-0-0", "150", "vi-rule-less-0-1")
    enregistre(page)
    items = {it["id"]: it for it in sur_le_disque(d)["items"]}
    assert items["cadran"]["zones"] == [{"from": 7, "color": "amber"}, {"from": 9.5, "color": "red"}]
    assert items["grille"]["cols"] == [{"id": "0", "title": "Débit"}, {"id": "1", "title": "B"}, {"id": "2"}]
    assert items["arbre"]["nodes"] == [{"id": "moteur", "title": "Un", "open": True, "items": [{"id": "branche1", "title": "Branche 1"}]}, {"id": "deux", "title": "Deux"}]
    assert [p["id"] for p in items["onglets"]["pages"]] == ["deux", "reglages"]
    assert items["volet"]["rules"] == [{"key": "angle", "var": "regime", "map": [[150, 0], [200, 45]]}]


def test_une_barre_couchee_ou_debout_ses_couleurs_son_remplissage(atelier):
    """La palette propose une barre et une glissière dans chaque sens ; une barre en vient graduée. « Zones de couleur »
    offre des jeux tout faits, en images : d'un clic, à l'échelle de la barre ; changer « Minimum » ou « Maximum » les
    répartit de nouveau, tant qu'on n'y a pas touché. « Remplissage » dit ce qu'ils peignent : la couleur de la valeur,
    chaque zone à sa place, ou leur dégradé. Au clavier, les flèches passent d'une image à l'autre. « Sens » garde la
    longueur et l'épaisseur qu'on a réglées. La vue reste au format 2, et le modèle ne garde rien de ce qui est d'office."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page)
    assert page.locator('.vd-pal[data-kind="bar"]').inner_text().strip() == "Barre horizontale" and page.locator('.vd-pal[data-kind="bar-v"]').inner_text().strip() == "Barre verticale"
    assert page.locator('.vd-pal[data-kind="slider"], .vd-pal[data-kind="slider-v"]').all_inner_texts() == ["Glissière horizontale", "Glissière verticale"]
    page.locator('.vd-pal[data-kind="bar-v"]').click()
    expect(fiche(page, "vi-id")).to_have_value("barre1")
    assert canevas(page)["places"]["barre1"] == [20, 20, 80, 180] and dessine(page, "barre1")["debout"] and dessine(page, "barre1")["echelle"] == ["0", "20", "40", "60", "80", "100"]
    assert fiche_lue(page, "vi-dir", "vi-scale") == ["v", "1"] and choix_de(page, "vi-dir") == ["Horizontal", "Vertical"]
    regle(page, "vi-var", "produit")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    # Sans zone, « Remplissage » n'a rien à peindre. Un jeu : ses zones, à l'échelle de la barre.
    assert coche(page, "vi-zone-set", ["Une seule couleur"]) and fiche(page, "vi-paint").count() == 0
    assert [b["title"] for b in page.locator('#inspector [data-key="vi-zone-set"] button').evaluate_all("(l) => l.map((b) => ({ title: b.title }))")] == [
        "Une seule couleur", "Vert, orange, rouge", "Rouge, orange, vert", "Bleu, vert, rouge", "Rouge, vert, rouge"]
    fiche(page, "vi-zone-set-rise").click()
    expect(fiche(page, "vi-zone-from-2")).to_be_visible()
    depart = zones_de(page)
    assert [c for _, c in depart] == ["green", "amber", "red"] and depart[0][0] == 0 and 0 < depart[1][0] < depart[2][0] < 100, depart
    assert coche(page, "vi-zone-set", ["Vert, orange, rouge"]) and coche(page, "vi-paint", ["La couleur de la valeur"])
    # Une zone de plus : ses trois premières sont celles du jeu, ce n'est plus lui.
    fiche(page, "vi-zone-add").click()
    expect(fiche(page, "vi-zone-from-3")).to_be_visible()
    assert coche(page, "vi-zone-set", [], "Une seule couleur")
    page.keyboard.press("Control+z")
    expect(fiche(page, "vi-zone-from-3")).to_have_count(0)
    # « Maximum » : le jeu suit l'échelle ; une zone retouchée est à l'utilisateur, et ne bouge plus.
    regle(page, "vi-max", 50)
    expect(fiche(page, "vi-zone-from-1")).to_have_value(str(depart[1][0] / 2).replace(".0", ""))
    assert zones_de(page) == [[de / 2, c] for de, c in depart] and coche(page, "vi-zone-set", ["Vert, orange, rouge"])
    page.keyboard.press("Control+z")
    expect(fiche(page, "vi-zone-from-1")).to_have_value(str(depart[1][0]).replace(".0", ""))      # un seul geste : une annulation rend l'échelle et ses zones
    assert fiche_lue(page, "vi-max") == [""]
    page.keyboard.press("Control+y")
    expect(fiche(page, "vi-max")).to_have_value("50")
    regle(page, "vi-zone-from-1", 20)
    assert coche(page, "vi-zone-set", [], "Une seule couleur")
    regle(page, "vi-max", 100)
    assert [de for de, _ in zones_de(page)] == [0, 20, depart[2][0] / 2]
    # Le remplissage, au clavier : la flèche de droite va à « Chaque zone la sienne », puis à « En dégradé ».
    remplie = pose(page, "barre1").locator(".fe-fill")
    assert "fe-painted" not in remplie.get_attribute("class")
    fiche(page, "vi-paint-value").focus()
    for nom, valeur in (("Chaque zone la sienne", "zones"), ("En dégradé", "blend")):
        page.keyboard.press("ArrowRight")
        expect(fiche(page, "vi-paint-" + valeur)).to_be_focused()
        assert coche(page, "vi-paint", [nom])
    expect(remplie).to_have_class(re.compile(r"\bfe-painted\b"))
    # Couchée : sa longueur et son épaisseur la suivent.
    regle(page, "vi-w", 126)                                                       # 60 px d'épaisseur : la largeur moins 66
    regle(page, "vi-h", 260)
    assert pose(page, "barre1").locator(".fe-bar").evaluate("(e) => e.getBoundingClientRect().width") == 60
    regle(page, "vi-dir", "h")
    expect(fiche(page, "vi-w")).to_have_value("260")
    couchee = canevas(page)["places"]["barre1"]
    epaisseur = pose(page, "barre1").locator(".fe-bar").evaluate("(e) => e.getBoundingClientRect().height")
    assert couchee[2:] == [260, 97] and epaisseur == pytest.approx(60, abs=0.5), (couchee, epaisseur)
    regle(page, "vi-dir", "v")
    expect(fiche(page, "vi-w")).to_have_value("126")
    assert canevas(page)["places"]["barre1"][2:] == [126, 260]
    enregistre(page)
    ecrit_ = sur_le_disque(d)
    assert ecrit_ == {"format": 2, "window": {"w": 640, "h": 480}, "items": [
        {"id": "barre1", "kind": "bar", "var": "produit", "x": 20, "y": 20, "w": 126, "h": 260, "design": "soft", "dir": "v", "scale": True, "max": 100, "zones": ecrit_["items"][0]["zones"], "paint": "blend"}]}
    # « Une seule couleur » retire les zones ; « Remplissage » s'en va avec elles.
    fiche(page, "vi-zone-set-none").click()
    expect(fiche(page, "vi-paint")).to_have_count(0)
    assert zones_de(page) == []
    # Une glissière debout ; couchée, elle n'a pas de hauteur à régler.
    page.locator('.vd-pal[data-kind="slider-v"]').click()
    expect(fiche(page, "vi-id")).to_have_value("glissiere1")
    assert canevas(page)["places"]["glissiere1"][2:] == [80, 180]
    page.locator('.vd-pal[data-kind="bar"]').click()
    expect(fiche(page, "vi-id")).to_have_value("barre2")
    assert canevas(page)["places"]["barre2"][2] == 200 and fiche_lue(page, "vi-dir", "vi-scale") == ["h", "1"]
    enregistre(page)
    neuves = [{k: v for k, v in x.items() if k not in ("x", "y")} for x in sur_le_disque(d)["items"][1:]]
    assert neuves == [{"id": "glissiere1", "kind": "slider", "role": "control", "design": "soft", "dir": "v"}, {"id": "barre2", "kind": "bar", "role": "indicator", "design": "soft", "scale": True}], neuves


def test_le_couvercle_et_le_texte_d_etat(atelier):
    """« Couvercle » ferme un réservoir, à plat ou en dôme : un choix en images, « Ouvert » d'office. « Texte d'état : Non »
    ne laisse d'un voyant, d'une case, d'un interrupteur que son dessin, et retire de la fiche les deux textes ; ceux qu'on
    avait écrits reviennent avec lui. Aucun ne change le format de la vue."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page)
    page.locator('.vd-pal[data-kind="tank"]').click()
    expect(fiche(page, "vi-id")).to_have_value("reservoir1")
    assert coche(page, "vi-lid", ["Ouvert"]) and pose(page, "reservoir1").locator(".fe-lid").count() == 0
    for cle, nom, haut in (("flat", "Plat", 10), ("dome", "En dôme", 16)):
        fiche(page, "vi-lid-" + cle).click()
        expect(pose(page, "reservoir1").locator(f".lid-{cle} .fe-lid")).to_be_visible()
        assert coche(page, "vi-lid", [nom]) and pose(page, "reservoir1").locator(".fe-lid").evaluate("(e) => e.getBoundingClientRect().height") == haut
    # Rouvert, le modèle n'en dit plus rien. Le nom du réglage n'est pas un de ses boutons : un clic dessus ne choisit rien.
    fiche(page, "vi-lid-open").click()
    expect(pose(page, "reservoir1").locator(".fe-lid")).to_have_count(0)
    enregistre(page)
    assert "lid" not in sur_le_disque(d)["items"][0]
    fiche(page, "vi-lid-dome").click()
    expect(pose(page, "reservoir1").locator(".fe-lid")).to_be_visible()
    page.locator("#inspector .insp-label", has_text="Couvercle").click()
    page.locator('.vd-pal[data-kind="led"]').click()
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    regle(page, "vi-var", "arreter")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — booléen")
    regle(page, "vi-kind", "check")
    regle(page, "vi-onText", "en marche")
    expect(pose(page, "voyant1").locator(".fe-state")).to_have_count(1)
    regle(page, "vi-hideText", "1")
    expect(pose(page, "voyant1").locator(".fe-state")).to_have_count(0)
    expect(fiche(page, "vi-onText")).to_have_count(0)
    enregistre(page)
    assert [{k: v for k, v in x.items() if k not in ("x", "y", "design")} for x in sur_le_disque(d)["items"]] == [
        {"id": "reservoir1", "kind": "tank", "role": "indicator", "lid": "dome"}, {"id": "voyant1", "kind": "check", "var": "arreter", "onText": "en marche", "hideText": True}]
    regle(page, "vi-hideText", "")
    expect(fiche(page, "vi-onText")).to_have_value("en marche")
    expect(pose(page, "voyant1").locator(".fe-state")).to_have_count(1)


# --- dans l'éditeur : la face-avant ----------------------------------------------------------------------------------------------

def regle_la_face(page, cle, valeur):
    """Règle un champ de la fiche d'un élément de la face-avant, et attend que la fiche le montre."""
    champ = page.locator(f'#inspector [data-key="fa-{cle}"]')
    if champ.evaluate("(e) => e.tagName") == "SELECT":
        champ.select_option(valeur)
    else:
        champ.fill(str(valeur))
        champ.press("Enter")
    expect(page.locator(f'#inspector [data-key="fa-{cle}"]')).to_have_value(str(valeur))


def test_les_formes_nouvelles_sur_la_face_avant(app):
    """La face-avant d'un VI offre les mêmes formes, et la même fiche : un cadran à zones, un bouton rotatif, un
    réservoir, un interrupteur à levier, un voyant carré d'une couleur qu'on écrit. Le VI les enregistre avec ses
    éléments, sans changer de format ; exécuté seul, il vit avec elles : le bouton rotatif règle la consigne, le cadran
    la suit, le levier allume le voyant."""
    srv, page = app
    ecrit(srv, page, "Cadrans", {"Main": recopie()})
    face(page)
    modifier(page)
    choisit_sur_la_face(page, "regime")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Afficheur 7 segments", "Horloge", "Graphe déroulant"]
    regle_la_face(page, "style", "gauge")
    expect(item(page, "regime").locator(".fe-gauge")).to_have_count(1)
    regle_la_face(page, "max", 50)
    expect(item(page, "regime").locator(".fe-dial-text")).to_have_text(["0", "10", "20", "30", "40", "50"])
    page.locator('#inspector [data-key="fa-zone-add"]').click()
    expect(page.locator('#inspector [data-key="fa-zone-from-0"]')).to_have_value("40")
    expect(item(page, "regime").locator(".fe-zone")).to_have_count(1)
    regle_la_face(page, "mark", 45)
    expect(item(page, "regime").locator(".fe-dial-mark")).to_have_count(1)
    choisit_sur_la_face(page, "consigne")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Champ", "Glissière", "Bouton rotatif"]
    regle_la_face(page, "style", "knob")
    expect(item(page, "consigne").locator(".fe-rotary")).to_have_count(1)
    regle_la_face(page, "max", 50)
    regle_la_face(page, "step", 0.5)
    choisit_sur_la_face(page, "niveau")
    regle_la_face(page, "style", "tank")
    expect(item(page, "niveau").locator(".fe-fill")).to_have_count(1)
    regle_la_face(page, "max", 10)
    choisit_sur_la_face(page, "marche")
    regle_la_face(page, "style", "toggle")
    expect(item(page, "marche").locator(".fe-toggle")).to_have_count(1)
    choisit_sur_la_face(page, "alarme")
    regle_la_face(page, "shape", "square")
    regle_la_face(page, "color", "#")
    expect(page.locator('#inspector [data-key="fa-color-hex"]')).to_have_value("#808080")
    regle_la_face(page, "color-hex", "#c00")
    expect(item(page, "alarme").locator(".fe-led")).to_have_class(re.compile(r"\bled-square\b"))
    save(page)
    vi = saved_vi(srv, "Cadrans", "Main")
    regles = {x["var"]: {k: v for k, v in x.items() if k not in ("var", "x", "y")} for x in sans_famille(vi["panel"]["items"])}
    assert regles == {"regime": {"style": "gauge", "max": 50, "zones": [{"from": 40, "color": "red"}], "mark": 45}, "consigne": {"style": "knob", "max": 50, "step": 0.5},
                      "niveau": {"style": "tank", "max": 10}, "marche": {"style": "toggle"}, "alarme": {"shape": "square", "color": "#c00"}}, regles
    assert vi["format"] < 43, vi["format"]                                        # ces formes ne demandent pas un format récent
    # Exécuté seul, le VI vit avec ces formes.
    utiliser(page)
    execute(page, "En cours…")
    expect(item(page, "regime").locator(".fe-dial-value")).to_have_text("12.5")
    item(page, "consigne").locator(".fe-rotary").focus()
    page.keyboard.press("PageUp")
    expect(item(page, "consigne").locator(".fe-dial-value")).to_have_text("17.5")
    expect(item(page, "regime").locator(".fe-dial-value")).to_have_text("17.5")
    assert item(page, "regime").locator(".fe-needle").get_attribute("transform") == "translate(100 96) rotate(-36.00)"
    expect(item(page, "niveau").locator(".fe-readout")).to_have_text("3")
    item(page, "marche").locator(".fe-toggle").click()
    expect(item(page, "alarme").locator(".fe")).to_have_class(re.compile(r"\bon\b"))
    assert item(page, "alarme").locator(".fe-led").evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(204, 0, 0)"
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


def test_la_place_et_la_taille_au_pixel_sur_la_face_avant(app):
    """La fiche d'un élément de la face-avant finit par sa place et sa taille, au pixel, comme dans une vue web. « Gauche »
    et « Haut » sont où il est, même quand la feuille le range d'office ; en écrire une fixe la place de tous, sans qu'aucun
    ne bouge. « Largeur » et « Hauteur » vides, il a sa taille d'office ; une glissière couchée n'a pas de hauteur à
    régler. Une barre dressée échange sa longueur ; son couvercle, ses couleurs se choisissent comme dans la vue."""
    srv, page = app
    ecrit(srv, page, "Places", {"Main": recopie()})
    face(page)
    modifier(page)
    champ = lambda cle: page.locator(f'#inspector [data-key="fa-{cle}"]')
    places_ = lambda: page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.face-item')].map((e) => [e.dataset.key.slice(2),
        [e.offsetLeft, e.offsetTop, e.offsetWidth, e.offsetHeight]]))""")
    depart = places_()
    assert page.locator(".face-item.auto").count() == len(depart) == 7
    choisit_sur_la_face(page, "regime")
    regle_la_face(page, "style", "bar")
    regle_la_face(page, "scale", "1")
    x, y = depart["regime"][:2]
    assert [champ(k).input_value() for k in "xywh"] == [str(x), str(y), "", ""]
    # Le coin, tiré en travers, ne règle que sa largeur.
    coin = box_of(item(page, "regime").locator('.face-grip[data-grip="se"]'))
    glisse(page, coin["x"] + coin["width"] / 2, coin["y"] + coin["height"] / 2, 60, 0)
    expect(champ("w")).to_have_value("260")
    assert champ("h").input_value() == ""
    page.keyboard.press("Control+z")
    expect(champ("w")).to_have_value("")
    # Sa hauteur : la barre s'épaissit ; les autres ne bougent pas, et leur place est écrite.
    regle_la_face(page, "h", 90)
    assert places_()["regime"][2:] == [200, 90] and {k: v[:2] for k, v in places_().items()} == {k: v[:2] for k, v in depart.items()}
    assert page.locator(".face-item.auto").count() == 0
    assert item(page, "regime").locator(".fe-bar").evaluate("(e) => e.getBoundingClientRect().height") == pytest.approx(90 - 19.8 - 17, abs=0.5)
    regle_la_face(page, "x", x + 7)
    regle_la_face(page, "w", 260)
    assert places_()["regime"] == [x + 7, y, 260, 90]
    # Ce qui n'est pas un nombre est refusé ; hors de ses bornes, il y est ramené.
    champ("y").fill("en bas")
    champ("y").press("Enter")
    expect(champ("y")).to_have_value(str(y))
    champ("w").fill("2")
    champ("w").press("Enter")
    expect(champ("w")).to_have_value("10")
    page.keyboard.press("Control+z")
    expect(champ("w")).to_have_value("260")
    # Dressée : 260 de long ; ses 53 px d'épaisseur la suivent.
    regle_la_face(page, "dir", "v")
    assert places_()["regime"][2:] == [119, 260] and [champ(k).input_value() for k in "wh"] == ["119", "260"]
    champ("zone-set-cold").click()
    expect(champ("zone-from-2")).to_be_visible()
    champ("paint-zones").click()
    expect(item(page, "regime").locator(".fe-fill")).to_have_class(re.compile(r"\bfe-painted\b"))
    # Une glissière couchée : pas de hauteur ; debout, si.
    choisit_sur_la_face(page, "pas")
    regle_la_face(page, "style", "slider")
    expect(champ("w")).to_have_count(1)
    assert champ("h").count() == 0
    regle_la_face(page, "dir", "v")
    expect(champ("h")).to_have_count(1)
    choisit_sur_la_face(page, "niveau")
    regle_la_face(page, "style", "tank")
    champ("lid-flat").click()
    expect(item(page, "niveau").locator(".fe-lid")).to_be_visible()
    save(page)
    vi = saved_vi(srv, "Places", "Main")
    regles = {x["var"]: {k: v for k, v in x.items() if k != "var"} for x in sans_famille(vi["panel"]["items"])}
    assert set(regles) == set(depart) and {k: [v["x"], v["y"]] for k, v in regles.items() if k != "regime"} == {k: v[:2] for k, v in depart.items() if k != "regime"}
    zones = regles["regime"].pop("zones")
    assert [z["color"] for z in zones] == ["blue", "green", "red"] and regles["regime"] == {"x": x + 7, "y": y, "style": "bar", "scale": True, "h": 260, "w": 119, "dir": "v", "paint": "zones"}
    assert regles["niveau"]["lid"] == "flat" and vi["format"] < 43


def test_l_aide_dit_les_formes_nouvelles(app):
    """Le sujet « Face-avant » de l'aide dit les formes à échelle et leurs réglages, les zones de couleur, le sens d'une
    barre, le bouton rotatif et ses touches, la couleur, le grand afficheur ; le sujet « Dessiner l'IHM » y renvoie, et nomme
    l'exemple."""
    srv, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("un bouton lumineux, un interrupteur, à bascule ou à levier", "Un cadran, un bouton rotatif, une barre, un réservoir, un thermomètre",
                  "Une barre n'est graduée que si on le demande", "« Zones de couleur »", "« Zone » ajoute une zone", "quatre jeux tout faits", "« Sens »", "Tourner un bouton rotatif",
                  "Page précédente et Page suivante de dix", "« Autre… », qui s'écrit #c00000", "Un grand afficheur"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("un bouton, une glissière, un cadran, un graphe… de la palette", "ses graduations, ses zones de couleur, son repère (voir « Face-avant »)",
                  "« DemoTableauDeBord » : le tableau de bord d'un moteur simulé, au thème sombre"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    assert "`" not in aide.locator(".help-body").inner_text()
