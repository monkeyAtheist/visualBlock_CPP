"""« Mes éléments », à l'écran : ceux que l'utilisateur compose et garde. Garder un groupe d'éléments d'une IHM, le reposer d'un
geste ; choisir l'élément entier, puis une de ses pièces ; le déplacer, l'étirer, le recopier, le renommer ; lier ses valeurs ; le
mettre à jour quand son modèle a changé, le séparer ; la page où il se compose ; ce qui se fait de lui dans la palette ; la
face-avant d'un VI ; et le programme, qui ne voit que des éléments comme les autres.

Le calcul, sans l'écran, est dans tests/elements_personnels.test.mjs ; ce que le workspace en garde, dans
tests/test_elements_personnels.py.

    python3 -m pytest tests/test_ui_elements_personnels.py
"""
import base64
import json
import os
import re

from playwright.sync_api import expect

from test_core import cli
from test_face_avant import boucle, projet
from test_ui import box_of, browser, open_vi, saved_vi  # noqa: F401
from test_ui_face_avant import face, lignes
from test_ui_ihm import voit
from test_ui_vue_dessinee import (VIDE, atelier_qui_refuse, canevas, choisis, choisit, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue,  # noqa: F401
                                  glisse, ouvre_la_vue, par_le_menu, pose, regle, sur_le_disque, verifie_le_projet)
from test_ui_vue_web import atelier, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_web import POINT_PNG, vue

# Une vanne : un tuyau, un corps, un voyant et un afficheur, que rien ne tient. Son bloc est un panneau qui ne se voit pas.
VANNE = {
    "format": "filaire-element", "view": 14, "key": "kvanne", "name": "Vanne", "what": "Une vanne, ouverte ou fermée", "w": 120, "h": 100,
    "values": [{"id": "ouverte", "name": "ouverte", "type": "bool", "role": "indicator"}, {"id": "position", "name": "position", "type": "f64", "role": "indicator"}],
    "items": [
        {"id": "tube", "kind": "shape", "x": 0, "y": 30, "w": 120, "h": 22, "fill": "#b8c1cb"},
        {"id": "corps", "kind": "shape", "figure": "ellipse", "x": 25, "y": 5, "w": 70, "h": 70, "fill": "#ffffff", "borderWidth": 4},
        {"id": "voyant", "kind": "led", "var": "ouverte", "role": "indicator", "x": 50, "y": 25, "w": 20, "h": 30, "hideLabel": True, "hideText": True},
        {"id": "ouverture", "kind": "field", "var": "position", "role": "indicator", "x": 30, "y": 80, "w": 60, "h": 20, "hideLabel": True},
    ]}
# Une voie de mesure : un panneau, et ce qu'il contient. Son bloc est ce panneau.
VOIE = {
    "format": "filaire-element", "view": 11, "key": "kvoie", "name": "Voie de mesure", "what": "", "w": 230, "h": 150,
    "values": [{"id": "mesure", "name": "mesure", "type": "f64", "role": "indicator"}, {"id": "alarme", "name": "alarme", "type": "bool", "role": "indicator"},
               {"id": "seuil", "name": "seuil", "type": "f64", "role": "control"}],
    "items": [
        {"id": "panneau", "kind": "panel", "x": 0, "y": 0, "w": 230, "h": 150, "text": "Voie"},
        {"id": "cadran", "kind": "gauge", "in": "panneau", "var": "mesure", "role": "indicator", "x": 100, "y": 6, "w": 120, "h": 110, "max": 1000},
        {"id": "voyant", "kind": "led", "in": "panneau", "var": "alarme", "role": "indicator", "x": 10, "y": 14, "w": 80},
        {"id": "reglage", "kind": "field", "role": "control", "in": "panneau", "var": "seuil", "x": 10, "y": 60, "w": 80},
    ]}
# Un cadran réglé, seul : son bloc, c'est lui.
CADRAN = {
    "format": "filaire-element", "view": 1, "key": "kcadran", "name": "Mon cadran", "what": "", "w": 140, "h": 130,
    "values": [{"id": "mesure", "name": "mesure", "type": "f64", "role": "indicator"}],
    "items": [{"id": "cadran", "kind": "gauge", "var": "mesure", "role": "indicator", "x": 0, "y": 0, "w": 140, "h": 130, "max": 1000, "unit": "bar"}]}


def dossier(srv):
    return os.path.join(srv.workspace, ".elements")


