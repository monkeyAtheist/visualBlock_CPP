"""Les propriétés des éléments de l'IHM, à l'écran (format 47 des VI) : ce que les fenêtres font des réglages qu'un nœud
« Propriétés » écrit pendant que le programme tourne. Dans la fenêtre d'un programme à face-avant, jouée par Chromium :
l'élément visé prend le réglage — son libellé, son échelle, ses décimales, sa couleur, son texte, sa place —, lui seul est
refait, et sa boîte reste ; un réglage retiré rend le réglage d'office ; un élément déplacé entre dans la fenêtre, ou en
sort ; ce qu'on tenait est relâché, une saisie en cours validée, le clavier rendu ; une page rechargée retrouve les
réglages. De même dans la fenêtre d'une vue web dessinée : tous les éléments d'une variable, ou un seul par son nom, et
ses écrans. Dans l'éditeur : un VI exécuté depuis sa face-avant, la feuille qu'on dispose, l'exécution suivante.

Et le nœud lui-même, dans l'éditeur : posé depuis la palette, famille « IHM », il vise d'abord ce que l'IHM montre ; sa
fiche et ses menus règlent ce qu'il vise — une variable du VI, une variable globale, un élément de la vue web, un décor de
la face-avant — et ses lignes, un réglage lu ou écrit ; sa poignée et son compteur en ajoutent ; ce qu'aucune IHM ne
montre est signalé ; une cible qui n'existe plus, un fichier écrit à la main se corrigent depuis la fiche ; une variable
visée tient au VI comme par un accès, une variable globale visée au projet — la page « Variables globales » dit qui la
vise, et elle ne se supprime pas ; le nœud se copie d'un VI à l'autre, et ne devient un sous-VI que s'il vise ce qui se
vise de partout. L'aide « Propriétés d'un élément de l'IHM » ; l'exemple DemoProprietes.

Ce que le cœur lit, vérifie et génère d'un nœud « Propriétés » est dans tests/test_proprietes.py ; ce qui voyage, dans
tests/test_proprietes_transport.py.

    python3 -m pytest tests/test_ui_proprietes.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli, wire
from test_face_avant import projet
from test_globales_ihm import globales
from test_ihm import avec_ihm
from test_ihm_transport import Ihm
from test_proprietes import prop, tourne
from test_structures import struct
from test_ui import activate, aide, app, browser, center, choose, open_vi, pin, place  # noqa: F401
from test_ui import wire as tire
from test_ui_face_avant import execute, face, item, modifier, utiliser
from test_ui_ihm import ouvre, voit
from test_ui_structures import border, expect_no_error, save, wire_at
from test_ui_variables import count_requests, idle, inspector, open_globals, open_list
from test_ui_variables import rows as lignes_de_la_liste
from test_ui_vue_dessinee import choisit, ouvre_la_vue, par_le_menu, regle
from test_variables import const, rd, var, wr
from test_vue_web import vue


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur de lui-même : le programme écrit l'adresse de sa page."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


# --- les VI, les IHM et les programmes de ces essais ------------------------------------------------------------------------

# Ce que le diagramme d'essai lit pour écrire ses réglages, et ce qu'il montre.
SOURCES = [var("ecrire", "ecrire", "bool", "in", False), var("texte", "texte", "string", "in", "Tension"), var("nombre", "nombre", "f64", "in", 50),
           var("entier", "entier", "i32", "in", 2), var("gauche", "gauche", "i32", "in", 900), var("large", "large", "i32", "in", 180),
           var("drapeau", "drapeau", "bool", "in", False), var("couleur", "couleur", "string", "in", "red"), var("choix", "choix", "string", "in", "v"),
           var("stop", "stop", "bool", "in", False), var("tours", "tours", "i32", "out", 0), var("jauge", "jauge", "f64", "out", 0),
           var("seuil", "seuil", "f64", "in", 5), var("tenu", "tenu", "bool", "in", False), var("dehors", "dehors", "i32", "out", 0)]


def pilote(ecritures, elements=None):
    """Un VI en boucle. À chaque tour où « ecrire » est vrai, chaque nœud « Propriétés » écrit ses réglages, pris dans les
    commandes « texte », « nombre », « entier », « gauche », « large », « drapeau », « couleur » et « choix » : ecritures =
    [(cible, {réglage: commande})]. « jauge » vaut 10 ; « dehors » compte les tours."""
    lus, noeuds, liens = [], [], []
    for k, (cible, lignes) in enumerate(ecritures):
        noeuds.append(prop(f"P{k}", 220, 20 + 130 * k, ["=" + cle for cle in lignes], cible))
        for cle, source in lignes.items():
            n = len(lus) + 1
            lus.append(rd(f"r{n}", source, 20, 40 * n - 20))
            liens.append(wire(100 + n, (f"r{n}", "out"), (f"P{k}", "=" + cle)))
    ecrit = struct("C", "case", 40, 60, 460, max(200, 40 * len(lus) + 40, 130 * len(ecritures) + 40), frames=[(lus + noeuds, liens), ([], [])])
    dedans = [rd("re", "ecrire", 10, 10), ecrit, wr("wd", "dehors", 600, 300), const("c10", "f64", 10, 560, 360), wr("wj", "jauge", 660, 364)]
    fils = [wire(1, ("re", "out"), ("C", "sel")), wire(2, ("L", "i"), ("wd", "in")), wire(3, ("c10", "out"), ("wj", "in"))]
    return ([tourne(dedans, fils)], [], list(SOURCES)) + (() if elements is None else (elements,))


# La face-avant d'essai : les commandes à gauche et à droite ; au milieu « jauge », un cadran de 0 à 200 volts, « seuil »,
# un champ, « tenu », un bouton vrai tant qu'on le tient, et un texte ; « dehors » est posé hors de la zone que la fenêtre
# montre.
ZONE = {"x": 0, "y": 0, "w": 760, "h": 470}
FACE = [{"var": "ecrire", "style": "switch", "x": 40, "y": 30}, {"var": "texte", "x": 40, "y": 90}, {"var": "nombre", "x": 40, "y": 150},
        {"var": "entier", "x": 40, "y": 210}, {"var": "gauche", "x": 40, "y": 270}, {"var": "drapeau", "style": "switch", "x": 40, "y": 330},
        {"var": "couleur", "x": 40, "y": 390}, {"var": "large", "x": 560, "y": 200}, {"var": "choix", "x": 560, "y": 260}, {"var": "stop", "x": 560, "y": 400},
        {"var": "jauge", "style": "gauge", "x": 300, "y": 30, "min": 0, "max": 200, "unit": "V"}, {"var": "seuil", "x": 300, "y": 230, "w": 140},
        {"var": "tenu", "style": "button", "action": "switch-hold", "text": "Tenir", "x": 300, "y": 300}, {"var": "tours", "x": 560, "y": 30},
        {"var": "dehors", "x": 900, "y": 100}, {"id": "d1", "kind": "text", "x": 300, "y": 370, "text": "Mesure"}]
ECRIT_FACE = [({"var": "jauge"}, {"label": "texte", "max": "nombre", "digits": "entier", "hideLabel": "drapeau", "color": "couleur"}),
              ({"decor": "d1"}, {"text": "texte"}), ({"var": "dehors"}, {"x": "gauche"}), ({"var": "seuil"}, {"max": "nombre", "w": "large"}),
              ({"var": "tenu"}, {"text": "texte"})]
NOMBRE_FACE = 15      # les éléments que la fenêtre montre : tous, sauf « dehors »

# La même, dessinée dans une vue web : « jauge » y est un cadran et une barre ; « loin » est hors de la fenêtre. Les
# commandes du diagramme d'essai sont liées à la vue sans y être dessinées : les essais les règlent sans passer par elle.
LIEES = [{"var": k} for k in ("ecrire", "texte", "nombre", "entier", "gauche", "large", "drapeau", "couleur", "choix")]
VUE = {"format": 2, "window": {"title": "Banc des propriétés", "w": 640, "h": 480, "stop": "stop"}, "vars": LIEES,
       "items": [
           {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc", "size": 18},
           {"id": "cadran", "kind": "gauge", "var": "jauge", "x": 300, "y": 40, "min": 0, "max": 200, "unit": "V"},
           {"id": "barre", "kind": "bar", "var": "jauge", "x": 300, "y": 240, "w": 200, "max": 20, "color": "amber"},
           {"id": "seuil", "kind": "field", "var": "seuil", "x": 20, "y": 80, "w": 140, "tab": 2},
           {"id": "tenir", "kind": "button", "var": "tenu", "action": "switch-hold", "text": "Tenir", "x": 20, "y": 150},
           {"id": "tours", "kind": "field", "var": "tours", "x": 20, "y": 220, "w": 120},
           {"id": "arret", "kind": "button", "var": "stop", "x": 20, "y": 400, "text": "Arrêter"},
           {"id": "loin", "kind": "field", "var": "dehors", "x": 900, "y": 300, "w": 120},
       ]}
ECRIT_VUE = [({"var": "jauge"}, {"label": "texte", "max": "nombre", "digits": "entier"}), ({"element": "barre"}, {"color": "couleur"}),
             ({"element": "titre"}, {"text": "texte", "color": "couleur"}), ({"element": "loin"}, {"x": "gauche"}),
             ({"var": "seuil"}, {"max": "nombre", "w": "large"}), ({"var": "tenu"}, {"text": "texte"})]

# Une vue de deux écrans : une barre d'écrans et un bouton d'écran sur tous ; « tours » sur le premier, « loin » sur le second.
ECRANS = {"format": 3, "window": {"title": "Écrans", "w": 640, "h": 480, "stop": "stop"}, "vars": LIEES,
          "screens": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}],
          "items": [
              {"id": "barre", "kind": "nav", "x": 20, "y": 10, "w": 300},
              {"id": "suite", "kind": "goto", "to": "+1", "x": 500, "y": 10},
              {"id": "tours", "kind": "field", "var": "tours", "screen": "un", "x": 20, "y": 200, "w": 120},
              {"id": "loin", "kind": "field", "var": "dehors", "screen": "deux", "x": 20, "y": 200, "w": 120},
              {"id": "arret", "kind": "button", "var": "stop", "x": 20, "y": 400, "text": "Arrêter"},
          ]}
ECRIT_ECRANS = [({"element": "barre"}, {"dir": "choix"}), ({"element": "suite"}, {"text": "texte"}), ({"element": "loin"}, {"x": "gauche", "label": "texte"})]


# Des éléments qui en contiennent d'autres (format 48 des VI, 5 d'une vue), le même banc deux fois. « reglages », un
# panneau, tient un champ et un bouton ; « feuillets », des onglets posés hors de la fenêtre, tiennent un cadran et un
# compteur. Une barre de menus a pour articles des couleurs : « couleur » reçoit leur nom. Sur la face-avant, les commandes
# du diagramme d'essai sont hors de la zone : les essais les règlent sans passer par la fenêtre.
DEDANS = [{"id": "seuil", "var": "seuil", "in": "reglages", "x": 20, "y": 10, "w": 140},
          {"id": "tenir", "var": "tenu", "action": "switch-hold", "text": "Tenir", "in": "reglages", "x": 20, "y": 80},
          {"id": "cadran", "var": "jauge", "in": "feuillets", "page": "un", "x": 10, "y": 10},
          {"id": "loin", "var": "dehors", "in": "feuillets", "page": "deux", "x": 10, "y": 10, "w": 120}]
CONTENEURS = [{"id": "reglages", "kind": "panel", "x": 20, "y": 40, "w": 280, "h": 220, "text": "Réglages"},
              {"id": "feuillets", "kind": "tabs", "x": 900, "y": 40, "w": 300, "h": 260, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]}]
FORMES = {"seuil": "field", "tenu": "button", "jauge": "gauge", "dehors": "field"}
MENUS = {"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 640, "h": 30,
         "menus": [{"id": "fond", "title": "Fond", "items": [{"id": "blue", "title": "Bleu"}, {"sep": True}, {"id": "green", "title": "Vert"}]}]}
FACE_CONTENEURS = CONTENEURS + [{**{k: v for k, v in e.items() if k != "id"}, "style": FORMES[e["var"]]} for e in DEDANS] + [
    {**MENUS, "menuVar": "couleur"}, {"var": "tours", "x": 20, "y": 300}, {"var": "stop", "x": 20, "y": 400}] + [
    {"var": v["var"], "x": 1400, "y": 40 + 60 * k} for k, v in enumerate(LIEES)]
VUE_CONTENEURS = {"format": 6, "window": {"title": "Des panneaux", "w": 640, "h": 480, "stop": "stop"}, "vars": LIEES,
                  "items": CONTENEURS + [{**e, "kind": FORMES[e["var"]]} for e in DEDANS] + [
                      {**MENUS, "var": "couleur"}, {"id": "tours", "kind": "field", "var": "tours", "x": 20, "y": 300, "w": 120},
                      {"id": "arret", "kind": "button", "var": "stop", "x": 20, "y": 400, "text": "Arrêter"}]}


def ecrit_conteneurs(sorte):
    """Ce que le diagramme écrit : au panneau son titre, son fond, sa largeur, et s'il est grisé ; aux onglets leur place et
    le côté de leur barre ; au bouton posé dans le panneau, son texte ; à la barre de menus la taille de ses lettres, et si
    elle est grisée."""
    return [({sorte: "reglages"}, {"text": "texte", "fill": "couleur", "w": "large", "dimmed": "drapeau"}), ({sorte: "feuillets"}, {"x": "gauche", "side": "choix"}),
            ({"var": "tenu"}, {"text": "texte"}), ({sorte: "menus"}, {"dimmed": "drapeau", "size": "entier"})]


class Programmes:
    """Les programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            if nom in ("Face", "Conteneurs"):
                ecritures, elements, zone = {"Face": (ECRIT_FACE, FACE, ZONE), "Conteneurs": (ecrit_conteneurs("decor"), FACE_CONTENEURS, dict(ZONE, w=640, h=480))}[nom]
                d = avec_ihm(projet(self.racine, {"Main": pilote(ecritures, elements)}, nom=nom), {"on": True, "title": "Banc des propriétés", "zone": zone, "stop": "stop"})
            else:
                ecritures, modele = {"Vue": (ECRIT_VUE, VUE), "Ecrans": (ECRIT_ECRANS, ECRANS),
                                     "VueConteneurs": (ecrit_conteneurs("element"), VUE_CONTENEURS)}[nom]
                d = vue(projet(self.racine, {"Main": pilote(ecritures)}, nom=nom), modele, {})
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("proprietes"))


@pytest.fixture
def fenetre(browser):  # noqa: F811
    """Lance un programme et ouvre sa page dans Chromium, à la taille de sa fenêtre : rend (programme, page). Ce que la
    console de la page dit en erreur fait échouer l'essai."""
    ouverts = []

    def ouvrir(exe, largeur, hauteur):
        i = Ihm(exe, bonjour=False, env={"FILAIRE_IHM_GRACE_MS": "400"})
        contexte = browser.new_context(viewport={"width": largeur, "height": hauteur})
        page = contexte.new_page()
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        ouverts.append((i, contexte, problemes))
        page.goto(f"http://127.0.0.1:{i.port}/?t={i.jeton}")
        return i, page

    yield ouvrir
    for i, contexte, _ in ouverts:
        i.tue()
        try:
            contexte.close()
        except Exception:
            pass
    for _, _, problemes in ouverts:
        # Une demande coupée par la fin du programme n'est pas une faute de la page.
        graves = [p for p in problemes if "Failed to load resource" not in p and "ERR_CONNECTION" not in p and "Failed to fetch" not in p]
        assert not graves, graves


# Ce qu'un élément montre, lu en une fois : son libellé, les nombres de son échelle, sa valeur et son unité (un cadran), ce
# qu'une barre a de rempli, sa couleur, ce qui est écrit dessus, sa place et sa taille.
LIT = """(b) => {
  if (!b) return null;
  const fe = b.querySelector('.fe');
  const lu = (s) => { const n = b.querySelector(s); return n ? n.textContent : null; };
  return {
    libelle: lu('.fe-label'), echelle: [...b.querySelectorAll('.fe-dial-text')].map((t) => t.textContent), valeur: lu('.fe-dial-value'), unite: lu('.fe-dial-unit'),
    rempli: b.querySelector('.fe-fill')?.style.width ?? null, couleur: fe ? fe.style.getPropertyValue('--tc') : '', texte: lu('.fe-key, .fd'),
    place: [b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight],
  };
}"""
# Marque chaque boîte et son corps ; puis dit, par élément, si la boîte et le corps sont encore ceux qu'on a marqués.
MARQUE = "() => { for (const b of document.querySelectorAll('.face-item')) { b.dataset.avant = '1'; if (b.firstElementChild) b.firstElementChild.dataset.avant = '1'; } }"
GARDES = """() => Object.fromEntries([...document.querySelectorAll('.face-item')].map((b) =>
    [b.dataset.key, (b.dataset.avant === '1' ? 'boîte' : '') + (b.firstElementChild?.dataset.avant === '1' ? '+corps' : '')]))"""
CLES = "() => [...document.querySelectorAll('.face-item')].map((b) => b.dataset.key)"
CADRAN = {"libelle": "jauge", "echelle": ["0", "50", "100", "150", "200"], "valeur": "10", "unite": "V", "rempli": None, "couleur": "", "texte": None}


def montre(page, cle):
    """Ce que montre un élément de la fenêtre : sa clé (« v:jauge », « d:d1 ») sur une face-avant, son nom dans une vue."""
    return page.locator(f'.face-item[data-key="{cle}"]').evaluate(LIT)


def refaits(page):
    """Les éléments dont le corps a été refait depuis MARQUE, leur boîte restant la même ; tout autre écart fait échouer."""
    gardes = page.evaluate(GARDES)
    assert all(v in ("boîte", "boîte+corps") for v in gardes.values()), gardes
    return sorted(k for k, v in gardes.items() if v == "boîte")


def ok(reponse):
    assert reponse[0] == 200 and reponse[1].get("ok") is True, reponse


# --- dans la fenêtre d'un programme à face-avant ----------------------------------------------------------------------------

