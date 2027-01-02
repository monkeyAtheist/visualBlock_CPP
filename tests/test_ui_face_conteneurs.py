"""Un panneau et des onglets sur la face-avant d'un VI, à l'écran (après la 0.62). Dans l'éditeur : la feuille pose chaque
élément dans son conteneur, à sa place comptée du coin de l'intérieur, et montre d'onglets un contenu à la fois ; le menu
de la feuille ajoute un panneau, des onglets ; un élément lâché sur un conteneur y entre, lâché sur la feuille en sort ;
un conteneur se déplace et se supprime avec ce qu'il contient ; dans son intérieur, on trace un cadre de sélection ; la
fiche règle le titre d'un panneau, les onglets — leur liste, leur barre, la variable qui dit l'onglet montré — et ce qui
contient un élément ; ranger et les flèches tiennent compte de ce qui contient quoi. En « Utiliser », et pendant que le VI
tourne : un clic change d'onglet, une commande dit l'onglet montré et le suit, un indicateur laisse le diagramme choisir.

Puis dans la fenêtre du programme, jouée par Chromium : ce qu'elle montre de la zone, les onglets qui vivent, le clavier
rendu par l'onglet qu'on quitte.

Ce que le cœur lit et enregistre des conteneurs d'une face-avant est dans tests/test_face_conteneurs.py ; les mêmes
conteneurs dans une vue web, dans tests/test_ui_vue_conteneurs.py.

    python3 -m pytest tests/test_ui_face_conteneurs.py
"""
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli, node, wire
from test_face_avant import boucle, projet
from test_ihm import avec_ihm
from test_ui import app, box_of, browser, open_vi, saved_vi  # noqa: F401
from test_ui_face_avant import ecrit, execute, face, item, modifier, utiliser
from test_ui_ihm import fenetre, ferme, sans_fenetre, voit  # noqa: F401
from test_ui_structures import save
from test_variables import rd, var, wr

# Une face-avant à conteneurs, sur la boucle de tests/test_face_avant.py : un panneau « Réglages » et ce qu'il contient ;
# des onglets — un élément par onglet, un texte, un panneau dans un onglet — ; deux locales posées sur la feuille.
ELEMENTS = [
    {"id": "d1", "kind": "panel", "x": 40, "y": 40, "w": 260, "h": 220, "text": "Réglages"},
    {"var": "gain", "in": "d1", "x": 20, "y": 20},
    {"var": "arreter", "in": "d1", "x": 20, "y": 100},
    {"id": "d2", "kind": "tabs", "x": 340, "y": 40, "w": 360, "h": 260, "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "total", "title": "Total"}, {"id": "vide"}]},
    {"var": "produit", "in": "d2", "page": "mesures", "x": 20, "y": 20},
    {"var": "tours", "in": "d2", "page": "mesures", "x": 20, "y": 90},
    {"var": "total", "in": "d2", "page": "total", "x": 20, "y": 20},
    {"id": "d3", "kind": "text", "in": "d2", "page": "total", "x": 20, "y": 100, "text": "Le total grandit à chaque tour"},
    {"id": "d4", "kind": "panel", "in": "d2", "page": "vide", "x": 20, "y": 20, "w": 200, "h": 120, "text": "Dans un onglet"},
    {"var": "seuil", "role": "control", "x": 40, "y": 300},
    {"var": "memo", "x": 340, "y": 330},
    {"var": "pas", "x": 40, "y": 370},
]


def boite(page, cle):
    """La boîte d'un élément, sur la feuille de l'éditeur comme dans la fenêtre d'un programme."""
    return page.locator(f'.face-item[data-key="{cle}"]')


def poses(page):
    """Où la feuille pose chaque élément, lu en une fois : {clé: [la clé de son conteneur ('' : la feuille), l'onglet de ce
    contenu, gauche, haut, s'il se voit]} — sa place, comptée du coin de ce qui le contient."""
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.face-item')].map((b) => { const contenu = b.parentElement.closest('.fd-hold');
        return [b.dataset.key, [contenu ? contenu.closest('.face-item').dataset.key : '', contenu?.dataset.page ?? '', b.offsetLeft, b.offsetTop, b.getClientRects().length > 0]]; }))""")


def onglets_lus(page, cle):
    """Les onglets d'une boîte, lus en une fois : ceux de sa barre ([titre, nom, marqué ?, éteint ?]) et le contenu montré."""
    return boite(page, cle).evaluate("""(b) => ({
        barre: [...b.querySelectorAll(':scope > .fd-tabs > .fd-tabs-strip > .fd-tab')].map((t) => [t.textContent, t.dataset.onglet, t.classList.contains('on') && t.getAttribute('aria-selected') === 'true', t.disabled]),
        montre: [...b.querySelectorAll(':scope > .fd-tabs > .fd-tabs-body > .fd-hold')].filter((n) => !n.hidden && n.getClientRects().length).map((n) => n.dataset.page) })""")


def onglet(page, cle, nom):
    """Le bouton d'un onglet, dans la barre d'une boîte d'onglets."""
    return boite(page, cle).locator(f':scope > .fd-tabs > .fd-tabs-strip > .fd-tab[data-onglet="{nom}"]')


def montre(page, cle, nom):
    """Attend que des onglets montrent celui-ci."""
    expect(boite(page, cle).locator(f':scope > .fd-tabs > .fd-tabs-body > .fd-hold[data-page="{nom}"]')).to_be_visible()
    expect(onglet(page, cle, nom)).to_have_class(re.compile(r"\bon\b"))


def choisis(page):
    """Les éléments choisis, dans l'ordre du dessin."""
    return page.evaluate("() => [...document.querySelectorAll('.face-sheet .face-item.selected')].map((b) => b.dataset.key)")


def point(page, x, y):
    """Un point de la feuille, dans la page de l'éditeur."""
    f = box_of(page.locator(".face-sheet"))
    return f["x"] + x, f["y"] + y


def sur_la_feuille(page, cle):
    """La place d'un élément sur la feuille, où qu'il soit posé : (gauche, haut)."""
    b, f = box_of(boite(page, cle)), box_of(page.locator(".face-sheet"))
    return round(b["x"] - f["x"]), round(b["y"] - f["y"])


def prend(page, cle, dx=4, dy=4, touche=None):
    """En « Modifier », choisit un élément d'un clic — à cet endroit de sa boîte, compté de la droite ou du bas s'il est
    négatif — et attend que la fiche soit refaite (inspector.js la diffère : celle d'avant est marquée)."""
    b = box_of(boite(page, cle))
    page.evaluate("() => { for (const e of document.querySelectorAll('#inspector > *')) e.dataset.avant = '1'; }")
    if touche:
        page.keyboard.down(touche)
    page.mouse.click(b["x"] + (dx if dx >= 0 else b["width"] + dx), b["y"] + (dy if dy >= 0 else b["height"] + dy))
    if touche:
        page.keyboard.up(touche)
    expect(page.locator("#inspector > [data-avant]")).to_have_count(0)


def tire(page, cle, vers, prise=(4, 4), garde=False):
    """Tire un élément, pris à cet endroit de sa boîte, jusqu'à un point de la feuille ; garde : sans le lâcher."""
    b = box_of(boite(page, cle))
    page.mouse.move(b["x"] + prise[0], b["y"] + prise[1])
    page.mouse.down()
    page.mouse.move(b["x"] + prise[0] + 12, b["y"] + prise[1] + 12, steps=2)
    page.mouse.move(*point(page, *vers), steps=6)
    if not garde:
        page.mouse.up()


def cadre(page, de, a, touche=None):
    """Trace un cadre de sélection, d'un point de la feuille à un autre."""
    if touche:
        page.keyboard.down(touche)
    page.mouse.move(*point(page, *de))
    page.mouse.down()
    page.mouse.move(*point(page, *a), steps=5)
    page.mouse.up()
    if touche:
        page.keyboard.up(touche)


def champ(page, cle):
    return page.locator(f'#inspector [data-key="fa-{cle}"]')


def regle(page, cle, valeur):
    """Règle un champ de la fiche — une liste, ou un texte validé par Entrée — et attend que la fiche soit refaite."""
    page.evaluate("() => { for (const e of document.querySelectorAll('#inspector > *')) e.dataset.avant = '1'; }")
    c = champ(page, cle)
    if c.evaluate("(e) => e.tagName") == "SELECT":
        c.select_option(valeur)
    else:
        c.fill(valeur)
        c.press("Enter")
    expect(page.locator("#inspector > [data-avant]")).to_have_count(0)


def menu_de(page, cle, dx=4, dy=4):
    """Ouvre, d'un clic droit, le menu d'un élément : rend ses lignes."""
    b = box_of(boite(page, cle))
    page.mouse.click(b["x"] + (dx if dx >= 0 else b["width"] + dx), b["y"] + (dy if dy >= 0 else b["height"] + dy), button="right")
    expect(page.locator(".menu")).to_be_visible()
    return page.locator(".menu > .menu-item").evaluate_all("(l) => l.map((e) => e.textContent.trim())")


def menu_de_la_feuille(page, x, y, ligne):
    """Choisit une ligne du menu de la feuille, ouvert d'un clic droit à cet endroit."""
    page.mouse.click(*point(page, x, y), button="right")
    page.locator(".menu > .menu-item", has_text=ligne).first.click()
    expect(page.locator(".menu")).to_have_count(0)


