"""Les méthodes des éléments de l'IHM, à l'écran (format 52 des VI) : ce que les fenêtres font de ce qu'un nœud « Méthode »
ordonne pendant que le programme tourne. Dans la fenêtre d'un programme à face-avant et dans celle d'une vue web dessinée,
jouées par Chromium : l'élément visé reçoit le clavier, tout le texte d'un champ choisi ; un texte, une liste, un tableur
défilent jusqu'à une ligne ; un graphe s'efface et repart de zéro ; des commandes reprennent leur valeur initiale ; la page
s'en va quand le diagramme ferme sa fenêtre. Dans l'éditeur, un VI exécuté depuis sa face-avant : de même, sans prendre le
clavier à qui écrit ailleurs.

Et le nœud lui-même, dans l'éditeur : posé depuis la palette, famille « IHM » ; sa fiche et ses menus règlent ce qu'il vise
— une variable, un élément de la vue web, un décor de la face-avant, la fenêtre — et ce qu'il fait faire, parmi les méthodes
de cette cible ; un fil sur l'entrée d'une méthode ; une cible perdue ; un élément de la vue qui change d'ID, un nœud copié
dans un autre VI ; son dessin, dans les deux thèmes ; l'aide « Méthodes d'un élément de l'IHM ».

Ce que le cœur lit, vérifie et génère d'un nœud « Méthode » est dans tests/test_methodes.py ; ce qui voyage, dans
tests/test_methodes_transport.py ; la fenêtre de bureau, dans tests/test_vue_bureau.py.

    python3 -m pytest tests/test_ui_methodes.py
"""
import json
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

from harness import ROOT
from test_core import cli, wire
from test_face_avant import projet
from test_ihm import avec_ihm
from test_methodes import CONTENEURS, DECORS, DEFILENT, ELEMENTS_A_L_ECRAN, FENETRE, ORDRES_A_L_ECRAN, PLACES, banc_a_l_ecran, methode
from test_ui import aide, app, box_of, browser, open_vi, place  # noqa: F401
from test_ui import wire as tire
from test_ui_elements import autour
from test_ui_face_avant import execute, face, item, utiliser
from test_ui_ihm import ouvre, voit
from test_ui_proprietes import (LABO, LABO_FACE, NIVEAU, VUE_LABO, broches, champ, choix, couleur, dit_et_efface, fautes, fenetre, labo, lignes_du_menu,  # noqa: F401
                                onglets, renomme, sans_fenetre, signe, sous_menu, titre)
from test_ui_structures import expect_no_error, save
from test_ui_variables import idle, inspector
from test_ui_vue_dessinee import ouvre_la_vue, par_le_menu
from test_variables import const, var, wr
from test_vue_web import vue

# --- le programme de ces essais -------------------------------------------------------------------------------------------

# Leur VI et ce que la fenêtre montre : banc_a_l_ecran, tests/test_methodes.py. Les commandes des ordres sont hors de la fenêtre.
DEHORS = [*ORDRES_A_L_ECRAN, "demande", "ferme", "tard", "rang", "stop", "faits", "leve", "repart"]
FACE = [*CONTENEURS, *[{"var": nom, "style": forme, **place} for nom, forme, place in PLACES], *[{"var": nom, "x": 700, "y": 10 + 50 * k} for k, nom in enumerate(DEHORS)]]
ZONE = {"x": 0, "y": 0, "w": 640, "h": 530}
VUE = {"format": 8, "window": {"title": "Banc des méthodes", "w": 640, "h": 530, "stop": "stop"}, "vars": [{"var": nom} for nom in DEHORS if nom != "stop"],
       "items": ELEMENTS_A_L_ECRAN}


class Programmes:
    """Les deux programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            if nom == "Face":
                d = avec_ihm(projet(self.racine, {"Main": (*banc_a_l_ecran("decor"), FACE)}, nom=nom), {"on": True, "title": "Banc des méthodes", "zone": ZONE, "stop": "stop"})
            else:
                d = vue(projet(self.racine, {"Main": banc_a_l_ecran("element")}, nom=nom), VUE, {})
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("methodes"))


@pytest.fixture(params=["Face", "Vue"], ids=["face-avant", "vue"])
def banque(request, programmes, fenetre):  # noqa: F811
    """Le banc, dans la fenêtre d'une face-avant et dans celle d'une vue dessinée : rend (programme, page, cle), où cle(nom)
    est la clé d'un élément de cette fenêtre."""
    i, page = fenetre(programmes[request.param], ZONE["w"], ZONE["h"])
    page.wait_for_selector(".face-item")

    def cle(nom):
        return nom if request.param == "Vue" else ("d:" if nom in DECORS else "v:") + nom
    expect(boite(page, cle("onde"))).to_have_count(1)
    return i, page, cle


def autre_vue(page, change):
    """Recharge la page d'une vue dessinée avec d'autres réglages : change(éléments par ID) modifie ceux que le programme donne à
    la page. Le programme est le même, et n'est pas recompilé."""
    def sert(route):
        reponse = route.fetch()
        modele = reponse.json()
        change({e["id"]: e for e in modele["items"]})
        route.fulfill(response=reponse, json=modele)
    page.unroute("**/vue.json*")
    page.route("**/vue.json*", sert)
    page.reload()
    page.wait_for_selector(".face-item")


def boite(page, cle):
    return page.locator(f'.face-item[data-key="{cle}"]')


def ordonne(i, commande, valeur=True):
    """Règle une commande : son ordre part. Attend que le diagramme l'ait donné."""
    faits = i.valeurs.get("faits", 0)
    code, reponse = i.regle(commande, valeur)
    assert (code, reponse["ok"]) == (200, True), reponse
    voit(i, lambda p: p.valeurs.get("faits", 0) > faits)


# Où est le clavier : la clé de l'élément qui le tient (le plus proche), et ce qui est choisi dans son champ.
CLAVIER = """() => {
  const n = document.activeElement;
  const b = n && n.closest('.face-item');
  return { cle: b ? b.dataset.key : null, choisi: n && n.tagName === 'INPUT' && n.type !== 'checkbox' ? n.value.slice(n.selectionStart, n.selectionEnd) : null,
           onglet: n && n.getAttribute('role') === 'tab' ? n.textContent : null };
}"""


def tient(page, cle):
    """Attend que le clavier soit à cet élément, ou à ce qu'il contient."""
    page.wait_for_function("(cle) => !!document.activeElement.closest('.face-item[data-key=\"' + cle + '\"]')", arg=cle)
    return page.evaluate(CLAVIER)


