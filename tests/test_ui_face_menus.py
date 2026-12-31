"""Une barre de menus sur la face-avant d'un VI, à l'écran (après la 0.62). Dans l'éditeur, « Utiliser » : un clic déroule un
menu, et l'article choisi règle la commande de texte que la barre nomme — même celle que la feuille ne montre pas —, que
le VI tourne ou non ; des onglets que dit la même variable le suivent. « Modifier » : le menu de la feuille ajoute une
barre ; la feuille déroule le menu qu'on règle, un clic y choisit une entrée, et la fiche la change ; la barre se colle au
bord de ce qui la tient — la fenêtre du programme, l'intérieur d'un panneau — et y reste ; sa fiche choisit la variable
qui reçoit l'article, ou la crée.

Puis dans la fenêtre du programme, jouée par Chromium : la barre à sa place dans la zone, ses menus au-dessus de tout,
l'article choisi qui arrive au diagramme, le clavier, une fenêtre mise à l'échelle.

Ce que le cœur lit et enregistre d'une barre de menus sur une face-avant est dans tests/test_face_menus.py ; la même barre
dans une vue web, dans tests/test_ui_vue_menus.py.

    python3 -m pytest tests/test_ui_face_menus.py
"""
import json
import os

import pytest
from playwright.sync_api import expect

from test_core import cli, wire
from test_face_avant import projet
from test_face_menus import redit
from test_globales_ihm import globales
from test_ihm import avec_ihm
from test_proprietes import prop
from test_ui import activate, app, box_of, browser, open_vi  # noqa: F401
from test_ui_face_avant import execute, face, item, lu, modifier, utiliser
from test_ui_face_conteneurs import (au_clavier, boite, champ, choisis, elements, menu_de, menu_de_la_feuille, montre, onglet, options, poses, prend, regle, saisie, saisit,
                                     sur_la_feuille, tire)
from test_ui_ihm import fenetre, ferme, fiche as fiche_ihm, sans_fenetre, voit, zone  # noqa: F401
from test_variables import rd, var, wr
from test_vue_menus import MENUS

NEUVE = [{"id": "menu1", "title": "Menu 1", "items": [{"id": "article1", "title": "Article 1"}]}]
OUTILS = [{"id": "outils", "title": "Outils", "items": [{"id": f"outil{k}", "title": f"Outil {k}"} for k in range(1, 8)]}]
FEUILLE = "La feuille déroule le menu qu'on règle ici ; un clic sur un titre ou sur un article de la barre choisie le règle."
DECOLLEE = "Elle garde la place et la taille qu'on lui a données, et ne suit plus la taille de ce qui la tient."
LIBRE = "Cette face-avant n'est pas l'IHM du programme : la barre reste où vous la posez. Elle se colle à son bord dans un panneau, dans des onglets, et dans la fenêtre du programme."
# Une barre posée librement sur la feuille ; la commande qu'elle règle, montrée sous elle ; ce que le diagramme en a lu.
SUR_LA_FEUILLE = [
    {"id": "d1", "kind": "menu", "name": "Menu1", "x": 40, "y": 20, "w": 400, "h": 30, "menus": MENUS, "menuVar": "choix"},
    {"var": "choix", "role": "control", "x": 40, "y": 180}, {"var": "vu", "x": 320, "y": 180}, {"var": "arreter", "x": 40, "y": 260}, {"var": "tours", "x": 320, "y": 260},
]
CACHEE = {"var": "choix", "role": "control", "hidden": True}
NOUVELLE = {**CACHEE, "design": "soft"}                            # celle que l'éditeur vient de créer : un élément neuf est de la famille Moderne


def dit(page, cle, mots, pourquoi):
    """Une remarque de la fiche : ses quelques mots, et ce qu'explique son « ? »."""
    expect(champ(page, cle)).to_have_text(mots)
    expect(champ(page, cle)).to_have_attribute("title", pourquoi)


def ouvre(srv, page, vis, nom="Menus", ihm=None, variables=None, mode="edit"):
    """Écrit le projet d'essai — ses variables globales et l'IHM de son VI principal, s'il y a lieu —, et l'ouvre sur la
    face-avant de ce VI, en « Modifier » d'office. Rend ce que la page dit d'erreurs, liste qui se remplit."""
    d = projet(srv.workspace, vis if isinstance(vis, dict) else {"Main": vis}, nom=nom)
    if variables is not None:
        globales(d, variables)
    if ihm is not None:
        avec_ihm(d, ihm)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != nom:
        activate(page, nom)
    open_vi(page, "Main", project=nom)
    face(page)
    if mode == "edit":
        modifier(page)
    journal = []
    page.on("console", lambda m: journal.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: journal.append(str(e)))
    return journal


def titre(page, nom, cle="d:d1"):
    """Le titre d'un menu dans sa barre — ou d'un menu sans article, qui en est un."""
    return boite(page, cle).locator(f':scope > .fd-menu > .fd-menu-title[data-menu="{nom}"], :scope > .fd-menu > .fd-menu-title[data-article="{nom}"]')


def article(page, nom, cle="d:d1"):
    """Un article, dans la liste de son menu."""
    return boite(page, cle).locator(f':scope > .fd-menu > .fd-menu-list > .fd-menu-item[data-article="{nom}"]')


def liste(page, nom, cle="d:d1"):
    return boite(page, cle).locator(f':scope > .fd-menu > .fd-menu-list[data-menu="{nom}"]')


def deroule(page, nom, cle="d:d1"):
    """Clique le titre d'un menu, et attend sa liste."""
    titre(page, nom, cle).click()
    expect(liste(page, nom, cle)).to_be_visible()


def barre_lue(page, cle="d:d1"):
    """Ce que montre une barre, lu en une fois : ses titres ([texte, déroulé ?, cerné ?]) ; sa liste déroulée ([texte, éteint
    ?, cerné ?], « — » pour un séparateur), ou rien ; est-elle devant tout ce qu'elle couvre ?"""
    return boite(page, cle).evaluate("""(b) => { const barre = b.querySelector(':scope > .fd-menu'), a = (n, c) => n.classList.contains(c);
        const liste = [...barre.querySelectorAll(':scope > .fd-menu-list')].find((l) => a(l, 'open') && l.getClientRects().length > 0) || null;
        const devant = (n) => { const r = n.getBoundingClientRect(), vu = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return vu === n || (!!vu && liste.contains(vu)); };
        return { titres: [...barre.querySelectorAll(':scope > .fd-menu-title')].map((t) => [t.textContent, a(t, 'open'), a(t, 'picked')]),
                 liste: liste && [...liste.children].map((n) => [a(n, 'fd-menu-sep') ? '—' : n.textContent, !!n.disabled, a(n, 'picked')]),
                 devant: liste ? [...liste.children].every(devant) : null }; }""")


