"""Les variables globales du projet sur une IHM, à l'écran. Dans l'éditeur : le clic droit sur la face-avant d'un VI, qui
pose une globale en commande ou en indicateur ; sa fiche — son rôle, son action : un bouton y commute, il ne s'arme pas — ;
« Exécuter ce VI », où la fenêtre règle ce qu'un sous-VI lit et montre ce qu'il écrit ; la commande d'arrêt de l'IHM ; une
globale retirée du projet. L'onglet « IHM » : la section « Variables globales » de sa palette, la fiche d'un élément lié
à une globale, l'onglet « Erreurs ». Dans la fenêtre du programme, jouée par Chromium : la face-avant et la vue dessinée,
qui montrent et règlent des globales ; la page écrite à la main (filaire.js). L'exemple DemoGlobalesIHM ; l'aide.

Ce que le cœur lit, vérifie et génère est dans tests/test_globales_ihm.py.

    python3 -m pytest tests/test_ui_globales_ihm.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_face_avant import projet
from test_globales_ihm import GLOBALES, POSEES, banc, globales
from test_ihm import avec_ihm
from test_ui import activate, app, box_of, browser, open_vi, saved_vi  # noqa: F401
from test_ui_face_avant import face, modifier, regle
from test_ui_structures import save
from test_ui_ihm import voit
from test_ui_vue_dessinee import canevas, choix_de, familles, fiche, fiche_lue, ouvre_la_vue, pose, pourquoi, regle as regle_la_vue
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_web import vue

VIDE = {"format": 2, "window": {"w": 500, "h": 380}, "items": []}


def element(page, gid):
    """L'élément d'une globale sur la face-avant."""
    return page.locator(f'.face-item[data-key="g:{gid}"]')


def lue(page, gid):
    """Ce que montre l'indicateur d'une globale."""
    return element(page, gid).locator("output").first.inner_text()


def ouvre(srv, page, vis, nom="Banc", vi="Main", variables=None, ihm=None):
    """Écrit dans le workspace un projet et ses variables globales, recharge l'éditeur, et ouvre un de ses VI."""
    d = globales(projet(srv.workspace, vis, nom=nom), variables)
    if ihm is not None:
        avec_ihm(d, ihm)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != nom:
        activate(page, nom)
    open_vi(page, vi, project=nom)
    return d


def menu_de_la_feuille(page, x=600, y=300):
    """Le menu de la feuille, ouvert d'un clic droit : ses entrées, et celles de ses deux sous-menus de globales."""
    page.locator(".face-sheet").click(button="right", position={"x": x, "y": y})
    entrees = [t.split("\n")[0] for t in page.locator(".menu > .menu-item").all_inner_texts()]
    sous = {}
    for role in ("indicateur", "commande"):
        ligne = page.locator(".menu > .menu-item.has-sub", has_text=f"Poser une variable globale en {role}")
        if ligne.count():
            ligne.hover()
            expect(page.locator(".menu.sub")).to_be_visible()
            sous[role] = [t.split("\n") for t in page.locator(".menu.sub .menu-item").all_inner_texts()]
    return entrees, sous


def pose_une_globale(page, nom, role, x=600, y=300):
    """Pose une globale par le clic droit sur la feuille, à cet endroit : sa fiche s'ouvre."""
    page.locator(".face-sheet").click(button="right", position={"x": x, "y": y})
    page.locator(".menu > .menu-item.has-sub", has_text=f"Poser une variable globale en {role}").hover()
    page.locator(".menu.sub .menu-item", has_text=nom).click()
    expect(page.locator("#inspector .insp-title")).to_have_text(nom)


def choisit(page, gid, nom):
    """En mode « Modifier », choisit l'élément d'une globale, et attend sa fiche."""
    b = box_of(element(page, gid))
    page.mouse.click(b["x"] + 4, b["y"] + 4)
    expect(element(page, gid)).to_have_class(re.compile(r"\bselected\b"))
    expect(page.locator("#inspector .insp-title")).to_have_text(nom)


def fa(page, cle):
    return page.locator(f'#inspector [data-key="fa-{cle}"]')


# --- la face-avant, dans l'éditeur ----------------------------------------------------------------------------------------------

