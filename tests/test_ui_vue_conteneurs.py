"""Un panneau, des onglets, à l'écran. Dans la fenêtre du programme, jouée par Chromium : chaque élément est posé dans son
conteneur, à sa place comptée depuis le coin de l'intérieur, et coupé à son bord ; l'intérieur a les mesures que dit le
format (docs/architecture.md, § 4) ; des onglets montrent un contenu à la fois — le premier au départ —, et ce qui est
caché vit encore ; un onglet qu'on quitte relâche le bouton qu'on y tenait, valide la saisie en cours et rend le clavier ;
la variable qui dit l'onglet montré — une commande, texte ou nombre, que la fenêtre règle, ou un indicateur, par lequel le
diagramme choisit seul ; un conteneur grisé ou invisible l'est avec ce qu'il contient ; la touche Tab suit le dessin.

Puis dans l'éditeur, onglet « Vue web » : la palette a ses conteneurs ; le canevas montre d'onglets le contenu d'un seul,
celui qu'on clique ; un élément lâché sur un conteneur y entre, lâché dehors en sort ; un conteneur se déplace, se copie
et se supprime avec ce qu'il contient ; dans son intérieur, on trace un cadre de sélection ; la fiche règle le titre d'un
panneau, les onglets — leur liste, leur barre, la variable qui dit l'onglet montré — et ce qui contient un élément ;
ranger, l'ordre de tabulation et les écrans tiennent compte de ce qui contient quoi. « Reprendre la page à la main » et
« Aperçu » ; l'aide ; l'exemple DemoVueOnglets, dans sa fenêtre et dans l'éditeur.

Ce que le cœur lit, vérifie et génère des conteneurs est dans tests/test_vue_conteneurs.py.

    python3 -m pytest tests/test_ui_vue_conteneurs.py
"""
import json
import os
import re
import shutil
from html.parser import HTMLParser

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_ui import box_of, browser  # noqa: F401
from test_ui_ihm import voit
from test_ui_vue_apercu import apercu, journal, ligne, lignes
from test_ui_vue_dessinee import (ARBRE, canevas, choisis, choisit, choisit_aussi, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, fiche_refaite, ordre_de_tab,
                                  par_le_menu, par_le_menu_de, places, pose, rangs, rangs_du_modele, regle, sans_defilement, sur_le_disque, verifie_le_projet, zone)
from test_ui_vue_ecrans import QUI_DIT_L_ECRAN, aide_de, dessine_l_ecran, ecrans_du_modele, menu_d_ecran_de, menu_de_l_onglet, onglets_d_ecrans, ouvre_la_vue
from test_ui_vue_reprise import ECRITE, dialogue
from test_ui_vue_style import fichier
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_conteneurs import ELEMENTS, EXEMPLE, ONGLETS, conteneurs, modele
from test_vue_ecrans import navigue

# Les programmes de ces essais : la vue d'essai de tests/test_vue_conteneurs.py, et la variable qui y dit l'onglet montré.
VARIABLES = {"Libre": None, "Texte": "écran", "Nombre": "étage", "Indic": "étape"}
# Ce que la page note de ses changements d'onglet, pour l'essai.
ECOUTE = "window.vus = []; document.addEventListener('filaire-onglet', (e) => window.vus.push(e.detail.onglets + ' : ' + e.detail.onglet));"
# Les mesures de l'intérieur d'un conteneur, pour chaque façon de le régler : ce que le format en dit (b : sa bordure ; T :
# la barre de titre d'un panneau ; S : la barre d'onglets). [réglages, [gauche, haut, largeur, hauteur] de l'intérieur dans
# une boîte de 300 × 200].
MESURES = [
    ({"kind": "panel"}, [1, 1, 298, 198]),                                             # sans titre : la bordure seule
    ({"kind": "panel", "text": "Titre"}, [1, 29, 298, 170]),                           # T = 28
    ({"kind": "panel", "text": "Titre", "size": 10}, [1, 29, 298, 170]),               # des lettres plus petites : T reste 28
    ({"kind": "panel", "text": "Titre", "size": 24}, [1, 39, 298, 160]),               # T = taille + 14
    ({"kind": "panel", "text": "Titre", "borderWidth": 4}, [4, 32, 292, 164]),
    ({"kind": "panel", "text": "Titre", "borderWidth": 0}, [0, 28, 300, 172]),
    ({"kind": "tabs"}, [1, 31, 298, 168]),                                             # en haut, d'office : S = 30
    ({"kind": "tabs", "side": "top", "size": 24}, [1, 41, 298, 158]),                  # S = taille + 16
    ({"kind": "tabs", "side": "bottom"}, [1, 1, 298, 168]),
    ({"kind": "tabs", "side": "bottom", "borderWidth": 3}, [3, 3, 294, 164]),
    ({"kind": "tabs", "side": "left"}, [121, 1, 178, 198]),                            # sur un côté : S = 120
    ({"kind": "tabs", "side": "left", "size": 24, "borderWidth": 2}, [122, 2, 176, 196]),
    ({"kind": "tabs", "side": "right"}, [1, 1, 178, 198]),
    ({"kind": "tabs", "side": "none"}, [1, 1, 298, 198]),                              # cachée : S = 0
    ({"kind": "tabs", "side": "ailleurs"}, [1, 31, 298, 168]),                         # un côté inconnu : en haut
]


class Programmes:
    """Les programmes à conteneurs de ces essais, chacun compilé la première fois qu'un essai le demande."""

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def fait(self, nom, vue_):
        if nom not in self.faits:
            d = conteneurs(self.racine, vue_, nom=nom)
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]

    def __getitem__(self, nom):
        return self.fait(nom, modele(VARIABLES[nom]))

    def exemple(self):
        """DemoVueOnglets, tel qu'il est livré."""
        if "DemoVueOnglets" not in self.faits:
            d = os.path.join(self.racine, "DemoVueOnglets")
            shutil.copytree(EXEMPLE, d)
            code, out = cli("build", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]
            self.faits["DemoVueOnglets"] = os.path.join(d, "build", "bin", "DemoVueOnglets")
        return self.faits["DemoVueOnglets"]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("conteneurs"))


def dedans(page):
    """Ce que la fenêtre montre de ses conteneurs, lu en une fois : pour chaque élément, la boîte qui le contient ('' : la
    fenêtre) et, dans des onglets, l'onglet de son contenu ; sa place dans ce contenu ; et s'il se voit."""
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#filaire-feuille .vue-item')].map((b) => { const contenu = b.parentElement.closest('.fd-hold');
        return [b.id, [contenu ? contenu.closest('.vue-item').id : '', contenu?.dataset.page ?? '', b.offsetLeft, b.offsetTop, b.getClientRects().length > 0]]; }))""")


# Où la fenêtre pose chaque élément de la vue d'essai, sur le premier onglet : dans quoi, sur quel onglet, à quelle place,
# et s'il se voit. Ce qui est sur un onglet caché n'a pas de place à lire.
POSES = {"titre": ["", "", 20, 8, True], "commandes": ["", "", 10, 40, True], "saisie": ["commandes", "", 12, 12, True], "appui": ["commandes", "", 12, 70, True],
         "arret": ["commandes", "", 12, 130, True], "vues": ["", "", 220, 40, True], "courbe": ["vues", "courbes", 0, 0, False], "recu": ["vues", "mesures", 12, 12, True],
         "allume": ["vues", "mesures", 12, 70, True], "dedans": ["vues", "reglages", 0, 0, False], "vu": ["dedans", "", 0, 0, False]}


def onglets_lus(page, nom="vues"):
    """Les onglets d'une boîte, lus en une fois : ceux de sa barre ([titre, nom, marqué ?, éteint ?]) et le contenu montré."""
    return page.evaluate("""(nom) => { const boite = document.getElementById(nom); return {
        barre: [...boite.querySelectorAll(':scope > .fd-tabs > .fd-tabs-strip > .fd-tab')].map((b) => [b.textContent, b.dataset.onglet, b.classList.contains('on') && b.getAttribute('aria-selected') === 'true', b.disabled]),
        montre: [...boite.querySelectorAll(':scope > .fd-tabs > .fd-tabs-body > .fd-hold')].filter((n) => !n.hidden && n.getClientRects().length).map((n) => n.dataset.page) }; }""", nom)


def onglet(page, nom, de="vues"):
    """Le bouton d'un onglet, dans la barre d'une boîte d'onglets de la fenêtre."""
    return page.locator(f'#{de} > .fd-tabs > .fd-tabs-strip > .fd-tab[data-onglet="{nom}"]')


def montre(page, nom, de="vues"):
    """Attend que les onglets montrent celui-ci."""
    expect(page.locator(f'#{de} > .fd-tabs > .fd-tabs-body > .fd-hold[data-page="{nom}"]')).to_be_visible()
    expect(onglet(page, nom, de)).to_have_class(re.compile(r"\bon\b"))


def tour_suivant(page):
    """Attend que le diagramme ait lu ce qu'on vient d'écrire, et fini le tour où il ne le savait pas encore : « reçu »
    recopie « saisie » à chaque tour. La première copie peut venir de ce tour-là, qui a parfois encore à écrire ; la
    seconde vient d'un tour commencé après lui."""
    for valeur in (1.5, 2.5):
        page.evaluate("(x) => filaire.ecrire('saisie', x).then(() => essai.attendre('reçu', x))", valeur)