def place(page, cle="d:d1"):
    """La place d'une barre dans ce qui la tient, et sa taille : [gauche, haut, largeur, hauteur]."""
    return boite(page, cle).evaluate("(b) => [b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight]")


def entrees(page):
    """Les lignes de la liste « Entrée » de la fiche : les menus, numérotés, et leurs lignes, en retrait."""
    return [t.replace("\u00a0", " ") for _, t in options(page, "menu-at")]


def clique_dans(page, localisateur):
    """Clique au milieu de ce que désigne un localisateur, là où il est : en « Modifier », c'est la boîte de l'élément qui
    reçoit la souris, pas ce qu'elle contient."""
    b = localisateur.bounding_box()
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)


def rien_de_choisi(page):
    page.keyboard.press("Escape")
    expect(page.locator(".face-sheet .face-item.selected")).to_have_count(0)


# --- dans l'éditeur : « Utiliser » -------------------------------------------------------------------------------------------------

def test_choisir_un_article_sur_la_feuille(app):  # noqa: F811
    """« Utiliser » : un clic sur un titre déroule son menu, au-dessus de tout ; un article choisi le referme et dit son nom
    à la commande que la barre nomme, dont l'élément le montre. Un article grisé ne se choisit pas ; un menu sans article se
    choisit lui-même. Avant l'exécution, le choix attend, comme la valeur de toute commande : le diagramme le reçoit au
    départ ; puis chaque article choisi lui arrive. La commande marche de même quand la feuille ne la montre pas. Une barre
    qui nomme un indicateur ne règle rien."""
    srv, page = app
    muette = [{**SUR_LA_FEUILLE[0], "menuVar": "vu"}, *SUR_LA_FEUILLE[1:]]
    journal = ouvre(srv, page, {"Main": redit(SUR_LA_FEUILLE), "Cachee": redit([SUR_LA_FEUILLE[0], CACHEE, *SUR_LA_FEUILLE[2:]]), "Muette": redit(muette)}, mode="use")
    assert place(page) == [40, 20, 400, 30]
    assert barre_lue(page) == {"titres": [["Fichier", False, False], ["Affichage", False, False], ["Aide", False, False]], "liste": None, "devant": None}
    deroule(page, "fichier")
    assert barre_lue(page) == {"titres": [["Fichier", True, False], ["Affichage", False, False], ["Aide", False, False]],
                               "liste": [["Ouvrir…", False, False], ["Enregistrer", True, False], ["—", False, False], ["Quitter", False, False]], "devant": True}
    article(page, "ouvrir").click()
    expect(saisie(page, "choix")).to_have_value("ouvrir")
    assert barre_lue(page)["liste"] is None
    titre(page, "aide").click()
    expect(saisie(page, "choix")).to_have_value("aide")
    deroule(page, "fichier")
    article(page, "enregistrer").click(force=True)
    article(page, "enregistrer").dispatch_event("click")
    assert barre_lue(page)["liste"] is not None and saisie(page, "choix").input_value() == "aide"       # grisé : le menu est resté déroulé
    page.keyboard.press("Escape")
    expect(liste(page, "fichier")).to_be_hidden()
    # Lancé, le VI reçoit ce qu'on avait choisi, puis chaque article.
    execute(page, "En cours…")
    expect(item(page, "vu").locator("output").first).to_have_text("aide")
    deroule(page, "affichage")
    article(page, "petit").click()
    expect(item(page, "vu").locator("output").first).to_have_text("petit")
    expect(saisie(page, "choix")).to_have_value("petit")
    saisit(page, "choix", "à la main")                                             # la commande se règle toujours
    expect(item(page, "vu").locator("output").first).to_have_text("à la main")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    # La commande que la feuille ne montre pas.
    open_vi(page, "Cachee", project="Menus")
    face(page)
    expect(item(page, "vu")).to_be_visible()
    expect(item(page, "choix")).to_have_count(0)
    deroule(page, "fichier")
    article(page, "quitter").click()
    execute(page, "En cours…")
    expect(item(page, "vu").locator("output").first).to_have_text("quitter")
    deroule(page, "affichage")
    article(page, "grand").click()
    expect(item(page, "vu").locator("output").first).to_have_text("grand")
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté", timeout=30000)
    # Un indicateur : c'est le diagramme qui l'écrit, la barre n'y touche pas.
    open_vi(page, "Muette", project="Menus")
    face(page)
    expect(item(page, "choix")).to_be_visible()
    titre(page, "aide").click()
    deroule(page, "fichier")
    article(page, "ouvrir").click()
    expect(liste(page, "fichier")).to_be_hidden()
    assert lu(page, "vu") == "" and saisie(page, "choix").input_value() == ""
    assert journal == []


def test_des_onglets_suivent_l_article(app):  # noqa: F811
    """Une barre et des onglets peuvent nommer la même variable de texte : choisir un article du nom d'un onglet montre cet
    onglet, et cliquer un onglet dit son nom comme un article. Un article qui n'est le nom d'aucun onglet les laisse où ils
    sont."""
    srv, page = app
    onglets = {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 40, "y": 80, "w": 300, "h": 160, "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "reglages", "title": "Réglages"}],
               "pageVar": "choix"}
    aller = [{"id": "aller", "title": "Aller à", "items": [{"id": "mesures", "title": "Les mesures"}, {"id": "reglages", "title": "Les réglages"}]}, {"id": "ailleurs", "title": "Ailleurs"}]
    journal = ouvre(srv, page, redit([onglets, {**SUR_LA_FEUILLE[0], "menus": aller}, {"var": "choix", "role": "control", "x": 380, "y": 80},
                                      {"id": "d3", "kind": "text", "name": "Texte1", "in": "d2", "page": "reglages", "x": 20, "y": 20, "text": "Ici, les réglages"}]), mode="use")
    montre(page, "d:d2", "mesures")
    deroule(page, "aller")
    article(page, "reglages").click()
    montre(page, "d:d2", "reglages")
    expect(boite(page, "d:d3")).to_be_visible()
    expect(saisie(page, "choix")).to_have_value("reglages")
    titre(page, "ailleurs").click()
    expect(saisie(page, "choix")).to_have_value("ailleurs")
    montre(page, "d:d2", "reglages")
    onglet(page, "d:d2", "mesures").click()
    expect(saisie(page, "choix")).to_have_value("mesures")
    # « Modifier » montre le même onglet, la barre n'y est pas déroulée.
    modifier(page)
    montre(page, "d:d2", "mesures")
    assert barre_lue(page)["liste"] is None
    assert journal == []


