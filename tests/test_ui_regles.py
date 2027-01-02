"""« Suit une valeur » (« rules » ; après la 0.62), à l'écran : dans la fiche d'un élément, les réglages qui changent avec une variable —
sur une IHM, sur la face-avant d'un VI, dans la page d'un élément à soi, où ils suivent ses valeurs et où « Essayer » les règle à la
main — ; la poignée ronde, qui tourne un texte, un trait, une forme, une image ; et la fenêtre d'un programme, où ils jouent.

Le format, le calcul : tests/test_regles.py ; la fenêtre de bureau : tests/test_vue_bureau_regles.py.

    python3 -m pytest tests/test_ui_regles.py
"""
import math
import os
import re

from playwright.sync_api import expect

from test_core import cli
from test_face_avant import projet
from test_ihm import ZONE, avec_ihm
from test_regles import DEDANS, TYPES, VARIABLES, programme, regle
from test_ui import box_of, browser, open_vi, saved_vi  # noqa: F401
from test_ui_elements_personnels import boite, depose, garde, range_dans, tuile, valide
from test_ui_face_avant import choisit as choisit_face, face, modifier
from test_ui_ihm import voit
from test_ui_vue_dessinee import choisit, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, glisse, par_le_menu, pose, regle as met, sur_le_disque, verifie_le_projet
from test_ui_vue_web import atelier, fenetre, ferme, sans_fenetre  # noqa: F401
from test_variables import var
from test_vue_web import vue

SUIVIES = [*VARIABLES, var("etat", "état", "Marche", "out", "m1")]
FORME = {"id": "vanne", "kind": "shape", "x": 100, "y": 100, "w": 120, "h": 60}
VIDE = {"format": 1, "window": {"w": 640, "h": 480}, "items": []}


def dessine(srv, page, *elements):
    """L'onglet de l'IHM d'un projet qui montre ces éléments."""
    return dessine_dans(srv, page, {**VIDE, "items": list(elements)}, vis={"Main": ([], [], SUIVIES)}, types=TYPES)


def ses_regles(d, nom):
    return next(it for it in sur_le_disque(d)["items"] if it["id"] == nom).get("rules")


def ajoute(page, prefixe="vi"):
    """Une règle de plus : rend son rang."""
    avant = page.locator("#inspector .insp-rule").count()
    fiche(page, f"{prefixe}-rule-add").click()
    expect(page.locator("#inspector .insp-rule")).to_have_count(avant + 1)
    return avant


def tourne(page, boite_, angle, *, maj=False):
    """Prend la poignée ronde de l'élément choisi, et la mène de cet angle autour de son centre. boite_ : sa boîte droite, à l'écran."""
    cx, cy = boite_["x"] + boite_["width"] / 2, boite_["y"] + boite_["height"] / 2
    p = box_of(page.locator(".vue-item.selected .face-grip.turn, .face-item.selected .face-grip.turn"))
    px, py = p["x"] + p["width"] / 2, p["y"] + p["height"] / 2
    page.mouse.move(px, py)
    page.mouse.down()
    depart, loin = math.atan2(px - cx, cy - py), 160

    def jusqu_a(part):
        a = depart + math.radians(angle * part)
        page.mouse.move(cx + loin * math.sin(a), cy - loin * math.cos(a))
    for part in (0.3, 0.7, 1):
        jusqu_a(part)
    if maj:
        page.keyboard.down("Shift")
        jusqu_a(1)
    page.mouse.up()
    if maj:
        page.keyboard.up("Shift")


# --- la fiche ---------------------------------------------------------------------------------------------------------------