def elements(page, srv, nom="Conteneurs", vi="Main"):
    """Enregistre le VI, et rend ce que son fichier dit de sa face-avant : (son format, {variable ou décor: élément})."""
    save(page)
    data = saved_vi(srv, nom, vi)
    return data["format"], {(e.get("var") or e.get("global") or e["id"]): e for e in data.get("panel", {}).get("items", [])}


def ouvre(srv, page, vis=None, nom="Conteneurs", mode="edit"):
    """Écrit le projet d'essai, l'ouvre sur la face-avant de son VI principal, en « Modifier » d'office."""
    ecrit(srv, page, nom, {"Main": boucle(ELEMENTS)} if vis is None else vis)
    face(page)
    if mode == "edit":
        modifier(page)
    journal = []
    page.on("console", lambda m: journal.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: journal.append(str(e)))
    return journal


# --- dans l'éditeur : la feuille -------------------------------------------------------------------------------------------------

def test_la_feuille_pose_chaque_element_dans_son_conteneur(app):
    """La feuille dessine un panneau avec sa barre de titre, des onglets avec leur barre, et pose chaque élément dans son
    conteneur, à sa place comptée du coin de l'intérieur — sous la barre de titre, sous la barre d'onglets. D'onglets, un
    seul contenu se voit : le premier ; un clic sur un onglet montre le sien, en « Utiliser » comme en « Modifier », et la
    feuille s'en souvient d'un mode à l'autre. Un panneau dans un onglet se voit avec lui. Les conteneurs sont derrière ce
    qui est posé sur la feuille."""
    srv, page = app
    journal = ouvre(srv, page, mode="use")
    lus = poses(page)
    assert lus["d:d1"] == ["", "", 40, 40, True] and lus["v:gain"] == ["d:d1", "", 20, 20, True] and lus["v:arreter"] == ["d:d1", "", 20, 100, True]
    assert lus["d:d2"] == ["", "", 340, 40, True] and lus["v:produit"] == ["d:d2", "mesures", 20, 20, True] and lus["v:tours"] == ["d:d2", "mesures", 20, 90, True]
    assert lus["v:total"][:2] == ["d:d2", "total"] and lus["d:d3"][:2] == ["d:d2", "total"] and not lus["v:total"][4] and not lus["d:d3"][4]
    assert lus["d:d4"][:2] == ["d:d2", "vide"] and not lus["d:d4"][4]
    assert lus["v:seuil"] == ["", "", 40, 300, True] and lus["v:memo"] == ["", "", 340, 330, True]
    # L'intérieur : sous la barre de titre (28 px) et la bordure (1 px) ; sous la barre d'onglets (30 px) et la bordure.
    assert sur_la_feuille(page, "v:gain") == (40 + 1 + 20, 40 + 1 + 28 + 20) and sur_la_feuille(page, "v:produit") == (340 + 1 + 20, 40 + 30 + 1 + 20)
    expect(boite(page, "d:d1").locator(".fd-panel-title")).to_have_text("Réglages")
    assert onglets_lus(page, "d:d2") == {"barre": [["Mesures", "mesures", True, False], ["Total", "total", False, False], ["vide", "vide", False, False]], "montre": ["mesures"]}
    # Derrière ce qui est posé sur la feuille, comme un cadre.
    assert page.evaluate("() => ['d:d1', 'd:d2', 'v:seuil'].map((k) => getComputedStyle(document.querySelector(`.face-sheet .face-item[data-key=\"${k}\"]`)).zIndex)") == ["0", "0", "1"]
    # Un clic montre un onglet.
    onglet(page, "d:d2", "total").click()
    montre(page, "d:d2", "total")
    lus = poses(page)
    assert lus["v:total"] == ["d:d2", "total", 20, 20, True] and lus["d:d3"][4] and not lus["v:produit"][4]
    onglet(page, "d:d2", "vide").click()
    montre(page, "d:d2", "vide")
    assert poses(page)["d:d4"] == ["d:d2", "vide", 20, 20, True]
    expect(boite(page, "d:d4").locator(".fd-panel-title")).to_have_text("Dans un onglet")
    # « Modifier » montre le même onglet, et le change de même ; « Utiliser » le retrouve.
    modifier(page)
    montre(page, "d:d2", "vide")
    onglet(page, "d:d2", "mesures").click()
    montre(page, "d:d2", "mesures")
    assert choisis(page) == ["d:d2"]                                              # l'onglet cliqué choisit ses onglets
    utiliser(page)
    montre(page, "d:d2", "mesures")
    assert journal == []


def test_ajouter_un_panneau_et_des_onglets(app):
    """Le menu de la feuille ajoute un panneau — 240 × 160, titré « Panneau » — et des onglets — 320 × 200, « Onglet 1 » et
    « Onglet 2 » —, là où l'on a cliqué, choisis, et derrière ce qui est déjà là. Leur fiche les nomme — un ID d'office,
    « Panneau1 », « Onglets1 », qu'on change en tête de la fiche —, règle le titre du panneau, et dit comment on y dépose
    un élément. Le VI passe au format 48, et tout s'annule."""
    srv, page = app
    journal = ouvre(srv, page, vis={"Main": boucle()})
    menu_de_la_feuille(page, 520, 60, "Ajouter un panneau")
    expect(boite(page, "d:d1")).to_have_class(re.compile(r"\bselected\b"))
    expect(page.locator("#inspector .insp-kind")).to_have_text("Décor de la face-avant")
    assert page.locator("#inspector .insp-title, #inspector h2, #inspector h3").first.inner_text().startswith("Panneau")
    assert champ(page, "id").input_value() == "Panneau1" and champ(page, "text").input_value() == "Panneau"
    expect(champ(page, "held")).to_have_text("Vide")
    expect(champ(page, "held")).to_have_attribute("title", re.compile("^Un élément y entre quand on le lâche dedans, et en sort quand on le lâche sur la feuille"))
    b = box_of(boite(page, "d:d1"))
    assert sur_la_feuille(page, "d:d1") == (520, 60) and (round(b["width"]), round(b["height"])) == (240, 160)
    regle(page, "text", "Mesures")
    expect(boite(page, "d:d1").locator(".fd-panel-title")).to_have_text("Mesures")
    regle(page, "text", "")
    expect(boite(page, "d:d1").locator(".fd-panel-title")).to_have_count(0)        # sans titre : pas de barre
    menu_de_la_feuille(page, 520, 260, "Ajouter des onglets")
    expect(boite(page, "d:d2")).to_have_class(re.compile(r"\bselected\b"))
    b = box_of(boite(page, "d:d2"))
    assert sur_la_feuille(page, "d:d2") == (520, 260) and (round(b["width"]), round(b["height"])) == (320, 200)
    assert onglets_lus(page, "d:d2") == {"barre": [["Onglet 1", "onglet1", True, False], ["Onglet 2", "onglet2", False, False]], "montre": ["onglet1"]}
    expect(champ(page, "pages-count")).to_have_text("2 onglets ; ici, 0 élément")
    assert champ(page, "id").input_value() == "Onglets1"
    regle(page, "id", "vues")
    assert champ(page, "id").input_value() == "vues"
    # Derrière ce qui est là : le dernier venu est le premier de la liste.
    forme, lus = elements(page, srv)
    assert forme == 48 and list(lus)[:2] == ["d2", "d1"]
    assert lus["d1"] == {"id": "d1", "kind": "panel", "name": "Panneau1", "x": 520, "y": 60, "w": 240, "h": 160, "design": "soft"}
    assert lus["d2"] == {"id": "d2", "kind": "tabs", "name": "vues", "x": 520, "y": 260, "w": 320, "h": 200, "design": "soft",
                         "pages": [{"id": "onglet1", "title": "Onglet 1"}, {"id": "onglet2", "title": "Onglet 2"}]}
    for _ in range(5):
        page.keyboard.press("Control+z")
    expect(page.locator(".face-sheet .face-item.decor")).to_have_count(0)
    assert elements(page, srv)[0] == 42                                           # sans conteneur, le VI retrouve le format de sa face-avant
    assert journal == []


