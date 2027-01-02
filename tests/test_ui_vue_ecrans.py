"""Plusieurs écrans dans une même fenêtre, à l'écran. Dans la fenêtre du programme, jouée par Chromium : la page montre un
écran à la fois — le premier au départ —, ce qui est sur tous les écrans reste en place, la barre d'écrans et les boutons
d'écran mènent de l'un à l'autre, comme filaire.showScreen ; ce qui est caché vit encore (un graphe garde ses points, un
indicateur sa valeur) ; un écran qui s'en va relâche le bouton qu'on y tenait, valide la saisie en cours et rend le
clavier ; la variable qui dit l'écran montré — une commande, texte ou nombre, que la fenêtre règle, ou un indicateur, par
lequel le diagramme choisit seul ; une page reprise à la main ; l'exemple DemoVueEcrans. Dans l'éditeur : les onglets
d'écrans au-dessus du canevas, le canevas qui dessine un écran à la fois, ajouter, renommer, recopier, ranger et retirer
un écran ; l'écran d'un élément ; la barre et le bouton d'écran de la palette ; la fiche de la vue, sa variable de l'écran
montré ; le menu « Édition » ; l'onglet « Erreurs » ; l'aperçu ; l'aide.

Ce que le cœur lit, vérifie et génère des écrans est dans tests/test_vue_ecrans.py ; la page reprise, écrite par
viewpage.js, dans tests/editeur.test.mjs.

    python3 -m pytest tests/test_ui_vue_ecrans.py
"""
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_ui import box_of, browser  # noqa: F401
from test_ui_ihm import voit
from test_ui_vue_apercu import apercu, journal, ligne, lignes
from test_ui_vue_dessinee import (ARBRE, QUATRE, canevas, choisit, choisit_aussi, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, ordre_de_tab, ouvre_la_vue,
                                  par_le_menu_de, places, pose, pourquoi, rangs, rangs_du_modele, regle, sans_defilement, sur_le_disque, verifie_le_projet, zone)
from test_ui_vue_reprise import ECRITE, dialogue, rectangles
from test_ui_vue_style import fichier
from test_ui_vue_style import montre as sous_onglet
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_ecrans import ECRANS, ELEMENTS, EXEMPLE, ecrans, modele, navigue

# Les programmes de ces essais : la vue d'essai de tests/test_vue_ecrans.py, et la variable qui y dit l'écran montré.
VARIABLES = {"Libre": None, "Texte": "écran", "Nombre": "étage", "Indic": "étape"}
# Ce que la page note de ses changements d'écran, pour l'essai ; et ce que lui en dit l'événement d'avant, au nom français.
ECOUTE = ("window.vus = []; document.addEventListener('filaire-screen', (e) => window.vus.push(e.detail.screen));"
          " window.avant = []; document.addEventListener('filaire-ecran', (e) => window.avant.push(e.detail.ecran));")


class Programmes:
    """Les programmes à écrans de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = os.path.join(self.racine, nom)
            if nom == "DemoVueEcrans":
                shutil.copytree(EXEMPLE, d)
            else:
                ecrans(self.racine, modele(VARIABLES[nom]), nom=nom)
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("ecrans"))


def ecran_lu(page):
    """Ce que la fenêtre montre, lu en une fois : l'écran que dit la balise html, les éléments qu'on voit et ceux qui sont
    cachés, les onglets de la barre ([titre, où il mène, marqué ?, éteint ?]), les boutons d'écran ({nom: [texte, où il
    mène, éteint ?]}), et ce qu'en dit « filaire »."""
    return page.evaluate("""() => { const boites = [...document.querySelectorAll('#filaire-feuille > .vue-item')]; return {
        montre: document.documentElement.dataset.shownScreen,
        visibles: boites.filter((b) => !b.hidden && b.getClientRects().length).map((b) => b.id),
        caches: boites.filter((b) => b.hidden && !b.getClientRects().length).map((b) => b.id),
        onglets: [...document.querySelectorAll('#barre .fd-nav-tab')].map((b) => [b.textContent, b.dataset.goto ?? b.dataset.vers, b.classList.contains('on') && b.getAttribute('aria-current') === 'page', b.disabled]),
        boutons: Object.fromEntries([...document.querySelectorAll('.fd-goto')].map((b) => [b.closest('.vue-item').id, [b.textContent, b.dataset.goto ?? b.dataset.vers, b.disabled]])),
        filaire: [filaire.screen, filaire.screens.map((e) => `${e.name} : ${e.title}`)] }; }""")


def montre(page, nom):
    """Attend que la fenêtre montre cet écran."""
    expect(page.locator(":root")).to_have_attribute("data-shown-screen", nom)


def onglet(page, nom):
    """L'onglet d'un écran, dans la barre d'écrans de la fenêtre. Une page reprise à la main dit où il mène en anglais (data-goto), une
    vue dessinée par le nom d'avant."""
    return page.locator(f'#barre .fd-nav-tab:is([data-goto="{nom}"], [data-vers="{nom}"])')


def au_clavier(page):
    """Ce qui a le clavier dans la fenêtre : la balise, l'élément où elle est, et où elle mène si c'est un onglet."""
    return page.evaluate("(() => { const a = document.activeElement; return [a.tagName, a.closest('.vue-item')?.id ?? '', a.dataset?.vers ?? '']; })()")


COMMUNS = ["barre", "avant", "apres", "vu", "allume"]            # ce qui est sur tous les écrans, dans l'ordre du dessin
TITRES = ["accueil : Accueil", "mesures : Mesures", "reglages : reglages"]


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_la_fenetre_montre_un_ecran_a_la_fois(programmes, fenetre):
    """La fenêtre d'une vue à trois écrans montre le premier au départ : ses éléments, et ceux qui sont sur tous les écrans ;
    ceux des autres écrans sont dans la page, cachés. La balise html dit l'écran montré. La barre d'écrans a un onglet par
    écran, à son titre — ou à son nom s'il n'en a pas —, et marque celui qu'on voit ; un clic sur un onglet y mène.
    « Précédent » et « Suivant » suivent l'ordre des écrans et s'éteignent au bout ; un bouton d'écran mène à l'écran
    qu'il nomme. « filaire » connaît les écrans, dit celui qu'on voit, en change (filaire.showScreen) et refuse un nom que
    la vue n'a pas ; chaque changement est dit au document (« filaire-screen », et « filaire-ecran », son nom d'avant). Rien ne bouge de ce qui est sur tous les
    écrans, rien ne défile. « Arrêter », sur le troisième écran, finit le diagramme."""
    i, page, _ = fenetre(programmes["Libre"], script=ECOUTE)
    expect(page).to_have_title("Écrans")
    expect(page.locator(".vue-item")).to_have_count(12)
    montre(page, "accueil")
    depart = ecran_lu(page)
    assert depart == {"montre": "accueil", "visibles": ["barre", "avant", "apres", "vu", "bienvenue", "voir", "saisie", "allume"], "caches": ["courbe", "recu", "appui", "arret"],
                      "onglets": [["Accueil", "accueil", True, False], ["Mesures", "mesures", False, False], ["reglages", "reglages", False, False]],
                      "boutons": {"avant": ["Précédent", "-1", True], "apres": ["Suivant", "+1", False], "voir": ["Voir les mesures", "mesures", False]},
                      "filaire": ["accueil", TITRES]}
    assert page.evaluate("[...document.querySelectorAll('#filaire-feuille > .vue-item')].map((b) => b.dataset.ecran ?? '')") == [e.get("screen", "") for e in ELEMENTS]
    partout = {nom: place for nom, place in places(page).items() if nom in COMMUNS}
    assert partout == {"barre": [10, 6, 480, 32], "avant": [10, 330, 0, 0], "apres": [380, 330, 0, 0], "vu": [150, 320, 200, 0], "allume": [340, 270, 150, 0]}
    assert zone(page) == [0, 0, 500, 380] and sans_defilement(page)
    # La barre.
    onglet(page, "mesures").click()
    montre(page, "mesures")
    vu = ecran_lu(page)
    assert vu["visibles"] == ["barre", "avant", "apres", "vu", "courbe", "recu", "allume"] and vu["caches"] == ["bienvenue", "voir", "saisie", "appui", "arret"]
    assert vu["onglets"] == [["Accueil", "accueil", False, False], ["Mesures", "mesures", True, False], ["reglages", "reglages", False, False]]
    assert vu["boutons"]["avant"][2] is False and vu["boutons"]["apres"][2] is False and vu["filaire"] == ["mesures", TITRES]
    assert {nom: place for nom, place in places(page).items() if nom in COMMUNS} == partout and sans_defilement(page)
    # « Suivant », jusqu'au dernier ; « Précédent », jusqu'au premier.
    element(page, "apres").locator("button").click()
    montre(page, "reglages")
    vu = ecran_lu(page)
    assert vu["visibles"] == ["barre", "avant", "apres", "vu", "appui", "allume", "arret"] and vu["boutons"]["apres"][2] is True and vu["boutons"]["avant"][2] is False
    element(page, "avant").locator("button").click()
    montre(page, "mesures")
    element(page, "avant").locator("button").click()
    montre(page, "accueil")
    assert ecran_lu(page) == depart
    # Un bouton qui nomme son écran ; puis « filaire ».
    element(page, "voir").locator("button").click()
    montre(page, "mesures")
    assert page.evaluate("[filaire.showScreen('reglages'), filaire.screen, document.documentElement.dataset.shownScreen]") == [None, "reglages", "reglages"]
    assert page.evaluate("filaire.showScreen('reglages')") is None                                   # y être déjà n'est pas une faute, ni un changement
    assert page.evaluate("essai.refus(() => filaire.showScreen('nulle'))") == "filaire : la vue n'a pas d'écran « nulle » (accueil, mesures, reglages)"
    assert page.evaluate("window.vus") == ["mesures", "reglages", "mesures", "accueil", "mesures", "reglages"]
    # Sous les noms d'avant : l'événement, ce que dit la balise html, ce qu'en rend « filaire ».
    assert page.evaluate("[window.avant, document.documentElement.dataset.ecranMontre, filaire.ecran, filaire.ecrans.map((e) => `${e.nom} : ${e.titre}`)]") == [
        page.evaluate("window.vus"), "reglages", "reglages", TITRES]
    # Sur le dernier écran : le bouton d'arrêt.
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_ce_qui_est_cache_vit_encore(programmes, fenetre):
    """Un écran caché n'est pas retiré de la page, et ce qu'il porte continue de vivre. Le graphe déroulant de l'écran
    « Mesures », qu'on n'a pas encore vu, ne s'est pas dessiné ; il a pourtant reçu les points que le programme traçait
    pendant ce temps, et les dessine tous quand son écran arrive. Un indicateur caché a la valeur du moment. Une commande
    retrouve, au retour de son écran, ce qu'on y avait réglé."""
    i, page, _ = fenetre(programmes["Libre"])
    montre(page, "accueil")
    saisie = element(page, "saisie").locator("input.fe-box")
    saisie.fill("2.5")
    saisie.press("Enter")
    # Pendant qu'on est sur le premier écran, la boucle tourne : un tour toutes les 5 ms, un point de plus à chaque tour.
    assert page.evaluate("essai.attendre('reçu', 2.5).then(() => essai.jusqua('tours', (v) => v >= 60))") >= 60
    graphe = element(page, "courbe").locator(".fg")
    assert graphe.get_attribute("data-points") is None and element(page, "courbe").is_hidden()
    onglet(page, "mesures").click()
    montre(page, "mesures")
    expect(graphe).to_have_attribute("data-points", re.compile(r"^\d+$"))
    points, largeur = graphe.evaluate("(g) => [Number(g.dataset.points), g.querySelector('canvas').getBoundingClientRect().width]")
    assert points >= 50 and largeur > 300, (points, largeur)                     # les points d'avant sont là, à quelques-uns près : ceux d'avant que la page arrive
    expect(element(page, "recu").locator("output")).to_have_text("2.5")
    # Le graphe continue, l'écran parti : au retour, il a tout.
    onglet(page, "accueil").click()
    montre(page, "accueil")
    assert saisie.input_value() == "2.5"
    encore = page.evaluate("essai.jusqua('tours', (v) => v >= %d)" % (points + 80))
    onglet(page, "mesures").click()
    montre(page, "mesures")
    expect(graphe).to_have_attribute("data-points", re.compile(r"^\d+$"))
    page.wait_for_function("(n) => Number(document.querySelector('#courbe .fg').dataset.points) >= n", arg=min(encore - 12, 290))