def test_la_fenetre_d_un_programme_applique_les_reglages(programmes, fenetre):
    """Tant que le diagramme n'a rien écrit, la fenêtre montre la fiche : un cadran « jauge », de 0 à 200 volts. Il écrit :
    le cadran prend le libellé, le maximum, les décimales et la couleur écrits, le texte et le bouton leur texte, le champ
    sa borne et sa largeur. Seuls les éléments visés sont refaits, et leur boîte reste ; les autres ne sont pas touchés. Un
    réglage qui change ne refait que ses éléments."""
    i, page = fenetre(programmes["Face"], ZONE["w"], ZONE["h"])
    expect(item(page, "jauge").locator(".fe-dial-value")).to_have_text("10")
    assert montre(page, "v:jauge") == dict(CADRAN, place=[300, 30, 200, 172])
    assert montre(page, "d:d1")["texte"] == "Mesure" and montre(page, "v:tenu")["texte"] == "Tenir" and montre(page, "v:seuil")["place"][2] == 140
    expect(page.locator(".face-item")).to_have_count(NOMBRE_FACE)                           # « dehors », hors de la zone, n'y est pas
    page.evaluate(MARQUE)
    item(page, "ecrire").locator(".fe-switch").click()
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")
    expect(item(page, "jauge").locator(".fe-dial-value")).to_have_text("10.00")
    expect(item(page, "tenu").locator(".fe-key")).to_have_text("Tension")
    expect(item(page, "seuil")).to_have_css("width", "180px")
    jauge = montre(page, "v:jauge")
    rouge = jauge.pop("couleur")
    assert jauge == {"libelle": "Tension", "echelle": ["0", "10", "20", "30", "40", "50"], "valeur": "10.00", "unite": "V", "rempli": None, "texte": None,
                     "place": [300, 30, 200, 172]}
    assert rouge != "" and montre(page, "d:d1")["texte"] == "Tension"
    assert refaits(page) == ["d:d1", "v:jauge", "v:seuil", "v:tenu"] and len(page.evaluate(CLES)) == NOMBRE_FACE
    # Le champ a sa borne : ce qu'on y saisit au-delà y est ramené.
    champ = item(page, "seuil").locator("input.fe-box")
    champ.fill("80")
    champ.press("Enter")
    voit(i, lambda p: p.valeurs.get("seuil") == 50)
    # Un réglage change : seuls ses éléments sont refaits.
    page.evaluate(MARQUE)
    ok(i.regle("couleur", "blue"))
    expect(item(page, "jauge").locator(".fe")).not_to_have_attribute("data-avant", "1")
    bleu = montre(page, "v:jauge")["couleur"]
    assert bleu not in ("", rouge) and refaits(page) == ["v:jauge"]
    # Une couleur écrite en toutes lettres.
    ok(i.regle("couleur", "#0a7"))
    expect(item(page, "jauge").locator(".fe")).to_have_attribute("style", re.compile("#0a7"))
    # Le libellé caché, puis rendu.
    item(page, "drapeau").locator(".fe-switch").click()
    expect(item(page, "jauge").locator(".fe-label")).to_have_count(0)
    item(page, "drapeau").locator(".fe-switch").click()
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")


def test_un_reglage_retire_rend_le_reglage_d_office(programmes, fenetre):
    """Écrire le réglage absent — un texte vide, « pas un nombre », un entier négatif, une couleur qui n'en est pas une —
    retire le réglage : l'élément prend son réglage d'office, et non celui de sa fiche. Le cadran reprend le nom de sa
    variable, l'échelle de 0 à 100, autant de décimales qu'il en faut, la couleur de son type ; le bouton, le nom de sa
    variable ; le champ, sa largeur d'office ; le texte que le diagramme a vidé reste vide."""
    i, page = fenetre(programmes["Face"], ZONE["w"], ZONE["h"])
    item(page, "ecrire").locator(".fe-switch").click()
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")
    expect(item(page, "jauge").locator(".fe-dial-value")).to_have_text("10.00")
    for ident, valeur in (("texte", ""), ("nombre", "NaN"), ("entier", -3), ("couleur", "violet"), ("large", -1)):
        ok(i.regle(ident, valeur))
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("jauge")
    expect(item(page, "jauge").locator(".fe-dial-value")).to_have_text("10")
    expect(item(page, "jauge").locator(".fe-dial-text").last).to_have_text("100")
    expect(item(page, "tenu").locator(".fe-key")).to_have_text("tenu")
    expect(page.locator('.face-item[data-key="d:d1"] .fd')).to_have_text("")
    expect(item(page, "seuil")).to_have_css("width", "150px")
    assert montre(page, "v:jauge") == dict(CADRAN, echelle=["0", "20", "40", "60", "80", "100"], place=[300, 30, 200, 172])
    # Le champ n'a plus de borne.
    champ = item(page, "seuil").locator("input.fe-box")
    champ.fill("80")
    champ.press("Enter")
    voit(i, lambda p: p.valeurs.get("seuil") == 80)
    # Et le diagramme écrit de nouveau : le réglage revient.
    ok(i.regle("texte", "Débit"))
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Débit")
    expect(page.locator('.face-item[data-key="d:d1"] .fd')).to_have_text("Débit")


def test_un_element_entre_dans_la_fenetre_et_en_sort(programmes, fenetre):
    """« dehors » est posé hors de la zone : la fenêtre ne le dessine pas. Le diagramme lui écrit une place dans la zone :
    il y entre, à son rang parmi les éléments — après les autres variables, avant le texte —, avec sa valeur du moment, et
    il vit. Une place hors de la zone : il en sort. Les autres ne bougent pas."""
    i, page = fenetre(programmes["Face"], ZONE["w"], ZONE["h"])
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    expect(item(page, "dehors")).to_have_count(0)
    avant = page.evaluate(CLES)
    assert "v:dehors" not in avant and len(avant) == NOMBRE_FACE
    ok(i.regle("gauche", 560))
    item(page, "ecrire").locator(".fe-switch").click()
    expect(item(page, "dehors")).to_have_count(1)
    expect(item(page, "dehors").locator("output")).not_to_have_text("0")                  # il a sa valeur, et la suit
    lu = item(page, "dehors").locator("output").inner_text()
    expect(item(page, "dehors").locator("output")).not_to_have_text(lu)
    apres = page.evaluate(CLES)
    assert apres == avant[:avant.index("d:d1")] + ["v:dehors"] + avant[avant.index("d:d1"):], apres
    assert montre(page, "v:dehors")["place"][:2] == [560, 100]
    # Une autre place dans la zone : il s'y rend ; hors de la zone : il sort.
    ok(i.regle("gauche", 580))
    expect(item(page, "dehors")).to_have_css("left", "580px")
    ok(i.regle("gauche", 2000))
    expect(item(page, "dehors")).to_have_count(0)
    assert page.evaluate(CLES) == avant
    # Et il revient.
    ok(i.regle("gauche", 600))
    expect(item(page, "dehors")).to_have_css("left", "600px")
    expect(item(page, "dehors").locator("output")).not_to_have_text("0")


def tient_et_saisit(i, page, bouton, champ):
    """Un réglage arrive pendant qu'on se sert de l'élément qu'il vise : le bouton qu'on tenait est relâché, et le
    programme le lit faux ; le champ où l'on saisissait valide sa saisie, et retrouve le clavier dans son corps neuf."""
    b = bouton.bounding_box()
    page.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    page.mouse.down()
    voit(i, lambda p: p.valeurs.get("tenu") is True)
    ok(i.regle("texte", "Lâché"))
    expect(bouton).to_have_text("Lâché")
    voit(i, lambda p: p.valeurs.get("tenu") is False)
    page.mouse.up()
    assert i.tourne(0.3) and voit(i, lambda p: True).valeurs["tenu"] is False
    champ.click()
    champ.fill("7")
    champ.evaluate("(e) => { e.dataset.avant = '1'; }")
    ok(i.regle("nombre", 40))
    voit(i, lambda p: p.valeurs.get("seuil") == 7)
    expect(champ).to_be_focused()
    assert champ.evaluate("(e) => [e.dataset.avant || '', e.value]") == ["", "7"]


def test_la_main_et_le_clavier_pendant_qu_un_reglage_arrive(programmes, fenetre):
    """Un réglage arrive pendant qu'on se sert de l'élément qu'il vise. Le bouton qu'on tenait est relâché : le programme le
    lit faux. Le champ où l'on saisissait valide sa saisie, comme chaque fois qu'il perd le clavier, et le retrouve dans
    son corps neuf."""
    i, page = fenetre(programmes["Face"], ZONE["w"], ZONE["h"])
    item(page, "ecrire").locator(".fe-switch").click()
    expect(item(page, "tenu").locator(".fe-key")).to_have_text("Tension")
    tient_et_saisit(i, page, item(page, "tenu").locator(".fe-key"), item(page, "seuil").locator("input.fe-box"))


def test_une_page_rechargee_retrouve_les_reglages(programmes, fenetre):
    """Les réglages que le diagramme a écrits arrivent à une page qui se présente plus tard — la fenêtre rechargée —, avec
    son premier état : elle se dessine d'après la fiche, puis les prend. Le diagramme fini, la fenêtre reste telle qu'il
    l'a réglée, et ses commandes ne se règlent plus, celles qui ont été refaites non plus."""
    i, page = fenetre(programmes["Face"], ZONE["w"], ZONE["h"])
    ok(i.regle("gauche", 560))
    item(page, "ecrire").locator(".fe-switch").click()
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")
    page.reload()
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")
    expect(item(page, "dehors")).to_have_count(1)
    assert montre(page, "v:jauge")["echelle"][-1] == "50" and montre(page, "d:d1")["texte"] == "Tension" and montre(page, "v:tenu")["texte"] == "Tension"
    item(page, "stop").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    assert montre(page, "v:jauge")["libelle"] == "Tension" and montre(page, "v:dehors")["place"][0] == 560
    assert page.evaluate("() => ['v:seuil', 'v:tenu', 'v:ecrire'].map((k) => document.querySelector(`.face-item[data-key=\"${k}\"]`).inert)") == [True, True, True]


# --- dans la fenêtre d'une vue web dessinée ---------------------------------------------------------------------------------

def element(page, nom):
    """La boîte d'un élément de la vue, dans la fenêtre du programme : elle porte son nom."""
    return page.locator(f"#{nom}.vue-item")


def test_la_fenetre_d_une_vue_dessinee_applique_les_reglages(programmes, fenetre):
    """Dans une vue web dessinée, « jauge » a deux éléments, un cadran et une barre. Un nœud qui vise la variable règle les
    deux : leur libellé, leur maximum, leurs décimales. Un nœud qui vise un élément par son nom ne règle que lui : la
    couleur de la barre, le texte et la couleur du titre. Seuls les éléments visés sont refaits, leur boîte reste, sous
    son nom, et un champ garde son rang de tabulation. Un réglage retiré rend le réglage d'office, non celui du modèle."""
    i, page = fenetre(programmes["Vue"], 640, 480)
    expect(element(page, "cadran").locator(".fe-dial-value")).to_have_text("10")
    assert montre(page, "cadran") == dict(CADRAN, place=[300, 40, 200, 172])
    barre = montre(page, "barre")
    orange = barre.pop("couleur")
    assert orange != "" and barre == {"libelle": "jauge", "echelle": [], "valeur": None, "unite": None, "rempli": "50%", "texte": None, "place": [300, 240, 200, 35]}
    titre = "(b) => [b.querySelector('.fd-text').textContent, b.querySelector('.fd-text').style.color]"
    assert element(page, "titre").evaluate(titre) == ["Banc", ""] and montre(page, "tenir")["texte"] == "Tenir"
    expect(element(page, "seuil").locator("input.fe-box")).to_have_js_property("tabIndex", 2)
    expect(page.locator(".vue-item")).to_have_count(7)                                      # « loin », hors de la fenêtre, n'y est pas
    page.evaluate(MARQUE)
    ok(i.regle("ecrire", True))
    expect(element(page, "cadran").locator(".fe-label")).to_have_text("Tension")
    expect(element(page, "cadran").locator(".fe-dial-value")).to_have_text("10.00")
    expect(element(page, "barre").locator(".fe-label")).to_have_text("Tension")
    expect(element(page, "tenir").locator(".fe-key")).to_have_text("Tension")
    expect(element(page, "seuil")).to_have_css("width", "180px")
    expect(element(page, "titre").locator(".fd-text")).to_have_text("Tension")
    assert montre(page, "cadran") == dict(CADRAN, libelle="Tension", echelle=["0", "10", "20", "30", "40", "50"], valeur="10.00", place=[300, 40, 200, 172])
    barre = montre(page, "barre")
    rouge = barre.pop("couleur")
    assert rouge not in ("", orange) and barre["libelle"] == "Tension" and barre["rempli"] == "20%" and barre["place"] == [300, 240, 200, 35]
    assert element(page, "titre").evaluate(titre) == ["Tension", rouge]
    assert refaits(page) == ["barre", "cadran", "seuil", "tenir", "titre"]
    assert page.evaluate("() => [...document.querySelectorAll('.vue-item')].map((b) => b.id)") == ["titre", "cadran", "barre", "seuil", "tenir", "tours", "arret"]
    # Le champ refait garde son rang de tabulation, et prend sa borne.
    champ = element(page, "seuil").locator("input.fe-box")
    expect(champ).to_have_js_property("tabIndex", 2)
    champ.fill("80")
    champ.press("Enter")
    voit(i, lambda p: p.valeurs.get("seuil") == 50)
    # La couleur de la barre seule : le cadran, qui montre la même variable, n'est pas refait.
    page.evaluate(MARQUE)
    ok(i.regle("couleur", "blue"))
    expect(element(page, "barre").locator(".fe")).not_to_have_attribute("data-avant", "1")
    expect(element(page, "titre").locator(".fd-text")).not_to_have_attribute("data-avant", "1")
    assert montre(page, "barre")["couleur"] not in ("", rouge, orange) and montre(page, "cadran")["couleur"] == "" and refaits(page) == ["barre", "titre"]
    # Les réglages retirés : ceux d'office, et non ceux du modèle (une barre de 0 à 20, orange).
    for ident, valeur in (("texte", ""), ("nombre", "NaN"), ("entier", -1), ("couleur", "violet"), ("large", -1)):
        ok(i.regle(ident, valeur))
    expect(element(page, "cadran").locator(".fe-label")).to_have_text("jauge")
    expect(element(page, "cadran").locator(".fe-dial-value")).to_have_text("10")
    expect(element(page, "cadran").locator(".fe-dial-text").last).to_have_text("100")
    expect(element(page, "barre").locator(".fe-label")).to_have_text("jauge")
    expect(element(page, "barre").locator(".fe-fill")).to_have_attribute("style", re.compile(r"width: 10%"))
    expect(element(page, "tenir").locator(".fe-key")).to_have_text("tenu")
    expect(element(page, "titre").locator(".fd-text")).to_have_text("")
    expect(element(page, "seuil")).to_have_css("width", "150px")
    assert montre(page, "barre")["couleur"] == "" and element(page, "titre").evaluate(titre) == ["", ""]


def test_un_element_d_une_vue_entre_dans_la_fenetre_et_en_sort(programmes, fenetre):
    """« loin » est posé hors de la fenêtre de la vue : la page ne le montre pas, et n'écoute pas sa variable. Le diagramme
    lui écrit une place dans la fenêtre : il y entre, à son rang, avec sa valeur, et la suit ; une place au-dehors : il en
    sort. Une page rechargée retrouve les réglages ; le diagramme fini, la fenêtre reste telle qu'il l'a réglée, et ses
    commandes ne se règlent plus."""
    i, page = fenetre(programmes["Vue"], 640, 480)
    expect(element(page, "tours").locator("output")).not_to_have_text("0")
    expect(element(page, "loin")).to_have_count(0)
    noms = "() => [...document.querySelectorAll('.vue-item')].map((b) => b.id)"
    avant = page.evaluate(noms)
    ok(i.regle("gauche", 400))
    ok(i.regle("ecrire", True))
    expect(element(page, "loin")).to_have_count(1)
    expect(element(page, "loin").locator("output")).not_to_have_text("0")
    lu = element(page, "loin").locator("output").inner_text()
    expect(element(page, "loin").locator("output")).not_to_have_text(lu)
    assert page.evaluate(noms) == avant + ["loin"] and montre(page, "loin")["place"] == [400, 300, 120, 48]
    ok(i.regle("gauche", 420))
    expect(element(page, "loin")).to_have_css("left", "420px")
    ok(i.regle("gauche", 2000))
    expect(element(page, "loin")).to_have_count(0)
    assert page.evaluate(noms) == avant
    ok(i.regle("gauche", 440))
    expect(element(page, "loin")).to_have_css("left", "440px")
    expect(element(page, "loin").locator("output")).not_to_have_text("0")
    # La page rechargée.
    page.reload()
    expect(element(page, "cadran").locator(".fe-label")).to_have_text("Tension")
    expect(element(page, "loin")).to_have_css("left", "440px")
    expect(element(page, "loin").locator("output")).not_to_have_text("0")
    assert montre(page, "cadran")["echelle"][-1] == "50" and montre(page, "barre")["rempli"] == "20%" and montre(page, "tenir")["texte"] == "Tension"
    # La fin du diagramme.
    element(page, "arret").locator(".fe-key").click()
    expect(page.locator("#filaire-etat")).to_have_text("Programme terminé")
    assert montre(page, "cadran")["libelle"] == "Tension" and montre(page, "loin")["place"][0] == 440
    assert page.evaluate("() => ['seuil', 'tenir', 'arret'].map((k) => document.getElementById(k).inert)") == [True, True, True]


def test_la_main_et_le_clavier_dans_une_vue(programmes, fenetre):
    """Dans une vue dessinée aussi, un réglage qui arrive relâche le bouton qu'on tenait, valide la saisie en cours, et rend
    le clavier au champ refait."""
    i, page = fenetre(programmes["Vue"], 640, 480)
    ok(i.regle("ecrire", True))
    expect(element(page, "tenir").locator(".fe-key")).to_have_text("Tension")
    tient_et_saisit(i, page, element(page, "tenir").locator(".fe-key"), element(page, "seuil").locator("input.fe-box"))