# La première ligne qu'on voit en entier dans un élément qui défile, et s'il est tout en bas.
PREMIERE = """(b) => {
  const z = b.querySelector('textarea') || b.querySelector('.fe-list') || [...b.querySelectorAll('.fe-body, .fe-body *')].find((n) => n.scrollHeight > n.clientHeight + 4 && getComputedStyle(n).overflowY !== 'visible');
  const bas = z.scrollTop + z.clientHeight >= z.scrollHeight - 1;
  const haut = z.getBoundingClientRect().top + z.clientTop;
  const lignes = z.matches('.fe-table') ? [...z.querySelectorAll('.ft-row')] : z.matches('.fe-list') ? [...z.children] : null;
  if (!lignes) return { ligne: Math.ceil(z.scrollTop / parseFloat(getComputedStyle(z).lineHeight) - 0.05), bas };
  const entete = z.querySelector('.ft-head');
  const sous = entete ? entete.getBoundingClientRect().bottom : haut;
  const vue = lignes.map((l) => [l.getBoundingClientRect().top, l]).filter(([y]) => y >= sous - 1).sort((a, b) => a[0] - b[0])[0]?.[1];   // un tableur ajoute les siennes à la fin
  const mot = vue && /ligne (\\d+)/.exec(vue.textContent);
  return { ligne: mot ? Number(mot[1]) : null, bas };
}"""


def montrees(page, cle):
    return {nom: boite(page, cle(nom)).evaluate(PREMIERE) for nom in DEFILENT}


# --- dans la fenêtre d'un programme ------------------------------------------------------------------------------------------

def test_donner_le_clavier(banque):
    """Le diagramme donne le clavier à un champ : tout son texte est choisi, et la frappe le remplace. À un panneau, à des
    onglets : au premier de ce qu'ils contiennent qui le prend, comme la touche Tab. Un élément grisé, un élément d'un onglet
    qu'on ne montre pas ne le prennent pas : il reste où il est, l'onglet montré ensuite. Celui dont le diagramme lève le grisé
    d'un même trait le prend."""
    i, page, cle = banque
    ordonne(i, "clavier")
    assert tient(page, cle("nom")) == {"cle": cle("nom"), "choisi": "banc", "onglet": None}
    page.keyboard.type("vent")
    page.keyboard.press("Enter")
    voit(i, lambda p: p.valeurs.get("nom") == "vent")
    ordonne(i, "panneau")
    assert tient(page, cle("reglages")) == {"cle": cle("consigne"), "choisi": "2.5", "onglet": None}
    ordonne(i, "onglets")
    assert tient(page, cle("feuillets")) == {"cle": cle("feuillets"), "choisi": None, "onglet": "Un"}
    for commande in ("cache", "bloque"):
        ordonne(i, commande)
        page.evaluate("() => new Promise((f) => setTimeout(f, 200))")             # rien ne doit venir : il n'y a rien d'autre à attendre
        assert page.evaluate(CLAVIER)["cle"] == cle("feuillets"), commande
    # L'onglet montré, « loin » le prend.
    boite(page, cle("feuillets")).locator('[role="tab"]').nth(1).click()
    expect(boite(page, cle("loin"))).to_be_visible()
    assert page.evaluate(CLAVIER)["cle"] == cle("feuillets")
    ordonne(i, "cache", False)
    assert tient(page, cle("loin"))["choisi"] == "1"
    ordonne(i, "leve")
    assert tient(page, cle("bloquee"))["choisi"] == "1"


def test_le_clavier_suit_l_ordre_de_la_touche_tab(programmes, fenetre):  # noqa: F811
    """Dans une vue, un élément peut avoir un rang pour la touche Tab. Le clavier donné à un panneau va au premier de ses
    éléments dans cet ordre, non dans celui de la page ; ni l'élément grisé, ni l'élément invisible qui le précèdent ne le
    retiennent. De même des onglets : l'élément d'un onglet qu'on ne montre pas ne passe pas avant leurs boutons."""
    i, page = fenetre(programmes["Vue"], ZONE["w"], ZONE["h"])

    def rangs(les):
        for rang, nom in enumerate(("loin", "course", "marche", "consigne", "nom"), 1):
            les[nom]["tab"] = rang
        les["nom"].update({"in": "reglages", "x": 10, "y": 125, "w": 100})      # il précède les trois autres dans la page
        les["course"]["dimmed"] = les["marche"]["invisible"] = True
    autre_vue(page, rangs)
    ordonne(i, "panneau")
    assert tient(page, "reglages")["cle"] == "consigne"
    ordonne(i, "onglets")
    assert tient(page, "feuillets") == {"cle": "feuillets", "choisi": None, "onglet": "Un"}


def test_le_clavier_attend_la_fin_d_une_question(banque):
    """Le diagramme donne le clavier à un champ, puis pose une question : la boîte le garde. La réponse donnée, il va au
    champ, et non à ce qui l'avait avant."""
    i, page, cle = banque
    boite(page, cle("consigne")).locator("input").focus()
    code, reponse = i.regle("demande", True)
    assert (code, reponse["ok"]) == (200, True)
    question = page.locator("dialog, [role=dialog], [role=alertdialog]").first
    expect(question).to_contain_text("Continuer ?")
    page.evaluate("() => new Promise((f) => setTimeout(f, 300))")                 # le temps de quelques états : la boîte le garde
    assert page.evaluate(CLAVIER)["cle"] is None
    page.keyboard.press("Enter")
    expect(question).to_have_count(0)
    assert tient(page, cle("nom"))["choisi"] == "banc"


def test_montrer_une_ligne(banque):
    """Un texte à plusieurs lignes, affiché ou saisi, une liste, un tableur défilent jusqu'à la ligne demandée, la première
    de leur zone ; −1, ou un nombre trop grand, montre la dernière. Ce qui a défilé reste où il est tant qu'on n'en demande
    pas une autre : l'utilisateur garde la main."""
    i, page, cle = banque
    expect(boite(page, cle("tableau")).locator(".ft-row").first).to_be_visible()
    assert {nom: v["ligne"] for nom, v in montrees(page, cle).items()} == dict.fromkeys(DEFILENT, 0)
    for rang in (12, 3):
        ordonne(i, "rang", rang)
        page.wait_for_function("([lit, cles, rang]) => cles.every((c) => (0, eval)(lit)(document.querySelector('.face-item[data-key=\"' + c + '\"]')).ligne === rang)",
                               arg=["(" + PREMIERE + ")", [cle(nom) for nom in DEFILENT], rang])
    for rang in (-1, 400):
        ordonne(i, "rang", 1)
        page.wait_for_function("([lit, cles]) => cles.every((c) => !(0, eval)(lit)(document.querySelector('.face-item[data-key=\"' + c + '\"]')).bas)",
                               arg=["(" + PREMIERE + ")", [cle(nom) for nom in DEFILENT]])
        ordonne(i, "rang", rang)
        page.wait_for_function("([lit, cles]) => cles.every((c) => (0, eval)(lit)(document.querySelector('.face-item[data-key=\"' + c + '\"]')).bas)",
                               arg=["(" + PREMIERE + ")", [cle(nom) for nom in DEFILENT]])
    # Il remonte à la main, le programme continue : rien ne le ramène en bas.
    boite(page, cle("liste")).locator(".fe-list").evaluate("(n) => { n.scrollTop = 0; }")
    ordonne(i, "pas", 4)
    expect(boite(page, cle("onde")).locator(".fg")).to_have_attribute("data-points", "2")
    assert boite(page, cle("liste")).evaluate(PREMIERE) == {"ligne": 0, "bas": False}