def test_un_ecran_qui_s_en_va(programmes, fenetre):
    """Quand la fenêtre change d'écran, ce qui se passait sur celui qui part s'achève proprement. Un bouton qu'on y tenait
    est relâché : le diagramme le voit revenir à faux, sans attendre le doigt. Une saisie en cours est validée, comme
    chaque fois qu'un champ perd le clavier. Le clavier, lui, n'est donné à rien : la touche Tab qui suit prend le premier
    élément de l'écran montré, Maj+Tab le dernier. Ce qui avait le clavier sur un élément de tous les écrans — un onglet
    de la barre — le garde, et Tab continue de là."""
    i, page, _ = fenetre(programmes["Libre"])
    montre(page, "accueil")
    # Un bouton tenu, « vrai tant qu'on appuie » : on change d'écran sans relâcher.
    page.evaluate("filaire.showScreen('reglages')")
    touche = box_of(element(page, "appui").locator(".fe-key"))
    page.mouse.move(touche["x"] + touche["width"] / 2, touche["y"] + touche["height"] / 2)
    page.mouse.down()
    assert page.evaluate("essai.attendre('allumé', true)") is True
    page.evaluate("filaire.showScreen('accueil')")
    assert page.evaluate("essai.attendre('allumé', false).then(() => filaire.get('appui'))") is False
    page.mouse.up()
    voit(i, lambda p: p.valeurs.get("appui") is False and p.valeurs.get("allume") is False)
    # Une saisie en cours : le changement d'écran la valide.
    saisie = element(page, "saisie").locator("input.fe-box")
    saisie.click()
    page.keyboard.press("Control+a")
    page.keyboard.type("42")
    assert page.evaluate("[filaire.get('saisie'), document.activeElement.closest('.vue-item').id]") == [0, "saisie"]
    page.evaluate("filaire.showScreen('mesures')")
    assert page.evaluate("essai.attendre('reçu', 42)") == 42
    expect(element(page, "recu").locator("output")).to_have_text("42")
    # Le clavier n'est à personne ; Tab prend le premier élément de l'écran montré, puis suit l'ordre de la page.
    assert au_clavier(page) == ["BODY", "", ""]
    page.keyboard.press("Tab")
    assert au_clavier(page) == ["BUTTON", "barre", "accueil"]
    page.keyboard.press("Tab")
    assert au_clavier(page) == ["BUTTON", "barre", "mesures"]
    # Maj+Tab, après un autre changement : le dernier — « Arrêter », sur le troisième écran.
    page.evaluate("filaire.showScreen('accueil')")
    saisie.focus()
    page.evaluate("filaire.showScreen('reglages')")
    assert au_clavier(page) == ["BODY", "", ""]
    page.keyboard.press("Shift+Tab")
    assert au_clavier(page) == ["BUTTON", "arret", ""]
    # Le clavier sur un onglet de la barre, qui est sur tous les écrans : il y reste, et Tab continue de là.
    onglet(page, "mesures").click()
    montre(page, "mesures")
    assert au_clavier(page) == ["BUTTON", "barre", "mesures"]
    page.keyboard.press("Tab")
    assert au_clavier(page) == ["BUTTON", "barre", "reglages"]


def test_une_commande_de_texte_dit_l_ecran(programmes, fenetre):
    """La vue lie l'écran montré à « écran », une entrée du VI, un texte : une commande. Au départ elle est vide, et la
    fenêtre lui dit l'écran qu'elle montre ; à chaque changement — un onglet, « Suivant », filaire.showScreen — elle y écrit
    le nom de l'écran, et le diagramme le lit. Dans l'autre sens, le nom d'un écran écrit dans la commande y mène. Un nom
    que la vue n'a pas laisse la fenêtre où elle est, et la console le dit. Lancé avec le nom d'un écran, le programme
    ouvre sa fenêtre sur lui."""
    i, page, _ = fenetre(programmes["Texte"])
    montre(page, "accueil")
    assert page.evaluate("essai.attendre('vu', 'accueil').then(() => filaire.get('écran'))") == "accueil"
    onglet(page, "mesures").click()
    assert page.evaluate("essai.attendre('vu', 'mesures').then(() => [filaire.get('écran'), filaire.screen])") == ["mesures", "mesures"]
    element(page, "apres").locator("button").click()
    assert page.evaluate("essai.attendre('vu', 'reglages')") == "reglages"
    page.evaluate("filaire.showScreen('accueil')")
    assert page.evaluate("essai.attendre('vu', 'accueil')") == "accueil"
    voit(i, lambda p: p.valeurs.get("ecran") == "accueil" and p.valeurs.get("vu") == "accueil")
    # Le nom d'un écran, écrit dans la commande : la fenêtre le suit.
    page.evaluate("filaire.set('écran', 'reglages')")
    montre(page, "reglages")
    assert ecran_lu(page)["onglets"] == [["Accueil", "accueil", False, False], ["Mesures", "mesures", False, False], ["reglages", "reglages", True, False]]
    # Un nom que la vue n'a pas.
    with page.expect_console_message(lambda m: m.type == "warning") as avis:
        page.evaluate("filaire.set('écran', 'nulle')")
    assert avis.value.text == 'filaire : « écran » vaut "nulle", qui ne désigne aucun écran de la vue (accueil, mesures, reglages) : la fenêtre reste sur « reglages »'
    assert page.evaluate("essai.attendre('vu', 'nulle').then(() => document.documentElement.dataset.ecranMontre)") == "reglages"
    # La fenêtre reprend la main au premier changement.
    element(page, "avant").locator("button").click()
    assert page.evaluate("essai.attendre('vu', 'mesures').then(() => filaire.screen)") == "mesures"
    ferme(page)
    i.sortie()
    # Le programme lancé avec « --ecran=mesures » : sa fenêtre s'ouvre sur cet écran, sans rien écrire.
    i, page, _ = fenetre(programmes["Texte"], "--ecran=mesures")
    montre(page, "mesures")
    assert page.evaluate("filaire.ready.then(() => [filaire.get('écran'), filaire.screen])") == ["mesures", "mesures"]
    assert ecran_lu(page)["visibles"] == ["barre", "avant", "apres", "vu", "courbe", "recu", "allume"]


def test_une_commande_numerique_dit_l_ecran(programmes, fenetre):
    """La vue lie l'écran montré à « étage », une entrée et sortie du VI, un entier : une commande, qui vaut le rang de
    l'écran à partir de 0. La fenêtre y écrit ce rang à chaque changement. Le diagramme l'écrit aussi — ici tant que
    « forcer » est vrai, il y met « demande » — et la fenêtre le suit ; un rang hors de la liste la laisse où elle est, et
    la console le dit. Lancé avec un rang que la vue n'a pas, le programme ouvre sa fenêtre sur le premier écran, et la
    fenêtre le lui dit."""
    i, page, _ = fenetre(programmes["Nombre"])
    montre(page, "accueil")
    assert page.evaluate("filaire.ready.then(() => filaire.get('étage'))") == 0
    onglet(page, "reglages").click()
    voit(i, lambda p: p.valeurs.get("etage") == 2)
    element(page, "avant").locator("button").click()
    voit(i, lambda p: p.valeurs.get("etage") == 1)
    # Le diagramme écrit la commande.
    page.evaluate("filaire.set('demande', 2).then(() => filaire.set('forcer', true))")
    montre(page, "reglages")
    assert page.evaluate("essai.attendre('étage', 2)") == 2
    page.evaluate("filaire.set('demande', 0)")
    montre(page, "accueil")
    for rang in (7, -4):
        with page.expect_console_message(lambda m: m.type == "warning") as avis:
            page.evaluate("(rang) => filaire.set('demande', rang)", rang)
        assert avis.value.text == f"filaire : « étage » vaut {rang}, qui ne désigne aucun écran de la vue (un rang de 0 à 2) : la fenêtre reste sur « accueil »"
    assert page.evaluate("document.documentElement.dataset.ecranMontre") == "accueil"
    # Le diagramme n'écrit plus : la fenêtre change d'écran d'elle-même, et le dit.
    page.evaluate("filaire.set('forcer', false)")
    voit(i, lambda p: p.valeurs.get("forcer") is False)
    onglet(page, "mesures").click()
    montre(page, "mesures")
    voit(i, lambda p: p.valeurs.get("etage") == 1)
    ferme(page)
    i.sortie()
    i, page, _ = fenetre(programmes["Nombre"], "--etage=9")
    montre(page, "accueil")
    assert page.evaluate("essai.attendre('étage', 0)") == 0
    voit(i, lambda p: p.valeurs.get("etage") == 0)
    ferme(page)
    i.sortie()
    i, page, _ = fenetre(programmes["Nombre"], "--etage=2")
    montre(page, "reglages")
    assert page.evaluate("filaire.ready.then(() => filaire.get('étage'))") == 2


def test_le_diagramme_choisit_l_ecran(programmes, fenetre):
    """La vue lie l'écran montré à « étape », une sortie du VI : un indicateur. Seul le diagramme change alors l'écran :
    tant qu'il tourne, les onglets des autres écrans et les boutons d'écran sont éteints, et filaire.showScreen refuse en
    disant pourquoi. Le diagramme écrit un rang — ici celui qu'on lui demande —, la fenêtre le montre ; un rang hors de la
    liste la laisse où elle est. Quand le diagramme a fini, la fenêtre reste sur les résultats, et l'on y passe librement
    d'un écran à l'autre."""
    i, page, _ = fenetre(programmes["Indic"], script=ECOUTE)
    montre(page, "accueil")
    page.evaluate("filaire.ready")
    depart = ecran_lu(page)
    assert depart["onglets"] == [["Accueil", "accueil", True, False], ["Mesures", "mesures", False, True], ["reglages", "reglages", False, True]]
    assert depart["boutons"] == {"avant": ["Précédent", "-1", True], "apres": ["Suivant", "+1", True], "voir": ["Voir les mesures", "mesures", True]}
    refus = "filaire : c'est le diagramme qui choisit l'écran, par « étape », un indicateur : la page n'en change pas tant qu'il tourne"
    assert page.evaluate("essai.refus(() => filaire.showScreen('mesures'))") == refus and page.evaluate("filaire.screen") == "accueil"
    page.evaluate("filaire.set('demande', 1)")
    montre(page, "mesures")
    vu = ecran_lu(page)
    assert vu["onglets"] == [["Accueil", "accueil", False, True], ["Mesures", "mesures", True, False], ["reglages", "reglages", False, True]]
    assert vu["visibles"] == ["barre", "avant", "apres", "vu", "courbe", "recu", "allume"] and vu["boutons"]["apres"][2] is True
    with page.expect_console_message(lambda m: m.type == "warning") as avis:
        page.evaluate("filaire.set('demande', 3)")
    assert avis.value.text == "filaire : « étape » vaut 3, qui ne désigne aucun écran de la vue (un rang de 0 à 2) : la fenêtre reste sur « mesures »"
    page.evaluate("filaire.set('demande', 2)")
    montre(page, "reglages")
    assert page.evaluate("window.vus") == ["mesures", "reglages"]
    # La fin du diagramme rend la main à la fenêtre.
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    expect(onglet(page, "accueil")).to_be_enabled()
    fin = ecran_lu(page)
    assert [o[3] for o in fin["onglets"]] == [False, False, False] and fin["boutons"]["avant"][2] is False and fin["boutons"]["apres"][2] is True
    onglet(page, "accueil").click()
    montre(page, "accueil")
    assert page.evaluate("[filaire.showScreen('mesures'), filaire.screen]") == [None, "mesures"]
    ferme(page)
    assert i.sortie() == 0