def test_les_regles_dans_la_fiche(atelier):
    """« Règle » en ajoute une, qui a déjà de quoi se voir : le fond, selon le premier booléen, vert quand il est vrai. Un booléen, une
    énumération ont une ligne par valeur ; un nombre, un texte, celles qu'on ajoute, rangées dans l'ordre. Changer de variable garde les
    lignes qui en disent encore les valeurs ; changer de réglage, celles qui en disent encore une valeur. La liste ne propose pas un
    tableau. Tout s'annule ; la vue s'enregistre au format 17, et le projet se compile."""
    srv, page, _ = atelier
    d = dessine(srv, page, FORME)
    choisit(page, "vanne")
    n = ajoute(page)
    assert (n, *fiche_lue(page, "vi-rule-key-0", "vi-rule-var-0", "vi-rule-to-0-0", "vi-rule-to-0-1")) == (0, "fill", "ouverte", "", "green")
    assert page.locator("#inspector .insp-rule-at").all_inner_texts() == ["non", "oui"]
    choix = choix_de(page, "vi-rule-var-0")
    assert choix[0] == "(à choisir)" and choix[-1] == "Nouvelle variable…" and "courbe" not in choix and {"ouverte", "position", "nom", "état"} <= set(choix)
    met(page, "vi-rule-to-0-0", "red")
    # Un angle, selon un nombre : deux lignes ; une de plus, qu'on ramène entre elles.
    assert ajoute(page) == 1
    assert fiche_lue(page, "vi-rule-key-1", "vi-rule-var-1", "vi-rule-at-1-0", "vi-rule-to-1-0", "vi-rule-at-1-1", "vi-rule-to-1-1") == ["angle", "position", "0", "0", "100", "90"]
    fiche(page, "vi-rule-more-1").click()
    expect(fiche(page, "vi-rule-at-1-2")).to_have_value("200")
    met(page, "vi-rule-to-1-2", 10)
    met(page, "vi-rule-at-1-2", 50)
    expect(fiche(page, "vi-rule-at-1-1")).to_have_value("50")
    enregistre(page)
    lignes_ = [{"key": "fill", "var": "ouverte", "map": [[False, "red"], [True, "green"]]}, {"key": "angle", "var": "position", "map": [[0, 0], [50, 10], [100, 90]]}]
    assert (sur_le_disque(d)["format"], ses_regles(d, "vanne")) == (17, lignes_)
    # Une autre variable de la même sorte garde ses lignes ; d'une autre, il en faut d'autres.
    met(page, "vi-rule-key-0", "border")
    enregistre(page)
    assert ses_regles(d, "vanne")[0] == {**lignes_[0], "key": "border"}
    met(page, "vi-rule-var-0", "etat")
    expect(page.locator('#inspector [data-key="vi-rule-0"] .insp-rule-at')).to_have_text(["arrêt", "marche", "défaut"])
    met(page, "vi-rule-to-0-2", "red")
    met(page, "vi-rule-var-1", "nom")
    expect(fiche(page, "vi-rule-at-1-0")).to_have_value("")
    enregistre(page)
    assert ses_regles(d, "vanne") == [{"key": "border", "var": "etat", "map": [["m1", "green"], ["m3", "red"]]}, {"key": "angle", "var": "nom", "map": [["", None]]}]
    # Retirées, puis reprises.
    fiche(page, "vi-rule-less-1-0").click()
    expect(page.locator('#inspector [data-key="vi-rule-1"] .insp-zone')).to_have_count(0)
    fiche(page, "vi-rule-del-1").click()
    expect(page.locator("#inspector .insp-rule")).to_have_count(1)
    fiche(page, "vi-rule-del-0").click()
    expect(page.locator("#inspector .insp-rule")).to_have_count(0)
    enregistre(page)
    assert ses_regles(d, "vanne") is None and sur_le_disque(d)["format"] < 17
    page.locator(".vd-sheet").focus()
    for _ in range(3):
        page.keyboard.press("Control+z")
    expect(page.locator("#inspector .insp-rule")).to_have_count(2)
    enregistre(page)
    assert len(ses_regles(d, "vanne")) == 2 and cli("check", d)[0] == 0


