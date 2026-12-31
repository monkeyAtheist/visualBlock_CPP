"""Viser un élément de l'IHM par l'ID qui arrive sur un fil (format 54 des VI), dans l'éditeur. Le menu « Viser » d'un nœud
« Propriétés » ou « Méthode », et sa fiche, l'offrent : le nœud prend une entrée « ID » dans son en-tête, ses lignes et leurs
fils restent. Sa fiche dit la sorte d'élément qu'on y attend, qui choisit ce que le nœud offre. La constante qu'on câble sur
cette entrée, ou sur celle du sous-VI qui y mène, propose les noms auxquels répondent les IHM du projet, et suit l'élément
qui change d'ID : un élément de la vue web dans tous les VI, un décor ou une variable de la face-avant du VI principal dans
ce VI. Un tel nœud devient un sous-VI, qui sert à plusieurs éléments. Son dessin, dans les deux thèmes ; l'aide ; un VI qui
en a, exécuté depuis sa face-avant.

Ce que le cœur lit, vérifie et génère d'un tel nœud est dans tests/test_element_recu.py ; ce qui voyage, dans
tests/test_element_recu_transport.py.

    python3 -m pytest tests/test_ui_element_recu.py
"""
import json
import os
import re
import shutil

from playwright.sync_api import expect

from harness import ROOT
from test_core import cli, node, wire
from test_element_recu import CONSTANTE, NOMINALES, NOMS, REGLER as REGLER_ESSAI, banc
from test_methodes import methode
from test_proprietes import prop
from test_structures import struct
from test_ui import aide, app, browser, center, choose, open_vi, pin  # noqa: F401
from test_ui import wire as tire
from test_ui_face_avant import execute, face, item, modifier
from test_ui_ihm import ouvre
from test_ui_methodes import CLAVIER_NOM, EFFACER, MONTRER, REMETTRE, fait
from test_ui_proprietes import (CADRAN_OFFRE, LABO_FACE, NIVEAU, RECU, VUE_LABO, broches, champ, choix, couleur, dit_et_efface, fautes, labo,  # noqa: F401
                                lignes_du_menu, montre, onglets, peint, rangees, renomme, sans_fenetre, signe, titre)
from test_ui_structures import expect_no_error, save, wire_at
from test_ui_variables import idle, inspector, open_list
from test_ui_variables import rows as lignes_de_la_liste
from test_ui_vue_dessinee import ouvre_la_vue, par_le_menu
from test_ui_vue_web import fenetre  # noqa: F401
from test_variables import const, rd, var, wr

SUR_UN_FIL = {"wired": True}
# Un sous-VI qui sert à plusieurs éléments : il écrit le maximum de celui dont il reçoit l'ID.
REGLER = ([rd("e", "quoi", 40, 40), rd("m", "maxi", 40, 120), prop("P", 240, 60, ["=max"], SUR_UN_FIL)], [wire(1, ("e", "out"), ("P", "id")), wire(2, ("m", "out"), ("P", "=max"))],
          [var("quoi", "élément", "string", "in", ""), var("maxi", "maxi", "f64", "in", 0)])