def test_les_ecrans_d_une_vue(programmes, fenetre):
    """Une vue de deux écrans. La barre d'écrans que le diagramme refait — debout, puis couchée — marque toujours l'écran
    montré, et le bouton d'écran refait y mène encore. Un élément d'un écran qu'on ne voit pas reste caché quand le
    diagramme le rhabille ; déplacé hors de la fenêtre, il en sort, et y rentre caché ou montré selon l'écran qu'on voit à
    ce moment-là."""
    i, page = fenetre(programmes["Ecrans"], 640, 480)
    onglets = "() => [...document.querySelectorAll('#barre .fd-nav-tab')].map((b) => [b.textContent, b.classList.contains('on'), b.getAttribute('aria-current')])"
    expect(page.locator("html")).to_have_attribute("data-ecran-montre", "un")
    expect(element(page, "tours")).to_be_visible()
    expect(element(page, "loin")).to_be_hidden()
    assert page.evaluate(onglets) == [["Un", True, "page"], ["Deux", False, None]] and element(page, "loin").count() == 1
    # Le diagramme écrit : la barre debout, le texte du bouton ; « loin », envoyé hors de la fenêtre, sort de la page.
    ok(i.regle("ecrire", True))
    expect(element(page, "barre").locator(".fd-nav")).to_have_class(re.compile(r"\bvertical\b"))
    expect(element(page, "suite").locator(".fd-goto")).to_have_text("Tension")
    expect(element(page, "loin")).to_have_count(0)
    assert page.evaluate(onglets) == [["Un", True, "page"], ["Deux", False, None]]
    # Le bouton refait mène à l'écran suivant ; « loin » y revient, et s'y voit.
    element(page, "suite").locator(".fd-goto").click()
    expect(page.locator("html")).to_have_attribute("data-ecran-montre", "deux")
    expect(element(page, "tours")).to_be_hidden()
    assert page.evaluate(onglets) == [["Un", False, None], ["Deux", True, "page"]]
    ok(i.regle("gauche", 40))
    expect(element(page, "loin")).to_be_visible()
    expect(element(page, "loin")).to_have_css("left", "40px")
    expect(element(page, "loin").locator(".fe-label")).to_have_text("Tension")
    expect(element(page, "loin").locator("output")).not_to_have_text("0")
    # Un onglet de la barre refaite ramène au premier écran : « loin », caché, est rhabillé sans se montrer.
    page.locator("#barre .fd-nav-tab").first.click()
    expect(element(page, "loin")).to_be_hidden()
    expect(element(page, "tours")).to_be_visible()
    ok(i.regle("texte", "Débit"))
    expect(element(page, "suite").locator(".fd-goto")).to_have_text("Débit")
    expect(element(page, "loin").locator(".fe-label")).to_have_text("Débit")
    expect(element(page, "loin")).to_be_hidden()
    # La barre couchée de nouveau (un sens qui n'en est pas un rend le sens d'office) : elle marque encore le premier écran.
    ok(i.regle("choix", "de travers"))
    expect(element(page, "barre").locator(".fd-nav")).not_to_have_class(re.compile(r"\bvertical\b"))
    assert page.evaluate(onglets) == [["Un", True, "page"], ["Deux", False, None]]
    # Sorti pendant qu'il était caché, « loin » rentre montré si l'on est passé sur son écran.
    ok(i.regle("gauche", 900))
    expect(element(page, "loin")).to_have_count(0)
    element(page, "suite").locator(".fd-goto").click()
    expect(page.locator("html")).to_have_attribute("data-ecran-montre", "deux")
    ok(i.regle("gauche", 60))
    expect(element(page, "loin")).to_be_visible()
    expect(element(page, "loin")).to_have_css("left", "60px")
    # Sorti pendant qu'on le voyait, il rentre caché si l'on est revenu sur l'autre écran.
    ok(i.regle("gauche", 900))
    expect(element(page, "loin")).to_have_count(0)
    page.locator("#barre .fd-nav-tab").first.click()
    expect(page.locator("html")).to_have_attribute("data-ecran-montre", "un")
    ok(i.regle("gauche", 80))
    expect(element(page, "loin")).to_have_count(1)
    expect(element(page, "loin")).to_be_hidden()
    expect(element(page, "loin")).to_have_css("left", "80px")


# --- des éléments qui en contiennent d'autres, l'état et l'apparence, dans les deux fenêtres --------------------------------

@pytest.fixture(params=["Conteneurs", "VueConteneurs"], ids=["face-avant", "vue"])
def panneaux(request, programmes, fenetre):
    """Le banc des conteneurs, dans la fenêtre d'une face-avant et dans celle d'une vue dessinée : rend (programme, page,
    boîte), boîte(nom) étant celle de l'élément de ce nom — celui de la vue."""
    i, page = fenetre(programmes[request.param], 640, 480)
    variables = {e["id"]: e["var"] for e in DEDANS} | {"arret": "stop", "tours": "tours"}

    def cle(nom):
        return nom if request.param == "VueConteneurs" else "v:" + variables[nom] if nom in variables else "d:" + nom

    def boite(nom):
        return page.locator(f'.face-item[data-key="{cle(nom)}"]')

    boite.cle = cle
    expect(boite("tours").locator("output")).not_to_have_text("0")
    return i, page, boite


SANS_CLAVIER = "() => document.activeElement === document.body || document.activeElement === null"


def test_un_conteneur_regle_garde_ce_qu_il_contient(panneaux):
    """Le diagramme change le titre, le fond et la largeur d'un panneau pendant qu'on saisit dans un champ posé dedans : le
    panneau s'habille autour de ce qu'il contient, et le champ n'en sait rien — la même balise, la saisie en cours, le
    clavier —, le programme n'a encore rien reçu. Seul le bouton, visé lui aussi, est refait. Un réglage retiré rend celui
    d'office : un panneau sans titre n'a plus de barre."""
    i, page, boite = panneaux
    champ = boite("seuil").locator("input.fe-box")
    champ.click()
    champ.fill("7")
    champ.evaluate("(e) => { e.dataset.avant = '1'; }")
    page.evaluate(MARQUE)
    corps = boite("reglages").locator(".fd-panel")
    blanc = corps.evaluate("(n) => getComputedStyle(n).backgroundColor")
    ok(i.regle("ecrire", True))
    expect(boite("reglages").locator(".fd-panel-title")).to_have_text("Tension")
    expect(boite("tenir").locator(".fe-key")).to_have_text("Tension")
    expect(boite("reglages")).to_have_css("width", "180px")
    rouge = corps.evaluate("(n) => getComputedStyle(n).backgroundColor")
    assert rouge != blanc
    assert champ.evaluate("(e) => [e.dataset.avant, e.value, document.activeElement === e]") == ["1", "7", True]
    assert refaits(page) == [boite.cle("tenir")] and voit(i, lambda p: True).valeurs["seuil"] == 5
    champ.press("Enter")
    voit(i, lambda p: p.valeurs.get("seuil") == 7)
    ok(i.regle("couleur", "blue"))
    ok(i.regle("texte", ""))
    expect(boite("reglages").locator(".fd-panel-title")).to_have_count(0)
    assert corps.evaluate("(n) => getComputedStyle(n).backgroundColor") not in (blanc, rouge)


def test_griser_un_panneau_pendant_qu_on_s_en_sert(panneaux):
    """Le diagramme grise un panneau pendant qu'on saisit dans un champ posé dedans : le geste finit comme si le champ
    perdait le clavier — la saisie est prise —, et rien n'y a plus le clavier ni la souris. Rendu, le panneau se règle de
    nouveau, sans que le clavier y revienne de lui-même : la touche Tab repart du premier élément de la fenêtre. Le bouton
    qu'on tient quand le panneau est grisé est relâché."""
    i, page, boite = panneaux
    ok(i.regle("ecrire", True))
    expect(boite("tenir").locator(".fe-key")).to_have_text("Tension")
    champ = boite("seuil").locator("input.fe-box")
    champ.click()
    champ.fill("8")
    corps = boite("reglages").locator(".fd-panel")
    ok(i.regle("drapeau", True))
    voit(i, lambda p: p.valeurs.get("seuil") == 8)
    expect(corps).to_have_js_property("inert", True)
    page.wait_for_function(SANS_CLAVIER)
    ok(i.regle("drapeau", False))
    expect(corps).to_have_js_property("inert", False)
    assert page.evaluate(SANS_CLAVIER) is True
    premier = page.evaluate("""() => [...document.querySelectorAll('input, select, textarea, button, a[href], [tabindex]')]
        .find((n) => n.tabIndex >= 0 && !n.disabled && n.getClientRects().length).closest('.face-item').dataset.key""")
    page.keyboard.press("Tab")
    assert page.evaluate("() => document.activeElement.closest('.face-item')?.dataset.key") == premier
    # Le bouton tenu.
    b = boite("tenir").locator(".fe-key").bounding_box()
    page.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    page.mouse.down()
    voit(i, lambda p: p.valeurs.get("tenu") is True)
    ok(i.regle("drapeau", True))
    voit(i, lambda p: p.valeurs.get("tenu") is False)
    page.mouse.up()
    ok(i.regle("drapeau", False))
    expect(corps).to_have_js_property("inert", False)
    champ.click()
    champ.fill("9")
    champ.press("Enter")
    voit(i, lambda p: p.valeurs.get("seuil") == 9)


def test_un_conteneur_entre_dans_la_fenetre_avec_ce_qu_il_contient(panneaux):
    """Des onglets posés hors de la fenêtre n'y sont pas, ni rien de ce qu'ils contiennent. Le diagramme leur écrit une place
    dans la fenêtre : ils y entrent, à leur rang, avec les valeurs du moment, et vivent — on change d'onglet, le compteur
    compte. Leur barre change de côté sans que l'onglet montré change. Hors de la fenêtre, ils emportent ce qu'ils
    contiennent ; de retour, ils montrent encore le même onglet."""
    i, page, boite = panneaux
    avant = page.evaluate(CLES)
    absents = [boite.cle(n) for n in ("feuillets", "cadran", "loin")]
    assert not set(absents) & set(avant) and boite.cle("seuil") in avant
    ok(i.regle("gauche", 320))
    ok(i.regle("ecrire", True))
    expect(boite("feuillets")).to_have_css("left", "320px")
    expect(boite("cadran").locator(".fe-dial-value")).to_have_text("10")
    expect(boite("loin")).to_be_hidden()
    apres = page.evaluate(CLES)
    assert sorted(apres) == sorted(avant + absents) and [k for k in apres if k not in absents] == avant, apres
    onglets = boite("feuillets").locator(".fd-tab")
    onglets.nth(1).click()
    expect(boite("loin").locator("output")).not_to_have_text("0")
    lu = boite("loin").locator("output").inner_text()
    expect(boite("loin").locator("output")).not_to_have_text(lu)
    expect(boite("cadran")).to_be_hidden()
    # Le côté de la barre : « v » n'en est pas un, ce qui rend celui d'office ; « left » en est un.
    assert "at-top" in boite("feuillets").locator(".fd-tabs").get_attribute("class")
    ok(i.regle("choix", "left"))
    expect(boite("feuillets").locator(".fd-tabs")).to_have_class(re.compile(r"\bat-left\b"))
    expect(boite("loin")).to_be_visible()
    # Il sort avec ce qu'il contient, et revient avec, sur le même onglet.
    ok(i.regle("gauche", 2000))
    expect(boite("feuillets")).to_have_count(0)
    assert page.evaluate(CLES) == avant
    ok(i.regle("gauche", 330))
    expect(boite("feuillets")).to_have_css("left", "330px")
    expect(boite("loin")).to_be_visible()
    assert page.evaluate(CLES) == apres
    lu = boite("loin").locator("output").inner_text()
    expect(boite("loin").locator("output")).not_to_have_text(lu)
    onglets.nth(0).click()
    expect(boite("cadran").locator(".fe-dial-value")).to_have_text("10")


def test_une_barre_de_menus_reglee_vit_encore(panneaux):
    """Le diagramme change la taille des lettres d'une barre de menus : ses menus se déroulent toujours, et l'article choisi
    dit son nom à la variable. Il la grise pendant qu'un menu est déroulé : le menu se referme sans rien choisir. Rendue,
    elle se sert comme avant."""
    i, page, boite = panneaux
    barre = boite("menus")
    ok(i.regle("entier", 22))
    ok(i.regle("ecrire", True))
    expect(barre.locator(".fd-menu-title")).to_have_css("font-size", "22px")
    barre.locator(".fd-menu-title").click()
    barre.locator(".fd-menu-item", has_text="Bleu").click()
    voit(i, lambda p: p.valeurs.get("couleur") == "blue")
    barre.locator(".fd-menu-title").click()
    expect(barre.locator(".fd-menu-list")).to_be_visible()
    ok(i.regle("drapeau", True))
    expect(barre.locator(".fd-menu-list")).to_be_hidden()
    expect(barre.locator(".fd-menu")).to_have_js_property("inert", True)
    page.wait_for_function(SANS_CLAVIER)
    ok(i.regle("drapeau", False))
    expect(barre.locator(".fd-menu")).to_have_js_property("inert", False)
    assert voit(i, lambda p: True).valeurs["couleur"] == "blue"
    barre.locator(".fd-menu-title").click()
    barre.locator(".fd-menu-item", has_text="Vert").click()
    voit(i, lambda p: p.valeurs.get("couleur") == "green")


# --- dans l'éditeur : un VI exécuté depuis sa face-avant --------------------------------------------------------------------

