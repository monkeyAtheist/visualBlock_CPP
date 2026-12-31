"""Plusieurs fenêtres dans une IHM, dans l'éditeur (après la 0.62). L'onglet « Vue web » : une planche les montre toutes, sous
celle du programme, et défile vers le bas ; au-dessus d'elle, un onglet par fenêtre, qui y mène. On en ajoute d'un clic, on en
lâche une sur une autre, dont elle dépend alors ; un élément y entre quand on l'y lâche, et une fenêtre se déplace, se
redimensionne, se copie et se supprime avec ce qu'elle contient. Sa fiche dit dont elle dépend, comment elle s'ouvre, ce que
l'utilisateur peut en faire ; un bouton de fenêtre, un article de menu l'ouvrent ou ferment la leur ; « Aperçu » les ouvre et
les ferme sans compiler.

Puis la face-avant d'un VI : les mêmes fenêtres et les mêmes gestes sur sa feuille ; « Exécuter ce VI » y montre lesquelles le
diagramme a ouvertes.

Les fenêtres d'un programme, dans son navigateur, sont dans tests/test_ui_fenetres.py ; dans sa fenêtre de bureau, dans
tests/test_vue_bureau_fenetres.py ; ce que le cœur en lit, vérifie et génère, dans tests/test_fenetres_ihm.py.

    python3 -m pytest tests/test_ui_fenetres_editeur.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from test_face_avant import boucle
from test_fenetres_ihm import programme_du_banc
from test_ihm import avec_ihm
from test_ui import app, box_of, browser, open_vi, saved_vi  # noqa: F401
from test_ui_face_avant import ecrit, face, modifier, utiliser
from test_ui_face_conteneurs import boite, champ, poses, prend
from test_ui_face_conteneurs import choisis as choisis_face
from test_ui_face_conteneurs import regle as regle_face
from test_ui_structures import save
from test_ui_vue_apercu import apercu, journal
from test_ui_vue_dessinee import (ARBRE, canevas, choisis, choisit, choix_de, dessine_dans, enregistre, fiche, fiche_lue, fiche_refaite, ouvre_la_vue, par_le_menu_de, pose, pourquoi, rangs, rangs_du_modele, regle, sur_le_disque,
                                  verifie_le_projet)
from test_ui_vue_reprise import ECRITE, dialogue
from test_ui_vue_style import fichier
from test_ui_vue_style import montre as sous_onglet
from test_ui_vue_web import atelier  # noqa: F401

# Une vue à deux fenêtres, sur la boucle de tests/test_face_avant.py : « Réglages » dépend de celle du programme, et un bouton
# l'ouvre ; « Journal » est à part, ouverte au départ. Sur la planche, elles sont sous celle du programme.
VUE = {"format": 12, "window": {"title": "Banc", "w": 560, "h": 300}, "items": [
    {"id": "gain", "kind": "field", "var": "gain", "x": 20, "y": 60, "w": 120},
    {"id": "tours", "kind": "field", "var": "tours", "x": 260, "y": 60, "w": 100},
    {"id": "ouvre", "kind": "goto", "x": 20, "y": 250, "w": 140, "h": 32, "to": "#reglages"},
    {"id": "reglages", "kind": "popup", "x": 0, "y": 360, "w": 280, "h": 160, "text": "Réglages", "parent": "!main", "at": [40, 60]},
    {"id": "pas", "kind": "slider", "var": "pas", "in": "reglages", "x": 20, "y": 20, "w": 200, "min": 0, "max": 10},
    {"id": "fin", "kind": "goto", "in": "reglages", "x": 180, "y": 110, "w": 80, "h": 30, "to": "!close"},
    {"id": "journal", "kind": "popup", "x": 330, "y": 360, "w": 200, "h": 120, "text": "Journal", "shown": True},
    {"id": "produit", "kind": "field", "var": "produit", "in": "journal", "x": 20, "y": 20, "w": 100}]}
PROGRAMME, REGLAGES, JOURNAL = ["Programme", ""], ["Réglages", "reglages"], ["Journal", "journal"]


def bande(page, ou=".vd"):
    """Les onglets des fenêtres, au-dessus de la planche, lus en une fois : [titre, nom] de chacun, celui de la fenêtre où l'on
    est ('' : celle du programme), et ce que dit le bouton qui en ajoute une."""
    return page.evaluate("""(ou) => { const l = [...document.querySelectorAll(ou + ' > .vd-strip .vd-popup')]; return {
        fenetres: l.map((b) => [b.textContent, b.dataset.popup]),
        ici: l.filter((b) => b.classList.contains('on') && b.getAttribute('aria-selected') === 'true').map((b) => b.dataset.popup).join(),
        plus: document.querySelector(ou + ' > .vd-strip [data-key="vd-popup-add"]')?.textContent ?? null }; }""", ou)


def legendes(page):
    """Ce qu'on lit sous chaque fenêtre de la planche, en deux lignes."""
    return page.evaluate("() => Object.fromEntries([...document.querySelectorAll('.vd-caption')].map((c) => [c.dataset.popup, [...c.children].map((l) => l.textContent)]))")


def passe_a(page, nom, ou=".vd"):
    """Va à une fenêtre par son onglet ('' : celle du programme), et attend sa fiche."""
    onglet = page.locator(f'{ou} > .vd-strip .vd-popup[data-popup="{nom}"]')
    onglet.click()
    expect(onglet).to_have_attribute("aria-selected", "true")
    if ou == ".vd" and nom:
        expect(fiche(page, "vi-id")).to_have_value(nom)
    elif ou == ".vd":
        expect(page.locator("#inspector .insp-title")).to_have_text("Vue web")


def lus(page, *noms):
    """Ce que le modèle ouvert garde de ces éléments, de ce qui dit leur place : {nom: …} ; rien pour un élément qu'il n'a pas."""
    tous = {e["id"]: e for e in page.evaluate("async () => (await import('/js/store.js')).activePage().model.items")}
    return {n: {k: v for k, v in tous[n].items() if k in ("x", "y", "w", "h", "in", "parent", "at")} if n in tous else None for n in noms}


def fenetres_au_menu(page):
    """Déroule « Édition », « Fenêtres », et lit le sous-menu en une fois : [clé, libellé, éteinte ?, cochée ?] ; il reste ouvert."""
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-view-popups"]').focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator(".menu.bar .menu.sub")).to_be_visible()
    return page.locator(".menu.bar .menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.dataset.key ?? '', e.textContent.trim(), e.disabled, e.getAttribute('aria-checked')])")


def dans(page, nom):
    """La fenêtre de la planche où un élément est dessiné ('' : celle du programme, ou la planche)."""
    return page.evaluate("(nom) => %s.querySelector(`.vd-sheet [data-key=\"${nom}\"]`).parentElement.closest('.decor-popup')?.dataset.key ?? ''" % ARBRE, nom)


def entrees_du_menu(page):
    """Ce que propose un menu ouvert d'un clic droit."""
    expect(page.locator(".menu").first).to_be_visible()
    return [t.split("\n")[0] for t in page.locator(".menu > .menu-item").all_inner_texts()]


def coin(page, nom, dx=4, dy=4):
    """Un point d'un élément, compté de son coin, dans la fenêtre de l'éditeur."""
    b = box_of(pose(page, nom))
    return b["x"] + dx, b["y"] + dy


def tire(page, de, vers, garde=False):
    """Tire ce qui est sous un point jusqu'à un autre ; garde : sans le lâcher."""
    page.mouse.move(*de)
    page.mouse.down()
    page.mouse.move((de[0] + vers[0]) / 2, (de[1] + vers[1]) / 2, steps=5)
    page.mouse.move(*vers, steps=5)
    if not garde:
        page.mouse.up()


def pose_de_la_palette(page, sorte, vers):
    """Glisse une ligne de la palette jusqu'à un point de l'écran."""
    ligne = page.locator(f'.vd-pal[data-kind="{sorte}"]').first
    ligne.scroll_into_view_if_needed()
    b = box_of(ligne)
    page.mouse.move(b["x"] + 20, b["y"] + 8)
    page.mouse.down()
    page.mouse.move(b["x"] + 34, b["y"] + 12, steps=3)
    page.mouse.move(*vers, steps=8)
    page.mouse.up()


def defilement(page, ou=".vd-scroll"):
    """[de combien la planche a défilé, de combien elle le peut] en hauteur."""
    return page.locator(ou).evaluate("(s) => [Math.round(s.scrollTop), s.scrollHeight - s.clientHeight]")


def defile_a(page, y, ou=".vd-scroll"):
    """Fait défiler la planche jusque-là."""
    page.locator(ou).evaluate("(s, y) => { s.scrollTop = y; }", y)
    assert defilement(page, ou)[0] == y


# --- la vue web ------------------------------------------------------------------------------------------------------------------

