"""La structure d'événements dans l'éditeur (format 46 des VI) : posée depuis la palette, avec un cadre « fenêtre fermée » ;
sa légende dit ce que traite le cadre affiché ; ses propriétés cochent les événements de chaque cadre, une case par
commande, « Fenêtre fermée », « Délai écoulé », et « le dernier changement seulement » ; un double-clic sur le titre de sa
légende, ou un clic droit, ouvre le même choix en menu. Un événement n'est traité que par un cadre. Ses bornes : le délai
sur le bord gauche, et dans chaque cadre la source, la valeur, la valeur d'avant et l'instant, la valeur au type des
commandes du cadre. Une variable écoutée tient au VI comme par un accès. L'exemple DemoEvenements s'exécute depuis sa
face-avant. L'aide « Structure d'événements ».

    python3 -m pytest tests/test_ui_evenements.py
"""
import json
import os
import re

from playwright.sync_api import expect

from test_core import node, wire
from test_structures import struct
from test_ui import activate, aide, app, browser, center, choose, open_vi, pin, place  # noqa: F401
from test_ui_extraction import prepared
from test_ui_face_avant import execute, face, item
from test_ui_structures import drag, expect_no_error, save, spot
from test_ui_variables import count_requests, idle, inspector
from test_variables import rd, var, wr

FERMEE = {"event": "closed"}
ECOULE = {"event": "timeout"}


def change(variable, dernier=False):
    """L'événement « valeur changée » d'une commande ; dernier : ne garder que le dernier de ceux qui attendent."""
    return {"event": "value", "var": variable, **({"last": True} if dernier else {})}


def cadre(evenements, noeuds=(), fils=()):
    """Un cadre de structure d'événements, pour struct() : ses nœuds, ses fils, les événements qu'il traite."""
    return list(noeuds), list(fils), {"values": list(evenements)}


def commandes():
    """Les variables des VI d'essai : trois entrées (deux booléens, un flottant), une sortie, une variable locale."""
    return [var("v1", "marche", "bool", "in", False), var("v2", "consigne", "f64", "in", 1.5), var("v3", "stop", "bool", "in", False),
            var("v4", "vu", "auto", "out"), var("v5", "gain", "f64", "local", 2)]


def acces():
    """Un accès en lecture à chaque commande, dans la marge gauche de la feuille."""
    return [rd("r1", "v1", 40, 40), rd("r2", "v2", 40, 80), rd("r3", "v3", 40, 120), rd("r5", "v5", 40, 200)]


def projet_evt(srv, page, cadres=None, autres=(), fils=(), variables=None, tunnels=(), vis=None, **plus):
    """« Evt » : un VI « Main » avec ses commandes et, si cadres est donné, une structure d'événements « E ». vis : d'autres
    VI du projet ; plus : ce que prend make_project (globals)."""
    nodes = acces() + list(autres)
    if cadres is not None:
        nodes.append(struct("E", "event", 300, 40, 360, 240, tunnels=tunnels, frames=cadres))
    prepared(srv, page, "Evt", dict({"Main": (nodes, list(fils), variables or commandes())}, **(vis or {})), **plus)
    count_requests(page)   # après le rechargement de la page


def structure(page):
    return page.locator(".node.s-event")


def nom_du_cadre(page):
    return structure(page).locator(".frame-switch text")


def choisir(page):
    """Sélectionne la structure par le titre de sa légende : sa fiche s'ouvre. Déjà choisie, elle ne se clique pas une
    seconde fois : deux clics rapprochés au même endroit sont un double-clic, qui ouvre le menu des événements. Et l'on
    attend qu'un double-clic ne puisse plus compter ce clic-là : son premier appui ouvrirait le menu, le second le refermerait."""
    if page.locator(".node.s-event.selected").count() == 0:
        structure(page).locator(".legend > text.nt-legend").first.click()
        page.wait_for_timeout(420)
    expect(page.locator("#inspector .insp-title")).to_have_text("Structure d'événements")
    idle(page)


def case(page, evenement):
    """La case d'un événement dans la fiche : l'identifiant d'une commande, « closed » ou « timeout »."""
    return page.locator(f'#inspector [data-key="events"] [data-event="{evenement}"]')


def cadres(page):
    return page.locator('#inspector [data-key="shown"] option')


def type_de(page, broche):
    """Le type que porte une borne du cadre affiché, lu sur sa broche : « t-bool », « t-f64 », « t-unknown »."""
    classes = page.locator(f'.pin[data-node="E"][data-pin="{broche}"][data-side="inner"]').get_attribute("class").split()
    return [c for c in classes if c.startswith("t-")]


