"""Les popups, à l'écran (après la 0.62). Dans l'éditeur : le groupe « Popup » de la famille IHM et son aide ; la fiche d'une popup, où
s'écrivent son titre, son texte, ses cases, où se choisit sa nature par son logo ; le bloc, qui montre l'un et l'autre ; « Voir la
popup », sans rien compiler ; les deux thèmes. Puis une même suite de popups, à laquelle on répond au clavier et à la souris dans
les quatre pages qui les montrent : la face-avant d'un VI exécuté dans l'éditeur, la fenêtre d'un programme, une vue dessinée, une
page écrite à la main, dont la feuille de style déforme tout ce qu'elle trouve. Enfin les notifications, une fenêtre trop petite,
plusieurs fenêtres, et l'exemple DemoPopups.

Le cœur : tests/test_popups.py ; le serveur du programme : tests/test_popups_transport.py ; la fenêtre de bureau :
tests/test_vue_bureau_popups.py.

    python3 -m pytest tests/test_ui_popups.py
"""
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

from test_core import cli, node, wire
from test_face_avant import projet
from test_ihm import avec_ihm
from test_ihm_transport import Ihm
from test_popups import EXEMPLE, LONGUES, NATURES, RENDU, SUITE, avis, deux_fenetres, rendu, suite
from test_ui import aide, app, box_of, browser, center, new_project, pin, place, saved_vi  # noqa: F401
from test_ui_face_avant import face, lu
from test_ui_fenetres import Banc
from test_ui_fenetres import fenetre as fenetres  # noqa: F401
from test_ui_ihm import ferme, fenetre, ouvre, sans_fenetre, voit  # noqa: F401
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save
from test_ui_vue_web import PAGE_HABILLEE
from test_variables import const, rd
from test_vue_web import vue

ZONE = {"x": 0, "y": 0, "w": 620, "h": 460}
JOURNAL = {"kind": "popup", "x": 20, "y": 500, "w": 300, "h": 200, "text": "Journal", "shown": True}

# Où chaque chose d'une popup se trouve, dans la popup.
PLACES = """(b) => {
  const o = b.getBoundingClientRect(), r = (e) => { const x = e.getBoundingClientRect(); return [x.left - o.left, x.top - o.top, x.width, x.height].map((v) => Math.round(v)); };
  return [[Math.round(o.width), Math.round(o.height)], ...[...b.querySelectorAll('h3, p, button, input, select, textarea, label, svg, output, .prog-hint, .prog-unit, .prog-left')].map((e) => [e.tagName, ...r(e)])];
}"""