def test_montrer_une_ligne_hors_de_vue(programmes, fenetre):  # noqa: F811
    """Un élément qu'on ne voit pas — dans un onglet qu'on n'a pas encore ouvert, ou qu'on a quitté — montre la ligne demandée
    dès qu'on y vient ; de deux demandes, la dernière. Il ne la montre qu'une fois : ce que l'utilisateur fait défiler ensuite
    reste où il l'a mis, l'onglet quitté puis repris. Visée par sa variable, une ligne se montre dans tous ses éléments. Un long
    texte dans une petite boîte défile sous son libellé, et ne prend pas sa place."""
    i, page = fenetre(programmes["Vue"], ZONE["w"], ZONE["h"])

    def range_(les):
        les["feuillets"].update({"x": 240, "y": 10, "w": 390, "h": 340})
        for nom, (x, y) in {"journal": (10, 5), "notes": (200, 5), "liste": (10, 150), "tableau": (200, 150)}.items():
            les[nom].update({"in": "feuillets", "page": "deux", "x": x, "y": y, "w": 170})
        les["onde"].update({"kind": "text", "var": "journal", "lines": 5, "y": 380, "w": 160, "h": 130})     # un second élément pour « journal »
    autre_vue(page, range_)
    onglet = boite(page, "feuillets").locator('[role="tab"]')
    lignes = "([lit, cles, rang]) => cles.every((c) => (0, eval)(lit)(document.querySelector('.face-item[data-key=\"' + c + '\"]')).ligne === rang)"
    toutes = ["(" + PREMIERE + ")", list(DEFILENT)]
    for rangs in ((12, 3), (20, 7)):                                              # jamais montrés, puis quittés
        for rang in rangs:
            ordonne(i, "rang", rang)
        page.wait_for_function(lignes, arg=[toutes[0], ["onde"], rangs[-1]])      # celui-là se voit
        assert boite(page, "onde").locator(".fe-label").evaluate("(e) => [e.textContent, e.clientHeight >= 14]") == ["journal", True]
        onglet.nth(1).click()
        page.wait_for_function(lignes, arg=[*toutes, rangs[-1]])
        # Il remonte à la main.
        for nom in DEFILENT:
            boite(page, nom).evaluate("(b) => { (b.querySelector('textarea, .fe-list, .fe-table, .fe-area')).scrollTop = 0; }")
        page.wait_for_function(lignes, arg=[*toutes, 0])
        onglet.nth(0).click()
        expect(boite(page, "liste")).to_be_hidden()
        onglet.nth(1).click()
        expect(boite(page, "liste")).to_be_visible()
        page.evaluate("() => new Promise((f) => setTimeout(f, 200))")             # rien ne doit défiler : il n'y a rien d'autre à attendre
        assert {nom: v["ligne"] for nom, v in montrees(page, str).items()} == dict.fromkeys(DEFILENT, 0)
        onglet.nth(0).click()


def test_effacer_un_graphe(banque):
    """Les courbes d'un graphe déroulant s'effacent — sa valeur initiale, puis cinq écritures : il n'a plus de point, et les
    écritures qui suivent repartent du début, leurs numéros aussi. Une page rechargée ne retrouve que celles-là. Écrit, effacé
    et écrit d'un seul trait, il ne garde que ce qui a suivi."""
    i, page, cle = banque
    graphe = boite(page, cle("onde")).locator(".fg")
    for k in range(1, 6):
        ordonne(i, "pas", k)
    expect(graphe).to_have_attribute("data-points", "6")
    ordonne(i, "efface")
    expect(graphe).to_have_attribute("data-points", "0")
    for k in (7, 8):
        ordonne(i, "pas", k)
    expect(graphe).to_have_attribute("data-points", "2")
    assert graphe.get_attribute("data-view").split(",")[:2] == ["0", "1"]
    page.reload()
    expect(graphe).to_have_attribute("data-points", "2")
    ordonne(i, "repart")
    expect(graphe).to_have_attribute("data-points", "1")
    ordonne(i, "pas", 9)
    expect(graphe).to_have_attribute("data-points", "2")
    assert graphe.get_attribute("data-view").split(",")[:2] == ["0", "1"]


def test_remettre_les_commandes_d_un_panneau(banque):
    """Le diagramme remet les réglages d'un panneau à leur valeur initiale : la fenêtre les montre, et les commandes posées
    ailleurs gardent la leur."""
    i, page, cle = banque
    for nom, texte in (("nom", "vent"), ("consigne", "40")):
        champ_ = boite(page, cle(nom)).locator("input")
        champ_.fill(texte)
        champ_.press("Enter")
    boite(page, cle("marche")).locator(".fe-switch").click()
    voit(i, lambda p: p.valeurs.get("consigne") == 40 and p.valeurs.get("marche") is True and p.valeurs.get("nom") == "vent")
    ordonne(i, "remet")
    expect(boite(page, cle("consigne")).locator("input")).to_have_value("2.5")
    expect(boite(page, cle("marche")).locator(".fe-switch")).to_have_attribute("aria-checked", "false")
    assert boite(page, cle("nom")).locator("input").input_value() == "vent"


def test_un_champ_montre_ce_que_le_programme_y_met(banque):
    """Un champ, une glissière montrent la valeur que le programme leur donne, même s'ils ont le clavier : elle n'attend que la
    fin de ce qu'on y tape. Ce qu'on tape reste, et vaut une fois validé ; après quoi le champ suit de nouveau le programme.
    Tout son texte était choisi : le nouveau l'est aussi, la frappe le remplace. Une frappe reprise, puis le champ quitté : la
    valeur venue entre-temps se montre."""
    i, page, cle = banque
    consigne, nom, course = (boite(page, cle(x)).locator("input").first for x in ("consigne", "nom", "course"))
    consigne.click()
    assert i.regle("consigne", 33)[0] == 200
    expect(consigne).to_have_value("33")
    expect(consigne).to_be_focused()
    # Pendant la frappe : rien ne bouge sous les doigts.
    page.keyboard.press("Control+a")
    page.keyboard.type("45")
    ordonne(i, "remet")
    voit(i, lambda p: p.valeurs.get("consigne") == 2.5)
    page.evaluate("() => new Promise((f) => setTimeout(f, 200))")                 # la page a lu cet état : le champ garde ce qu'on y tape
    expect(consigne).to_have_value("45")
    page.keyboard.press("Enter")
    voit(i, lambda p: p.valeurs.get("consigne") == 45)
    # Validé, le champ a toujours le clavier, tout son texte choisi.
    ordonne(i, "remet", False)
    expect(consigne).to_have_value("2.5")
    assert page.evaluate(CLAVIER) == {"cle": cle("consigne"), "choisi": "2.5", "onglet": None}
    page.keyboard.type("7")
    page.keyboard.press("Enter")
    voit(i, lambda p: p.valeurs.get("consigne") == 7)
    # Une frappe reprise : le texte est celui d'avant, et rien n'est validé en partant.
    nom.click()
    page.keyboard.press("End")
    page.keyboard.type("x")
    page.keyboard.press("Backspace")
    assert i.regle("nom", "vent")[0] == 200
    voit(i, lambda p: p.valeurs.get("nom") == "vent")
    page.evaluate("() => new Promise((f) => setTimeout(f, 200))")
    expect(nom).to_have_value("banc")
    course.focus()
    expect(nom).to_have_value("vent")
    assert i.valeurs["nom"] == "vent"
    page.keyboard.press("ArrowRight")
    voit(i, lambda p: p.valeurs.get("course") == 2)
    ordonne(i, "remet")
    expect(course).to_have_value("1")
    expect(course).to_be_focused()
    # Pris à chaque frappe : ce que le programme renvoie est ce qu'on vient d'écrire, et le texte reste tel qu'on le tape.
    pas = boite(page, cle("pas")).locator("input")
    pas.click()
    page.keyboard.press("Control+a")
    page.keyboard.type("1.")
    voit(i, lambda p: p.valeurs.get("pas") == 1)
    page.evaluate("() => new Promise((f) => setTimeout(f, 200))")                 # la page a lu cet état
    page.keyboard.type("5")
    voit(i, lambda p: p.valeurs.get("pas") == 1.5)
    expect(pas).to_have_value("1.5")


