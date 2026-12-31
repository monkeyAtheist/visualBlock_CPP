"""Les graphes dans l'éditeur (0.60) : les formes d'un indicateur selon son type (graphe déroulant, graphe, graphe XY) ;
le graphe d'un tableau, ses axes, ses réglages ; le graphe déroulant, qui garde chaque écriture, continue d'une exécution à
la suivante ou s'efface, et trace d'autres indicateurs avec le sien ; le graphe XY et son repère orthonormé ; la lecture
sous le pointeur, le zoom, la légende ; le menu d'un graphe (échelle automatique, copier les valeurs, enregistrer l'image) ;
poser un graphe depuis la face-avant, depuis une sortie du diagramme, depuis le menu des blocs ; le type « Signal » ;
l'exemple DemoGraphes.

    python3 -m pytest tests/test_ui_graphes.py
"""
import json
import os
import re

from playwright.sync_api import expect

from test_core import node, wire
from test_face_avant import boucle
from test_ui import app, box_of, browser, name_variable, open_vi, pin, saved_vi  # noqa: F401
from test_ui import wire as tire
from test_ui_face_avant import choisit, ecrit, execute, face, item, modifier, regle, sans_famille, utiliser
from test_ui_structures import save
from test_variables import rd, var, wr

SIGNAL = {"id": "t1", "kind": "cluster", "name": "Signal", "fields": [
    {"id": "f1", "name": "Y", "type": "f64[]"}, {"id": "f2", "name": "t0", "type": "f64"}, {"id": "f3", "name": "dt", "type": "f64", "default": 1}]}
POINT = {"id": "t2", "kind": "cluster", "name": "Point", "fields": [{"id": "f1", "name": "x", "type": "f64"}, {"id": "f2", "name": "y", "type": "f64"}]}
BLEU = (0x25, 0x7D, 0xE0)        # la première courbe
ORANGE = (0xF4, 0x72, 0x30)      # la deuxième


def graphe(page, vid):
    return item(page, vid).locator(".fg")


def dit(page, vid, cle):
    """Ce que le graphe dit de lui (data-kind, data-points, data-view, data-plot). Il le dit en se dessinant, à l'image qui
    suit sa pose sur la feuille : on attend qu'il l'ait fait."""
    expect(graphe(page, vid)).to_have_attribute("data-" + cle, re.compile(r"^[\s\S]*$"))
    return graphe(page, vid).get_attribute("data-" + cle)


def vue(page, vid):
    """Ce que le graphe montre : [x min, x max, y min, y max]."""
    return [float(x) for x in dit(page, vid, "view").split(",")]


def cadre(page, vid):
    """Le cadre du tracé dans la page : (x, y, largeur, hauteur)."""
    b = box_of(item(page, vid).locator(".fg-plot"))
    g, h, l, t = [float(x) for x in dit(page, vid, "plot").split(",")]
    return b["x"] + g, b["y"] + h, l, t


def encre(page, vid, fx, fy, couleur=BLEU, rayon=3):
    """Vrai si le tracé a un point de cette couleur près de la fraction (fx, fy) de son cadre, fy compté du bas."""
    return graphe(page, vid).evaluate("""(root, [fx, fy, r, c]) => {
        const canvas = root.querySelector('canvas.fg-base');
        const [l, t, w, h] = root.dataset.plot.split(',').map(Number);
        const k = canvas.width / canvas.clientWidth;
        const x = Math.round((l + fx * w) * k), y = Math.round((t + (1 - fy) * h) * k);
        const d = canvas.getContext('2d').getImageData(x - r, y - r, 2 * r + 1, 2 * r + 1).data;
        for (let i = 0; i < d.length; i += 4) {
            if (Math.abs(d[i] - c[0]) < 48 && Math.abs(d[i + 1] - c[1]) < 48 && Math.abs(d[i + 2] - c[2]) < 48) return true;
        }
        return false;
    }""", [fx, fy, rayon, list(couleur)])


def legende(page, vid):
    return item(page, vid).locator(".fg-key").all_inner_texts()


def formes(page, vid):
    """Les formes que la fiche propose à l'élément choisi ; aucune liste quand il n'en a qu'une."""
    item(page, vid).scroll_into_view_if_needed()
    choisit(page, vid)
    liste = page.locator('#inspector [data-key="fa-style"]')
    return liste.locator("option").all_inner_texts() if liste.count() else []


def menu_de(page, vid):
    """Ouvre le menu d'un graphe par un clic droit au milieu de son tracé ; rend ses lignes."""
    x, y, l, h = cadre(page, vid)
    page.mouse.click(x + l / 2, y + h / 2, button="right")
    expect(page.locator(".menu")).to_be_visible()
    return page.locator(".menu .menu-item").all_inner_texts()


def nomme(page, noms):
    """Règle « Noms des courbes », un champ de plusieurs lignes : il est pris quand on le quitte."""
    champ = page.locator('#inspector [data-key="fa-names"]')
    champ.fill(noms)
    champ.blur()
    page.wait_for_timeout(120)


def saisit(page, vid, texte):
    champ = item(page, vid).locator("input.fe-box")
    champ.fill(texte)
    champ.press("Enter")


def echos(types):
    """Un VI qui recopie une entrée de chaque type dans une sortie : e<k> -> s<k>."""
    noeuds, fils, variables = [], [], []
    for k, typ in enumerate(types):
        defaut = [] if typ == "mat" else None
        variables += [var(f"e{k}", f"e{k}", typ, "in", defaut), var(f"s{k}", f"s{k}", typ, "out", defaut)]
        noeuds += [rd(f"r{k}", f"e{k}", 40, 40 + 60 * k), wr(f"w{k}", f"s{k}", 300, 40 + 60 * k)]
        fils.append(wire(k, (f"r{k}", "out"), (f"w{k}", "in")))
    return noeuds, fils, variables