def test_une_variable_neuve_ou_perdue(atelier):
    """La liste crée une variable au VI principal, du type qui va au réglage, et la règle la suit, d'un même geste. Une variable
    supprimée ailleurs reste nommée « absente », et l'outil le dit."""
    srv, page, _ = atelier
    d = dessine(srv, page, FORME)
    choisit(page, "vanne")
    ajoute(page)
    fiche(page, "vi-rule-var-0").select_option("+")
    expect(boite(page)).to_be_visible()
    boite(page).locator("input").first.fill("alarme")
    valide(page, "Créer")
    expect(boite(page)).to_have_count(0)
    expect(fiche(page, "vi-rule-var-0").locator("option:checked")).to_have_text("alarme")
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".dot-dirty")).to_have_count(0)
    neuve = next(v for v in saved_vi(srv, "Compteur", "Main")["variables"] if v["name"] == "alarme")
    assert neuve["type"] == "bool" and ses_regles(d, "vanne")[0]["var"] == neuve["id"]
    assert verifie_le_projet(srv) == [] or all(g != "error" for g, _ in verifie_le_projet(srv))
    dessine(srv, page, {**FORME, "rules": [regle("fill", "partie", [True, "green"])]})
    choisit(page, "vanne")
    assert "partie (absente)" in choix_de(page, "vi-rule-var-0")
    assert any(g == "error" and "suit « partie »" in dit for g, dit in verifie_le_projet(srv))


# --- tourner ----------------------------------------------------------------------------------------------------------------

def test_tourner_un_element(atelier):
    """La poignée ronde tourne un élément autour de son centre, de quinze en quinze degrés, au degré près avec Maj ; sa fiche dit l'angle.
    Tourné, il se choisit là où il se voit, s'étire par son bord en gardant l'autre en place, et s'arrête au bord de la fenêtre par ce
    qu'on en voit. Un bouton n'a pas cette poignée."""
    srv, page, _ = atelier
    d = dessine(srv, page, FORME, {"id": "b", "kind": "button", "x": 400, "y": 300, "w": 80})
    choisit(page, "b")
    expect(page.locator(".face-grip.turn:visible")).to_have_count(0)
    choisit(page, "vanne")
    droite = box_of(pose(page, "vanne"))
    tourne(page, droite, 88)
    expect(fiche(page, "vi-angle")).to_have_value("90")
    b = box_of(pose(page, "vanne"))
    assert [round(b[k] - droite[k]) for k in ("x", "y", "width", "height")] == [30, -30, -60, 60]
    # Par son bord, vers le bas : il s'allonge de ce côté.
    p = box_of(page.locator('.vue-item.selected .face-grip[data-grip="e"]'))
    glisse(page, p["x"] + p["width"] / 2, p["y"] + p["height"] / 2, 0, 40)
    b2 = box_of(pose(page, "vanne"))
    assert (round(b2["y"] - b["y"]), round(b2["height"] - b["height"]), round(b2["x"] - b["x"])) == (0, 40, 0)
    # Vers le coin : ce qu'on en voit s'arrête au bord, sa boîte droite est au-delà.
    glisse(page, b2["x"] + 30, b2["y"] + 80, -600, -600)
    b3, feuille = box_of(pose(page, "vanne")), box_of(page.locator(".vd-sheet").first)
    assert (round(b3["x"] - feuille["x"]), round(b3["y"] - feuille["y"])) == (0, 0)
    enregistre(page)
    v = sur_le_disque(d)["items"][0]
    assert (v["angle"], v["x"], v["y"], v["w"], v["h"]) == (90, -50, 50, 160, 60)
    # Au degré près ; et par la fiche, d'où il revient droit.
    met(page, "vi-angle", 0)
    met(page, "vi-x", 200)
    met(page, "vi-y", 200)
    tourne(page, box_of(pose(page, "vanne")), 52, maj=True)
    expect(fiche(page, "vi-angle")).to_have_value("52")
    met(page, "vi-angle", "")
    enregistre(page)
    assert "angle" not in sur_le_disque(d)["items"][0]


# --- un élément à soi -------------------------------------------------------------------------------------------------------

