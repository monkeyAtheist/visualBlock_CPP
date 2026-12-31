"""Ce que l'utilisateur fait d'un élément de l'IHM sans rien y régler, à l'écran (format 51 des VI, format 9 des vues) : un
clic, un double clic, une touche, le clavier qui vient à l'élément ou qui s'en va. Dans l'éditeur : les gestes qu'un cadre
d'une structure d'événements attend, pris au menu de sa légende ou dans sa fiche, et les bornes qu'ils lui donnent ; ce qui
les suit quand un élément change d'ID ; les VI de rappel d'un geste, dans la fiche d'un élément, sur une face-avant et dans
la vue web. Dans la page d'un programme, jouée par Chromium, et sur la face-avant d'un VI exécuté dans l'éditeur : ce qui
s'annonce, dans quel ordre, et ce qui ne s'annonce pas.

Ce que le cœur en lit, en vérifie et en génère est dans tests/test_gestes.py ; la fenêtre de bureau, dans
tests/test_vue_bureau.py.

    python3 -m pytest tests/test_ui_gestes.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from harness import ROOT
from test_core import cli
from test_evenements import STOP, cadre, change, fin, structure, tourne
from test_face_avant import projet
from test_gestes import AVERTIS, AVERTIS_FACE, COMMANDES, FACE, FERMEE, NOTE, attentif, avertit, banc_dessine, ecoute, geste, note, principal, rappel
from test_globales_ihm import globales
from test_ihm import avec_ihm
from test_rappels import CACHEES, FENETRE as IHM, GLOBALES, MENUS, PAGES, dessin, execute, quitter
from test_ui import activate, app, box_of, browser, center, open_vi, pin, saved_vi  # noqa: F401
from test_ui_evenements import cadres as cadres_offerts, case, choisir, evenements, nom_du_cadre, saved, structure as dessinee, type_de
from test_ui_face_avant import execute as execute_le_vi, face, modifier, utiliser
from test_ui_globales_ihm import au_milieu
from test_ui_proprietes import champ
from test_ui_rappels import NOUVEAU, choisit, element
from test_ui_structures import drag, expect_no_error, save, spot
from test_ui_variables import count_requests, inspector
from test_ui_vue_dessinee import choisit as choisit_dans_la_vue, enregistre as enregistre_la_vue, fiche, ouvre_la_vue, par_le_menu, sur_le_disque
from test_ui_vue_web import RETIENT, fenetre, ferme, partis  # noqa: F401
from test_variables import rd, var, wr
from test_vue_tableur import ARBRE as BRANCHES
from test_vue_web import lit, vue


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur de lui-même : le programme écrit l'adresse de sa page."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


# --- le projet de ces essais ------------------------------------------------------------------------------------------------

ACCES = [rd("rn", "niveau", 40, 340), rd("rm", "nom", 40, 380), rd("rs", "stop", 40, 420)]


def ouvre(srv, page, cadres, elements=None, modele=None, noeuds=(), fils=(), variables=(), partagees=None, haute=None, **vis):
    """« Evt » dans l'éditeur, son VI « Main » ouvert : une structure d'événements « E », trois commandes, et leur
    face-avant, qui a aussi un texte (« Titre ») et un panneau (« Reglages »). modele : une vue web dessinée, pour IHM du
    programme. partagees : les variables globales du projet. haute : la hauteur de la structure. vis : d'autres VI du projet."""
    evt = {**structure(cadres, tunnels=()), **({"h": haute} if haute else {})}
    d = projet(srv.workspace, {"Main": ([evt, *ACCES, *noeuds], list(fils), [*COMMANDES, *variables], FACE if elements is None else elements), **vis}, nom="Evt")
    if partagees:
        globales(d, partagees)
    if modele is not None:
        vue(d, modele, {})
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != "Evt":
        activate(page, "Evt")
    open_vi(page, "Main", project="Evt")
    count_requests(page)   # après le rechargement de la page
    return d


def titre(page):
    """Le titre de la légende : un double-clic y ouvre le menu des événements du cadre affiché."""
    return dessinee(page).locator(".legend > text.nt-legend").first


def sous_menu(page, sorte):
    """Ouvre le menu des événements du cadre affiché, puis le sous-menu d'un geste ; rend ce sous-menu."""
    titre(page).dblclick()
    page.locator(f'.menu.event-menu > [data-key="gesture-{sorte}"]').hover()
    sous = page.locator(".menu.event-menu .menu.sub")
    expect(sous).to_be_visible()
    return sous


def lignes(menu):
    """Les entrées d'un menu, dans l'ordre où elles se lisent : un titre, ou (libellé, cochée, ce qui est écrit à droite)."""
    return menu.evaluate("""(m) => [...m.children].filter((e) => !e.matches('.menu-sep, .menu')).map((e) => (e.matches('.menu-head') ? e.textContent
        : [e.querySelector(':scope > span:not(.menu-mark):not(.menu-hint)').textContent, e.getAttribute('aria-checked') === 'true', e.querySelector('.menu-hint')?.textContent ?? '']))""")


# --- un cadre qui attend un geste -------------------------------------------------------------------------------------------