def test_la_planche_montre_toutes_les_fenetres(atelier):  # noqa: F811
    """Une vue à trois fenêtres, dans son onglet. Au-dessus du canevas, après les écrans : « Fenêtres », un onglet pour celle du
    programme, un pour chaque autre, et « + ». La planche les montre toutes, celle du programme en haut, les autres où le
    modèle les met, avec ce qu'elles contiennent ; sous chacune, son titre, la taille de son contenu, et où elle s'affiche.
    Un clic sur un onglet y passe : elle est choisie, sa fiche est là, et la planche défile jusqu'à elle. La planche défile
    plus bas que la dernière : il y a toujours où en poser une de plus. Rien n'est modifié tant qu'on ne change rien."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    assert bande(page) == {"fenetres": [PROGRAMME, REGLAGES, JOURNAL], "ici": "", "plus": "+"}
    assert legendes(page) == {"reglages": ["Réglages, 280 × 160", "Dans la fenêtre du programme"], "journal": ["Journal, 200 × 120", "À part, ouverte au départ"]}
    assert page.locator(".vd-tag").inner_text() == "Fenêtre du programme, 560 × 300"
    # La taille du modèle est celle du contenu : la barre de titre et la bordure sont autour.
    places = canevas(page)["places"]
    assert places["reglages"] == [0, 360, 282, 190] and places["journal"] == [330, 360, 202, 150], places
    dedans = page.evaluate("""() => Object.fromEntries([...%s.querySelectorAll('.decor-popup .vue-item')].map((b) => [b.dataset.key, b.parentElement.closest('.decor-popup').dataset.key]))""" % ARBRE)
    assert dedans == {"pas": "reglages", "fin": "reglages", "produit": "journal"}
    assert pose(page, "fin").locator(".fd-goto").inner_text() == "Fermer" and pose(page, "ouvre").locator(".fd-goto").inner_text() == "Réglages"
    # La planche continue sous la dernière fenêtre : 320 pixels libres, au moins.
    fin = page.evaluate("() => { const b = document.querySelector('.vd-board').getBoundingClientRect(), f = %s.querySelector('[data-key=\"reglages\"]').getBoundingClientRect(); return Math.round(b.bottom - f.bottom); }" % ARBRE)
    assert fin == 320 and defilement(page)[0] == 0 and defilement(page)[1] > 100
    # Un onglet : sa fenêtre est choisie, et sous les yeux.
    passe_a(page, "journal")
    expect(fiche(page, "vi-id")).to_have_value("journal")
    assert canevas(page)["choisis"] == ["journal"] and [canevas(page)[k] for k in ("titre", "sorte")] == ["Fenêtre", "S'ouvre et se ferme en marche"]
    vue_ = box_of(page.locator(".vd-scroll"))
    boite = box_of(pose(page, "journal"))
    assert vue_["y"] <= boite["y"] and boite["y"] + boite["height"] <= vue_["y"] + vue_["height"] and defilement(page)[0] > 0
    passe_a(page, "")
    expect(page.locator("#inspector .insp-title")).to_have_text("Vue web")
    assert defilement(page)[0] == 0 and canevas(page)["choisis"] == []
    assert fiche_lue(page, "vw-popups", "vw-popup-count") == ["Autres fenêtres", "2 fenêtres en plus de celle-ci"]
    # Choisir un élément passe à sa fenêtre.
    choisit(page, "pas")
    expect(page.locator('.vd-popup[data-popup="reglages"]')).to_have_attribute("aria-selected", "true")
    assert page.locator(".vd-caption.on").get_attribute("data-popup") == "reglages"
    assert not canevas(page)["modifie"] and sur_le_disque(d) == VUE and verifie_le_projet(srv) == []


def test_ajouter_une_fenetre(atelier):  # noqa: F811
    """Une vue qui n'a que sa fenêtre : au-dessus du canevas, « + Fenêtre », seul. Un clic en ajoute une, à part, à une place
    libre sous celle du programme, et la choisit ; le modèle passe au format 12. D'un clic dans la palette aussi, à côté
    s'il y a la place, dessous sinon : deux fenêtres ne se recouvrent jamais, et l'on lit ce qui est écrit sous chacune.
    Lâchée sur la fenêtre du programme, elle en dépend, et s'y ouvrira là où on l'a lâchée — un message le dit — ; sur la
    planche, elle est dessinée à part. De même sur une autre fenêtre ; lâchée ailleurs, elle reste où elle tombe, à part.
    « Édition », « Fenêtres », et le clic droit en ajoutent, en recopient, en suppriment. La vérification du projet dit celles
    que rien n'ouvre."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {**VUE, "format": 2, "items": VUE["items"][:2]})
    assert bande(page) == {"fenetres": [], "ici": "", "plus": "+ Fenêtre"} and legendes(page) == {}
    page.locator('.vd [data-key="vd-popup-add"]').click()
    expect(fiche(page, "vi-id")).to_have_value("fenetre1")
    assert bande(page) == {"fenetres": [PROGRAMME, ["Fenêtre 1", "fenetre1"]], "ici": "fenetre1", "plus": "+"}
    assert legendes(page) == {"fenetre1": ["Fenêtre 1, 320 × 240", "À part"]}
    page.locator('.vd-pal[data-kind="popup"]').click()
    expect(fiche(page, "vi-id")).to_have_value("fenetre2")
    boites = {n: box_of(pose(page, n)) for n in ("fenetre1", "fenetre2")}
    feuille = box_of(page.locator(".vd-window"))
    assert boites["fenetre1"]["y"] >= feuille["y"] + feuille["height"] + 40
    assert boites["fenetre2"]["y"] >= boites["fenetre1"]["y"] + boites["fenetre1"]["height"] + 40, boites          # pas la place à côté
    # Lâchée sur la fenêtre du programme.
    passe_a(page, "")
    feuille = box_of(page.locator(".vd-window"))
    pose_de_la_palette(page, "popup", (feuille["x"] + 300, feuille["y"] + 200))
    expect(fiche(page, "vi-id")).to_have_value("fenetre3")
    expect(page.locator(".toast").last).to_have_text("« Fenêtre 3 » dépend de la fenêtre du programme : elle s'y ouvrira là où vous l'avez lâchée. Ici, elle se dessine à part.")
    # Elle dépend de la fenêtre du programme, et s'y ouvrira là ; la planche, elle, la montre avec les autres.
    lu = lus(page, "fenetre1", "fenetre2", "fenetre3")
    assert lu["fenetre1"] == {"x": 0, "y": 350} and lu["fenetre3"] == {"parent": "!main", "at": [140, 30], "x": 0, "y": 990}, lu
    assert legendes(page)["fenetre3"] == ["Fenêtre 3, 320 × 240", "Dans la fenêtre du programme"]
    # Lâchée sur une autre : elle dépend d'elle.
    passe_a(page, "fenetre1")
    x, y = coin(page, "fenetre1", 160, 60)
    pose_de_la_palette(page, "popup", (x, y))
    expect(fiche(page, "vi-id")).to_have_value("fenetre4")
    expect(page.locator(".toast").last).to_have_text("« Fenêtre 4 » dépend de « Fenêtre 1 » : elle s'y ouvrira là où vous l'avez lâchée. Ici, elle se dessine à part.")
    assert lus(page, "fenetre4")["fenetre4"]["parent"] == "fenetre1" and legendes(page)["fenetre4"] == ["Fenêtre 4, 320 × 240", "Dans « Fenêtre 1 »"]
    # Lâchée sur la planche, elle reste où elle tombe.
    passe_a(page, "fenetre1")
    x, y = coin(page, "fenetre1", 600, 100)
    pose_de_la_palette(page, "popup", (x, y))
    expect(fiche(page, "vi-id")).to_have_value("fenetre5")
    assert lus(page, "fenetre5")["fenetre5"] == {"x": 440, "y": 430} and legendes(page)["fenetre5"] == ["Fenêtre 5, 320 × 240", "À part"]
    # « Édition », « Fenêtres » : passer de l'une à l'autre, ajouter, recopier, supprimer.
    entrees = fenetres_au_menu(page)
    assert entrees[:7] == [["", "La fenêtre du programme", False, "false"], *(["", f"Fenêtre {k}", False, "true" if k == 5 else "false"] for k in range(1, 6)),
                           ["m-view-popup-add", "Ajouter une fenêtre", False, None]]
    assert entrees[7:] == [["m-view-popup-dup", "Dupliquer la fenêtre", False, None], ["m-view-popup-del", "Supprimer la fenêtre", False, None]]
    page.locator(".menu.bar .menu.sub .menu-item", has_text="Fenêtre 3").click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(fiche(page, "vi-id")).to_have_value("fenetre3")
    par_le_menu_de(page, "m-view-popups", "m-view-popup-del")
    expect(pose(page, "fenetre3")).to_have_count(0)
    # Le clic droit : sur la planche, sur la fenêtre du programme, sur un onglet.
    passe_a(page, "fenetre5")
    x, y = coin(page, "fenetre5", -40, 100)
    page.mouse.click(x, y, button="right")
    assert [t for t in entrees_du_menu(page) if "fenêtre" in t] == ["Ajouter une fenêtre"]                # sur la planche : à part, là
    page.keyboard.press("Escape")
    x, y = coin(page, "fenetre5", 200, 150)
    page.mouse.click(x, y, button="right")
    assert [t for t in entrees_du_menu(page) if "fenêtre" in t] == ["Ajouter une fenêtre", "Ajouter une fenêtre dedans", "Dupliquer la fenêtre", "Supprimer la fenêtre"], entrees_du_menu(page)
    page.locator(".menu > .menu-item", has_text="Ajouter une fenêtre dedans").click()
    expect(fiche(page, "vi-id")).to_have_value("fenetre3")                                             # le nom rendu par celle qu'on a supprimée
    assert lus(page, "fenetre3")["fenetre3"]["parent"] == "fenetre5"
    page.locator('.vd .vd-popup[data-popup="fenetre2"]').click(button="right")
    assert entrees_du_menu(page) == ["Ajouter une fenêtre", "Dupliquer la fenêtre", "Supprimer la fenêtre"]
    page.locator(".menu > .menu-item", has_text="Dupliquer la fenêtre").click()
    expect(fiche(page, "vi-id")).to_have_value("fenetre6")
    assert bande(page)["fenetres"][-1] == ["Fenêtre 2 (copie)", "fenetre6"] and lus(page, "fenetre6")["fenetre6"].get("parent") is None
    enregistre(page)
    lu = sur_le_disque(d)
    assert lu["format"] == 12 and lu["items"][:2] == VUE["items"][:2]
    assert lu["items"][2:4] == [{"id": "fenetre1", "kind": "popup", "x": 0, "y": 350, "text": "Fenêtre 1"}, {"id": "fenetre2", "kind": "popup", "x": 0, "y": 670, "text": "Fenêtre 2"}]
    assert verifie_le_projet(srv) == [
        ["warning", f"La vue web « principale » : rien n'ouvre la fenêtre « {e['id']} ». Elle n'est pas ouverte au départ, et ni un bouton, ni un menu, ni le diagramme ne l'ouvre "
                    "(nœud « Méthode », « Ouvrir la fenêtre »)."] for e in lu["items"][2:]]