def test_un_noeud_regle_la_barre(app):  # noqa: F811
    """Le diagramme règle la barre par un nœud « Propriétés » qui la vise, pendant que le VI tourne : la taille de ses
    lettres, et elle se déroule et dit l'article choisi comme avant ; grisée, elle ne s'ouvre plus ; rendue, elle sert de
    nouveau. Il lit le bord où elle se colle. Le VI fini, ce qu'il a réglé reste ; « Modifier » montre de nouveau la fiche."""
    srv, page = app
    noeuds, fils, variables, _ = redit()
    dedans = noeuds[0]["frames"][0]
    dedans["nodes"] += [rd("rg", "griser", 200, 200), rd("rl", "lettres", 200, 260), prop("P", 300, 300, ["=dimmed", "=size", "dock"], {"decor": "d1"}), wr("wb", "bord", 420, 200)]
    dedans["wires"] += [wire(20, ("rg", "out"), ("P", "=dimmed")), wire(21, ("rl", "out"), ("P", "=size")), wire(22, ("P", "dock"), ("wb", "in"))]
    variables = [*variables, var("griser", "griser", "bool", "in", False), var("lettres", "lettres", "i32", "in", 13), var("bord", "bord", "string", "out", "")]
    feuille = [{**SUR_LA_FEUILLE[0], "dock": "bottom"}, *SUR_LA_FEUILLE[1:], {"var": "griser", "style": "switch", "x": 40, "y": 340}, {"var": "lettres", "x": 320, "y": 340},
               {"var": "bord", "x": 40, "y": 400}]
    journal = ouvre(srv, page, (noeuds, fils, variables, feuille), mode="use")
    barre = boite(page, "d:d1").locator(".fd-menu")
    expect(titre(page, "fichier")).not_to_have_css("font-size", "22px")
    execute(page, "En cours…")
    expect(item(page, "bord").locator("output").first).to_have_text("bottom")
    saisit(page, "lettres", "22")
    expect(titre(page, "fichier")).to_have_css("font-size", "22px")
    deroule(page, "affichage")
    article(page, "petit").click()
    expect(item(page, "vu").locator("output").first).to_have_text("petit")
    item(page, "griser").locator(".fe-switch").click()
    expect(barre).to_have_js_property("inert", True)
    titre(page, "aide").click(force=True)
    titre(page, "fichier").click(force=True)
    expect(liste(page, "fichier")).to_be_hidden()
    item(page, "griser").locator(".fe-switch").click()
    expect(barre).to_have_js_property("inert", False)
    deroule(page, "fichier")
    article(page, "quitter").click()
    expect(item(page, "vu").locator("output").first).to_have_text("quitter")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    expect(titre(page, "fichier")).to_have_css("font-size", "22px")
    modifier(page)
    expect(titre(page, "fichier")).not_to_have_css("font-size", "22px")
    assert journal == []


# --- dans l'éditeur : « Modifier » -------------------------------------------------------------------------------------------------

def test_ajouter_une_barre_de_menus(app):  # noqa: F811
    """« Ajouter une barre de menus », au clic droit sur la feuille : 320 × 30, là où l'on a cliqué, choisie, avec un menu et
    un article pour commencer ; la feuille déroule ce menu, devant ce qu'il couvre, et le cerne. Tant que la face-avant
    n'est pas l'IHM du programme, la feuille n'a pas de bord où la coller, et la fiche le dit. Elle a son ID d'office,
    « Menu1 », en tête de sa fiche. « IHM du programme » cochée, la barre se colle en haut de la fenêtre, large comme elle,
    et la zone lui garde sa place au-dessus des éléments. Le VI passe au format 49, et tout s'annule."""
    srv, page = app
    journal = ouvre(srv, page, redit([{"var": "vu", "x": 320, "y": 200}, {"var": "arreter", "x": 320, "y": 280}, {"var": "tours", "x": 120, "y": 70}]))
    menu_de_la_feuille(page, 120, 40, "Ajouter une barre de menus")
    expect(champ(page, "menu-id")).to_have_value("menu1")
    assert choisis(page) == ["d:d1"] and place(page) == [120, 40, 320, 30] and sur_la_feuille(page, "d:d1") == (120, 40)
    assert barre_lue(page) == {"titres": [["Menu 1", True, True]], "liste": [["Article 1", False, False]], "devant": True}      # devant « tours », posé là
    expect(page.locator("#inspector .insp-kind")).to_have_text("Décor de la face-avant")
    assert page.locator("#inspector .insp-title, #inspector h2, #inspector h3").first.inner_text().startswith("Barre de menus")
    dit(page, "menu-count", "1 menu, 1 article", FEUILLE)
    dit(page, "free", "Posée librement", LIBRE)
    assert [champ(page, c).input_value() for c in ("id", "menu-at", "menu-title", "menu-dimmed", "dock", "menu-var")] == ["Menu1", "0", "Menu 1", "0", "top", ""]
    assert champ(page, "menu-to").count() == 0 and champ(page, "undocked").count() == 0 and champ(page, "text").count() == 0
    forme, lus = elements(page, srv, "Menus")
    assert forme == 49 and lus["d1"] == {"id": "d1", "kind": "menu", "name": "Menu1", "x": 120, "y": 40, "w": 320, "h": 30, "design": "soft", "menus": NEUVE}
    # Sans fenêtre, le bord ne dit que le sens : elle se dresse là où elle est, et garde sa longueur.
    regle(page, "dock", "left")
    assert place(page) == [120, 40, 160, 320] and champ(page, "undocked").count() == 0
    regle(page, "dock", "top")
    assert place(page) == [120, 40, 320, 30]
    # L'IHM du programme : la zone entoure les éléments — le plus à gauche à 120 px, le plus haut à 70 — avec sa marge de
    # 20 px, et garde au-dessus d'eux les 30 px de la barre, qui s'y colle.
    page.locator("#face-ihm").check()
    x, y, w, h = zone(page)
    assert (x, y) == (100, 20) and place(page) == [100, 20, w, 30]
    rien_de_choisi(page)
    prend(page, "d:d1")
    assert champ(page, "free").count() == 0 and champ(page, "undocked").count() == 0
    assert champ(page, "dock").get_attribute("title").startswith("Le bord de la fenêtre du programme où la barre se colle.")
    forme, lus = elements(page, srv, "Menus")
    assert forme == 49 and [lus["d1"][k] for k in "xywh"] == [100, 20, w, 30]
    # Tout s'annule : la fenêtre, les deux changements de bord, la barre.
    for _ in range(4):
        page.keyboard.press("Control+z")
    expect(page.locator(".face-sheet .face-item.decor")).to_have_count(0)
    assert elements(page, srv, "Menus")[0] == 42
    assert journal == []


