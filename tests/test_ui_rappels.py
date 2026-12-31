"""Les VI de rappel de l'IHM, à l'écran (format 50 des VI, format 7 des vues). Dans l'éditeur : le champ « Au changement »
de la fiche d'une commande, sur la face-avant d'un VI et dans la vue web dessinée — les VI qu'il offre, celui qu'il garde
quand le projet ne l'a plus ou qu'il ne convient pas — ; « Nouveau VI… », qui crée un VI avec les entrées que
l'événement remplit ; les menus du clic droit ; renommer et supprimer un VI de rappel ; sa place dans l'arborescence ;
l'onglet « Erreurs », qui mène à l'élément ; la page reprise à la main ; les trois blocs de la famille « IHM » ; l'aide.
Et ce qui tourne : un geste sur la face-avant d'un VI exécuté dans l'éditeur, et dans la fenêtre d'un programme, jouée
par Chromium.

Les VI de rappel d'un geste, un clic, une touche, sont dans tests/test_ui_gestes.py. Ce que le cœur lit, vérifie et génère
est dans tests/test_rappels.py ; la table des commandes et le tour de qui les appelle, dans tests/test_rappels_transport.py.

    python3 -m pytest tests/test_ui_rappels.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from harness import ROOT
from test_classes import membre
from test_core import cli, node, wire
from test_ihm import avec_ihm
from test_rappels import ARRET, CACHEES, FENETRE as IHM, GLISSE, MENU, MONTREES, ONGLETS, PAGES, VU, banc, dessin, execute, inadaptes
from test_structures import struct
from test_surcharge import vi as surcharge
from test_ui import activate, aide, app, box_of, browser, open_vi, place, saved_vi  # noqa: F401
from test_ui_face_avant import execute as execute_le_vi, face, modifier, utiliser
from test_ui_globales_ihm import au_milieu
from test_ui_pose import open_pose, plate, tile
from test_ui_projets import vis_of
from test_ui_proprietes import champ
from test_ui_structures import expect_no_error, save
from test_ui_variables import count_requests, inspector
from test_ui_vue_dessinee import choisit as choisit_dans_la_vue, choisit_aussi, enregistre, fiche, ouvre_la_vue, pose, sur_le_disque
from test_ui_vue_web import fenetre, ferme  # noqa: F401
from test_variables import const, rd, var, wr
from test_vue_tableur import ARBRE as BRANCHES, TYPES
from test_vue_web import vue


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur de lui-même : le programme écrit l'adresse de sa page."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


# --- le projet de ces essais, et sa fiche -----------------------------------------------------------------------------------

NOUVEAU = "Nouveau VI…"
SANS_EFFET = "Un indicateur n'appelle aucun VI : l'utilisateur ne le règle pas."
SANS_VARIABLE = "Lié à aucune variable, cet élément ne règle rien : son VI n'est pas appelé."
SANS_ONGLET = "Aucune variable ne dit l'onglet montré : leur VI n'est pas appelé."
SANS_ARTICLE = "Aucune variable ne reçoit l'article choisi : son VI n'est pas appelé."
RETOMBE = "Vraie quand on relâche ; revient à faux quand le diagramme l'a lue une fois."       # l'armement au relâchement, d'office


def dit_du_bouton(fin):
    """Le « ? » de l'action mécanique d'un bouton armé : quand il retombe, sur sa première ligne ; la règle, sur la suivante."""
    return re.compile("^" + re.escape(RETOMBE + fin) + r"\n\S")


def sans_variable(decor):
    """Une barre de menus, des onglets de face-avant, liés à rien."""
    return {k: v for k, v in decor.items() if k not in ("menuVar", "pageVar")}


def ouvre(srv, page, elements=None, modele=None, principal=execute, ihm=None, **vis):
    """« Banc » dans l'éditeur, son VI « Main » ouvert : sur sa face-avant, d'office, la consigne (une variable globale)
    appelle « Doubler », et la commande « stop », « Quitter » ; « Noter » sert toute commande. modele : une vue web
    dessinée, pour IHM du programme ; ihm : la face-avant, dans une fenêtre."""
    d = banc(srv.workspace, elements, principal=principal, nom="Banc", **vis)
    if modele is not None:
        vue(d, modele, {})
    elif ihm is not None:
        avec_ihm(d, ihm)
    ouvert(page)
    return d


def ouvert(page):
    """Recharge l'éditeur, qui trouve « Banc » dans son workspace : il en fait le projet actif, et ouvre son VI « Main »."""
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != "Banc":
        activate(page, "Banc")
    open_vi(page, "Main", project="Banc")
    count_requests(page)   # après le rechargement de la page


def element(page, cle):
    """Un élément de la feuille, sous sa clé : « v:stop », « g:g1 », « d:d1 »."""
    return page.locator(f'.face-item[data-key="{cle}"]')


def choisit(page, cle, dx=4):
    """En mode « Modifier », choisit un élément d'un clic dans son coin — plus loin pour des onglets, dont le premier est
    là —, et attend sa fiche : celle d'avant est marquée, et doit avoir laissé la place. Une vérification qui revient refait
    la fiche elle aussi, et peut ôter la marque avant le clic : d'où le minuteur de la fin, posé après lui, qui passe après
    celui de sa fiche (comme fiche_refaite, tests/test_ui_vue_dessinee.py)."""
    page.evaluate("() => { for (const e of document.querySelectorAll('#inspector > *')) e.dataset.avant = '1'; }")
    b = box_of(element(page, cle))
    page.mouse.click(b["x"] + dx, b["y"] + 4)
    expect(element(page, cle)).to_have_class(re.compile(r"\bselected\b"))
    expect(page.locator("#inspector > [data-avant]")).to_have_count(0)
    page.evaluate("() => new Promise((fait) => setTimeout(fait, 0))")


def rappel(page, debut="fa"):
    """Ce que la fiche dit du VI de rappel d'un changement, lu en une fois : le VI nommé, ce que la liste offre, la remarque,
    et l'infobulle du bouton qui ouvre le VI ; rien si la fiche n'a pas ce champ."""
    return page.evaluate("""(debut) => {
        const lu = (fin) => document.querySelector(`#inspector [data-key="${debut}-on${fin}"]`);
        return lu('') && { vi: lu('').value, offre: [...lu('').options].map((o) => o.textContent), dit: lu('-none')?.textContent ?? null, ouvre: lu('-open')?.title ?? null }; }""", debut)


def nomme(page, vi, debut="fa"):
    """Donne un VI de rappel à la commande choisie, ou le retire (vi vide), et attend que la fiche le dise."""
    inspector(page, debut + "-on").select_option(vi)
    if vi:
        expect(inspector(page, debut + "-on-open")).to_have_attribute("title", f"Ouvrir « {vi} »")
    else:
        expect(inspector(page, debut + "-on-open")).to_have_count(0)


def onglet(page, nom):
    """L'onglet d'une page du projet : « Main », « Vue web »."""
    return page.locator(f'.tab[title="Banc / {nom}"]')


def arbre(page):
    """Les VI du projet dans l'arborescence : (nom, retrait)."""
    return [ligne for ligne in vis_of(page, "Banc") if ligne[0] != "view"]


def enregistres(srv, vi="Main"):
    """Le VI de rappel de chaque élément du panneau d'un VI, tel que son fichier le garde."""
    return {e.get("global") or e.get("var") or e["id"]: e["on"] for e in saved_vi(srv, "Banc", vi)["panel"]["items"] if "on" in e}


# --- la fiche d'une commande, sur la face-avant -------------------------------------------------------------------------------

