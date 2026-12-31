"""L'IHM d'un programme, à l'écran (0.61). Dans l'éditeur : la case « IHM du programme » de la face-avant du VI principal,
le cadre de la zone que la fenêtre montrera (son étiquette le déplace, ses poignées le redimensionnent), la fiche de la
fenêtre (titre, taille, fin du diagramme, commande d'arrêt) ; F5 lance le programme à IHM ; les boîtes de dialogue d'un
VI exécuté depuis sa face-avant. Dans la fenêtre du programme, jouée par Chromium : la face-avant réduite à sa zone, qui
vit ; la fin du diagramme ; les boîtes de dialogue et les demandes de la console ; l'erreur que rien n'attrape ; la
fenêtre qui se ferme, le programme qui s'en va. Enfin le programme ouvre lui-même un vrai Chromium.

    python3 -m pytest tests/test_ui_ihm.py
"""
import json
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.parse

import pytest
from playwright.sync_api import expect

from harness import chromium_des_essais
from test_core import cli
from test_face_avant import boucle, projet
from test_ihm import IHM, ZONE, avec_ihm, demandes, dialogues, erreur
from test_ihm_transport import Ihm
from test_ui import activate, app, box_of, browser, open_vi  # noqa: F401
from test_ui_face_avant import choisit, execute, face, item, lu, modifier, sans_famille, utiliser
from test_ui_graphes import cadre, graphe, rampes, vue
from test_ui_structures import save
from test_ui_variables import inspector
from test_variables import rd, var, wr


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur de lui-même : le programme écrit l'adresse de sa page."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


def ouvre(srv, page, nom, vis, ihm=None, vi="Main"):
    """Écrit un projet dans le workspace (avec, s'il y a lieu, l'IHM de son VI principal), et ouvre un de ses VI."""
    d = projet(srv.workspace, vis, nom=nom)
    if ihm is not None:
        avec_ihm(d, ihm)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != nom:
        activate(page, nom)
    open_vi(page, vi, project=nom)
    return d


def fiche(page, cle):
    return page.locator(f'#inspector [data-key="ihm-{cle}"]')


def saisit(page, cle, valeur):
    champ = fiche(page, cle)
    if champ.evaluate("(e) => e.tagName") == "SELECT":
        champ.select_option(valeur)
    else:
        champ.fill(str(valeur))
        champ.press("Enter")
    page.wait_for_timeout(120)


def zone(page):
    """La zone telle que le cadre la montre : (x, y, largeur, hauteur) sur la feuille."""
    s = page.locator("#face-zone").evaluate("(e) => [e.style.left, e.style.top, e.style.width, e.style.height]")
    return tuple(int(v[:-2]) for v in s)


def glisse(page, poignee, dx, dy):
    b = box_of(poignee)
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx / 2, y + dy / 2, steps=3)
    page.mouse.move(x + dx, y + dy, steps=3)
    page.mouse.up()
    page.wait_for_timeout(120)


def enregistre(d, vi="Main"):
    with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


# --- dans l'éditeur ----------------------------------------------------------------------------------------------------------

def test_l_ihm_dans_l_editeur(app):
    """Sur la face-avant du VI principal, la case « IHM du programme » : cochée, un cadre montre la zone que la fenêtre
    du programme montrera — d'abord celle qui entoure les éléments. La fiche règle le titre, la taille et la place de la
    zone, ce que fait la fenêtre à la fin du diagramme, et la commande que sa fermeture met à vrai (une commande
    booléenne). En mode « Modifier », l'étiquette du cadre le déplace, ses poignées le redimensionnent, à la grille. Tout
    s'annule et se refait ; le VI enregistré passe au format 43. Un sous-VI n'a ni case ni fiche."""
    srv, page = app
    d = ouvre(srv, page, "Compteur", {"Main": boucle(), "Autre": boucle()})
    face(page)
    case = page.locator("#face-ihm")
    expect(case).not_to_be_checked()
    expect(page.locator("#face-zone")).to_have_count(0)
    expect(fiche(page, "on")).not_to_be_checked()
    expect(fiche(page, "hint")).to_have_text("Le programme reste dans la console")
    expect(fiche(page, "hint")).to_have_attribute("title", "Cochée, le programme compilé ouvre cette face-avant dans une fenêtre à lui, à la place de la console.")
    expect(fiche(page, "title")).to_have_count(0)
    case.check()
    expect(page.locator("#face-zone")).to_have_count(1)
    x, y, w, h = zone(page)
    # La zone entoure les éléments, à la grille, avec une marge.
    boites = [box_of(e) for e in page.locator(".face-item").all()]
    feuille = box_of(page.locator(".face-sheet"))
    gauche, haut = min(b["x"] for b in boites) - feuille["x"], min(b["y"] for b in boites) - feuille["y"]
    droite, bas = max(b["x"] + b["width"] for b in boites) - feuille["x"], max(b["y"] + b["height"] for b in boites) - feuille["y"]
    assert x % 10 == y % 10 == w % 10 == h % 10 == 0 and x <= gauche - 10 and y <= haut - 10 and x + w >= droite + 10 and y + h >= bas + 10 and w < droite + 60, (x, y, w, h)
    expect(page.locator("#face-zone .face-zone-tag")).to_have_text(f"Fenêtre du programme, {w} × {h}")
    expect(page.locator("#face-zone .face-zone-grip")).to_have_count(0)                       # « Utiliser » : rien ne se déplace
    expect(fiche(page, "on")).to_be_checked()
    expect(fiche(page, "hint")).to_have_text("Dans sa fenêtre, sans console")
    expect(fiche(page, "hint")).to_have_attribute("title", re.compile("^Compilé, le programme ouvre cette face-avant dans une fenêtre à lui, et finit quand on la ferme"))
    assert (fiche(page, "w").input_value(), fiche(page, "h").input_value(), fiche(page, "x").input_value(), fiche(page, "y").input_value()) == (str(w), str(h), str(x), str(y))
    # Largeur et hauteur côte à côte, gauche et haut dessous : deux lignes, deux colonnes de même largeur (.insp-sides).
    # Lues en une fois : la fiche est redessinée quand l'analyse du VI revient, et un champ lu entre-temps n'y serait plus.
    cases = page.evaluate("""() => ['w', 'h', 'x', 'y'].map((k) => {
        const r = document.querySelector('#inspector [data-key="ihm-' + k + '"]').getBoundingClientRect();
        return [Math.round(r.left), Math.round(r.top), Math.round(r.width)];
    })""")
    assert cases[0][1] == cases[1][1] < cases[2][1] == cases[3][1], cases
    assert cases[0][0] == cases[2][0] < cases[1][0] == cases[3][0], cases
    assert abs(cases[0][2] - cases[1][2]) <= 1 and cases[0][2] > 60, cases
    # La fiche.
    saisit(page, "title", "  Compteur d'essai ")
    saisit(page, "w", 500)
    saisit(page, "h", "380")
    saisit(page, "x", 20)
    saisit(page, "y", 10)
    assert zone(page) == (20, 10, 500, 380)
    saisit(page, "w", "large")                                                                # pas un nombre : la zone reste
    assert zone(page) == (20, 10, 500, 380) and fiche(page, "w").input_value() == "500"
    saisit(page, "w", 20)                                                                     # trop étroite : ramenée à la borne
    assert zone(page) == (20, 10, 80, 380)
    saisit(page, "w", 500)
    assert fiche(page, "end").locator("option").all_inner_texts() == ["Reste ouverte", "Se ferme"]
    assert fiche(page, "stop").locator("option").all_inner_texts() == ["Tout s'arrête", "« arrêter » à vrai"]
    saisit(page, "end", "close")
    saisit(page, "stop", "arreter")
    save(page)
    data = enregistre(d)
    assert data["format"] == 43 and data["panel"]["ihm"] == {"on": True, "title": "Compteur d'essai", "zone": ZONE, "end": "close", "stop": "arreter"}
    # Le cadre, en mode « Modifier ».
    modifier(page)
    expect(page.locator("#face-zone .face-zone-grip")).to_have_count(3)
    glisse(page, page.locator("#face-zone .face-zone-tag"), 34, 57)                           # à la grille : +30, +60
    assert zone(page) == (50, 70, 500, 380)
    glisse(page, page.locator("#face-zone .face-zone-grip.se"), -103, 41)
    assert zone(page) == (50, 70, 400, 420)
    glisse(page, page.locator("#face-zone .face-zone-grip.e"), 60, 80)                        # le bord droit : la largeur seule
    assert zone(page) == (50, 70, 460, 420)
    glisse(page, page.locator("#face-zone .face-zone-grip.s"), 60, -40)                       # le bord bas : la hauteur seule
    assert zone(page) == (50, 70, 460, 380)
    glisse(page, page.locator("#face-zone .face-zone-tag"), -400, -400)                       # jamais hors de la feuille
    assert zone(page) == (0, 0, 460, 380)
    expect(page.locator("#face-zone .face-zone-tag")).to_have_text("Fenêtre du programme, 460 × 380")
    assert (fiche(page, "w").input_value(), fiche(page, "x").input_value()) == ("460", "0")
    # Annuler, rétablir.
    page.locator(".face-sheet").click(position={"x": 900, "y": 500})
    page.keyboard.press("Control+z")
    page.wait_for_timeout(120)
    assert zone(page) == (50, 70, 460, 380)
    page.keyboard.press("Control+y")
    page.wait_for_timeout(120)
    assert zone(page) == (0, 0, 460, 380)
    fiche(page, "fit").click()
    page.wait_for_timeout(120)
    assert zone(page) == (x, y, w, h)
    # Décochée : le cadre s'en va, les réglages restent pour la prochaine fois.
    utiliser(page)
    case.uncheck()
    expect(page.locator("#face-zone")).to_have_count(0)
    expect(fiche(page, "title")).to_have_count(0)
    save(page)
    data = enregistre(d)
    assert data["panel"]["ihm"] == {"on": False, "title": "Compteur d'essai", "zone": {"x": x, "y": y, "w": w, "h": h}, "end": "close", "stop": "arreter"}
    case.check()
    expect(fiche(page, "title")).to_have_value("Compteur d'essai")
    assert zone(page) == (x, y, w, h)
    # Un sous-VI : ni case, ni fiche.
    open_vi(page, "Autre", project="Compteur")
    face(page)
    expect(page.locator("#face-ihm")).to_have_count(0)
    assert "null" not in page.locator(".face-bar").inner_text()            # rien à la place de la case (0.62 : « null »)
    expect(fiche(page, "on")).to_have_count(0)
    expect(page.locator("#face-zone")).to_have_count(0)
    # L'aide.
    open_vi(page, "Main", project="Compteur")
    page.locator("#inspector .insp-title-line .help-q").click()
    fenetre = page.locator(".help-window")
    fenetre.locator('.help-topic[data-topic="ihm"]').click()
    expect(fenetre.locator(".help-title")).to_have_text("IHM du programme")
    for texte in ("« IHM du programme »", "--sans-ihm", "Microsoft Edge", "les blocs du groupe « Popup », famille IHM", "l'ouvrent dans la fenêtre, et le diagramme attend la réponse"):
        expect(fenetre).to_contain_text(texte)