def test_dans_l_editeur_un_vi_execute_depuis_sa_face_avant(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant, dans l'éditeur : ses éléments prennent les réglages que le diagramme écrit, et
    un élément qu'il déplace se déplace sur la feuille. Le VI fini, ce qu'il a réglé reste montré. Disposer la face-avant
    montre de nouveau la fiche — c'est elle qu'on y règle —, et l'exécution suivante en repart."""
    srv, page = app
    ouvre(srv, page, "Reglages", {"Main": pilote(ECRIT_FACE, FACE)})
    face(page)
    expect(page.locator(".face-item")).to_have_count(NOMBRE_FACE + 1)                       # l'éditeur montre toute la feuille
    assert montre(page, "v:jauge")["libelle"] == "jauge" and montre(page, "v:dehors")["place"][:2] == [900, 100]
    execute(page, "En cours…")
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    assert montre(page, "v:jauge")["echelle"][-1] == "200"
    page.evaluate(MARQUE)
    item(page, "ecrire").locator(".fe-switch").click()
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")
    expect(item(page, "jauge").locator(".fe-dial-value")).to_have_text("10.00")
    expect(item(page, "seuil")).to_have_css("width", "180px")
    assert montre(page, "v:jauge")["echelle"] == ["0", "10", "20", "30", "40", "50"] and montre(page, "d:d1")["texte"] == "Tension"
    assert refaits(page) == ["d:d1", "v:dehors", "v:jauge", "v:seuil", "v:tenu"]
    # Un élément déplacé.
    champ = item(page, "gauche").locator("input.fe-box")
    champ.fill("620")
    champ.press("Enter")
    expect(item(page, "dehors")).to_have_css("left", "620px")
    # Déplacé au loin, la feuille grandit pour le couvrir ; puis il revient.
    champ.fill("2400")
    champ.press("Enter")
    expect(item(page, "dehors")).to_have_css("left", "2400px")
    assert page.locator(".face-sheet").evaluate("(e) => e.offsetWidth") >= 2400 + 150 + 80
    champ.fill("620")
    champ.press("Enter")
    expect(item(page, "dehors")).to_have_css("left", "620px")
    # Le VI fini : ce qu'il a réglé reste.
    item(page, "stop").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    assert montre(page, "v:jauge")["libelle"] == "Tension" and montre(page, "v:dehors")["place"][:2] == [620, 100]
    # Disposer la face-avant : la fiche.
    modifier(page)
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("jauge")
    assert montre(page, "v:jauge")["echelle"][-1] == "200" and montre(page, "v:dehors")["place"][:2] == [900, 100] and montre(page, "d:d1")["texte"] == "Mesure"
    utiliser(page)
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("jauge")
    assert montre(page, "v:seuil")["place"][2] == 140


def test_dans_l_editeur_la_feuille_qu_on_dispose(app):  # noqa: F811
    """On exécute le VI pendant qu'on dispose sa face-avant : la feuille garde les réglages de la fiche, ceux qu'on y
    règle, pendant que le diagramme écrit les siens. « Utiliser » les montre. L'exécution suivante repart de la fiche."""
    srv, page = app
    ouvre(srv, page, "Disposes", {"Main": pilote(ECRIT_FACE, FACE)})
    face(page)
    item(page, "ecrire").locator(".fe-switch").click()                                     # il écrira dès son premier tour
    modifier(page)
    execute(page, "En cours…")
    expect(item(page, "dehors").locator("output")).not_to_have_text(re.compile("^[01]?$"))   # deux tours au moins : les réglages sont écrits, et reçus
    assert montre(page, "v:jauge")["libelle"] == "jauge" and montre(page, "v:jauge")["echelle"][-1] == "200" and montre(page, "d:d1")["texte"] == "Mesure"
    utiliser(page)
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("Tension")
    assert montre(page, "v:jauge")["echelle"][-1] == "50" and montre(page, "d:d1")["texte"] == "Tension"
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté")
    assert montre(page, "v:jauge")["libelle"] == "Tension"
    # L'exécution suivante, sans rien écrire : la fiche.
    item(page, "ecrire").locator(".fe-switch").click()
    execute(page, "En cours…")
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    expect(item(page, "jauge").locator(".fe-label")).to_have_text("jauge")
    assert montre(page, "v:jauge")["echelle"][-1] == "200" and montre(page, "d:d1")["texte"] == "Mesure"
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté")


# --- dans l'éditeur : le nœud sur le diagramme ------------------------------------------------------------------------------

# Le VI des essais du nœud : « consigne », un champ ; « jauge », un cadran de 0 à 200 volts ; « marche », un interrupteur ;
# « stop » ; sur sa face-avant, un texte et un cadre. Chaque variable a son accès : celle dont rien ne se sert quitte le VI.
LABO = [var("v1", "consigne", "f64", "in", 1.5), var("v2", "jauge", "f64", "out", 0), var("v3", "marche", "bool", "in", False), var("v4", "stop", "bool", "in", False)]
LABO_FACE = [{"var": "v1", "x": 40, "y": 30}, {"var": "v2", "style": "gauge", "x": 300, "y": 30, "min": 0, "max": 200, "unit": "V"},
             {"var": "v3", "style": "switch", "x": 40, "y": 100}, {"var": "v4", "x": 40, "y": 170}, {"id": "d1", "kind": "text", "x": 300, "y": 230, "text": "Mesure"},
             {"id": "d2", "kind": "frame", "x": 280, "y": 10, "w": 260, "h": 260}]
ACCES = [rd("r1", "v1", 40, 40), wr("w2", "v2", 640, 40), rd("r3", "v3", 40, 100), rd("r4", "v4", 40, 160)]


def labo(srv, page, noeuds=(), fils=(), vis=None, modele=None, variables=None, face_=None, nom="Labo", ihm=True):
    """« Labo » dans l'éditeur, son VI « Main » ouvert : les accès du VI d'essai, puis noeuds. vis : d'autres VI ; modele :
    une vue web dessinée pour IHM, à la place de la face-avant ; variables : les variables globales du projet ; nom : un
    autre nom de projet ; ihm faux : un projet sans IHM."""
    d = projet(srv.workspace, dict({"Main": (ACCES + list(noeuds), list(fils), list(LABO), LABO_FACE if face_ is None else face_)}, **(vis or {})), nom=nom)
    if modele is not None:
        vue(d, modele, {})
    elif ihm:
        avec_ihm(d, {"on": True, "title": "Labo", "zone": ZONE, "stop": "v4"})
    if variables is not None:
        globales(d, variables)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != nom:
        activate(page, nom)
    open_vi(page, "Main", project=nom)
    count_requests(page)   # après le rechargement de la page
    return d


# Ce qu'un cadran offre à lire : les réglages de sa forme, dans l'ordre de la table, puis ceux de tout élément.
PARTOUT = ["Gauche", "Haut", "Largeur", "Hauteur", "Rang de tabulation", "Grisé", "Invisible", "Dans", "Onglet"]     # de tout élément
LUS_SEULEMENT = ("Rang de tabulation", "Dans", "Onglet")
RECU = "Élément reçu sur un fil"        # ce qu'un nœud peut viser partout : tests/test_ui_element_recu.py
CADRAN_OFFRE = ["Libellé", "Libellé caché", "Couleur du libellé", "Couleur", "Minimum", "Maximum", "Unité", "Décimales", "Base", "Valeur en chiffres", "Graduations", "Divisions",
                "Repère", "Design", "Gras", "Italique", "Police", "Couleur des lettres"] + PARTOUT
BOITE = ["Couleur du fond", "Couleur de la bordure", "Épaisseur de la bordure", "Arrondi"]
TEXTE_OFFRE = ["Texte", "Couleur", "Angle", "Taille des lettres", "Gras", "Italique", "Police"] + BOITE + ["Alignement"] + PARTOUT


def titre(page, nid="P"):
    return page.locator(f'.node[data-id="{nid}"] .nt-title')


def signe(page, nid="P"):
    """Ce que l'onglet d'un nœud dit de sa cible : son pictogramme, et ce qui le colore — la classe du type de sa variable, ou
    « decor », le gris de ce qui n'en a pas."""
    return tuple(page.evaluate("""(id) => {
        const n = document.querySelector('.node[data-id="' + id + '"]');
        return [n.querySelector('.aim-sign').dataset.sign, [...n.classList].find((c) => c === 'decor' || c.startsWith('t-')) || ''];
    }""", nid))


def broches(page, nid="P"):
    """Les broches d'un nœud, de haut en bas : « ▸max:f64 » pour une entrée, « label:string▸ » pour une sortie."""
    return page.evaluate("""(id) => [...document.querySelectorAll('.pin[data-node="' + id + '"]')]
        .map((q) => ({ y: q.getBoundingClientRect().top, sortie: q.classList.contains('out'), nom: q.dataset.pin, type: [...q.classList].find((c) => c.startsWith('t-')).slice(2) }))
        .sort((a, b) => a.y - b.y).map((q) => (q.sortie ? q.nom + ':' + q.type + '▸' : '▸' + q.nom + ':' + q.type))""", nid)


def choix(page, cle):
    """Ce qu'offre une liste de la fiche."""
    return inspector(page, cle).locator("option").all_inner_texts()


def offre(page, cle, attendu):
    """Attend qu'une liste de la fiche offre ceci : la fiche se redessine un instant après le diagramme."""
    expect(inspector(page, cle).locator("option")).to_have_text(attendu)


def champ(page, cle):
    """Le libellé d'un champ de la fiche, et ce que dit son aide (l'infobulle du libellé)."""
    nom = inspector(page, cle).locator("xpath=ancestor::*[contains(@class, 'insp-field')]").locator(".insp-label")
    return nom.inner_text(), nom.get_attribute("title")


def rangees(page, nid="P"):
    """Les noms écrits sur les rangées d'un nœud, de haut en bas."""
    return page.evaluate("""(id) => [...document.querySelectorAll('.node[data-id="' + id + '"] .nt-pin')]
        .map((q) => ({ y: q.getBoundingClientRect().top, nom: q.textContent })).sort((a, b) => a.y - b.y).map((q) => q.nom)""", nid)


def enregistre(srv, page, vi="Main", nom="Labo"):
    """Enregistre, et rend le VI tel que son fichier le garde : son format, et ses nœuds « Propriétés » par identifiant."""
    save(page)
    with open(os.path.join(srv.workspace, nom, vi + ".vi.json"), encoding="utf-8") as f:
        data = json.load(f)
    return data, {n["id"]: n["props"] for n in data["diagram"]["nodes"] if n["type"] == "ihmprop"}


def test_poser_le_noeud_depuis_la_palette(app):  # noqa: F811
    """« Propriétés d'un élément », de la famille « IHM », se pose depuis la palette : il vise la première variable que
    l'IHM montre, et lit son premier réglage. Sa fiche dit ce qu'il vise et ce qu'il lit ; son aide est « Propriétés d'un
    élément de l'IHM ». Le fichier garde sa cible et ses lignes, et passe au format 47."""
    srv, page = app
    labo(srv, page)
    page.locator("#palette-search").fill("propriétés d'un élément")
    expect(page.locator(".pal-item .pal-name").first).to_have_text("Propriétés d'un élément")
    page.locator("#palette-search").fill("")
    place(page, "Propriétés d'un élément", 300, 300)
    expect(page.locator(".node.k-ihmprop.selected")).to_have_count(1)
    nid = page.locator(".node.k-ihmprop.selected").get_attribute("data-id")
    expect(titre(page, nid)).to_have_text("consigne")
    assert broches(page, nid) == ["label:string▸"] and rangees(page, nid) == ["Libellé"]
    noeud = page.locator(f'.node[data-id="{nid}"]')
    assert signe(page, nid) == ("var", "t-f64") and noeud.locator("title").first.text_content() == "Propriétés de « consigne »"
    expect(page.locator("#inspector .insp-title")).to_have_text("Propriétés")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « consigne »")
    assert inspector(page, "ihmprop-sort").input_value() == "var" and choix(page, "ihmprop-sort") == ["Variable", "Décor", RECU]
    assert inspector(page, "ihmprop-target").input_value() == "v1" and choix(page, "ihmprop-target") == ["consigne", "jauge", "marche", "stop"]
    assert inspector(page, "ihmprop-0").input_value() == "label" and inspector(page, "ihmprop-mode-0").input_value() == "read"
    aide(page, "proprietesihm", "lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément de l'IHM")
    expect_no_error(page)
    data, noeuds = enregistre(srv, page)
    assert data["format"] == 47 and noeuds == {nid: {"var": "v1", "items": ["label"]}}, (data["format"], noeuds)


def test_la_fiche_du_noeud(app):  # noqa: F811
    """La fiche règle ce que le nœud vise, puis ses lignes : le réglage et son sens. Les réglages offerts sont ceux de la
    forme de la cible, puis ceux de tout élément ; une écriture a sa broche à gauche, au type du réglage ; ce qui se lit
    sans s'écrire n'offre que la lecture. Une autre cible garde les lignes dont elle a le réglage, avec leurs fils ; les
    autres tombent, et on le dit. Un décor y est dit par son ID, puis par ce qu'il affiche. La fiche d'un fil nomme le nœud
    par une phrase entière : l'ID seul n'y dirait pas ce qu'il est."""
    srv, page = app
    textes = [{"id": "d3", "kind": "text", "x": 300, "y": 300, "text": "Mesure faite toutes les dix secondes"}, {"id": "d4", "kind": "text", "x": 300, "y": 330, "text": ""}]
    labo(srv, page, [prop("P", 300, 300, ["max"], {"var": "v2"})], face_=LABO_FACE + textes)
    expect(titre(page)).to_have_text("jauge")
    assert broches(page) == ["max:f64▸"]
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « jauge »")
    assert choix(page, "ihmprop-0") == CADRAN_OFFRE and rangees(page) == ["Maximum"]
    assert champ(page, "ihmprop-sort") == ("Vise", "Une variable : tous les éléments qui la montrent. Un élément de l'IHM du projet, un décor de la face-avant : celui-là seul. "
                                                   "Un élément reçu sur un fil : celui dont l'ID arrive à l'entrée « ID » du nœud, le même sous-VI servant alors à plusieurs.")
    assert champ(page, "ihmprop-target") == ("ID", "Tous les éléments qui montrent cette variable : sur la face-avant de ce VI, et sur l'IHM du projet s'il est le VI principal.")
    # L'aide d'une ligne : ce que dit la table du réglage, puis ce qu'il vaut absent.
    assert champ(page, "ihmprop-0") == ("Ligne 1", "Le haut de l'échelle, ou la plus grande valeur qu'une commande accepte ; absent : 100 pour une échelle, sans borne pour un champ. "
                                                   "Absent, il se lit « pas un nombre » (NaN) ; l'écrire ainsi le retire.")
    # En écriture : la broche passe à gauche.
    inspector(page, "ihmprop-mode-0").select_option("write")
    expect(pin(page, "P", "=max")).to_have_count(1)
    assert broches(page) == ["▸=max:f64"]
    tire(page, ("r1", "out"), ("P", "=max"))
    expect(page.locator(".wire")).to_have_count(1)
    page.mouse.click(*wire_at(page, page.locator(".wire").get_attribute("data-id")))
    expect(inspector(page, "wire-from")).to_have_text("lecture de « consigne »")
    expect(inspector(page, "wire-to")).to_have_text("Propriétés de « jauge », entrée « Maximum »")
    titre(page).click()
    # Une ligne de plus : le premier réglage pas encore lu.
    inspector(page, "inputs-more").click()
    expect(pin(page, "P", "label")).to_have_count(1)
    assert broches(page) == ["▸=max:f64", "label:string▸"]
    offre(page, "ihmprop-1", CADRAN_OFFRE)                                          # « Maximum » compris : il peut aussi se lire
    offre(page, "ihmprop-0", [c for c in CADRAN_OFFRE if c not in LUS_SEULEMENT])   # en écriture : tout, sauf ce qui ne s'écrit pas
    # Une troisième ligne lit « Libellé caché » : la deuxième ne l'offre plus, un réglage ne se lit pas deux fois.
    inspector(page, "inputs-more").click()
    expect(pin(page, "P", "hideLabel")).to_have_count(1)
    offre(page, "ihmprop-1", [c for c in CADRAN_OFFRE if c != "Libellé caché"])
    for ligne in range(3):
        offre(page, f"ihmprop-mode-{ligne}", ["Lecture", "Écriture"])
    inspector(page, "ihmprop-2").select_option("max")                               # « Maximum », déjà écrit par la première : l'écrire deux fois ne s'offre pas
    expect(pin(page, "P", "max")).to_have_count(1)
    offre(page, "ihmprop-mode-2", ["Lecture"])
    offre(page, "ihmprop-mode-0", ["Écriture"])
    inspector(page, "inputs-less").click()
    expect(page.locator('.pin[data-node="P"]')).to_have_count(2)
    inspector(page, "ihmprop-1").select_option("tab")
    expect(pin(page, "P", "tab")).to_have_count(1)
    offre(page, "ihmprop-mode-1", ["Lecture"])
    assert broches(page) == ["▸=max:f64", "tab:i32▸"] and rangees(page) == ["Maximum", "Rang de tabulation"]
    assert champ(page, "ihmprop-1") == ("Ligne 2", "L'ordre où la touche Tab passe par les éléments ; absent : l'ordre du dessin. Absent, il se lit −1 ; l'écrire ainsi le retire. "
                                                   "Il se lit, sans s'écrire : il est fixé quand la fenêtre se dessine.")
    # Une autre variable : un champ a aussi un maximum, et tout élément un rang de tabulation.
    inspector(page, "ihmprop-target").select_option("v1")
    expect(titre(page)).to_have_text("consigne")
    assert broches(page) == ["▸=max:f64", "tab:i32▸"]
    expect(page.locator(".wire")).to_have_count(1)
    # Un décor : il n'a pas de maximum.
    inspector(page, "ihmprop-sort").select_option("decor")
    expect(titre(page)).to_have_text("Texte1")
    expect(page.locator(".toast.info")).to_have_text("Un fil n'a pas pu suivre : il a été retiré.")
    assert broches(page) == ["tab:i32▸"]
    expect(page.locator(".wire")).to_have_count(0)
    assert signe(page) == ("text", "decor")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Décor « Texte1 »")
    assert choix(page, "ihmprop-target") == ["Texte1 : Mesure", "Cadre1 : un cadre", "Texte2 : Mesure faite toutes les dix sec…", "Texte3 : un texte"]
    assert choix(page, "ihmprop-0") == TEXTE_OFFRE
    assert champ(page, "ihmprop-target") == ("ID", "Le texte, le cadre, le panneau ou les onglets de la face-avant de ce VI qui ont cet ID : celui de leur fiche.")
    data, noeuds = enregistre(srv, page)
    assert data["format"] == 47 and noeuds == {"P": {"decor": "d1", "items": ["tab"]}}, noeuds


def sous_menu(page, *chemin):
    """Suit un chemin dans le menu ouvert, de sous-menu en sous-menu, et clique sa dernière ligne."""
    for k, nom in enumerate(chemin):
        ligne = page.locator(".menu").nth(k).locator(":scope > .menu-item", has_text=nom).first
        ligne.click()


def lignes_du_menu(page, rang=0):
    return [t.split("\n")[0] for t in page.locator(".menu").nth(rang).locator(":scope > .menu-item").all_inner_texts()]


def test_les_menus_du_noeud(app):  # noqa: F811
    """Le clic droit sur une ligne, ou sur sa broche, change son réglage et son sens ; sur le titre, toutes les lignes à la
    fois, leur nombre, et ce que le nœud vise : une variable du VI, un décor de sa face-avant. La cible du moment est
    cochée. Une constante créée sur un choix ou une couleur propose les valeurs que le réglage admet."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["label", "max"], {"var": "v2"})])
    expect(titre(page)).to_have_text("jauge")
    # Sur la broche d'une ligne.
    page.mouse.click(*center(pin(page, "P", "max")), button="right")
    assert lignes_du_menu(page)[:3] == ["Choisir le réglage", "Changer en écriture", "Retirer cette ligne"]
    sous_menu(page, "Choisir le réglage", "Unité")
    expect(pin(page, "P", "unit")).to_have_count(1)
    assert broches(page) == ["label:string▸", "unit:string▸"]
    page.mouse.click(*center(pin(page, "P", "unit")), button="right")
    choose(page, "Changer en écriture")
    expect(pin(page, "P", "=unit")).to_have_count(1)
    assert broches(page) == ["label:string▸", "▸=unit:string"]
    # Sur le titre : toutes les lignes, leur nombre.
    titre(page).click(button="right")
    assert lignes_du_menu(page)[:5] == ["Viser", "Tout changer en lecture", "Tout changer en écriture", "Ajouter un réglage", "Retirer le dernier réglage"]
    choose(page, "Tout changer en écriture")
    expect(pin(page, "P", "=label")).to_have_count(1)
    assert broches(page) == ["▸=label:string", "▸=unit:string"]
    titre(page).click(button="right")
    choose(page, "Tout changer en lecture")
    expect(pin(page, "P", "label")).to_have_count(1)
    titre(page).click(button="right")
    choose(page, "Ajouter un réglage")
    expect(page.locator('.pin[data-node="P"]')).to_have_count(3)
    assert broches(page) == ["label:string▸", "unit:string▸", "hideLabel:bool▸"]      # le premier réglage pas encore lu
    titre(page).click(button="right")
    choose(page, "Retirer le dernier réglage")
    expect(page.locator('.pin[data-node="P"]')).to_have_count(2)
    # Un réglage déjà montré ne s'offre pas deux fois ; ce qui se lit sans s'écrire ne passe pas en écriture.
    page.mouse.click(*center(pin(page, "P", "label")), button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Choisir le réglage").click()
    sous = page.locator(".menu").nth(1)
    assert lignes_du_menu(page, 1)[0] == "✓ Libellé"
    expect(sous.locator(":scope > .menu-item", has_text="Unité")).to_be_disabled()
    assert sous.locator(":scope > .menu-item", has_text="Unité").locator(".menu-hint").inner_text() == "déjà montré"
    sous.locator(":scope > .menu-item", has_text="Rang de tabulation").click()
    expect(pin(page, "P", "tab")).to_have_count(1)
    page.mouse.click(*center(pin(page, "P", "tab")), button="right")
    bascule = page.locator(".menu > .menu-item", has_text="Changer en écriture")
    expect(bascule).to_be_disabled()
    assert bascule.locator(".menu-hint").inner_text() == "ne s'écrit pas"
    sous_menu(page, "Choisir le réglage", "Libellé")
    expect(pin(page, "P", "label")).to_have_count(1)
    # Un réglage lu par une ligne et écrit par une autre : aucune des deux ne change de sens.
    titre(page).click()
    inspector(page, "ihmprop-mode-1").select_option("write")
    expect(pin(page, "P", "=unit")).to_have_count(1)
    inspector(page, "ihmprop-1").select_option("label")
    expect(pin(page, "P", "=label")).to_have_count(1)
    assert broches(page) == ["label:string▸", "▸=label:string"]
    page.mouse.click(*center(pin(page, "P", "label")), button="right")
    bascule = page.locator(".menu > .menu-item", has_text="Changer en écriture")
    expect(bascule).to_be_disabled()
    assert bascule.locator(".menu-hint").inner_text() == "déjà sur le nœud"
    page.keyboard.press("Escape")
    inspector(page, "ihmprop-1").select_option("unit")
    expect(pin(page, "P", "=unit")).to_have_count(1)
    inspector(page, "ihmprop-mode-1").select_option("read")
    expect(pin(page, "P", "unit")).to_have_count(1)
    assert broches(page) == ["label:string▸", "unit:string▸"]
    # Ce qu'il vise.
    titre(page).click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Viser").click()
    assert lignes_du_menu(page, 1) == ["Variable", "Décor", "Un élément reçu sur un fil"]
    page.locator(".menu").nth(1).locator(":scope > .menu-item", has_text="Variable").click()
    assert lignes_du_menu(page, 2) == ["consigne", "✓ jauge", "marche", "stop"]
    page.locator(".menu").nth(2).locator(":scope > .menu-item", has_text="marche").click()
    expect(titre(page)).to_have_text("marche")
    assert broches(page) == ["label:string▸"]                                       # un interrupteur a un libellé, pas d'unité
    titre(page).click(button="right")
    sous_menu(page, "Viser", "Décor", "Cadre1")
    expect(titre(page)).to_have_text("Cadre1")
    assert broches(page) == ["text:string▸"]
    # Une constante sur une couleur, sur un choix : les valeurs que le réglage admet.
    titre(page).click(button="right")
    sous_menu(page, "Viser", "Variable", "jauge")
    titre(page).click()
    inspector(page, "ihmprop-0").select_option("base")
    expect(pin(page, "P", "base")).to_have_count(1)
    assert champ(page, "ihmprop-0")[1] == ("Comment un entier s'écrit ; absente : comme le dit sa variable. Un choix : « hex » (Hexadécimale), « bin » (Binaire). "
                                           "Absent, il se lit un texte vide ; l'écrire ainsi le retire.")
    inspector(page, "ihmprop-0").select_option("hideLabel")
    expect(pin(page, "P", "hideLabel")).to_have_count(1)
    assert champ(page, "ihmprop-0")[1] == "Sans son libellé, l'élément ne montre que sa valeur."       # un booléen absent se lit faux : rien à en dire
    inspector(page, "ihmprop-0").select_option("color")
    expect(pin(page, "P", "color")).to_have_count(1)
    assert champ(page, "ihmprop-0")[1] == (
        "La couleur principale de l'élément : un voyant allumé, le remplissage d'une barre, l'arc d'un cadran, les lettres d'un texte. Un des noms de « colors », ou "
        "« #c00000 » ; absente : celle du type de la variable (vert pour un voyant). Une couleur : « green » (Vert), « red » (Rouge), « amber » (Orange), « blue » (Bleu), "
        "ou « #c00000 ». Absent, il se lit un texte vide ; l'écrire ainsi le retire.")
    inspector(page, "ihmprop-mode-0").select_option("write")
    expect(pin(page, "P", "=color")).to_have_count(1)
    page.mouse.click(*center(pin(page, "P", "=color")), button="right")
    assert lignes_du_menu(page)[:3] == ["Choisir le réglage", "Changer en lecture", "Retirer cette ligne"]
    choose(page, "Créer une constante")
    expect(page.locator(".value-picker")).to_have_count(1)
    assert page.locator(".value-picker .menu-item .var-name").all_inner_texts() == ['"green"', '"red"', '"amber"', '"blue"']
    page.locator(".value-picker .menu-item", has_text="amber").click()
    expect(page.locator(".node .nt-value", has_text='"amber"')).to_have_count(1)
    expect_no_error(page)
    _, noeuds = enregistre(srv, page)
    assert noeuds == {"P": {"var": "v2", "items": ["=color"]}}, noeuds


# Une vue web dessinée pour le VI d'essai : un texte, « jauge » en barre, la variable globale « niveau », l'arrêt.
VUE_LABO = {"format": 2, "window": {"title": "Labo", "w": 640, "h": 480, "stop": "stop"}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc"},
    {"id": "barre", "kind": "bar", "var": "jauge", "x": 300, "y": 40, "max": 200},
    {"id": "niveau", "kind": "field", "var": "niveau", "x": 20, "y": 100},
    {"id": "arret", "kind": "button", "var": "stop", "x": 20, "y": 400, "text": "Arrêter"},
]}
NIVEAU = [{"id": "g1", "name": "niveau", "type": "f64", "default": 1}, {"id": "g2", "name": "secret", "type": "f64", "default": 0}]


def test_une_vue_web_une_globale_et_ce_que_rien_ne_montre(app):  # noqa: F811
    """Dans un projet à vue web dessinée, le nœud vise aussi un élément de la vue, par son ID, ou une variable globale. Une
    variable que la face-avant montre en cadran et la vue en barre offre les réglages des deux formes. Ce qu'aucune IHM ne
    montre est marqué dans la liste des cibles, et l'analyse le signale sur le nœud."""
    srv, page = app
    cachee = [dict(e, hidden=True) if e.get("var") == "v3" else e for e in LABO_FACE]
    labo(srv, page, [prop("P", 300, 300, ["label"], {"var": "v2"})], modele=VUE_LABO, variables=NIVEAU, face_=cachee)
    expect(titre(page)).to_have_text("jauge")
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « jauge »")
    assert choix(page, "ihmprop-sort") == ["Variable", "Variable globale", "Élément de la vue", "Décor", RECU]
    assert choix(page, "ihmprop-target") == ["consigne", "jauge", "marche (pas sur l'IHM)", "stop"]
    # Un cadran sur la face-avant, une barre dans la vue : « Base » vient du cadran, « Sens » et « Remplissage » de la barre.
    assert choix(page, "ihmprop-0") == ["Libellé", "Libellé caché", "Couleur du libellé", "Couleur", "Minimum", "Maximum", "Unité", "Décimales", "Base", "Sens", "Valeur en chiffres",
                                         "Graduations", "Divisions", "Remplissage", "Repère", "Design", "Taille des lettres", "Gras", "Italique", "Police", "Couleur des lettres"] + BOITE + PARTOUT
    # Un élément de la vue, par son ID : le premier d'abord, et son premier réglage.
    inspector(page, "ihmprop-sort").select_option("element")
    expect(titre(page)).to_have_text("titre")
    assert choix(page, "ihmprop-target") == ["titre (Texte)", "barre (Barre)", "niveau (Champ)", "arret (Bouton)"]
    assert signe(page) == ("text", "decor")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Élément de la vue « titre »")
    assert champ(page, "ihmprop-target") == ("ID", "L'élément de l'IHM du projet qui a cet ID : celui de sa fiche, dans l'onglet « IHM ».")
    assert choix(page, "ihmprop-0") == TEXTE_OFFRE
    assert broches(page) == ["text:string▸"]
    inspector(page, "ihmprop-0").select_option("align")
    inspector(page, "ihmprop-target").select_option("barre")
    expect(titre(page)).to_have_text("barre")
    assert broches(page) == ["label:string▸"]                                       # une barre n'a pas d'alignement
    assert signe(page) == ("element", "t-f64")                                       # elle montre « jauge », un f64
    assert "Sens" in choix(page, "ihmprop-0") and "Base" not in choix(page, "ihmprop-0")
    # Une variable globale : le champ qui la montre dans la vue.
    inspector(page, "ihmprop-sort").select_option("global")
    expect(titre(page)).to_have_text("niveau")
    assert choix(page, "ihmprop-target") == ["niveau", "secret (pas sur l'IHM)"]
    assert signe(page) == ("global", "t-f64")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable globale « niveau »")
    assert champ(page, "ihmprop-target") == ("ID", "Tous les éléments qui montrent cette variable globale, sur une face-avant comme sur l'IHM du projet.")
    assert choix(page, "ihmprop-0")[:10] == ["Libellé", "Libellé caché", "Couleur du libellé", "Minimum", "Maximum", "Pas", "Unité", "Décimales", "Base", "Prise en compte"]
    expect_no_error(page)
    idle(page)
    expect(page.locator("#inspector .insp-diag")).to_have_count(0)
    # Ce que rien ne montre : l'analyse le dit sur le nœud ; il offre alors les réglages de toutes les formes de son type.
    absent = " Ce nœud ne change rien, et ses lectures rendent le réglage absent."
    inspector(page, "ihmprop-target").select_option("g2")
    expect(titre(page)).to_have_text("secret")
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text(
        "Aucune IHM ne montre la variable globale « secret » : ni une face-avant, ni l'IHM du projet." + absent + " Posez-la sur l'IHM, ou retirez ce nœud.")
    assert "Historique" in choix(page, "ihmprop-0") and "Sens" in choix(page, "ihmprop-0")
    inspector(page, "ihmprop-sort").select_option("var")
    inspector(page, "ihmprop-target").select_option("v3")
    expect(titre(page)).to_have_text("marche")
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text(
        "Ni la face-avant de ce VI ni l'IHM « principale » ne montrent « marche »." + absent + " Posez la variable sur l'IHM, ou retirez ce nœud.")
    # « Texte » est d'un bouton, qu'une commande peut être ; « Contour » d'un voyant, qu'un indicateur peut être.
    offerts = choix(page, "ihmprop-0")
    assert all(r in offerts for r in ("Action mécanique", "Texte", "Contour")), offerts
    data, noeuds = enregistre(srv, page)
    assert data["format"] == 47 and noeuds == {"P": {"var": "v3", "items": ["label"]}}, noeuds


def noms(srv, vi="Main"):
    with open(os.path.join(srv.workspace, "Labo", vi + ".vi.json"), encoding="utf-8") as f:
        return [v["name"] for v in json.load(f).get("variables", [])]


def test_une_variable_visee_tient_au_vi(app):  # noqa: F811
    """Une variable qu'un nœud « Propriétés » vise sert au VI comme par un accès. Sa fiche compte le nœud parmi ses accès :
    un clic le montre. Son dernier accès supprimé, elle reste, tant qu'un nœud la vise : la fiche du VI la liste encore,
    et montre le nœud ; depuis la face-avant, « Montrer sur le diagramme » fait de même. Le nœud supprimé, la variable que
    plus rien ne vise part avec lui ; annuler la ramène. Renommée du nom d'une autre, elle la rejoint : le nœud vise alors
    l'autre."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["=label", "max"], {"var": "v2"})])
    lignes = page.locator("#inspector .insp-pin.pick")

    # La fiche de l'accès à « jauge » : son accès, et le nœud qui la vise.
    page.locator('.node[data-id="w2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("jauge")
    expect(lignes.locator(".pin-name")).to_have_text(["Écriture (ce bloc)", "Propriétés"])
    expect(lignes.locator(".pin-type").last).to_have_text(re.compile(r"^réglages de ses éléments, sur la feuille, n° \d+$"))   # et son rang d'exécution
    expect(page.locator("#inspector .insp-sub", has_text="Définition")).to_have_text("Définition, commune à ses 2 accès")
    # La liste de l'accès le sait aussi : un nom nouveau y fait une autre variable pour cet accès, ou renomme celle-ci
    # pour l'accès et pour le nœud.
    liste = open_list(page, "w2")
    liste.locator("input").fill("tension")
    assert lignes_de_la_liste(page) == [("+", "Nouvelle variable « tension »"), ("✎", "Renommer « jauge » en « tension »", "2 accès")]
    page.keyboard.press("Escape")
    expect(page.locator(".var-picker")).to_have_count(0)
    lignes.last.click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "P")
    expect(page.locator("#inspector .insp-title")).to_have_text("Propriétés")

    # Sans accès, la variable reste : un nœud la vise.
    page.locator('.node[data-id="w2"]').click()
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="w2"]')).to_have_count(0)
    expect(titre(page)).to_have_text("jauge")
    save(page)
    assert noms(srv) == ["consigne", "jauge", "marche", "stop"]
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + 60, box["y"] + 420)
    sorties = page.locator("#inspector .insp-pins", has_text="Sorties").locator(".insp-pin.pick")
    expect(sorties.locator(".pin-name")).to_have_text(["jauge"])
    sorties.first.click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "P")
    # Depuis la face-avant, rien n'étant plus sélectionné sur le diagramme.
    page.mouse.click(box["x"] + 60, box["y"] + 420)
    expect(page.locator(".node.selected")).to_have_count(0)
    face(page)
    item(page, "v2").click(button="right")
    choose(page, "Montrer sur le diagramme")
    expect(page.locator("#face")).to_be_hidden()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "P")

    # Le nœud supprimé : « jauge », que plus rien ne vise, part avec lui.
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="P"]')).to_have_count(0)
    data, _ = enregistre(srv, page)
    assert noms(srv) == ["consigne", "marche", "stop"] and data["format"] < 47
    page.keyboard.press("Control+z")
    expect(titre(page)).to_have_text("jauge")
    data, noeuds = enregistre(srv, page)
    assert noms(srv) == ["consigne", "jauge", "marche", "stop"] and data["format"] == 47 and noeuds["P"]["var"] == "v2"

    # « jauge » prend le nom de « consigne » : les deux n'en font qu'une, que le nœud vise.
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="w2"]')).to_have_count(1)
    page.locator('.node[data-id="w2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("jauge")
    inspector(page, "var-name").fill("consigne")
    inspector(page, "var-name").press("Enter")
    expect(page.locator(".toast.info")).to_contain_text("Une variable « consigne » existait déjà : « jauge » l'a rejointe")
    expect(titre(page)).to_have_text("consigne")
    assert broches(page) == ["▸=label:string", "max:f64▸"]
    _, noeuds = enregistre(srv, page)
    assert noeuds == {"P": {"var": "v1", "items": ["=label", "max"]}} and noms(srv) == ["consigne", "marche", "stop"], (noeuds, noms(srv))


def test_copier_coller_et_sous_vi(app):  # noqa: F811
    """Collé dans un autre VI du projet, le nœud y vise la même variable, créée à l'identique, comme celle d'un accès. Un
    nœud qui vise une variable ou un décor de ce VI ne devient pas un sous-VI : il n'y réglerait plus cet élément ; on le
    dit, et rien n'est créé. De même une boucle qui en contient un. Celui qui vise une variable globale se colle ailleurs
    sans rien y créer, et s'extrait : elle se vise de partout. Une variable locale dont on extrait le seul accès reste au
    VI quand un nœud la vise : le sous-VI la reçoit par un terminal."""
    srv, page = app
    boucle = struct("B", "while", 60, 420, 320, 170, frames=[([prop("PB", 40, 30, ["label"], {"var": "v1"}), rd("rb", "v4", 40, 100)], [wire(1, ("rb", "out"), ("B", "stop"))])])
    local = ([const("c1", "f64", 2, 40, 40), wr("wm", "m1", 240, 44), prop("PM", 420, 40, ["label"], {"var": "m1"})], [wire(1, ("c1", "out"), ("wm", "in"))],
             [var("m1", "mémoire", "f64", "local", 0)], [{"var": "m1", "x": 40, "y": 30}])
    labo(srv, page, [prop("P", 300, 300, ["=max", "label"], {"var": "v2"}), boucle], vis={"Autre": ([], [], []), "Local": local}, variables=NIVEAU)
    expect(titre(page)).to_have_text("jauge")
    titre(page).click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "P")
    page.keyboard.press("Control+c")
    open_vi(page, "Autre", project="Labo")
    expect(page.locator(".node")).to_have_count(0)
    page.mouse.move(*center(page.locator("#canvas")))
    page.locator("#canvas").focus()
    page.keyboard.press("Control+v")
    expect(page.locator(".node.k-ihmprop .nt-title")).to_have_text("jauge")
    data, noeuds = enregistre(srv, page, "Autre")
    assert [(v["name"], v["type"], v["scope"]) for v in data["variables"]] == [("jauge", "f64", "out")] and data["format"] == 47
    assert list(noeuds.values()) == [{"var": data["variables"][0]["id"], "items": ["=max", "label"]}], noeuds

    # Dans « Main » : le nœud vise une variable du VI, puis un décor de sa face-avant.
    refus = ("La sélection contient un nœud « Propriétés » qui vise une variable ou un décor de ce VI : dans un sous-VI, il ne réglerait plus cet élément. "
             "Une variable globale, un élément de l'IHM du projet, un élément reçu sur un fil se visent de partout.")
    open_vi(page, "Main", project="Labo")
    for sorte in ("var", "decor"):
        titre(page).click(button="right")
        page.locator(".menu-item", has_text="Créer un sous-VI").click()
        expect(page.locator(".toast.error")).to_have_text(refus)
        expect(page.locator(".dialog")).to_have_count(0)
        page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
        if sorte == "var":
            titre(page).click(button="right")
            sous_menu(page, "Viser", "Décor", "Texte1")
            expect(titre(page)).to_have_text("Texte1")
    # Une boucle qui contient un tel nœud, de même : c'est ce qu'elle emporterait qui compte.
    expect(titre(page, "PB")).to_have_text("consigne")
    page.mouse.click(*border(page, "B"), button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_have_text(refus)
    expect(page.locator(".dialog")).to_have_count(0)
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    assert sorted(f for f in os.listdir(os.path.join(srv.workspace, "Labo")) if f.endswith(".vi.json")) == ["Autre.vi.json", "Local.vi.json", "Main.vi.json"]
    page.mouse.click(*border(page, "B"))
    expect(page.locator('.node[data-id="B"]')).to_have_class(re.compile(r"\bselected\b"))
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="B"]')).to_have_count(0)

    # Une variable globale se vise de partout : collé dans « Autre », le nœud y vise la même, et rien n'y est créé.
    titre(page).click(button="right")
    sous_menu(page, "Viser", "Variable globale", "niveau")
    expect(titre(page)).to_have_text("niveau")
    titre(page).click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "P")
    page.keyboard.press("Control+c")
    open_vi(page, "Autre", project="Labo")
    page.mouse.move(*center(page.locator("#canvas")))
    page.locator("#canvas").focus()
    page.keyboard.press("Control+v")
    expect(page.locator(".node.k-ihmprop .nt-title")).to_have_text(["jauge", "niveau"])
    data, noeuds = enregistre(srv, page, "Autre")
    assert [v["name"] for v in data["variables"]] == ["jauge"] and {"global": "g1", "items": ["label"]} in noeuds.values(), noeuds
    open_vi(page, "Main", project="Labo")
    titre(page).click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Reglage")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Reglage » créé")).to_be_visible()
    expect(page.locator('.node[data-id="P"]')).to_have_count(0)
    data, restes = enregistre(srv, page)
    assert restes == {} and [n["type"] for n in data["diagram"]["nodes"]].count("subvi") == 1 and data["format"] < 47
    data, dedans = enregistre(srv, page, "Reglage")
    assert dedans == {"P": {"global": "g1", "items": ["label"]}} and data["format"] == 47, dedans

    # « mémoire », locale, n'a qu'un accès, qu'on extrait ; un nœud la vise : elle reste à ce VI, et le sous-VI l'écrit par
    # sa sortie.
    open_vi(page, "Local", project="Labo")
    expect(titre(page, "PM")).to_have_text("mémoire")
    page.locator('.node[data-id="wm"]').click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Ecrit")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Ecrit » créé")).to_be_visible()
    expect(titre(page, "PM")).to_have_text("mémoire")
    expect(page.locator('.node[data-id="PM"]')).not_to_have_class(re.compile(r"\bmissing\b"))
    data, gardes = enregistre(srv, page, "Local")
    assert [(v["name"], v["scope"]) for v in data["variables"]] == [("mémoire", "local")] and gardes == {"PM": {"var": "m1", "items": ["label"]}}, (data["variables"], gardes)
    with open(os.path.join(srv.workspace, "Labo", "Ecrit.vi.json"), encoding="utf-8") as f:
        assert ("mémoire", "out") in [(v["name"], v["scope"]) for v in json.load(f)["variables"]]


# Les quatre variables du VI d'essai, sans élément sur sa face-avant : seuls ses deux décors s'y voient.
CACHEES = [dict(e, hidden=True) if "var" in e else e for e in LABO_FACE]
# Deux vues web : l'une montre la variable globale « niveau », l'autre n'a qu'un texte.
VUE_GLOBALE = {"format": 2, "window": {"title": "Labo", "w": 640, "h": 480}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc"},
    {"id": "niveau", "kind": "field", "var": "niveau", "x": 20, "y": 100},
]}
VUE_TEXTE = dict(VUE_GLOBALE, items=VUE_GLOBALE["items"][:1])


def pose(page):
    """Pose « Propriétés d'un élément » depuis la palette, et rend l'identifiant du nœud."""
    place(page, "Propriétés d'un élément", 300, 300)
    page.locator("#palette-search").fill("")
    expect(page.locator(".node.k-ihmprop.selected")).to_have_count(1)
    return page.locator(".node.k-ihmprop.selected").get_attribute("data-id")


def test_ce_que_vise_le_noeud_qu_on_pose(app):  # noqa: F811
    """Le nœud qu'on pose vise d'abord ce que l'IHM montre : la première variable du VI qui a un élément ; à défaut la
    première variable globale montrée, puis le premier élément de la vue web. Si rien n'est montré : la première variable
    du VI, que sa fiche dit « pas sur l'IHM » ; à défaut un décor de la face-avant. Sans rien à viser, il est posé nu : sa
    fiche et son menu n'offrent que l'élément qu'un fil lui dira, et l'analyse ne lui reproche que sa cible."""
    srv, page = app
    # « consigne » n'est pas sur la face-avant : « jauge » est la première que l'IHM montre.
    labo(srv, page, nom="Pose1", face_=[dict(e, hidden=True) if e.get("var") == "v1" else e for e in LABO_FACE])
    nid = pose(page)
    expect(titre(page, nid)).to_have_text("jauge")
    assert inspector(page, "ihmprop-sort").input_value() == "var" and inspector(page, "ihmprop-target").input_value() == "v2"
    assert choix(page, "ihmprop-target") == ["consigne (pas sur l'IHM)", "jauge", "marche", "stop"]
    # Aucune variable du VI n'est montrée ; la vue web montre la variable globale « niveau ».
    labo(srv, page, nom="Pose2", modele=VUE_GLOBALE, variables=NIVEAU, face_=CACHEES)
    nid = pose(page)
    expect(titre(page, nid)).to_have_text("niveau")
    assert inspector(page, "ihmprop-sort").input_value() == "global" and inspector(page, "ihmprop-target").input_value() == "g1"
    _, noeuds = enregistre(srv, page, nom="Pose2")
    assert noeuds == {nid: {"global": "g1", "items": ["label"]}}, noeuds
    # La vue ne montre aucune variable : son premier élément, un texte.
    labo(srv, page, nom="Pose3", modele=VUE_TEXTE, variables=NIVEAU, face_=CACHEES)
    nid = pose(page)
    expect(titre(page, nid)).to_have_text("titre")
    assert broches(page, nid) == ["text:string▸"]
    # Ni vue, ni variable montrée : la première variable du VI, et la fiche dit qu'elle n'est pas sur l'IHM.
    labo(srv, page, nom="Pose4", face_=CACHEES, ihm=False,
         vis={"Decor": ([], [], [], [{"id": "d1", "kind": "text", "x": 20, "y": 20, "text": "Seul"}]), "Vide": ([], [], [])})
    nid = pose(page)
    expect(titre(page, nid)).to_have_text("consigne")
    assert choix(page, "ihmprop-target") == ["consigne (pas sur l'IHM)", "jauge (pas sur l'IHM)", "marche (pas sur l'IHM)", "stop (pas sur l'IHM)"]
    # Un VI sans variable, dont la face-avant a un décor.
    open_vi(page, "Decor", project="Pose4")
    nid = pose(page)
    expect(titre(page, nid)).to_have_text("Texte1")
    assert inspector(page, "ihmprop-sort").input_value() == "decor" and choix(page, "ihmprop-sort") == ["Décor", RECU]
    assert broches(page, nid) == ["text:string▸"]
    # Un VI sans rien : le nœud est nu.
    open_vi(page, "Vide", project="Pose4")
    nid = pose(page)
    expect(titre(page, nid)).to_have_text("à choisir")
    expect(page.locator(f'.node[data-id="{nid}"]')).to_have_class(re.compile(r"\bmissing\b"))
    assert page.locator(f'.node[data-id="{nid}"] title').first.text_content() == "Propriétés : cible à choisir" and signe(page, nid) == ("var", "t-unknown")
    assert broches(page, nid) == []
    expect(page.locator("#inspector .insp-kind")).to_have_text("Cible à choisir")
    assert inspector(page, "ihmprop-sort").input_value() == "" and choix(page, "ihmprop-sort") == ["Choisir…", RECU]
    expect(page.locator("#inspector .insp-diag.error")).to_have_text(
        ["Ce nœud ne vise aucun élément de l'IHM : choisissez sa cible dans sa fiche — une variable que l'IHM montre, un élément de l'IHM du projet, un décor de la "
         "face-avant, un élément reçu sur un fil."])
    titre(page, nid).click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Viser").click()
    assert lignes_du_menu(page, 1) == ["Un élément reçu sur un fil"]
    page.keyboard.press("Escape")
    _, noeuds = enregistre(srv, page, "Vide", nom="Pose4")
    assert noeuds == {nid: {"items": []}}, noeuds


def fautes(page):
    """Ce que l'analyse reproche au nœud choisi, dans sa fiche."""
    return page.locator("#inspector .insp-diag.error")


def test_une_cible_qui_n_existe_plus(app):  # noqa: F811
    """Le décor qu'un nœud vise est supprimé de la face-avant : le nœud reste, marqué, et son titre est « décor ? » ; sa
    fiche montre la cible introuvable dans la liste, l'analyse dit quoi faire. Une autre cible, choisie dans la fiche, le
    répare ; annuler la suppression aussi."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["text"], {"decor": "d1"})])
    expect(titre(page)).to_have_text("Texte1")
    expect(page.locator('.node[data-id="P"]')).not_to_have_class(re.compile(r"\bmissing\b"))
    face(page)
    modifier(page)
    decor = page.locator('.face-item[data-key="d:d1"]')
    b = decor.bounding_box()
    page.mouse.click(b["x"] + 3, b["y"] + 3)
    expect(decor).to_have_class(re.compile(r"\bselected\b"))
    page.keyboard.press("Delete")
    expect(decor).to_have_count(0)
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    expect(titre(page)).to_have_text("décor ?")
    expect(page.locator('.node[data-id="P"]')).to_have_class(re.compile(r"\bmissing\b"))
    assert page.locator('.node[data-id="P"] title').first.text_content() == "Propriétés d'un décor ? : cible à choisir"
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Cible introuvable")
    assert inspector(page, "ihmprop-target").input_value() == "d1" and choix(page, "ihmprop-target") == ["(introuvable)", "Cadre1 : un cadre"]
    expect(fautes(page)).to_have_text(["Le décor que vise ce nœud n'est pas, ou n'est plus, sur la face-avant de ce VI. Choisissez la cible de ce nœud dans sa fiche, ou supprimez-le."])
    # Une autre cible le répare.
    inspector(page, "ihmprop-target").select_option("d2")
    expect(titre(page)).to_have_text("Cadre1")
    expect(page.locator('.node[data-id="P"]')).not_to_have_class(re.compile(r"\bmissing\b"))
    expect(page.locator("#inspector .insp-kind")).to_have_text("Décor « Cadre1 »")
    expect(fautes(page)).to_have_count(0)
    assert choix(page, "ihmprop-target") == ["Cadre1 : un cadre"] and signe(page) == ("frame", "decor")
    expect_no_error(page)
    _, noeuds = enregistre(srv, page)
    assert noeuds == {"P": {"decor": "d2", "items": ["text"]}}, noeuds
    # Annuler : la cible d'avant, introuvable ; puis le décor revient, et le nœud le vise de nouveau.
    page.keyboard.press("Control+z")
    expect(titre(page)).to_have_text("décor ?")
    page.keyboard.press("Control+z")
    expect(titre(page)).to_have_text("Texte1")
    expect(page.locator('.node[data-id="P"]')).not_to_have_class(re.compile(r"\bmissing\b"))


def test_un_autre_decor_ne_prend_pas_sa_place(app):  # noqa: F811
    """Le décor qu'un nœud vise est supprimé, puis un autre est ajouté : le nœud ne le prend pas pour lui, et reste marqué. Un
    texte qui a le même ID, d'office ou parce qu'on le lui donne, est de nouveau sa cible ; annuler ce nom la lui retire."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["text"], {"decor": "d1"})])

    def decor(did):
        """Choisit un décor de la face-avant."""
        boite = page.locator(f'.face-item[data-key="d:{did}"]')
        b = boite.bounding_box()
        page.mouse.click(b["x"] + 3, b["y"] + 3)
        expect(boite).to_have_class(re.compile(r"\bselected\b"))
        return boite

    def supprime(did):
        boite = decor(did)
        page.keyboard.press("Delete")
        expect(boite).to_have_count(0)

    def ajoute(ligne, did, x, y):
        page.locator(".face-sheet").click(button="right", position={"x": x, "y": y})
        page.get_by_role("menuitem", name=ligne).click()
        expect(page.locator(f'.face-item[data-key="d:{did}"]')).to_be_visible()

    def nomme(did, avant, nom):
        decor(did)
        expect(inspector(page, "fa-id")).to_have_value(avant)
        inspector(page, "fa-id").fill(nom)
        inspector(page, "fa-id").press("Enter")

    def vise(nom):
        """Ce que le nœud vise, lu sur le diagramme ; puis revient à la face-avant."""
        page.keyboard.press("Control+e")
        expect(page.locator("#face")).to_be_hidden()
        expect(titre(page)).to_have_text(nom or "décor ?")
        expect(page.locator('.node[data-id="P"].missing')).to_have_count(0 if nom else 1)
        face(page)

    face(page)
    modifier(page)
    supprime("d1")
    ajoute("Ajouter un cadre", "d3", 40, 300)
    vise(None)
    ajoute("Ajouter un texte", "d1", 620, 60)
    vise("Texte1")
    # Un ID choisi : le texte suivant ne l'a pas d'office, il faut le lui donner.
    nomme("d1", "Texte1", "mesure")
    vise("mesure")
    supprime("d1")
    nomme("d2", "Cadre1", "mesure")                        # un décor d'avant reste lui-même : un autre nœud le vise peut-être
    vise(None)
    page.keyboard.press("Control+z")
    ajoute("Ajouter un texte", "d4", 620, 60)
    vise(None)
    nomme("d4", "Texte1", "mesure")
    expect(page.locator('.face-item[data-key="d:d1"]')).to_have_class(re.compile(r"\bselected\b"))       # il est resté choisi
    vise("mesure")
    page.keyboard.press("Control+z")
    expect(page.locator('.face-item[data-key="d:d4"]')).to_be_visible()
    vise(None)
    vi, noeuds = enregistre(srv, page)
    assert noeuds == {"P": {"decor": "d1", "items": ["text"]}}, noeuds
    assert [(i["id"], i["name"]) for i in vi["panel"]["items"] if "id" in i] == [("d2", "Cadre1"), ("d3", "Cadre2"), ("d4", "Texte1")]


def test_un_fichier_ecrit_a_la_main(app):  # noqa: F811
    """Un nœud écrit à la main, comme le cœur le lit : de deux cibles, la première vaut ; une ligne qui n'est pas un texte
    est ignorée. Un réglage inconnu et l'écriture de ce qui ne s'écrit pas gardent leur ligne, que la fiche dit telle
    quelle : elle offre de quoi la corriger. Une variable, une variable globale que rien ne déclare : la cible est
    introuvable. Un élément de vue web, dans un projet sans vue dessinée : rien ne dit qu'il manque, l'analyse signale que
    le nœud ne fait rien, et sa fiche offre les réglages de toutes les formes ; avec une vue qui n'a pas cet élément, il
    est introuvable."""
    srv, page = app
    noeuds = [prop("P", 300, 280, ["max", 3, "", "=", "inconnu", "=tab"], {"var": "v2", "decor": "d1"}),
              prop("Q1", 300, 400, ["max"], {"var": "v9"}), prop("Q2", 300, 460, ["max"], {"global": "g9"}), prop("Q3", 300, 520, ["text"], {"element": "fantome"}),
              prop("R", 560, 280, ["=tab", "max", "=inconnu"], {"var": "v2"})]
    labo(srv, page, noeuds, nom="Main1")
    expect(titre(page)).to_have_text("jauge")
    assert broches(page) == ["max:f64▸", "inconnu:unknown▸", "▸=tab:i32"]
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « jauge »")
    assert inspector(page, "ihmprop-1").input_value() == "inconnu" and choix(page, "ihmprop-1")[0] == "inconnu (pas un réglage de cette cible)"
    assert inspector(page, "ihmprop-2").input_value() == "tab" and choix(page, "ihmprop-2")[0] == "Rang de tabulation (ne s'écrit pas)"
    assert choix(page, "ihmprop-mode-1") == ["Lecture"] and choix(page, "ihmprop-mode-2") == ["Lecture", "Écriture"]
    assert inspector(page, "ihmprop-mode-2").input_value() == "write"
    expect(fautes(page)).to_have_text([
        "Ce nœud montre un réglage que les éléments d'une IHM n'ont pas, ou qui ne se lit pas depuis un diagramme (« inconnu ») : retirez cette ligne.",
        "« Rang de tabulation » se lit, sans s'écrire : ce réglage est fixé quand la fenêtre se dessine. Passez cette ligne en lecture, ou retirez-la.",
        re.compile(r"^L'entrée « Rang de tabulation » de « Propriétés de « jauge » » n'est pas câblée")])
    # La fiche corrige les deux lignes.
    inspector(page, "ihmprop-mode-2").select_option("read")
    expect(pin(page, "P", "tab")).to_have_count(1)
    inspector(page, "ihmprop-1").select_option("unit")
    expect(pin(page, "P", "unit")).to_have_count(1)
    assert broches(page) == ["max:f64▸", "unit:string▸", "tab:i32▸"]
    expect(fautes(page)).to_have_count(0)
    assert rangees(page) == ["Maximum", "Unité", "Rang de tabulation"]
    # Une autre cible ne garde que les lignes qui valent : ni l'écriture de ce qui ne s'écrit pas, ni le réglage inconnu.
    assert broches(page, "R") == ["▸=tab:i32", "max:f64▸", "▸=inconnu:unknown"] and rangees(page, "R") == ["Rang de tabulation", "Maximum", "inconnu"]
    titre(page, "R").click(button="right")
    sous_menu(page, "Viser", "Variable", "consigne")
    expect(titre(page, "R")).to_have_text("consigne")
    assert broches(page, "R") == ["max:f64▸"]
    # Les cibles que rien ne déclare.
    for nid, dit, cible, liste in (("Q1", "variable ?", "v9", ["(introuvable)", "consigne", "jauge", "marche", "stop"]), ("Q2", "globale ?", "g9", ["(introuvable)"])):
        expect(titre(page, nid)).to_have_text(dit)
        expect(page.locator(f'.node[data-id="{nid}"]')).to_have_class(re.compile(r"\bmissing\b"))
        titre(page, nid).click()
        expect(inspector(page, "ihmprop-target")).to_have_value(cible)      # la fiche de ce nœud-ci, redessinée un instant après le clic
        expect(page.locator("#inspector .insp-kind")).to_have_text("Cible introuvable")
        assert choix(page, "ihmprop-target") == liste, choix(page, "ihmprop-target")
        # Rien ne dit sa forme : sa ligne garde son nom, et la fiche offre les réglages de toutes les formes.
        offerts = choix(page, "ihmprop-0")
        assert rangees(page, nid) == ["Maximum"] and all(r in offerts for r in ("Maximum", "Historique", "Action mécanique", "Sens")), offerts
    assert choix(page, "ihmprop-sort") == ["Variable", "Variable globale", "Décor", RECU]   # la sorte du moment reste offerte
    # Un élément de vue web, sans vue dessinée.
    expect(titre(page, "Q3")).to_have_text("fantome")
    expect(page.locator('.node[data-id="Q3"]')).not_to_have_class(re.compile(r"\bmissing\b"))
    titre(page, "Q3").click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Élément de la vue « fantome »")
    expect(inspector(page, "ihmprop-target")).to_have_value("fantome")
    assert choix(page, "ihmprop-target") == ["fantome"]
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text(
        "Ce nœud vise l'élément « fantome » d'une IHM dessinée, et le projet n'en a pas : il ne change rien, et ses lectures rendent le réglage absent. "
        "Choisissez « IHM du projet » dans les propriétés du projet, ou donnez une autre cible à ce nœud.")
    offerts = choix(page, "ihmprop-0")
    assert all(r in offerts for r in ("Texte", "Maximum", "Historique", "Action mécanique", "Sens")), offerts
    data, gardes = enregistre(srv, page, nom="Main1")
    assert gardes == {"P": {"var": "v2", "items": ["max", "unit", "tab"]}, "Q1": {"var": "v9", "items": ["max"]}, "Q2": {"global": "g9", "items": ["max"]},
                      "Q3": {"element": "fantome", "items": ["text"]}, "R": {"var": "v1", "items": ["max"]}}, gardes

    # Avec une vue dessinée, qui n'a pas cet élément.
    labo(srv, page, [prop("Q3", 300, 300, ["text"], {"element": "fantome"})], modele=VUE_LABO, nom="Main2")
    expect(titre(page, "Q3")).to_have_text("fantome")
    expect(page.locator('.node[data-id="Q3"]')).to_have_class(re.compile(r"\bmissing\b"))
    titre(page, "Q3").click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Cible introuvable")
    assert choix(page, "ihmprop-target") == ["fantome (introuvable)", "titre (Texte)", "barre (Barre)", "niveau (Champ)", "arret (Bouton)"]
    expect(fautes(page)).to_have_text(["L'IHM « principale » n'a pas, ou n'a plus, d'élément « fantome ». Choisissez la cible de ce nœud dans sa fiche, ou "
                                       "supprimez-le. Ou redonnez cet ID à l'élément, dans l'éditeur de la vue."])
    inspector(page, "ihmprop-target").select_option("titre")
    expect(titre(page, "Q3")).to_have_text("titre")
    expect(page.locator('.node[data-id="Q3"]')).not_to_have_class(re.compile(r"\bmissing\b"))
    expect(fautes(page)).to_have_count(0)

    # Une variable du VI qui porte l'identifiant d'une globale : dans ce VI, c'est elle que cet identifiant désigne, pour
    # un accès comme pour ce nœud. La globale du même identifiant ne s'y offre pas.
    ombre = ([rd("ro", "g1", 40, 40), prop("P", 300, 300, ["label"], {"var": "g1"})], [], [var("g1", "locale", "f64", "in", 0)], [{"var": "g1", "x": 40, "y": 30}])
    labo(srv, page, vis={"Ombre": ombre}, variables=NIVEAU, nom="Main3")
    open_vi(page, "Ombre", project="Main3")
    expect(titre(page)).to_have_text("locale")
    titre(page).click()
    expect(inspector(page, "ihmprop-target")).to_have_value("g1")
    assert choix(page, "ihmprop-target") == ["locale"]
    inspector(page, "ihmprop-sort").select_option("global")
    expect(titre(page)).to_have_text("secret")
    assert choix(page, "ihmprop-target") == ["secret (pas sur l'IHM)"]


def poignee(page, nid, dy):
    """Tire la poignée sous un nœud de dy pixels : vingt-deux par ligne. Sa place se lit d'un coup : le nœud se redessine quand
    la vérification revient, et bounding_box, qui trouve puis mesure, tombe parfois entre l'ancien et le neuf (None)."""
    grip = f'.node[data-id="{nid}"] .count-grip .hit'
    expect(page.locator(grip)).to_have_count(1)
    x, y = page.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }", grip)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + dy / 2, steps=3)
    page.mouse.move(x, y + dy, steps=3)
    page.mouse.up()