def test_le_champ_sur_la_face_avant(app):  # noqa: F811
    """La fiche d'une commande a un champ « Au changement » : un VI du projet, au choix, sauf celui dont c'est la
    face-avant. Le changer se défait et se refait ; le fichier le garde sous « on », au format 50, et ne le garde plus
    quand on le retire. Un indicateur, un décor n'ont pas ce champ. Une commande dont on fait un indicateur garde le nom de
    son VI : la fiche dit qu'il n'est plus appelé, et ne propose plus que de le retirer."""
    srv, page = app
    ouvre(srv, page)
    face(page)
    modifier(page)
    choisit(page, "g:g1")
    assert rappel(page) == {"vi": "Doubler", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": "Ouvrir « Doubler »"}
    with open(os.path.join(ROOT, "resources", "ihm.elements.json"), encoding="utf-8") as f:
        annonce = json.load(f)["events"]["on"]
    assert champ(page, "fa-on") == (annonce["name"], annonce["hint"]) and annonce["name"] == "Au changement"
    nomme(page, "Noter")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    page.locator("#btn-undo").click()
    expect(inspector(page, "fa-on-open")).to_have_attribute("title", "Ouvrir « Doubler »")
    page.locator("#btn-redo").click()
    expect(inspector(page, "fa-on-open")).to_have_attribute("title", "Ouvrir « Noter »")
    save(page)
    assert saved_vi(srv, "Banc", "Main")["format"] == 50 and enregistres(srv) == {"g1": "Noter", "stop": "Quitter"}
    nomme(page, "")
    assert rappel(page) == {"vi": "", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": None}
    save(page)
    assert enregistres(srv) == {"stop": "Quitter"}
    # Un indicateur n'a pas ce champ.
    choisit(page, "g:g2")
    assert inspector(page, "fa-role").input_value() == "indicator" and rappel(page) is None
    # Une commande dont on fait un indicateur.
    choisit(page, "g:g1")
    nomme(page, "Doubler")
    inspector(page, "fa-role").select_option("indicator")
    expect(inspector(page, "fa-on-none")).to_have_text(SANS_EFFET)
    assert rappel(page) == {"vi": "Doubler", "offre": ["(aucun)", "Doubler"], "dit": SANS_EFFET, "ouvre": "Ouvrir « Doubler »"}
    inspector(page, "fa-on").select_option("")
    expect(inspector(page, "fa-on")).to_have_count(0)
    # Un bouton armé qui a un VI de rappel : sa fiche dit qu'il retombe à la fin de ce VI, sans boucle qui le lise.
    choisit(page, "v:stop")
    inspector(page, "fa-style").select_option("button")
    expect(inspector(page, "fa-action")).to_have_attribute("title", dit_du_bouton(" Avec son VI de rappel : à la fin de ce VI."))
    # Le VI de rappel s'ouvre depuis la fiche.
    assert rappel(page)["vi"] == "Quitter"
    inspector(page, "fa-on-open").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Quitter")


def sur_le_diagramme(page, vi="Main"):
    """La fiche du VI, sur son diagramme, rien de choisi."""
    if page.locator("#face").is_visible():
        page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    page.locator("#canvas").click(position={"x": 700, "y": 420})
    expect(page.locator("#inspector .insp-title")).to_have_text(vi)


def test_une_commande_tient_au_vi_par_son_vi_de_rappel(app):  # noqa: F811
    """Un bouton « Quitter » n'a rien à faire sur le diagramme : son VI de rappel suffit à le garder dans le VI. La fiche du
    VI le compte parmi ses entrées, et y mène sur la face-avant ; sa fiche à lui ne propose pas de le montrer sur le
    diagramme. Son VI de rappel retiré, plus rien ne se sert de lui : il quitte le VI, on le dit, et Ctrl+Z le reprend.
    Retiré de la face-avant, il part aussi. Une commande que le diagramme lit reste, elle, et la fiche de cette lecture
    dit quel VI l'IHM appelle."""
    srv, page = app
    ouvre(srv, page, [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler"}, {"var": "stop", "x": 40, "y": 100, "on": "Quitter"}, {"var": "gain", "x": 40, "y": 160, "on": "Doubler"}],
          principal=lambda e: (lambda n, f, v, el: (n + [rd("rg", "gain", 40, 300)], f, v, el))(*execute(e, [var("gain", "gain", "f64", "in", 1)])))
    entrees = page.locator("#inspector .insp-pins", has=page.locator(".insp-sub", has_text="Entrées")).locator("button.insp-pin")
    sur_le_diagramme(page)
    assert [(b.locator(".pin-name").inner_text(), b.get_attribute("title")) for b in entrees.all()] == [
        ("gain", "Montrer cette variable sur le diagramme"), ("stop", "Montrer cette commande sur la face-avant")]
    entrees.last.click()
    expect(page.locator("#face")).to_be_visible()
    expect(element(page, "v:stop")).to_have_class(re.compile(r"\bselected\b"))
    expect(inspector(page, "fa-on")).to_have_value("Quitter")
    expect(inspector(page, "fa-show")).to_have_count(0)
    # Une commande que le diagramme lit n'a rien à craindre : son VI de rappel retiré, elle reste, et l'on ne dit rien.
    choisit(page, "v:gain")
    inspector(page, "fa-on").select_option("")
    expect(page.locator("#inspector button", has_text="Ouvrir «")).to_have_count(0)
    expect(element(page, "v:gain")).to_have_count(1)
    expect(page.locator(".toast.info")).to_have_count(0)
    page.locator("#btn-undo").click()
    choisit(page, "v:gain")
    expect(inspector(page, "fa-on")).to_have_value("Doubler")
    choisit(page, "v:stop")
    # Son VI de rappel retiré : elle quitte le VI.
    inspector(page, "fa-on").select_option("")
    expect(page.locator(".toast.info")).to_have_text("« stop » n'est ni lue par le diagramme, ni reliée à un VI de rappel : elle a quitté le VI (Ctrl+Z pour la reprendre).")
    expect(element(page, "v:stop")).to_have_count(0)
    page.locator("#btn-undo").click()
    expect(element(page, "v:stop")).to_have_count(1)
    save(page)
    assert enregistres(srv) == {"g1": "Doubler", "stop": "Quitter", "gain": "Doubler"}
    # Retirée de la face-avant : de même.
    choisit(page, "v:stop")
    page.keyboard.press("Delete")
    expect(element(page, "v:stop")).to_have_count(0)
    save(page)
    assert [v["name"] for v in saved_vi(srv, "Banc", "Main")["variables"]] == ["gain", "code", "fermée"] and enregistres(srv) == {"g1": "Doubler", "gain": "Doubler"}
    # Une commande que le diagramme lit : la face-avant la retire sans qu'elle quitte le VI, et garde son VI de rappel.
    choisit(page, "v:gain")
    expect(inspector(page, "fa-show")).to_have_attribute("title", "Montrer sur le diagramme")
    inspector(page, "fa-show").click()
    expect(page.locator('.node.k-var.selected[data-id="rg"]')).to_have_count(1)
    acces = page.locator("#inspector .insp-pins", has=page.locator(".insp-sub", has_text="Accès à cette variable")).locator("button.insp-pin")
    expect(acces).to_have_count(2)
    assert [(b.locator(".pin-name").inner_text(), b.locator(".pin-type").inner_text()) for b in acces.all()] == [("Lecture (ce bloc)", "sur la feuille, n° 2"), ("VI de rappel", "« Doubler »")]
    acces.last.click()
    expect(element(page, "v:gain")).to_have_class(re.compile(r"\bselected\b"))
    page.keyboard.press("Delete")
    expect(element(page, "v:gain")).to_have_count(0)
    save(page)
    assert enregistres(srv) == {"g1": "Doubler", "gain": "Doubler"} and [v["name"] for v in saved_vi(srv, "Banc", "Main")["variables"]] == ["gain", "code", "fermée"]
    code, dit = cli("check", os.path.join(srv.workspace, "Banc"))
    assert code == 0 and "avertissement" not in dit, dit


GAIN = {"id": "reglage", "kind": "slider", "var": "gain", "role": "control", "x": 200, "y": 80, "on": "Noter"}                 # sa variable, « v8 », dite par son nom
SEUIL = {"id": "limite", "kind": "slider", "var": "v9", "role": "control", "x": 200, "y": 140}


def barre_lue(elements):
    """« Main », dont le diagramme lit aussi trois variables locales, des textes : celle d'une barre de menus, « choix »,
    celle d'onglets, « onglet », et « autre »."""
    noms = ("choix", "onglet", "autre")
    n, f, v, el = execute(elements, [var(nom, nom, "string", "local", "") for nom in noms])
    return [*n, *(rd("r" + nom, nom, 40, 300 + 60 * k) for k, nom in enumerate(noms))], f, v, el


def test_une_barre_et_des_onglets_d_une_face_avant(app):  # noqa: F811
    """Une barre de menus, des onglets d'une face-avant ont le même champ, sous celui de leur variable : dès que c'est une
    commande, montrée ou non. Tant qu'ils n'en ont pas, rien ; s'ils nomment déjà un VI, la fiche dit qu'il n'est pas
    appelé, et ne propose que de le retirer. « Nouveau VI… » crée le VI du type de leur variable ; le clic droit y mène,
    qu'on se serve de la face-avant ou qu'on la dispose. Un autre décor n'a pas ce champ."""
    srv, page = app
    tous = ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU]
    barre = {k: v for k, v in sans_variable(MENU).items() if k != "on"}
    ouvre(srv, page, [barre, ONGLETS, {"var": "onglet", "role": "control", "x": 240, "y": 60}, {"id": "d3", "kind": "panel", "name": "Panneau1", "x": 20, "y": 220, "w": 200, "h": 100, "text": "Réglages"}], principal=barre_lue)
    face(page)
    modifier(page)
    choisit(page, "d:d3")
    assert rappel(page) is None
    choisit(page, "d:d1")
    assert rappel(page) is None
    inspector(page, "fa-menu-var").select_option("choix")
    expect(inspector(page, "fa-on")).to_have_value("")
    assert rappel(page) == {"vi": "", "offre": tous, "dit": None, "ouvre": None}
    nomme(page, "Noter")
    choisit(page, "d:d2", 190)
    assert rappel(page) == {"vi": "Noter", "offre": tous, "dit": None, "ouvre": "Ouvrir « Noter »"}
    inspector(page, "fa-pages-var").select_option("")
    expect(inspector(page, "fa-on-none")).to_have_text(SANS_ONGLET)
    assert rappel(page) == {"vi": "Noter", "offre": ["(aucun)", "Noter"], "dit": SANS_ONGLET, "ouvre": "Ouvrir « Noter »"}
    inspector(page, "fa-pages-var").select_option("code")                                     # un indicateur : l'utilisateur n'y écrit pas
    expect(inspector(page, "fa-on-none")).to_have_text(SANS_EFFET)
    inspector(page, "fa-pages-var").select_option("onglet")
    expect(inspector(page, "fa-on-none")).to_have_count(0)
    boite = nouveau(page)
    assert boite.locator("input").input_value() == "Au changement d'onglet"
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Au changement d'onglet")
    expect(page.locator(".node.k-var")).to_have_count(4)
    assert [n[1] for n in lectures(page)] == ["string", "string", "string", "i32"]
    onglet(page, "Main").click()
    expect(inspector(page, "fa-on")).to_have_value("Au changement d'onglet")                  # les onglets sont restés choisis
    save(page)
    assert saved_vi(srv, "Banc", "Main")["format"] == 50 and enregistres(srv) == {"d1": "Noter", "d2": "Au changement d'onglet"}
    ligne = "Ouvrir son VI de rappel, « Noter »"
    for mode in (modifier, utiliser):
        mode(page)
        for cle, attendu in (("d:d1", True), ("d:d3", False)):
            element(page, cle).click(button="right", position={"x": 190, "y": 4})
            assert (ligne in lignes(page)) is attendu, (mode.__name__, cle, lignes(page))
            page.keyboard.press("Escape")
    element(page, "d:d1").click(button="right", position={"x": 190, "y": 4})
    page.locator(".menu-item", has_text=ligne).click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Noter")


def test_la_variable_d_une_barre_y_tient_aussi(app):  # noqa: F811
    """Le diagramme n'a pas à lire l'article choisi : le VI de rappel de la barre le reçoit. Il suffit à garder dans le VI la
    variable de la barre, que la feuille ne montre pas ; la fiche du VI mène de l'une à l'autre. Retiré, la variable quitte le
    VI et la barre l'oublie : on le dit, et Ctrl+Z les reprend. Une variable de barre qui en rejoint une autre emmène la
    barre et son VI de rappel : l'autre vient sur la face-avant, sans s'y montrer — en commande, comme elle."""
    srv, page = app
    ouvre(srv, page, [{**MENU, "y": 40}, CACHEES[0]], principal=barre_lue)
    # « choix » prend le nom de « autre », que la face-avant n'a pas : la barre la suit.
    page.locator('.node.k-var[data-id="rchoix"]').click()
    champ_ = inspector(page, "var-name")
    expect(champ_).to_have_value("choix")
    champ_.fill("autre")
    champ_.press("Enter")
    expect(page.locator(".toast.info")).to_have_text("Une variable « autre » existait déjà : « choix » l'a rejointe (Ctrl+Z pour annuler).")
    save(page)
    panneau = lambda: saved_vi(srv, "Banc", "Main")["panel"]["items"]                                      # noqa: E731
    assert panneau() == [{**MENU, "y": 40, "menuVar": "autre"}, {"var": "autre", "role": "control", "hidden": True}], panneau()
    page.locator("#btn-undo").click()
    expect(page.locator('.node.k-var[data-id="rchoix"] .nt-var')).to_have_text("choix")
    # Sa lecture retirée du diagramme, « choix » reste, pour le VI de rappel de la barre.
    page.locator('.node.k-var[data-id="rautre"]').click()
    page.locator('.node.k-var[data-id="rchoix"]').click()
    expect(champ_).to_have_value("choix")
    page.keyboard.press("Delete")
    expect(page.locator('.node.k-var[data-id="rchoix"]')).to_have_count(0)
    sur_le_diagramme(page)
    locales = page.locator("#inspector .insp-pins", has=page.locator(".insp-sub", has_text="Variables locales")).locator("button.insp-pin")
    assert [(b.locator(".pin-name").inner_text(), b.get_attribute("title")) for b in locales.all()] == [
        ("choix", "Montrer cet élément sur la face-avant"), ("onglet", "Montrer cette variable sur le diagramme"), ("autre", "Montrer cette variable sur le diagramme")]
    locales.first.click()
    expect(page.locator("#face")).to_be_visible()
    expect(element(page, "d:d1")).to_have_class(re.compile(r"\bselected\b"))
    expect(inspector(page, "fa-on")).to_have_value("Noter")
    # Son VI de rappel retiré, plus rien ne se sert d'elle.
    inspector(page, "fa-on").select_option("")
    expect(page.locator(".toast.info").last).to_have_text(
        "« choix » n'est ni lue par le diagramme, ni reliée à un VI de rappel : elle a quitté le VI (Ctrl+Z pour la reprendre).")
    expect(inspector(page, "fa-menu-var")).to_have_value("")
    save(page)
    assert panneau() == [{k: v for k, v in {**MENU, "y": 40}.items() if k not in ("menuVar", "on")}], panneau()
    page.locator("#btn-undo").click()
    expect(inspector(page, "fa-menu-var")).to_have_value("choix")
    expect(inspector(page, "fa-on")).to_have_value("Noter")
    save(page)
    assert panneau() == [{**MENU, "y": 40}, CACHEES[0]] and "choix" in [v["name"] for v in saved_vi(srv, "Banc", "Main")["variables"]]


def test_une_commande_de_la_vue_y_tient_de_meme(app):  # noqa: F811
    """Une commande de la vue web tient au VI principal par son VI de rappel, que son élément nomme la variable par son nom
    ou par son identifiant. La fiche du VI y mène, dans l'onglet de la vue ; celle d'un accès dit quel VI chaque IHM appelle.
    C'est la vue telle qu'elle est dans son onglet, modifications comprises, ou telle qu'elle est enregistrée, l'onglet
    fermé. Une variable que la vue ne nomme pas, ou dont l'élément n'a pas de VI de rappel, quitte le VI ; et la vue ne garde
    rien aux autres VI du projet."""
    srv, page = app
    # « reprise » nomme « perdu » : l'identifiant d'une variable passe avant le nom d'une autre.
    commandes = [var("v8", "gain", "f64", "in", 1), var("v9", "seuil", "f64", "in", 1), var("perdu", "repris", "f64", "in", 1), var("v10", "perdu", "f64", "in", 1)]
    ouvre(srv, page, [], modele=dessin([ARRET, GAIN, SEUIL, {**GAIN, "id": "reprise", "var": "perdu", "y": 200}]), principal=lambda e: execute(e, commandes),
          Autre=([], [], [var("stop", "stop", "bool", "in", False)]))

    def touche(vi="Main"):
        """Change la description du VI, l'enregistre, et rend ses variables, sans ses sorties."""
        open_vi(page, vi, project="Banc")
        sur_le_diagramme(page, vi)
        saisie = inspector(page, "desc")
        saisie.fill(saisie.input_value() + "Encore. ")
        saisie.blur()
        save(page)
        return [v["name"] for v in saved_vi(srv, "Banc", vi).get("variables", []) if v["scope"] != "out"]

    # L'onglet de la vue ouvert, puis fermé : ce qu'on y a changé compte dans les deux cas.
    ouvre_la_vue(page, "Banc")
    choisit_dans_la_vue(page, "limite")
    nomme(page, "Doubler", "vi")
    assert touche() == ["stop", "gain", "seuil", "repris"] and touche("Autre") == []
    revient_a_la_vue(page)
    enregistre(page)
    onglet(page, "Vue web").locator(".tab-close").click()
    expect(onglet(page, "Vue web")).to_have_count(0)
    assert touche() == ["stop", "gain", "seuil", "repris"]
    # La fiche du VI y mène.
    entrees = page.locator("#inspector .insp-pins", has=page.locator(".insp-sub", has_text="Entrées")).locator("button.insp-pin")
    assert [(b.locator(".pin-name").inner_text(), b.get_attribute("title")) for b in entrees.all()] == [(nom, "Montrer cette commande sur la vue web") for nom in ("stop", "gain", "seuil", "repris")]
    entrees.nth(1).click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Vue web")
    expect(fiche(page, "vi-id")).to_have_value("reglage")
    # Sans son VI de rappel, dans la vue, plus rien ne se sert de « stop ».
    choisit_dans_la_vue(page, "arret")
    nomme(page, "", "vi")
    assert touche() == ["gain", "seuil", "repris"]
    # Rendu à l'élément, il la garde quand Ctrl+Z la reprend dans le VI.
    revient_a_la_vue(page)
    page.locator("#btn-undo").click()
    expect(inspector(page, "vi-on")).to_have_value("Quitter")
    open_vi(page, "Main", project="Banc")
    page.locator("#btn-undo").click()
    save(page)
    assert "stop" in [v["name"] for v in saved_vi(srv, "Banc", "Main")["variables"]]


def test_les_deux_ihm_d_une_meme_commande(app):  # noqa: F811
    """Une variable du VI principal, réglée sur sa face-avant et sur la vue web : la fiche d'un accès dit le VI de rappel de
    chacune, et mène à l'élément. Donner à cette commande le nom d'une autre l'y joint, mais la vue garde la sienne, qui y a
    son VI de rappel, et on le dit."""
    srv, page = app
    ouvre(srv, page, [{"var": "v8", "x": 40, "y": 40, "on": "Doubler"}, {"var": "v9", "x": 40, "y": 100}], modele=dessin([GAIN]),
          principal=lambda e: (lambda n, f, v, el: (n + [rd("rg", "v8", 40, 300), rd("rs", "v9", 40, 360)], f, v, el))(
              *execute(e, [var("v8", "gain", "f64", "in", 1), var("v9", "seuil", "f64", "in", 1)])))
    acces = page.locator("#inspector .insp-pins", has=page.locator(".insp-sub", has_text="Accès à cette variable")).locator("button.insp-pin")
    lus = lambda: [(b.locator(".pin-name").inner_text(), b.locator(".pin-type").inner_text(), b.get_attribute("title")) for b in acces.all()][1:]  # noqa: E731
    page.locator('.node.k-var[data-id="rg"]').click()
    expect(acces).to_have_count(3)
    assert lus() == [("VI de rappel", "« Doubler »", "Montrer cette commande sur la face-avant"), ("VI de rappel", "« Noter », vue web", "Montrer cette commande sur la vue web")]
    expect(page.locator("#inspector .insp-sub", has_text="Définition")).to_have_text("Définition, commune à ses 3 accès")
    acces.last.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Vue web")
    expect(fiche(page, "vi-id")).to_have_value("reglage")
    open_vi(page, "Main", project="Banc")
    page.locator('.node.k-var[data-id="rg"]').click()
    champ_ = inspector(page, "var-name")
    expect(champ_).to_be_visible()
    champ_.fill("seuil")
    champ_.press("Enter")
    expect(page.locator(".toast.info").last).to_have_text(
        "Une variable « seuil » existait déjà : « gain » l'a rejointe, sauf dans la vue web, où elle a un VI de rappel (Ctrl+Z pour annuler).")
    save(page)
    lu = saved_vi(srv, "Banc", "Main")
    assert [v["name"] for v in lu["variables"]][:2] == ["gain", "seuil"] and enregistres(srv) == {"v9": "Doubler"}
    assert [n["props"]["var"] for n in lu["diagram"]["nodes"] if n["id"] in ("rg", "rs")] == ["v9", "v9"]


def ne_conviennent_pas():
    """Des VI que l'IHM n'appelle pas seule : un VI générique, un VI à entrée répétable, un VI qui lit le lieu de son appel
    — aucun ne convient à aucune commande —, et un VI qui exécute l'IHM, ce que seule la vérification dit."""
    return {"Generique": ([rd("r", "x", 40, 40), wr("w", "y", 200, 40)], [wire(1, ("r", "out"), ("w", "in"))], [var("x", "x", "any", "in"), var("y", "y", "auto", "out")]),
            "Repete": ([], [], [{**var("x", "x", "f64[]", "in"), "repeat": True}]), "Lieu": ([node("l", "callsite", 40, 40)], [], []),
            "Execute": ([node("x", "ihm.run", 40, 40)], [], [])}


def test_ce_que_la_liste_offre(app):  # noqa: F811
    """La liste laisse de côté ce qui ne conviendrait à aucune commande : le VI dont c'est la face-avant, un VI
    générique, à entrée ou à sortie répétable, variadique, qui lit le lieu de son appel ou le texte de ses arguments,
    une surcharge ou la fonction qui en a une, un membre de classe. Le reste, c'est la vérification qui le dit, dans
    l'onglet « Erreurs ». Un élément qui nomme déjà un VI écarté, ou un VI que le projet n'a plus, le garde dans sa
    liste, qui dit pourquoi ; « Ouvrir » n'est offert que s'il existe. Choisir un autre VI l'en sort."""
    srv, page = app
    elements = [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Fantome"}, {"var": "stop", "x": 40, "y": 100, "on": "Generique"}, *MONTREES]
    banc(srv.workspace, elements, nom="Banc", **ne_conviennent_pas(), **inadaptes())
    d = os.path.join(srv.workspace, "Banc")
    for nom in ("Moyenne", "Seule"):                                       # « Moyenne » a sa fonction d'origine, « Seule » non
        surcharge(d, nom + " (2)", ([], [], [var("a", "a", "f64", "in", 0), var("b", "b", "f64", "in", 0)]), overload=nom)
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 2, "types": [{"id": "t1", "kind": "class", "name": "Compteur", "fields": []}]}, f)
    membre(d, "Compteur", "avancer", ([], [], []))
    ouvert(page)
    face(page)
    modifier(page)
    offre = ["(aucun)", "Doubler", "Execute", "Noter", "Quitter"]
    choisit(page, "g:g1")
    assert rappel(page) == {"vi": "Fantome", "offre": offre + ["Fantome (absent du projet)", NOUVEAU], "dit": None, "ouvre": None}
    choisit(page, "v:stop")
    assert rappel(page) == {"vi": "Generique", "offre": offre + ["Generique (ne convient pas)", NOUVEAU], "dit": None, "ouvre": "Ouvrir « Generique »"}
    nomme(page, "Quitter")
    assert rappel(page)["offre"] == offre + [NOUVEAU]
    choisit(page, "g:g1")
    nomme(page, "Execute")
    assert rappel(page) == {"vi": "Execute", "offre": offre + [NOUVEAU], "dit": None, "ouvre": "Ouvrir « Execute »"}
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg")).to_have_text([
        "La variable globale « consigne » nomme le VI de rappel « Execute » : il exécute l'IHM (bloc « Exécuter l'IHM »), et c'est elle qui l'appelle. Dans un VI de rappel, "
        "« Quitter l'IHM » rend la main à celui qui l'exécute."])
    nomme(page, "Doubler")
    expect(page.locator(".diag.error")).to_have_count(0)