def test_la_fenetre_au_demarrage_dans_la_fiche(app):
    """0.62. La fiche règle la fenêtre au démarrage (à la taille de la zone, agrandie, en plein écran) et son contenu (à sa
    taille, à l'échelle de la fenêtre). Réglé, le VI enregistré passe au format 44 ; revenu aux réglages d'office, il
    retrouve le format 43. Tout s'annule et se refait ; l'aide le dit."""
    srv, page = app
    d = ouvre(srv, page, "Compteur", {"Main": boucle()}, ihm=IHM)
    face(page)
    assert fiche(page, "start").locator("option").all_inner_texts() == ["À cette taille", "Agrandie", "Plein écran"]
    assert fiche(page, "scale").locator("option").all_inner_texts() == ["À sa taille", "À l'échelle"]
    assert (fiche(page, "start").input_value(), fiche(page, "scale").input_value()) == ("", "")
    saisit(page, "start", "fullscreen")
    saisit(page, "scale", "scale")
    assert (fiche(page, "start").input_value(), fiche(page, "scale").input_value()) == ("fullscreen", "scale")
    save(page)
    data = enregistre(d)
    assert data["format"] == 44 and data["panel"]["ihm"] == {**IHM, "start": "fullscreen", "fit": "scale"}
    saisit(page, "start", "maximized")
    save(page)
    assert enregistre(d)["panel"]["ihm"] == {**IHM, "start": "maximized", "fit": "scale"}
    # Annuler, rétablir.
    page.locator(".face-sheet").click(position={"x": 900, "y": 500})
    page.keyboard.press("Control+z")
    expect(fiche(page, "start")).to_have_value("fullscreen")
    page.keyboard.press("Control+z")
    expect(fiche(page, "scale")).to_have_value("")
    page.keyboard.press("Control+z")
    expect(fiche(page, "start")).to_have_value("")
    page.keyboard.press("Control+y")
    page.keyboard.press("Control+y")
    expect(fiche(page, "start")).to_have_value("fullscreen")
    expect(fiche(page, "scale")).to_have_value("scale")
    # Les réglages d'office : plus rien d'écrit, et le format d'avant.
    saisit(page, "start", "")
    saisit(page, "scale", "")
    save(page)
    data = enregistre(d)
    assert data["format"] == 43 and data["panel"]["ihm"] == IHM
    # Rouvert, le VI retrouve ses réglages.
    saisit(page, "scale", "scale")
    save(page)
    page.reload()
    page.wait_for_selector(".tab.active")
    open_vi(page, "Main", project="Compteur")
    face(page)
    expect(fiche(page, "scale")).to_have_value("scale")
    expect(fiche(page, "start")).to_have_value("")
    # L'aide.
    page.locator("#inspector .insp-title-line .help-q").click()
    fenetre = page.locator(".help-window")
    fenetre.locator('.help-topic[data-topic="ihm"]').click()
    for texte in ("« Au démarrage »", "ni barre de titre ni croix", "Alt+F4", "« Contenu »", "à l'échelle : la zone grandit et rétrécit avec la fenêtre"):
        expect(fenetre).to_contain_text(texte)


# Des variables qui en rejoignent d'autres : un graphe trace « couple » avec « vitesse », un arbre tient ses branches de
# « chemins », et fermer la fenêtre du programme met « arrêter » à vrai. « frein », « liste » et « fin », des variables
# locales, ne sont pas sur la feuille.
REUNIES = ([wr("w1", "vitesse", 40, 40), wr("w2", "couple", 40, 100), wr("w3", "effort", 40, 160), wr("w4", "frein", 40, 220), rd("r5", "choix", 40, 280),
            wr("w6", "chemins", 40, 340), wr("w7", "liste", 40, 400), rd("r8", "arreter", 40, 460), rd("r9", "fin", 40, 520), wr("w10", "alarme", 40, 580)], [],
           [var("vitesse", "vitesse", "f64", "out", 0), var("couple", "couple", "f64", "local", 0), var("effort", "effort", "f64", "out", 0),
            var("frein", "frein", "f64", "local", 0), var("choix", "choix", "string", "in", ""), var("chemins", "chemins", "string[]"), var("liste", "liste", "string[]"),
            var("arreter", "arrêter", "bool", "in", False), var("fin", "fin", "bool", "local", False), var("alarme", "alarme", "bool", "out", False)],
           [{"var": "vitesse", "style": "chart", "x": 20, "y": 20, "w": 380, "h": 200, "more": ["effort", "couple"]}, {"var": "couple", "x": 420, "y": 20},
            {"var": "effort", "x": 420, "y": 80}, {"var": "choix", "style": "tree", "x": 20, "y": 240, "w": 200, "h": 160, "more": ["chemins"]},
            {"var": "chemins", "x": 240, "y": 240}, {"var": "arreter", "x": 420, "y": 240}, {"var": "alarme", "x": 420, "y": 300}])