def test_remplir_une_fenetre(atelier):  # noqa: F811
    """Un élément de la fenêtre du programme, tiré sur « Réglages », y entre : sa place est comptée du coin de son contenu ;
    tiré de « Réglages » dans « Journal », il change de fenêtre ; lâché dans celle du programme, il y revient ; lâché sur la
    planche, hors de toute fenêtre, il est à celle du programme, et sa fiche dit qu'on ne l'y verra pas. Ce qu'on pose d'un
    clic dans la palette arrive dans la fenêtre où l'on est. Dans l'intérieur d'une fenêtre, on trace un cadre de sélection,
    et « Tout choisir » ne prend que ce qu'elle contient. Ctrl+Z défait chaque geste."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    defile_a(page, 50)                                                                              # les trois fenêtres sont sous les yeux
    x, y = coin(page, "reglages")
    tire(page, coin(page, "gain"), (x + 60, y + 100))
    expect(page.locator('.vd-popup[data-popup="reglages"]')).to_have_attribute("aria-selected", "true")
    assert lus(page, "gain")["gain"] == {"x": 60, "y": 70, "w": 120, "in": "reglages"} and dans(page, "gain") == "reglages"
    x, y = coin(page, "journal")
    tire(page, coin(page, "pas"), (x + 20, y + 100))
    expect(page.locator('.vd-popup[data-popup="journal"]')).to_have_attribute("aria-selected", "true")
    assert lus(page, "pas")["pas"] == {"x": 20, "y": 70, "w": 200, "in": "journal"}
    x, y = coin(page, "tours")
    tire(page, coin(page, "pas"), (x - 100, y + 100))                                               # la fenêtre du programme
    expect(page.locator('.vd-popup[data-popup=""]')).to_have_attribute("aria-selected", "true")
    assert lus(page, "pas")["pas"] == {"x": 160, "y": 160, "w": 200} and dans(page, "pas") == ""
    assert fiche_lue(page, "vi-outside") == [None]
    x, y = coin(page, "journal")
    fiche_refaite(page, lambda: tire(page, coin(page, "pas"), (x + 250, y + 30)))                   # la planche
    assert lus(page, "pas")["pas"] == {"x": 580, "y": 390, "w": 200} and dans(page, "pas") == ""
    assert fiche_lue(page, "vi-outside") == ["Hors de la fenêtre"]
    assert pourquoi(page, "vi-outside") == ("Il est posé sur la planche, hors de toute fenêtre : le programme ne le montre pas. Ramenez-le dans celle du programme ou dans une autre, ou "
                                            "agrandissez-la.")
    # Ctrl+Z, geste par geste.
    for attendu in ({"x": 160, "y": 160, "w": 200}, {"x": 20, "y": 70, "w": 200, "in": "journal"}, {"x": 20, "y": 20, "w": 200, "in": "reglages"}):
        page.keyboard.press("Control+z")
        page.wait_for_function("(v) => import('/js/store.js').then((s) => JSON.stringify(((e) => [e.x, e.y, e.in])(s.activePage().model.items.find((x) => x.id === 'pas'))) === v)",
                               arg=json.dumps([attendu["x"], attendu["y"], attendu.get("in")], separators=(",", ":")))
        assert lus(page, "pas")["pas"] == attendu


def cadre(page, de, a):
    """Trace un cadre de sélection, d'un point de l'écran à un autre."""
    page.mouse.move(*de)
    page.mouse.down()
    page.mouse.move(*a, steps=6)
    page.mouse.up()


def test_poser_et_choisir_dans_la_fenetre_ou_l_on_est(atelier):  # noqa: F811
    """La fenêtre où l'on est — celle qu'on a choisie, ou celle de ce qu'on a choisi — reçoit ce qu'on pose d'un clic dans la
    palette, à une place libre, et ce qu'on colle. Dans son intérieur, on trace un cadre de sélection, qui ne prend que ce
    qu'elle contient ; « Tout choisir » de même, et de même encore dans celle du programme."""
    srv, page, _ = atelier
    dessine_dans(srv, page, VUE)
    defile_a(page, 50)
    passe_a(page, "journal")
    page.locator('.vd-pal[data-kind="led"]').first.click()
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    assert lus(page, "voyant1")["voyant1"]["in"] == "journal"
    a, b = (box_of(pose(page, n)) for n in ("produit", "voyant1"))
    assert a["y"] + a["height"] <= b["y"] or a["x"] + a["width"] <= b["x"], (a, b)                    # à une place libre
    page.locator('.vd-pal[data-var="total"]').click()
    expect(fiche(page, "vi-var")).to_have_value("total")
    assert lus(page, "champ1")["champ1"]["in"] == "journal"
    # Un cadre, tracé dans l'intérieur de la fenêtre.
    x, y = coin(page, "journal", 0, 0)
    cadre(page, (x + 190, y + 40), (x + 30, y + 70))
    assert canevas(page)["choisis"] == ["produit"], canevas(page)["choisis"]
    page.keyboard.press("Control+a")
    assert sorted(choisis(page)) == ["champ1", "produit", "voyant1"]
    # Copier d'une fenêtre, coller dans une autre.
    page.keyboard.press("Escape")
    choisit(page, "produit")
    page.keyboard.press("Control+c")
    choisit(page, "pas")                                                                             # on passe dans « Réglages »
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-var")).to_have_value("produit")
    copie = fiche_lue(page, "vi-id")[0]
    assert lus(page, copie)[copie]["in"] == "reglages", lus(page, copie)
    choisit(page, "tours")                                                                           # la fenêtre du programme
    page.keyboard.press("Control+a")
    assert sorted(choisis(page)) == ["gain", "ouvre", "tours"]
    page.keyboard.press("Escape")
    # Une forme posée d'un clic quand on est dans la fenêtre du programme : dans la fenêtre du programme.
    page.locator('.vd-pal[data-kind="label"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Texte")
    nom = fiche_lue(page, "vi-id")[0]
    assert "in" not in lus(page, nom)[nom] and dans(page, nom) == ""


def test_deplacer_redimensionner_copier_supprimer(atelier):  # noqa: F811
    """Une fenêtre se déplace sur la planche par son titre, avec ce qu'elle contient, à la grille ; elle n'entre dans aucune
    autre, et sa légende la suit. Ses poignées règlent la taille de son contenu. Les flèches la déplacent. « Dupliquer » la
    recopie avec ce qu'elle contient, à une place libre, sous un titre qui le dit ; ce que ses boutons ferment est la copie.
    Suppr la retire avec ce qu'elle contient, et le dit ; Ctrl+Z la rend."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    defile_a(page, 50)
    x, y = coin(page, "journal", 60, 14)
    tire(page, (x, y), (x - 40, y - 230))                                                            # sur la fenêtre du programme
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert lus(page, "journal", "produit") == {"journal": {"x": 290, "y": 130, "w": 200, "h": 120}, "produit": {"x": 20, "y": 20, "w": 100, "in": "journal"}}
    assert dans(page, "journal") == "" and dans(page, "produit") == "journal"
    assert legendes(page)["journal"] == ["Journal, 200 × 120", "À part, ouverte au départ"]          # lâchée d'une autre, elle n'en dépend pas pour autant
    legende, boite = box_of(page.locator('.vd-caption[data-popup="journal"]')), box_of(pose(page, "journal"))
    assert abs(legende["x"] - boite["x"]) <= 1 and 0 <= legende["y"] - boite["y"] - boite["height"] <= 8, (legende, boite)
    page.keyboard.press("Control+z")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert lus(page, "journal")["journal"] == {"x": 330, "y": 360, "w": 200, "h": 120}
    # Ses poignées : la taille de son contenu.
    passe_a(page, "reglages")
    b = box_of(pose(page, "reglages").locator(":scope > .face-grip.corner"))
    tire(page, (b["x"] + 4, b["y"] + 4), (b["x"] + 44, b["y"] + 24))
    expect(page.locator('.vd-caption[data-popup="reglages"] > div').first).to_have_text("Réglages, 320 × 180")
    assert lus(page, "reglages")["reglages"] == {"x": 0, "y": 360, "w": 320, "h": 180, "parent": "!main", "at": [40, 60]}
    # Au clavier : à la grille ; avec Maj, d'un pixel.
    page.locator(".vd-sheet").focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Shift+ArrowDown")
    assert [lus(page, "reglages")["reglages"][k] for k in ("x", "y")] == [10, 361]
    # Dupliquer.
    page.keyboard.press("Control+d")
    expect(fiche(page, "vi-id")).to_have_value("fenetre1")
    assert bande(page) == {"fenetres": [PROGRAMME, REGLAGES, JOURNAL, ["Réglages (copie)", "fenetre1"]], "ici": "fenetre1", "plus": "+"}
    assert lus(page, "fenetre1", "glissiere1") == {"fenetre1": {"x": 0, "y": 630, "w": 320, "h": 180, "parent": "!main", "at": [60, 80]},
                                                   "glissiere1": {"x": 20, "y": 20, "w": 200, "in": "fenetre1"}}
    assert dans(page, "aller1") == "fenetre1" and pose(page, "aller1").locator(".fd-goto").inner_text() == "Fermer"
    assert legendes(page)["fenetre1"] == ["Réglages (copie), 320 × 180", "Dans la fenêtre du programme"]
    # Supprimer.
    page.keyboard.press("Delete")
    expect(pose(page, "fenetre1")).to_have_count(0)
    expect(page.locator(".toast").last).to_have_text("Les 2 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    assert sorted(canevas(page)["places"]) == sorted(e["id"] for e in VUE["items"]) and bande(page)["ici"] == ""
    page.keyboard.press("Control+z")
    expect(pose(page, "fenetre1").locator(".vue-item")).to_have_count(2)
    page.keyboard.press("Control+z")
    expect(pose(page, "fenetre1")).to_have_count(0)
    # Celle dont une autre dépend : l'autre reste, et dépend de ce dont elle dépendait.
    choisit(page, "journal")
    regle(page, "vi-parent", "reglages")
    expect(page.locator('.vd-caption[data-popup="journal"] > div').last).to_have_text("Dans « Réglages », ouverte au départ")
    passe_a(page, "reglages")
    page.locator(".vd-sheet").focus()
    page.keyboard.press("Delete")
    expect(pose(page, "reglages")).to_have_count(0)
    assert legendes(page) == {"journal": ["Journal, 200 × 120", "Dans la fenêtre du programme, ouverte au départ"]}
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    enregistre(page)
    assert sur_le_disque(d)["items"][3] == {"id": "reglages", "kind": "popup", "x": 10, "y": 361, "w": 320, "h": 180, "text": "Réglages", "parent": "!main", "at": [40, 60]}
    assert sur_le_disque(d)["items"][6:] == VUE["items"][6:]


def champs(page):
    """Les champs de la fiche et ce qu'ils montrent, lus en une fois : {clé: valeur}."""
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#inspector [data-key]')].map((e) => [e.dataset.key, e.type === 'checkbox' ? e.checked : 'value' in e && e.tagName !== 'BUTTON' ? e.value : e.textContent]))""")


def cles(page):
    """Les champs de la fiche, dans l'ordre."""
    return page.locator("#inspector [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)")


# Ce que la fiche règle de la façon dont une fenêtre se comporte.
COMPORTEMENT = ("vi-parent", "vi-shown", "vi-at", "vi-modal", "vi-closable", "vi-movable", "vi-resizable", "vi-top")


def test_la_fiche_d_une_fenetre(atelier):  # noqa: F811
    """La fiche d'une fenêtre : ce qu'elle contient et ce qui l'ouvre ; son titre ; dont elle dépend — aucune, celle du
    programme, ou une autre, jamais une de celles qui dépendent d'elle — ; si elle est ouverte au départ, où elle s'ouvre —
    au centre, ou à une place qu'on dit, d'abord ce centre —, si elle est modale ; et ce que l'utilisateur peut en faire : la
    fermer, la déplacer, changer sa taille, et si elle reste devant. Une fenêtre à part est une vraie fenêtre du navigateur :
    le système en décide, et sa fiche ne le demande pas ; dans une vue de bureau, elle le demande. Renommée, ce qui l'ouvre et
    ce qui en dépend la suivent. La vue enregistrée ne garde que ce qui diffère de l'office."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    passe_a(page, "reglages")
    expect(fiche(page, "vi-id")).to_have_value("reglages")
    assert fiche_lue(page, "vi-held", "vi-openers", "vi-text", *COMPORTEMENT, "vi-w", "vi-h") == [
        "Contient 2 éléments", "Ouverte par ouvre", "Réglages", "!main", "", "x", "", "", "", "", "", "280", "160"]
    assert fiche_lue(page, "vi-at-0", "vi-at-1") == ["40", "60"]
    assert choix_de(page, "vi-parent") == ["Aucune", "La fenêtre du programme", "« Journal »"]
    # Une par une.
    for cle, valeur in (("vi-shown", "x"), ("vi-modal", "x"), ("vi-closable", "x"), ("vi-movable", "x"), ("vi-resizable", "x"), ("vi-top", "x")):
        fiche_refaite(page, lambda: regle(page, cle, valeur))                                        # noqa: B023
    fiche_refaite(page, lambda: regle(page, "vi-at", ""))
    assert fiche_lue(page, *COMPORTEMENT) == ["!main", "x", "", "x", "x", "x", "x", "x"] and fiche(page, "vi-at-0").count() == 0
    assert legendes(page)["reglages"] == ["Réglages, 280 × 160", "Dans la fenêtre du programme, modale, ouverte au départ"]
    assert pose(page, "reglages").locator(".fd-popup-close").count() == 0                            # sans croix : le canevas la dessine sans croix
    enregistre(page)
    assert sur_le_disque(d)["items"][3] == {"id": "reglages", "kind": "popup", "x": 0, "y": 360, "w": 280, "h": 160, "text": "Réglages", "parent": "!main", "shown": True, "modal": True,
                                            "closable": False, "movable": False, "resizable": False, "top": True}
    # « À une place » : d'abord le centre de celle dont elle dépend ; un nombre s'y tape, autre chose est refusé.
    fiche_refaite(page, lambda: regle(page, "vi-at", "x"))
    assert fiche_lue(page, "vi-at-0", "vi-at-1") == [str(round((560 - 282) / 2)), str(round((300 - 190) / 2))]
    fiche_refaite(page, lambda: regle(page, "vi-at-0", "25"))
    fiche_refaite(page, lambda: regle(page, "vi-at-1", "ici"))
    assert fiche_lue(page, "vi-at-0", "vi-at-1") == ["25", "55"] and lus(page, "reglages")["reglages"]["at"] == [25, 55]
    # Le reste revient à l'office : le modèle n'en garde rien.
    for cle in ("vi-shown", "vi-modal", "vi-closable", "vi-movable", "vi-resizable", "vi-top", "vi-at"):
        fiche_refaite(page, lambda: regle(page, cle, ""))                                            # noqa: B023
    enregistre(page)
    assert sur_le_disque(d)["items"][3] == {k: v for k, v in VUE["items"][3].items() if k != "at"}
    # Une fenêtre à part, dans un navigateur : le système décide de sa croix, de sa place, de sa taille.
    passe_a(page, "journal")
    expect(fiche(page, "vi-id")).to_have_value("journal")
    assert fiche_lue(page, "vi-openers", *COMPORTEMENT) == ["Aucun bouton ne l'ouvre", "", "x", "", "", None, None, None, None]
    # Elle dépend de « Réglages » : « Réglages » ne peut plus dépendre d'elle.
    fiche_refaite(page, lambda: regle(page, "vi-parent", "reglages"))
    assert legendes(page)["journal"] == ["Journal, 200 × 120", "Dans « Réglages », ouverte au départ"] and None not in fiche_lue(page, *COMPORTEMENT)
    passe_a(page, "reglages")
    expect(fiche(page, "vi-id")).to_have_value("reglages")
    assert choix_de(page, "vi-parent") == ["Aucune", "La fenêtre du programme"]
    # Renommée : le bouton qui l'ouvre, et « Journal », la suivent.
    fiche_refaite(page, lambda: regle(page, "vi-id", "options"))
    assert bande(page)["fenetres"] == [PROGRAMME, ["Réglages", "options"], JOURNAL] and bande(page)["ici"] == "options"
    enregistre(page)
    lu = {e["id"]: e for e in sur_le_disque(d)["items"]}
    assert lu["ouvre"]["to"] == "#options" and lu["journal"]["parent"] == "options" and lu["pas"]["in"] == lu["fin"]["in"] == "options"
    assert verifie_le_projet(srv) == []
    # Son titre : le canevas, son onglet, sa légende et le bouton qui l'ouvre le disent.
    fiche_refaite(page, lambda: regle(page, "vi-text", "Options"))
    assert bande(page)["fenetres"][1] == ["Options", "options"] and legendes(page)["options"][0] == "Options, 280 × 160"
    assert pose(page, "options").locator(".fd-popup-text").inner_text() == "Options" and pose(page, "ouvre").locator(".fd-goto").inner_text() == "Options"
    # De bureau : une fenêtre à part se règle comme les autres.
    d = dessine_dans(srv, page, {**VUE, "window": {**VUE["window"], "kind": "desktop"}}, nom="Bureau")
    passe_a(page, "journal")
    expect(fiche(page, "vi-id")).to_have_value("journal")
    assert fiche_lue(page, *COMPORTEMENT) == ["", "x", "", "", "", "", "", ""]


MENUS = {"id": "menus1", "kind": "menu", "x": 0, "y": 0, "w": 560, "h": 30, "dock": "top", "menus": [
    {"id": "fichier", "title": "Fichier", "items": [{"id": "reg", "title": "Réglages…", "to": "#reglages"}, {"id": "quitter", "title": "Quitter", "to": "!close"}]}]}


def test_ce_qui_ouvre_et_ce_qui_ferme(atelier):  # noqa: F811
    """« Bouton de fenêtre », dans la palette. Dans la fenêtre du programme, il ouvre une fenêtre — la première que rien
    n'ouvre encore —, et porte son titre tant qu'on n'écrit pas le sien ; dans une autre, il ferme la sienne. Sa fiche dit ce
    qu'il fait, et le change ; un bouton d'écran sait le faire aussi, et un article de menu, par « Mène à ». Une fenêtre
    supprimée laisse ce qui l'ouvrait ne plus rien ouvrir : la fiche le dit, la vérification du projet aussi."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, {**VUE, "items": [MENUS, *VUE["items"][:2], *VUE["items"][3:]]})
    page.locator('.vd [data-key="vd-popup-add"]').click()                                              # « Fenêtre 1 » : rien ne l'ouvre
    expect(fiche(page, "vi-id")).to_have_value("fenetre1")
    assert fiche_lue(page, "vi-openers") == ["Aucun bouton ne l'ouvre"]
    passe_a(page, "")
    page.locator('.vd-pal[data-kind="goto-popup"]').click()
    expect(fiche(page, "vi-id")).to_have_value("aller1")
    assert [canevas(page)[k] for k in ("titre", "sorte")] == ["Bouton de fenêtre", "Ouvre une fenêtre"] and fiche_lue(page, "vi-to", "vi-text") == ["#fenetre1", ""]
    assert choix_de(page, "vi-to") == ["Ouvrir « Réglages »", "Ouvrir « Journal »", "Ouvrir « Fenêtre 1 »", "Fermer sa fenêtre"]
    bouton = pose(page, "aller1").locator(".fd-goto")
    assert bouton.inner_text() == "Fenêtre 1" and bouton.is_enabled()
    regle(page, "vi-to", "#journal")
    expect(bouton).to_have_text("Journal")
    regle(page, "vi-to", "!close")
    expect(bouton).to_have_text("Fermer")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Ferme sa fenêtre")
    regle(page, "vi-to", "#fenetre1")
    expect(bouton).to_have_text("Fenêtre 1")
    # Dans une autre fenêtre, il ferme la sienne.
    passe_a(page, "journal")
    page.locator('.vd-pal[data-kind="goto-popup"]').click()
    expect(fiche(page, "vi-id")).to_have_value("aller2")
    assert canevas(page)["sorte"] == "Ferme sa fenêtre" and fiche_lue(page, "vi-to") == ["!close"] and dans(page, "aller2") == "journal"
    assert pose(page, "aller2").locator(".fd-goto").inner_text() == "Fermer"
    # Un article de menu.
    passe_a(page, "fenetre1")
    assert fiche_lue(page, "vi-openers") == ["Ouverte par aller1"]
    choisit(page, "menus1")
    regle(page, "vi-menu-at", "0.0")
    expect(fiche(page, "vi-menu-id")).to_have_value("reg")
    assert fiche_lue(page, "vi-menu-to") == ["#reglages"]
    assert choix_de(page, "vi-menu-to") == ["(nulle part)", "Ouvrir « Réglages »", "Ouvrir « Journal »", "Ouvrir « Fenêtre 1 »", "Fermer sa fenêtre"]
    regle(page, "vi-menu-at", "0.1")
    expect(fiche(page, "vi-menu-id")).to_have_value("quitter")
    assert fiche_lue(page, "vi-menu-to") == ["!close"]
    enregistre(page)
    assert verifie_le_projet(srv) == []
    # Une fenêtre s'en va : ce qui l'ouvrait n'ouvre plus rien.
    passe_a(page, "reglages")
    page.locator(".vd-sheet").focus()
    page.keyboard.press("Delete")
    expect(pose(page, "reglages")).to_have_count(0)
    passe_a(page, "fenetre1")
    fiche(page, "vi-del").click()
    expect(pose(page, "fenetre1")).to_have_count(0)
    choisit(page, "aller1")
    assert choix_de(page, "vi-to") == ["Ouvrir « fenetre1 » (absente)", "Ouvrir « Journal »", "Fermer sa fenêtre"] and bouton.is_disabled()
    choisit(page, "menus1")
    regle(page, "vi-menu-at", "0.0")
    expect(fiche(page, "vi-menu-id")).to_have_value("reg")
    assert choix_de(page, "vi-menu-to")[-1] == "Ouvrir « reglages » (absente)"
    enregistre(page)
    vue_ = "La vue web « principale »"
    assert verifie_le_projet(srv) == [
        ["warning", f"{vue_} : le bouton d'écran « aller1 » ouvre « fenetre1 », une fenêtre que la vue n'a pas : il ne fait rien."],
        ["warning", f"{vue_} : l'article « reg » de la barre de menus « menus1 » ouvre « reglages », une fenêtre que la vue n'a pas : il est grisé, et ne se choisit pas."]]


def test_defiler_vers_le_bas(atelier):  # noqa: F811
    """La planche défile vers le bas, à la molette : sous la fenêtre du programme, il y a toujours où poser, et ce qu'on y a
    laissé s'y retrouve — c'est ce que montrait la capture du 30 décembre : un panneau posé sous la fenêtre, que rien ne
    permettait d'aller voir. La barre et les onglets, eux, ne bougent pas. Ce qu'on tire au bord de la planche la fait
    défiler, et la suit. Elle reste où elle en est quand on règle quelque chose, qu'on passe à « Style » ou à un autre onglet
    de l'éditeur et qu'on revient."""
    srv, page, _ = atelier
    loin = {"id": "panneau1", "kind": "panel", "x": 20, "y": 700, "w": 240, "h": 160, "text": "Panneau"}
    dessine_dans(srv, page, {"format": 7, "window": {"title": "Banc", "w": 960, "h": 540}, "items": [*VUE["items"][:2], loin]})
    marge = box_of(page.locator(".vd-scroll"))
    assert box_of(pose(page, "panneau1"))["y"] > marge["y"] + marge["height"]                          # plus bas que ce qu'on voit
    page.mouse.move(marge["x"] + 200, marge["y"] + 200)
    barre, onglets = box_of(page.locator(".vd-bar")), box_of(page.locator(".vd > .vd-strip"))
    page.mouse.wheel(0, 3000)
    page.wait_for_function("() => { const s = document.querySelector('.vd-scroll'); return s.scrollTop > 0 && Math.abs(s.scrollTop + s.clientHeight - s.scrollHeight) < 2; }")
    panneau = box_of(pose(page, "panneau1"))
    assert marge["y"] <= panneau["y"] and panneau["y"] + panneau["height"] + 300 <= marge["y"] + marge["height"]  # et de quoi poser encore dessous
    assert (box_of(page.locator(".vd-bar")), box_of(page.locator(".vd > .vd-strip"))) == (barre, onglets)
    # Il se règle, et rien ne défile.
    ici = defilement(page)[0]
    choisit(page, "panneau1")
    fiche_refaite(page, lambda: regle(page, "vi-text", "Loin"))
    assert defilement(page)[0] == ici
    # Un autre sous-onglet, un autre onglet de l'éditeur, et retour : la planche est où on l'a laissée.
    sous_onglet(page, "Style")
    expect(page.locator(".vd-stage")).to_be_hidden()
    assert page.locator(".vd > .vd-strip").is_hidden()                                               # les fenêtres, comme les écrans, ne sont que là où on les dessine
    sous_onglet(page, "Dessin")
    expect(page.locator(".vd-stage")).to_be_visible()
    assert defilement(page)[0] == ici
    page.locator(".tab", has_text="Main").first.click()
    expect(page.locator(".vd")).to_be_hidden()
    page.locator(".tab", has_text="Vue web").click()
    expect(page.locator(".vd-stage")).to_be_visible()
    assert defilement(page)[0] == ici
    # Tiré jusqu'au bord du haut : la planche défile vers le haut tant qu'on l'y tient, et il la suit.
    x, y = coin(page, "panneau1", 60, 14)
    tire(page, (x, y), (x, marge["y"] + 6), garde=True)
    page.wait_for_function("() => document.querySelector('.vd-scroll').scrollTop < 200")
    vu = box_of(pose(page, "panneau1"))
    assert marge["y"] - 20 <= vu["y"] <= marge["y"] + 60, vu                                           # il est resté sous le pointeur
    page.mouse.move(x, marge["y"] + 200, steps=3)                                                    # loin du bord : elle s'arrête
    page.wait_for_function("() => new Promise((fait) => { const s = document.querySelector('.vd-scroll'), avant = s.scrollTop; setTimeout(() => fait(s.scrollTop === avant), 200); })")
    page.mouse.up()
    assert lus(page, "panneau1")["panneau1"]["y"] < 700 - 200
    # Et vers le bas.
    page.keyboard.press("Control+z")
    defile_a(page, 0)
    x, y = coin(page, "gain", 6, 6)
    tire(page, (x, y), (x + 300, marge["y"] + marge["height"] - 6), garde=True)
    page.wait_for_function("() => document.querySelector('.vd-scroll').scrollTop > 200")
    page.mouse.up()
    assert lus(page, "gain")["gain"]["y"] > 540 + 100, lus(page, "gain")                             # plus bas que la fenêtre du programme


def test_la_fenetre_du_programme_change_de_taille(atelier):  # noqa: F811
    """Agrandie, par sa poignée ou dans la fiche, la fenêtre du programme pousse celles qui sont dessous et à sa droite : sur
    la planche, elles gardent leur distance. Rétrécie, elle les ramène. À l'échelle — 50 %, 200 % —, la planche et les
    légendes suivent, et un geste vaut ce qu'il vaut à l'écran."""
    srv, page, _ = atelier
    dessine_dans(srv, page, {**VUE, "items": [*VUE["items"], {"id": "cote", "kind": "popup", "x": 620, "y": 20, "w": 120, "h": 80, "text": "À côté"}]})
    regle(page, "vw-h", "360")
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 560 × 360")
    assert [[lus(page, n)[n][k] for k in ("x", "y")] for n in ("reglages", "journal", "cote")] == [[0, 420], [330, 420], [620, 20]]
    g = box_of(page.locator(".vd-grip"))
    tire(page, (g["x"] + 4, g["y"] + 4), (g["x"] + 104, g["y"] - 56))
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 660 × 300")
    assert [[lus(page, n)[n][k] for k in ("x", "y")] for n in ("reglages", "journal", "cote")] == [[0, 360], [330, 360], [720, 20]]
    page.keyboard.press("Control+z")
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 560 × 360")
    page.keyboard.press("Control+z")
    expect(page.locator(".vd-tag")).to_have_text("Fenêtre du programme, 560 × 300")
    assert lus(page, "reglages")["reglages"]["y"] == 360
    for zoom in ("0.5", "2"):
        page.locator('.vd-bar [data-key="vd-zoom"]').select_option(zoom)
        passe_a(page, "reglages")
        legende, boite = box_of(page.locator('.vd-caption[data-popup="reglages"]')), box_of(pose(page, "reglages"))
        assert boite["width"] == 282 * float(zoom) and abs(legende["x"] - boite["x"]) <= 1 and 0 <= legende["y"] - boite["y"] - boite["height"] <= 8, (zoom, legende, boite)
        x, y = coin(page, "reglages", 40 * float(zoom), 10 * float(zoom))
        tire(page, (x, y), (x + 60 * float(zoom), y + 20 * float(zoom)))
        expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
        assert [lus(page, "reglages")["reglages"][k] for k in ("x", "y")] == [60, 380], zoom
        page.keyboard.press("Control+z")
        expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)