def test_regler_les_menus_sur_la_feuille(app):  # noqa: F811
    """La barre choisie, la feuille déroule le menu que sa fiche règle : un clic sur un titre, ou sur une ligne de la liste
    — un article grisé, un séparateur aussi —, la règle. Son titre, son nom, « Grisé » ; de quoi ajouter, déplacer et
    supprimer. Le clic droit sur la barre a « Ajouter un menu » et « Ajouter un article ». Une autre sélection referme la
    liste. Ce qu'on y règle s'enregistre, et s'annule."""
    srv, page = app
    journal = ouvre(srv, page, redit(SUR_LA_FEUILLE))
    assert barre_lue(page)["liste"] is None                                        # rien n'est choisi : rien n'est déroulé
    prend(page, "d:d1")                                                            # un clic dans son coin : sur « Fichier »
    assert barre_lue(page) == {"titres": [["Fichier", True, True], ["Affichage", False, False], ["Aide", False, False]],
                               "liste": [["Ouvrir…", False, False], ["Enregistrer", True, False], ["—", False, False], ["Quitter", False, False]], "devant": True}
    assert entrees(page) == ["1. Fichier", "    Ouvrir…", "    Enregistrer", "    ———", "    Quitter", "2. Affichage", "    grand", "    Petit", "3. Aide"]
    clique_dans(page, article(page, "enregistrer"))
    expect(champ(page, "menu-id")).to_have_value("enregistrer")
    assert champ(page, "menu-at").input_value() == "0.1" and champ(page, "menu-dimmed").input_value() == "1" and barre_lue(page)["liste"][1] == ["Enregistrer", True, True]
    assert champ(page, "menu-id").get_attribute("title").startswith("La variable de la barre le reçoit quand on le choisit.")
    regle(page, "menu-title", "Enregistrer sous…")
    regle(page, "menu-id", "sous")
    regle(page, "menu-dimmed", "0")
    assert barre_lue(page)["liste"][1] == ["Enregistrer sous…", False, True]
    regle(page, "menu-id", "fichier")                                              # déjà pris : refusé
    expect(page.locator(".toast.error").last).to_have_text("Dans cette barre, un autre menu ou un autre article porte déjà le nom « fichier ».")
    expect(champ(page, "menu-id")).to_have_value("sous")
    clique_dans(page, liste(page, "fichier").locator(".fd-menu-sep"))
    expect(champ(page, "menu-sep")).to_have_text("Un trait entre deux articles")
    champ(page, "menu-article").click()
    expect(champ(page, "menu-id")).to_have_value("article1")
    champ(page, "menu-last").click()
    expect(champ(page, "menu-at")).to_have_value("0.4")
    # Un autre titre, puis le menu du clic droit.
    clique_dans(page, titre(page, "aide"))
    expect(champ(page, "menu-id")).to_have_value("aide")
    assert barre_lue(page)["liste"] is None and barre_lue(page)["titres"][2] == ["Aide", False, True]
    assert {"Ajouter un menu", "Ajouter un article", "Supprimer"} <= set(menu_de(page, "d:d1"))
    page.locator(".menu > .menu-item", has_text="Ajouter un article").click()
    expect(champ(page, "menu-id")).to_have_value("article2")
    menu_de(page, "d:d1")
    page.locator(".menu > .menu-item", has_text="Ajouter un menu").click()
    expect(champ(page, "menu-id")).to_have_value("menu1")
    champ(page, "menu-del").click()
    expect(champ(page, "menu-id")).to_have_value("aide")
    attendus = [
        {"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…"}, {"id": "sous", "title": "Enregistrer sous…"}, {"sep": True}, {"id": "quitter", "title": "Quitter"},
                                                        {"id": "article1", "title": "Article 1"}]},
        MENUS[1], {"id": "aide", "title": "Aide", "items": [{"id": "article2", "title": "Article 2"}]}]
    assert elements(page, srv, "Menus")[1]["d1"]["menus"] == attendus
    # Une autre sélection : la barre ne déroule plus rien. « Utiliser » la fait vivre, avec ses nouveaux articles.
    prend(page, "v:vu")
    assert barre_lue(page) == {"titres": [["Fichier", False, False], ["Affichage", False, False], ["Aide", False, False]], "liste": None, "devant": None}
    utiliser(page)
    deroule(page, "aide")
    article(page, "article2").click()
    expect(saisie(page, "choix")).to_have_value("article2")
    modifier(page)
    page.keyboard.press("Control+z")                                               # le menu supprimé revient
    expect(boite(page, "d:d1").locator(".fd-menu-title")).to_have_text(["Fichier", "Affichage", "Aide", "Menu 1"])
    # Grisée, invisible, ses lettres, son fond : les mêmes réglages que tout élément.
    prend(page, "d:d1", 4, 4)
    regle(page, "dimmed", "1")
    utiliser(page)
    assert boite(page, "d:d1").locator(":scope > .fd-menu").evaluate("(b) => [getComputedStyle(b).opacity, b.inert]") == ["0.45", True]
    assert journal == []


FENETRE = {"on": True, "title": "Menus", "zone": {"x": 40, "y": 40, "w": 600, "h": 360}, "stop": "arreter"}
# Une barre collée en haut de la fenêtre du programme ; un panneau, et de quoi voir.
COLLEES = [
    {"id": "d2", "kind": "panel", "name": "Panneau1", "x": 80, "y": 100, "w": 300, "h": 200, "text": "Boîte"},
    {"id": "d1", "kind": "menu", "name": "Menu1", "x": 40, "y": 40, "w": 600, "h": 30, "menus": MENUS, "menuVar": "choix"}, CACHEE,
    {"var": "vu", "x": 420, "y": 100}, {"var": "arreter", "x": 420, "y": 180}, {"var": "tours", "x": 420, "y": 260},
]