def joue(page, boite, vu=None):
    """Répond à toute la suite, comme on le ferait : au clavier là où il suffit, à la souris ailleurs. vu : appelée quand chaque popup
    est là, avant qu'on y touche."""
    titre, texte, premier, dit = boite.locator("h3"), boite.locator(".prog-text"), boite.locator("button[type=submit]"), boite.locator(".prog-hint")
    touche = page.keyboard.press

    def arrive(quoi, nature=None, dans=titre):
        """La popup qui dit cela, par son titre ou son texte, est là ; avec le logo de sa nature, si elle en a une."""
        expect(dans).to_have_text(quoi)
        expect(boite).to_have_count(1)
        logo = boite.locator(".prog-logo")
        expect(logo).to_have_count(1 if nature else 0)
        if nature:
            expect(logo).to_have_attribute("aria-label", NATURES[nature])
        if vu:
            vu(boite)

    # Trois boutons : A, à droite, a le clavier. Elle n'est pas de celles qu'on referme sans répondre.
    arrive("Banc", "warning")
    expect(texte).to_have_text("Prêt ? Tout est branché.")
    assert boite.locator(".filaire-boutons button").all_inner_texts() == ["Plus tard", "Non", "Oui"] and boite.locator(".prog-cross").count() == 0
    expect(premier).to_be_focused()
    touche("Escape")
    expect(titre).to_have_text("Banc")
    boite.get_by_role("button", name="Plus tard").click()
    # Des cases : A attend qu'elles le soient toutes ; le clavier est à la première qui ne l'est pas.
    arrive("Avant de démarrer")
    cases = boite.locator("input[type=checkbox]")
    assert [c.is_checked() for c in cases.all()] == [True, False, False]
    expect(premier).to_be_disabled()
    expect(dit).to_have_text("Cochez toutes les cases pour continuer.")
    expect(cases.nth(1)).to_be_focused()
    touche("Enter")
    touche("Control+Enter")
    expect(titre).to_have_text("Avant de démarrer")
    touche("Space")
    expect(premier).to_be_disabled()
    boite.get_by_text("Câble", exact=True).click()
    expect(premier).to_be_enabled()
    expect(dit).to_have_text("")
    cases.nth(0).uncheck()
    expect(premier).to_be_disabled()
    cases.nth(0).check()
    touche("Enter")
    arrive("Voies")
    expect(dit).to_have_text("Cochez au moins une case pour continuer.")
    cases.nth(1).check()
    premier.click()
    # Une réponse parmi plusieurs, qu'il faut choisir ; dans une liste qui se déplie, qui peut n'en rien dire ; un bouton chacune.
    arrive("Cycle", "question")
    expect(premier).to_be_disabled()
    expect(dit).to_have_text("Choisissez une réponse pour continuer.")
    expect(boite.locator("input[type=radio]").first).to_be_focused()
    boite.get_by_text("aucun", exact=True).click()
    touche("ArrowUp")
    touche("Enter")
    arrive("Voie")
    assert boite.locator("select option").all_inner_texts() == ["Choisir…", "A", "B"]
    boite.locator("select").select_option("B")
    boite.locator("select").select_option("Choisir…")
    premier.click()
    arrive("Et ensuite ?")
    assert premier.count() == 0 and boite.locator(".prog-answer").all_inner_texts() == ["Continuer", "Recommencer"]
    expect(boite.locator(".prog-answer").first).to_be_focused()
    touche("Tab")
    touche("Enter")
    # Un texte à écrire, six lettres au plus ; un autre, caché ; un troisième, sur plusieurs lignes, où Entrée va à la ligne.
    arrive("Votre nom", "info", texte)
    champ = boite.locator(".prog-input")
    expect(champ).to_be_focused()
    expect(champ).to_have_attribute("placeholder", "Prénom")
    expect(premier).to_be_disabled()
    expect(dit).to_have_text("Écrivez quelque chose pour continuer.")
    page.keyboard.type("Zoé Martin")
    expect(champ).to_have_value("Zoé Ma")
    touche("Enter")
    arrive("Code")
    expect(champ).to_have_attribute("type", "password")
    page.keyboard.type("1234")
    expect(champ).to_have_value("1234")
    boite.get_by_role("button", name="Annuler").click()
    arrive("Remarques")
    page.keyboard.type(", deux")
    touche("Enter")
    page.keyboard.type("trois")
    expect(champ).to_have_value("un, deux\ntrois")
    touche("Control+Enter")
    # Un nombre : ses bornes se disent d'avance, et ce qui n'y va pas quand on valide ; un curseur ; un entier.
    arrive("Tension")
    expect(boite.locator(".prog-unit")).to_have_text("V")
    expect(dit).to_have_text("Un nombre de 0 à 24.")
    page.keyboard.type("30")
    touche("Enter")
    expect(dit).to_have_text("Un nombre de 0 à 24 est attendu.")
    page.keyboard.type("douze")
    expect(dit).to_have_text("Un nombre de 0 à 24.")
    touche("Enter")
    expect(dit).to_have_text("Un nombre est attendu, par exemple 12 ou 3,5.")
    page.keyboard.type("12,5")
    touche("Enter")
    arrive("Consigne", "success")
    expect(boite.locator("input[type=range]")).to_be_focused()
    expect(boite.locator("output")).to_have_text("5")
    touche("ArrowRight")
    expect(boite.locator("output")).to_have_text("5.5")
    touche("ArrowRight")
    touche("Enter")
    arrive("Rang")
    expect(champ).to_have_value("2")
    page.keyboard.type("7,5")
    touche("Enter")
    expect(dit).to_have_text("Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.")
    page.keyboard.type("0x7")
    touche("Enter")
    # Celles qui se ferment d'elles-mêmes disent dans combien de temps ; celle qui n'a pas de bouton a une croix.
    arrive("Elle se ferme seule.", dans=texte)
    expect(boite.locator(".prog-left")).to_have_text(re.compile(r"^Se ferme dans [123] s$"))
    expect(texte).to_have_text("A, au bout du temps.", timeout=10000)
    arrive("A, au bout du temps.", "error", texte)
    expect(premier).to_have_text(re.compile(r"^OK \([123]\)$"))
    expect(titre).to_have_text("Une croix", timeout=10000)
    arrive("Une croix")
    expect(boite.locator(".prog-cross")).to_be_focused()
    touche("Escape")
    expect(boite).to_have_count(0)


# --- les programmes -------------------------------------------------------------------------------------------------------------------



def choisir():
    """Le programme des deux fenêtres, où « note » va à un bloc de fichiers : son champ a un petit dossier."""
    noeuds, fils, variables = deux_fenetres()
    return [*noeuds, rd("rn", "note", 1300, 40), node("ex", "file.exists", 1500, 40)], [*fils, wire(90, ("rn", "out"), ("ex", "p"))], variables


def projet_de(racine, nom):
    """Le projet d'un de ces programmes ; le début de son nom dit son IHM : une face-avant, une vue dessinée, une page écrite à la main."""
    sorte, quoi = re.fullmatch(r"(Face|Vue|Page)(\w+)", nom).groups()
    vi = {"Suite": suite, "Avis": avis, "Fenetres": deux_fenetres, "Choisir": choisir, "Longues": lambda: suite(LONGUES)}[quoi]()
    deux, arret = quoi in ("Fenetres", "Choisir"), {"stop": "stop"} if quoi in ("Avis", "Fenetres", "Choisir") else {}
    d = projet(racine, {"Main": (*vi, [{"var": "note", "x": 20, "y": 20}, {**JOURNAL, "id": "Journal", "name": "Journal"}, {"var": "nom", "in": "Journal", "x": 10, "y": 10}]) if deux else vi}, nom=nom)
    if sorte == "Face":
        return avec_ihm(d, {"on": True, "title": "Popups", "zone": ZONE, **arret})
    fenetre_ = {"title": "Popups", "w": ZONE["w"], "h": ZONE["h"], **arret}
    if sorte == "Page":
        return vue(d, {"page": "index.html", "window": fenetre_}, {"index.html": PAGE_HABILLEE})
    elements = [{"id": "e_note", "kind": "text", "var": "note", "x": 20, "y": 20}, {**JOURNAL, "id": "Journal"}, {"id": "e_nom", "kind": "text", "var": "nom", "in": "Journal", "x": 10, "y": 10}]
    return vue(d, {"format": 12, "window": fenetre_, "items": elements if deux else []}, {})