def test_une_glissiere_tenue(banque):
    """Tant qu'on tient une glissière, elle et le nombre à côté restent où la main les a mis, quoi que le programme écrive.
    Lâchée sans qu'elle ait bougé depuis, elle montre la valeur du programme."""
    i, page, cle = banque
    course, nombre = boite(page, cle("course")).locator("input"), boite(page, cle("course")).locator(".fe-readout")
    b = box_of(course)
    long = lambda v: b["x"] + 8 + (b["width"] - 16) * v / 10                          # noqa: E731
    haut = b["y"] + b["height"] / 2
    page.mouse.move(long(1), haut)
    page.mouse.down()
    page.mouse.move(long(4), haut)
    page.mouse.move(long(6), haut)
    voit(i, lambda p: p.valeurs.get("course") == 6)
    ordonne(i, "remet")
    voit(i, lambda p: p.valeurs.get("course") == 1)
    page.evaluate("() => new Promise((f) => setTimeout(f, 200))")                 # la page a lu cet état : rien ne doit bouger
    assert (course.input_value(), nombre.inner_text()) == ("6", "6")
    page.mouse.up()
    expect(course).to_have_value("1")
    expect(nombre).to_have_text("1")
    assert i.valeurs["course"] == 1
    # Reprise, elle vaut ce que la main décide.
    page.mouse.move(long(1), haut)
    page.mouse.down()
    page.mouse.move(long(3), haut)
    page.mouse.up()
    voit(i, lambda p: p.valeurs.get("course") == 3)
    expect(course).to_have_value("3")


def test_un_bouton_rotatif_tenu(programmes, fenetre):  # noqa: F811
    """De même un bouton rotatif. La main qui tourne encore après l'emporte, sans attendre que le programme le dise. Réglé « à la
    validation », ce que la main a choisi l'emporte, une fois lâché, sur ce que le programme y a mis pendant ce temps ; repris
    et lâché au même endroit, il montre la valeur du programme."""
    i, page = fenetre(programmes["Vue"], ZONE["w"], ZONE["h"])

    def rotatif(quand):
        def change(les):
            les["course"].pop("in")
            les["course"].update({"kind": "knob", "x": 260, "y": 310, "w": 150, "h": 150, "when": quand})
            les["onde"].update({"x": 430, "w": 190})
        return change
    chiffres = boite(page, "course").locator(".fe-dial-value")
    un_moment = lambda: page.evaluate("() => new Promise((f) => setTimeout(f, 200))")     # noqa: E731
    autre_vue(page, rotatif("input"))
    expect(chiffres).to_have_text("1")
    page.mouse.move(*autour(page, "course", 0))
    page.mouse.down()
    voit(i, lambda p: p.valeurs.get("course") == 5)
    ordonne(i, "remet")
    voit(i, lambda p: p.valeurs.get("course") == 1)
    un_moment()                                                                   # la page a lu cet état : rien ne doit bouger
    assert chiffres.text_content() == "5"
    page.mouse.up()
    expect(chiffres).to_have_text("1")
    assert i.valeurs["course"] == 1

    page.mouse.move(*autour(page, "course", 0))
    page.mouse.down()
    voit(i, lambda p: p.valeurs.get("course") == 5)
    ordonne(i, "remet")
    voit(i, lambda p: p.valeurs.get("course") == 1)
    un_moment()
    dits = page.evaluate("""([x, y]) => {
      const bouton = document.querySelector('#course .fe-rotary'), dits = [];
      for (const type of ['pointermove', 'pointerup']) {
        bouton.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, bubbles: true }));
        dits.push(bouton.querySelector('.fe-dial-value').textContent);
      }
      return dits;
    }""", [*autour(page, "course", 80)])
    page.mouse.up()
    assert dits[0] == dits[1] and int(dits[0]) > 5, dits
    voit(i, lambda p: p.valeurs.get("course") == int(dits[0]))
    assert i.regle("course", 1)[1]["ok"] is True
    expect(chiffres).to_have_text("1")

    autre_vue(page, rotatif("commit"))
    expect(chiffres).to_have_text("1")
    for programme, lache in ((3, 5), (2, 2)):                                     # réglé, puis pris où il est déjà
        page.mouse.move(*autour(page, "course", 0))
        page.mouse.down()
        expect(chiffres).to_have_text("5")
        assert i.regle("course", programme)[1]["ok"] is True
        voit(i, lambda p, v=programme: p.valeurs.get("course") == v)
        un_moment()
        assert chiffres.text_content() == "5"
        page.mouse.up()
        expect(chiffres).to_have_text(str(lache))
        voit(i, lambda p, v=lache: p.valeurs.get("course") == v)


def test_fermer_la_fenetre(banque):
    """Le diagramme ferme la fenêtre : la page s'en va, ou le dit si le navigateur ne la laisse pas se fermer ; le programme
    finit comme si l'utilisateur l'avait fermée."""
    i, page, _ = banque
    code, reponse = i.regle("ferme", True)
    assert (code, reponse["ok"]) == (200, True)
    assert i.sortie(20) == 0, i.erreurs
    if not page.is_closed():
        expect(page.locator("body")).to_contain_text("Le programme ferme cette fenêtre.")
        expect(page.locator("body")).not_to_contain_text("Programme terminé")