def test_un_message_mene_a_l_element(app):  # noqa: F811
    """Dans l'onglet « Erreurs », ce que la vérification dit du VI de rappel d'une commande mène à cette commande : le VI
    s'ouvre, sur sa face-avant, prêt à la disposer, l'élément choisi et sa fiche ouverte ; une barre de menus de même. Ce
    qu'elle dit de la face-avant entière n'y mène pas. L'erreur corrigée dans la fiche, le message s'en va."""
    srv, page = app
    ouvre(srv, page, [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Fantome"}, {"var": "stop", "x": 40, "y": 100, "on": "Quitter"}, {"var": "code", "x": 300, "y": 40, "on": "Noter"},
                      {**sans_variable(MENU), "y": 200}],
          Seul=([], [], [var("stop", "stop", "bool", "in", False)], [{"var": "stop", "x": 40, "y": 40, "on": "Quitter"}]))
    open_vi(page, "Noter", project="Banc")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    messages = page.locator(".diag")
    expect(messages).to_have_count(4)
    dits = {m.locator(".diag-msg").inner_text().split(" : ")[0].split(", ")[0]: m.get_attribute("title") for m in messages.all()}
    mene = "Afficher l'élément concerné, sur la face-avant du VI"
    assert dits == {"La variable globale « consigne » nomme le VI de rappel « Fantome »": mene, "« code » nomme le VI de rappel « Noter »": mene,
                    "Le décor « Menu1 » nomme le VI de rappel « Noter »": mene, "La face-avant a des VI de rappel": "Afficher le bloc concerné"}, dits
    messages.filter(has_text="« Fantome »").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    expect(page.locator("#face")).to_be_visible()
    expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))
    expect(element(page, "g:g1")).to_have_class(re.compile(r"\bselected\b"))
    expect(inspector(page, "fa-on")).to_have_value("Fantome")
    messages.filter(has_text="« code »").click()
    expect(element(page, "v:code")).to_have_class(re.compile(r"\bselected\b"))
    expect(element(page, "g:g1")).not_to_have_class(re.compile(r"\bselected\b"))
    expect(inspector(page, "fa-on-none")).to_have_text(SANS_EFFET)
    inspector(page, "fa-on").select_option("")
    expect(messages).to_have_count(3)
    expect(messages.filter(has_text="« code »")).to_have_count(0)
    messages.filter(has_text="« Menu1 »").click()
    expect(element(page, "d:d1")).to_have_class(re.compile(r"\bselected\b"))
    expect(inspector(page, "fa-on-none")).to_have_text(SANS_ARTICLE)
    inspector(page, "fa-on").select_option("")
    expect(messages).to_have_count(2)


