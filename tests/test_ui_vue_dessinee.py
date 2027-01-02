"""La vue web dessinée, à l'écran. Dans la fenêtre du programme, jouée par Chromium : la page que le programme sert dessine
le modèle de la vue — chaque élément à sa place, sous son nom —, les indicateurs suivent le programme, les commandes se
règlent, plusieurs éléments montrent la même variable, une variable locale se règle ; chaque sorte d'élément, dans les
deux sens ; les graphes et leurs courbes ; le décor (texte, cadre, image, bloc de HTML) ; la feuille de style et le script
de l'utilisateur (perso.css, perso.js) ; la fenêtre à sa taille ou à l'échelle ; la fin du diagramme, l'erreur que rien
n'attrape, le programme qui s'en va ; l'exemple DemoVueDessinee. Dans l'éditeur : l'onglet « IHM » — sa palette, son
canevas, sa fiche —, poser, lier, déplacer, redimensionner, choisir, copier, aligner, annuler, enregistrer ; la fiche d'un
élément et celle de la fenêtre ; le décor ; la vue dessinée et la page écrite à la main ; l'onglet « Erreurs », qui parle
de la vue avant qu'elle soit enregistrée ; F5 ; le canevas, qui a toutes les règles de style de la fenêtre ; l'aide.

Ce que le cœur lit, vérifie et génère d'une vue dessinée est dans tests/test_vue_dessinee.py ; la page écrite à la main,
filaire.js et « IHM du programme », dans tests/test_ui_vue_web.py.

    python3 -m pytest tests/test_ui_vue_dessinee.py
"""
import json
import os
import re
import shutil
import time

import pytest
from playwright.sync_api import expect

from harness import ROOT, Server
from test_core import cli, node, wire
from test_face_avant import TYPES, boucle, projet
from test_ihm import erreur
from test_ui import FENETRE, box_of, browser, open_vi, place, unfold  # noqa: F401
from test_ui_face_avant import RANGER, formes, lignes
from test_ui_graphes import rampes
from test_ui_ihm import voit
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_variables import const, rd, var, wr
from test_vue_dessinee import EXEMPLE, FICHIERS, MODELE
from test_vue_web import POINT_PNG, vue

# --- les vues et les programmes de ces essais ------------------------------------------------------------------------------------

# Le pupitre : la boucle de test_face_avant, dessinée. « gain » a deux éléments, « produit » aussi ; « seuil », une variable
# locale, se règle ; « total » est posé hors de la fenêtre ; le cadre, dernier du modèle, entoure les commandes.
PUPITRE = {"format": 2, "window": {"title": "Pupitre d'essai", "w": 500, "h": 380, "stop": "arrêter"}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 8, "text": "Pupitre", "size": 20},
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 60, "w": 120},
    {"id": "curseur", "kind": "slider", "var": "gain", "x": 20, "y": 120, "w": 200, "min": 0, "max": 10, "label": "gain, au curseur"},
    {"id": "pas", "kind": "slider", "var": "pas", "x": 20, "y": 180, "w": 200, "min": 0, "max": 10},
    {"id": "seuil", "kind": "field", "var": "seuil", "role": "control", "x": 20, "y": 240, "w": 120},
    {"id": "arret", "kind": "button", "var": "arrêter", "x": 20, "y": 320, "text": "Arrêter"},
    {"id": "tours", "kind": "field", "var": "tours", "x": 260, "y": 60, "w": 100},
    {"id": "produit", "kind": "field", "var": "produit", "x": 380, "y": 60, "w": 100},
    {"id": "jauge", "kind": "bar", "var": "produit", "x": 260, "y": 120, "w": 220, "max": 1000, "label": "produit, en barre"},
    {"id": "memo", "kind": "field", "var": "mémo", "x": 260, "y": 180, "w": 100},
    {"id": "point", "kind": "image", "x": 460, "y": 10, "w": 20, "h": 20, "src": "point.png", "alt": "Un point"},
    {"id": "bloc", "kind": "html", "x": 260, "y": 250, "w": 220, "h": 60, "html": '<p id="mot">Bonjour <b>vous</b></p><script>window.execute = true;</script>'},
    {"id": "loin", "kind": "field", "var": "total", "x": 900, "y": 900},
    {"id": "cadre", "kind": "frame", "x": 10, "y": 40, "w": 230, "h": 260, "text": "Réglages"},
]}
# Ce que l'utilisateur ajoute à sa vue. Son script est chargé une fois la vue dessinée : les éléments sont là, sous leur
# nom, et « filaire » aussi.
PERSO_CSS = "#tours .fe-box { color: rgb(0, 0, 255); }\n#titre .fd-text { letter-spacing: 2px; }\n"
PERSO_JS = """window.perso = { elements: document.querySelectorAll('.vue-item').length, titre: !!document.getElementById('titre'), filaire: typeof filaire.listen };
filaire.listen('tours', (v) => { document.getElementById('mot').dataset.tours = v; });
"""

# La même boucle, à l'échelle de la fenêtre, qui se ferme à la fin du diagramme.
ECHELLE = {"format": 2, "window": {"w": 500, "h": 380, "fit": "scale", "end": "close", "stop": "arrêter"}, "items": [
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 20, "w": 120},
    {"id": "pas", "kind": "slider", "var": "pas", "x": 20, "y": 100, "w": 300, "min": 0, "max": 10},
    {"id": "tours", "kind": "field", "var": "tours", "x": 260, "y": 20, "w": 100},
    {"id": "courbe", "kind": "chart", "var": "tours", "x": 20, "y": 170, "w": 300, "h": 150},
    {"id": "arret", "kind": "button", "var": "arrêter", "x": 380, "y": 320, "w": 100, "text": "Arrêter"},
]}

# Un graphe déroulant et ses deux courbes : « tours », et « produit » avec lui ; cinquante points gardés.
COURBES = {"format": 2, "window": {"w": 500, "h": 380, "stop": "arrêter"}, "items": [
    {"id": "courbe", "kind": "chart", "var": "tours", "x": 20, "y": 20, "w": 440, "h": 240, "more": ["produit"], "history": 50, "names": "les tours"},
    {"id": "arret", "kind": "button", "var": "arrêter", "x": 20, "y": 300, "text": "Arrêter"},
]}

# Des tableaux : un graphe de « courbe » et de « double », un graphe XY de « points », la liste de « courbe ».
RAMPES = {"format": 2, "window": {"w": 700, "h": 380}, "items": [
    {"id": "trace", "kind": "graph", "var": "courbe", "x": 20, "y": 20, "w": 300, "h": 200, "more": ["double"], "xLabel": "rang", "plot": "both"},
    {"id": "plan", "kind": "xy", "var": "points", "x": 340, "y": 20, "w": 200, "h": 200},
    {"id": "liste", "kind": "list", "var": "courbe", "x": 560, "y": 20, "w": 120, "h": 200},
    {"id": "n", "kind": "field", "var": "n", "x": 20, "y": 260},
]}

# Une erreur que rien n'attrape, dans une vue réglée pour se fermer à la fin.
SONDE = {"format": 2, "window": {"w": 400, "h": 200, "end": "close"}, "items": [{"id": "n", "kind": "field", "var": "n", "x": 20, "y": 20}]}


def formes_en_boucle():
    """Le VI de test_ui_face_avant qui recopie des entrées de plusieurs sortes dans des sorties, dans une boucle : jusqu'à
    « arrêter »."""
    noeuds, fils, variables = formes()
    noeuds += [rd("ra", "arreter", 40, 640), node("c5", "const.i32", 40, 700, value=5), node("at", "time.wait", 200, 700)]
    fils += [wire(900, ("ra", "out"), ("L", "stop")), wire(901, ("c5", "out"), ("at", "ms"))]
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 900, "h": 800, "tunnels": [], "frames": [{"nodes": noeuds, "wires": fils}]}
    return [L], [], variables + [var("arreter", "arrêter", "bool", "in", False)]


def vue_des_formes():
    """Un élément par variable du VI des formes, sous la forme qui lui convient : les commandes à gauche, les indicateurs à
    droite."""
    sortes = [("b", "check", "led", {"onText": "oui"}, {"color": "amber"}), ("n", "field", "field", {}, {}), ("t", "text", "text", {"lines": 3}, {}),
              ("e", "select", "field", {}, {}), ("p", "group", "group", {}, {}), ("a", "text", "list", {}, {}), ("d", "text", "text", {}, {}), ("m", "text", "text", {}, {}),
              ("c", "text", "text", {}, {})]
    items = []
    for k, (nom, commande, indicateur, reglages, lus) in enumerate(sortes):
        items += [{"id": "e" + nom, "kind": commande, "var": "e" + nom, "x": 20, "y": 20 + 170 * k, **reglages},
                  {"id": "s" + nom, "kind": indicateur, "var": "s" + nom, "x": 320, "y": 20 + 170 * k, **lus}]
    bas = 20 + 170 * len(sortes)
    items += [{"id": "lp", "kind": "list", "var": "lp", "x": 20, "y": bas}, {"id": "le", "kind": "list", "var": "le", "x": 320, "y": bas},
              {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": bas + 170, "text": "Arrêter"}]
    return {"format": 2, "window": {"w": 640, "h": bas + 230, "stop": "arreter"}, "items": items}


class Programmes:
    """Les programmes à vue dessinée de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}
        self.projets = {
            "Pupitre": lambda: ({"Main": boucle()}, None, PUPITRE, {"point.png": POINT_PNG, "perso.css": PERSO_CSS, "perso.js": PERSO_JS}),
            "Echelle": lambda: ({"Main": boucle()}, None, ECHELLE, {}),
            "Courbes": lambda: ({"Main": boucle()}, None, COURBES, {}),
            "Rampes": lambda: ({"Main": rampes()}, None, RAMPES, {}),
            "Formes": lambda: ({"Main": formes_en_boucle()}, TYPES, vue_des_formes(), {}),
            "Sonde": lambda: ({"Main": erreur()}, None, SONDE, {}),
        }

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = os.path.join(self.racine, nom)
            if nom == "DemoVueDessinee":
                shutil.copytree(EXEMPLE, d)
            else:
                vis, types, modele, fichiers = self.projets[nom]()
                vue(projet(self.racine, vis, types=types, nom=nom), modele, fichiers)
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("dessin"))


def element(page, nom):
    """La boîte d'un élément de la vue, dans la fenêtre du programme : elle porte son nom."""
    return page.locator(f"#{nom}.vue-item")


def places(page):
    """Où est chaque élément dans la zone, et sa taille quand le modèle la donne : {nom: [gauche, haut, largeur, hauteur]}."""
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#filaire-feuille > .vue-item')].map((b) =>
        [b.id, [b.offsetLeft, b.offsetTop, b.style.width ? b.offsetWidth : 0, b.style.height ? b.offsetHeight : 0]]))""")


def zone(page):
    """Le rectangle de la zone dans la fenêtre."""
    return page.locator("#filaire-zone").evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 100) / 100); }")


def sans_defilement(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight")


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_la_page_dessine_la_vue(programmes, fenetre):
    """Le programme sert la page qui dessine sa vue : sous le titre de sa fenêtre, chaque élément du modèle est à sa place,
    à sa taille, et porte son nom ; ce qui est posé hors de la fenêtre n'y est pas. La zone est à la taille de la fenêtre,
    rien ne défile. Les indicateurs suivent le programme ; une commande réglée lui parvient — un champ, une glissière sous
    le pointeur, une variable locale —, et l'autre élément de la même variable la suit aussitôt. Un cadre reste derrière ce
    qu'il entoure, même posé après. Le décor est là : le texte, le cadre et son titre, l'image du dossier de la vue, le
    bloc de HTML, dont le script ne s'exécute pas. La feuille de style et le script de l'utilisateur sont chargés une
    fois la vue dessinée : ils nomment les éléments, et « filaire ». Le bouton d'arrêt finit le diagramme : la fenêtre
    reste sur les résultats, le dit, et ne laisse plus régler les commandes. On la ferme : le programme finit."""
    i, page, _ = fenetre(programmes["Pupitre"], "--gain=3")
    expect(page).to_have_title("Pupitre d'essai")
    expect(page.locator(".vue-item")).to_have_count(13)                                     # « loin », hors de la fenêtre, n'y est pas
    assert places(page) == {"titre": [20, 8, 0, 0], "gain": [20, 60, 120, 0], "curseur": [20, 120, 200, 0], "pas": [20, 180, 200, 0], "seuil": [20, 240, 120, 0],
                            "arret": [20, 320, 120, 0], "tours": [260, 60, 100, 0], "produit": [380, 60, 100, 0], "jauge": [260, 120, 220, 0], "memo": [260, 180, 100, 0],
                            "point": [460, 10, 20, 20], "bloc": [260, 250, 220, 60], "cadre": [10, 40, 230, 260]}
    assert zone(page) == [0, 0, 500, 380] and sans_defilement(page)
    assert page.evaluate("[document.body.className, document.getElementById('filaire-zone').dataset.scale === undefined]") == ["filaire-vue", True]
    # Il vit : les indicateurs suivent, et les deux éléments d'une même sortie disent la même chose.
    expect(element(page, "tours").locator("output")).not_to_have_text("0")
    expect(element(page, "jauge").locator(".fe-readout")).not_to_have_text("0")
    assert page.evaluate("filaire.ready.then(() => filaire.variables.map((v) => `${v.name} : ${v.control ? 'commande' : 'indicateur'}`))") == [
        "gain : commande", "arrêter : commande", "pas : commande", "total : commande", "produit : indicateur", "tours : indicateur", "seuil : commande", "mémo : indicateur"]
    # Une commande et ses deux éléments : le champ réglé, la glissière suit aussitôt ; puis l'inverse, sous le pointeur.
    gain = element(page, "gain").locator("input.fe-box")
    curseur = element(page, "curseur")
    assert gain.input_value() == "3" and curseur.locator(".fe-readout").inner_text() == "3" and curseur.locator(".fe-label").inner_text() == "gain, au curseur"
    gain.fill("10")
    gain.press("Enter")
    expect(curseur.locator(".fe-readout")).to_have_text("10")
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    course = box_of(curseur.locator("input.fe-range"))
    page.mouse.click(course["x"] + course["width"] * 0.5, course["y"] + course["height"] / 2)      # le cadre, posé après, ne prend pas le clic
    expect(gain).to_have_value("5")
    voit(i, lambda p: p.valeurs.get("gain") == 5)
    expect(element(page, "produit").locator("output")).to_have_text(re.compile(r"^\d*[05]$"))        # un multiple de cinq
    course = box_of(element(page, "pas").locator("input.fe-range"))
    page.mouse.click(course["x"] + course["width"] * 0.5, course["y"] + course["height"] / 2)
    voit(i, lambda p: p.valeurs.get("pas") == 5)
    # Une variable locale, posée en commande : le diagramme la déclare en partant, la page la règle.
    seuil = element(page, "seuil").locator("input.fe-box")
    expect(seuil).to_have_value("1000000")
    seuil.fill("500000")
    seuil.press("Tab")
    voit(i, lambda p: p.valeurs.get("seuil") == 500000)
    # Le décor.
    decor = page.evaluate("""() => {
        const titre = document.querySelector('#titre .fd-text');
        const image = document.querySelector('#point img');
        return { titre: [titre.textContent, titre.style.fontSize], cadre: document.querySelector('#cadre .fd-title').textContent,
                 image: [image.getAttribute('src'), image.alt, image.complete, image.naturalWidth], bloc: document.querySelector('#bloc #mot').innerHTML,
                 script: document.querySelectorAll('#bloc script').length, execute: window.execute === undefined };
    }""")
    assert decor == {"titre": ["Pupitre", "20px"], "cadre": "Réglages", "image": ["point.png", "Un point", True, 1], "bloc": "Bonjour <b>vous</b>", "script": 1, "execute": True}
    # Ce que l'utilisateur a ajouté à sa vue.
    assert page.evaluate("""[window.perso, getComputedStyle(document.querySelector('#tours .fe-box')).color, getComputedStyle(document.querySelector('#titre .fd-text')).letterSpacing,
                             [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => l.getAttribute('href'))]""") == [
        {"elements": 13, "titre": True, "filaire": "function"}, "rgb(0, 0, 255)", "2px", ["filaire/style.css", "filaire/vue.css", "perso.css"]]
    expect(page.locator("#mot")).to_have_attribute("data-tours", re.compile(r"^\d+$"))               # son script écoute « tours »
    assert etat_de(page).count() == 0
    # Le bouton d'arrêt : le diagramme finit, la fenêtre reste et le dit.
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    expect(page).to_have_title("Pupitre d'essai — terminé")
    fin = page.evaluate("""() => ({ classes: document.body.className, inertes: [...document.querySelectorAll('.vue-item[inert]')].map((e) => e.id),
        tours: document.querySelector('#tours output').textContent, produit: document.querySelector('#produit output').textContent,
        jauge: [document.querySelector('#jauge .fe-readout').textContent, document.querySelector('#jauge .fe-fill').style.width], mot: document.getElementById('mot').dataset.tours })""")
    assert fin["classes"] == "filaire-vue ended" and fin["inertes"] == ["gain", "curseur", "pas", "seuil", "arret"], fin
    assert int(fin["tours"]) >= 3 and fin["jauge"][0] == fin["produit"] and fin["mot"] == fin["tours"], fin
    assert float(fin["jauge"][1].rstrip("%")) == pytest.approx(min(100, float(fin["produit"]) / 10), abs=0.06), fin
    assert i.tourne(0.6)
    etat_de(page).click()                                                                   # un clic l'efface
    expect(etat_de(page)).to_have_count(0)
    ferme(page)
    assert i.sortie() == 0 and f"tours = {fin['tours']}" in i.sorties


def test_la_vue_a_sa_taille_dans_une_autre_fenetre(programmes, fenetre):
    """La zone garde sa taille. Dans une fenêtre plus grande qu'elle, elle est au centre ; dans une fenêtre plus petite, en
    haut à gauche, et la fenêtre défile. Les commandes se règlent où qu'elle soit."""
    i, page, _ = fenetre(programmes["Pupitre"], largeur=900, hauteur=700)
    expect(element(page, "tours").locator("output")).not_to_have_text("0")
    assert zone(page) == [200, 160, 500, 380] and sans_defilement(page)
    assert page.evaluate("[document.body.classList.contains('fit'), document.documentElement.classList.contains('filaire-fit')]") == [False, False]
    gain = element(page, "gain").locator("input.fe-box")
    gain.fill("10")
    gain.press("Enter")
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    # Une seule dimension plus grande : centrée sur celle-là.
    page.set_viewport_size({"width": 500, "height": 600})
    assert zone(page) == [0, 110, 500, 380] and sans_defilement(page)
    # Plus petite : rien n'est coupé, la fenêtre défile.
    page.set_viewport_size({"width": 300, "height": 200})
    assert zone(page) == [0, 0, 500, 380]
    assert page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [500, 380]
    element(page, "arret").locator(".fe-key").scroll_into_view_if_needed()
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_la_vue_a_l_echelle_de_la_fenetre(programmes, fenetre):
    """« À l'échelle de la fenêtre » : la zone grandit et rétrécit avec la fenêtre, ses proportions gardées, au centre de ce
    qui reste. Les éléments sont à leur place, agrandis d'autant, et les commandes se règlent sous le pointeur ; un graphe
    se redessine avec autant de pixels qu'il en montre. Rien ne défile, ni ne peut défiler — pas même après un changement
    de taille, où Chromium garde parfois au document la hauteur d'avant. Cette vue se ferme à la fin du diagramme : la
    page ne dit pas « Programme terminé », elle ferme sa fenêtre — un onglet ordinaire, qui ne se laisse pas fermer, dit
    qu'on peut le faire."""
    i, page, _ = fenetre(programmes["Echelle"], largeur=1000, hauteur=760)
    lieu = page.locator("#filaire-zone")
    expect(lieu).to_have_attribute("data-scale", "2")
    expect(element(page, "tours").locator("output")).not_to_have_text("0")
    assert zone(page) == [0, 0, 1000, 760] and sans_defilement(page)
    assert page.evaluate("[document.body.classList.contains('fit'), document.documentElement.classList.contains('filaire-fit')]") == [True, True]
    b = box_of(element(page, "gain"))
    assert (round(b["x"]), round(b["y"]), round(b["width"])) == (40, 40, 240), b
    gain = element(page, "gain").locator("input.fe-box")
    gain.fill("10")
    gain.press("Enter")
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    course = box_of(element(page, "pas").locator("input.fe-range"))
    assert course["width"] > 400, course                                                   # elle aussi à l'échelle
    page.mouse.click(course["x"] + course["width"] * 0.5, course["y"] + course["height"] / 2)
    voit(i, lambda p: p.valeurs.get("pas") == 5)
    net = "(k) => { const c = document.querySelector('#courbe canvas.fg-base'); return c.width === Math.round(c.clientWidth * k * devicePixelRatio); }"
    page.wait_for_function(net, arg=2)
    # Chaque taille de fenêtre, plusieurs fois : la zone est où il faut, et la page ne défile pas, même si on le lui demande.
    for _ in range(4):
        for largeur, hauteur, echelle, attendu in ((1000, 570, "1.5", [125, 0, 750, 570]), (250, 380, "0.5", [0, 95, 250, 190]), (1000, 760, "2", [0, 0, 1000, 760])):
            page.set_viewport_size({"width": largeur, "height": hauteur})
            expect(lieu).to_have_attribute("data-scale", echelle)
            assert zone(page) == attendu and sans_defilement(page)
            assert page.evaluate("() => { window.scrollTo(0, 500); document.body.scrollTop = 500; return [window.scrollY, document.body.scrollTop]; }") == [0, 0]
    page.wait_for_function(net, arg=2)
    page.set_viewport_size({"width": 250, "height": 380})
    expect(lieu).to_have_attribute("data-scale", "0.5")
    course = box_of(element(page, "pas").locator("input.fe-range"))
    page.mouse.click(course["x"] + course["width"] * 0.3, course["y"] + course["height"] / 2)      # les trois dixièmes de la course : 3
    voit(i, lambda p: p.valeurs.get("pas") == 3)
    # À la taille de la zone : comme si de rien n'était.
    page.set_viewport_size({"width": 500, "height": 380})
    expect(lieu).to_have_attribute("data-scale", "1")
    assert zone(page) == [0, 0, 500, 380]
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    expect(page).to_have_title("Echelle — terminé")
    assert i.sortie() == 0