def test_l_exemple_dans_sa_fenetre(programmes, fenetre):
    """DemoVueEcrans, tel qu'il est livré : la fenêtre s'ouvre sur « Réglages », à l'échelle, avec sa barre d'écrans, « Précédent »
    et « Suivant », le voyant « mesure en cours » et « Arrêter » sur tous les écrans. Le banc ne mesure que sur l'écran
    « Mesures » : « Commencer les mesures » y mène, le voyant s'allume, la tension suit la consigne et le graphe se trace ;
    « Relever » ajoute un relevé. Sur « Relevés », la liste et leur nombre sont là, le voyant s'est éteint et la tension ne
    bouge plus. « Reprendre les mesures » y retourne ; « Arrêter » finit l'essai, et la fenêtre se ferme."""
    i, page, _ = fenetre(programmes["DemoVueEcrans"], largeur=820, hauteur=500)
    expect(page).to_have_title("Banc de mesure")
    expect(page.locator(".vue-item")).to_have_count(19)
    montre(page, "reglages")
    assert page.locator("#filaire-zone").get_attribute("data-scale") == "1" and zone(page) == [0, 0, 820, 500] and sans_defilement(page)
    depart = ecran_lu(page)
    assert depart["visibles"] == ["titre", "barre", "cadre1", "consigne", "tolerance", "note", "commencer", "avant", "apres", "encours", "tours", "arreter"]
    assert depart["onglets"] == [["Réglages", "reglages", True, False], ["Mesures", "mesures", False, False], ["Relevés", "releves", False, False]]
    assert depart["boutons"] == {"commencer": ["Commencer les mesures", "mesures", False], "reprendre": ["Reprendre les mesures", "mesures", False],
                                 "avant": ["Précédent", "-1", True], "apres": ["Suivant", "+1", False]}
    # Sur « Réglages », la boucle tourne et rien n'est mesuré.
    assert page.evaluate("essai.attendre('écran', 'reglages').then(() => essai.jusqua('tours', (v) => v >= 3)).then(() => [filaire.get('mesure en cours'), filaire.get('tension')])") == [False, 0]
    expect(element(page, "encours").locator(".fe-state")).to_have_text("non")
    element(page, "commencer").locator("button").click()
    montre(page, "mesures")
    assert page.evaluate("essai.attendre('mesure en cours', true).then(() => essai.jusqua('tension', (v) => Math.abs(v - 5) <= 0.1501)).then(() => filaire.get('écran'))") == "mesures"
    expect(element(page, "encours").locator(".fe-state")).to_have_text("oui")
    expect(element(page, "courbe").locator(".fg")).to_have_attribute("data-points", re.compile(r"^[1-9]\d*$"))
    for k in range(2):
        element(page, "relever").locator(".fe-key").click()
        assert page.evaluate("(n) => essai.jusqua('relevés', (v) => v.length === n).then((v) => v.length)", k + 1) == k + 1      # un relevé par appui que le diagramme a lu
    # « Suivant » : les relevés. La mesure s'arrête, la boucle continue.
    element(page, "apres").locator("button").click()
    montre(page, "releves")
    expect(element(page, "releves").locator(".fe-row")).to_have_count(2)
    expect(element(page, "nombre").locator("output")).to_have_text("2")
    tension, tours = page.evaluate("essai.attendre('mesure en cours', false).then(() => [filaire.get('tension'), filaire.get('tours')])")
    assert page.evaluate("(n) => essai.jusqua('tours', (v) => v >= n).then(() => filaire.get('tension'))", tours + 3) == tension
    assert ecran_lu(page)["boutons"]["apres"][2] is True
    element(page, "reprendre").locator("button").click()
    montre(page, "mesures")
    assert page.evaluate("essai.attendre('mesure en cours', true)") is True
    onglet(page, "reglages").click()
    montre(page, "reglages")
    element(page, "arreter").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")
    ferme(page)
    assert i.sortie() == 0 and i.sorties[-1] == "nombre de relevés = 2", i.sorties


# --- dans l'éditeur --------------------------------------------------------------------------------------------------------------

# La feuille de style de l'utilisateur nomme l'écran montré : sur « Mesures », ce que le diagramme a vu est écrit en bleu.
PERSO_CSS = ':root[data-shown-screen="mesures"] #vu .fe-box { color: rgb(0, 0, 255); }\n'
# Ce que le canevas montre de la vue d'essai sur chaque écran, dans l'ordre du dessin.
SUR = {"accueil": ["barre", "avant", "apres", "vu", "bienvenue", "voir", "saisie", "allume"], "mesures": ["barre", "avant", "apres", "vu", "courbe", "recu", "allume"],
       "reglages": ["barre", "avant", "apres", "vu", "appui", "allume", "arret"]}
TROIS = [["Accueil", "accueil"], ["Mesures", "mesures"], ["reglages", "reglages"]]


def onglets_d_ecrans(page):
    """Les onglets d'écrans, dans la bande au-dessus du canevas, lus en une fois : [titre, nom] de chacun, celui qu'on
    dessine, et ce que dit le bouton qui en ajoute un. Ceux des fenêtres suivent, à part (tests/test_ui_fenetres_editeur.py)."""
    return page.evaluate("""() => { const l = [...document.querySelectorAll('.vd-screens .vd-screen[data-screen]')]; return {
        ecrans: l.map((b) => [b.textContent, b.dataset.screen]),
        dessine: l.filter((b) => b.classList.contains('on') && b.getAttribute('aria-selected') === 'true').map((b) => b.dataset.screen).join(),
        plus: document.querySelector('.vd-screens [data-key="vd-screen-add"]')?.textContent ?? null }; }""")


def dessine_l_ecran(page, nom):
    """Passe le canevas à un écran, par son onglet, et attend qu'il le dessine."""
    page.locator(f'.vd-screen[data-screen="{nom}"]').click()
    expect(page.locator(f'.vd-screen[data-screen="{nom}"]')).to_have_attribute("aria-selected", "true")


def menent(page):
    """Ce qui mène d'un écran à l'autre, tel que le canevas le dessine : l'écran que dit sa racine, les onglets de la barre
    d'écrans ([titre, marqué ?]), le texte de chaque bouton d'écran ({nom: texte}), et ce qui est éteint, dans l'ordre des
    noms — un bouton d'écran par son nom, un onglet de la barre par « barre:écran »."""
    return page.evaluate("""() => { const a = %s; return {
        montre: a.querySelector('.filaire-racine').dataset.ecranMontre ?? '',
        barre: [...a.querySelectorAll('.vd-sheet .fd-nav-tab')].map((b) => [b.textContent, b.classList.contains('on')]),
        boutons: Object.fromEntries([...a.querySelectorAll('.vd-sheet .fd-goto')].map((b) => [b.closest('.vue-item').dataset.key, b.textContent])),
        eteints: [...a.querySelectorAll('.vd-sheet [data-vers]')].filter((b) => b.disabled)
            .map((b) => b.closest('.vue-item').dataset.key + (b.classList.contains('fd-nav-tab') ? ':' + b.dataset.vers : '')).sort() }; }""" % ARBRE)


def couleur_de(page, nom, partie):
    """La couleur d'une partie d'un élément du canevas, telle que le navigateur l'a calculée."""
    return page.evaluate("([nom, partie]) => getComputedStyle(%s.querySelector(`.vd-sheet [data-key=\"${nom}\"] ${partie}`)).color" % ARBRE, [nom, partie])


# Ce qui sépare la fenêtre du canevas du haut de la planche, en pixels : avec ou sans écrans.
MARGE = 18