def saved(srv, vi="Main"):
    with open(os.path.join(srv.workspace, "Evt", vi + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def evenements(srv, vi="Main"):
    """Ce que le fichier du VI garde des cadres de sa structure d'événements."""
    return [c["values"] for n in saved(srv, vi)["diagram"]["nodes"] if n["type"] == "event" for c in n["frames"]]


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_demo_evenements_dans_l_editeur(app):
    """DemoEvenements dans l'éditeur. La légende de sa structure dit ce que traite le cadre affiché, ses flèches passent
    d'un cadre à l'autre ; sa fiche liste ses cinq cadres et coche les événements du cadre affiché ; le « ? » ouvre l'aide
    « Structure d'événements ». Exécuté depuis sa face-avant, le VI réagit aux gestes : « Ajouter » avance le total, la
    glissière donne son pas d'avant, une seconde sans geste allume « veille », « Quitter » finit le VI."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoEvenements")
    open_vi(page, "Main", project="DemoEvenements")
    expect_no_error(page)
    st = structure(page)
    expect(st.locator(".legend > text.nt-legend").first).to_have_text("Événements")
    for nom in ("ajouter", "remettre à zéro", "pas", "quitter, fenêtre fermée", "délai écoulé"):
        expect(nom_du_cadre(page)).to_have_text(nom)
        nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("ajouter")
    st.locator(".switch-prev").click()                               # la flèche de gauche : le cadre d'avant
    expect(nom_du_cadre(page)).to_have_text("délai écoulé")
    st.locator(".switch-prev").click()
    expect(nom_du_cadre(page)).to_have_text("quitter, fenêtre fermée")
    expect(st.locator(".frame-switch title")).to_have_text(
        "Ce cadre traite : quitter : valeur changée ; fenêtre fermée. Passer au cadre précédent ou suivant")
    choisir(page)
    expect(cadres(page)).to_have_text(["1 : ajouter : valeur changée", "2 : remettre à zéro : valeur changée", "3 : pas : valeur changée",
                                       "4 : quitter : valeur changée ; fenêtre fermée", "5 : délai écoulé"])
    expect(page.locator('#inspector [data-key="shown"]')).to_have_value("3")
    for evenement, coche in (("v4", True), ("closed", True), ("v1", False), ("v2", False), ("v3", False), ("timeout", False)):
        expect(case(page, evenement)).to_be_checked(checked=coche)
    expect(case(page, "v5")).to_have_count(0)                        # « total », une sortie : un indicateur ne s'écoute pas
    page.locator('#inspector [data-key="shown"]').select_option("2")
    expect(nom_du_cadre(page)).to_have_text("pas")
    expect(case(page, "v2")).to_be_checked()
    expect(page.locator('#inspector [data-last="v2"]')).to_be_checked()
    aide(page, "evenements", "attend ce que l'utilisateur fait dans la fenêtre du programme")

    # Depuis sa face-avant : les gestes arrivent aux cadres.
    face(page)
    execute(page, "En cours…")
    expect(item(page, "v9").locator(".fe")).to_have_class(re.compile(r"\bon\b"))          # une seconde sans geste
    for n in (1, 2, 3):
        item(page, "v1").locator(".fe-key").click()
        expect(item(page, "v5").locator("output")).to_have_text(str(n))
    expect(item(page, "v6").locator("output")).to_have_text("ajouter")
    expect(item(page, "v1").locator(".fe")).not_to_have_class(re.compile(r"\bon\b"))      # le bouton armé est retombé
    item(page, "v2").locator("input[type=range]").fill("4")
    expect(item(page, "v6").locator("output")).to_have_text("pas")
    expect(item(page, "v8").locator("output")).to_have_text("1")
    item(page, "v1").locator(".fe-key").click()
    expect(item(page, "v5").locator("output")).to_have_text("7")
    item(page, "v3").locator(".fe-key").click()
    expect(item(page, "v5").locator("output")).to_have_text("0")
    expect(item(page, "v6").locator("output")).to_have_text("remettre à zéro")
    item(page, "v4").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    expect(page.locator("#console-out")).to_contain_text("total = 0")


# --- poser, choisir ---------------------------------------------------------------------------------------------------------

def test_poser_une_structure_et_choisir_ses_evenements(app):
    """La palette pose une structure d'événements : un seul cadre, sans flèches, qui traite « fenêtre fermée ». Sa fiche
    propose les commandes du VI (ses entrées, sa variable locale ; pas sa sortie) et les deux événements de la fenêtre :
    une case cochée, et la légende le dit. Un cadre de plus, sans événement : l'outil prévient qu'il ne s'exécutera jamais.
    « Le dernier changement seulement » ne s'offre que sous une commande cochée. « Délai écoulé » sans délai câblé :
    l'outil prévient, jusqu'à ce qu'une constante soit câblée sur la borne « ms ». Le VI s'enregistre au format 46, et se
    relit tel quel."""
    srv, page = app
    projet_evt(srv, page)
    place(page, "Structure d'événements", 420, 60)
    st = structure(page)
    expect(st).to_have_count(1)
    nid = st.get_attribute("data-id")
    expect(nom_du_cadre(page)).to_have_text("fenêtre fermée")
    expect(st.locator(".frame-switch")).to_have_class(re.compile(r"\bsingle\b"))
    expect(st.locator(".switch-prev")).to_have_count(0)                    # un seul cadre : pas de flèches
    expect_no_error(page)
    choisir(page)
    assert page.locator('#inspector [data-key="events"] [data-event]').evaluate_all("(els) => els.map((e) => [e.dataset.event, e.checked])") == [
        ["v1", False], ["v2", False], ["v3", False], ["v5", False], ["closed", True], ["timeout", False]]
    expect(page.locator('#inspector [data-key="events"] label.insp-check > span:last-child')).to_have_text(
        ["marche", "consigne", "stop", "gain", "Fenêtre fermée", "Délai écoulé"])
    expect(page.locator('#inspector [data-key="frame-remove"]')).to_be_disabled()
    expect(page.locator('#inspector [data-key="event-untyped"]')).to_contain_text("Ce cadre ne traite aucune « valeur changée »")

    case(page, "v1").check()
    expect(nom_du_cadre(page)).to_have_text("marche, fenêtre fermée")
    expect(page.locator('#inspector [data-key="event-untyped"]')).to_have_count(0)
    expect(page.locator('#inspector [data-last="v1"]')).not_to_be_checked()
    expect(page.locator("#inspector [data-last]")).to_have_count(1)        # seulement sous la commande cochée
    case(page, "closed").uncheck()
    expect(nom_du_cadre(page)).to_have_text("marche")
    expect(cadres(page)).to_have_text(["1 : marche : valeur changée"])

    # Un cadre de plus : il s'affiche, vide.
    page.locator('#inspector [data-key="frame-add"]').click()
    expect(nom_du_cadre(page)).to_have_text("aucun événement")
    expect(st.locator(".switch-prev")).to_have_count(1)
    expect(cadres(page)).to_have_text(["1 : marche : valeur changée", "2 : aucun événement"])
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text(
        "Le cadre 2 de la structure d'événements ne traite aucun événement : il ne s'exécutera jamais. "
        "Donnez-lui ses événements dans les propriétés de la structure, ou supprimez-le.")
    case(page, "v2").check()
    expect(page.locator("#inspector .insp-diag")).to_have_count(0)
    page.locator('#inspector [data-last="v2"]').check()
    case(page, "timeout").check()
    expect(nom_du_cadre(page)).to_have_text("consigne, délai écoulé")
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text(
        "Un cadre de la structure d'événements traite « délai écoulé », mais son délai n'est pas câblé : sans délai, ce cadre ne "
        "s'exécute pas. Câblez des millisecondes sur le bord gauche de la structure.")

    # Le délai : une constante entière, câblée à la souris sur la borne « ms » du bord gauche.
    place(page, "Constante entière", 330, 330)
    cst = page.locator(".node.selected").get_attribute("data-id")
    drag(page, center(pin(page, cst, "out")), spot(page, nid, "timeout"))
    expect(page.locator(".wire")).to_have_count(1)
    choisir(page)
    expect(page.locator("#inspector .insp-diag")).to_have_count(0)
    expect_no_error(page)

    save(page)
    vi = saved(srv)
    assert vi["format"] == 46
    assert evenements(srv) == [[change("v1")], [change("v2", dernier=True), ECOULE]]
    page.reload()
    page.wait_for_selector(".tab.active")
    open_vi(page, "Main", project="Evt")
    expect(nom_du_cadre(page)).to_have_text("consigne, délai écoulé")      # le cadre affiché s'enregistre aussi
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("marche")
    expect_no_error(page)


def test_un_evenement_n_est_traite_que_par_un_cadre(app):
    """Un événement n'est traité que par un cadre. La fiche dit, à côté d'une commande ou d'un événement de la fenêtre, le
    cadre qui le traite déjà ; coché ici, il quitte l'autre cadre, et un message le dit. Annuler le lui rend, rétablir le
    reprend. Un cadre qui traite deux commandes de types différents le dit : la valeur ne s'y lit pas."""
    srv, page = app
    projet_evt(srv, page, cadres=[cadre([change("v1"), FERMEE]), cadre([change("v2", dernier=True), ECOULE])])
    choisir(page)
    depart = ["1 : marche : valeur changée ; fenêtre fermée", "2 : consigne : valeur changée ; délai écoulé"]
    expect(cadres(page)).to_have_text(depart)
    notes = page.locator('#inspector [data-key="events"] label.insp-check', has=page.locator(".insp-static"))
    expect(notes.locator("span:last-child > .insp-static")).to_have_text([" (cadre 2)", " (cadre 2)"])
    assert notes.locator("input").evaluate_all("(els) => els.map((e) => e.dataset.event)") == ["v2", "timeout"]

    case(page, "v2").check()
    expect(page.locator(".toast.info")).to_have_text("« consigne : valeur changée » était traité par un autre cadre : il l'est maintenant par celui-ci.")
    expect(nom_du_cadre(page)).to_have_text("marche, consigne, fenêtre fermée")
    expect(cadres(page)).to_have_text(["1 : marche, consigne : valeur changée ; fenêtre fermée", "2 : délai écoulé"])
    expect(page.locator('#inspector [data-last="v2"]')).not_to_be_checked()          # l'option était celle de l'autre cadre
    expect(page.locator('#inspector [data-key="event-untyped"]')).to_contain_text("Les commandes de ce cadre n'ont pas toutes le même type")
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    case(page, "timeout").check()
    expect(page.locator(".toast.info")).to_have_text("« délai écoulé » était traité par un autre cadre : il l'est maintenant par celui-ci.")
    expect(cadres(page)).to_have_text(["1 : marche, consigne : valeur changée ; fenêtre fermée ; délai écoulé", "2 : aucun événement"])

    # Annuler, deux fois : chaque événement revient à son cadre, avec son option.
    structure(page).locator(".legend > text.nt-legend").first.click()
    page.keyboard.press("Control+z")
    expect(cadres(page)).to_have_text(["1 : marche, consigne : valeur changée ; fenêtre fermée", "2 : délai écoulé"])
    page.keyboard.press("Control+z")
    expect(cadres(page)).to_have_text(depart)
    expect(nom_du_cadre(page)).to_have_text("marche, fenêtre fermée")
    page.keyboard.press("Control+y")
    expect(nom_du_cadre(page)).to_have_text("marche, consigne, fenêtre fermée")
    page.keyboard.press("Control+z")
    save(page)
    assert evenements(srv) == [[change("v1"), FERMEE], [change("v2", dernier=True), ECOULE]]


def test_choisir_les_evenements_par_un_menu(app):
    """Un double-clic sur le titre de la légende ouvre, sous elle, les événements du cadre affiché : les commandes sous
    « Valeur changée », cochées ou non, avec le cadre qui les traite déjà ; un sous-menu par geste, sous « Geste »
    (tests/test_ui_gestes.py) ; « Fenêtre fermée » et « Délai écoulé » sous « Programme ». Le clic droit de la structure
    offre le même choix (« Événements de ce cadre ») et ses cadres : afficher le suivant, en ajouter un, le dupliquer (la
    copie garde les blocs, pas les événements, qu'un seul cadre traite), le supprimer."""
    srv, page = app
    dedans = ([node("neg", "bool.not", 120, 60)], [])
    projet_evt(srv, page, cadres=[cadre([change("v1"), FERMEE], *dedans), cadre([change("v2")])])
    st = structure(page)
    titre = st.locator(".legend > text.nt-legend").first
    lignes = "(els) => els.map((e) => [e.dataset.key, e.getAttribute('aria-checked'), e.querySelector('.menu-hint')?.textContent ?? ''])"
    gestes = [["gesture-" + sorte, None, "▸"] for sorte in ("click", "double", "key", "focus", "blur", "cell", "pick", "open", "fold", "shut")]

    titre.dblclick()
    menu = page.locator(".menu.event-menu")
    expect(menu.locator(".menu-head")).to_have_text(["Valeur changée", "Geste", "Programme"])
    assert menu.locator(".menu-item").evaluate_all(lignes) == [
        ["event-v1", "true", ""], ["event-v2", "false", "cadre 2"], ["event-v3", "false", ""], ["event-v5", "false", ""],
        *gestes, ["event-closed", "true", ""], ["event-timeout", "false", ""]]
    expect(menu.locator(".menu-item > span:not(.menu-mark):not(.menu-hint)")).to_have_text([
        "marche", "consigne", "stop", "gain", "Clic", "Double clic", "Touche", "Focus reçu", "Focus perdu", "Case changée", "Case choisie",
        "Branche ouverte", "Branche refermée", "Fenêtre fermée", "Fenêtre fermée", "Délai écoulé"])                          # une autre fenêtre (format 56), celle du programme
    menu.locator('[data-key="event-v3"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(nom_du_cadre(page)).to_have_text("marche, stop, fenêtre fermée")
    titre.dblclick()
    page.locator('.menu.event-menu [data-key="event-v1"]').click()                    # cochée : le clic la retire
    expect(nom_du_cadre(page)).to_have_text("stop, fenêtre fermée")

    # Le clic droit : le même choix, en sous-menu.
    titre.click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Afficher le cadre")).to_have_text("Afficher le cadre « consigne : valeur changée »")
    page.locator(".menu > .menu-item.has-sub", has_text="Événements de ce cadre").click()
    assert page.locator(".menu.sub .menu-item").evaluate_all(lignes) == [
        ["event-v1", "false", ""], ["event-v2", "false", "cadre 2"], ["event-v3", "true", ""], ["event-v5", "false", ""],
        *gestes, ["event-closed", "true", ""], ["event-timeout", "false", ""]]
    page.locator('.menu.sub [data-key="event-timeout"]').click()
    expect(nom_du_cadre(page)).to_have_text("stop, fenêtre fermée, délai écoulé")

    # Dupliquer le cadre : ses blocs, sans ses événements.
    titre.click(button="right")
    choose(page, "Dupliquer ce cadre")
    expect(nom_du_cadre(page)).to_have_text("aucun événement")
    expect(st.locator(".node")).to_have_count(1)                                      # la copie du « Non »
    titre.click(button="right")
    choose(page, "Ajouter un cadre après")
    expect(st.locator(".node")).to_have_count(0)
    titre.click(button="right")
    choose(page, "Supprimer ce cadre")
    expect(nom_du_cadre(page)).to_have_text("consigne")                               # le cadre suivant prend sa place
    titre.click(button="right")
    choose(page, "Afficher le cadre")
    expect(nom_du_cadre(page)).to_have_text("stop, fenêtre fermée, délai écoulé")
    save(page)
    assert evenements(srv) == [[FERMEE, change("v3"), ECOULE], [], [change("v2")]]


# --- les bornes d'un cadre --------------------------------------------------------------------------------------------------

def test_les_bornes_d_un_cadre_et_leur_type(app):
    """Le bord gauche porte le délai, « ms ». Dans chaque cadre, quatre bornes : « ab » la source (un texte), « v » la
    valeur, « av » la valeur d'avant, « t » l'instant (un entier). La valeur et celle d'avant ont le type des commandes
    du cadre : booléen pour « marche », flottant pour « consigne ». Elles se câblent à la souris, et la variable qui les
    reçoit prend leur type. Dans un cadre qui traite deux types, ou aucune commande, elles n'ont pas de type : la fiche
    le dit, et l'analyse refuse qu'on les y lise."""
    srv, page = app
    variables = commandes() + [var("v6", "avant", "auto", "out"), var("v7", "qui", "auto", "out"), var("v8", "quand", "auto", "out"),
                               var("v9", "mixte", "auto", "out")]
    projet_evt(srv, page, variables=variables, cadres=[
        cadre([change("v1")], [wr("w4", "v4", 200, 50), wr("w7", "v7", 200, 110), wr("w8", "v8", 200, 170)]),
        cadre([change("v2", dernier=True)], [wr("w6", "v6", 200, 50)]),
        cadre([change("v3"), change("v5")], [wr("w9", "v9", 200, 50)]),
        cadre([FERMEE])])
    st = structure(page)
    recoit = lambda nid: page.locator(f'.pin[data-node="{nid}"][data-pin="in"]')         # noqa: E731
    expect(st.locator(":scope > .term.box text")).to_have_text(["ms", "t", "av", "v", "ab"])
    assert type_de(page, "source") == ["t-string"] and type_de(page, "time") == ["t-i32"]
    assert page.locator('.pin[data-node="E"][data-pin="timeout"][data-side="outer"]').get_attribute("class").split()[:3] == ["pin", "in", "t-i32"]

    # Cadre 1, « marche » : un booléen.
    assert type_de(page, "value") == ["t-bool"] and type_de(page, "before") == ["t-bool"]
    drag(page, spot(page, "E", "value", "inner"), center(pin(page, "w4", "in")))
    drag(page, spot(page, "E", "source", "inner"), center(pin(page, "w7", "in")))
    drag(page, spot(page, "E", "time", "inner"), center(pin(page, "w8", "in")))
    expect(st.locator(".wire")).to_have_count(3)
    expect(recoit("w4")).to_have_class(re.compile(r"\bt-bool\b"))
    expect(recoit("w7")).to_have_class(re.compile(r"\bt-string\b"))
    expect(recoit("w8")).to_have_class(re.compile(r"\bt-i32\b"))

    # Cadre 2, « consigne » : un flottant.
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("consigne")
    assert type_de(page, "value") == ["t-f64"] and type_de(page, "before") == ["t-f64"]
    drag(page, spot(page, "E", "before", "inner"), center(pin(page, "w6", "in")))
    expect(recoit("w6")).to_have_class(re.compile(r"\bt-f64\b"))

    # Cadre 3, « stop » et « gain » : un booléen et un flottant, donc pas de type.
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("stop, gain")
    assert type_de(page, "value") == ["t-unknown"] and type_de(page, "before") == ["t-unknown"]
    assert type_de(page, "source") == ["t-string"] and type_de(page, "time") == ["t-i32"]
    choisir(page)
    expect(inspector(page, "event-untyped")).to_have_text(
        "Les commandes de ce cadre n'ont pas toutes le même type : la valeur et la valeur d'avant ne s'y lisent pas. Donnez un cadre à chaque type.")
    drag(page, spot(page, "E", "value", "inner"), center(pin(page, "w9", "in")))
    choisir(page)
    expect(page.locator("#inspector .insp-diag.error")).to_have_text(
        "La valeur de l'événement ne se lit pas dans le cadre 3 de la structure d'événements : ses commandes n'ont pas toutes le même type "
        "(« stop » (booléen), « gain » (flottant (DBL))). Donnez un cadre à chaque type, ou lisez les commandes elles-mêmes.")
    case(page, "v5").uncheck()                                                       # reste « stop » : la valeur est un booléen
    expect(page.locator("#inspector .insp-diag")).to_have_count(0)
    assert type_de(page, "value") == ["t-bool"]
    expect(recoit("w9")).to_have_class(re.compile(r"\bt-bool\b"))
    expect_no_error(page)

    # Cadre 4, « fenêtre fermée » : aucune commande, donc pas de valeur.
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("fenêtre fermée")
    assert type_de(page, "value") == ["t-unknown"] and type_de(page, "before") == ["t-unknown"]
    choisir(page)
    expect(inspector(page, "event-untyped")).to_have_text("Ce cadre ne traite aucune « valeur changée » : la valeur et la valeur d'avant ne s'y lisent pas.")
    expect_no_error(page)
    save(page)
    assert saved(srv)["format"] == 46


# --- les variables écoutées -------------------------------------------------------------------------------------------------

def noms(srv, vi="Main"):
    return [v["name"] for v in saved(srv, vi)["variables"]]


def test_une_variable_ecoutee_tient_au_vi(app):
    """Une commande qu'une structure d'événements écoute sert au VI comme par un accès. Sa fiche compte la structure parmi
    ses accès (« valeur changée, cadre 2 ») : un clic la montre, à ce cadre. Son dernier accès supprimé, elle reste, tant
    qu'un cadre l'écoute : la fiche du VI la liste encore, et la montre dans sa structure ; depuis la face-avant, « Montrer
    sur le diagramme » fait de même. Renommée du nom d'une autre, elle la rejoint : le cadre écoute alors l'autre, qu'un
    seul cadre garde. La structure supprimée, la variable que plus rien n'écoute part avec elle ; annuler la ramène."""
    srv, page = app
    projet_evt(srv, page, cadres=[cadre([change("v1")]), cadre([change("v5")]), cadre([change("v3"), FERMEE])])
    lignes = page.locator("#inspector .insp-pin.pick")

    # La fiche d'un accès à « gain » : son accès, et la structure qui l'écoute.
    page.locator('.node[data-id="r5"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("gain")
    expect(lignes.locator(".pin-name")).to_have_text(["Lecture (ce bloc)", "Structure d'événements"])
    expect(lignes.locator(".pin-type").last).to_have_text("valeur changée, cadre 2")
    expect(nom_du_cadre(page)).to_have_text("marche")
    lignes.last.click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "E")
    expect(nom_du_cadre(page)).to_have_text("gain")                                   # au cadre qui l'écoute
    expect(page.locator("#inspector .insp-title")).to_have_text("Structure d'événements")

    # Sans accès, la variable reste : un cadre l'écoute.
    page.locator('.node[data-id="r5"]').click()
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="r5"]')).to_have_count(0)
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("stop, fenêtre fermée")
    choisir(page)
    expect(cadres(page)).to_have_text(["1 : marche : valeur changée", "2 : gain : valeur changée", "3 : stop : valeur changée ; fenêtre fermée"])
    save(page)
    assert noms(srv) == ["marche", "consigne", "stop", "gain"]                        # « vu », dont rien ne se sert, est partie
    # La fiche du VI la liste, et la montre là où elle sert.
    page.keyboard.press("Escape")
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + 60, box["y"] + 420)
    locales = page.locator("#inspector .insp-pins", has_text="Variables locales").locator(".insp-pin.pick")
    expect(locales.locator(".pin-name")).to_have_text(["gain"])
    locales.first.click()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "E")
    expect(nom_du_cadre(page)).to_have_text("gain")

    # Depuis la face-avant : « marche » n'a plus d'accès, sa structure se montre.
    page.locator('.node[data-id="r1"]').click()
    page.keyboard.press("Delete")
    expect(page.locator('.node[data-id="r1"]')).to_have_count(0)
    face(page)
    item(page, "v1").click(button="right")
    choose(page, "Montrer sur le diagramme")
    expect(page.locator("#face")).to_be_hidden()
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "E")
    expect(nom_du_cadre(page)).to_have_text("marche")

    # « stop » prend le nom de « marche » : les deux n'en font qu'une, que le cadre 1 écoutait déjà.
    page.locator('.node[data-id="r3"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("stop")
    inspector(page, "var-name").fill("marche")
    inspector(page, "var-name").press("Enter")
    expect(page.locator(".toast.info")).to_contain_text("Une variable « marche » existait déjà : « stop » l'a rejointe")
    choisir(page)
    expect(cadres(page)).to_have_text(["1 : marche : valeur changée", "2 : gain : valeur changée", "3 : fenêtre fermée"])
    save(page)
    assert evenements(srv) == [[change("v1")], [change("v5")], [FERMEE]]
    assert noms(srv) == ["marche", "consigne", "gain"]

    # La structure supprimée : « gain », que plus rien n'écoute, part avec elle.
    expect(page.locator(".node.selected")).to_have_attribute("data-id", "E")       # choisie plus haut : un second clic serait un double-clic
    page.keyboard.press("Delete")
    expect(structure(page)).to_have_count(0)
    save(page)
    assert noms(srv) == ["marche", "consigne"] and saved(srv)["format"] < 46          # « marche » : l'accès r3 ; « consigne » : r2
    page.keyboard.press("Control+z")
    expect(structure(page)).to_have_count(1)
    save(page)
    assert noms(srv) == ["marche", "consigne", "gain"] and saved(srv)["format"] == 46


def test_un_cadre_qui_ecoute_ce_qui_n_est_pas_une_commande(app):
    """Une commande cochée peut cesser d'en être une : devenue une sortie du VI, elle reste cochée dans la fiche, pour qu'on
    l'en retire, et l'analyse dit pourquoi elle ne s'écoute pas. Une variable qui n'existe plus se lit « variable
    introuvable », dans la légende comme dans la fiche ; décochée, elle disparaît de la liste."""
    srv, page = app
    projet_evt(srv, page, cadres=[cadre([change("v1"), FERMEE]), cadre([change("v9")])])
    choisir(page)
    expect(cadres(page)).to_have_text(["1 : marche : valeur changée ; fenêtre fermée", "2 : variable introuvable : valeur changée"])
    expect(page.locator("#inspector .insp-diag.error")).to_have_text(
        "Un cadre de la structure d'événements écoute une variable qui n'existe plus : retirez cet événement du cadre.")
    nom_du_cadre(page).click()
    expect(nom_du_cadre(page)).to_have_text("variable introuvable")
    expect(case(page, "v9")).to_be_checked()
    expect(page.locator('#inspector [data-key="events"] label.insp-check', has=page.locator('[data-event="v9"]'))).to_have_attribute(
        "title", "Cette variable n'est pas, ou n'est plus, une commande : décochez-la.")
    case(page, "v9").click()                                                          # décochée, sa ligne disparaît
    expect(case(page, "v9")).to_have_count(0)
    expect(nom_du_cadre(page)).to_have_text("aucun événement")
    case(page, "timeout").check()
    expect(page.locator("#inspector .insp-diag.error")).to_have_count(0)

    # « marche » devient une sortie du VI : un indicateur, que l'utilisateur ne règle pas.
    page.locator('.node[data-id="r1"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("marche")
    inspector(page, "var-scope").select_option("out")
    structure(page).locator(".switch-prev").click()
    expect(nom_du_cadre(page)).to_have_text("marche, fenêtre fermée")
    choisir(page)
    expect(page.locator("#inspector .insp-diag.error")).to_have_text(
        "« marche » est une sortie du VI : sur une IHM c'est un indicateur, que l'utilisateur ne règle pas. Une structure d'événements "
        "écoute une commande : une entrée du VI, une variable locale ou une variable globale que l'IHM pose en commande.")
    assert page.locator('#inspector [data-key="events"] [data-event]').evaluate_all("(els) => els.map((e) => [e.dataset.event, e.checked])") == [
        ["v2", False], ["v3", False], ["v5", False], ["v1", True], ["closed", True], ["timeout", False]]
    case(page, "v1").click()
    expect(case(page, "v1")).to_have_count(0)
    expect(page.locator("#inspector .insp-diag.error")).to_have_count(0)
    save(page)
    assert evenements(srv) == [[FERMEE], [ECOULE]]


# --- copier, extraire -------------------------------------------------------------------------------------------------------

def test_copier_coller_une_structure_d_evenements(app):
    """Dupliquée, une structure d'événements garde ses cadres, leurs blocs et leurs événements : les deux écoutent les
    mêmes commandes, chacune dans sa file. Collée dans un autre VI du projet, les commandes qu'elle écoute y sont créées
    à l'identique, comme celles d'un accès ; coupée, elles repartent avec elle, et coller les ramène."""
    srv, page = app
    deux = [cadre([change("v1"), FERMEE], [wr("w4", "v4", 200, 60)], [wire(5, ("E", "value"), ("w4", "in"))]), cadre([change("v2", dernier=True), ECOULE])]
    projet_evt(srv, page, cadres=deux, vis={"Autre": ([], [], [])})
    choisir(page)
    page.keyboard.press("Control+d")
    expect(structure(page)).to_have_count(2)
    expect(structure(page).locator(".frame-switch text")).to_have_text(["marche, fenêtre fermée", "marche, fenêtre fermée"])
    save(page)
    assert evenements(srv) == [[change("v1"), FERMEE], [change("v2", dernier=True), ECOULE]] * 2
    copie = [n for n in saved(srv)["diagram"]["nodes"] if n["type"] == "event" and n["id"] != "E"][0]
    assert [len(c["nodes"]) for c in copie["frames"]] == [1, 0] and copie["frames"][0]["wires"][0]["from"] == [copie["id"], "value"]
    expect_no_error(page)

    # Dans un autre VI : « marche », « vu » et « consigne » y naissent, et la copie les écoute.
    expect(page.locator(".node.s-event.selected")).to_have_count(1)                   # la copie
    page.keyboard.press("Control+c")
    open_vi(page, "Autre", project="Evt")
    expect(page.locator(".node")).to_have_count(0)
    page.mouse.move(*center(page.locator("#canvas")))
    page.locator("#canvas").focus()
    page.keyboard.press("Control+v")
    expect(structure(page)).to_have_count(1)
    expect(nom_du_cadre(page)).to_have_text("marche, fenêtre fermée")
    save(page)
    autre = saved(srv, "Autre")
    ident = {v["name"]: v["id"] for v in autre["variables"]}
    assert {v["name"]: (v["type"], v["scope"]) for v in autre["variables"]} == {"marche": ("bool", "in"), "consigne": ("f64", "in"), "vu": ("auto", "out")}
    assert evenements(srv, "Autre") == [[change(ident["marche"]), FERMEE], [change(ident["consigne"], dernier=True), ECOULE]]
    assert autre["format"] == 46

    # Coupée, ses commandes partent avec elle ; collée, elles reviennent.
    page.keyboard.press("Control+x")
    expect(structure(page)).to_have_count(0)
    save(page)
    assert "variables" not in saved(srv, "Autre") and saved(srv, "Autre")["format"] < 46
    page.keyboard.press("Control+v")
    expect(structure(page)).to_have_count(1)
    save(page)
    assert sorted(v["name"] for v in saved(srv, "Autre")["variables"]) == ["consigne", "marche", "vu"]


def test_une_structure_qui_ecoute_ce_vi_ne_devient_pas_un_sous_vi(app):
    """Une structure d'événements qui écoute une variable de ce VI ne s'extrait pas : dans un sous-VI, elle n'entendrait plus
    cette commande. On le dit, et rien n'est créé. Celle qui n'écoute que la fenêtre et une variable globale s'extrait : une
    globale s'écoute de partout."""
    srv, page = app
    projet_evt(srv, page, cadres=[cadre([change("v1")]), cadre([FERMEE])],
               globals=[{"id": "g1", "name": "allure", "type": "f64", "default": 1}])
    titre = structure(page).locator(".legend > text.nt-legend").first
    titre.click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_have_text(
        "La sélection contient une structure d'événements qui écoute une variable ou un décor de ce VI : dans un sous-VI, elle ne les "
        "entendrait plus. Une variable globale, un élément de l'IHM du projet s'écoutent de partout.")
    expect(page.locator(".dialog")).to_have_count(0)
    assert sorted(f for f in os.listdir(os.path.join(srv.workspace, "Evt")) if f.endswith(".vi.json")) == ["Main.vi.json"]

    # La globale « allure » à la place de « marche » : la fiche la propose avec les commandes du VI.
    choisir(page)
    expect(page.locator('#inspector [data-key="events"] label.insp-check > span:last-child')).to_have_text(
        ["marche", "consigne", "stop", "gain", "allure", "Fenêtre fermée (cadre 2)", "Délai écoulé"])
    case(page, "g1").check()
    case(page, "v1").uncheck()
    expect(nom_du_cadre(page)).to_have_text("allure")
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    titre.click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Attente")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Attente » créé")).to_be_visible()
    expect(structure(page)).to_have_count(0)
    save(page)
    assert evenements(srv, "Attente") == [[change("g1")], [FERMEE]]
    assert saved(srv, "Attente")["format"] == 46 and saved(srv)["format"] < 46
    assert [n["type"] for n in saved(srv)["diagram"]["nodes"] if n["type"] in ("event", "subvi")] == ["subvi"]