def test_les_graphes_d_une_vue(programmes, fenetre):
    """Un graphe déroulant trace chaque écriture de son indicateur, et celles d'un autre avec lui (« more ») : deux courbes,
    nommées, qui avancent, et ne gardent que l'historique réglé. Des tableaux : un graphe et ses deux courbes, un graphe
    XY, une liste. Ce diagramme-là ne dure pas : la fenêtre reste sur ses courbes, et sa commande n'est plus lue."""
    i, page, _ = fenetre(programmes["Courbes"])
    courbe = element(page, "courbe").locator(".fg")
    expect(courbe).to_have_attribute("data-points", "100", timeout=20000)                   # cinquante points par courbe, pas un de plus
    dit = courbe.evaluate("(e) => ({ sorte: e.dataset.kind, courbes: e.dataset.curves, vue: e.dataset.view.split(',').map(Number) })")
    assert dit["sorte"] == "chart" and dit["courbes"] == "2" and dit["vue"][1] - dit["vue"][0] == 50, dit
    assert element(page, "courbe").locator(".fg-key").all_inner_texts() == ["les tours", "produit"]
    # Elles avancent.
    page.wait_for_function("(x) => Number(document.querySelector('#courbe .fg').dataset.view.split(',')[0]) > x", arg=dit["vue"][0])
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    assert courbe.get_attribute("data-points") == "100"
    ferme(page)
    assert i.sortie() == 0
    # Des tableaux.
    i, page, _ = fenetre(programmes["Rampes"], "--n=20", largeur=700, hauteur=380)
    expect(etat_de(page)).to_have_text("Programme terminé")
    expect(element(page, "trace").locator(".fg")).to_have_attribute("data-points", "40")
    expect(element(page, "plan").locator(".fg")).to_have_attribute("data-points", "20")
    dits = page.evaluate("""() => Object.fromEntries(['trace', 'plan'].map((nom) => { const g = document.querySelector(`#${nom} .fg`);
        return [nom, [g.dataset.kind, g.dataset.curves, g.dataset.view, [...g.querySelectorAll('.fg-key')].map((k) => k.textContent)]]; }))""")
    assert dits == {"trace": ["graph", "2", "0,19,0,40", ["courbe", "double"]], "plan": ["xy", "1", "0,20,0,40", []]}
    liste = element(page, "liste").locator(".fe-row .fe-cell")
    assert liste.count() == 20 and liste.all_inner_texts()[:3] == ["0", "1", "2"]
    assert page.evaluate("[document.getElementById('n').inert, document.querySelector('#n input').value, document.title]") == [True, "20", "Rampes — terminé"]
    ferme(page)
    assert i.sortie() == 0


def test_chaque_sorte_d_element_dans_la_vue(programmes, fenetre):
    """Un élément par sorte de valeur, réglé dans la fenêtre et rendu par le programme : case à cocher et voyant, champ
    d'entier ramené aux bornes de son type, texte de plusieurs lignes, liste déroulante d'une énumération, groupe d'un
    cluster, saisie d'un tableau, d'un dictionnaire, d'une matrice, d'un complexe ; la liste d'un tableau de clusters et
    d'un tableau d'énumérations. Le programme reçoit chaque valeur telle qu'elle voyage."""
    i, page, _ = fenetre(programmes["Formes"], largeur=640, hauteur=700)
    expect(page.locator(".vue-item")).to_have_count(21)
    expect(element(page, "le").locator(".fe-row .fe-cell")).to_have_text(["Vert", "Bleu"])
    assert element(page, "lp").locator(".fe-row .fe-cell").all_inner_texts() == ["{x: 0, y: 1.5}", "{x: 0, y: 1.5}"]    # un tableau de clusters part des valeurs du type
    # Le booléen.
    assert element(page, "eb").locator(".fe-state").inner_text() == "faux"
    element(page, "eb").locator(".fe-check").click()
    expect(element(page, "eb").locator(".fe-state")).to_have_text("oui")
    expect(element(page, "sb").locator(".fe-led")).to_have_attribute("aria-pressed", "true")
    assert "led-amber" in element(page, "sb").locator(".fe-led").get_attribute("class")
    # L'entier de 8 bits : une saisie hors de ses bornes y est ramenée.
    n = element(page, "en").locator("input.fe-box")
    n.fill("300")
    n.press("Enter")
    assert n.input_value() == "255"
    expect(element(page, "sn").locator("output")).to_have_text("255")
    n.fill("200")
    n.press("Enter")
    expect(element(page, "sn").locator("output")).to_have_text("200")
    # Le texte, l'énumération.
    texte = element(page, "et").locator("textarea")
    texte.fill("deux\nlignes")
    texte.blur()
    expect(element(page, "st").locator("output")).to_have_text("deux\nlignes", use_inner_text=True)
    element(page, "ee").locator("select").select_option(label="Bleu")
    expect(element(page, "se").locator("output")).to_have_text("Bleu")
    # Le cluster : un groupe, un élément par champ.
    champs = element(page, "ep").locator(".fe-compact")
    assert champs.count() == 2 and champs.nth(0).locator(".fe-label").inner_text() == "x" and champs.nth(1).locator("input").input_value() == "1.5"
    champs.nth(0).locator("input").fill("-2")
    champs.nth(0).locator("input").press("Enter")
    expect(element(page, "sp").locator(".fe-compact output")).to_have_text(["-2", "1.5"])
    # Le tableau, le dictionnaire, la matrice, le complexe : leur écriture.
    for cle, saisi in (("ea", "1; 2,5; -3"), ("ed", "a = 1\nb = 2"), ("em", "1 2\n3 4"), ("ec", "1+2i")):
        saisie = element(page, cle).locator("input.fe-box, textarea.fe-box").first
        saisie.fill(saisi)
        saisie.press("Control+Enter") if saisie.evaluate("(e) => e.tagName") == "TEXTAREA" else saisie.press("Enter")
        saisie.blur()
        expect(saisie).not_to_have_class(re.compile(r"\binvalid\b"))
    expect(element(page, "sa").locator(".fe-row .fe-cell")).to_have_text(["1", "2.5", "-3"])
    expect(element(page, "sc").locator(".fe-box")).to_have_text("1+2i")
    for cle, mots in (("sd", ("a", "1", "b", "2")), ("sm", ("1", "2", "3", "4"))):
        expect(element(page, cle).locator(".fe-box")).to_contain_text(mots[-1])
        lu = element(page, cle).locator(".fe-box").inner_text()
        assert all(m in lu for m in mots), (cle, lu)
    # Ce que le programme a reçu, tel que cela voyage.
    voit(i, lambda p: p.valeurs.get("sc") == [1, 2])
    recu = {k: i.valeurs[k] for k in ("sb", "sn", "st", "se", "sp", "sa", "sd", "sm", "sc")}
    assert recu == {"sb": True, "sn": 200, "st": "deux\nlignes", "se": -2, "sp": {"f1": -2, "f2": 1.5}, "sa": [1, 2.5, -3], "sd": {"a": 1, "b": 2}, "sm": [[1, 2], [3, 4]], "sc": [1, 2]}
    element(page, "arret").locator(".fe-key").scroll_into_view_if_needed()
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_l_erreur_et_le_programme_qui_s_en_va(programmes, fenetre):
    """Une erreur que rien n'attrape arrête le diagramme : la page la montre en bas de sa fenêtre, à la place de « Programme
    terminé », et la fenêtre reste, même réglée pour se fermer à la fin ; les indicateurs gardent ce que le diagramme
    avait écrit. Un programme qui s'en va sans prévenir : la page le dit, et une commande réglée ensuite dit pourquoi
    elle ne l'est pas, sur l'élément lui-même."""
    i, page, _ = fenetre(programmes["Sonde"], largeur=400, hauteur=200)
    fin = page.evaluate("filaire.finished")
    assert fin["code"] == 1 and re.fullmatch(r"Erreur 7 : la sonde ne répond pas \(.*Main.*\)", fin["error"]), fin
    expect(page).to_have_title("Sonde — terminé")
    expect(etat_de(page)).to_have_text("Le programme s'est arrêté sur une erreur.\n" + fin["error"], use_inner_text=True)
    expect(etat_de(page)).to_have_class(re.compile(r"\berreur\b"))
    assert element(page, "n").locator("output").inner_text() == "1" and i.tourne(0.5)       # la fenêtre ne se ferme pas d'elle-même
    ferme(page)
    assert i.sortie() == 1
    # Le programme s'en va.
    i, page, _ = fenetre(programmes["Pupitre"])
    expect(element(page, "tours").locator("output")).not_to_have_text("0")
    i.tue()
    expect(etat_de(page)).to_have_text("Le programme s'est arrêté. Vous pouvez fermer cette fenêtre.", timeout=15000)
    gain = element(page, "gain").locator("input.fe-box")
    gain.fill("7")
    gain.press("Enter")
    expect(element(page, "gain")).to_have_class(re.compile(r"\brefused\b"))
    assert element(page, "gain").get_attribute("title") == "filaire : le programme ne répond plus"


def test_l_exemple_dessine_dans_sa_fenetre(programmes, fenetre):
    """DemoVueDessinee, tel qu'il est livré : le programme demande l'opérateur dans une boîte, la vue se dessine à l'échelle
    de la fenêtre, « Relever » ajoute un relevé à la liste et un point au graphe, et la feuille de style et le script de
    l'exemple (perso.css, perso.js) habillent la vue : le titre souligné, la tension en rouge hors de la tolérance.
    « Arrêter » finit l'essai : le message de fin, dans sa boîte, puis la fenêtre se ferme."""
    i, page, _ = fenetre(programmes["DemoVueDessinee"], largeur=820, hauteur=500)
    boite = page.locator("dialog.filaire-boite")
    expect(boite.locator("p")).to_have_text("Nom de l'opérateur")
    assert boite.locator("h3").inner_text() == "Banc de mesure" and boite.locator("input").input_value() == "anonyme"
    boite.locator("input").fill("Ada")
    page.keyboard.press("Enter")
    expect(page).to_have_title("Banc de mesure")
    expect(page.locator(".vue-item")).to_have_count(14)
    expect(element(page, "operateur").locator(".fe-box")).to_have_text("Ada")
    assert page.locator("#filaire-zone").get_attribute("data-scale") == "1" and zone(page) == [0, 0, 820, 500] and sans_defilement(page)
    for k in range(3):
        element(page, "relever").locator(".fe-key").click()
        expect(element(page, "releves").locator(".fe-row")).to_have_count(k + 1)
    expect(element(page, "courbe").locator(".fg")).to_have_attribute("data-points", re.compile(r"^[1-9]\d*$"))
    habille = page.evaluate("""() => ({ trait: getComputedStyle(document.querySelector('#titre .fd-text')).borderBottomStyle, hors: document.getElementById('tension').classList.contains('hors'),
        dedans: filaire.get('dans la tolérance'), rouge: getComputedStyle(document.querySelector('#tension .fe-box')).color })""")
    assert habille["trait"] == "solid" and habille["hors"] == (not habille["dedans"]) and (habille["rouge"] == "rgb(179, 38, 30)") == habille["hors"], habille
    element(page, "arreter").locator(".fe-key").click()
    expect(boite.locator("p")).to_have_text("Essai terminé : 3 relevé(s), opérateur « Ada ».")
    page.keyboard.press("Enter")
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    ferme(page)
    assert i.sortie() == 0 and i.sorties[0] == "opérateur = Ada", i.sorties


# --- dans l'éditeur : l'onglet « IHM » --------------------------------------------------------------------------------------

# Une vue dessinée encore vide, et une vue de quatre éléments : deux commandes, deux indicateurs.
VIDE = {"format": 2, "window": {"w": 640, "h": 480}, "items": []}
QUATRE = {"format": 2, "window": {"w": 640, "h": 480}, "items": [
    {"id": "gain", "kind": "field", "var": "gain", "x": 40, "y": 40},
    {"id": "pas", "kind": "slider", "var": "pas", "x": 40, "y": 120},
    {"id": "tours", "kind": "field", "var": "tours", "x": 300, "y": 40},
    {"id": "courbe", "kind": "chart", "var": "tours", "x": 300, "y": 120, "w": 300, "h": 200},
]}
PALETTE = [["button", "control", "Bouton"], ["lit", "control", "Bouton lumineux"], ["switch", "control", "Interrupteur"], ["rocker", "control", "Interrupteur à bascule"],
           ["toggle", "control", "Interrupteur à levier"], ["check", "control", "Case à cocher"], ["field", "control", "Champ"],
           ["slider", "control", "Glissière horizontale"], ["slider-v", "control", "Glissière verticale"], ["knob", "control", "Bouton rotatif"], ["text", "control", "Champ de texte"],
           ["text-file", "control", "Champ de fichier"], ["files", "control", "Explorateur de fichiers"], ["tree", "control", "Arbre"], ["table", "control", "Tableur"],
           ["led", "indicator", "Voyant"], ["field", "indicator", "Afficheur"], ["big", "indicator", "Grand afficheur"], ["seven", "indicator", "Afficheur 7 segments"],
           ["bar", "indicator", "Barre horizontale"], ["bar-v", "indicator", "Barre verticale"], ["gauge", "indicator", "Cadran"], ["tank", "indicator", "Réservoir"], ["thermo", "indicator", "Thermomètre"], ["clock", "indicator", "Horloge"], ["text", "indicator", "Afficheur de texte"], ["picture", "indicator", "Afficheur d'image"], ["web", "indicator", "Cadre web"],
           ["tree", "indicator", "Arbre"], ["list", "indicator", "Liste"], ["table", "indicator", "Tableur"], ["chart", "indicator", "Graphe déroulant"],
           ["graph", "indicator", "Graphe"], ["xy", "indicator", "Graphe XY"], ["label", "", "Texte"], ["frame", "", "Cadre"], ["image", "", "Image"], ["html", "", "Bloc HTML"],
           ["menu", "", "Barre de menus"], ["line", "", "Trait horizontal"], ["line-v", "", "Trait vertical"], ["line-end", "", "Flèche"], ["shape", "", "Rectangle"],
           ["shape-round", "", "Rectangle arrondi"], ["shape-ellipse", "", "Ellipse"], ["shape-triangle", "", "Triangle"], ["shape-raised", "", "Plaque en relief"],
           ["shape-sunken", "", "Plaque en creux"], ["frame-etched", "", "Cadre gravé"], ["panel", "", "Panneau"], ["tabs", "", "Onglets"], ["nav", "", "Barre d'écrans"], ["goto", "", "Bouton d'écran"],
           ["popup", "", "Fenêtre"], ["goto-popup", "", "Bouton de fenêtre"]]


def ouvre_la_vue(page, nom):
    """Ouvre l'onglet « IHM » d'un projet, par sa ligne dans l'arbre, et attend sa barre puis sa fiche : la fiche est
    reconstruite de façon différée, un instant après le canevas."""
    ligne = page.locator(f'.tree-row.view[data-project="{nom}"]')
    if ligne.count() == 0:
        unfold(page, nom)
    ligne.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", f"{nom} / IHM")
    expect(page.locator(".vd-bar")).to_be_visible()
    expect(page.locator("#inspector .insp-kind")).to_have_text(f"Projet « {nom} »")


def dessine_dans(srv, page, modele=VIDE, fichiers=None, nom="Compteur", vis=None, types=None):
    """Écrit dans le workspace un projet dont l'IHM est une vue web — d'office la boucle de test_face_avant —, recharge
    l'éditeur et ouvre l'onglet de la vue : rend le dossier du projet."""
    d = vue(projet(srv.workspace, vis or {"Main": boucle()}, types=types, nom=nom), modele, fichiers or {})
    page.reload()
    page.wait_for_selector(".tab.active")
    ouvre_la_vue(page, nom)
    return d