def test_une_variable_qui_en_rejoint_une_autre(app):
    """Donner à une variable le nom d'une autre l'y joint, et son élément quitte la feuille avec elle. Ce que la feuille en
    disait ailleurs suit : la courbe de plus d'un graphe, les branches d'un arbre, la commande que la fermeture de la
    fenêtre met à vrai. Elles se perdaient sans un mot, et la fenêtre arrêtait alors le programme net. Une variable que la
    feuille n'avait pas y vient sans se montrer. Un indicateur ne peut pas être la commande d'arrêt : elle se perd, et on le
    dit. Ctrl+Z rend chacune."""
    srv, page = app
    ihm = {"on": True, "zone": ZONE, "stop": "arreter"}
    d = ouvre(srv, page, "Reunies", {"Main": REUNIES}, ihm=ihm)
    elements = {e["var"]: e for e in REUNIES[3]}
    toast = page.locator(".toast.info").last

    def joint(noeud, ancien, nom, dit=""):
        """« ancien » prend le nom d'une autre : ce que le VI enregistré dit alors de sa feuille, et de l'IHM."""
        page.locator('.node.k-var[data-id="w10"]').click()                         # un autre d'abord : deux clics de suite sur le même ouvriraient la liste
        page.locator(f'.node.k-var[data-id="{noeud}"]').click()
        expect(inspector(page, "var-name")).to_have_value(ancien)
        inspector(page, "var-name").fill(nom)
        inspector(page, "var-name").press("Enter")
        expect(toast).to_have_text(f"Une variable « {nom} » existait déjà : « {ancien} » l'a rejointe{dit} (Ctrl+Z pour annuler).")
        save(page)
        panneau = enregistre(d)["panel"]
        return {e["var"]: e for e in panneau["items"]}, panneau["ihm"]

    def annule(noeud, ancien):
        page.locator("#btn-undo").click()
        expect(page.locator(f'.node.k-var[data-id="{noeud}"] .nt-var')).to_have_text(ancien)
        save(page)
        assert enregistre(d)["panel"] == {"items": REUNIES[3], "ihm": ihm}

    # Une courbe de plus : elle devient celle de l'autre, même si la feuille ne montre pas cette autre.
    lus, _ = joint("w2", "couple", "frein")
    assert lus["vitesse"]["more"] == ["effort", "frein"] and lus["frein"] == {"var": "frein", "hidden": True, "design": "soft"} and "couple" not in lus
    face(page)
    modifier(page)
    choisit(page, "vitesse")
    coches = page.locator('#inspector [data-key="fa-more"] label')
    assert [(c.inner_text(), c.locator("input").is_checked()) for c in coches.all()] == [("effort", True), ("frein", True)]
    page.keyboard.press("Control+e")
    annule("w2", "couple")
    # Déjà tracée, elle ne l'est qu'une fois ; celle du graphe lui-même n'est pas de plus.
    assert joint("w2", "couple", "effort")[0]["vitesse"]["more"] == ["effort"]
    annule("w2", "couple")
    assert joint("w2", "couple", "vitesse")[0]["vitesse"]["more"] == ["effort"]
    annule("w2", "couple")
    # Les branches d'un arbre.
    lus, _ = joint("w6", "chemins", "liste")
    assert lus["choix"]["more"] == ["liste"] and lus["liste"] == {"var": "liste", "hidden": True, "design": "soft"} and "chemins" not in lus
    annule("w6", "chemins")
    # La commande d'arrêt : une commande la reprend, un indicateur ne le peut pas.
    lus, reste = joint("r8", "arrêter", "fin")
    assert reste == {**ihm, "stop": "fin"} and lus["fin"] == {"var": "fin", "role": "control", "hidden": True, "design": "soft"}
    face(page)
    page.locator(".face-sheet").click(position={"x": 700, "y": 500})
    assert fiche(page, "stop").evaluate("(e) => e.selectedOptions[0].textContent") == "« fin » à vrai"
    page.keyboard.press("Control+e")
    annule("r8", "arrêter")
    lus, reste = joint("r8", "arrêter", "alarme", ", et l'IHM n'a plus de commande d'arrêt")
    assert reste == {"on": True, "zone": ZONE} and lus["alarme"] == elements["alarme"]
    annule("r8", "arrêter")
    # Une variable qui quitte le VI n'est plus ni une courbe ni des branches : le graphe et l'arbre l'oublient.
    for noeud in ("w2", "w6"):
        page.locator('.node.k-var[data-id="w10"]').click()
        page.locator(f'.node.k-var[data-id="{noeud}"]').click()
        page.keyboard.press("Delete")
        expect(page.locator(f'.node.k-var[data-id="{noeud}"]')).to_have_count(0)
    save(page)
    lus = {e["var"]: e for e in enregistre(d)["panel"]["items"]}
    assert lus["vitesse"]["more"] == ["effort"] and "more" not in lus["choix"] and not {"couple", "chemins"} & set(lus)


def test_nommer_la_variable_qu_on_vient_de_creer(app):
    """Un graphe, une barre de menus que l'on ajoute à la feuille créent leur variable, que l'on nomme ensuite sur le
    diagramme. Du nom d'une variable qui a quitté le VI, c'est elle qui revient, avec son identifiant : ce qui la nommait
    ailleurs la retrouve, et le graphe, la barre qu'on vient d'ajouter la suivent. Un seul Ctrl+Z défait le nom."""
    srv, page = app
    d = ouvre(srv, page, "Nommees", {"Main": ([wr("w1", "v1", 40, 40), rd("r2", "v2", 40, 100), wr("w3", "v3", 40, 160)], [],
                                             [var("v1", "couple", "f64", "out", 0), var("v2", "ordre", "string", "in", ""), var("v3", "vitesse", "f64", "out", 0)])})
    for noeud in ("w1", "r2"):
        page.locator(f'.node.k-var[data-id="{noeud}"]').click()
        page.keyboard.press("Delete")
        expect(page.locator(f'.node.k-var[data-id="{noeud}"]')).to_have_count(0)
    lu_ = lambda: (lambda vi: ({v["name"]: v["id"] for v in vi["variables"]}, vi["panel"]["items"]))(enregistre(d))      # noqa: E731

    def nomme(noeud, avant, nom):
        page.keyboard.press("Control+e")
        page.locator('.node.k-var[data-id="w3"]').click()
        page.locator(f'.node.k-var[data-id="{noeud}"]').click()
        expect(inspector(page, "var-name")).to_have_value(avant)
        inspector(page, "var-name").fill(nom)
        inspector(page, "var-name").press("Enter")
        expect(page.locator(f'.node.k-var[data-id="{noeud}"] .nt-var')).to_have_text(nom)
        save(page)

    face(page)
    modifier(page)
    page.locator(".face-sheet").click(button="right", position={"x": 300, "y": 200})
    page.get_by_role("menuitem", name="Ajouter un graphe déroulant").click()
    expect(item(page, "v4")).to_have_class(re.compile(r"\bselected\b"))
    nomme("n4", "graphe déroulant", "couple")
    noms, elements = lu_()
    assert noms == {"vitesse": "v3", "couple": "v1"} and sans_famille(elements) == [{"var": "v1", "style": "chart", "x": 300, "y": 200}]
    face(page)
    expect(item(page, "v1")).to_have_class(re.compile(r"\bselected\b"))                     # le graphe est resté choisi
    page.locator(".face-sheet").click(button="right", position={"x": 20, "y": 120})
    page.get_by_role("menuitem", name="Ajouter une barre de menus").click()
    page.locator('#inspector [data-key="fa-menu-new"]').click()
    expect(page.locator('#inspector [data-key="fa-menu-new"]')).to_have_count(0)
    nomme("n5", "article", "ordre")
    noms, elements = lu_()
    elements = sans_famille(elements)
    assert noms == {"vitesse": "v3", "couple": "v1", "ordre": "v2"} and elements[1]["menuVar"] == "v2" and elements[2] == {"var": "v2", "role": "control", "hidden": True}, elements
    page.locator("#btn-undo").click()
    expect(page.locator('.node.k-var[data-id="n5"] .nt-var')).to_have_text("article")
    save(page)
    noms, elements = lu_()
    elements = sans_famille(elements)
    assert noms["article"] == elements[1]["menuVar"] == elements[2]["var"] not in ("v1", "v2", "v3"), elements


def test_f5_lance_le_programme_a_ihm(app):
    """« Exécuter » (F5) compile le programme à IHM et le lance : il ouvre sa fenêtre (ici, il écrit son adresse) ; la
    console de l'éditeur relaie sa sortie, et « Arrêter » l'arrête. La face-avant reste un labo : « Exécuter ce VI » lance
    le VI seul, dans l'éditeur, comme avant."""
    srv, page = app
    ouvre(srv, page, "Compteur", {"Main": boucle()}, ihm=IHM)
    face(page)
    expect(page.locator("#face-ihm")).to_be_checked()
    assert zone(page) == (20, 10, 500, 380)
    page.keyboard.press("F5")
    sortie = page.locator("#console-out")
    expect(sortie).to_contain_text("IHM : http://127.0.0.1:", timeout=120000)
    expect(sortie).to_contain_text("fl_ihm_page.cpp")
    expect(sortie).to_contain_text("Exécution de Compteur")
    adresse = re.search(r"IHM : (http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32})", sortie.inner_text()).group(1)
    # La fenêtre : une autre page, hors de l'éditeur.
    fenetre = page.context.browser.new_context(viewport={"width": 500, "height": 380}).new_page()
    fenetre.goto(adresse)
    expect(fenetre).to_have_title("Compteur d'essai")
    expect(item(fenetre, "tours").locator("output")).not_to_have_text("0")
    expect(page.locator("#face-state")).to_have_text("")                       # ce n'est pas le VI du labo qui tourne
    fenetre.context.close()                                                    # sans au revoir : le programme tourne encore
    page.wait_for_timeout(600)
    expect(page.locator("#btn-stop")).to_be_enabled()
    page.locator("#btn-stop").click()
    expect(sortie).to_contain_text("Programme arrêté", timeout=30000)
    # Le labo.
    item(page, "arreter").locator(".fe-key").click()
    execute(page)
    expect(sortie).to_contain_text("Exécution de face_Main --filaire-face=build/face/face_Main")
    assert lu(page, "tours") == "1"