def range_dans(srv, *elements):
    """Met des éléments au workspace, avant que l'éditeur n'en lise la liste."""
    os.makedirs(dossier(srv), exist_ok=True)
    for e in elements:
        with open(os.path.join(dossier(srv), e["name"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(e, f, ensure_ascii=False)


def garde(srv, nom):
    """Un élément, tel que le workspace le garde."""
    with open(os.path.join(dossier(srv), nom + ".json"), encoding="utf-8") as f:
        return json.load(f)


def noms_gardes(srv):
    return sorted(f[:-5] for f in os.listdir(dossier(srv)) if f.endswith(".json"))


def tuile(page, nom):
    return page.locator("#palette .pal-tile", has=page.get_by_text(nom, exact=True))


def tuiles(page):
    return page.locator("#palette .pal-tile .pal-name").all_inner_texts()


def dit_un_toast(page, texte):
    expect(page.locator(".toast", has_text=texte)).to_have_count(1)


def boite(page):
    return page.locator(".dialog")


def valide(page, bouton):
    boite(page).get_by_role("button", name=bouton, exact=True).click()


def milieu(page, nom, dx=0, dy=0):
    b = box_of(pose(page, nom))
    return b["x"] + b["width"] / 2 + dx, b["y"] + b["height"] / 2 + dy


def choisi(page, *noms):
    """Attend que le canevas montre ces éléments choisis, et eux seuls, puis que la fiche, redessinée après lui, soit la leur."""
    expect(page.locator(".vd-sheet .vue-item.selected")).to_have_count(len(noms))
    assert sorted(choisis(page)) == sorted(noms)
    if len(noms) == 1:
        expect(fiche(page, "vi-id")).to_have_value(noms[0])
    else:
        expect(fiche(page, "vi-id")).to_have_count(0)


def la_fiche_dit(page, attendu):
    """Attend que ces champs de la fiche montrent cela : ce qui change sur le canevas n'y est qu'un instant après."""
    for _ in range(100):
        lu = dict(zip(attendu, fiche_lue(page, *attendu)))
        if lu == attendu:
            return
        page.wait_for_timeout(50)
    assert lu == attendu


def depose(page, ligne, x, y):
    """Glisse une ligne, une tuile de la palette, et la lâche à cet endroit."""
    ligne.hover()
    page.mouse.down()
    page.mouse.move(x - 10, y - 10, steps=5)
    page.mouse.move(x, y, steps=3)
    page.mouse.up()


def du_menu(page, x, y, ligne):
    """Choisit une ligne du menu qu'ouvre un clic droit à cet endroit."""
    page.mouse.click(x, y, button="right")
    page.locator(".menu .menu-item", has_text=ligne).click()
    expect(page.locator(".menu")).to_have_count(0)


def fautes(srv):
    """Les erreurs que l'outil trouve au projet, tel qu'il est sur le disque."""
    return [dit for gravite, dit in verifie_le_projet(srv) if gravite == "error"]


def sans_modele(items):
    """Les éléments d'une vue enregistrée, sans la copie que chaque bloc garde de son modèle."""
    return [{k: v for k, v in it.items() if k != "from"} for it in items]


# --- garder un groupe, le reposer -------------------------------------------------------------------------------------------

GROUPE = {"format": 14, "window": {"w": 640, "h": 480}, "items": [
    {"id": "cadre1", "kind": "frame", "x": 40, "y": 40, "w": 260, "h": 150, "text": "Moteur"},
    {"id": "produit", "kind": "gauge", "var": "produit", "x": 50, "y": 60, "w": 120, "h": 120, "label": "Vitesse", "design": "soft", "max": 1000},
    {"id": "gain", "kind": "field", "var": "gain", "x": 180, "y": 70, "w": 110, "design": "soft", "tab": 4},
    {"id": "voyant3", "kind": "led", "x": 180, "y": 130, "w": 90, "design": "soft"},
    {"id": "logo", "kind": "image", "src": "point.png", "x": 270, "y": 50, "w": 20, "h": 20},
    {"id": "dehors", "kind": "field", "var": "tours", "x": 400, "y": 60}]}


def test_garder_un_groupe_et_le_reposer(atelier):
    """Des éléments choisis ensemble se gardent, au clic droit ou dans leur fiche : une boîte demande le nom — celui du cadre qui les
    entoure est proposé —, une description, et les noms des valeurs, une par variable montrée et une par élément que rien ne
    liait. La vue ne change pas. L'élément a sa tuile dans la palette ; son fichier a ses pièces, leur place comptée de leur coin, et
    ses images. D'un clic, on le repose ; « Créer ses variables » en fait une par valeur."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, GROUPE, {"point.png": POINT_PNG})
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(6)
    assert tuiles(page) == ["Nouvel élément"]
    # Au lasso, tout ce que le cadre entoure ; et le menu du clic droit.
    f = box_of(page.locator(".vd-sheet").first)
    glisse(page, f["x"] + 30, f["y"] + 30, 300, 180)
    choisi(page, "cadre1", "produit", "gain", "voyant3", "logo")
    du_menu(page, *milieu(page, "gain"), "Garder comme élément")
    expect(boite(page)).to_be_visible()
    assert boite(page).locator("h3").inner_text() == "Garder comme élément"
    champ = lambda cle: boite(page).locator(f'[data-key="{cle}"]')  # noqa: E731
    assert [champ(c).input_value() for c in ("own-name", "own-what", "own-value-0", "own-value-1", "own-value-2")] == ["Moteur", "", "Vitesse", "gain", "Voyant"]
    # Un nom qu'un fichier ne peut pas porter est refusé, et le dit.
    champ("own-name").fill("a/b")
    valide(page, "Garder")
    expect(boite(page).locator(".field-error")).not_to_be_empty()
    assert noms_gardes(srv) == [] if os.path.isdir(dossier(srv)) else True
    champ("own-name").fill("Moteur")
    champ("own-what").fill("Un moteur et son voyant")
    champ("own-value-2").fill("en marche")
    valide(page, "Garder")
    dit_un_toast(page, "« Moteur » est dans « Mes éléments ».")
    e = garde(srv, "Moteur")
    assert re.fullmatch("k[0-9a-z]{9}", e.pop("key")) and base64.b64decode(e.pop("images")["point.png"]) == POINT_PNG
    assert e == {
        "format": "filaire-element", "view": 4, "name": "Moteur", "what": "Un moteur et son voyant", "w": 260, "h": 150,
        "values": [{"id": "vitesse", "name": "Vitesse", "type": "f64", "role": "indicator"}, {"id": "gain", "name": "gain", "type": "f64", "role": "control"},
                   {"id": "voyant", "name": "en marche", "type": "bool", "role": "indicator"}],
        "items": [
            {"id": "cadre1", "kind": "frame", "x": 0, "y": 0, "w": 260, "h": 150, "text": "Moteur"},
            {"id": "produit", "kind": "gauge", "var": "vitesse", "role": "indicator", "x": 10, "y": 20, "w": 120, "h": 120, "design": "soft", "max": 1000},
            {"id": "gain", "kind": "field", "var": "gain", "role": "control", "x": 140, "y": 30, "w": 110, "design": "soft"},
            {"id": "voyant1", "kind": "led", "var": "voyant", "role": "indicator", "x": 140, "y": 90, "w": 90, "design": "soft"},
            {"id": "logo", "kind": "image", "x": 230, "y": 10, "w": 20, "h": 20, "src": "point.png"}]}
    # La vue n'a pas changé ; la palette a sa tuile, avec son dessin.
    assert not canevas(page)["modifie"] and sorted(choisis(page)) == ["cadre1", "gain", "logo", "produit", "voyant3"]
    assert tuiles(page) == ["Moteur", "Nouvel élément"]
    assert tuile(page, "Moteur").get_attribute("title") == "Moteur : Un moteur et son voyant. Cliquez pour le poser, ou glissez-le ; le clic droit le modifie"
    assert page.locator("#palette .pal-tile .own-thumb").evaluate("(e) => [e.style.width, e.style.height]") == ["88px", "50.7692px"]
    # Reposé d'un clic : ses pièces ont le nom de leur valeur, et l'image retrouve celle du dossier.
    tuile(page, "Moteur").click()
    choisi(page, "moteur1")
    vu = canevas(page)
    assert (vu["titre"], vu["sorte"]) == ("Moteur", "Votre élément — 5 pièces")
    assert vu["places"]["moteur1"][2:] == [260, 150] and vu["places"]["moteur1_produit"] == [10, 20, 120, 120], vu
    assert page.locator('.vd-sheet [data-key="moteur1_voyant1"] .fe-label').inner_text() == "en marche"
    assert fiche_lue(page, "vi-own-vitesse", "vi-own-gain", "vi-own-voyant") == ["", "", ""]
    # Ses variables, d'un bouton : elles prennent son nom, et leurs accès sont sur le diagramme.
    fiche(page, "vi-own-create").click()
    dit_un_toast(page, "« moteur1 Vitesse », « moteur1 gain », « moteur1 en marche » : créées dans le VI principal, « Main », qui reste à enregistrer. Leurs accès sont posés")
    expect(fiche(page, "vi-own-create")).to_have_count(0)
    lues = page.locator('#inspector select[data-key^="vi-own-"]').evaluate_all("(l) => l.map((s) => s.selectedOptions[0].innerText)")
    assert lues == ["moteur1 Vitesse — DBL, locale", "moteur1 gain — DBL, locale", "moteur1 en marche — TF, locale"]
    assert page.locator('.vd-sheet [data-key="moteur1_voyant1"] .fe-label').inner_text() == "en marche"      # comme on l'a composée
    enregistre(page)
    items = sur_le_disque(d)["items"]
    assert items[:6] == GROUPE["items"] and [it["id"] for it in items[6:]] == ["moteur1", "moteur1_cadre1", "moteur1_produit", "moteur1_gain", "moteur1_voyant1", "moteur1_logo"]
    racine, gain = sans_modele([items[6], items[9]])
    assert (racine["kind"], racine["hollow"], list(racine["links"])) == ("panel", True, ["vitesse", "gain", "voyant"])
    assert gain == {"id": "moteur1_gain", "kind": "field", "var": racine["links"]["gain"], "role": "control", "in": "moteur1", "piece": "gain", "label": "gain",
                    "x": 140, "y": 30, "w": 110, "design": "soft"}
    assert items[10]["label"] == "en marche" and items[11]["src"] == "point.png"
    open_vi(page, "Main", project="Compteur")
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    neuves = {v["name"]: (v["type"], v["scope"]) for v in saved_vi(srv, "Compteur", "Main")["variables"] if v["name"].startswith("moteur1")}
    assert neuves == {"moteur1 Vitesse": ("f64", "local"), "moteur1 gain": ("f64", "local"), "moteur1 en marche": ("bool", "local")}
    assert fautes(srv) == []


# --- choisir, déplacer, étirer, recopier ----------------------------------------------------------------------------------------

def test_l_element_entier_puis_ses_pieces(atelier):
    """Un clic choisit l'élément entier, un second au même endroit la pièce sous la souris, comme dans un groupe de formes ; Échap revient
    à l'élément, puis à rien. Il se tire par n'importe quelle pièce, s'étire par son coin — ses pièces avec lui —, et chaque
    geste s'annule. Copié, dupliqué, il en fait un autre, sous le premier numéro libre ; renommé, ses pièces le suivent. Une
    pièce se règle, se déplace, se retire comme un autre élément."""
    srv, page, _ = atelier
    range_dans(srv, VANNE)
    d = dessine_dans(srv, page)
    tuile(page, "Vanne").click()
    choisi(page, "vanne1")
    depart = canevas(page)["places"]
    x, y = milieu(page, "vanne1_corps")
    page.keyboard.press("Escape")
    choisi(page)
    # Un clic, puis un autre.
    page.mouse.click(x, y)
    choisi(page, "vanne1")
    page.wait_for_timeout(500)                                    # pas un double clic
    page.mouse.click(x, y)
    choisi(page, "vanne1_voyant")
    assert page.locator(".vd-sheet .vd-within").evaluate_all("(l) => l.map((b) => b.dataset.key)") == ["vanne1"]      # son bloc est cerné
    expect(fiche(page, "vi-id")).to_have_value("vanne1_voyant")
    assert fiche(page, "vi-own-up").inner_text() == "Élément « vanne1 »"
    fiche(page, "vi-own-up").click()
    choisi(page, "vanne1")
    page.mouse.click(x, y)
    choisi(page, "vanne1_voyant")
    page.keyboard.press("Escape")
    choisi(page, "vanne1")
    page.keyboard.press("Escape")
    choisi(page)
    # Tiré par une pièce : tout le bloc vient, et reste choisi.
    glisse(page, x, y, 200, 100)
    choisi(page, "vanne1")
    apres = canevas(page)["places"]
    assert apres["vanne1"] == [depart["vanne1"][0] + 200, depart["vanne1"][1] + 100, 120, 100] and apres["vanne1_corps"] == depart["vanne1_corps"]
    # Étiré par son coin.
    coin = box_of(pose(page, "vanne1").locator("> .face-grip").last)
    glisse(page, coin["x"] + 3, coin["y"] + 3, 120, 100)
    grand = canevas(page)["places"]
    assert grand["vanne1"][2:] == [240, 200] and grand["vanne1_corps"] == [50, 10, 140, 140] and grand["vanne1_ouverture"] == [60, 160, 120, 40], grand
    page.keyboard.press("Control+z")
    page.wait_for_function("document.querySelector('.vd-page').shadowRoot.querySelector('[data-key=\"vanne1\"]').offsetWidth === 120")
    assert canevas(page)["places"] == apres
    # Copié, collé, dupliqué.
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    choisi(page, "vanne2")
    page.keyboard.press("Control+d")
    choisi(page, "vanne3")
    assert [n for n in canevas(page)["places"] if n.endswith("_voyant")] == ["vanne1_voyant", "vanne2_voyant", "vanne3_voyant"]
    # Renommé : ses pièces avec lui.
    regle(page, "vi-id", "v_nord")
    choisi(page, "v_nord")
    assert [n for n in canevas(page)["places"] if n.startswith("v_nord")] == ["v_nord", "v_nord_tube", "v_nord_corps", "v_nord_voyant", "v_nord_ouverture"]
    # Une pièce : on la règle, on la retire ; le bloc demeure, et la valeur qu'elle montrait n'attend plus rien.
    page.mouse.click(*milieu(page, "v_nord_ouverture"))
    choisi(page, "v_nord_ouverture")
    page.keyboard.press("Delete")
    choisi(page)
    page.mouse.click(*milieu(page, "v_nord_corps", 25, 25))
    choisi(page, "v_nord")
    assert fiche_lue(page, "vi-own-ouverte", "vi-own-position") == ["", None]
    # Coupé et collé, c'est encore lui.
    page.keyboard.press("Control+x")
    choisi(page)
    assert "v_nord" not in canevas(page)["places"]
    page.keyboard.press("Control+v")
    choisi(page, "vanne3")
    enregistre(page)
    items = sur_le_disque(d)["items"]
    blocs = {it["id"]: it for it in items if "from" in it}
    assert list(blocs) == ["vanne1", "vanne2", "vanne3"] and all(b["from"]["key"] == "kvanne" for b in blocs.values())
    assert [it["piece"] for it in items if it.get("in") == "vanne3"] == ["tube", "corps", "voyant"]
    assert fautes(srv) == []


def test_un_element_dans_un_autre(atelier):
    """Un élément à soi se lâche dans le panneau d'un autre, et reste le sien : un clic choisit le plus au-dehors, le suivant celui
    qu'il tient, puis la pièce. Le tirer dehors le laisse entier. Gardé, l'ensemble fait un élément dont toutes les pièces sont au même
    rang."""
    srv, page, _ = atelier
    range_dans(srv, VANNE, VOIE)
    d = dessine_dans(srv, page)
    tuile(page, "Voie de mesure").click()
    choisi(page, "voie_de_mesure1")
    # Étiré, il fait de la place à une vanne, lâchée dans son panneau.
    regle(page, "vi-w", "500")
    regle(page, "vi-h", "300")
    x, y = milieu(page, "voie_de_mesure1", 100, 90)
    depose(page, tuile(page, "Vanne"), x, y)
    choisi(page, "vanne1")
    assert page.evaluate("document.querySelector('.vd-page').shadowRoot.querySelector('[data-key=\"vanne1\"]').parentElement.closest('.vue-item').dataset.key") == "voie_de_mesure1"
    page.keyboard.press("Escape")
    choisi(page, "voie_de_mesure1")                               # Échap remonte d'un bloc à celui qui le tient
    page.keyboard.press("Escape")
    choisi(page)
    x, y = milieu(page, "vanne1_corps")
    for attendu in ("voie_de_mesure1", "vanne1", "vanne1_voyant"):
        page.mouse.click(x, y)
        choisi(page, attendu)
        page.wait_for_timeout(500)
    # Les deux ensemble, gardés : un seul élément, sans bloc dedans.
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    choisi(page, "voie_de_mesure1")
    par_le_menu(page, "m-view-own-keep")
    boite(page).locator('[data-key="own-name"]').fill("Voie et vanne")
    valide(page, "Garder")
    dit_un_toast(page, "« Voie et vanne » est dans « Mes éléments ».")
    e = garde(srv, "Voie et vanne")
    assert [(it["id"], it.get("in")) for it in e["items"]] == [("panneau", None), ("cadran", "panneau"), ("voyant", "panneau"), ("reglage", "panneau"),
                                                             ("tube", "panneau"), ("corps", "panneau"), ("voyant2", "panneau"), ("ouverture", "panneau")]
    assert [v["name"] for v in e["values"]] == ["mesure", "alarme", "seuil", "ouverte", "position"] and not any("piece" in it or "from" in it for it in e["items"])
    # La vanne sort du panneau, entière.
    page.mouse.click(x, y)
    choisi(page, "vanne1")
    f = box_of(page.locator(".vd-sheet").first)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(f["x"] + 570, f["y"] + 420, steps=8)
    page.mouse.up()
    choisi(page, "vanne1")
    enregistre(page)
    items = sur_le_disque(d)["items"]
    vanne = next(it for it in items if it["id"] == "vanne1")
    assert "in" not in vanne and vanne["from"]["name"] == "Vanne" and [it["piece"] for it in items if it.get("in") == "vanne1"] == ["tube", "corps", "voyant", "ouverture"]


# --- ses valeurs -------------------------------------------------------------------------------------------------------------------

def test_lier_ses_valeurs(atelier):
    """La fiche d'un élément posé a une ligne par valeur, dont la liste ne propose que les variables qui lui conviennent, par leur type et
    leur rôle. Une variable de la palette lâchée sur lui va à la valeur qu'on vise, ou à la première qui l'attend ; sur une
    pièce déjà liée, elle a son propre élément, comme ailleurs. La fiche d'une pièce dit de quelle valeur elle est, et la lie aussi. Une
    pièce que rien ne lie le dit au survol ; une autre dit la variable de chacune des valeurs. Un élément d'une seule pièce a sa variable à
    la place habituelle, et en prend le nom ; détaché de son modèle, il reste lié."""
    srv, page, _ = atelier
    range_dans(srv, VANNE, VOIE, CADRAN)
    d = dessine_dans(srv, page)
    lache = lambda var, cible: depose(page, page.locator(f'.vd-pal[data-var="{var}"]'), *milieu(page, cible))  # noqa: E731
    tuile(page, "Voie de mesure").click()
    choisi(page, "voie_de_mesure1")
    assert choix_de(page, "vi-own-mesure") == ["(aucune)", "produit — DBL, sortie", "tours — I32, sortie", "seuil — I32, locale", "mémo — I32, locale"]
    assert choix_de(page, "vi-own-alarme") == ["(aucune)"]
    assert choix_de(page, "vi-own-seuil") == ["(aucune)", "gain — DBL, entrée", "pas — I32, entrée", "total — I32, entrée", "seuil — I32, locale", "mémo — I32, locale"]
    assert pose(page, "voie_de_mesure1_cadran").get_attribute("title") == (
        "La valeur « mesure » de « voie_de_mesure1 » n'est liée à aucune variable : glissez-en une dessus, ou choisissez-la dans la fiche.")
    # Lâchée sur la pièce : la valeur qu'elle montre ; sur une autre, celle qui l'attend.
    lache("produit", "voie_de_mesure1_cadran")
    choisi(page, "voie_de_mesure1")
    la_fiche_dit(page, {"vi-own-mesure": "produit", "vi-own-seuil": ""})
    lache("gain", "voie_de_mesure1_voyant")
    expect(fiche(page, "vi-own-seuil")).to_have_value("gain")
    # Le cadran est lié : une autre variable y a son élément à elle, dans le panneau.
    lache("tours", "voie_de_mesure1_cadran")
    choisi(page, "afficheur1")
    # Dans la fiche d'une pièce.
    page.keyboard.press("Escape")
    choisi(page, "voie_de_mesure1")
    page.mouse.click(*milieu(page, "voie_de_mesure1_reglage", 0, 12))
    choisi(page, "voie_de_mesure1_reglage")
    assert fiche_lue(page, "vi-var", "vi-label") == ["gain", "seuil"]
    regle(page, "vi-var", "pas")
    page.keyboard.press("Escape")
    choisi(page, "voie_de_mesure1")
    assert fiche_lue(page, "vi-own-mesure", "vi-own-alarme", "vi-own-seuil") == ["produit", "", "pas"]
    survol = "Voie de mesure\nmesure : produit\nalarme : (aucune)\nseuil : pas"
    assert [pose(page, nom).get_attribute("title") for nom in ("voie_de_mesure1", "voie_de_mesure1_cadran")] == [survol] * 2
    regle(page, "vi-own-mesure", "")
    assert pose(page, "voie_de_mesure1_cadran").get_attribute("title").startswith("La valeur « mesure »")
    # Une pièce seule.
    tuile(page, "Mon cadran").click()
    choisi(page, "mon_cadran1")
    vu = canevas(page)
    assert (vu["titre"], vu["sorte"]) == ("Cadran", "Indicateur — sans variable") and fiche(page, "vi-own-values").count() == 0
    assert pose(page, "mon_cadran1").locator(".fe-label").inner_text() == "mesure"
    regle(page, "vi-var", "produit")
    expect(pose(page, "mon_cadran1").locator(".fe-label")).to_have_text("produit")
    enregistre(page)
    items = {it["id"]: it for it in sur_le_disque(d)["items"]}
    assert items["voie_de_mesure1"]["links"] == {"seuil": "pas"} and items["mon_cadran1"]["links"] == {"mesure": "produit"}
    assert "var" not in items["voie_de_mesure1_cadran"] and items["voie_de_mesure1_reglage"]["var"] == "pas" and items["mon_cadran1"]["var"] == "produit"
    assert fiche(page, "vi-own-loosen").inner_text() == "Détacher de son modèle"
    fiche(page, "vi-own-loosen").click()
    expect(fiche(page, "vi-own-model")).to_have_count(0)
    choisi(page, "mon_cadran1")
    enregistre(page)
    seul = next(it for it in sur_le_disque(d)["items"] if it["id"] == "mon_cadran1")
    assert seul["var"] == "produit" and seul["max"] == CADRAN["items"][0]["max"] and not {"from", "links", "piece"} & set(seul)


# --- son modèle change ---------------------------------------------------------------------------------------------------------------

def test_mettre_a_jour_d_apres_le_modele(atelier):
    """Ce qui est posé garde son dessin quand le modèle change ; la fiche le dit, et « Mettre à jour » reprend ce qu'il est devenu : ce
    qu'on a réglé, déplacé, lié ici reste. Le menu de la tuile les met à jour d'un coup. Son modèle s'ouvre depuis sa fiche. « Séparer ses
    pièces » en fait des éléments comme les autres, à la même place."""
    srv, page, _ = atelier
    range_dans(srv, VANNE)
    d = dessine_dans(srv, page)
    for _ in range(3):
        tuile(page, "Vanne").click()
    choisi(page, "vanne3")
    # Ici, le voyant de la première est rouge, son afficheur est ailleurs et montre « produit ».
    page.keyboard.press("Escape")
    page.mouse.click(*milieu(page, "vanne1_corps", 25, 25))
    choisi(page, "vanne1")
    regle(page, "vi-own-position", "produit")
    page.mouse.click(*milieu(page, "vanne1_ouverture"))
    choisi(page, "vanne1_ouverture")
    regle(page, "vi-y", "90")
    page.keyboard.press("Escape")
    choisi(page, "vanne1")
    assert fiche_lue(page, "vi-own-stale", "vi-own-refresh") == [None, None]
    # Le modèle, dans sa page : le corps devient bleu, un texte vient.
    fiche(page, "vi-own-edit").click()
    expect(page.locator(".tab.active")).to_contain_text("Vanne")
    choisit(page, "corps")
    regle(page, "vi-fill", "blue")
    page.mouse.click(*milieu(page, "tube", -50, 0))
    page.locator('.vd-pal[data-kind="label"]').click()
    expect(fiche(page, "vi-id")).to_have_value("libelle1")
    regle(page, "vi-text", "V")
    enregistre(page)
    assert [it["id"] for it in garde(srv, "Vanne")["items"]] == ["tube", "corps", "voyant", "ouverture", "libelle1"]
    # De retour sur l'IHM : rien n'y a changé, et la fiche le dit.
    page.locator(".tab", has_text="IHM").click()
    choisi(page, "vanne1")
    expect(fiche(page, "vi-own-stale")).to_have_text("Il a changé")
    assert "vanne1_libelle1" not in canevas(page)["places"]
    fiche(page, "vi-own-refresh").click()
    expect(fiche(page, "vi-own-stale")).to_have_count(0)
    choisi(page, "vanne1")
    places = canevas(page)["places"]
    assert "vanne1_libelle1" in places and "vanne2_libelle1" not in places and places["vanne1_ouverture"][1] == 90
    assert fiche_lue(page, "vi-own-position") == ["produit"]
    # Les deux autres, par le menu de la tuile.
    tuile(page, "Vanne").click(button="right")
    assert [ligne for _, ligne, _ in lignes(page)][:4] == ["Modifier", "Nom et description…", "Dupliquer", "Mettre à jour les 2 de cette IHM"]
    page.locator(".menu .menu-item", has_text="Mettre à jour les 2").click()
    choisi(page, "vanne2", "vanne3")
    assert {"vanne2_libelle1", "vanne3_libelle1"} <= set(canevas(page)["places"])
    page.keyboard.press("Control+z")
    page.wait_for_function("!document.querySelector('.vd-page').shadowRoot.querySelector('[data-key=\"vanne2_libelle1\"]')")
    assert "vanne1_libelle1" in canevas(page)["places"]                 # un geste à la fois
    # Séparé : ses pièces, à la même place, et plus de bloc.
    page.keyboard.press("Escape")
    page.mouse.click(*milieu(page, "vanne1_corps", 25, 25))
    choisi(page, "vanne1")
    avant = canevas(page)["places"]
    fiche(page, "vi-own-loosen").click()
    choisi(page, "vanne1_tube", "vanne1_corps", "vanne1_voyant", "vanne1_ouverture", "vanne1_libelle1")
    apres = canevas(page)["places"]
    assert "vanne1" not in apres and [apres["vanne1_corps"][k] - avant["vanne1_corps"][k] for k in range(4)] == [avant["vanne1"][0], avant["vanne1"][1], 0, 0]
    enregistre(page)
    items = sur_le_disque(d)["items"]
    assert not any(k in it for it in items if it["id"].startswith("vanne1") for k in ("piece", "from", "links", "in"))
    assert next(it for it in items if it["id"] == "vanne1_ouverture")["var"] == "produit"


# --- la page où il se compose ---------------------------------------------------------------------------------------------------------

def test_composer_un_element(atelier_qui_refuse):
    """« Nouvel élément » ouvre une page vide, sans projet ni variables : la palette y a ses valeurs, puis les éléments. Une commande, un
    indicateur qu'on y pose reçoit sa valeur. Vide, l'élément ne s'enregistre pas ; la première fois, on demande son nom, et un nom
    déjà pris est refusé. Sa page revient au rechargement, suit son nom, et n'écrase pas sans le demander ce qui a changé sur le disque."""
    srv, page = atelier_qui_refuse
    range_dans(srv, VANNE)
    dessine_dans(srv, page)
    page.locator('#palette [data-key="pal-own-add"]').click()
    expect(page.locator(".tab.active")).to_contain_text("Nouvel élément")
    familles = page.locator(".vd-side .sec-name").all_inner_texts()
    assert familles[0] == "Ses valeurs" and "Écrans et fenêtres" not in familles and "Mes éléments" not in familles, familles
    assert page.locator('.vd-pal[data-kind="nav"], .vd-pal[data-kind="goto"], .vd-pal[data-kind="popup"]').count() == 0
    # Un voyant, et sa valeur ; retiré, l'élément est vide.
    page.locator('.vd-pal[data-kind="led"]').click()
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    page.keyboard.press("Delete")
    choisi(page)
    page.keyboard.press("Control+s")
    dit_un_toast(page, "Cet élément est vide : posez-y au moins une pièce.")
    expect(boite(page)).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(pose(page, "voyant1")).to_have_count(1)
    # Une forme n'en a pas ; une image vient avec lui.
    page.locator('.vd-pal[data-kind="shape"]').first.click()
    expect(fiche(page, "vi-id")).to_have_value("forme1")
    page.locator('#palette .pal-item[data-kind="image"]').click()
    expect(fiche(page, "vi-id")).to_have_value("image1")
    with page.expect_file_chooser() as choix:
        fiche(page, "vi-import").click()
    choix.value.set_files({"name": "point.png", "mimeType": "image/png", "buffer": POINT_PNG})
    expect(fiche(page, "vi-src")).to_have_value("point.png")
    f = box_of(page.locator(".vd-sheet").first)
    page.mouse.click(f["x"] + f["width"] - 12, f["y"] + f["height"] - 12)
    choisi(page)
    assert fiche_lue(page, "own-name", "own-what", "own-value-name", "own-value-role") == ["", "", "Voyant", "indicator"]
    regle(page, "own-value-name", "en marche")
    expect(pose(page, "voyant1").locator(".fe-label")).to_have_text("en marche")
    page.keyboard.press("Control+s")
    expect(boite(page)).to_be_visible()
    boite(page).locator('[data-key="own-name"]').fill("vanne")
    valide(page, "Garder")
    expect(boite(page).locator(".field-error")).to_have_text("Vous avez déjà un élément « Vanne ».")
    boite(page).locator('[data-key="own-name"]').fill("Pompe")
    valide(page, "Garder")
    expect(page.locator(".tab.active")).to_contain_text("Pompe")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    e = garde(srv, "Pompe")
    assert [v["name"] for v in e["values"]] == ["en marche"] and [it["id"] for it in e["items"]] == ["forme1", "voyant1", "image1"] and list(e["images"]) == ["point.png"]
    assert min(it["x"] for it in e["items"]) == 0 and min(it["y"] for it in e["items"]) == 0 and e["w"] > 0
    # Au rechargement, sa page revient.
    page.reload()
    expect(page.locator(".tab.active")).to_contain_text("Pompe")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(3)
    # Renommé dans sa page, puis changé sur le disque pendant qu'on y travaille.
    regle(page, "own-name", "Pompe bleue")
    enregistre(page)
    assert noms_gardes(srv) == ["Pompe bleue", "Vanne"]
    e = garde(srv, "Pompe bleue")
    range_dans(srv, {**e, "what": "changé ailleurs"})
    regle(page, "own-what", "changé ici")
    page.keyboard.press("Control+s")
    expect(boite(page)).to_contain_text("Écraser cet élément ?")
    valide(page, "Annuler")
    expect(boite(page)).to_have_count(0)
    assert garde(srv, "Pompe bleue")["what"] == "changé ailleurs"
    page.keyboard.press("Control+s")
    valide(page, "Écraser")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert garde(srv, "Pompe bleue")["what"] == "changé ici"


def test_les_valeurs_d_un_element(atelier):
    """Les valeurs d'un élément, dans sa page : la fiche les nomme, leur donne un type et un rôle, les range et en ajoute ; celle qu'une
    pièce montre encore ne se retire pas. Une valeur de la palette, posée ou lâchée, fait une pièce de plus qui la montre. Le rôle d'une
    valeur est celui de ses pièces."""
    srv, page, _ = atelier
    range_dans(srv, VOIE)
    dessine_dans(srv, page)
    tuile(page, "Voie de mesure").click(button="right")
    page.locator(".menu .menu-item", has_text="Modifier").click()
    expect(page.locator(".tab.active")).to_contain_text("Voie de mesure")
    expect(fiche(page, "own-name")).to_have_value("Voie de mesure")
    valeurs = lambda: page.locator(".vd-pal[data-var] .pal-name").all_inner_texts()  # noqa: E731
    assert valeurs() == ["mesure", "alarme", "seuil"] and choix_de(page, "own-value") == ["1. mesure", "2. alarme", "3. seuil"]
    assert fiche(page, "own-size").inner_text() == "Sa taille : 230 × 150"
    # Rangées, renommées ; un nom déjà pris est refusé.
    fiche(page, "own-value-down").click()
    expect(page.locator(".vd-pal[data-var] .pal-name").first).to_have_text("alarme")
    regle(page, "own-value-name", "alarme")
    dit_un_toast(page, "Cet élément a déjà une valeur « alarme ».")
    expect(fiche(page, "own-value-name")).to_have_value("mesure")
    regle(page, "own-value-name", "pression")
    expect(page.locator(".vd-pal[data-var] .pal-name").nth(1)).to_have_text("pression")
    assert fiche(page, "own-value-del").is_disabled()
    # Le rôle, d'un côté comme de l'autre : la pièce le suit.
    regle(page, "own-value-role", "control")
    page.locator(".vd-sheet").first.click(position={"x": 400, "y": 300})
    choisit(page, "cadran")
    expect(page.locator("#inspector .insp-kind")).to_contain_text("Commande")
    page.keyboard.press("Escape")
    # Une valeur de plus, d'un autre type ; posée, elle a sa pièce.
    page.locator(".vd-sheet").first.click(position={"x": 400, "y": 300})
    choisi(page)
    fiche(page, "own-value-add").click()
    expect(fiche(page, "own-value-name")).to_have_value("Valeur")
    regle(page, "own-value-name", "nom")
    fiche(page, "dataType").select_option("string")
    page.locator('.vd-pal[data-var="valeur"]').click()
    expect(fiche(page, "vi-kind")).to_have_value("text")
    page.locator(".vd-sheet").first.click(position={"x": 440, "y": 310})
    choisi(page)
    enregistre(page)
    e = garde(srv, "Voie de mesure")
    assert [(v["name"], v["type"], v["role"]) for v in e["values"]] == [("alarme", "bool", "indicator"), ("pression", "f64", "control"), ("seuil", "f64", "control"), ("nom", "string", "indicator")]
    assert e["items"][1]["role"] == "control" and e["items"][-1]["kind"] == "text" and e["items"][-1]["var"] == "valeur"


# --- dans la palette ------------------------------------------------------------------------------------------------------------------

def test_ce_qui_se_fait_d_eux_dans_la_palette(atelier, tmp_path):
    """Le menu d'une tuile : la modifier, la renommer, la dupliquer, l'écrire dans un fichier, la supprimer — son fichier va à la corbeille
    du workspace. « Importer un élément » en reprend un d'un fichier, sous un nom libre, et refuse un autre fichier. La recherche les
    trouve par leur nom. Un fichier abîmé se dit, et n'empêche pas les autres."""
    srv, page, _ = atelier
    range_dans(srv, VANNE, CADRAN)
    with open(os.path.join(dossier(srv), "Abîmé.json"), "w", encoding="utf-8") as f:
        f.write("{")
    dessine_dans(srv, page)
    assert tuiles(page) == ["Mon cadran", "Vanne", "Nouvel élément"]
    assert page.locator('#palette [data-key="own-problems"]').inner_text() == "1 fichier illisible"

    def menu(nom, ligne):
        tuile(page, nom).click(button="right")
        page.locator(".menu .menu-item", has_text=ligne).click()

    tuile(page, "Vanne").click(button="right")
    assert [ligne for _, ligne, _ in lignes(page)] == ["Modifier", "Nom et description…", "Dupliquer", "Exporter…", "Supprimer…"]
    page.keyboard.press("Escape")
    menu("Vanne", "Nom et description")
    boite(page).locator('[data-key="own-name"]').fill("Vanne papillon")
    boite(page).locator('[data-key="own-value-0"]').fill("est ouverte")
    valide(page, "Enregistrer")
    expect(tuile(page, "Vanne papillon")).to_have_count(1)
    assert noms_gardes(srv) == ["Abîmé", "Mon cadran", "Vanne papillon"]
    assert (garde(srv, "Vanne papillon")["key"], garde(srv, "Vanne papillon")["values"][0]["name"]) == ("kvanne", "est ouverte")
    menu("Vanne papillon", "Dupliquer")
    expect(tuile(page, "Vanne papillon (copie)")).to_have_count(1)
    assert garde(srv, "Vanne papillon (copie)")["key"] != "kvanne"
    # Écrit dans un fichier, repris sous un nom libre.
    with page.expect_download() as descente:
        menu("Mon cadran", "Exporter")
    fichier = tmp_path / descente.value.suggested_filename
    descente.value.save_as(fichier)
    assert fichier.name == "Mon cadran.json" and json.loads(fichier.read_text(encoding="utf-8"))["items"] == garde(srv, "Mon cadran")["items"]
    with page.expect_file_chooser() as choix:
        page.locator('#palette [data-key="own-import"]').click()
    choix.value.set_files(str(fichier))
    expect(tuile(page, "Mon cadran 2")).to_have_count(1)
    autre = tmp_path / "autre.json"
    autre.write_text('{"format": 2}', encoding="utf-8")
    with page.expect_file_chooser() as choix:
        page.locator('#palette [data-key="own-import"]').click()
    choix.value.set_files(str(autre))
    dit_un_toast(page, "« autre.json » n'est pas un élément de Filaire.")
    # Supprimé, après l'avoir demandé.
    menu("Mon cadran 2", "Supprimer")
    expect(boite(page)).to_contain_text("Supprimer « Mon cadran 2 » ?")
    valide(page, "Supprimer")
    expect(tuile(page, "Mon cadran 2")).to_have_count(0)
    assert "Mon cadran 2" not in noms_gardes(srv)
    # Cherchés par leur nom, ils sont des lignes, qui se posent comme les autres.
    page.locator("#palette-search").fill("papillon")
    trouves = page.locator("#palette .pal-item:visible .pal-name")
    expect(trouves).to_have_text(["Vanne papillon", "Vanne papillon (copie)"])
    trouves.first.click()
    choisi(page, "vanne_papillon1")
    # Au clavier aussi. Le « ? » de leur famille mène à leur sujet, dans l'aide.
    page.locator("#palette-search").fill("")
    tuile(page, "Mon cadran").press("Enter")
    choisi(page, "mon_cadran1")
    page.get_by_role("button", name="Explication : Mes éléments").click()
    page.locator(".ask-bubble").get_by_role("button", name="En savoir plus").click()
    expect(page.locator(".help-window .help-topic.active")).to_have_attribute("data-topic", "mes-elements")


# --- la face-avant d'un VI --------------------------------------------------------------------------------------------------------------

def choisis_devant(page):
    return sorted(page.locator("#face .face-item.selected").evaluate_all("(l) => l.map((b) => b.dataset.key)"))


def test_sur_la_face_avant_d_un_vi(atelier):
    """Sur la face-avant d'un VI, un élément à soi se pose pièce par pièce : une variable locale pour chacune de ses valeurs, dont l'accès
    est posé sur le diagramme ; ses pièces sont choisies ensemble, et tout s'annule d'un coup. Ce qu'elle n'a pas — une image — est
    laissé de côté, et dit. Un groupe d'éléments s'y garde aussi, et se repose sur une IHM."""
    srv, page, _ = atelier
    avec_image = {**VANNE, "items": [*VANNE["items"], {"id": "photo", "kind": "image", "src": "point.png", "x": 0, "y": 0, "w": 10, "h": 10},
                                     {"id": "autre", "kind": "bar", "var": "position", "role": "indicator", "x": 0, "y": 60, "w": 40, "h": 10}]}
    range_dans(srv, avec_image, VOIE)
    dessine_dans(srv, page)
    open_vi(page, "Main", project="Compteur")
    face(page)
    avant = page.locator("#face .face-item").count()
    tuile(page, "Voie de mesure").click()
    dit_un_toast(page, "« voie_de_mesure1 mesure », « voie_de_mesure1 alarme » et « voie_de_mesure1 seuil » sont créées, des variables locales. Leurs accès sont posés sur le diagramme, sous le reste.")
    expect(page.locator("#face .face-item")).to_have_count(avant + 4)
    assert [k[:2] for k in choisis_devant(page)] == ["d:"]
    assert page.locator("#face .fd-panel .face-item .fe-label").all_inner_texts() == ["mesure", "alarme", "seuil"]
    page.keyboard.press("Control+z")
    expect(page.locator("#face .face-item")).to_have_count(avant)
    page.keyboard.press("Control+y")
    expect(page.locator("#face .face-item")).to_have_count(avant + 4)
    tuile(page, "Vanne").click()
    dit_un_toast(page, "Sans photo : une face-avant n'a ni image de dossier ni bloc HTML. Sans autre : une face-avant montre chaque variable une fois.")
    assert [k[:2] for k in choisis_devant(page)] == ["d:", "d:", "v:", "v:"]
    # Gardé d'ici : le panneau et ce qu'il tient, par le clic droit.
    panneau = box_of(page.locator("#face .face-item.decor-panel"))
    du_menu(page, panneau["x"] + 60, panneau["y"] + 8, "Garder comme élément")
    assert boite(page).locator('[data-key="own-name"]').input_value() == "Voie"
    boite(page).locator('[data-key="own-name"]').fill("Voie du labo")
    valide(page, "Garder")
    dit_un_toast(page, "« Voie du labo » est dans « Mes éléments ».")
    e = garde(srv, "Voie du labo")
    assert [(it["id"], it["kind"], it.get("in"), it["x"], it["y"]) for it in e["items"]] == [
        ("Panneau1", "panel", None, 0, 0), ("mesure", "gauge", "Panneau1", 100, 6), ("alarme", "led", "Panneau1", 10, 14), ("seuil1", "field", "Panneau1", 10, 60)]
    assert e["values"] == VOIE["values"] and e["items"][1]["max"] == 1000
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    vi = saved_vi(srv, "Compteur", "Main")
    noms = {v["id"]: v["name"] for v in vi["variables"]}
    panel = [(noms.get(it.get("var"), it.get("name")), it.get("style") or it.get("kind"), it.get("label")) for it in vi["panel"]["items"]][2:]
    assert panel == [("Panneau1", "panel", None), ("voie_de_mesure1 mesure", "gauge", "mesure"), ("voie_de_mesure1 alarme", None, "alarme"), ("voie_de_mesure1 seuil", None, "seuil"),
                     ("Forme1", "shape", None), ("Forme2", "shape", None), ("vanne1 ouverte", None, "ouverte"), ("vanne1 position", None, "position")]
    assert fautes(srv) == []
    # Il est à tous : il se pose sur l'IHM.
    ouvre_la_vue(page, "Compteur")
    tuile(page, "Voie du labo").click()
    choisi(page, "voie_du_labo1")
    assert canevas(page)["places"]["voie_du_labo1"][2:] == [230, 150]


# --- dans le programme -----------------------------------------------------------------------------------------------------------------

def test_dans_la_fenetre_du_programme(tmp_path, fenetre):
    """Le programme ne sait rien des éléments à soi : il en a les pièces. Le panneau qui tient celles d'une vanne ne se voit pas, et la
    souris passe au travers ; un bouton qui en est une pièce se clique ; les pièces liées suivent leurs variables, une pièce que rien ne
    lie n'y est pas moins dessinée."""
    items = [
        {"id": "derriere", "kind": "button", "var": "arrêter", "x": 30, "y": 30, "w": 100, "h": 60, "text": "Arrêter"},
        {"id": "poste1", "kind": "panel", "hollow": True, "borderWidth": 0, "x": 20, "y": 20, "w": 300, "h": 200, "links": {"n": "tours", "g": "gain"},
         "from": {"key": "k", "name": "Poste", "w": 300, "h": 200, "values": [{"id": "n", "name": "n", "type": "i32", "role": "indicator"}, {"id": "g", "name": "g", "type": "f64", "role": "control"}],
                  "items": [{"id": "affiche", "kind": "field", "var": "n", "role": "indicator", "x": 150, "y": 10}, {"id": "gain", "kind": "field", "var": "g", "role": "control", "x": 150, "y": 90},
                            {"id": "note", "kind": "label", "x": 0, "y": 180, "text": "Poste"}]}},
        {"id": "poste1_affiche", "kind": "field", "var": "tours", "in": "poste1", "piece": "affiche", "label": "n", "x": 150, "y": 10},
        {"id": "poste1_gain", "kind": "field", "var": "gain", "in": "poste1", "piece": "gain", "label": "g", "x": 150, "y": 90},
        {"id": "poste1_note", "kind": "label", "in": "poste1", "piece": "note", "x": 0, "y": 180, "text": "Poste"},
    ]
    d = vue(projet(str(tmp_path), {"Main": boucle()}, nom="Poste"), {"format": 7, "window": {"w": 500, "h": 380, "stop": "arrêter"}, "items": items}, {})
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "Poste"))
    expect(page.locator(".vue-item")).to_have_count(5)
    recu = {it["id"]: it for it in page.evaluate("fetch('/vue.json' + location.search).then((r) => r.json())")["items"]}
    assert list(recu) == [it["id"] for it in items] and recu["poste1"]["hollow"] and recu["poste1_affiche"]["in"] == "poste1"
    assert not {"from", "links", "piece", "images"} & {cle for it in recu.values() for cle in it}
    expect(element(page, "poste1_affiche").locator("output")).not_to_have_text("0")
    assert element(page, "poste1_affiche").locator(".fe-label").inner_text() == "n"
    # Rien du panneau ne se voit ni ne prend la souris.
    assert page.evaluate("""() => { const p = document.querySelector('#poste1 .fd-panel'); const s = getComputedStyle(p);
        return [s.backgroundColor, s.borderTopWidth, s.boxShadow]; }""") == ["rgba(0, 0, 0, 0)", "0px", "none"]
    gain = element(page, "poste1_gain").locator("input.fe-box")
    gain.fill("7")
    gain.press("Enter")
    voit(i, lambda p: p.valeurs.get("gain") == 7)
    b = box_of(element(page, "derriere"))
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    expect(page.locator("#filaire-etat")).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0