def sur_le_disque(d):
    """Le modèle de la vue, tel que l'outil l'a enregistré."""
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
        return json.load(f)


# Le canevas est un arbre à part de la page de l'éditeur (celui de « .vd-page ») : la feuille de style de la vue s'y applique,
# et à lui seul. Un localisateur de Playwright y entre de lui-même ; ce qui se lit dans la page (page.evaluate) passe par ARBRE.
ARBRE = "document.querySelector('.vd-page').shadowRoot"


def canevas(page):
    """Ce que l'onglet montre, lu en une fois : la place et la taille de chaque élément du canevas, dans l'ordre où ils sont
    dessinés ({nom: [gauche, haut, largeur, hauteur]}), ceux qui sont choisis, le titre et la sorte de la fiche, et si
    l'onglet est modifié."""
    return page.evaluate("""() => { const arbre = %s; return {
        places: Object.fromEntries([...arbre.querySelectorAll('.vd-sheet .vue-item')].map((b) => [b.dataset.key, [b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight]])),
        choisis: [...arbre.querySelectorAll('.vd-sheet .vue-item.selected')].map((b) => b.dataset.key),
        titre: document.querySelector('#inspector .insp-title')?.textContent ?? '', sorte: document.querySelector('#inspector .insp-kind')?.textContent ?? '',
        modifie: !!document.querySelector('.tab.active .dot-dirty') }; }""" % ARBRE)


def pose(page, nom):
    """Un élément du canevas."""
    return page.locator(f'.vd-sheet .vue-item[data-key="{nom}"]')


def choisit(page, nom):
    """Choisit un élément d'un clic dans son coin, et attend que la fiche soit la sienne."""
    pose(page, nom).click(position={"x": 4, "y": 4})
    expect(fiche(page, "vi-id")).to_have_value(nom)


def choisis(page):
    return page.locator(".vd-sheet .vue-item.selected").evaluate_all("(l) => l.map((b) => b.dataset.key)")


def fiche(page, cle):
    return page.locator(f'#inspector [data-key="{cle}"]')


def fiche_lue(page, *cles):
    """Ce que montrent des champs de la fiche, lus en une fois : leur valeur, la case cochée, ou leur texte."""
    return page.evaluate("""(cles) => cles.map((c) => { const e = document.querySelector(`#inspector [data-key="${c}"]`);
        return !e ? null : e.type === 'checkbox' ? e.checked : 'value' in e ? e.value : e.textContent; })""", list(cles))


def pourquoi(page, cle):
    """Ce qu'explique le « ? » d'une remarque de la fiche ; le même texte se lit au survol de la remarque."""
    return fiche(page, cle).get_attribute("title")


def familles(page):
    """Les familles de la palette d'éléments, dans leur ordre."""
    return page.locator(".vd-side .sec-name").all_inner_texts()


def choix_de(page, cle):
    """Les lignes d'une liste de la fiche."""
    return fiche(page, cle).locator("option").all_inner_texts()


def regle(page, cle, valeur):
    """Règle un champ de la fiche : une liste par la valeur de sa ligne, un texte validé en le quittant."""
    champ = fiche(page, cle)
    if champ.evaluate("(e) => e.tagName") == "SELECT":
        champ.select_option(valeur)
    else:
        champ.fill(str(valeur))
        champ.blur()


def glisse(page, x, y, dx, dy):
    """Un glisser de la souris, en plusieurs pas."""
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=5)
    page.mouse.up()


def enregistre(page):
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)


def test_l_onglet_de_la_vue_web(atelier):
    """La ligne « IHM », sous le projet, ouvre l'onglet de sa vue. À gauche, la palette : les variables du VI principal
    — leur portée, leur rôle, et combien d'éléments s'en servent —, les variables globales du projet s'il en a
    (tests/test_ui_globales_ihm.py), puis les commandes, les indicateurs, le décor, les traits et les formes, les conteneurs, de quoi changer d'écran
    (tests/test_ui_vue_ecrans.py) et ouvrir d'autres fenêtres (tests/test_ui_fenetres_editeur.py). Au milieu, la fenêtre du
    programme à sa taille, ses éléments à leur place. À droite, la fiche de la
    vue et de sa fenêtre ; un élément choisi y montre la sienne, et la barre s'applique à lui. Rien n'est modifié tant
    qu'on ne change rien, et recharger la page retrouve l'onglet."""
    srv, page, _ = atelier
    dessine_dans(srv, page, MODELE, FICHIERS)
    assert familles(page) == ["Variables du VI", "Mes éléments", "Commandes", "Indicateurs", "Décor", "Traits et formes", "Conteneurs", "Écrans et fenêtres"]
    variables = page.locator(".vd-pal[data-var]").evaluate_all("(l) => l.map((e) => [e.dataset.var, e.querySelector('.pal-name').textContent, e.querySelector('.pal-count')?.textContent ?? ''])")
    assert variables == [["gain", "gain", "1"], ["arreter", "arrêter", "1"], ["pas", "pas", ""], ["total", "total", ""], ["produit", "produit", "2"], ["tours", "tours", "2"],
                         ["seuil", "seuil", "1"], ["memo", "mémo", "1"]]
    debut = lambda nom: page.locator(f'.vd-pal[data-var="{nom}"]').get_attribute("title").split(". ")[0]  # noqa: E731
    assert [debut(nom) for nom in ("gain", "total", "tours", "seuil", "memo")] == [
        "« gain », entrée du VI (flottant (DBL)) : une commande", "« total », entrée et sortie du VI (entier (I32)) : une commande",
        "« tours », sortie du VI (entier (I32)) : un indicateur", "« seuil », variable locale (entier (I32)) : une commande", "« mémo », variable locale (entier (I32)) : un indicateur"]
    assert page.locator(".vd-pal[data-kind]").evaluate_all("(l) => l.map((e) => [e.dataset.kind, e.dataset.role, e.querySelector('.pal-name').textContent])") == PALETTE
    # Le canevas : la fenêtre du programme, à sa taille.
    assert page.evaluate("""() => { const f = document.querySelector('.vd-window'); return [f.offsetWidth, f.offsetHeight, f.style.transform, document.querySelector('.vd-tag').textContent]; }""") == [
        500, 380, "", "Fenêtre du programme, 500 × 380, à l'échelle"]
    vu = canevas(page)
    assert {nom: place[:2] for nom, place in vu["places"].items()} == {e["id"]: [e["x"], e["y"]] for e in MODELE["items"]}
    assert vu["places"]["gain"][2] == 200 and vu["places"]["courbe"][2:] == [300, 100] and vu["places"]["cadre"][2:] == [480, 330] and vu["places"]["bloc"][2:] == [140, 60], vu
    assert vu["choisis"] == [] and not vu["modifie"]
    # La fiche de la vue.
    expect(page.locator("#inspector .insp-kind")).to_have_text("Projet « Compteur »")
    assert fiche_lue(page, "vw-count", "vw-mode", "vw-title", "vw-w", "vw-h", "vw-start", "vw-fit", "vw-end", "vw-stop", "vw-files") == [
        "10 éléments, 6 liés", "", "Compteur dessiné", "500", "380", "", "scale", "", "arreter", "ihm/principale : vue.ihm.json, logo.png, perso.css, perso.js."]
    assert choix_de(page, "vw-mode") == ["Dessinée ici", "Écrite à la main (index.html)"] and choix_de(page, "vw-stop") == ["Tout s'arrête", "« arrêter » à vrai"]
    barre = lambda: page.locator(".vd-bar button[data-key]").evaluate_all("(l) => l.filter((e) => e.disabled).map((e) => e.dataset.key)")  # noqa: E731
    assert barre() == ["vd-align", "vd-front", "vd-back"]
    # Un élément choisi : sa fiche.
    choisit(page, "gain")
    vu = canevas(page)
    assert (vu["choisis"], vu["titre"], vu["sorte"], vu["modifie"]) == (["gain"], "gain", "Commande — flottant (DBL)", False)
    assert fiche_lue(page, "vi-id", "vi-var", "vi-kind", "vi-min", "vi-max", "vi-when", "vi-x", "vi-y", "vi-w", "vi-h") == ["gain", "gain", "slider", "0", "10", "input", "20", "50", "200", ""]
    assert choix_de(page, "vi-kind") == ["Champ", "Glissière", "Bouton rotatif"]
    assert choix_de(page, "vi-var") == ["(aucune)", "gain — DBL, entrée", "arrêter — TF, entrée", "pas — I32, entrée", "total — I32, entrée", "produit — DBL, sortie", "tours — I32, sortie",
                                        "seuil — I32, locale", "mémo — I32, locale"]
    assert barre() == []                                      # « Aligner » sert dès un élément : il le centre dans la fenêtre
    # Un décor.
    choisit(page, "titre")
    assert (canevas(page)["titre"], canevas(page)["sorte"]) == ("Texte", "Décor de la vue") and fiche_lue(page, "vi-text", "vi-size") == ["Compteur", "18"]
    # Recharger la page : l'onglet revient, avec la vue.
    page.reload()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Compteur / IHM")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(10)
    assert not canevas(page)["modifie"] and sur_le_disque(os.path.join(srv.workspace, "Compteur")) == MODELE


def test_poser_et_lier_des_elements(atelier):
    """Une vue vide le dit, et dit comment la remplir. Un clic sur une variable de la palette pose son élément, sous la forme
    qui lui convient, à une place libre, et le choisit ; un clic sur une forme pose un élément sans variable, qui se lie
    par sa fiche — et prend alors la forme qui convient à sa variable. Une variable ou une forme se glissent aussi sur la
    fenêtre, où on les lâche ; une variable lâchée sur un élément sans variable s'y lie, et sur un élément déjà lié en pose
    un autre. La palette compte les éléments de chaque variable. « Poser les entrées et les sorties » ajoute ceux qui
    manquent, les commandes à gauche. Ctrl+S enregistre le modèle : un élément par ligne."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page)
    feuille = page.locator(".vd-sheet")
    comptes = lambda: page.locator(".vd-pal[data-var]").evaluate_all("(l) => Object.fromEntries(l.map((e) => [e.dataset.var, e.querySelector('.pal-count')?.textContent ?? '']).filter(([, n]) => n))")  # noqa: E731
    assert page.locator(".vd-empty p").all_inner_texts() == ["La vue est vide.", "Cliquez une variable ou un élément de la palette, ou glissez-le ici."]
    assert fiche_lue(page, "vw-count") == ["0 élément"] and fiche(page, "vd-all-empty").count() == 0
    assert page.locator('.vd-empty [data-key="vd-all-empty"]').inner_text() == "Poser les entrées et les sorties du VI principal"
    # Une variable, d'un clic.
    page.locator('.vd-pal[data-var="gain"]').click()
    expect(fiche(page, "vi-id")).to_have_value("champ1")
    vu = canevas(page)
    assert vu == {"places": {"champ1": [20, 20, 150, 48]}, "choisis": ["champ1"], "titre": "gain", "sorte": "Commande — flottant (DBL)", "modifie": True}
    expect(page.locator(".vd-empty")).to_have_count(0)
    # Une forme, d'un clic : un élément sans variable.
    page.locator('.vd-pal[data-kind="led"]').click()
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    vu = canevas(page)
    assert vu["places"]["voyant1"][:2] == [20, 80] and (vu["choisis"], vu["titre"], vu["sorte"]) == (["voyant1"], "Voyant", "Indicateur — sans variable")
    assert "loose" in pose(page, "voyant1").get_attribute("class")
    assert pose(page, "voyant1").get_attribute("title") == "Cet élément n'est lié à aucune variable : glissez-en une dessus, ou choisissez-la dans sa fiche."
    assert fiche_lue(page, "vi-loose", "vi-var", "vi-kind") == ["À lier à une variable", "", "led"] and pourquoi(page, "vi-loose") == (
        "Il est dessiné, et ne fait rien : liez-le à une variable du VI principal.")
    # Le « ? » d'une remarque dit la même chose, dans une bulle ; Échap la referme, et l'élément reste choisi.
    page.locator('#inspector .insp-said:has([data-key="vi-loose"]) .ask').click()
    expect(page.locator(".ask-bubble")).to_have_text("Il est dessiné, et ne fait rien : liez-le à une variable du VI principal.")
    page.keyboard.press("Escape")
    expect(page.locator(".ask-bubble")).to_have_count(0)
    assert choisis(page) == ["voyant1"]
    assert choix_de(page, "vi-kind") == ["Voyant", "Afficheur", "Grand afficheur", "Afficheur 7 segments", "Barre", "Cadran", "Réservoir", "Thermomètre", "Horloge",
                                         "Afficheur de texte", "Afficheur d'image", "Cadre web", "Arbre", "Liste", "Tableur", "Graphe déroulant", "Graphe", "Graphe XY"]
    # Lié par sa fiche à un nombre : un voyant n'y convient pas, il devient un afficheur.
    regle(page, "vi-var", "produit")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    assert fiche_lue(page, "vi-id", "vi-var", "vi-kind") == ["voyant1", "produit", "field"]
    assert choix_de(page, "vi-kind") == ["Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Afficheur 7 segments", "Horloge", "Graphe déroulant"]
    assert "loose" not in pose(page, "voyant1").get_attribute("class") and comptes() == {"gain": "1", "produit": "1"}
    # Glissées sur la fenêtre : une variable, puis une forme.
    page.locator('.vd-pal[data-var="tours"]').drag_to(feuille, target_position={"x": 400, "y": 300})
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    assert canevas(page)["places"]["afficheur1"] == [330, 280, 150, 48] and canevas(page)["titre"] == "tours"
    page.locator('.vd-pal[data-kind="slider"]').drag_to(feuille, target_position={"x": 400, "y": 100})
    expect(fiche(page, "vi-id")).to_have_value("glissiere1")
    assert canevas(page)["places"]["glissiere1"] == [300, 80, 200, 48] and canevas(page)["sorte"] == "Commande — sans variable"
    # Une variable lâchée sur l'élément sans variable : il s'y lie, sans qu'un autre soit posé.
    page.locator('.vd-pal[data-var="pas"]').drag_to(pose(page, "glissiere1"))
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — entier (I32)")
    vu = canevas(page)
    assert list(vu["places"]) == ["champ1", "voyant1", "afficheur1", "glissiere1"] and (vu["choisis"], vu["titre"]) == (["glissiere1"], "pas") and fiche_lue(page, "vi-kind") == ["slider"]
    # Sur un élément déjà lié : il garde sa variable, et la nouvelle a son élément.
    page.locator('.vd-pal[data-var="gain"]').drag_to(pose(page, "glissiere1"))
    expect(fiche(page, "vi-id")).to_have_value("champ2")
    assert comptes() == {"gain": "2", "pas": "1", "produit": "1", "tours": "1"}
    # « Poser les entrées et les sorties » : ce qui manque, et rien de plus la seconde fois.
    page.locator('.vd-side [data-key="vd-all"]').click()
    expect(page.locator(".vd-sheet .vue-item.selected")).to_have_count(2)
    vu = canevas(page)
    assert vu["choisis"] == ["bouton1", "champ3"] and vu["places"]["bouton1"][:2] == [40, 150] and vu["places"]["champ3"][:2] == [40, 220], vu
    assert comptes() == {"gain": "2", "arreter": "1", "pas": "1", "total": "1", "produit": "1", "tours": "1"}
    page.locator('.vd-side [data-key="vd-all"]').click()
    expect(page.locator(".toast")).to_have_text("Chaque entrée et chaque sortie du VI principal a déjà son élément dans la vue.")
    assert len(canevas(page)["places"]) == 7
    # Enregistré : le modèle, un élément par ligne, chacun avec l'identifiant de sa variable.
    assert sur_le_disque(d) == VIDE
    enregistre(page)
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
        assert f.read() == """{
  "format": 2,
  "window": {"w": 640, "h": 480},
  "items": [
    {"id": "champ1", "kind": "field", "var": "gain", "x": 20, "y": 20, "design": "soft"},
    {"id": "voyant1", "kind": "field", "var": "produit", "x": 20, "y": 80, "design": "soft"},
    {"id": "afficheur1", "kind": "field", "var": "tours", "x": 330, "y": 280, "design": "soft"},
    {"id": "glissiere1", "kind": "slider", "var": "pas", "x": 300, "y": 80, "design": "soft"},
    {"id": "champ2", "kind": "field", "var": "gain", "x": 330, "y": 80, "design": "soft"},
    {"id": "bouton1", "kind": "button", "var": "arreter", "x": 40, "y": 150, "design": "soft"},
    {"id": "champ3", "kind": "field", "var": "total", "x": 40, "y": 220, "design": "soft"}
  ]
}
"""
    assert srv.post("/api/check", {"project": "Compteur", "overrides": {}})[1]["diagnostics"] == []


def test_la_palette_compte_chaque_emploi_d_une_variable(atelier):
    """Une variable sert aussi quand un graphe la trace en plus de la sienne, ou quand des onglets la lient : la palette la compte et
    l'estompe, et « Poser les entrées et les sorties » ne lui donne pas un élément de plus."""
    srv, page, _ = atelier
    onglets = {"id": "classeur", "kind": "tabs", "var": "total", "x": 20, "y": 360, "w": 300, "h": 100, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]}
    dessine_dans(srv, page, {**COURBES, "format": 6, "items": [*COURBES["items"], onglets]})
    expect(page.locator(".vd-sheet > .vue-item")).to_have_count(3)
    comptes = lambda: page.locator(".vd-pal[data-var]").evaluate_all("(l) => Object.fromEntries(l.filter((e) => e.matches('.vd-used')).map((e) => [e.dataset.var, e.querySelector('.pal-count').textContent]))")  # noqa: E731
    assert comptes() == {"arreter": "1", "total": "1", "produit": "1", "tours": "1"}
    page.locator('.vd-side [data-key="vd-all"]').click()
    expect(page.locator(".vd-sheet .vue-item.selected")).to_have_count(2)
    assert comptes() == {"gain": "1", "arreter": "1", "pas": "1", "total": "1", "produit": "1", "tours": "1"}