def test_la_poignee_et_le_compteur(app):  # noqa: F811
    """La poignée sous le nœud montre un réglage de plus ou de moins, comme le compteur de sa fiche : d'abord ceux que la
    cible offre à lire et que le nœud ne lit pas encore, dans l'ordre de la fiche. Le compteur va d'une ligne à toutes :
    chaque réglage lu, et écrit s'il s'écrit. Une ligne retirée laisse tomber son fil, et on le dit ; annuler la ramène."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["label"], {"var": "v2"})])
    expect(titre(page)).to_have_text("jauge")
    titre(page).click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "P")
    poignee(page, "P", 44)
    expect(page.locator('.pin[data-node="P"]')).to_have_count(3)
    assert broches(page) == ["label:string▸", "hideLabel:bool▸", "labelInk:string▸"]
    expect(inspector(page, "inputs")).to_have_text("3")
    compteur = inspector(page, "inputs").locator("xpath=ancestor::*[contains(@class, 'insp-field')]")
    expect(compteur.locator(".insp-label")).to_have_text("Nombre de réglages")
    expect(compteur.locator(".insp-label")).to_have_attribute("title", "De 1 à 51. Sur le diagramme : la poignée sous le bloc, ou son menu.")     # 27 lus, 24 écrits
    assert inspector(page, "inputs-less").get_attribute("title") == "Retirer le dernier réglage" and inspector(page, "inputs-more").get_attribute("title") == "Ajouter un réglage"
    inspector(page, "inputs-less").click()
    expect(page.locator('.pin[data-node="P"]')).to_have_count(2)
    # La dernière ligne lit le maximum, câblé à « jauge » : la poignée la retire, son fil tombe.
    inspector(page, "ihmprop-1").select_option("max")
    expect(pin(page, "P", "max")).to_have_count(1)
    tire(page, ("P", "max"), ("w2", "in"))
    expect(page.locator(".wire")).to_have_count(1)
    titre(page).click()
    poignee(page, "P", -22)
    expect(page.locator('.pin[data-node="P"]')).to_have_count(1)
    expect(page.locator(".wire")).to_have_count(0)
    expect(page.locator(".toast.info")).to_have_text("Un fil n'a pas pu suivre : il a été retiré.")
    assert broches(page) == ["label:string▸"]
    expect(inspector(page, "inputs-less")).to_be_disabled()                          # une ligne au moins
    page.keyboard.press("Control+z")
    expect(page.locator(".wire")).to_have_count(1)
    assert broches(page) == ["label:string▸", "max:f64▸"]
    _, noeuds = enregistre(srv, page)
    assert noeuds == {"P": {"var": "v2", "items": ["label", "max"]}}, noeuds


def croix(page, k):
    """La croix de la k-ième ligne d'un nœud, dans sa fiche."""
    return inspector(page, f"item-remove-{k}")