def rampes(elements=None):
    """Un VI qui rend une rampe de n nombres (« courbe » : 0, 1, 2…), son double (« double »), et les mêmes en complexes
    (« points » : k + 2k·i)."""
    noeuds = [rd("rn", "n", 40, 60), node("ra", "arr.ramp", 200, 40), wr("wc", "courbe", 420, 44),
              node("c2", "const.f64", 200, 150, value=2), node("mu", "num.mul", 320, 130), wr("wd", "double", 460, 134),
              node("cx", "num.complex", 460, 220), wr("wp", "points", 600, 224)]
    fils = [wire(1, ("rn", "out"), ("ra", "n")), wire(2, ("ra", "out"), ("wc", "in")), wire(3, ("ra", "out"), ("mu", "x")), wire(4, ("c2", "out"), ("mu", "y")),
            wire(5, ("mu", "out"), ("wd", "in")), wire(6, ("ra", "out"), ("cx", "re")), wire(7, ("mu", "out"), ("cx", "im")), wire(8, ("cx", "out"), ("wp", "in"))]
    variables = [var("n", "n", "i32", "in", 50), var("courbe", "courbe", "f64[]", "out", []), var("double", "double", "f64[]", "out", []),
                 var("points", "points", "c64[]", "out", [])]
    return (noeuds, fils, variables, elements) if elements is not None else (noeuds, fils, variables)


# --- les formes d'un indicateur ---------------------------------------------------------------------------------------

def test_formes_selon_le_type(app):
    """Un graphe est une forme d'indicateur : la fiche la propose quand le type se trace — un nombre sur un graphe
    déroulant, un tableau sur un graphe, des complexes sur un graphe XY, un signal, des points —, après celles qui le
    montrent tel quel, dont un tableur pour ce qui se range en lignes et en colonnes. Une commande n'a pas de graphe. La
    forme choisie s'enregistre avec l'élément, sans changer le format du VI ; on en revient de même."""
    srv, page = app
    types = ["f64", "i32", "f64[]", "f64[][]", "mat", "c64[]", "Signal", "Signal[]", "Point[]", "string", "bool", "string[]"]
    ecrit(srv, page, "Formes", {"Main": echos(types)}, types=[SIGNAL, POINT])
    face(page)
    modifier(page)
    nombre = ["Afficheur", "Barre", "Cadran", "Réservoir", "Thermomètre", "Grand afficheur", "Afficheur 7 segments", "Horloge", "Graphe déroulant"]
    voulu = {
        "s0": nombre, "s1": nombre,
        "s2": ["Liste", "Texte", "Tableur", "Graphe"], "s3": ["Texte", "Tableur", "Graphe", "Graphe XY"], "s4": ["Texte", "Tableur", "Graphe", "Graphe XY"],
        "s5": ["Liste", "Texte", "Tableur", "Graphe XY", "Graphe"], "s6": ["Groupe", "Graphe"], "s7": ["Liste", "Texte", "Tableur", "Graphe"],
        "s8": ["Liste", "Texte", "Tableur", "Graphe XY"], "s9": ["Afficheur de texte", "Arbre", "Cadre web"], "s10": ["Voyant", "Case"], "s11": ["Liste", "Texte", "Tableur"],
    }
    for vid, attendu in voulu.items():
        assert formes(page, vid) == attendu, (vid, formes(page, vid))
    # Une commande : pas de graphe, quel que soit son type.
    assert formes(page, "e0") == ["Champ", "Glissière", "Bouton rotatif"] and formes(page, "e2") == ["Saisie", "Tableur"] and formes(page, "e6") == []
    # Choisir « Graphe » : l'élément devient un tracé, à sa taille d'office.
    item(page, "s2").scroll_into_view_if_needed()
    choisit(page, "s2")
    expect(graphe(page, "s2")).to_have_count(0)
    regle(page, "style", "graph")
    expect(item(page, "s2").locator(".fe")).to_have_class(re.compile(r"\bfs-graph\b"))
    expect(graphe(page, "s2")).to_have_attribute("data-kind", "graph")
    expect(item(page, "s2").locator(".fg-none")).to_have_text("aucun point")
    b = box_of(item(page, "s2"))
    assert (round(b["width"]), round(b["height"])) == (380, 230), b
    expect(page.locator("#inspector .insp-label")).to_contain_text(["ID", "Forme", "Libellé", "Nom de l'axe X", "Nom de l'axe Y", "Y minimum", "Y maximum", "X minimum", "X maximum",
                                                                  "Origine de X", "Pas de X", "Tracé", "Noms des courbes"])
    item(page, "s0").scroll_into_view_if_needed()
    choisit(page, "s0")
    regle(page, "style", "chart")
    expect(graphe(page, "s0")).to_have_attribute("data-kind", "chart")
    libelles = page.locator("#inspector .insp-label").all_inner_texts()
    assert "Historique" in libelles and "À chaque exécution" in libelles and "Axe X" in libelles and "X minimum" not in libelles and "Minimum" not in libelles, libelles
    item(page, "s5").scroll_into_view_if_needed()
    choisit(page, "s5")
    regle(page, "style", "xy")
    libelles = page.locator("#inspector .insp-label").all_inner_texts()
    assert "Repère" in libelles and "Origine de X" not in libelles and "Historique" not in libelles, libelles
    expect(page.locator('#inspector [data-key="fa-plot"]')).to_have_value("points")      # des complexes : des points d'office
    item(page, "s6").scroll_into_view_if_needed()
    choisit(page, "s6")
    regle(page, "style", "graph")
    libelles = page.locator("#inspector .insp-label").all_inner_texts()
    assert "Origine de X" not in libelles and "Pas de X" not in libelles, libelles          # un signal a ses abscisses
    save(page)
    vi = saved_vi(srv, "Formes", "Main")
    assert vi["format"] == 42
    assert {it["var"]: it["style"] for it in sans_famille(vi["panel"]["items"])} == {"s2": "graph", "s0": "chart", "s5": "xy", "s6": "graph"}
    # Le menu d'un élément propose les mêmes formes ; en revenir retire le tracé.
    item(page, "s2").scroll_into_view_if_needed()
    b = box_of(item(page, "s2"))
    page.mouse.click(b["x"] + 6, b["y"] + 6, button="right")
    lignes = page.locator(".menu .menu-item").all_inner_texts()
    assert lignes[:4] == ["Échelle automatique", "Copier les valeurs", "Enregistrer l'image…", "Régler cet élément…"] and lignes[4:8] == ["Liste", "Texte", "Tableur", "Graphe"], lignes
    page.locator(".menu .menu-item", has_text="Liste").click()
    expect(graphe(page, "s2")).to_have_count(0)
    expect(item(page, "s2").locator(".fe")).to_have_class(re.compile(r"\bfs-list\b"))