# --- un VI de rappel neuf -----------------------------------------------------------------------------------------------------

def nouveau(page, debut="fa"):
    """« Nouveau VI… », au bas de la liste de la commande choisie : la boîte qui demande son nom."""
    inspector(page, debut + "-on").select_option(label=NOUVEAU)
    boite = page.locator(".dialog")
    expect(boite).to_be_visible()
    return boite


def lectures(page):
    """Les accès du diagramme affiché, de haut en bas : (nom de la variable, type de sa broche, son bord droit)."""
    return page.evaluate("""() => [...document.querySelectorAll('.node.k-var')].map((n) => {
        const broche = document.querySelector(`.pin.out[data-node="${n.dataset.id}"]`), b = broche.querySelector('.dot').getBoundingClientRect();
        return { y: b.y, dit: [n.querySelector('.nt-var').textContent, [...broche.classList].find((c) => c.startsWith('t-')).slice(2), Math.round(b.x)] };
    }).sort((p, q) => p.y - q.y).map((n) => n.dit)""")


def test_un_nouveau_vi_de_rappel(app):  # noqa: F811
    """« Nouveau VI… » propose un nom tiré de celui de la commande, refuse sur place un nom pris ou impossible, et
    ne fait rien si l'on renonce. Validé, il crée le VI, le donne à la commande, et l'ouvre : les quatre entrées que
    l'événement remplit, « valeur » et « valeur d'avant » du type de la commande et dans sa base, chacune lue une fois sur
    le diagramme, alignées à droite. Rien à en redire : le projet se vérifie et se construit. Un nom déjà pris, ou trop
    long, n'est pas proposé ; devant une voyelle, il s'élide."""
    srv, page = app
    elements = [{"global": "g1", "role": "control", "x": 40, "y": 40}, {"var": "niveau", "x": 40, "y": 100}, {"var": "arret", "x": 40, "y": 160}, {"var": "nom", "x": 40, "y": 220},
                {"var": "long", "x": 40, "y": 280}, {"var": "haut", "x": 40, "y": 340}, {"var": "heure", "x": 40, "y": 400}]
    commandes = [{**var("niveau", "niveau", "i32", "in", 31), "base": "hex"}, var("arret", "arrêt", "bool", "in", False), var("nom", "nom : l'usager ?", "string", "in", ""),
                 var("long", "é" * 45, "f64", "in", 0), var("haut", "hauteur", "f64", "in", 0), var("heure", "heure", "f64", "in", 0)]
    lues = [rd(f"r{k}", v["id"], 40, 300 + 60 * k) for k, v in enumerate(commandes)]
    ouvre(srv, page, elements, principal=lambda e: (lambda n, f, v, el: (n + lues, f, v, el))(*execute(e, commandes)))
    face(page)
    modifier(page)
    choisit(page, "g:g1")
    boite = nouveau(page)
    saisie = boite.locator("input")
    assert (boite.locator("h3").inner_text(), boite.locator(".dialog-label span").inner_text(), saisie.input_value(), boite.locator(".btn.primary").inner_text()) == (
        "Nouveau VI de rappel de « consigne »", "Nom du VI", "Au changement de consigne", "Créer le VI")
    for mauvais, dit in (("doubler", "Un VI porte déjà ce nom dans ce projet."), ("a/b", "Caractères interdits : < > : \" / \\ | ? *"), ("", "Saisissez un nom.")):
        saisie.fill(mauvais)
        boite.locator(".btn.primary").click()
        expect(boite.locator(".field-error")).to_have_text(dit)
    page.keyboard.press("Escape")
    expect(page.locator(".dialog")).to_have_count(0)
    assert rappel(page)["vi"] == "" and arbre(page) == [("Main", 0), ("Doubler", 0), ("Noter", 0), ("Quitter", 0)]
    # Validé.
    nouveau(page)
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Au changement de consigne")
    expect(page.locator(".node.k-var")).to_have_count(4)
    vus = lectures(page)
    assert [n[:2] for n in vus] == [["source de l'événement", "string"], ["valeur", "f64"], ["valeur d'avant", "f64"], ["instant (ms)", "i32"]] and len({n[2] for n in vus}) == 1, vus
    assert page.locator("#inspector textarea").input_value() == (
        "VI de rappel : l'IHM l'appelle quand l'utilisateur règle « consigne ». Il reçoit le nom de la commande, sa valeur, celle d'avant le geste, et l'instant du geste.")
    expect_no_error(page)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag")).to_have_count(0)
    # La commande l'a pris.
    open_vi(page, "Main", project="Banc")
    expect(inspector(page, "fa-on")).to_have_value("Au changement de consigne")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    save(page)
    assert enregistres(srv) == {"g1": "Au changement de consigne"}
    boite = nouveau(page)                                                                   # le nom d'office est pris
    assert boite.locator("input").input_value() == ""
    page.keyboard.press("Escape")
    # Un entier montré en hexadécimal : « valeur » l'est aussi, « instant (ms) » non.
    choisit(page, "v:niveau")
    boite = nouveau(page)
    assert boite.locator("input").input_value() == "Au changement de niveau"
    boite.locator("input").fill("Niveau reglé")
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Niveau reglé")
    assert [(v["name"], v["type"], v["scope"], v.get("base")) for v in saved_vi(srv, "Banc", "Niveau reglé")["variables"]] == [
        ("source de l'événement", "string", "in", None), ("valeur", "i32", "in", "hex"), ("valeur d'avant", "i32", "in", "hex"), ("instant (ms)", "i32", "in", None)]
    open_vi(page, "Main", project="Banc")
    # Une voyelle ; un nom qu'un fichier ne peut pas porter ; un nom trop long pour celui d'un VI (96 octets) : rien ; un h aspiré,
    # un h muet.
    for cle, propose in (("v:arret", "Au changement d'arrêt"), ("v:nom", "Au changement de nom l'usager"), ("v:long", ""),
                         ("v:haut", "Au changement de hauteur"), ("v:heure", "Au changement d'heure")):
        choisit(page, cle)
        boite = nouveau(page)
        assert boite.locator("input").input_value() == propose
        page.keyboard.press("Escape")
        expect(page.locator(".dialog")).to_have_count(0)
    save(page)
    d = os.path.join(srv.workspace, "Banc")
    code, dit = cli("check", d)
    assert code == 0 and "avertissement" not in dit, dit
    code, dit = cli("gen", d, "--face", "Main")
    assert code == 0 and "fl_rappels.cpp" in dit, dit