def test_poser_une_globale_sur_la_face_avant(app):
    """Le clic droit sur la feuille propose de poser une variable globale du projet, en indicateur ou en commande : deux
    sous-menus, où chaque globale dit son type ; une constante n'est que dans le premier. Posée, la globale a son élément là
    où l'on a cliqué, choisi, et sa fiche dit ce qu'elle devient pour tous les VI. Son rôle se change dans la fiche ; celui
    d'une constante ne se choisit pas. Un bouton posé sur une globale commute : sa fiche ne propose pas de l'armer. Une
    globale posée quitte le menu. Le VI s'enregistre au format 45, un élément par globale ; « Retirer de la face-avant »
    l'en ôte."""
    srv, page = app
    ouvre(srv, page, banc())
    face(page)
    expect(page.locator(".face-empty p").first).to_have_text("La face-avant est vide.")
    expect(page.locator(".vd-pal[data-var] .pal-name")).to_have_text([g["name"] for g in GLOBALES])          # la palette les propose aussi (test_ui_volets.py)
    entrees, sous = menu_de_la_feuille(page)
    assert entrees == ["Ajouter un texte", "Ajouter un cadre", "Ajouter un panneau", "Ajouter des onglets",       # un panneau, des onglets : format 48
                       "Ajouter une barre de menus", "Ajouter une fenêtre",                                             # formats 49 et 56
                       "Ajouter un graphe déroulant", "Ajouter un graphe", "Ajouter un graphe de signal", "Ajouter un graphe XY",
                       "Poser une variable globale en indicateur", "Poser une variable globale en commande", "Tout remettre en place"], entrees
    assert sous["indicateur"] == [["consigne", "flottant (DBL)"], ["mesure", "flottant (DBL)"], ["arrêt", "booléen"], ["limite", "constante"], ["tours", "entier (I32)"],
                                  ["titre", "chaîne"]]
    assert sous["commande"] == [g for g in sous["indicateur"] if g[0] != "limite"]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)

    # En commande : là où l'on a cliqué, à la grille ; l'élément est choisi, la face-avant passe en mode « Modifier ».
    pose_une_globale(page, "consigne", "commande", 420, 100)
    expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))
    expect(element(page, "g1")).to_have_class(re.compile(r"\bselected\b"))
    feuille, boite = box_of(page.locator(".face-sheet")), box_of(element(page, "g1"))
    assert (round(boite["x"] - feuille["x"]), round(boite["y"] - feuille["y"])) == (420, 100)
    assert element(page, "g1").locator("input.fe-box").input_value() == "2.5"            # la valeur initiale de la globale
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    expect(fa(page, "global")).to_have_text("Variable globale du projet")
    assert pourquoi(page, "fa-global") == "La fenêtre la règle, et tous les VI du projet lisent ce qu'elle a réglé."
    assert fa(page, "role").input_value() == "control"
    # Son ID est le nom de la globale, qui se change sur la page du projet, pas ici.
    expect(fa(page, "id")).to_have_value("consigne")
    expect(fa(page, "id")).to_be_disabled()
    assert fa(page, "id").evaluate("(e) => e.closest('.insp-field').querySelector('.has-tip').title") == "Le nom de sa variable globale ; il se change dans « Variables globales »."
    # Son rôle se change : la fiche et l'élément suivent.
    regle(page, "role", "indicator")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    assert fa(page, "global").inner_text() == "Variable globale du projet" and pourquoi(page, "fa-global") == "La fenêtre montre ce que les VI du projet y écrivent."
    assert lue(page, "g1") == "2.5"
    regle(page, "role", "control")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")

    # En indicateur ; une constante, qui n'a pas de rôle à choisir.
    pose_une_globale(page, "mesure", "indicateur", 420, 180)
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    pose_une_globale(page, "limite", "indicateur", 420, 260)
    expect(fa(page, "global")).to_have_text("Constante du projet")
    assert pourquoi(page, "fa-global") == "La fenêtre la montre, rien ne la change."
    assert fa(page, "role").count() == 0 and lue(page, "g4") == "10"

    # Un booléen en commande : un bouton d'office — qui commute, et ne s'arme pas — ou un interrupteur.
    pose_une_globale(page, "arrêt", "commande", 420, 340)
    assert [o.get_attribute("value") for o in fa(page, "action").locator("option").all()] == ["switch-press", "switch-release", "switch-hold"]
    assert fa(page, "style").input_value() == "button" and fa(page, "action").input_value() == "switch-release"
    effet, regle_du_bouton = fa(page, "action").get_attribute("title").split("\n")            # ce que dit son « ? »
    assert effet == "Bascule quand on relâche, si le pointeur est encore dessus." and "ne s'arme pas" in regle_du_bouton
    assert fa(page, "action").evaluate("(e) => e.closest('.insp-field').querySelector('.has-tip').title") == effet + "\n" + regle_du_bouton
    regle(page, "style", "switch")
    expect(fa(page, "action")).to_have_value("switch-press")

    # Ce qui est posé quitte le menu.
    _, sous = menu_de_la_feuille(page, 700, 60)
    assert [g[0] for g in sous["indicateur"]] == ["tours", "titre"] and [g[0] for g in sous["commande"]] == ["tours", "titre"]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)

    save(page)
    vi = saved_vi(srv, "Banc", "Main")
    assert vi["format"] == 45
    assert vi["panel"]["items"] == [{"design": "soft", **e} for e in (
        {"global": "g1", "x": 420, "y": 100, "role": "control"}, {"global": "g2", "x": 420, "y": 180}, {"global": "g4", "x": 420, "y": 260},
        {"global": "g3", "x": 420, "y": 340, "role": "control", "style": "switch"})]
    code, out = cli("check", os.path.join(srv.workspace, "Banc"))
    assert code == 0 and "avertissement" not in out, out

    # Le menu d'un élément : « Montrer sur le diagramme » si ce VI y accède (« arrêt », que sa boucle lit), et la page des globales.
    element(page, "g1").click(button="right")
    entrees = page.locator(".menu > .menu-item").all_inner_texts()
    assert "Ouvrir les variables globales" in entrees and "Montrer sur le diagramme" not in entrees and "Retirer de la face-avant" in entrees, entrees
    page.keyboard.press("Escape")
    element(page, "g3").click(button="right")
    assert "Montrer sur le diagramme" in page.locator(".menu > .menu-item").all_inner_texts()
    page.get_by_role("menuitem", name="Retirer de la face-avant").click()
    expect(element(page, "g3")).to_have_count(0)
    save(page)
    assert [i["global"] for i in saved_vi(srv, "Banc", "Main")["panel"]["items"]] == ["g1", "g2", "g4"]
    # La fiche d'un élément mène à la page des globales.
    choisit(page, "g2", "mesure")
    fa(page, "globals").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Banc / Variables globales")