# --- le graphe d'un tableau -------------------------------------------------------------------------------------------

def test_graphe_d_un_tableau(app):
    """Un tableau sur un graphe : une courbe, tracée dès que le VI l'a écrit ; l'axe Y prend une échelle ronde, l'axe X va
    du premier au dernier point. « Origine » et « Pas » donnent ses abscisses au tableau ; les bornes réglées tiennent ;
    « Tracer aussi » ajoute la courbe d'un autre indicateur, et la légende nomme les deux."""
    srv, page = app
    ecrit(srv, page, "Tableau", {"Main": rampes([{"var": "courbe", "style": "graph", "x": 300, "y": 30, "w": 420, "h": 260}])})
    face(page)
    expect(graphe(page, "courbe")).to_have_attribute("data-points", "0")
    execute(page)
    expect(graphe(page, "courbe")).to_have_attribute("data-points", "50")
    assert dit(page, "courbe", "curves") == "1" and vue(page, "courbe") == [0, 49, 0, 50]
    assert legende(page, "courbe") == []                                    # une seule courbe : pas de légende
    expect(item(page, "courbe").locator(".fg-none")).to_be_hidden()
    assert encre(page, "courbe", 0.5, 0.49) and encre(page, "courbe", 0.1, 0.098) and encre(page, "courbe", 0.9, 0.882)     # la diagonale
    assert not encre(page, "courbe", 0.25, 0.75) and not encre(page, "courbe", 0.75, 0.25)
    assert graphe(page, "courbe").locator("canvas.fg-base").get_attribute("aria-label") == "Graphe : 1 courbe, 50 points"
    expect(page.locator("#console-out")).to_contain_text("double = [0, 2, 4")
    expect(page.locator("#console-out")).not_to_contain_text("courbe = ")    # sur un graphe : la console ne la réécrit pas
    # Ses abscisses : un point par milliseconde, à partir d'une demi-seconde.
    modifier(page)
    choisit(page, "courbe")
    regle(page, "x0", "0.5")
    regle(page, "dx", "0,001")
    expect(graphe(page, "courbe")).to_have_attribute("data-view", "0.5,0.549,0,50")
    # Des bornes réglées : une seule suffit, l'autre reste automatique.
    regle(page, "yMin", "-10")
    regle(page, "yMax", "90")
    regle(page, "xMax", "0.6")
    assert vue(page, "courbe") == [0.5, 0.6, -10, 90]
    assert encre(page, "courbe", 0.245, 0.345) and not encre(page, "courbe", 0.8, 0.6)       # (0,5245 ; 24,5) ; rien au-delà de 0,549
    regle(page, "yMax", "")
    regle(page, "xMax", "")
    assert vue(page, "courbe") == [0.5, 0.549, -10, 50]
    # « Tracer aussi » : les autres indicateurs qui se tracent de la même façon ; pas les complexes, pas une commande.
    cases = page.locator('#inspector [data-key="fa-more"] input')
    assert cases.evaluate_all("(els) => els.map((e) => e.dataset.key)") == ["fa-more-double", "fa-more-points"]
    page.locator('#inspector [data-key="fa-more-double"]').check()
    expect(graphe(page, "courbe")).to_have_attribute("data-curves", "2")
    assert legende(page, "courbe") == ["courbe", "double"] and vue(page, "courbe") == [0.5, 0.549, -10, 100]
    assert encre(page, "courbe", 0.5, (49 + 10) / 110, ORANGE) and encre(page, "courbe", 0.5, (24.5 + 10) / 110, BLEU)
    nomme(page, "mesure\nconsigne")
    assert legende(page, "courbe") == ["mesure", "consigne"]
    regle(page, "plot", "points")
    expect(item(page, "courbe").locator(".fg-swatch.dot")).to_have_count(2)
    save(page)
    assert [it for it in saved_vi(srv, "Tableau", "Main")["panel"]["items"] if it["var"] == "courbe"] == [
        {"var": "courbe", "style": "graph", "x": 300, "y": 30, "w": 420, "h": 260, "x0": 0.5, "dx": 0.001, "yMin": -10, "more": ["double"],
         "names": "mesure\nconsigne", "plot": "points"}]
    # Des complexes sur un graphe : leur partie réelle et leur partie imaginaire.
    choisit(page, "points")
    regle(page, "style", "graph")
    expect(graphe(page, "points")).to_have_attribute("data-curves", "2")
    assert legende(page, "points") == ["points, réel", "points, imaginaire"] and vue(page, "points") == [0, 49, 0, 100]
    # Un graphe redimensionné se retrace à sa taille.
    choisit(page, "courbe")
    avant = dit(page, "courbe", "plot")
    b = box_of(item(page, "courbe").locator(".face-grip.corner"))
    page.mouse.move(b["x"] + 3, b["y"] + 3)
    page.mouse.down()
    page.mouse.move(b["x"] + 103, b["y"] + 63, steps=4)
    page.mouse.up()
    expect(graphe(page, "courbe")).not_to_have_attribute("data-plot", avant)
    l, h = [int(x) for x in dit(page, "courbe", "plot").split(",")[2:]]
    assert l == int(avant.split(",")[2]) + 100 and h == int(avant.split(",")[3]) + 60, (avant, l, h)


def test_grand_tableau(app):
    """Cent mille points : le graphe les trace tous, ramenés à une colonne par pixel, et reste lisible sous le pointeur.
    Les sorties qui ne sont pas sur un graphe s'écrivent dans la console, qui ne montre que le début d'une ligne aussi
    longue : la page ne se fige pas."""
    srv, page = app
    ecrit(srv, page, "Grand", {"Main": rampes([{"var": "courbe", "style": "graph", "x": 300, "y": 30, "w": 500, "h": 300}, {"var": "double", "hidden": True},
                                               {"var": "points", "hidden": True}])})
    face(page)
    saisit(page, "n", "100000")
    execute(page)
    expect(graphe(page, "courbe")).to_have_attribute("data-points", "100000", timeout=20000)
    expect(page.locator("#console-out")).to_contain_text("Programme terminé", timeout=20000)
    console = page.locator("#console-out").inner_text(timeout=5000)        # deux lignes de cent mille nombres : leur début seulement
    assert console.count("(ligne trop longue : la suite n'est pas affichée)") == 2 and "double = [0, 2, 4, 6" in console and "points = [0" in console, console[-300:]
    assert len(console) < 60000 and "courbe = " not in console, len(console)
    assert vue(page, "courbe") == [0, 99999, 0, 100000]
    assert encre(page, "courbe", 0.5, 0.5) and encre(page, "courbe", 0.02, 0.02) and encre(page, "courbe", 0.98, 0.98) and not encre(page, "courbe", 0.3, 0.7)
    x, y, l, h = cadre(page, "courbe")
    page.mouse.move(x + l * 0.25, y + h * 0.5)
    expect(item(page, "courbe").locator(".fg-tip")).to_be_visible()
    lu = item(page, "courbe").locator(".fg-tip b").inner_text()
    assert 24000 <= float(lu) <= 26000, lu