def test_boites_de_dialogue_sur_la_face_avant(app):
    """Un VI exécuté depuis sa face-avant montre ses boîtes de dialogue sur la face-avant : par-dessus la feuille, qui ne
    se règle plus tant qu'on n'a pas répondu ; la barre reste à portée, et « Arrêter » retire la boîte avec le VI. Entrée
    choisit le premier bouton, Échap referme une saisie. La boîte suit le VI : elle disparaît avec sa face-avant et revient
    avec elle. Rien ne passe par la console."""
    srv, page = app
    ouvre(srv, page, "Boites", {"Main": dialogues(), "Autre": boucle()})
    face(page)
    page.locator("#face-run").click()
    boite = page.locator("#face .prog-dialog")
    expect(boite).to_be_visible(timeout=120000)
    expect(boite.locator("h3")).to_have_text("Banc")
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?")
    assert boite.locator("button").all_inner_texts() == ["OK"]
    expect(boite.locator("button")).to_be_focused()
    assert page.locator(".face-scroll").evaluate("(e) => e.inert") is True
    # La boîte couvre la feuille, pas la barre ni le reste de l'éditeur.
    fond, feuille, barre = box_of(page.locator("#face .prog-back")), box_of(page.locator(".face-scroll")), box_of(page.locator(".face-bar"))
    assert abs(fond["y"] - feuille["y"]) <= 1 and abs(fond["height"] - feuille["height"]) <= 1 and fond["y"] >= barre["y"] + barre["height"] - 1
    expect(page.locator("#face-stop")).to_be_enabled()
    expect(page.locator("#face-state")).to_have_text("En cours…")
    # Elle suit la face-avant de son VI.
    page.keyboard.press("Control+e")
    expect(boite).to_be_hidden()
    page.keyboard.press("Control+e")
    expect(boite).to_be_visible()
    open_vi(page, "Autre", project="Boites")
    face(page)
    expect(page.locator("#face .prog-dialog")).to_have_count(0)
    open_vi(page, "Main", project="Boites")
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?")
    boite.get_by_role("button", name="OK").click()
    # La question : Entrée choisit le premier bouton.
    expect(boite.locator(".prog-text")).to_have_text("Continuer ?")
    expect(boite.locator("h3")).to_have_count(0)
    assert boite.locator("button").all_inner_texts() == ["Non", "Oui"]                       # le premier, à droite
    expect(boite.get_by_role("button", name="Oui")).to_be_focused()
    page.keyboard.press("Enter")
    # La saisie : préremplie, choisie d'un bloc ; Échap l'annule.
    expect(boite.locator(".prog-text")).to_have_text("Votre nom")
    champ = boite.locator("input")
    expect(champ).to_be_focused()
    assert champ.input_value() == "personne" and champ.evaluate("(e) => [e.selectionStart, e.selectionEnd]") == [0, 8]
    page.keyboard.type("Zoé")
    page.keyboard.press("Escape")
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=30000)
    expect(page.locator("#face .prog-dialog")).to_have_count(0)
    assert page.locator(".face-scroll").evaluate("(e) => e.inert") is False
    assert (item(page, "oui").inner_text().split("\n")[-1], lu(page, "nom"), item(page, "valide").inner_text().split("\n")[-1]) == ("vrai", "personne", "faux")
    console = page.locator("#console-out").inner_text()
    assert "Prêt ?" not in console and "(o/n)" not in console
    # Une saisie validée ; puis « Arrêter » devant une boîte.
    page.locator("#face-run").click()
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?", timeout=60000)
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-text")).to_have_text("Continuer ?")
    boite.get_by_role("button", name="Non").click()
    expect(boite.locator(".prog-text")).to_have_text("Votre nom")
    boite.locator("input").fill("Léa")
    boite.get_by_role("button", name="Valider").click()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=30000)
    assert (item(page, "oui").inner_text().split("\n")[-1], lu(page, "nom"), item(page, "valide").inner_text().split("\n")[-1]) == ("faux", "Léa", "vrai")
    page.locator("#face-run").click()
    expect(boite).to_be_visible(timeout=60000)
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté", timeout=30000)
    expect(page.locator("#face .prog-dialog")).to_have_count(0)
    # La boîte arrive pendant qu'on regarde le diagramme : un message le dit.
    page.keyboard.press("Control+e")
    page.keyboard.press("Control+r")
    expect(page.locator(".toast")).to_contain_text("« Main » attend une réponse : sa boîte de dialogue est sur sa face-avant.", timeout=60000)
    page.keyboard.press("Control+e")
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?")
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté", timeout=30000)


# --- dans la fenêtre du programme --------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Les programmes à IHM de ces essais, compilés une fois."""
    racine = tmp_path_factory.mktemp("ihm")
    noeuds, fils, variables, _ = boucle()
    # « mémo » est posé hors de la zone : il reste pour le labo.
    elements = [{"var": "seuil", "role": "control", "x": 40, "y": 300}, {"var": "memo", "x": 560, "y": 300}]
    faits = {}
    # 0.62. « Echelle » : la fenêtre s'ouvre agrandie, sa zone à l'échelle ; « pas » y est une glissière. « Courbes » : un
    # graphe de deux courbes, dans une zone à l'échelle.
    glissiere = [{"var": "pas", "style": "slider", "min": 0, "max": 10, "x": 340, "y": 190, "w": 160}, {"var": "seuil", "role": "control", "x": 40, "y": 300}]
    courbes = rampes([{"var": "courbe", "style": "graph", "x": 300, "y": 30, "w": 440, "h": 280, "more": ["double"], "xLabel": "temps (s)"}, {"var": "points", "x": 900, "y": 500}])
    for nom, vi, ihm in (("Compteur", (noeuds, fils, variables, elements), IHM), ("Fermant", boucle(), {**IHM, "end": "close"}), ("Boites", dialogues(), {"on": True, "zone": ZONE}),
                         ("Demandes", demandes(), {"on": True, "zone": ZONE}), ("Sonde", erreur(), {"on": True, "zone": ZONE, "end": "close"}),
                         ("Echelle", boucle(glissiere), {**IHM, "start": "maximized", "fit": "scale"}),
                         ("Plein", boucle(), {**IHM, "start": "fullscreen", "end": "close"}), ("BoitesEchelle", dialogues(), {"on": True, "zone": ZONE, "fit": "scale"}),
                         ("Courbes", courbes, {"on": True, "zone": {"x": 280, "y": 10, "w": 480, "h": 320}, "fit": "scale"})):
        d = avec_ihm(projet(racine, {"Main": vi}, nom=nom), ihm)
        code, out = cli("build", d)
        assert code == 0, out[-3000:]
        faits[nom] = os.path.join(d, "build", "bin", nom)
    return faits


@pytest.fixture
def fenetre(browser):
    """Lance un programme à IHM et ouvre sa page dans Chromium, à la taille de sa zone : rend (programme, page)."""
    ouverts = []

    def ouvrir(exe, *args, env=None, largeur=ZONE["w"], hauteur=ZONE["h"], ecoute=None, script=None):
        i = Ihm(exe, *args, bonjour=False, env={"FILAIRE_IHM_GRACE_MS": "400", **(env or {})})
        contexte = browser.new_context(viewport={"width": largeur, "height": hauteur})
        page = contexte.new_page()
        if script:
            page.add_init_script(script)                                # avant tout script de la page
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        if ecoute:
            page.on("request", ecoute)                                  # ce que la page demande au programme, dans l'ordre
        ouverts.append((i, contexte, problemes))
        page.goto(f"http://127.0.0.1:{i.port}/?t={i.jeton}")
        return i, page

    yield ouvrir
    for i, contexte, problemes in ouverts:
        i.tue()
        try:
            contexte.close()
        except Exception:
            pass
    for _, _, problemes in ouverts:
        # Une demande coupée par la fin du programme n'est pas une faute de la page.
        graves = [p for p in problemes if "Failed to load resource" not in p and "ERR_CONNECTION" not in p and "Failed to fetch" not in p]
        assert not graves, graves