def test_deplacer_redimensionner_choisir(atelier):
    """Un élément se déplace à la souris, au pas de la grille, et se redimensionne par ses poignées : sa largeur, et sa
    hauteur, que seule une glissière couchée ne règle pas. Ctrl+Z annule, Ctrl+Y rétablit, et l'onglet n'est plus modifié quand on est revenu au
    modèle enregistré. Un cadre tiré sur le fond choisit ce qu'il touche, Maj+clic ajoute ou retire ; les flèches
    déplacent ce qui est choisi d'un pas de grille, d'un pixel avec Maj. Ctrl+A, Échap, Ctrl+D, Ctrl+C et Ctrl+V, Suppr.
    « Aligner », « Devant », « Derrière » ; le menu d'un élément et celui du fond."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    b = box_of(pose(page, "gain"))
    glisse(page, b["x"] + 20, b["y"] + 10, 63, 38)
    expect(pose(page, "gain")).to_have_class(re.compile(r"\bselected\b"))
    vu = canevas(page)
    assert vu["places"]["gain"] == [100, 80, 150, 48] and vu["choisis"] == ["gain"] and vu["modifie"], vu
    page.keyboard.press("Control+z")
    assert canevas(page)["places"]["gain"][:2] == [40, 40] and not canevas(page)["modifie"]
    page.keyboard.press("Control+y")
    assert canevas(page)["places"]["gain"][:2] == [100, 80] and canevas(page)["modifie"]
    page.keyboard.press("Control+z")
    # Les poignées : la largeur pour tous, la taille — le coin — pour tous, sauf une glissière couchée.
    assert {nom: pose(page, nom).locator(".face-grip").evaluate_all("(l) => l.map((g) => g.dataset.grip)") for nom in ("gain", "pas", "tours", "courbe")} == {
        "gain": ["e", "se"], "pas": ["e"], "tours": ["e", "se"], "courbe": ["e", "se"]}
    g = box_of(pose(page, "gain").locator('.face-grip[data-grip="e"]'))
    glisse(page, g["x"] + g["width"] / 2, g["y"] + g["height"] / 2, -40, 0)
    assert canevas(page)["places"]["gain"] == [40, 40, 110, 48]
    # Le coin d'un champ : tiré en travers, il ne règle que sa largeur ; tiré vers le bas, sa hauteur aussi.
    for dx, dy, taille, haut in ((30, 0, [140, 48], ""), (0, 32, [140, 80], "80")):
        g = box_of(pose(page, "gain").locator('.face-grip[data-grip="se"]'))
        glisse(page, g["x"] + g["width"] / 2, g["y"] + g["height"] / 2, dx, dy)
        assert canevas(page)["places"]["gain"] == [40, 40, *taille]
        expect(fiche(page, "vi-h")).to_have_value(haut)
    assert box_of(pose(page, "gain").locator(".fe-box"))["height"] == pytest.approx(80 - 19.8, abs=0.5)      # sa case la remplit
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    assert canevas(page)["places"]["gain"] == [40, 40, 110, 48]
    choisit(page, "courbe")
    g = box_of(pose(page, "courbe").locator('.face-grip[data-grip="se"]'))
    glisse(page, g["x"] + g["width"] / 2, g["y"] + g["height"] / 2, -40, -30)
    assert canevas(page)["places"]["courbe"] == [300, 120, 260, 170]
    expect(fiche(page, "vi-w")).to_have_value("260")                                        # la fiche suit, un instant après le canevas
    assert fiche_lue(page, "vi-w", "vi-h") == ["260", "170"]
    # Un cadre tiré sur le fond ; Maj+clic.
    f = box_of(page.locator(".vd-sheet"))
    glisse(page, f["x"] + 20, f["y"] + 20, 230, 160)
    expect(fiche(page, "vw-count")).to_have_text("2 éléments choisis")
    assert pourquoi(page, "vw-count") == "Les flèches les déplacent (avec Maj, d'un pixel), Suppr les retire."
    assert choisis(page) == ["gain", "pas"]
    pose(page, "tours").click(position={"x": 4, "y": 4}, modifiers=["Shift"])
    assert choisis(page) == ["gain", "pas", "tours"]
    pose(page, "pas").click(position={"x": 4, "y": 4}, modifiers=["Shift"])
    assert choisis(page) == ["gain", "tours"]
    # Les flèches.
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Shift+ArrowDown")
    assert {nom: place[:2] for nom, place in canevas(page)["places"].items()} == {"gain": [50, 41], "pas": [40, 120], "tours": [310, 41], "courbe": [300, 120]}
    # Tout, rien ; dupliquer, copier et coller, supprimer.
    page.keyboard.press("Control+a")
    assert choisis(page) == ["gain", "pas", "tours", "courbe"]
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert choisis(page) == []
    choisit(page, "gain")
    page.keyboard.press("Control+d")
    expect(fiche(page, "vi-id")).to_have_value("champ1")                                    # une copie, sous un nom libre, décalée
    assert canevas(page)["places"]["champ1"] == [70, 61, 110, 48] and fiche_lue(page, "vi-var") == ["gain"]
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("champ2")
    assert canevas(page)["places"]["champ2"] == [90, 81, 110, 48]
    page.keyboard.press("Delete")
    expect(pose(page, "champ2")).to_have_count(0)
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe", "champ1"] and choisis(page) == []
    # Aligner.
    page.keyboard.press("Control+a")
    page.locator('.vd-bar [data-key="vd-align"]').click()
    assert page.locator(".menu .menu-item").all_inner_texts() == RANGER
    page.locator(".menu .menu-item", has_text="À gauche").click()
    assert {place[0] for place in canevas(page)["places"].values()} == {40}
    page.keyboard.press("Control+z")
    page.keyboard.press("Escape")
    # Devant, derrière : l'ordre du modèle, le dernier dessus.
    choisit(page, "gain")
    page.locator('.vd-bar [data-key="vd-front"]').click()
    assert list(canevas(page)["places"]) == ["pas", "tours", "courbe", "champ1", "gain"]
    choisit(page, "courbe")
    page.locator('.vd-bar [data-key="vd-back"]').click()
    assert list(canevas(page)["places"]) == ["courbe", "pas", "tours", "champ1", "gain"]
    # Les menus.
    pose(page, "tours").click(button="right", position={"x": 5, "y": 5})
    assert [t.split("\n")[0] for t in page.locator(".menu > .menu-item").all_inner_texts()] == [
        "Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Afficheur 7 segments", "Horloge", "Graphe déroulant", "Dupliquer", "Copier", "Mettre devant", "Mettre derrière", "Aligner",
        "Délier de sa variable", "Garder comme élément…", "Supprimer"]
    page.locator(".menu > .menu-item", has_text="Barre").click()
    expect(fiche(page, "vi-kind")).to_have_value("bar")
    page.mouse.click(f["x"] + 500, f["y"] + 420, button="right")
    assert [t.split("\n")[0] for t in page.locator(".menu > .menu-item").all_inner_texts()] == [
        "Ajouter un texte", "Ajouter un cadre", "Ajouter un panneau", "Ajouter des onglets", "Ajouter une barre de menus", "Ajouter une image…", "Ajouter un bloc de HTML",
        "Ajouter une fenêtre", "Ajouter une fenêtre dedans", "Coller", "Tout choisir", "Poser les entrées et les sorties du VI principal", "Créer une variable…", "Ordre de tabulation"]
    page.locator(".menu > .menu-item", has_text="Ajouter un cadre").click()
    expect(fiche(page, "vi-id")).to_have_value("cadre1")
    assert canevas(page)["places"]["cadre1"] == [380, 400, 240, 160]                        # sous le pointeur, au milieu de sa largeur
    enregistre(page)
    assert sur_le_disque(d)["items"] == [
        {"id": "courbe", "kind": "chart", "var": "tours", "x": 300, "y": 120, "w": 260, "h": 170}, {"id": "pas", "kind": "slider", "var": "pas", "x": 40, "y": 120},
        {"id": "tours", "kind": "bar", "var": "tours", "x": 310, "y": 41}, {"id": "champ1", "kind": "field", "var": "gain", "x": 70, "y": 61, "w": 110},
        {"id": "gain", "kind": "field", "var": "gain", "x": 50, "y": 41, "w": 110}, {"id": "cadre1", "kind": "frame", "x": 380, "y": 400}]


EDITION = ("m-undo", "m-redo", "m-cut", "m-copy", "m-paste", "m-duplicate", "m-select-all", "m-delete", "m-view-front", "m-view-back", "m-view-align", "m-view-all")


def edition(page):
    """Déroule le menu « Édition » de la barre de menus, lit en une fois ses entrées actives, et le referme."""
    page.locator('.menu-top[data-menu="edition"]').click()
    expect(page.locator(".menu.bar")).to_be_visible()
    actives = page.locator(".menu.bar [data-key]").evaluate_all("(l) => l.filter((e) => !e.disabled).map((e) => e.dataset.key)")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    return [cle for cle in EDITION if cle in actives]


def par_le_menu(page, cle, titre="edition"):
    """Choisit une entrée de la barre de menus, et attend que le menu se soit refermé."""
    page.locator(f'.menu-top[data-menu="{titre}"]').click()
    page.locator(f'.menu.bar [data-key="{cle}"]').click()
    expect(page.locator(".menu")).to_have_count(0)


def test_le_menu_edition_agit_sur_la_vue(atelier):
    """Le menu « Édition » de la barre de menus fait sur les éléments de la vue ce que font les touches de l'onglet :
    tout sélectionner, copier, coller, dupliquer, couper, supprimer, annuler et rétablir ; « Fichier › Enregistrer »
    enregistre la vue. Sur cet onglet, il offre aussi les commandes de sa barre : mettre devant, derrière, aligner, poser
    les entrées et les sorties. Une entrée est grisée quand elle n'aurait rien à faire : rien de choisi, rien à coller,
    rien à annuler. Une page écrite à la main n'a rien à éditer. Sur un diagramme, le menu retrouve le diagramme, sans les
    commandes de la vue, et la vue n'a pas bougé."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    assert edition(page) == ["m-select-all", "m-view-all"]
    par_le_menu(page, "m-select-all")
    assert choisis(page) == ["gain", "pas", "tours", "courbe"]
    assert edition(page) == ["m-cut", "m-copy", "m-duplicate", "m-select-all", "m-delete", "m-view-front", "m-view-back", "m-view-align", "m-view-all"]
    # Aligner : un sous-menu, comme celui de la barre.
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-view-align"]').focus()
    page.keyboard.press("ArrowRight")
    assert page.locator(".menu.bar .menu.sub .menu-item").all_inner_texts() == RANGER[:6]
    page.locator('.menu.bar .menu.sub [data-key="m-view-align-left"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    assert {place[0] for place in canevas(page)["places"].values()} == {40}
    par_le_menu(page, "m-undo")
    assert {place[0] for place in canevas(page)["places"].values()} == {40, 300} and not canevas(page)["modifie"]
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    # Devant, derrière : l'ordre du modèle, le dernier dessus.
    choisit(page, "gain")
    par_le_menu(page, "m-view-front")
    assert list(canevas(page)["places"]) == ["pas", "tours", "courbe", "gain"]
    par_le_menu(page, "m-view-back")
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe"] and not canevas(page)["modifie"]
    # Copier, coller, dupliquer : une copie décalée, sous un nom libre, et c'est elle qui est choisie.
    par_le_menu(page, "m-copy")
    assert edition(page) == ["m-undo", "m-cut", "m-copy", "m-paste", "m-duplicate", "m-select-all", "m-delete", "m-view-front", "m-view-back", "m-view-align", "m-view-all"]
    assert not canevas(page)["modifie"]
    par_le_menu(page, "m-paste")
    expect(fiche(page, "vi-id")).to_have_value("champ1")
    assert canevas(page)["places"]["champ1"][:2] == [60, 60] and canevas(page)["modifie"]
    par_le_menu(page, "m-duplicate")
    expect(fiche(page, "vi-id")).to_have_value("champ2")
    assert canevas(page)["places"]["champ2"][:2] == [80, 80]
    # Couper : l'élément s'en va, et se colle ensuite.
    par_le_menu(page, "m-cut")
    expect(pose(page, "champ2")).to_have_count(0)
    assert edition(page) == ["m-undo", "m-paste", "m-select-all", "m-view-all"]
    par_le_menu(page, "m-paste")
    expect(fiche(page, "vi-id")).to_have_value("champ2")
    assert canevas(page)["places"]["champ2"][:2] == [100, 100]
    par_le_menu(page, "m-delete")
    expect(pose(page, "champ2")).to_have_count(0)
    # Annuler, rétablir.
    par_le_menu(page, "m-undo")
    expect(pose(page, "champ2")).to_have_count(1)
    assert edition(page) == ["m-undo", "m-redo", "m-paste", "m-select-all", "m-view-all"]
    par_le_menu(page, "m-redo")
    expect(pose(page, "champ2")).to_have_count(0)
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe", "champ1"]
    par_le_menu(page, "m-save", "fichier")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert [e["id"] for e in sur_le_disque(d)["items"]] == ["gain", "pas", "tours", "courbe", "champ1"]
    # Une page écrite à la main : il n'y a plus d'élément à éditer.
    regle(page, "vw-mode", "hand")
    expect(page.locator(".vd-hand")).to_be_visible()
    assert edition(page) == ["m-undo"]
    par_le_menu(page, "m-undo")
    expect(page.locator(".vd-stage")).to_be_visible()
    assert edition(page) == ["m-undo", "m-redo", "m-paste", "m-select-all", "m-view-all"]
    # « Poser les entrées et les sorties » : un élément pour chaque variable du VI principal que la vue ne montre pas.
    avant = len(canevas(page)["places"])
    par_le_menu(page, "m-view-all")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert len(canevas(page)["places"]) > avant
    par_le_menu(page, "m-undo")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe", "champ1"]
    # Sur un diagramme, le menu retrouve le diagramme ; de retour sur la vue, ce qui a été copié se colle encore.
    page.locator(".tab", has_text="Main").first.click()
    expect(page.locator(".node").first).to_be_visible()
    blocs = page.locator(".node").count()
    assert edition(page) == ["m-cut", "m-copy", "m-paste", "m-duplicate", "m-select-all", "m-delete"]
    page.locator('.menu-top[data-menu="edition"]').click()
    expect(page.locator('.menu.bar [data-key="m-select-all"]')).to_be_visible()
    assert page.locator('.menu.bar [data-key^="m-view-"]').count() == 0
    page.keyboard.press("Escape")
    par_le_menu(page, "m-select-all")
    expect(page.locator(".node.selected")).to_have_count(blocs)
    page.locator(".tab", has_text="IHM").click()
    expect(page.locator(".vd-bar")).to_be_visible()
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe", "champ1"] and choisis(page) == []
    assert edition(page) == ["m-undo", "m-redo", "m-paste", "m-select-all", "m-view-all"]


def fiche_refaite(page, geste):
    """Fait un geste qui change le modèle, et attend que la fiche ait été reconstruite d'après lui : elle l'est de façon
    différée (un minuteur sans délai : schedule, inspector.js), et une case cochée avant cela le serait dans la fiche
    d'avant. La marque dit que la fiche a été refaite, pas que ce geste l'a fait refaire : elle l'est aussi quand
    revient la vérification du geste d'avant, près de deux cents millisecondes après lui, et un geste long — un élément
    qu'on tire — la voit alors refaite avant d'avoir rien changé. D'où le minuteur de la fin, posé dans la page après le
    geste, sans délai lui non plus : il passe après celui que le geste a fait poser à la fiche."""
    page.evaluate("() => { document.querySelector('#inspector').firstElementChild.dataset.ancienne = '1'; }")
    geste()
    expect(page.locator("#inspector > [data-ancienne]")).to_have_count(0)
    page.evaluate("() => new Promise((fait) => setTimeout(fait, 0))")


def barre_inactive(page):
    """Les boutons de la barre de la vue qui ne servent pas en ce moment."""
    return page.locator(".vd-bar button[data-key]").evaluate_all("(l) => l.filter((e) => e.disabled).map((e) => e.dataset.key)")


def ouvert(note, combien=1):
    """Ce que l'explorateur de fichiers a été prié d'ouvrir. C'est un autre programme : sa trace arrive quand il a tourné."""
    limite = time.time() + 10
    while time.time() < limite and (not note.exists() or len(note.read_text().splitlines()) < combien):
        time.sleep(0.05)
    return note.read_text().splitlines() if note.exists() else []


def verifie_le_projet(srv, nom="Compteur"):
    """Ce que l'outil dit du projet tel qu'il est sur le disque : [gravité, message]."""
    return [[x["severity"], x["message"]] for x in srv.post("/api/check", {"project": nom, "overrides": {}})[1]["diagnostics"]]


def test_la_fiche_d_un_element(atelier):
    """La fiche d'un élément dit sa variable, sa forme, et les réglages de cette forme : l'action mécanique d'un bouton, avec
    ce qu'elle fait ; le rôle d'une variable locale, commande ou indicateur, que seule la vue décide ; les réglages d'un
    graphe déroulant et les autres indicateurs qu'il trace. Le nom d'un autre élément, ou un nom mal écrit, est refusé, et
    le champ revient. Changer de forme reprend la taille de la nouvelle. Le libellé, l'unité, les décimales et les bornes
    se voient sur le canevas ; ce qui n'est pas un nombre ne règle rien. La place et la taille se tapent, dans leurs
    limites ; une largeur vide rend celle d'office. « Dupliquer », « Supprimer »."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, MODELE, FICHIERS)
    # Un bouton : son ID, en tête, et à quoi il sert ; son action mécanique, et ce qu'elle fait.
    choisit(page, "arret")
    ident = fiche(page, "vi-id").locator("xpath=ancestor::*[contains(@class, 'insp-field')]").locator(".insp-label")
    assert (ident.inner_text(), ident.get_attribute("title")) == (
        "ID", "Ce qui le désigne : un nœud « Propriétés » le vise par son ID, la feuille de style et le script de la vue le nomment « #arret ». "
              "Le changer entraîne les nœuds, pas les deux textes.")
    assert fiche_lue(page, "vi-kind", "vi-action", "vi-text", "vi-role") == ["button", "latch-release", "Arrêter", None]
    assert pourquoi(page, "vi-action").startswith("Vraie quand on relâche ; revient à faux quand le diagramme l'a lue une fois. À lire dans une boucle.\n")
    assert choix_de(page, "vi-kind") == ["Bouton", "Interrupteur", "Case à cocher", "Interrupteur à bascule", "Interrupteur à levier", "Bouton lumineux"]
    assert choix_de(page, "vi-action") == ["Commutation à l'appui", "Commutation au relâchement", "Commutation jusqu'au relâchement", "Armement à l'appui", "Armement au relâchement",
                                           "Armement jusqu'au relâchement"]
    regle(page, "vi-action", "switch-press")
    expect(fiche(page, "vi-action")).to_have_attribute("title", re.compile("^Bascule quand on appuie, et reste : un interrupteur\\.\\n"))
    regle(page, "vi-text", "Stop")
    expect(pose(page, "arret")).to_contain_text("Stop")
    # Une variable locale : commande ou indicateur, au choix de la vue ; ses formes suivent, et la palette le dit.
    choisit(page, "seuil")
    assert canevas(page)["sorte"] == "Commande — entier (I32)" and fiche_lue(page, "vi-role", "vi-kind", "vi-when") == ["control", "field", "commit"]
    assert choix_de(page, "vi-role") == ["Indicateur", "Commande"] and choix_de(page, "vi-kind") == ["Champ", "Glissière", "Bouton rotatif"]
    regle(page, "vi-role", "indicator")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — entier (I32)")
    assert fiche_lue(page, "vi-role", "vi-kind", "vi-when") == ["indicator", "field", None]
    assert choix_de(page, "vi-kind") == ["Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Afficheur 7 segments", "Horloge", "Graphe déroulant"]
    assert page.locator('.vd-pal[data-var="seuil"]').get_attribute("title").startswith("« seuil », variable locale (entier (I32)) : un indicateur.")
    # Un graphe déroulant : ses réglages, et les autres indicateurs du VI qu'il peut tracer — « seuil » en est un, à présent.
    choisit(page, "courbe")
    assert fiche_lue(page, "vi-var", "vi-kind", "vi-plot", "vi-history", "vi-xMode", "vi-names", "vi-w", "vi-h") == ["memo", "chart", "line", "", "index", "", "300", "100"]
    assert fiche(page, "vi-more").locator(".insp-label").inner_text() == "Tracer aussi"
    assert fiche(page, "vi-more").locator(".insp-check").all_inner_texts() == ["produit", "tours", "seuil"]
    assert fiche_lue(page, "vi-more-produit", "vi-more-tours", "vi-more-seuil") == [True, True, False]
    fiche_refaite(page, lambda: fiche(page, "vi-more-seuil").check())
    fiche_refaite(page, lambda: fiche(page, "vi-more-produit").uncheck())
    assert fiche_lue(page, "vi-more-produit", "vi-more-tours", "vi-more-seuil") == [False, True, True]
    regle(page, "vi-history", "200")
    regle(page, "vi-xMode", "time")
    regle(page, "vi-names", "le mémo\nles tours")
    regle(page, "vi-yMin", "-5")
    regle(page, "vi-yMax", "haut")                                                         # pas un nombre : rien n'est réglé, et le champ revient
    expect(fiche(page, "vi-yMax")).to_have_value("")
    assert fiche_lue(page, "vi-history", "vi-xMode", "vi-names", "vi-yMin") == ["200", "time", "le mémo\nles tours", "-5"]
    # Le nom : celui d'un autre élément, ou un nom mal écrit, est refusé.
    choisit(page, "gain")
    assert fiche(page, "vi-role").count() == 0                                             # une entrée du VI est une commande, sans choix
    regle(page, "vi-id", "tours")
    expect(page.locator(".toast").last).to_have_text("Un autre élément a déjà l'ID « tours ».")
    expect(fiche(page, "vi-id")).to_have_value("gain")
    regle(page, "vi-id", "filaire-zone")
    expect(page.locator(".toast").last).to_have_text("Un ID : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».")
    expect(fiche(page, "vi-id")).to_have_value("gain")
    regle(page, "vi-id", "consigne")
    expect(pose(page, "consigne")).to_have_class(re.compile(r"\bselected\b"))
    assert pose(page, "gain").count() == 0 and canevas(page)["titre"] == "gain"
    # Sa forme : une glissière devient un champ, à la taille d'un champ ; ses bornes restent.
    assert canevas(page)["places"]["consigne"] == [20, 50, 200, 48]
    regle(page, "vi-kind", "field")
    expect(fiche(page, "vi-when")).to_have_value("commit")
    assert canevas(page)["places"]["consigne"] == [20, 50, 150, 48] and fiche_lue(page, "vi-min", "vi-max", "vi-w") == ["0", "10", ""]
    # Les réglages de la forme, sur le canevas.
    regle(page, "vi-label", "Consigne")
    regle(page, "vi-unit", "V")
    regle(page, "vi-digits", "2")
    regle(page, "vi-max", "7,5")
    expect(fiche(page, "vi-max")).to_have_value("7.5")
    regle(page, "vi-min", "abc")
    expect(fiche(page, "vi-min")).to_have_value("0")
    expect(pose(page, "consigne")).to_contain_text("Consigne")
    assert pose(page, "consigne").inner_text().split("\n") == ["Consigne", "▲", "▼", "V"]
    # La place et la taille, au pixel, dans leurs limites.
    regle(page, "vi-x", "33")
    regle(page, "vi-y", "-5")
    regle(page, "vi-w", "5")
    regle(page, "vi-h", "abc")
    expect(fiche(page, "vi-w")).to_have_value("10")
    expect(fiche(page, "vi-h")).to_have_value("")
    assert canevas(page)["places"]["consigne"] == [33, 0, 10, 48] and fiche_lue(page, "vi-x", "vi-y") == ["33", "0"]
    regle(page, "vi-w", "")
    expect(pose(page, "consigne")).to_have_css("width", "150px")
    regle(page, "vi-hideLabel", "1")
    expect(pose(page, "consigne")).not_to_contain_text("Consigne")
    # Dupliquer, supprimer.
    fiche(page, "vi-dup").click()
    expect(fiche(page, "vi-id")).to_have_value("champ1")
    assert canevas(page)["places"]["champ1"][:2] == [53, 20] and fiche_lue(page, "vi-var", "vi-label", "vi-unit") == ["gain", "Consigne", "V"]
    fiche(page, "vi-del").click()
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert "champ1" not in canevas(page)["places"]
    enregistre(page)
    assert sur_le_disque(d)["items"] == [
        {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Compteur", "size": 18},
        {"id": "consigne", "kind": "field", "var": "gain", "x": 33, "y": 0, "min": 0, "max": 7.5, "label": "Consigne", "unit": "V", "digits": 2, "hideLabel": True},
        {"id": "produit", "kind": "field", "var": "produit", "x": 260, "y": 50, "digits": 2}, {"id": "tours", "kind": "bar", "var": "tours", "x": 260, "y": 120, "max": 100},
        {"id": "arret", "kind": "button", "var": "arreter", "x": 20, "y": 120, "text": "Stop", "action": "switch-press"},
        {"id": "seuil", "kind": "field", "var": "seuil", "role": "indicator", "x": 20, "y": 200},
        {"id": "courbe", "kind": "chart", "var": "mémo", "x": 20, "y": 260, "w": 300, "h": 100, "more": ["tours", "seuil"], "history": 200, "xMode": "time", "names": "le mémo\nles tours",
         "yMin": -5},
        {"id": "cadre", "kind": "frame", "x": 10, "y": 40, "w": 480, "h": 330, "text": "Mesures"}, {"id": "logo", "kind": "image", "x": 440, "y": 5, "src": "logo.png", "alt": "Logo"},
        {"id": "bloc", "kind": "html", "x": 340, "y": 260, "w": 140, "h": 60, "html": "<p>Bonjour</p>"}]
    assert verifie_le_projet(srv) == []


def test_la_fenetre_de_la_vue(atelier):
    """La fiche de la vue règle la fenêtre du programme : son titre, sa taille — que le canevas prend aussitôt, et qui se
    règle aussi par la poignée de son coin —, comment elle s'ouvre, si la vue suit sa taille, ce que fait la fin du
    diagramme, ce que fait la croix. Le zoom ne change que le dessin : un glisser y compte en pixels de la fenêtre.
    « Dossier », dans la barre et dans la fiche, ouvre le dossier de la vue dans l'explorateur de fichiers."""
    srv, page, note = atelier
    d = dessine_dans(srv, page, QUATRE)
    fenetre_ = lambda: page.evaluate("""() => { const f = document.querySelector('.vd-window'), s = document.querySelector('.vd-stage');
        return [f.offsetWidth, f.offsetHeight, f.style.transform, s.offsetWidth, s.offsetHeight, document.querySelector('.vd-tag').textContent]; }""")  # noqa: E731
    assert fenetre_() == [640, 480, "", 640, 480, "Fenêtre du programme, 640 × 480"]
    assert fiche_lue(page, "vw-count", "vw-title", "vw-w", "vw-h", "vw-start", "vw-fit", "vw-end", "vw-stop") == ["4 éléments, 4 liés", "", "640", "480", "", "", "", ""]
    assert [choix_de(page, cle) for cle in ("vw-start", "vw-fit", "vw-end", "vw-stop")] == [
        ["À cette taille", "Agrandie", "Plein écran"], ["À sa taille", "À l'échelle"], ["Reste ouverte", "Se ferme"], ["Tout s'arrête", "« arrêter » à vrai"]]
    regle(page, "vw-title", "  Banc 2 ")
    regle(page, "vw-w", "905")
    regle(page, "vw-h", "12")                                                              # trop peu : quatre-vingts pixels au moins
    regle(page, "vw-start", "maximized")
    regle(page, "vw-fit", "scale")
    regle(page, "vw-end", "close")
    regle(page, "vw-stop", "arreter")
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 905 × 80, à l'échelle")
    expect(fiche(page, "vw-title")).to_have_value("Banc 2")
    expect(fiche(page, "vw-h")).to_have_value("80")
    assert fenetre_()[:5] == [905, 80, "", 905, 80]
    assert fiche_lue(page, "vw-w", "vw-start", "vw-fit", "vw-end", "vw-stop") == ["905", "maximized", "scale", "close", "arreter"]
    regle(page, "vw-w", "large")                                                           # pas un nombre : le champ revient
    expect(fiche(page, "vw-w")).to_have_value("905")
    regle(page, "vw-fit", "")
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 905 × 80")
    # Le zoom : le dessin est réduit, le modèle compte toujours en pixels de la fenêtre.
    page.locator('.vd-bar [data-key="vd-zoom"]').select_option("0.5")
    expect(page.locator(".vd-window")).to_have_attribute("style", re.compile(r"scale\(0\.5\)"))
    assert fenetre_() == [905, 80, "scale(0.5)", 453, 40, "Fenêtre du programme, 905 × 80"]
    b = box_of(pose(page, "gain"))
    assert (round(b["width"]), canevas(page)["places"]["gain"]) == (75, [40, 40, 150, 48])
    glisse(page, b["x"] + 10, b["y"] + 5, 30, 20)
    assert canevas(page)["places"]["gain"][:2] == [100, 80]
    page.locator('.vd-bar [data-key="vd-zoom"]').select_option("1")
    expect(page.locator(".vd-window")).not_to_have_attribute("style", re.compile("scale"))
    # La poignée du coin de la fenêtre, au pas de la grille.
    poignee = page.locator(".vd-window > .vd-grip")
    poignee.scroll_into_view_if_needed()
    g = box_of(poignee)
    glisse(page, g["x"] + 3, g["y"] + 3, -104, 58)
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 800 × 140")
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert fiche_lue(page, "vw-w", "vw-h") == ["800", "140"]
    # Le dossier de la vue.
    dossier = os.path.join(d, "ihm", "principale")
    page.locator('.vd-bar [data-key="vd-folder"]').click()
    assert ouvert(note) == [dossier]
    fiche(page, "vw-folder").click()
    assert ouvert(note, 2) == [dossier, dossier]
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"title": "Banc 2", "w": 800, "h": 140, "start": "maximized", "end": "close", "stop": "arreter"}
    assert verifie_le_projet(srv) == []