# Une vanne dont le corps et le volet suivent les valeurs.
ANIMEE = {
    "format": "filaire-element", "view": 17, "key": "kanimee", "name": "Vanne animée", "what": "", "w": 120, "h": 100,
    "values": [{"id": "ouverte", "name": "ouverte", "type": "bool", "role": "indicator"}, {"id": "position", "name": "position", "type": "f64", "role": "indicator"}],
    "items": [{"id": "corps", "kind": "shape", "figure": "ellipse", "x": 10, "y": 0, "w": 100, "h": 100, "fill": "#ffffff", "rules": [regle("fill", "ouverte", [False, "red"], [True, "green"])]},
              {"id": "volet", "kind": "line", "x": 20, "y": 40, "w": 80, "thick": 8, "angle": 90, "rules": [regle("angle", "position", [0, 90], [100, 0])]}]}


def ouvre_son_element(page, nom):
    tuile(page, nom).click(button="right")
    page.locator(".menu .menu-item", has_text="Modifier").click()
    expect(page.locator(".tab.active")).to_contain_text(nom)


def test_essayer_un_element(atelier):
    """Dans la page d'un élément à soi, une règle suit une de ses valeurs, et « Essayer » les règle : le canevas montre alors l'élément
    comme la fenêtre d'un programme le montrerait, et son dessin reste tel quel dessous. Un clic sur le canevas, ou « Revenir au
    dessin », y revient. Rien n'en est gardé."""
    srv, page, _ = atelier
    range_dans(srv, ANIMEE)
    dessine(srv, page)
    ouvre_son_element(page, "Vanne animée")
    avant = garde(srv, "Vanne animée")
    expect(page.locator('#inspector [data-key="own-try"]')).to_have_text(re.compile("Essayer"))
    assert page.locator(".vd-tried").count() == 0
    page.locator('#inspector [data-key="own-try-ouverte"] button, #inspector [data-key="own-try-ouverte"] input').first.click()
    essai = page.locator(".vd-tried")
    expect(essai).to_have_count(1)
    volet = page.locator('.vd-trial .vue-item[data-key="volet"]')
    assert "rotate(90deg)" in volet.evaluate("(b) => b.style.transform")
    glissiere = page.locator('#inspector [data-key="own-try-position"] input[type="range"]')
    glissiere.evaluate("(e) => { e.value = 50; e.dispatchEvent(new Event('input', { bubbles: true })); }")
    expect(volet).to_have_attribute("style", re.compile(r"rotate\(45deg\)"))
    assert "rotate(90deg)" in page.locator('.vd-page .vue-item[data-key="volet"]').evaluate("(b) => b.style.transform")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    fiche(page, "own-try-end").click()
    expect(essai).to_have_count(0)
    page.locator('#inspector [data-key="own-try-ouverte"] button, #inspector [data-key="own-try-ouverte"] input').first.click()
    expect(essai).to_have_count(1)
    b = box_of(page.locator('.vd-trial .vue-item[data-key="corps"]'))
    page.mouse.click(b["x"] + 14, b["y"] + b["height"] / 2)
    expect(essai).to_have_count(0)
    assert garde(srv, "Vanne animée") == avant


def test_un_element_pose_suit_ses_variables(atelier):
    """Les règles d'un élément à soi suivent ses valeurs ; posé, elles suivent les variables que sa fiche leur lie. Tant que rien n'est
    lié, la règle d'une pièce nomme la valeur qu'elle attend."""
    srv, page, _ = atelier
    range_dans(srv, ANIMEE)
    d = dessine(srv, page)
    f = box_of(page.locator(".vd-sheet").first)
    depose(page, tuile(page, "Vanne animée"), f["x"] + 200, f["y"] + 200)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(3)
    met(page, "vi-own-ouverte", "ouverte")
    enregistre(page)
    regles = {it.get("piece"): it.get("rules") for it in sur_le_disque(d)["items"]}
    assert regles["corps"] == [{"key": "fill", "value": "ouverte", "var": "ouverte", "map": [[False, "red"], [True, "green"]]}]
    assert "var" not in regles["volet"][0] and regles["volet"][0]["value"] == "position"
    # La fiche d'une pièce : la valeur que rien ne lie est nommée.
    volet = box_of(page.locator('.vd-sheet .vue-item[data-key$="_volet"]'))
    for _ in range(2):
        page.mouse.click(volet["x"] + volet["width"] / 2, volet["y"] + volet["height"] / 2)
        page.wait_for_timeout(400)
    expect(fiche(page, "vi-rule-var-0").locator("option:checked")).to_have_text("« position », à lier")
    assert all(g != "error" for g, _ in verifie_le_projet(srv))