# --- dans la vue web dessinée ---------------------------------------------------------------------------------------------------

SEUL = {"id": "seul", "kind": "field", "x": 20, "y": 140, "on": "Noter"}
TITRE = {"id": "titre", "kind": "label", "x": 20, "y": 200, "text": "Banc"}


def ouvre_la_vue_de(srv, page, elements, **vis):
    """« Banc », dont l'IHM est une vue web dessinée : son onglet est ouvert, et « Main » à côté."""
    d = ouvre(srv, page, [], modele=dessin(elements), **vis)
    ouvre_la_vue(page, "Banc")
    return d


def revient_a_la_vue(page):
    onglet(page, "Vue web").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Vue web")


def nommes(d):
    """Le VI de rappel de chaque élément de la vue, tel que son fichier le garde."""
    return {e["id"]: e["on"] for e in sur_le_disque(d)["items"] if "on" in e}


def test_le_champ_dans_la_vue_web(app):  # noqa: F811
    """La fiche d'un élément de la vue web a le même champ, pour une commande : les VI du projet, sauf le VI principal, d'où
    part le programme. Le changer se défait et se refait ; la vue le garde sous « on », au format 7. Un indicateur, un décor
    n'ont pas ce champ ; un élément lié à aucune variable qui nomme un VI dit qu'il ne l'appelle pas, et ne propose que de
    le retirer. « Nouveau VI… » crée le VI et l'ouvre, du type de la variable que l'élément règle."""
    srv, page = app
    d = ouvre_la_vue_de(srv, page, [GLISSE, ARRET, VU, SEUL, TITRE])
    choisit_dans_la_vue(page, "glisse")
    assert rappel(page, "vi") == {"vi": "Doubler", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": "Ouvrir « Doubler »"}
    nomme(page, "Noter", "vi")
    page.locator("#btn-undo").click()
    expect(inspector(page, "vi-on-open")).to_have_attribute("title", "Ouvrir « Doubler »")
    page.locator("#btn-redo").click()
    expect(inspector(page, "vi-on-open")).to_have_attribute("title", "Ouvrir « Noter »")
    choisit_dans_la_vue(page, "arret")
    expect(inspector(page, "vi-action")).to_have_attribute("title", dit_du_bouton(" Avec son VI de rappel : à la fin de ce VI."))
    nomme(page, "", "vi")
    expect(inspector(page, "vi-action")).to_have_attribute("title", dit_du_bouton(" À lire dans une boucle."))
    assert rappel(page, "vi") == {"vi": "", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": None}
    enregistre(page)
    assert sur_le_disque(d)["format"] == 7 and nommes(d) == {"glisse": "Noter", "seul": "Noter"}
    for nom in ("vu", "titre"):
        choisit_dans_la_vue(page, nom)
        assert rappel(page, "vi") is None, nom
    choisit_dans_la_vue(page, "seul")
    assert rappel(page, "vi") == {"vi": "Noter", "offre": ["(aucun)", "Noter"], "dit": SANS_VARIABLE, "ouvre": "Ouvrir « Noter »"}
    inspector(page, "vi-on").select_option("")
    expect(inspector(page, "vi-on")).to_have_count(0)
    choisit_dans_la_vue(page, "arret")
    boite = nouveau(page, "vi")
    assert boite.locator("input").input_value() == "Au changement de stop"
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Au changement de stop")
    expect(page.locator(".node.k-var")).to_have_count(4)
    assert [n[1] for n in lectures(page)] == ["string", "bool", "bool", "i32"]
    revient_a_la_vue(page)
    expect(inspector(page, "vi-on")).to_have_value("Au changement de stop")                 # l'élément est resté choisi
    enregistre(page)
    assert nommes(d) == {"glisse": "Noter", "arret": "Au changement de stop"}
    # Sans aucun VI de rappel, la vue n'a plus besoin du format 7.
    for nom in ("glisse", "arret"):
        choisit_dans_la_vue(page, nom)
        nomme(page, "", "vi")
    enregistre(page)
    assert sur_le_disque(d)["format"] == 2 and nommes(d) == {}


MENUS = {"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 400, "h": 30,
         "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir"}, {"id": "quitter", "title": "Quitter"}]}]}