def test_attendre_un_geste_par_un_menu(app):  # noqa: F811
    """Le menu de la légende a un sous-menu par geste : la fenêtre entière, pour un clic, un double clic et une touche ; puis
    ce que l'IHM a, sorte par sorte, un décor par son ID et ce qu'il est. Le geste choisi se lit dans la légende,
    « Titre (clic) », et le menu l'offre ensuite en tête, coché : de quoi le retirer. Un geste n'est traité que par un
    cadre : le sous-menu dit lequel, et choisi ici il quitte l'autre, ce qu'un message dit. Le VI prend le format 51 ; il
    le quitte avec son dernier geste."""
    srv, page = app
    ouvre(srv, page, [cadre([change("stop")]), cadre([FERMEE, geste("key", var="nom")])])
    st = dessinee(page)
    expect(nom_du_cadre(page)).to_have_text("stop")
    clic = sous_menu(page, "click")
    assert lignes(clic) == [["La fenêtre", False, ""], "Variable", ["niveau", False, ""], ["nom", False, ""], ["stop", False, ""],
                            "Décor", ["Titre : Banc", False, ""], ["Reglages : un panneau", False, ""]], lignes(clic)
    clic.locator('[data-key="event-click-d1"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(nom_du_cadre(page)).to_have_text("stop, Titre (clic)")

    # Le menu le dit alors en tête de « Geste », coché ; le sous-menu aussi.
    clic = sous_menu(page, "click")
    menu = page.locator(".menu.event-menu")
    assert lignes(menu)[:7] == ["Valeur changée", ["niveau", False, ""], ["nom", False, ""], ["stop", True, ""], "Geste", ["Titre : clic", True, ""], ["Clic", False, "▸"]], lignes(menu)
    assert ["Titre : Banc", True, ""] in lignes(clic)
    # Le clavier ne vient pas à la fenêtre entière ; une touche, si. Le cadre 2 attend déjà celles de « nom ».
    page.locator('.menu.event-menu > [data-key="gesture-focus"]').hover()
    expect(page.locator('.menu.sub [data-key="event-focus-d2"]')).to_be_visible()
    assert lignes(page.locator(".menu.event-menu .menu.sub"))[0] == "Variable"
    page.locator('.menu.event-menu > [data-key="gesture-key"]').hover()
    expect(page.locator('.menu.sub [data-key="event-key"]')).to_be_visible()
    touches = lignes(page.locator(".menu.event-menu .menu.sub"))
    assert touches[0] == ["La fenêtre", False, ""] and ["nom", False, "cadre 2"] in touches, touches
    page.locator('.menu.sub [data-key="event-key-nom"]').click()
    expect(nom_du_cadre(page)).to_have_text("stop, Titre (clic), nom (touche)")
    expect(page.locator(".toast.info")).to_have_text("« nom : touche » était traité par un autre cadre : il l'est maintenant par celui-ci.")
    sous_menu(page, "key").locator('[data-key="event-key"]').click()
    sous_menu(page, "double").locator('[data-key="event-double-d1"]').click()
    # La légende s'arrête où la structure s'arrête ; la bulle dit tout.
    expect(nom_du_cadre(page)).to_have_text("stop, Titre (clic, double clic), nom…")
    expect(st.locator(".frame-switch title")).to_have_text(
        "Ce cadre traite : stop : valeur changée ; Titre : clic, double clic ; nom : touche ; la fenêtre : touche. Passer au cadre précédent ou suivant")
    expect_no_error(page)
    save(page)
    assert evenements(srv) == [[change("stop"), geste("click", decor="d1"), geste("key", var="nom"), geste("key"), geste("double", decor="d1")], [FERMEE]], evenements(srv)
    assert saved(srv)["format"] == 51

    # Retirés un à un, depuis la tête du menu : le VI reprend le format d'une structure d'événements.
    for tag in ("click-d1", "key-nom", "key", "double-d1"):
        titre(page).dblclick()
        page.locator(f'.menu.event-menu > [data-key="event-{tag}"]').click()
        expect(page.locator(".menu")).to_have_count(0)
    expect(nom_du_cadre(page)).to_have_text("stop")
    save(page)
    assert evenements(srv) == [[change("stop")], [FERMEE]] and saved(srv)["format"] == 48       # celui de son panneau
    # Annuler ramène le dernier retiré.
    page.keyboard.press("Control+z")
    expect(nom_du_cadre(page)).to_have_text("stop, Titre (double clic)")
    assert st.count() == 1


def test_les_gestes_dans_la_fiche_de_la_structure(app):  # noqa: F811
    """La fiche de la structure a une case par geste que le cadre affiché attend, sous « Un geste de l'utilisateur », et un
    bouton, « Attendre un geste… », qui ouvre les mêmes sous-menus. Une case décochée retire le geste. Le cadre se nomme en
    toutes lettres dans la liste. Un élément qui n'existe plus se lit « élément introuvable », avec le message de l'analyse,
    et sa case l'en retire. Dans la vue web d'un projet, les cibles sont aussi ses éléments."""
    srv, page = app
    panneau = {"id": "Boite", "kind": "panel", "x": 20, "y": 20, "w": 200, "h": 100}
    ouvre(srv, page, [cadre([geste("click", decor="d1"), geste("click", decor="d9"), geste("key")]), cadre([FERMEE])], modele=dessin([panneau]))
    choisir(page)
    expect(cadres_offerts(page)).to_have_text(["1 : Titre : clic ; élément introuvable : clic ; la fenêtre : touche", "2 : fenêtre fermée"])
    gestes = page.locator('#inspector [data-key="events"] [data-event^="click-"], #inspector [data-key="events"] [data-event="key"]')
    assert gestes.evaluate_all("(l) => l.map((e) => [e.dataset.event, e.checked, e.closest('label').querySelector('span:last-child').textContent])") == [
        ["click-d1", True, "Titre : clic"], ["click-d9", True, "élément introuvable : clic"], ["key", True, "la fenêtre : touche"]]
    expect(page.locator("#inspector .insp-diag.error")).to_have_text(re.compile("décor"))
    case(page, "click-d9").click()                                                             # et la case s'en va
    expect(page.locator("#inspector .insp-diag.error")).to_have_count(0)
    expect(nom_du_cadre(page)).to_have_text("Titre (clic), la fenêtre (touche)")

    inspector(page, "gesture-add").click()
    menu = page.locator(".menu.event-menu")
    assert lignes(menu) == [[nom, False, "▸"] for nom in ("Clic", "Double clic", "Touche", "Focus reçu", "Focus perdu", "Case changée", "Case choisie", "Branche ouverte", "Branche refermée",
                                                               "Fenêtre fermée")]
    menu.locator('[data-key="gesture-focus"]').hover()
    sous = menu.locator(".menu.sub")
    expect(sous).to_be_visible()
    assert lignes(sous)[-5:] == ["Élément de la vue", ["Boite (Panneau)", False, ""], "Décor", ["Titre : Banc", False, ""], ["Reglages : un panneau", False, ""]], lignes(sous)
    sous.locator('[data-key="event-focus-Boite"]').click()
    expect(nom_du_cadre(page)).to_have_text("Titre (clic), la fenêtre (touche), Bo…")
    expect(case(page, "focus-Boite")).to_be_checked()
    # Le cadre 2 : la case du geste que traite le cadre 1 n'y est pas ; le sous-menu, lui, le dit.
    nom_du_cadre(page).click()
    choisir(page)
    expect(cadres_offerts(page)).to_have_text(["1 : Titre : clic ; la fenêtre : touche ; Boite : focus reçu", "2 : fenêtre fermée"])
    expect(page.locator('#inspector [data-key="shown"]')).to_have_value("1")
    expect(gestes).to_have_count(0)
    inspector(page, "gesture-add").click()
    menu.locator('[data-key="gesture-click"]').hover()
    expect(sous).to_be_visible()
    assert ["Titre : Banc", False, "cadre 1"] in lignes(sous), lignes(sous)
    page.keyboard.press("Escape")
    save(page)
    assert evenements(srv) == [[geste("click", decor="d1"), geste("key"), geste("focus", element="Boite")], [FERMEE]]


def bornes(page):
    """Les bornes que montre le cadre affiché, sur le bord gauche, de haut en bas : leurs signes."""
    return dessinee(page).evaluate("""(s) => [...s.querySelectorAll(':scope > .term.box text')]
        .map((t) => [t.getBoundingClientRect().top, t.textContent]).sort((a, b) => a[0] - b[0]).map(([, t]) => t)""")


def test_les_bornes_d_un_geste(app):  # noqa: F811
    """Un cadre qui attend un geste a des bornes de plus, au-dessus des quatre que tous ont : l'événement (« év »), l'endroit
    d'un clic (« x », « y »), la touche (« ⌨ »). Un cadre sans geste ne les a pas. Elles se câblent, et la variable prend
    leur type. Le geste retiré, une borne qu'un fil lit encore reste, et l'analyse dit pourquoi ; le fil ôté, elle part. La
    valeur ne se lit pas dans un cadre qui n'attend que des gestes : la fiche le dit."""
    srv, page = app
    lues = [var("a", "quoi", "auto", "out"), var("b", "ou", "auto", "out"), var("c", "frappe", "auto", "out")]
    ouvre(srv, page, [cadre([change("stop")]), cadre([geste("click", decor="d1")], [wr("wa", "a", 200, 40), wr("wb", "b", 200, 100)]),
                      cadre([geste("key", var="nom"), geste("focus", decor="d2")], [wr("wc", "c", 200, 40)])], variables=lues)
    recoit = lambda nid: page.locator(f'.pin[data-node="{nid}"][data-pin="in"]')                              # noqa: E731
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    erreurs = page.locator(".diag.error .diag-msg")
    frappe = re.compile("Le type de la variable « frappe » est indéterminé")                  # la dernière à recevoir son fil
    assert bornes(page)[-5:] == ["ms", "ab", "v", "av", "t"] or bornes(page)[-4:] == ["ab", "v", "av", "t"], bornes(page)
    assert not {"év", "x", "y", "⌨"} & set(bornes(page)), bornes(page)
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("Titre (clic)")
    lues_ici = [t for t in bornes(page) if t != "ms"]
    assert lues_ici == ["x", "y", "év", "ab", "v", "av", "t"], lues_ici
    assert type_de(page, "what") == ["t-string"] and type_de(page, "x") == ["t-i32"] and type_de(page, "y") == ["t-i32"]
    drag(page, spot(page, "E", "what", "inner"), center(pin(page, "wa", "in")))
    drag(page, spot(page, "E", "x", "inner"), center(pin(page, "wb", "in")))
    expect(recoit("wa")).to_have_class(re.compile(r"\bt-string\b"))
    expect(recoit("wb")).to_have_class(re.compile(r"\bt-i32\b"))
    choisir(page)
    expect(inspector(page, "event-untyped")).to_have_text("Ce cadre ne traite aucune « valeur changée » : la valeur et la valeur d'avant ne s'y lisent pas.")
    expect(erreurs).to_have_text([frappe])

    # Le clic remplacé par une touche : « x » reste, tant que son fil le lit.
    sous_menu(page, "key").locator('[data-key="event-key-niveau"]').click()
    case(page, "click-d1").click()                                                             # et la case s'en va
    expect(nom_du_cadre(page)).to_have_text("niveau (touche)")
    expect(page.locator("#inspector .insp-diag.error")).to_have_count(1)
    expect(erreurs).to_have_count(2)
    assert [t for t in bornes(page) if t != "ms"] == ["⌨", "x", "év", "ab", "v", "av", "t"], bornes(page)
    page.locator('.node[data-id="wb"]').click()
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="wb"]')).to_have_count(0)
    expect(dessinee(page).locator(".wire")).to_have_count(1)
    assert [t for t in bornes(page) if t != "ms"] == ["⌨", "év", "ab", "v", "av", "t"], bornes(page)
    expect(erreurs).to_have_text([frappe])

    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("nom (touche), Reglages (focus re…")
    assert type_de(page, "key") == ["t-string"]
    drag(page, spot(page, "E", "key", "inner"), center(pin(page, "wc", "in")))
    expect(recoit("wc")).to_have_class(re.compile(r"\bt-string\b"))
    expect_no_error(page)


def boites_des_bornes(page):
    """La structure, puis les bornes que montre son cadre affiché, de haut en bas — sans celle du délai, qui est sur le bord — :
    le haut et le bas de chacune, en pixels du diagramme."""
    return dessinee(page).evaluate("""(s) => {
        const k = s.getScreenCTM().a, boite = (e) => { const r = e.getBoundingClientRect(); return [r.top / k, r.bottom / k]; };
        const bornes = [...s.querySelectorAll(':scope > .term.box')].filter((t) => t.querySelector('text').textContent !== 'ms');
        return [boite(s.querySelector(':scope > .frame')), ...bornes.map((t) => boite(t.querySelector('rect'))).sort((a, b) => a[0] - b[0])];
    }""")


def test_une_structure_a_la_hauteur_de_ses_bornes(app):  # noqa: F811
    """Un geste donne des bornes de plus à son cadre : une structure trop basse grandit pour les tenir, à l'ouverture du VI
    comme quand on ajoute le geste. Sa hauteur est celle du cadre qui en a le plus : passer d'un cadre à l'autre ne la
    change pas."""
    srv, page = app
    ouvre(srv, page, [cadre([change("stop")]), cadre([geste("click", decor="d1")])], haute=140)
    st = dessinee(page)

    def tient(combien):
        """Le cadre affiché a tant de bornes, l'une sous l'autre, toutes dans la structure, sous sa légende ; rend sa hauteur."""
        (haut, bas), *lues = boites_des_bornes(page)
        assert len(lues) == combien and lues[0][0] > haut + 12 and lues[-1][1] < bas, (haut, bas, lues)
        assert all(a[1] <= b[0] + 0.5 for a, b in zip(lues, lues[1:])), lues
        return round(bas - haut)

    hauteur = tient(4)
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("Titre (clic)")
    assert tient(7) == hauteur and hauteur > 180, hauteur
    sous_menu(page, "key").locator('[data-key="event-key"]').click()
    expect(nom_du_cadre(page)).to_have_text("Titre (clic), la fenêtre (touche)")
    assert tient(8) == hauteur + 20
    assert st.count() == 1
    expect_no_error(page)