def test_coller_la_barre_a_un_bord(app):  # noqa: F811
    """Sur la face-avant qui est l'IHM du programme, une barre se colle à un bord de sa fenêtre — la zone que la feuille
    encadre — et en prend toute la longueur ; elle le suit quand la zone change de place ou de taille. Plusieurs barres se
    partagent les bords, dans l'ordre où elles sont arrivées. Ses lettres grandissent : elle s'épaissit, et ses voisines lui
    laissent la place. Déplacée à la main, elle est décollée ; la fiche le dit, et la recolle. « Ajuster aux éléments »
    garde leur place aux barres. « IHM du programme » décochée, elles restent où elles sont ; recochée, elles s'y collent."""
    srv, page = app
    journal = ouvre(srv, page, redit(COLLEES), ihm=FENETRE)
    prend(page, "d:d1")
    assert place(page) == [40, 40, 600, 30] and champ(page, "undocked").count() == 0 and champ(page, "free").count() == 0
    for bord, ou in (("bottom", [40, 370, 600, 30]), ("left", [40, 40, 160, 360]), ("right", [480, 40, 160, 360]), ("top", [40, 40, 600, 30])):
        regle(page, "dock", bord)
        assert place(page) == ou, bord
        assert elements(page, srv, "Menus")[1]["d1"].get("dock", "top") == bord
    # La fenêtre change : la barre la suit.
    rien_de_choisi(page)
    for cle, valeur, ou in (("w", 700, [40, 40, 700, 30]), ("x", 20, [20, 40, 700, 30]), ("y", 30, [20, 30, 700, 30])):
        fiche_ihm(page, cle).fill(str(valeur))
        fiche_ihm(page, cle).press("Enter")
        expect(boite(page, "d:d1")).to_have_css("width", f"{ou[2]}px")
        page.wait_for_function("(o) => { const b = document.querySelector('.face-item[data-key=\"d:d1\"]'); return b.offsetLeft === o[0] && b.offsetTop === o[1]; }", arg=ou)
    # Une seconde barre : sous la première, puis à gauche.
    menu_de_la_feuille(page, 60, 330, "Ajouter une barre de menus")
    expect(champ(page, "menu-id")).to_have_value("menu1")
    assert place(page, "d:d3") == [20, 60, 700, 30]
    regle(page, "dock", "left")
    assert place(page, "d:d3") == [20, 60, 160, 330]
    # Les lettres de la première grandissent : elle s'épaissit de 10 px, la seconde commence plus bas.
    prend(page, "d:d1", -20, 4)
    regle(page, "size", "24")
    assert place(page) == [20, 30, 700, 40] and place(page, "d:d3") == [20, 70, 160, 320]
    # « Ajuster aux éléments » : le panneau commence à 80 et 100, à 20 px de marge des barres.
    rien_de_choisi(page)
    fiche_ihm(page, "fit").click()
    page.wait_for_function("() => document.getElementById('face-zone').style.top === '40px'")
    x, y, w, h = zone(page)
    assert (x, y) == (0, 40) and place(page) == [0, 40, w, 40] and place(page, "d:d3") == [0, 80, 160, h - 40]       # 80 − 20 − 160 : au bord de la feuille
    # Tirée à la main, elle n'est plus collée ; la seconde prend tout son bord. « La recoller à son bord » la remet.
    tire(page, "d:d1", (300, 330), prise=(300, 4))
    dit(page, "undocked", "Décollée de son bord", DECOLLEE)
    assert place(page, "d:d3") == [0, 40, 160, h] and place(page)[1] > 200
    champ(page, "redock").click()
    expect(champ(page, "undocked")).to_have_count(0)
    assert place(page) == [0, 40, w, 40] and place(page, "d:d3") == [0, 80, 160, h - 40]
    # Sans la fenêtre, elles restent là ; la fenêtre revenue, elles suivent de nouveau sa taille.
    page.locator("#face-ihm").uncheck()
    dit(page, "free", "Posée librement", LIBRE)
    assert place(page) == [0, 40, w, 40] and place(page, "d:d3") == [0, 80, 160, h - 40]
    page.locator("#face-ihm").check()
    expect(champ(page, "free")).to_have_count(0)
    assert place(page) == [0, 40, w, 40] and place(page, "d:d3") == [0, 80, 160, h - 40]
    assert journal == []


def test_une_barre_dans_un_panneau(app):  # noqa: F811
    """Lâchée dans un panneau, une barre se colle au même bord de son intérieur, sous son titre ; elle suit le panneau quand
    sa taille ou son titre change. Lâchée sur la feuille, elle revient au bord de la fenêtre. Supprimer le panneau la retire
    avec lui, et la variable qui n'était sur la face-avant que pour elle."""
    srv, page = app
    journal = ouvre(srv, page, redit(COLLEES), ihm=FENETRE)
    tire(page, "d:d1", (200, 220), prise=(300, 4))
    expect(champ(page, "in")).to_have_value("d:d2")
    assert poses(page)["d:d1"][:4] == ["d:d2", "", 0, 0] and place(page) == [0, 0, 298, 30]
    assert champ(page, "dock").get_attribute("title").startswith("Le bord de l'intérieur de son conteneur où la barre se colle.")
    regle(page, "dock", "bottom")
    assert place(page) == [0, 140, 298, 30]                                        # 200 − 2 de bordure − 28 de titre − 30
    prend(page, "d:d2", 60, 10)
    regle(page, "text", "")
    assert place(page) == [0, 168, 298, 30]                                        # sans titre, l'intérieur est plus haut
    forme, lus = elements(page, srv, "Menus")
    assert forme == 49 and lus["d1"] == {"id": "d1", "kind": "menu", "name": "Menu1", "in": "d2", "x": 0, "y": 168, "w": 298, "h": 30, "menus": MENUS, "menuVar": "choix",
                                         "dock": "bottom"}
    # Sortie : au même bord de la fenêtre.
    tire(page, "d:d1", (300, 340), prise=(200, 4))
    expect(champ(page, "in")).to_have_value("")
    assert place(page) == [40, 370, 600, 30]
    page.keyboard.press("Control+z")
    assert poses(page)["d:d1"][:1] == ["d:d2"]
    # Supprimé, le panneau emporte la barre ; « choix », qui ne se montrait pas, n'a plus rien à faire là.
    assert elements(page, srv, "Menus")[1]["choix"] == CACHEE
    prend(page, "d:d2", 60, 4)
    page.keyboard.press("Delete")
    expect(boite(page, "d:d1")).to_have_count(0)
    forme, lus = elements(page, srv, "Menus")
    assert forme == 43 and sorted(lus) == ["arreter", "tours", "vu"]
    page.keyboard.press("Control+z")
    expect(boite(page, "d:d1")).to_have_count(1)
    assert elements(page, srv, "Menus")[1]["choix"] == CACHEE
    assert journal == []