def ferme(page):
    """Ferme la fenêtre comme on le fait à la main : la page dit au revoir."""
    page.close(run_before_unload=True)


def voit(i, condition, delai=15):
    """Relit l'état du programme jusqu'à ce que la condition soit vraie, sans se présenter comme une page : pour le
    programme, il n'y a que la fenêtre."""
    limite = time.time() + delai
    while time.time() < limite:
        i.etat(page="")
        if condition(i):
            return i
    raise AssertionError(("pas à temps", i.valeurs))


def test_la_page_du_programme(programmes, fenetre):
    """La fenêtre montre la zone de la face-avant et rien d'autre, sous le titre donné ; les indicateurs suivent le
    programme, les commandes se règlent ; une locale posée en commande aussi. Le bouton d'arrêt finit le diagramme : la
    fenêtre reste sur les résultats, le dit, et ne laisse plus régler les commandes. On la ferme : le programme finit."""
    i, page = fenetre(programmes["Compteur"], "--gain=3")
    expect(page).to_have_title("Compteur d'essai")
    expect(page.locator(".face-item")).to_have_count(7)                                     # « mémo », hors de la zone, n'y est pas
    expect(item(page, "memo")).to_have_count(0)
    z = page.locator("#ihm-zone").evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    assert z == [0, 0, 500, 380]
    # La zone commence à (20, 10) de la feuille : les éléments sont décalés d'autant.
    feuille = page.locator("#ihm-sheet").evaluate("(e) => [e.style.left, e.style.top]")
    assert feuille == ["-20px", "-10px"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight")
    assert page.locator(".face-bar, #face-run, .face-zone").count() == 0
    # Il vit.
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    gain = item(page, "gain").locator("input.fe-box")
    assert gain.input_value() == "3"
    gain.fill("10")
    gain.press("Enter")
    expect(item(page, "produit").locator("output")).to_have_text(re.compile(r"^\d*0$"))     # un multiple de dix
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    seuil = item(page, "seuil").locator("input.fe-box")
    seuil.fill("500000")
    seuil.press("Tab")
    voit(i, lambda p: p.valeurs.get("seuil") == 500000)
    assert page.locator("#ihm-status").is_hidden()
    # Le bouton d'arrêt : le diagramme finit, la fenêtre reste.
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    expect(page).to_have_title("Compteur d'essai — terminé")
    assert page.locator(".face-item[inert]").count() == 5 and item(page, "gain").evaluate("(e) => e.inert") and not item(page, "tours").evaluate("(e) => e.inert")
    tours = lu(page, "tours")
    assert int(tours) >= 3 and i.tourne(0.6)
    page.locator("#ihm-status").click()                                                     # un clic l'efface
    expect(page.locator("#ihm-status")).to_be_hidden()
    ferme(page)
    assert i.sortie() == 0 and i.sorties[1:] == [f"tours = {tours}", f"total = {100 + int(tours)}"]


# Note chaque demande de taille que la page fait à sa fenêtre (un onglet ordinaire ne se laisse pas redimensionner).
NOTE_LES_TAILLES = "window.tailles = []; window.resizeTo = (l, h) => { window.tailles.push([l, h]); };"


def rect_zone(page):
    """La zone dans la fenêtre : [gauche, haut, largeur, hauteur], au centième de pixel."""
    return page.locator("#ihm-zone").evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 100) / 100); }")


def sans_defilement(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight")


def test_la_zone_a_sa_taille_dans_une_autre_fenetre(programmes, fenetre):
    """0.62. La zone garde sa taille. Dans une fenêtre plus grande qu'elle, elle est au centre ; dans une fenêtre plus
    petite, en haut à gauche, et la fenêtre défile. Une fenêtre ouverte à la taille de la zone se la fait redonner par sa
    page, au pixel près (une fenêtre d'application s'y prête). Les commandes se règlent où qu'elle soit."""
    i, page = fenetre(programmes["Compteur"], largeur=900, hauteur=700, script=NOTE_LES_TAILLES)
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    assert rect_zone(page) == [200, 160, 500, 380] and sans_defilement(page)
    assert page.locator("#ihm-zone").get_attribute("data-scale") is None and not page.evaluate("document.body.classList.contains('fit')")
    tailles, dehors = page.evaluate("[window.tailles, [outerWidth, outerHeight]]")
    assert tailles == [[dehors[0] + 500 - 900, dehors[1] + 380 - 700]], (tailles, dehors)
    gain = item(page, "gain").locator("input.fe-box")
    gain.fill("10")
    gain.press("Enter")
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    # Une seule dimension plus grande : centrée sur celle-là.
    page.set_viewport_size({"width": 500, "height": 600})
    assert rect_zone(page) == [0, 110, 500, 380] and sans_defilement(page)
    # Plus petite : rien n'est coupé, la fenêtre défile.
    page.set_viewport_size({"width": 300, "height": 200})
    assert rect_zone(page) == [0, 0, 500, 380]
    assert page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [500, 380]
    item(page, "arreter").locator(".fe-key").scroll_into_view_if_needed()
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_la_zone_a_l_echelle_de_la_fenetre(programmes, fenetre):
    """0.62. « À l'échelle de la fenêtre » : la zone grandit et rétrécit avec la fenêtre, ses proportions gardées, au centre
    de ce qui reste ; rien ne défile. Une fenêtre ouverte agrandie n'est pas remise à la taille de la zone. À toute
    échelle, les commandes se règlent sous le pointeur : un champ, une glissière, un bouton."""
    i, page = fenetre(programmes["Echelle"], largeur=1000, hauteur=760, script=NOTE_LES_TAILLES)
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    zone = page.locator("#ihm-zone")
    assert rect_zone(page) == [0, 0, 1000, 760] and zone.get_attribute("data-scale") == "2" and sans_defilement(page)
    assert page.evaluate("window.tailles") == []                                            # agrandie : la page ne touche pas à sa fenêtre
    # Les éléments sont deux fois plus grands, à leur place dans la zone.
    b = box_of(item(page, "seuil"))
    assert (round(b["x"]), round(b["y"])) == ((40 - 20) * 2, (300 - 10) * 2), b
    champ = box_of(item(page, "seuil").locator("input.fe-box"))
    assert 2 * 20 <= champ["height"] <= 2 * 34, champ
    # Un champ.
    gain = item(page, "gain").locator("input.fe-box")
    gain.fill("10")
    gain.press("Enter")
    voit(i, lambda p: p.valeurs.get("gain") == 10)
    # Une glissière, de 0 à 10 : un clic au milieu de sa course.
    course = box_of(item(page, "pas").locator("input.fe-range"))
    assert course["width"] > 200, course                                                   # elle aussi à l'échelle
    page.mouse.click(course["x"] + course["width"] * 0.5, course["y"] + course["height"] / 2)
    voit(i, lambda p: p.valeurs.get("pas") == 5)
    # Une fenêtre plus large que la zone : la hauteur commande, la zone est au centre.
    page.set_viewport_size({"width": 1000, "height": 570})
    expect(zone).to_have_attribute("data-scale", "1.5")
    assert rect_zone(page) == [125, 0, 750, 570] and sans_defilement(page)
    # Plus haute : la largeur commande.
    page.set_viewport_size({"width": 250, "height": 380})
    expect(zone).to_have_attribute("data-scale", "0.5")
    assert rect_zone(page) == [0, 95, 250, 190] and sans_defilement(page)
    course = box_of(item(page, "pas").locator("input.fe-range"))
    page.mouse.click(course["x"] + course["width"] * 0.33, course["y"] + course["height"] / 2)   # le tiers de la course, au bouton près : 3
    voit(i, lambda p: p.valeurs.get("pas") == 3)
    # À la taille de la zone : comme si de rien n'était.
    page.set_viewport_size({"width": 500, "height": 380})
    expect(zone).to_have_attribute("data-scale", "1")
    assert rect_zone(page) == [0, 0, 500, 380]
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_un_graphe_a_l_echelle(programmes, fenetre):
    """0.62. Dans une zone à l'échelle, un graphe se redessine avec autant de pixels qu'il en montre : ses traits restent
    nets. Le pointeur s'y lit comme à sa taille : l'étiquette suit le point survolé, un rectangle tiré agrandit ce qu'il
    entoure."""
    i, page = fenetre(programmes["Courbes"], "--n=101", largeur=960, hauteur=640)
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")                   # ce diagramme ne dure pas : la fenêtre reste sur ses courbes
    expect(page.locator("#ihm-zone")).to_have_attribute("data-scale", "2")
    expect(graphe(page, "courbe")).to_have_attribute("data-points", "202")
    assert vue(page, "courbe") == [0, 100, 0, 200]
    pixels = lambda: graphe(page, "courbe").locator("canvas.fg-base").evaluate("(c) => [c.width, c.clientWidth, c.getBoundingClientRect().width, devicePixelRatio]")  # noqa: E731
    page.wait_for_function("() => { const c = document.querySelector('canvas.fg-base'); return c.width === Math.round(c.clientWidth * 2 * devicePixelRatio); }")
    large, pose, montre, ratio = pixels()
    assert montre == 2 * pose and large == round(pose * 2 * ratio), (large, pose, montre, ratio)
    # Le cadre du tracé, à l'écran : celui du graphe, deux fois plus grand.
    b = box_of(item(page, "courbe").locator(".fg-plot"))
    g, h, l, t = [float(v) * 2 for v in graphe(page, "courbe").get_attribute("data-plot").split(",")]
    x, y = b["x"] + g, b["y"] + h
    page.mouse.move(x + l * 0.303, y + t * 0.5)
    astuce = item(page, "courbe").locator(".fg-tip")
    expect(astuce).to_be_visible()
    assert astuce.locator(".fg-tip-head").inner_text() == "temps (s) = 30"
    assert [r.split() for r in astuce.locator(".fg-tip-row").all_inner_texts()] == [["30", "courbe"], ["60", "double"]]
    # Un rectangle : de 20 à 60 en X, de 50 à 150 en Y.
    page.mouse.move(x + l * 0.2, y + t * 0.25)
    page.mouse.down()
    page.mouse.move(x + l * 0.6, y + t * 0.75, steps=5)
    page.mouse.up()
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "1")
    xa, xb, ya, yb = vue(page, "courbe")
    assert abs(xa - 20) < 0.6 and abs(xb - 60) < 0.6 and abs(ya - 50) < 1.5 and abs(yb - 150) < 1.5, (xa, xb, ya, yb)
    page.mouse.dblclick(x + l * 0.5, y + t * 0.5)
    expect(graphe(page, "courbe")).to_have_attribute("data-zoomed", "")
    # La fenêtre revient à la taille de la zone : le graphe reprend ses pixels.
    page.set_viewport_size({"width": 480, "height": 320})
    expect(page.locator("#ihm-zone")).to_have_attribute("data-scale", "1")
    page.wait_for_function("() => { const c = document.querySelector('canvas.fg-base'); return c.width === Math.round(c.clientWidth * devicePixelRatio); }")
    assert cadre(page, "courbe")[2] == l / 2
    ferme(page)
    assert i.sortie() == 0