def test_executer_un_vi_qui_montre_des_globales(app):
    """« Exécuter ce VI » : la globale posée en commande part avec la valeur qu'on lui a réglée, comme une entrée du VI ; un
    sous-VI la lit, et écrit une autre globale, que son indicateur montre aussitôt. Réglée pendant que le VI tourne, elle
    change ce que le sous-VI calcule. Un bouton posé sur une globale commute : il reste vrai une fois lu, et la boucle, qui
    lit « arrêt », finit."""
    srv, page = app
    posees = [{"global": "g1", "role": "control", "x": 40, "y": 40}, {"global": "g2", "x": 40, "y": 100}, {"global": "g3", "role": "control", "x": 40, "y": 160},
              {"global": "g4", "x": 40, "y": 220}, {"global": "g5", "x": 40, "y": 280}]
    ouvre(srv, page, banc(posees))
    face(page)
    consigne = element(page, "g1").locator("input.fe-box")
    assert consigne.input_value() == "2.5" and lue(page, "g2") == "0" and lue(page, "g4") == "10"
    consigne.fill("4")
    consigne.press("Enter")
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=120000)
    expect(element(page, "g2").locator("output").first).to_have_text("8")
    expect(element(page, "g5").locator("output").first).not_to_have_text("0")
    # Pendant qu'il tourne : le sous-VI lit le nouveau réglage.
    consigne.fill("6")
    consigne.press("Enter")
    expect(element(page, "g2").locator("output").first).to_have_text("12")
    # Le bouton commute : vrai, et il le reste. La boucle du VI principal le lit, et finit.
    bouton = element(page, "g3").locator("button.fe-key")
    bouton.click()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=30000)
    expect(bouton).to_have_attribute("aria-pressed", "true")
    assert consigne.input_value() == "6" and lue(page, "g2") == "12" and lue(page, "g4") == "10"
    expect(page.locator("#console-out")).to_contain_text("Exécution de face_Main --filaire-face=build/face/face_Main")