def test_les_onglets_d_ecrans_au_dessus_du_canevas(atelier):
    """Une vue à trois écrans, dans son onglet : au-dessus du canevas, un onglet par écran, à son titre — ou à son nom s'il
    n'en a pas —, puis « + » ; leur bande est entre la barre et le canevas : elle ne défile pas avec lui, et ne déplace pas
    sa fenêtre. Le canevas dessine un écran à la fois, le premier d'abord : ses éléments, et ceux de tous les
    écrans ; la barre d'écrans y a ses onglets et marque celui qu'on dessine, les boutons d'écran y portent leur texte, et
    celui qui ne mène nulle part de là est éteint, comme dans la fenêtre : « Précédent » sur le premier, « Suivant » sur
    le dernier. Un clic sur un onglet dessine son écran, sans rien changer à la vue ; « Écran », dans la fiche, fait de même,
    et dit combien l'écran a d'éléments. Ce qui était choisi et n'est pas sur l'écran où l'on passe ne l'est plus ; ce
    qui est sur tous les écrans le reste. La racine du canevas dit l'écran dessiné comme la balise html de la fenêtre :
    la feuille de style de l'utilisateur, qui le nomme, s'y applique. Un clic sur la barre ou sur un bouton d'écran du
    canevas les choisit, et ne mène nulle part. Passer par un autre sous-onglet ne change pas d'écran."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, modele("écran"), {"perso.css": PERSO_CSS}, nom="Ecrans", vis={"Main": navigue()})
    assert onglets_d_ecrans(page) == {"ecrans": TROIS, "dessine": "accueil", "plus": "+"}
    assert list(canevas(page)["places"]) == SUR["accueil"] and not canevas(page)["modifie"]
    assert menent(page) == {"montre": "accueil", "barre": [["Accueil", True], ["Mesures", False], ["reglages", False]],
                            "boutons": {"avant": "Précédent", "apres": "Suivant", "voir": "Voir les mesures"}, "eteints": ["avant"]}
    # Les onglets sont entre la barre et le canevas, et la fenêtre du canevas garde sa marge.
    barre, bande, onglets, cadre, marge = (box_of(page.locator(sel)) for sel in (".vd-bar", ".vd > .vd-strip", '.vd-screens[aria-label="Les écrans de la vue"]', ".vd-window", ".vd-scroll"))
    assert barre["y"] + barre["height"] <= bande["y"] and bande["y"] + bande["height"] <= marge["y"], (barre, bande, marge)
    assert bande["y"] <= onglets["y"] and onglets["y"] + onglets["height"] <= bande["y"] + bande["height"], (bande, onglets)
    assert cadre["y"] - marge["y"] == MARGE, (cadre, marge)
    assert [page.locator(f'.vd-screen[data-screen="{nom}"]').get_attribute("title") for nom in ("accueil", "mesures")] == [
        "L'écran « accueil », que la fenêtre montre au départ : un clic le dessine ; le clic droit le renomme, le recopie, le range, le retire",
        "L'écran « mesures » : un clic le dessine ; le clic droit le renomme, le recopie, le range, le retire"]
    plus = page.locator('.vd-screens [data-key="vd-screen-add"]')
    assert (plus.get_attribute("title"), plus.get_attribute("aria-label")) == ("Ajouter un écran", "Ajouter un écran")
    # La fiche de la vue : l'écran dessiné.
    assert fiche_lue(page, "vw-count", "vw-screen-count", "vw-screen", "vw-screen-title", "vw-screen-id") == [
        "12 éléments, 7 liés", "3 écrans ; ici, 3 éléments et 5 communs", "accueil", "Accueil", "accueil"]
    assert pourquoi(page, "vw-screen-count") == "Un élément commun est sur tous les écrans : il reste en place quand la fenêtre en change."
    assert choix_de(page, "vw-screen") == ["1. Accueil", "2. Mesures", "3. reglages"]
    assert couleur_de(page, "vu", ".fe-box") != "rgb(0, 0, 255)"
    # Un onglet : son écran.
    dessine_l_ecran(page, "mesures")
    expect(fiche(page, "vw-screen")).to_have_value("mesures")
    assert onglets_d_ecrans(page) == {"ecrans": TROIS, "dessine": "mesures", "plus": "+"}
    assert list(canevas(page)["places"]) == SUR["mesures"] and not canevas(page)["modifie"]
    assert menent(page) == {"montre": "mesures", "barre": [["Accueil", False], ["Mesures", True], ["reglages", False]], "boutons": {"avant": "Précédent", "apres": "Suivant"},
                            "eteints": []}
    assert fiche_lue(page, "vw-screen-count", "vw-screen-title", "vw-screen-id") == ["3 écrans ; ici, 2 éléments et 5 communs", "Mesures", "mesures"]
    assert couleur_de(page, "vu", ".fe-box") == "rgb(0, 0, 255)"                                  # la feuille de style nomme cet écran
    # « Écran », dans la fiche.
    regle(page, "vw-screen", "reglages")
    expect(page.locator('.vd-screen[data-screen="reglages"]')).to_have_attribute("aria-selected", "true")
    expect(fiche(page, "vw-screen-id")).to_have_value("reglages")
    assert list(canevas(page)["places"]) == SUR["reglages"] and fiche_lue(page, "vw-screen-title", "vw-screen-count") == [
        "", "3 écrans ; ici, 2 éléments et 5 communs"]
    assert menent(page)["eteints"] == ["apres"]                                                    # le dernier écran : « Suivant » ne mène nulle part
    # Ce qui est choisi : un élément de l'écran qu'on quitte ne l'est plus, un élément de tous les écrans le reste.
    choisit(page, "appui")
    dessine_l_ecran(page, "accueil")
    expect(fiche(page, "vw-screen")).to_have_value("accueil")
    assert canevas(page)["choisis"] == []
    choisit(page, "vu")
    dessine_l_ecran(page, "mesures")
    assert canevas(page)["choisis"] == ["vu"] and fiche_lue(page, "vi-id", "vi-screen") == ["vu", ""]
    # Un clic sur la barre, sur un bouton d'écran : ils sont choisis, le canevas ne change pas d'écran.
    sur_l_onglet = box_of(pose(page, "barre").locator(".fd-nav-tab", has_text="Accueil"))
    page.mouse.click(sur_l_onglet["x"] + sur_l_onglet["width"] / 2, sur_l_onglet["y"] + sur_l_onglet["height"] / 2)
    expect(fiche(page, "vi-id")).to_have_value("barre")
    pose(page, "apres").click()
    expect(fiche(page, "vi-id")).to_have_value("apres")
    assert onglets_d_ecrans(page)["dessine"] == "mesures" and canevas(page)["choisis"] == ["apres"]
    # Un autre sous-onglet, et retour : le même écran.
    sous_onglet(page, "Style")
    sous_onglet(page, "Dessin")
    assert onglets_d_ecrans(page)["dessine"] == "mesures" and list(canevas(page)["places"]) == SUR["mesures"]
    assert not canevas(page)["modifie"] and sur_le_disque(d) == modele("écran")


def test_ajouter_des_ecrans_a_une_vue(atelier):
    """Une vue dessinée n'a d'abord qu'un écran : au-dessus de sa fenêtre, « + Écran », seul, et la fiche de la vue le dit.
    Le premier écran ajouté fait de ce qui était dessiné le premier écran, « Écran 1 », et passe au second, vide : le
    canevas le dit. La barre d'écrans de la palette arrive sur tous les écrans ; le bouton d'écran, sur celui qu'on
    dessine — « Précédent » sur le dernier, où « Suivant » ne mènerait nulle part, « Suivant » ailleurs ; une variable
    posée, de même, sur l'écran qu'on dessine. Enregistrée, la vue est au format 3 : ses écrans, dans l'ordre, et
    l'écran de chaque élément ; le projet est vérifié sans reproche. Ctrl+Z défait un geste en montrant l'écran où il
    se voit ; défaire le premier ajout rend à la vue son seul écran, et Ctrl+Y lui rend les deux."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    assert onglets_d_ecrans(page) == {"ecrans": [], "dessine": "", "plus": "+ Écran"} and menent(page)["montre"] == ""
    cadre, marge = box_of(page.locator(".vd-window")), box_of(page.locator(".vd-scroll"))
    assert cadre["y"] - marge["y"] == MARGE                                                        # la fenêtre du canevas est où elle est avec des écrans
    plus = page.locator('.vd-screens [data-key="vd-screen-add"]')
    assert plus.get_attribute("title") == "Ajouter un écran : la fenêtre en montre alors un à la fois, et ce qui est dessiné ici devient le premier"
    cles = page.locator("#inspector [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)")
    assert cles[cles.index("vw-stop") + 1:cles.index("vw-files")] == [
        "vw-screens", "vw-one-screen", "vw-screen-add", "vw-popups", "vw-popup-count", "vw-popup-add"]
    assert fiche_lue(page, "vw-screens", "vw-one-screen") + [fiche(page, "vw-screen-add").inner_text()] == ["Écrans", "Un seul écran", "Ajouter un écran"]
    assert pourquoi(page, "vw-one-screen") == ("Avec plusieurs, la fenêtre en montre un à la fois : on passe de l'un à l'autre par une barre d'écrans ou des boutons posés sur la vue, "
                                               "ou par une variable du diagramme.")
    # Le premier écran ajouté : ce qui était dessiné devient « Écran 1 », et l'on dessine « Écran 2 ».
    plus.click()
    expect(fiche(page, "vw-screen")).to_have_value("ecran2")
    deux = [["Écran 1", "ecran1"], ["Écran 2", "ecran2"]]
    assert onglets_d_ecrans(page) == {"ecrans": deux, "dessine": "ecran2", "plus": "+"}
    assert canevas(page)["places"] == {} and canevas(page)["modifie"] and menent(page)["montre"] == "ecran2"
    assert page.locator(".vd-sheet .vd-empty p").first.inner_text() == "Cet écran est vide."
    assert fiche_lue(page, "vw-screen-count", "vw-screen-title", "vw-screen-id") == ["2 écrans ; ici, 0 élément", "Écran 2", "ecran2"]
    assert box_of(page.locator(".vd-window")) == cadre                                             # et sa fenêtre n'a pas bougé
    # La palette : la barre d'écrans, sur tous ; le bouton d'écran et une variable, sur l'écran qu'on dessine.
    page.locator('.vd-pal[data-kind="nav"]').click()
    expect(fiche(page, "vi-id")).to_have_value("onglets1")
    assert fiche_lue(page, "vi-screen", "vi-dir") == ["", ""] and choix_de(page, "vi-screen") == ["Tous les écrans", "Écran 1", "Écran 2"]
    assert menent(page)["barre"] == [["Écran 1", False], ["Écran 2", True]]
    page.locator('.vd-pal[data-kind="goto"]').click()
    expect(fiche(page, "vi-id")).to_have_value("aller1")
    assert fiche_lue(page, "vi-screen", "vi-to", "vi-text") == ["ecran2", "-1", ""] and menent(page)["boutons"] == {"aller1": "Précédent"}
    assert choix_de(page, "vi-to") == ["L'écran suivant", "L'écran précédent", "« Écran 1 »", "« Écran 2 »", "Fermer sa fenêtre"]
    dessine_l_ecran(page, "ecran1")
    expect(fiche(page, "vw-screen")).to_have_value("ecran1")
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe", "onglets1"]
    assert fiche_lue(page, "vw-screen-count")[0] == "2 écrans ; ici, 4 éléments et 1 commun"
    page.locator('.vd-pal[data-kind="goto"]').click()
    expect(fiche(page, "vi-id")).to_have_value("aller2")
    assert fiche_lue(page, "vi-screen", "vi-to") == ["ecran1", "+1"] and menent(page)["boutons"] == {"aller2": "Suivant"}
    page.locator('.vd-pal[data-var="produit"]').click()
    expect(fiche(page, "vi-var")).to_have_value("produit")
    assert fiche_lue(page, "vi-id", "vi-screen") == ["afficheur1", "ecran1"]
    # Enregistrée : le format 3.
    enregistre(page)
    ecrit_ = sur_le_disque(d)
    place = {e["id"]: [e["x"], e["y"]] for e in ecrit_["items"]}
    assert ecrit_ == {"format": 3, "window": {"w": 640, "h": 480}, "screens": [{"id": "ecran1", "title": "Écran 1"}, {"id": "ecran2", "title": "Écran 2"}], "items": [
        *({**e, "screen": "ecran1"} for e in ({"id": e["id"], "kind": e["kind"], **{k: v for k, v in e.items() if k not in ("id", "kind")}} for e in QUATRE["items"])),
        {"id": "onglets1", "kind": "nav", "x": place["onglets1"][0], "y": place["onglets1"][1], "design": "soft"},
        {"id": "aller1", "kind": "goto", "screen": "ecran2", "x": place["aller1"][0], "y": place["aller1"][1], "design": "soft", "to": "-1"},
        {"id": "aller2", "kind": "goto", "screen": "ecran1", "x": place["aller2"][0], "y": place["aller2"][1], "design": "soft", "to": "+1"},
        {"id": "afficheur1", "kind": "field", "screen": "ecran1", "var": "produit", "x": place["afficheur1"][0], "y": place["afficheur1"][1], "design": "soft"}]}
    with open(os.path.join(d, "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
        texte = f.read()
    assert texte.startswith('{\n  "format": 3,\n  "window": {"w": 640, "h": 480},\n  "screens": [\n    {"id": "ecran1", "title": "Écran 1"},\n    {"id": "ecran2", "title": "Écran 2"}\n  ],\n  "items": [\n'
                            '    {"id": "gain", "kind": "field", "screen": "ecran1", "var": "gain", "x": 40, "y": 40},\n')
    assert verifie_le_projet(srv) == []
    # Ctrl+Z : chaque geste défait se voit, sur l'écran où il est.
    page.keyboard.press("Control+z")
    expect(pose(page, "afficheur1")).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(pose(page, "aller2")).to_have_count(0)
    assert onglets_d_ecrans(page)["dessine"] == "ecran1"
    page.keyboard.press("Control+z")                                                               # « aller1 », posé sur l'autre écran
    expect(page.locator('.vd-screen[data-screen="ecran2"]')).to_have_attribute("aria-selected", "true")
    assert list(canevas(page)["places"]) == ["onglets1"]
    page.keyboard.press("Control+z")
    expect(pose(page, "onglets1")).to_have_count(0)
    assert onglets_d_ecrans(page) == {"ecrans": deux, "dessine": "ecran2", "plus": "+"} and canevas(page)["places"] == {}
    page.keyboard.press("Control+z")                                                               # le premier ajout : la vue n'a plus qu'un écran
    expect(page.locator(".vd-screens .vd-screen[data-screen]")).to_have_count(0)
    expect(fiche(page, "vw-one-screen")).to_be_visible()
    assert onglets_d_ecrans(page) == {"ecrans": [], "dessine": "", "plus": "+ Écran"} and list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe"]
    page.keyboard.press("Control+y")
    expect(page.locator(".vd-screens .vd-screen[data-screen]")).to_have_count(2)
    expect(fiche(page, "vw-screen")).to_have_value("ecran1")
    assert onglets_d_ecrans(page) == {"ecrans": deux, "dessine": "ecran1", "plus": "+"} and list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe"]


NOM_REFUSE = "Un nom d'écran : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »."
LE_MENU_D_UN_ECRAN = ["m-view-screen-add", "m-view-screen-rename", "m-view-screen-dup", "m-view-screen-first", "m-view-screen-last", "m-view-screen-del"]


def menu_de_l_onglet(page, nom):
    """Ouvre, d'un clic droit, le menu de l'onglet d'un écran : rend ses entrées, [clé, libellé, éteinte ?]."""
    page.locator(f'.vd-screen[data-screen="{nom}"]').click(button="right")
    expect(page.locator(".menu")).to_be_visible()
    return page.locator(".menu > .menu-item").evaluate_all("(l) => l.map((e) => [e.dataset.key, e.textContent.trim(), e.disabled])")


def ecrans_du_modele(d):
    """Les écrans de la vue enregistrée, et ce qui est sur chacun : [[nom, titre, ses éléments]] ; puis ce qui est sur tous."""
    lu = sur_le_disque(d)
    return [[e["id"], e.get("title"), [x["id"] for x in lu["items"] if x.get("screen") == e["id"]]] for e in lu.get("screens", [])], [x["id"] for x in lu["items"] if "screen" not in x]


def test_renommer_recopier_ranger_retirer_un_ecran(atelier):
    """L'écran qu'on dessine a, dans la fiche de la vue, son titre et son nom. Le titre est ce qu'écrit son onglet — sur le
    canevas comme dans la barre d'écrans ; vidé, c'est le nom. Changer le nom emmène ce qui le nommait : ses éléments,
    les boutons d'écran qui y mènent. Un nom mal fait, ou celui d'un autre écran, est refusé, et le champ reprend le
    sien. Le clic droit sur un onglet propose la même chose pour cet écran, sans y passer : « Renommer l'écran… » ouvre
    une boîte qui prend le titre et le nom ensemble, et garde un refus sous les yeux. « Dupliquer » recopie l'écran
    juste après lui, avec ses éléments sous des noms libres, et y passe. « Vers le début », « Vers la fin » le rangent :
    le premier de la liste est celui que la fenêtre montre au départ, et la barre d'écrans suit. « Supprimer » retire
    l'écran avec ses éléments, le dit, et Ctrl+Z le rend. Retirer l'avant-dernier rend à la vue son seul écran : plus
    d'onglets, plus d'écran à dire, et la barre d'écrans restée là n'a plus rien à montrer — la fiche le dit, la
    vérification du projet aussi."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, modele("écran"), nom="Ecrans", vis={"Main": navigue()})
    # Le titre, puis le nom, dans la fiche.
    regle(page, "vw-screen-title", "Départ")
    expect(page.locator('.vd-screen[data-screen="accueil"]')).to_have_text("Départ")
    assert menent(page)["barre"][0] == ["Départ", True] and canevas(page)["modifie"]
    regle(page, "vw-screen-id", "depart")
    expect(page.locator('.vd-screen[data-screen="depart"]')).to_have_attribute("aria-selected", "true")
    expect(fiche(page, "vw-screen")).to_have_value("depart")
    assert onglets_d_ecrans(page)["ecrans"] == [["Départ", "depart"], ["Mesures", "mesures"], ["reglages", "reglages"]] and list(canevas(page)["places"]) == SUR["accueil"]
    assert fiche(page, "vw-screen-id").locator("xpath=ancestor::*[contains(@class, 'insp-field')]").locator(".has-tip").get_attribute("title") == (
        "Un bouton d'écran y mène par ce nom ; la feuille de style le nomme, « :root[data-shown-screen=\"depart\"] », et le script aussi, « filaire.showScreen('depart') ».")
    # Les refus : le champ reprend le nom de l'écran.
    for nom, refus in (("mes ures", NOM_REFUSE), ("filaire1", NOM_REFUSE), ("1er", NOM_REFUSE), ("reglages", "Un autre écran porte déjà le nom « reglages ».")):
        regle(page, "vw-screen-id", nom)
        expect(page.locator(".toast.error").last).to_have_text(refus)
        expect(fiche(page, "vw-screen-id")).to_have_value("depart")
    assert onglets_d_ecrans(page)["ecrans"][0] == ["Départ", "depart"]
    # Un titre vidé : l'onglet porte le nom.
    regle(page, "vw-screen-title", "  ")
    expect(page.locator('.vd-screen[data-screen="depart"]')).to_have_text("depart")
    # Le nom d'un écran où mène un bouton : le bouton suit.
    dessine_l_ecran(page, "mesures")
    expect(fiche(page, "vw-screen")).to_have_value("mesures")
    regle(page, "vw-screen-id", "releve")
    expect(page.locator('.vd-screen[data-screen="releve"]')).to_have_attribute("aria-selected", "true")
    enregistre(page)
    lu = sur_le_disque(d)
    assert ecrans_du_modele(d) == ([["depart", None, ["bienvenue", "voir", "saisie"]], ["releve", "Mesures", ["courbe", "recu"]], ["reglages", None, ["appui", "arret"]]], COMMUNS)
    assert [e["to"] for e in lu["items"] if e["kind"] == "goto"] == ["-1", "+1", "releve"] and lu["window"]["screen"] == "écran"
    # Le clic droit sur un onglet : cet écran-là, sans y passer.
    assert menu_de_l_onglet(page, "reglages") == [
        ["m-view-screen-add", "Ajouter un écran", False], ["m-view-screen-rename", "Renommer l'écran…", False], ["m-view-screen-dup", "Dupliquer l'écran", False],
        ["m-view-screen-first", "Déplacer vers le début", False], ["m-view-screen-last", "Déplacer vers la fin", True], ["m-view-screen-del", "Supprimer l'écran", False]]
    page.locator('.menu [data-key="m-view-screen-rename"]').click()
    boite = page.locator(".dialog")
    expect(boite.locator('[data-key="sc-id"]')).to_have_value("reglages")
    assert boite.locator('[data-key="sc-title"]').input_value() == "" and boite.locator(".btn.primary").inner_text() == "Renommer"
    boite.locator('[data-key="sc-title"]').fill("Réglages")
    boite.locator('[data-key="sc-id"]').fill("releve")
    boite.locator(".btn.primary").click()
    expect(boite.locator(".field-error")).to_have_text("Un autre écran porte déjà le nom « releve ».")                 # la boîte reste ouverte
    boite.locator('[data-key="sc-id"]').fill("options")
    boite.locator('[data-key="sc-id"]').press("Enter")
    expect(page.locator(".dialog")).to_have_count(0)
    expect(page.locator('.vd-screen[data-screen="options"]')).to_have_text("Réglages")
    assert onglets_d_ecrans(page) == {"ecrans": [["depart", "depart"], ["Mesures", "releve"], ["Réglages", "options"]], "dessine": "releve", "plus": "+"}
    # « Dupliquer » : juste après lui, ses éléments sous des noms libres ; on y passe.
    assert [e[2] for e in menu_de_l_onglet(page, "depart")] == [False, False, False, True, False, False]          # le premier ne va pas plus vers le début
    page.keyboard.press("Escape")
    menu_de_l_onglet(page, "releve")
    page.locator('.menu [data-key="m-view-screen-dup"]').click()
    expect(page.locator('.vd-screen[data-screen="ecran4"]')).to_have_attribute("aria-selected", "true")
    expect(fiche(page, "vw-screen")).to_have_value("ecran4")
    assert onglets_d_ecrans(page)["ecrans"] == [["depart", "depart"], ["Mesures", "releve"], ["Mesures (copie)", "ecran4"], ["Réglages", "options"]]
    lus = canevas(page)["places"]
    assert list(lus) == COMMUNS[:4] + ["allume", "graphe1", "afficheur1"] and (lus["graphe1"], lus["afficheur1"][:2]) == ([20, 50, 440, 190], [20, 256])
    assert fiche_lue(page, "vw-screen-count", "vw-screen-title")== ["4 écrans ; ici, 2 éléments et 5 communs", "Mesures (copie)"]
    # Ranger : vers le début, vers la fin.
    fiche(page, "vw-screen-first").click()
    expect(page.locator(".vd-screens .vd-screen[data-screen]").nth(1)).to_have_attribute("data-screen", "ecran4")
    fiche(page, "vw-screen-first").click()
    expect(page.locator(".vd-screens .vd-screen[data-screen]").first).to_have_attribute("data-screen", "ecran4")
    expect(fiche(page, "vw-screen-first")).to_be_disabled()
    assert onglets_d_ecrans(page) == {"ecrans": [["Mesures (copie)", "ecran4"], ["depart", "depart"], ["Mesures", "releve"], ["Réglages", "options"]], "dessine": "ecran4", "plus": "+"}
    assert menent(page)["barre"] == [["Mesures (copie)", True], ["depart", False], ["Mesures", False], ["Réglages", False]]
    assert choix_de(page, "vw-screen") == ["1. Mesures (copie)", "2. depart", "3. Mesures", "4. Réglages"]
    menu_de_l_onglet(page, "depart")
    page.locator('.menu [data-key="m-view-screen-last"]').click()
    expect(page.locator(".vd-screens .vd-screen[data-screen]").nth(2)).to_have_attribute("data-screen", "depart")
    assert onglets_d_ecrans(page)["dessine"] == "ecran4" and fiche(page, "vw-screen-last").is_enabled()
    # « Supprimer » : l'écran et ses éléments ; Ctrl+Z le rend, et le montre.
    fiche(page, "vw-screen-del").click()
    expect(page.locator(".toast").last).to_have_text("L'écran est retiré, avec ses 2 éléments. Ctrl+Z le rend.")
    expect(page.locator('.vd-screen[data-screen="ecran4"]')).to_have_count(0)
    expect(fiche(page, "vw-screen")).to_have_value("releve")
    assert onglets_d_ecrans(page) == {"ecrans": [["Mesures", "releve"], ["depart", "depart"], ["Réglages", "options"]], "dessine": "releve", "plus": "+"}
    page.keyboard.press("Control+z")
    expect(page.locator('.vd-screen[data-screen="ecran4"]')).to_have_attribute("aria-selected", "true")
    assert list(canevas(page)["places"]) == COMMUNS[:4] + ["allume", "graphe1", "afficheur1"]
    page.keyboard.press("Control+y")
    expect(page.locator('.vd-screen[data-screen="ecran4"]')).to_have_count(0)
    # Un écran sans élément à lui se retire sans rien emporter, et sans rien avoir à dire.
    fiche(page, "vw-screen-add").click()
    expect(fiche(page, "vw-screen")).to_have_value("ecran4")
    assert fiche_lue(page, "vw-screen-title", "vw-screen-count") == ["Écran 4", "4 écrans ; ici, 0 élément et 5 communs"]
    avant = page.locator(".toast").count()
    menu_de_l_onglet(page, "ecran4")
    page.locator('.menu [data-key="m-view-screen-del"]').click()
    expect(page.locator('.vd-screen[data-screen="ecran4"]')).to_have_count(0)
    expect(fiche(page, "vw-screen")).to_have_value("options")
    assert page.locator(".toast").count() <= avant
    enregistre(page)
    assert ecrans_du_modele(d) == ([["releve", "Mesures", ["courbe", "recu"]], ["depart", None, ["bienvenue", "voir", "saisie"]], ["options", "Réglages", ["appui", "arret"]]], COMMUNS)
    # Retirer jusqu'à l'avant-dernier : la vue retrouve son seul écran.
    fiche(page, "vw-screen-del").click()
    expect(page.locator(".toast").last).to_have_text("L'écran est retiré, avec ses 2 éléments. Ctrl+Z le rend.")
    expect(fiche(page, "vw-screen")).to_have_value("depart")
    fiche(page, "vw-screen-del").click()
    expect(page.locator(".toast").last).to_have_text("L'écran est retiré, avec ses 3 éléments. Ctrl+Z le rend.")
    expect(page.locator(".vd-screens .vd-screen[data-screen]")).to_have_count(0)
    expect(fiche(page, "vw-one-screen")).to_be_visible()
    assert onglets_d_ecrans(page) == {"ecrans": [], "dessine": "", "plus": "+ Écran"} and menent(page) == {
        "montre": "", "barre": [], "boutons": {"avant": "Précédent", "apres": "Suivant"}, "eteints": []}
    assert list(canevas(page)["places"]) == COMMUNS[:4] + ["courbe", "recu", "allume"]
    choisit(page, "barre")
    assert fiche_lue(page, "vi-no-screens", "vi-screen") == ["Rien à montrer : un seul écran", None]
    assert pourquoi(page, "vi-no-screens") == "« + Écran », au-dessus du canevas, en ajoute un."
    enregistre(page)
    lu = sur_le_disque(d)
    assert lu["format"] == 3 and "screens" not in lu and lu["window"] == {"title": "Écrans", "w": 500, "h": 380, "stop": "arrêter"} and not [e for e in lu["items"] if "screen" in e]
    vue_ = "L'IHM « principale »"
    assert verifie_le_projet(srv, "Ecrans") == [
        ["warning", f"{vue_} : la barre d'écrans « barre » n'a rien à montrer : la vue n'a pas d'écrans. Ajoutez-en dans l'éditeur de la vue."],
        ["warning", f"{vue_} : le bouton d'écran « avant » ne mène nulle part : la vue n'a pas d'écrans. Ajoutez-en dans l'éditeur de la vue."],
        ["warning", f"{vue_} : le bouton d'écran « apres » ne mène nulle part : la vue n'a pas d'écrans. Ajoutez-en dans l'éditeur de la vue."]]
    # Ctrl+Z rend l'écran retiré, et ce que la vue disait de ses écrans.
    page.keyboard.press("Control+z")
    expect(page.locator(".vd-screens .vd-screen[data-screen]")).to_have_count(2)
    expect(fiche(page, "vi-screen")).to_have_value("")                                             # la barre, restée choisie, retrouve son écran : tous
    assert onglets_d_ecrans(page)["ecrans"] == [["Mesures", "releve"], ["depart", "depart"]]
    enregistre(page)
    assert ecrans_du_modele(d) == ([["releve", "Mesures", ["courbe", "recu"]], ["depart", None, ["bienvenue", "voir", "saisie"]]], COMMUNS)
    assert sur_le_disque(d)["window"]["screen"] == "écran" and verifie_le_projet(srv, "Ecrans") == []


# Deux éléments de plus, mal rangés : un bouton qui mène à un écran que la vue n'a pas, un texte sur un écran qu'elle n'a pas.
EGARES = [{"id": "perdu", "kind": "goto", "screen": "accueil", "x": 200, "y": 120, "to": "nulle"}, {"id": "ailleurs", "kind": "label", "screen": "disparu", "x": 200, "y": 180, "text": "Ailleurs"}]
OU = ["Tous les écrans", "Accueil", "Mesures", "reglages"]


def menu_d_ecran_de(page, nom):
    """Ouvre, d'un clic droit sur un élément, son menu, puis « Mettre sur l'écran » : rend les lignes du sous-menu,
    [libellé, cochée ?]."""
    pose(page, nom).click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item.has-sub", has_text="Mettre sur l'écran").click()
    expect(page.locator(".menu.sub")).to_be_visible()
    return page.locator(".menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.textContent.trim(), e.getAttribute('aria-checked') === 'true'])")


def test_l_ecran_d_un_element(atelier):
    """« Écran », dans la fiche d'un élément, dit où il se voit : son écran, ou « Tous les écrans ». Le mettre sur un autre
    écran l'ôte de celui qu'on dessine ; sur tous, il reste en place quand le canevas en change. Plusieurs éléments
    choisis se rangent ensemble — la fiche dit « (plusieurs) » quand ils ne sont pas au même endroit —, et le clic droit
    propose « Mettre sur l'écran ». Une copie collée arrive sur l'écran qu'on dessine, sauf celle d'un élément de tous
    les écrans, qui le reste. Un élément rangé sur un écran que la vue n'a pas se voit sur tous, et sa fiche le dit ainsi.
    Le bouton d'écran dit où il mène, et porte le titre de son écran, « Suivant » ou « Précédent » tant qu'on n'écrit
    pas son texte ; s'il mène à un écran que la vue n'a pas, sa fiche le dit. La barre d'écrans se met en colonne.
    L'ordre de tabulation se règle écran par écran, sur ce que le canevas montre, et la page le suit."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, modele(elements=ELEMENTS + EGARES), nom="Ecrans", vis={"Main": navigue()})
    assert list(canevas(page)["places"]) == SUR["accueil"] + ["perdu", "ailleurs"]
    egare = ["warning", "ihm/principale/vue.ihm.json : l'élément « ailleurs » est sur l'écran « disparu », que la vue n'a pas. Il est montré sur tous les écrans."]
    perdu = ["warning", "L'IHM « principale » : le bouton d'écran « perdu » mène à « nulle », un écran que la vue n'a pas : il ne fait rien."]
    assert verifie_le_projet(srv, "Ecrans") == [egare, perdu]
    # La fiche d'un élément : son écran.
    choisit(page, "saisie")
    assert fiche_lue(page, "vi-screen") == ["accueil"] and choix_de(page, "vi-screen") == OU
    assert fiche(page, "vi-screen").locator("xpath=ancestor::*[contains(@class, 'insp-field')]").locator(".has-tip").get_attribute("title") == (
        "L'écran où il se voit. Sur tous les écrans, il reste en place quand la fenêtre en change : un titre, une barre d'écrans, un bouton « Arrêter ».")
    regle(page, "vi-screen", "reglages")
    expect(pose(page, "saisie")).to_have_count(0)                                                  # il n'est plus sur l'écran qu'on dessine
    expect(fiche(page, "vw-screen-count")).to_have_text("3 écrans ; ici, 3 éléments et 6 communs")
    assert canevas(page)["choisis"] == [] and canevas(page)["modifie"]
    dessine_l_ecran(page, "reglages")
    assert list(canevas(page)["places"]) == ["barre", "avant", "apres", "vu", "saisie", "appui", "allume", "arret", "ailleurs"]
    choisit(page, "saisie")
    regle(page, "vi-screen", "")
    expect(fiche(page, "vi-screen")).to_have_value("")
    dessine_l_ecran(page, "mesures")
    assert canevas(page)["choisis"] == ["saisie"] and fiche_lue(page, "vi-id", "vi-screen") == ["saisie", ""]         # sur tous : il est resté, et choisi
    # Un élément rangé sur un écran que la vue n'a pas : il se voit sur tous.
    choisit(page, "ailleurs")
    assert fiche_lue(page, "vi-screen") == [""]
    # Plusieurs éléments : « (plusieurs) », puis le même écran.
    dessine_l_ecran(page, "reglages")
    choisit(page, "appui")
    choisit_aussi(page, "saisie")
    assert fiche_lue(page, "vw-screen-of") == ["?"] and choix_de(page, "vw-screen-of") == ["(plusieurs)"] + OU
    regle(page, "vw-screen-of", "reglages")
    expect(fiche(page, "vw-screen-of")).to_have_value("reglages")
    assert choix_de(page, "vw-screen-of") == OU and sorted(canevas(page)["choisis"]) == ["appui", "saisie"]
    # Le clic droit : « Mettre sur l'écran ».
    assert menu_d_ecran_de(page, "appui") == [["Tous les écrans", False], ["Accueil", False], ["Mesures", False], ["reglages", True]]
    page.locator(".menu.sub .menu-item", has_text="Accueil").click()
    expect(pose(page, "appui")).to_have_count(0)
    expect(pose(page, "saisie")).to_have_count(0)
    assert list(canevas(page)["places"]) == ["barre", "avant", "apres", "vu", "allume", "arret", "ailleurs"]
    dessine_l_ecran(page, "accueil")
    assert list(canevas(page)["places"]) == ["barre", "avant", "apres", "vu", "bienvenue", "voir", "saisie", "appui", "allume", "perdu", "ailleurs"]
    assert menu_d_ecran_de(page, "vu") == [["Tous les écrans", True], ["Accueil", False], ["Mesures", False], ["reglages", False]]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    # Copier, coller : la copie arrive sur l'écran qu'on dessine ; celle d'un élément de tous les écrans le reste.
    choisit(page, "saisie")
    page.keyboard.press("Control+c")
    dessine_l_ecran(page, "mesures")
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("champ1")
    assert fiche_lue(page, "vi-screen", "vi-var") == ["mesures", "saisie"]
    choisit(page, "vu")
    page.keyboard.press("Control+d")
    expect(fiche(page, "vi-id")).to_have_value("texte1")
    assert fiche_lue(page, "vi-screen") == [""]
    choisit(page, "courbe")
    page.keyboard.press("Control+d")
    expect(fiche(page, "vi-id")).to_have_value("graphe1")
    assert fiche_lue(page, "vi-screen") == ["mesures"]
    # Le bouton d'écran : où il mène, ce qu'il porte.
    dessine_l_ecran(page, "accueil")
    choisit(page, "voir")
    assert fiche_lue(page, "vi-to", "vi-text") == ["mesures", "Voir les mesures"] and page.locator("#inspector .insp-kind").inner_text() == "Mène d'un écran à l'autre"
    assert choix_de(page, "vi-to") == ["L'écran suivant", "L'écran précédent", "« Accueil »", "« Mesures »", "« reglages »", "Fermer sa fenêtre"]
    regle(page, "vi-text", "")
    for ou, texte in (("mesures", "Mesures"), ("reglages", "reglages"), ("+1", "Suivant"), ("-1", "Précédent")):
        regle(page, "vi-to", ou)
        expect(pose(page, "voir").locator(".fd-goto")).to_have_text(texte)
    choisit(page, "perdu")
    assert fiche_lue(page, "vi-to") == ["nulle"] and choix_de(page, "vi-to")[0] == "« nulle » (pas un écran de la vue)" and menent(page)["boutons"]["perdu"] == "Écran"
    # La barre d'écrans, en colonne.
    choisit(page, "barre")
    assert fiche_lue(page, "vi-dir") == [""] and choix_de(page, "vi-dir") == ["En ligne", "En colonne"]
    regle(page, "vi-dir", "v")
    expect(pose(page, "barre").locator(".fd-nav")).to_have_class("fd fd-nav vertical")
    regle(page, "vi-dir", "")
    expect(pose(page, "barre").locator(".fd-nav")).to_have_class("fd fd-nav")
    # L'ordre de tabulation : ce que le canevas montre, écran par écran.
    bouton = page.locator('.vd-bar [data-key="vd-tab-order"]')
    bouton.click()
    expect(bouton).to_have_attribute("aria-pressed", "true")
    assert rangs(page) == {nom: "·" for nom in ("barre", "avant", "apres", "voir", "saisie", "appui", "perdu")}
    for nom in ("saisie", "voir"):
        pose(page, nom).click(position={"x": 4, "y": 4})
    assert rangs(page) == {"barre": "·", "avant": "·", "apres": "·", "voir": "2", "saisie": "1", "appui": "·", "perdu": "·"}
    page.keyboard.press("Escape")
    expect(bouton).to_have_attribute("aria-pressed", "false")
    dessine_l_ecran(page, "reglages")
    bouton.click()
    expect(bouton).to_have_attribute("aria-pressed", "true")
    assert rangs(page) == {nom: "·" for nom in ("barre", "avant", "apres", "arret")}                 # les rangs de l'autre écran ne sont pas d'ici
    for nom in ("arret", "barre"):
        pose(page, nom).click(position={"x": 4, "y": 4})
    assert rangs(page) == {"barre": "2", "avant": "·", "apres": "·", "arret": "1"}
    page.keyboard.press("Escape")
    expect(bouton).to_have_attribute("aria-pressed", "false")
    enregistre(page)
    assert rangs_du_modele(d) == {"barre": 2, "voir": 2, "saisie": 1, "arret": 1}                   # ceux de l'écran « Accueil » sont restés
    lu = {e["id"]: e for e in sur_le_disque(d)["items"]}
    assert [lu[nom].get("screen") for nom in ("saisie", "appui", "champ1", "texte1", "graphe1", "voir")] == ["accueil", "accueil", "mesures", None, "mesures", "accueil"]
    assert lu["voir"] == {"id": "voir", "kind": "goto", "screen": "accueil", "x": 20, "y": 120, "to": "-1", "tab": 2} and "dir" not in lu["barre"]
    assert "screen" not in lu["ailleurs"] and verifie_le_projet(srv, "Ecrans") == [perdu]          # enregistré, l'élément égaré est sur tous les écrans, sans plus rien dire
    # La page suit : sur le premier écran, la saisie, puis ce qui a le rang 2 — la barre et le bouton, dans l'ordre du dessin —, puis le reste.
    assert ordre_de_tab(srv, page) == ["saisie", "barre", "apres", "appui"]


QUI_DIT_L_ECRAN = ["(aucune)", "écran — abc, entrée", "vu — abc, sortie", "demande — I32, entrée", "étape — I32, sortie", "saisie — DBL, entrée", "reçu — DBL, sortie",
                   "tours — I32, sortie", "étage — I32, entrée", "page — abc, locale", "rang — I32, locale"]
SANS_ELLE = ("Une variable du VI principal ou une variable globale : un nombre — le rang de l'écran, à partir de 0 — ou un texte — son nom. Une commande : la fenêtre la règle à chaque "
             "changement d'écran, et le diagramme change d'écran en l'écrivant. Un indicateur : seul le diagramme choisit l'écran.")
EN_COMMANDE = "Une commande : la fenêtre la règle à chaque changement d'écran, et le diagramme change d'écran en l'écrivant. Une valeur qui ne désigne aucun écran laisse la fenêtre où elle est."
EN_INDICATEUR = ("Un indicateur : seul le diagramme choisit l'écran. Tant qu'il tourne, la barre et les boutons d'écran ne se cliquent pas. Une valeur qui ne désigne aucun écran laisse la "
                 "fenêtre où elle est.")
# Ce que le canevas éteint sur l'écran « mesures », celui du milieu, quand seul le diagramme choisit l'écran : ce qui mène
# à un autre — les deux autres onglets de la barre, « Précédent » et « Suivant ».
AILLEURS = ["apres", "avant", "barre:accueil", "barre:reglages"]


def aide_de(page, cle):
    """Ce que dit l'aide d'un champ de la fiche, sous son « ? »."""
    return fiche(page, cle).locator("xpath=ancestor::*[contains(@class, 'insp-field')]").locator(".has-tip").get_attribute("title")


def test_la_variable_de_l_ecran_montre(atelier):
    """« Variable », sous « Écrans », dans la fiche de la vue : les variables du VI principal qui peuvent dire un écran —
    un nombre, un texte ; pas un booléen —, avec leur type et leur portée. Sans variable, la fiche dit ce qu'elle serait.
    Une commande de texte vaut le nom de l'écran ; un indicateur numérique, son rang, et seul le diagramme choisit alors
    l'écran : la fiche le dit pour l'écran qu'on dessine, et le canevas éteint, comme le fera la fenêtre, la barre et les
    boutons qui mènent à un autre écran. Une variable locale prend le rôle qu'on lui donne
    (« Rôle ») : une commande se déclare dans « vars », un indicateur n'a rien à déclarer. La vue enregistre la variable par
    son identifiant, et le projet est vérifié sans reproche. Une variable qui ne dit pas un écran, ou que le VI n'a pas
    — le modèle écrit à la main —, reste dans la liste avec ce qui ne va pas ; l'onglet « Erreurs » le dit, et en choisir
    une qui convient retire la ligne."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, modele(), nom="Ecrans", vis={"Main": navigue()})
    assert fiche_lue(page, "vw-screen-var") == [""] and choix_de(page, "vw-screen-var") == QUI_DIT_L_ECRAN
    assert aide_de(page, "vw-screen-var") == SANS_ELLE and fiche(page, "vw-screen-role").count() == 0
    assert menent(page)["eteints"] == ["avant"]                                                    # le premier écran n'a pas de précédent, rien d'autre n'est éteint
    # Une commande de texte.
    regle(page, "vw-screen-var", "ecran")
    expect(fiche(page, "vw-screen-var")).to_have_value("ecran")
    assert aide_de(page, "vw-screen-var") == "Elle vaut le nom de l'écran montré : « accueil » pour celui-ci. " + EN_COMMANDE and canevas(page)["modifie"]
    assert fiche(page, "vw-screen-role").count() == 0                                              # une entrée du VI est une commande, sans qu'on le choisisse
    assert menent(page)["eteints"] == ["avant"]                                                    # la fenêtre change d'écran d'elle-même
    # Un indicateur numérique, lu depuis le deuxième écran.
    dessine_l_ecran(page, "mesures")
    expect(fiche(page, "vw-screen")).to_have_value("mesures")
    regle(page, "vw-screen-var", "etape")
    expect(fiche(page, "vw-screen-var")).to_have_value("etape")
    assert aide_de(page, "vw-screen-var") == "Elle vaut le rang de l'écran montré, à partir de 0 : 1 pour celui-ci. " + EN_INDICATEUR
    assert menent(page)["eteints"] == AILLEURS                                                     # seul le diagramme choisit : ce qui mène ailleurs est éteint
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"title": "Écrans", "w": 500, "h": 380, "stop": "arrêter", "screen": "etape"} and "vars" not in sur_le_disque(d)
    assert verifie_le_projet(srv, "Ecrans") == []
    # Une variable locale : son rôle se choisit.
    regle(page, "vw-screen-var", "rang")
    expect(fiche(page, "vw-screen-role")).to_have_value("indicator")
    assert choix_de(page, "vw-screen-role") == ["Indicateur", "Commande"] and aide_de(page, "vw-screen-var").endswith(EN_INDICATEUR)
    assert aide_de(page, "vw-screen-role") == "Indicateur : seul le diagramme l'écrit. Commande : la fenêtre la règle aussi. Une variable locale a le même rôle dans toute la vue."
    assert menent(page)["eteints"] == AILLEURS
    regle(page, "vw-screen-role", "control")
    expect(fiche(page, "vw-screen-role")).to_have_value("control")
    assert aide_de(page, "vw-screen-var") == "Elle vaut le rang de l'écran montré, à partir de 0 : 1 pour celui-ci. " + EN_COMMANDE
    assert menent(page)["eteints"] == []                                                           # une commande : de l'écran du milieu, tout mène quelque part
    enregistre(page)
    lu = sur_le_disque(d)
    assert lu["window"]["screen"] == "rang" and lu["vars"] == [{"var": "rang", "role": "control"}] and verifie_le_projet(srv, "Ecrans") == []
    regle(page, "vw-screen-role", "indicator")
    expect(fiche(page, "vw-screen-role")).to_have_value("indicator")
    assert aide_de(page, "vw-screen-var").endswith(EN_INDICATEUR) and menent(page)["eteints"] == AILLEURS
    enregistre(page)
    assert sur_le_disque(d)["vars"] == [{"var": "rang", "role": "indicator"}] and verifie_le_projet(srv, "Ecrans") == []     # une fois déclarée, « vars » dit son rôle
    regle(page, "vw-screen-var", "")
    expect(fiche(page, "vw-screen-role")).to_have_count(0)
    assert aide_de(page, "vw-screen-var") == SANS_ELLE and menent(page)["eteints"] == []
    enregistre(page)
    assert "screen" not in sur_le_disque(d)["window"]
    # Le modèle écrit à la main : un booléen, puis une variable que le VI n'a pas.
    dit_ = "L'écran montré par l'IHM « principale » (« screen » : "
    for nom, variable, choix, erreur in (
            ("Faux", "drapeau", "« drapeau » (ni un nombre ni un texte)",
             "« drapeau ») : « drapeau » (booléen) ne dit pas un écran. Il faut un nombre, le rang de l'écran à partir de 0, ou un texte, son nom."),
            ("Absente", "vitesse", "« vitesse » (absente du VI principal)", "« vitesse ») : le VI principal « Main » n'a pas de variable « vitesse » (ni de ce nom, ni de cet identifiant).")):
        d = dessine_dans(srv, page, modele(variable), nom=nom, vis={"Main": navigue()})
        assert fiche_lue(page, "vw-screen-var") == [variable] and choix_de(page, "vw-screen-var") == QUI_DIT_L_ECRAN + [choix] and aide_de(page, "vw-screen-var") == SANS_ELLE
        page.locator(".dock-tabs button", has_text="Erreurs").click()
        expect(page.locator(".diag.error .diag-msg")).to_have_text([dit_ + erreur])
        regle(page, "vw-screen-var", "page")
        expect(page.locator(".diag.error")).to_have_count(0)
        expect(fiche(page, "vw-screen-role")).to_have_value("indicator")
        assert choix_de(page, "vw-screen-var") == QUI_DIT_L_ECRAN
        enregistre(page)
        assert sur_le_disque(d)["window"]["screen"] == "page" and verifie_le_projet(srv, nom) == []


def ecrans_au_menu(page):
    """Déroule « Édition », « Écrans », et lit le sous-menu en une fois : [clé, libellé, éteinte ?, cochée ?] ; il reste ouvert."""
    page.locator('.menu-top[data-menu="edition"]').click()
    page.locator('.menu.bar [data-key="m-view-screens"]').focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator(".menu.bar .menu.sub")).to_be_visible()
    return page.locator(".menu.bar .menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.dataset.key ?? '', e.textContent.trim(), e.disabled, e.getAttribute('aria-checked')])")


def referme(page):
    """Referme un menu et son sous-menu."""
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)


def test_les_ecrans_au_menu_edition(atelier):
    """« Édition », « Écrans » : pour une vue qui n'a qu'un écran, seul « Ajouter un écran » sert. Dès qu'elle en a
    plusieurs, le sous-menu les liste, coche celui qu'on dessine, et un clic sur l'un d'eux le dessine ; les commandes
    qui suivent — renommer, dupliquer, déplacer, supprimer — valent pour l'écran dessiné, et s'éteignent quand elles ne
    mèneraient à rien. Le menu fait ce que font les onglets et la fiche."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, QUATRE)
    assert ecrans_au_menu(page) == [
        ["m-view-screen-add", "Ajouter un écran", False, None], ["m-view-screen-rename", "Renommer l'écran…", True, None], ["m-view-screen-dup", "Dupliquer l'écran", True, None],
        ["m-view-screen-first", "Déplacer vers le début", True, None], ["m-view-screen-last", "Déplacer vers la fin", True, None], ["m-view-screen-del", "Supprimer l'écran", True, None]]
    page.locator('.menu.bar .menu.sub [data-key="m-view-screen-add"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(fiche(page, "vw-screen")).to_have_value("ecran2")
    par_le_menu_de(page, "m-view-screens", "m-view-screen-add")
    expect(fiche(page, "vw-screen")).to_have_value("ecran3")
    # Le sous-menu liste les écrans, et coche celui qu'on dessine ; le dernier ne va pas plus vers la fin.
    assert ecrans_au_menu(page) == [
        ["", "Écran 1", False, "false"], ["", "Écran 2", False, "false"], ["", "Écran 3", False, "true"],
        ["m-view-screen-add", "Ajouter un écran", False, None], ["m-view-screen-rename", "Renommer l'écran…", False, None], ["m-view-screen-dup", "Dupliquer l'écran", False, None],
        ["m-view-screen-first", "Déplacer vers le début", False, None], ["m-view-screen-last", "Déplacer vers la fin", True, None], ["m-view-screen-del", "Supprimer l'écran", False, None]]
    page.locator(".menu.bar .menu.sub .menu-item", has_text="Écran 1").click()
    expect(page.locator('.vd-screen[data-screen="ecran1"]')).to_have_attribute("aria-selected", "true")
    expect(fiche(page, "vw-screen")).to_have_value("ecran1")
    assert list(canevas(page)["places"]) == ["gain", "pas", "tours", "courbe"]
    lu = ecrans_au_menu(page)
    assert [e[3] for e in lu[:3]] == ["true", "false", "false"] and [e[2] for e in lu[3:]] == [False, False, False, True, False, False]      # le premier ne va pas plus vers le début
    referme(page)
    # Les commandes valent pour l'écran dessiné.
    par_le_menu_de(page, "m-view-screens", "m-view-screen-rename")
    boite = page.locator(".dialog")
    expect(boite.locator('[data-key="sc-title"]')).to_have_value("Écran 1")
    assert boite.locator("h3").inner_text() == "Renommer l'écran" and boite.locator('[data-key="sc-id"]').input_value() == "ecran1"
    boite.locator('[data-key="sc-title"]').fill("Banc")
    boite.locator('[data-key="sc-title"]').press("Enter")
    expect(page.locator(".dialog")).to_have_count(0)
    expect(page.locator('.vd-screen[data-screen="ecran1"]')).to_have_text("Banc")
    par_le_menu_de(page, "m-view-screens", "m-view-screen-last")
    expect(page.locator(".vd-screens .vd-screen[data-screen]").nth(1)).to_have_attribute("data-screen", "ecran1")
    par_le_menu_de(page, "m-view-screens", "m-view-screen-dup")
    expect(fiche(page, "vw-screen")).to_have_value("ecran4")
    assert onglets_d_ecrans(page) == {"ecrans": [["Écran 2", "ecran2"], ["Banc", "ecran1"], ["Banc (copie)", "ecran4"], ["Écran 3", "ecran3"]], "dessine": "ecran4", "plus": "+"}
    assert list(canevas(page)["places"]) == ["champ1", "glissiere1", "afficheur1", "graphe1"]
    par_le_menu_de(page, "m-view-screens", "m-view-screen-del")
    expect(page.locator(".toast").last).to_have_text("L'écran est retiré, avec ses 4 éléments. Ctrl+Z le rend.")
    expect(fiche(page, "vw-screen")).to_have_value("ecran3")
    enregistre(page)
    assert ecrans_du_modele(d) == ([["ecran2", "Écran 2", []], ["ecran1", "Banc", ["gain", "pas", "tours", "courbe"]], ["ecran3", "Écran 3", []]], [])


def test_l_aide_dit_les_ecrans(atelier):
    """Le sujet « Dessiner l'IHM » de l'aide dit les écrans : en ajouter, les renommer, les ranger ; l'écran d'un élément ; la
    barre et le bouton d'écran ; la variable de l'écran montré, en commande ou en indicateur ; ce qui se passe dans la
    fenêtre quand elle change d'écran ; ce que le script et la feuille de style en savent ; le modèle ; l'exemple. La
    fiche d'une barre d'écrans y mène."""
    srv, page, _ = atelier
    dessine_dans(srv, page, modele("écran"), nom="Ecrans", vis={"Main": navigue()})
    choisit(page, "barre")
    assert canevas(page)["titre"] == "Barre d'écrans" and canevas(page)["sorte"] == "Mène d'un écran à l'autre"
    page.locator('#inspector .insp-title-line .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("Plusieurs écrans", "« + Écran », au-dessus du canevas", "ce qui était dessiné devient le premier écran", "Ctrl+Z le rend",
                  "Le premier de la liste est celui que la fenêtre montre au départ", "retirer l'avant-dernier rend à la vue son seul écran",
                  "L'écran d'un élément", "« Tous les écrans »", "« Mettre sur l'écran », au clic droit", "un graphe déroulant garde ses points",
                  "« Barre d'écrans », « Bouton d'écran »", "sous « Écrans et fenêtres »", "au suivant ou au précédent (« Mène à », dans sa fiche)",
                  "« Suivant » sur le dernier — est éteint, dans la fenêtre comme sur le canevas",
                  "La variable de l'écran montré", "« Variable », sous « Écrans », dans la fiche de la vue", "le rang de l'écran à partir de 0", "la fenêtre la règle à chaque changement d'écran, et le diagramme change d'écran en l'écrivant",
                  "seul le diagramme choisit l'écran", "Une valeur qui ne désigne aucun écran laisse la fenêtre où elle est",
                  "Changer d'écran, dans la fenêtre", "un bouton qu'on tenait sur l'écran qui s'en va est relâché", "la touche Tab qui suit prend le premier élément de l'écran montré",
                  "filaire.showScreen(name)", "filaire.screens", "filaire-screen", ':root[data-shown-screen="mesures"]', 'data-goto="mesures"', 'data-screen="mesures"',
                  "« screens »", "son écran « screen » — sans lui, il est sur tous", "« screen »", "DemoVueEcrans", "il ne mesure que sur « Mesures »",
                  "une barre et un bouton d'écran ont un rang", "l'ordre se règle écran par écran"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    assert "`" not in aide.locator(".help-body").inner_text()
    assert aide.locator(".help-list dt code", has_text="filaire.showScreen(name)").count() == 1 and aide.locator(".help-list dd code", has_text="filaire.screens").count() == 1
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)


# Un élément de l'écran « Mesures », posé hors de la fenêtre.
LOIN = {"id": "loin", "kind": "field", "screen": "mesures", "var": "recu", "x": 900, "y": 60}
LA_BARRE = ('<div class="fd fd-nav" role="navigation" aria-label="Écrans"><button type="button" class="fd-nav-tab" data-goto="accueil">Accueil</button>'
            '<button type="button" class="fd-nav-tab" data-goto="mesures">Mesures</button><button type="button" class="fd-nav-tab" data-goto="reglages">reglages</button></div>')


def boites_d_ecrans(texte):
    """Les boîtes de la page reprise, dans l'ordre : {nom: [son écran — rien : elle est sur tous —, cachée ?]}."""
    return {nom: [ecran or None, bool(cachee)]
            for nom, ecran, cachee in re.findall(r'^  <div id="([^"]+)" class="face-item vue-item[^"]*" style="[^"]*"(?: data-screen="([^"]*)")?( hidden)?[ >]', texte, re.M)}


def test_reprendre_a_la_main_une_vue_a_ecrans(atelier, fenetre):
    """« Reprendre la page à la main », pour une vue à écrans : dans la page écrite, chaque boîte dit son écran (data-screen),
    chaque onglet de la barre et chaque bouton d'écran dit où il mène (data-goto), et l'en-tête explique les écrans.
    L'élément posé hors de la fenêtre y est caché, comme dans toute page reprise. La vue, écrite à la main, garde ses
    écrans dans sa fiche — leurs noms, leurs titres, leur ordre, la variable de l'écran montré —, et la fiche dit que
    c'est la page qui les nomme : y changer un titre ne touche pas la page. L'aperçu joue la page reprise, écran par
    écran. Le programme compilé l'ouvre dans sa fenêtre : le premier écran, la barre qui mène aux autres, la variable
    qui suit, la feuille de style qui nomme l'écran montré ; et ce que la page cache d'elle-même reste caché sur son
    écran."""
    srv, page, _ = atelier
    dessin = modele("écran", elements=ELEMENTS + [LOIN])
    d = dessine_dans(srv, page, dessin, {"perso.css": PERSO_CSS}, nom="Ecrans", vis={"Main": navigue()})
    fiche(page, "vw-take").click()
    titre, annonce, _boutons = dialogue(page)
    assert titre == "Reprendre la page à la main ?" and annonce[0].startswith("Filaire écrit ihm/principale/index.html d'après ce dessin : 13 éléments, chacun à sa place.")
    assert annonce[1:] == ["Le dessin est gardé : « Dessinée ici », dans la fiche de la vue, y revient.", "1 élément est hors de la fenêtre : il reste dans la page, caché (« hidden »)."]
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".toast")).to_have_text(ECRITE)
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    # La page : l'écran de chaque boîte, où mène chaque onglet et chaque bouton, et ce que l'en-tête en dit.
    ecrite = fichier(d, "index.html")
    assert boites_d_ecrans(ecrite) == {e["id"]: [e.get("screen"), e["id"] == "loin"] for e in dessin["items"]}
    for attendu in (LA_BARRE, '<button type="button" class="fd fd-goto" data-goto="-1">Précédent</button>', '<button type="button" class="fd fd-goto" data-goto="+1">Suivant</button>',
                    '<button type="button" class="fd fd-goto" data-goto="mesures">Voir les mesures</button>', "Cette vue a plusieurs écrans (« screens », dans vue.ihm.json)",
                    "Une balise qui dit son écran (data-screen) n'est montrée que sur lui"):
        assert ecrite.count(attendu) == 1, attendu
    assert len(re.findall(r'<div id="loin" class="face-item vue-item" style="left: 900px; top: 60px[^"]*" data-screen="mesures" hidden data-filaire=', ecrite)) == 1
    # La fiche de la vue garde ses écrans, et dit que la page les nomme.
    sous_onglet(page, "Vue")
    expect(fiche(page, "vw-screen")).to_have_value("accueil")
    cles = page.locator("#inspector [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)")
    assert cles[cles.index("vw-stop") + 1:cles.index("vw-files")] == [
        "vw-screens", "vw-screen-count", "vw-screen", "vw-screen-title", "vw-screen-id", "vw-screen-add", "vw-screen-first", "vw-screen-last", "vw-screen-del", "vw-screen-var"]
    assert fiche_lue(page, "vw-screen-count", "vw-screen-title", "vw-screen-id", "vw-screen-var") == [
        "3 écrans, que la page nomme", "Accueil", "accueil", "ecran"]
    assert pourquoi(page, "vw-screen-count") == ("Une balise qui porte data-screen n'est montrée que sur le sien, et ce qui porte data-goto y mène d'un clic. Cette liste dit leurs noms, leurs "
                                                 "titres et leur ordre ; la page, elle, ne change que dans le sous-onglet « Page ».")
    assert aide_de(page, "vw-screen-id") == ('La page le nomme : data-screen="accueil" sur ses balises, data-goto="accueil" sur ce qui y mène. Le changer ici ne change pas la page : '
                                             "changez-le aussi dans le sous-onglet « Page ».")
    assert aide_de(page, "vw-screen") == "Celui dont on règle ici le titre, le nom et la place dans la liste. Le premier de la liste est celui que la fenêtre du programme montre au départ."
    assert page.locator(".vd-screens .vd-screen").count() == 0 or not page.locator(".vd-stage").is_visible()       # pas de canevas, pas d'onglets d'écrans
    regle(page, "vw-screen-title", "Départ")
    expect(fiche(page, "vw-screen")).to_contain_text("1. Départ")
    assert fichier(d, "index.html") == ecrite                                                      # la page n'a pas bougé
    # L'aperçu joue la page reprise : le premier écran, puis celui où mène la barre.
    vue = apercu(page)
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "accueil")
    assert list(rectangles(vue)) == SUR["accueil"]
    assert vue.evaluate("filaire.screens.map((e) => `${e.name} : ${e.title}`)") == ["accueil : Départ", "mesures : Mesures", "reglages : reglages"]
    assert vue.locator('#barre .fd-nav-tab[data-goto="accueil"]').inner_text() == "Accueil"         # l'onglet écrit dans la page garde son texte
    vue.locator('#barre .fd-nav-tab[data-goto="mesures"]').click()
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "mesures")
    assert list(rectangles(vue)) == SUR["mesures"] and vue.locator("#loin").is_hidden()
    expect(ligne(page, "écran").locator("output")).to_have_text("mesures")
    # Enregistrer : le modèle nomme la page, et garde ses écrans.
    sous_onglet(page, "Vue")
    enregistre(page)
    attendu = {**dessin, "page": "index.html", "screens": [{"id": "accueil", "title": "Départ"}, *ECRANS[1:]]}
    assert sur_le_disque(d) == {**attendu, "window": {**dessin["window"], "screen": "écran"}} and verifie_le_projet(srv, "Ecrans") == []
    # Le programme compilé ouvre la page reprise.
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, fen, _ = fenetre(os.path.join(d, "build", "bin", "Ecrans"))
    montre(fen, "accueil")
    expect(fen.locator(".vue-item")).to_have_count(13)
    depart = ecran_lu(fen)
    assert depart["visibles"] == SUR["accueil"] and depart["caches"] == ["courbe", "recu", "appui", "arret", "loin"]
    assert depart["onglets"] == [["Accueil", "accueil", True, False], ["Mesures", "mesures", False, False], ["reglages", "reglages", False, False]]
    assert depart["boutons"] == {"avant": ["Précédent", "-1", True], "apres": ["Suivant", "+1", False], "voir": ["Voir les mesures", "mesures", False]}
    assert depart["filaire"] == ["accueil", ["accueil : Départ", "mesures : Mesures", "reglages : reglages"]]
    assert fen.evaluate("getComputedStyle(document.querySelector('#vu .fe-box')).color") != "rgb(0, 0, 255)"
    onglet(fen, "mesures").click()
    montre(fen, "mesures")
    vu = ecran_lu(fen)
    assert vu["visibles"] == SUR["mesures"] and vu["caches"] == ["bienvenue", "voir", "saisie", "appui", "arret", "loin"]      # « loin », que la page cache, le reste sur son écran
    assert fen.evaluate("essai.attendre('vu', 'mesures').then(() => getComputedStyle(document.querySelector('#vu .fe-box')).color)") == "rgb(0, 0, 255)"
    expect(element(fen, "courbe").locator(".fg")).to_have_attribute("data-points", re.compile(r"^[1-9]\d*$"))
    element(fen, "apres").locator("button").click()
    montre(fen, "reglages")
    element(fen, "arret").locator(".fe-key").click()
    expect(etat_de(fen)).to_have_text("Programme terminé")
    ferme(fen)
    assert i.sortie() == 0