FEUILLETS = {"id": "feuillets", "kind": "tabs", "x": 140, "y": 120, "w": 240, "h": 160, "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "reglages", "title": "Réglages"}]}
CHOISIES = [var("choix", "choix", "string", "local", ""), var("v7", "rang", "i32", "local", 0), var("vue", "vue", "string", "local", "")]
EN_COMMANDE = {"choix": "control", "rang": "control", "vue": "indicator"}


def test_une_barre_de_menus_et_des_onglets(app):  # noqa: F811
    """Une barre de menus, des onglets d'une vue ont le même champ, sous celui de leur variable : dès que c'est une
    commande. Tant qu'ils n'en ont pas, rien ; s'ils nomment déjà un VI, la fiche dit qu'il n'est pas appelé, et ne propose
    que de le retirer. « Nouveau VI… » crée le VI du type de leur variable ; le clic droit y mène aussi."""
    srv, page = app
    modele = {**dessin([MENUS, {**FEUILLETS, "var": "v7", "on": "Noter"}, TITRE]), "vars": [{"var": v, "role": r} for v, r in EN_COMMANDE.items()]}
    d = ouvre(srv, page, [], modele=modele, principal=lambda e: execute(e, CHOISIES))
    ouvre_la_vue(page, "Banc")
    choisit_dans_la_vue(page, "menus")
    assert rappel(page, "vi") is None
    fiche(page, "vi-menu-var").select_option("choix")
    expect(inspector(page, "vi-on")).to_have_value("")
    assert rappel(page, "vi") == {"vi": "", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": None}
    nomme(page, "Noter", "vi")
    choisit_dans_la_vue(page, "feuillets")                                                    # sa variable, « rang », dite par son identifiant
    assert rappel(page, "vi") == {"vi": "Noter", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": "Ouvrir « Noter »"}
    fiche(page, "vi-pages-var").select_option("")
    expect(inspector(page, "vi-on-none")).to_have_text(SANS_ONGLET)
    assert rappel(page, "vi") == {"vi": "Noter", "offre": ["(aucun)", "Noter"], "dit": SANS_ONGLET, "ouvre": "Ouvrir « Noter »"}
    fiche(page, "vi-pages-var").select_option("vue")                                          # un indicateur : l'utilisateur n'y écrit pas
    expect(inspector(page, "vi-on-none")).to_have_text(SANS_EFFET)
    fiche(page, "vi-pages-var").select_option("v7")
    expect(inspector(page, "vi-on-none")).to_have_count(0)
    boite = nouveau(page, "vi")
    assert boite.locator("input").input_value() == "Au changement de rang"
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Au changement de rang")
    expect(page.locator(".node.k-var")).to_have_count(4)
    assert [n[1] for n in lectures(page)] == ["string", "i32", "i32", "i32"]
    revient_a_la_vue(page)
    enregistre(page)
    assert nommes(d) == {"menus": "Noter", "feuillets": "Au changement de rang"} and sur_le_disque(d)["format"] == 7
    pose(page, "menus").click(button="right", position={"x": 300, "y": 4})
    page.locator(".menu-item", has_text="Ouvrir son VI de rappel, « Noter »").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Noter")


REGLEES = [var("lignes", "lignes", "Voie[]", "in"), var("branche", "branche", "string", "in", "")]


def test_un_tableur_et_un_arbre(app):  # noqa: F811
    """Un tableur et un arbre d'une vue ont le champ comme toute commande. « Nouveau VI… » crée le VI du type de leur
    variable : pour un tableur, le tableau entier, ici de clusters. La vue garde leur VI au format 8, qui est le leur, et
    l'outil n'y trouve rien à redire."""
    srv, page = app
    tableur = {"id": "voies", "kind": "table", "var": "lignes", "x": 140, "y": 20, "w": 400, "h": 150}
    arbre_ = {"id": "plan", "kind": "tree", "var": "branche", "x": 140, "y": 190, "w": 200, "h": 120, "nodes": BRANCHES}
    d = ouvre(srv, page, [], modele=dessin([tableur, arbre_, ARRET]), principal=lambda e: execute(e, REGLEES), types=TYPES)
    ouvre_la_vue(page, "Banc")
    libre = {"vi": "", "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": None}
    choisit_dans_la_vue(page, "plan")
    assert rappel(page, "vi") == libre
    nomme(page, "Noter", "vi")
    choisit_dans_la_vue(page, "voies")
    assert rappel(page, "vi") == libre
    boite = nouveau(page, "vi")
    assert boite.locator("input").input_value() == "Au changement de lignes"
    page.keyboard.press("Enter")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Au changement de lignes")
    expect(page.locator(".node.k-var")).to_have_count(4)
    assert [n[1] for n in lectures(page)] == ["string", "cluster", "cluster", "i32"]
    save(page)
    assert [v["type"] for v in saved_vi(srv, "Banc", "Au changement de lignes")["variables"]] == ["string", "Voie[]", "Voie[]", "i32"]
    revient_a_la_vue(page)
    expect(inspector(page, "vi-on")).to_have_value("Au changement de lignes")
    enregistre(page)
    assert sur_le_disque(d)["format"] == 8 and nommes(d) == {"voies": "Au changement de lignes", "plan": "Noter", "arret": "Quitter"}
    code, dit = cli("check", d)
    assert code == 0 and "avertissement" not in dit, dit


def test_un_tableur_et_un_arbre_d_une_face_avant(app):  # noqa: F811
    """Sur la face-avant d'un VI de même : la forme d'une commande se change en tableur, en arbre, et son VI de rappel la
    suit. Le VI passe au format 50, qu'aucune des deux formes ne demande."""
    srv, page = app
    d = ouvre(srv, page, [{"var": "lignes", "x": 20, "y": 80, "on": "Noter"}, {"var": "branche", "x": 20, "y": 300, "on": "Quitter"}], principal=lambda e: execute(e, REGLEES), types=TYPES)
    face(page)
    modifier(page)
    for cle, forme, vi in (("v:lignes", "table", "Noter"), ("v:branche", "tree", "Quitter")):
        choisit(page, cle)
        inspector(page, "fa-style").select_option(forme)
        expect(element(page, cle).locator(".fe-table, .fe-tree")).to_have_count(1)
        assert rappel(page) == {"vi": vi, "offre": ["(aucun)", "Doubler", "Noter", "Quitter", NOUVEAU], "dit": None, "ouvre": f"Ouvrir « {vi} »"}
    nomme(page, "Noter")
    save(page)
    ecrit = saved_vi(srv, "Banc", "Main")
    assert ecrit["format"] == 50 and enregistres(srv) == {"lignes": "Noter", "branche": "Noter"}
    assert [(e.get("var"), e.get("style")) for e in ecrit["panel"]["items"]] == [("lignes", "table"), ("branche", "tree")]
    code, dit = cli("check", d)
    assert code == 0 and "avertissement" not in dit, dit
    code, dit = cli("gen", d, "--face", "Main")
    assert code == 0 and "fl_rappels.cpp" in dit, dit


def test_un_message_mene_a_l_element_de_la_vue(app):  # noqa: F811
    """Ce que la vérification dit du VI de rappel d'un élément de la vue mène à cet élément, dans l'onglet « Vue web »."""
    srv, page = app
    ouvre(srv, page, [], modele=dessin([{**GLISSE, "on": "Fantome"}, ARRET, VU]))
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    message = page.locator(".diag.error")
    expect(message.locator(".diag-msg")).to_have_text(
        "La vue web « principale » : l'élément « glisse » (une glissière) nomme le VI de rappel « Fantome », qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche "
        "(« Au changement »), ou retirez-le.")
    message.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Vue web")
    expect(fiche(page, "vi-id")).to_have_value("glisse")
    dit = rappel(page, "vi")
    assert dit["offre"][-2:] == ["Fantome (absent du projet)", NOUVEAU] and dit["ouvre"] is None, dit
    nomme(page, "Doubler", "vi")
    expect(page.locator(".diag")).to_have_count(0)


def lignes(page):
    """Les lignes du menu ouvert."""
    return [t.split("\n")[0] for t in page.locator(".menu > .menu-item").all_inner_texts()]


def test_le_clic_droit_ouvre_le_vi_de_rappel(app):  # noqa: F811
    """Le clic droit sur une commande propose d'ouvrir son VI de rappel : sur la face-avant, qu'on s'en serve ou qu'on la
    dispose, et dans la vue web. Pas sur un élément qui n'en a pas, ou dont le VI n'est plus dans le projet, ni sur
    plusieurs éléments choisis ensemble."""
    srv, page = app
    ouvre_la_vue_de(srv, page, [GLISSE, {**ARRET, "on": "Fantome"}, VU])
    ligne = "Ouvrir son VI de rappel, « Doubler »"
    for nom, attendu in (("glisse", 1), ("arret", 0), ("vu", 0)):
        pose(page, nom).click(button="right", position={"x": 4, "y": 4})
        assert sum(x.startswith("Ouvrir son VI de rappel") for x in lignes(page)) == attendu, (nom, lignes(page))
        if attendu:
            assert ligne in lignes(page)
        page.keyboard.press("Escape")
    # Plusieurs éléments choisis : ce que le menu propose vaut pour tous, cette ligne n'y est plus.
    choisit_dans_la_vue(page, "glisse")
    choisit_aussi(page, "arret")
    pose(page, "glisse").click(button="right", position={"x": 4, "y": 4})
    assert "Dupliquer" in lignes(page) and ligne not in lignes(page), lignes(page)
    page.keyboard.press("Escape")
    choisit_dans_la_vue(page, "vu")
    pose(page, "glisse").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu-item", has_text=ligne).click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Doubler")
    # Sur la face-avant.
    ouvre(srv, page, [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler"}, {"var": "stop", "x": 40, "y": 100}])
    face(page)
    for geste in (lambda: None, lambda: modifier(page)):
        geste()
        for cle, attendu in (("g:g1", True), ("v:stop", False)):
            element(page, cle).click(button="right", position={"x": 4, "y": 4})
            assert (ligne in lignes(page)) is attendu, (cle, lignes(page))
            page.keyboard.press("Escape")
    element(page, "g:g1").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu-item", has_text=ligne).click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Doubler")


# --- renommer, supprimer un VI de rappel ; sa place dans l'arborescence --------------------------------------------------------

def menu_du_vi(page, vi, ligne):
    """Le clic droit sur un VI de l'arborescence, et la ligne qu'on y prend."""
    page.locator(f'.tree-row.vi[data-project="Banc"][data-vi="{vi}"]').first.click(button="right")
    page.locator(".menu-item", has_text=ligne).click()
    expect(page.locator(".dialog")).to_be_visible()


def test_renommer_et_supprimer_un_vi_de_rappel(app):  # noqa: F811
    """Renommer un VI de rappel, l'onglet de la vue et celui du VI principal ouverts et modifiés : ce qu'on y avait changé
    est enregistré d'abord, puis les deux suivent le nouveau nom, sans conflit au prochain enregistrement. Le supprimer
    prévient que des commandes le nomment, puis l'onglet « Erreurs » dit lesquelles."""
    srv, page = app
    d = ouvre(srv, page, [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Noter"}, {"var": "stop", "x": 40, "y": 100, "on": "Quitter"}],
              modele=dessin([{**GLISSE, "on": "Noter"}, ARRET, VU]))
    face(page)
    modifier(page)
    choisit(page, "v:stop")
    nomme(page, "Noter")
    ouvre_la_vue(page, "Banc")
    choisit_dans_la_vue(page, "arret")
    nomme(page, "Noter", "vi")
    menu_du_vi(page, "Noter", "Renommer")
    page.locator(".dialog input").fill("Journal")
    page.keyboard.press("Enter")
    expect(page.locator(".dialog")).to_have_count(0)
    expect(inspector(page, "vi-on")).to_have_value("Journal")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert nommes(d) == {"glisse": "Journal", "arret": "Journal"} and enregistres(srv) == {"g1": "Journal", "stop": "Journal"}
    nomme(page, "Quitter", "vi")
    enregistre(page)                                                                        # le modèle relu est celui du disque : pas de conflit
    assert nommes(d) == {"glisse": "Journal", "arret": "Quitter"}
    # La face-avant est restée ouverte, en « Modifier », et l'élément choisi.
    onglet(page, "Main").click()
    expect(element(page, "v:stop")).to_have_class(re.compile(r"\bselected\b"))
    choisit(page, "v:stop")
    assert rappel(page) == {"vi": "Journal", "offre": ["(aucun)", "Doubler", "Journal", "Quitter", NOUVEAU], "dit": None, "ouvre": "Ouvrir « Journal »"}
    nomme(page, "Quitter")
    save(page)
    # Supprimé : rien n'est retiré des commandes.
    menu_du_vi(page, "Journal", "Supprimer")
    assert page.locator(".dialog-text").inner_text() == (
        "Son fichier est déplacé dans la corbeille du workspace (le dossier « .corbeille »). Les VI qui l'appellent comme sous-VI signaleront une erreur, et les commandes d'une IHM "
        "dont il est le VI de rappel aussi.")
    page.locator(".dialog button[type=submit]").click()
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    absent = " nomme le VI de rappel « Journal », qui n'existe pas dans le projet. Choisissez-en un autre dans sa fiche (« Au changement »), ou retirez-le."
    expect(page.locator(".diag.error .diag-msg")).to_have_text(
        ["La variable globale « consigne »" + absent, "La vue web « principale » : l'élément « glisse » (une glissière)" + absent])
    choisit(page, "g:g1")
    assert rappel(page)["offre"][-2:] == ["Journal (absent du projet)", NOUVEAU]


def test_l_arborescence_range_les_vi_de_rappel(app):  # noqa: F811
    """Un VI de rappel se range sous le VI dont l'IHM l'appelle : celle de sa face-avant et, pour le VI principal, la vue web
    du projet. Son infobulle le dit ; un VI que le diagramme appelle aussi reste un sous-VI. L'arborescence suit ce qu'on
    change dans un onglet, avant même de l'enregistrer. Un élément retiré de la face-avant n'appelle rien."""
    srv, page = app
    titre = lambda vi: page.locator(f'.tree-row.vi[data-project="Banc"][data-vi="{vi}"]').first.get_attribute("title")  # noqa: E731
    d = ouvre(srv, page, [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Noter"}, {"var": "gain", "hidden": True, "on": "Seul"}, {"var": "stop", "x": 40, "y": 100, "on": "Arreter"}],
              modele=dessin([GLISSE, VU]),
              principal=lambda e: (lambda n, f, v, el: (n + [rd("rg", "gain", 40, 300), node("s", "subvi", 40, 400, vi="Noter")], f, v, el))(*execute(e, [var("gain", "gain", "f64", "in", 1)])),
              Seul=([], [], []), Arreter=([], [], []))
    range_ = [("Main", 0), ("Arreter", 1), ("Doubler", 1), ("Noter", 1), ("Quitter", 0), ("Seul", 0)]
    assert arbre(page) == range_
    assert titre("Doubler") == ("VI de rappel : l'IHM de « Main » l'appelle quand l'utilisateur règle une commande. Glissez-le sur un diagramme pour l'appeler aussi de là.")
    assert titre("Noter") == "Sous-VI appelé par « Main ». Glissez-le sur un diagramme pour l'appeler ailleurs."
    # Sans aucun onglet ouvert, d'après les fichiers.
    onglet(page, "Main").locator(".tab-close").click()
    expect(onglet(page, "Main")).to_have_count(0)
    assert arbre(page) == range_ and titre("Noter").startswith("Sous-VI") and titre("Doubler").startswith("VI de rappel")
    # Dans les onglets, avant d'enregistrer : la vue, puis la face-avant.
    ouvre_la_vue(page, "Banc")
    choisit_dans_la_vue(page, "glisse")
    nomme(page, "Quitter", "vi")
    expect(page.locator('.tree-row.vi[data-vi="Quitter"][data-depth="1"]')).to_have_count(1)
    assert arbre(page) == [("Main", 0), ("Arreter", 1), ("Noter", 1), ("Quitter", 1), ("Doubler", 0), ("Seul", 0)]
    open_vi(page, "Main", project="Banc")
    face(page)
    page.locator("#face-edit").click()
    choisit(page, "g:g1")
    nomme(page, "Seul")
    expect(page.locator('.tree-row.vi[data-vi="Seul"][data-depth="1"]')).to_have_count(1)
    assert arbre(page) == [("Main", 0), ("Arreter", 1), ("Noter", 1), ("Quitter", 1), ("Seul", 1), ("Doubler", 0)]
    assert sur_le_disque(d)["items"][0]["on"] == "Doubler"                                   # rien n'est enregistré
    # Enregistrés, puis fermés : ce qu'ils appelaient reste rangé, un sous-VI retiré du diagramme n'y est plus.
    page.keyboard.press("Control+e")
    page.locator('.node[data-id="s"]').click()
    page.keyboard.press("Delete")
    ensuite = [("Main", 0), ("Arreter", 1), ("Quitter", 1), ("Seul", 1), ("Doubler", 0), ("Noter", 0)]
    expect(page.locator('.tree-row.vi[data-vi="Noter"][data-depth="0"]')).to_have_count(1)
    assert arbre(page) == ensuite
    for nom in ("Main", "Vue web"):
        onglet(page, nom).click()
        enregistre(page)
        onglet(page, nom).locator(".tab-close").click()
        expect(onglet(page, nom)).to_have_count(0)
    assert arbre(page) == ensuite


def test_une_variable_qui_en_rejoint_une_autre(app):  # noqa: F811
    """Donner à une commande le nom d'une autre l'y joint : ses accès, et son VI de rappel si l'autre est une commande que
    la face-avant donne à régler et qui n'en a pas. Sinon il se perd, et on le dit. La première quitte le VI, son élément
    avec elle."""
    srv, page = app
    commandes = [*(var(nom, nom, "f64", "in", 0) for nom in "abcef"), var("d", "d", "f64", "out", 0)]
    elements = [{"var": "a", "x": 40, "y": 40, "on": "Doubler"}, {"var": "b", "x": 40, "y": 100}, {"var": "c", "x": 40, "y": 160, "on": "Noter"}, {"var": "d", "x": 300, "y": 160},
                {"var": "e", "hidden": True}, {"var": "f", "x": 40, "y": 220, "on": "Doubler"}, {"global": "g1", "role": "control", "x": 300, "y": 220},
                {"global": "g2", "x": 300, "y": 280}]
    acces = [*(rd("r" + nom, nom, 40, 300 + 60 * k) for k, nom in enumerate("abcef")), wr("wd", "d", 400, 420)]

    def renomme(ancien, nom):
        """Choisit l'accès de cette variable, et la renomme. Celui de « d » est choisi d'abord : deux clics de suite sur le
        même accès, à moins de 400 ms, sont un double-clic, qui ouvre la liste des variables par-dessus la fiche."""
        page.locator('.node.k-var[data-id="wd"]').click()
        page.locator(f'.node.k-var[data-id="r{ancien}"]').click()
        champ_ = inspector(page, "var-name")
        expect(champ_).to_have_value(ancien)
        champ_.fill(nom)
        champ_.press("Enter")

    ouvre(srv, page, elements, principal=lambda e: (lambda n, f, v, el: (n + acces, f, v, el))(*execute(e, commandes)))
    renomme("a", "b")
    expect(page.locator(".toast.info").last).to_have_text("Une variable « b » existait déjà : « a » l'a rejointe (Ctrl+Z pour annuler).")
    save(page)
    autres = {"c": "Noter", "f": "Doubler"}
    assert enregistres(srv) == {"b": "Doubler", **autres} and "a" not in [v["name"] for v in saved_vi(srv, "Banc", "Main")["variables"]]
    # Celle qu'on rejoint a déjà le sien ; ou c'est un indicateur ; ou une commande retirée de la face-avant ; ou une globale
    # que cette face-avant ne montre pas, ou qu'elle montre sans la donner à régler. Il se perd.
    perdu = ", sans son VI de rappel, « Doubler »"
    cas = [(nom, perdu, autres) for nom in ("c", "d", "e", "mode", "double")]
    # Une globale que la face-avant donne à régler le prend ; une commande qui nomme déjà le même VI le garde.
    for nom, dit, ensuite in (*cas, ("consigne", "", {"g1": "Doubler", **autres}), ("f", "", autres)):
        renomme("b", nom)
        expect(page.locator(".toast.info").last).to_have_text(
            f"{'La variable globale' if len(nom) > 1 else 'Une variable'} « {nom} » existait déjà : « b » l'a rejointe{dit} (Ctrl+Z pour annuler).")
        save(page)
        assert enregistres(srv) == ensuite, nom
        page.locator("#btn-undo").click()
        save(page)
        assert enregistres(srv) == {"b": "Doubler", **autres}, nom


def test_la_page_reprise_a_la_main(app):  # noqa: F811
    """« Reprendre la page à la main… » prévient que la page n'appellera aucun VI de rappel, et combien d'éléments en ont un.
    La page écrite, l'onglet « Erreurs » le redit, et l'arborescence ne range plus ces VI sous le VI principal."""
    srv, page = app
    d = ouvre_la_vue_de(srv, page, [GLISSE, ARRET, VU])
    assert arbre(page) == [("Main", 0), ("Doubler", 1), ("Quitter", 1), ("Noter", 0)]
    inspector(page, "vw-take").click()
    expect(page.locator(".dialog-text")).to_contain_text("2 éléments ont un VI de rappel : une page écrite à la main n'en appelle aucun.")
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".toast.info").last).to_contain_text("La page est écrite")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.warning .diag-msg")).to_have_text([
        "La vue web « principale » est écrite à la main : les VI de rappel de ses éléments (« on ») ne sont pas appelés. Ils le sont dans une vue dessinée."])
    assert arbre(page) == [("Main", 0), ("Doubler", 0), ("Noter", 0), ("Quitter", 0)]
    enregistre(page)
    assert sur_le_disque(d)["page"] == "index.html" and nommes(d) == {"glisse": "Doubler", "arret": "Quitter"}        # le dessin est gardé, ses VI aussi
    page.reload()
    page.wait_for_selector(".tab.active")
    expect(page.locator('.tree-row.vi[data-project="Banc"][data-vi="Doubler"]')).to_have_attribute("data-depth", "0")


# --- les trois blocs, l'aide ----------------------------------------------------------------------------------------------------

def test_les_trois_blocs_et_l_aide(app):  # noqa: F811
    """« Exécuter l'IHM », « Traiter les événements » et « Quitter l'IHM » sont dans la famille « IHM », sous « VI de
    rappel », après les deux nœuds d'un élément et les popups ; la recherche les trouve par ce mot, par « callback », et par le nom de
    leur fonction de LabWindows/CVI. Leur « ? » ouvre l'aide « VI de rappel d'un élément de l'IHM »."""
    srv, page = app
    ouvre(srv, page, [{"global": "g1", "role": "control", "x": 40, "y": 40, "on": "Doubler"}])
    open_pose(page)
    tile(page, "IHM").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("IHM")
    expect(plate(page).locator(".pose-head")).to_have_text(["Popup", "VI de rappel"])
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert noms[:3] == ["Propriétés d'un élément", "Méthode d'un élément", "Popup"] and noms[-3:] == ["Exécuter l'IHM", "Traiter les événements", "Quitter l'IHM"], noms
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    # Dans la palette de gauche, la famille « IHM » suit la console, d'un seul tenant.
    familles = page.locator("#palette .sec-name").all_inner_texts()
    rang = familles.index("Console")
    assert familles[rang:rang + 3] == ["Console", "IHM", "Système"] and familles.count("IHM") == 1, familles
    trois = ["Exécuter l'IHM", "Traiter les événements", "Quitter l'IHM"]
    for mot, blocs in (("vi de rappel", trois), ("callback", trois), ("RunUserInterface", trois[:1]), ("ProcessSystemEvents", trois[1:2]), ("QuitUserInterface", trois[2:])):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item .pal-name").last).to_have_text(blocs[-1])
        trouves = page.locator(".pal-item .pal-name").all_inner_texts()
        assert [n for n in trouves if n in trois] == blocs and set(trouves) <= {*blocs, "Structure d'événements"}, (mot, trouves)
    page.locator("#palette-search").fill("")
    place(page, "Quitter l'IHM", 500, 420)
    expect(page.locator("#inspector .insp-title")).to_have_text("Quitter l'IHM")
    aide(page, "rappels", "Un VI de rappel est un VI du projet que l'IHM appelle elle-même, chaque fois que l'utilisateur règle une commande")
    # Le sujet, dans la fenêtre d'aide.
    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="rappels"]').click()
    fenetre_ = page.locator(".help-window")
    expect(fenetre_.locator(".help-title")).to_have_text("VI de rappel d'un élément de l'IHM")
    for texte in ("LabWindows/CVI", "« Au changement », dans la fiche d'une commande", "source de l'événement", "fl_rappels.cpp", "sert au VI comme par un accès"):
        expect(fenetre_.locator(".help-body")).to_contain_text(texte)
    page.keyboard.press("Escape")