def test_la_vue_dessinee_ou_ecrite_a_la_main(atelier):
    """« Écrite à la main », dans la fiche de la vue : Filaire crée la page de départ dans le dossier de la vue, et le dit. Le
    canevas laisse la place à une note, la palette et la barre ne servent plus, la fiche garde les réglages de la fenêtre.
    Le modèle enregistré nomme la page, et garde les éléments. « Dessinée ici » les retrouve ; le fichier de la page reste
    dans le dossier, et l'onglet « Erreurs » dit que le programme ne le sert plus."""
    srv, page, note = atelier
    d = dessine_dans(srv, page, QUATRE)
    dossier = os.path.join(d, "ihm", "principale")
    assert barre_inactive(page) == ["vd-align", "vd-front", "vd-back"] and page.locator(".vd-hand").is_hidden()
    regle(page, "vw-mode", "hand")
    expect(page.locator(".vd-hand")).to_be_visible()
    expect(page.locator(".toast")).to_have_text("La page de départ est créée : ihm/principale/index.html. Elle s'écrit à la main, et montre toutes les variables liées.")
    assert [ligne for ligne in page.locator(".vd-hand").inner_text().split("\n") if ligne] == [
        "Page écrite à la main", "?", "ihm/principale/index.html", "Écrire la page", "Ouvrir le dossier"]
    expect(page.locator(".vd-hand .ask")).to_have_attribute("title", re.compile("^Le programme ouvre cette page dans sa fenêtre ; .* choisissez « Dessinée ici » dans la fiche"))
    assert page.locator(".vd-stage").is_hidden() and page.locator("#palette-panel").is_hidden()      # rien à y poser : l'arborescence a toute la colonne
    assert page.locator(".vd-bar [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)")[-1:] == ["vd-folder"] and canevas(page)["modifie"]
    assert page.locator('.vd-bar [data-key="vd-align"], .vd-bar [data-key="vd-tab-order"], .vd-bar [data-key="vd-zoom"]').count() == 0      # rien à y ranger
    expect(fiche(page, "vw-fit")).to_have_count(0)                                          # la fiche suit : une page écrite à la main n'a pas d'échelle
    assert page.locator("#inspector [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)") == [
        "vw-mode", "vw-kind", "vw-title", "vw-w", "vw-h", "vw-start", "vw-theme", "vw-end", "vw-stop", "vw-files", "vw-icon", "vw-folder"]   # « Fenêtre », l'icône : la fenêtre de bureau
    assert fiche_lue(page, "vw-mode", "vw-files") == ["hand", "ihm/principale : vue.ihm.json, index.html."]
    assert sorted(os.listdir(dossier)) == ["index.html", "vue.ihm.json"]
    with open(os.path.join(dossier, "index.html"), encoding="utf-8") as f:
        assert '<script src="filaire.js"></script>' in f.read()
    page.locator('.vd-hand [data-key="vd-open-folder"]').click()
    assert ouvert(note) == [dossier]
    enregistre(page)
    assert sur_le_disque(d) == {**QUATRE, "page": "index.html"}
    assert verifie_le_projet(srv) == []
    # Retour au dessin : les éléments sont là ; la page reste sur le disque, et n'est plus servie.
    regle(page, "vw-mode", "")
    expect(page.locator(".vd-stage")).to_be_visible()
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe"] and page.locator(".vd-hand").is_hidden()
    expect(fiche(page, "vw-fit")).to_have_value("")                                         # la fiche suit : l'échelle est de retour
    expect(page.locator(".vd-side")).to_be_visible()
    assert fiche_lue(page, "vw-mode", "vw-fit") == ["", ""]
    enregistre(page)
    assert sur_le_disque(d) == QUATRE and sorted(os.listdir(dossier)) == ["index.html", "vue.ihm.json"]
    pas_servie = "ihm/principale/index.html : la vue est dessinée, et le programme sert à cette adresse la page qui la dessine. Ce fichier-ci n'est pas servi."
    assert verifie_le_projet(srv) == [["warning", pas_servie]]
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.warning .diag-msg")).to_have_text(pas_servie)