def test_deposer_dans_un_conteneur_et_en_sortir(app):
    """Un élément lâché sur un panneau y entre : sa place se compte alors du coin de l'intérieur, sur la grille de celui-ci.
    Pendant qu'on le tire, le conteneur visé est entouré. Lâché sur des onglets, il est sur l'onglet qu'on y voit ; lâché
    sur la feuille, il sort. Un conteneur se tire par son bord ou sa barre, et ce qu'il contient le suit sans que sa place
    change ; il entre lui-même dans un autre. Chaque geste s'annule d'un coup."""
    srv, page = app
    journal = ouvre(srv, page)
    # « seuil », de la feuille dans le panneau « Réglages ».
    tire(page, "v:seuil", (200, 210), garde=True)
    expect(boite(page, "d:d1")).to_have_class(re.compile(r"\bface-into\b"))
    page.mouse.up()
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(3)
    expect(page.locator(".face-sheet .face-into")).to_have_count(0)
    lus = elements(page, srv)[1]
    # Lâché à (196, 206) de la feuille, soit (155, 137) de l'intérieur du panneau : sur la grille de celui-ci.
    assert lus["seuil"] == {"var": "seuil", "role": "control", "x": 160, "y": 140, "in": "d1"}
    assert poses(page)["v:seuil"] == ["d:d1", "", 160, 140, True] and choisis(page) == ["v:seuil"]
    # « gain » sort du panneau.
    tire(page, "v:gain", (60, 440))
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(2)
    assert elements(page, srv)[1]["gain"] == {"var": "gain", "x": 60, "y": 440}
    # « memo » sur l'onglet qu'on voit : « Total ».
    onglet(page, "d:d2", "total").click()
    montre(page, "d:d2", "total")
    tire(page, "v:memo", (520, 250), garde=True)
    expect(boite(page, "d:d2")).to_have_class(re.compile(r"\bface-into\b"))
    page.mouse.up()
    expect(boite(page, "d:d2").locator('.fd-hold[data-page="total"] > .face-item')).to_have_count(3)
    assert elements(page, srv)[1]["memo"] == {"var": "memo", "x": 180, "y": 180, "in": "d2", "page": "total"}
    # Le panneau se tire par sa barre : ce qu'il contient le suit, sa place dans le panneau inchangée.
    avant = sur_la_feuille(page, "v:arreter")
    tire(page, "d:d1", (80, 70), prise=(60, 10))
    expect(boite(page, "d:d1")).to_have_class(re.compile(r"\bselected\b"))
    lus = elements(page, srv)[1]
    assert (lus["d1"]["x"], lus["d1"]["y"]) == (20, 60) and lus["arreter"] == {"var": "arreter", "in": "d1", "x": 20, "y": 100}
    assert sur_la_feuille(page, "v:arreter") == (avant[0] - 20, avant[1] + 20)
    # Un conteneur entre dans un autre : le petit panneau « Dans un onglet », tiré par sa barre dans « Réglages ».
    onglet(page, "d:d2", "vide").click()
    montre(page, "d:d2", "vide")
    tire(page, "d:d4", (150, 200), prise=(60, 10), garde=True)
    expect(boite(page, "d:d1")).to_have_class(re.compile(r"\bface-into\b"))
    page.mouse.up()
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item.decor-panel")).to_have_count(1)
    lus = elements(page, srv)[1]
    assert lus["d4"]["in"] == "d1" and "page" not in lus["d4"] and (lus["d4"]["x"], lus["d4"]["y"]) == (70, 100)
    # Un geste, une annulation.
    page.keyboard.press("Control+z")
    expect(boite(page, "d:d2").locator('.fd-hold[data-page="vide"] > .face-item.decor-panel')).to_have_count(1)
    assert elements(page, srv)[1]["d4"] == {"id": "d4", "kind": "panel", "name": "Panneau2", "in": "d2", "page": "vide", "x": 20, "y": 20, "w": 200, "h": 120, "text": "Dans un onglet"}
    # « Remettre à sa place d'office » sort aussi un élément de son conteneur ; « Tout remettre en place », chacun de ceux
    # des variables — un décor reste où on l'a mis.
    assert "Remettre à sa place d'office" in menu_de(page, "v:arreter")
    page.locator(".menu > .menu-item", has_text="Remettre à sa place d'office").click()
    expect(page.locator('.face-sheet > .face-item[data-key="v:arreter"]')).to_have_count(1)
    assert elements(page, srv)[1]["arreter"] == {"var": "arreter"}
    menu_de_la_feuille(page, 760, 420, "Tout remettre en place")
    expect(page.locator(".face-sheet .fd-hold > .face-item:not(.decor)")).to_have_count(0)
    lus = elements(page, srv)[1]
    assert not [e for e in lus.values() if "var" in e and ("in" in e or "page" in e or "x" in e)] and lus["d3"]["in"] == "d2" and lus["d4"]["in"] == "d2"
    assert journal == []


def test_choisir_dans_un_conteneur(app):
    """Dans l'intérieur d'un conteneur, loin de son bord, un clic le choisit et un geste trace un cadre de sélection : le
    cadre prend ce qu'il touche parmi ce que le conteneur contient, et rien d'autre. Tracé sur le fond de la feuille, il
    prend ce qui y est posé — un conteneur d'un bloc, sans ce qu'il contient. « Tout sélectionner » prend les voisins de
    ce qui est choisi : ce qui est posé au même endroit. Ce qu'un onglet cache ne se choisit pas : quand on change
    d'onglet, ce qui était choisi et ne se voit plus ne l'est plus."""
    srv, page = app
    journal = ouvre(srv, page)
    # Un clic dans l'intérieur du panneau, là où rien n'est posé : le panneau.
    page.mouse.click(*point(page, 280, 240))
    expect(boite(page, "d:d1")).to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["d:d1"]
    # Un cadre tracé dans cet intérieur : ce que le panneau contient, et pas lui.
    cadre(page, (285, 245), (65, 95))
    expect(boite(page, "v:gain")).to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["v:gain", "v:arreter"]
    # Avec Maj, un cadre ajoute : ici rien de plus, il ne touche que « gain ».
    cadre(page, (285, 100), (65, 95), touche="Shift")
    assert choisis(page) == ["v:gain", "v:arreter"]
    # Tracé depuis le fond de la feuille, par-dessus le panneau : le panneau d'un bloc, sans ce qu'il contient.
    cadre(page, (10, 10), (320, 280))
    expect(boite(page, "d:d1")).to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["d:d1"]
    # « Tout sélectionner » : ce qui est posé sur la feuille, les conteneurs d'un bloc.
    page.keyboard.press("Control+a")
    expect(boite(page, "v:seuil")).to_have_class(re.compile(r"\bselected\b"))
    assert sorted(choisis(page)) == ["d:d1", "d:d2", "v:memo", "v:pas", "v:seuil"]
    # Avec un élément du panneau choisi : ses voisins dans le panneau.
    prend(page, "v:gain")
    page.keyboard.press("Control+a")
    expect(boite(page, "v:arreter")).to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["v:gain", "v:arreter"]
    # Dans des onglets : ceux de l'onglet qu'on voit.
    prend(page, "v:produit")
    page.keyboard.press("Control+a")
    expect(boite(page, "v:tours")).to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["v:produit", "v:tours"]
    # Maj + clic sur un autre onglet : les onglets rejoignent ce qui est choisi, et montrent cet onglet ; ce qu'il cache
    # n'est plus choisi.
    page.keyboard.down("Shift")
    onglet(page, "d:d2", "total").click()
    page.keyboard.up("Shift")
    montre(page, "d:d2", "total")
    expect(boite(page, "v:produit")).not_to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["d:d2"]
    # Supprimer ne touche alors qu'à ce qu'on voit choisi : rien de l'onglet caché n'est parti seul.
    cadre(page, (680, 280), (350, 80))                                            # dans l'onglet « Total » : le total et le texte
    expect(boite(page, "v:total")).to_have_class(re.compile(r"\bselected\b"))
    assert choisis(page) == ["v:total", "d:d3"]
    assert journal == []