# --- ce qui tourne : un geste appelle le VI -------------------------------------------------------------------------------------

# Un VI de rappel qui dure : il attend que « mode » vaille 1, puis compte un geste.
TENIR = ([rd("rm", "g8", 40, 40), const("c1", "i32", 1, 40, 100), node("eq", "cmp.eq", 200, 40), const("p", "i32", 5, 40, 160), node("at", "time.wait", 200, 160)],
         [wire(1, ("rm", "out"), ("eq", "x")), wire(2, ("c1", "out"), ("eq", "y")), wire(3, ("eq", "out"), ("L", "stop")), wire(4, ("p", "out"), ("at", "ms"))])
COMPTER = ([rd("rg", "g4", 40, 40), node("inc", "num.inc", 200, 40), wr("wg", "g4", 340, 44)], [wire(5, ("rg", "out"), ("inc", "x")), wire(6, ("inc", "out"), ("wg", "in"))])


def tenir():
    boucle = {"id": "L", "type": "while", "x": 20, "y": 20, "w": 400, "h": 240, "tunnels": [], "frames": [{"nodes": TENIR[0], "wires": TENIR[1]}]}
    return [struct("S", "sequence", 20, 20, 520, 360, frames=[([boucle], []), COMPTER])], [], []


MARCHE = var("marche", "marche", "bool", "in", False)
CHOISIR = ([rd("rs", "source", 40, 40), wr("ws", "g3", 200, 40), rd("rv", "valeur", 40, 100), wr("wv", "g5", 200, 100)], [wire(1, ("rs", "out"), ("ws", "in")), wire(2, ("rv", "out"), ("wv", "in"))],
           [var("source", "source", "string", "in", ""), var("valeur", "valeur", "string", "in", "")])