# --- le graphe déroulant ----------------------------------------------------------------------------------------------

def test_graphe_deroulant(app):
    """Un nombre sur un graphe déroulant : chaque écriture ajoute un point, et aucune ne se perd — autant de points que
    de tours. Le graphe continue d'une exécution à la suivante, ou s'efface ; son historique garde les derniers points ;
    son axe X compte les points, ou le temps écoulé ; il trace d'autres indicateurs avec le sien."""
    srv, page = app
    elements = [{"var": "seuil", "role": "control", "x": 40, "y": 330}, {"var": "produit", "style": "chart", "x": 300, "y": 30, "w": 440, "h": 240}]
    ecrit(srv, page, "Deroulant", {"Main": ([], [], []), "Boucle": boucle(elements)}, vi="Boucle")
    face(page)
    expect(graphe(page, "produit")).to_have_attribute("data-kind", "chart")
    expect(item(page, "produit").locator(".fg-none")).to_be_visible()
    saisit(page, "seuil", "30")
    saisit(page, "gain", "0.5")
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-points", "30")          # trente tours, trente points
    assert vue(page, "produit") == [0, 29, 0, 15] and item(page, "tours").locator("output").inner_text() == "30"
    assert encre(page, "produit", 0.5, 0.483) and encre(page, "produit", 1 / 29, 0.5 / 15) and not encre(page, "produit", 0.5, 0.8)
    assert graphe(page, "produit").locator("canvas.fg-base").get_attribute("aria-label") == "Graphe déroulant : 1 courbe, 30 points"
    expect(page.locator("#console-out")).not_to_contain_text("produit = ")
    expect(page.locator("#console-out")).to_contain_text("tours = 30")
    # Une deuxième exécution : le graphe continue.
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-points", "60")
    assert vue(page, "produit") == [0, 59, 0, 15]
    assert encre(page, "produit", 29 / 59, 14.5 / 15) and encre(page, "produit", 30 / 59, 0.01)          # la dent de scie d'une exécution à l'autre
    # Son menu l'efface.
    assert menu_de(page, "produit")[:4] == ["Échelle automatique", "Effacer le graphe", "Copier les valeurs", "Enregistrer l'image…"]
    page.locator(".menu .menu-item", has_text="Effacer le graphe").click()
    expect(graphe(page, "produit")).to_have_attribute("data-points", "0")
    expect(item(page, "produit").locator(".fg-none")).to_be_visible()
    # Réglé pour s'effacer à chaque exécution, avec un historique de seize points : les seize derniers.
    modifier(page)
    choisit(page, "produit")
    regle(page, "clearOnRun", "1")
    regle(page, "history", "16")
    utiliser(page)
    # « Terminé » s'écrit dès le dernier état du programme, et le graphe ne dessine ses derniers points qu'à l'image
    # suivante (schedule, graph.js) : après une exécution, on attend du graphe ce qu'on y lit, et pas ce qu'il disait
    # déjà en cours de route — seize points, ou deux traces.
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-view", "14,29,6,16")    # de 7 à 14,5 : une échelle ronde autour
    assert dit(page, "produit", "points") == "16"
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-view", "14,29,6,16")    # effacé, il repart de zéro
    assert dit(page, "produit", "points") == "16"
    # L'axe X en temps écoulé : des secondes ; trente tours de cinq millisecondes.
    modifier(page)
    choisit(page, "produit")
    regle(page, "history", "")
    regle(page, "xMode", "time")
    utiliser(page)
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-points", "30")
    xa, xb, ya, yb = vue(page, "produit")
    assert 0 <= xa < 0.5 and 0.1 < xb - xa < 20 and (ya, yb) == (0, 15), (xa, xb, ya, yb)
    # « Tracer aussi » : un autre nombre de la face-avant, sur le même graphe ; chacun a sa trace.
    modifier(page)
    choisit(page, "produit")
    regle(page, "xMode", "index")
    cases = page.locator('#inspector [data-key="fa-more"] input').evaluate_all("(els) => els.map((e) => e.dataset.key)")
    assert cases == ["fa-more-tours"], cases                                        # « total » est une commande : on ne la trace pas
    page.locator('#inspector [data-key="fa-more-tours"]').check()
    utiliser(page)
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-points", "60")          # deux traces de trente points : la dernière image
    assert dit(page, "produit", "curves") == "2" and legende(page, "produit") == ["produit", "tours"] and vue(page, "produit") == [0, 29, 0, 30]
    assert encre(page, "produit", 0.5, 15.5 / 30, ORANGE) and encre(page, "produit", 0.5, 7.25 / 30, BLEU)
    # La légende cache une courbe, et la remontre : l'échelle suit ce qui reste.
    item(page, "produit").locator(".fg-key", has_text="tours").click()
    expect(graphe(page, "produit")).to_have_attribute("data-curves", "1")
    assert vue(page, "produit") == [0, 29, 0, 15]
    expect(item(page, "produit").locator(".fg-key.off")).to_have_text("tours")
    item(page, "produit").locator(".fg-key", has_text="tours").click()
    expect(graphe(page, "produit")).to_have_attribute("data-curves", "2")
    # Une sortie retirée de la face-avant reste sur le graphe qui la trace.
    b = box_of(item(page, "tours"))
    page.mouse.click(b["x"] + 6, b["y"] + 6, button="right")
    page.locator(".menu .menu-item", has_text="Retirer de la face-avant").click()
    expect(item(page, "tours")).to_have_count(0)
    execute(page)
    expect(graphe(page, "produit")).to_have_attribute("data-points", "60")
    assert legende(page, "produit") == ["produit", "tours"] and dit(page, "produit", "curves") == "2"
    save(page)
    assert [it for it in saved_vi(srv, "Deroulant", "Boucle")["panel"]["items"] if it["var"] == "produit"] == [
        {"var": "produit", "style": "chart", "x": 300, "y": 30, "w": 440, "h": 240, "clearOnRun": True, "more": ["tours"]}]