def test_la_fiche_des_onglets(app):
    """La fiche d'onglets : combien ils sont, et ce que porte celui qu'on voit ; « Onglet » en change sur la
    feuille ; son titre, son nom — refusé s'il ne convient pas ou s'il est pris —, que suivent les éléments posés sur lui ;
    « Ajouter », « Vers le début », « Vers la fin » ; « Supprimer » retire l'onglet avec ce qui est posé sur lui, et se
    grise pour le dernier ; « Barre » la met en haut, en bas, sur un côté, ou la cache."""
    srv, page = app
    elements_ = [e for e in ELEMENTS if e.get("var") != "memo"] + [{"var": "memo", "in": "d2", "x": 200, "y": 20}]   # « mémo » ne dit pas son onglet : le premier
    journal = ouvre(srv, page, vis={"Main": boucle(elements_)})
    prend(page, "d:d2", -20, 10)                                                  # par leur barre, à côté des onglets
    expect(boite(page, "d:d2")).to_have_class(re.compile(r"\bselected\b"))
    expect(page.locator("#inspector .insp-kind")).to_have_text("Décor de la face-avant")
    expect(champ(page, "pages-count")).to_have_text("3 onglets ; ici, 3 éléments")
    expect(champ(page, "pages-count")).to_have_attribute("title", re.compile("^Un élément entre dans l'onglet montré quand on le lâche dedans"))
    assert champ(page, "pages").locator("option").all_inner_texts() == ["1. Mesures", "2. Total", "3. vide"]
    assert [champ(page, c).input_value() for c in ("pages", "pages-title", "pages-id", "side", "pages-var")] == ["mesures", "Mesures", "mesures", "top", ""]
    expect(champ(page, "pages-first")).to_be_disabled()
    expect(champ(page, "pages-last")).to_be_enabled()
    # « Onglet » change l'onglet que la feuille montre.
    regle(page, "pages", "vide")
    montre(page, "d:d2", "vide")
    expect(champ(page, "pages-count")).to_have_text("3 onglets ; ici, 1 élément")
    assert [champ(page, c).input_value() for c in ("pages", "pages-title", "pages-id")] == ["vide", "", "vide"]
    expect(champ(page, "pages-last")).to_be_disabled()
    # Son titre, puis son nom : le panneau posé sur lui le suit.
    regle(page, "pages-title", " Divers ")
    expect(onglet(page, "d:d2", "vide")).to_have_text("Divers")
    regle(page, "pages-id", "divers")
    montre(page, "d:d2", "divers")
    lus = elements(page, srv)[1]
    assert lus["d2"]["pages"] == [{"id": "mesures", "title": "Mesures"}, {"id": "total", "title": "Total"}, {"id": "divers", "title": "Divers"}]
    assert lus["d4"]["page"] == "divers" and "page" not in lus["memo"]
    # Un nom qui ne convient pas, un nom déjà pris : refusés, et le champ reprend le nom.
    for nom, dit in (("2x", "Un nom d'onglet : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »."),
                     ("filaire1", "Un nom d'onglet : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »."),
                     ("total", "Un autre onglet porte déjà le nom « total ».")):
        regle(page, "pages-id", nom)
        expect(page.locator(".toast").last).to_have_text(dit)
        expect(champ(page, "pages-id")).to_have_value("divers")
    # « Ajouter » : un onglet de plus, après les autres, montré.
    champ(page, "pages-add").click()
    montre(page, "d:d2", "onglet4")
    expect(champ(page, "pages-count")).to_have_text("4 onglets ; ici, 0 élément")
    assert [champ(page, c).input_value() for c in ("pages", "pages-title", "pages-id")] == ["onglet4", "Onglet 4", "onglet4"]
    # « Vers le début », trois fois : il devient le premier. Ce qui ne disait pas son onglet était sur le premier : il le
    # dit maintenant, pour y rester.
    for rang in (3, 2, 1):
        champ(page, "pages-first").click()
        expect(champ(page, "pages").locator("option").nth(rang - 1)).to_have_text(f"{rang}. Onglet 4")
    expect(champ(page, "pages-first")).to_be_disabled()
    montre(page, "d:d2", "onglet4")
    lus = elements(page, srv)[1]
    assert [p["id"] for p in lus["d2"]["pages"]] == ["onglet4", "mesures", "total", "divers"] and lus["memo"]["page"] == "mesures"
    champ(page, "pages-last").click()
    expect(champ(page, "pages").locator("option").nth(1)).to_have_text("2. Onglet 4")
    # Renommé, puis déplacé d'un clic sans quitter le champ, que l'appui valide : c'est encore lui.
    champ(page, "pages-id").fill("quatre")
    b = box_of(champ(page, "pages-first"))
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, delay=80)
    expect(champ(page, "pages").locator("option").nth(0)).to_have_text("1. Onglet 4")
    expect(champ(page, "pages-id")).to_have_value("quatre")
    regle(page, "pages-id", "onglet4")
    champ(page, "pages-last").click()
    expect(champ(page, "pages").locator("option").nth(1)).to_have_text("2. Onglet 4")
    # « Supprimer » : l'onglet « Total » s'en va avec ce qui est posé sur lui — une entrée et sortie est retirée de la
    # face-avant, un texte est supprimé — ; les onglets montrent celui qui prend sa place.
    regle(page, "pages", "total")
    montre(page, "d:d2", "total")
    champ(page, "pages-del").click()
    expect(page.locator(".toast").last).to_have_text("L'onglet est retiré, avec ses 2 éléments. Ctrl+Z le rend.")
    montre(page, "d:d2", "divers")
    lus = elements(page, srv)[1]
    assert [p["id"] for p in lus["d2"]["pages"]] == ["mesures", "onglet4", "divers"] and lus["total"] == {"var": "total", "hidden": True} and "d3" not in lus
    page.keyboard.press("Control+z")
    expect(boite(page, "d:d2").locator(":scope > .fd-tabs > .fd-tabs-strip > .fd-tab")).to_have_count(4)
    lus = elements(page, srv)[1]
    assert lus["total"] == {"var": "total", "in": "d2", "page": "total", "x": 20, "y": 20} and lus["d3"]["page"] == "total"
    # La barre d'onglets : en haut d'office, ce que le fichier ne dit pas.
    prend(page, "d:d2", -20, 10)
    assert champ(page, "side").locator("option").all_inner_texts() == ["En haut", "En bas", "À gauche", "À droite", "Cachée"]
    for cote in ("bottom", "left", "right", "none"):
        regle(page, "side", cote)
        expect(boite(page, "d:d2").locator(":scope > .fd-tabs")).to_have_class(re.compile(rf"\bat-{cote}\b"))
        assert elements(page, srv)[1]["d2"]["side"] == cote
    expect(boite(page, "d:d2").locator(":scope > .fd-tabs > .fd-tabs-strip")).to_be_hidden()
    regle(page, "side", "top")
    assert "side" not in elements(page, srv)[1]["d2"]
    # Le dernier onglet ne se supprime pas.
    for reste in (3, 2, 1):
        expect(champ(page, "pages-del")).to_be_enabled()
        champ(page, "pages-del").click()
        expect(boite(page, "d:d2").locator(":scope > .fd-tabs > .fd-tabs-strip > .fd-tab")).to_have_count(reste)
    expect(champ(page, "pages-del")).to_be_disabled()
    assert champ(page, "pages-del").get_attribute("title") == "Supprimer : des onglets en ont au moins un"
    assert journal == []


def options(page, cle):
    """Les choix d'une liste de la fiche : [valeur, libellé]."""
    return champ(page, cle).locator("option").evaluate_all("(l) => l.map((o) => [o.value, o.textContent])")


def test_dans_et_sortir_de(app):
    """« Dans », sur la fiche d'un élément, dit ce qui le contient et le change : la feuille, un panneau, des onglets — avec
    eux, « Onglet » dit sur lequel. Chacun s'y lit par son ID, puis par ce qui y est écrit : le titre d'un panneau, ceux
    des onglets. Un conteneur ne s'offre ni lui-même ni ce qu'il contient. Au clic droit : « Sortir de « Panneau1 » »
    remet l'élément là où son conteneur est posé, sans qu'il bouge sur la feuille ; « Mettre sur l'onglet » le change
    d'onglet, et la feuille le suit."""
    srv, page = app
    journal = ouvre(srv, page)
    prend(page, "v:seuil")
    assert options(page, "in") == [["", "La feuille"], ["d:d1", "Panneau1 : Réglages"], ["d:d2", "Onglets1 : Mesures, Total, vide"], ["d:d4", "Panneau2 : Dans un onglet"]]
    assert champ(page, "in").input_value() == "" and champ(page, "page").count() == 0
    # Dans le panneau : sa place sur la feuille n'y tombe pas, il vient près du coin de l'intérieur.
    regle(page, "in", "d:d1")
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(3)
    assert elements(page, srv)[1]["seuil"] == {"var": "seuil", "role": "control", "x": 20, "y": 20, "in": "d1"}
    assert choisis(page) == ["v:seuil"] and champ(page, "in").input_value() == "d:d1"
    # Dans les onglets : sur celui qu'on voit ; « Onglet » le change, et la feuille le suit.
    regle(page, "in", "d:d2")
    expect(boite(page, "d:d2").locator('.fd-hold[data-page="mesures"] > .face-item')).to_have_count(3)
    assert options(page, "page") == [["mesures", "Mesures"], ["total", "Total"], ["vide", "vide"]] and champ(page, "page").input_value() == "mesures"
    regle(page, "page", "total")
    montre(page, "d:d2", "total")
    assert choisis(page) == ["v:seuil"]
    assert elements(page, srv)[1]["seuil"] == {"var": "seuil", "role": "control", "x": 20, "y": 20, "in": "d2", "page": "total"}
    # Sur la feuille : là où il était, sans bouger.
    ici = sur_la_feuille(page, "v:seuil")
    regle(page, "in", "")
    expect(boite(page, "d:d2").locator('.fd-hold[data-page="total"] > .face-item')).to_have_count(2)
    assert sur_la_feuille(page, "v:seuil") == ici == (361, 91)
    assert elements(page, srv)[1]["seuil"] == {"var": "seuil", "role": "control", "x": 361, "y": 91}
    tire(page, "v:seuil", (44, 304))                                              # il retourne d'où il vient, hors des onglets
    expect(page.locator('.face-sheet > .face-item[data-key="v:seuil"]')).to_have_count(1)
    assert sur_la_feuille(page, "v:seuil") == (40, 300)
    # Un conteneur ne s'offre ni lui-même, ni ce qu'il contient.
    prend(page, "d:d2", -20, 10)
    assert [o[0] for o in options(page, "in")] == ["", "d:d1"]
    prend(page, "d:d1", 60, 10)
    assert [o[0] for o in options(page, "in")] == ["", "d:d2", "d:d4"]
    # Au clic droit, dans un panneau.
    assert "Sortir de « Panneau1 »" in menu_de(page, "v:gain")
    ici = sur_la_feuille(page, "v:gain")
    page.locator('.menu [data-key="fc-out"]').click()
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(1)
    assert sur_la_feuille(page, "v:gain") == ici and elements(page, srv)[1]["gain"] == {"var": "gain", "x": 61, "y": 89}
    # Dans des onglets : en sortir, ou changer d'onglet.
    onglet(page, "d:d2", "mesures").click()
    montre(page, "d:d2", "mesures")
    lignes = menu_de(page, "v:produit")
    assert "Sortir de « Onglets1 »" in lignes and "Mettre sur l'onglet▸" in lignes
    page.locator(".menu > .menu-item.has-sub", has_text="Mettre sur l'onglet").click()
    expect(page.locator(".menu.sub")).to_be_visible()
    assert page.locator(".menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.textContent.trim(), e.getAttribute('aria-checked') === 'true'])") == [
        ["Mesures", True], ["Total", False], ["vide", False]]
    page.locator(".menu.sub .menu-item", has_text="Total").click()
    montre(page, "d:d2", "total")
    assert choisis(page) == ["v:produit"] and elements(page, srv)[1]["produit"] == {"var": "produit", "in": "d2", "page": "total", "x": 20, "y": 20}
    # Deux éléments de deux conteneurs : « Sortir de leur conteneur ».
    onglet(page, "d:d2", "mesures").click()
    montre(page, "d:d2", "mesures")
    prend(page, "v:arreter")
    prend(page, "v:tours", touche="Shift")
    assert choisis(page) == ["v:arreter", "v:tours"]
    ici = sur_la_feuille(page, "v:tours")
    assert "Sortir de leur conteneur" in menu_de(page, "v:tours")
    page.locator('.menu [data-key="fc-out"]').click()
    expect(page.locator('.face-sheet > .face-item[data-key="v:tours"]')).to_have_count(1)
    lus = elements(page, srv)[1]
    assert lus["arreter"] == {"var": "arreter", "x": 61, "y": 169} and lus["tours"] == {"var": "tours", "x": ici[0], "y": ici[1]} and ici == (361, 161)
    # Le panneau posé dans un onglet sort des onglets : il va sur la feuille, à la même place.
    onglet(page, "d:d2", "vide").click()
    montre(page, "d:d2", "vide")
    assert "Sortir de « Onglets1 »" in menu_de(page, "d:d4", 60, 10)
    page.locator('.menu [data-key="fc-out"]').click()
    expect(page.locator('.face-sheet > .face-item[data-key="d:d4"]')).to_have_count(1)
    lus = elements(page, srv)[1]
    assert "in" not in lus["d4"] and "page" not in lus["d4"] and (lus["d4"]["x"], lus["d4"]["y"]) == (361, 91)
    expect(page.locator(".face-sheet .fd-hold > .face-item")).to_have_count(3)        # restent, dans les onglets : « produit », « total » et le texte
    assert journal == []