def test_l_apercu_d_une_vue_a_ecrans(atelier):
    """« Aperçu » joue la vue à écrans sans compiler : le premier écran d'abord, la barre et les boutons qui mènent aux
    autres. La variable de l'écran montré, une commande, reçoit de la page l'écran qu'elle montre, au départ puis à
    chaque changement : le panneau le lit, le journal le note. Un indicateur qui dit l'écran, lui, ne varie pas tout seul
    quand les autres varient — la fenêtre en changerait sans cesse : tant que le diagramme simulé tourne, la page
    n'en change pas d'elle-même, et le régler dans le panneau change l'écran ; un rang hors de la liste la laisse où elle
    est, et le journal le dit. Sa case « varie » reste là : cochée, elle fait défiler les écrans."""
    srv, page, _ = atelier
    dessine_dans(srv, page, modele("écran"), nom="Ecrans", vis={"Main": navigue()})
    vue = apercu(page)
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "accueil")
    expect(ligne(page, "écran").locator("output")).to_have_text("accueil")                         # la page a dit son écran à la commande
    assert list(rectangles(vue)) == SUR["accueil"]
    assert lignes(page) == [["vu", "indicator", None], ["étape", "indicator", True], ["allumé", "indicator", True], ["reçu", "indicator", True], ["tours", "indicator", True],
                            *([nom, "control", None] for nom in ("écran", "demande", "appui", "saisie", "arrêter", "étage", "forcer"))]
    vue.locator('#barre .fd-nav-tab[data-vers="mesures"]').click()
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "mesures")
    expect(ligne(page, "écran").locator("output")).to_have_text("mesures")
    assert list(rectangles(vue)) == SUR["mesures"]
    vue.locator("#apres button").click()
    expect(ligne(page, "écran").locator("output")).to_have_text("reglages")
    expect(page.locator(".vp-log li")).to_have_count(2)
    assert journal(page)[1] == ["info", "« écran » ← reglages  (3 réglages)"]                      # une ligne par commande : au départ, puis deux changements
    # Un indicateur dit l'écran : seul le programme simulé le choisit.
    dessine_dans(srv, page, modele("étape"), nom="Indic", vis={"Main": navigue()})
    vue = apercu(page)
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "accueil")
    lues = {nom: [role, varie] for nom, role, varie in lignes(page)}
    assert lues["étape"] == ["indicator", False] and lues["tours"] == ["indicator", True] and page.locator('[data-key="vp-vary-all"]').is_checked()
    expect(vue.locator('#barre .fd-nav-tab[data-vers="mesures"]')).to_be_disabled()
    assert vue.evaluate("[...document.querySelectorAll('[data-vers]')].filter((b) => !b.disabled).map((b) => b.dataset.vers)") == ["accueil"]
    champ = ligne(page, "étape").locator("input.fe-box")
    champ.fill("2")
    champ.press("Enter")
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "reglages")
    assert list(rectangles(vue)) == SUR["reglages"]
    champ.fill("7")
    champ.press("Enter")
    avis = "filaire : « étape » vaut 7, qui ne désigne aucun écran de la vue (un rang de 0 à 2) : la fenêtre reste sur « reglages »"
    expect(page.locator(".vp-log li.warn")).to_have_text([avis])
    assert vue.evaluate("document.documentElement.dataset.shownScreen") == "reglages"
    # Sa case « varie » : les écrans défilent — le rang va de 0 au dernier et retour, en six secondes.
    ligne(page, "étape").locator('[data-key="vp-vary"]').check()
    expect(vue.locator(":root")).not_to_have_attribute("data-shown-screen", "reglages")
    expect(vue.locator(":root")).to_have_attribute("data-shown-screen", "accueil", timeout=8000)
    assert len(journal(page)) == 2                                                                 # et aucun rang hors de la liste