def test_l_exemple(tmp_path, fenetre):  # noqa: F811
    """DemoMethodes dans sa fenêtre, sans toucher la souris entre deux remarques : le champ les reçoit l'une après l'autre, et se
    vide à chaque fois ; le carnet montre toujours la dernière. « Nouvel essai » vide le graphe, qui repart, et remet
    l'amplitude. « Quitter » finit le programme."""
    d = str(tmp_path / "DemoMethodes")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoMethodes"), d)
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page = fenetre(os.path.join(d, "build", "bin", "DemoMethodes"), 660, 410)
    remarque, carnet, graphe = boite(page, "v:v1").locator("input"), boite(page, "v:v7").locator("pre"), boite(page, "v:v6").locator(".fg")
    remarque.click()
    for k in range(12):
        page.keyboard.type(f"remarque {k}")
        page.keyboard.press("Enter")
        expect(carnet).to_contain_text(f"remarque {k}\n")
        expect(remarque).to_have_value("")
        expect(remarque).to_be_focused()
    assert carnet.inner_text().split("\n") == [*[f"remarque {k}" for k in range(12)], ""]
    bas = carnet.evaluate("(n) => [n.scrollHeight > n.clientHeight + 40, n.scrollTop + n.clientHeight >= n.scrollHeight - 1]")
    assert bas == [True, True], bas
    curseur = boite(page, "v:v2").locator("input[type=range]")
    curseur.fill("3")
    voit(i, lambda p: p.valeurs.get("v2") == 3)
    page.wait_for_function("(n) => Number(n.dataset.points) > 40", arg=graphe.element_handle())
    boite(page, "v:v3").locator("button").click()
    page.wait_for_function("(n) => Number(n.dataset.points) < 20", arg=graphe.element_handle())
    expect(curseur).to_have_value("1")
    boite(page, "v:v5").locator("button").click()
    assert i.sortie(20) == 0, i.erreurs


# --- dans l'éditeur : un VI exécuté depuis sa face-avant --------------------------------------------------------------------

def test_dans_l_editeur(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant, dans l'éditeur : ses éléments font ce que le diagramme ordonne. Le clavier ne va
    pas à la face-avant quand on écrit ailleurs dans l'éditeur, ni quand on la dispose, ni à celle d'un autre VI, qu'on regarde
    à sa place ; une question du programme le garde jusqu'à sa réponse. « Fermer la fenêtre » finit le VI."""
    srv, page = app
    ouvre(srv, page, "Methodes", {"Main": (*banc_a_l_ecran("decor"), FACE), "Jumeau": (*banc_a_l_ecran("decor"), FACE)})
    face(page)
    execute(page, "En cours…")
    expect(item(page, "tableau").locator(".ft-row").first).to_be_visible()
    interrupteur = lambda nom: item(page, nom).locator(".fe-key")                 # noqa: E731
    interrupteur("clavier").click()
    assert tient(page, "v:nom")["choisi"] == "banc"
    rang = item(page, "rang").locator("input.fe-box")
    rang.fill("12")
    rang.press("Enter")
    page.wait_for_function("(lit) => (0, eval)(lit)(document.querySelector('.face-item[data-key=\"v:journal\"]')).ligne === 12", arg="(" + PREMIERE + ")")
    pas = item(page, "pas").locator("input.fe-box")
    pas.fill("3")
    pas.press("Enter")
    expect(item(page, "onde").locator(".fg")).to_have_attribute("data-points", "2")
    interrupteur("efface").click()
    expect(item(page, "onde").locator(".fg")).to_have_attribute("data-points", "0")
    # Pendant une question du programme : la boîte garde le clavier, qui va à l'élément une fois la réponse donnée.
    interrupteur("demande").click()
    question = page.locator("dialog, [role=dialog], [role=alertdialog]").first
    expect(question).to_contain_text("Continuer ?")
    page.evaluate("() => new Promise((f) => setTimeout(f, 300))")                 # le temps de quelques états
    assert page.evaluate(CLAVIER)["cle"] is None
    page.keyboard.press("Enter")
    expect(question).to_have_count(0)
    assert tient(page, "v:nom")["choisi"] == "banc"
    # Pendant qu'on écrit dans la recherche de la palette : le clavier y reste.
    faits = item(page, "faits").locator("output")
    avant = faits.inner_text()
    interrupteur("tard").click()
    page.locator("#palette-search").click()
    page.keyboard.type("add")
    expect(faits).not_to_have_text(avant)
    page.evaluate("() => new Promise((f) => setTimeout(f, 200))")                 # l'ordre est donné : quelques états de plus
    assert page.evaluate("() => document.activeElement.id") == "palette-search"
    page.locator("#palette-search").fill("")
    # Pendant qu'on dispose la face-avant : le menu de la feuille y ajoute un texte, même quand le VI tourne.
    avant = faits.inner_text()
    interrupteur("tard").click()
    page.locator(".face-sheet").click(button="right", position={"x": 640, "y": 560})
    page.locator(".menu-item", has_text="Ajouter un texte").click()
    expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))
    expect(faits).not_to_have_text(avant)
    page.evaluate("() => new Promise((f) => setTimeout(f, 200))")
    assert page.evaluate(CLAVIER)["cle"] != "v:nom"
    utiliser(page)
    # Pendant qu'on regarde un autre VI, dont la face-avant a les mêmes éléments : l'ordre part une seconde et demie après son
    # bouton, et rien ne le dit là-bas.
    interrupteur("tard").click()
    open_vi(page, "Jumeau", project="Methodes")
    face(page)
    expect(item(page, "nom")).to_be_visible()
    page.evaluate("() => new Promise((f) => setTimeout(f, 2200))")
    assert page.evaluate(CLAVIER)["cle"] is None
    open_vi(page, "Main", project="Methodes")
    face(page)
    interrupteur("ferme").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- dans l'éditeur : le nœud sur le diagramme ------------------------------------------------------------------------------

# Le VI des essais du nœud « Propriétés », plus un journal de plusieurs lignes et un graphe déroulant.
PLUS = [var("v5", "journal", "string", "out", "un\ndeux"), var("v6", "onde", "f64", "out", 0)]
PLUS_FACE = [{"var": "v5", "x": 40, "y": 240, "w": 180, "h": 90, "lines": 4}, {"var": "v6", "style": "chart", "x": 300, "y": 300}]
PLUS_ACCES = [wr("w5", "v5", 640, 100), wr("w6", "v6", 640, 160)]
CLAVIER_NOM, REMETTRE, EFFACER, MONTRER, DEVANT, FERMER = ("Donner le clavier", "Remettre à la valeur initiale", "Effacer le graphe", "Montrer une ligne", "Mettre au premier plan",
                                                          "Fermer la fenêtre")


def laboratoire(srv, page, noeuds=(), fils=(), **k):
    """« Labo », le projet des essais du nœud « Propriétés », avec le journal et le graphe."""
    LABO.extend(v for v in PLUS if v not in LABO)
    try:
        return labo(srv, page, [*PLUS_ACCES, *noeuds], fils, face_=k.pop("face_", LABO_FACE + PLUS_FACE), **k)
    finally:
        del LABO[-len(PLUS):]


def fait(page, nid="P"):
    """Ce que le nœud dit faire, sur sa première rangée."""
    return page.locator(f'.node[data-id="{nid}"] .nt-call')