def lu(srv, vi, nom="Labo"):
    """Un VI tel que son fichier le garde."""
    with open(os.path.join(srv.workspace, nom, vi + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def ecrites(srv, vi, nom="Labo"):
    """Les constantes de texte d'un VI enregistré, structures comprises : ce que chacune vaut."""
    def toutes(noeuds):
        for n in noeuds:
            if n["type"] == "const.string":
                yield n["id"], n["props"]["value"]
            for cadre in n.get("frames", []):
                yield from toutes(cadre["nodes"])
    return dict(toutes(lu(srv, vi, nom)["diagram"]["nodes"]))


def valeur(page, nid):
    """Ce qu'une constante écrit sur le diagramme."""
    return page.locator(f'.node[data-id="{nid}"] .nt-value')


def propose(page, nid, broche):
    """Crée une constante sur une entrée, d'un clic droit, et rend ce que sa liste propose, ouverte."""
    page.mouse.click(*center(pin(page, nid, broche)), button="right")
    choose(page, "Créer une constante")
    expect(page.locator(".value-picker")).to_have_count(1)
    return page.locator(".value-picker .menu-item .var-name").all_inner_texts()


# --- viser ------------------------------------------------------------------------------------------------------------------

def test_viser_un_element_recu(app):  # noqa: F811
    """« Viser › Un élément reçu sur un fil » : le nœud prend une entrée « ID » dans son en-tête, au-dessus de ses lignes, qui
    restent avec leurs fils. Il s'appelle « Élément reçu », son pictogramme est un fil qui entre dans un élément, sa couleur
    celle d'un texte. L'analyse demande de câbler l'entrée ; câblée, elle n'a plus rien à dire. Le VI passe au format 54. Une
    cible choisie retire l'entrée et son fil, et on le dit. De même pour « Méthode » ; celle de la fenêtre, qu'aucun élément n'a,
    laisse la place à la première qu'offrent les éléments, pas à celle d'un graphe qui serait quelque part dans le projet."""
    srv, page = app
    courbes = ([], [], [var("c", "courbe", "f64", "out", 0)], [{"var": "c", "style": "chart", "x": 10, "y": 10}])
    noeuds = [prop("P", 300, 300, ["=max", "label"], {"var": "v2"}), const("n", "f64", 5, 120, 340), const("c", "string", "consigne", 120, 260), methode("M", 520, 300, "focus", {"var": "v1"}),
              methode("F", 520, 400, "close", {"window": True})]
    labo(srv, page, noeuds, [wire(60, ("n", "out"), ("P", "=max"))], vis={"Courbes": courbes})
    expect(titre(page)).to_have_text("jauge")
    titre(page).click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Viser").click()
    assert lignes_du_menu(page, 1) == ["Variable", "Décor", "Un élément reçu sur un fil"]
    page.locator(".menu").nth(1).locator(":scope > .menu-item", has_text="Un élément reçu sur un fil").click()
    expect(titre(page)).to_have_text("Élément reçu")
    assert broches(page) == ["▸id:string", "▸=max:f64", "label:string▸"] and rangees(page) == ["Maximum", "Libellé"]      # l'entrée n'écrit pas son nom
    assert signe(page) == ("wired", "t-string") and page.locator('.node[data-id="P"] title').first.text_content() == "Propriétés de l'élément reçu"
    expect(page.locator(".wire")).to_have_count(1)
    expect(page.locator(".toast")).to_have_count(0)
    expect(page.locator('.node[data-id="P"]')).not_to_have_class(re.compile(r"\bmissing\b"))
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Un élément reçu sur un fil")
    expect(fautes(page)).to_have_text([re.compile(r"^L'entrée « ID » de « Propriétés de l'élément reçu » n'est pas câblée")])
    tire(page, ("c", "out"), ("P", "id"))
    expect(page.locator(".wire")).to_have_count(2)
    expect_no_error(page)
    page.mouse.click(*wire_at(page, page.locator(".wire").last.get_attribute("data-id")))
    expect(inspector(page, "wire-to")).to_have_text("Propriétés de l'élément reçu, entrée « ID »")
    save(page)
    data = lu(srv, "Main")
    assert data["format"] == 54 and next(n for n in data["diagram"]["nodes"] if n["id"] == "P")["props"] == {"wired": True, "items": ["=max", "label"]}, data
    # Une cible choisie : l'entrée s'en va, avec son fil.
    titre(page).click()
    inspector(page, "ihmprop-sort").select_option("var")
    expect(titre(page)).to_have_text("consigne")
    dit_et_efface(page, "Un fil n'a pas pu suivre : il a été retiré.")
    assert broches(page) == ["▸=max:f64", "label:string▸"]
    page.keyboard.press("Control+z")
    expect(titre(page)).to_have_text("Élément reçu")
    expect(page.locator(".wire")).to_have_count(2)
    # « Méthode », par la fiche.
    titre(page, "M").click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « consigne »")
    assert choix(page, "ihmcall-sort") == ["Variable", "Décor", RECU, "Fenêtre"]
    inspector(page, "ihmcall-sort").select_option("wired")
    expect(titre(page, "M")).to_have_text("Élément reçu")
    expect(fait(page, "M")).to_have_text(CLAVIER_NOM)                                  # elle vaut pour l'un comme pour l'autre
    assert broches(page, "M") == ["▸id:string"] and signe(page, "M") == ("wired", "t-string")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Un élément reçu sur un fil")
    expect(inspector(page, "ihmcall-target")).to_have_count(0)
    assert page.locator('.node[data-id="M"] title').first.text_content() == "Méthode « Donner le clavier » de l'élément reçu"
    titre(page, "F").click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("La fenêtre du programme")
    inspector(page, "ihmcall-sort").select_option("wired")
    expect(titre(page, "F")).to_have_text("Élément reçu")
    expect(fait(page, "F")).to_have_text(CLAVIER_NOM)
    assert EFFACER in choix(page, "ihmcall-method")


def test_la_sorte_attendue(app):  # noqa: F811
    """La fiche dit la sorte d'élément qu'on attend : le nœud prend son nom, et n'offre que ce qu'elle a. Une ligne qu'elle n'a
    pas s'en va, avec son fil, et on le dit. Sans sorte, il offre les réglages et les méthodes de tout ce que montrent les
    IHM du projet. Une sorte qu'une IHM n'a pas, dans un fichier écrit à la main : la liste la montre, l'analyse la refuse."""
    srv, page = app
    noeuds = [prop("P", 300, 300, ["=max", "label"], SUR_UN_FIL), const("n", "f64", 5, 120, 340), const("c", "string", "jauge", 120, 260), methode("M", 520, 300, "reset", SUR_UN_FIL),
              prop("X", 520, 400, ["label"], {**SUR_UN_FIL, "kind": "licorne"})]
    labo(srv, page, noeuds, [wire(60, ("n", "out"), ("P", "=max")), wire(61, ("c", "out"), ("P", "id")), wire(62, ("c", "out"), ("M", "id")), wire(63, ("c", "out"), ("X", "id"))])
    expect(titre(page)).to_have_text("Élément reçu")
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Un élément reçu sur un fil")
    expect(inspector(page, "ihmprop-target")).to_have_count(0)
    assert inspector(page, "ihmprop-kind").input_value() == ""
    assert champ(page, "ihmprop-kind") == (
        "Sorte", "L'entrée « ID » prend l'ID d'un élément, ou le nom d'une variable que l'IHM montre : ce que donne « source ». La sorte choisie n'offre que ce qu'un tel élément a ; "
                 "sans elle, un élément qui n'a pas un réglage n'en change pas.")
    with open(os.path.join(ROOT, "resources", "ihm.elements.json"), encoding="utf-8") as f:
        table = json.load(f)
    sortes = ["N'importe laquelle"] + [s["name"] for s in (*table["forms"].values(), *table["decors"].values())]
    assert choix(page, "ihmprop-kind") == sortes
    # Un champ, un cadran, un interrupteur, un bouton, un texte et un cadre : leurs réglages, et pas ceux d'un graphe.
    offerts = choix(page, "ihmprop-0")
    assert all(r in offerts for r in ("Maximum", "Repère", "Action mécanique", "Texte", "Alignement")) and "Historique" not in offerts, offerts
    inspector(page, "ihmprop-kind").select_option("gauge")
    expect(titre(page)).to_have_text("Cadran")
    assert broches(page) == ["▸id:string", "▸=max:f64", "label:string▸"] and choix(page, "ihmprop-1") == CADRAN_OFFRE
    assert signe(page) == ("wired", "t-string")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Un élément reçu sur un fil")
    expect(page.locator(".toast")).to_have_count(0)
    # Un interrupteur n'a pas de maximum.
    inspector(page, "ihmprop-kind").select_option("switch")
    expect(titre(page)).to_have_text("Interrupteur")
    dit_et_efface(page, "Un fil n'a pas pu suivre : il a été retiré.")
    assert broches(page) == ["▸id:string", "label:string▸"]
    page.keyboard.press("Control+z")
    expect(titre(page)).to_have_text("Cadran")
    expect(page.locator(".wire")).to_have_count(4)
    inspector(page, "ihmprop-kind").select_option("")
    expect(titre(page)).to_have_text("Élément reçu")
    # « Méthode ».
    titre(page, "M").click()
    expect(inspector(page, "ihmcall-method")).to_have_value("reset")
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE] and choix(page, "ihmcall-kind") == sortes
    inspector(page, "ihmcall-kind").select_option("chart")
    expect(titre(page, "M")).to_have_text("Graphe déroulant")
    expect(fait(page, "M")).to_have_text(REMETTRE)
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE, EFFACER]
    inspector(page, "ihmcall-method").select_option("clear")
    expect(fait(page, "M")).to_have_text(EFFACER)
    inspector(page, "ihmcall-kind").select_option("table")
    expect(titre(page, "M")).to_have_text("Tableur")
    assert MONTRER in choix(page, "ihmcall-method") and EFFACER not in choix(page, "ihmcall-method")
    expect(fait(page, "M")).not_to_have_text(EFFACER)
    # La sorte inconnue.
    titre(page, "X").click()
    expect(inspector(page, "ihmprop-kind")).to_have_value("licorne")
    assert choix(page, "ihmprop-kind")[:2] == ["licorne (inconnue)", "N'importe laquelle"]
    expect(fautes(page)).to_have_text(["Ce nœud attend une sorte d'élément qu'une IHM n'a pas (« licorne ») : choisissez-en une autre dans sa fiche."])
    inspector(page, "ihmprop-kind").select_option("led")
    expect(titre(page, "X")).to_have_text("Voyant")
    expect(fautes(page)).to_have_count(0)
    expect_no_error(page)
    save(page)
    props = {n["id"]: n["props"] for n in lu(srv, "Main")["diagram"]["nodes"] if n["id"] in "PMX"}
    assert props["P"] == {"wired": True, "items": ["=max", "label"]} and props["X"] == {"wired": True, "kind": "led", "items": ["label"]}, props
    assert props["M"]["wired"] is True and props["M"]["kind"] == "table", props