def test_une_variable_du_projet_et_un_sous_vi(app):  # noqa: F811
    """Un geste s'attend aussi sur l'élément qui montre une variable globale : le cadre la nomme, comme il nomme une variable
    du VI. Le clavier ne vient qu'à un élément : un « focus reçu » sans cible n'est pas un événement, et n'est pas repris, ni
    du fichier du VI, ni d'un nœud qu'on colle, que le cœur n'a pas relu.
    Une structure qui attend un geste sur un décor de ce VI ne devient pas un sous-VI, où elle ne l'entendrait plus ; celle
    qui n'écoute que cette globale, si."""
    srv, page = app
    ouvre(srv, page, [cadre([geste("focus"), geste("click", decor="d1")]), cadre([FERMEE])], elements=[*FACE, {"global": "g1", "x": 40, "y": 220}],
          partagees=[{"id": "g1", "name": "allure", "type": "f64", "default": 1}])
    expect(nom_du_cadre(page)).to_have_text("Titre (clic)")
    colles = [geste("focus"), geste("key"), geste("blur", var=""), geste("click", element="Plan"), geste("click", element="Plan"), {"event": "value"}, {"event": "autre"}, FERMEE]
    assert page.evaluate("async (l) => (await import('/js/structures.js')).normalizeEvents(l)", colles) == [geste("key"), geste("click", element="Plan"), FERMEE]
    clic = sous_menu(page, "click")
    offertes = lignes(clic)
    assert offertes[offertes.index("Variable globale"):][:2] == ["Variable globale", ["allure", False, ""]], offertes
    clic.locator('[data-key="event-click-g1"]').click()
    expect(nom_du_cadre(page)).to_have_text("Titre (clic), allure (clic)")
    save(page)
    assert evenements(srv) == [[geste("click", decor="d1"), geste("click", var="g1")], [FERMEE]], evenements(srv)

    titre(page).click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_have_text(
        "La sélection contient une structure d'événements qui écoute une variable ou un décor de ce VI : dans un sous-VI, elle ne les "
        "entendrait plus. Une variable globale, un élément de l'IHM du projet s'écoutent de partout.")
    expect(page.locator(".dialog")).to_have_count(0)
    page.locator(".toast").evaluate_all("(l) => l.forEach((e) => e.remove())")
    choisir(page)
    case(page, "click-d1").click()                                                             # et la case s'en va
    expect(nom_du_cadre(page)).to_have_text("allure (clic)")
    titre(page).click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Attente")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Attente » créé")).to_be_visible()
    expect(dessinee(page)).to_have_count(0)
    save(page)
    assert evenements(srv, "Attente") == [[geste("click", var="g1")], [FERMEE]]
    assert saved(srv, "Attente")["format"] == 51 and saved(srv)["format"] == 48               # il garde son panneau


def test_un_geste_tient_la_variable(app):  # noqa: F811
    """Un geste qu'un cadre attend, le VI de rappel d'un geste servent une variable comme un accès : sa fiche les compte
    parmi ses accès, et dit lequel (« touche, cadre 2 », « « Noter », clic ») ; son dernier accès supprimé, elle reste.
    L'arborescence range le VI de rappel d'un geste sous le VI dont l'IHM l'appelle. Une variable qui en rejoint une autre y
    mène ce qui la nommait : le cadre attend l'autre, dont l'élément prend les VI de rappel qu'il n'a pas ; on dit celui qui
    se perd."""
    srv, page = app
    elements = [{**FACE[0], "onClick": "Noter"}, {**FACE[1], "onKey": "Noter", "onBlur": "Noter"}, *FACE[2:], {"var": "autre", "x": 40, "y": 220, "onBlur": "Vide"}]
    ouvre(srv, page, [cadre([change("stop")]), cadre([geste("key", var="nom"), geste("double", decor="d1")])], elements=elements, noeuds=[rd("ra", "autre", 200, 340)],
          variables=[var("autre", "autre", "string", "in", "")], Noter=rappel(), Vide=([], [], []))
    expect(page.locator('.tree-row.vi[data-project="Evt"][data-vi="Noter"]')).to_have_attribute("data-depth", "1")
    expect(page.locator('.tree-row.vi[data-project="Evt"][data-vi="Vide"]')).to_have_attribute("data-depth", "1")
    accedee = page.locator("#inspector .insp-pin.pick")
    dites = lambda: [(b.locator(".pin-name").inner_text(), b.locator(".pin-type").inner_text()) for b in accedee.all()][1:]          # noqa: E731

    page.locator('.node[data-id="rn"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("niveau")
    assert dites() == [("VI de rappel", "« Noter », clic")], dites()
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="rn"]')).to_have_count(0)
    page.locator('.node[data-id="rm"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("nom")
    assert dites() == [("Structure d'événements", "touche, cadre 2"), ("VI de rappel", "« Noter », touche"), ("VI de rappel", "« Noter », focus perdu")], dites()
    accedee.nth(1).click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "E")
    expect(nom_du_cadre(page)).to_have_text("nom (touche), Titre (double clic)")                 # au cadre qui l'attend
    page.locator('.node[data-id="rm"]').click()
    accedee.last.click()
    expect(element(page, "v:nom")).to_have_class(re.compile(r"\bselected\b"))
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    save(page)
    assert [v["name"] for v in saved(srv)["variables"]] == ["niveau", "nom", "stop", "autre"]

    page.locator('.node[data-id="ra"]').click()                                                 # deux clics de suite sur le même accès en feraient un double
    page.locator('.node[data-id="rm"]').click()
    expect(inspector(page, "var-name")).to_have_value("nom")
    inspector(page, "var-name").fill("autre")
    inspector(page, "var-name").press("Enter")
    expect(page.locator(".toast.info").last).to_have_text("Une variable « autre » existait déjà : « nom » l'a rejointe, sans son VI de rappel, « Noter » (Ctrl+Z pour annuler).")
    expect(nom_du_cadre(page)).to_have_text("autre (touche), Titre (double clic)")
    save(page)
    assert [v["name"] for v in saved(srv)["variables"]] == ["niveau", "stop", "autre"]
    assert evenements(srv) == [[change("stop")], [geste("key", var="autre"), geste("double", decor="d1")]], evenements(srv)
    assert panneau_du_vi(srv) == {"niveau": {"onClick": "Noter"}, "stop": {}, "d1": {}, "d2": {}, "autre": {"onKey": "Noter", "onBlur": "Vide"}}, panneau_du_vi(srv)

    # Le geste retiré, « autre » n'a plus que son accès et ses VI de rappel ; l'accès de « niveau » supprimé, son clic le garde.
    for noeud in ("ra", "rm"):                                                                  # « rm » vient d'être cliqué : l'autre d'abord, de même
        page.locator(f'.node[data-id="{noeud}"]').click()
        page.keyboard.press("Delete")
        expect(page.locator(f'.node[data-id="{noeud}"]')).to_have_count(0)
    choisir(page)
    case(page, "key-autre").click()
    save(page)
    assert [v["name"] for v in saved(srv)["variables"]] == ["niveau", "stop", "autre"]


def test_copier_coller_une_structure_qui_attend_un_geste(app):  # noqa: F811
    """Collée dans un autre VI du projet, une structure d'événements y mène les variables dont elle n'attend qu'un geste, sans
    accès ni valeur changée : elles y naissent, et elle attend les leurs. Coupée, elles repartent avec elle. Un décor, lui,
    reste sur sa face-avant : là où elle se colle, elle attend le geste du décor du même ID, et non de celui que le fichier
    désigne pareil ; sans décor de cet ID, elle est en erreur, et le dit. Un nœud « Propriétés » de même. Collée dans son VI,
    elle garde ses décors, même s'ils ont changé d'ID depuis la copie."""
    srv, page = app
    propriete = {"id": "P", "type": "ihmprop", "x": 60, "y": 330, "props": {"decor": "d1", "items": ["text"]}}
    ailleurs = ([], [], [], [{"id": "d1", "kind": "frame", "name": "Cadre1", "x": 20, "y": 20, "w": 200, "h": 100}, {"id": "d2", "kind": "text", "name": "Titre", "x": 30, "y": 30, "text": "Ici"}])
    ouvre(srv, page, [cadre([geste("key", var="nom"), geste("double", var="niveau"), geste("key")]), cadre([geste("click", decor="d1"), geste("focus", decor="d2")])], noeuds=[propriete], Autre=ailleurs)
    choisir(page)
    page.locator('.node[data-id="P"]').click(modifiers=["Shift"])
    page.keyboard.press("Control+c")
    open_vi(page, "Autre", project="Evt")
    expect(page.locator(".node")).to_have_count(0)
    page.mouse.move(*center(page.locator("#canvas")))
    page.locator("#canvas").focus()
    page.keyboard.press("Control+v")
    expect(nom_du_cadre(page)).to_contain_text("nom (touche), niveau (double clic")
    save(page)
    autre = saved(srv, "Autre")
    ident = {v["name"]: v["id"] for v in autre["variables"]}
    assert sorted(ident) == ["niveau", "nom"] and autre["format"] == 51, autre
    assert evenements(srv, "Autre") == [[geste("key", var=ident["nom"]), geste("double", var=ident["niveau"]), geste("key")], [geste("click", decor="d2"), geste("focus", decor="Reglages")]]
    assert [n["props"]["decor"] for n in autre["diagram"]["nodes"] if n["type"] == "ihmprop"] == ["d2"], autre["diagram"]["nodes"]
    titre(page).click()                                                                        # seule : la fiche est la sienne
    expect(page.locator("#inspector .insp-diag.error")).to_have_text(
        "Un cadre de la structure d'événements attend « focus reçu » d'un décor qui n'est pas, ou n'est plus, sur la face-avant de ce VI : retirez cet événement du cadre.")
    page.keyboard.press("Control+x")
    expect(dessinee(page)).to_have_count(0)
    save(page)
    assert "variables" not in saved(srv, "Autre")

    page.locator('.tab[title="Evt / Main"]').click()
    titre(page).click()
    page.keyboard.press("Control+c")
    face(page)
    modifier(page)
    choisit(page, "d:d1")
    inspector(page, "fa-id").fill("Entete")
    inspector(page, "fa-id").press("Enter")
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    page.locator("#canvas").focus()
    page.keyboard.press("Control+v")
    expect(dessinee(page)).to_have_count(2)
    save(page)
    assert [e[1] for e in (evenements(srv)[:2], evenements(srv)[2:])] == [[geste("click", decor="d1"), geste("focus", decor="d2")]] * 2, evenements(srv)