def enregistre(srv, page, vi="Main", nom="Labo"):
    """Enregistre, et rend le VI tel que son fichier le garde : son format, et ses nœuds « Méthode » par identifiant."""
    save(page)
    with open(os.path.join(srv.workspace, nom, vi + ".vi.json"), encoding="utf-8") as f:
        data = json.load(f)
    return data["format"], {n["id"]: n["props"] for n in data["diagram"]["nodes"] if n["type"] == "ihmcall"}


def test_poser_le_noeud_depuis_la_palette(app):  # noqa: F811
    """« Méthode d'un élément », de la famille « IHM », se pose depuis la palette : il vise la première variable que l'IHM
    montre, et lui donne le clavier. Le bloc écrit l'ID de sa cible et ce qu'il fait ; sa fiche les choisit ; son aide est
    « Méthodes d'un élément de l'IHM ». Le fichier garde sa cible et sa méthode, et passe au format 52. Dans un VI qui n'a rien
    à viser, il vise la fenêtre."""
    srv, page = app
    laboratoire(srv, page, vis={"Autre": ([], [], [])})
    page.locator("#palette-search").fill("méthode d'un élément")
    expect(page.locator(".pal-item .pal-name").first).to_have_text("Méthode d'un élément")
    page.locator("#palette-search").fill("")
    place(page, "Méthode d'un élément", 300, 300)
    expect(page.locator(".node.k-ihmcall.selected")).to_have_count(1)
    nid = page.locator(".node.k-ihmcall.selected").get_attribute("data-id")
    expect(titre(page, nid)).to_have_text("consigne")
    expect(fait(page, nid)).to_have_text(CLAVIER_NOM)
    noeud = page.locator(f'.node[data-id="{nid}"]')
    assert broches(page, nid) == [] and signe(page, nid) == ("var", "t-f64") and noeud.locator("title").first.text_content() == "Méthode « Donner le clavier » de « consigne »"
    expect(page.locator("#inspector .insp-title")).to_have_text("Méthode")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Variable « consigne »")
    assert inspector(page, "ihmcall-sort").input_value() == "var" and choix(page, "ihmcall-sort") == ["Variable", "Décor", "Élément reçu sur un fil", "Fenêtre"]
    assert inspector(page, "ihmcall-target").input_value() == "v1" and choix(page, "ihmcall-target") == ["consigne", "jauge", "marche", "stop", "journal", "onde"]
    assert inspector(page, "ihmcall-method").input_value() == "focus" and choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE]
    aide(page, "methodesihm", "fait faire quelque chose à un élément de l'IHM pendant que le programme tourne")
    expect_no_error(page)
    assert enregistre(srv, page) == (52, {nid: {"var": "v1", "method": "focus"}})
    open_vi(page, "Autre", project="Labo")
    place(page, "Méthode d'un élément", 300, 300)
    expect(page.locator(".node.k-ihmcall .nt-title")).to_have_text("Fenêtre")
    assert list(enregistre(srv, page, "Autre")[1].values()) == [{"window": True, "method": "reset"}]


def test_la_fiche_du_noeud(app):  # noqa: F811
    """La fiche règle ce que le nœud vise, puis ce qu'il fait faire : les méthodes offertes sont celles de la cible. L'entrée
    d'une méthode est une broche, dont la fiche dit ce qu'elle vaut sans fil. Une autre cible garde la méthode si elle l'a ;
    sinon, celle qui n'est faite que pour elle, ou la première ; le fil d'une entrée perdue tombe, et on le dit. La fenêtre
    n'a pas d'ID : ses méthodes à elle."""
    srv, page = app
    laboratoire(srv, page, [methode("P", 300, 300, "scroll", {"var": "v5"}), const("c", "i32", 3, 120, 340)], [wire(60, ("c", "out"), ("P", "line"))])
    expect(titre(page)).to_have_text("journal")
    expect(fait(page)).to_have_text(MONTRER)
    assert broches(page) == ["▸line:i32"]
    expect(page.locator(".wire")).to_have_count(1)
    titre(page).click()
    expect(inspector(page, "ihmcall-method")).to_have_value("scroll")
    assert choix(page, "ihmcall-method") == [REMETTRE, MONTRER]                        # un texte affiché ne prend pas le clavier
    assert champ(page, "ihmcall-sort") == ("Vise", "Une variable : tous les éléments qui la montrent. Un élément de l'IHM du projet, un décor de la face-avant : celui-là seul. "
                                                   "Un élément reçu sur un fil : celui dont l'ID arrive à l'entrée « ID » du nœud, le même sous-VI servant alors à plusieurs. "
                                                   "La fenêtre : celle du programme, quel que soit le VI d'où il part.")
    assert champ(page, "ihmcall-method") == ("Fait", "L'élément défile jusqu'à cette ligne : la fin d'un journal, la ligne en défaut d'un tableur.")
    expect(inspector(page, "ihmcall-line")).to_have_text("Entrée « ligne » : La première est 0 ; −1, ou un nombre trop grand : la dernière. Sans fil : −1.")
    # Un graphe ne montre pas de ligne : il s'efface ; le fil tombe.
    inspector(page, "ihmcall-target").select_option("v6")
    expect(titre(page)).to_have_text("onde")
    expect(fait(page)).to_have_text(EFFACER)
    expect(page.locator(".toast.info")).to_have_text("Un fil n'a pas pu suivre : il a été retiré.")
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE, EFFACER] and broches(page) == []
    expect(page.locator(".wire")).to_have_count(0)
    expect(inspector(page, "ihmcall-line")).to_have_count(0)
    # Une méthode que la cible suivante a aussi reste.
    inspector(page, "ihmcall-method").select_option("reset")
    expect(fait(page)).to_have_text(REMETTRE)
    inspector(page, "ihmcall-target").select_option("v2")
    expect(titre(page)).to_have_text("jauge")
    expect(fait(page)).to_have_text(REMETTRE)
    assert choix(page, "ihmcall-method") == [REMETTRE]                                 # un cadran ne prend pas le clavier
    # La fenêtre.
    inspector(page, "ihmcall-sort").select_option("window")
    expect(titre(page)).to_have_text("Fenêtre")
    expect(inspector(page, "ihmcall-target")).to_have_count(0)
    expect(page.locator("#inspector .insp-kind")).to_have_text("La fenêtre du programme")
    assert signe(page) == ("window", "decor") and choix(page, "ihmcall-method") == [REMETTRE, DEVANT, FERMER]
    inspector(page, "ihmcall-method").select_option("close")
    expect(fait(page)).to_have_text(FERMER)
    expect_no_error(page)
    assert enregistre(srv, page) == (52, {"P": {"window": True, "method": "close"}})
    # Annuler rend tout, le fil compris.
    for attendu in (REMETTRE, REMETTRE, REMETTRE, EFFACER, MONTRER):
        page.keyboard.press("Control+z")
        expect(fait(page)).to_have_text(attendu)
    expect(page.locator(".wire")).to_have_count(1)
    expect(titre(page)).to_have_text("journal")