def test_une_barre_dans_des_onglets(app):  # noqa: F811
    """Dans des onglets, la barre se colle aux bords de leur contenu, à côté de la barre d'onglets, et reste sur le sien quand
    elle change d'onglet ; elle suit ce contenu quand la barre d'onglets change de côté, ou s'en va. Déplacer les onglets ne
    la décolle pas : sa place se compte de leur intérieur."""
    srv, page = app
    onglets = {"id": "d9", "kind": "tabs", "name": "Onglets1", "x": 80, "y": 320, "w": 300, "h": 200, "pages": [{"id": "un"}, {"id": "deux"}]}
    journal = ouvre(srv, page, redit([*COLLEES, onglets]), ihm={**FENETRE, "zone": {"x": 40, "y": 40, "w": 600, "h": 600}})
    tire(page, "d:d1", (200, 420), prise=(300, 4))
    expect(champ(page, "in")).to_have_value("d:d9")
    assert poses(page)["d:d1"] == ["d:d9", "un", 0, 0, True] and place(page) == [0, 0, 298, 30]
    for bord, ou in (("bottom", [0, 138, 298, 30]), ("left", [0, 0, 160, 168]), ("right", [138, 0, 160, 168]), ("top", [0, 0, 298, 30])):      # 200 − 30 d'onglets − 2
        regle(page, "dock", bord)
        assert place(page) == ou, bord
    regle(page, "page", "deux")
    montre(page, "d:d9", "deux")
    assert poses(page)["d:d1"] == ["d:d9", "deux", 0, 0, True] and place(page) == [0, 0, 298, 30]
    prend(page, "d:d9", 60, -3)                                                    # le bord du bas, que la barre ne couvre pas
    for cote, large in (("left", 178), ("none", 298)):                             # 300 − 120 d'onglets − 2, puis sans eux
        regle(page, "side", cote)
        assert place(page) == [0, 0, large, 30], cote
    prend(page, "d:d9", 60, -3)
    page.keyboard.press("ArrowRight")
    assert poses(page)["d:d9"][:4] == ["", "", 90, 320] and place(page) == [0, 0, 298, 30]
    prend(page, "d:d1", 280, 4)
    assert champ(page, "undocked").count() == 0
    assert journal == []


def variees(elements_=None):
    """Le VI d'essai, et de quoi choisir, à côté de sa boucle : « saisi », une entrée de texte ; « note », une locale de
    texte ; « rang », un entier. Le diagramme les lit : une variable sans accès s'en va au premier geste."""
    noeuds, fils, variables, _ = redit()
    noeuds = [*noeuds, *(rd("r_" + nom, nom, 520, 40 + 60 * k) for k, nom in enumerate(("saisi", "note", "rang")))]
    return noeuds, fils, [*variables, var("saisi", "saisi", "string", "in", ""), var("note", "note", "string", "local", ""), var("rang", "rang", "i32", "local", 0)], elements_


def test_la_variable_de_l_article(app):  # noqa: F811
    """« Variable », dans la fiche d'une barre, propose ce qui peut recevoir l'article choisi : les commandes de texte de la face-avant ; les
    variables locales de texte et les globales du projet qui n'y sont pas. Choisie, une de celles-là vient sur la face-avant
    en commande, sans se montrer ; plus rien ne la nomme, elle s'en va. « Remettre », au clic droit sur la feuille, la
    montre ; retirée de la feuille, elle y reste sans se montrer, tant que la barre la nomme."""
    srv, page = app
    libre = {k: v for k, v in SUR_LA_FEUILLE[0].items() if k != "menuVar"}
    journal = ouvre(srv, page, variees([libre, {"var": "note", "x": 320, "y": 100}]), variables=[
        {"id": "g1", "name": "mode", "type": "string", "default": ""}, {"id": "g2", "name": "nom", "type": "string", "default": "Filaire", "const": True},
        {"id": "g3", "name": "seuil", "type": "i32", "default": 0}])
    prend(page, "d:d1")
    # « vu » est une sortie, « note » est posée en indicateur, « nom » une constante : aucune ne peut le recevoir.
    assert [list(o) for o in options(page, "menu-var")] == [["", "(aucune)"], ["saisi", "saisi — chaîne, entrée"], ["choix", "choix — chaîne, locale"], ["g1", "mode — chaîne, globale"]]
    assert champ(page, "menu-var").get_attribute("title").startswith("Une variable de texte du VI, ou une variable globale du projet : elle reçoit le nom de l'article qu'on choisit.")
    regle(page, "menu-var", "choix")
    lus = elements(page, srv, "Menus")[1]
    assert lus["d1"]["menuVar"] == "choix" and lus["choix"] == NOUVELLE
    expect(item(page, "choix")).to_have_count(0)
    assert champ(page, "menu-new").count() == 0 and champ(page, "menu-idle").count() == 0
    assert champ(page, "menu-var").get_attribute("title").endswith("La feuille ne la montre pas : un clic droit sur le fond l'y met (« Remettre »).")
    regle(page, "menu-var", "g1")
    lus = elements(page, srv, "Menus")[1]
    assert lus["d1"]["menuVar"] == "g1" and lus["g1"] == {"global": "g1", "role": "control", "hidden": True, "design": "soft"} and "choix" not in lus
    regle(page, "menu-var", "saisi")                                               # une entrée est déjà une commande
    lus = elements(page, srv, "Menus")[1]
    assert lus["d1"]["menuVar"] == "saisi" and sorted(lus) == ["d1", "note"]
    regle(page, "menu-var", "")
    assert "menuVar" not in elements(page, srv, "Menus")[1]["d1"]
    # « Remettre », puis la retirer : elle ne se montre plus, et la barre la règle encore.
    regle(page, "menu-var", "choix")
    menu_de_la_feuille(page, 560, 300, "Remettre « choix »")
    expect(item(page, "choix")).to_be_visible()
    rien_de_choisi(page)                                                           # le menu de la barre choisie, déroulé, la couvre
    prend(page, "v:choix")
    page.keyboard.press("Delete")
    expect(item(page, "choix")).to_have_count(0)
    assert elements(page, srv, "Menus")[1]["choix"] == NOUVELLE
    prend(page, "d:d1")
    assert champ(page, "menu-var").input_value() == "choix"
    regle(page, "menu-var", "")
    assert "choix" not in elements(page, srv, "Menus")[1]
    # Montrée, elle reste quand la barre ne la nomme plus.
    regle(page, "menu-var", "choix")
    menu_de_la_feuille(page, 560, 300, "Remettre « choix »")
    expect(item(page, "choix")).to_be_visible()
    prend(page, "d:d1")
    regle(page, "menu-var", "")
    assert elements(page, srv, "Menus")[1]["choix"] == {"var": "choix", "role": "control", "design": "soft"}
    assert journal == []