def test_l_apercu_ouvre_et_ferme_les_fenetres(atelier):  # noqa: F811
    """« Aperçu » joue la vue sans compiler. Ce qui est ouvert au départ l'est ; un bouton ouvre « Réglages » dans la page, là
    où dit le modèle, un autre la ferme. « Fenêtres : ouvertes ou fermées », dans le panneau du programme simulé, le dit de
    chacune, et l'ouvre ou la ferme comme le ferait le diagramme. Une fenêtre à part se montre là, dans la page : l'aperçu
    n'ouvre pas de vraie fenêtre."""
    srv, page, _ = atelier
    dessine_dans(srv, page, VUE)
    vue_ = apercu(page)
    expect(vue_.locator("#journal")).to_be_visible()
    expect(vue_.locator("#reglages")).to_be_hidden()
    rangee = lambda nom: page.locator(f'.vp-row[data-window="{nom}"]')  # noqa: E731
    assert page.locator(".vp-row[data-window]").all_inner_texts() == ["Réglages\nfaux", "Journal\nvrai"], page.locator(".vp-row[data-window]").all_inner_texts()
    vue_.locator("#ouvre button").click()
    expect(vue_.locator("#reglages")).to_be_visible()
    expect(rangee("reglages")).to_contain_text("vrai")
    zone_, boite = (vue_.locator(sel).evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.x, r.y]; }") for sel in ("#filaire-zone", "#reglages"))
    assert [round(b - a) for a, b in zip(zone_, boite)] == [40, 60]                                  # là où dit le modèle
    vue_.locator("#fin button").click()
    expect(vue_.locator("#reglages")).to_be_hidden()
    expect(rangee("reglages")).to_contain_text("faux")
    assert journal(page)[1:] == [["info", "Fenêtre « Réglages » : ouverte"], ["info", "Fenêtre « Réglages » : fermée"]]
    # Du panneau, comme le ferait le diagramme.
    for nom, montree in (("reglages", True), ("journal", False), ("journal", True), ("reglages", False)):
        rangee(nom).locator("input, button").first.click()
        expect(vue_.locator("#" + nom)).to_be_visible(visible=montree)