def test_les_menus_du_noeud(app):  # noqa: F811
    """Le clic droit sur le nœud choisit ce qu'il vise, et ce qu'il fait faire parmi les méthodes de cette cible ; le choix du
    moment est coché. La fenêtre se vise d'un seul geste. Un fil tiré vers l'entrée d'une méthode y tient. Un nœud qui ne vise
    rien demande d'abord ce qu'il vise."""
    srv, page = app
    laboratoire(srv, page, [methode("P", 300, 300, "reset", {"var": "v5"}), const("c", "i32", 3, 120, 340), methode("Q", 480, 420, "focus", {})])
    expect(titre(page)).to_have_text("journal")
    titre(page).click(button="right")
    assert lignes_du_menu(page)[:2] == ["Viser", "Faire"]
    page.locator(".menu > .menu-item.has-sub", has_text="Faire").click()
    assert lignes_du_menu(page, 1) == ["✓ " + REMETTRE, MONTRER]                       # un texte affiché ne prend pas le clavier
    page.locator(".menu").nth(1).locator(":scope > .menu-item", has_text=MONTRER).click()
    expect(fait(page)).to_have_text(MONTRER)
    tire(page, ("c", "out"), ("P", "line"))
    expect(page.locator(".wire")).to_have_count(1)
    titre(page).click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Viser").click()
    assert lignes_du_menu(page, 1) == ["Variable", "Décor", "Un élément reçu sur un fil", "Fenêtre du programme"]
    page.locator(".menu").nth(1).locator(":scope > .menu-item", has_text="Fenêtre du programme").click()
    expect(titre(page)).to_have_text("Fenêtre")
    expect(fait(page)).to_have_text(REMETTRE)
    titre(page).click(button="right")
    sous_menu(page, "Viser", "Variable", "consigne")
    expect(titre(page)).to_have_text("consigne")
    expect(fait(page)).to_have_text(REMETTRE)                                          # elle vaut pour l'une comme pour l'autre
    # Un texte de la face-avant n'a pas de méthode.
    titre(page).click(button="right")
    sous_menu(page, "Viser", "Décor", "Texte1")
    expect(titre(page)).to_have_text("Texte1")
    expect(fait(page)).to_have_text("méthode à choisir")
    expect(page.locator('.node[data-id="P"]')).to_have_class(re.compile(r"\bmissing\b"))
    titre(page).click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Faire").click()
    assert lignes_du_menu(page, 1) == ["Rien à faire faire à cette cible"]
    page.keyboard.press("Escape")
    titre(page, "Q").click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Faire").click()
    assert lignes_du_menu(page, 1) == ["Choisissez d'abord ce qu'il vise"]
    page.keyboard.press("Escape")
    titre(page).click()
    expect(fautes(page)).to_have_text(["Ce nœud n'appelle aucune méthode : choisissez-en une dans sa fiche."])
    assert enregistre(srv, page) == (52, {"P": {"decor": "d1"}, "Q": {"method": "focus"}})


def test_une_vue_web_et_une_cible_perdue(app):  # noqa: F811
    """Dans un projet à vue web dessinée, le nœud vise un élément de la vue par son ID, une variable globale. Une méthode que
    la cible n'a pas se voit dans la liste, et l'analyse prévient. Un élément que la vue n'a plus : le nœud est marqué, et sa
    fiche garde l'ID introuvable."""
    srv, page = app
    laboratoire(srv, page, [methode("P", 300, 300, "focus", {"element": "titre"}), methode("Q", 480, 300, "reset", {"global": "g1"}), methode("X", 480, 380, "focus", {"element": "perdu"})],
                modele=VUE_LABO, variables=NIVEAU)
    expect(titre(page, "Q")).to_have_text("niveau")
    assert signe(page, "Q") == ("global", "t-f64") and signe(page, "P") == ("text", "decor")
    titre(page).click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Élément de la vue « titre »")
    assert choix(page, "ihmcall-sort") == ["Variable", "Variable globale", "Élément de la vue", "Décor", "Élément reçu sur un fil", "Fenêtre"]
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM + " (pas une méthode de cette cible)"]
    expect(page.locator("#inspector .insp-diag.warning")).to_have_text(
        ["« Donner le clavier » n'est pas une méthode de l'élément « titre » (un texte). Ce nœud ne fait rien. Choisissez une autre méthode, ou une autre cible."])
    inspector(page, "ihmcall-target").select_option("arret")
    expect(titre(page)).to_have_text("arret")
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE] and inspector(page, "ihmcall-method").input_value() == "focus"
    expect(page.locator("#inspector .insp-diag.warning")).to_have_count(0)
    expect(titre(page, "X")).to_have_text("perdu")
    expect(page.locator('.node[data-id="X"]')).to_have_class(re.compile(r"\bmissing\b"))
    titre(page, "X").click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Cible introuvable")
    assert choix(page, "ihmcall-target")[0] == "perdu (introuvable)"
    expect(fautes(page)).to_have_text(["L'IHM « principale » n'a pas, ou n'a plus, d'élément « perdu ». Choisissez la cible de ce nœud dans sa fiche, ou supprimez-le. Ou "
                                       "redonnez cet ID à l'élément, dans l'éditeur de la vue."])


def test_avant_que_l_analyse_reponde(app):  # noqa: F811
    """Un élément que l'analyse ne connaît pas encore — le projet vient de s'ouvrir, l'élément vient d'être posé — : la fiche
    offre les méthodes de sa sorte, d'après la table des éléments. Un graphe s'efface ; un panneau prend le clavier et se
    remet ; un cadre n'a rien à faire."""
    srv, page = app
    retenues = []
    page.route("**/api/check*", retenues.append)   # l'analyse est demandée, et ne répond pas
    panneau = {"id": "d3", "kind": "panel", "x": 40, "y": 420, "w": 200, "h": 120, "text": "Réglages"}
    laboratoire(srv, page, [methode("P", 300, 300, "clear", {"var": "v6"})], face_=[*LABO_FACE, *PLUS_FACE, panneau])
    titre(page).click()
    expect(inspector(page, "ihmcall-method")).to_have_value("clear")
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE, EFFACER]
    inspector(page, "ihmcall-sort").select_option("decor")
    inspector(page, "ihmcall-target").select_option("d3")
    expect(fait(page)).to_have_text(CLAVIER_NOM)
    expect(inspector(page, "ihmcall-method")).to_have_value("focus")
    assert choix(page, "ihmcall-method") == [CLAVIER_NOM, REMETTRE]
    inspector(page, "ihmcall-target").select_option("d2")
    expect(fait(page)).to_have_text("méthode à choisir")
    assert retenues