def test_creer_la_variable_de_la_barre(app):  # noqa: F811
    """« Créer sa variable » fait une variable locale de texte, « article », la lie à la barre, et pose sa lecture sur le
    diagramme, sous le reste. Le tout s'annule d'un geste. Une variable qui ne peut pas recevoir l'article, et que la barre
    nomme pourtant — un indicateur, un booléen, une locale que la face-avant n'a pas —, la fiche dit pourquoi ; celle qui
    manque se reprend d'un clic."""
    srv, page = app
    b = lambda n, y, nom: {**SUR_LA_FEUILLE[0], "id": f"d{n}", "y": y, "menus": [{"id": f"a{n}"}], "menuVar": nom}                     # noqa: E731
    journal = ouvre(srv, page, variees([b(1, 20, "note"), b(2, 60, "arreter"), b(3, 100, "choix"), {"var": "note", "x": 460, "y": 100}, {"var": "arreter", "x": 460, "y": 20}]))
    for cle, nom, choisie in (("d:d1", "note", "« note » (un indicateur)"), ("d:d2", "arreter", "« arrêter » (pas un texte)"), ("d:d3", "choix", "« choix » (absente de cette face-avant)")):
        prend(page, cle)
        assert champ(page, "menu-var").input_value() == nom and champ(page, "menu-var").locator("option:checked").inner_text() == choisie
        dit(page, "menu-idle", *{
            "note": ("« note » est un indicateur", "La barre ne la règle pas : il lui faut une commande de texte."),
            "arreter": ("« arrêter » n'est pas un texte", "La barre ne la règle pas : il lui faut une commande de texte."),
            "choix": ("« choix » n'est pas ici", "La barre ne la règle pas : cette face-avant ne l'a pas.")}[nom])
        assert champ(page, "menu-place").count() == (nom == "choix")
    champ(page, "menu-place").click()
    expect(champ(page, "menu-idle")).to_have_count(0)
    assert elements(page, srv, "Menus")[1]["choix"] == NOUVELLE
    # « Créer sa variable ».
    prend(page, "d:d1")
    expect(champ(page, "menu-idle")).to_have_count(1)
    champ(page, "menu-new").click()
    expect(page.locator(".toast").last).to_contain_text("« article » est créée, une variable locale de texte. Sa lecture est posée sur le diagramme, sous le reste")
    expect(champ(page, "menu-new")).to_have_count(0)
    assert champ(page, "menu-var").locator("option:checked").inner_text() == "article — chaîne, locale"
    _, lus = elements(page, srv, "Menus")
    with open(os.path.join(srv.workspace, "Menus", "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    creee = next(v for v in vi["variables"] if v["name"] == "article")
    assert (creee["type"], creee["scope"], creee.get("default", "")) == ("string", "local", "")
    assert lus["d1"]["menuVar"] == creee["id"] and lus[creee["id"]] == {"var": creee["id"], "role": "control", "hidden": True, "design": "soft"}
    lecture = [n for n in vi["diagram"]["nodes"] if n.get("props", {}).get("var") == creee["id"]]
    assert [(n["props"]["access"], n["y"] >= 400) for n in lecture] == [("read", True)]      # la boucle finit à 400 px
    page.keyboard.press("Control+z")
    expect(champ(page, "menu-idle")).to_have_count(1)
    assert elements(page, srv, "Menus")[1]["d1"]["menuVar"] == "note"
    assert journal == []


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

ZONE = {"x": 100, "y": 60, "w": 640, "h": 360}
# La fenêtre d'essai : une barre en haut de la zone, qui ne commence pas au coin de la feuille ; un panneau, et dedans une
# barre collée en bas, à un seul menu, long ; des onglets que dit la même variable ; ce que le diagramme en a lu. Hors de la
# zone, une autre barre.
DANS_LA_FENETRE = [
    {"id": "d2", "kind": "panel", "name": "Panneau1", "x": 120, "y": 120, "w": 260, "h": 200, "text": "Boîte"},
    {"id": "d4", "kind": "tabs", "name": "Onglets1", "x": 420, "y": 120, "w": 300, "h": 140, "pages": [{"id": "grand", "title": "Grand"}, {"id": "petit", "title": "Petit"}],
     "pageVar": "choix"},
    {"id": "d1", "kind": "menu", "name": "Menu1", "x": 100, "y": 60, "w": 640, "h": 30, "menus": MENUS, "menuVar": "choix"},
    {"id": "d3", "kind": "menu", "name": "Menu2", "in": "d2", "x": 0, "y": 140, "w": 258, "h": 30, "dock": "bottom", "menus": OUTILS, "menuVar": "choix"},
    {"id": "d5", "kind": "text", "name": "Texte1", "in": "d4", "page": "petit", "x": 20, "y": 20, "text": "En petit"},
    {"id": "d6", "kind": "menu", "name": "Menu3", "x": 800, "y": 60, "w": 200, "h": 30, "menus": [{"id": "dehors"}], "menuVar": "choix"},
    CACHEE, {"var": "vu", "x": 420, "y": 290}, {"var": "arreter", "x": 120, "y": 340}, {"var": "tours", "x": 800, "y": 200},
]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Les programmes à IHM de ces essais, compilés une fois : la même face-avant, à sa taille et à l'échelle."""
    racine, faits = tmp_path_factory.mktemp("menus"), {}
    for nom, autre in (("Menus", {}), ("Echelle", {"fit": "scale"})):
        d = avec_ihm(projet(racine, {"Main": redit(DANS_LA_FENETRE)}, nom=nom), {"on": True, "title": nom, "zone": ZONE, "stop": "arreter", **autre})
        code, out = cli("build", d)
        assert code == 0, out[-3000:]
        faits[nom] = os.path.join(d, "build", "bin", nom)
    return faits


def cadre(page, cle, sous=""):
    """Le rectangle d'une barre, ou de ce qu'elle contient, dans la fenêtre : [gauche, haut, largeur, hauteur], au centième."""
    return page.locator(f'.face-item[data-key="{cle}"] > .fd-menu{sous}').evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 100) / 100); }")