def test_un_element_qui_change_d_id(app):  # noqa: F811
    """Un cadre désigne un décor par ce qui ne change pas : son ID changé, la légende le suit, et le fichier reste le même.
    Un élément de la vue web, lui, est désigné par son ID : changé dans la vue, les cadres de tous les VI du projet
    suivent, ouverts ou non, comme les nœuds « Propriétés »."""
    srv, page = app
    boite = {"id": "Boite", "kind": "panel", "x": 20, "y": 20, "w": 200, "h": 100}
    autre = ([tourne([structure([cadre([geste("focus", element="Boite"), geste("click", element="Titre")], *fin(0))])], [])], [], [STOP])
    d = ouvre(srv, page, [cadre([geste("click", decor="d1"), geste("click", element="Boite")]), cadre([FERMEE])], modele=dessin([boite]), Autre=autre)
    expect(nom_du_cadre(page)).to_have_text("Titre (clic), Boite (clic)")
    face(page)
    modifier(page)
    choisit(page, "d:d1")
    inspector(page, "fa-id").fill("Entete")
    inspector(page, "fa-id").press("Enter")
    expect(page.locator("#inspector .insp-title")).to_have_text(re.compile("Entete|Texte"))
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    expect(nom_du_cadre(page)).to_have_text("Entete (clic), Boite (clic)")

    ouvre_la_vue(page, "Evt")
    choisit_dans_la_vue(page, "Boite")
    fiche(page, "vi-id").fill("Coffret")
    fiche(page, "vi-id").press("Enter")
    expect(page.locator(".toast.info")).to_contain_text("ce qui le vise dans « Main », « Autre » suit")
    page.locator('.tab[title="Evt / Main"]').click()
    expect(nom_du_cadre(page)).to_have_text("Entete (clic), Coffret (clic)")
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert evenements(srv) == [[geste("click", decor="d1"), geste("click", element="Coffret")], [FERMEE]]
    dedans = json.loads(lit(d, "Autre.vi.json"))["diagram"]["nodes"][0]["frames"][0]["nodes"][0]
    assert dedans["frames"][0]["values"] == [geste("focus", element="Coffret"), geste("click", element="Titre")]
    assert [e["id"] for e in sur_le_disque(d)["items"]] == ["Coffret"]


# --- les VI de rappel d'un geste --------------------------------------------------------------------------------------------

def champs(page, debut="fa"):
    """Les champs de la fiche qui nomment un VI de rappel, dans l'ordre : leur événement, et le VI nommé."""
    return page.evaluate("""(d) => [...document.querySelectorAll(`#inspector select[data-key^="${d}-on"]`)].map((s) => [s.dataset.key.slice(d.length + 1), s.value])""", debut)


def deplie(page, oui=True, debut="fa"):
    """« Autres événements… » : montre les champs que l'élément n'emploie pas, ou les replie. L'état vaut pour toutes les
    fiches, le temps de la page."""
    bouton = inspector(page, debut + "-events")
    if bouton.get_attribute("aria-expanded") != str(oui).lower():
        bouton.click()
    expect(inspector(page, debut + "-events")).to_have_attribute("aria-expanded", str(oui).lower())


def panneau_du_vi(srv):
    return {e.get("global") or e.get("var") or e["id"]: {k: v for k, v in e.items() if k.startswith("on")} for e in saved_vi(srv, "Evt", "Main")["panel"]["items"]}