# --- ce qu'on y câble -------------------------------------------------------------------------------------------------------

def test_une_constante_propose_les_id(app):  # noqa: F811
    """« Créer une constante » sur l'entrée « ID » propose les noms auxquels répondent les IHM du projet : les éléments de la
    vue web par leur ID, les variables qu'elle montre, puis les décors et les variables de la face-avant. De même sur l'entrée
    d'un sous-VI qui mène à un tel nœud, et pas sur une autre. Un ID que rien ne porte, écrit à la main, est signalé sur la
    constante."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["label"], SUR_UN_FIL), node("s", "subvi", 300, 400, vi="Regler"), methode("M", 520, 300, "focus", SUR_UN_FIL)],
         vis={"Regler": REGLER}, modele=VUE_LABO, variables=NIVEAU)
    noms = ['"titre"', '"barre"', '"niveau"', '"arret"', '"jauge"', '"stop"', '"Texte1"', '"Cadre1"', '"consigne"', '"marche"']
    assert propose(page, "P", "id") == noms
    page.locator(".value-picker .menu-item", has_text="barre").click()
    expect(page.locator(".node .nt-value", has_text='"barre"')).to_have_count(1)
    assert propose(page, "s", "quoi") == noms
    page.locator(".value-picker .menu-item", has_text="Cadre1").click()
    expect(page.locator(".node .nt-value", has_text='"Cadre1"')).to_have_count(1)
    assert propose(page, "M", "id") == noms
    page.locator(".value-picker .menu-item", has_text="niveau").click()
    expect(page.locator(".node .nt-value", has_text='"niveau"')).to_have_count(1)
    expect(page.locator(".wire")).to_have_count(3)
    expect_no_error(page)
    # Un maximum n'est pas un ID : rien à proposer.
    page.mouse.click(*center(pin(page, "s", "maxi")), button="right")
    choose(page, "Créer une constante")
    expect(page.locator(".wire")).to_have_count(4)
    expect(page.locator(".value-picker")).to_have_count(0)
    page.keyboard.press("Escape")
    # Un ID que rien ne porte.
    page.locator(".node", has=page.locator(".nt-value", has_text='"barre"')).click()
    champ_ = inspector(page, "value")
    champ_.fill("barr")
    champ_.press("Tab")
    expect(page.locator(".node .nt-value", has_text='"barr"')).to_have_count(1)
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text([CONSTANTE.format("barr")])


# --- un élément qui change d'ID ---------------------------------------------------------------------------------------------

def test_les_constantes_suivent_un_element_de_la_vue(app):  # noqa: F811
    """Un élément de la vue web change d'ID : les constantes qui sont cet ID suivent, dans tous les VI du projet. Celle qu'un
    nœud reçoit, sur la feuille ou dans une boucle ; celle qui passe par l'appel d'un sous-VI ; celles d'un VI fermé, qui
    s'ouvre derrière la vue, modifié. Le même texte qui ne mène à aucun nœud reste ce qu'il est, et son VI fermé. Annuler dans
    la vue ramène l'ID, et les constantes avec lui ; ni annuler ni rétablir, dans un VI, ne ramène un ID que la vue n'a plus."""
    srv, page = app
    boucle = struct("B", "while", 60, 420, 360, 170, frames=[([const("cb", "string", "titre", 30, 40), prop("PB", 180, 40, ["text"], SUR_UN_FIL), rd("rb", "v4", 30, 110)],
                                                             [wire(1, ("cb", "out"), ("PB", "id")), wire(2, ("rb", "out"), ("B", "stop"))])])
    noeuds = [const("c", "string", "titre", 40, 240), prop("P", 240, 240, ["text"], SUR_UN_FIL), const("cs", "string", "titre", 40, 300), node("s", "subvi", 240, 300, vi="Regler"),
              const("muette", "string", "titre", 40, 360), node("p", "console.print", 240, 360), boucle]
    fils = [wire(61, ("c", "out"), ("P", "id")), wire(62, ("cs", "out"), ("s", "quoi")), wire(63, ("muette", "out"), ("p", "x"))]
    vis = {"Regler": REGLER, "Autre": ([const("a", "string", "titre", 40, 40), node("s", "subvi", 240, 40, vi="Regler")], [wire(1, ("a", "out"), ("s", "quoi"))], []),
           "Tiers": ([const("t", "string", "barre", 40, 40), prop("T", 240, 40, ["label"], SUR_UN_FIL)], [wire(1, ("t", "out"), ("T", "id"))], []),
           "Muet": ([const("m", "string", "titre", 40, 40), node("p", "console.print", 240, 40)], [wire(1, ("m", "out"), ("p", "x"))], [])}
    labo(srv, page, noeuds, fils, vis=vis, modele=VUE_LABO, variables=NIVEAU)
    expect(valeur(page, "c")).to_have_text('"titre"')
    expect_no_error(page)
    ouvre_la_vue(page, "Labo")
    idle(page)
    suivent = "« {} » devient « {} » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue."
    renomme(page, "titre", "entete")
    dit_et_efface(page, suivent.format("titre", "entete"))
    assert onglets(page) == ["Main•", ">IHM•", "Autre•"]
    assert ecrites(srv, "Main") == {"c": "titre", "cs": "titre", "muette": "titre", "cb": "titre"}                 # rien n'est écrit
    expect_no_error(page)
    page.keyboard.press("Control+z")
    dit_et_efface(page, suivent.format("entete", "titre"))
    page.keyboard.press("Control+y")
    dit_et_efface(page, suivent.format("titre", "entete"))
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert ecrites(srv, "Main") == {"c": "entete", "cs": "entete", "muette": "titre", "cb": "entete"} and ecrites(srv, "Autre") == {"a": "entete"}
    assert ecrites(srv, "Tiers") == {"t": "barre"} and ecrites(srv, "Muet") == {"m": "titre"}
    # Une modification de « Main », un autre ID, et la modification s'annule, puis se refait.
    open_vi(page, "Main", project="Labo")
    expect(valeur(page, "c")).to_have_text('"entete"')
    titre(page).click()
    inspector(page, "ihmprop-kind").select_option("label")
    expect(titre(page)).to_have_text("Texte")
    ouvre_la_vue(page, "Labo")
    renomme(page, "entete", "mot")
    dit_et_efface(page, suivent.format("entete", "mot"))
    open_vi(page, "Main", project="Labo")
    expect(valeur(page, "c")).to_have_text('"mot"')
    page.keyboard.press("Control+z")
    expect(titre(page)).to_have_text("Élément reçu")
    assert [valeur(page, nid).text_content() for nid in ("c", "cs", "cb", "muette")] == ['"mot"', '"mot"', '"mot"', '"titre"']
    page.keyboard.press("Control+y")
    expect(titre(page)).to_have_text("Texte")
    assert [valeur(page, nid).text_content() for nid in ("c", "cs", "cb", "muette")] == ['"mot"', '"mot"', '"mot"', '"titre"']
    idle(page)
    expect_no_error(page)


def test_les_constantes_suivent_la_face_avant_du_programme(app):  # noqa: F811
    """La face-avant du VI principal est celle du programme : un décor qui y change d'ID, une variable qu'on y renomme — par la
    fiche de son élément, celle de son accès, la liste des variables — emmènent les constantes de ce VI qui sont cet ID ; un
    seul Ctrl+Z ramène les deux. Une variable qui en rejoint une autre, de même. Pas les constantes d'un autre VI, que
    l'analyse signale ; ni, dans cet autre VI, celles qui ont le nom d'une de ses variables. Un élément de la vue web qui
    s'appelle comme la variable garde ses constantes."""
    srv, page = app
    noeuds = [const("c1", "string", "Texte1", 40, 240), prop("P1", 240, 240, ["text"], SUR_UN_FIL), const("c2", "string", "jauge", 40, 300), prop("P2", 240, 300, ["max"], SUR_UN_FIL),
              const("c3", "string", "jauge", 40, 360), node("p", "console.print", 240, 360)]
    fils = [wire(61, ("c1", "out"), ("P1", "id")), wire(62, ("c2", "out"), ("P2", "id")), wire(63, ("c3", "out"), ("p", "x"))]
    loin = ([const("a", "string", "jauge", 40, 40), prop("A", 240, 40, ["max"], SUR_UN_FIL)], [wire(1, ("a", "out"), ("A", "id"))], [])
    sien = ([const("a", "string", "mesure", 40, 40), prop("A", 240, 40, ["max"], SUR_UN_FIL), wr("w", "m", 240, 140)], [wire(1, ("a", "out"), ("A", "id"))],
            [var("m", "mesure", "f64", "out", 0)], [{"var": "m", "x": 40, "y": 40}])
    labo(srv, page, noeuds, fils, vis={"Loin": loin, "Sien": sien})
    expect(valeur(page, "c1")).to_have_text('"Texte1"')
    expect_no_error(page)

    def constantes():
        return [valeur(page, nid).text_content() for nid in ("c1", "c2", "c3")]
    # Un décor, par sa fiche, sur la face-avant.
    face(page)
    modifier(page)
    decor = page.locator('.face-item[data-key="d:d1"]')
    b = decor.bounding_box()
    page.mouse.click(b["x"] + 3, b["y"] + 3)
    expect(inspector(page, "fa-id")).to_have_value("Texte1")
    inspector(page, "fa-id").fill("Entete")
    inspector(page, "fa-id").press("Enter")
    page.keyboard.press("Control+e")
    expect(valeur(page, "c1")).to_have_text('"Entete"')
    page.keyboard.press("Control+z")
    expect(valeur(page, "c1")).to_have_text('"Texte1"')
    face(page)
    expect(inspector(page, "fa-id")).to_have_value("Texte1")                           # d'un seul geste
    page.keyboard.press("Control+y")
    expect(inspector(page, "fa-id")).to_have_value("Entete")
    # Une variable, par la fiche de son élément.
    b = item(page, "v2").bounding_box()
    page.mouse.click(b["x"] + 3, b["y"] + 3)
    expect(inspector(page, "fa-id")).to_have_value("jauge")
    inspector(page, "fa-id").fill("tension")
    inspector(page, "fa-id").press("Enter")
    page.keyboard.press("Control+e")
    expect(valeur(page, "c2")).to_have_text('"tension"')
    assert constantes() == ['"Entete"', '"tension"', '"jauge"']
    # Par la fiche de son accès, puis par la liste des variables.
    page.locator('.node[data-id="w2"]').click()
    expect(inspector(page, "var-name")).to_have_value("tension")
    inspector(page, "var-name").fill("volts")
    inspector(page, "var-name").press("Enter")
    expect(valeur(page, "c2")).to_have_text('"volts"')
    page.keyboard.press("Control+z")
    expect(valeur(page, "c2")).to_have_text('"tension"')
    expect(page.locator('.node[data-id="w2"]')).to_contain_text("tension")             # d'un seul geste
    liste = open_list(page, "w2")
    liste.locator("input").fill("niveau")
    assert lignes_de_la_liste(page) == [("✎", "Renommer en « niveau »")]
    page.locator(".var-picker .menu-item", has_text="Renommer").click()
    expect(valeur(page, "c2")).to_have_text('"niveau"')
    idle(page)
    expect_no_error(page)
    # « niveau » rejoint « consigne ».
    page.locator('.node[data-id="r1"]').click()
    page.locator('.node[data-id="w2"]').click()
    expect(inspector(page, "var-name")).to_have_value("niveau")
    inspector(page, "var-name").fill("consigne")
    inspector(page, "var-name").press("Enter")
    expect(valeur(page, "c2")).to_have_text('"consigne"')
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    page.keyboard.press("Control+z")
    expect(valeur(page, "c2")).to_have_text('"niveau"')
    assert constantes() == ['"Entete"', '"niveau"', '"jauge"']
    idle(page)
    # Un autre VI : sa constante ne suit pas la face-avant d'ici, et l'analyse le signale.
    open_vi(page, "Loin", project="Labo")
    expect(valeur(page, "a")).to_have_text('"jauge"')
    page.locator('.node[data-id="a"]').click()
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text([CONSTANTE.format("jauge")])
    # Et celui qui a sa propre variable « mesure » : l'ID vise l'IHM du programme, pas ce que montre sa face-avant.
    open_vi(page, "Sien", project="Labo")
    page.locator('.node[data-id="w"]').click()
    expect(inspector(page, "var-name")).to_have_value("mesure")
    inspector(page, "var-name").fill("pression")
    inspector(page, "var-name").press("Enter")
    expect(page.locator('.node[data-id="w"]')).to_contain_text("pression")
    expect(valeur(page, "a")).to_have_text('"mesure"')

    # Une vue web, dont un élément s'appelle comme la variable qu'il montre : la constante est l'ID de l'élément.
    vue_ = dict(VUE_LABO, items=[dict(e, id="jauge") if e["id"] == "barre" else e for e in VUE_LABO["items"]])
    labo(srv, page, noeuds, fils, modele=vue_, variables=NIVEAU, nom="Vue")
    expect(valeur(page, "c2")).to_have_text('"jauge"')
    idle(page)
    page.locator('.node[data-id="w2"]').click()
    expect(inspector(page, "var-name")).to_have_value("jauge")
    inspector(page, "var-name").fill("tension")
    inspector(page, "var-name").press("Enter")
    expect(page.locator('.node[data-id="w2"]')).to_contain_text("tension")
    assert constantes() == ['"Texte1"', '"jauge"', '"jauge"']