def reglages(page):
    """Note ce que la page règle (POST /set) : rend la liste, qui se remplit."""
    notes = []

    def note(r):
        if r.method == "POST" and "/set?" in r.url:
            dit = json.loads(r.post_data)
            notes.append([dit["id"], dit["value"]])
    page.on("request", note)
    return notes


def test_dans_la_fenetre_du_programme(programmes, fenetre):  # noqa: F811
    """La fenêtre du programme montre la zone : la barre, qui en a la largeur, est en haut de la fenêtre ; celle qui est hors
    de la zone n'y est pas, ni la commande que la feuille ne montre pas. Un clic déroule un menu, dans la couche du dessus ;
    l'article choisi arrive au diagramme, à chaque fois, même deux fois de suite le même, et les onglets que dit la même
    variable le suivent. La barre collée en bas d'un panneau déroule le sien vers le haut, et il en sort. Au clavier : les
    flèches, Entrée, Échap. Le diagramme fini, rien n'est plus réglé."""
    i, page = fenetre(programmes["Menus"], largeur=ZONE["w"], hauteur=ZONE["h"])
    expect(page).to_have_title("Menus")
    expect(titre(page, "fichier")).to_be_visible()
    lus = poses(page)
    assert sorted(lus) == sorted(["d:d1", "d:d2", "d:d3", "d:d4", "d:d5", "v:vu", "v:arreter"]) and lus["d:d3"] == ["d:d2", "", 0, 140, True]
    assert cadre(page, "d:d1") == [0, 0, 640, 30]
    voit(i, lambda p: p.valeurs.get("vu") == "grand")                              # vide au départ, « choix » a reçu l'onglet montré
    notes = reglages(page)                                                         # à partir d'ici : ce premier réglage part dès que la page se dessine
    deroule(page, "fichier")
    assert cadre(page, "d:d1", ' > .fd-menu-list[data-menu="fichier"]') == [0, 29, 160, 103] and liste(page, "fichier").evaluate("(l) => l.matches(':popover-open')")
    assert barre_lue(page)["devant"] is True
    article(page, "ouvrir").click()
    voit(i, lambda p: p.valeurs.get("choix") == "ouvrir" and p.valeurs.get("vu") == "ouvrir")
    expect(item(page, "vu").locator("output").first).to_have_text("ouvrir")
    montre(page, "d:d4", "grand")                                                  # aucun onglet de ce nom : ils restent
    # Des onglets que dit la même variable.
    deroule(page, "affichage")
    article(page, "petit").click()
    montre(page, "d:d4", "petit")
    expect(boite(page, "d:d5")).to_be_visible()
    voit(i, lambda p: p.valeurs.get("vu") == "petit")
    # Le même deux fois : deux réglages.
    for _ in range(2):
        titre(page, "aide").click()
    voit(i, lambda p: p.valeurs.get("vu") == "aide")
    # Celle du panneau : son menu, plus haut que lui, se déroule vers le haut et en sort.
    deroule(page, "outils", "d:d3")
    x, y, large, haut = cadre(page, "d:d3", ' > .fd-menu-list[data-menu="outils"]')
    assert (x, large, haut) == (21, 160, 206) and y + haut == cadre(page, "d:d3", " > .fd-menu-title")[1] and y < box_of(boite(page, "d:d2"))["y"]
    assert barre_lue(page, "d:d3")["devant"] is True
    article(page, "outil7", "d:d3").click()
    voit(i, lambda p: p.valeurs.get("vu") == "outil7")
    # Au clavier.
    titre(page, "fichier").focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowDown")
    expect(liste(page, "affichage")).to_be_visible()
    page.keyboard.press("ArrowDown")
    assert au_clavier(page) == ["BUTTON", "d:d1"]
    page.keyboard.press("Escape")
    expect(liste(page, "affichage")).to_be_hidden()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    voit(i, lambda p: p.valeurs.get("vu") == "grand")
    montre(page, "d:d4", "grand")
    assert [v for nom, v in notes if nom == "choix"] == ["ouvrir", "petit", "aide", "aide", "outil7", "grand"]
    # Le diagramme fini : les menus se déroulent encore, et rien n'est plus réglé.
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    combien = len(notes)
    deroule(page, "fichier")
    article(page, "quitter").click()
    expect(liste(page, "fichier")).to_be_hidden()
    assert len(notes) == combien
    ferme(page)
    assert i.sortie() == 0


def test_dans_une_fenetre_a_l_echelle(programmes, fenetre):  # noqa: F811
    """Une fenêtre qui met sa zone à l'échelle agrandit la barre, et ses menus avec elle : la liste, bien que dans la couche
    du dessus, prend l'échelle de la barre, et se pose contre son titre agrandi."""
    i, page = fenetre(programmes["Echelle"], largeur=ZONE["w"] * 3 // 2, hauteur=ZONE["h"] * 3 // 2)
    expect(titre(page, "fichier")).to_be_visible()
    page.wait_for_function("() => document.querySelector('.face-item[data-key=\"d:d1\"]').getBoundingClientRect().width === 960")
    assert cadre(page, "d:d1") == [0, 0, 960, 45]
    deroule(page, "fichier")
    x, y, large, haut = cadre(page, "d:d1", ' > .fd-menu-list[data-menu="fichier"]')
    assert (x, large, haut) == (0, 240, 154.5) and abs(y - 43.5) <= 0.5
    article(page, "ouvrir").click()
    voit(i, lambda p: p.valeurs.get("vu") == "ouvrir")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_l_aide_dit_la_barre_de_menus(app):  # noqa: F811
    """L'aide de la face-avant a ses lignes pour une barre de menus : comment on en pose une, comment on règle ses menus, où
    elle se colle, la variable qui reçoit l'article choisi et ce que le diagramme en fait ; celle de l'IHM du programme dit
    la barre collée au bord de la fenêtre."""
    srv, page = app
    ouvre(srv, page, redit(SUR_LA_FEUILLE))
    prend(page, "d:d1")
    page.locator("#inspector .insp-title-line .help-q").click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("ajouter un texte, un cadre, un panneau, des onglets, une barre de menus",
                  "la feuille déroule le menu qu'on règle, et un clic sur un titre ou sur un article le règle",
                  "Elle se colle à un bord de ce qui la tient",
                  "« Variable », dans la fiche d'une barre de menus : celle qui reçoit le nom de l'article choisi, un texte en commande",
                  "« Créer sa variable »"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    page.locator('.help-topic[data-topic="ihm"]').click()
    expect(aide.locator(".help-body")).to_contain_text("elle se colle à un bord de la fenêtre — la zone —, et la suit quand on la règle")