def au_clavier(page):
    """Ce qui a le clavier dans la fenêtre : la balise, l'élément où elle est, et son onglet si c'est un bouton de la barre."""
    return page.evaluate("(() => { const a = document.activeElement; return [a.tagName, a.closest('.vue-item')?.id ?? '', a.dataset?.onglet ?? '']; })()")


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_la_fenetre_pose_chaque_element_dans_son_conteneur(programmes, fenetre):
    """La fenêtre d'une vue à conteneurs pose sur sa feuille ce qui n'est dans rien — un titre, un panneau, des onglets —, et
    chaque autre élément dans le contenu de ce qui le tient : sa place y est celle que dit le modèle, comptée depuis le
    coin de l'intérieur. Les onglets montrent le premier au départ ; ce qui est sur les autres est dans la page, caché. Un
    élément qui ne dit pas son onglet est sur le premier. « courbe », écrit avant ses onglets dans le modèle, est dedans
    comme les autres. Un panneau peut être dans un onglet, et contenir à son tour. Rien ne défile. « Arrêter », dans le
    panneau, finit le diagramme."""
    i, page, _ = fenetre(programmes["Libre"])
    expect(page).to_have_title("Conteneurs")
    expect(page.locator(".vue-item")).to_have_count(11)
    montre(page, "mesures")
    assert places(page) == {"titre": [20, 8, 0, 0], "commandes": [10, 40, 200, 220], "vues": [220, 40, 270, 300]}
    assert dedans(page) == POSES
    assert onglets_lus(page) == {"barre": [["Mesures", "mesures", True, False], ["Courbes", "courbes", False, False], ["reglages", "reglages", False, False]], "montre": ["mesures"]}
    # Le titre du panneau, et l'intérieur de chaque conteneur dans sa boîte : sous la barre de titre, sous la barre d'onglets.
    assert page.locator("#commandes > .fd-panel > .fd-panel-title").inner_text() == "Commandes"
    coins = page.evaluate("""() => Object.fromEntries(['commandes', 'vues'].map((nom) => { const boite = document.getElementById(nom);
        const contenu = [...boite.querySelectorAll(':scope > .fd > .fd-hold, :scope > .fd > .fd-tabs-body > .fd-hold')].find((n) => !n.hidden);
        return [nom, [contenu.offsetParent === boite, contenu.offsetLeft, contenu.offsetTop, contenu.offsetWidth, contenu.offsetHeight]]; }))""")
    assert coins == {"commandes": [True, 1, 29, 198, 190], "vues": [True, 1, 31, 268, 268]}
    assert zone(page) == [0, 0, 500, 380] and sans_defilement(page)
    # Le troisième onglet : un panneau, et dedans un texte, chacun à sa place dans le sien.
    onglet(page, "reglages").click()
    montre(page, "reglages")
    vus = dedans(page)
    assert vus["dedans"] == ["vues", "reglages", 10, 10, True] and vus["vu"] == ["dedans", "", 10, 10, True] and vus["recu"] == ["vues", "mesures", 0, 0, False]
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_l_interieur_d_un_conteneur_a_les_mesures_du_format(programmes, fenetre):
    """L'intérieur d'un conteneur — le rectangle où se pose ce qu'il contient — a les mesures que dit le format, en pixels du
    modèle : c'est sur elles que s'accordent la page d'un navigateur et la fenêtre de bureau. La bordure, 1 px ou celle
    qu'on règle ; la barre de titre d'un panneau qui en a un, 28 px, ou la taille de ses lettres plus 14 ; la barre
    d'onglets, 30 px en haut ou en bas — ou la taille des lettres plus 16 —, 120 px sur un côté, rien quand elle est
    cachée. Ce qui est posé dedans s'y compte depuis ce coin, et y est coupé : un élément qui dépasse ne déborde pas."""
    elements = []
    for k, (reglages, _) in enumerate(MESURES):
        elements.append({"id": f"c{k}", "x": 10 + (k % 5) * 320, "y": 10 + (k // 5) * 220, "w": 300, "h": 200, **({"pages": ONGLETS[:2]} if reglages["kind"] == "tabs" else {}), **reglages})
        elements.append({"id": f"m{k}", "kind": "label", "in": f"c{k}", "x": 7, "y": 9, "text": "Dedans"})
    # Un bouton qui dépasse du premier panneau, à droite et en bas.
    elements.append({"id": "deborde", "kind": "button", "var": "appui", "in": "c0", "x": 250, "y": 180, "w": 120, "text": "Dépasse"})
    exe = programmes.fait("Mesures", modele(elements=elements, window={"w": 1620, "h": 680}))
    i, page, _ = fenetre(exe, largeur=1620, hauteur=680)
    expect(page.locator(".vue-item")).to_have_count(2 * len(MESURES) + 1)
    lues = page.evaluate("""(n) => Array.from({ length: n }, (_, k) => { const boite = document.getElementById('c' + k); const membre = document.getElementById('m' + k);
        const contenu = [...boite.querySelectorAll(':scope > .fd > .fd-hold, :scope > .fd > .fd-tabs-body > .fd-hold')].find((x) => !x.hidden);
        const b = boite.getBoundingClientRect(); const c = contenu.getBoundingClientRect(); const m = membre.getBoundingClientRect();
        return [[c.left - b.left, c.top - b.top, c.width, c.height], [m.left - c.left, m.top - c.top], membre.parentElement === contenu]; })""", len(MESURES))
    assert [x[0] for x in lues] == [m[1] for m in MESURES]
    assert all(x[1] == [7, 9] and x[2] for x in lues)
    # Ce qui dépasse est coupé au bord de l'intérieur : hors du panneau, c'est la fenêtre qu'on touche, pas le bouton.
    touche = page.evaluate("""() => { const c = document.querySelector('#c0 > .fd > .fd-hold').getBoundingClientRect(); const dans = (x, y) => document.elementFromPoint(x, y)?.closest('.vue-item')?.id ?? '';
        return [dans(c.right - 6, c.bottom - 6), dans(c.right + 6, c.bottom - 6), dans(c.right - 6, c.bottom + 6), getComputedStyle(document.querySelector('#c0 > .fd > .fd-hold')).overflowX]; }""")
    assert touche == ["deborde", "", "", "clip"]
    assert sans_defilement(page)


def test_des_onglets_montrent_un_contenu_a_la_fois(programmes, fenetre):
    """Un clic sur un onglet de la barre le montre : son contenu se voit, les autres sont cachés, son bouton est marqué.
    Chaque changement est dit au document (« filaire-onglet », avec le nom des onglets et celui de l'onglet montré) ; y
    être déjà n'est pas un changement. Rien n'est retiré de la page : le graphe déroulant du deuxième onglet, qu'on n'a pas
    encore vu, ne s'est pas dessiné, mais il a reçu les points que le programme traçait pendant ce temps, et les dessine
    tous quand son onglet arrive ; un indicateur caché a la valeur du moment ; une commande retrouve ce qu'on y avait
    réglé. Sans variable liée, les onglets ne disent rien au programme."""
    i, page, _ = fenetre(programmes["Libre"], script=ECOUTE)
    montre(page, "mesures")
    saisie = element(page, "saisie").locator("input.fe-box")
    saisie.fill("2.5")
    saisie.press("Enter")
    assert page.evaluate("essai.attendre('reçu', 2.5).then(() => essai.jusqua('tours', (v) => v >= 60))") >= 60
    expect(element(page, "recu").locator("output")).to_have_text("2.5")
    graphe = element(page, "courbe").locator(".fg")
    assert graphe.get_attribute("data-points") is None and element(page, "courbe").is_hidden()
    onglet(page, "courbes").click()
    montre(page, "courbes")
    assert onglets_lus(page) == {"barre": [["Mesures", "mesures", False, False], ["Courbes", "courbes", True, False], ["reglages", "reglages", False, False]], "montre": ["courbes"]}
    expect(graphe).to_have_attribute("data-points", re.compile(r"^\d+$"))
    points, largeur = graphe.evaluate("(g) => [Number(g.dataset.points), g.querySelector('canvas').getBoundingClientRect().width]")
    assert points >= 50 and largeur > 200, (points, largeur)
    assert element(page, "recu").is_hidden() and element(page, "allume").is_hidden()
    # Le même onglet, recliqué : rien ne change, rien n'est dit.
    onglet(page, "courbes").click()
    saisie.fill("7")
    saisie.press("Enter")
    assert page.evaluate("essai.attendre('reçu', 7)") == 7
    onglet(page, "mesures").click()
    montre(page, "mesures")
    expect(element(page, "recu").locator("output")).to_have_text("7")              # l'indicateur caché a suivi
    onglet(page, "reglages").click()
    montre(page, "reglages")
    assert page.evaluate("window.vus") == ["vues : courbes", "vues : mesures", "vues : reglages"]
    assert sans_defilement(page)


def test_un_onglet_qu_on_quitte(programmes, fenetre):
    """Quand des onglets changent de contenu, ce qui se passait sur celui qui part s'achève proprement, comme pour un écran.
    Une saisie en cours est validée, comme chaque fois qu'un champ perd le clavier. Le clavier, lui, n'est donné à rien :
    la touche Tab qui suit prend le premier élément de ce que la fenêtre montre. Ce qui avait le clavier hors des onglets
    le garde."""
    elements = [e for e in ELEMENTS if e["id"] != "recu"] + [
        {"id": "dans", "kind": "field", "var": "demande", "in": "vues", "page": "mesures", "x": 12, "y": 120, "w": 120},
        {"id": "tenu", "kind": "button", "var": "appui", "in": "vues", "page": "courbes", "x": 12, "y": 220, "text": "Tenir", "action": "switch-hold"},
        {"id": "recu", "kind": "field", "var": "etape", "in": "commandes", "x": 12, "y": 170, "w": 120},
    ]
    exe = programmes.fait("Quitte", modele("étage", elements=elements))
    i, page, _ = fenetre(exe)
    montre(page, "mesures")
    # Une saisie en cours dans le premier onglet : le diagramme change d'onglet, et elle est validée.
    champ = element(page, "dans").locator("input.fe-box")
    champ.click()
    page.keyboard.press("Control+a")
    page.keyboard.type("42")
    assert page.evaluate("[filaire.lire('demande'), document.activeElement.closest('.vue-item').id]") == [0, "dans"]
    page.evaluate("filaire.ecrire('étage', 1)")
    montre(page, "courbes")
    assert page.evaluate("essai.attendre('étape', 42)") == 42
    assert au_clavier(page) == ["BODY", "", ""]
    # Tab prend le premier élément de ce que la fenêtre montre, dans l'ordre du dessin : le champ du panneau.
    page.keyboard.press("Tab")
    assert au_clavier(page) == ["INPUT", "saisie", ""]
    # Un bouton tenu, « vrai tant qu'on appuie », sur le deuxième onglet : on change d'onglet sans relâcher.
    touche = box_of(element(page, "tenu").locator(".fe-key"))
    page.mouse.move(touche["x"] + touche["width"] / 2, touche["y"] + touche["height"] / 2)
    page.mouse.down()
    assert page.evaluate("essai.attendre('allumé', true)") is True
    page.evaluate("filaire.ecrire('étage', 2)")
    montre(page, "reglages")
    assert page.evaluate("essai.attendre('allumé', false).then(() => filaire.lire('appui'))") is False
    page.mouse.up()
    voit(i, lambda p: p.valeurs.get("appui") is False and p.valeurs.get("allume") is False)
    # Le clavier sur un élément hors des onglets : il y reste quand ils changent.
    element(page, "saisie").locator("input.fe-box").focus()
    page.evaluate("filaire.ecrire('étage', 0)")
    montre(page, "mesures")
    assert au_clavier(page) == ["INPUT", "saisie", ""]


def test_une_commande_de_texte_dit_l_onglet(programmes, fenetre):
    """« écran », une entrée de texte, dit l'onglet montré : c'est une commande. Au départ, elle est vide et ne désigne aucun
    onglet : la fenêtre montre le premier, et le lui dit. Chaque changement d'onglet règle la commande, que le diagramme
    lit (« vu » la recopie). Et ce que la page y écrit change l'onglet ; un nom que les onglets n'ont pas les laisse où
    ils sont, et la console le dit."""
    i, page, problemes = fenetre(programmes["Texte"], script=ECOUTE)
    montre(page, "mesures")
    assert page.evaluate("essai.attendre('vu', 'mesures')") == "mesures"
    onglet(page, "courbes").click()
    montre(page, "courbes")
    assert page.evaluate("essai.attendre('vu', 'courbes').then(() => filaire.lire('écran'))") == "courbes"
    page.evaluate("filaire.ecrire('écran', 'reglages')")
    montre(page, "reglages")
    assert page.evaluate("essai.attendre('vu', 'reglages')") == "reglages"
    with page.expect_console_message(lambda m: m.type == "warning") as avis:
        page.evaluate("filaire.ecrire('écran', 'nulle')")
    assert avis.value.text == 'filaire : « écran » vaut "nulle", qui ne désigne aucun onglet de « vues » (mesures, courbes, reglages) : ils restent sur « reglages »'
    assert page.evaluate("essai.attendre('vu', 'nulle')") == "nulle"
    assert onglets_lus(page)["montre"] == ["reglages"]
    assert page.evaluate("window.vus") == ["vues : courbes", "vues : reglages"] and problemes == []


def test_une_commande_numerique_dit_l_onglet(programmes, fenetre):
    """« étage », une entrée et sortie entière, dit l'onglet montré par son rang, à partir de 0. La fenêtre la règle à chaque
    changement ; le diagramme peut l'écrire aussi (il y met « demande » tant que « forcer » est vrai), et la fenêtre le
    suit. Un rang hors de la liste laisse les onglets où ils sont."""
    i, page, _ = fenetre(programmes["Nombre"])
    montre(page, "mesures")
    onglet(page, "reglages").click()
    montre(page, "reglages")
    assert page.evaluate("essai.attendre('étage', 2)") == 2
    # Le diagramme choisit : il écrit « demande » dans « étage ».
    page.evaluate("filaire.ecrire('demande', 1).then(() => filaire.ecrire('forcer', true))")
    montre(page, "courbes")
    page.evaluate("filaire.ecrire('forcer', false)")
    tour_suivant(page)                # sans quoi un tour qui a lu « forcer » vrai écrirait encore 1, par-dessus le 7
    assert page.evaluate("essai.attendre('étage', 1)") == 1
    page.evaluate("filaire.ecrire('étage', 7)")
    assert page.evaluate("essai.attendre('étage', 7)") == 7 and onglets_lus(page)["montre"] == ["courbes"]


def test_un_indicateur_dit_l_onglet(programmes, fenetre):
    """« étape », une sortie, dit l'onglet montré : c'est un indicateur, et seul le diagramme change d'onglet (il y recopie
    « demande »). Tant qu'il tourne, les boutons des autres onglets sont éteints, et un clic n'y fait rien ; celui de
    l'onglet montré reste allumé. Le diagramme fini, la fenêtre change d'onglet librement."""
    i, page, _ = fenetre(programmes["Indic"])
    montre(page, "mesures")
    assert onglets_lus(page)["barre"] == [["Mesures", "mesures", True, False], ["Courbes", "courbes", False, True], ["reglages", "reglages", False, True]]
    onglet(page, "courbes").click(force=True)
    assert onglets_lus(page)["montre"] == ["mesures"]
    page.evaluate("filaire.ecrire('demande', 2)")
    montre(page, "reglages")
    assert onglets_lus(page)["barre"] == [["Mesures", "mesures", False, True], ["Courbes", "courbes", False, True], ["reglages", "reglages", True, False]]
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    assert [b[3] for b in onglets_lus(page)["barre"]] == [False, False, False]
    onglet(page, "courbes").click()
    montre(page, "courbes")


def test_grise_ou_invisible_avec_son_conteneur(programmes, fenetre):
    """Un panneau grisé l'est avec ce qu'il contient : tout y est pâli, rien ne s'y règle — ni la souris ni le clavier
    n'atteignent ses éléments —, et leurs valeurs restent tenues à jour. Des onglets invisibles ne se voient pas, ni ce
    qu'ils contiennent ; leur place reste vide. Un élément grisé dans un panneau grisé ne pâlit pas deux fois."""
    elements = [
        {"id": "p", "kind": "panel", "x": 10, "y": 10, "w": 230, "h": 200, "text": "Grisé", "dimmed": True},
        {"id": "champ", "kind": "field", "var": "saisie", "in": "p", "x": 10, "y": 10, "w": 120},
        {"id": "lu", "kind": "field", "var": "recu", "in": "p", "x": 10, "y": 70, "w": 120, "dimmed": True},
        {"id": "t", "kind": "tabs", "x": 250, "y": 10, "w": 240, "h": 200, "pages": ONGLETS[:2], "invisible": True},
        {"id": "cache", "kind": "field", "var": "demande", "in": "t", "x": 10, "y": 10, "w": 120},
        {"id": "libre", "kind": "field", "var": "saisie", "x": 10, "y": 230, "w": 120},
        {"id": "arret", "kind": "button", "var": "arreter", "x": 250, "y": 230, "text": "Arrêter"},
    ]
    exe = programmes.fait("Grise", modele(elements=elements))
    i, page, _ = fenetre(exe)
    expect(page.locator(".vue-item")).to_have_count(7)
    etat = page.evaluate("""() => { const s = (sel) => getComputedStyle(document.querySelector(sel)); return {
        panneau: [s('#p > .fd').opacity, document.querySelector('#p > .fd').inert], champ: s('#champ > .fe').opacity, lu: s('#lu > .fe').opacity,
        onglets: [s('#t').visibility, s('#cache').visibility, document.querySelector('#t > .fd').inert], libre: s('#libre > .fe').opacity }; }""")
    assert etat == {"panneau": ["0.45", True], "champ": "1", "lu": "1", "onglets": ["hidden", "hidden", True], "libre": "1"}
    # Le clavier : Tab ne va que là où l'on règle — le champ libre, le bouton d'arrêt.
    parcours = []
    for _ in range(3):
        page.keyboard.press("Tab")
        parcours.append(page.evaluate("document.activeElement.closest('.vue-item')?.id ?? ''"))
    assert parcours[:2] == ["libre", "arret"] and "champ" not in parcours and "cache" not in parcours
    # La souris : un clic sur le champ grisé ne lui donne pas le clavier.
    page.locator("#champ").click(force=True, position={"x": 40, "y": 30})
    assert page.evaluate("document.activeElement.closest('.vue-item')?.id ?? ''") != "champ"
    # Les valeurs suivent : ce qu'on règle hors du panneau se lit dedans.
    libre = element(page, "libre").locator("input.fe-box")
    libre.fill("3.5")
    libre.press("Enter")
    assert page.evaluate("essai.attendre('reçu', 3.5)") == 3.5
    expect(page.locator("#lu output")).to_have_text("3.5")
    expect(page.locator("#champ input.fe-box")).to_have_value("3.5")


def test_la_touche_tab_suit_le_dessin(programmes, fenetre):
    """Sans rang de tabulation, la touche Tab suit le dessin : ce qui est dans un conteneur est parcouru avec lui, à sa
    place dans la fenêtre, dans l'ordre du modèle entre voisins — et les boutons d'une barre d'onglets avant le contenu
    montré. Ce qui est sur un onglet caché n'est pas parcouru. Un rang (« tab ») vaut pour toute la fenêtre, où que soit
    l'élément : il passe avant ce qui n'en a pas ; celui d'onglets ne vaut que pour les boutons de leur barre."""
    elements = [
        {"id": "premier", "kind": "field", "var": "saisie", "x": 10, "y": 300, "w": 100},
        {"id": "p", "kind": "panel", "x": 10, "y": 10, "w": 200, "h": 130},
        {"id": "dernier", "kind": "field", "var": "saisie", "x": 300, "y": 300, "w": 100},
        {"id": "t", "kind": "tabs", "x": 220, "y": 10, "w": 270, "h": 200, "pages": ONGLETS[:2]},
        {"id": "dans-t", "kind": "field", "var": "demande", "in": "t", "x": 10, "y": 10, "w": 100},
        {"id": "ailleurs", "kind": "field", "var": "demande", "in": "t", "page": "courbes", "x": 10, "y": 10, "w": 100},
        {"id": "b", "kind": "field", "var": "saisie", "in": "p", "x": 10, "y": 60, "w": 100},
        {"id": "a", "kind": "field", "var": "saisie", "in": "p", "x": 10, "y": 10, "w": 100},
    ]
    exe = programmes.fait("Tab", modele(elements=elements))
    i, page, _ = fenetre(exe)
    expect(page.locator(".vue-item")).to_have_count(8)

    def parcours(n):
        vus = []
        for _ in range(n):
            page.keyboard.press("Tab")
            vus.append(page.evaluate("(() => { const a = document.activeElement; return (a.closest('.vue-item')?.id ?? '') + (a.dataset?.onglet ? ' : ' + a.dataset.onglet : ''); })()"))
        return vus
    # Un champ numérique a sa case, puis ses deux flèches hors du parcours : un arrêt par élément.
    assert parcours(8) == ["premier", "b", "a", "dernier", "t : mesures", "t : courbes", "dans-t", ""]
    page.close()
    # Avec des rangs : d'abord ce qui en a, du plus petit au plus grand, où qu'il soit ; puis le reste, dans l'ordre du dessin.
    ranges = [{**e, **({"tab": {"a": 2, "dans-t": 1, "t": 3}[e["id"]]} if e["id"] in ("a", "dans-t", "t") else {})} for e in elements]
    exe = programmes.fait("TabRangs", modele(elements=ranges))
    i, page, _ = fenetre(exe)
    expect(page.locator(".vue-item")).to_have_count(8)
    assert parcours(7) == ["dans-t", "a", "t : mesures", "t : courbes", "premier", "b", "dernier"]


def test_hors_de_la_fenetre_avec_son_conteneur(programmes, fenetre):
    """Ce qui est posé tout entier hors de la fenêtre n'est pas dans la page ; un conteneur qui y est emmène ce qu'il
    contient, des onglets comme un panneau, et à toute profondeur. À l'inverse, ce qui est dans un conteneur de la fenêtre
    y est toujours, même posé hors de son intérieur : c'est la place du conteneur qui compte, et l'élément est seulement
    coupé à son bord — ici tout entier : il est dans la page, et rien ne s'en voit. Une place ne descend pas sous zéro, dans
    un conteneur comme sur la feuille : le cœur l'y ramène."""
    elements = [
        {"id": "ici", "kind": "panel", "x": 10, "y": 10, "w": 200, "h": 150, "text": "Ici"},
        {"id": "coupe", "kind": "field", "var": "saisie", "in": "ici", "x": 900, "y": 900, "w": 100},
        {"id": "avant", "kind": "field", "var": "saisie", "in": "ici", "x": -400, "y": 10, "w": 100},
        {"id": "loin", "kind": "panel", "x": 700, "y": 10, "w": 200, "h": 150, "text": "Loin"},
        {"id": "perdu", "kind": "field", "var": "saisie", "in": "loin", "x": 10, "y": 10, "w": 100},
        {"id": "bas", "kind": "tabs", "x": 10, "y": 500, "w": 300, "h": 200, "pages": ONGLETS, "var": "ecran"},
        {"id": "niche", "kind": "panel", "in": "bas", "page": "courbes", "x": 10, "y": 10, "w": 150, "h": 100},
        {"id": "fond", "kind": "field", "var": "demande", "in": "niche", "x": 5, "y": 5, "w": 100},
        {"id": "arret", "kind": "button", "var": "arreter", "x": 250, "y": 230, "text": "Arrêter"},
    ]
    exe = programmes.fait("Hors", modele(elements=elements))
    i, page, problemes = fenetre(exe)
    expect(page.locator(".vue-item")).to_have_count(4)
    assert dedans(page) == {"ici": ["", "", 10, 10, True], "coupe": ["ici", "", 900, 900, True], "avant": ["ici", "", 0, 10, True], "arret": ["", "", 250, 230, True]}
    assert zone(page) == [0, 0, 500, 380] and sans_defilement(page)
    # Coupé tout entier : à la place où il serait, c'est la fenêtre qu'on touche — ou rien, hors d'elle.
    vu = page.evaluate("""() => { const c = document.querySelector('#ici > .fd > .fd-hold').getBoundingClientRect(); const r = document.getElementById('coupe').getBoundingClientRect();
        return [r.left >= c.right && r.top >= c.bottom, document.elementFromPoint(c.right + 20, c.bottom + 20)?.closest('.vue-item')?.id ?? '']; }""")
    assert vu == [True, ""]
    # Les onglets hors de la fenêtre ne règlent pas leur variable : « écran » reste vide.
    assert page.evaluate("filaire.lire('écran')") == "" and problemes == []
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")


# --- dans l'éditeur ------------------------------------------------------------------------------------------------------------

def ouvre(srv, page, modele_=None, **autre):
    """Ouvre dans l'éditeur la vue d'un projet dont le VI principal est « navigue » : rend son dossier."""
    return dessine_dans(srv, page, modele("écran") if modele_ is None else modele_, nom="Conteneurs", vis={"Main": navigue()}, **autre)


def ou(page):
    """Où chaque élément du canevas est posé, lu en une fois, dans l'ordre du dessin : {nom: [son conteneur ('' : la
    fenêtre), l'onglet de ce contenu, gauche, haut]} — sa place, comptée du coin de ce qui le contient."""
    return page.evaluate("""() => Object.fromEntries([...%s.querySelectorAll('.vd-sheet .vue-item')].map((b) => { const contenu = b.parentElement.closest('.fd-hold');
        return [b.dataset.key, [contenu ? contenu.closest('.vue-item').dataset.key : '', contenu?.dataset.page ?? '', b.offsetLeft, b.offsetTop]]; }))""" % ARBRE)


def du_modele(page, d):
    """Enregistre la vue, et rend ce que son modèle dit de chaque élément, dans l'ordre : {nom: [conteneur, onglet, gauche,
    haut]}."""
    enregistre(page)
    return {e["id"]: [e.get("in", ""), e.get("page", ""), e["x"], e["y"]] for e in sur_le_disque(d)["items"]}


def point(page, x, y):
    """Un point de la fenêtre dessinée, dans la page de l'éditeur."""
    f = page.locator(".vd-sheet").bounding_box()
    return f["x"] + x, f["y"] + y


def tire(page, nom, vers, prise=(4, 4), garde=False):
    """Tire un élément du canevas, pris à cet endroit de sa boîte, jusqu'à un point de la fenêtre dessinée ; garde : sans
    le lâcher."""
    b = pose(page, nom).bounding_box()
    page.mouse.move(b["x"] + prise[0], b["y"] + prise[1])
    page.mouse.down()
    page.mouse.move(b["x"] + prise[0] + 12, b["y"] + prise[1] + 12, steps=2)
    page.mouse.move(*point(page, *vers), steps=6)
    if not garde:
        page.mouse.up()


def onglet_du_canevas(page, de, nom):
    return pose(page, de).locator(f':scope > .fd-tabs > .fd-tabs-strip > .fd-tab[data-onglet="{nom}"]')


def test_le_canevas_montre_les_conteneurs(atelier):
    """La palette a ses conteneurs, entre le décor et les écrans : un panneau, des onglets. Le canevas pose chaque élément
    dans ce qui le contient, à sa place comptée du coin de l'intérieur, et ne montre d'onglets que le contenu d'un seul : le
    premier, puis celui qu'on clique — sans que le modèle change. La fiche d'un panneau dit ce qu'il contient ; celle
    d'onglets, leur liste, l'onglet dessiné, leur barre et leur variable ; celle d'un élément, ce qui le contient (« Dans »)
    et, dans des onglets, son onglet. Un élément qu'une erreur nomme est amené sur le canevas, où qu'il soit."""
    srv, page, _ = atelier
    d = ouvre(srv, page, modele("écran", elements=ELEMENTS + [{"id": "perdu", "kind": "field", "var": "nulle", "in": "dedans", "x": 10, "y": 60}]))
    assert page.locator(".vd-side .pal-sub").all_inner_texts() == ["Variables du VI principal", "Variables globales", "Commandes", "Indicateurs", "Décor", "Conteneurs", "Écrans"]
    lignes = page.locator('.vd-pal[data-kind="panel"], .vd-pal[data-kind="tabs"]')
    assert lignes.evaluate_all("(l) => l.map((e) => [e.dataset.kind, e.querySelector('.pal-name').textContent, e.title.split(' : ')[0]])") == [
        ["panel", "Panneau", "Un panneau"], ["tabs", "Onglets", "Des onglets"]]
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    depart = {"titre": ["", "", 20, 8], "commandes": ["", "", 10, 40], "saisie": ["commandes", "", 12, 12], "appui": ["commandes", "", 12, 70], "arret": ["commandes", "", 12, 130],
              "vues": ["", "", 220, 40], "recu": ["vues", "mesures", 12, 12], "allume": ["vues", "mesures", 12, 70]}
    assert ou(page) == depart and canevas(page)["places"]["commandes"][2:] == [200, 220] and canevas(page)["places"]["vues"][2:] == [270, 300]
    assert fiche_lue(page, "vw-count") == ["12 éléments, dont 7 liés à une variable et 1 à lier."]
    # Un clic sur un onglet : son contenu, et les onglets sont choisis. Rien n'est modifié.
    onglet_du_canevas(page, "vues", "courbes").click()
    expect(pose(page, "courbe")).to_be_visible()
    expect(fiche(page, "vi-pages")).to_have_value("courbes")
    vu = canevas(page)
    assert ou(page) == {**{nom: p for nom, p in depart.items() if p[0] != "vues"}, "courbe": ["vues", "courbes", 8, 8]} and (vu["choisis"], vu["titre"], vu["sorte"], vu["modifie"]) == (
        ["vues"], "Onglets", "Contient des éléments", False)
    assert fiche_lue(page, "vi-id", "vi-pages-title", "vi-pages-id", "vi-side", "vi-pages-var", "vi-w", "vi-h") == ["vues", "Courbes", "courbes", "top", "ecran", "270", "300"]
    expect(fiche(page, "vi-pages-count")).to_have_text(re.compile("^3 onglets. Celui-ci a 1 élément : "))
    assert choix_de(page, "vi-pages") == ["1. Mesures", "2. Courbes", "3. reglages"] and choix_de(page, "vi-side") == ["En haut", "En bas", "À gauche", "À droite", "Cachée"]
    assert fiche(page, "vi-pages-role").count() == 0 and fiche(page, "vi-screen").count() == 0          # « écran » est une entrée : son rôle n'est pas à choisir
    # Par la fiche, de même : le troisième onglet, où un panneau en contient d'autres.
    regle(page, "vi-pages", "reglages")
    expect(pose(page, "vu")).to_be_visible()
    assert {nom: p for nom, p in ou(page).items() if p[0] in ("vues", "dedans")} == {"dedans": ["vues", "reglages", 10, 10], "vu": ["dedans", "", 10, 10], "perdu": ["dedans", "", 10, 60]}
    expect(fiche(page, "vi-pages-count")).to_have_text(re.compile("^3 onglets. Celui-ci a 3 éléments : "))
    assert not canevas(page)["modifie"]
    # Un panneau : ce qu'il contient ; un élément : ce qui le contient.
    choisit(page, "dedans")
    assert fiche_lue(page, "vi-held", "vi-text", "vi-in", "vi-page") == [
        "Il contient 2 éléments : un élément y entre quand on le lâche dedans, et en sort quand on le lâche dehors. Il se déplace par son bord ou sa barre de titre ; dans son intérieur, "
        "on trace un cadre de sélection.", "Un panneau dans un onglet", "vues", "reglages"]
    assert choix_de(page, "vi-in") == ["La fenêtre", "Panneau « commandes »", "Onglets « vues »"] and choix_de(page, "vi-page") == ["Mesures", "Courbes", "reglages"]
    assert canevas(page)["sorte"] == "Contient des éléments"
    choisit(page, "vu")
    assert fiche_lue(page, "vi-in", "vi-x", "vi-y") == ["dedans", "10", "10"] and fiche(page, "vi-page").count() == 0
    assert choix_de(page, "vi-in") == ["La fenêtre", "Panneau « commandes »", "Onglets « vues »", "Panneau « dedans »"]
    # Ce qu'une erreur nomme : sur un onglet qu'on ne voit pas, dans un panneau — le canevas y passe.
    onglet_du_canevas(page, "vues", "mesures").click()
    expect(pose(page, "recu")).to_be_visible()
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    page.locator(".diag", has_text="perdu").click()
    expect(fiche(page, "vi-id")).to_have_value("perdu")
    assert choisis(page) == ["perdu"] and ou(page)["perdu"] == ["dedans", "", 10, 60] and pose(page, "perdu").is_visible()
    assert not canevas(page)["modifie"] and sur_le_disque(d)["items"][-1]["id"] == "perdu"


def test_poser_dans_un_conteneur(atelier):
    """Un panneau, des onglets se posent comme tout élément : d'un clic sur leur ligne de la palette, à une place libre, ou
    glissés sur la fenêtre. Un panneau naît avec un titre ; des onglets, avec deux onglets. Ce qu'on lâche ensuite sur un
    conteneur y entre — une variable, une forme, un autre conteneur — : sa place se compte du coin de l'intérieur, sur la
    grille, et dans des onglets il est sur celui qu'on voit. Un conteneur arrive derrière ce qui est déjà là : il ne cache
    rien. Le modèle enregistré le dit, au format 5, et l'outil n'y trouve rien à redire."""
    srv, page, _ = atelier
    d = ouvre(srv, page, {"format": 2, "window": {"w": 640, "h": 480}, "items": [{"id": "titre", "kind": "label", "x": 400, "y": 400, "text": "Titre"}]})
    feuille = page.locator(".vd-sheet")
    # Un panneau, d'un clic : à une place libre, avec son titre.
    page.locator('.vd-pal[data-kind="panel"]').click()
    expect(fiche(page, "vi-id")).to_have_value("panneau1")
    assert canevas(page)["places"]["panneau1"] == [20, 20, 240, 160] and fiche_lue(page, "vi-text", "vi-held")[0] == "Panneau"
    assert fiche_lue(page, "vi-held")[0].startswith("Il ne contient rien : ")
    # Des onglets, glissés sur la fenêtre : deux onglets, le premier montré.
    page.locator('.vd-pal[data-kind="tabs"]').drag_to(feuille, target_position={"x": 460, "y": 60})
    expect(fiche(page, "vi-id")).to_have_value("classeur1")
    assert canevas(page)["places"]["classeur1"] == [300, 40, 320, 200]
    assert fiche_lue(page, "vi-pages", "vi-pages-title", "vi-pages-id") == ["onglet1", "Onglet 1", "onglet1"] and choix_de(page, "vi-pages") == ["1. Onglet 1", "2. Onglet 2"]
    assert pose(page, "classeur1").locator(".fd-tab").evaluate_all("(l) => l.map((b) => [b.textContent, b.classList.contains('on')])") == [["Onglet 1", True], ["Onglet 2", False]]
    # Une variable lâchée sur le panneau : elle y entre. Sa place se compte du coin de l'intérieur du panneau, qui est en
    # (21, 49) sur la fenêtre : l'élément est centré en largeur sur la souris, 20 px au-dessus d'elle, au pas de la grille.
    page.locator('.vd-pal[data-var="saisie"]').drag_to(feuille, target_position={"x": 126, "y": 99})
    expect(fiche(page, "vi-id")).to_have_value("champ1")
    assert ou(page)["champ1"] == ["panneau1", "", 30, 30] and fiche_lue(page, "vi-in") == ["panneau1"]
    # Une forme lâchée sur les onglets : sur celui qu'on voit. Le coin de son contenu est en (301, 71).
    page.locator('.vd-pal[data-kind="led"]').drag_to(feuille, target_position={"x": 396, "y": 131})
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    assert ou(page)["voyant1"] == ["classeur1", "onglet1", 20, 40] and fiche_lue(page, "vi-in", "vi-page") == ["classeur1", "onglet1"]
    # Sur le second onglet : un panneau, puis un bouton dans ce panneau, dont l'intérieur commence en (342, 140).
    onglet_du_canevas(page, "classeur1", "onglet2").click()
    expect(pose(page, "voyant1")).to_have_count(0)
    page.locator('.vd-pal[data-kind="panel"]').drag_to(feuille, target_position={"x": 461, "y": 131})
    expect(fiche(page, "vi-id")).to_have_value("panneau2")
    assert ou(page)["panneau2"] == ["classeur1", "onglet2", 40, 40]
    page.locator('.vd-pal[data-kind="button"]').drag_to(feuille, target_position={"x": 422, "y": 200})
    expect(fiche(page, "vi-id")).to_have_value("bouton1")
    assert ou(page)["bouton1"] == ["panneau2", "", 20, 40] and choix_de(page, "vi-in") == ["La fenêtre", "Panneau « panneau2 »", "Onglets « classeur1 »", "Panneau « panneau1 »"]
    # Lâché hors de tout conteneur : sur la fenêtre.
    page.locator('.vd-pal[data-kind="check"]').drag_to(feuille, target_position={"x": 95, "y": 300})
    expect(fiche(page, "vi-id")).to_have_value("case1")
    assert ou(page)["case1"] == ["", "", 20, 280] and fiche_lue(page, "vi-in") == [""]
    # Le modèle : les conteneurs d'abord — le dernier posé derrière tout —, chacun disant ce qui le contient.
    assert du_modele(page, d) == {
        "panneau2": ["classeur1", "onglet2", 40, 40], "classeur1": ["", "", 300, 40], "panneau1": ["", "", 20, 20], "titre": ["", "", 400, 400], "champ1": ["panneau1", "", 30, 30],
        "voyant1": ["classeur1", "onglet1", 20, 40], "bouton1": ["panneau2", "", 20, 40], "case1": ["", "", 20, 280]}
    modele_ = sur_le_disque(d)
    assert modele_["format"] == 5 and modele_["items"][1] == {"id": "classeur1", "kind": "tabs", "x": 300, "y": 40, "pages": [{"id": "onglet1", "title": "Onglet 1"}, {"id": "onglet2", "title": "Onglet 2"}]}
    assert modele_["items"][2] == {"id": "panneau1", "kind": "panel", "x": 20, "y": 20, "text": "Panneau"}
    assert [gravite for gravite, _ in verifie_le_projet(srv, "Conteneurs")] == ["warning", "warning", "warning"]          # trois éléments encore sans variable


def test_deplacer_dans_un_conteneur_et_dehors(atelier):
    """Un élément qu'on tire quitte son conteneur le temps du geste, et le conteneur qu'il survole se montre. Lâché sur un
    panneau, il y entre ; sur des onglets, il arrive sur celui qu'on voit ; sur le fond de la fenêtre, il sort — et vient
    chaque fois sur la grille de ce qui le reçoit. Tiré sans quitter son conteneur, il s'y déplace, au pas de la grille. Un
    conteneur qu'on déplace emmène ce qu'il contient, dont la place — comptée de son coin — ne change pas ; choisi avec un
    de ses éléments, il n'avance pas deux fois. Plusieurs éléments tirés ensemble suivent celui qu'on tient : s'il reste
    dans son conteneur, chacun reste dans le sien ; s'il en change, tous y vont, à leur place l'un par rapport à l'autre."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    # « reçu », du premier onglet vers le panneau : en vol, il est sur la fenêtre, et le panneau se montre. L'intérieur du
    # panneau commence en (11, 69) sur la fenêtre ; celui des onglets, en (221, 71).
    tire(page, "recu", (110, 230), garde=True)
    en_vol = page.evaluate("""() => { const a = %s; const b = a.querySelector('.vue-item[data-key="recu"]');
        return [b.parentElement.classList.contains('vd-sheet'), [...a.querySelectorAll('.vue-item.vd-into')].map((x) => x.dataset.key)]; }""" % ARBRE)
    assert en_vol == [True, ["commandes"]]
    page.mouse.up()
    assert ou(page)["recu"] == ["commandes", "", 90, 150] and choisis(page) == ["recu"] and page.locator(".vd-sheet .vd-into").count() == 0
    expect(fiche(page, "vi-in")).to_have_value("commandes")
    assert fiche_lue(page, "vi-x", "vi-y") == ["90", "150"] and fiche(page, "vi-page").count() == 0
    # Dans le panneau : deux pas de côté.
    tire(page, "recu", (125, 223))
    assert ou(page)["recu"] == ["commandes", "", 110, 150]
    # Sur le fond de la fenêtre : il sort.
    tire(page, "recu", (65, 333))
    assert ou(page)["recu"] == ["", "", 60, 330]
    expect(fiche(page, "vi-in")).to_have_value("")
    # Sur les onglets, qui montrent « Courbes » : il y arrive.
    onglet_du_canevas(page, "vues", "courbes").click()
    expect(pose(page, "courbe")).to_be_visible()
    tire(page, "recu", (300, 300))
    assert ou(page)["recu"] == ["vues", "courbes", 80, 230]
    expect(fiche(page, "vi-in")).to_have_value("vues")
    assert fiche_lue(page, "vi-page", "vi-x", "vi-y") == ["courbes", "80", "230"]
    # Le panneau, par sa barre de titre : ce qu'il contient le suit, sans changer de place dans lui.
    tire(page, "commandes", (120, 62), prise=(100, 10))
    lu = ou(page)
    assert lu["commandes"] == ["", "", 20, 50] and [lu[nom] for nom in ("saisie", "appui", "arret")] == [["commandes", "", 12, 12], ["commandes", "", 12, 70], ["commandes", "", 12, 130]]
    assert choisis(page) == ["commandes"]
    # Choisi avec un de ses éléments, puis une flèche : le panneau avance d'un pas, l'élément reste où il est dans lui.
    choisit_aussi(page, "appui")
    assert choisis(page) == ["commandes", "appui"]
    page.keyboard.press("ArrowRight")
    lu = ou(page)
    assert lu["commandes"] == ["", "", 30, 50] and lu["appui"] == ["commandes", "", 12, 70]
    # Tirés de même, par l'élément : c'est le panneau qui bouge, sur sa grille, et l'élément reste où il est dans lui.
    tire(page, "appui", (57, 173))
    lu = ou(page)
    assert lu["commandes"] == ["", "", 40, 70] and lu["appui"] == ["commandes", "", 12, 70]
    par_le_menu(page, "m-undo")
    assert ou(page)["commandes"] == ["", "", 30, 50]
    # Un élément du panneau et le titre de la fenêtre, tirés par l'élément sans qu'il sorte du panneau : chacun reste où
    # il est posé, et fait le même pas — celui qui amène sur la grille l'élément qu'on tient.
    choisit(page, "saisie")
    choisit_aussi(page, "titre")
    tire(page, "saisie", (57, 105))
    lu = ou(page)
    assert lu["saisie"] == ["commandes", "", 20, 20] and lu["titre"] == ["", "", 28, 16]
    # Tirés par le même jusque sur les onglets : tous deux y entrent, à leur place l'un par rapport à l'autre.
    tire(page, "saisie", (301, 201))
    lu = ou(page)
    assert lu["saisie"] == ["vues", "courbes", 80, 130] and lu["titre"] == ["vues", "courbes", 57, 47] and choisis(page) == ["titre", "saisie"]
    # Annuler rend le geste d'un coup.
    par_le_menu(page, "m-undo")
    lu = ou(page)
    assert lu["saisie"] == ["commandes", "", 20, 20] and lu["titre"] == ["", "", 28, 16]
    par_le_menu(page, "m-redo")
    assert du_modele(page, d) == {
        "titre": ["vues", "courbes", 57, 47], "courbe": ["vues", "courbes", 8, 8], "commandes": ["", "", 30, 50], "saisie": ["vues", "courbes", 80, 130], "appui": ["commandes", "", 12, 70],
        "arret": ["commandes", "", 12, 130], "vues": ["", "", 220, 40], "recu": ["vues", "courbes", 80, 230], "allume": ["vues", "", 12, 70], "dedans": ["vues", "reglages", 10, 10],
        "vu": ["dedans", "", 10, 10]}
    assert verifie_le_projet(srv, "Conteneurs") == []


def cadre(page, de, a, touche=None):
    """Trace un cadre de sélection sur le canevas, d'un point de la fenêtre dessinée à un autre."""
    if touche:
        page.keyboard.down(touche)
    page.mouse.move(*point(page, *de))
    page.mouse.down()
    page.mouse.move(*point(page, *a), steps=5)
    page.mouse.up()
    if touche:
        page.keyboard.up(touche)


def poignees(page):
    """Les éléments dont le canevas montre les poignées."""
    return page.evaluate("""() => [...new Set([...%s.querySelectorAll('.vd-sheet .face-grip')].filter((g) => getComputedStyle(g).display !== 'none')
        .map((g) => g.parentElement.dataset.key))]""" % ARBRE)


def test_choisir_dans_un_conteneur(atelier):
    """Dans l'intérieur d'un conteneur, loin de son bord, un clic le choisit et un geste trace un cadre de sélection : le
    cadre prend ce qu'il touche parmi ce que le conteneur contient, et rien d'autre. Tracé sur le fond de la fenêtre, il
    prend ce qui y est posé — un conteneur d'un bloc, sans ce qu'il contient. « Tout choisir » prend les voisins de ce qui
    est choisi. Un conteneur choisi montre ses poignées, pas celles de ce qu'il contient."""
    srv, page, _ = atelier
    ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    # Un clic dans le panneau, là où rien n'est posé : le panneau.
    page.mouse.click(*point(page, 170, 240))
    expect(fiche(page, "vi-id")).to_have_value("commandes")
    assert choisis(page) == ["commandes"] and poignees(page) == ["commandes"]
    # Un cadre tracé dans le panneau : ceux de ses éléments qu'il touche ; avec Maj, ils s'ajoutent.
    cadre(page, (170, 85), (40, 180))
    expect(fiche(page, "vw-count")).to_have_text(re.compile("^2 éléments choisis"))
    assert choisis(page) == ["saisie", "appui"] and poignees(page) == ["saisie", "appui"]
    cadre(page, (170, 205), (40, 230), touche="Shift")
    expect(fiche(page, "vw-count")).to_have_text(re.compile("^3 éléments choisis"))
    assert choisis(page) == ["saisie", "appui", "arret"]
    # Il déborde sur les onglets : il ne prend rien de ce qu'ils contiennent, ni eux.
    cadre(page, (170, 85), (400, 200))
    expect(fiche(page, "vw-title")).to_be_visible()
    assert choisis(page) == []
    # Sur le fond de la fenêtre : ce qui y est posé, chaque conteneur d'un bloc.
    cadre(page, (5, 300), (400, 5))
    expect(fiche(page, "vw-count")).to_have_text(re.compile("^3 éléments choisis"))
    assert choisis(page) == ["titre", "commandes", "vues"] and poignees(page) == ["titre", "commandes", "vues"]
    # Maj et un clic dans un conteneur : il quitte ce qui est choisi, puis y revient.
    page.keyboard.down("Shift")
    page.mouse.click(*point(page, 170, 240))
    expect(fiche(page, "vw-count")).to_have_text(re.compile("^2 éléments choisis"))
    assert choisis(page) == ["titre", "vues"]
    page.mouse.click(*point(page, 170, 240))
    page.keyboard.up("Shift")
    expect(fiche(page, "vw-count")).to_have_text(re.compile("^3 éléments choisis"))
    assert choisis(page) == ["titre", "commandes", "vues"]
    # « Tout choisir » : les voisins de ce qui est choisi ; sans rien de choisi, ce qui est posé sur la fenêtre.
    choisit(page, "saisie")
    page.keyboard.press("Control+a")
    assert choisis(page) == ["saisie", "appui", "arret"]
    choisit(page, "allume")
    page.keyboard.press("Control+a")
    assert choisis(page) == ["recu", "allume"]
    page.keyboard.press("Escape")
    assert choisis(page) == []
    page.keyboard.press("Control+a")
    assert choisis(page) == ["titre", "commandes", "vues"] and not canevas(page)["modifie"]


def test_copier_et_supprimer_avec_le_contenu(atelier):
    """Dupliquer, copier ou couper un conteneur prend ce qu'il contient : la copie a ses propres éléments, posés dedans aux
    mêmes places, sous des noms neufs. La copie d'un élément reste dans le conteneur de son modèle — dans des onglets, sur
    celui qu'on voit — ; si le canevas ne le montre pas, elle vient sur la fenêtre. Supprimer un conteneur supprime ce
    qu'il contient, le dit, et s'annule d'un coup."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    # Dupliquer un panneau : sa copie, décalée, et celle de ce qu'il contient.
    choisit(page, "commandes")
    page.keyboard.press("Control+d")
    expect(fiche(page, "vi-id")).to_have_value("panneau1")
    lu = ou(page)
    assert choisis(page) == ["panneau1"] and {nom: lu[nom] for nom in list(lu)[8:]} == {
        "panneau1": ["", "", 30, 60], "champ1": ["panneau1", "", 12, 12], "bouton1": ["panneau1", "", 12, 70], "bouton2": ["panneau1", "", 12, 130]}
    # Choisi avec un de ses éléments : la copie n'a cet élément qu'une fois.
    choisit(page, "commandes")
    choisit_aussi(page, "arret")
    page.keyboard.press("Control+d")
    expect(fiche(page, "vi-id")).to_have_value("panneau2")
    lu = ou(page)
    assert list(lu)[12:] == ["panneau2", "champ2", "bouton3", "bouton4"] and [lu[nom][0] for nom in list(lu)[12:]] == ["", "panneau2", "panneau2", "panneau2"]
    par_le_menu(page, "m-undo")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(12)
    # Copier et coller un élément : la copie reste dans son panneau.
    choisit(page, "saisie")
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("champ2")
    assert ou(page)["champ2"] == ["commandes", "", 32, 32] and choisis(page) == ["champ2"]
    # Dans des onglets : sur l'onglet qu'on voit au moment de coller.
    choisit(page, "recu")
    page.keyboard.press("Control+c")
    onglet_du_canevas(page, "vues", "courbes").click()
    expect(pose(page, "courbe")).to_be_visible()
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("afficheur1")
    assert ou(page)["afficheur1"] == ["vues", "courbes", 32, 32]
    # Le conteneur du modèle n'est pas sur le canevas : la copie vient sur la fenêtre.
    onglet_du_canevas(page, "vues", "reglages").click()
    choisit(page, "vu")
    page.keyboard.press("Control+c")
    onglet_du_canevas(page, "vues", "mesures").click()
    expect(pose(page, "recu")).to_be_visible()
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("texte1")
    assert ou(page)["texte1"] == ["", "", 30, 30]
    # Supprimer un élément seul : sans un mot.
    page.keyboard.press("Delete")
    expect(pose(page, "texte1")).to_have_count(0)
    assert page.locator(".toast").count() == 0
    # Supprimer un panneau qui contient un élément.
    onglet_du_canevas(page, "vues", "reglages").click()
    choisit(page, "dedans")
    page.keyboard.press("Delete")
    expect(page.locator(".toast").last).to_have_text("L'élément posé dedans est retiré aussi. Ctrl+Z rend le tout.")
    assert "dedans" not in ou(page) and "vu" not in ou(page)
    par_le_menu(page, "m-undo")
    assert ou(page)["vu"] == ["dedans", "", 10, 10] and ou(page)["dedans"] == ["vues", "reglages", 10, 10]
    # Un panneau et ses trois éléments.
    choisit(page, "panneau1")
    page.keyboard.press("Delete")
    expect(page.locator(".toast").last).to_have_text("Les 3 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    # Des onglets : ce que contient chacun, et ce que contient le panneau posé sur l'un d'eux.
    choisit(page, "vues")
    page.keyboard.press("Delete")
    expect(page.locator(".toast").last).to_have_text("Les 6 éléments posés dedans sont retirés aussi. Ctrl+Z rend le tout.")
    assert list(ou(page)) == ["titre", "commandes", "saisie", "appui", "arret", "champ2"]
    # Couper, coller : le panneau revient avec ce qu'il contenait, sous d'autres noms.
    choisit(page, "commandes")
    page.keyboard.press("Control+x")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(1)
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("panneau1")
    lu = ou(page)
    assert {nom: lu[nom] for nom in list(lu)[1:]} == {"panneau1": ["", "", 30, 60], "champ1": ["panneau1", "", 12, 12], "bouton1": ["panneau1", "", 12, 70], "bouton2": ["panneau1", "", 12, 130],
                                                    "champ2": ["panneau1", "", 32, 32]}
    assert du_modele(page, d) == {"titre": ["", "", 20, 8], **{nom: lu[nom] for nom in list(lu)[1:]}}
    assert verifie_le_projet(srv, "Conteneurs") == []


def barre_d_onglets(page, nom):
    """Les onglets que montre un élément « onglets » du canevas : [nom, titre, montré ?] de chacun."""
    return pose(page, nom).locator(":scope > .fd-tabs > .fd-tabs-strip > .fd-tab").evaluate_all("(l) => l.map((b) => [b.dataset.onglet, b.textContent, b.classList.contains('on')])")


NOM_REFUSE = "Un nom d'onglet : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »."
SANS_VARIABLE = ("Une variable du VI principal ou une variable globale : un nombre — le rang de l'onglet, à partir de 0 — ou un texte — son nom. Une commande : la fenêtre la règle à chaque "
                 "changement d'onglet, et le diagramme change d'onglet en l'écrivant. Un indicateur : seul le diagramme choisit l'onglet.")
EN_COMMANDE = "Une commande : la fenêtre la règle à chaque changement d'onglet, et le diagramme change d'onglet en l'écrivant. Une valeur qui ne désigne aucun onglet les laisse où ils sont."
EN_INDICATEUR = "Un indicateur : seul le diagramme choisit l'onglet. Tant qu'il tourne, la barre d'onglets ne se clique pas. Une valeur qui ne désigne aucun onglet les laisse où ils sont."


def test_regler_des_onglets(atelier):
    """La fiche d'onglets règle leur liste — en ajouter un, changer son titre et son nom, le déplacer, le supprimer avec ce
    qui est posé sur lui —, la place de leur barre, et la variable qui dit l'onglet montré. Ce qui est posé sur un onglet le
    suit quand il change de nom ; ce qui ne disait pas le sien reste où il était quand le premier change. Un nom qui ne
    convient pas est refusé, et dit pourquoi. Le dernier onglet ne se supprime pas."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    choisit(page, "vues")
    assert fiche(page, "vi-pages-first").is_disabled() and fiche(page, "vi-pages-last").is_enabled() and fiche(page, "vi-pages-del").is_enabled()
    # Ajouter : le quatrième, que le canevas montre ; il est le dernier.
    fiche(page, "vi-pages-add").click()
    expect(fiche(page, "vi-pages")).to_have_value("onglet4")
    assert choix_de(page, "vi-pages") == ["1. Mesures", "2. Courbes", "3. reglages", "4. Onglet 4"] and fiche_lue(page, "vi-pages-title", "vi-pages-id") == ["Onglet 4", "onglet4"]
    assert barre_d_onglets(page, "vues") == [["mesures", "Mesures", False], ["courbes", "Courbes", False], ["reglages", "reglages", False], ["onglet4", "Onglet 4", True]]
    assert fiche(page, "vi-pages-last").is_disabled() and fiche(page, "vi-pages-first").is_enabled() and len(ou(page)) == 6
    # Un élément posé dessus ; puis le titre et le nom de l'onglet : l'élément le suit.
    page.locator('.vd-pal[data-kind="led"]').drag_to(page.locator(".vd-sheet"), target_position={"x": 316, "y": 131})
    expect(fiche(page, "vi-id")).to_have_value("voyant1")
    assert ou(page)["voyant1"] == ["vues", "onglet4", 20, 40]
    onglet_du_canevas(page, "vues", "onglet4").click()
    expect(fiche(page, "vi-id")).to_have_value("vues")
    fiche_refaite(page, lambda: regle(page, "vi-pages-title", "Journal"))
    fiche_refaite(page, lambda: regle(page, "vi-pages-id", "journal"))
    assert fiche_lue(page, "vi-pages", "vi-pages-title", "vi-pages-id") == ["journal", "Journal", "journal"] and barre_d_onglets(page, "vues")[3] == ["journal", "Journal", True]
    assert ou(page)["voyant1"] == ["vues", "journal", 20, 40]
    # Un nom qui ne convient pas, un nom déjà pris : refusés, et le champ reprend le nom.
    regle(page, "vi-pages-id", "2x")
    expect(page.locator(".toast").last).to_have_text(NOM_REFUSE)
    expect(fiche(page, "vi-pages-id")).to_have_value("journal")
    regle(page, "vi-pages-id", "courbes")
    expect(page.locator(".toast").last).to_have_text("Un autre onglet porte déjà le nom « courbes ».")
    expect(fiche(page, "vi-pages-id")).to_have_value("journal")
    # Sans titre, l'onglet porte son nom.
    fiche_refaite(page, lambda: regle(page, "vi-pages-title", ""))
    assert barre_d_onglets(page, "vues")[3] == ["journal", "journal", True] and choix_de(page, "vi-pages")[3] == "4. journal"
    # Vers le début, trois fois : le premier, celui que la fenêtre montrera au départ.
    for _ in range(3):
        fiche_refaite(page, lambda: fiche(page, "vi-pages-first").click())
    assert [o[0] for o in barre_d_onglets(page, "vues")] == ["journal", "mesures", "courbes", "reglages"] and fiche(page, "vi-pages-first").is_disabled()
    fiche_refaite(page, lambda: fiche(page, "vi-pages-last").click())
    assert [o[0] for o in barre_d_onglets(page, "vues")] == ["mesures", "journal", "courbes", "reglages"]
    fiche_refaite(page, lambda: fiche(page, "vi-pages-first").click())
    # « allumé » ne disait pas son onglet : il était sur le premier, « mesures », et y reste.
    lu = du_modele(page, d)
    assert lu["allume"] == ["vues", "mesures", 12, 70] and lu["voyant1"] == ["vues", "journal", 20, 40] and [o["id"] for o in sur_le_disque(d)["items"][6]["pages"]] == [
        "journal", "mesures", "courbes", "reglages"]
    assert sur_le_disque(d)["items"][6]["pages"][0] == {"id": "journal"}
    # Supprimer un onglet : ce qui est posé sur lui part avec lui — le panneau, et ce qu'il contient.
    regle(page, "vi-pages", "reglages")
    expect(pose(page, "vu")).to_be_visible()
    expect(fiche(page, "vi-pages-count")).to_have_text(re.compile("^4 onglets. Celui-ci a 2 éléments : "))
    fiche(page, "vi-pages-del").click()
    expect(page.locator(".toast").last).to_have_text("L'onglet est retiré, avec ses 2 éléments. Ctrl+Z le rend.")
    expect(fiche(page, "vi-pages")).to_have_value("courbes")
    assert [o[0] for o in barre_d_onglets(page, "vues")] == ["journal", "mesures", "courbes"] and "dedans" not in du_modele(page, d)
    par_le_menu(page, "m-undo")
    assert [o[0] for o in barre_d_onglets(page, "vues")] == ["journal", "mesures", "courbes", "reglages"] and du_modele(page, d)["vu"] == ["dedans", "", 10, 10]
    # Jusqu'au dernier, qui ne se supprime pas.
    choisit(page, "vues")
    for nom, dit in (("journal", "L'onglet est retiré, avec son élément. Ctrl+Z le rend."), ("reglages", "L'onglet est retiré, avec ses 2 éléments. Ctrl+Z le rend."),
                     ("courbes", "L'onglet est retiré, avec son élément. Ctrl+Z le rend.")):
        regle(page, "vi-pages", nom)
        expect(fiche(page, "vi-pages-id")).to_have_value(nom)
        fiche(page, "vi-pages-del").click()
        expect(page.locator(".toast").last).to_have_text(dit)
    expect(fiche(page, "vi-pages")).to_have_value("mesures")
    assert [o[0] for o in barre_d_onglets(page, "vues")] == ["mesures"] and fiche(page, "vi-pages-del").is_disabled() and fiche(page, "vi-pages-del").get_attribute("title") == (
        "Des onglets en ont au moins un")
    assert fiche(page, "vi-pages-first").is_disabled() and fiche(page, "vi-pages-last").is_disabled()
    assert list(du_modele(page, d)) == ["titre", "commandes", "saisie", "appui", "arret", "vues", "recu", "allume"]
    # La barre d'onglets : sur un côté, ou cachée.
    corps = pose(page, "vues").locator(":scope > .fd-tabs")
    fiche_refaite(page, lambda: regle(page, "vi-side", "left"))
    expect(corps).to_have_class(re.compile(r"\bat-left\b"))
    enregistre(page)
    assert sur_le_disque(d)["items"][5]["side"] == "left"
    fiche_refaite(page, lambda: regle(page, "vi-side", "none"))
    expect(corps.locator(":scope > .fd-tabs-strip")).to_be_hidden()
    fiche_refaite(page, lambda: regle(page, "vi-side", "top"))
    expect(corps).to_have_class(re.compile(r"\bat-top\b"))
    enregistre(page)
    assert "side" not in sur_le_disque(d)["items"][5]
    # La variable qui dit l'onglet montré : un nombre ou un texte, comme celle des écrans.
    assert fiche_lue(page, "vi-pages-var") == ["ecran"] and choix_de(page, "vi-pages-var") == QUI_DIT_L_ECRAN and fiche(page, "vi-pages-role").count() == 0
    assert aide_de(page, "vi-pages-var") == "Elle vaut le nom de l'onglet montré : « mesures » pour celui-ci. " + EN_COMMANDE
    fiche_refaite(page, lambda: regle(page, "vi-pages-var", "etape"))
    assert aide_de(page, "vi-pages-var") == "Elle vaut le rang de l'onglet montré, à partir de 0 : 0 pour celui-ci. " + EN_INDICATEUR
    # Une variable locale : la vue choisit son rôle.
    regle(page, "vi-pages-var", "rang")
    expect(fiche(page, "vi-pages-role")).to_have_value("indicator")
    assert choix_de(page, "vi-pages-role") == ["Indicateur : le diagramme choisit l'onglet", "Commande : la fenêtre la règle"]
    regle(page, "vi-pages-role", "control")
    expect(fiche(page, "vi-pages-role")).to_have_value("control")
    assert aide_de(page, "vi-pages-var") == "Elle vaut le rang de l'onglet montré, à partir de 0 : 0 pour celui-ci. " + EN_COMMANDE
    enregistre(page)
    assert sur_le_disque(d)["items"][5]["var"] == "rang" and sur_le_disque(d)["vars"] == [{"var": "rang", "role": "control"}]
    assert verifie_le_projet(srv, "Conteneurs") == []
    # Sans variable : seuls les clics changent d'onglet.
    fiche_refaite(page, lambda: regle(page, "vi-pages-var", ""))
    assert aide_de(page, "vi-pages-var") == SANS_VARIABLE and fiche(page, "vi-pages-role").count() == 0
    enregistre(page)
    assert "var" not in sur_le_disque(d)["items"][5]


ETAGE = {"id": "etage", "kind": "field", "var": "etage", "in": "vues", "page": "mesures", "x": 12, "y": 130, "w": 120}


def test_changer_l_id_d_un_conteneur(atelier):
    """Un panneau, des onglets qui changent d'ID gardent ce qu'ils contiennent : chaque élément posé dedans dit le nouveau,
    dans le modèle comme sur le canevas, qui montre toujours l'onglet qu'on y regardait. Annuler rend l'ID d'avant à l'un
    comme aux autres."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    avant = du_modele(page, d)
    onglet_du_canevas(page, "vues", "courbes").click()
    expect(fiche(page, "vi-pages")).to_have_value("courbes")
    fiche_refaite(page, lambda: regle(page, "vi-id", "classeur"))
    assert fiche_lue(page, "vi-id", "vi-pages") == ["classeur", "courbes"]
    assert barre_d_onglets(page, "classeur") == [["mesures", "Mesures", False], ["courbes", "Courbes", True], ["reglages", "reglages", False]] and ou(page)["courbe"] == ["classeur", "courbes", 8, 8]
    choisit(page, "commandes")
    fiche_refaite(page, lambda: regle(page, "vi-id", "pupitre"))
    neufs = {"commandes": "pupitre", "vues": "classeur"}
    assert du_modele(page, d) == {neufs.get(nom, nom): [neufs.get(dans, dans), *reste] for nom, (dans, *reste) in avant.items()}
    choisit(page, "saisie")
    assert fiche_lue(page, "vi-in") == ["pupitre"] and choix_de(page, "vi-in") == ["La fenêtre", "Panneau « pupitre »", "Onglets « classeur »", "Panneau « dedans »"]
    for _ in range(2):
        page.locator("#btn-undo").click()
    expect(pose(page, "vues")).to_have_count(1)
    assert du_modele(page, d) == avant


def test_ranger_et_numeroter_avec_des_conteneurs(atelier):
    """Ranger compare les places sur la fenêtre, où que chacun soit posé : on aligne un élément d'un panneau sur un élément
    d'un onglet, et chacun reste dans ce qui le contient. Un élément seul se centre dans l'intérieur de son conteneur. Un
    conteneur choisi avec un de ses éléments se range d'un bloc. L'ordre de tabulation d'après la position prend un
    conteneur après l'autre ; des onglets y ont leur rang — celui de leur barre —, avant ce que montre leur contenu. Au
    clic, un onglet cliqué reçoit ce rang, et le canevas ne change pas d'onglet."""
    srv, page, _ = atelier
    d = ouvre(srv, page, modele("écran", elements=ELEMENTS + [ETAGE]))
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(9)
    # « saisie », dans le panneau, est à 81 px du haut de la fenêtre ; « reçu », dans les onglets, à 83. Alignés en haut.
    choisit(page, "saisie")
    choisit_aussi(page, "recu")
    par_le_menu_de(page, "m-view-align", "m-view-align-top")
    lu = ou(page)
    assert lu["saisie"] == ["commandes", "", 12, 12] and lu["recu"] == ["vues", "mesures", 12, 10]
    # Un seul élément : au centre de l'intérieur de ses onglets, large de 268 et haut de 268.
    choisit(page, "allume")
    largeur, hauteur = canevas(page)["places"]["allume"][2:]
    # Au clic droit, la ligne dit où il se centre.
    assert [ligne_ for ligne_, _ in sous_menu(page, "allume", "Aligner") if ligne_.startswith("Centrer")] == ["Centrer en X dans son conteneur", "Centrer en Y dans son conteneur"]
    page.locator('.menu.sub [data-key="vc-align-center"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    assert ou(page)["allume"] == ["vues", "mesures", (268 - largeur + 1) // 2, 70]
    par_le_menu_de(page, "m-view-align", "m-view-align-middle")
    assert ou(page)["allume"] == ["vues", "mesures", (268 - largeur + 1) // 2, (268 - hauteur + 1) // 2]
    # Le panneau, un de ses éléments et les onglets, alignés en bas : le panneau descend d'un bloc, son élément n'y bouge pas.
    choisit(page, "commandes")
    choisit_aussi(page, "saisie", "vues")
    par_le_menu_de(page, "m-view-align", "m-view-align-bottom")
    lu = ou(page)
    assert lu["commandes"] == ["", "", 10, 120] and lu["saisie"] == ["commandes", "", 12, 12] and lu["vues"] == ["", "", 220, 40]
    par_le_menu(page, "m-undo")
    assert ou(page)["commandes"] == ["", "", 10, 40]
    # Sans rang, la touche Tab suit le dessin : le panneau, puis les onglets — leur barre, puis ce que montre leur contenu.
    assert ordre_de_tab(srv, page) == ["saisie", "appui", "arret", "vues", "etage"]
    # L'ordre de tabulation, d'après la position : le même, écrit dans le modèle.
    par_le_menu_de(page, "m-view-tab", "m-view-tab-place")
    enregistre(page)
    assert rangs_du_modele(d) == {"saisie": 1, "appui": 2, "arret": 3, "vues": 4, "etage": 5}
    # Au clic : la pastille de chacun est sur lui ; un clic sur un onglet donne leur rang aux onglets.
    page.locator('.vd-bar [data-key="vd-tab-order"]').click()
    expect(page.locator(".vd-sheet .vd-rank")).to_have_count(5)
    assert rangs(page) == {"saisie": "1", "appui": "2", "arret": "3", "vues": "4", "etage": "5"}
    pose(page, "etage").click(position={"x": 4, "y": 4})
    onglet_du_canevas(page, "vues", "courbes").click()
    pose(page, "saisie").click(position={"x": 4, "y": 4})
    assert rangs(page) == {"saisie": "3", "appui": "·", "arret": "·", "vues": "2", "etage": "1"} and pose(page, "recu").is_visible() and choisis(page) == []
    page.keyboard.press("Escape")
    expect(page.locator(".vd-sheet .vd-rank")).to_have_count(0)
    enregistre(page)
    assert rangs_du_modele(d) == {"saisie": 3, "vues": 2, "etage": 1} and verifie_le_projet(srv, "Conteneurs") == []
    # La fenêtre suit ces rangs : le champ de l'onglet, la barre d'onglets, le champ du panneau ; puis le reste, dans l'ordre du dessin.
    assert ordre_de_tab(srv, page) == ["etage", "vues", "saisie", "appui", "arret"]


def test_des_conteneurs_et_des_ecrans(atelier):
    """Ce qui est posé dans un conteneur est sur l'écran de son conteneur, et ne dit pas le sien : il le suit quand on le
    met sur un autre écran, quand on recopie son écran et quand on le supprime. La fiche d'un tel élément n'a pas de champ
    « Écran », son menu pas de « Mettre sur l'écran »."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    # Un deuxième écran : ce qui était dessiné devient le premier — les conteneurs le disent, pas ce qu'ils contiennent.
    fiche(page, "vw-screen-add").click()
    expect(page.locator('.vd-screen[data-screen="ecran2"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(0)
    enregistre(page)
    assert {e["id"]: e.get("screen") for e in sur_le_disque(d)["items"]} == {
        "titre": "ecran1", "courbe": None, "commandes": "ecran1", "saisie": None, "appui": None, "arret": None, "vues": "ecran1", "recu": None, "allume": None, "dedans": None, "vu": None}
    assert verifie_le_projet(srv, "Conteneurs") == []
    dessine_l_ecran(page, "ecran1")
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    expect(fiche(page, "vw-screen-count")).to_have_text(re.compile("^2 écrans. Celui-ci a 11 éléments à lui"))
    # L'écran d'un panneau ; ce qu'il contient n'a pas le sien.
    choisit(page, "saisie")
    assert fiche(page, "vi-screen").count() == 0 and fiche_lue(page, "vi-in") == ["commandes"]
    pose(page, "saisie").click(button="right", position={"x": 4, "y": 4})
    au_menu = [t.split("\\n")[0] for t in page.locator(".menu > .menu-item").all_inner_texts()]
    assert "Sortir de « commandes »" in au_menu and "Mettre sur l'écran" not in au_menu and "Mettre sur l'onglet" not in au_menu
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    choisit(page, "commandes")
    assert fiche_lue(page, "vi-screen") == ["ecran1"]
    regle(page, "vi-screen", "ecran2")
    expect(pose(page, "commandes")).to_have_count(0)
    assert list(ou(page)) == ["titre", "vues", "recu", "allume"]
    dessine_l_ecran(page, "ecran2")
    assert list(ou(page)) == ["commandes", "saisie", "appui", "arret"]
    expect(fiche(page, "vw-screen-count")).to_have_text(re.compile("^2 écrans. Celui-ci a 4 éléments à lui"))
    # Au menu du panneau : « Mettre sur l'écran » ; sur tous, il se voit partout, avec ce qu'il contient.
    assert menu_d_ecran_de(page, "commandes") == [["Tous les écrans", False], ["Écran 1", False], ["Écran 2", True]]
    page.locator(".menu.sub .menu-item", has_text="Tous les écrans").click()
    expect(page.locator(".menu")).to_have_count(0)
    dessine_l_ecran(page, "ecran1")
    assert list(ou(page)) == ["titre", "commandes", "saisie", "appui", "arret", "vues", "recu", "allume"] and choisis(page) == ["commandes"]
    page.keyboard.press("Escape")
    expect(fiche(page, "vw-screen-count")).to_have_text(re.compile("^2 écrans. Celui-ci a 7 éléments à lui, et les 4 éléments de tous les écrans"))
    # Recopier l'écran : ses conteneurs, et ce qu'ils contiennent, sous d'autres noms — chaque copie dans la copie de son conteneur.
    menu_de_l_onglet(page, "ecran1")
    page.locator('.menu [data-key="m-view-screen-dup"]').click()
    expect(page.locator('.vd-screen[data-screen="ecran3"]')).to_have_attribute("aria-selected", "true")
    enregistre(page)
    elements = sur_le_disque(d)["items"]
    copies = elements[11:]
    hauts = [e for e in copies if e.get("screen") == "ecran3"]
    assert len(elements) == 18 and [e["kind"] for e in hauts] == ["label", "tabs"] and all("screen" not in e for e in copies if e not in hauts)
    onglets = hauts[1]["id"]
    dans = {e["kind"]: e["id"] for e in copies if e.get("in") == onglets}
    assert sorted(dans) == ["chart", "field", "led", "panel"] and [e["kind"] for e in copies if e.get("in") == dans["panel"]] == ["text"]
    assert {e["id"] for e in copies}.isdisjoint({e["id"] for e in elements[:11]}) and all(e.get("in") in (None, onglets, dans["panel"]) for e in copies)
    assert verifie_le_projet(srv, "Conteneurs") == []
    # Supprimer cet écran : ses sept éléments partent ensemble.
    menu_de_l_onglet(page, "ecran3")
    page.locator('.menu [data-key="m-view-screen-del"]').click()
    expect(page.locator(".toast").last).to_have_text("L'écran est retiré, avec ses 7 éléments. Ctrl+Z le rend.")
    enregistre(page)
    assert [e["id"] for e in sur_le_disque(d)["items"]] == [e["id"] for e in elements[:11]]


def emboites(n):
    """n panneaux sans titre, l'un dans l'autre : « p1 » sur la fenêtre, « p2 » dedans, et ainsi de suite ; l'intérieur de
    chacun commence 7 px plus loin que celui du précédent. Avec eux, un texte posé sur la fenêtre."""
    return [{"id": "libre", "kind": "label", "x": 10, "y": 10, "text": "Libre"}, {"id": "p1", "kind": "panel", "x": 10, "y": 60, "w": 480, "h": 310}] + [
        {"id": f"p{k}", "kind": "panel", "in": f"p{k - 1}", "x": 6, "y": 6, "w": 480 - 14 * (k - 1), "h": 310 - 14 * (k - 1)} for k in range(2, n + 1)]


TROP_PROFOND = "Un élément a 8 conteneurs au plus autour de lui, l'un dans l'autre : rien n'a changé."


def test_huit_conteneurs_au_plus_l_un_dans_l_autre(atelier):
    """Un élément a huit conteneurs au plus autour de lui. Dans le huitième panneau, un élément se pose encore, un panneau
    aussi ; dans ce neuvième, plus rien n'entre : ni ce qu'on y lâche depuis la palette, ni ce qu'on y tire, ni ce qu'on y
    met par la fiche. Le geste est refusé, le dit, et ne change rien."""
    srv, page, _ = atelier
    d = ouvre(srv, page, {"format": 5, "window": {"w": 500, "h": 380}, "items": emboites(8)})
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(9)
    assert ou(page)["p8"] == ["p7", "", 6, 6]
    feuille = page.locator(".vd-sheet")
    # L'intérieur du huitième commence en (60, 110). Un panneau s'y pose : il a huit conteneurs autour de lui.
    page.locator('.vd-pal[data-kind="panel"]').drag_to(feuille, target_position={"x": 250, "y": 200})
    expect(fiche(page, "vi-id")).to_have_value("panneau1")
    assert ou(page)["panneau1"] == ["p8", "", 70, 70]
    # Dans ce panneau, rien n'entre : depuis la palette…
    page.locator('.vd-pal[data-kind="led"]').drag_to(feuille, target_position={"x": 250, "y": 260})
    expect(page.locator(".toast").last).to_have_text(TROP_PROFOND)
    assert len(ou(page)) == 10 and choisis(page) == ["panneau1"]
    expect(page.locator(".toast")).to_have_count(0, timeout=10000)
    # … ni tiré de la fenêtre : le texte revient où il était.
    tire(page, "libre", (250, 260))
    expect(page.locator(".toast").last).to_have_text(TROP_PROFOND)
    assert ou(page)["libre"] == ["", "", 10, 10] and not page.locator(".vd-sheet .vd-into").count()
    expect(page.locator(".toast")).to_have_count(0, timeout=10000)
    # Dans le huitième panneau, à côté, il entre.
    tire(page, "libre", (90, 140))
    assert ou(page)["libre"] == ["p8", "", 30, 30]
    # Par la fiche : refusé de même, et la liste redit où il est.
    expect(fiche(page, "vi-in")).to_have_value("p8")
    assert choix_de(page, "vi-in") == ["La fenêtre", "Panneau « panneau1 »"] + [f"Panneau « p{k} »" for k in range(1, 9)]
    regle(page, "vi-in", "panneau1")
    expect(page.locator(".toast").last).to_have_text(TROP_PROFOND)
    expect(fiche(page, "vi-in")).to_have_value("p8")
    assert du_modele(page, d)["libre"] == ["p8", "", 30, 30] and verifie_le_projet(srv, "Conteneurs") == []


def sous_menu(page, nom, ligne):
    """Ouvre, d'un clic droit sur un élément, son menu, puis un de ses sous-menus : rend ses lignes, [libellé, cochée ?]."""
    pose(page, nom).click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item.has-sub", has_text=ligne).click()
    expect(page.locator(".menu.sub")).to_be_visible()
    return page.locator(".menu.sub .menu-item").evaluate_all("(l) => l.map((e) => [e.textContent.trim(), e.getAttribute('aria-checked') === 'true'])")


def test_dans_et_sortir_de(atelier):
    """« Dans », sur la fiche d'un élément, dit ce qui le contient et le change : la fenêtre, un panneau, des onglets — avec
    alors « Onglet », que le canevas suit. Un élément qui était déjà sur le conteneur où il entre ne bouge pas à l'écran ;
    sinon il arrive dans son coin. Au clic droit : « Sortir de », qui le remonte d'un conteneur, « Mettre sur l'onglet »,
    et, sur des onglets, « Ajouter un onglet »."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    expect(page.locator(".vd-sheet .vue-item")).to_have_count(8)
    choisit(page, "titre")
    assert fiche_lue(page, "vi-in") == [""] and choix_de(page, "vi-in") == ["La fenêtre", "Panneau « commandes »", "Onglets « vues »", "Panneau « dedans »"]
    # Dans le panneau : le titre n'était pas sur lui, il arrive dans son coin. De retour sur la fenêtre : au même endroit de l'écran.
    fiche_refaite(page, lambda: regle(page, "vi-in", "commandes"))
    assert ou(page)["titre"] == ["commandes", "", 20, 20] and choisis(page) == ["titre"] and fiche_lue(page, "vi-in", "vi-x", "vi-y") == ["commandes", "20", "20"]
    fiche_refaite(page, lambda: regle(page, "vi-in", ""))
    assert ou(page)["titre"] == ["", "", 31, 89]
    # Posé sur le panneau, puis mis dedans : il ne bouge pas à l'écran.
    fiche_refaite(page, lambda: regle(page, "vi-x", "40"))
    fiche_refaite(page, lambda: regle(page, "vi-y", "100"))
    fiche_refaite(page, lambda: regle(page, "vi-in", "commandes"))
    assert ou(page)["titre"] == ["commandes", "", 29, 31]
    # Dans les onglets : sur celui qu'on voit ; « Onglet » le met sur un autre, et le canevas le suit.
    fiche_refaite(page, lambda: regle(page, "vi-in", "vues"))
    assert ou(page)["titre"] == ["vues", "mesures", 20, 20] and fiche_lue(page, "vi-page") == ["mesures"] and choix_de(page, "vi-page") == ["Mesures", "Courbes", "reglages"]
    fiche_refaite(page, lambda: regle(page, "vi-page", "reglages"))
    expect(pose(page, "dedans")).to_be_visible()
    assert ou(page)["titre"] == ["vues", "reglages", 20, 20] and choisis(page) == ["titre"]
    # Dans le panneau posé sur cet onglet.
    fiche_refaite(page, lambda: regle(page, "vi-in", "dedans"))
    assert ou(page)["titre"] == ["dedans", "", 20, 20] and fiche(page, "vi-page").count() == 0
    # « Sortir de » : d'un conteneur à la fois, sans bouger à l'écran.
    pose(page, "vu").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item", has_text="Sortir de « dedans »").click()
    expect(fiche(page, "vi-in")).to_have_value("vues")
    assert ou(page)["vu"] == ["vues", "reglages", 21, 49]
    pose(page, "vu").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item", has_text="Sortir de « vues »").click()
    expect(fiche(page, "vi-in")).to_have_value("")
    assert ou(page)["vu"] == ["", "", 242, 120]
    # Deux éléments de deux conteneurs : « Sortir de leur conteneur ».
    onglet_du_canevas(page, "vues", "mesures").click()
    expect(pose(page, "recu")).to_be_visible()
    choisit(page, "saisie")
    choisit_aussi(page, "recu")
    pose(page, "recu").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item", has_text="Sortir de leur conteneur").click()
    expect(page.locator(".menu")).to_have_count(0)
    lu = ou(page)
    assert lu["saisie"] == ["", "", 23, 81] and lu["recu"] == ["", "", 233, 83] and choisis(page) == ["saisie", "recu"]
    # « Mettre sur l'onglet » : le canevas suit l'élément.
    assert sous_menu(page, "allume", "Mettre sur l'onglet") == [["Mesures", True], ["Courbes", False], ["reglages", False]]
    page.locator(".menu.sub .menu-item", has_text="Courbes").click()
    expect(pose(page, "courbe")).to_be_visible()
    assert ou(page)["allume"] == ["vues", "courbes", 12, 70] and choisis(page) == ["allume"]
    # « Ajouter un onglet », au menu des onglets.
    onglet_du_canevas(page, "vues", "courbes").click(button="right")
    page.locator('.menu [data-key="vc-tab-add"]').click()
    expect(fiche(page, "vi-pages")).to_have_value("onglet4")
    assert [o[0] for o in barre_d_onglets(page, "vues")] == ["mesures", "courbes", "reglages", "onglet4"]
    assert du_modele(page, d) == {
        "titre": ["dedans", "", 20, 20], "courbe": ["vues", "courbes", 8, 8], "commandes": ["", "", 10, 40], "saisie": ["", "", 23, 81], "appui": ["commandes", "", 12, 70],
        "arret": ["commandes", "", 12, 130], "vues": ["", "", 220, 40], "recu": ["", "", 233, 83], "allume": ["vues", "courbes", 12, 70], "dedans": ["vues", "reglages", 10, 10],
        "vu": ["", "", 242, 120]}
    assert verifie_le_projet(srv, "Conteneurs") == []


class Boites(HTMLParser):
    """Lit les boîtes d'une page reprise : pour chacune, la boîte où elle est écrite, l'onglet qu'elle dit, sa place, et ce
    qu'elle dit d'elle-même (rien pour un décor écrit tel quel)."""

    def __init__(self):
        super().__init__()
        self.pile, self.lues = [], {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        boite = tag == "div" and "vue-item" in (a.get("class") or "").split()
        if boite:
            place = [int(v) for v in re.findall(r"(?:left|top): (-?\d+)px", a.get("style") or "")]
            autour = [nom for nom in self.pile if nom]
            self.lues[a["id"]] = [autour[-1] if autour else "", a.get("data-onglet"), *place, json.loads(a["data-filaire"]) if "data-filaire" in a else None]
        if tag == "div":
            self.pile.append(a.get("id") if boite else None)

    def handle_endtag(self, tag):
        if tag == "div" and self.pile:
            self.pile.pop()


def boites_de(texte):
    lecteur = Boites()
    lecteur.feed(texte)
    return lecteur.lues


# Ce que la page reprise dit de la vue d'essai : chaque boîte, celle où elle est écrite, son onglet, sa place, ce qu'elle dit.
REPRISE = {
    "titre": ["", None, 20, 8, None],
    "commandes": ["", None, 10, 40, {"kind": "panel", "text": "Commandes"}],
    "saisie": ["commandes", None, 12, 12, {"kind": "field", "var": "saisie"}],
    "appui": ["commandes", None, 12, 70, {"kind": "button", "var": "appui", "text": "Tenir", "action": "switch-hold"}],
    "arret": ["commandes", None, 12, 130, {"kind": "button", "var": "arrêter", "text": "Arrêter"}],
    "vues": ["", None, 220, 40, {"kind": "tabs", "var": "écran", "pages": ONGLETS}],
    "courbe": ["vues", "courbes", 8, 8, {"kind": "chart", "var": "tours"}],
    "recu": ["vues", "mesures", 12, 12, {"kind": "field", "var": "reçu"}],
    "allume": ["vues", "mesures", 12, 70, {"kind": "led", "var": "allumé"}],
    "dedans": ["vues", "reglages", 10, 10, {"kind": "panel", "text": "Un panneau dans un onglet"}],
    "vu": ["dedans", None, 10, 10, {"kind": "text", "var": "vu"}],
}


def test_reprendre_a_la_main_une_vue_a_conteneurs(atelier, fenetre):
    """« Reprendre la page à la main », pour une vue qui a un panneau et des onglets : dans la page écrite, chacun est une
    boîte qui dit ce qu'elle est (data-filaire), et les boîtes de ce qu'il contient sont écrites dans la sienne, à leur
    place comptée de son intérieur ; dans des onglets, chacune dit le sien (data-onglet). L'en-tête l'explique, et la
    variable qui dit l'onglet montré y est nommée par son nom. L'aperçu joue la page reprise : chaque élément est où le
    dessin le posait, et les onglets changent au clic. Le programme compilé l'ouvre de même, et sa variable suit."""
    srv, page, _ = atelier
    dessin = modele("écran")
    d = ouvre(srv, page, dessin)
    fiche(page, "vw-take").click()
    titre, annonce, _boutons = dialogue(page)
    assert titre == "Reprendre la page à la main ?" and annonce[0].startswith("Filaire écrit ihm/principale/index.html d'après ce dessin : 11 éléments, chacun à sa place.")
    assert annonce[1:] == ["Le dessin est gardé : « Dessinée ici », dans la fiche de la vue, y revient."]
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".toast")).to_have_text(ECRITE)
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    # La page : qui est écrit dans quoi, sur quel onglet, à quelle place, et ce que dit chaque boîte.
    ecrite = fichier(d, "index.html")
    lues = boites_de(ecrite)
    assert lues == REPRISE and list(lues) == ["titre", "commandes", "saisie", "appui", "arret", "vues", "courbe", "recu", "allume", "dedans", "vu"]
    for attendu in ("Un panneau, des onglets sont une boîte qui dit ce qu'elle est", "Dans des onglets, une boîte dit le sien (data-onglet", "l'événement « filaire-onglet »"):
        assert ecrite.count(attendu) == 1, attendu
    assert '\n    <div id="saisie" class="face-item vue-item" style="left: 12px; top: 12px; width: 120px" data-filaire=' in ecrite          # en retrait, dans son panneau
    assert '\n      <div id="vu" class="face-item vue-item" style="left: 10px; top: 10px; width: 200px" data-filaire=' in ecrite
    # L'aperçu joue la page reprise : chaque élément où le dessin le posait, le premier onglet montré.
    vue = apercu(page)
    expect(vue.locator("#vues .fd-tab.on")).to_have_text("Mesures")
    assert dedans(vue) == POSES and onglets_lus(vue)["montre"] == ["mesures"]
    expect(ligne(page, "écran").locator("output")).to_have_text("mesures")                         # la page a dit son onglet à la commande
    vue.locator('#vues .fd-tab[data-onglet="reglages"]').click()
    expect(ligne(page, "écran").locator("output")).to_have_text("reglages")
    vus = dedans(vue)
    assert onglets_lus(vue)["montre"] == ["reglages"] and vus["dedans"] == ["vues", "reglages", 10, 10, True] and vus["vu"] == ["dedans", "", 10, 10, True] and vus["recu"][4] is False
    # Enregistrer : le modèle nomme la page, et garde le dessin.
    page.locator(".vd-tabs .tb", has_text=re.compile("^Vue$")).click()
    enregistre(page)
    assert sur_le_disque(d) == {**dessin, "page": "index.html"} and verifie_le_projet(srv, "Conteneurs") == []
    # Le programme compilé ouvre la page reprise.
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, fen, _ = fenetre(os.path.join(d, "build", "bin", "Conteneurs"))
    montre(fen, "mesures")
    assert dedans(fen) == POSES
    assert [o[:3] for o in onglets_lus(fen)["barre"]] == [["Mesures", "mesures", True], ["Courbes", "courbes", False], ["reglages", "reglages", False]]
    onglet(fen, "courbes").click()
    montre(fen, "courbes")
    assert fen.evaluate("essai.attendre('vu', 'courbes')") == "courbes" and dedans(fen)["courbe"] == ["vues", "courbes", 8, 8, True]   # le diagramme l'a su
    expect(element(fen, "courbe").locator(".fg")).to_have_attribute("data-points", re.compile(r"^[1-9]\d*$"))
    element(fen, "arret").locator(".fe-key").click()
    expect(etat_de(fen)).to_have_text("Programme terminé")
    ferme(fen)
    assert i.sortie() == 0


def test_l_apercu_d_une_vue_a_conteneurs(atelier):
    """« Aperçu » joue la vue sans compiler : le panneau, les onglets, leurs éléments à leur place, le premier onglet montré.
    La variable de l'onglet montré, une commande, reçoit de la page l'onglet qu'elle montre, au départ puis à chaque
    changement. Un indicateur qui dit l'onglet ne varie pas tout seul quand les autres varient — les onglets changeraient
    sans cesse : tant que le diagramme simulé tourne, la barre d'onglets ne se clique pas, et le régler dans le panneau
    change l'onglet ; un rang hors de la liste les laisse où ils sont, et le journal le dit. Sa case « varie » les fait
    défiler."""
    srv, page, _ = atelier
    ouvre(srv, page)
    vue = apercu(page)
    expect(vue.locator("#vues .fd-tab.on")).to_have_text("Mesures")
    expect(ligne(page, "écran").locator("output")).to_have_text("mesures")
    assert dedans(vue) == POSES
    vue.locator('#vues .fd-tab[data-onglet="courbes"]').click()
    expect(ligne(page, "écran").locator("output")).to_have_text("courbes")
    assert onglets_lus(vue)["montre"] == ["courbes"] and vue.locator("#courbe").is_visible()
    expect(page.locator(".vp-log li")).to_have_count(2)
    assert journal(page) == [["info", "La page s'est présentée au programme."], ["info", "« écran » ← courbes  (2 réglages)"]]   # au départ, puis au clic
    # Un indicateur dit l'onglet : seul le programme simulé le choisit.
    dessine_dans(srv, page, modele("étape"), nom="Indic", vis={"Main": navigue()})
    vue = apercu(page)
    expect(vue.locator("#vues .fd-tab.on")).to_have_text("Mesures")
    lues = {nom: [role, varie] for nom, role, varie in lignes(page)}
    assert lues["étape"] == ["indicator", False] and lues["tours"] == ["indicator", True] and page.locator('[data-key="vp-vary-all"]').is_checked()
    assert [o[3] for o in onglets_lus(vue)["barre"]] == [False, True, True]                         # les autres onglets ne se cliquent pas
    champ = ligne(page, "étape").locator("input.fe-box")
    champ.fill("2")
    champ.press("Enter")
    expect(vue.locator("#vues .fd-tab.on")).to_have_text("reglages")
    assert onglets_lus(vue)["montre"] == ["reglages"]
    champ.fill("7")
    champ.press("Enter")
    avis = "filaire : « étape » vaut 7, qui ne désigne aucun onglet de « vues » (un rang de 0 à 2) : ils restent sur « reglages »"
    expect(page.locator(".vp-log li.warn")).to_have_text([avis])
    assert onglets_lus(vue)["montre"] == ["reglages"]
    # Sa case « varie » : les onglets défilent — le rang va de 0 au dernier et retour.
    ligne(page, "étape").locator('[data-key="vp-vary"]').check()
    expect(vue.locator("#vues .fd-tab.on")).not_to_have_text("reglages")
    expect(vue.locator("#vues .fd-tab.on")).to_have_text("Mesures", timeout=8000)
    assert [texte for sorte, texte in journal(page) if sorte != "info"] == [avis]                 # et aucun rang hors de la liste


def test_l_aide_dit_les_conteneurs(atelier):
    """Le sujet « Vue web » de l'aide dit les panneaux et les onglets : ce qu'ils sont ; comment un élément y entre et en
    sort ; les onglets d'un élément « Onglets » ; la variable de l'onglet montré, en commande ou en indicateur ; ce qu'une
    page écrite à la main en dit ; le modèle ; l'ordre de tabulation ; l'exemple. La fiche d'onglets y mène."""
    srv, page, _ = atelier
    ouvre(srv, page)
    choisit(page, "vues")
    assert canevas(page)["titre"] == "Onglets" and canevas(page)["sorte"] == "Contient des éléments"
    page.locator('#inspector .insp-title-line .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    expect(aide.locator(".help-title")).to_have_text("Vue web")
    for texte in ("« Panneau », « Onglets »", "sous « Conteneurs » : deux éléments qui en contiennent d'autres", "s'il a un titre, sa barre de titre",
                  "en haut, en bas, à gauche, à droite, ou cachée", "se déplace, se grise et se cache avec eux", "ce qui dépasse de leur intérieur est coupé, et rien n'y défile",
                  "Un élément caché par ses onglets garde sa valeur et continue de la recevoir",
                  "Poser dans un panneau, dans des onglets", "sur l'onglet que le canevas montre", "le lâcher sur le fond l'en sort", "« Sortir de », au clic droit",
                  "Sa place se compte du coin de l'intérieur de ce qui le contient", "un cadre qu'on y trace ne prend que ses éléments",
                  "par son bord, sa barre de titre ou sa barre d'onglets", "Le copier, le couper, le supprimer prend ce qu'il contient", "huit au plus l'un dans l'autre",
                  "Les onglets d'un élément « Onglets »", "« Onglet dessiné » choisit celui que le canevas montre", "« Vers le début », « Vers la fin »",
                  "Le premier de la liste est celui que la fenêtre montre au départ", "« Mettre sur l'onglet », au clic droit",
                  "« Variable de l'onglet montré »", "le rang de l'onglet à partir de 0", "la fenêtre la règle à chaque changement d'onglet, et le diagramme change d'onglet en l'écrivant",
                  "seul le diagramme choisit l'onglet", "Une valeur qui ne désigne aucun onglet les laisse où ils sont",
                  "Un panneau, des onglets dans une page écrite à la main", "« kind » est « panel » ou « tabs »", 'data-onglet="mesures"', "filaire-onglet", "{ onglets, onglet }",
                  "le panneau ou les onglets qui le contiennent « in » et, dans des onglets, le sien « page »",
                  "des onglets aussi, pour leur barre", "dans des onglets, onglet par onglet",
                  "« DemoVueOnglets » : le même banc, rangé dans un panneau et des onglets", "une variable dit au diagramme celui qu'on regarde"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    assert "`" not in aide.locator(".help-body").inner_text()
    assert aide.locator(".help-list dd code", has_text='data-onglet="mesures"').count() == 1
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_l_exemple_dans_sa_fenetre(programmes, fenetre):
    """DemoVueOnglets, tel qu'il est livré : la fenêtre s'ouvre à l'échelle, avec son panneau « Réglages » et ses onglets, sur
    « Mesures », le premier. Elle dit son onglet au diagramme, qui mesure aussitôt : le voyant « mesure en cours »
    s'allume, la tension suit la consigne — réglée dans le panneau, que les onglets ne cachent jamais — et le graphe se
    trace ; « Relever » ajoute un relevé. Sur « Relevés », la liste et leur nombre sont là, le voyant s'est éteint et la
    tension ne bouge plus. Revenir à « Mesures » reprend ; « Arrêter » finit l'essai, et la fenêtre se ferme."""
    i, page, _ = fenetre(programmes.exemple(), largeur=820, hauteur=500)
    expect(page).to_have_title("Banc de mesure")
    expect(page.locator(".vue-item")).to_have_count(15)
    montre(page, "mesures", "classeur")
    assert page.locator("#filaire-zone").get_attribute("data-scale") == "1" and zone(page) == [0, 0, 820, 500] and sans_defilement(page)
    assert dedans(page) == {
        "titre": ["", "", 20, 14, True], "reglages": ["", "", 20, 60, True], "consigne": ["reglages", "", 14, 14, True], "tolerance": ["reglages", "", 14, 90, True],
        "note": ["reglages", "", 14, 170, True], "classeur": ["", "", 290, 60, True], "tension": ["classeur", "mesures", 16, 14, True], "voyant": ["classeur", "mesures", 200, 14, True],
        "relever": ["classeur", "mesures", 342, 24, True], "courbe": ["classeur", "mesures", 16, 84, True], "liste": ["classeur", "releves", 0, 0, False],
        "nombre": ["classeur", "releves", 0, 0, False], "encours": ["", "", 20, 440, True], "tours": ["", "", 200, 440, True], "arreter": ["", "", 650, 448, True]}
    assert onglets_lus(page, "classeur") == {"barre": [["Mesures", "mesures", True, False], ["Relevés", "releves", False, False]], "montre": ["mesures"]}
    assert page.locator("#reglages > .fd-panel > .fd-panel-title").inner_text() == "Réglages"
    # La fenêtre a dit son onglet : le banc mesure.
    assert page.evaluate("essai.attendre('mesure en cours', true).then(() => essai.jusqua('tension', (v) => Math.abs(v - 5) <= 0.1501)).then(() => filaire.lire('onglet'))") == "mesures"
    expect(element(page, "encours").locator(".fe-state")).to_have_text("oui")
    expect(element(page, "courbe").locator(".fg")).to_have_attribute("data-points", re.compile(r"^[1-9]\d*$"))
    page.evaluate("filaire.ecrire('consigne', 8)")
    assert page.evaluate("essai.jusqua('tension', (v) => Math.abs(v - 8) <= 0.1501).then(() => true)") is True
    for k in range(2):
        element(page, "relever").locator(".fe-key").click()
        assert page.evaluate("(n) => essai.jusqua('relevés', (v) => v.length === n).then((v) => v.length)", k + 1) == k + 1      # un relevé par appui que le diagramme a lu
    # « Relevés » : la mesure s'arrête, la boucle continue ; le panneau n'a pas bougé.
    onglet(page, "releves", "classeur").click()
    montre(page, "releves", "classeur")
    expect(element(page, "liste").locator(".fe-row")).to_have_count(2)
    expect(element(page, "nombre").locator("output")).to_have_text("2")
    tension, tours = page.evaluate("essai.attendre('mesure en cours', false).then(() => [filaire.lire('tension'), filaire.lire('tours')])")
    assert page.evaluate("(n) => essai.jusqua('tours', (v) => v >= n).then(() => [filaire.lire('tension'), filaire.lire('onglet')])", tours + 3) == [tension, "releves"]
    vus = dedans(page)
    assert vus["consigne"] == ["reglages", "", 14, 14, True] and vus["liste"] == ["classeur", "releves", 16, 14, True] and vus["courbe"][4] is False
    expect(element(page, "encours").locator(".fe-state")).to_have_text("non")
    onglet(page, "mesures", "classeur").click()
    montre(page, "mesures", "classeur")
    assert page.evaluate("essai.attendre('mesure en cours', true)") is True
    element(page, "arreter").locator(".fe-key").click()
    voit(i, lambda p: p.fini)
    assert i.sortie() == 0


def test_l_exemple_dans_l_editeur(atelier):
    """L'exemple DemoVueOnglets, tel qu'un workspace neuf le reçoit : sa ligne « Vue web » ouvre le canevas, où le panneau
    et les onglets portent leurs éléments aux places de son modèle ; un clic sur « Relevés » dessine cet onglet. La
    fiche des onglets dit la variable de l'onglet montré, « onglet », une commande de texte. Rien n'y est à redire, et le
    parcourir ne modifie rien."""
    srv, page, _ = atelier
    ouvre_la_vue(page, "DemoVueOnglets")
    lu = sur_le_disque(os.path.join(srv.workspace, "DemoVueOnglets"))
    assert lu["format"] == 5 and "screens" not in lu and [e["id"] for e in lu["items"] if e["kind"] in ("panel", "tabs")] == ["reglages", "classeur"]
    place = lambda e: [e.get("in", ""), e.get("page", ""), e["x"], e["y"]]                                 # noqa: E731
    for nom in ("mesures", "releves"):
        onglet_du_canevas(page, "classeur", nom).click()
        expect(pose(page, "classeur").locator(f'.fd-hold[data-page="{nom}"]')).to_be_visible()
        ici = [e for e in lu["items"] if e.get("page", nom) == nom]
        assert ou(page) == {e["id"]: place(e) for e in ici} and not canevas(page)["modifie"]
        assert page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    assert page.evaluate("() => { const f = document.querySelector('.vd-window'); return [f.offsetWidth, f.offsetHeight, document.querySelector('.vd-tag').textContent]; }") == [
        820, 500, "Fenêtre du programme, 820 × 500, à l'échelle"]
    # Le clic sur un onglet a choisi les onglets : leur fiche, pour celui qu'on dessine.
    assert choisis(page) == ["classeur"]
    expect(fiche(page, "vi-pages-var")).to_have_value("v5")
    assert fiche_lue(page, "vi-pages-count", "vi-pages", "vi-pages-title", "vi-pages-id", "vi-side") == [
        "2 onglets. Celui-ci a 2 éléments : un élément y entre quand on le lâche dedans. Un clic sur un onglet, sur le canevas, montre son contenu ; "
        "les onglets se déplacent par leur barre ou leur bord.", "releves", "Relevés", "releves", "top"]
    assert aide_de(page, "vi-pages-var").startswith("Elle vaut le nom de l'onglet montré : « releves » pour celui-ci. Une commande : ")
    page.keyboard.press("Escape")                                                                          # plus rien de choisi : la fiche de la vue
    expect(fiche(page, "vw-title")).to_have_value("Banc de mesure")
    assert fiche_lue(page, "vw-title", "vw-count") == ["Banc de mesure", "15 éléments, dont 11 liés à une variable."]
    assert not canevas(page)["modifie"] and verifie_le_projet(srv, "DemoVueOnglets") == []
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".dock-tabs button", has_text="Erreurs")).to_have_class(re.compile(r"\bactive\b"))
    assert page.locator(".diag").count() == 0