def test_supprimer_un_conteneur_retire_ce_qu_il_contient(app):
    """Supprimer un conteneur retire ce qu'il contient, et le dit : un décor est supprimé, une variable locale quitte la
    face-avant, une entrée ou une sortie en est retirée — elle se remet par le menu de la feuille, à sa place d'office.
    Ctrl+Z rend le tout, chacun dans son conteneur. Retirer un élément posé dans un conteneur ne touche qu'à lui : il garde
    sa place, et « Remettre » le rend à son panneau."""
    srv, page = app
    journal = ouvre(srv, page)
    # Un élément du panneau, seul : rien n'est dit de plus ; une entrée retirée garde sa place dans le panneau.
    prend(page, "v:gain")
    page.keyboard.press("Delete")
    expect(boite(page, "v:gain")).to_have_count(0)
    assert page.locator(".toast").count() == 0 and elements(page, srv)[1]["gain"] == {"var": "gain", "hidden": True, "in": "d1", "x": 20, "y": 20}
    menu_de_la_feuille(page, 100, 520, "Remettre « gain »")
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(2)
    assert poses(page)["v:gain"] == ["d:d1", "", 20, 20, True] and elements(page, srv)[1]["gain"] == {"var": "gain", "in": "d1", "x": 20, "y": 20}
    # Une locale entre dans le panneau, puis le panneau est supprimé : trois éléments partent avec lui.
    tire(page, "v:seuil", (200, 210))
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(3)
    prend(page, "d:d1", 60, 10)
    assert choisis(page) == ["d:d1"]
    page.keyboard.press("Delete")
    expect(page.locator(".toast").last).to_have_text("Les 3 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    expect(boite(page, "d:d1")).to_have_count(0)
    lus = elements(page, srv)[1]
    assert "d1" not in lus and "seuil" not in lus and lus["gain"] == {"var": "gain", "hidden": True} and lus["arreter"] == {"var": "arreter", "hidden": True}
    assert poses(page).keys() >= {"d:d2", "v:produit", "v:memo", "v:pas"} and "v:gain" not in poses(page) and choisis(page) == []
    # Le menu de la feuille remet une entrée retirée : elle revient à sa place d'office, sur la feuille.
    menu_de_la_feuille(page, 100, 520, "Remettre « gain »")
    expect(page.locator('.face-sheet > .face-item[data-key="v:gain"]')).to_have_count(1)
    assert elements(page, srv)[1].get("gain") in (None, {"var": "gain"})
    page.keyboard.press("Control+z")
    expect(boite(page, "v:gain")).to_have_count(0)
    # Ctrl+Z rend le panneau et ce qu'il contenait, à leur place.
    page.keyboard.press("Control+z")
    expect(boite(page, "d:d1").locator(".fd-hold > .face-item")).to_have_count(3)
    lus = elements(page, srv)[1]
    assert lus["gain"] == {"var": "gain", "in": "d1", "x": 20, "y": 20} and lus["arreter"] == {"var": "arreter", "in": "d1", "x": 20, "y": 100} and lus["seuil"]["in"] == "d1"
    # Des onglets : ce qui est posé sur chacun de leurs onglets part avec eux, le panneau d'un onglet compris.
    prend(page, "d:d2", -20, 10)
    page.keyboard.press("Delete")
    expect(page.locator(".toast").last).to_have_text("Les 5 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    lus = elements(page, srv)[1]
    assert not {"d2", "d3", "d4"} & set(lus) and all(lus[v] == {"var": v, "hidden": True} for v in ("produit", "tours", "total"))
    # Par le menu d'un élément, de même : « Supprimer », sur le panneau.
    assert menu_de(page, "d:d1", 60, 10)[-1] == "Supprimer"
    page.locator(".menu > .menu-item", has_text="Supprimer").click()
    expect(page.locator(".toast").last).to_have_text("Les 3 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    expect(page.locator(".face-sheet .face-item.decor")).to_have_count(0)
    assert journal == []


def places(page):
    """La place de chaque élément dans ce qui le contient, et sa taille, lues en une fois : {clé: [gauche, haut, largeur,
    hauteur]}."""
    return page.evaluate("() => Object.fromEntries([...document.querySelectorAll('.face-sheet .face-item')].map((b) => [b.dataset.key, [b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight]]))")


def aligne(page, cle):
    """Choisit une ligne de « Aligner… », dans la barre de la face-avant."""
    page.locator("#face-align").click()
    page.locator(f'.menu [data-key="fb-align-{cle}"]').click()
    expect(page.locator(".menu")).to_have_count(0)


def test_ranger_dans_un_conteneur(app):
    """Ranger compare les places sur la feuille, où que les éléments soient posés, et écrit celle de chacun depuis le coin
    de ce qui le contient. Un élément seul, posé dans un conteneur, se centre dans celui-ci, et sa ligne le dit ; un
    conteneur choisi avec un de ses éléments se range d'un bloc. Les flèches avancent d'un pas sur la grille de
    l'intérieur."""
    srv, page = app
    journal = ouvre(srv, page)
    # « gain », dans le panneau, est à 89 px du haut de la feuille ; « produit », dans les onglets, à 91. Alignés en haut.
    prend(page, "v:gain")
    prend(page, "v:produit", touche="Shift")
    assert choisis(page) == ["v:gain", "v:produit"]
    aligne(page, "top")
    expect(boite(page, "v:produit")).to_have_css("top", "18px")
    lus = poses(page)
    assert lus["v:gain"][:4] == ["d:d1", "", 20, 20] and lus["v:produit"][:4] == ["d:d2", "mesures", 20, 18]
    # À gauche : le plus à gauche des deux sur la feuille est « gain » (61) ; « produit » ne peut pas le rejoindre hors de
    # ses onglets, il s'arrête à leur bord.
    aligne(page, "left")
    expect(boite(page, "v:produit")).to_have_css("left", "0px")
    assert poses(page)["v:gain"][2] == 20
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    expect(boite(page, "v:produit")).to_have_css("top", "20px")
    # Un seul élément : au centre de l'intérieur du panneau, large de 258 et haut de 190.
    prend(page, "v:arreter")
    largeur, hauteur = places(page)["v:arreter"][2:]
    page.locator("#face-align").click()
    assert [ligne[:2] for ligne in page.locator(".menu .menu-item").evaluate_all("(l) => l.map((e) => [e.dataset.key || '', e.textContent.trim(), e.disabled])") if not ligne[2]] == [
        ["fb-align-center", "Centrer en X dans son conteneur"], ["fb-align-middle", "Centrer en Y dans son conteneur"]]
    page.locator('.menu [data-key="fb-align-center"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(boite(page, "v:arreter")).to_have_css("left", f"{(258 - largeur + 1) // 2}px")
    aligne(page, "middle")
    expect(boite(page, "v:arreter")).to_have_css("top", f"{(190 - hauteur + 1) // 2}px")
    assert elements(page, srv)[1]["arreter"] == {"var": "arreter", "in": "d1", "x": (258 - largeur + 1) // 2, "y": (190 - hauteur + 1) // 2}
    # Sur la feuille, un élément seul se centre dans la fenêtre du programme, s'il y en a une : ici, rien ne s'offre.
    prend(page, "v:pas")
    expect(page.locator("#face-align")).to_be_disabled()
    # Le panneau et « produit », alignés en bas : le panneau descend d'un bloc, ce qu'il contient n'y bouge pas.
    prend(page, "d:d1", 60, 10)
    prend(page, "v:gain", touche="Shift")
    prend(page, "d:d2", -20, 10, touche="Shift")
    assert choisis(page) == ["d:d1", "v:gain", "d:d2"]
    aligne(page, "bottom")
    expect(boite(page, "d:d1")).to_have_css("top", "80px")                          # le bas des onglets est à 300 : 300 − 220
    lus = poses(page)
    assert lus["d:d1"][:4] == ["", "", 40, 80] and lus["v:gain"][:4] == ["d:d1", "", 20, 20] and lus["d:d2"][:4] == ["", "", 340, 40]
    page.keyboard.press("Control+z")
    expect(boite(page, "d:d1")).to_have_css("top", "40px")
    # Les flèches : un pas de grille, compté dans le conteneur ; un élément hors de la grille y revient d'abord.
    prend(page, "v:arreter")
    page.keyboard.press("ArrowRight")
    pas = ((258 - largeur + 1) // 2 + 10 + 5) // 10 * 10
    expect(boite(page, "v:arreter")).to_have_css("left", f"{pas}px")
    page.keyboard.press("ArrowUp")
    haut = ((190 - hauteur + 1) // 2 - 10 + 5) // 10 * 10
    expect(boite(page, "v:arreter")).to_have_css("top", f"{haut}px")
    assert elements(page, srv)[1]["arreter"] == {"var": "arreter", "in": "d1", "x": pas, "y": haut}
    assert journal == []


def emboites(n):
    """n panneaux sans titre, l'un dans l'autre : « d1 » sur la feuille, « d2 » dedans, et ainsi de suite ; l'intérieur de
    chacun commence 11 px plus loin que celui du précédent. Avec eux, une locale et un panneau posés sur la feuille."""
    return [{"id": "d1", "kind": "panel", "x": 20, "y": 80, "w": 600, "h": 380}] + [
        {"id": f"d{k}", "kind": "panel", "in": f"d{k - 1}", "x": 10, "y": 10, "w": 600 - 22 * (k - 1), "h": 380 - 22 * (k - 1)} for k in range(2, n + 1)] + [
        {"var": "seuil", "role": "control", "x": 20, "y": 10}, {"id": "d20", "kind": "panel", "x": 660, "y": 80, "w": 200, "h": 160, "text": "Libre"}]


TROP_PROFOND = "Un élément a 8 conteneurs au plus autour de lui, l'un dans l'autre : rien n'a changé."


def test_huit_conteneurs_au_plus_l_un_dans_l_autre(app):
    """Un élément a huit conteneurs au plus autour de lui. Dans le huitième panneau, un élément se pose encore ; un panneau
    aussi, et dans ce neuvième plus rien n'entre : ni ce qu'on y tire, ni ce qu'on y met par la fiche. Le geste est refusé,
    le dit, et ne change rien."""
    srv, page = app
    journal = ouvre(srv, page, vis={"Main": boucle(emboites(8))})
    lus = poses(page)
    assert lus["d:d8"][:4] == ["d:d7", "", 10, 10] and lus["d:d20"][:2] == ["", ""]
    # L'intérieur du huitième commence en (98, 158) de la feuille. Le panneau « Libre » s'y pose, tiré par sa barre : il a
    # huit conteneurs autour de lui.
    tire(page, "d:d20", (300, 250), prise=(60, 10))
    expect(boite(page, "d:d8").locator(":scope > .fd-panel > .fd-hold > .face-item")).to_have_count(1)
    assert poses(page)["d:d20"][:4] == ["d:d8", "", 140, 80]
    # Dans ce neuvième, rien n'entre : tiré de la feuille, « seuil » revient où il était.
    tire(page, "v:seuil", (330, 320))
    expect(page.locator(".toast").last).to_have_text(TROP_PROFOND)
    expect(page.locator('.face-sheet > .face-item[data-key="v:seuil"]')).to_have_count(1)
    assert poses(page)["v:seuil"][:4] == ["", "", 20, 10]
    expect(page.locator(".toast")).to_have_count(0, timeout=10000)
    # Ni par la fiche : « Dans » reprend « La feuille ».
    prend(page, "v:seuil")
    regle(page, "in", "d:d20")
    expect(page.locator(".toast").last).to_have_text(TROP_PROFOND)
    expect(champ(page, "in")).to_have_value("")
    # Dans le huitième, il entre.
    regle(page, "in", "d:d8")
    expect(boite(page, "d:d8").locator(":scope > .fd-panel > .fd-hold > .face-item")).to_have_count(2)
    forme, lus = elements(page, srv)
    assert forme == 48 and lus["seuil"]["in"] == "d8" and lus["d20"]["in"] == "d8"
    assert journal == []


# --- des onglets et leur variable ------------------------------------------------------------------------------------------------

# Trois boîtes d'onglets, chacune avec sa variable : « lieu », une commande de texte ; « choix », une commande, un nombre ;
# « montre », un indicateur — et « choix » est posé sur le premier onglet de celle-ci. Un panneau à l'écart, à gauche.
TROIS = [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}, {"id": "trois", "title": "Trois"}]
CLASSEUR = [
    {"var": "arreter", "x": 320, "y": 20}, {"var": "lieu", "x": 480, "y": 20}, {"var": "dit", "x": 650, "y": 20}, {"var": "tours", "x": 800, "y": 20},
    {"id": "d1", "kind": "tabs", "x": 320, "y": 100, "w": 300, "h": 140, "pages": TROIS, "pageVar": "lieu"},
    {"id": "d5", "kind": "text", "in": "d1", "page": "un", "x": 20, "y": 20, "text": "Premier"},
    {"id": "d6", "kind": "text", "in": "d1", "page": "deux", "x": 20, "y": 20, "text": "Deuxième"},
    {"id": "d7", "kind": "text", "in": "d1", "page": "trois", "x": 20, "y": 20, "text": "Troisième"},
    {"id": "d2", "kind": "tabs", "x": 640, "y": 100, "w": 300, "h": 140, "pages": TROIS, "pageVar": "choix"},
    {"id": "d3", "kind": "tabs", "x": 320, "y": 260, "w": 300, "h": 140, "pages": TROIS, "pageVar": "montre"},
    {"var": "choix", "in": "d3", "page": "un", "x": 20, "y": 20},
    {"var": "montre", "in": "d3", "page": "deux", "x": 20, "y": 20},
    {"id": "d4", "kind": "panel", "x": 20, "y": 100, "w": 240, "h": 140, "text": "À l'écart"},
    {"id": "d8", "kind": "text", "in": "d4", "x": 20, "y": 20, "text": "Hors de la fenêtre"},
]
# La fenêtre du programme montre ce qui est à droite : le panneau « À l'écart » n'y est pas.
ZONE = {"x": 300, "y": 0, "w": 660, "h": 420}


def classeur(elements=None):
    """Un VI qui tourne jusqu'à « arrêter », cinq millisecondes par tour : « montre », un indicateur, redit « choix », une
    commande ; « dit », un texte, redit « lieu » ; « tours » compte."""
    interieur = ([
        rd("rc", "choix", 40, 40), wr("wm", "montre", 200, 44), rd("rp", "lieu", 40, 120), wr("wd", "dit", 200, 124),
        node("inc", "num.inc", 40, 200), wr("wt", "tours", 200, 204), rd("ra", "arreter", 40, 280),
        node("c5", "const.i32", 40, 360, value=5), node("at", "time.wait", 200, 350),
    ], [
        wire(1, ("rc", "out"), ("wm", "in")), wire(2, ("rp", "out"), ("wd", "in")), wire(3, ("L", "i"), ("inc", "x")), wire(4, ("inc", "out"), ("wt", "in")),
        wire(5, ("ra", "out"), ("L", "stop")), wire(6, ("c5", "out"), ("at", "ms")),
    ])
    L = {"id": "L", "type": "while", "x": 40, "y": 40, "w": 420, "h": 440, "tunnels": [], "frames": [{"nodes": interieur[0], "wires": interieur[1]}]}
    variables = [var("arreter", "arrêter", "bool", "in", False), var("choix", "choix", "i32", "in", 0), var("lieu", "lieu", "string", "in", ""),
                 var("montre", "montre", "i32", "out", 0), var("dit", "dit", "string", "out", ""), var("tours", "tours", "i32", "out", 0)]
    return [L], [], variables, CLASSEUR if elements is None else elements


def saisie(page, vid):
    """Le champ d'une commande."""
    return boite(page, "v:" + vid).locator("input.fe-box")


def saisit(page, vid, valeur):
    c = saisie(page, vid)
    c.fill(str(valeur))
    c.press("Enter")


def montres(page):
    """L'onglet que montre chacune des trois boîtes, lu en une fois."""
    return page.evaluate("""() => ['d:d1', 'd:d2', 'd:d3'].map((k) => [...document.querySelectorAll(`.face-item[data-key="${k}"] > .fd-tabs > .fd-tabs-body > .fd-hold`)]
        .filter((n) => !n.hidden).map((n) => n.dataset.page).join())""")


def test_des_onglets_et_leur_variable(app):
    """Des onglets peuvent lier une variable à l'onglet montré : un texte dit son nom, un nombre son rang à partir de 0.
    Une commande : un clic sur un onglet la règle, et les onglets la suivent quand on la règle ; au départ, une commande de
    texte vide reçoit l'onglet montré ; une valeur qui ne désigne aucun onglet les laisse où ils sont. Un indicateur : rien
    ne l'écrit d'ici, et tant que le VI ne tourne pas sa barre se clique. « Modifier » montre les mêmes onglets ; la fiche
    dit la variable, ce qu'elle vaut pour l'onglet qu'on voit, et la change."""
    srv, page = app
    journal = ouvre(srv, page, vis={"Main": classeur()}, mode="use")
    # Au départ : le premier onglet partout ; la commande de texte, vide, l'a reçu.
    assert montres(page) == ["un", "un", "un"]
    expect(saisie(page, "lieu")).to_have_value("un")
    # Un clic sur un onglet règle la commande ; la commande réglée change l'onglet.
    onglet(page, "d:d1", "deux").click()
    montre(page, "d:d1", "deux")
    expect(saisie(page, "lieu")).to_have_value("deux")
    expect(boite(page, "d:d6")).to_be_visible()
    saisit(page, "lieu", "trois")
    montre(page, "d:d1", "trois")
    saisit(page, "lieu", "ailleurs")                                               # aucun onglet de ce nom : ils restent
    expect(saisie(page, "lieu")).to_have_value("ailleurs")
    assert montres(page) == ["trois", "un", "un"]
    # Un nombre : le rang, à partir de 0.
    onglet(page, "d:d2", "trois").click()
    montre(page, "d:d2", "trois")
    expect(saisie(page, "choix")).to_have_value("2")
    saisit(page, "choix", 1)
    montre(page, "d:d2", "deux")
    saisit(page, "choix", 7)                                                       # hors de la liste : ils restent
    expect(saisie(page, "choix")).to_have_value("7")
    assert montres(page) == ["trois", "deux", "un"]
    # Un indicateur : tant que le VI ne tourne pas, sa barre se clique, et rien ne l'écrit.
    assert [o[3] for o in onglets_lus(page, "d:d3")["barre"]] == [False, False, False]
    onglet(page, "d:d3", "deux").click()
    montre(page, "d:d3", "deux")
    expect(boite(page, "v:montre").locator("output").first).to_have_text("0")
    expect(saisie(page, "choix")).to_be_hidden()                                    # posé sur le premier onglet, qu'on ne voit plus
    # « Modifier » montre les mêmes onglets, « Utiliser » les retrouve.
    modifier(page)
    assert montres(page) == ["trois", "deux", "deux"]
    # La fiche : la variable, et ce qu'elle vaut pour l'onglet qu'on voit.
    prend(page, "d:d1", -20, 10)
    assert champ(page, "pages-var").input_value() == "lieu"
    choix = {v: (l.split(" — ")[0], l.rsplit(", ", 1)[-1]) for v, l in options(page, "pages-var")}
    assert choix == {"": ("(aucune)", "(aucune)"), "choix": ("choix", "commande"), "lieu": ("lieu", "commande"), "montre": ("montre", "indicateur"),
                     "dit": ("dit", "indicateur"), "tours": ("tours", "indicateur")}
    assert champ(page, "pages-var").get_attribute("title") == (
        "Elle vaut le nom de l'onglet montré : « trois » pour celui-ci. Une commande : la face-avant la règle à chaque changement d'onglet, et le diagramme change "
        "d'onglet en l'écrivant. Une valeur qui ne désigne aucun onglet les laisse où ils sont.")
    prend(page, "d:d3", -20, 10)
    assert champ(page, "pages-var").get_attribute("title") == (
        "Elle vaut le rang de l'onglet montré, à partir de 0 : 1 pour celui-ci. Un indicateur : seul le diagramme choisit l'onglet. Tant qu'il tourne, la barre "
        "d'onglets ne se clique pas. Une valeur qui ne désigne aucun onglet les laisse où ils sont.")
    # La changer : aucune, puis une autre.
    regle(page, "pages-var", "")
    assert "pageVar" not in elements(page, srv)[1]["d3"]
    assert champ(page, "pages-var").get_attribute("title").startswith("Une variable que cette face-avant montre : un nombre — le rang de l'onglet, à partir de 0 — ou un texte — son nom. ")
    regle(page, "pages-var", "tours")
    assert elements(page, srv)[1]["d3"]["pageVar"] == "tours"
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    utiliser(page)
    assert montres(page) == ["trois", "deux", "deux"]
    assert journal == []


def test_une_variable_d_onglet_qui_ne_convient_pas(app):
    """La variable que disent des onglets peut ne plus convenir : elle n'est ni un nombre ni un texte, ou la face-avant ne
    la montre pas. La fiche la nomme et dit pourquoi ; les onglets vont alors au clic, comme sans variable. Une variable
    que le VI n'a pas est oubliée à l'ouverture."""
    srv, page = app
    deux = [{"id": "a", "title": "A"}, {"id": "b", "title": "B"}]
    journal = ouvre(srv, page, vis={"Main": boucle([
        {"id": "d1", "kind": "tabs", "x": 20, "y": 100, "w": 240, "h": 120, "pages": deux, "pageVar": "arreter"},     # un booléen
        {"id": "d2", "kind": "tabs", "x": 280, "y": 100, "w": 240, "h": 120, "pages": deux, "pageVar": "memo"},        # une locale qui n'est pas posée
        {"id": "d3", "kind": "tabs", "x": 540, "y": 100, "w": 240, "h": 120, "pages": deux, "pageVar": "fantome"},     # rien de ce nom
        {"var": "arreter", "x": 20, "y": 20},
    ])})
    for cle, valeur, dit in (("d:d1", "arreter", "« arreter » (ni un nombre ni un texte)"), ("d:d2", "memo", "« memo » (absente de cette face-avant)"), ("d:d3", "", "(aucune)")):
        prend(page, cle, -20, 10)
        assert champ(page, "pages-var").input_value() == valeur
        assert champ(page, "pages-var").locator("option:checked").inner_text() == dit
    # Le fichier garde les deux premières ; la troisième est oubliée dès qu'on enregistre un changement.
    regle(page, "pages-title", "Autre")
    lus = elements(page, srv)[1]
    assert lus["d1"]["pageVar"] == "arreter" and lus["d2"]["pageVar"] == "memo" and "pageVar" not in lus["d3"]
    # Elles vont au clic.
    utiliser(page)
    for cle in ("d:d1", "d:d2", "d:d3"):
        onglet(page, cle, "b").click()
        montre(page, cle, "b")
    assert journal == []


def test_grise_ou_invisible_avec_son_conteneur(app):
    """Un panneau grisé l'est avec ce qu'il contient : tout y est pâli et rien ne s'y règle ; un élément grisé dans un
    panneau grisé ne pâlit pas deux fois. Des onglets invisibles ne se voient pas, ni ce qu'ils contiennent. En
    « Modifier », tout se voit et se choisit encore, et la fiche d'un conteneur règle son état comme celui d'un autre
    élément."""
    srv, page = app
    elements_ = [
        {"id": "d1", "kind": "panel", "x": 20, "y": 20, "w": 260, "h": 200, "text": "Grisé", "dimmed": True},
        {"var": "gain", "in": "d1", "x": 20, "y": 20}, {"var": "produit", "in": "d1", "x": 20, "y": 90, "dimmed": True},
        {"id": "d2", "kind": "tabs", "x": 300, "y": 20, "w": 260, "h": 200, "pages": [{"id": "a", "title": "A"}, {"id": "b", "title": "B"}], "invisible": True},
        {"var": "tours", "in": "d2", "x": 20, "y": 20},
        {"var": "pas", "x": 20, "y": 240},
    ]
    journal = ouvre(srv, page, vis={"Main": boucle(elements_)}, mode="use")
    lit = """() => { const de = (k, sel = '') => document.querySelector(`.face-item[data-key="${k}"]${sel}`); const s = (k, sel) => getComputedStyle(de(k, sel)); return {
        panneau: [s('d:d1', ' > .fd').opacity, de('d:d1', ' > .fd').inert], gain: s('v:gain', ' > .fe').opacity, produit: s('v:produit', ' > .fe').opacity,
        onglets: [s('d:d2').visibility, s('v:tours').visibility, de('d:d2', ' > .fd').inert], pas: s('v:pas', ' > .fe').opacity }; }"""
    assert page.evaluate(lit) == {"panneau": ["0.45", True], "gain": "1", "produit": "1", "onglets": ["hidden", "hidden", True], "pas": "1"}
    # La souris n'atteint pas ce qu'un panneau grisé contient.
    boite(page, "v:gain").click(force=True, position={"x": 40, "y": 30})
    assert page.evaluate("document.activeElement.closest('.face-item')?.dataset.key ?? ''") != "v:gain"
    # « Modifier » : rien n'y est inerte, l'invisible s'y voit, et ce qu'un conteneur grisé contient se choisit.
    modifier(page)
    lu = page.evaluate(lit)
    assert lu["panneau"][1] is False and lu["onglets"] == ["visible", "visible", False]
    prend(page, "v:gain")
    assert choisis(page) == ["v:gain"]
    prend(page, "d:d1", 60, 10)
    assert [champ(page, c).input_value() for c in ("dimmed", "invisible")] == ["1", "0"]
    regle(page, "dimmed", "0")
    assert "dimmed" not in elements(page, srv)[1]["d1"]
    utiliser(page)
    lu = page.evaluate(lit)
    assert lu["panneau"] == ["1", False] and lu["produit"] == "0.45"               # le panneau ne l'est plus : son élément grisé l'est seul
    assert journal == []


def barre_tenue(page, cle):
    """Les onglets d'une barre qui ne se cliquent pas."""
    return [o[3] for o in onglets_lus(page, cle)["barre"]]


def test_le_diagramme_change_d_onglet(app):
    """Pendant que le VI tourne, lancé de sa face-avant : des onglets liés à une commande la règlent au clic, et le diagramme
    la lit ; ceux d'un indicateur suivent ce que le diagramme y écrit, et leur barre ne se clique pas tant qu'il tourne —
    à la fin, elle se clique de nouveau. Une valeur hors de la liste les laisse où ils sont. Ce que le diagramme a choisi
    pendant qu'on regardait le diagramme se retrouve en revenant à la face-avant."""
    srv, page = app
    compte = [{"var": "seuil", "role": "control", "x": 20, "y": 20},
              {"id": "d1", "kind": "tabs", "x": 20, "y": 100, "w": 320, "h": 140, "pages": [{"id": "p0"}, {"id": "p1"}, {"id": "p2"}, {"id": "p3"}], "pageVar": "tours"},
              {"var": "tours", "in": "d1", "page": "p3", "x": 20, "y": 20}]
    journal = ouvre(srv, page, vis={"Main": classeur(), "Compte": boucle(compte)}, mode="use")
    execute(page, "En cours…")
    # Le programme a reçu l'onglet montré au départ : la commande de texte, vide, l'avait pris.
    expect(boite(page, "v:dit").locator("output").first).to_have_text("un")
    # La barre des onglets d'un indicateur ne se clique pas tant que le VI tourne ; celle d'une commande, si.
    assert barre_tenue(page, "d:d3") == [False, True, True] and barre_tenue(page, "d:d2") == [False, False, False] and barre_tenue(page, "d:d1") == [False, False, False]
    # Un clic sur les onglets de « choix » : le diagramme le lit, écrit « montre », et les onglets de « montre » suivent.
    onglet(page, "d:d2", "deux").click()
    montre(page, "d:d3", "deux")
    expect(boite(page, "v:montre").locator("output").first).to_have_text("1")
    assert barre_tenue(page, "d:d3") == [True, False, True]
    onglet(page, "d:d2", "trois").click()
    montre(page, "d:d3", "trois")
    # Un texte : le diagramme reçoit le nom de l'onglet.
    onglet(page, "d:d1", "deux").click()
    expect(boite(page, "v:dit").locator("output").first).to_have_text("deux")
    # Une valeur hors de la liste : le diagramme l'écrit dans « montre », dont les onglets restent où ils sont.
    onglet(page, "d:d2", "un").click()
    montre(page, "d:d3", "un")
    saisit(page, "choix", 9)
    onglet(page, "d:d1", "trois").click()                                           # un tour de plus du diagramme, pour être sûr qu'il a lu le 9
    expect(boite(page, "v:dit").locator("output").first).to_have_text("trois")
    assert montres(page) == ["trois", "un", "un"]
    # « arrêter » : le VI finit, et la barre se clique de nouveau.
    boite(page, "v:arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    assert barre_tenue(page, "d:d3") == [False, False, False]
    onglet(page, "d:d3", "deux").click()
    montre(page, "d:d3", "deux")
    expect(boite(page, "v:montre").locator("output").first).to_have_text("9")
    # « Compte » : ses onglets suivent « tours », qui s'arrête à 3. Lancé, puis c'est le diagramme qu'on regarde pendant
    # qu'il tourne : en revenant, les onglets montrent ce que le diagramme a choisi.
    open_vi(page, "Compte", project="Conteneurs")
    face(page)
    montre(page, "d:d1", "p0")
    saisit(page, "seuil", 3)
    page.locator("#face-run").click()
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    expect(page.locator("#console-out")).to_contain_text(re.compile(r"tours = 3(\n|$)"), timeout=120000)
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_visible()
    montre(page, "d:d1", "p3")
    expect(boite(page, "v:tours").locator("output").first).to_have_text("3")
    assert journal == []


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    """Le programme à IHM de ces essais, compilé une fois : le classeur, dont la fenêtre montre la zone de droite."""
    d = avec_ihm(projet(tmp_path_factory.mktemp("classeur"), {"Main": classeur()}, nom="Classeur"), {"on": True, "title": "Classeur", "zone": ZONE, "stop": "arreter"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Classeur")


def au_clavier(page):
    """Ce qui a le clavier dans la fenêtre : la balise, et l'élément où elle est."""
    return page.evaluate("(() => { const a = document.activeElement; return [a.tagName, a.closest('.face-item')?.dataset.key ?? '']; })()")


def test_dans_la_fenetre_du_programme(programme, fenetre):
    """La fenêtre du programme montre la zone : un conteneur qui y est vient avec ce qu'il contient, où que soit posé chaque
    élément dans son intérieur ; un conteneur qui n'y est pas n'est pas dessiné, ni rien de ce qu'il contient. Les onglets
    y vivent : un clic règle leur commande, le diagramme choisit ceux d'un indicateur, dont la barre ne se clique pas tant
    qu'il tourne. L'onglet qu'on quitte rend le clavier : Tab reprend au premier élément de la fenêtre. Le diagramme
    fini, tous les onglets se parcourent encore."""
    i, page = fenetre(programme, largeur=ZONE["w"], hauteur=ZONE["h"])
    expect(page).to_have_title("Classeur")
    expect(boite(page, "d:d1")).to_be_visible()
    lus = poses(page)
    assert sorted(lus) == sorted(["v:arreter", "v:lieu", "v:dit", "v:tours", "d:d1", "d:d5", "d:d6", "d:d7", "d:d2", "d:d3", "v:choix", "v:montre"])   # ni « À l'écart », ni son texte
    assert lus["d:d5"] == ["d:d1", "un", 20, 20, True] and lus["v:choix"] == ["d:d3", "un", 20, 20, True] and lus["v:montre"][:2] == ["d:d3", "deux"] and not lus["v:montre"][4]
    # La zone commence à 300 px de la feuille : le texte du premier onglet est à sa place dans la fenêtre.
    b = box_of(boite(page, "d:d5"))
    assert (round(b["x"]), round(b["y"])) == (320 - 300 + 1 + 20, 100 + 30 + 1 + 20)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight")
    # Il vit : la commande de texte, vide, a reçu l'onglet montré ; la barre des onglets d'un indicateur est tenue.
    voit(i, lambda p: p.valeurs.get("lieu") == "un" and p.valeurs.get("dit") == "un")
    assert barre_tenue(page, "d:d3") == [False, True, True] and barre_tenue(page, "d:d2") == [False, False, False]
    onglet(page, "d:d2", "deux").click()
    voit(i, lambda p: p.valeurs.get("choix") == 1 and p.valeurs.get("montre") == 1)
    montre(page, "d:d3", "deux")
    expect(boite(page, "v:montre").locator("output").first).to_have_text("1")
    onglet(page, "d:d1", "trois").click()
    voit(i, lambda p: p.valeurs.get("dit") == "trois")
    expect(boite(page, "d:d7")).to_be_visible()
    # L'onglet qu'on quitte rend le clavier. « choix » est posé sur le premier onglet de ceux que le diagramme tient : on y
    # écrit 2, le diagramme passe au troisième, et le champ qu'on tenait n'est plus là.
    onglet(page, "d:d2", "un").click()
    montre(page, "d:d3", "un")
    c = saisie(page, "choix")
    c.fill("2")
    c.press("Enter")
    montre(page, "d:d3", "trois")
    montre(page, "d:d2", "trois")                                                   # les onglets de « choix » l'ont suivi aussi
    expect(c).to_be_hidden()
    assert au_clavier(page) == ["BODY", ""]
    page.keyboard.press("Tab")
    assert au_clavier(page) == ["BUTTON", "v:arreter"]
    voit(i, lambda p: p.valeurs.get("choix") == 2)
    # Le bouton d'arrêt finit le diagramme : la fenêtre reste, et tous les onglets se parcourent.
    boite(page, "v:arreter").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    assert barre_tenue(page, "d:d3") == [False, False, False]
    onglet(page, "d:d3", "deux").click()
    montre(page, "d:d3", "deux")
    expect(boite(page, "v:montre").locator("output").first).to_have_text("2")
    onglet(page, "d:d1", "un").click()
    montre(page, "d:d1", "un")
    ferme(page)
    assert i.sortie() == 0


def test_l_aide_dit_les_conteneurs(app):
    """L'aide de la face-avant a ses lignes pour un panneau et des onglets : ce qu'ils sont, comment on y pose un élément,
    ce que fait leur suppression, leur fiche, la variable de l'onglet montré ; celle de l'IHM du programme dit ce que la
    fenêtre en montre."""
    srv, page = app
    ouvre(srv, page)
    prend(page, "d:d1", 60, 10)
    page.locator("#inspector .insp-title-line .help-q").click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("ajouter un texte, un cadre, un panneau, des onglets",
                  "deux décors qui contiennent d'autres éléments ; « Ajouter un panneau », « Ajouter des onglets », au clic droit sur la feuille",
                  "lâcher un élément dessus l'y fait entrer — sur l'onglet que la feuille montre —, le lâcher sur la feuille l'en sort",
                  "retire ce qu'ils contiennent, et le dit",
                  "« Onglet » choisit celui que la feuille montre, comme un clic sur sa barre",
                  "une variable que la face-avant montre — un nombre, le rang de l'onglet à partir de 0, ou un texte, son nom",
                  "posé dans un panneau ou dans des onglets, il se centre dans leur intérieur"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    page.locator('.help-topic[data-topic="ihm"]').click()
    expect(aide.locator(".help-body")).to_contain_text("ils viennent dans la fenêtre avec tout ce qu'ils contiennent, et leurs onglets s'y cliquent ; hors de la zone, ils n'y sont pas")