def test_les_champs_des_gestes(app):  # noqa: F811
    """Sous « VI de rappel », la fiche d'un élément a « Au clic », et d'une commande « Au changement » d'abord ; « Autres
    événements… » montre les autres : le double clic, et, pour ce qui prend le clavier, une touche et le focus. Un texte, un
    voyant ne le prennent pas : ils n'ont que les clics ; un tableur le prend, même pour montrer un indicateur. Un événement
    qui a un VI garde son champ, replié ou non. Le menu du clic droit ouvre chacun, par son nom. Le VI prend le format 51."""
    srv, page = app
    elements = [*FACE, {"var": "lignes", "style": "table", "x": 300, "y": 240}, {"var": "vu", "style": "led", "x": 40, "y": 220}]
    ouvre(srv, page, [cadre([change("stop")])], elements=elements, noeuds=[wr("wv", "vu", 300, 420), wr("wl", "lignes", 300, 480)],
          variables=[var("vu", "vu", "bool", "out", False), var("lignes", "lignes", "f64[]", "out")],
          Noter=rappel(), Vide=([], [], []))
    face(page)
    modifier(page)
    choisit(page, "v:niveau")
    assert champs(page) == [["on", ""], ["onClick", ""]], champs(page)
    assert champ(page, "fa-onClick") == ("Au clic", json.loads(lit(ROOT, "resources", "ihm.elements.json"))["events"]["onClick"]["hint"])
    expect(inspector(page, "fa-events")).to_have_text("Autres événements…")
    deplie(page)
    expect(inspector(page, "fa-events")).to_have_text("Moins d'événements")
    assert [k for k, _ in champs(page)] == ["on", "onClick", "onDouble", "onKey", "onFocus", "onBlur"]
    inspector(page, "fa-onKey").select_option("Noter")
    expect(inspector(page, "fa-onKey-open")).to_have_attribute("title", "Ouvrir « Noter »")
    deplie(page, False)
    assert champs(page) == [["on", ""], ["onClick", ""], ["onKey", "Noter"]], champs(page)
    inspector(page, "fa-onClick").select_option("Vide")
    expect(inspector(page, "fa-onClick-open")).to_have_attribute("title", "Ouvrir « Vide »")

    # Un texte et un voyant ne prennent pas le clavier ; un tableur, un panneau, si.
    deplie(page)
    choisit(page, "d:d1")
    assert [k for k, _ in champs(page)] == ["onClick", "onDouble"], champs(page)
    choisit(page, "v:vu")
    assert [k for k, _ in champs(page)] == ["onClick", "onDouble"], champs(page)
    for cle, encore in (("v:lignes", ["onPick"]), ("d:d2", [])):                                   # ceux d'un tableur : tests/test_ui_gestes_cases.py
        choisit(page, cle)
        assert [k for k, _ in champs(page)] == ["onClick", "onDouble", "onKey", "onFocus", "onBlur", *encore], (cle, champs(page))
    inspector(page, "fa-onFocus").select_option("Vide")
    expect(inspector(page, "fa-onFocus-open")).to_have_attribute("title", "Ouvrir « Vide »")
    expect_no_error(page)

    element(page, "v:niveau").click(button="right", position={"x": 4, "y": 4})
    entrees = page.locator(".menu > .menu-item", has_text="Ouvrir «")
    expect(entrees).to_have_text(["Ouvrir « Vide », au clic", "Ouvrir « Noter », à une touche"])
    page.keyboard.press("Escape")
    element(page, "d:d2").click(button="right", position={"x": 4, "y": 4})
    expect(page.locator(".menu > .menu-item", has_text="Ouvrir ")).to_have_text(["Ouvrir son VI de rappel, « Vide »"])
    page.locator(".menu > .menu-item", has_text="Ouvrir son VI de rappel").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Evt / Vide")
    page.locator('.tab[title="Evt / Main"]').click()
    expect(page.locator("#face")).to_be_visible()
    save(page)
    assert panneau_du_vi(srv) == {"niveau": {"onClick": "Vide", "onKey": "Noter"}, "nom": {}, "stop": {}, "d1": {}, "d2": {"onFocus": "Vide"}, "lignes": {}, "vu": {}}
    assert saved(srv)["format"] == 51

    # Une clé que l'élément ne sert pas — un fichier retouché à la main — se montre, et dit qu'elle n'appelle rien.
    contenu = saved(srv)
    contenu["panel"]["items"][-1]["onKey"] = "Noter"
    with open(os.path.join(srv.workspace, "Evt", "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False)
    page.reload()
    page.wait_for_selector(".tab.active")
    open_vi(page, "Main", project="Evt")
    count_requests(page)
    face(page)
    modifier(page)
    choisit(page, "v:vu")
    assert champs(page) == [["onClick", ""], ["onKey", "Noter"]], champs(page)
    expect(inspector(page, "fa-onKey-none")).to_have_text("Cet élément ne prend pas le clavier : ce VI n'est pas appelé.")
    inspector(page, "fa-onKey").select_option("")
    expect(inspector(page, "fa-onKey")).to_have_count(0)


def test_un_nouveau_vi_de_rappel_d_un_geste(app):  # noqa: F811
    """« Nouveau VI… », pour un geste, propose un nom qui le dit et donne au VI les entrées que ce geste remplit : l'endroit
    d'un clic, la touche ; la valeur de la commande, à son type ; rien de tel pour un texte, qui n'en a pas. Le VI créé est
    nommé par l'élément, puis s'ouvre. Renoncer ne change rien."""
    srv, page = app
    ouvre(srv, page, [cadre([change("stop")])])
    nom_du_vi = page.locator("dialog input, .dialog input").first

    def cree(cle, evenement, propose):
        """Crée le VI de rappel d'un élément, au nom proposé ; rend ce que son fichier a pour entrées, et sa description."""
        if page.locator(".tab.active").get_attribute("title") != "Evt / Main":
            page.locator('.tab[title="Evt / Main"]').click()
        face(page)
        if page.locator(".face-sheet.editing").count() == 0:
            modifier(page)
        choisit(page, cle)
        if inspector(page, "fa-" + evenement).count() == 0:
            deplie(page)
        inspector(page, "fa-" + evenement).select_option(label=NOUVEAU)
        expect(nom_du_vi).to_have_value(propose)
        page.keyboard.press("Enter")
        expect(page.locator(".tab.active")).to_have_attribute("title", f"Evt / {propose}")
        vi = saved_vi(srv, "Evt", propose)
        assert all(v["scope"] == "in" for v in vi["variables"])
        return [(v["name"], v["type"]) for v in vi["variables"]], vi["description"]

    assert cree("d:d1", "onClick", "Au clic sur Titre") == (
        [("source de l'événement", "string"), ("x", "i32"), ("y", "i32"), ("instant (ms)", "i32")],
        "VI de rappel : l'IHM l'appelle quand l'utilisateur clique sur « Titre ». Il reçoit l'ID de l'élément, l'endroit du clic, et l'instant du geste.")
    entrees, dit = cree("v:niveau", "onDouble", "Au double clic sur niveau")
    assert entrees == [("source de l'événement", "string"), ("valeur", "i32"), ("x", "i32"), ("y", "i32"), ("instant (ms)", "i32")] and "fait un double clic sur « niveau »" in dit
    entrees, dit = cree("v:nom", "onKey", "À une touche dans nom")
    assert entrees == [("source de l'événement", "string"), ("valeur", "string"), ("touche", "string"), ("instant (ms)", "i32")] and "frappe une touche dans « nom »" in dit
    entrees, dit = cree("d:d2", "onFocus", "Au focus reçu par Reglages")
    assert entrees == [("source de l'événement", "string"), ("instant (ms)", "i32")] and "amène le clavier à « Reglages »" in dit
    entrees, dit = cree("d:d2", "onBlur", "Au focus perdu par Reglages")
    assert entrees == [("source de l'événement", "string"), ("instant (ms)", "i32")] and "retire le clavier à « Reglages »" in dit

    page.locator('.tab[title="Evt / Main"]').click()
    face(page)
    choisit(page, "v:stop")
    inspector(page, "fa-onClick").select_option(label=NOUVEAU)
    expect(nom_du_vi).to_have_value("Au clic sur stop")
    page.keyboard.press("Escape")
    expect(nom_du_vi).to_have_count(0)
    expect(inspector(page, "fa-onClick")).to_have_value("")
    expect_no_error(page)
    save(page)
    assert panneau_du_vi(srv) == {"niveau": {"onDouble": "Au double clic sur niveau"}, "nom": {"onKey": "À une touche dans nom"}, "stop": {}, "d1": {"onClick": "Au clic sur Titre"},
                                  "d2": {"onFocus": "Au focus reçu par Reglages", "onBlur": "Au focus perdu par Reglages"}}


def test_les_champs_dans_la_vue_web(app):  # noqa: F811
    """La fiche d'un élément de la vue web a les mêmes champs, sous « vi- ». La vue prend le format 9 pour un geste, le 7
    quand il ne lui reste qu'un VI de changement."""
    srv, page = app
    modele = dessin([{"id": "Entete", "kind": "label", "x": 20, "y": 20, "w": 120, "h": 30, "text": "Banc"}, {"id": "Bascule", "kind": "button", "var": "stop", "x": 20, "y": 80, "w": 120, "h": 40, "on": "Noter"}])
    d = ouvre(srv, page, [cadre([change("stop")])], modele=modele, Noter=rappel())
    ouvre_la_vue(page, "Evt")
    choisit_dans_la_vue(page, "Entete")
    if page.locator('#inspector [data-key="vi-events"]').get_attribute("aria-expanded") == "true":
        deplie(page, False, "vi")
    assert champs(page, "vi") == [["onClick", ""]], champs(page, "vi")
    inspector(page, "vi-onClick").select_option("Noter")
    expect(inspector(page, "vi-onClick-open")).to_have_attribute("title", "Ouvrir « Noter »")
    choisit_dans_la_vue(page, "Bascule")
    assert champs(page, "vi") == [["on", "Noter"], ["onClick", ""]], champs(page, "vi")
    deplie(page, True, "vi")
    inspector(page, "vi-onBlur").select_option("Noter")
    expect(inspector(page, "vi-onBlur-open")).to_have_count(1)
    deplie(page, False, "vi")
    # Un geste est celui de l'élément, dont l'ID donne son nom au VI ; un changement, celui de sa variable.
    nom_du_vi = page.locator("dialog input, .dialog input").first
    for evenement, propose, garde_ in (("onClick", "Au clic sur Bascule", ""), ("on", "Au changement de stop", "Noter")):
        inspector(page, "vi-" + evenement).select_option(label=NOUVEAU)
        expect(nom_du_vi).to_have_value(propose)
        page.keyboard.press("Escape")
        expect(nom_du_vi).to_have_count(0)
        expect(inspector(page, "vi-" + evenement)).to_have_value(garde_)
    enregistre_la_vue(page)
    garde = lambda: (sur_le_disque(d)["format"], {e["id"]: {k: v for k, v in e.items() if k.startswith("on")} for e in sur_le_disque(d)["items"]})   # noqa: E731
    assert garde() == (9, {"Entete": {"onClick": "Noter"}, "Bascule": {"on": "Noter", "onBlur": "Noter"}}), garde()
    # La fiche de la variable, dans le VI principal, dit chaque VI que l'élément nomme, et y mène.
    page.locator('.tab[title="Evt / Main"]').click()
    page.locator('.node[data-id="rs"]').click()
    lignes_ = page.locator("#inspector .insp-pin.pick")
    expect(lignes_).to_have_count(4)
    assert [(b.locator(".pin-name").inner_text(), b.locator(".pin-type").inner_text(), b.get_attribute("title")) for b in lignes_.all()][2:] == [
        ("VI de rappel", "« Noter », IHM du projet", "Montrer cette commande sur l'IHM du projet"), ("VI de rappel", "« Noter », focus perdu, IHM du projet", "Montrer cet élément sur l'IHM du projet")]
    lignes_.last.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("IHM")
    expect(fiche(page, "vi-id")).to_have_value("Bascule")
    inspector(page, "vi-onBlur").select_option("")
    expect(inspector(page, "vi-onBlur")).to_have_count(0)
    choisit_dans_la_vue(page, "Entete")
    inspector(page, "vi-onClick").select_option("")
    expect(inspector(page, "vi-onClick-open")).to_have_count(0)
    enregistre_la_vue(page)
    assert garde() == (7, {"Entete": {}, "Bascule": {"on": "Noter"}}), garde()


# --- ce qui tourne ------------------------------------------------------------------------------------------------------------

# Note, pour chaque frappe, si la page l'a prise au navigateur.
PRISES = "() => { window.prises = []; window.addEventListener('keydown', (e) => window.prises.push([e.key, e.defaultPrevented])); }"


# La face-avant du banc : chaque geste d'un élément appelle « Noter », qui écrit ce qu'il en reçoit, une ligne par geste, dans
# une variable globale que l'IHM montre. « Muet » et « fige » sont grisés.
BANC = [{"id": "d1", "kind": "text", "name": "Titre", "text": "Banc", "x": 20, "y": 20, "w": 120, "h": 24, "onClick": NOTE, "onDouble": NOTE},
        {"id": "d5", "kind": "text", "name": "Muet", "text": "Grisé", "dimmed": True, "x": 160, "y": 20, "w": 90, "h": 24, "onClick": NOTE},
        {"var": "marche", "style": "button", "action": "switch-press", "x": 20, "y": 60, "w": 100, "on": NOTE, "onClick": NOTE}, {"var": "fige", "style": "button", "dimmed": True, "x": 150, "y": 60, "w": 100, "on": NOTE, "onClick": NOTE},
        {"id": "d2", "kind": "panel", "name": "Reglages", "text": "Réglages", "x": 20, "y": 130, "w": 280, "h": 200, "onClick": NOTE, "onKey": NOTE, "onFocus": NOTE, "onBlur": NOTE},
        {"var": "nom", "in": "d2", "when": "input", "x": 20, "y": 10, "onKey": NOTE}, {"var": "niveau", "style": "slider", "min": 0, "max": 10, "in": "d2", "x": 20, "y": 80, "w": 200, "onClick": NOTE},
        {"var": "stop", "style": "button", "action": "latch-release", "text": "Quitter", "x": 20, "y": 350, "on": "Quitter"},
        {"global": "g5", "x": 340, "y": 20, "w": 320, "h": 300}, {"global": "g4", "x": 340, "y": 350},
        {"id": "d3", "kind": "tabs", "name": "Feuillets", "x": 20, "y": 420, "w": 280, "h": 100, "pages": PAGES, "pageVar": "onglet", "onClick": NOTE},
        {"id": "d4", "kind": "menu", "name": "Barre", "x": 340, "y": 420, "w": 320, "h": 30, "menus": MENUS, "menuVar": "choix", "onClick": NOTE}, *CACHEES]
# La clé de chaque élément dans sa feuille, et le nom sous lequel ses gestes s'annoncent.
CLES = {"Face": {"Titre": "d:d1", "Muet": "d:d5", "Reglages": "d:d2", "marche": "v:marche", "fige": "v:fige", "nom": "v:nom", "niveau": "v:niveau", "stop": "v:stop", "Feuillets": "d:d3", "Barre": "d:d4"},
        "Dessin": {"Titre": "Titre", "Muet": "Muet", "Reglages": "Reglages", "marche": "Bascule", "fige": "Fige", "nom": "Saisie", "niveau": "Glissiere", "stop": "Fin", "Feuillets": "Feuillets", "Barre": "Barre"}}


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Les programmes de ces essais, chacun compilé pour le premier qui le demande : le banc sous ses deux IHM — la face-avant
    du VI principal, une vue dessinée — ; le VI attentif ; et celui d'une fenêtre à l'échelle, sous ses deux IHM lui aussi."""
    racine = tmp_path_factory.mktemp("gestes")
    vis = {"Noter": rappel(), "Quitter": quitter()}
    projets = {"Face": lambda: avec_ihm(globales(projet(racine, {"Main": principal(BANC), **vis}, nom="Face"), GLOBALES), IHM),
               "Dessin": lambda: vue(globales(projet(racine, {"Main": principal([]), **vis}, nom="Dessin"), GLOBALES), banc_dessine(), {}),
               "Attentif": lambda: avec_ihm(projet(racine, {"Main": attentif()}, nom="Attentif"), IHM),
               "FaceEchelle": lambda: avec_ihm(projet(racine, {"Main": avertit(AVERTIS_FACE)}, nom="FaceEchelle"), {**IHM, "zone": {"x": 0, "y": 0, "w": 400, "h": 300}, "fit": "scale"}),
               "DessinEchelle": lambda: vue(projet(racine, {"Main": avertit()}, nom="DessinEchelle"), dessin(AVERTIS, fit="scale"), {})}

    class Compiles(dict):
        def __missing__(self, nom):
            d = projets[nom]()
            code, out = cli("build", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]
            self[nom] = os.path.join(d, "build", "bin", nom)
            return self[nom]

    return Compiles()


def journal(i, n):
    """Attend que n gestes soient notés, et rend ce que « Noter » en a écrit : événement|source|valeur|avant|x|y|touche."""
    i.page = ""                                    # l'essai lit l'état sans se présenter comme une page de plus
    i.attend(lambda p: p.valeurs.get("g4", 0) >= n and p.valeurs.get("g5", "").count("\n") >= n)
    notes = i.valeurs["g5"].strip().split("\n")
    assert len(notes) == n, notes
    return notes


def au_pixel(note, debut, x, y):
    """La note d'un clic ou d'un double clic, et rien d'autre : son début, puis l'endroit, à un pixel près — le coin d'un
    élément tombe parfois entre deux pixels de l'écran."""
    m = re.fullmatch(re.escape(debut) + r"\|(-?\d+)\|(-?\d+)\|\?", note)
    assert m and abs(int(m[1]) - x) <= 1 and abs(int(m[2]) - y) <= 1, (note, debut, x, y)


def les_gestes(page, ici, dit, notes):
    """Les gestes de ces essais, dans une fenêtre ou sur une face-avant. ici(nom) : l'élément ; dit(nom) : le nom sous
    lequel il annonce ses gestes ; notes(n) : les n gestes notés jusqu'ici."""
    rien = "?|?|0.5|-1|?"                          # ce que lit une entrée que le geste ne remplit pas : sa valeur initiale
    b = box_of(ici("Titre"))
    page.mouse.click(b["x"] + 10, b["y"] + 5)
    au_pixel(notes(1)[0], "clic|Titre|?|?", 10, 5)
    page.mouse.dblclick(b["x"] + 30, b["y"] + 12)
    for note, sorte in zip(notes(4)[1:], ("clic", "clic", "double clic")):
        au_pixel(note, sorte + "|Titre|?|?", 30, 12)

    # Un bouton : sa valeur d'abord, puis son clic, qui lit la valeur qu'il vient de prendre.
    bouton = ici("marche").locator(".fe-key")
    bouton.click(position={"x": 8, "y": 9})
    lues = notes(6)[4:]
    assert lues[0] == "changement|marche|true|false|0.5|-1|?" and re.fullmatch(rf"clic\|{dit('marche')}\|true\|true\|\d+\|\d+\|\?", lues[1]), lues
    # Au clavier, il change de valeur sans clic ; grisé, il n'annonce rien.
    bouton.press("Space")
    assert notes(7)[6:] == ["changement|marche|false|true|0.5|-1|?"]
    b = box_of(ici("fige").locator(".fe-key"))
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    b = box_of(ici("Muet"))
    page.mouse.click(b["x"] + 10, b["y"] + 5)
    expect(ici("Muet")).not_to_have_css("cursor", "pointer")

    # Le clavier entre dans le panneau par l'un de ses éléments : c'est au panneau qu'il vient. Le clic aussi, qui n'est
    # pas pour ce champ : rien n'attend les siens.
    b = box_of(ici("nom").locator("input.fe-box"))
    page.mouse.move(b["x"] + b["width"] - 6, b["y"] + b["height"] / 2)
    page.mouse.down()
    assert notes(8)[7:] == [f"focus reçu|Reglages|{rien}"]
    page.mouse.up()
    assert re.fullmatch(r"clic\|Reglages\|\?\|\?\|\d+\|\d+\|\?", notes(9)[8]), notes(9)
    # Une touche : pour l'élément, puis pour ce qui le contient. Celle qui écrit arrive après le texte qu'elle a changé, même
    # quand le navigateur tarde à le dire.
    for n, (touche, nom, valeur) in enumerate((("End", "Fin", "banc"), ("a", "A", "banca"), (None, "B", "bancab"), ("Enter", "Entrée", "bancab"), ("Tab", "Tab", "bancab")), 5):
        if touche:
            page.keyboard.press(touche)
        else:
            page.evaluate("""async () => { const e = document.activeElement;
                e.dispatchEvent(new KeyboardEvent('keydown', { key: 'b', bubbles: true })); await new Promise((f) => setTimeout(f, 10));
                e.value += 'b'; e.dispatchEvent(new Event('input', { bubbles: true })); }""")
        assert notes(2 * n + 1)[-2:] == [f"touche|{dit('nom')}|{valeur}|{valeur}|0.5|-1|{nom}", f"touche|Reglages|?|?|0.5|-1|{nom}"]
    # Tab a mené le clavier d'un élément du panneau à l'autre : le panneau l'a toujours.
    expect(ici("niveau").locator("input.fe-range")).to_be_focused()

    # Une glissière qu'on tire n'est pas un clic ; un appui sans bouger en est un.
    course = box_of(ici("niveau").locator("input.fe-range"))
    y = course["y"] + course["height"] / 2
    page.mouse.move(course["x"] + course["width"] * 0.3, y)
    page.mouse.down()
    page.mouse.move(course["x"] + course["width"] * 0.6, y, steps=4)
    page.mouse.up()
    au_milieu(page, ici("niveau").locator("input.fe-range"))
    lues = notes(21)[19:]
    assert re.fullmatch(rf"clic\|{dit('niveau')}\|5\|5\|\d+\|\d+\|\?", lues[0]) and re.fullmatch(r"clic\|Reglages\|\?\|\?\|\d+\|\d+\|\?", lues[1]), lues
    # Le clavier quitte le panneau.
    bouton.focus()
    assert notes(22)[21:] == [f"focus perdu|Reglages|{rien}"]

    # Des onglets, une barre de menus n'ont pas de valeur à montrer : leur clic dit la variable qu'ils règlent, une fois
    # qu'elle l'est. La liste d'un menu est la barre : ce qu'on y clique, on le clique sur elle.
    ici("Feuillets").locator(".fd-tab[data-onglet=reglages]").click()
    assert re.fullmatch(r"clic\|Feuillets\|reglages\|reglages\|\d+\|\d+\|\?", notes(23)[22]), notes(23)[22:]
    ici("Barre").locator(".fd-menu-title[data-menu=fichier]").click()
    assert re.fullmatch(r"clic\|Barre\|\|\|\d+\|\d+\|\?", notes(24)[23]), notes(24)[23:]
    ici("Barre").locator(".fd-menu-item[data-article=ouvrir]").click()
    assert re.fullmatch(r"clic\|Barre\|ouvrir\|ouvrir\|\d+\|\d+\|\?", notes(25)[24]), notes(25)[24:]


def part_dans_l_ordre(page, ici):
    """Ce que la page envoie au programme part l'un après l'autre, un réglage comme un geste annoncé : chaque envoi attend que
    celui d'avant ait sa réponse. Chacun a sa liaison, et son fil dans le programme : de deux partis ensemble, le second
    pouvait être traité le premier, et un bouton rotatif qu'on tourne vite laissait le programme sur un cran d'avant le
    dernier. Un envoi qui se perd n'arrête pas les suivants."""
    page.evaluate(RETIENT)
    ici("marche").locator(".fe-key").click()
    assert partis(page, 1) == [True]
    page.evaluate("retenus[0].passe()")
    assert partis(page, 2) == [True, "click"]
    # Une glissière qu'on tire pendant que le clic est en route : ses trois valeurs attendent.
    ici("niveau").locator("input.fe-range").evaluate("(e) => { for (const v of [3, 4, 6]) { e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); } }")
    assert partis(page, 2) == [True, "click"]
    page.evaluate("retenus[1].passe()")
    assert partis(page, 3) == [True, "click", 3]
    page.evaluate("retenus[2].perd()")
    assert partis(page, 4) == [True, "click", 3, 4]
    page.evaluate("retenus[3].passe()")
    assert partis(page, 5) == [True, "click", 3, 4, 6]
    page.evaluate("async () => { await retenus[4].passe(); relache(); }")


def test_ce_que_la_page_envoie_part_dans_l_ordre(programmes, fenetre):  # noqa: F811
    """La fenêtre d'un programme, sous ses deux IHM : ce qu'on y règle et ce qu'on y fait arrive au programme dans l'ordre où
    on l'a fait, aussi vite que ce soit."""
    for nom in ("Face", "Dessin"):
        ici = lambda k, nom=nom: element(page, CLES[nom][k])                                                 # noqa: E731
        i, page, _ = fenetre(programmes[nom], largeur=800, hauteur=700)
        expect(ici("Titre")).to_have_css("cursor", "pointer")                                  # la page a l'état du programme : elle sait ce qu'il attend
        part_dans_l_ordre(page, ici)
        lues = journal(i, 2)
        assert lues[0] == "changement|marche|true|false|0.5|-1|?" and lues[1].startswith(f"clic|{'marche' if nom == 'Face' else 'Bascule'}|true|true|"), lues
        assert i.valeurs["niveau"] == 6, i.valeurs
        i.tue()


def test_dans_la_fenetre_d_un_programme(programmes, fenetre):  # noqa: F811
    """La fenêtre d'un programme, sous ses deux IHM : chaque geste appelle le VI que l'élément nomme pour lui, avec sa source
    — l'ID de l'élément —, l'endroit, la touche, la valeur montrée. Un élément qui en contient d'autres entend les leurs,
    après eux. Un clic vient après la valeur qu'il a changée. Rien ne s'annonce d'un élément grisé, d'une glissière qu'on
    tire, ni du clavier qui passe d'un élément d'un panneau à un autre. Le texte qui attend un clic montre la main. Le
    programme fini, plus rien ne s'annonce."""
    for nom, etat in (("Face", "#ihm-status"), ("Dessin", "#filaire-etat")):
        cles = CLES[nom]
        ici = lambda k, cles=cles: element(page, cles[k])                                                    # noqa: E731
        dit = lambda k, nom=nom, cles=cles: k if nom == "Face" else cles[k]                                  # noqa: E731
        i, page, _ = fenetre(programmes[nom], largeur=800, hauteur=700)
        expect(ici("Titre")).to_have_css("cursor", "pointer")
        les_gestes(page, ici, dit, lambda n, i=i: journal(i, n))
        ici("stop").locator(".fe-key").click()
        expect(page.locator(etat)).to_have_text("Programme terminé")
        demandes = []
        page.on("request", lambda r, demandes=demandes: demandes.append(r.url))
        expect(ici("Titre")).not_to_have_css("cursor", "pointer")
        ici("Titre").click(force=True)
        page.wait_for_timeout(200)                                                             # rien ne doit partir : on laisse le temps que cela parte
        assert not [u for u in demandes if "/set" in u], demandes
        ferme(page)
        assert i.sortie() == 0 and i.sorties[-2:] == ["code = 7", "fermée = false"], (nom, i.sorties)


# Un tableur et un arbre, dont chaque geste appelle « Noter ».
TOUS = {"on": NOTE, "onClick": NOTE, "onDouble": NOTE, "onKey": NOTE, "onFocus": NOTE, "onBlur": NOTE}
RANGES = [{"var": "mots", "style": "table", "x": 20, "y": 20, "w": 280, "h": 180, **TOUS}, {"var": "branche", "style": "tree", "x": 20, "y": 230, "w": 280, "h": 180, "nodes": BRANCHES, **TOUS},
          {"var": "stop", "style": "button", "action": "latch-release", "text": "Quitter", "x": 20, "y": 440, "on": "Quitter"},
          {"global": "g5", "x": 340, "y": 20, "w": 420, "h": 380}, {"global": "g4", "x": 340, "y": 430}]


def test_sur_un_tableur_et_un_arbre(tmp_path, fenetre):  # noqa: F811
    """Un tableur et un arbre annoncent leurs gestes comme un autre élément : le clavier qui y vient, puis le clic sur une
    case, sur une branche ; un double clic, qui ouvre la case ; chaque touche, frappée sur la grille ou dans la case ouverte.
    Ce que le geste règle vient d'abord : le tableau entier d'une case validée, vidée, d'une ligne ajoutée ou retirée, le nom
    d'une branche choisie. Le clavier passe de la grille à sa case ouverte sans quitter l'élément."""
    vi = execute(RANGES, [var("mots", "mots", "string[]", "in", ["un", "deux", "trois"]), var("branche", "branche", "string", "in", "")])
    d = avec_ihm(globales(projet(tmp_path, {"Main": vi, "Noter": rappel(), "Quitter": quitter()}, nom="Ranges"), GLOBALES), IHM)
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "Ranges"), largeur=800, hauteur=700)
    mots, branche = element(page, "v:mots"), element(page, "v:branche")
    expect(element(page, "g:g4").locator("output")).to_have_text("0")                          # la page a l'état du programme : elle sait ce qu'il attend
    vues, LA = 0, {"x": 60, "y": 6}                                                            # d'une branche, son titre : à gauche est le chevron

    def suit(*attendues):
        """Les gestes notés depuis la dernière fois : événement, source, valeur, valeur d'avant, touche ; pour un clic, ce sur
        quoi l'essai a cliqué, dont le coin dit l'endroit."""
        nonlocal vues
        notes = journal(i, vues + len(attendues))[vues:]
        vues += len(attendues)
        for note, (quoi, source, valeur, avant, plus) in zip(notes, attendues):
            valeur, avant = (json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v for v in (valeur, avant))
            if "clic" in quoi:
                ici, dans = box_of(plus), box_of(mots if source == "mots" else branche)
                au_pixel(note, f"{quoi}|{source}|{valeur}|{avant}", ici["x"] + LA["x"] - dans["x"], ici["y"] + LA["y"] - dans["y"])
            else:
                assert note == f"{quoi}|{source}|{valeur}|{avant}|0.5|-1|{plus}", (note, attendues)

    trois = ["un", "deux", "trois"]
    deux = mots.locator('.ft-td[data-r="1"]')
    deux.click(position=LA)                                                                          # l'appui et le relâchement dans le même instant
    suit(("focus reçu", "mots", trois, trois, "?"), ("clic", "mots", trois, trois, deux))
    deux.dblclick(position=LA)
    suit(*[(quoi, "mots", trois, trois, deux) for quoi in ("clic", "clic", "double clic")])
    # Dans la case ouverte, puis en tapant sur la grille : rien n'est réglé avant que la case ne soit validée.
    page.keyboard.press("z")
    suit(("touche", "mots", trois, trois, "Z"))
    page.keyboard.press("Enter")
    apres = ["un", "z", "trois"]
    suit(("changement", "mots", apres, trois, "?"), ("touche", "mots", apres, apres, "Entrée"))
    page.keyboard.press("q")
    suit(("touche", "mots", apres, apres, "Q"))
    page.keyboard.press("ArrowUp")
    encore = ["un", "z", "q"]
    suit(("changement", "mots", encore, apres, "?"), ("touche", "mots", encore, encore, "Haut"))
    page.keyboard.press("Delete")
    vide = ["un", "", "q"]
    suit(("changement", "mots", vide, encore, "?"), ("touche", "mots", vide, vide, "Suppr"))
    # Tab mène à l'arbre ; une flèche y choisit une branche, un clic aussi ; un double clic l'ouvre et ne choisit rien de plus.
    page.keyboard.press("Tab")
    suit(("touche", "mots", vide, vide, "Tab"), ("focus perdu", "mots", vide, vide, "?"), ("focus reçu", "branche", "", "", "?"))
    page.keyboard.press("ArrowDown")
    suit(("changement", "branche", "vitesse", "", "?"), ("touche", "branche", "vitesse", "vitesse", "Bas"))
    pompe = branche.locator('[data-branch="pompe"]')
    pompe.click(position=LA)
    suit(("changement", "branche", "pompe", "vitesse", "?"), ("clic", "branche", "pompe", "pompe", pompe))
    pompe.dblclick(position=LA)
    suit(*[(quoi, "branche", "pompe", "pompe", pompe) for quoi in ("clic", "clic", "double clic")])
    element(page, "v:stop").locator(".fe-key").click()
    ferme(page)
    assert i.sortie() == 0