def test_le_decor_de_la_vue(atelier, tmp_path):
    """Le décor ne montre aucune variable : un texte — sa taille, sa graisse, son alignement, sa couleur —, un cadre et son
    titre, une image importée dans le dossier de la vue sous un nom sans espace ni accent, un bloc de HTML. Sur le canevas,
    le bloc se voit, mais rien ne s'y exécute : ni son script ni ses gestionnaires n'y entrent, il est inerte, et la console
    n'en dit rien (ce qu'il ne peut ni charger ni atteindre : tests/test_ui_vue_style.py)."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    dossier = os.path.join(d, "ihm", "principale")
    # Un texte.
    page.locator('.vd-pal[data-kind="label"]').click()
    expect(fiche(page, "vi-id")).to_have_value("libelle1")
    vu = canevas(page)
    assert vu["places"]["libelle1"][:2] == [20, 180] and (vu["titre"], vu["sorte"]) == ("Texte", "Décor de la vue")
    assert fiche_lue(page, "vi-text", "vi-size", "vi-bold", "vi-align", "vi-color", "vi-var", "vi-kind") == ["Texte", "", "", "", "", None, None]
    assert [choix_de(page, cle) for cle in ("vi-bold", "vi-align", "vi-color")] == [["Gras", "Normal"], ["À gauche", "Centré", "À droite"],
                                                                                    ["D'office", "Vert", "Rouge", "Orange", "Bleu", "Autre…"]]
    regle(page, "vi-text", "Mesures\ndu banc")
    regle(page, "vi-size", "22")
    regle(page, "vi-bold", "0")
    regle(page, "vi-align", "center")
    regle(page, "vi-color", "#")                                        # « Autre… » : une couleur qu'on écrit
    expect(fiche(page, "vi-color-hex")).to_have_value("#808080")
    regle(page, "vi-color-hex", "#c00")
    regle(page, "vi-w", "200")
    expect(pose(page, "libelle1")).to_have_css("width", "200px")
    assert pose(page, "libelle1").locator(".fd-text").evaluate("(e) => [e.textContent, e.style.fontSize, e.style.fontWeight, e.style.textAlign, e.style.color]") == [
        "Mesures\ndu banc", "22px", "400", "center", "rgb(204, 0, 0)"]
    regle(page, "vi-color-hex", "rouge")
    expect(page.locator(".toast")).to_have_text("Une couleur s'écrit « #c00000 », ou « #c00 ».")
    expect(fiche(page, "vi-color-hex")).to_have_value("#c00")
    # Un cadre, et son titre.
    page.locator('.vd-pal[data-kind="frame"]').click()
    expect(fiche(page, "vi-id")).to_have_value("cadre1")
    assert canevas(page)["places"]["cadre1"][2:] == [240, 160] and fiche_lue(page, "vi-text") == [""]
    regle(page, "vi-text", "Réglages")
    expect(pose(page, "cadre1").locator(".fd-title")).to_have_text("Réglages")
    # Une image : posée sans fichier, puis importée.
    page.locator('.vd-pal[data-kind="image"]').click()
    expect(fiche(page, "vi-id")).to_have_value("image1")
    assert canevas(page)["places"]["image1"][2:] == [120, 80] and pose(page, "image1").inner_text() == "Image" and choix_de(page, "vi-src") == ["(aucune)"]
    source = tmp_path / "Mon logo é.png"
    source.write_bytes(bytes(POINT_PNG))
    with page.expect_file_chooser() as choix:
        fiche(page, "vi-import").click()
    choix.value.set_files(str(source))
    expect(fiche(page, "vi-src")).to_have_value("Mon-logo-e.png")
    assert choix_de(page, "vi-src") == ["(aucune)", "Mon-logo-e.png"] and sorted(os.listdir(dossier)) == ["Mon-logo-e.png", "vue.ihm.json"]
    image = pose(page, "image1").locator("img")
    expect(image).to_have_attribute("src", re.compile("^blob:"))
    expect(image).to_have_js_property("naturalWidth", 1)
    regle(page, "vi-alt", "Le logo")
    regle(page, "vi-w", "40")
    regle(page, "vi-h", "40")
    expect(pose(page, "image1")).to_have_css("height", "40px")
    assert canevas(page)["places"]["image1"][2:] == [40, 40]
    # La même image, importée depuis la fiche de la vue : un second élément, et un seul fichier.
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert fiche_lue(page, "vw-files") == ["ihm/principale : vue.ihm.json, Mon-logo-e.png."]
    with page.expect_file_chooser() as choix:
        fiche(page, "vw-image").click()
    choix.value.set_files(str(source))
    expect(fiche(page, "vi-id")).to_have_value("image2")
    assert fiche_lue(page, "vi-src") == ["Mon-logo-e.png"] and sorted(os.listdir(dossier)) == ["Mon-logo-e.png", "vue.ihm.json"]
    # Un bloc de HTML : ce qu'on y écrit se voit, et rien ne s'y exécute.
    page.locator('.vd-pal[data-kind="html"]').click()
    expect(fiche(page, "vi-id")).to_have_value("bloc1")
    assert canevas(page)["places"]["bloc1"][2:] == [240, 120] and fiche_lue(page, "vi-html") == ["<p>Bloc de <b>HTML</b></p>"]
    html = '<p style="color:#06c">Bonjour <b>vous</b></p><script>parent.document.title = "pris"</script><img src="x" alt="ici" onerror="parent.document.title = \'pris\'">'
    regle(page, "vi-html", html)
    bloc = pose(page, "bloc1").locator(".fd-html")
    expect(bloc.locator("b")).to_have_text("vous")
    expect(bloc.locator("p")).to_have_css("color", "rgb(0, 102, 204)")
    expect(bloc.locator("img")).to_have_attribute("alt", "ici")
    assert bloc.evaluate("(b) => [b.inert, b.querySelectorAll('script').length, [...b.querySelectorAll('*')].flatMap((e) => e.getAttributeNames()).sort().join()]") == [
        True, 0, "alt,data-file,style"]
    assert page.title() == "IHM — Compteur — Filaire"
    enregistre(page)
    nouveaux = sur_le_disque(d)["items"][4:]
    assert [(e["id"], e["kind"]) for e in nouveaux] == [("libelle1", "label"), ("cadre1", "frame"), ("image1", "image"), ("image2", "image"), ("bloc1", "html")]
    assert {k: v for k, v in nouveaux[0].items() if k not in ("x", "y")} == {"id": "libelle1", "kind": "label", "w": 200, "text": "Mesures\ndu banc", "size": 22, "bold": False, "align": "center",
                                                                          "color": "#c00"}
    assert nouveaux[1]["text"] == "Réglages" and "w" not in nouveaux[1] and nouveaux[4]["html"] == html                # le modèle garde le bloc tel qu'il est écrit
    assert {k: v for k, v in nouveaux[2].items() if k not in ("x", "y")} == {"id": "image1", "kind": "image", "w": 40, "h": 40, "src": "Mon-logo-e.png", "alt": "Le logo"}
    assert {k: v for k, v in nouveaux[3].items() if k not in ("x", "y")} == {"id": "image2", "kind": "image", "src": "Mon-logo-e.png"}
    assert verifie_le_projet(srv) == []


# Une vue où rien ne va : un élément dont la variable n'existe pas, une glissière sur une sortie, un voyant lié à rien. Seul
# le dernier est en ordre.
# Des commandes en deux colonnes, chacune dans son cadre, un indicateur, un bloc de HTML, et trois petits cadres en ligne :
# de quoi répartir des éléments, et numéroter ce qui prend le clavier.
COMMANDES = {"format": 2, "window": {"w": 640, "h": 480, "stop": "arrêter"}, "items": [
    {"id": "gauche", "kind": "frame", "x": 20, "y": 20, "w": 280, "h": 300, "text": "Réglages"},
    {"id": "droite", "kind": "frame", "x": 320, "y": 20, "w": 280, "h": 300, "text": "Marche"},
    {"id": "gain", "kind": "field", "var": "gain", "x": 40, "y": 50},
    {"id": "pas", "kind": "slider", "var": "pas", "x": 40, "y": 110},
    {"id": "seuil", "kind": "field", "var": "seuil", "role": "control", "x": 40, "y": 240},
    {"id": "total", "kind": "field", "var": "total", "x": 340, "y": 50},
    {"id": "tours", "kind": "field", "var": "tours", "x": 340, "y": 130},
    {"id": "arret", "kind": "button", "var": "arrêter", "x": 340, "y": 240, "text": "Arrêter"},
    {"id": "bloc", "kind": "html", "x": 40, "y": 340, "w": 200, "h": 40, "html": '<a id="lien" href="#">un lien</a>'},
    {"id": "c1", "kind": "frame", "x": 40, "y": 420, "w": 60, "h": 40},
    {"id": "c2", "kind": "frame", "x": 110, "y": 420, "w": 60, "h": 40},
    {"id": "c3", "kind": "frame", "x": 500, "y": 420, "w": 60, "h": 40},
]}


def choisit_aussi(page, *noms):
    """Ajoute des éléments à ceux qui sont choisis, d'un clic avec Maj dans leur coin, et attend que la fiche les compte."""
    for nom in noms:
        pose(page, nom).click(position={"x": 4, "y": 4}, modifiers=["Shift"])
    expect(fiche(page, "vw-count")).to_have_text(re.compile(rf"^{len(choisis(page))} éléments choisis"))


def vides(page, axe, *noms):
    """Le vide entre chaque élément et le suivant, le long d'un axe (0 : en largeur ; 1 : en hauteur)."""
    lues = canevas(page)["places"]
    return [lues[b][axe] - (lues[a][axe] + lues[a][axe + 2]) for a, b in zip(noms, noms[1:])]