class Programmes:
    """Les programmes de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = projet_de(self.racine, nom) if nom != "DemoPopups" else shutil.copytree(EXEMPLE, os.path.join(self.racine, nom), ignore=shutil.ignore_patterns("build"))
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("popups"))


def boite_de(page, nom):
    return page.locator(".prog-dialog" if nom.startswith("Face") else "dialog.filaire-boite")


# --- la même suite, dans chaque page ---------------------------------------------------------------------------------------------------

def test_dans_la_fenetre_d_un_programme(programmes, fenetre):  # noqa: F811
    """La fenêtre d'un programme dont l'IHM est une face-avant : ses popups s'y ouvrent l'une après l'autre, et le diagramme reçoit ce
    qu'on y répond."""
    i, page = fenetre(programmes["FaceSuite"], largeur=ZONE["w"], hauteur=ZONE["h"])
    joue(page, boite_de(page, "Face"))
    expect(page.locator("#ihm-status")).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0
    assert rendu(i.sorties) == RENDU


def test_dans_une_vue(programmes, fenetre):  # noqa: F811
    """Dans une vue dessinée, et dans une page écrite à la main dont la feuille de style grossit les titres, élargit les boutons et cache
    les paragraphes : les mêmes popups, chaque chose à la même place, et les mêmes réponses."""
    vues = {}
    for nom in ("VueSuite", "PageSuite"):
        i, page = fenetre(programmes[nom], largeur=ZONE["w"], hauteur=ZONE["h"])
        vues[nom] = []
        joue(page, boite_de(page, nom), lambda b, nom=nom: vues[nom].append(b.evaluate(PLACES)))
        voit(i, lambda p: p.fini)
        ferme(page)
        assert i.sortie() == 0
        assert rendu(i.sorties) == RENDU, nom
    assert len(vues["VueSuite"]) == len(SUITE)
    for (_, reglages, _), ici, la in zip(SUITE, vues["VueSuite"], vues["PageSuite"]):
        assert ici == la, reglages