def test_le_noeud_suit_un_element_qui_change_d_id(app):  # noqa: F811
    """Un élément de la vue web change d'ID : les nœuds « Méthode » qui le visent suivent, dans tous les VI du projet, comme
    les nœuds « Propriétés »."""
    srv, page = app
    laboratoire(srv, page, [methode("P", 300, 300, "focus", {"element": "arret"})], modele=VUE_LABO, variables=NIVEAU,
                vis={"Autre": ([methode("A", 300, 300, "reset", {"element": "arret"})], [], [])})
    expect(titre(page)).to_have_text("arret")
    ouvre_la_vue(page, "Labo")
    idle(page)
    renomme(page, "arret", "quitter")
    dit_et_efface(page, "« arret » devient « quitter » : ce qui le vise dans « Main », « Autre » suit, à enregistrer avec la vue.")
    assert onglets(page) == ["Main•", ">IHM•", "Autre•"]
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    for vi, props in (("Main", {"P": {"element": "quitter", "method": "focus"}}), ("Autre", {"A": {"element": "quitter", "method": "reset"}})):
        with open(os.path.join(srv.workspace, "Labo", vi + ".vi.json"), encoding="utf-8") as f:
            assert {n["id"]: n["props"] for n in json.load(f)["diagram"]["nodes"] if n["type"] == "ihmcall"} == props


def test_copier_dans_un_autre_vi(app):  # noqa: F811
    """Collé dans un autre VI, le nœud y vise la même variable, créée à l'identique, comme celle d'un accès, ou le décor qui a
    le même ID ; celui qui vise la fenêtre la vise encore. Seul ce dernier peut devenir un sous-VI."""
    srv, page = app
    panneau = {"id": "d3", "kind": "panel", "x": 40, "y": 420, "w": 200, "h": 120, "text": "Réglages"}
    laboratoire(srv, page, [methode("P", 300, 300, "scroll", {"var": "v5"}), methode("F", 300, 400, "close", FENETRE), methode("D", 300, 500, "focus", {"decor": "d3"})],
                face_=[*LABO_FACE, *PLUS_FACE, panneau], vis={"Autre": ([], [], [], [dict(panneau, id="d8")])})
    expect(titre(page)).to_have_text("journal")
    expect(titre(page, "D")).to_have_text("Panneau1")
    titre(page).click()
    for autre in "FD":
        titre(page, autre).click(modifiers=["Shift"])
    expect(page.locator(".node.selected")).to_have_count(3)
    page.keyboard.press("Control+c")
    open_vi(page, "Autre", project="Labo")
    page.keyboard.press("Control+v")
    expect(page.locator(".node.k-ihmcall")).to_have_count(3)
    assert sorted(page.locator(".node.k-ihmcall .nt-title").all_text_contents()) == ["Fenêtre", "Panneau1", "journal"]
    save(page)
    with open(os.path.join(srv.workspace, "Labo", "Autre.vi.json"), encoding="utf-8") as f:
        data = json.load(f)
    assert [v["name"] for v in data["variables"]] == ["journal"]
    assert sorted(json.dumps(n["props"], sort_keys=True) for n in data["diagram"]["nodes"]) == sorted(
        [json.dumps({"var": data["variables"][0]["id"], "method": "scroll"}, sort_keys=True), '{"method": "close", "window": true}', '{"decor": "d8", "method": "focus"}'])
    # Dans un sous-VI.
    open_vi(page, "Main", project="Labo")
    titre(page).click()
    titre(page).click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    expect(page.locator(".toast.error")).to_have_text(
        "La sélection contient un nœud « Méthode » qui vise une variable ou un décor de ce VI : dans un sous-VI, il n'agirait plus sur cet élément. "
        "Une variable globale, un élément de l'IHM du projet, un élément reçu sur un fil se visent de partout.")
    expect(page.locator(".dialog")).to_have_count(0)
    page.locator(".toast").evaluate_all("(els) => els.forEach((e) => e.remove())")
    titre(page, "F").click()
    titre(page, "F").click(button="right")
    page.locator(".menu-item", has_text="Créer un sous-VI").click()
    page.locator(".dialog input").fill("Fin")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".toast", has_text="Sous-VI « Fin » créé")).to_be_visible()
    expect(page.locator('.node[data-id="F"]')).to_have_count(0)
    assert list(enregistre(srv, page)[1]) == ["P", "D"] and list(enregistre(srv, page, "Fin")[1].values()) == [{"window": True, "method": "close"}]


def test_l_aspect_du_noeud(app):  # noqa: F811
    """Le nœud a l'allure de « Propriétés » — un onglet à la couleur de ce qu'il vise, un pictogramme, l'ID — et, derrière une
    flèche, ce qu'il fait. La fenêtre a son signe, et le gris des décors. Une cible perdue a son titre en rouge. De même dans
    le thème sombre."""
    srv, page = app
    laboratoire(srv, page, [methode("A", 300, 240, "focus", {"var": "v1"}), methode("L", 300, 320, "scroll", {"var": "v5"}), methode("W", 480, 240, "close", FENETRE),
                            methode("X", 480, 320, "focus", {"var": "v9"})])
    expect(titre(page, "W")).to_have_text("Fenêtre")
    lu = page.evaluate("""() => Object.fromEntries(['A', 'L', 'W', 'X'].map((id) => {
        const n = document.querySelector('.node[data-id="' + id + '"]');
        return [id, [...n.querySelectorAll('.nt-title, .nt-call, .nt-pin')].map((e) => e.textContent)];
    }))""")
    assert lu == {"A": ["consigne", CLAVIER_NOM], "L": ["journal", MONTRER, "ligne"], "W": ["Fenêtre", FERMER], "X": ["variable ?", CLAVIER_NOM]}, lu
    assert {nid: signe(page, nid) for nid in "ALWX"} == {"A": ("var", "t-f64"), "L": ("var", "t-string"), "W": ("window", "decor"), "X": ("var", "t-unknown")}
    for theme in ("light", "dark"):
        page.evaluate("(t) => { document.documentElement.dataset.theme = t; }", theme)
        for nid, nom in (("A", "--t-f64"), ("L", "--t-string"), ("W", "--slate"), ("X", "--t-unknown")):
            vu = page.evaluate("""(id) => {
                const n = document.querySelector('.node[data-id="' + id + '"]');
                const lu = (quoi, cle) => getComputedStyle(n.querySelector(quoi))[cle];
                return { onglet: lu('.aim-tab', 'fill'), trait: lu('.body', 'stroke'), titre: lu('.nt-title', 'fill'), fleche: lu('.call-sign', 'fill'), mot: lu('.nt-call', 'fill') };
            }""", nid)
            assert vu["onglet"] == couleur(page, nom) and vu["trait"] == couleur(page, "--err" if nid == "X" else nom), (theme, nid, vu)
            assert vu["titre"] == couleur(page, "--err" if nid == "X" else "--ink") and vu["mot"] == couleur(page, "--ink"), (theme, nid, vu)
            assert vu["fleche"] == couleur(page, nom), (theme, nid, vu)
    # Ce qui est écrit tient dans le nœud, de la flèche au dernier mot.
    dehors = page.evaluate("""() => [...document.querySelectorAll('.node.k-ihmcall')].filter((n) => {
        const b = n.querySelector('.body').getBBox();
        return [...n.querySelectorAll('.nt-title, .nt-call, .nt-pin, .call-sign')].some((e) => { const c = e.getBBox(); return c.x < b.x || c.x + c.width > b.x + b.width || c.y + c.height > b.y + b.height; });
    }).map((n) => n.dataset.id)""")
    assert dehors == [], dehors