def test_les_erreurs_et_l_ordre_de_tabulation(atelier):  # noqa: F811
    """Une ligne de l'onglet « Erreurs » qui nomme une fenêtre y mène : elle est choisie, et sous les yeux. L'ordre de
    tabulation se règle fenêtre par fenêtre : la touche Tab ne sort pas de celle où l'on est."""
    srv, page, _ = atelier
    muette = {"id": "loin", "kind": "popup", "x": 0, "y": 900, "text": "Loin"}
    d = dessine_dans(srv, page, {**VUE, "items": [*VUE["items"], muette]})
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    ligne_ = page.locator(".diag.warning", has_text="rien n'ouvre la fenêtre « loin »")
    expect(ligne_).to_have_count(1)
    ligne_.click()
    expect(fiche(page, "vi-id")).to_have_value("loin")
    planche, boite = box_of(page.locator(".vd-scroll")), box_of(pose(page, "loin"))
    assert planche["y"] <= boite["y"] and boite["y"] + boite["height"] <= planche["y"] + planche["height"] and bande(page)["ici"] == "loin"
    # L'ordre de tabulation.
    passe_a(page, "reglages")
    bouton = page.locator('.vd-bar [data-key="vd-tab-order"]')
    bouton.click()
    expect(bouton).to_have_attribute("aria-pressed", "true")
    assert rangs(page) == {"gain": "·", "ouvre": "·", "pas": "·", "fin": "·"}
    for nom in ("fin", "pas"):
        pose(page, nom).click(position={"x": 4, "y": 4})
    assert rangs(page) == {"gain": "·", "ouvre": "·", "pas": "2", "fin": "1"}
    page.keyboard.press("Escape")
    expect(bouton).to_have_attribute("aria-pressed", "false")
    par_le_menu_de(page, "m-view-tab", "m-view-tab-place")
    enregistre(page)
    assert rangs_du_modele(d) == {"gain": 1, "ouvre": 2, "pas": 3, "fin": 4}                          # une fenêtre après l'autre