def test_la_croix_d_une_ligne(app):  # noqa: F811
    """Dans la fiche, une croix à côté de chaque ligne retire celle-là, où qu'elle soit : les autres gardent leur réglage,
    leur sens et leur fil ; le fil de la ligne retirée tombe, et on le dit. La dernière qui reste ne se retire pas. Le clic
    droit sur une ligne du nœud, sur sa rangée ou sur sa broche, offre la même action ; sur le titre, aucune ligne n'est
    désignée. Annuler ramène la ligne et son fil."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["=max", "label", "=unit", "digits"], {"var": "v2"}), const("cu", "string", "V", 40, 300)],
         [wire(1, ("r1", "out"), ("P", "=max")), wire(2, ("cu", "out"), ("P", "=unit")), wire(3, ("P", "digits"), ("w2", "in"))])
    toutes = ["▸=max:f64", "label:string▸", "▸=unit:string", "digits:i32▸"]
    titre(page).click()
    expect(croix(page, 3)).to_have_count(1)
    assert broches(page) == toutes
    assert [(croix(page, k).inner_text(), croix(page, k).get_attribute("aria-label"), croix(page, k).get_attribute("title")) for k in range(4)] == [
        ("×", f"Retirer la ligne {k + 1}", "Retirer cette ligne") for k in range(4)]
    # La deuxième, sans fil : elle s'en va, les autres restent où elles sont.
    croix(page, 1).click()
    expect(page.locator('.pin[data-node="P"]')).to_have_count(3)
    assert broches(page) == ["▸=max:f64", "▸=unit:string", "digits:i32▸"]
    expect(page.locator(".wire")).to_have_count(3)
    expect(page.locator(".toast")).to_have_count(0)
    # La première : son fil tombe, et lui seul.
    croix(page, 0).click()
    expect(page.locator(".wire")).to_have_count(2)
    expect(page.locator(".toast.info")).to_have_text("Un fil n'a pas pu suivre : il a été retiré.")
    assert broches(page) == ["▸=unit:string", "digits:i32▸"]
    # Au clavier, jusqu'à la dernière, qui ne se retire pas.
    croix(page, 1).focus()
    page.keyboard.press("Enter")
    expect(page.locator('.pin[data-node="P"]')).to_have_count(1)
    assert broches(page) == ["▸=unit:string"]
    expect(croix(page, 0)).to_be_disabled()
    assert croix(page, 0).get_attribute("title") == "La seule ligne du nœud : elle ne se retire pas"
    page.mouse.click(*center(pin(page, "P", "=unit")), button="right")
    expect(page.locator(".menu > .menu-item", has_text="Retirer cette ligne")).to_be_disabled()
    page.keyboard.press("Escape")
    # Annuler, trois fois : les quatre lignes et les trois fils.
    for reste in (2, 3, 4):
        page.keyboard.press("Control+z")
        expect(page.locator('.pin[data-node="P"]')).to_have_count(reste)
    expect(page.locator(".wire")).to_have_count(3)
    assert broches(page) == toutes
    # Le clic droit : sur une rangée, puis sur une broche ; pas sur le titre.
    page.locator('.node[data-id="P"] .nt-pin', has_text="Unité").click(button="right")
    assert "Changer en lecture" in lignes_du_menu(page)
    choose(page, "Retirer cette ligne")
    expect(pin(page, "P", "=unit")).to_have_count(0)
    page.mouse.click(*center(pin(page, "P", "label")), button="right")
    choose(page, "Retirer cette ligne")
    expect(pin(page, "P", "label")).to_have_count(0)
    assert broches(page) == ["▸=max:f64", "digits:i32▸"]
    expect(page.locator(".wire")).to_have_count(2)
    titre(page).click(button="right")
    assert "Retirer cette ligne" not in lignes_du_menu(page) and "Retirer le dernier réglage" in lignes_du_menu(page), lignes_du_menu(page)
    page.keyboard.press("Escape")
    data, noeuds = enregistre(srv, page)
    assert noeuds == {"P": {"var": "v2", "items": ["=max", "digits"]}} and len(data["diagram"]["wires"]) == 2, noeuds
    # Deux clics coup sur coup, la fiche pas encore refaite : le nœud garde sa dernière ligne.
    titre(page).click()
    expect(croix(page, 1)).to_have_count(1)
    croix(page, 0).evaluate("(b) => { b.click(); b.click(); }")
    expect(page.locator('.pin[data-node="P"]')).to_have_count(1)
    assert broches(page) == ["digits:i32▸"]


def peint(page, nid):
    """Ce qui peint un nœud « Propriétés », tel que le navigateur le calcule, et tout ce qui y est écrit."""
    return page.evaluate("""(id) => {
        const n = document.querySelector('.node[data-id="' + id + '"]');
        const lu = (quoi, cle) => getComputedStyle(n.querySelector(quoi))[cle];
        const { x, y, width, height } = n.querySelector('.aim-sign').getBBox();
        return { onglet: lu('.aim-tab', 'fill'), trait: lu('.body', 'stroke'), signe: lu('.aim-sign', 'stroke'), titre: lu('.nt-title', 'fill'),
                 dessin: [x, y, x + width, y + height], trace: n.querySelector('.aim-sign').getAttribute('d'), large: n.querySelector('.body').width.baseVal.value,
                 ecrit: [...n.querySelectorAll('.nt-title, .nt-pin')].map((e) => e.textContent) };
    }""", nid)


def couleur(page, nom):
    """Une couleur de la feuille de style de l'éditeur, telle qu'elle se calcule dans le thème du moment."""
    return page.evaluate("""(nom) => {
        const e = document.createElement('i');
        e.style.color = 'var(' + nom + ')';
        document.body.append(e);
        const c = getComputedStyle(e).color;
        e.remove();
        return c;
    }""", nom)


def test_l_aspect_du_noeud(app):  # noqa: F811
    """Le nœud n'écrit que l'ID de ce qu'il vise, et ses lignes : le mot « Propriétés » n'y est pas. Le reste se voit. Un
    onglet plein et le trait du nœud prennent la couleur du type de la variable visée ; l'onglet porte deux curseurs pour
    une variable du VI, un globe pour une variable globale. Un décor est gris : un T pour un texte, un cadre pour un cadre.
    Une cible perdue a son titre en rouge. De même dans le thème sombre. Dans la palette, les deux curseurs aussi."""
    srv, page = app
    labo(srv, page, [prop("A", 300, 240, ["max"], {"var": "v2"}), prop("B", 300, 300, ["label"], {"var": "v3"}), prop("G", 300, 360, ["label"], {"global": "g1"}),
                     prop("T", 480, 240, ["text"], {"decor": "d1"}), prop("C", 480, 300, ["text"], {"decor": "d2"}), prop("X", 480, 360, ["max"], {"var": "v9"}),
                     prop("F", 300, 420, ["text"], {"decor": "d3"})],
         variables=NIVEAU, face_=LABO_FACE + [{"id": "d3", "kind": "text", "name": "fin", "x": 300, "y": 300, "text": "Mesures finies"}])
    expect(titre(page, "G")).to_have_text("niveau")
    dit = {nid: (peint(page, nid)["ecrit"], *signe(page, nid)) for nid in "ABGTCX"}
    assert dit == {"A": (["jauge", "Maximum"], "var", "t-f64"), "B": (["marche", "Libellé"], "var", "t-bool"), "G": (["niveau", "Libellé"], "global", "t-f64"),
                   "T": (["Texte1", "Texte"], "text", "decor"), "C": (["Cadre1", "Texte"], "frame", "decor"), "X": (["variable ?", "Maximum"], "var", "t-unknown")}, dit
    for theme in ("light", "dark"):
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
        for nid, nom in (("A", "--t-f64"), ("B", "--t-bool"), ("G", "--t-f64"), ("T", "--slate"), ("C", "--slate"), ("X", "--t-unknown")):
            vu = peint(page, nid)
            assert vu["onglet"] == couleur(page, nom) and vu["signe"] == couleur(page, "--on-color"), (theme, nid, vu)
            assert vu["trait"] == couleur(page, "--err" if nid == "X" else nom), (theme, nid, vu)
            assert vu["titre"] == couleur(page, "--err" if nid == "X" else "--ink"), (theme, nid, vu)
    # Un pictogramme par sorte, qui tient dans son onglet ; un nœud à peine plus large que ce qu'il écrit : le moindre bloc du
    # diagramme fait 80 points, un ID court en fait moins.
    vus = {nid: peint(page, nid) for nid in "ABGTCF"}
    assert vus["A"]["trace"] == vus["B"]["trace"] and vus["T"]["trace"] == vus["F"]["trace"]
    assert len({vus[nid]["trace"] for nid in "AGTC"}) == 4, vus
    for nid, vu in vus.items():
        assert min(vu["dessin"]) >= 0 and max(vu["dessin"]) <= 11, (nid, vu)
    larges = {nid: vu["large"] for nid, vu in vus.items()}
    assert max(larges.values()) <= 80 and larges["F"] < 80, larges
    page.locator("#palette-search").fill("propriétés d'un élément")
    tuile = page.locator(".pal-item", has=page.locator(".pal-name", has_text="Propriétés d'un élément")).first
    expect(tuile.locator("svg path")).to_have_attribute("d", page.locator('.node[data-id="A"] .aim-sign').get_attribute("d"))
    page.locator("#palette-search").fill("")


# Sur la face-avant : un panneau titré, un autre qui ne l'est pas, des onglets dont le second n'a pas de titre, une barre de
# menus, une autre qui n'en a pas encore. Dans une vue web : un panneau, des onglets, une barre de menus, une image, un bloc
# de HTML.
DECORS_VISES = [{"id": "d3", "kind": "panel", "x": 580, "y": 10, "w": 200, "h": 120, "text": "Réglages"}, {"id": "d4", "kind": "panel", "x": 580, "y": 150, "w": 200, "h": 100},
              {"id": "d5", "kind": "tabs", "x": 580, "y": 270, "w": 240, "h": 120, "pages": [{"id": "un", "title": "Mesures"}, {"id": "total"}]},
              {"id": "d6", "kind": "menu", "x": 580, "y": 410, "w": 240, "h": 30, "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir"}]}, {"id": "aide"}]},
              {"id": "d7", "kind": "menu", "x": 580, "y": 460, "w": 240, "h": 30}]
VUE_VISEE = {"window": {"w": 700, "h": 480}, "items": [
    {"id": "commandes", "kind": "panel", "x": 20, "y": 40, "w": 200, "h": 120, "text": "Commandes"},
    {"id": "vues", "kind": "tabs", "x": 240, "y": 40, "w": 300, "h": 200, "pages": [{"id": "a", "title": "A"}]},
    {"id": "barre", "kind": "menu", "x": 0, "y": 0, "w": 700, "h": 28, "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "quitter", "title": "Quitter"}]}]},
    {"id": "logo", "kind": "image", "x": 20, "y": 200, "w": 60, "h": 60}, {"id": "bloc", "kind": "html", "x": 100, "y": 200, "w": 100, "h": 60, "html": "<b>x</b>"}]}


def test_l_aspect_d_un_noeud_qui_vise_un_conteneur(app):  # noqa: F811
    """Un panneau, des onglets, une barre de menus d'une face-avant ont leur ID d'office — « Panneau1 », « Onglets1 »,
    « Menu1 » —, que le nœud qui les vise écrit, et leur pictogramme ; la liste de ce qu'on vise les fait reconnaître à
    leur titre, à ceux de leurs onglets ou de leurs menus, à défaut à ce qu'ils sont. Ceux d'une vue web ont les mêmes
    pictogrammes. Aucun ne se confond avec un autre, et tous tiennent dans l'onglet."""
    srv, page = app
    labo(srv, page, [prop("K", 300, 240, ["text"], {"decor": "d3"}), prop("O", 300, 300, ["side"], {"decor": "d5"}), prop("T", 300, 360, ["text"], {"decor": "d1"}),
                     prop("C", 480, 240, ["text"], {"decor": "d2"}), prop("M", 480, 300, ["dock"], {"decor": "d6"})], face_=LABO_FACE + DECORS_VISES)
    expect(titre(page, "O")).to_have_text("Onglets1")
    assert {nid: (peint(page, nid)["ecrit"], *signe(page, nid)) for nid in "KOM"} == {
        "K": (["Panneau1", "Texte"], "panel", "decor"), "O": (["Onglets1", "Barre d'onglets"], "tabs", "decor"), "M": (["Menu1", "Bord"], "menu", "decor")}
    titre(page, "K").click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Décor « Panneau1 »")
    assert choix(page, "ihmprop-target") == ["Texte1 : Mesure", "Cadre1 : un cadre", "Panneau1 : Réglages", "Panneau2 : un panneau", "Onglets1 : Mesures, total",
                                                "Menu1 : Fichier, aide", "Menu2 : une barre de menus"]
    inspector(page, "ihmprop-target").select_option("d5")
    expect(titre(page, "K")).to_have_text("Onglets1")
    inspector(page, "ihmprop-target").select_option("d4")
    expect(titre(page, "K")).to_have_text("Panneau2")
    expect_no_error(page)
    traces = {signe(page, nid)[0]: peint(page, nid) for nid in "KOTCM"}
    # Dans une vue web : par leur ID, celui de leur fiche.
    visent = [prop(nid, 300, 240 + 60 * k, ["=dimmed"], {"element": ident}) for k, (nid, ident) in enumerate((("K", "commandes"), ("O", "vues"), ("M", "barre"), ("I", "logo"), ("H", "bloc")))]
    labo(srv, page, visent, modele=VUE_VISEE, nom="Fenetre")
    expect(titre(page, "M")).to_have_text("barre")
    idle(page)
    assert {nid: signe(page, nid) for nid in "KOMIH"} == {"K": ("panel", "decor"), "O": ("tabs", "decor"), "M": ("menu", "decor"), "I": ("image", "decor"), "H": ("html", "decor")}
    vus = {signe(page, nid)[0]: peint(page, nid) for nid in "KOMIH"}
    assert all(vus[nom]["trace"] == traces[nom]["trace"] for nom in ("panel", "tabs", "menu"))
    traces.update(vus)
    assert len({vu["trace"] for vu in traces.values()}) == len(traces) == 7, traces
    for nom, vu in traces.items():
        assert min(vu["dessin"]) >= 0 and max(vu["dessin"]) <= 11, (nom, vu)