def test_les_boites_de_dialogue_a_l_echelle(programmes, fenetre):
    """0.62. Dans une zone agrandie à l'échelle de la fenêtre, les boîtes de dialogue grandissent avec elle, au centre de la
    fenêtre, et leurs boutons se cliquent là où on les voit. Elles ne sortent pas de la fenêtre : dans une fenêtre large
    et basse, elles grandissent moins que la zone ; et une zone réduite les laisse à leur taille."""
    i, page = fenetre(programmes["BoitesEchelle"], largeur=1000, hauteur=760)
    boite = page.locator(".prog-dialog")
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?")
    expect(page.locator("#ihm-zone")).to_have_attribute("data-scale", "2")
    mesure = lambda: boite.evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height, e.offsetWidth, e.offsetHeight]; }")  # noqa: E731
    gauche, haut, large, hauteur, pose_l, pose_h = mesure()
    assert pose_l == 430 and abs(large - 2 * pose_l) < 0.5 and abs(hauteur - 2 * pose_h) < 1.5, (large, hauteur, pose_l, pose_h)   # offsetHeight arrondit
    assert abs(gauche + large / 2 - 500) < 1 and abs(haut + hauteur / 2 - 380) < 1 and haut > 0 and haut + hauteur < 760, (gauche, haut, large, hauteur)
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-text")).to_have_text("Continuer ?")
    non = boite.get_by_role("button", name="Non")
    b = box_of(non)
    assert b["height"] > 40, b                                                              # deux fois sa hauteur
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    expect(boite.locator(".prog-text")).to_have_text("Votre nom")
    # Une fenêtre large et basse : la zone est à 2,5 ; la boîte, à ce que la hauteur lui laisse.
    page.set_viewport_size({"width": 1400, "height": 950})
    expect(page.locator("#ihm-zone")).to_have_attribute("data-scale", "2.5")
    gauche, haut, large, hauteur, pose_l, pose_h = mesure()
    assert abs(large / pose_l - 2.5) < 0.01 and haut > 0 and haut + hauteur < 950, (large, pose_l, haut, hauteur)
    page.set_viewport_size({"width": 1500, "height": 480})
    expect(page.locator("#ihm-zone")).to_have_attribute("data-scale", "1.2632")
    gauche, haut, large, hauteur, pose_l, pose_h = mesure()
    assert abs(large / pose_l - 1.2632) < 0.01 and haut > 0 and haut + hauteur < 480, (large, pose_l, haut, hauteur)
    # Une zone réduite : la boîte garde sa taille, dans la largeur qu'on lui laisse.
    page.set_viewport_size({"width": 300, "height": 228})
    expect(page.locator("#ihm-zone")).to_have_attribute("data-scale", "0.6")
    gauche, haut, large, hauteur, pose_l, pose_h = mesure()
    assert large == pose_l == 300 - 32 and gauche == 16, (gauche, large, pose_l)
    champ = boite.locator("input")
    champ.fill("Zoé")
    page.keyboard.press("Enter")
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    assert lu(page, "nom") == "Zoé"
    ferme(page)
    assert i.sortie() == 0


def test_fermer_la_fenetre(programmes, fenetre):
    """Fermer la fenêtre pendant que le diagramme tourne met la commande d'arrêt à vrai : le programme finit de lui-même.
    Une page qu'on recharge n'est pas une fenêtre fermée : le programme continue, et la page retrouve ses valeurs. Un
    programme réglé pour se fermer à la fin le demande à sa fenêtre ; ici la page est un onglet ordinaire, qui ne se laisse
    pas fermer par son script (une fenêtre d'application, si : voir test_le_programme_ouvre_sa_fenetre) : elle dit qu'on
    peut la fermer, et le programme finit sans elle. Le programme disparaît (on l'a tué) : la fenêtre le dit de même."""
    i, page = fenetre(programmes["Compteur"], env={"FILAIRE_IHM_GRACE_MS": "2000"})     # le temps de recharger, même sur une machine occupée
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    page.reload()
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    assert i.tourne(0.9)
    avant = int(lu(page, "tours"))
    ferme(page)
    assert i.sortie() == 0
    assert int(i.sorties[1].split(" = ")[1]) >= avant
    # « La fenêtre se ferme » : la page se ferme d'elle-même.
    i, page = fenetre(programmes["Fermant"], "--arreter=true")
    expect(page.locator("#ihm-status")).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    assert lu(page, "tours") == "1"
    assert i.sortie() == 0 and i.sorties == ["produit = 0", "tours = 1", "total = 101"]
    # Le programme n'est plus là.
    i, page = fenetre(programmes["Compteur"])
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    i.tue()
    expect(page.locator("#ihm-status")).to_have_text("Le programme s'est arrêté. Vous pouvez fermer cette fenêtre.", timeout=10000)


def test_la_page_numerote_ce_qu_elle_dit_d_elle(programmes, fenetre):
    """La page numérote ce qu'elle dit de sa présence au programme : le bonjour (0), chaque demande d'état, l'au revoir,
    d'un rang toujours plus grand. Chaque message a sa liaison, et peut arriver après un autre parti plus tard : c'est par
    le rang que le programme sait lequel est le dernier mot de la page (tests/test_ihm_transport.py) — sans quoi une
    demande d'état arrivée après l'au revoir lui ferait croire sa fenêtre encore là, et il ne finirait pas. Et la page
    qui a dit au revoir ne demande plus rien : un document qui se décharge vit encore un instant, surtout quand la page
    se recharge, et une demande partie après l'au revoir dirait de même qu'elle est toujours là. On provoque ici l'au
    revoir sans fermer la page : il est son dernier message, et le programme finit."""
    vus = []

    def note(requete):
        adresse = urllib.parse.urlsplit(requete.url)
        if adresse.path == "/state":
            vus.append(("state", int(urllib.parse.parse_qs(adresse.query)["n"][0])))
        elif adresse.path in ("/hello", "/bye"):
            vus.append((adresse.path[1:], json.loads(requete.post_data)["n"]))

    i, page = fenetre(programmes["Compteur"], ecoute=note)
    expect(item(page, "tours").locator("output")).not_to_have_text("0")
    limite = time.time() + 10
    while time.time() < limite and len(vus) <= 3:
        page.wait_for_timeout(50)                                                # les demandes notées le sont pendant qu'on attend
    assert vus[0] == ("hello", 0) and len(vus) > 3, vus
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    assert i.sortie() == 0                                                       # la commande d'arrêt, puis la fin
    page.wait_for_timeout(300)
    faits = list(vus)
    assert [n for _, n in faits] == list(range(len(faits))), faits[:12]            # un rang par message, dans l'ordre où ils partent
    sortes = [sorte for sorte, _ in faits]
    assert sortes.count("hello") == 1 and sortes.count("bye") == 1 and sortes[-1] == "bye" and len(faits) > 4, faits[-6:]
    page.wait_for_timeout(300)
    assert len(vus) == len(faits)                                                # plus rien après l'au revoir