def test_l_arret_de_l_ihm_et_la_page_des_globales(app):
    """La commande d'arrêt de l'IHM du programme peut être une globale posée en commande, booléenne. La page « Variables
    globales » dit où chaque globale est montrée : le nom du VI y mène à sa face-avant. Une globale qui a un élément sur une
    face-avant ne se retire pas du projet : on retire d'abord l'élément.
    Un VI dont le fichier montre une globale que le projet n'a plus est corrigé à l'ouverture, et reste à enregistrer."""
    srv, page = app
    posees = [{"global": "g1", "role": "control", "x": 40, "y": 40}, {"global": "g3", "role": "control", "x": 40, "y": 120}, {"global": "g6", "x": 40, "y": 200},
              {"global": "g99", "x": 40, "y": 280}]
    d = ouvre(srv, page, banc(posees))
    # Le fichier nomme une globale qui n'existe pas : son élément est retiré à l'ouverture, et le VI est à enregistrer.
    expect(page.locator(".toast.error").last).to_have_text(
        "« Main » : sa face-avant montrait une variable globale que le projet n'a plus ; son élément a été retiré. Enregistrez pour conserver la correction.")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    face(page)
    page.locator("#face-ihm").check()
    arret = page.locator('#inspector [data-key="ihm-stop"]')
    assert arret.locator("option").all_inner_texts() == ["Tout s'arrête", "« arrêt » à vrai"]
    arret.select_option("g3")
    save(page)
    vi = saved_vi(srv, "Banc", "Main")
    assert vi["format"] == 45 and vi["panel"]["ihm"]["stop"] == "g3" and [i["global"] for i in vi["panel"]["items"]] == ["g1", "g3", "g6"]
    code, out = cli("gen", d)
    assert code == 0 and '    ihm.stop = "g3";' in open(os.path.join(d, "build", "gen", "main.cpp"), encoding="utf-8").read(), out

    # La page des globales : où chacune est lue, écrite, montrée.
    page.locator('.tree-row.globals[data-project="Banc"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Variables globales")
    usage = lambda gid: page.locator(f'#page tbody[data-global="{gid}"] .g-usage')  # noqa: E731
    expect(usage("g6")).to_have_text("sur la face-avant de Main")
    expect(usage("g1")).to_have_text("lue dans Mesurersur la face-avant de Main")
    expect(usage("g4")).to_have_text("pas encore utilisée")
    # « titre » est sur la face-avant de « Main » : elle ne se retire pas.
    page.locator('#page tbody[data-global="g6"] .g-delete').click()
    page.locator(".dialog button", has_text="Supprimer la variable").click()
    expect(page.locator(".toast.error").last).to_have_text("Cette variable globale est encore posée sur la face-avant du VI « Main » : retirez-en d'abord son élément.")
    expect(page.locator('#page tbody[data-global="g6"]')).to_have_count(1)
    # Son nom mène à la face-avant, où l'on retire l'élément ; le VI enregistré, la globale se retire. (Le serveur refuse
    # de même pour un VI enregistré qui la montre : tests/test_globales_ihm.py.)
    usage("g6").locator("button.link", has_text="Main").click()
    expect(page.locator("#face")).to_be_visible()
    element(page, "g6").click(button="right")
    page.get_by_role("menuitem", name="Retirer de la face-avant").click()
    expect(element(page, "g6")).to_have_count(0)
    save(page)
    page.locator('.tree-row.globals[data-project="Banc"]').click()
    expect(usage("g6")).to_have_text("pas encore utilisée")
    page.locator('#page tbody[data-global="g6"] .g-delete').click()
    page.locator(".dialog button", has_text="Supprimer la variable").click()
    expect(page.locator('#page tbody[data-global="g6"]')).to_have_count(0)
    with open(os.path.join(d, "globals.json"), encoding="utf-8") as f:
        assert [g["id"] for g in json.load(f)["variables"]] == ["g1", "g2", "g3", "g4", "g5"]


# --- l'onglet « IHM » ----------------------------------------------------------------------------------------------------------

def dessine_le_banc(srv, page, modele=None, elements=None):
    """Le banc, dont l'IHM est une vue web : l'éditeur rechargé, l'onglet de la vue ouvert. Rend le dossier du projet."""
    d = vue(globales(projet(srv.workspace, banc(elements), nom="Banc")), VIDE if modele is None else modele, {})
    page.reload()
    page.wait_for_selector(".tab.active")
    ouvre_la_vue(page, "Banc")
    return d


def modele_du(d):
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
        return json.load(f)


def test_la_vue_web_lie_des_globales(atelier):
    """La palette de l'onglet « IHM » a une section « Variables globales » : celles du projet dont le type se montre,
    une constante sous son signe. Un clic en pose une, en indicateur ; sa fiche dit ce qu'elle devient pour tous les VI, et
    son rôle s'y choisit — pas celui d'une constante. Un bouton lié à une globale commute : sa fiche ne propose pas de
    l'armer. Un élément sans variable se lie à une globale par sa fiche, et lui donne son rôle ; l'onglet « Erreurs »
    prévient quand la fenêtre règle une globale que le diagramme écrit. La commande d'arrêt de la fenêtre peut être une
    globale. Le modèle enregistré nomme chaque globale par son identifiant."""
    srv, page, _ = atelier
    d = dessine_le_banc(srv, page)
    assert familles(page) == ["Variables du VI", "Variables globales", "Commandes", "Indicateurs", "Décor", "Traits et formes", "Conteneurs", "Écrans et fenêtres"]
    lignes = page.locator(".vd-pal[data-var]").evaluate_all("(l) => l.map((e) => [e.dataset.var, e.querySelector('.pal-name').textContent, e.title.split(' : ')[0]])")
    assert lignes == [["g1", "consigne", "« consigne », variable globale du projet (flottant (DBL))"], ["g2", "mesure", "« mesure », variable globale du projet (flottant (DBL))"],
                      ["g3", "arrêt", "« arrêt », variable globale du projet (booléen)"], ["g4", "limite", "« limite », constante du projet (flottant (DBL))"],
                      ["g5", "tours", "« tours », variable globale du projet (entier (I32))"], ["g6", "titre", "« titre », variable globale du projet (chaîne)"]]

    # D'un clic : un indicateur, que sa fiche change en commande.
    page.locator('.vd-pal[data-var="g1"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    vu = canevas(page)
    assert (vu["titre"], vu["sorte"]) == ("consigne", "Indicateur — flottant (DBL)")
    assert fiche_lue(page, "vi-global", "vi-role") == ["Variable globale du projet", "indicator"] and pourquoi(page, "vi-global") == "La fenêtre montre ce que les VI du projet y écrivent."
    assert choix_de(page, "vi-var") == ["(aucune)", "consigne — DBL, globale", "mesure — DBL, globale", "arrêt — TF, globale", "limite — DBL, constante du projet",
                                        "tours — I32, globale", "titre — abc, globale"]
    regle_la_vue(page, "vi-role", "control")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    assert fiche_lue(page, "vi-global") == ["Variable globale du projet"] and pourquoi(page, "vi-global") == "La fenêtre la règle, et tous les VI du projet lisent ce qu'elle a réglé."
    assert "fe-control" in pose(page, "afficheur1").locator(".fe").get_attribute("class")

    # Une constante : un indicateur, sans rôle à choisir.
    page.locator('.vd-pal[data-var="g4"]').click()
    expect(fiche(page, "vi-id")).to_have_value("afficheur2")
    assert fiche_lue(page, "vi-global", "vi-role") == ["Constante du projet", None] and pourquoi(page, "vi-global") == "La fenêtre la montre, rien ne la change."
    assert pose(page, "afficheur2").locator("output").first.inner_text() == "10"

    # Un booléen : en commande, un bouton — qui commute.
    page.locator('.vd-pal[data-var="g3"]').click()
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    regle_la_vue(page, "vi-role", "control")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — booléen")
    assert fiche_lue(page, "vi-kind", "vi-action") == ["button", "switch-release"]
    assert pourquoi(page, "vi-action").startswith("Bascule quand on relâche, si le pointeur est encore dessus.\nSur une variable globale, un bouton commute et ne s'arme pas")
    assert choix_de(page, "vi-action") == ["Commutation à l'appui", "Commutation au relâchement", "Commutation jusqu'au relâchement"]

    # Un élément sans variable, une commande, lié à « mesure » : la globale prend son rôle — et le diagramme l'écrit.
    page.locator('.vd-pal[data-kind="slider"]').click()
    expect(fiche(page, "vi-id")).to_have_value("glissiere1")
    assert fiche_lue(page, "vi-loose") == ["À lier à une variable"] and pourquoi(page, "vi-loose") == (
        "Il est dessiné, et ne fait rien : liez-le à une variable du VI principal, ou à une variable globale du projet.")
    regle_la_vue(page, "vi-var", "g2")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag")).to_have_count(1)
    assert page.locator(".diag .diag-msg").inner_text() == (
        "L'IHM « principale » règle la variable globale « mesure », une commande, et le diagramme l'écrit (VI « Mesurer ») : une écriture du diagramme remplace ce qu'on "
        "vient de régler dans la fenêtre, et un réglage fait entre une lecture et l'écriture qui la suit se perd. Liez-la en indicateur si seul le diagramme doit l'écrire.")
    regle_la_vue(page, "vi-role", "indicator")
    expect(page.locator(".diag")).to_have_count(0)
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    assert fiche_lue(page, "vi-kind") == ["field"]                       # une glissière ne se lit pas : l'élément devient un afficheur

    # La palette compte les éléments de chaque globale ; la commande d'arrêt est une globale liée en commande.
    comptes = page.locator(".vd-pal[data-var]").evaluate_all("(l) => Object.fromEntries(l.map((e) => [e.dataset.var, e.querySelector('.pal-count')?.textContent ?? '']))")
    assert comptes == {"g1": "1", "g2": "1", "g3": "1", "g4": "1", "g5": "", "g6": ""}
    page.locator(".vd-sheet").click(position={"x": 400, "y": 300})          # un endroit vide : plus rien n'est choisi
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    assert choix_de(page, "vw-stop") == ["Tout s'arrête", "« arrêt » à vrai"]
    regle_la_vue(page, "vw-stop", "g3")
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    modele = modele_du(d)
    assert modele["window"] == {"w": 500, "h": 380, "stop": "g3"}
    assert [(i["id"], i["kind"], i["var"], i.get("role")) for i in modele["items"]] == [
        ("afficheur1", "field", "g1", "control"), ("afficheur2", "field", "g4", None), ("voyant1", "button", "g3", "control"), ("glissiere1", "field", "g2", "indicator")]
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out
    # La page des globales dit que la vue les lie, et y mène.
    page.locator('.tree-row.globals[data-project="Banc"]').click()
    expect(page.locator('#page tbody[data-global="g4"] .g-usage')).to_have_text("dans l'IHM du projet")
    expect(page.locator('#page tbody[data-global="g1"] .g-usage')).to_have_text("lue dans Mesurerdans l'IHM du projet")
    page.locator('#page tbody[data-global="g4"] .g-delete').click()
    page.locator(".dialog button", has_text="Supprimer la variable").click()
    expect(page.locator(".toast.error").last).to_have_text("Cette variable globale est encore liée par l'IHM du projet : retirez-en d'abord ses éléments.")
    page.locator('#page tbody[data-global="g4"] .g-usage button.link').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Banc / IHM")


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

# Une globale booléenne de plus, que personne ne lit : son bouton, réglé pour s'armer, commute.
MARCHE = {"id": "g7", "name": "marche", "type": "bool"}
FACE = POSEES + [{"global": "g7", "role": "control", "x": 200, "y": 160, "action": "latch-release"}]
DESSIN = {"format": 2, "window": {"title": "Banc dessiné", "w": 400, "h": 300, "stop": "arrêt"}, "items": [
    {"id": "consigne", "kind": "slider", "var": "consigne", "role": "control", "x": 20, "y": 20, "w": 200, "max": 10},
    {"id": "saisie", "kind": "field", "var": "g1", "role": "control", "x": 240, "y": 20, "w": 120},
    {"id": "mesure", "kind": "field", "var": "g2", "x": 20, "y": 80},
    {"id": "limite", "kind": "field", "var": "limite", "x": 140, "y": 80},
    {"id": "tours", "kind": "field", "var": "tours", "x": 260, "y": 80},
    {"id": "marche", "kind": "button", "var": "marche", "role": "control", "x": 20, "y": 140, "action": "latch-press", "text": "Marche"},
    {"id": "arret", "kind": "button", "var": "arrêt", "role": "control", "x": 140, "y": 140, "text": "Arrêter"},
    {"id": "courbe", "kind": "chart", "var": "g2", "x": 20, "y": 190, "w": 360, "h": 100, "more": ["tours"]},
]}
# La page écrite à la main : elle montre la mesure, et garde chaque valeur que « tours » a prise.
A_LA_MAIN = {"format": 1, "page": "index.html", "window": {"title": "Banc à la main", "w": 400, "h": 300, "stop": "arrêt"},
             "vars": [{"var": "consigne", "role": "control"}, {"var": "g2"}, {"var": "arrêt", "role": "control"}, {"var": "limite"}, {"var": "tours"}]}
PAGE = """<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Banc</title><script src="filaire.js"></script></head>
<body><p id="mesure"></p>
<script>
  window.tours = [];
  filaire.ecouter('mesure', (v) => { document.getElementById('mesure').textContent = v; });
  filaire.suivre('tours', (v) => tours.push(v));
</script></body>
</html>
"""


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Le banc sous ses trois IHM, compilé une fois : la face-avant du VI principal, une vue dessinée, une page écrite à
    la main."""
    racine = tmp_path_factory.mktemp("globales")
    variables = GLOBALES + [MARCHE]
    projets = (
        ("Face", avec_ihm(globales(projet(racine, banc(FACE), nom="Face"), variables), {"on": True, "title": "Banc d'essai", "zone": {"x": 0, "y": 0, "w": 400, "h": 360}, "stop": "g3"})),
        ("Dessin", vue(globales(projet(racine, banc(), nom="Dessin"), variables), DESSIN, {})),
        ("Page", vue(globales(projet(racine, banc(), nom="Page")), A_LA_MAIN, {"index.html": PAGE})),
    )
    faits = {}
    for nom, d in projets:
        code, out = cli("build", d)
        assert code == 0, out[-3000:]
        faits[nom] = os.path.join(d, "build", "bin", nom)
    return faits


def note_les_reglages(envois):
    """Ce que la page envoie au programme pour régler une commande (/set), dans l'ordre."""
    return lambda page: page.on("request", lambda r: envois.append(json.loads(r.post_data)) if "/set?" in r.url else None)


def au_milieu(page, course, part=0.5):
    """Clique au milieu de la course d'une glissière, ou à cette part de sa longueur."""
    b = box_of(course)
    page.mouse.click(b["x"] + b["width"] * part, b["y"] + b["height"] / 2)


def test_la_face_avant_dans_la_fenetre_du_programme(programmes, fenetre):
    """La fenêtre d'un programme dont la face-avant porte des globales : chacune y a son élément, sous son nom. Les
    indicateurs suivent ce que le sous-VI écrit — il n'a ni entrée ni sortie —, la constante dit sa valeur, la glissière
    règle la consigne qu'il lit. Un bouton posé sur une globale commute, même réglé pour s'armer : la page l'envoie sans
    l'armer, et il reste à vrai jusqu'au clic suivant. Le bouton de la globale d'arrêt finit le diagramme : la fenêtre
    reste sur les résultats."""
    envois = []
    i, page, _ = fenetre(programmes["Face"], largeur=400, hauteur=360, avant=note_les_reglages(envois))
    expect(page).to_have_title("Banc d'essai")
    expect(page.locator(".face-item")).to_have_count(6)
    assert page.evaluate("[...document.querySelectorAll('.face-item')].map((e) => [e.dataset.key, e.querySelector('.fe-label, .fe-key')?.textContent ?? ''])") == [
        ["g:g1", "consigne"], ["g:g2", "mesure"], ["g:g3", "arrêt"], ["g:g4", "limite"], ["g:g5", "tours"], ["g:g7", "marche"]]
    # Il vit : mesure = consigne × 2, et « tours » avance.
    expect(element(page, "g2").locator("output")).to_have_text("5")
    expect(element(page, "g5").locator("output")).not_to_have_text("0")
    assert lue(page, "g4") == "10" and element(page, "g1").locator(".fe-readout").inner_text() == "2.5"
    assert element(page, "g4").evaluate("(e) => e.querySelector('input, button') === null")            # une constante ne se règle pas
    au_milieu(page, element(page, "g1").locator("input.fe-range"))
    expect(element(page, "g1").locator(".fe-readout")).to_have_text("5")
    expect(element(page, "g2").locator("output")).to_have_text("10")
    voit(i, lambda p: p.valeurs.get("g1") == 5 and p.valeurs.get("g2") == 10)
    # Le bouton réglé pour s'armer commute : vrai au premier clic, et il y reste ; faux au second.
    marche = element(page, "g7").locator(".fe-key")
    marche.click()
    expect(marche).to_have_attribute("aria-pressed", "true")
    voit(i, lambda p: p.valeurs.get("g7") is True)
    assert i.tourne(0.3) and i.etat(0, page="")["values"]["g7"] is True
    marche.click()
    expect(marche).to_have_attribute("aria-pressed", "false")
    voit(i, lambda p: p.valeurs.get("g7") is False)
    assert envois == [{"id": "g1", "value": 5, "latch": False, "held": False}, {"id": "g7", "value": True, "latch": False, "held": False},
                      {"id": "g7", "value": False, "latch": False, "held": False}], envois
    # L'arrêt.
    element(page, "g3").locator(".fe-key").click()
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    expect(page).to_have_title("Banc d'essai — terminé")
    assert page.evaluate("[...document.querySelectorAll('.face-item[inert]')].map((e) => e.dataset.key)") == ["g:g1", "g:g3", "g:g7"]
    tours = int(lue(page, "g5"))
    assert tours >= 3 and i.tourne(0.4)
    ferme(page)
    assert i.sortie() == 0 and i.sorties == []


def test_la_vue_dessinee_dans_la_fenetre_du_programme(programmes, fenetre):
    """La fenêtre d'un programme dont la vue dessinée lie des globales : les deux éléments de la consigne la règlent et se
    suivent, le sous-VI la lit ; la mesure qu'il écrit s'affiche, la constante aussi ; le graphe trace la mesure et chaque
    écriture de « tours ». « filaire » dit ce que la vue lie, et que ce sont des globales. Un bouton réglé pour s'armer
    commute. La fenêtre se ferme : la globale d'arrêt passe à vrai, le programme finit."""
    envois = []
    i, page, _ = fenetre(programmes["Dessin"], largeur=400, hauteur=300, avant=note_les_reglages(envois))
    expect(page).to_have_title("Banc dessiné")
    expect(page.locator(".vue-item")).to_have_count(8)
    assert page.evaluate("filaire.pret.then(() => filaire.variables)") == [
        {"nom": "consigne", "id": "g1", "role": "commande", "type": "f64", "globale": True}, {"nom": "mesure", "id": "g2", "role": "indicateur", "type": "f64", "globale": True},
        {"nom": "arrêt", "id": "g3", "role": "commande", "type": "bool", "globale": True}, {"nom": "limite", "id": "g4", "role": "indicateur", "type": "f64", "globale": True},
        {"nom": "tours", "id": "g5", "role": "indicateur", "type": "i32", "globale": True}, {"nom": "marche", "id": "g7", "role": "commande", "type": "bool", "globale": True}]
    piece = lambda nom: page.locator(f"#{nom}.vue-item")  # noqa: E731
    expect(piece("mesure").locator("output")).to_have_text("5")
    expect(piece("tours").locator("output")).not_to_have_text("0")
    assert piece("limite").locator("output").inner_text() == "10" and piece("saisie").locator("input.fe-box").input_value() == "2.5"
    au_milieu(page, piece("consigne").locator("input.fe-range"))
    expect(piece("saisie").locator("input.fe-box")).to_have_value("5")
    expect(piece("mesure").locator("output")).to_have_text("10")
    saisie = piece("saisie").locator("input.fe-box")
    saisie.fill("1,5")
    saisie.press("Enter")
    expect(piece("consigne").locator(".fe-readout")).to_have_text("1.5")
    expect(piece("mesure").locator("output")).to_have_text("3")
    voit(i, lambda p: p.valeurs.get("g1") == 1.5 and p.valeurs.get("g2") == 3)
    # Le graphe : la mesure et les tours, chaque écriture de « tours » à son rang.
    courbe = piece("courbe").locator(".fg")
    page.wait_for_function("Number(document.querySelector('#courbe .fg').dataset.points) >= 40")
    dit = courbe.evaluate("(e) => ({ sorte: e.dataset.kind, courbes: e.dataset.curves, vue: e.dataset.view.split(',').map(Number) })")
    assert dit["sorte"] == "chart" and dit["courbes"] == "2", dit
    assert piece("courbe").locator(".fg-key").all_inner_texts() == ["mesure", "tours"]
    page.wait_for_function("(x) => Number(document.querySelector('#courbe .fg').dataset.view.split(',')[1]) > x", arg=dit["vue"][1])          # elles avancent
    marche = piece("marche").locator(".fe-key")
    marche.click()                                                      # « latch-press » dans le modèle : sur une globale, « switch-press »
    expect(marche).to_have_attribute("aria-pressed", "true")
    voit(i, lambda p: p.valeurs.get("g7") is True)
    assert envois[-1] == {"id": "g7", "value": True, "latch": False, "held": False} and [e["id"] for e in envois] == ["g1", "g1", "g7"], envois
    assert page.evaluate("essai.refus(() => filaire.appuyer('marche'))") == (
        "filaire : « marche » est une variable globale : un bouton ne s'y arme pas, plusieurs VI la lisent. Réglez-la par filaire.ecrire, à vrai puis à faux")
    assert etat_de(page).count() == 0
    ferme(page)
    assert i.sortie() == 0 and i.sorties == []


def test_une_page_ecrite_a_la_main_lit_et_regle_des_globales(programmes, fenetre):
    """La page écrite à la main d'un programme dont la vue nomme des globales (« vars ») : filaire.js les lui donne avec
    leur rôle, et dit que ce sont des globales. Elle règle la consigne, que le sous-VI lit ; elle écoute la mesure qu'il
    écrit, lit la constante, et suit chaque écriture de « tours ». Ce qui se refuse le dit : un indicateur, une constante,
    un bouton qu'on voudrait armer ou tenir. La fenêtre se ferme : la globale d'arrêt passe à vrai, le programme finit."""
    i, page, _ = fenetre(programmes["Page"], largeur=400, hauteur=300)
    lu = page.evaluate("""async () => {
        await filaire.pret;
        await essai.attendre('mesure', 5);
        return { variables: filaire.variables, consigne: filaire.lire('consigne'), parIdentifiant: filaire.lire('g1'), limite: filaire.lire('limite'), arret: filaire.lire('arrêt'),
                 titre: filaire.lire('titre') === undefined };
    }""")
    assert lu == {"consigne": 2.5, "parIdentifiant": 2.5, "limite": 10, "arret": False, "titre": True, "variables": [
        {"nom": "consigne", "id": "g1", "role": "commande", "type": "f64", "globale": True}, {"nom": "mesure", "id": "g2", "role": "indicateur", "type": "f64", "globale": True},
        {"nom": "arrêt", "id": "g3", "role": "commande", "type": "bool", "globale": True}, {"nom": "limite", "id": "g4", "role": "indicateur", "type": "f64", "globale": True},
        {"nom": "tours", "id": "g5", "role": "indicateur", "type": "i32", "globale": True}]}
    regle_ = page.evaluate("""async () => {
        const rendu = await filaire.ecrire('consigne', 4);
        const mesure = await essai.attendre('mesure', 8);
        return { rendu, mesure, affiche: document.getElementById('mesure').textContent };
    }""")
    assert regle_ == {"rendu": 4, "mesure": 8, "affiche": "8"}
    voit(i, lambda p: p.valeurs.get("g1") == 4 and p.valeurs.get("g2") == 8)
    # Chaque écriture de « tours », dans l'ordre, sans en sauter.
    page.wait_for_function("tours.length >= 20")
    suivis = page.evaluate("tours.slice()")
    assert suivis == list(range(suivis[0], suivis[0] + len(suivis))), suivis
    refus = page.evaluate("""async () => {
        const dits = [];
        for (const f of [() => filaire.ecrire('mesure', 1), () => filaire.ecrire('limite', 1), () => filaire.appuyer('arrêt'), () => filaire.tenir('g3'), () => filaire.ecrire('titre', 'x')]) {
            dits.push(await essai.refus(f));
        }
        return dits;
    }""")
    arme = "filaire : « arrêt » est une variable globale : un bouton ne s'y arme pas, plusieurs VI la lisent. Réglez-la par filaire.ecrire, à vrai puis à faux"
    assert refus == ["filaire : « mesure » est un indicateur : le programme l'écrit, la page ne le règle pas",
                     "filaire : « limite » est un indicateur : le programme l'écrit, la page ne le règle pas", arme, arme,
                     "filaire : la vue ne lie pas de variable « titre » (consigne, mesure, arrêt, limite, tours)"]
    assert i.tourne(0.3)                                                # rien de cela n'a arrêté le programme
    ferme(page)
    assert i.sortie() == 0 and i.sorties == []


# --- l'exemple, l'aide -------------------------------------------------------------------------------------------------------------

def test_l_exemple_dans_l_editeur(atelier):
    """L'exemple DemoGlobalesIHM, tel qu'un workspace neuf le reçoit. Sa ligne « IHM » ouvre le canevas : onze éléments
    aux places de son modèle, dont huit liés à des globales ; la palette le dit — le VI principal n'a rien à montrer, chaque
    globale a ses éléments. Rien n'y est à redire, et l'ouvrir ne modifie rien. La face-avant du VI principal montre les
    mêmes globales ; « Exécuter ce VI » lance le banc : la tension suit la consigne, le compte avance, « Arrêter » le finit.
    La page « Variables globales » dit où chacune est montrée."""
    srv, page, _ = atelier
    ouvre_la_vue(page, "DemoGlobalesIHM")
    modele = modele_du(os.path.join(srv.workspace, "DemoGlobalesIHM"))
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(11)
    vu = canevas(page)
    assert {nom: place[:2] for nom, place in vu["places"].items()} == {e["id"]: [e["x"], e["y"]] for e in modele["items"]} and not vu["modifie"]
    assert page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    assert page.locator(".vd-side .vd-note").all_inner_texts() == ["Aucune à montrer."]
    palette = page.locator(".vd-pal[data-var]").evaluate_all("(l) => l.map((e) => [e.dataset.var, e.querySelector('.pal-name').textContent, e.querySelector('.pal-count')?.textContent ?? ''])")
    assert palette == [["g1", "consigne", "2"], ["g2", "tolérance", "1"], ["g3", "tension", "2"], ["g4", "dans la tolérance", "1"], ["g5", "mesures", "1"], ["g6", "arrêter", "1"]]
    assert fiche_lue(page, "vw-title", "vw-stop") == ["Banc de mesure", "g6"]
    assert [[x["severity"], x["message"]] for x in srv.post("/api/check", {"project": "DemoGlobalesIHM", "overrides": {}})[1]["diagnostics"]] == []
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".dock-tabs button", has_text="Erreurs")).to_have_class(re.compile(r"\bactive\b"))
    assert page.locator(".diag").count() == 0
    # La face-avant du VI principal : les mêmes globales, pour le labo.
    activate(page, "DemoGlobalesIHM")
    open_vi(page, "Main", project="DemoGlobalesIHM")
    face(page)
    posees = page.locator(".face-sheet:not(.vd-sheet) .face-item")                          # le canevas de la vue, son onglet caché, est une feuille aussi
    expect(posees).to_have_count(6)
    assert posees.evaluate_all("(l) => l.map((e) => e.dataset.key)") == ["g:g1", "g:g2", "g:g6", "g:g3", "g:g4", "g:g5"]
    assert lue(page, "g2") == "0.20 V" and element(page, "g1").locator(".fe-readout").inner_text() == "5.00 V"
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=120000)
    expect(element(page, "g5").locator("output").first).not_to_have_text("0")
    au_milieu(page, element(page, "g1").locator("input.fe-range"), 0.8)                     # la consigne, de cinq à huit volts
    expect(element(page, "g1").locator(".fe-readout")).to_have_text(re.compile(r"^[78]\.\d\d V$"))
    page.wait_for_function("Number(document.querySelector('.face-item[data-key=\"g:g3\"] .fg').dataset.points) >= 5")
    element(page, "g6").locator("button.fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=30000)
    assert int(lue(page, "g5")) >= 5 and not page.locator(".tab.active .dot-dirty").count()
    # La page des globales : où chacune est montrée.
    page.locator('.tree-row.globals[data-project="DemoGlobalesIHM"]').click()
    expect(page.locator('#page tbody[data-global="g6"] .g-usage')).to_have_text("lue dans Mainsur la face-avant de Maindans l'IHM du projet")
    expect(page.locator('#page tbody[data-global="g2"] .g-usage')).to_have_text("lue dans Jugersur la face-avant de Juger, Maindans l'IHM du projet")


def test_l_aide_parle_des_globales_sur_une_ihm(app):
    """Le sujet « Variables globales » de l'aide dit comment une globale se pose sur une IHM, et ce qui en découle : la
    face-avant, la vue web, la constante, le bouton qui commute, l'avertissement, la suppression refusée, le code écrit à
    la main, l'exemple. Les
    sujets « Face-avant », « IHM du programme » et « Dessiner l'IHM » y renvoient ; la fiche d'une globale posée mène à l'aide de
    la face-avant."""
    srv, page = app
    ouvre(srv, page, banc(POSEES))
    face(page)
    modifier(page)
    choisit(page, "g1", "consigne")
    page.locator("#inspector .insp-title-line .help-q").click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-topic.active")).to_have_attribute("data-topic", "faceavant")
    expect(aide.locator(".help-body")).to_contain_text("« Poser une variable globale en indicateur », « … en commande »")
    assert aide.locator(".help-topic").count() == 62
    for sujet, textes in (("globales", ("Une variable globale se pose aussi sur une IHM", "« Utilisation », sur la page", "Sur une face-avant", "Sur l'IHM du projet", "Une constante sur une IHM",
                                        "il commute, il ne s'arme pas", "l'écriture du diagramme remplace le réglage", "Supprimer une globale posée sur une IHM", "Sans IHM", "Dans un nœud de code",
                                        "flg::consigne.get()", "DemoGlobalesIHM")),
                          ("ihm", ("Une variable globale dans la zone", "Ce peut être une variable globale posée en commande")),
                          ("vueweb", ("Elle se lie aussi aux variables globales du projet", "« Variables globales », dans la palette", "Pas sur une variable globale", "globale: true",
                                      "une variable globale que la fenêtre règle et que le diagramme écrit", "« DemoGlobalesIHM » : une vue qui ne lie que des variables globales"))):
        aide.locator(f'.help-topic[data-topic="{sujet}"]').click()
        expect(aide.locator(".help-topic.active")).to_have_attribute("data-topic", sujet)
        for texte in textes:
            expect(aide.locator(".help-body")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