def test_reprendre_a_la_main_une_vue_a_fenetres(atelier):  # noqa: F811
    """« Reprendre la page à la main » écrit chaque fenêtre dans la page, une boîte qui dit ce qu'elle est et dont elle dépend,
    avec les boîtes de ce qu'elle contient ; le script de Filaire les ouvre et les ferme comme avant, toutes dans la page.
    La page est à l'utilisateur : la fiche de la vue n'en règle plus rien, et l'en-tête de la page dit comment elles se
    pilotent. « Aperçu » joue la page reprise."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    fiche(page, "vw-take").click()
    titre, annonce, _boutons = dialogue(page)
    assert titre == "Reprendre la page à la main ?" and len(annonce) == 2                            # rien n'est hors de sa fenêtre
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".toast")).to_have_text(ECRITE)
    ecrite = fichier(d, "index.html")
    for attendu in ('<div id="reglages" hidden data-filaire=\'{"kind":"popup","text":"Réglages","parent":"!main","x":40,"y":60,"w":280,"h":160}\'>\n    <div id="pas" class="face-item vue-item"',
                    '<div id="journal" hidden data-filaire=\'{"kind":"popup","text":"Journal","shown":true,"w":200,"h":120}\'>\n    <div id="produit" class="face-item vue-item"',
                    'data-vers="#reglages">Réglages</button>', 'data-vers="!close">Fermer</button>', "filaire.ouvrir(nom)"):
        assert ecrite.count(attendu) == 1, attendu
    sous_onglet(page, "Vue")
    expect(fiche(page, "vw-mode")).to_be_visible()
    assert not [cle for cle in cles(page) if "popup" in cle] and page.locator(".vd > .vd-strip").is_hidden()
    vue_ = apercu(page)
    expect(vue_.locator("#journal")).to_be_visible()
    expect(vue_.locator("#reglages")).to_be_hidden()
    vue_.locator("#ouvre button").click()
    expect(vue_.locator("#reglages")).to_be_visible()
    vue_.locator("#fin button").click()
    expect(vue_.locator("#reglages")).to_be_hidden()


# --- la face-avant d'un VI -------------------------------------------------------------------------------------------------------

# Les mêmes fenêtres sur la face-avant du VI principal, l'IHM de son programme : ce qu'elle montre est dans la zone.
ZONE = {"x": 20, "y": 20, "w": 560, "h": 300}
FACE = [{"var": "gain", "x": 40, "y": 60, "w": 120}, {"var": "tours", "x": 280, "y": 60, "w": 100},
        {"id": "d1", "kind": "popup", "name": "Reglages", "x": 20, "y": 380, "w": 280, "h": 160, "text": "Réglages", "parent": "!main", "at": [40, 60]},
        {"var": "pas", "style": "slider", "in": "d1", "x": 20, "y": 20, "w": 200, "min": 0, "max": 10},
        {"id": "d2", "kind": "popup", "name": "Journal", "x": 350, "y": 380, "w": 200, "h": 120, "text": "Journal", "shown": True},
        {"var": "produit", "in": "d2", "x": 20, "y": 20, "w": 100}]


def ouvre_la_face(srv, page, elements=FACE, ihm=True, nom="Fen"):
    """Ouvre la face-avant du VI principal d'un projet neuf, en « Modifier » ; ihm : elle est l'IHM de son programme."""
    ecrit(srv, page, nom, {"Main": boucle(elements)})
    d = os.path.join(srv.workspace, nom)
    if ihm:
        avec_ihm(d, {"on": True, "title": "Banc", "zone": ZONE})
        page.reload()
        page.wait_for_selector(".tab.active")
        open_vi(page, "Main", project=nom)
    face(page)
    modifier(page)
    return d


def panneau(page, *noms):
    """Ce que le VI ouvert garde de ces éléments, nommés par leur variable ou par leur ID, de ce qui dit leur place."""
    tous = {e.get("name") or e.get("var") or e["id"]: e for e in page.evaluate("async () => (await import('/js/store.js')).activeDoc().panel")}
    return {n: {k: v for k, v in tous[n].items() if k in ("x", "y", "w", "h", "in", "parent", "at")} if n in tous else None for n in noms}


def choix_face(page, cle):
    """Les lignes d'une liste de la fiche."""
    return champ(page, cle).locator("option").all_inner_texts()


def coin_face(page, cle, dx=4, dy=4):
    """Un point d'un élément de la feuille, compté de son coin, dans la fenêtre de l'éditeur."""
    b = box_of(boite(page, cle))
    return b["x"] + dx, b["y"] + dy