def test_repartir_les_elements(atelier):
    """« Répartir en hauteur », « Répartir en largeur » : il faut trois éléments choisis ; les deux du bout restent où ils
    sont, les autres se rangent entre eux, le même vide entre deux voisins. La commande est dans la fiche de plusieurs
    éléments choisis, dans le menu « Aligner » de la barre, au menu « Édition » et dans le menu d'un élément ; à moins
    de trois, elle ne sert pas. Elle s'annule d'un coup, et ne change rien à ce qui est déjà réparti."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, COMMANDES)
    assert vides(page, 1, "gain", "pas", "seuil")[0] < 20 < vides(page, 1, "gain", "pas", "seuil")[1]       # « pas » est collé à « gain »
    # Deux éléments : rien à répartir.
    choisit(page, "gain")
    choisit_aussi(page, "pas")
    assert fiche(page, "vw-spread-v").count() == 0
    page.locator('.vd-bar [data-key="vd-align"]').click()
    assert page.locator(".menu .menu-item").evaluate_all("(l) => l.filter((e) => e.disabled).map((e) => e.textContent.trim())") == [
        "Répartir en largeur", "Répartir en hauteur", "Même hauteur"]      # une glissière couchée n'a pas de hauteur qui se règle : il n'en reste qu'un
    page.keyboard.press("Escape")
    page.locator('.menu-top[data-menu="edition"]').click()
    assert page.locator('.menu.bar [data-key^="m-view-"]').evaluate_all("(l) => l.map((e) => [e.dataset.key, e.disabled])") == [
        ["m-view-front", False], ["m-view-back", False], ["m-view-align", False], ["m-view-spread", True], ["m-view-size", False], ["m-view-tab", False], ["m-view-screens", False], ["m-view-popups", False], ["m-view-own-keep", False], ["m-view-all", False], ["m-view-new-var", False],
        ["m-view-take", False]]
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    # Trois : la fiche offre les deux sens.
    choisit_aussi(page, "seuil")
    assert [fiche(page, cle).get_attribute("aria-label") for cle in ("vw-spread-h", "vw-spread-v")] == ["Répartir en largeur", "Répartir en hauteur"]
    avant = canevas(page)["places"]
    fiche(page, "vw-spread-v").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    apres = canevas(page)["places"]
    ecarts = vides(page, 1, "gain", "pas", "seuil")
    assert abs(ecarts[0] - ecarts[1]) <= 1 and ecarts[0] > 20, ecarts
    assert apres["gain"] == avant["gain"] and apres["seuil"] == avant["seuil"] and apres["pas"][0] == avant["pas"][0] and apres["pas"][1] > avant["pas"][1]
    reparti = apres["pas"][1]
    assert choisis(page) == ["gain", "pas", "seuil"]
    page.keyboard.press("Control+z")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert canevas(page)["places"] == avant
    # Par le menu « Aligner… » de la barre.
    page.locator('.vd-bar [data-key="vd-align"]').click()
    page.locator(".menu .menu-item", has_text="Répartir en hauteur").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert canevas(page)["places"]["pas"][1] == reparti
    page.keyboard.press("Control+z")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    # Par le menu « Édition ».
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-view-spread"]').focus()
    page.keyboard.press("ArrowRight")
    assert page.locator(".menu.bar .menu.sub .menu-item").all_inner_texts() == ["Répartir en largeur", "Répartir en hauteur"]
    page.locator('.menu.bar .menu.sub [data-key="m-view-spread-v"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert canevas(page)["places"]["pas"][1] == reparti
    page.keyboard.press("Control+z")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    # Par le menu d'un des éléments choisis.
    pose(page, "pas").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item.has-sub", has_text="Aligner").click()
    assert page.locator(".menu.sub .menu-item").all_inner_texts() == RANGER
    page.locator(".menu.sub .menu-item", has_text="Répartir en hauteur").click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert canevas(page)["places"]["pas"][1] == reparti and choisis(page) == ["gain", "pas", "seuil"]
    enregistre(page)
    assert {e["id"]: e["y"] for e in sur_le_disque(d)["items"] if e["id"] in ("gain", "pas", "seuil")} == {"gain": 50, "pas": reparti, "seuil": 240}
    # Déjà répartis : rien ne change.
    fiche(page, "vw-spread-v").click()
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert not canevas(page)["modifie"] and canevas(page)["places"]["pas"][1] == reparti
    # En largeur : trois cadres, celui du milieu se range à égale distance des deux autres.
    choisit(page, "c1")
    choisit_aussi(page, "c3", "c2")
    fiche(page, "vw-spread-h").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert {nom: canevas(page)["places"][nom][:2] for nom in ("c1", "c2", "c3")} == {"c1": [40, 420], "c2": [270, 420], "c3": [500, 420]}
    assert vides(page, 0, "c1", "c2", "c3") == [170, 170]


def test_centrer_et_donner_la_meme_taille(atelier):
    """« Centrer en X », « Centrer en Y » : les éléments choisis se rangent l'un sous l'autre, ou côte à côte, leurs centres
    sur l'axe de ce qui les entoure. « Même largeur », « Même hauteur » : ils prennent la plus grande des leurs — la
    hauteur, ceux-là seuls dont elle se règle : tous, sauf une glissière couchée. Un seul élément choisi se centre dans la
    fenêtre, et ne s'aligne sur aucun de ses bords. Les gestes sont dans le menu « Aligner… » de la barre, dans la fiche
    de plusieurs éléments choisis, au menu « Édition » et dans le menu d'un élément ; chacun s'annule d'un coup, et ne
    change rien — pas même l'onglet — quand tout est déjà rangé."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, COMMANDES)                                 # sa fenêtre : 640 × 480
    depart = canevas(page)["places"]
    actives = lambda ou=".menu": [ligne[:2] for ligne in lignes(page, ou) if not ligne[2]]  # noqa: E731
    centres = [["Centrer en X dans la fenêtre"], ["Centrer en Y dans la fenêtre"]]
    # Un seul élément : « Aligner… » sert encore, pour le centrer dans la fenêtre.
    choisit(page, "arret")
    assert barre_inactive(page) == []
    _, _, w, h = depart["arret"]
    page.locator('.vd-bar [data-key="vd-align"]').click()
    assert [ligne[1] for ligne in lignes(page)] == RANGER[:1] + ["Centrer en X dans la fenêtre"] + RANGER[2:4] + ["Centrer en Y dans la fenêtre"] + RANGER[5:]
    assert actives() == [["vd-align-center", "Centrer en X dans la fenêtre"], ["vd-align-middle", "Centrer en Y dans la fenêtre"]]
    page.locator('.menu [data-key="vd-align-center"]').click()
    expect(pose(page, "arret")).to_have_css("left", f"{(640 - w + 1) // 2}px")
    assert canevas(page)["modifie"] and canevas(page)["places"]["arret"][1] == depart["arret"][1]
    # Au menu « Édition » : « Aligner » s'ouvre pour lui ; ni « Répartir » ni « Même taille ».
    page.locator('.menu-top[data-menu="edition"]').click()
    assert page.locator('.menu.bar [data-key^="m-view-"]').evaluate_all("(l) => l.filter((e) => e.disabled).map((e) => e.dataset.key)") == ["m-view-spread", "m-view-size"]
    page.locator('.menu.bar [data-key="m-view-align"]').focus()
    page.keyboard.press("ArrowRight")
    assert [ligne[1:] for ligne in actives(".menu.bar .menu.sub")] == centres
    page.locator('.menu.bar .menu.sub [data-key="m-view-align-middle"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(pose(page, "arret")).to_have_css("top", f"{(480 - h + 1) // 2}px")
    # Dans le menu de l'élément : les deux mêmes lignes.
    pose(page, "arret").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item.has-sub", has_text="Aligner").click()
    assert [ligne[1:] for ligne in actives(".menu.sub")] == centres
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    # Déjà au centre : rien ne change. Deux annulations le ramènent d'où il venait, et l'onglet n'est plus modifié.
    page.locator('.vd-bar [data-key="vd-align"]').click()
    page.locator('.menu [data-key="vd-align-center"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(pose(page, "arret")).to_have_css("top", f"{depart['arret'][1]}px")
    page.keyboard.press("Control+z")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert canevas(page)["places"] == depart

    # Trois éléments, par la fiche : six repères, répartir, la même largeur, la même hauteur.
    choisit_aussi(page, "total", "tours")
    assert page.locator("#inspector button[data-key]").evaluate_all("(l) => l.map((e) => [e.dataset.key, e.ariaLabel || e.textContent])") == [
        ["vw-align-left", "À gauche"], ["vw-align-center", "Centrer en X"], ["vw-align-right", "À droite"], ["vw-align-top", "En haut"], ["vw-align-middle", "Centrer en Y"],
        ["vw-align-bottom", "En bas"], ["vw-spread-h", "Répartir en largeur"], ["vw-spread-v", "Répartir en hauteur"], ["vw-size-w", "Même largeur"], ["vw-size-h", "Même hauteur"],
        ["vw-own-keep", "Garder comme élément…"], ["vw-design-ink", "Encre"], ["vw-design-soft", "Moderne"], ["vw-design-relief", "Relief"], ["vw-design-desk", "Pupitre"], ["vw-design-neon", "Néon"], ["vw-remove", "Supprimer"]]
    # Centrer en X : le plus large ne bouge pas, le bouton vient sous lui, centre sur centre.
    assert [depart[nom][2] for nom in ("total", "tours", "arret")] == [150, 150, 120]
    fiche(page, "vw-align-center").click()
    expect(pose(page, "arret")).to_have_css("left", "355px")                 # 340 + (150 - 120) / 2
    vu = canevas(page)["places"]
    assert {nom: p for nom, p in vu.items() if nom != "arret"} == {nom: p for nom, p in depart.items() if nom != "arret"} and vu["arret"][1:] == depart["arret"][1:]
    assert choisis(page) == ["total", "tours", "arret"]
    # Déplacer ce qu'on vient de ranger le garde rangé : le bouton qu'on tire vient sur la grille (355 + 20 : 380), et les
    # deux autres le suivent du même pas (340 + 25), au lieu de revenir chacun à la grille de son côté — leurs centres
    # restent sur une même verticale. Les flèches, de même, ne ramènent personne à la grille.
    b = box_of(pose(page, "arret"))
    glisse(page, b["x"] + 6, b["y"] + 6, 20, 0)
    expect(pose(page, "arret")).to_have_css("left", "380px")
    vu = canevas(page)["places"]
    assert {nom: vu[nom][:2] for nom in ("total", "tours", "arret")} == {"total": [365, depart["total"][1]], "tours": [365, depart["tours"][1]], "arret": [380, depart["arret"][1]]}
    assert len({vu[nom][0] + vu[nom][2] / 2 for nom in ("total", "tours", "arret")}) == 1 and choisis(page) == ["total", "tours", "arret"]
    page.keyboard.press("ArrowLeft")
    expect(pose(page, "arret")).to_have_css("left", "370px")
    assert [canevas(page)["places"][nom][0] for nom in ("total", "tours")] == [355, 355]
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    expect(pose(page, "arret")).to_have_css("left", "355px")
    assert canevas(page)["places"] == vu | {nom: [p[0] - 25] + p[1:] for nom, p in vu.items() if nom in ("total", "tours", "arret")}
    # Même largeur : celle du plus large.
    fiche(page, "vw-size-w").click()
    expect(pose(page, "arret")).to_have_css("width", "150px")
    assert canevas(page)["places"]["arret"][:2] == [355, depart["arret"][1]]           # la taille seule : il reste où il était
    fiche(page, "vw-align-left").click()
    expect(pose(page, "arret")).to_have_css("left", "340px")
    # Centrer en Y, par le menu d'un des éléments : les trois sur une même horizontale, celle du milieu de ce qui les entoure.
    haut, bas = depart["total"][1], depart["arret"][1] + depart["arret"][3]
    pose(page, "tours").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item.has-sub", has_text="Aligner").click()
    assert [ligne[1] for ligne in lignes(page, ".menu.sub")] == RANGER and [ligne[0] for ligne in lignes(page, ".menu.sub") if ligne[2]] == []
    page.locator('.menu.sub [data-key="vc-align-middle"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    for nom in ("total", "tours", "arret"):
        expect(pose(page, nom)).to_have_css("top", f"{(haut + bas - depart[nom][3] + 1) // 2}px")
    page.keyboard.press("Control+z")
    expect(pose(page, "total")).to_have_css("top", f"{haut}px")
    enregistre(page)
    assert {e["id"]: [e.get(k) for k in ("x", "y", "w", "h")] for e in sur_le_disque(d)["items"] if e["id"] in ("total", "tours", "arret")} == {
        "total": [340, 50, None, None], "tours": [340, 130, None, None], "arret": [340, 240, 150, None]}
    # Déjà de la même largeur : le geste ne change rien, l'onglet reste enregistré.
    fiche(page, "vw-size-w").click()
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert not canevas(page)["modifie"]

    # Même hauteur : un grand cadre, un petit, et une glissière couchée. Le petit cadre prend la hauteur du grand ; la
    # glissière garde la sienne.
    choisit(page, "gauche")
    choisit_aussi(page, "c1", "pas")
    expect(fiche(page, "vw-size-h")).to_have_attribute("aria-label", "Même hauteur")
    page.locator('.vd-bar [data-key="vd-align"]').click()
    assert [ligne[0] for ligne in lignes(page) if ligne[2]] == []
    page.locator('.menu [data-key="vd-size-h"]').click()
    expect(pose(page, "c1")).to_have_css("height", "300px")
    vu = canevas(page)["places"]
    assert vu["c1"] == [40, 420, 60, 300] and vu["pas"] == depart["pas"] and vu["gauche"] == depart["gauche"]
    # Au menu « Édition » : « Même taille ».
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-view-size"]').focus()
    page.keyboard.press("ArrowRight")
    assert page.locator(".menu.bar .menu.sub .menu-item").all_inner_texts() == RANGER[8:]
    page.locator('.menu.bar .menu.sub [data-key="m-view-size-w"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    for nom in ("c1", "pas"):
        expect(pose(page, nom)).to_have_css("width", "280px")
    enregistre(page)
    assert {e["id"]: [e.get(k) for k in ("x", "y", "w", "h")] for e in sur_le_disque(d)["items"] if e["id"] in ("gauche", "c1", "pas")} == {
        "gauche": [20, 20, 280, 300], "c1": [40, 420, 280, 300], "pas": [40, 110, 280, None]}


def rangs(page):
    """Les pastilles de l'ordre de tabulation, sur le canevas : {nom: rang, ou « · » pour un élément qui n'en a pas}."""
    return page.evaluate("""() => Object.fromEntries([...%s.querySelectorAll('.vd-sheet .vue-item')].filter((b) => b.querySelector(':scope > .vd-rank'))
        .map((b) => [b.dataset.key, b.querySelector(':scope > .vd-rank').textContent]))""" % ARBRE)


def rangs_du_modele(d):
    return {e["id"]: e["tab"] for e in sur_le_disque(d)["items"] if "tab" in e}


def ordre_de_tab(srv, page):
    """L'ordre où la touche Tab parcourt la page de la vue, jouée par l'aperçu : le nom de l'élément qui a le clavier à chaque
    appui, jusqu'à ce qu'il en sorte."""
    page.locator(".vd-tabs .tb", has_text=re.compile("^Aperçu$")).click()
    expect(page.locator(".vp-log li", has_text="La page s'est présentée au programme.")).to_have_count(1)
    vue = page.locator('[data-key="vp-frame"]').element_handle().content_frame()
    # Le clavier entre dans la page sans qu'on y ait cliqué : la touche Tab part alors du début, comme dans une fenêtre
    # qui vient de s'ouvrir. Après un clic, le navigateur repartirait de l'endroit cliqué.
    page.locator('[data-key="vp-frame"]').focus()
    parcours = []
    for _ in range(12):
        page.keyboard.press("Tab")
        nom = vue.evaluate("() => { const e = document.activeElement; return e && e.closest('.vue-item') ? e.closest('.vue-item').id : ''; }")
        if not nom:
            break
        if not parcours or parcours[-1] != nom:
            parcours.append(nom)
    page.locator(".vd-tabs .tb", has_text=re.compile("^Dessin$")).click()
    expect(page.locator(".vd-stage")).to_be_visible()
    return parcours


def test_l_ordre_de_tabulation(atelier):
    """Dans la fenêtre du programme, la touche Tab parcourt ce qui prend le clavier — les commandes, un bloc de HTML — dans
    l'ordre du dessin, sauf si des rangs disent autrement : ceux qui en ont d'abord, du plus petit au plus grand, puis
    les autres. « Tabulation », dans la barre, les donne au clic : chaque élément montre sa pastille, le premier clic
    repart de un, recliquer un élément numéroté repart de lui, Échap ou un clic sur le fond finit. Le menu « Édition »
    numérote aussi d'après la position — de haut en bas, de gauche à droite, un cadre après l'autre —, ou retire tous les
    rangs. Le rang d'un élément est dans sa fiche ; un indicateur n'en a pas."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, COMMANDES)
    assert ordre_de_tab(srv, page) == ["gain", "pas", "seuil", "total", "arret", "bloc"]                # sans rang : l'ordre du dessin
    # « Ordre de tabulation » : les pastilles, et un clic par élément.
    bouton = page.locator('.vd-bar [data-key="vd-tab-order"]')
    assert (bouton.get_attribute("aria-label"), bouton.get_attribute("aria-pressed")) == ("Ordre de tabulation", "false") and rangs(page) == {}
    bouton.click()
    expect(bouton).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".toast")).to_have_text(
        "Ordre de tabulation : cliquez les commandes dans l'ordre où la touche Tab doit les parcourir dans la fenêtre. Échap, ou un clic sur le fond, pour finir.")
    assert rangs(page) == {"gain": "·", "pas": "·", "seuil": "·", "total": "·", "arret": "·", "bloc": "·"}
    assert page.evaluate("%s.querySelector('.vd-sheet').classList.contains('tabbing')" % ARBRE) and "Ordre de tabulation" in page.locator(".vd-tag").inner_text()
    for nom in ("arret", "total", "seuil"):
        pose(page, nom).click(position={"x": 4, "y": 4})
    assert rangs(page) == {"gain": "·", "pas": "·", "seuil": "3", "total": "2", "arret": "1", "bloc": "·"} and choisis(page) == []
    pose(page, "tours").click(position={"x": 4, "y": 4})                                               # un indicateur ne prend pas le clavier
    assert rangs(page)["seuil"] == "3" and "tours" not in rangs(page)
    # Recliquer « total » : la suite repart de lui.
    pose(page, "total").click(position={"x": 4, "y": 4})
    assert rangs(page) == {"gain": "·", "pas": "·", "seuil": "·", "total": "2", "arret": "1", "bloc": "·"}
    pose(page, "bloc").click(position={"x": 4, "y": 4})
    assert rangs(page)["bloc"] == "3"
    page.keyboard.press("Escape")
    expect(bouton).to_have_attribute("aria-pressed", "false")
    assert rangs(page) == {} and canevas(page)["modifie"]
    enregistre(page)
    assert rangs_du_modele(d) == {"arret": 1, "total": 2, "bloc": 3}
    assert ordre_de_tab(srv, page) == ["arret", "total", "bloc", "gain", "pas", "seuil"]
    # Le rang dans la fiche : on le lit, on le change, on le retire.
    choisit(page, "total")
    assert fiche_lue(page, "vi-tab") == ["2"]
    fiche_refaite(page, lambda: regle(page, "vi-tab", 9))
    assert fiche_lue(page, "vi-tab") == ["9"]
    fiche_refaite(page, lambda: regle(page, "vi-tab", ""))
    assert fiche_lue(page, "vi-tab") == [""]
    choisit(page, "tours")
    assert fiche(page, "vi-tab").count() == 0
    choisit(page, "bloc")
    assert fiche_lue(page, "vi-tab") == ["3"]
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    # Le mode se quitte aussi d'un clic sur le fond ; reprendre repart de un, et efface les rangs d'avant.
    bouton.click()
    expect(bouton).to_have_attribute("aria-pressed", "true")
    assert rangs(page) == {"gain": "·", "pas": "·", "seuil": "·", "total": "·", "arret": "1", "bloc": "3"}
    pose(page, "pas").click(position={"x": 4, "y": 4})
    assert rangs(page) == {"gain": "·", "pas": "1", "seuil": "·", "total": "·", "arret": "·", "bloc": "·"}
    fond = box_of(page.locator(".vd-window"))
    page.mouse.click(fond["x"] + 620, fond["y"] + 10)
    expect(bouton).to_have_attribute("aria-pressed", "false")
    # « D'après la position », au menu « Édition » : un cadre après l'autre.
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-view-tab"]').focus()
    page.keyboard.press("ArrowRight")
    assert page.locator(".menu.bar .menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.dataset.key, e.textContent.trim()])") == [
        ["m-view-tab-click", "Numéroter au clic"], ["m-view-tab-place", "D'après la position des commandes"], ["m-view-tab-none", "Comme le dessin (aucun rang)"]]
    page.locator('.menu.bar .menu.sub [data-key="m-view-tab-place"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    enregistre(page)
    assert rangs_du_modele(d) == {"gain": 1, "pas": 2, "seuil": 3, "total": 4, "arret": 5}
    assert ordre_de_tab(srv, page) == ["gain", "pas", "seuil", "total", "arret", "bloc"]
    # Sans les cadres, c'est ligne par ligne.
    choisit(page, "gauche")
    choisit_aussi(page, "droite")
    page.keyboard.press("Delete")
    expect(pose(page, "gauche")).to_have_count(0)
    par_le_menu_de(page, "m-view-tab", "m-view-tab-place")
    enregistre(page)
    assert rangs_du_modele(d) == {"gain": 1, "total": 2, "pas": 3, "seuil": 4, "arret": 5}
    # « Comme le dessin » : plus aucun rang.
    par_le_menu_de(page, "m-view-tab", "m-view-tab-none")
    enregistre(page)
    assert rangs_du_modele(d) == {} and verifie_le_projet(srv) == []


def par_le_menu_de(page, sous_menu, cle):
    """Choisit une entrée d'un sous-menu du menu « Édition »."""
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator(f'.menu.bar [data-key="{sous_menu}"]').focus()
    page.keyboard.press("ArrowRight")
    page.locator(f'.menu.bar .menu.sub [data-key="{cle}"]').click()
    expect(page.locator(".menu")).to_have_count(0)


def test_creer_une_variable_depuis_la_palette(atelier):
    """« + », dans la tête des variables de la palette : un nom, un type, un rôle. La variable est créée dans le
    VI principal — une variable locale, avec son accès sur le diagramme : une écriture pour un indicateur, une lecture
    pour une commande —, et son élément est posé sur la vue, choisi. Le VI est ouvert sans qu'on quitte la vue, et reste
    à enregistrer ; l'onglet « Erreurs » dit que rien n'est encore câblé sur l'écriture. Un nom vide, ou déjà pris, est
    refusé sur place. Le menu « Édition » et le menu du fond du canevas ont la même commande."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    bouton = page.locator('.vd-side [data-key="vd-new-var"]')
    assert bouton.get_attribute("aria-label") == "Créer une variable" and bouton.get_attribute("title") == "Créer une variable : locale au VI principal, et posée sur la vue"
    bouton.click()
    boite = page.locator(".dialog")
    expect(boite).to_be_visible()
    assert boite.locator("h3").inner_text() == "Créer une variable"
    assert boite.locator(".dialog-text").inner_text().split("\n")[0].startswith("Variable locale du VI principal, « Main ».")
    boite.locator(".dialog-text .ask").click()
    expect(page.locator(".ask-bubble")).to_have_text(
        "Son accès est posé sur le diagramme, sous le reste : une écriture pour un indicateur, une lecture pour une commande. Reliez-le à ce qui s'en sert.")
    nom, role = boite.locator('[data-key="nv-name"]'), boite.locator('[data-key="nv-role"]')
    assert (nom.input_value(), role.input_value(), role.locator("option").all_inner_texts()) == ("variable", "indicator", ["Indicateur", "Commande"])
    # Un nom vide, un nom déjà pris : refusés sur place.
    creer = boite.locator(".btn.primary")
    assert creer.inner_text() == "Créer et poser"
    nom.fill("")
    creer.click()
    expect(boite.locator(".field-error")).to_have_text("Saisissez un nom.")
    nom.fill("gain")
    creer.click()
    expect(boite.locator(".field-error")).to_have_text("« gain » est déjà une variable du VI : elle est dans la palette.")
    # Un indicateur.
    nom.fill("niveau")
    creer.click()
    expect(boite).to_have_count(0)
    expect(page.locator(".toast")).to_have_text(
        "« niveau » est créée dans le VI principal, « Main », qui reste à enregistrer. Son écriture est posée sur son diagramme, sous le reste : reliez-y ce qu'elle doit montrer.")
    expect(page.locator(".vd-pal[data-var] .pal-name", has_text="niveau")).to_have_count(1)
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    vu = canevas(page)
    assert (vu["choisis"], vu["titre"], vu["sorte"], vu["modifie"]) == (["afficheur1"], "niveau", "Indicateur — flottant (DBL)", True)
    assert page.locator(".tab.active").get_attribute("title") == "Compteur / IHM"
    onglet = page.locator('.tab[title="Compteur / Main"]')
    assert onglet.count() == 1 and onglet.locator(".dot-dirty").count() == 1                         # le VI est ouvert, et reste à enregistrer
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.warning .diag-msg")).to_have_text("Rien n'est câblé sur cette écriture de « niveau » : elle ne change pas la variable.")
    # Une commande booléenne, par le menu « Édition ».
    par_le_menu(page, "m-view-new-var")
    expect(boite).to_be_visible()
    boite.locator('[data-key="nv-name"]').fill("marche")
    boite.locator('[data-key="dataType"]').select_option("bool")
    expect(boite.locator('[data-key="nv-name"]')).to_have_value("marche")                            # le type choisi, la boîte refaite garde le nom
    boite.locator('[data-key="nv-role"]').select_option("control")
    boite.locator(".btn.primary").click()
    expect(boite).to_have_count(0)
    expect(page.locator(".toast", has_text="« marche » est créée")).to_have_text(
        "« marche » est créée dans le VI principal, « Main », qui reste à enregistrer. Sa lecture est posée sur son diagramme, sous le reste : reliez-la à ce qui s'en sert.")
    expect(fiche(page, "vi-var")).not_to_have_value("")
    vu = canevas(page)
    assert vu["titre"] == "marche" and vu["sorte"] == "Commande — booléen" and len(vu["choisis"]) == 1
    # Enregistrer la vue et le VI : le projet est vérifié, à l'avertissement près de l'écriture à câbler.
    enregistre(page)
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    nouvelles = {v["name"]: v for v in vi["variables"] if v["name"] in ("niveau", "marche")}
    assert {n: (v["type"], v["scope"]) for n, v in nouvelles.items()} == {"niveau": ("f64", "local"), "marche": ("bool", "local")}
    acces = {n["props"]["var"]: n["props"]["access"] for n in vi["diagram"]["nodes"] if n["type"] == "var" and n["props"]["var"] in (nouvelles["niveau"]["id"], nouvelles["marche"]["id"])}
    assert acces == {nouvelles["niveau"]["id"]: "write", nouvelles["marche"]["id"]: "read"}
    modele = sur_le_disque(d)
    assert [(e["kind"], e["var"], e.get("role")) for e in modele["items"][4:]] == [("field", nouvelles["niveau"]["id"], None), (modele["items"][5]["kind"], nouvelles["marche"]["id"], "control")]
    assert verifie_le_projet(srv) == [["warning", "Rien n'est câblé sur cette écriture de « niveau » : elle ne change pas la variable."]]
    # Le menu du fond du canevas a la commande, lui aussi.
    fond = box_of(page.locator(".vd-window"))
    page.mouse.click(fond["x"] + 620, fond["y"] + 460, button="right")
    assert "Créer une variable…" in page.locator(".menu .menu-item").all_inner_texts()
    page.keyboard.press("Escape")


BANCALE = {"format": 2, "window": {"w": 640, "h": 480}, "items": [
    {"id": "v", "kind": "field", "var": "vitesse", "x": 20, "y": 20},
    {"id": "t", "kind": "slider", "var": "tours", "x": 20, "y": 100},
    {"id": "l", "kind": "led", "x": 20, "y": 180},
    {"id": "g", "kind": "field", "var": "gain", "x": 300, "y": 20},
]}


def test_l_onglet_erreurs_parle_de_la_vue(atelier):
    """Ce qui ne va pas dans une vue se voit sur le canevas — l'élément dont la variable manque, celui dont la forme ne
    convient pas à sa variable, celui qui n'est lié à rien — et se lit dans l'onglet « Erreurs », avant même d'enregistrer.
    Un clic sur une ligne ramène l'onglet de la vue devant et choisit l'élément ; sa fiche dit quoi faire. Corriger retire
    la ligne : choisir une variable qui existe, garder la forme d'office."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, BANCALE)
    marques = lambda: page.locator(".vd-sheet .vue-item").evaluate_all(  # noqa: E731
        "(l) => Object.fromEntries(l.map((b) => [b.dataset.key, [['loose', 'missing', 'unfit'].filter((c) => b.classList.contains(c)).join(' '), b.title]]))")
    assert marques() == {
        "v": ["loose missing", "« vitesse » : le VI principal n'a pas cette variable, ou son type ne se montre pas."],
        "t": ["unfit", "La forme « Glissière » ne convient pas à « tours » : l'élément prend la forme « Afficheur »."],
        "l": ["loose", "Cet élément n'est lié à aucune variable : glissez-en une dessus, ou choisissez-la dans sa fiche."], "g": ["", ""]}
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    lignes = page.locator(".diag")
    expect(lignes).to_have_count(3)
    dit = lambda: lignes.evaluate_all("(l) => l.map((e) => [e.classList.contains('error') ? 'erreur' : 'avertissement', e.querySelector('.diag-msg').textContent])")  # noqa: E731
    vue_ = "L'IHM « principale » : l'élément "
    assert dit() == [
        ["erreur", vue_ + "« v » (un champ) montre « vitesse » : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant)."],
        ["avertissement", vue_ + "« t » (une glissière) ne convient pas à « tours » (entier (I32), un indicateur) : il est dessiné comme un afficheur. Choisissez sa forme dans "
         "l'éditeur de la vue."],
        ["avertissement", vue_ + "« l » (un voyant) n'est lié à aucune variable : il est dessiné, et ne fait rien."]]
    expect(page.locator("#err-count")).to_have_text("1")
    # Avant tout enregistrement : une glissière posée sans variable a déjà sa ligne.
    page.locator('.vd-pal[data-kind="slider"]').click()
    expect(fiche(page, "vi-id")).to_have_value("glissiere1")
    expect(lignes).to_have_count(4)
    assert dit()[3] == ["avertissement", vue_ + "« glissiere1 » (une glissière) n'est lié à aucune variable : il est dessiné, et ne fait rien."] and len(sur_le_disque(d)["items"]) == 4
    # Un clic sur une ligne choisit l'élément.
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    page.locator(".diag", has_text="glissiere1").click()
    expect(fiche(page, "vi-id")).to_have_value("glissiere1")
    assert choisis(page) == ["glissiere1"]
    # Depuis un autre onglet : celui de la vue revient devant.
    page.locator('.tree-row.vi[data-project="Compteur"][data-vi="Main"]').first.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Compteur / Main")
    page.locator(".diag", has_text="vitesse").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Compteur / IHM")
    expect(fiche(page, "vi-id")).to_have_value("v")
    assert choisis(page) == ["v"] and canevas(page)["sorte"] == "Commande — sans variable"
    assert fiche_lue(page, "vi-missing", "vi-var") == ["Variable « vitesse » introuvable", "vitesse"]
    assert pourquoi(page, "vi-missing") == "Le VI principal n'en a pas de ce nom : choisissez-en une autre, ou retirez l'élément."
    assert choix_de(page, "vi-var")[-1] == "vitesse (absente du VI principal)"
    # Corriger retire la ligne : une variable qui existe.
    regle(page, "vi-var", "tours")
    expect(page.locator(".diag.error")).to_have_count(0)
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — entier (I32)")
    assert marques()["v"] == ["", ""] and fiche(page, "vi-missing").count() == 0 and "vitesse (absente du VI principal)" not in choix_de(page, "vi-var")
    # La forme qui ne convient pas : l'élément est dessiné sous la forme d'office, et on la garde d'un bouton.
    page.locator(".diag", has_text="« t »").click()
    expect(fiche(page, "vi-id")).to_have_value("t")
    assert fiche_lue(page, "vi-kind", "vi-unfit") == ["field", "« Glissière » ne convient pas ici"] and pourquoi(page, "vi-unfit") == (
        "Le modèle demande cette forme, qui ne convient pas à la variable : l'élément prend la forme « Afficheur ». Gardez-la, ou choisissez-en une autre ci-dessus.")
    assert choix_de(page, "vi-kind") == ["Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Afficheur 7 segments", "Horloge", "Graphe déroulant"]
    assert fiche(page, "vi-keep").inner_text() == "Garder la forme « Afficheur »"
    fiche(page, "vi-keep").click()
    expect(page.locator(".diag", has_text="« t »")).to_have_count(0)
    expect(fiche(page, "vi-unfit")).to_have_count(0)
    assert marques()["t"] == ["", ""] and len(dit()) == 2
    enregistre(page)
    assert sur_le_disque(d)["items"] == [
        {"id": "v", "kind": "field", "var": "tours", "x": 20, "y": 20}, {"id": "t", "kind": "field", "var": "tours", "x": 20, "y": 100}, {"id": "l", "kind": "led", "x": 20, "y": 180},
        {"id": "g", "kind": "field", "var": "gain", "x": 300, "y": 20}, {"id": "glissiere1", "kind": "slider", "role": "control", "x": 20, "y": 230, "design": "soft"}]
    assert [gravite for gravite, _ in verifie_le_projet(srv)] == ["warning", "warning"]


def test_une_variable_partie_ne_cede_pas_son_element(atelier):
    """Une variable que le diagramme n'emploie plus quitte le VI, et l'élément de la vue qui la montrait dit qu'elle manque.
    La première variable créée ensuite en reprenait l'identifiant : le curseur du couple réglait la pression, et plus rien
    ne disait la perte. Il attend à présent la sienne, qui le retrouve quand on la repose sous son nom."""
    srv, page, _ = atelier
    diagramme = [rd("n1", "v1", 40, 40), rd("n2", "v2", 40, 120), const("n3", "f64", 1, 40, 200), wr("n4", "v3", 260, 200)]
    d = dessine_dans(srv, page, {"format": 2, "window": {"w": 640, "h": 480}, "items": [{"id": "curseur", "kind": "slider", "var": "v2", "x": 20, "y": 20, "w": 200}]}, nom="Partie",
                     vis={"Main": (diagramme, [wire(1, ("n3", "out"), ("n4", "in"))], [var("v1", "gain", "f64", "in", 0), var("v2", "couple", "f64", "in", 0), var("v3", "vitesse", "f64", "out", 0)])})
    choisit(page, "curseur")
    expect(page.locator("#inspector .insp-title")).to_have_text("couple")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    erreurs = page.locator(".diag.error .diag-msg")
    expect(erreurs).to_have_count(0)
    perdue = "L'IHM « principale » : l'élément « curseur » (une glissière) montre « v2 » : le VI principal « Main » n'a pas de variable « v2 » (ni de ce nom, ni de cet identifiant)."

    def au_diagramme(geste):
        """Un geste sur le diagramme du VI principal, puis retour à la vue, l'élément choisi."""
        open_vi(page, "Main", project="Partie")
        geste()
        page.locator('.tab[title="Partie / IHM"]').click()
        expect(page.locator(".tab.active")).to_have_attribute("title", "Partie / IHM")
        page.keyboard.press("Escape")
        choisit(page, "curseur")

    def retire(node):
        page.locator(f'.node.k-var[data-id="{node}"] .nt-var').click()
        page.keyboard.press("Delete")
        expect(page.locator(f'.node.k-var[data-id="{node}"]')).to_have_count(0)

    manque = ["Variable « v2 » introuvable", "v2"]
    au_diagramme(lambda: retire("n2"))
    expect(erreurs).to_have_text([perdue])
    assert fiche_lue(page, "vi-missing", "vi-var") == manque
    # Une autre variable : l'élément n'est pas à elle.
    au_diagramme(lambda: place(page, "Entrée du VI", 60, 330, "pression"))                                      # n5
    expect(erreurs).to_have_text([perdue])
    assert fiche_lue(page, "vi-missing", "vi-var") == manque and "pression — DBL, entrée" in choix_de(page, "vi-var")
    # La sienne revient.
    au_diagramme(lambda: place(page, "Entrée du VI", 60, 400, "couple"))
    expect(erreurs).to_have_count(0)
    expect(page.locator("#inspector .insp-title")).to_have_text("couple")
    assert fiche_lue(page, "vi-missing", "vi-var") == [None, "v2"]
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert {v["name"]: v["id"] for v in json.load(f)["variables"]} == {"gain": "v1", "vitesse": "v3", "pression": "v4", "couple": "v2"}
    assert sur_le_disque(d)["items"][0]["var"] == "v2" and verifie_le_projet(srv, "Partie") == []


def test_f5_enregistre_la_vue_et_lance_le_programme(atelier):
    """F5, depuis l'onglet de la vue : la vue modifiée est enregistrée, le programme compilé et lancé. Sa fenêtre (ici, il
    écrit son adresse) dessine ce que le canevas montre, aux mêmes places, et les éléments y vivent. Fermer la fenêtre
    arrête le programme, et la console de l'éditeur le dit."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    page.locator('.vd-pal[data-var="produit"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    ici = canevas(page)
    assert ici["modifie"] and len(sur_le_disque(d)["items"]) == 4
    page.keyboard.press("F5")
    sortie = page.locator("#console-out")
    expect(sortie).to_contain_text("IHM : http://127.0.0.1:", timeout=120000)
    assert not canevas(page)["modifie"] and [e["id"] for e in sur_le_disque(d)["items"]] == ["gain", "pas", "tours", "courbe", "afficheur1"]
    adresse = re.search(r"IHM : (http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32})", sortie.inner_text()).group(1)
    contexte = page.context.browser.new_context(viewport={"width": 640, "height": 480})
    fenetre_ = contexte.new_page()
    soucis = []
    fenetre_.on("console", lambda m: soucis.append(m.text) if m.type == "error" else None)
    fenetre_.on("pageerror", lambda e: soucis.append(str(e)))
    fenetre_.goto(adresse)
    expect(fenetre_).to_have_title("Compteur")
    expect(fenetre_.locator(".vue-item")).to_have_count(5)
    assert {nom: place[:2] for nom, place in places(fenetre_).items()} == {nom: place[:2] for nom, place in ici["places"].items()}
    assert zone(fenetre_) == [0, 0, 640, 480] and sans_defilement(fenetre_)
    expect(element(fenetre_, "tours").locator("output")).not_to_have_text("0")             # la boucle tourne
    fenetre_.close(run_before_unload=True)
    expect(sortie).to_contain_text("Programme terminé (code 0)", timeout=30000)
    contexte.close()
    assert soucis == []


@pytest.fixture()
def atelier_qui_refuse(browser):  # noqa: F811
    """(serveur, page) : l'éditeur sur un workspace neuf, comme atelier, sans tenir pour une faute les erreurs de la console —
    le navigateur y inscrit le refus (409) qu'on provoque ici."""
    with Server() as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page
        page.close()


def test_le_modele_change_ailleurs(atelier_qui_refuse):
    """Le modèle changé par un autre programme. Sans modification en cours, l'onglet le relit au retour dans la fenêtre.
    Avec, Filaire demande avant d'écraser : annuler ne perd rien, ni ici ni sur le disque, et F5 ne lance rien ;
    « Écraser » enregistre ce que l'onglet montre. Fermer un onglet modifié demande aussi, et le rouvrir montre le
    modèle du disque."""
    srv, page = atelier_qui_refuse
    d = dessine_dans(srv, page, QUATRE)

    def ailleurs(gauche):
        modele = sur_le_disque(d)
        modele["items"][0]["x"] = gauche
        with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), "w", encoding="utf-8") as f:
            json.dump(modele, f)
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")

    ailleurs(200)
    expect(pose(page, "gain")).to_have_css("left", "200px")
    assert not canevas(page)["modifie"]
    # Modifié ici, puis changé ailleurs : rien n'est relu, et enregistrer demande.
    page.locator('.vd-pal[data-var="produit"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    ailleurs(400)
    page.keyboard.press("Control+s")
    boite = page.locator(".dialog")
    expect(boite).to_contain_text("Écraser le modèle de la vue ?")
    expect(boite).to_contain_text("Le modèle de la vue, ihm/principale/vue.ihm.json, a changé sur le disque depuis son ouverture : un autre programme l'a modifié.")
    assert boite.locator("button").all_inner_texts() == ["Annuler", "Écraser"]
    boite.locator("button", has_text="Annuler").click()
    expect(boite).to_have_count(0)
    vu = canevas(page)
    assert vu["modifie"] and vu["places"]["gain"][0] == 200 and "afficheur1" in vu["places"]
    assert sur_le_disque(d)["items"][0]["x"] == 400 and len(sur_le_disque(d)["items"]) == 4
    # F5 ne lance rien tant que la vue n'est pas enregistrée.
    page.keyboard.press("F5")
    boite.locator("button", has_text="Annuler").click()
    expect(page.locator(".toast, #console-out", has_text="L'IHM du projet n'est pas enregistrée : rien n'a été lancé.").first).to_be_visible()
    page.keyboard.press("Control+s")
    boite.locator("button", has_text="Écraser").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    modele = sur_le_disque(d)
    assert modele["items"][0]["x"] == 200 and [e["id"] for e in modele["items"]] == ["gain", "pas", "tours", "courbe", "afficheur1"]
    # Fermer un onglet modifié : on demande.
    page.locator('.vd-pal[data-var="pas"]').click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    page.locator(".tab.active .tab-close").click()
    expect(boite).to_contain_text("Fermer sans enregistrer ?")
    boite.locator("button", has_text="Annuler").click()
    expect(boite).to_have_count(0)
    assert page.locator(".tab.active").get_attribute("title") == "Compteur / IHM" and len(canevas(page)["places"]) == 6
    page.locator(".tab.active .tab-close").click()
    boite.locator("button", has_text="Fermer sans enregistrer").click()
    expect(page.locator('.tab[title="Compteur / IHM"]')).to_have_count(0)
    ouvre_la_vue(page, "Compteur")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(5)
    assert not canevas(page)["modifie"] and len(sur_le_disque(d)["items"]) == 5


# Les règles de style.css et de vue.css que leur copie dans l'arbre du canevas ne rend pas entières, et qui peuvent le
# rester : celles de l'écran de l'éditeur — la palette de l'onglet, la bibliothèque, un type, l'hôte de l'arbre —, que le
# canevas ne dessine jamais.
HORS_DU_CANEVAS = {".lib-fn", ".type-card", ".vs-check::before", ".vs-tank::before", ".vs-thermo::before", ".vs-goto::before", ".vd-page, .vd-still, .vd-tried"}
COPIE = """() => { const arbre = %s, perdues = [];
  ['style.css', 'vue.css'].forEach((nom, i) => {
    const de = [...document.styleSheets].find((x) => x.href && new URL(x.href).pathname.endsWith('/' + nom));
    const va = (regles, copies, ou) => {
      if (regles.length !== copies.length) { perdues.push([nom, ou, ['le nombre de règles']]); return; }
      [...regles].forEach((r, k) => { const c = copies[k];
        if (r.style) { const la = new Set(c.style ? [...c.style] : []);
          const manque = [...r.style].filter((p) => !la.has(p) || c.style.getPropertyValue(p) !== r.style.getPropertyValue(p) || c.style.getPropertyPriority(p) !== r.style.getPropertyPriority(p));
          if (manque.length) perdues.push([nom, r.selectorText || r.keyText || '', manque]); }
        if (r.cssRules?.length) va(r.cssRules, c.cssRules || [], r.selectorText || r.conditionText || r.name || ''); }); };
    if (!de) perdues.push([nom, '', ['la feuille']]); else va(de.cssRules, arbre.adoptedStyleSheets[i].cssRules, ''); });
  const lu = (noeud, faux) => { const c = getComputedStyle(noeud, faux); return faux ? [c.borderTopWidth, c.borderRightWidth, c.borderBottomWidth, c.borderLeftWidth, c.borderRightStyle]
                                                                                    : [c.fontSize, c.fontWeight, c.fontVariantNumeric]; };
  return { perdues, regles: ['style.css', 'vue.css'].map((nom, i) => arbre.adoptedStyleSheets[i].cssRules.length),
           la: arbre.querySelector('.lib-fn, .type-card, [class*="vs-"], .vd-page') !== null,
           cadran: lu(arbre.querySelector('[data-key=cadran] .fe-dial-value')), coche: lu(arbre.querySelector('[data-key=coche] .fe-check'), '::after') }; }""" % ARBRE


def test_le_canevas_a_toutes_les_regles_de_la_fenetre(atelier):
    """Le canevas dessine la vue avec les feuilles de la fenêtre du programme, recopiées dans son arbre règle par règle,
    telles que le navigateur les récrit. Or il ne sait pas récrire un raccourci écrit avec une variable (« font »,
    « border ») dont la même règle redit un morceau : il le perd, et l'élément se dessine sur le canevas autrement que dans
    la fenêtre — un cadran y écrivait sa valeur en petit, une case cochée y perdait sa coche (0.62). Aucune règle de
    style.css ni de vue.css ne perd donc une déclaration à la copie, hors celles de l'écran de l'éditeur, que le canevas ne
    dessine pas ; et le cadran et la case s'y dessinent comme dans la fenêtre."""
    srv, page, _ = atelier
    modele = {"format": 4, "window": {"w": 640, "h": 480}, "items": [{"id": "cadran", "kind": "gauge", "var": "mesure", "x": 20, "y": 20},
                                                                      {"id": "coche", "kind": "check", "var": "marche", "x": 300, "y": 20}]}
    dessine_dans(srv, page, modele, vis={"Main": ([], [], [var("mesure", "mesure", "f64", "out", 0), var("marche", "marche", "bool", "in", True)])})
    expect(pose(page, "coche").locator(".fe.on")).to_have_count(1)
    lu = page.evaluate(COPIE)
    assert min(lu["regles"]) > 100, lu["regles"]                                                     # les deux feuilles sont là, entières
    assert [r for r in lu["perdues"] if r[1] not in HORS_DU_CANEVAS] == [], lu["perdues"]
    assert not lu["la"]                                                                              # et rien de l'écran de l'éditeur n'est dans le canevas
    assert lu["cadran"] == ["24px", "700", "tabular-nums"]
    assert lu["coche"] == ["0px", "3px", "3px", "0px", "solid"]


def test_l_exemple_dans_l_editeur(atelier):
    """L'exemple DemoVueDessinee, tel qu'un workspace neuf le reçoit : sa ligne « IHM » ouvre le canevas, avec ses quatorze
    éléments aux places de son modèle, dans la fenêtre du programme à sa taille. Rien n'y est à redire, et l'ouvrir ne
    modifie rien."""
    srv, page, _ = atelier
    ouvre_la_vue(page, "DemoVueDessinee")
    modele = sur_le_disque(os.path.join(srv.workspace, "DemoVueDessinee"))
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(14)
    vu = canevas(page)
    assert {nom: place[:2] for nom, place in vu["places"].items()} == {e["id"]: [e["x"], e["y"]] for e in modele["items"]} and not vu["modifie"]
    assert page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    fenetre_ = modele["window"]
    assert page.evaluate("() => { const f = document.querySelector('.vd-window'); return [f.offsetWidth, f.offsetHeight, document.querySelector('.vd-tag').textContent]; }") == [
        fenetre_["w"], fenetre_["h"], f"Fenêtre du programme, {fenetre_['w']} × {fenetre_['h']}" + (", à l'échelle" if fenetre_.get("fit") == "scale" else "")]
    assert fiche_lue(page, "vw-title", "vw-mode") == [fenetre_["title"], ""]
    assert verifie_le_projet(srv, "DemoVueDessinee") == []
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".dock-tabs button", has_text="Erreurs")).to_have_class(re.compile(r"\bactive\b"))
    assert page.locator(".diag").count() == 0


def test_l_aide_dit_comment_dessiner_la_vue(atelier):
    """Le sujet « Dessiner l'IHM » de l'aide dit comment dessiner la vue : l'onglet et ses sous-onglets, la palette et la fiche, le
    décor, l'onglet « Erreurs », la feuille de style et le script de l'utilisateur — où ils s'écrivent, ce que la liste y
    propose, ce que le canevas en montre et ce qu'il ne fait pas —, le thème de la fenêtre, la page écrite à la main, le
    modèle, l'exemple ; créer une variable, répartir des éléments, l'ordre de tabulation. La fiche d'un élément y mène."""
    srv, page, _ = atelier
    dessine_dans(srv, page, QUATRE)
    choisit(page, "gain")
    bouton = page.locator('#inspector .insp-title-line .help-q[data-help="vueweb"]')
    assert bouton.get_attribute("title") == "Aide : l'IHM du projet et son éditeur" and page.locator('.vd-bar .help-q[data-help="vueweb"]').count() == 1
    bouton.click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("L'onglet « IHM »", "Poser une variable", "« Poser les entrées et les sorties »", "Poser une forme", "Le décor", "un bloc de HTML", "au pas de la grille",
                  "La fiche d'un élément", "La fiche de la vue", "« Contenu », « À l'échelle »", "Ctrl+Z, Ctrl+Y, Ctrl+S", "avant même qu'elle soit enregistrée", "perso.css", "perso.js",
                  "#bouton1", "Une page écrite à la main", "« items »", "DemoVueDessinee", "« Dessin », « Style », « Script »", "Ctrl+Espace propose ce que la vue a",
                  "aucun script n'y tourne", "rien ne s'y charge d'ailleurs que de ce dossier", "« Thème », dans la fiche de la vue", "« Comme le système »",
                  ':root[data-theme="dark"] { --paper: #101820; }', "le sous-onglet « Page »", "filaire-theme", "« theme »",
                  "« Créer une variable »", "une écriture pour un indicateur, une lecture pour une commande", "« Répartir en largeur », « Répartir en hauteur »",
                  "le même vide entre deux voisins", "L'ordre de tabulation", "« Ordre de tabulation », dans la barre, les donne au clic", "un cadre après l'autre",
                  "son rang de tabulation", "« tab »"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    # Ce qui s'écrit tel quel — un nom de fichier, une ligne de code — est en chasse fixe, dans une ligne comme dans un paragraphe.
    assert "`" not in aide.locator(".help-body").inner_text()
    assert aide.locator(".help-list dt code", has_text="perso.css").count() == 1 and aide.locator(".help-list dd code", has_text="#bouton1").count() == 1
    assert aide.locator(".help-text code", has_text="vue.ihm.json").count() == 1
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