def test_graphe_deroulant_en_direct(app):
    """Pendant que le VI tourne, le graphe déroulant grandit ; arrêté, il garde ses points. En continu, un VI qui finit
    ajoute ses points à chaque exécution."""
    srv, page = app
    elements = [{"var": "seuil", "role": "control", "x": 40, "y": 330}, {"var": "tours", "style": "chart", "x": 300, "y": 30, "w": 440, "h": 240}]
    ecrit(srv, page, "Direct", {"Main": ([], [], []), "Boucle": boucle(elements)}, vi="Boucle")
    face(page)
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=120000)
    page.wait_for_function("() => Number(document.querySelector('.face-item[data-key=\"v:tours\"] .fg').dataset.points) >= 20", timeout=20000)
    premier = int(dit(page, "tours", "points"))
    page.wait_for_function(f"() => Number(document.querySelector('.face-item[data-key=\"v:tours\"] .fg').dataset.points) >= {premier + 20}", timeout=20000)
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté", timeout=20000)
    restes = int(dit(page, "tours", "points"))
    xa, xb, ya, yb = vue(page, "tours")
    assert restes >= premier + 20 and (xa, xb) == (0, restes - 1) and ya == 0 and yb >= restes, (restes, xa, xb, ya, yb)
    # En continu : six tours par exécution, et le graphe continue.
    menu_de(page, "tours")
    page.locator(".menu .menu-item", has_text="Effacer le graphe").click()
    expect(graphe(page, "tours")).to_have_attribute("data-points", "0")
    saisit(page, "seuil", "6")
    page.locator("#face-loop").check()
    page.wait_for_function("() => Number(document.querySelector('.face-item[data-key=\"v:tours\"] .fg').dataset.points) >= 18", timeout=60000)
    page.locator("#face-loop").uncheck()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=20000)
    page.wait_for_timeout(600)
    points = int(dit(page, "tours", "points"))
    assert points >= 18 and points % 6 == 0 and vue(page, "tours") == [0, points - 1, 1, 6], (points, vue(page, "tours"))


# --- le graphe XY -------------------------------------------------------------------------------------------------------

def test_graphe_xy(app):
    """Des complexes sur un graphe XY : la partie réelle en X, l'imaginaire en Y, des points d'office. Un repère
    orthonormé donne la même longueur à une unité sur les deux axes. Une ligne relie les points si on le demande."""
    srv, page = app
    ecrit(srv, page, "XY", {"Main": rampes([{"var": "points", "style": "xy", "x": 300, "y": 30, "w": 420, "h": 300}])})
    face(page)
    saisit(page, "n", "11")
    execute(page)
    expect(graphe(page, "points")).to_have_attribute("data-points", "11")
    assert dit(page, "points", "kind") == "xy" and vue(page, "points") == [0, 10, 0, 20]
    assert graphe(page, "points").locator("canvas.fg-base").get_attribute("aria-label") == "Graphe XY : 1 courbe, 11 points"
    # Des points, pas de ligne : de l'encre sur (5 ; 10), rien entre (5 ; 10) et (6 ; 12).
    assert encre(page, "points", 0.5, 0.5) and encre(page, "points", 0.2, 0.2) and not encre(page, "points", 0.55, 0.55, rayon=2)
    modifier(page)
    choisit(page, "points")
    regle(page, "plot", "both")
    assert encre(page, "points", 0.55, 0.55, rayon=2)
    # Orthonormé : l'axe X, plus serré, s'élargit ; une unité a la même longueur sur les deux axes.
    regle(page, "square", "1")
    xa, xb, ya, yb = vue(page, "points")
    l, h = [float(x) for x in dit(page, "points", "plot").split(",")[2:]]
    assert (ya, yb) == (0, 20) and abs((xa + xb) / 2 - 5) < 1e-6 and abs((xb - xa) / l - (yb - ya) / h) < 1e-6, (xa, xb, ya, yb, l, h)
    regle(page, "square", "")
    assert vue(page, "points") == [0, 10, 0, 20]
    # Sous le pointeur : le point le plus proche, ses deux coordonnées.
    utiliser(page)
    x, y, l, h = cadre(page, "points")
    page.mouse.move(x + l * 0.31, y + h * (1 - 0.29))
    expect(item(page, "points").locator(".fg-tip")).to_be_visible()
    assert item(page, "points").locator(".fg-tip b").all_inner_texts() == ["3", "6"]
    page.mouse.move(x + l * 0.75, y + h * 0.75)                                      # loin de tout point : rien
    expect(item(page, "points").locator(".fg-tip")).to_be_hidden()
    expect(page.locator("#console-out")).not_to_contain_text("points = ")


# --- lire, agrandir ---------------------------------------------------------------------------------------------------