def test_les_fenetres_d_une_face_avant(app):  # noqa: F811
    """La face-avant du VI principal, l'IHM de son programme : sa feuille est la même planche. Au-dessus d'elle, un onglet par
    fenêtre, celle du programme d'abord ; sous chacune, son titre, la taille de son contenu, et où elle s'affiche. Un onglet
    choisit sa fenêtre et l'amène sous les yeux ; la feuille défile plus bas que la dernière. La fiche d'une fenêtre règle ce
    que règle celle d'une vue web ; rien n'y dit un bouton qui l'ouvre : sur une face-avant, c'est le diagramme."""
    srv, page = app
    ouvre_la_face(srv, page)
    assert bande(page, "#face") == {"fenetres": [PROGRAMME, ["Réglages", "d1"], ["Journal", "d2"]], "ici": "", "plus": "+"}
    assert legendes(page) == {"d1": ["Réglages, 280 × 160", "Dans la fenêtre du programme"], "d2": ["Journal, 200 × 120", "À part, ouverte au départ"]}
    vu = poses(page)
    assert vu["d:d1"] == ["", "", 20, 380, True] and vu["v:pas"] == ["d:d1", "", 20, 20, True] and vu["v:produit"] == ["d:d2", "", 20, 20, True]
    assert defilement(page, ".face-scroll")[0] == 0 and defilement(page, ".face-scroll")[1] > 200
    passe_a(page, "d2", "#face")
    expect(champ(page, "id")).to_have_value("Journal")
    feuille, boite_ = box_of(page.locator(".face-scroll")), box_of(boite(page, "d:d2"))
    assert feuille["y"] <= boite_["y"] and boite_["y"] + boite_["height"] <= feuille["y"] + feuille["height"]
    lu = champs(page)
    assert {k: lu.get("fa-" + k) for k in ("held", "openers", "text", "parent", "shown", "at", "modal", "closable", "w", "h")} == {
        "held": "Contient 1 élément", "openers": "S'ouvre par le diagramme", "text": "Journal", "parent": "", "shown": "x", "at": "", "modal": "", "closable": None, "w": "200", "h": "120"}
    # Elle dépend de « Réglages » : elle y sera dessinée, et se règle davantage.
    regle_face(page, "parent", "d1")
    assert legendes(page)["d2"] == ["Journal, 200 × 120", "Dans « Réglages », ouverte au départ"] and {"fa-closable", "fa-movable", "fa-resizable", "fa-top"} <= set(champs(page))
    regle_face(page, "modal", "x")
    regle_face(page, "closable", "x")
    assert boite(page, "d:d2").locator(".fd-popup-close").count() == 0
    # Son ID : ce par quoi le diagramme la nomme.
    regle_face(page, "id", "Trace")
    save(page)
    vi = saved_vi(srv, "Fen", "Main")
    assert vi["format"] == 56 and next(e for e in vi["panel"]["items"] if e.get("id") == "d2") == {"id": "d2", "kind": "popup", "name": "Trace", "x": 350, "y": 380, "w": 200, "h": 120, "text": "Journal", "parent": "d1", "shown": True,
                                                              "modal": True, "closable": False}, vi["panel"]["items"]
    # La fiche du VI compte ses fenêtres.
    passe_a(page, "", "#face")
    expect(page.locator("#inspector .insp-title")).to_have_text("Main")
    assert champs(page)["fa-popup-count"] == "2 fenêtres en plus de celle-ci"


def test_poser_et_remplir_sur_la_face_avant(app):  # noqa: F811
    """« + », au-dessus de la feuille, ajoute une fenêtre à une place libre, et la choisit ; la palette aussi, d'un clic ou en
    la glissant : lâchée sur la zone du programme, elle en dépend, et s'y ouvrira là. Une forme de la palette, d'un clic,
    arrive dans la fenêtre où l'on est. Un élément tiré sur une fenêtre y entre, tiré ailleurs en sort ; une fenêtre se
    déplace, se redimensionne et se supprime avec ce qu'elle contient. Le clic droit et « Édition » proposent les mêmes
    gestes que sur une vue web, sauf « Dupliquer » : un élément d'une face-avant tient à sa variable."""
    srv, page = app
    ouvre_la_face(srv, page)
    page.locator('#face [data-key="vd-popup-add"]').click()
    expect(champ(page, "text")).to_have_value("Fenêtre 1")
    assert bande(page, "#face") == {"fenetres": [PROGRAMME, ["Réglages", "d1"], ["Journal", "d2"], ["Fenêtre 1", "d3"]], "ici": "d3", "plus": "+"}
    assert panneau(page, "Fenetre1")["Fenetre1"] == {"x": 20, "y": 620} and legendes(page)["d3"] == ["Fenêtre 1, 320 × 240", "À part"]
    # Une forme de la palette : dans la fenêtre où l'on est, avec sa variable.
    page.locator('.vd-pal[data-kind="led"]').first.click()
    expect(boite(page, "v:v1")).to_be_visible()
    assert poses(page)["v:v1"][0] == "d:d3" and choisis_face(page) == ["v:v1"]
    # Glissée sur la zone du programme : elle en dépend.
    passe_a(page, "", "#face")
    z = box_of(page.locator("#face-zone"))
    pose_de_la_palette(page, "popup", (z["x"] + 350, z["y"] + 100))
    expect(champ(page, "text")).to_have_value("Fenêtre 2")
    expect(page.locator(".toast").last).to_have_text("« Fenêtre 2 » dépend de la fenêtre du programme : elle s'y ouvrira là où vous l'avez lâchée. Ici, elle se dessine à part.")
    assert panneau(page, "Fenetre2")["Fenetre2"] == {"parent": "!main", "at": [190, 30], "x": 20, "y": 940} and legendes(page)["d4"][1] == "Dans la fenêtre du programme"
    # Un élément change de fenêtre.
    defile_a(page, 60, ".face-scroll")
    x, y = coin_face(page, "d:d1")
    tire(page, coin_face(page, "v:gain"), (x + 30, y + 90))
    expect(page.locator('#face .vd-popup[data-popup="d1"]')).to_have_attribute("aria-selected", "true")
    assert poses(page)["v:gain"] == ["d:d1", "", 30, 60, True]
    x, y = coin_face(page, "d:d2")
    tire(page, coin_face(page, "v:pas"), (x + 260, y + 40))                                         # la feuille, hors de tout
    expect(page.locator('#face .vd-popup[data-popup=""]')).to_have_attribute("aria-selected", "true")
    assert poses(page)["v:pas"] == ["", "", 610, 420, True]
    page.keyboard.press("Control+z")
    assert poses(page)["v:pas"] == ["d:d1", "", 20, 20, True]
    # Une fenêtre, par son titre : elle n'entre dans aucune autre. Par sa poignée : la taille de son contenu.
    x, y = coin_face(page, "d:d2", 60, 14)
    tire(page, (x, y), (x - 100, y - 200))
    assert panneau(page, "Journal", "produit") == {"Journal": {"x": 250, "y": 180, "w": 200, "h": 120}, "produit": {"x": 20, "y": 20, "w": 100, "in": "d2"}}
    page.keyboard.press("Control+z")
    passe_a(page, "d1", "#face")
    b = box_of(boite(page, "d:d1").locator(":scope > .face-grip.corner"))
    tire(page, (b["x"] + 4, b["y"] + 4), (b["x"] + 44, b["y"] + 24))
    expect(page.locator('.vd-caption[data-popup="d1"] > div').first).to_have_text("Réglages, 320 × 180")
    assert panneau(page, "Reglages")["Reglages"] == {"x": 20, "y": 380, "w": 320, "h": 180, "parent": "!main", "at": [40, 60]}
    # Les menus : dans une fenêtre, sur son titre, sur un onglet ; et « Édition », « Fenêtres ».
    x, y = coin_face(page, "d:d1", 200, 150)
    page.mouse.click(x, y, button="right")
    assert [t for t in entrees_du_menu(page) if "fenêtre" in t] == ["Ajouter une fenêtre", "Ajouter une fenêtre dedans", "Supprimer la fenêtre"]
    page.keyboard.press("Escape")
    x, y = coin_face(page, "d:d1", 200, 12)
    page.mouse.click(x, y, button="right")
    assert entrees_du_menu(page) == ["Régler cet élément…", "Aligner", "Dépend de", "Supprimer"]
    page.locator(".menu > .menu-item.has-sub", has_text="Dépend de").click()
    assert page.locator(".menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.textContent.trim(), e.getAttribute('aria-checked')])") == [
        ["Aucune", "false"], ["La fenêtre du programme", "true"], ["« Journal »", "false"], ["« Fenêtre 1 »", "false"], ["« Fenêtre 2 »", "false"]]
    page.locator(".menu.sub .menu-item", has_text="Fenêtre 1").click()
    expect(page.locator('.vd-caption[data-popup="d1"] > div').last).to_have_text("Dans « Fenêtre 1 »")
    page.locator('#face .vd-popup[data-popup="d2"]').click(button="right")
    assert entrees_du_menu(page) == ["Ajouter une fenêtre", "Supprimer la fenêtre"]
    page.keyboard.press("Escape")
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-face-popups"]').focus()
    page.keyboard.press("ArrowRight")
    assert page.locator(".menu.bar .menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.dataset.key ?? '', e.textContent.trim(), e.getAttribute('aria-checked')])") == [
        ["", "La fenêtre du programme", "false"], ["", "Réglages", "true"], ["", "Journal", "false"], ["", "Fenêtre 1", "false"], ["", "Fenêtre 2", "false"],
        ["m-face-popup-add", "Ajouter une fenêtre", None], ["m-face-popup-del", "Supprimer la fenêtre", None]]
    page.locator('.menu.bar .menu.sub [data-key="m-face-popup-del"]').click()
    # Elle part avec ce qu'elle contient.
    expect(boite(page, "d:d1")).to_have_count(0)
    expect(page.locator(".toast").last).to_have_text("Les 2 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    assert not {"d:d1", "v:gain", "v:pas"} & set(poses(page))
    page.keyboard.press("Control+z")
    expect(boite(page, "d:d1").locator(".face-item")).to_have_count(2)


def test_la_feuille_d_une_face_avant_defile(app):  # noqa: F811
    """La feuille défile vers le bas, à la molette, sans emporter la barre ni les onglets : en « Modifier », il lui reste
    toujours où poser plus bas. Ce qu'on tire à son bord la fait défiler. Elle reste où elle en est quand on règle quelque
    chose, et quand on revient d'un autre VI. La zone du programme, agrandie, pousse les fenêtres qui sont dessous."""
    srv, page = app
    ouvre_la_face(srv, page)
    feuille = box_of(page.locator(".face-scroll"))
    barre, onglets = box_of(page.locator("#face .face-bar")), box_of(page.locator("#face > .vd-strip"))
    page.mouse.move(feuille["x"] + 700, feuille["y"] + 200)
    page.mouse.wheel(0, 3000)
    page.wait_for_function("() => { const s = document.querySelector('.face-scroll'); return s.scrollTop > 0 && Math.abs(s.scrollTop + s.clientHeight - s.scrollHeight) < 2; }")
    ici = defilement(page, ".face-scroll")[0]
    assert (box_of(page.locator("#face .face-bar")), box_of(page.locator("#face > .vd-strip"))) == (barre, onglets)
    derniere = box_of(boite(page, "d:d1"))
    assert derniere["y"] + derniere["height"] + 300 <= feuille["y"] + feuille["height"]
    prend(page, "d:d1", 60, 14)
    regle_face(page, "text", "Options")
    assert defilement(page, ".face-scroll")[0] == ici
    open_vi(page, "Main", project="Demo")
    expect(page.locator("#face")).to_be_hidden()
    page.locator(".tab", has_text="Fen").click()
    expect(boite(page, "d:d1")).to_be_visible()
    assert defilement(page, ".face-scroll")[0] == ici
    # Au bord du haut, puis au bord du bas.
    x, y = coin_face(page, "d:d1", 60, 14)
    tire(page, (x, y), (x, feuille["y"] + 6), garde=True)
    page.wait_for_function("() => document.querySelector('.face-scroll').scrollTop < 20")
    page.mouse.up()
    haut = panneau(page, "Reglages")["Reglages"]["y"]
    assert haut < 100, haut
    page.keyboard.press("Control+z")
    defile_a(page, 0, ".face-scroll")
    x, y = coin_face(page, "v:tours")
    tire(page, (x, y), (x + 300, feuille["y"] + feuille["height"] - 6), garde=True)
    page.wait_for_function("() => document.querySelector('.face-scroll').scrollTop > 100")
    page.mouse.up()
    assert panneau(page, "tours")["tours"]["y"] > 560, panneau(page, "tours")
    page.keyboard.press("Control+z")
    # La zone, par sa poignée.
    defile_a(page, 0, ".face-scroll")
    g = box_of(page.locator("#face-zone .face-zone-grip.se"))
    tire(page, (g["x"] + 4, g["y"] + 4), (g["x"] + 4, g["y"] + 64))
    expect(page.locator("#face-zone")).to_have_text("Fenêtre du programme, 560 × 360")
    assert [[e["x"], e["y"]] for e in panneau(page, "Reglages", "Journal").values()] == [[20, 440], [350, 440]]
    page.keyboard.press("Control+z")
    expect(page.locator("#face-zone")).to_have_text("Fenêtre du programme, 560 × 300")
    assert [[e["x"], e["y"]] for e in panneau(page, "Reglages", "Journal").values()] == [[20, 380], [350, 380]]


def test_executer_ce_vi_ouvre_et_ferme_les_fenetres(app):  # noqa: F811
    """« Exécuter ce VI » joue la face-avant sur sa feuille : toutes les fenêtres y restent, à leur place de la planche ; celle
    que le diagramme n'a pas ouverte est pâle, et son onglet pointillé. Le diagramme en ouvre une, elle reprend ses couleurs ;
    une fenêtre qui dépend d'une fenêtre fermée reste pâle. Sa croix la ferme, et le diagramme l'apprend. Le VI arrêté, tout
    reste comme il l'a laissé ; en « Modifier », plus rien n'est pâle."""
    srv, page = app
    programme_du_banc(srv.workspace, "FaceBanc")
    page.reload()
    page.wait_for_selector(".tab.active")
    open_vi(page, "Main", project="FaceBanc")
    face(page)
    fermees = lambda: page.evaluate("() => [...document.querySelectorAll('.face-sheet .decor-popup')].filter((b) => b.classList.contains('fw-shut')).map((b) => b.dataset.key.slice(2))")  # noqa: E731
    pointilles = lambda: page.evaluate("() => [...document.querySelectorAll('.face-strip .vd-popup')].filter((b) => b.classList.contains('shut')).map((b) => b.dataset.popup)")  # noqa: E731
    fermee = lambda nom: expect(boite(page, "d:" + nom)).to_have_class(re.compile(r"\bfw-shut\b"))  # noqa: E731
    ouverte = lambda nom: expect(boite(page, "d:" + nom)).not_to_have_class(re.compile(r"\bfw-shut\b"))  # noqa: E731
    appuie = lambda nom: boite(page, "v:" + nom).locator("button, input").first.click()  # noqa: E731
    toutes = ["Reglages", "Detail", "Question", "Journal", "Outils", "Loupe"]
    au_depart = [n for n in toutes if n != "Journal"]
    assert fermees() == au_depart == pointilles()                                                    # « Journal » est ouverte au départ
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=120000)
    assert fermees() == au_depart
    appuie("montre")
    ouverte("Reglages")
    fermee("Detail")                                                                                 # elle dépend de « Réglages », et n'est pas ouverte
    appuie("detaille")
    ouverte("Detail")
    assert pointilles() == ["Question", "Outils", "Loupe"]
    boite(page, "d:Reglages").locator(".fd-popup-close").click()                                     # sa croix : elle, et ce qui en dépend
    fermee("Reglages")
    fermee("Detail")
    expect(boite(page, "v:texte")).to_contain_text("fenêtre fermée|Reglages")
    appuie("stop")
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=20000)
    assert fermees() == au_depart
    modifier(page)
    assert fermees() == [] == pointilles()