def onglets(page):
    """Les onglets de « Labo », dans leur ordre : leur nom, « • » pour un onglet modifié, « > » devant celui qui est affiché."""
    return page.locator('.tab[title^="Labo / "]').evaluate_all("""(l) => l.map((e) => (e.classList.contains('active') ? '>' : '') + e.querySelector('.tab-name').textContent
        + (e.querySelector('.dot-dirty') ? '•' : ''))""")


def onglet(page, nom):
    """L'onglet d'un VI de « Labo », ou celui de sa vue."""
    return page.locator(f'.tab[title="Labo / {nom}"]')


def renomme(page, ancien, nouveau):
    """Dans l'onglet de la vue, choisit un élément et change son ID dans sa fiche."""
    choisit(page, ancien)
    regle(page, "vi-id", nouveau)
    expect(inspector(page, "vi-id")).to_have_value(nouveau)


def dit_et_efface(page, texte):
    """Attend le message texte, et retire ceux qui sont affichés."""
    expect(page.locator(".toast.info").last).to_have_text(texte)
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")


def vises(srv, vi):
    """Les éléments que visent les nœuds « Propriétés » d'un VI enregistré, structures comprises."""
    with open(os.path.join(srv.workspace, "Labo", vi + ".vi.json"), encoding="utf-8") as f:
        texte = f.read()
    return re.findall(r'"element":\s*"([^"]*)"', texte)