def test_ce_qui_se_fait_dans_la_fenetre(programmes, fenetre):  # noqa: F811
    """Un cadre attend un clic ou une touche de toute la fenêtre : il les reçoit où que ce soit, sans source, après l'élément
    s'il est attendu lui aussi. Une touche que le programme attend n'est plus pour le navigateur : F5 ne recharge pas la
    page, Ctrl+S n'ouvre rien ; ce qui sert à écrire dans un champ, si : Ctrl+A y choisit tout. Maj ou Ctrl seuls ne sont
    pas une touche."""
    i, page, _ = fenetre(programmes["Attentif"], largeur=800, hauteur=700)
    page.evaluate(PRISES)
    i.page = ""

    def lu(n, **attendu):
        """Attend le n-ième geste, et compare ce que son cadre a lu."""
        i.attend(lambda p: p.valeurs.get("compte", 0) >= n)
        v = {k: i.valeurs[k] for k in attendu}
        assert v == attendu and i.valeurs["compte"] == n, i.valeurs

    expect(element(page, "v:source")).to_contain_text("rien")                                 # la page a l'état du programme : elle sait ce qu'il attend
    coin = box_of(page.locator("#ihm-zone"))
    page.mouse.click(coin["x"] + 300, coin["y"] + 370)
    i.attend(lambda p: p.valeurs.get("compte", 0) == 1)
    assert (i.valeurs["source"], i.valeurs["what"]) == ("", "clic") and abs(i.valeurs["x"] - 300) <= 1 and abs(i.valeurs["y"] - 370) <= 1, i.valeurs
    page.keyboard.press("F5")
    lu(2, source="", what="touche", key="F5")
    page.keyboard.press("Shift")
    page.keyboard.press("Control+s")
    lu(3, source="", what="touche", key="Ctrl+S")
    champ_nom = element(page, "v:nom").locator("input.fe-box")
    champ_nom.focus()
    champ_nom.press("Control+a")
    i.attend(lambda p: p.valeurs.get("compte", 0) == 5)                                       # l'élément, puis la fenêtre
    assert (i.valeurs["source"], i.valeurs["key"]) == ("", "Ctrl+A")
    page.keyboard.press("?")
    i.attend(lambda p: p.valeurs.get("compte", 0) == 7 and p.valeurs["key"] == "?")
    expect(champ_nom).to_have_value("?")                                                     # Ctrl+A a choisi tout le texte, que « ? » a remplacé
    # Playwright ne recharge rien à F5, ne propose rien à Ctrl+S : ce que la page en a pris se lit sur l'événement.
    assert page.evaluate("window.prises") == [["F5", True], ["Shift", False], ["Control", False], ["s", True], ["Control", False], ["a", False], ["?", False]]
    element(page, "v:stop").locator(".fe-key").click()
    ferme(page)
    assert i.sortie() == 0