# --- dans un sous-VI --------------------------------------------------------------------------------------------------------

def test_creer_le_sous_vi_qui_sert_a_plusieurs(app):  # noqa: F811
    """« Créer un sous-VI » d'un tel nœud : l'ID et le maximum en deviennent les entrées, et l'appel garde les fils. Le VI d'où
    il part n'a plus rien du format 54 ; sa constante reste l'ID d'un élément, qui suit et qui propose. Un second appel sert à
    un autre élément."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["=max"], SUR_UN_FIL), const("c", "string", "jauge", 120, 260), const("n", "f64", 5, 120, 340)],
         [wire(60, ("n", "out"), ("P", "=max")), wire(61, ("c", "out"), ("P", "id"))])
    expect(titre(page)).to_have_text("Élément reçu")
    titre(page).click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Regler")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Regler » créé")).to_be_visible()
    expect(page.locator('.node[data-id="P"]')).to_have_count(0)
    expect(page.locator(".wire")).to_have_count(2)
    idle(page)
    expect_no_error(page)
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    dedans, main = lu(srv, "Regler"), lu(srv, "Main")
    assert dedans["format"] == 54 and main["format"] < 46, (dedans["format"], main["format"])
    entrees = [(v["name"], v["type"], v["scope"]) for v in dedans["variables"]]
    assert sorted(entrees) == [("ID", "string", "in"), ("Maximum", "f64", "in")], entrees
    # La constante suit encore, à travers l'appel ; celle d'un second appel propose les mêmes noms.
    page.locator('.node[data-id="w2"]').click()
    expect(inspector(page, "var-name")).to_have_value("jauge")
    inspector(page, "var-name").fill("tension")
    inspector(page, "var-name").press("Enter")
    expect(valeur(page, "c")).to_have_text('"tension"')
    idle(page)
    appel = page.locator(".node.k-subvi").get_attribute("data-id")
    page.locator(f'.node[data-id="{appel}"]').click()
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    expect(page.locator(".node.k-subvi")).to_have_count(2)
    second = next(nid for nid in page.locator(".node.k-subvi").evaluate_all("(l) => l.map((e) => e.dataset.id)") if nid != appel)
    entree = next(v["id"] for v in dedans["variables"] if v["name"] == "ID")
    assert propose(page, second, entree) == ['"Texte1"', '"Cadre1"', '"consigne"', '"tension"', '"marche"', '"stop"']


# --- son dessin, l'aide -----------------------------------------------------------------------------------------------------

def test_l_aspect_du_noeud(app):  # noqa: F811
    """L'entrée « ID » est à la hauteur du titre, sur le bord gauche ; le titre commence après l'onglet, et le nœud n'est pas plus
    large que celui d'une cible choisie. Dans les deux thèmes, l'onglet et le trait ont la couleur d'un texte ; le pictogramme tient dans
    l'onglet, et n'est celui d'aucune autre cible."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["=max", "label"], SUR_UN_FIL), prop("Q", 300, 400, ["=max"], {**SUR_UN_FIL, "kind": "gauge"}), prop("A", 480, 300, ["max"], {"var": "v2"}),
                     methode("M", 480, 400, "focus", SUR_UN_FIL), const("c", "string", "jauge", 120, 300), const("n", "f64", 5, 120, 360),
                     prop("L", 660, 300, ["ink"], {**SUR_UN_FIL, "kind": "gauge"}), prop("K", 660, 400, ["ink"], {"var": "v2"})],
         [*(wire(61 + k, ("c", "out"), (nid, "id")) for k, nid in enumerate("PQML")), *(wire(66 + k, ("n", "out"), (nid, "=max")) for k, nid in enumerate("PQ"))])
    expect(titre(page)).to_have_text("Élément reçu")
    expect_no_error(page)
    for theme in ("light", "dark"):
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
        for nid in "PQM":
            vu = peint(page, nid)
            assert vu["onglet"] == vu["trait"] == couleur(page, "--t-string") and vu["signe"] == couleur(page, "--on-color"), (theme, nid, vu)
            assert vu["titre"] == couleur(page, "--ink"), (theme, nid, vu)
    vus = {nid: peint(page, nid) for nid in "PQAM"}
    assert vus["P"]["trace"] == vus["Q"]["trace"] == vus["M"]["trace"] != vus["A"]["trace"]
    for nid in "PQM":
        assert min(vus[nid]["dessin"]) >= 0 and max(vus[nid]["dessin"]) <= 11, (nid, vus[nid])
        boite = page.evaluate("""(id) => {
            const n = document.querySelector('.node[data-id="' + id + '"]');
            const lu = (e) => { const r = e.getBoundingClientRect(); return { g: r.left, d: r.right, h: r.top, b: r.bottom, y: (r.top + r.bottom) / 2, x: (r.left + r.right) / 2 }; };
            return { corps: lu(n.querySelector('.body')), titre: lu(n.querySelector('.nt-title')), onglet: lu(n.querySelector('.aim-tab')),
                     broche: lu(document.querySelector('.pin[data-node="' + id + '"][data-pin="id"] .dot')) };
        }""", nid)
        assert abs(boite["broche"]["x"] - boite["corps"]["g"]) <= 2 and abs(boite["broche"]["y"] - boite["titre"]["y"]) <= 3, (nid, boite)
        assert boite["titre"]["g"] >= boite["onglet"]["d"] and boite["titre"]["d"] <= boite["corps"]["d"], (nid, boite)
    # Un nœud qui vise un cadran, choisi ou reçu : la même hauteur, la même largeur quand la ligne est plus longue que le titre ;
    # l'entrée « ID » ne prend ni rangée ni place.
    cotes = lambda nid: page.locator(f'.node[data-id="{nid}"] .body').evaluate("(e) => [e.width.baseVal.value, e.height.baseVal.value]")  # noqa: E731
    assert cotes("Q")[1] == cotes("A")[1] and cotes("L") == cotes("K"), {nid: cotes(nid) for nid in "QALK"}