# --- la face-avant d'un VI ----------------------------------------------------------------------------------------------------

def test_sur_la_face_avant(atelier):
    """La fiche d'un élément d'une face-avant a les mêmes règles, qui suivent les variables du VI ; il s'enregistre au format 58. Un
    élément que la feuille range d'office reçoit sa place dès qu'une règle l'en écarte."""
    srv, page, _ = atelier
    projet(srv.workspace, {"Main": programme()}, types=TYPES, nom="Compteur")
    page.reload()
    open_vi(page, "Main", project="Compteur")
    face(page)
    modifier(page)
    choisit_face(page, "ouverte")
    n = ajoute(page, "fa")
    met(page, f"fa-rule-var-{n}", "position")
    met(page, f"fa-rule-key-{n}", "x")
    expect(fiche(page, f"fa-rule-to-{n}-1")).to_have_value("100")
    enregistre(page)
    vi = saved_vi(srv, "Compteur", "Main")
    items = {it.get("var"): it for it in vi["panel"]["items"]}
    assert vi["format"] == 58 and items["ouverte"]["rules"] == [{"key": "x", "var": "position", "map": [[0, 0], [100, 100]]}]
    assert all("x" in it and "y" in it for it in items.values())


# --- l'aperçu ------------------------------------------------------------------------------------------------------------------

def test_dans_l_apercu(atelier):
    """« Aperçu », sans rien compiler : un réglage y suit sa variable dès qu'on la règle, comme dans la fenêtre du programme. Le canevas,
    lui, montre l'élément tel que sa fiche le dit."""
    srv, page, _ = atelier
    volet = {"id": "volet", "kind": "line", "x": 60, "y": 120, "w": 100, "angle": 30, "rules": [regle("angle", "r_position", [0, 0], [100, 90])]}
    reglage = {"id": "reglage", "kind": "slider", "var": "r_position", "x": 20, "y": 20, "w": 200, "min": 0, "max": 100}
    dessine_dans(srv, page, {**VIDE, "items": [reglage, volet]}, vis={"Main": programme()}, types=TYPES)
    page.locator(".vd-bar button", has_text="Aperçu").click()
    cadre = page.frame_locator("iframe").first
    cadre.locator("#reglage input").first.focus()
    page.keyboard.press("End")
    expect(cadre.locator("#volet")).to_have_attribute("style", re.compile(r"rotate\(90deg\)"))
    page.keyboard.press("Home")
    expect(cadre.locator("#volet")).not_to_have_attribute("style", re.compile(r"rotate"))
    page.locator(".vd-bar button", has_text="Dessin").click()
    expect(pose(page, "volet")).to_have_attribute("style", re.compile(r"rotate\(30deg\)"))


# --- la fenêtre du programme ------------------------------------------------------------------------------------------------

# Un élément, par son ID dans une vue ; sur une face-avant, par sa variable ou son décor.
LIT = """() => Object.fromEntries(['vanne', 'volet', 'niveau', 'dit', 'alerte', 'cadran', 'tiroir'].map((nom) => {
    const b = [...document.querySelectorAll('.vue-item, .face-item')].find((x) => x.id === nom || x.dataset.key?.slice(2) === nom);
    return [nom, !b ? null : [b.style.transform, b.offsetLeft, b.offsetTop, b.offsetWidth, b.offsetHeight, getComputedStyle(b).visibility, b.textContent.trim()]];
}))"""