def test_l_exemple_dans_l_editeur(atelier):
    """L'exemple DemoVueEcrans, tel qu'un workspace neuf le reçoit : sa ligne « IHM » ouvre le canevas sur le premier de
    ses trois écrans, « Réglages », avec ses onglets au-dessus de la fenêtre ; chaque onglet dessine son écran, aux
    places de son modèle, avec ce qui est sur tous les écrans. La fiche dit la variable de l'écran montré, « écran »,
    une commande de texte. Rien n'y est à redire, et le parcourir ne modifie rien."""
    srv, page, _ = atelier
    ouvre_la_vue(page, "DemoVueEcrans")
    lu = sur_le_disque(os.path.join(srv.workspace, "DemoVueEcrans"))
    assert lu["format"] == 3 and [e["id"] for e in lu["screens"]] == ["reglages", "mesures", "releves"]
    assert onglets_d_ecrans(page) == {"ecrans": [["Réglages", "reglages"], ["Mesures", "mesures"], ["Relevés", "releves"]], "dessine": "reglages", "plus": "+"}
    for nom in ("reglages", "mesures", "releves"):
        dessine_l_ecran(page, nom)
        expect(fiche(page, "vw-screen")).to_have_value(nom)
        vu = canevas(page)
        ici = [e for e in lu["items"] if e.get("screen", nom) == nom]
        assert {cle: place[:2] for cle, place in vu["places"].items()} == {e["id"]: [e["x"], e["y"]] for e in ici} and list(vu["places"]) == [e["id"] for e in ici]
        assert not vu["modifie"] and menent(page)["montre"] == nom
        assert menent(page)["barre"] == [[e["title"], e["id"] == nom] for e in lu["screens"]]
        assert page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    fenetre_ = lu["window"]
    assert page.evaluate("() => { const f = document.querySelector('.vd-window'); return [f.offsetWidth, f.offsetHeight, document.querySelector('.vd-tag').textContent]; }") == [
        820, 500, "Fenêtre du programme, 820 × 500, à l'échelle"]
    assert fiche_lue(page, "vw-title", "vw-mode", "vw-screen-var", "vw-count") == [fenetre_["title"], "", fenetre_["screen"], "19 éléments, 11 liés"]
    assert aide_de(page, "vw-screen-var").startswith("Elle vaut le nom de l'écran montré : « releves » pour celui-ci. Une commande : ")
    assert verifie_le_projet(srv, "DemoVueEcrans") == []
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".dock-tabs button", has_text="Erreurs")).to_have_class(re.compile(r"\bactive\b"))
    assert page.locator(".diag").count() == 0