PUPITRE = [{"global": "g1", "role": "control", "style": "slider", "x": 20, "y": 40, "w": 200, "min": 0, "max": 10, "on": "Doubler"}, {"global": "g8", "role": "control", "x": 20, "y": 120},
           {"var": "marche", "style": "button", "action": "latch-release", "x": 20, "y": 200, "on": "Tenir"},
           {"var": "stop", "style": "button", "action": "latch-release", "text": "Quitter", "x": 20, "y": 280, "on": "Quitter"},
           {"global": "g2", "x": 300, "y": 40}, {"global": "g4", "x": 300, "y": 120}, {"var": "code", "x": 300, "y": 200}, {"var": "fermee", "x": 300, "y": 280},
           {**MENU, "x": 20, "y": 360, "on": "Choisir"}, {**ONGLETS, "x": 20, "y": 420, "on": "Choisir"}, *CACHEES, {"global": "g3", "x": 300, "y": 420}, {"global": "g5", "x": 300, "y": 500}]
# Le même, dessiné dans une vue web : ses éléments portent le nom de ce qu'ils montrent.
DESSINE = [{"id": "g1", "kind": "slider", "var": "g1", "role": "control", "x": 20, "y": 40, "w": 200, "min": 0, "max": 10, "on": "Doubler"},
           {"id": "g8", "kind": "field", "var": "g8", "role": "control", "x": 20, "y": 120}, {"id": "marche", "kind": "button", "var": "marche", "action": "latch-release", "x": 20, "y": 200, "on": "Tenir"},
           {"id": "stop", "kind": "button", "var": "stop", "action": "latch-release", "text": "Quitter", "x": 20, "y": 280, "on": "Quitter"},
           {"id": "g2", "kind": "field", "var": "g2", "x": 300, "y": 40}, {"id": "g4", "kind": "field", "var": "g4", "x": 300, "y": 120},
           {"id": "code", "kind": "field", "var": "code", "x": 300, "y": 200}, {"id": "fermee", "kind": "led", "var": "fermee", "x": 300, "y": 280},
           {**MENUS, "id": "barre", "x": 20, "y": 360, "var": "choix", "on": "Choisir"},
           {"id": "feuillets", "kind": "tabs", "x": 20, "y": 420, "w": 200, "h": 120, "pages": PAGES, "var": "onglet", "on": "Choisir"},
           {"id": "g3", "kind": "text", "var": "g3", "x": 300, "y": 420}, {"id": "g5", "kind": "text", "var": "g5", "x": 300, "y": 500}]


def pupitre(elements):
    """Le VI d'où part le programme : il exécute l'IHM ; ses commandes n'ont aucun accès sur son diagramme."""
    return execute(elements, [MARCHE, var("choix", "choix", "string", "local", ""), var("onglet", "onglet", "string", "local", "mesures")])


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Le pupitre sous ses deux IHM, compilé une fois : la face-avant du VI principal, et une vue dessinée."""
    racine = tmp_path_factory.mktemp("rappels")
    faits = {}
    dessinee = {**dessin(DESSINE, w=560, h=560), "vars": [{"var": nom, "role": "control"} for nom in ("choix", "onglet")]}
    for nom, d in (("Face", avec_ihm(banc(racine, PUPITRE, principal=pupitre, nom="Face", Tenir=tenir(), Choisir=CHOISIR), IHM)),
                   ("Dessin", vue(banc(racine, [], principal=pupitre, nom="Dessin", Tenir=tenir(), Choisir=CHOISIR), dessinee, {}))):
        code, out = cli("build", d)
        assert code == 0 and "avertissement" not in out, out[-3000:]
        faits[nom] = os.path.join(d, "build", "bin", nom)
    return faits


def cle_de(k):
    """La clé d'un élément de face-avant : « g:g1 », une variable globale ; « v:stop », une variable du VI ; « d:d1 », un
    décor."""
    return {"barre": "d:d1", "feuillets": "d:d2"}.get(k) or ("g:" if re.fullmatch(r"g\d", k) else "v:") + k


def les_gestes(page, ici):
    """Les gestes de ces essais, dans une fenêtre ou sur une face-avant ; ici(nom) : l'élément de cette variable. Chaque
    geste appelle le VI de sa commande, un article ou un onglet choisi, celui de sa barre ou de ses onglets ; un bouton armé
    reste enfoncé le temps du sien ; ce qu'on règle entre-temps prend sa valeur aussitôt, et son VI attend son tour."""
    montre = lambda nom, valeur: expect(ici(nom).locator("output")).to_have_text(valeur)                       # noqa: E731
    for choisi, dit in ((".fd-tab[data-onglet=reglages]", ("onglet", "reglages")), (".fd-menu-item[data-article=ouvrir]", ("choix", "ouvrir"))):
        if dit[0] == "choix":
            ici("barre").locator(".fd-menu-title[data-menu=fichier]").click()
        ici("feuillets" if dit[0] == "onglet" else "barre").locator(choisi).click()
        montre("g3", dit[0])
        montre("g5", dit[1])
    au_milieu(page, ici("g1").locator("input.fe-range"))
    montre("g2", "10")
    marche = ici("marche").locator(".fe-key")
    marche.click()
    expect(marche).to_have_attribute("aria-pressed", "true")
    ici("g1").locator("input.fe-range").press("Home")                                         # « Tenir » dure : « Doubler » attend
    expect(ici("g1").locator(".fe-readout")).to_have_text("0")
    page.wait_for_timeout(300)                                                              # rien ne doit arriver : on laisse le temps que cela arrive
    assert ici("g2").locator("output").inner_text() == "10" and ici("g4").locator("output").inner_text() == "0"
    expect(marche).to_have_attribute("aria-pressed", "true")
    mode = ici("g8").locator("input.fe-box")
    mode.fill("1")
    mode.press("Enter")
    montre("g4", "1")
    montre("g2", "0")
    expect(marche).to_have_attribute("aria-pressed", "false")
    ici("stop").locator(".fe-key").click()


def test_dans_la_fenetre_d_un_programme(programmes, fenetre):  # noqa: F811
    """La fenêtre d'un programme, sous ses deux IHM : les gestes de l'utilisateur appellent les VI de rappel, l'un après
    l'autre. « Quitter », sans rien sur le diagramme, finit « Exécuter l'IHM » par le sien : le diagramme rend son code, la
    fenêtre reste sur les résultats. La fermer, elle, finit aussi « Exécuter l'IHM », et le programme."""
    for nom, cle, etat in (("Face", cle_de, "#ihm-status"), ("Dessin", str, "#filaire-etat")):
        ici = lambda k, cle=cle: element(page, cle(k))                                                       # noqa: E731
        i, page, _ = fenetre(programmes[nom], largeur=800, hauteur=700)
        les_gestes(page, ici)
        expect(page.locator(etat)).to_have_text("Programme terminé")
        expect(ici("code").locator("output")).to_have_text("7")
        ferme(page)
        assert i.sortie() == 0 and i.sorties == ["code = 7", "fermée = false"], (nom, i.sorties)
        i, page, _ = fenetre(programmes[nom], largeur=800, hauteur=700)
        au_milieu(page, ici("g1").locator("input.fe-range"))
        expect(ici("g2").locator("output")).to_have_text("10")
        ferme(page)
        assert i.sortie() == 0 and i.sorties == ["code = 0", "fermée = true"], (nom, i.sorties)


def test_sur_la_face_avant_d_un_vi_execute_dans_l_editeur(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant, dans l'éditeur : ses commandes appellent leurs VI de rappel de la même façon.
    « Quitter » le finit, et ses sorties se lisent ; « Arrêter » coupe celui qui attend dans « Exécuter l'IHM »."""
    srv, page = app
    ici = lambda k: element(page, cle_de(k))                                                                 # noqa: E731
    ouvre(srv, page, PUPITRE, principal=pupitre, Tenir=tenir(), Choisir=CHOISIR)
    face(page)
    execute_le_vi(page, "En cours…")
    les_gestes(page, ici)
    expect(page.locator("#face-state")).to_have_text("Terminé")
    expect(ici("code").locator("output")).to_have_text("7")
    execute_le_vi(page, "En cours…")
    au_milieu(page, ici("g1").locator("input.fe-range"), 0.5)
    expect(ici("g2").locator("output")).to_have_text("10")
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté")