def test_dans_une_fenetre_a_l_echelle(programmes, fenetre):  # noqa: F811
    """Une fenêtre dont le contenu suit la taille, sous ses deux IHM. L'endroit d'un clic se compte en pixels du modèle, depuis
    le coin de l'élément, puis de la fenêtre. Un geste attendu par la variable que montre un élément arrive, quel que soit
    l'ID de cet élément, et le cadre en lit le nom de la variable. Dans un texte de plusieurs lignes, Entrée écrit : elle
    arrive après la ligne qu'elle ajoute. Une boîte de dialogue du programme garde ses touches et ses clics ; ce qui se fait
    ensuite dans la fenêtre s'annonce de nouveau."""
    for nom in ("FaceEchelle", "DessinEchelle"):
        i, page, _ = fenetre(programmes[nom], largeur=800, hauteur=660)
        i.page = ""
        ici = lambda cle, nom=nom, page=page: element(page, ("v:" if nom == "FaceEchelle" else "") + cle)            # noqa: E731
        saisie, avis, fin_ = (ici(cle) for cle in (("nom", "avertir", "stop") if nom == "FaceEchelle" else ("Saisie", "Avis", "Fin")))
        texte = saisie.locator("textarea")
        expect(texte).to_have_value("banc")                                                    # la page a l'état du programme : elle sait ce qu'il attend
        b = box_of(saisie)
        k = b["width"] / 200
        assert k > 1.8, b

        def fait(n, i=i):
            """Attend le n-ième geste de la fenêtre ; rend sa source, son endroit et sa touche, tels que son cadre les a lus."""
            i.attend(lambda p: p.valeurs.get("compte", 0) >= n)
            assert i.valeurs["compte"] == n, i.valeurs
            return i.valeurs["source"], i.valeurs["x"], i.valeurs["y"], i.valeurs["key"]

        pres = lambda lu, voulu: all(abs(a - v) <= 1 for a, v in zip(lu, voulu))                               # noqa: E731
        page.mouse.click(b["x"] + 30 * k, b["y"] + 50 * k)
        lu = fait(1)
        assert lu[0] == "" and pres(lu[1:3], (70, 90)) and i.valeurs["qui"] == "nom" and pres((i.valeurs["ex"], i.valeurs["ey"]), (30, 50)), (lu, i.valeurs)
        expect(texte).to_be_focused()
        page.evaluate("""async () => { const e = document.activeElement;
            e.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); await new Promise((f) => setTimeout(f, 10));
            e.value += '\\n'; e.dispatchEvent(new Event('input', { bubbles: true })); }""")
        assert fait(2)[3] == "Entrée" and (i.valeurs["frappe"], i.valeurs["lu"]) == ("Entrée", "banc\n"), i.valeurs

        # La boîte, refermée au clavier, puis d'un clic : seul compte celui qui l'a fait s'ouvrir.
        boite = page.locator(".prog-back, dialog[open]")
        for n, ferme_la in ((3, lambda page=page: page.keyboard.press("Enter")), (4, lambda boite=boite: boite.get_by_role("button", name="OK").click())):
            avis.locator(".fe-key").click()
            expect(boite).to_be_visible()
            expect(boite).to_contain_text("Attention")
            ferme_la()
            expect(boite).to_have_count(0)
            fait(n)
        zone = b["x"] - 40 * k, b["y"] - 40 * k                                                # le coin de la fenêtre du programme
        page.mouse.click(zone[0] + 350 * k, zone[1] + 260 * k)
        assert pres(fait(5)[1:3], (350, 260)), i.valeurs
        fin_.locator(".fe-key").click()
        ferme(page)
        assert i.sortie() == 0