def joue_les_regles(page, i, champ):
    """Ce que montre la fenêtre du programme : au départ, puis « ouverte », « position » à cinquante, le nombre au-dessus de mille."""
    lu = lambda: page.evaluate(LIT)      # noqa: E731
    expect(champ("r_position")).to_be_visible()
    depart = lu()
    assert depart["volet"][0] == "rotate(90deg)" and depart["niveau"][2:5] == [110, 40, 10] and depart["dit"][6] == "à l'arrêt" and depart["alerte"][5] == "hidden", depart
    champ("r_position").fill("50")
    champ("r_position").press("Enter")
    voit(i, lambda p: p.valeurs.get("position") == 50)
    page.wait_for_function("() => [...document.querySelectorAll('.vue-item, .face-item')].some((b) => b.style.transform === 'rotate(45deg)')")
    champ("r_grand").fill("1000")
    champ("r_grand").press("Enter")
    page.wait_for_function("() => [...document.querySelectorAll(`#alerte, [data-key='d:alerte']`)].some((b) => getComputedStyle(b).visibility === 'visible')")
    mi = lu()
    assert mi["volet"][0] == "rotate(45deg)" and mi["niveau"][2:5] == [60, 40, 60] and mi["tiroir"][1] == depart["tiroir"][1] + 100, mi
    return depart, mi


def test_dans_la_fenetre_du_programme(tmp_path, fenetre):
    """Ce que le diagramme met dans une variable change l'élément qui la suit : son angle, sa taille, sa place, son texte, ce qu'on en
    voit. Ce que le diagramme écrit lui-même à un réglage passe devant la règle qui le donne."""
    d = vue(projet(str(tmp_path), {"Main": programme()}, types=TYPES, nom="Regles"), {"format": 17, "window": {"w": 600, "h": 400, "stop": "arrêter"}, "items": DEDANS}, {})
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "Regles"))
    champ = lambda nom: element(page, nom).locator("input").first      # noqa: E731
    joue_les_regles(page, i, champ)
    vanne = element(page, "vanne")
    rouge = vanne.screenshot()
    element(page, "r_ouverte").locator("button, input").first.click()
    voit(i, lambda p: p.valeurs.get("ouverte") is True)
    page.wait_for_timeout(200)
    verte = vanne.screenshot()
    assert rouge != verte
    champ("teinte").fill("blue")
    champ("teinte").press("Enter")
    element(page, "ecrire").locator("button, input").first.click()
    page.wait_for_timeout(300)
    bleue = vanne.screenshot()
    element(page, "r_ouverte").locator("button, input").first.click()
    voit(i, lambda p: p.valeurs.get("ouverte") is False)
    page.wait_for_timeout(300)
    assert bleue != verte and vanne.screenshot() == bleue
    ferme(page)
    assert i.sortie() == 0


def test_la_face_avant_dans_la_fenetre_du_programme(tmp_path, fenetre):
    """De même sur la face-avant du VI principal, quand c'est elle que montre le programme."""
    elements = [{**{k: v for k, v in it.items() if k not in ("id", "kind")}, "style": {"field": "value"}.get(it["kind"], it["kind"])} if "var" in it else
                {**it, "kind": {"label": "text"}.get(it["kind"], it["kind"]), "name": it["id"]} for it in DEDANS if it.get("kind") != "bar"]
    noeuds, fils, variables = programme()
    d = avec_ihm(projet(str(tmp_path), {"Main": (noeuds, fils, variables, elements)}, types=TYPES, nom="Face"), {"on": True, "zone": {**ZONE, "x": 0, "y": 0, "w": 600, "h": 400}, "stop": "arrêter"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "Face"))
    joue_les_regles(page, i, lambda nom: page.locator(f'.face-item[data-key="v:{nom}"] input').first)
    ferme(page)
    assert i.sortie() == 0