def suivi(srv, page):
    """Le projet de deux VI qui visent l'élément « titre » de la vue : « Main », ouvert, par un nœud de la feuille et par un
    nœud dans une boucle ; « Autre », fermé. « Tiers » en vise un autre."""
    boucle = struct("B", "while", 60, 420, 320, 170, frames=[([prop("PB", 40, 30, ["text"], {"element": "titre"}), rd("rb", "v4", 40, 100)], [wire(1, ("rb", "out"), ("B", "stop"))])])
    labo(srv, page, [prop("P", 300, 300, ["text"], {"element": "titre"}), prop("Q", 480, 300, ["label"], {"element": "barre"}), boucle], modele=VUE_LABO, variables=NIVEAU,
         vis={"Autre": ([prop("A", 300, 300, ["text"], {"element": "titre"})], [], []), "Tiers": ([prop("T", 300, 300, ["label"], {"element": "barre"})], [], [])})
    expect(titre(page)).to_have_text("titre")
    expect_no_error(page)
    ouvre_la_vue(page, "Labo")
    idle(page)


def test_les_noeuds_suivent_un_element_qui_change_d_id(app):  # noqa: F811
    """Un élément de la vue web change d'ID : les nœuds « Propriétés » qui le visent suivent, dans tous les VI du projet, et
    l'on dit lesquels. Ceux des VI ouverts, structures comprises ; ceux d'un VI fermé, qui s'ouvre derrière la vue, modifié,
    sans que rien s'écrive. Un VI qui n'en vise aucun reste fermé. Le projet reste sans faute, et tout s'enregistre
    ensemble. Annuler dans la vue ramène l'ID, et les nœuds avec lui ; ni annuler ni rétablir, dans un VI, ne ramène un ID
    que la vue n'a plus. Un ID refusé ne change rien ; un élément passé devant les autres n'a pas changé d'ID."""
    srv, page = app
    suivi(srv, page)
    assert onglets(page) == ["Main", ">IHM"]
    # « titre », le premier du dessin, passe devant : chacun change de place dans la vue, aucun nœud ne bouge.
    choisit(page, "titre")
    inspector(page, "vi-front").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert onglets(page) == ["Main", ">IHM•"]
    expect(page.locator(".toast")).to_have_count(0)
    page.keyboard.press("Control+z")
    renomme(page, "titre", "entete")
    dit_et_efface(page, "« titre » devient « entete » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    assert onglets(page) == ["Main•", ">IHM•", "Autre•"]
    assert vises(srv, "Main") == ["titre", "barre", "titre"] and vises(srv, "Autre") == ["titre"]          # rien n'est écrit
    expect_no_error(page)
    # Refusés : le nœud garde sa cible.
    for refuse, dit in (("barre", "Un autre élément a déjà l'ID « barre »."), ("", "Un élément a toujours un ID.")):
        regle(page, "vi-id", refuse)
        expect(page.locator(".toast.error").last).to_have_text(dit)
        expect(inspector(page, "vi-id")).to_have_value("entete")
        page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    # Annuler, rétablir : dans la vue.
    page.keyboard.press("Control+z")
    dit_et_efface(page, "« entete » devient « titre » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    page.keyboard.press("Control+y")
    dit_et_efface(page, "« titre » devient « entete » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert vises(srv, "Main") == ["entete", "barre", "entete"] and vises(srv, "Autre") == ["entete"] and vises(srv, "Tiers") == ["barre"]
    # Dans « Main » : les titres des nœuds ; puis une modification, un autre changement d'ID, et la modification s'annule.
    open_vi(page, "Main", project="Labo")
    expect(titre(page)).to_have_text("entete")
    expect(titre(page, "PB")).to_have_text("entete")
    expect(titre(page, "Q")).to_have_text("barre")
    assert signe(page) == ("text", "decor") and signe(page, "Q") == ("element", "t-f64")
    titre(page).click()
    inspector(page, "ihmprop-0").select_option("size")
    expect(pin(page, "P", "size")).to_have_count(1)
    ouvre_la_vue(page, "Labo")
    renomme(page, "entete", "mot")
    dit_et_efface(page, "« entete » devient « mot » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    open_vi(page, "Main", project="Labo")
    expect(titre(page)).to_have_text("mot")
    page.keyboard.press("Control+z")
    expect(pin(page, "P", "text")).to_have_count(1)
    expect(titre(page)).to_have_text("mot")
    expect(titre(page, "PB")).to_have_text("mot")
    page.keyboard.press("Control+y")
    expect(pin(page, "P", "size")).to_have_count(1)
    expect(titre(page)).to_have_text("mot")
    # De même pour ce que rétablira Ctrl+Y : annulée d'abord, l'ID changé ensuite, puis refaite.
    page.keyboard.press("Control+z")
    expect(pin(page, "P", "text")).to_have_count(1)
    onglet(page, "IHM").click()
    renomme(page, "mot", "mots")
    dit_et_efface(page, "« mot » devient « mots » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    open_vi(page, "Main", project="Labo")
    page.keyboard.press("Control+y")
    expect(pin(page, "P", "size")).to_have_count(1)
    expect(titre(page)).to_have_text("mots")
    expect(titre(page, "PB")).to_have_text("mots")
    expect_no_error(page)


def test_un_element_renomme_puis_la_vue_fermee(app):  # noqa: F811
    """Deux ID donnés l'un après l'autre, plus vite que ne s'ouvre un VI fermé : ses nœuds prennent le dernier. La vue fermée
    sans l'enregistrer, ses éléments ont de nouveau l'ID de son fichier : les nœuds reviennent avec eux, et on le dit ; de
    même quand on ferme les autres onglets que celui d'un VI. Enregistrée, elle se ferme sans rien ramener. Tout fermé sans
    enregistrer : rien ne se rouvre, rien n'est écrit."""
    srv, page = app
    suivi(srv, page)
    # « Autre » se fait attendre : sa lecture, demandée par le premier ID, ne revient qu'une fois le second donné.
    retenues = []
    page.route(re.compile(r"/api/vi\?.*vi=Autre"), lambda route: route.continue_() if len(retenues) > 1 else retenues.append(route))
    with page.expect_request(re.compile(r"/api/vi\?.*vi=Autre")):
        renomme(page, "titre", "un")
    renomme(page, "un", "deux")
    assert len(retenues) == 1 and onglets(page) == ["Main•", ">IHM•"]
    retenues.append(None)                                                          # la suite passe sans attendre
    retenues[0].continue_()
    dit_et_efface(page, "« un » devient « deux » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    page.unroute_all()
    assert onglets(page) == ["Main•", ">IHM•", "Autre•"]
    open_vi(page, "Autre", project="Labo")
    expect(titre(page, "A")).to_have_text("deux")
    expect_no_error(page)

    def ferme(nom, geste):
        onglet(page, nom).click(button="right")
        page.locator(".menu > .menu-item", has_text=re.compile(f"^{geste}")).first.click()
        page.locator(".dialog button", has_text="Fermer sans enregistrer").click()
        expect(page.locator(".dialog")).to_have_count(0)

    ferme("IHM", "Fermer")
    dit_et_efface(page, "« deux » redevient « titre » : ce qui le vise dans « Main », « Autre » suit.")
    expect(titre(page, "A")).to_have_text("titre")
    open_vi(page, "Main", project="Labo")
    expect(titre(page)).to_have_text("titre")
    expect(titre(page, "PB")).to_have_text("titre")
    expect_no_error(page)
    # De nouveau ; et tout se ferme, sauf « Main ».
    ouvre_la_vue(page, "Labo")
    renomme(page, "titre", "trois")
    dit_et_efface(page, "« titre » devient « trois » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    idle(page)
    ferme("Main", "Fermer les autres")
    dit_et_efface(page, "« trois » redevient « titre » : ce qui le vise dans « Main » suit.")
    assert onglets(page) == [">Main•"]
    expect(titre(page)).to_have_text("titre")
    idle(page)
    expect_no_error(page)
    # Enregistrée, la vue se ferme sans rien demander, et les nœuds gardent l'ID nouveau : c'est celui de son fichier.
    ouvre_la_vue(page, "Labo")
    renomme(page, "titre", "quatre")
    dit_et_efface(page, "« titre » devient « quatre » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    idle(page)
    page.locator(".tab.active").click(button="middle")
    expect(page.locator(".tab")).to_have_count(2)
    open_vi(page, "Main", project="Labo")
    idle(page)
    expect(page.locator(".toast.info")).to_have_count(0)
    expect(titre(page)).to_have_text("quatre")
    assert onglets(page) == [">Main", "Autre"]
    expect_no_error(page)
    # Un dernier ID, puis tout se ferme.
    ouvre_la_vue(page, "Labo")
    renomme(page, "quatre", "cinq")
    dit_et_efface(page, "« quatre » devient « cinq » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    idle(page)
    ferme("IHM", "Tout fermer")
    idle(page)
    expect(page.locator(".tab")).to_have_count(0)
    expect(page.locator(".toast")).to_have_count(0)
    assert vises(srv, "Main") == ["quatre", "barre", "quatre"] and vises(srv, "Autre") == ["quatre"]


def test_une_globale_visee_se_montre_depuis_la_face_avant(app):  # noqa: F811
    """Sur la face-avant, l'élément d'une variable globale offre « Montrer sur le diagramme » dès qu'un nœud « Propriétés »
    de ce VI la vise, même sans accès : il mène au nœud. Le nœud supprimé, plus rien de ce diagramme ne la touche, et la
    ligne n'est plus offerte."""
    srv, page = app
    labo(srv, page, [prop("PG", 300, 300, ["label"], {"global": "g1"})], variables=NIVEAU, face_=LABO_FACE + [{"global": "g1", "x": 40, "y": 240}])
    expect(titre(page, "PG")).to_have_text("niveau")
    face(page)
    element = page.locator('.face-item[data-key="g:g1"]')
    element.click(button="right")
    choose(page, "Montrer sur le diagramme")
    expect(page.locator("#face")).to_be_hidden()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "PG")
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="PG"]')).to_have_count(0)
    face(page)
    element.click(button="right")
    expect(page.locator(".menu")).to_have_count(1)
    assert "Montrer sur le diagramme" not in lignes_du_menu(page), lignes_du_menu(page)
    page.keyboard.press("Escape")


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_une_globale_visee_tient_au_projet(app):  # noqa: F811
    """Une variable globale qu'un nœud « Propriétés » vise sert au projet comme par un accès. La fiche du VI la liste parmi
    les globales qu'il utilise. La page « Variables globales » dit quels VI la visent, et le nom d'un VI y mène à son nœud.
    Elle ne se supprime pas tant qu'un VI ouvert la vise (pour un VI enregistré que rien n'ouvre, le serveur le refuse :
    tests/test_proprietes.py). Le dernier nœud supprimé et son VI enregistré, elle se retire."""
    srv, page = app
    d = labo(srv, page, [prop("PG", 300, 300, ["label"], {"global": "g1"})], variables=NIVEAU,
             vis={"Autre": ([prop("PA", 300, 300, ["label"], {"global": "g1"})], [], [])})
    expect(titre(page, "PG")).to_have_text("niveau")
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + 60, box["y"] + 420)
    expect(page.locator(".node.selected")).to_have_count(0)
    utilisees = page.locator("#inspector .insp-pins", has_text="Variables globales utilisées").locator(".insp-pin")
    expect(utilisees.locator(".pin-name")).to_have_text(["niveau"])

    # La page des globales : qui la vise, et le chemin vers le nœud.
    usage = lambda gid: page.locator(f'#page tbody[data-global="{gid}"] .g-usage')  # noqa: E731

    def supprime(gid):
        page.locator(f'#page tbody[data-global="{gid}"] .g-delete').click()
        page.locator(".dialog button", has_text="Supprimer la variable").click()

    open_globals(page, "Labo")
    expect(usage("g1")).to_have_text("visée dans Autre, Main")
    expect(usage("g2")).to_have_text("pas encore utilisée")
    lien = usage("g1").locator("button.link", has_text="Main")
    assert lien.get_attribute("title") == "Ouvrir « Main » sur ce qui y vise les éléments de cette variable : un nœud « Propriétés », une structure d'événements"
    lien.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "PG")

    # Un VI ouvert la vise : l'éditeur refuse.
    open_globals(page, "Labo")
    supprime("g1")
    expect(page.locator(".toast.error").last).to_have_text("Cette variable globale est encore utilisée par le VI « Main ».")
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    # Son nœud supprimé, « Main » enregistré : « Autre » la vise encore. (Tant qu'aucun onglet ne l'ouvre, c'est le
    # serveur qui refuse le retrait : tests/test_proprietes.py.)
    open_vi(page, "Main", project="Labo")
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "PG")
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="PG"]')).to_have_count(0)
    save(page)
    open_globals(page, "Labo")
    expect(usage("g1")).to_have_text("visée dans Autre")
    usage("g1").locator("button.link", has_text="Autre").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Autre")
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "PA")
    open_globals(page, "Labo")
    supprime("g1")
    expect(page.locator(".toast.error").last).to_have_text("Cette variable globale est encore utilisée par le VI « Autre ».")
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    expect(page.locator('#page tbody[data-global="g1"]')).to_have_count(1)
    # Le dernier nœud supprimé, elle se retire.
    open_vi(page, "Autre", project="Labo")
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "PA")
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="PA"]')).to_have_count(0)
    save(page)
    open_globals(page, "Labo")
    expect(usage("g1")).to_have_text("pas encore utilisée")
    supprime("g1")
    expect(page.locator('#page tbody[data-global="g1"]')).to_have_count(0)
    with open(os.path.join(d, "globals.json"), encoding="utf-8") as f:
        assert [g["id"] for g in json.load(f)["variables"]] == ["g2"]


def test_demo_proprietes_dans_l_editeur(app):  # noqa: F811
    """DemoProprietes dans l'éditeur. Ses trois nœuds disent leur cible dans leur titre ; la fiche du premier montre ce
    qu'il vise et ses trois écritures ; le « ? » ouvre l'aide « Propriétés d'un élément de l'IHM ». Exécuté depuis sa
    face-avant, le VI règle son cadran : le calibre lui donne sa pleine échelle, que l'autre nœud relit ; le seuil, sa
    couleur et le texte du décor. « Quitter » finit le VI, et « Modifier » montre de nouveau la fiche."""
    srv, page = app
    activate(page, "DemoProprietes")
    open_vi(page, "Main", project="DemoProprietes")
    expect_no_error(page)
    for nid, dit in (("P1", "tension"), ("P2", "etat"), ("P3", "tension")):
        expect(titre(page, nid)).to_have_text(dit)
    assert broches(page, "P1") == ["▸=max:f64", "▸=mark:f64", "▸=color:string"] and broches(page, "P2") == ["▸=text:string"] and broches(page, "P3") == ["max:f64▸"]
    page.locator('.node[data-id="P1"] .nt-title').click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « tension »")
    expect(inspector(page, "ihmprop-sort")).to_have_value("var")
    expect(inspector(page, "ihmprop-target")).to_have_value("v4")
    for k, cle in enumerate(("max", "mark", "color")):
        expect(inspector(page, f"ihmprop-{k}")).to_have_value(cle)
        expect(inspector(page, f"ihmprop-mode-{k}")).to_have_value("write")
    aide(page, "proprietesihm", "lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément de l'IHM")

    # Depuis sa face-avant : le diagramme règle le cadran.
    face(page)
    assert montre(page, "v:v4")["echelle"] == ["0", "2", "4", "6", "8", "10"] and montre(page, "d:d3")["texte"] == "Dans la plage"
    execute(page, "En cours…")
    expect(item(page, "v5").locator("output")).to_have_text("10 V")
    item(page, "v1").locator(".fe-switch").click()                                          # le calibre de 100 V
    expect(item(page, "v5").locator("output")).to_have_text("100 V")
    expect(item(page, "v4").locator(".fe-dial-text").last).to_have_text("100")
    assert montre(page, "v:v4")["echelle"] == ["0", "20", "40", "60", "80", "100"]
    item(page, "v2").locator("input[type=range]").fill("0")                                 # le seuil à zéro : la tension est au-dessus
    decor = page.locator('.face-item[data-key="d:d3"] .fd')
    expect(decor).to_have_text("Au-dessus du seuil")
    expect(item(page, "v4").locator(".fe")).to_have_attribute("style", re.compile(r"--tc:\s*var\(--err\)"))        # rouge
    item(page, "v2").locator("input[type=range]").fill("100")                               # à cent pour cent : jamais dépassé
    expect(decor).to_have_text("Dans la plage")
    expect(item(page, "v4").locator(".fe")).to_have_attribute("style", re.compile(r"--tc:\s*var\(--t-bool\)"))     # vert
    item(page, "v3").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    assert montre(page, "v:v4")["echelle"][-1] == "100"                                     # ce qu'il a réglé reste montré
    modifier(page)
    expect(item(page, "v4").locator(".fe-dial-text").last).to_have_text("10")               # la fiche