def test_boites_dans_la_fenetre(programmes, fenetre):
    """Les boîtes de dialogue s'ouvrent dans la fenêtre, par-dessus la face-avant, qui ne se règle plus : un message, une
    question, une saisie. Les demandes de la console y deviennent des boîtes : là où le programme attend un nombre, la
    boîte n'accepte qu'un nombre, et dit ce qu'elle attend."""
    i, page = fenetre(programmes["Boites"])
    boite = page.locator(".prog-dialog")
    expect(boite.locator("h3")).to_have_text("Banc")
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?")
    assert page.locator("#ihm-zone").evaluate("(e) => e.inert") is True
    fond = box_of(page.locator(".prog-back"))
    assert (fond["x"], fond["y"], fond["width"], fond["height"]) == (0, 0, 500, 380)
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-text")).to_have_text("Continuer ?")
    boite.get_by_role("button", name="Non").click()
    expect(boite.locator(".prog-text")).to_have_text("Votre nom")
    page.keyboard.press("Escape")                                                           # « Annuler »
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    expect(page.locator(".prog-dialog")).to_have_count(0)
    assert (lu(page, "nom"), item(page, "valide").inner_text().split("\n")[-1], page.locator("#ihm-zone").evaluate("(e) => e.inert")) == ("personne", "faux", False)
    ferme(page)
    assert i.sortie() == 0
    # Les demandes de la console.
    i, page = fenetre(programmes["Demandes"])
    boite = page.locator(".prog-dialog")
    champ = boite.locator("input")
    expect(boite.locator(".prog-text")).to_have_text("Nom ?")
    assert boite.locator("button").all_inner_texts() == ["Valider"]
    page.keyboard.press("Escape")                                                           # une demande ne s'annule pas
    expect(boite.locator(".prog-text")).to_have_text("Nom ?")
    champ.fill("Zoé")
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-text")).to_have_text("Tension ?")
    champ.fill("beaucoup")
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-hint")).to_have_text("Un nombre est attendu, par exemple 12 ou 3,5.")
    expect(boite.locator(".prog-text")).to_have_text("Tension ?")
    champ.fill("3,5")
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-text")).to_have_text("Voies ?")
    champ.fill("1.5")
    boite.get_by_role("button", name="Valider").click()
    expect(boite.locator(".prog-hint")).to_have_text("Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.")
    champ.fill("0x10")
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-text")).to_have_text("Prêt ?")
    assert boite.locator("button").all_inner_texts() == ["Non", "Oui"]
    boite.get_by_role("button", name="Oui").click()
    expect(boite.locator(".prog-text")).to_have_text("Entrée pour finir")
    boite.get_by_role("button", name="Continuer").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    assert (lu(page, "nom"), lu(page, "tension"), lu(page, "voies"), item(page, "pret").inner_text().split("\n")[-1]) == ("Zoé", "3.5", "16", "vrai")
    ferme(page)
    assert i.sortie() == 0


def test_erreur_dans_la_fenetre(programmes, fenetre):
    """Une erreur que rien n'attrape : la fenêtre reste (même réglée pour se fermer à la fin) et la montre ; on peut voir
    la face-avant telle que l'erreur l'a laissée, ou fermer la fenêtre."""
    i, page = fenetre(programmes["Sonde"])
    boite = page.locator(".prog-dialog.prog-error")
    expect(boite.locator("h3")).to_have_text("Le programme s'est arrêté sur une erreur", timeout=15000)
    expect(boite.locator(".prog-text")).to_have_text(re.compile(r"^Erreur 7 : la sonde ne répond pas \(.*Main.*\)$"))
    assert boite.locator(".dialog-actions button").all_inner_texts() == ["Voir la face-avant", "Fermer la fenêtre"]
    expect(boite.locator(".prog-logo.n-error")).to_be_visible()                                   # une popup de nature « erreur »
    expect(boite.get_by_role("button", name="Fermer", exact=True)).to_have_count(1)               # sa croix : elle n'arrête rien
    expect(page.locator("#ihm-status")).to_have_text("Le programme s'est arrêté sur une erreur")
    expect(page.locator("#ihm-status")).to_have_class(re.compile(r"\bbad\b"))
    boite.get_by_role("button", name="Voir la face-avant").click()
    expect(page.locator(".prog-dialog")).to_have_count(0)
    assert lu(page, "n") == "1" and i.tourne(0.5)
    ferme(page)
    assert i.sortie() == 1


# --- une vraie fenêtre -------------------------------------------------------------------------------------------------------

def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def a_l_ecran(exe, *args, env):
    """Lance un programme sur un écran de 1280 × 800 qui n'existe pas (Xvfb), tenu par un gestionnaire de fenêtres
    (openbox) : sans lui, une fenêtre ne s'agrandit pas et ne passe pas en plein écran."""
    commande = ["xvfb-run", "-a", "-s", "-screen 0 1280x800x24", "bash", "-c", 'openbox >/dev/null 2>&1 & sleep 0.7; exec "$@"', "_", exe, *args]
    return subprocess.Popen(commande, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, start_new_session=True)


def ecran_de(p):
    """De quoi frapper des touches sur l'écran que xvfb-run a donné au programme lancé par a_l_ecran : l'environnement
    (DISPLAY, XAUTHORITY) du serveur Xvfb qu'il a démarré, lu sur sa ligne de commande."""
    fils = subprocess.run(["pgrep", "-P", str(p.pid), "-a", "Xvfb"], capture_output=True, text=True).stdout
    m = re.search(r"Xvfb (:\d+)\b.* -auth (\S+)", fils)
    assert m, fils
    return dict(os.environ, DISPLAY=m.group(1), XAUTHORITY=m.group(2))


def arrete_l_ecran(p):
    if p.poll() is None:
        try:
            os.killpg(p.pid, 9)                                          # xvfb-run, son serveur, openbox, le programme
        except OSError:
            pass
    try:
        p.wait(10)
    except subprocess.TimeoutExpired:
        pass