def test_l_aide(app):  # noqa: F811
    """L'aide des deux nœuds dit comment viser un élément reçu, d'où vient son ID, et ce que fait un ID que rien ne porte."""
    srv, page = app
    labo(srv, page, [prop("P", 300, 300, ["max"], SUR_UN_FIL), methode("M", 480, 300, "focus", SUR_UN_FIL)])
    expect(titre(page)).to_have_text("Élément reçu")
    titre(page).click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Propriétés")
    for dit in ("Un élément reçu sur un fil", "Un ID que rien ne porte", "est l'erreur −22, qu'une gestion d'erreur attrape ; un texte vide ne vise rien, et ne fait rien"):
        aide(page, "proprietesihm", dit)
    titre(page, "M").click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Méthode")
    aide(page, "methodesihm", "un élément dont l'ID arrive sur un fil")


# --- exécuter ---------------------------------------------------------------------------------------------------------------

def test_un_vi_execute_depuis_sa_face_avant(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant, dans l'éditeur : un même sous-VI règle le cadran, puis la barre, selon l'ID qu'il
    reçoit ; une boucle met les trois voies au vert. Un ID que rien ne porte est une erreur, que le diagramme attrape ici : son
    message nomme l'ID, et le VI continue."""
    srv, page = app
    ouvre(srv, page, "Recu", {"Main": banc(), "Regler": REGLER_ESSAI})
    face(page)
    execute(page, "En cours…")

    def appuie(bouton):
        item(page, bouton).locator(".fe-key, .fe-switch").first.click()

    def regle(cible):
        saisie = item(page, "cible").locator("input.fe-box")
        saisie.fill(cible)
        saisie.press("Enter")
        appuie("regle")

    def affiche(nom, texte):
        expect(item(page, nom).locator("output")).to_have_text(texte)
    assert montre(page, "v:a")["echelle"][-1] == "100" and montre(page, "v:a")["couleur"] == ""
    regle("Voie1")
    affiche("lu_max", "50")
    affiche("lu_unite", "V")
    affiche("faute", "0")
    vu = montre(page, "v:a")
    assert vu["echelle"][-1] == "50" and vu["couleur"] == "var(--err)", vu
    ambre = montre(page, "v:b")["couleur"]
    assert ambre == "var(--led-amber)", ambre
    regle("Voie2")
    affiche("lu_unite", "")
    assert montre(page, "v:b")["couleur"] == "var(--err)"
    regle("Voie9")
    affiche("faute", "-22")
    affiche("quoi", "aucun élément de l'IHM n'a pour ID « Voie9 », et aucune variable de ce nom n'y est montrée")
    appuie("colore")
    expect(item(page, "c").locator(".fe")).to_have_attribute("style", re.compile(r"--t-bool"))
    assert [montre(page, "v:" + v)["couleur"] for v in "abc"] == ["var(--t-bool)"] * 3
    appuie("stop")
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_l_exemple(tmp_path, fenetre):  # noqa: F811
    """DemoVoies dans sa fenêtre : la boucle a donné à chacun des huit boutons rotatifs son nom, son échelle et son repère. Le
    même VI de rappel colore celui qu'on tourne, au clavier ici, et lui seul : vert à son repère, rouge ailleurs. « Tout
    remettre à zéro » les remet et leur rend leur couleur. « Quitter » finit le programme."""
    d = str(tmp_path / "DemoVoies")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVoies"), d)
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "DemoVoies"), largeur=740, hauteur=510)
    voie = lambda k: page.locator(f'.face-item[data-key="v:v{k}"]')                                           # noqa: E731
    dit = lambda texte: expect(page.locator('.face-item[data-key="g:g1"] .fe-box')).to_have_text(texte)       # noqa: E731
    for k, (nom, nominale) in enumerate(zip(NOMS, NOMINALES), 1):
        expect(voie(k).locator(".fe-label")).to_have_text(nom)
        expect(voie(k).locator('[role="slider"]')).to_have_attribute("aria-valuemax", f"{2 * nominale:g}")
        # Le repère, à la moitié de l'échelle : tout en haut.
        assert voie(k).locator(".fe-dial-mark").evaluate("(e) => [e.x1.baseVal.value, e.x2.baseVal.value]") == [75, 75]
    teintes = lambda: [voie(k).locator(".fe").get_attribute("style") for k in range(1, 9)]                    # noqa: E731
    assert teintes() == [None] * 8, teintes()
    voie(5).locator("[tabindex]").first.focus()
    page.keyboard.press("End")
    dit("bus : 10.00 V, hors tolérance")
    expect(voie(5).locator(".fe")).to_have_attribute("style", re.compile(r"--tc: var\(--err\);"))
    for _ in range(10):
        page.keyboard.press("PageDown")
    dit("bus : 5.00 V, bonne")
    expect(voie(5).locator(".fe")).to_have_attribute("style", re.compile(r"--tc: var\(--t-bool\);"))
    assert [k for k, t in enumerate(teintes(), 1) if t] == [5], teintes()
    page.locator('.face-item[data-key="v:v9"] button').click()
    dit("Toutes les voies sont à zéro.")
    expect(voie(5).locator(".fe")).not_to_have_attribute("style", re.compile("--tc"))
    expect(voie(5).locator('[role="slider"]')).to_have_attribute("aria-valuenow", "0")
    assert teintes() == [None] * 8, teintes()
    page.locator('.face-item[data-key="v:v10"] button').click()
    assert i.sortie(20) == 0, i.erreurs