def test_lecture_et_zoom(app):
    """Sous le pointeur, un trait suit l'abscisse du point le plus proche et une étiquette donne la valeur de chaque
    courbe. Un rectangle tiré agrandit ce qu'il entoure ; un trait horizontal, l'axe X seul ; un double-clic ou « Échelle
    auto » y revient. Le zoom tient quand de nouvelles valeurs arrivent."""
    srv, page = app
    ecrit(srv, page, "Zoom", {"Main": rampes([{"var": "courbe", "style": "graph", "x": 300, "y": 30, "w": 440, "h": 280, "more": ["double"], "xLabel": "temps (s)"}])})
    face(page)
    saisit(page, "n", "101")
    execute(page)
    expect(graphe(page, "courbe")).to_have_attribute("data-points", "202")
    assert vue(page, "courbe") == [0, 100, 0, 200]
    x, y, l, h = cadre(page, "courbe")
    page.mouse.move(x + l * 0.303, y + h * 0.5)
    astuce = item(page, "courbe").locator(".fg-tip")
    expect(astuce).to_be_visible()
    assert astuce.locator(".fg-tip-head").inner_text() == "temps (s) = 30"
    assert astuce.locator(".fg-tip-row").all_inner_texts() == ["30\ncourbe", "60\ndouble"] or [t.split() for t in astuce.locator(".fg-tip-row").all_inner_texts()] == [["30", "courbe"], ["60", "double"]]
    page.mouse.move(x - 30, y + h * 0.5)                                             # hors du cadre : plus d'étiquette
    expect(astuce).to_be_hidden()
    # Un rectangle : de 20 à 60 en X, de 50 à 150 en Y.
    assert not graphe(page, "courbe").locator(".fg-auto").is_visible()
    page.mouse.move(x + l * 0.2, y + h * 0.25)
    page.mouse.down()
    page.mouse.move(x + l * 0.6, y + h * 0.75, steps=5)
    page.mouse.up()
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "1")
    xa, xb, ya, yb = vue(page, "courbe")
    assert abs(xa - 20) < 0.6 and abs(xb - 60) < 0.6 and abs(ya - 50) < 1.5 and abs(yb - 150) < 1.5, (xa, xb, ya, yb)
    expect(graphe(page, "courbe").locator(".fg-auto")).to_be_visible()
    # De nouvelles valeurs : le zoom tient.
    execute(page)
    assert dit(page, "courbe", "zoomed") == "1" and abs(vue(page, "courbe")[0] - 20) < 0.6
    # Un trait horizontal : l'axe X seul.
    x, y, l, h = cadre(page, "courbe")
    page.mouse.move(x + l * 0.25, y + h * 0.5)
    page.mouse.down()
    page.mouse.move(x + l * 0.75, y + h * 0.5 + 3, steps=5)
    page.mouse.up()
    page.wait_for_timeout(150)
    xa2, xb2, ya2, yb2 = vue(page, "courbe")
    assert abs(xa2 - 30) < 0.8 and abs(xb2 - 50) < 0.8 and (ya2, yb2) == (ya, yb), (xa2, xb2, ya2, yb2)
    # Un clic sans glisser ne change rien ; « Échelle auto » revient à tout.
    page.mouse.click(x + l * 0.5, y + h * 0.5)
    page.wait_for_timeout(100)
    assert vue(page, "courbe") == [xa2, xb2, ya2, yb2]
    graphe(page, "courbe").locator(".fg-auto").click()
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "")
    assert vue(page, "courbe") == [0, 100, 0, 200]
    expect(graphe(page, "courbe").locator(".fg-auto")).to_be_hidden()
    # Un trait vertical : l'axe Y seul ; le double-clic revient à tout ; le menu aussi.
    x, y, l, h = cadre(page, "courbe")
    page.mouse.move(x + l * 0.5, y + h * 0.1)
    page.mouse.down()
    page.mouse.move(x + l * 0.5 + 2, y + h * 0.5, steps=5)
    page.mouse.up()
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "1")
    xa, xb, ya, yb = vue(page, "courbe")
    assert (xa, xb) == (0, 100) and abs(ya - 100) < 1.5 and abs(yb - 180) < 1.5, (xa, xb, ya, yb)
    page.mouse.dblclick(x + l * 0.5, y + h * 0.5)
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "")
    page.mouse.move(x + l * 0.2, y + h * 0.2)
    page.mouse.down()
    page.mouse.move(x + l * 0.4, y + h * 0.4, steps=4)
    page.mouse.up()
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "1")
    assert menu_de(page, "courbe")[0] == "Échelle automatique"
    page.locator(".menu .menu-item", has_text="Échelle automatique").click()
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "")


def test_copier_et_enregistrer(app, tmp_path):
    """Le menu d'un graphe copie ses valeurs en colonnes, pour un tableur, et enregistre son image."""
    srv, page = app
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    ecrit(srv, page, "Copie", {"Main": rampes([{"var": "courbe", "style": "graph", "x": 300, "y": 30, "more": ["double"], "label": "Relevé du jour", "dx": 0.5}])})
    face(page)
    saisit(page, "n", "4")
    execute(page)
    expect(graphe(page, "courbe")).to_have_attribute("data-points", "8")
    lignes = menu_de(page, "courbe")
    assert lignes[:3] == ["Échelle automatique", "Copier les valeurs", "Enregistrer l'image…"], lignes
    expect(page.locator(".menu .menu-item", has_text="Échelle automatique")).to_be_disabled()      # rien n'est agrandi
    page.locator(".menu .menu-item", has_text="Copier les valeurs").click()
    expect(page.locator(".toast")).to_contain_text("presse-papiers")
    assert page.evaluate("() => navigator.clipboard.readText()") == "x\tRelevé du jour\tdouble\n0\t0\t0\n0.5\t1\t2\n1\t2\t4\n1.5\t3\t6\n"
    # Une courbe cachée par la légende n'est pas copiée.
    item(page, "courbe").locator(".fg-key", has_text="double").click()
    expect(graphe(page, "courbe")).to_have_attribute("data-curves", "1")
    menu_de(page, "courbe")
    page.locator(".menu .menu-item", has_text="Copier les valeurs").click()
    page.wait_for_timeout(150)
    assert page.evaluate("() => navigator.clipboard.readText()") == "x\tRelevé du jour\n0\t0\n0.5\t1\n1\t2\n1.5\t3\n"
    menu_de(page, "courbe")
    with page.expect_download() as attendu:
        page.locator(".menu .menu-item", has_text="Enregistrer l'image…").click()
    image = attendu.value
    assert image.suggested_filename == "Relevé du jour.png"
    chemin = os.path.join(str(tmp_path), "image.png")
    image.save_as(chemin)
    with open(chemin, "rb") as f:
        octets = f.read()
    assert octets[:8] == b"\x89PNG\r\n\x1a\n" and len(octets) > 2000
    largeur, hauteur = int.from_bytes(octets[16:20], "big"), int.from_bytes(octets[20:24], "big")
    b = box_of(item(page, "courbe").locator(".fg-plot"))
    assert largeur == round(b["width"]) * 2 and hauteur == (round(b["height"]) + 20) * 2, (largeur, hauteur, b)      # au double, avec son titre


# --- poser un graphe ----------------------------------------------------------------------------------------------------