def test_sur_la_face_avant_de_l_editeur(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant : ses popups s'y ouvrent, par-dessus la feuille ; ses sorties montrent ce qu'on a répondu."""
    srv, page = app
    ouvre(srv, page, "Popups", {"Main": suite()})
    face(page)
    page.locator("#face-run").click()
    boite = page.locator("#face .prog-dialog")
    expect(boite).to_be_visible(timeout=120000)
    assert page.locator(".face-scroll").evaluate("(e) => e.inert") is True
    joue(page, boite)
    expect(page.locator("#face-state")).to_have_text("Terminé", timeout=30000)
    assert page.locator(".face-scroll").evaluate("(e) => e.inert") is False
    vus = {nom: lu(page, nom) for nom in RENDU if RENDU[nom] not in ("true", "false") and not RENDU[nom].startswith("[")}
    assert vus == {nom: RENDU[nom].replace("\n", " ") for nom in vus} and len(vus) > 12
    # « Arrêter » retire la popup avec le VI ; ses notifications s'en vont aussi. C'est un arrêt, pas une erreur, même si l'éditeur n'a pas
    # encore relu où en est sa tâche : la popup s'ouvre souvent avant.
    expect(page.locator("#face-run")).to_be_enabled()
    en_route = []
    page.route(re.compile(r"/api/job\?"), en_route.append)
    page.locator("#face-run").click()
    expect(boite.locator("h3")).to_have_text("Banc", timeout=60000)
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté", timeout=30000)
    expect(boite).to_have_count(0)
    for route in en_route:
        route.continue_()


# --- les notifications --------------------------------------------------------------------------------------------------------------------

def coin(page, carte):
    """De quels bords de la fenêtre une notification est le plus près, et à quelle distance."""
    b, taille = box_of(carte), page.viewport_size
    haut, bas, gauche, droite = b["y"], taille["height"] - b["y"] - b["height"], b["x"], taille["width"] - b["x"] - b["width"]
    return ("t" if haut < bas else "b") + ("l" if gauche < droite else "r"), round(min(haut, bas)), round(min(gauche, droite))


@pytest.mark.parametrize("sorte", ["Face", "Vue"])
def test_les_notifications(programmes, fenetre, sorte):  # noqa: F811
    """Chacune dans son coin, la dernière au plus près de lui, cinq au plus : la plus ancienne laisse sa place. Elles n'empêchent pas
    d'agir dessous. Une croix en ferme une, et le programme le sait ; la page rechargée ne montre que celles qui restent. Celle qui a un
    temps s'en va d'elle-même, sauf sous la souris de qui la lit."""
    i, page = fenetre(programmes[sorte + "Avis"], largeur=900, hauteur=460)
    cartes = page.locator(".prog-notice")
    expect(cartes).to_have_count(5)
    page.wait_for_timeout(250)                                                              # leur fondu
    une = lambda k: cartes.filter(has_text=f"Avis {k}")  # noqa: E731
    expect(une(1)).to_have_count(0)
    places = {k: coin(page, une(k)) for k in range(2, 7)}
    assert {k: p[0] for k, p in places.items()} == {2: "tr", 3: "tr", 4: "tl", 5: "br", 6: "bl"}, places
    assert places[3][1:] == (12, 12) and places[2][1] > 12 + box_of(une(3))["height"] and places[4][1:] == (12, 12) and places[5][1:] == places[6][1:] == (40, 12), places
    assert [(une(k).get_attribute("role"), une(k).locator(".prog-logo").get_attribute("aria-label")) for k in range(2, 7)] == [
        ("status", "Information"), ("alert", "Erreur"), ("status", "Réussite"), ("alert", "Avertissement"), ("status", "Question")]
    # Entre elles, on clique dans ce qui est dessous.
    dessous = page.evaluate("(p) => document.elementFromPoint(p.x, p.y)?.closest('.prog-notices, .filaire-avis') === null", {"x": 450, "y": 20})
    assert dessous is True
    une(3).locator(".prog-cross").click()
    expect(une(3)).to_have_count(0)
    voit(i, lambda p: [n["title"] for n in p.dernier.get("notices", [])] == ["Avis 2", "Avis 4", "Avis 5", "Avis 6"])
    page.reload()
    expect(cartes).to_have_count(4)
    une(4).locator(".prog-cross").click()
    expect(cartes).to_have_count(3)
    # Chaque état les redit toutes : elles ne se montrent qu'une fois. Celle de deux secondes reste tant que la souris est sur elle.
    i.regle("encore", True)
    breve = cartes.filter(has_text="Encore")
    expect(breve).to_have_count(1)
    expect(cartes).to_have_count(4)
    page.mouse.move(*center(breve))
    page.wait_for_timeout(2600)
    expect(breve).to_have_count(1)
    # La sixième prend la place de la plus ancienne.
    for voulu, vues in ((False, 2), (True, 3)):
        i.regle("encore", voulu)
        expect(breve).to_have_count(vues)
    expect(cartes).to_have_count(5)
    expect(une(2)).to_have_count(0)
    page.mouse.move(450, 230)
    expect(breve).to_have_count(0, timeout=6000)
    expect(cartes).to_have_count(2)
    i.regle("stop", True)
    expect(page.locator("#ihm-status" if sorte == "Face" else "#filaire-etat")).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


# --- une petite fenêtre, plusieurs fenêtres -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sorte", ["Face", "Vue"])
def test_une_petite_fenetre(programmes, fenetre, sorte):  # noqa: F811
    """Dans une fenêtre bien plus petite que son contenu, une popup reste entière : son texte et sa liste défilent, ses boutons passent
    à la ligne et se voient. La réponse du départ se voit d'emblée, au bout d'une longue liste."""
    i, page = fenetre(programmes[sorte + "Longues"], largeur=340, hauteur=300)
    boite = boite_de(page, sorte)

    def entiere():
        b = box_of(boite)
        assert b["x"] >= 0 and b["y"] >= 0 and b["x"] + b["width"] <= 340 and b["y"] + b["height"] <= 300, b
        for bouton in boite.locator(".filaire-boutons button, .prog-cross").all():
            r = box_of(bouton)
            assert r["x"] >= b["x"] and r["x"] + r["width"] <= b["x"] + b["width"], (bouton.inner_text(), r, b)

    def se_voit(element):
        """L'élément est-il dans ce que sa liste, et la fenêtre, montrent ?"""
        assert element.evaluate("(e) => { const r = e.getBoundingClientRect(); const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e === t || e.contains(t) || t?.contains(e); }")

    expect(boite).to_contain_text("Ligne 40")
    entiere()
    boite.get_by_role("button", name="Ne rien faire").click()
    expect(boite.locator("input[type=checkbox]")).to_have_count(25)
    entiere()
    expect(boite.locator("input[type=checkbox]").nth(20)).to_be_focused()                       # la première qui n'est pas cochée
    se_voit(boite.locator("input[type=checkbox]").nth(20))
    page.keyboard.press("Enter")
    expect(boite.locator("input[type=radio]")).to_have_count(30)
    entiere()
    se_voit(boite.locator("input[type=radio]").nth(20))
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(boite.locator(".prog-answer")).to_have_count(12)
    entiere()
    se_voit(boite.locator(".prog-answer").nth(9))
    page.keyboard.press("Enter")
    expect(boite).to_have_count(0)
    ferme(page)
    assert i.sortie() == 0 and i.sorties[-4:] == ["un = 2", "deux = 1", "trois = 21", "quatre = 9"], i.sorties


@pytest.mark.parametrize("sorte", ["Face", "Vue"])
def test_dans_la_fenetre_qui_a_le_clavier(programmes, fenetres, sorte):  # noqa: F811
    """Un programme à deux fenêtres : une popup, une notification se montrent dans celle qui a le clavier, et là seulement ; une
    notification y reste, même quand l'autre prend le clavier."""
    banc = Banc(*fenetres(programmes[sorte + "Fenetres"], ZONE["w"], ZONE["h"]), sorte == "Vue")
    page, journal = banc.page, banc.vraie("Journal")
    ici, la = boite_de(page, sorte), boite_de(journal, sorte)
    journal.locator(".face-item").first.click()
    banc.i.regle("demande", True)
    expect(la.locator("h3")).to_have_text("Nom")
    expect(ici).to_have_count(0)
    journal.keyboard.type("Ada")
    journal.keyboard.press("Enter")
    banc.attend(lambda v: v["nom"] == "Ada")
    expect(la).to_have_count(0)
    banc.i.regle("avise", True)
    expect(journal.locator(".prog-notice")).to_have_text("Relevé")
    expect(page.locator(".prog-notice")).to_have_count(0)
    banc.element("note").locator("input").click()
    banc.i.regle("avise", False)
    expect(page.locator(".prog-notice")).to_have_text("Relevé")
    expect(journal.locator(".prog-notice")).to_have_count(1)
    banc.i.regle("demande", False)
    expect(ici.locator("h3")).to_have_text("Nom")
    expect(la).to_have_count(0)
    page.keyboard.type("Zoé")
    page.keyboard.press("Enter")
    banc.attend(lambda v: v["nom"] == "Zoé")


@pytest.mark.parametrize("sorte", ["Face", "Vue"])
def test_pendant_qu_on_choisit_un_fichier(programmes, fenetres, sorte):  # noqa: F811
    """Une popup qui s'ouvre pendant qu'on choisit un fichier, dans la boîte de la page, passe devant elle et prend le clavier. Refermée,
    la boîte est encore là et ses touches reviennent ; la boîte refermée à son tour, le clavier est au petit dossier qui l'a ouverte."""
    banc = Banc(*fenetres(programmes[sorte + "Choisir"], ZONE["w"], ZONE["h"]), sorte == "Vue")
    page = banc.page
    popup, choix, petit = boite_de(page, sorte), page.locator(".dialog.fb"), banc.element("note").locator(".fe-browse")
    banc.vraie("Journal")                                                # l'autre fenêtre est arrivée : elle ne prendra plus le clavier
    petit.click()
    expect(choix.locator(".fb-list")).to_be_focused()
    banc.i.regle("demande", True)
    expect(popup.locator("h3")).to_have_text("Nom")
    expect(popup.locator("input")).to_be_focused()
    page.keyboard.type("Ada")
    expect(popup.locator("input")).to_have_value("Ada")
    popup.locator("h3").click()                                          # un texte de la popup : aucun champ n'a plus le clavier
    page.keyboard.press("F5")
    page.keyboard.press("x")
    expect(popup.locator("input")).to_have_value("Ada")
    popup.locator("input").click()
    page.keyboard.press("Enter")
    expect(popup).to_have_count(0)
    banc.attend(lambda v: v["nom"] == "Ada")
    expect(choix).to_be_visible()
    page.keyboard.press("Escape")
    expect(choix).to_have_count(0)
    expect(petit).to_be_focused()


# --- dans l'éditeur -----------------------------------------------------------------------------------------------------------------------

def fiche(page, cle):
    return page.locator(f'#inspector [data-key="{cle}"]')


def choisit(page, ident):
    page.locator(f'.node[data-id="{ident}"] .nt-title').click()
    expect(page.locator(f'.node[data-id="{ident}"]')).to_have_class(re.compile(r"\bselected\b"))


def ecrit(page, cle, texte):
    """Écrit dans un champ de la fiche, et le quitte. La vérification peut redessiner la fiche entre les deux : le champ qu'on quitte est
    celui qui a alors le clavier, et non celui où l'on a commencé."""
    fiche(page, cle).fill(texte)
    page.evaluate("document.activeElement.blur()")
    page.wait_for_timeout(120)


def enregistre(srv, page, projet_, ident="n1"):
    save(page)
    return next(n for n in saved_vi(srv, projet_, "Main")["diagram"]["nodes"] if n["id"] == ident).get("props", {})


def test_la_palette_et_l_aide(app):  # noqa: F811
    """La famille IHM commence par le groupe « Popup » : les six popups, puis les trois boîtes d'avant. La recherche les trouve par les
    mots de tous les jours, et l'aide a son sujet, que la fiche d'une popup ouvre."""
    srv, page = app
    new_project(page, "Aide")
    open_pose(page)
    tile(page, "IHM").hover()
    expect(plate(page).locator(".pose-head").filter(has_text="Popup")).to_have_count(1)
    noms = plate(page).locator(".pose-name").all_inner_texts()
    debut = noms.index("Popup")
    assert noms[debut:debut + 9] == ["Popup", "Popup à cocher", "Popup à choix", "Popup de saisie", "Popup de nombre", "Notification", "Message", "Question", "Saisir une valeur"], noms
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    for mot, bloc in (("checkbox", "Popup à cocher"), ("prompt", "Popup de saisie"), ("avertissement", "Popup"), ("toast", "Notification"), ("curseur", "Popup de nombre"), ("mot de passe", "Popup de saisie")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")
    place(page, "Popup à cocher", 500, 160)
    choisit(page, "n1")
    aide(page, "popups", "Popup à cocher")


def test_la_fiche(app):  # noqa: F811
    """La fiche d'une popup à cocher : ce qui s'écrit de ses entrées, une case par ligne, et celles qui sont cochées au départ ; sa nature
    par son logo ; ses boutons, dont chaque texte ne se règle que s'il y est ; son délai, quand elle se ferme seule. Le bloc montre son
    titre et le logo de sa nature. Ce qui reste d'office ne s'enregistre pas. Un fil passe devant ce qu'on a écrit, et le dit."""
    srv, page = app
    new_project(page, "Fiche")
    place(page, "Popup à cocher", 520, 160)
    choisit(page, "n1")
    bloc = page.locator('.node[data-id="n1"]')
    expect(bloc.locator(".prog-logo, .caption-strip")).to_have_count(0)
    for cle in ("a", "b"):
        expect(fiche(page, cle)).to_have_count(1)
    expect(fiche(page, "c")).to_have_count(0)
    expect(fiche(page, "delay")).to_have_count(0)
    expect(fiche(page, "on-0")).to_have_count(0)                                              # aucune case : rien à cocher d'avance
    ecrit(page, "title", "Avant de démarrer")
    expect(bloc.locator(".caption-strip text")).to_have_text("Avant de démarrer")
    ecrit(page, "items", "Alimentation\nCapot fermé\nCâble")
    expect(fiche(page, "on-2")).to_have_count(1)
    fiche(page, "on-1").check()
    fiche(page, "nature").get_by_title("Avertissement").click()
    expect(bloc.locator(".prog-logo.n-warning")).to_have_count(1)
    fiche(page, "rule").select_option(label="Toutes les cases")
    fiche(page, "count").select_option("1")
    expect(fiche(page, "b")).to_have_count(0)
    fiche(page, "late").select_option("none")
    expect(fiche(page, "delay")).to_have_count(1)
    assert enregistre(srv, page, "Fiche") == {**{k: v for k, v in enregistre(srv, page, "Fiche").items() if k not in ("title", "items", "on", "nature", "rule", "count", "late")},
                                              "title": "Avant de démarrer", "items": ["Alimentation", "Capot fermé", "Câble"], "on": [False, True], "nature": "warning", "rule": "all", "count": 1, "late": "none"}
    # Rien d'écrit ne s'enregistre plus ; annuler le rend.
    ecrit(page, "title", "")
    assert "title" not in enregistre(srv, page, "Fiche")
    page.keyboard.press("Control+z")
    expect(fiche(page, "title")).to_have_value("Avant de démarrer")
    # Un fil : la fiche le dit, le bloc aussi ; ce qu'on avait écrit revient quand il s'en va.
    infobulle = page.locator('.pin.in[data-node="n1"][data-pin="title"] title')
    assert infobulle.text_content() == "titre : chaîne\nAvant de démarrer"
    pin(page, "n1", "title").click(button="right")
    page.get_by_role("menuitem", name=re.compile("^Créer une constante")).click()
    expect(page.locator(".wire")).to_have_count(1)
    assert infobulle.text_content() == "titre : chaîne"
    expect(bloc.locator(".caption-strip")).to_have_count(0)
    choisit(page, "n1")
    expect(fiche(page, "title")).to_have_text("Donné par un fil")
    page.keyboard.press("Control+z")
    expect(page.locator(".wire")).to_have_count(0)
    expect(bloc.locator(".caption-strip text")).to_have_text("Avant de démarrer")
    expect_no_error(page)


def test_une_popup_vide_se_dit(app):  # noqa: F811
    """Une popup qu'on vient de poser n'a rien à montrer : un avertissement le dit, sur elle ; il s'en va avec son premier mot."""
    srv, page = app
    new_project(page, "Vide")
    place(page, "Popup", 520, 160)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    ligne = page.locator(".diag.warning .diag-msg", has_text="Cette popup s'ouvrira vide")
    expect(ligne).to_have_count(1)
    choisit(page, "n1")
    ecrit(page, "text", "Bonjour.")
    expect(ligne).to_have_count(0)
    expect(page.locator('.node[data-id="n1"] .caption-strip text')).to_have_text("Bonjour.")


def test_voir_la_popup(app):  # noqa: F811
    """« Voir la popup », ou un double-clic sur le bloc : la popup telle que le programme l'ouvrira, sans rien compiler. On y répond, et un
    mot dit ce que le bloc rendra ; Échap ou un clic à côté la referme, même si elle n'a pas de croix ; son délai la ferme aussi. Ce qu'un
    fil apportera se montre s'il vient d'une constante, sinon par son nom. Une notification se montre dans son coin."""
    srv, page = app
    noeuds = [node("p", "popup.show", 40, 40, nature="question", title="Banc", text="Prêt ?", count=2, a="Oui", b="Non"),
              node("c", "popup.check", 340, 40, title="Points", items=["un", "deux"], rule="all"), const("t", "string", "Quelle voie ?", 40, 240),
              node("up", "str.upper", 180, 300), node("r", "popup.choose", 340, 240, items=["A", "B"], look="buttons"), node("n", "popup.notify", 640, 40, nature="success", title="Fini", corner="br"),
              node("m", "dialog.question", 640, 240, text="On continue ?"), node("s", "popup.check", 40, 380, title="Seule", items=["un"], rule="all", late="a", delay=1.5)]
    fils = [wire(1, ("t", "out"), ("r", "title")), wire(2, ("t", "out"), ("up", "x")), wire(3, ("up", "out"), ("r", "text"))]
    ouvre(srv, page, "Voir", {"Main": (noeuds, fils, [])})
    boite = page.locator("body > .prog-back .prog-dialog")
    dernier = page.locator(".toast").last
    choisit(page, "p")
    fiche(page, "popup-see").click()
    expect(boite.locator("h3")).to_have_text("Banc")
    expect(boite.locator(".prog-logo")).to_have_attribute("aria-label", "Question")
    page.keyboard.press("Enter")
    expect(boite).to_have_count(0)
    expect(dernier).to_have_text("Dans le programme : « bouton » vaut 1, « validé ? » vrai.")
    page.locator('.node[data-id="p"] .nt-title').dblclick()
    boite.get_by_role("button", name="Non").click()
    expect(dernier).to_have_text("Dans le programme : « bouton » vaut 0, « validé ? » faux.")
    page.locator('.node[data-id="c"] .nt-title').dblclick()
    expect(boite.locator("button[type=submit]")).to_be_disabled()
    boite.get_by_text("un", exact=True).click()
    boite.get_by_text("deux", exact=True).click()
    expect(boite.locator("button[type=submit]")).to_be_enabled()
    page.keyboard.press("Escape")
    expect(boite).to_have_count(0)
    page.locator('.node[data-id="r"] .nt-title').dblclick()
    expect(boite.locator("h3")).to_have_text("Quelle voie ?")                                   # la constante câblée
    expect(boite.locator(".prog-text")).to_have_text("‹texte›")                                 # ce qu'un calcul donnera
    assert boite.locator(".prog-answer").all_inner_texts() == ["A", "B"]
    page.mouse.click(20, 500)
    expect(boite).to_have_count(0)
    page.locator('.node[data-id="n"] .nt-title').dblclick()
    carte = page.locator(".prog-notice")
    expect(carte).to_have_text("Fini")
    page.wait_for_timeout(250)
    assert coin(page, carte)[0] == "br"
    carte.locator(".prog-cross").click()
    expect(carte).to_have_count(0)
    page.locator('.node[data-id="m"] .nt-title').dblclick()
    expect(boite.locator(".prog-text")).to_have_text("On continue ?")
    boite.get_by_role("button", name="Oui").click()
    expect(dernier).to_have_text("Dans le programme : « oui ? » vaut vrai.")
    # Celle qui se ferme seule, comme par A : sans réponse s'il manque quelque chose, avec A sinon.
    for coche, dit in ((False, "« bouton » vaut −1, « validé ? » faux."), (True, "« bouton » vaut 1, « validé ? » vrai.")):
        page.locator('.node[data-id="s"] .nt-title').dblclick()
        expect(boite.locator("h3")).to_have_text("Seule")
        if coche:
            boite.get_by_text("un", exact=True).click()
        expect(boite).to_have_count(0, timeout=6000)
        expect(dernier).to_have_text("Dans le programme : " + dit)
    # Rien n'a changé : le VI n'est pas à enregistrer.
    expect(page.locator(".tab.active .tab-dirty")).to_have_count(0)


# Des réglages que la suite n'a pas, et ce que le programme redresse avant d'ouvrir : pas de bouton ni de délai, des boutons sans texte,
# des cases qui n'y sont pas, un départ hors de la liste, des bornes à l'envers ou qui ne sont pas entières, un curseur sans borne…
RARES = [
    ("show", dict(title="Sans bouton", count=0, width=640), {}), ("show", dict(title="Sans texte", count=3, a="", b="", c="", closable=True, width=320), {}),
    ("show", dict(title="Sans délai", count=0, late="b", delay=0), {}), ("check", dict(title="Sans case", rule="all"), {}), ("check", dict(title="Trop de coches", items=["un"], on=[False, True]), {}),
    ("choose", dict(title="Sans réponse", look="menu", first=2), {}), ("choose", dict(title="Trop loin", items=["A"], first=4, late="a", delay=2.5), {}),
    ("choose", dict(title="En boutons", items=["A", "B"], look="buttons", first=1, b="", late="b"), {}), ("prompt", dict(title="Des lettres", most=-3, value="a\nb", look="lines"), {}),
    ("number", dict(title="À l'envers", low=10, high=-10, value=20, look="slider", step=-1), {}), ("number", dict(title="Des entiers", whole=True, low=0.5, high=9.5, value=-2.5), {}),
    ("number", dict(title="Aucun entier", whole=True, low=0.2, high=0.8, value=0.5), {}), ("number", dict(title="Une borne", low=3, look="slider"), {}),
    ("number", dict(title="Petit", value=0.00001), {}), ("number", dict(title="Grand", value=1.5e20), {}), ("number", dict(title="Tiers", value=1 / 3, high=1e6), {}),
    ("number", dict(title="Presque zéro", whole=True, value=-0.4), {}),
]


def essentiel(demande):
    """Une demande sans son numéro, ni le temps qui lui reste, ni ce qui vaut comme de n'en rien dire."""
    d = {k: v for k, v in demande.items() if k not in ("id", "left", "picture") and v not in ("", [], None) and [k, v] not in (["width", 0], ["width", 430], ["pick", -1], ["need", 0], ["most", 0], ["step", 0], ["late", -1])}
    if "1" not in d.get("on", "1"):
        del d["on"]
    if "left" not in demande:
        d.pop("late", None)                  # sans délai, le bouton par lequel elle se refermerait ne sert à rien
    return {**d, "image": "picture" in demande, "temps": round(demande.get("left", 0) / 1000)}


def test_vue_elle_est_celle_du_programme(app):  # noqa: F811
    """Ce que « Voir la popup » montre est ce que le programme demandera à sa fenêtre, pour chaque popup de la suite, pour des réglages
    qu'il redresse, pour les trois boîtes de dialogue et pour les notifications : la même demande, à un mot près."""
    srv, page = app
    noeuds = [n for n in suite([*SUITE, *RARES])[0] if n["type"].startswith("popup.")]
    noeuds += [node("b0", "dialog.message", 20000, 40, title="Message", text="Un texte."), node("b1", "dialog.question", 20400, 40, text="On continue ?", yes="Oui !"),
               node("b2", "dialog.input", 20800, 40, title="Nom", value="Zoé"), node("n0", "popup.notify", 21200, 40, title="Six secondes", nature="success", seconds=6, corner="bl"),
               node("n1", "popup.notify", 21600, 40, text="Reste", seconds=0), node("n2", "popup.notify", 22000, 40, seconds=-1, nature="neutral", title="Reste aussi")]
    d = ouvre(srv, page, "Memes", {"Main": (noeuds, [], [])}, ihm={"on": True, "zone": ZONE})
    vues = page.evaluate("""async () => {
      const [{ activeDoc, proj }, { popupOf }] = await Promise.all([import('/js/store.js'), import('/js/popups.js')]);
      const doc = activeDoc(), blocs = proj(doc.project).blocks.byId;
      return Object.fromEntries([...doc.index().nodes.values()].map(({ node }) => [node.id, popupOf(doc, node, blocs.get(node.type))]));
    }""")
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i = Ihm(os.path.join(d, "build", "bin", "Memes"), env={"FILAIRE_IHM_BROWSER": "aucun"})
    try:
        demandes = []
        for _ in noeuds[:-3]:
            demandes.append(i.boite())
            assert i.demande("POST", f"/answer?t={i.jeton}", {"id": demandes[-1]["id"], "button": -1, "text": ""})[0] == 200
        i.attend(lambda p: len(p.dernier.get("notices", [])) == 3)
        demandes += i.dernier["notices"]
    finally:
        i.tue()
    for n, demande in zip(noeuds, demandes, strict=True):
        (vue_,) = vues[n["id"]].values()
        assert essentiel(vue_) == essentiel(demande), n["props"]


def clarte(couleur):
    """La luminance relative d'une couleur « rgb(…) » (WCAG)."""
    canaux = [int(c) / 255 for c in re.findall(r"\d+", couleur)[:3]]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canaux]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    a, b = sorted((clarte(a), clarte(b)))
    return (b + 0.05) / (a + 0.05)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_les_natures_dans_les_deux_themes(app, theme):  # noqa: F811
    """Chaque nature a sa couleur, dans les deux thèmes : celle de son logo, du bord de la popup et de son premier bouton. Le logo se
    détache du fond, son signe et le texte du bouton de la couleur. Une popup neutre n'en a aucune."""
    srv, page = app
    assert srv.post("/api/prefs", {"theme": theme})[0] == 200
    ouvre(srv, page, "Natures", {"Main": ([node(n, "popup.show", 40 + 200 * k, 40, nature=n, title=n) for k, n in enumerate(["neutral", *NATURES])], [], [])})
    boite = page.locator(".prog-dialog")
    vues = {}
    for n in ("neutral", *NATURES):
        page.locator(f'.node[data-id="{n}"] .nt-title').dblclick()
        expect(boite.locator("h3")).to_have_text(n)
        page.wait_for_timeout(150)
        vues[n] = boite.evaluate("""(b) => {
          const c = (e, k) => e && getComputedStyle(e)[k];
          const [forme, signe] = b.querySelectorAll('.prog-logo path');
          const a = b.querySelector('button[type=submit]');
          return { fond: c(b, 'backgroundColor'), forme: c(forme, 'fill'), signe: c(signe, 'stroke'), bord: parseFloat(c(b, 'borderTopWidth')) > 2 ? c(b, 'borderTopColor') : null, a: c(a, 'backgroundColor'), lettres: c(a, 'color') };
        }""")
        page.keyboard.press("Escape")
        expect(boite).to_have_count(0)
    neutre = vues.pop("neutral")
    assert neutre["forme"] is None and neutre["bord"] is None, neutre
    assert (clarte(neutre["fond"]) < 0.1) == (theme == "dark"), neutre
    for n, v in vues.items():
        assert v["forme"] == v["bord"] == v["a"] and v["a"] != neutre["a"], (n, v)
        assert contraste(v["forme"], v["fond"]) >= 3 and contraste(v["signe"], v["forme"]) >= 3, (n, v)
        assert contraste(v["lettres"], v["a"]) >= (4.2 if n == "warning" else 4.5), (n, v, contraste(v["lettres"], v["a"]))   # l'orange de l'outil, en clair : 4,23
    assert len({v["forme"] for v in vues.values()}) == 5, vues


# --- l'exemple ----------------------------------------------------------------------------------------------------------------------------

def test_exemple(programmes, fenetre):  # noqa: F811
    """DemoPopups dans sa fenêtre, comme on s'en sert : chaque bouton ouvre sa popup, et ce qu'on y répond se lit sur la face-avant."""
    i, page = fenetre(programmes["DemoPopups"], largeur=720, hauteur=330)
    boite = page.locator(".prog-dialog")
    titre, premier = boite.locator("h3"), boite.locator("button[type=submit]")

    def appuie(texte, attendu):
        page.get_by_text(texte, exact=True).first.click()
        expect(titre).to_have_text(attendu)

    def montre(vid, texte):
        expect(page.locator(f'.face-item[data-key="v:{vid}"] output').first).to_have_text(texte)

    appuie("Démarrer…", "Avant de démarrer")
    expect(premier).to_be_disabled()
    for case in boite.locator("input").all():
        case.check()
    premier.click()
    expect(page.locator(".prog-notice.n-success")).to_contain_text("Étuve en marche")
    appuie("Programme…", "Programme")
    boite.get_by_text("Rampe de 5 °C par minute").click()
    page.keyboard.press("Enter")
    montre("v9", "Rampe de 5 °C par minute")
    appuie("Consigne…", "Consigne")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    montre("v10", "70 °C")
    appuie("Opérateur…", "Opérateur")
    page.keyboard.type("Zoé Martin")
    page.keyboard.press("Enter")
    montre("v11", "Zoé Martin")
    appuie("À propos…", "Étuve simulée")
    # L'image que dessine le sous-VI « Montée » : ses pixels sont là.
    expect(boite.locator("canvas")).to_have_count(1)
    page.wait_for_function("() => { const c = document.querySelector('.prog-dialog canvas'); const p = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; return new Set(new Uint32Array(p.buffer)).size > 2; }")
    page.keyboard.press("Escape")
    expect(boite).to_have_count(0)
    montre("v12", "-1")
    appuie("Simuler une panne", "Surchauffe")
    expect(boite.locator(".prog-logo")).to_have_attribute("aria-label", "Erreur")
    page.keyboard.press("Enter")
    appuie("Quitter…", "Quitter l'étuve ?")
    boite.get_by_role("button", name=re.compile("^Rester")).click()
    expect(boite).to_have_count(0)
    appuie("Quitter…", "Quitter l'étuve ?")
    page.keyboard.press("Enter")
    assert i.p.wait(timeout=15) == 0