def test_le_nom_des_touches(programmes, fenetre):  # noqa: F811
    """Une touche se dit comme un menu écrit ses raccourcis : « A » pour la lettre, « Ctrl+S », « Maj+Tab », « F5 » ; un autre
    caractère, tel qu'il s'écrit, Maj ou AltGr comprises. Une touche qui n'en est pas une à elle seule ne se dit pas. Les
    noms sont ceux que « Touche enfoncée ? » et « Appuyer sur des touches » donnent déjà, et ceux de la fenêtre de bureau."""
    i, page, _ = fenetre(programmes["Attentif"])
    frappes = [("a", {}, "A"), ("A", {"shiftKey": True}, "Maj+A"), ("s", {"ctrlKey": True}, "Ctrl+S"), ("Enter", {}, "Entrée"), ("Tab", {"shiftKey": True}, "Maj+Tab"),
               ("F5", {}, "F5"), ("F12", {"ctrlKey": True, "altKey": True}, "Ctrl+Alt+F12"), (" ", {}, "Espace"), (" ", {"shiftKey": True}, "Maj+Espace"), ("?", {"shiftKey": True}, "?"),
               ("é", {}, "é"), ("1", {"shiftKey": True}, "1"), ("+", {"ctrlKey": True}, "Ctrl++"), ("ArrowUp", {}, "Haut"), ("PageDown", {}, "Page suiv."), ("ContextMenu", {}, "Menu"),
               ("€", {"ctrlKey": True, "altKey": True, "modifierAltGraph": True}, "€"), ("Shift", {"shiftKey": True}, ""), ("Control", {"ctrlKey": True}, ""), ("Dead", {}, ""), ("Unidentified", {}, ""),
               ("AudioVolumeUp", {}, "")]
    noms = page.evaluate("""async (l) => { const { keyName } = await import('/js/gestures.js'); return l.map(([key, plus]) => keyName(new KeyboardEvent('keydown', { key, ...plus }))); }""",
                         [[key, plus] for key, plus, _ in frappes])
    assert noms == [nom for _, _, nom in frappes], [(f, n) for f, n in zip(frappes, noms) if f[2] != n]
    page_dit = set(re.findall(r"(?:\w+|' '): '([^']+)'", lit(ROOT, "web", "js", "gestures.js").split("const KEYS = {")[1].split("};")[0]))
    systeme = set(re.findall(r'^    \{0x[0-9a-f]+, (?:true|false), "([^"]+)"', lit(ROOT, "resources", "system_transport.cpp"), re.M | re.I))
    bureau = set(re.findall(r'\{SDLK_\w+, "([^"]+)"\}', lit(ROOT, "resources", "desktop_transport.cpp")))
    assert len(page_dit) == 17 and page_dit <= systeme and page_dit == bureau, (page_dit - systeme, page_dit ^ bureau)
    i.tue()


def test_sur_la_face_avant_d_un_vi_execute_dans_l_editeur(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant, dans l'éditeur, reçoit les mêmes gestes. Ils ne s'annoncent que pendant qu'il
    tourne, et que pour lui : ni ceux qui disposent sa face-avant, où l'on passe par « Régler cet élément… » sans l'arrêter,
    ni ceux qu'on fait sur la face-avant d'un autre VI, dont les éléments ont les mêmes clés."""
    srv, page = app
    ici = lambda k: element(page, CLES["Face"][k])                                                           # noqa: E731
    globales(projet(srv.workspace, {"Main": principal(BANC), "Jumeau": principal(BANC), "Noter": rappel(), "Quitter": quitter()}, nom="Evt"), GLOBALES)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != "Evt":
        activate(page, "Evt")
    open_vi(page, "Main", project="Evt")
    count_requests(page)
    face(page)
    envois = []
    page.on("request", lambda r: envois.append(r.post_data) if r.url.endswith("/api/face/set") else None)
    b = box_of(ici("Titre"))
    page.mouse.click(b["x"] + 10, b["y"] + 5)                                                                # il ne tourne pas encore
    execute_le_vi(page, "En cours…")

    def notes(n):
        """Les n gestes notés, lus dans l'indicateur que montre la face-avant."""
        expect(element(page, "g:g4").locator("output")).to_have_text(str(n))
        texte = element(page, "g:g5").locator(".fe-box")
        expect(texte).to_have_text(re.compile(rf"^\s*(?:[^\n]+\n){{{n - 1}}}[^\n]+\s*$"))
        return texte.text_content().strip().split("\n")

    les_gestes(page, ici, lambda k: k, notes)
    part_dans_l_ordre(page, ici)
    assert [n.split("|")[0] for n in notes(27)[25:]] == ["changement", "clic"]
    combien = len(envois)

    def rien_ne_part():
        """Un clic sur le texte, un autre dans un champ du panneau : rien ne doit partir ; on laisse le temps que cela parte."""
        b = box_of(ici("Titre"))
        page.mouse.click(b["x"] + 10, b["y"] + 5)
        b = box_of(ici("nom").locator("input.fe-box"))
        page.mouse.click(b["x"] + 10, b["y"] + b["height"] / 2)
        page.wait_for_timeout(200)
        assert len(envois) == combien, envois[combien:]

    ici("Titre").click(button="right")
    page.locator(".menu-item", has_text="Régler cet élément…").click()
    expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))
    rien_ne_part()
    utiliser(page)
    open_vi(page, "Jumeau", project="Evt")
    face(page)
    expect(page.locator("#face-state")).to_have_text("")
    rien_ne_part()
    expect(ici("nom").locator("input.fe-box")).to_be_focused()
    page.locator('.tab[title="Evt / Main"]').click()
    expect(page.locator("#face-state")).to_have_text("En cours…")
    ici("stop").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    combien = len(envois)
    rien_ne_part()


def test_la_fenetre_d_un_vi_execute_dans_l_editeur(app):  # noqa: F811
    """Un VI exécuté sur sa face-avant, dans l'éditeur, dont un cadre attend un clic et une touche de toute la fenêtre : la
    fenêtre, c'est la feuille. Une touche est pour elle quand le clavier est dans la feuille, ou n'est à rien depuis qu'on y
    a cliqué ; pas après un clic ailleurs dans l'éditeur, ni quand le diagramme a pris la place de la face-avant. Les
    raccourcis de l'éditeur restent à l'éditeur, comme ce que le navigateur fait d'une touche. Un texte attendu pour son seul
    clic montre la main, le temps que le VI tourne."""
    srv, page = app
    elements = [{"id": "d1", "kind": "text", "name": "Mot", "text": "Cliquez ici", "x": 40, "y": 200, "w": 120, "h": 24}, {"var": "nom", "x": 40, "y": 40}, {"var": "niveau", "x": 40, "y": 80},
                {"var": "stop", "style": "button", "action": "latch-release", "x": 40, "y": 120}, *({"var": k, "x": 240, "y": 40 + 40 * n} for n, k in enumerate(("source", "what", "x", "y", "key", "compte")))]
    projet(srv.workspace, {"Main": ecoute(elements, [cadre([geste("click"), geste("key"), geste("click", decor="d1")], *note(0, "source", "what", "x", "y", "key"))])}, nom="Evt")
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != "Evt":
        activate(page, "Evt")
    open_vi(page, "Main", project="Evt")
    face(page)
    mot, feuille = element(page, "d:d1"), page.locator(".face-sheet")
    expect(mot).not_to_have_css("cursor", "pointer")
    execute_le_vi(page, "En cours…")
    expect(mot).to_have_css("cursor", "pointer")

    def fait(n):
        """Attend le n-ième geste ; rend sa source, sa sorte et sa touche, tels que le cadre les a lus."""
        expect(element(page, "v:compte").locator("output")).to_have_text(str(n))
        return page.evaluate("() => ['source', 'what', 'key'].map((k) => document.querySelector(`[data-key='v:${k}'] .fe-box`).textContent)")

    coin = box_of(feuille)
    page.mouse.click(coin["x"] + 180, coin["y"] + 260)
    assert fait(1) == ["", "clic", ""]
    page.keyboard.press("k")
    assert fait(2) == ["", "touche", "K"]
    b = box_of(mot)
    page.mouse.click(b["x"] + 9, b["y"] + 9)
    assert fait(4) == ["", "clic", ""]                                                         # le texte, puis la fenêtre
    # Le clavier n'est plus à rien : l'élément qui l'avait est parti, ou grisé.
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("l")
    assert fait(5) == ["", "touche", "L"]
    page.evaluate(PRISES)
    page.keyboard.press("F7")
    assert fait(6)[2] == "F7" and page.evaluate("window.prises") == [["F7", False]]
    # Un clic ailleurs dans l'éditeur : la touche n'est plus pour la feuille ; un clic dans la feuille la lui rend.
    page.locator("#face-state").click()
    assert page.evaluate("document.activeElement === document.body")
    page.keyboard.press("m")
    page.mouse.click(coin["x"] + 180, coin["y"] + 260)
    assert fait(7) == ["", "clic", ""]
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_hidden()
    page.wait_for_function("() => document.activeElement === document.body")                    # la feuille cachée, le clavier n'est à rien
    page.keyboard.press("Control+e")
    expect(page.locator("#face")).to_be_visible()
    assert fait(8) == ["", "touche", "Ctrl+E"]                                                 # la première des deux : la seconde est tapée sur le diagramme
    page.keyboard.press("n")
    assert fait(9) == ["", "touche", "N"]                                                      # la feuille est revenue
    element(page, "v:stop").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    expect(mot).not_to_have_css("cursor", "pointer")