def test_poser_depuis_la_face_avant(app):
    """Le menu de la feuille ajoute un graphe : une variable locale, son indicateur là où l'on a cliqué, et son écriture
    sur le diagramme, sous le reste. Le graphe d'un signal ajoute au projet le type « Signal », une fois."""
    srv, page = app
    ecrit(srv, page, "Poser", {"Main": rampes([{"var": "courbe", "hidden": True}, {"var": "double", "hidden": True}, {"var": "points", "hidden": True}])})
    face(page)
    s = box_of(page.locator(".face-sheet"))
    page.mouse.click(s["x"] + 300, s["y"] + 30, button="right")
    lignes = page.locator(".menu .menu-item").all_inner_texts()
    assert [t.split("\n")[0] for t in lignes[:10]] == ["Ajouter un texte", "Ajouter un cadre", "Ajouter un panneau", "Ajouter des onglets", "Ajouter une barre de menus", "Ajouter une fenêtre",
                                                     "Ajouter un graphe déroulant", "Ajouter un graphe", "Ajouter un graphe de signal", "Ajouter un graphe XY"], lignes
    page.locator(".menu .menu-item", has_text="Ajouter un graphe déroulant").click()
    expect(page.locator(".toast")).to_contain_text("Son écriture est posée sur le diagramme")
    expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))
    nouveau = page.locator(".face-item.selected")
    expect(nouveau).to_have_count(1)
    cle = nouveau.get_attribute("data-key")
    assert cle == "v:v1", cle
    expect(nouveau.locator(".fe-label")).to_have_text("graphe déroulant")
    expect(nouveau.locator(".fg")).to_have_attribute("data-kind", "chart")
    b = box_of(nouveau)
    assert (round(b["x"] - s["x"]), round(b["y"] - s["y"])) == (300, 30)
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    for libelle, nom, genre, ou in (("Ajouter un graphe XY", "graphe XY", "xy", (700, 30)), ("Ajouter un graphe de signal", "signal", "graph", (40, 300)),
                                    ("Ajouter un graphe de signal", "signal 2", "graph", (440, 300))):
        page.mouse.click(s["x"] + ou[0], s["y"] + ou[1], button="right")
        page.locator(".menu .menu-item", has_text=libelle).click()
        expect(page.locator(".face-item.selected .fe-label")).to_have_text(nom)
        expect(page.locator(".face-item.selected .fg")).to_have_attribute("data-kind", genre)
    save(page)
    vi = saved_vi(srv, "Poser", "Main")
    assert [(v["id"], v["name"], v["type"], v["scope"]) for v in vi["variables"][-4:]] == [
        ("v1", "graphe déroulant", "f64", "local"), ("v2", "graphe XY", "c64[]", "local"), ("v3", "signal", "Signal", "local"), ("v4", "signal 2", "Signal", "local")]
    assert [(it["var"], it.get("style"), it.get("design")) for it in vi["panel"]["items"]] == [
        ("courbe", None, None), ("double", None, None), ("points", None, None), ("v1", "chart", "soft"), ("v2", "xy", "soft"), ("v3", "graph", "soft"), ("v4", "graph", "soft")]
    ecritures = [n for n in vi["diagram"]["nodes"] if n["type"] == "var" and n["props"]["var"] in ("v1", "v2", "v3", "v4")]
    assert [n["props"] for n in ecritures] == [{"var": v, "access": "write"} for v in ("v1", "v2", "v3", "v4")]
    plus_bas = max(n["y"] for n in vi["diagram"]["nodes"] if n not in ecritures)
    assert all(n["y"] > plus_bas for n in ecritures) and [n["y"] for n in ecritures] == sorted(n["y"] for n in ecritures), [(n["x"], n["y"]) for n in ecritures]
    # Le type « Signal » : ajouté au projet une seule fois.
    with open(os.path.join(srv.workspace, "Poser", "types.json"), encoding="utf-8") as f:
        types = json.load(f)["types"]
    assert [(t["name"], [(c["name"], c["type"], c.get("default")) for c in t["fields"]]) for t in types] == [
        ("Signal", [("Y", "f64[]", None), ("t0", "f64", None), ("dt", "f64", 1)])]
    # « Montrer sur le diagramme » : l'écriture posée est choisie.
    utiliser(page)
    b = box_of(item(page, "v1"))
    page.mouse.click(b["x"] + 6, b["y"] + 6, button="right")
    page.locator(".menu .menu-item", has_text="Montrer sur le diagramme").click()
    expect(page.locator("#canvas-wrap")).to_be_visible()
    expect(page.locator(".node.k-var.selected .nt-var")).to_have_text("graphe déroulant")