@pytest.mark.skipif(not (shutil.which("xvfb-run") and shutil.which("openbox")), reason="il faut xvfb-run et openbox : un écran et un gestionnaire de fenêtres")
def test_fenetre_agrandie_et_plein_ecran_a_l_ecran(programmes, tmp_path, browser):  # noqa: F811
    """0.62, pour de bon : le programme lance un vrai Chromium sur un écran de 1280 × 800. Réglée « agrandie », sa fenêtre
    l'est, et le reste : la page ne la remet pas à la taille de la zone, qu'elle montre à l'échelle. Réglée « plein
    écran », elle couvre l'écran, sans cadre ; sa zone, à sa taille, est au centre. Le bouton d'arrêt finit le diagramme,
    et la fenêtre réglée pour se fermer se ferme : le programme finit avec elle, sans qu'on ait eu de croix à cliquer.
    Les trois programmes partagent ici le profil du navigateur, comme le font les réglages successifs d'un même
    programme : le dernier, réglé à la taille de sa zone, s'ouvre bien ainsi, et non agrandi ou en plein écran.
    Avec xdotool, qui frappe de vraies touches : en plein écran, F11 et Échap n'en font pas sortir, et Alt+F4 ferme la
    fenêtre — la commande d'arrêt passe à vrai, et le programme finit de lui-même."""
    sorte = browser.browser_type
    chromium = chromium_des_essais() or sorte.executable_path

    profil = str(tmp_path / "profil commun")

    def ouvre_(nom, *args):
        port = port_libre()
        env = dict(os.environ, FILAIRE_IHM_BROWSER=chromium, FILAIRE_IHM_PROFILE=profil, FILAIRE_IHM_GRACE_MS="400",
                   # Un Chromium avec écran parle volontiers au réseau en arrière-plan : rien de tel ici, et aucun mandataire.
                   FILAIRE_IHM_FLAGS="--no-sandbox --no-proxy-server --disable-background-networking --disable-component-update --disable-domain-reliability "
                                     f"--no-pings --disable-features=PreconnectToSearch,OptimizationHints,MediaRouter --remote-debugging-port={port}")
        p = a_l_ecran(programmes[nom], *args, env=env)
        navigateur = None
        limite = time.time() + 40
        while navigateur is None and time.time() < limite and p.poll() is None:
            try:
                navigateur = sorte.connect_over_cdp(f"http://127.0.0.1:{port}")
            except Exception:
                time.sleep(0.2)
        assert navigateur is not None, (p.poll(), p.stderr.read() if p.poll() is not None else "")
        page = [pg for c in navigateur.contexts for pg in c.pages][0]
        expect(item(page, "tours").locator("output")).not_to_have_text("0")
        return p, page

    def fenetre_de(page):
        return page.context.new_cdp_session(page).send("Browser.getWindowForTarget")["bounds"]

    # Agrandie, sa zone à l'échelle.
    p, page = ouvre_("Echelle")
    try:
        page.wait_for_timeout(1200)                                      # le temps qu'une page fautive la remette à sa taille
        cadre_ = fenetre_de(page)
        assert cadre_["windowState"] == "maximized" and cadre_["width"] == 1280 and cadre_["height"] > 700, cadre_
        large, haut = page.evaluate("[innerWidth, innerHeight]")
        assert large == 1280 and haut > 600
        echelle = min(large / 500, haut / 380)
        assert abs(float(page.locator("#ihm-zone").get_attribute("data-scale")) - echelle) < 0.001
        z = rect_zone(page)
        assert abs(z[2] - 500 * echelle) < 0.5 and abs(z[3] - 380 * echelle) < 0.5 and abs(z[0] - (large - z[2]) / 2) < 0.5 and abs(z[1] - (haut - z[3]) / 2) < 0.5, z
        assert sans_defilement(page)
        item(page, "arreter").locator(".fe-key").click()
        expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
        page.close(run_before_unload=True)
        assert p.wait(20) == 0
    finally:
        arrete_l_ecran(p)
        subprocess.run(["pkill", "-9", "-f", profil], check=False)
    # En plein écran, sa zone à sa taille ; elle se ferme à la fin.
    p, page = ouvre_("Plein")
    try:
        page.wait_for_timeout(1200)
        cadre_ = fenetre_de(page)
        assert (cadre_["windowState"], cadre_["left"], cadre_["top"], cadre_["width"], cadre_["height"]) == ("fullscreen", 0, 0, 1280, 800), cadre_
        large, haut = page.evaluate("[innerWidth, innerHeight]")
        assert large == 1280 and haut > 700
        z = rect_zone(page)
        assert z[2:] == [500, 380] and abs(z[0] - (large - 500) / 2) <= 0.5 and abs(z[1] - (haut - 380) / 2) <= 0.5, z
        assert page.locator("#ihm-zone").get_attribute("data-scale") is None
        debut = time.time()
        item(page, "arreter").locator(".fe-key").click()
        assert p.wait(20) == 0 and time.time() - debut < 3.5
        sortie = p.stdout.read().splitlines()
        assert len(sortie) == 3 and sortie[1].startswith("tours = "), sortie
    finally:
        arrete_l_ecran(p)
        subprocess.run(["pkill", "-9", "-f", profil], check=False)
    # Les touches, en plein écran : F11 et Échap n'y changent rien ; Alt+F4 ferme la fenêtre.
    if shutil.which("xdotool"):
        p, page = ouvre_("Plein")
        try:
            page.wait_for_timeout(1000)
            ecran = ecran_de(p)
            for touche in ("F11", "Escape"):
                subprocess.run(["xdotool", "key", touche], env=ecran, check=True, timeout=20)
                page.wait_for_timeout(700)
                assert fenetre_de(page)["windowState"] == "fullscreen", touche
            debut = time.time()
            subprocess.run(["xdotool", "key", "alt+F4"], env=ecran, check=True, timeout=20)
            assert p.wait(20) == 0 and time.time() - debut < 8
            sortie = p.stdout.read().splitlines()
            assert len(sortie) == 3 and sortie[1].startswith("tours = "), sortie     # le diagramme a fini de lui-même
        finally:
            arrete_l_ecran(p)
            subprocess.run(["pkill", "-9", "-f", profil], check=False)
    # À la taille de sa zone, après les deux autres, sur le même profil : une fenêtre ordinaire, à 500 × 380.
    p, page = ouvre_("Compteur")
    try:
        page.wait_for_timeout(1200)
        cadre_ = fenetre_de(page)
        assert cadre_["windowState"] == "normal" and page.evaluate("[innerWidth, innerHeight]") == [500, 380], cadre_
        assert rect_zone(page) == [0, 0, 500, 380]
        page.close(run_before_unload=True)
        assert p.wait(20) == 0
    finally:
        arrete_l_ecran(p)
        subprocess.run(["pkill", "-9", "-f", profil], check=False)


def test_le_programme_ouvre_sa_fenetre(programmes, tmp_path, browser):  # noqa: F811
    """Le programme lance lui-même Chromium (sans écran, ici), en fenêtre d'application sur sa page, avec un profil à lui :
    la page se présente, le diagramme part, la fenêtre a la taille de la zone. On ferme la page : le programme finit. On
    arrête le navigateur d'un coup : la page ne dit rien, mais le programme le voit, et finit aussi."""
    sorte = browser.browser_type
    chromium = chromium_des_essais() or sorte.executable_path
    if True:
        for maniere in ("page", "navigateur"):
            profil = str(tmp_path / ("profil_" + maniere))
            port = port_libre()
            env = dict(os.environ, FILAIRE_IHM_BROWSER=chromium, FILAIRE_IHM_PROFILE=profil, FILAIRE_IHM_FLAGS=f"--headless=new --no-sandbox --remote-debugging-port={port}",
                       FILAIRE_IHM_GONE_MS="1500", FILAIRE_IHM_HANDOFF_MS="500", FILAIRE_IHM_GRACE_MS="400")
            p = subprocess.Popen([programmes["Compteur"]], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
            try:
                navigateur = None
                limite = time.time() + 30
                while navigateur is None and time.time() < limite:
                    try:
                        navigateur = sorte.connect_over_cdp(f"http://127.0.0.1:{port}")
                    except Exception:
                        time.sleep(0.2)
                assert navigateur is not None and p.poll() is None
                pages = [pg for c in navigateur.contexts for pg in c.pages]
                assert len(pages) == 1 and re.fullmatch(r"http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32}", pages[0].url), [pg.url for pg in pages]
                page = pages[0]
                expect(page).to_have_title("Compteur d'essai")
                expect(item(page, "tours").locator("output")).not_to_have_text("0")
                assert page.evaluate("[innerWidth, innerHeight, history.length]") == [500, 380, 1]
                assert os.path.isfile(os.path.join(profil, "First Run"))
                debut = time.time()
                if maniere == "page":
                    page.close(run_before_unload=True)
                else:
                    subprocess.run(["pkill", "-9", "-f", profil], check=False)
                assert p.wait(20) == 0
                sortie = p.stdout.read().splitlines()
                assert len(sortie) == 3 and sortie[1].startswith("tours = ") and time.time() - debut < 10
            finally:
                if p.poll() is None:
                    p.kill()
                subprocess.run(["pkill", "-9", "-f", profil], check=False)
        # « La fenêtre se ferme » à la fin du diagramme : une fenêtre d'application se laisse fermer par sa page, et le
        # programme finit avec elle, sans attendre les trois secondes au bout desquelles il arrêterait le navigateur.
        profil = str(tmp_path / "profil_fin")
        env = dict(os.environ, FILAIRE_IHM_BROWSER=chromium, FILAIRE_IHM_PROFILE=profil, FILAIRE_IHM_FLAGS="--headless=new --no-sandbox", FILAIRE_IHM_GRACE_MS="400")
        debut = time.time()
        r = subprocess.run([programmes["Fermant"], "--arreter=true"], capture_output=True, text=True, timeout=60, env=env)
        duree = time.time() - debut
        subprocess.run(["pkill", "-9", "-f", profil], check=False)
        assert r.returncode == 0 and r.stdout.splitlines() == ["produit = 0", "tours = 1", "total = 101"] and duree < 3.5, (r.returncode, r.stdout, r.stderr, duree)