def test_les_fenetres_d_un_vi_qui_n_est_pas_l_ihm(app):  # noqa: F811
    """La face-avant d'un VI qui n'est pas l'IHM de son programme peut avoir des fenêtres, que « Exécuter ce VI » joue. Tant
    qu'elle n'en a pas, rien n'est au-dessus de sa feuille ; le clic droit et la palette en ajoutent une. L'onglet de ce qui
    n'est dans aucune dit « Feuille », et ne parle pas du programme."""
    srv, page = app
    ouvre_la_face(srv, page, FACE[:2], ihm=False)
    expect(page.locator("#face > .vd-strip")).to_be_hidden()
    f = box_of(page.locator(".face-sheet"))
    page.mouse.click(f["x"] + 500, f["y"] + 120, button="right")
    assert [t for t in entrees_du_menu(page) if "fenêtre" in t] == ["Ajouter une fenêtre"]
    page.locator(".menu > .menu-item", has_text="Ajouter une fenêtre").click()
    expect(champ(page, "text")).to_have_value("Fenêtre 1")
    assert bande(page, "#face") == {"fenetres": [["Feuille", ""], ["Fenêtre 1", "d1"]], "ici": "d1", "plus": "+"}
    assert panneau(page, "Fenetre1")["Fenetre1"] == {"x": 340, "y": 100} and legendes(page) == {"d1": ["Fenêtre 1, 320 × 240", "À part"]}
    page.locator('.vd-pal[data-kind="popup"]').click()
    expect(champ(page, "text")).to_have_value("Fenêtre 2")
    assert choix_face(page, "parent") == ["Aucune", "La fenêtre du programme", "« Fenêtre 1 »"]
    save(page)
    assert saved_vi(srv, "Fen", "Main")["format"] == 56 and verifie_le_projet(srv, "Fen") == []


def test_l_exemple_dans_l_editeur(app):  # noqa: F811
    """DemoVueFenetres, tel qu'un workspace neuf le reçoit : sa ligne « Vue web » ouvre la planche, où ses six fenêtres sont
    toutes, chacune avec son onglet et ce qu'on lit dessous ; rien n'y dépasse de rien. Regarder ne marque rien comme modifié, et le
    projet se vérifie sans une remarque. Son diagramme (F5 le joue) nomme « Alarme » et « Journal » sur ses nœuds."""
    srv, page = app
    ouvre_la_vue(page, "DemoVueFenetres")
    assert bande(page)["fenetres"] == [["Programme", ""], ["Réglages", "reglages"], ["Seuil d'alarme", "seuils"], ["Journal", "journal"], ["Quitter", "sortie"], ["Alarme", "alarme"]]
    assert legendes(page) == {"reglages": ["Réglages, 300 × 190", "Dans la fenêtre du programme"], "seuils": ["Seuil d'alarme, 180 × 60", "Dans « Réglages »"],
                              "journal": ["Journal, 340 × 220", "À part"], "sortie": ["Quitter, 230 × 100", "Dans la fenêtre du programme, modale"],
                              "alarme": ["Alarme, 230 × 70", "Dans la fenêtre du programme"]}
    assert page.locator("#vue-problems .problem, .vd-problems .problem").count() == 0
    assert not page.locator(".tab.active .dot-dirty").count() and verifie_le_projet(srv, "DemoVueFenetres") == []
    open_vi(page, "Main", project="DemoVueFenetres")
    expect(page.locator('.node[data-id="P"]')).to_contain_text("alarme")
    expect(page.locator('.node[data-id="c3"]')).to_contain_text("Ouvrir la fenêtre")


def test_l_aide(app):  # noqa: F811
    """Le « ? » des fenêtres, dans la fiche de la vue comme dans celle d'une fenêtre, mène au sujet « Plusieurs fenêtres » ; ceux de
    la vue web, de la face-avant, des événements et des deux nœuds y renvoient."""
    srv, page = app
    aide = page.locator(".help-window")
    page.locator("#btn-help").click()
    for sujet in ("vueweb", "faceavant", "ihm", "evenements", "proprietesihm", "methodesihm", "rappels"):
        page.locator(f'.help-topic[data-topic="{sujet}"]').click()
        expect(aide).to_contain_text("voir « Plusieurs fenêtres »")
    page.locator('.help-topic[data-topic="fenetres"]').click()
    expect(aide.locator(".help-title")).to_have_text("Plusieurs fenêtres")
    for texte in ("LabWindows/CVI", "« Dépend de », dans sa fiche", "« Bouton de fenêtre »", "« Ouvrir la fenêtre »", "« fenêtre fermée »", "« À la fermeture »", "filaire.ouvrir(nom)", "« DemoVueFenetres »"):
        expect(aide).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