def test_poser_depuis_le_diagramme(app):
    """Clic droit sur une sortie : « Tracer sur un graphe… » crée une variable locale, déjà reliée, dont l'indicateur est
    un graphe — celui qui convient au type. Le menu des blocs pose l'écriture d'un graphe, à relier."""
    srv, page = app
    ecrit(srv, page, "Sortie", {"Main": rampes()})
    pin(page, "ra", "out").click(button="right")
    assert page.locator(".menu .menu-item").all_inner_texts() == ["Créer une variable", "Créer une sortie du VI", "Tracer sur un graphe"]
    page.locator(".menu .menu-item", has_text="Tracer sur un graphe").click()
    name_variable(page, "rampe tracée")
    expect(page.locator(".toast")).to_contain_text("Le graphe est sur la face-avant de ce VI (Ctrl+E).")
    pin(page, "cx", "out").click(button="right")
    assert page.locator(".menu .menu-item").all_inner_texts() == ["Créer une variable", "Créer une sortie du VI", "Tracer sur un graphe XY", "Tracer sur un graphe"]
    page.keyboard.press("Escape")
    pin(page, "rn", "out").click(button="right")
    assert "Tracer sur un graphe déroulant" in page.locator(".menu .menu-item").all_inner_texts()
    page.locator(".menu .menu-item", has_text="Tracer sur un graphe déroulant").click()
    name_variable(page)
    # Le menu des blocs : « Variables › Graphes ».
    page.locator("#palette-search").fill("graphe")
    for k, nom in enumerate(["Graphe déroulant", "Graphe", "Graphe XY"]):
        expect(page.locator(".pal-item .pal-name").nth(k)).to_have_text(nom)
    page.locator(".pal-item", has_text="Graphe XY").first.click()
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + 700, box["y"] + 420)
    name_variable(page, "nuage")
    page.locator("#palette-search").fill("")
    nuage = page.locator(".node.k-var.selected").get_attribute("data-id")
    save(page)
    vi = saved_vi(srv, "Sortie", "Main")
    assert [(v["name"], v["type"], v["scope"]) for v in vi["variables"][-3:]] == [("rampe tracée", "auto", "local"), ("n 2", "auto", "local"), ("nuage", "auto", "local")]
    ids = [v["id"] for v in vi["variables"][-3:]]
    assert [(it["var"], it["style"], it["design"]) for it in vi["panel"]["items"] if "style" in it] == [(ids[0], "graph", "soft"), (ids[1], "chart", "soft"), (ids[2], "xy", "soft")]
    assert vi["format"] == 42
    # Sur la face-avant : les deux graphes reliés sont là, à leur place d'office ; le troisième attend qu'on le relie.
    face(page)
    expect(item(page, ids[0]).locator(".fg")).to_have_attribute("data-kind", "graph")
    expect(item(page, ids[1]).locator(".fg")).to_have_attribute("data-kind", "chart")
    expect(item(page, ids[2])).to_have_count(0)
    # Relié à des complexes, il prend leur type : son graphe XY arrive sur la face-avant.
    page.keyboard.press("Control+e")
    expect(page.locator("#canvas-wrap")).to_be_visible()
    tire(page, ("cx", "out"), (nuage, "in"))
    face(page)
    expect(item(page, ids[2]).locator(".fg")).to_have_attribute("data-kind", "xy")
    execute(page)
    expect(item(page, ids[0]).locator(".fg")).to_have_attribute("data-points", "50")
    expect(item(page, ids[1]).locator(".fg")).to_have_attribute("data-points", "1")       # une écriture : un point
    expect(item(page, ids[2]).locator(".fg")).to_have_attribute("data-points", "50")


def test_type_signal_et_aide(app):
    """La page des types ajoute le type « Signal » ; l'aide a son sujet « Graphes »."""
    srv, page = app
    ecrit(srv, page, "Signaux", {"Main": rampes()})
    page.locator('.tree-row.types[data-project="Signaux"]').click()
    expect(page.locator("#page h1")).to_have_text("Types")
    page.locator('[data-key="t-add-menu"]').click()
    assert [t.split("\n")[0] for t in page.locator(".menu .menu-item").all_inner_texts()] == ["Cluster", "Signal", "Énumération", "Classe", "Interface"]
    page.locator(".menu .menu-item", has_text="Signal").click()
    expect(page.locator(".type-cards .type-card")).to_have_count(1)
    with open(os.path.join(srv.workspace, "Signaux", "types.json"), encoding="utf-8") as f:
        types = json.load(f)["types"]
    assert [(t["name"], t["kind"], [c["name"] for c in t["fields"]]) for t in types] == [("Signal", "cluster", ["Y", "t0", "dt"])]
    # Une deuxième fois : il y est déjà.
    page.locator('[data-key="t-add-menu"]').click()
    page.locator(".menu .menu-item", has_text="Signal").click()
    page.wait_for_timeout(300)
    expect(page.locator(".type-cards .type-card")).to_have_count(1)
    page.locator("#btn-help").click()
    page.locator(".help-topic", has_text="Graphes").click()
    expect(page.locator(".help-body h2, .help-body h1").first).to_have_text("Graphes")
    expect(page.locator(".help-body")).to_contain_text("chaque écriture de sa variable lui ajoute un point")
    expect(page.locator(".help-body")).to_contain_text("Tracer sur un graphe…")


# --- l'exemple --------------------------------------------------------------------------------------------------------

def test_exemple(app):
    """DemoGraphes : le signal et son spectre, deux signaux dont l'axe est en vraies unités ; l'oscilloscope, dont le
    graphe déroulant trace la valeur efficace et la crête à chaque tour ; la constellation, sur un repère orthonormé."""
    srv, page = app
    open_vi(page, "Main", project="DemoGraphes")
    face(page)
    execute(page)
    expect(graphe(page, "v3")).to_have_attribute("data-points", "500")
    expect(graphe(page, "v4")).to_have_attribute("data-points", "251")
    assert vue(page, "v3")[:2] == [0, 0.499] and vue(page, "v4")[:3] == [0, 500, 0]          # des secondes ; des hertz
    mesure = float(item(page, "v5").locator("output").inner_text().split()[0])
    assert abs(mesure - 120) < 0.5, mesure
    assert encre(page, "v4", 120 / 500, 0.5)                                                  # la raie, à 120 Hz
    expect(page.locator("#console-out")).to_contain_text("fréquence mesurée = ")                # la console suit l'exécution d'un peu plus loin que la face-avant
    assert page.locator("#console-out").inner_text().count("fréquence mesurée = ") == 1
    open_vi(page, "Constellation", project="DemoGraphes")
    face(page)
    execute(page)
    expect(graphe(page, "v3")).to_have_attribute("data-points", "400")
    xa, xb, ya, yb = vue(page, "v3")
    l, h = [float(x) for x in dit(page, "v3", "plot").split(",")[2:]]
    assert (ya, yb) == (-2, 2) and abs((xb - xa) / l - 4 / h) < 1e-6
    assert all(encre(page, "v3", (sx - xa) / (xb - xa), (sy + 2) / 4, rayon=8) for sx in (-1, 1) for sy in (-1, 1)) and not encre(page, "v3", (0 - xa) / (xb - xa), 0.5, rayon=8)
    open_vi(page, "Oscilloscope", project="DemoGraphes")
    face(page)
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=120000)
    page.wait_for_function("() => Number(document.querySelector('.face-item[data-key=\"v:v6\"] .fg').dataset.points) >= 16", timeout=30000)
    assert dit(page, "v5", "points") == "400" and vue(page, "v5") == [0, 0.0399, -2.5, 2.5]
    assert dit(page, "v6", "curves") == "2" and legende(page, "v6") == ["valeur efficace", "crête"]
    item(page, "v4").locator("button").click()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=20000)
    tours = int(item(page, "v8").locator("output").inner_text())
    expect(graphe(page, "v6")).to_have_attribute("data-points", str(2 * tours))               # un point par tour, pour chacune
