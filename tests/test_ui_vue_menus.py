"""Une barre de menus, à l'écran. Dans la fenêtre du programme, jouée par Chromium : la barre a les mesures que dit le
format (docs/architecture.md, § 4) ; un clic sur un titre déroule son menu, au-dessus de tout — aucun conteneur ne le
coupe —, vers l'intérieur de la fenêtre quel que soit le bord où la barre est collée, et sans en sortir ; l'article
choisi arrive au diagramme par la variable de la barre, à chaque fois, et à la page par l'événement « filaire-menu » ; un
article grisé ne se choisit pas ; un article peut mener à un écran, et suit alors la règle d'un bouton d'écran ; le
clavier ; une barre grisée ou invisible ; une fenêtre mise à l'échelle ; un menu plus haut que la fenêtre ; un navigateur
sans l'API Popover.

Puis dans l'éditeur, onglet « IHM » : la palette a sa barre de menus ; elle se pose collée au bord haut de la fenêtre,
ou du conteneur où on la lâche ; sa fiche règle ses menus, ses articles et ses séparateurs, son bord et sa variable ; le
canevas déroule le menu qu'on règle, et un clic y choisit une entrée ; collée, elle suit la taille de ce qui la tient.
« Reprendre la page à la main » et « Aperçu » ; l'aide ; l'exemple DemoVueMenus, dans sa fenêtre et dans l'éditeur.

Ce que le cœur lit, vérifie et génère d'une barre de menus est dans tests/test_vue_menus.py.

    python3 -m pytest tests/test_ui_vue_menus.py
"""
import json
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_face_avant import projet
from test_globales_ihm import globales
from test_ui import browser  # noqa: F401
from test_ui_ihm import voit
from test_ui_vue_apercu import apercu, journal, ligne
from test_ui_vue_conteneurs import boites_de, ou, tire
from test_ui_vue_dessinee import (ARBRE, canevas, choisit, choix_de, dessine_dans, element, enregistre, fiche, fiche_lue, fiche_refaite, ordre_de_tab, ouvre_la_vue, places,
                                  pose, pourquoi, rangs, rangs_du_modele, regle, sans_defilement, sur_le_disque, verifie_le_projet, zone)
from test_ui_vue_ecrans import aide_de, dessine_l_ecran
from test_ui_vue_reprise import ECRITE, dialogue
from test_ui_vue_style import fichier
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_ecrans import ECRANS, navigue
from test_vue_menus import ELEMENTS, EXEMPLE, LA_VUE, MENUS, barre, menus_, modele
from test_vue_web import vue

# Dans un panneau, une barre à un seul menu, long : il dépasse du panneau, que rien ne coupe.
OUTILS = [{"id": "outils", "title": "Outils", "items": [{"id": f"outil{k}", "title": f"Outil {k}"} for k in range(1, 9)]}]
# La fenêtre d'essai : la vue de tests/test_vue_menus.py — la barre « menus » en haut, ce que le diagramme a vu, de quoi
# arrêter — ; un panneau, et dedans une barre que rien ne lie, et une autre, grisée, collée en bas ; une barre invisible ;
# une barre tournée vers le bas (« dock » : en haut) qu'on a posée tout en bas à droite : son menu n'a pas la place de
# se dérouler sous elle, ni à sa droite.
FENETRE = ELEMENTS + [
    {"id": "boite", "kind": "panel", "x": 240, "y": 60, "w": 240, "h": 200, "text": "Boîte"},
    {"id": "petite", "kind": "menu", "in": "boite", "x": 0, "y": 0, "w": 238, "h": 30, "menus": OUTILS},
    {"id": "grise", "kind": "menu", "in": "boite", "x": 0, "y": 140, "w": 238, "h": 30, "dock": "bottom", "dimmed": True, "menus": [{"id": "eteint", "title": "Éteint", "items": [{"id": "rien"}]}]},
    {"id": "cachee", "kind": "menu", "x": 20, "y": 200, "w": 200, "h": 30, "invisible": True, "menus": [{"id": "absent", "title": "Absent"}]},
    {"id": "basse", "kind": "menu", "x": 380, "y": 350, "w": 120, "h": 30, "menus": [{"id": "bas", "title": "Tout en bas", "items": [{"id": "un"}, {"id": "deux"}]}]},
]


def aux_quatre_bords():
    """Quatre barres, une par bord de la fenêtre, chacune avec les mêmes menus sous ses propres noms, et la même variable."""
    menus = lambda p: [{"id": p + "-fichier", "title": "Fichier", "items": [  # noqa: E731
        {"id": p + "-ouvrir", "title": "Ouvrir…"}, {"id": p + "-fermer", "title": "Fermer", "dimmed": True}, {"sep": True}, {"id": p + "-quitter", "title": "Quitter"}]},
        {"id": p + "-aide", "title": "Aide"}]
    return [
        {"id": "haut", "kind": "menu", "var": "écran", "x": 0, "y": 0, "w": 500, "h": 30, "menus": menus("haut")},
        {"id": "bas", "kind": "menu", "var": "écran", "x": 0, "y": 350, "w": 500, "h": 30, "dock": "bottom", "menus": menus("bas")},
        {"id": "gauche", "kind": "menu", "var": "écran", "x": 0, "y": 30, "w": 160, "h": 320, "dock": "left", "menus": menus("gauche")},
        {"id": "droite", "kind": "menu", "var": "écran", "x": 340, "y": 30, "w": 160, "h": 320, "dock": "right", "menus": menus("droite")},
        {"id": "vu", "kind": "text", "var": "vu", "x": 170, "y": 60, "w": 160},
        {"id": "arret", "kind": "button", "var": "arreter", "x": 170, "y": 130, "text": "Arrêter"},
    ]


# Une vue à trois écrans : un menu dont les articles mènent à un écran — par son nom, au suivant, au précédent —, dont un
# grisé ; et un menu sans article, qui mène au dernier. Chaque écran a son texte.
ALLER = [{"id": "aller", "title": "Aller", "items": [{"id": "debut", "title": "Accueil", "to": "accueil"}, {"id": "suite", "title": "Suivant", "to": "+1"},
                                                    {"id": "retour", "title": "Précédent", "to": "-1"}, {"sep": True}, {"id": "interdit", "title": "Mesures", "to": "mesures", "dimmed": True}]},
         {"id": "fin", "title": "Réglages", "to": "reglages"}]
A_ECRANS = [{"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 500, "h": 30, "menus": ALLER}, ELEMENTS[1], ELEMENTS[2]] + [
    {"id": "ici-" + e["id"], "kind": "label", "screen": e["id"], "x": 20, "y": 200, "text": "Ici : " + e["id"]} for e in ECRANS]
# Une vue qui se met à l'échelle de sa fenêtre : un menu de quarante articles, plus haut qu'elle ; une barre aux grandes
# lettres.
LONGUES = [{"id": "menus", "kind": "menu", "var": "écran", "x": 0, "y": 0, "w": 500, "h": 30, "menus": [
                {"id": "liste", "title": "Liste", "items": [{"id": f"a{k}", "title": f"Article {k}"} for k in range(1, 41)]}, {"id": "aide", "title": "Aide"}]},
           {"id": "grande", "kind": "menu", "var": "écran", "x": 0, "y": 30, "w": 500, "h": 64, "size": 48, "menus": [
                {"id": "gros", "title": "Gros", "items": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]}]},
           *({**e, "y": e["y"] + 100} for e in ELEMENTS[1:])]
# Ce que la page note des articles choisis, pour l'essai.
ECOUTE = "window.choix = []; document.addEventListener('filaire-menu', (e) => window.choix.push(e.detail.menu + ' : ' + e.detail.item + (e.detail.article === e.detail.item ? '' : ' ?')));"
# Un navigateur d'avant l'API Popover : ses deux méthodes n'existent pas.
SANS_POPOVER = "delete HTMLElement.prototype.showPopover; delete HTMLElement.prototype.hidePopover;"


class Programmes:
    """Les programmes à barre de menus de ces essais, chacun compilé la première fois qu'un essai le demande."""

    VUES = {
        "Barre": lambda: modele("écran", elements=FENETRE),
        "Bords": lambda: modele(elements=aux_quatre_bords()),
        "Echelle": lambda: modele("écran", elements=FENETRE, window={"fit": "scale"}),
        "Ecrans": lambda: modele("écran", elements=A_ECRANS, screens=ECRANS),
        "Longues": lambda: modele("écran", elements=LONGUES, window={"fit": "scale"}),
    }

    def __init__(self, racine):
        self.racine = str(racine)
        self.faits = {}

    def __getitem__(self, nom):
        if nom not in self.faits:
            d = menus_(self.racine, self.VUES[nom](), nom=nom)
            code, out = cli("check", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]             # la vue d'essai est sans reproche
            code, out = cli("build", d)
            assert code == 0, out[-3000:]
            self.faits[nom] = os.path.join(d, "build", "bin", nom)
        return self.faits[nom]

    def exemple(self):
        """DemoVueMenus, tel qu'il est livré."""
        if "DemoVueMenus" not in self.faits:
            d = os.path.join(self.racine, "DemoVueMenus")
            shutil.copytree(EXEMPLE, d)
            code, out = cli("build", d)
            assert code == 0 and "avertissement" not in out, out[-3000:]
            self.faits["DemoVueMenus"] = os.path.join(d, "build", "bin", "DemoVueMenus")
        return self.faits["DemoVueMenus"]


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    return Programmes(tmp_path_factory.mktemp("menus"))


LUE = """(nom) => { const barre = document.querySelector(`#${nom} > .fd-menu`);
    const liste = [...barre.querySelectorAll(':scope > .fd-menu-list')].find((l) => l.classList.contains('open') && l.getClientRects().length > 0) || null;
    return { titres: [...barre.querySelectorAll(':scope > .fd-menu-title')].map((t) => [t.textContent, t.dataset.menu ?? t.dataset.article, 'menu' in t.dataset, t.disabled,
                 t.classList.contains('open') && t.getAttribute('aria-expanded') === 'true']),
             liste: liste && { menu: liste.dataset.menu, dessus: liste.matches(':popover-open'),
                               lignes: [...liste.children].map((n) => (n.classList.contains('fd-menu-sep') ? '—' : [n.textContent, n.dataset.article, n.disabled])) } }; }"""


def barre_lue(page, nom="menus"):
    """Ce que montre une barre de menus, lu en une fois. Ses titres : [texte, nom du menu ou de l'article, se déroule ?,
    éteint ?, déroulé ?]. Sa liste déroulée, ou rien : le nom de son menu, si elle est dans la couche du dessus, et ses
    lignes — [texte, nom de l'article, éteint ?], ou « — » pour un séparateur."""
    return page.evaluate(LUE, nom)


def titre(page, nom, de="menus"):
    """Le titre d'un menu dans sa barre — ou d'un menu sans article, qui en est un."""
    return page.locator(f'#{de} > .fd-menu > .fd-menu-title[data-menu="{nom}"], #{de} > .fd-menu > .fd-menu-title[data-article="{nom}"]')


def article(page, nom, de="menus"):
    """Un article, dans la liste de son menu."""
    return page.locator(f'#{de} > .fd-menu > .fd-menu-list > .fd-menu-item[data-article="{nom}"]')


def liste(page, nom, de="menus"):
    return page.locator(f'#{de} > .fd-menu > .fd-menu-list[data-menu="{nom}"]')


def deroule(page, nom, de="menus"):
    """Clique le titre d'un menu, et attend sa liste."""
    titre(page, nom, de).click()
    expect(liste(page, nom, de)).to_be_visible()


def referme(page, de="menus"):
    """Attend que la barre n'ait plus de menu déroulé."""
    expect(page.locator(f"#{de} > .fd-menu > .fd-menu-list.open")).to_have_count(0)
    expect(page.locator(f"#{de} > .fd-menu > .fd-menu-title.open")).to_have_count(0)


def cadre(page, selecteur):
    """Le rectangle de ce que désigne un sélecteur, dans la fenêtre : [gauche, haut, largeur, hauteur], au centième."""
    return page.locator(selecteur).evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 100) / 100); }")


def au_clavier(page):
    """Ce qui a le clavier dans la fenêtre : la barre où il est, et le nom du menu ou de l'article — ou la balise."""
    return page.evaluate("(() => { const a = document.activeElement; return [a.closest('.vue-item')?.id ?? '', a.dataset?.menu ?? a.dataset?.article ?? a.tagName]; })()")


def regle_par(demande):
    """Ce qu'une demande de la page règle (POST /set) : la variable et sa valeur."""
    dit = json.loads(demande.post_data)
    return {"id": dit["id"], "value": dit["value"]}


def regles_de(page):
    """Note ce que la page règle : rend la liste, qui se remplit."""
    notes = []
    page.on("request", lambda r: notes.append(regle_par(r)) if r.method == "POST" and "/set?" in r.url else None)
    return notes


def prend(page, nom, de="menus"):
    """Clique un article, et attend le réglage que la page en fait : rend ce qu'elle a envoyé."""
    with page.expect_request(lambda r: r.method == "POST" and "/set?" in r.url) as demande:
        (article(page, nom, de) if article(page, nom, de).count() else titre(page, nom, de)).click()
    return regle_par(demande.value)


FICHIER = [["Ouvrir…", "ouvrir", False], ["Enregistrer", "enregistrer", True], "—", ["Quitter", "quitter", False]]
TITRES = [["Fichier", "fichier", True, False, False], ["Affichage", "affichage", True, False, False], ["Aide", "aide", False, False, False]]


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_la_fenetre_dessine_la_barre_de_menus(programmes, fenetre):
    """La fenêtre pose la barre comme tout élément, à la place et à la taille que dit le modèle. Ses titres sont côte à
    côte, larges de leur texte et de 12 px de chaque côté ; un menu sans article est un titre qu'on clique. Rien n'est
    déroulé au départ. Un clic sur un titre déroule sa liste : sous la barre, à gauche de son titre, large d'au moins
    160 px, dans la couche du dessus du navigateur ; un article est haut de 28 px, un séparateur de 9. Un second clic la
    referme, de même qu'un clic ailleurs, la touche Échap, ou la fenêtre qui change de taille. Un menu déroulé, passer sur
    un autre titre déroule le sien — ou referme tout, s'il n'a pas d'article. Rien ne défile."""
    i, page, _ = fenetre(programmes["Barre"])
    expect(page).to_have_title("Menus")
    expect(page.locator(".vue-item")).to_have_count(8)
    expect(titre(page, "fichier")).to_be_visible()
    assert places(page) == {"menus": [0, 0, 500, 30], "vu": [20, 50, 200, 0], "arret": [20, 120, 120, 0], "boite": [240, 60, 240, 200], "cachee": [20, 200, 200, 30], "basse": [380, 350, 120, 30]}
    assert barre_lue(page) == {"titres": TITRES, "liste": None}
    dit = page.evaluate("""() => { const barre = document.querySelector('#menus > .fd-menu'), de = (n, ...a) => a.map((x) => n.getAttribute(x));
        return { barre: de(barre, 'role', 'aria-orientation'), titres: [...barre.querySelectorAll('.fd-menu-title')].map((t) => de(t, 'role', 'aria-haspopup', 'aria-expanded')),
                 listes: [...barre.querySelectorAll('.fd-menu-list')].map((l) => de(l, 'role', 'aria-label', 'popover')),
                 marges: [...barre.querySelectorAll('.fd-menu-title')].map((t) => Math.round((t.getBoundingClientRect().width - t.firstElementChild.getBoundingClientRect().width) * 100) / 100) }; }""")
    assert dit == {"barre": ["menubar", "horizontal"], "titres": [["menuitem", "menu", "false"], ["menuitem", "menu", "false"], ["menuitem", None, None]],
                   "listes": [["menu", "Fichier", "manual"], ["menu", "Affichage", "manual"]], "marges": [24, 24, 24]}
    # La barre : 30 px, dont son trait du côté de la fenêtre ; ses titres en prennent le reste.
    assert cadre(page, "#menus > .fd-menu") == [0, 0, 500, 30] and cadre(page, '#menus .fd-menu-title[data-menu="fichier"]')[3] == 29
    deroule(page, "fichier")
    assert barre_lue(page) == {"titres": [["Fichier", "fichier", True, False, True]] + TITRES[1:], "liste": {"menu": "fichier", "dessus": True, "lignes": FICHIER}}
    assert cadre(page, '#menus .fd-menu-list[data-menu="fichier"]') == [0, 29, 160, 103]
    hauteurs = liste(page, "fichier").evaluate("(l) => [...l.children].map((n) => { const s = getComputedStyle(n); return n.offsetHeight + parseFloat(s.marginTop) + parseFloat(s.marginBottom); })")
    assert hauteurs == [28, 28, 9, 28] and au_clavier(page) == ["menus", "fichier"]
    # Un second clic sur le titre la referme.
    titre(page, "fichier").click()
    referme(page)
    assert barre_lue(page) == {"titres": TITRES, "liste": None}
    # Un menu déroulé, la souris sur un autre titre : le sien, sous lui. Sur un titre sans article : tout se referme.
    deroule(page, "fichier")
    titre(page, "affichage").hover()
    expect(liste(page, "affichage")).to_be_visible()
    vu = barre_lue(page)
    assert vu["liste"] == {"menu": "affichage", "dessus": True, "lignes": [["grand", "grand", False], ["Petit", "petit", False]]} and [t[4] for t in vu["titres"]] == [False, True, False]
    assert cadre(page, '#menus .fd-menu-list[data-menu="affichage"]')[:3] == [round(cadre(page, '#menus .fd-menu-title[data-menu="affichage"]')[0]), 29, 160]
    titre(page, "aide").hover()
    referme(page)
    # Un clic ailleurs dans la fenêtre, Échap, la fenêtre qui change de taille.
    deroule(page, "affichage")
    page.mouse.click(120, 300)
    referme(page)
    deroule(page, "fichier")
    page.keyboard.press("Escape")
    referme(page)
    assert au_clavier(page) == ["menus", "fichier"]
    deroule(page, "fichier")
    page.set_viewport_size({"width": 520, "height": 400})
    referme(page)
    page.set_viewport_size({"width": 500, "height": 380})
    assert zone(page) == [0, 0, 500, 380] and sans_defilement(page)
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0


def test_un_article_choisi_arrive_au_diagramme(programmes, fenetre):
    """Choisir un article referme son menu, rend le clavier à son titre, et dit son nom : à la variable de la barre — un
    réglage ordinaire, que le diagramme lit — et à la page, par l'événement « filaire-menu » ({ menu : la barre, item : l'article }).
    Le même article choisi deux fois de suite est réglé deux fois : un diagramme qui attend ses événements les reçoit tous
    les deux. Un article grisé ne se choisit pas. Un menu sans article se choisit d'un clic sur son titre. Une barre que
    rien ne lie ne règle rien : la page seule l'entend. Le diagramme fini, les menus se déroulent encore et la page les
    entend, mais plus rien n'est réglé."""
    i, page, _ = fenetre(programmes["Barre"], script=ECOUTE)
    regles = regles_de(page)
    expect(titre(page, "fichier")).to_be_visible()
    voit(i, lambda p: p.valeurs.get("vu") == "")
    deroule(page, "fichier")
    assert prend(page, "ouvrir") == {"id": "ecran", "value": "ouvrir"}
    referme(page)
    voit(i, lambda p: p.valeurs.get("ecran") == "ouvrir" and p.valeurs.get("vu") == "ouvrir")
    expect(element(page, "vu")).to_contain_text("ouvrir")
    assert au_clavier(page) == ["menus", "fichier"]
    # Le même, une seconde fois : un second réglage, de la même valeur.
    deroule(page, "fichier")
    assert prend(page, "ouvrir") == {"id": "ecran", "value": "ouvrir"}
    # Grisé : il se voit, et ne se choisit pas — ni à la souris, ni de force.
    deroule(page, "fichier")
    expect(article(page, "enregistrer")).to_be_disabled()
    article(page, "enregistrer").click(force=True)
    article(page, "enregistrer").dispatch_event("click")
    assert barre_lue(page)["liste"]["menu"] == "fichier"                                   # le menu est resté déroulé
    assert prend(page, "quitter") == {"id": "ecran", "value": "quitter"}
    # Un menu sans article : son titre se clique.
    assert prend(page, "aide") == {"id": "ecran", "value": "aide"}
    voit(i, lambda p: p.valeurs.get("vu") == "aide")
    # La barre du panneau, que rien ne lie : la page l'entend, rien n'est réglé. Sa liste, longue, sort du panneau.
    deroule(page, "outils", "petite")
    haut, bas = cadre(page, "#boite")[1], sum(cadre(page, "#boite")[1::2])
    longue = cadre(page, '#petite .fd-menu-list[data-menu="outils"]')
    assert longue == [241, 118, 160, 234] and haut < longue[1] and longue[1] + longue[3] > bas and barre_lue(page, "petite")["liste"]["dessus"] is True
    article(page, "outil8", "petite").click()
    page.wait_for_function("window.choix.length === 5")
    referme(page, "petite")
    # Le diagramme fini : la page entend encore, et ne règle plus.
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    deroule(page, "affichage")
    article(page, "petit").click()
    page.wait_for_function("window.choix.length === 6")
    assert page.evaluate("window.choix") == ["menus : ouvrir", "menus : ouvrir", "menus : quitter", "menus : aide", "petite : outil8", "menus : petit"]
    assert [r for r in regles if r["id"] == "ecran"] == [{"id": "ecran", "value": v} for v in ("ouvrir", "ouvrir", "quitter", "aide")]
    ferme(page)
    assert i.sortie() == 0


def test_les_menus_se_deroulent_vers_l_interieur(programmes, fenetre):
    """Collée en haut, en bas, à gauche ou à droite (« dock »), une barre déroule ses menus vers l'intérieur de la fenêtre :
    sous son titre, au-dessus, à sa droite, à sa gauche. Couchée, ses titres sont côte à côte ; debout, l'un sous l'autre,
    larges de la barre et hauts de 30 px, et un chevron tourné vers l'intérieur marque ceux qui se déroulent. Son trait
    est du côté de la fenêtre. Quatre barres disent leurs articles à la même variable : chacune a ses noms. Une barre
    posée ailleurs qu'à son bord — tournée vers le bas, tout en bas à droite de la fenêtre — retourne sa liste, et la
    garde dans la fenêtre."""
    i, page, _ = fenetre(programmes["Bords"])
    expect(titre(page, "haut-fichier", "haut")).to_be_visible()
    assert places(page) == {"haut": [0, 0, 500, 30], "bas": [0, 350, 500, 30], "gauche": [0, 30, 160, 320], "droite": [340, 30, 160, 320], "vu": [170, 60, 160, 0], "arret": [170, 130, 120, 0]}
    lu = page.evaluate("""() => Object.fromEntries(['haut', 'bas', 'gauche', 'droite'].map((nom) => { const barre = document.querySelector(`#${nom} > .fd-menu`), s = getComputedStyle(barre);
        const r = (n) => { const b = n.getBoundingClientRect(); return [b.left, b.top, b.width, b.height].map((v) => Math.round(v)); };
        const titres = [...barre.querySelectorAll('.fd-menu-title')];
        return [nom, { sens: barre.getAttribute('aria-orientation'), trait: ['Top', 'Right', 'Bottom', 'Left'].map((c) => parseFloat(s[`border${c}Width`])),
                       titres: titres.map(r), chevrons: titres.map((t) => [getComputedStyle(t, '::before').content, getComputedStyle(t, '::after').content]) }]; }))""")
    assert lu["haut"]["sens"] == lu["bas"]["sens"] == "horizontal" and lu["gauche"]["sens"] == lu["droite"]["sens"] == "vertical"
    assert [lu[n]["trait"] for n in ("haut", "bas", "gauche", "droite")] == [[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]]
    assert [t[1::2] for t in lu["haut"]["titres"]] == [[0, 29], [0, 29]] and [t[1::2] for t in lu["bas"]["titres"]] == [[351, 29], [351, 29]]
    assert lu["haut"]["titres"][1][0] == lu["haut"]["titres"][0][2] == lu["bas"]["titres"][1][0]                       # côte à côte, serrés à gauche
    assert lu["gauche"]["titres"] == [[0, 30, 159, 30], [0, 60, 159, 30]] and lu["droite"]["titres"] == [[341, 30, 159, 30], [341, 60, 159, 30]]
    assert lu["haut"]["chevrons"] == lu["bas"]["chevrons"] == [["none", "none"], ["none", "none"]]
    assert lu["gauche"]["chevrons"] == [["none", '"›"'], ["none", "none"]] and lu["droite"]["chevrons"] == [['"‹"', "none"], ['""', "none"]]
    # Chaque liste, contre son titre, vers l'intérieur.
    listes = {}
    for nom in ("haut", "bas", "gauche", "droite"):
        deroule(page, nom + "-fichier", nom)
        vu = barre_lue(page, nom)["liste"]
        assert vu["dessus"] is True and [x if x == "—" else x[0] for x in vu["lignes"]] == ["Ouvrir…", "Fermer", "—", "Quitter"]
        listes[nom] = cadre(page, f'#{nom} .fd-menu-list[data-menu="{nom}-fichier"]')
        assert prend(page, nom + "-quitter", nom) == {"id": "ecran", "value": nom + "-quitter"}
        referme(page, nom)
        voit(i, lambda p: p.valeurs.get("vu") == nom + "-quitter")
    assert listes == {"haut": [0, 29, 160, 103], "bas": [0, 248, 160, 103], "gauche": [159, 30, 160, 103], "droite": [181, 30, 160, 103]}
    # Un menu sans article, sur un côté : il se clique de même.
    assert prend(page, "droite-aide", "droite") == {"id": "ecran", "value": "droite-aide"}
    element(page, "arret").locator(".fe-key").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ferme(page)
    assert i.sortie() == 0
    # Tout en bas à droite, tournée vers le bas : sa liste (deux articles : 66 px) n'a de place ni dessous, ni à droite.
    j, autre, _ = fenetre(programmes["Barre"])
    deroule(autre, "bas", "basse")
    assert cadre(autre, "#basse > .fd-menu") == [380, 350, 120, 30] and cadre(autre, '#basse .fd-menu-list[data-menu="bas"]') == [340, 284, 160, 66]
    assert sans_defilement(autre)


def test_une_barre_grisee_ou_invisible(programmes, fenetre):
    """Grisée, une barre se voit, pâlie, et rien ne s'y déroule, ni à la souris ni au clavier ; invisible, sa place reste
    vide. La touche Tab passe par les titres des autres barres, dans l'ordre du dessin, et saute celles-là."""
    i, page, _ = fenetre(programmes["Barre"])
    expect(titre(page, "fichier")).to_be_visible()
    etat = page.evaluate("""() => Object.fromEntries(['menus', 'grise', 'cachee'].map((nom) => { const boite = document.getElementById(nom), corps = boite.firstElementChild;
        return [nom, [boite.classList.contains('fl-dimmed'), boite.classList.contains('fl-invisible'), corps.inert, getComputedStyle(corps).opacity, getComputedStyle(boite).visibility]]; }))""")
    assert etat == {"menus": [False, False, False, "1", "visible"], "grise": [True, False, True, "0.45", "visible"], "cachee": [False, True, True, "1", "hidden"]}
    expect(titre(page, "eteint", "grise")).to_be_visible()
    b = titre(page, "eteint", "grise").bounding_box()
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    titre(page, "eteint", "grise").evaluate("(t) => t.focus()")
    assert barre_lue(page, "grise")["liste"] is None and au_clavier(page)[0] != "grise"
    expect(element(page, "cachee")).to_be_hidden()
    # Tab, depuis le premier titre de « menus » : ses autres titres, le bouton, le titre de la barre du panneau, celui de
    # la barre du bas, le dernier de la page.
    titre(page, "fichier").focus()
    passes = []
    for _ in range(5):
        page.keyboard.press("Tab")
        passes.append(au_clavier(page))
    assert passes == [["menus", "affichage"], ["menus", "aide"], ["arret", "BUTTON"], ["petite", "outils"], ["basse", "bas"]]
    ferme(page)


def presse(page, touche, attendu):
    """Presse une touche, et attend que le clavier soit là : [la barre, le nom du menu ou de l'article]."""
    page.keyboard.press(touche)
    page.wait_for_function("(a) => { const e = document.activeElement; return (e.closest('.vue-item')?.id ?? '') === a[0] && (e.dataset?.menu ?? e.dataset?.article ?? e.tagName) === a[1]; }", arg=attendu)


def test_le_clavier_dans_la_barre(programmes, fenetre):
    """Au clavier. Sur une barre couchée, Gauche et Droite passent d'un titre à l'autre, en rond, Début et Fin vont au
    premier et au dernier ; la flèche qui pointe vers l'intérieur — Bas pour une barre du haut — déroule le menu et donne
    le clavier à son premier article ; Haut et Bas parcourent les articles en rond, en sautant le séparateur et ce qui est
    grisé ; Entrée ou Espace choisit ; Échap referme, et rend le clavier au titre. Dans un menu déroulé, Gauche et Droite
    passent au menu voisin, déroulé à son tour — ou au titre d'un menu sans article. Tab referme, et passe à ce qui suit.
    Sur une barre debout, Haut et Bas passent d'un titre à l'autre, la flèche vers l'intérieur déroule, celle vers le bord
    referme. Sur une barre du bas, Haut déroule, et donne le clavier au dernier article, le plus proche d'elle."""
    i, page, _ = fenetre(programmes["Barre"])
    expect(titre(page, "fichier")).to_be_visible()
    titre(page, "fichier").focus()
    for touche, ou in (("ArrowRight", "affichage"), ("ArrowRight", "aide"), ("ArrowRight", "fichier"), ("ArrowLeft", "aide"), ("Home", "fichier"), ("End", "aide"), ("Home", "fichier")):
        presse(page, touche, ["menus", ou])
    assert barre_lue(page)["liste"] is None
    presse(page, "ArrowDown", ["menus", "ouvrir"])
    assert barre_lue(page)["liste"]["menu"] == "fichier"
    for touche, ou in (("ArrowDown", "quitter"), ("ArrowDown", "ouvrir"), ("ArrowUp", "quitter"), ("Home", "ouvrir"), ("End", "quitter")):
        presse(page, touche, ["menus", ou])
    # Droite, dans un menu déroulé : le menu voisin, déroulé ; puis un menu sans article : son titre, et plus rien de déroulé.
    presse(page, "ArrowRight", ["menus", "grand"])
    assert barre_lue(page)["liste"]["menu"] == "affichage"
    presse(page, "ArrowRight", ["menus", "aide"])
    referme(page)
    presse(page, "ArrowLeft", ["menus", "affichage"])
    assert barre_lue(page)["liste"] is None
    # Entrée sur un titre déroule, Échap referme ; Espace de même, puis Entrée sur un article le choisit.
    presse(page, "Enter", ["menus", "grand"])
    presse(page, "Escape", ["menus", "affichage"])
    referme(page)
    presse(page, "Space", ["menus", "grand"])
    presse(page, "ArrowDown", ["menus", "petit"])
    with page.expect_request(lambda r: r.method == "POST" and "/set?" in r.url) as demande:
        presse(page, "Enter", ["menus", "affichage"])
    assert regle_par(demande.value) == {"id": "ecran", "value": "petit"}
    referme(page)
    presse(page, "ArrowRight", ["menus", "aide"])
    with page.expect_request(lambda r: r.method == "POST" and "/set?" in r.url) as demande:
        page.keyboard.press("Enter")
    assert regle_par(demande.value) == {"id": "ecran", "value": "aide"}
    # Tab, un menu déroulé : il se referme, et le clavier passe à ce qui suit la barre.
    presse(page, "Home", ["menus", "fichier"])
    presse(page, "ArrowDown", ["menus", "ouvrir"])
    presse(page, "Tab", ["arret", "BUTTON"])
    referme(page)
    ferme(page)
    # Debout, à gauche puis à droite ; couchée, en bas.
    j, autre, _ = fenetre(programmes["Bords"])
    expect(titre(autre, "gauche-fichier", "gauche")).to_be_visible()
    titre(autre, "gauche-fichier", "gauche").focus()
    for touche, ou in (("ArrowDown", "gauche-aide"), ("ArrowDown", "gauche-fichier"), ("ArrowUp", "gauche-aide"), ("Home", "gauche-fichier"), ("ArrowRight", "gauche-ouvrir"),
                       ("ArrowDown", "gauche-quitter"), ("ArrowUp", "gauche-ouvrir"), ("ArrowLeft", "gauche-fichier")):
        presse(autre, touche, ["gauche", ou])
    referme(autre, "gauche")
    titre(autre, "droite-fichier", "droite").focus()
    presse(autre, "ArrowLeft", ["droite", "droite-ouvrir"])
    assert barre_lue(autre, "droite")["liste"]["menu"] == "droite-fichier"
    presse(autre, "ArrowRight", ["droite", "droite-fichier"])
    referme(autre, "droite")
    titre(autre, "bas-fichier", "bas").focus()
    presse(autre, "ArrowUp", ["bas", "bas-quitter"])
    presse(autre, "ArrowUp", ["bas", "bas-ouvrir"])
    presse(autre, "ArrowRight", ["bas", "bas-aide"])
    referme(autre, "bas")
    ferme(autre)


def test_un_article_mene_a_un_ecran(programmes, fenetre):
    """Dans une vue à écrans, un article qui dit où il mène (« to ») y mène quand on le choisit, et dit son nom à la
    variable de la barre comme tout article. Il suit la règle d'un bouton d'écran : celui qui mène à l'écran qu'on voit
    est marqué ; celui qui ne mène nulle part — « Suivant » sur le dernier écran, « Précédent » sur le premier — est
    grisé, et le clavier le saute. Un menu sans article mène de même, d'un clic sur son titre. Un article grisé par son
    réglage ne mène nulle part."""
    i, page, _ = fenetre(programmes["Ecrans"], script=ECOUTE)
    montre = lambda: page.evaluate("document.documentElement.dataset.ecranMontre")  # noqa: E731
    marques = lambda: page.locator("#menus [data-vers].on").evaluate_all("(l) => l.map((n) => [n.dataset.article, n.getAttribute('aria-current')])")  # noqa: E731
    expect(element(page, "ici-accueil")).to_be_visible()
    deroule(page, "aller")
    assert barre_lue(page)["liste"]["lignes"] == [["Accueil", "debut", False], ["Suivant", "suite", False], ["Précédent", "retour", True], "—", ["Mesures", "interdit", True]]
    assert montre() == "accueil" and marques() == [["debut", "page"]]
    assert article(page, "interdit").get_attribute("data-vers") is None and article(page, "suite").get_attribute("data-vers") == "+1"
    assert prend(page, "suite") == {"id": "ecran", "value": "suite"}
    expect(element(page, "ici-mesures")).to_be_visible()
    expect(element(page, "ici-accueil")).to_be_hidden()
    voit(i, lambda p: p.valeurs.get("vu") == "suite")
    assert montre() == "mesures" and marques() == []
    # Le menu sans article : au dernier écran, et son titre est marqué. « Suivant » n'y mène plus nulle part.
    assert prend(page, "fin") == {"id": "ecran", "value": "fin"}
    expect(element(page, "ici-reglages")).to_be_visible()
    assert montre() == "reglages" and marques() == [["fin", "page"]]
    deroule(page, "aller")
    assert barre_lue(page)["liste"]["lignes"] == [["Accueil", "debut", False], ["Suivant", "suite", True], ["Précédent", "retour", False], "—", ["Mesures", "interdit", True]]
    # Au clavier, depuis le titre : Bas donne le premier article, puis saute « Suivant », grisé.
    presse(page, "ArrowDown", ["menus", "debut"])
    presse(page, "ArrowDown", ["menus", "retour"])
    with page.expect_request(lambda r: r.method == "POST" and "/set?" in r.url) as demande:
        page.keyboard.press("Enter")
    assert regle_par(demande.value) == {"id": "ecran", "value": "retour"}
    expect(element(page, "ici-mesures")).to_be_visible()
    deroule(page, "aller")
    assert prend(page, "debut") == {"id": "ecran", "value": "debut"}
    expect(element(page, "ici-accueil")).to_be_visible()
    assert montre() == "accueil" and page.evaluate("window.choix") == ["menus : suite", "menus : fin", "menus : retour", "menus : debut"]
    ferme(page)


def test_la_barre_dans_une_fenetre_a_l_echelle(programmes, fenetre):
    """Une vue qui se met à l'échelle de sa fenêtre grandit avec elle, et ses menus aussi : la liste déroulée, bien que
    dans la couche du dessus, prend l'échelle de la barre, et se pose contre son titre agrandi."""
    i, page, _ = fenetre(programmes["Echelle"], largeur=700, hauteur=532)
    expect(titre(page, "fichier")).to_be_visible()
    assert cadre(page, "#menus > .fd-menu") == [0, 0, 700, 42]
    deroule(page, "fichier")
    assert cadre(page, '#menus .fd-menu-list[data-menu="fichier"]') == [0, 41, 224, 144.2]
    assert liste(page, "fichier").evaluate("(l) => l.style.transform") == "scale(1.4)"
    assert prend(page, "quitter") == {"id": "ecran", "value": "quitter"}
    deroule(page, "outils", "petite")
    assert cadre(page, '#petite .fd-menu-list[data-menu="outils"]') == [337, 165, 224, 327.6]
    ferme(page)


def test_un_menu_plus_haut_que_la_fenetre(programmes, fenetre):
    """Un menu de quarante articles, dans une fenêtre qui ne peut pas les montrer : sa liste s'arrête aux neuf dixièmes de
    la hauteur de la fenêtre, à son échelle aussi, et défile. Au clavier, l'article où l'on arrive est toujours en vue :
    Fin mène au dernier, Haut à celui d'avant sans rien faire défiler, Début au premier ; Haut, depuis le premier, revient
    au dernier. Déroulée de nouveau, la liste repart de son début. De grandes lettres font des articles de leur taille
    plus 14 px, pas davantage."""
    i, page, _ = fenetre(programmes["Longues"], largeur=700, hauteur=532)
    expect(titre(page, "liste")).to_be_visible()
    lu = """() => { const l = document.querySelector('#menus .fd-menu-list[data-menu="liste"]'), r = l.getBoundingClientRect(), a = document.activeElement.getBoundingClientRect();
        return { haut: Math.round(r.top), hauteur: Math.round(r.height), defile: l.scrollHeight > l.clientHeight, debut: l.scrollTop === 0, fin: l.scrollTop + l.clientHeight >= l.scrollHeight - 1,
                 entier: a.top >= r.top - 0.5 && a.bottom <= r.bottom + 0.5, place: Math.round(l.scrollTop) }; }"""
    deroule(page, "liste")
    vu = page.evaluate(lu)
    assert vu["haut"] == 41 and vu["hauteur"] == round(532 * 0.9) and vu["defile"] and vu["debut"]
    presse(page, "ArrowDown", ["menus", "a1"])
    assert page.evaluate(lu) == {**vu, "entier": True}
    presse(page, "End", ["menus", "a40"])
    bout = page.evaluate(lu)
    assert bout["entier"] and bout["fin"] and not bout["debut"]
    presse(page, "ArrowUp", ["menus", "a39"])
    assert page.evaluate(lu) == bout
    presse(page, "Home", ["menus", "a1"])
    assert page.evaluate(lu) == {**vu, "entier": True}
    presse(page, "ArrowUp", ["menus", "a40"])
    assert page.evaluate(lu) == bout
    # À mi-chemin : la liste ne défile que de ce qu'il faut.
    presse(page, "Home", ["menus", "a1"])
    for k in range(2, 21):
        presse(page, "ArrowDown", ["menus", f"a{k}"])
    milieu = page.evaluate(lu)
    assert milieu["entier"] and not milieu["debut"] and not milieu["fin"]
    # Refermée, puis déroulée à la souris : de son début.
    presse(page, "End", ["menus", "a40"])
    presse(page, "Escape", ["menus", "liste"])
    referme(page)
    deroule(page, "liste")
    assert page.evaluate(lu)["debut"]
    page.keyboard.press("Escape")
    referme(page)
    # De grandes lettres : 48 px, des articles de 62, à l'échelle de la fenêtre.
    deroule(page, "gros", "grande")
    assert [cadre(page, f'#grande .fd-menu-item[data-article="{a}"]')[3] for a in ("un", "deux")] == [86.8, 86.8]
    assert liste(page, "gros", "grande").evaluate("(l) => l.scrollHeight <= l.clientHeight && [...l.children].every((n) => n.scrollHeight <= n.clientHeight)")
    ferme(page)


def test_sans_l_api_popover(programmes, fenetre):
    """Dans un navigateur qui n'a pas la couche du dessus (l'API Popover, arrivée en 2023 et 2024), la liste se déroule
    dans la boîte de la barre, à la même place, et tout marche de même : la souris, le clavier, l'article choisi."""
    i, page, _ = fenetre(programmes["Barre"], script=SANS_POPOVER + ECOUTE)
    expect(titre(page, "fichier")).to_be_visible()
    assert page.locator("#menus .fd-menu-list").evaluate_all("(l) => l.map((n) => n.classList.contains('inline'))") == [True, True]
    deroule(page, "fichier")
    assert barre_lue(page) == {"titres": [["Fichier", "fichier", True, False, True]] + TITRES[1:], "liste": {"menu": "fichier", "dessus": False, "lignes": FICHIER}}
    assert cadre(page, '#menus .fd-menu-list[data-menu="fichier"]') == [0, 29, 160, 103]
    # Elle recouvre « vu », posé après la barre : c'est elle qu'on voit, et qu'on clique.
    assert cadre(page, "#vu")[1] < 29 + 103 and liste(page, "fichier").evaluate("""(l) => [...l.children].every((n) => { const r = n.getBoundingClientRect();
        return document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === n; })""")
    titre(page, "affichage").hover()
    expect(liste(page, "affichage")).to_be_visible()
    expect(liste(page, "fichier")).to_be_hidden()
    presse(page, "ArrowDown", ["menus", "grand"])
    presse(page, "ArrowDown", ["menus", "petit"])
    with page.expect_request(lambda r: r.method == "POST" and "/set?" in r.url) as demande:
        page.keyboard.press("Enter")
    assert regle_par(demande.value) == {"id": "ecran", "value": "petit"}
    referme(page)
    assert page.evaluate("window.choix") == ["menus : petit"]
    deroule(page, "fichier")
    page.mouse.click(120, 300)
    referme(page)
    ferme(page)


# --- dans l'éditeur ------------------------------------------------------------------------------------------------------------

# Un panneau, pour y poser une barre.
BOITE = {"id": "boite", "kind": "panel", "x": 240, "y": 100, "w": 240, "h": 200, "text": "Boîte"}
# Ce qu'une barre neuve a pour commencer.
NEUVE = [{"id": "menu1", "title": "Menu 1", "items": [{"id": "article1", "title": "Article 1"}]}]
CANEVAS = "Le canevas déroule le menu qu'on règle ici ; un clic sur un titre ou sur un article de la barre choisie le règle."
NOM_REFUSE = "Un nom %s : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »."
DEJA_PRIS = "Dans cette barre, un autre menu ou un autre article porte déjà le nom « %s »."
PLEINE = "Une barre de menus a 200 lignes au plus : ses menus, leurs articles et leurs séparateurs."
ACTIONS = ("vi-menu-add", "vi-menu-article", "vi-menu-rule", "vi-menu-first", "vi-menu-last", "vi-menu-del")


def ouvre(srv, page, modele_=None, nom="Menus", **autre):
    """Ouvre dans l'éditeur la vue d'un projet dont le VI principal est « navigue » : rend son dossier."""
    return dessine_dans(srv, page, modele("écran") if modele_ is None else modele_, nom=nom, vis={"Main": navigue()}, **autre)


def barre_du_canevas(page, nom="menus"):
    """Ce que le canevas montre d'une barre, lu en une fois : ses titres ([texte, déroulé ?, cerné ?]) ; la liste déroulée
    dans sa boîte, ou rien ([texte, ou « — » pour un séparateur, cerné ?]) ; la place de cette liste dans la fenêtre
    dessinée ([gauche, haut, largeur, hauteur]) ; et si elle est devant tout ce qu'elle recouvre."""
    return page.evaluate("""(nom) => { const arbre = %s, barre = arbre.querySelector(`.vd-sheet .vue-item[data-key="${nom}"] > .fd-menu`), f = arbre.querySelector('.vd-sheet').getBoundingClientRect();
        const liste = [...barre.querySelectorAll(':scope > .fd-menu-list')].find((l) => l.classList.contains('open') && l.getClientRects().length > 0) || null;
        const r = liste && liste.getBoundingClientRect();
        const devant = (n) => { const c = n.getBoundingClientRect(), vu = arbre.elementFromPoint(c.left + c.width / 2, c.top + c.height / 2); return vu === n || n.contains(vu) || (n.disabled && vu === liste); };
        return { titres: [...barre.querySelectorAll(':scope > .fd-menu-title')].map((t) => [t.textContent, t.classList.contains('open'), t.classList.contains('picked')]),
                 liste: liste && [...liste.children].map((n) => [n.classList.contains('fd-menu-sep') ? '—' : n.textContent, n.classList.contains('picked')]),
                 place: r && [r.left - f.left, r.top - f.top, r.width, r.height].map((v) => Math.round(v)), devant: liste ? [...liste.children].every(devant) : null }; }""" % ARBRE, nom)


def entrees(page):
    """Les lignes de la liste « Entrée » de la fiche : les menus, numérotés, et leurs lignes, en retrait."""
    return [t.replace("\u00a0", " ") for t in choix_de(page, "vi-menu-at")]


def eteints(page):
    """Les boutons de la fiche d'une barre qui ne servent pas en ce moment."""
    return page.evaluate("""(cles) => cles.filter((c) => document.querySelector(`#inspector [data-key="${c}"]`)?.disabled)""", list(ACTIONS))


def clique_dans(page, localisateur):
    """Clique au milieu de ce que désigne un localisateur du canevas, là où il est : sur le canevas, c'est la boîte de
    l'élément qui reçoit la souris, pas ce qu'elle contient."""
    b = localisateur.bounding_box()
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)


def test_poser_une_barre_de_menus(atelier):
    """La palette a sa barre de menus, sous « Décor ». D'un clic sur sa ligne, elle arrive collée au bord haut de la fenêtre,
    large comme elle, avec un menu et un article pour commencer ; glissée sur un panneau, collée au bord haut de son
    intérieur. Choisie seule, le canevas déroule le menu que sa fiche règle, et le cerne. « Ajouter une barre de menus »,
    au clic droit sur le fond, fait de même. Annuler la retire, rétablir la remet. Le modèle enregistré est au format 6,
    et l'outil n'y trouve rien à redire."""
    srv, page, _ = atelier
    d = ouvre(srv, page, {"format": 5, "window": {"w": 500, "h": 380}, "items": [BOITE, {"id": "vu", "kind": "text", "var": "vu", "x": 20, "y": 60, "w": 200}]})
    ligne_ = page.locator('.vd-pal[data-kind="menu"]')
    assert [ligne_.locator(".pal-name").inner_text(), ligne_.get_attribute("title")] == ["Barre de menus", (
        "Barre de menus : collée à un bord ; le nom de l'article choisi va à une variable de texte")]
    ligne_.click()
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    vu = canevas(page)
    assert vu["places"]["menus1"] == [0, 0, 500, 30] and (vu["choisis"], vu["titre"], vu["sorte"], vu["modifie"]) == (["menus1"], "Barre de menus", "Menus de la fenêtre", True)
    assert barre_du_canevas(page, "menus1") == {"titres": [["Menu 1", True, True]], "liste": [["Article 1", False]], "place": [0, 29, 160, 40], "devant": True}
    assert fiche_lue(page, "vi-menu-count", "vi-menu-at", "vi-menu-title", "vi-menu-id", "vi-menu-dimmed", "vi-dock", "vi-menu-var", "vi-x", "vi-y", "vi-w", "vi-h") == [
        "1 menu, 1 article", "0", "Menu 1", "menu1", "0", "top", "", "0", "0", "500", "30"]
    assert pourquoi(page, "vi-menu-count") == CANEVAS
    assert entrees(page) == ["1. Menu 1", "    Article 1"] and fiche(page, "vi-undocked").count() == 0 and fiche(page, "vi-menu-to").count() == 0
    # Glissée sur le panneau : dedans, collée en haut de son intérieur (238 px de large, sous sa barre de titre).
    page.locator('.vd-pal[data-kind="menu"]').drag_to(page.locator(".vd-sheet"), target_position={"x": 360, "y": 220})
    expect(fiche(page, "vi-id")).to_have_value("menus2")
    assert ou(page)["menus2"] == ["boite", "", 0, 0] and canevas(page)["places"]["menus2"][2:] == [238, 30] and fiche_lue(page, "vi-in", "vi-dock", "vi-w") == ["boite", "top", "238"]
    assert barre_du_canevas(page, "menus1")["liste"] is None                                    # une autre est choisie : la première ne déroule plus rien
    # Supprimée, puis « Ajouter une barre de menus » au clic droit sur le fond : le nom libre, le bord haut de la fenêtre.
    choisit(page, "menus1")
    page.keyboard.press("Delete")
    expect(pose(page, "menus1")).to_have_count(0)
    f = page.locator(".vd-sheet").bounding_box()
    page.mouse.click(f["x"] + 100, f["y"] + 330, button="right")
    page.locator(".menu > .menu-item", has_text="Ajouter une barre de menus").click()
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    assert canevas(page)["places"]["menus1"] == [0, 0, 500, 30]
    page.keyboard.press("Control+z")
    expect(pose(page, "menus1")).to_have_count(0)
    page.keyboard.press("Control+y")
    expect(pose(page, "menus1")).to_have_count(1)
    enregistre(page)
    lu = sur_le_disque(d)
    assert lu["format"] == 6 and [e["id"] for e in lu["items"]] == ["boite", "vu", "menus2", "menus1"]
    assert lu["items"][2] == {"id": "menus2", "kind": "menu", "in": "boite", "x": 0, "y": 0, "w": 238, "h": 30, "design": "soft", "menus": NEUVE}
    assert lu["items"][3] == {"id": "menus1", "kind": "menu", "x": 0, "y": 0, "w": 500, "h": 30, "design": "soft", "menus": NEUVE}
    assert verifie_le_projet(srv, "Menus") == []


def test_regler_les_menus(atelier):
    """La fiche d'une barre de menus règle une entrée à la fois — un menu, un article, un séparateur —, choisie dans la
    liste « Entrée » ou d'un clic sur le canevas, qui déroule son menu et la cerne. Son titre ; son nom, refusé s'il est
    mal fait ou déjà pris dans la barre ; « Grisé ». « Menu », « Article », « Séparateur » ajoutent après elle, sous
    un nom libre ; « Vers le début », « Vers la fin » la déplacent parmi ses voisines ; « Supprimer » la retire — un
    menu, avec ses articles. Un menu sans article est un titre qu'on clique : rien ne se déroule sous lui. Un geste
    s'annule. Une barre a deux cents lignes au plus : au-delà, la fiche refuse d'en ajouter."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    choisit(page, "menus")                                                                   # un clic dans son coin : sur « Fichier »
    expect(fiche(page, "vi-menu-at")).to_have_value("0")
    assert barre_du_canevas(page) == {"titres": [["Fichier", True, True], ["Affichage", False, False], ["Aide", False, False]],
                                      "liste": [["Ouvrir…", False], ["Enregistrer", False], ["—", False], ["Quitter", False]], "place": [0, 29, 160, 103], "devant": True}
    assert entrees(page) == ["1. Fichier", "    Ouvrir…", "    Enregistrer", "    ———", "    Quitter", "2. Affichage", "    grand", "    Petit", "3. Aide"]
    assert fiche_lue(page, "vi-menu-count", "vi-menu-title", "vi-menu-id", "vi-menu-dimmed") == ["3 menus, 5 articles", "Fichier", "fichier", "0"]
    assert eteints(page) == ["vi-menu-first"] and not canevas(page)["modifie"]
    # Un article, par la liste : son menu est déroulé, et c'est lui que le canevas cerne.
    regle(page, "vi-menu-at", "0.1")
    expect(fiche(page, "vi-menu-id")).to_have_value("enregistrer")
    vu = barre_du_canevas(page)
    assert fiche_lue(page, "vi-menu-title", "vi-menu-dimmed") == ["Enregistrer", "1"] and vu["liste"][1] == ["Enregistrer", True] and vu["titres"][0] == ["Fichier", True, False]
    fiche_refaite(page, lambda: regle(page, "vi-menu-title", "Enregistrer sous…"))
    assert barre_du_canevas(page)["liste"][1] == ["Enregistrer sous…", True]
    for nom, refus in (("é1", NOM_REFUSE % "d'article"), ("filaire2", NOM_REFUSE % "d'article"), ("2e", NOM_REFUSE % "d'article"), ("ouvrir", DEJA_PRIS % "ouvrir"), ("fichier", DEJA_PRIS % "fichier")):
        fiche_refaite(page, lambda: regle(page, "vi-menu-id", nom))
        expect(page.locator(".toast.error").last).to_have_text(refus)
        expect(fiche(page, "vi-menu-id")).to_have_value("enregistrer")
    fiche_refaite(page, lambda: regle(page, "vi-menu-id", "sous"))
    fiche_refaite(page, lambda: regle(page, "vi-menu-dimmed", "0"))
    assert fiche_lue(page, "vi-menu-at", "vi-menu-title", "vi-menu-id", "vi-menu-dimmed") == ["0.1", "Enregistrer sous…", "sous", "0"]
    # Un titre vidé : l'article porte son nom.
    fiche_refaite(page, lambda: regle(page, "vi-menu-title", "  "))
    assert barre_du_canevas(page)["liste"][1] == ["sous", True]
    fiche_refaite(page, lambda: regle(page, "vi-menu-title", "Enregistrer sous…"))
    # Un séparateur n'a ni titre ni nom.
    regle(page, "vi-menu-at", "0.2")
    expect(fiche(page, "vi-menu-sep")).to_have_text("Un trait entre deux articles")
    assert fiche(page, "vi-menu-title").count() == 0 and fiche(page, "vi-menu-id").count() == 0 and barre_du_canevas(page)["liste"][2] == ["—", True]
    # « Article », « Séparateur » : après la ligne qu'on règle. « Menu » : après le menu qu'on règle.
    fiche(page, "vi-menu-article").click()
    expect(fiche(page, "vi-menu-id")).to_have_value("article1")
    assert fiche_lue(page, "vi-menu-at", "vi-menu-title") == ["0.3", "Article 1"]
    fiche(page, "vi-menu-rule").click()
    expect(fiche(page, "vi-menu-at")).to_have_value("0.4")
    fiche(page, "vi-menu-add").click()
    expect(fiche(page, "vi-menu-id")).to_have_value("menu1")
    assert fiche_lue(page, "vi-menu-at", "vi-menu-title") == ["1", "Menu 1"]
    assert entrees(page) == ["1. Fichier", "    Ouvrir…", "    Enregistrer sous…", "    ———", "    Article 1", "    ———", "    Quitter", "2. Menu 1", "3. Affichage", "    grand", "    Petit", "4. Aide"]
    # Sans article, un menu est un titre qu'on clique : rien n'est déroulé sous lui.
    assert barre_du_canevas(page) == {"titres": [["Fichier", False, False], ["Menu 1", False, True], ["Affichage", False, False], ["Aide", False, False]], "liste": None, "place": None, "devant": None}
    fiche(page, "vi-menu-article").click()
    expect(fiche(page, "vi-menu-id")).to_have_value("article2")
    assert fiche_lue(page, "vi-menu-at")[0] == "1.0" and eteints(page) == ["vi-menu-first", "vi-menu-last"]          # seule dans son menu : rien à déplacer
    assert barre_du_canevas(page)["liste"] == [["Article 2", True]]
    # Déplacer un menu parmi les menus.
    regle(page, "vi-menu-at", "1")
    expect(fiche(page, "vi-menu-id")).to_have_value("menu1")
    fiche(page, "vi-menu-last").click()
    expect(fiche(page, "vi-menu-at")).to_have_value("2")
    fiche(page, "vi-menu-last").click()
    expect(fiche(page, "vi-menu-at")).to_have_value("3")
    assert eteints(page) == ["vi-menu-last"]
    fiche(page, "vi-menu-first").click()
    expect(fiche(page, "vi-menu-at")).to_have_value("2")
    assert [t[0] for t in barre_du_canevas(page)["titres"]] == ["Fichier", "Affichage", "Menu 1", "Aide"]
    # Sur le canevas : un clic sur un titre règle son menu, un clic sur une ligne de sa liste déroulée la règle.
    clique_dans(page, pose(page, "menus").locator(".fd-menu-title", has_text="Affichage"))
    expect(fiche(page, "vi-menu-id")).to_have_value("affichage")
    clique_dans(page, pose(page, "menus").locator(".fd-menu-list.open .fd-menu-item", has_text="Petit"))
    expect(fiche(page, "vi-menu-id")).to_have_value("petit")
    assert fiche_lue(page, "vi-menu-at") == ["1.1"] and barre_du_canevas(page)["liste"] == [["grand", False], ["Petit", True]]
    # Supprimer une ligne : la fiche règle sa voisine. Supprimer un menu l'emporte avec ses articles.
    fiche(page, "vi-menu-del").click()
    expect(fiche(page, "vi-menu-id")).to_have_value("grand")
    regle(page, "vi-menu-at", "2")
    expect(fiche(page, "vi-menu-id")).to_have_value("menu1")
    fiche(page, "vi-menu-del").click()
    expect(fiche(page, "vi-menu-id")).to_have_value("aide")
    apres = ["1. Fichier", "    Ouvrir…", "    Enregistrer sous…", "    ———", "    Article 1", "    ———", "    Quitter", "2. Affichage", "    grand", "3. Aide"]
    assert entrees(page) == apres and fiche_lue(page, "vi-menu-count") == ["3 menus, 5 articles"]
    # Annuler remet le menu supprimé ; rétablir le retire.
    page.keyboard.press("Control+z")
    expect(pose(page, "menus").locator(".fd-menu-title")).to_have_text(["Fichier", "Affichage", "Menu 1", "Aide"])
    page.keyboard.press("Control+y")
    expect(pose(page, "menus").locator(".fd-menu-title")).to_have_text(["Fichier", "Affichage", "Aide"])
    enregistre(page)
    assert sur_le_disque(d)["items"][0]["menus"] == [
        {"id": "fichier", "title": "Fichier", "items": [{"id": "ouvrir", "title": "Ouvrir…"}, {"id": "sous", "title": "Enregistrer sous…"}, {"sep": True}, {"id": "article1", "title": "Article 1"},
                                                        {"sep": True}, {"id": "quitter", "title": "Quitter"}]},
        {"id": "affichage", "title": "Affichage", "items": [{"id": "grand"}]}, {"id": "aide", "title": "Aide"}]
    assert verifie_le_projet(srv, "Menus") == []
    # Le nom d'un menu : la même règle, dite pour un menu.
    regle(page, "vi-menu-at", "1")
    expect(fiche(page, "vi-menu-id")).to_have_value("affichage")
    fiche_refaite(page, lambda: regle(page, "vi-menu-id", "mes menus"))
    expect(page.locator(".toast.error").last).to_have_text(NOM_REFUSE % "de menu")
    expect(fiche(page, "vi-menu-id")).to_have_value("affichage")
    # Deux cents lignes : un menu et ses 199 articles. Rien ne s'ajoute plus, et rien n'a changé.
    ouvre(srv, page, modele(elements=barre([{"id": "m", "items": [{"id": f"a{k}"} for k in range(199)]}])), nom="Pleine")
    choisit(page, "menus")
    expect(fiche(page, "vi-menu-id")).to_have_value("m")
    for cle in ("vi-menu-article", "vi-menu-rule", "vi-menu-add"):
        fiche(page, cle).click()
        expect(page.locator(".toast.error").last).to_have_text(PLEINE)
    assert fiche_lue(page, "vi-menu-count") == ["1 menu, 199 articles"] and not canevas(page)["modifie"]


DECOLLEE = "Elle garde la place et la taille qu'on lui a données, et ne suit plus la taille de ce qui la tient."


def place_de(page, nom="menus"):
    """La place et la taille d'une barre sur le canevas, comptées du coin de ce qui la tient."""
    return canevas(page)["places"][nom]


def collee(page):
    """La fiche dit-elle que la barre choisie est collée à son bord ? Décollée, elle le dit et offre de la recoller."""
    return fiche(page, "vi-undocked").count() == 0 and fiche(page, "vi-redock").count() == 0


def regle_la_vue(page, cle, valeur):
    """Règle un champ de la fiche de la vue : rien n'est choisi."""
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    fiche_refaite(page, lambda: regle(page, cle, valeur))


def test_coller_la_barre_a_un_bord(atelier):
    """« Bord », dans la fiche d'une barre de menus, la colle à un bord de ce qui la tient — la fenêtre, ou l'intérieur
    d'un conteneur : elle en prend toute la longueur, couchée en haut ou en bas, debout sur un côté, et le canevas déroule
    ses menus vers l'intérieur. D'un bord à celui d'en face, elle garde l'épaisseur qu'on lui a donnée. Collée, elle suit
    ce qui la tient quand sa taille change — la fenêtre, un panneau, son titre, sa bordure —, et la taille de ses
    lettres ; mise dans un conteneur, ou sortie sur la fenêtre, elle se colle au même bord de là où elle arrive. Déplacée
    ou rallongée là où elle est, elle n'est plus collée : la fiche le dit, et offre de la recoller."""
    srv, page, _ = atelier
    d = ouvre(srv, page, modele("écran", elements=ELEMENTS + [BOITE]))
    choisit(page, "menus")
    expect(fiche(page, "vi-menu-at")).to_have_value("0")
    assert collee(page) and fiche_lue(page, "vi-dock") == ["top"] and choix_de(page, "vi-dock") == ["En haut", "En bas", "À gauche", "À droite"]
    # Les quatre bords : la place de la barre, et celle de la liste que le canevas déroule vers l'intérieur.
    for bord, place, liste_ in (("bottom", [0, 350, 500, 30], [0, 248, 160, 103]), ("left", [0, 0, 160, 380], [159, 0, 160, 103]),
                                ("right", [340, 0, 160, 380], [181, 0, 160, 103]), ("top", [0, 0, 500, 30], [0, 29, 160, 103])):
        fiche_refaite(page, lambda: regle(page, "vi-dock", bord))
        vu = barre_du_canevas(page)
        assert (place_de(page), vu["place"], vu["devant"], collee(page)) == (place, liste_, True, True), bord
        assert fiche_lue(page, "vi-dock", "vi-x", "vi-y", "vi-w", "vi-h") == [bord] + [str(v) for v in place]
    # Son épaisseur se règle sans la décoller ; elle la garde d'un bord à celui d'en face, pas d'un bord couché à un bord debout.
    fiche_refaite(page, lambda: regle(page, "vi-h", 44))
    assert place_de(page) == [0, 0, 500, 44] and collee(page)
    fiche_refaite(page, lambda: regle(page, "vi-dock", "bottom"))
    assert place_de(page) == [0, 336, 500, 44]
    fiche_refaite(page, lambda: regle(page, "vi-dock", "left"))
    assert place_de(page) == [0, 0, 160, 380]
    fiche_refaite(page, lambda: regle(page, "vi-w", 120))
    fiche_refaite(page, lambda: regle(page, "vi-dock", "right"))
    assert place_de(page) == [380, 0, 120, 380] and collee(page)
    fiche_refaite(page, lambda: regle(page, "vi-dock", "bottom"))
    assert place_de(page) == [0, 350, 500, 30]
    # La fenêtre change de taille : la barre collée en bas en reprend la largeur, et suit son bord.
    regle_la_vue(page, "vw-w", 620)
    assert place_de(page) == [0, 350, 620, 30]
    regle_la_vue(page, "vw-h", 300)
    assert place_de(page) == [0, 270, 620, 30]
    regle_la_vue(page, "vw-w", 500)
    regle_la_vue(page, "vw-h", 380)
    assert place_de(page) == [0, 350, 500, 30]
    # Mise dans le panneau depuis sa fiche : collée en bas de son intérieur (238 × 170, sous sa barre de titre).
    choisit(page, "menus")
    fiche_refaite(page, lambda: regle(page, "vi-in", "boite"))
    assert ou(page)["menus"] == ["boite", "", 0, 140] and place_de(page) == [0, 140, 238, 30] and collee(page)
    # Le panneau s'élargit, perd son titre, épaissit sa bordure : la barre suit son intérieur.
    choisit(page, "boite")
    fiche_refaite(page, lambda: regle(page, "vi-w", 300))
    assert place_de(page) == [0, 140, 298, 30]
    fiche_refaite(page, lambda: regle(page, "vi-text", ""))
    assert place_de(page) == [0, 168, 298, 30]
    fiche_refaite(page, lambda: regle(page, "vi-borderWidth", 4))
    assert place_de(page) == [0, 162, 292, 30]
    # Ses lettres grandissent : son épaisseur d'office les suit (leur taille plus 16), et revient avec elles.
    choisit(page, "menus")
    fiche_refaite(page, lambda: regle(page, "vi-size", 24))
    assert place_de(page) == [0, 152, 292, 40] and collee(page)
    fiche_refaite(page, lambda: regle(page, "vi-size", ""))
    assert place_de(page) == [0, 162, 292, 30]
    # Sortie sur la fenêtre : collée en bas de la fenêtre. Glissée de nouveau sur le panneau : en bas de son intérieur.
    fiche_refaite(page, lambda: regle(page, "vi-in", ""))
    assert ou(page)["menus"] == ["", "", 0, 350] and place_de(page) == [0, 350, 500, 30] and collee(page)
    fiche_refaite(page, lambda: tire(page, "menus", (330, 200)))
    assert ou(page)["menus"] == ["boite", "", 0, 162] and place_de(page) == [0, 162, 292, 30] and collee(page)
    # Glissée là où elle est, elle se décolle : elle garde sa place et sa taille, la fiche le dit, et le panneau ne l'emmène plus.
    fiche_refaite(page, lambda: tire(page, "menus", (330, 240)))
    assert not collee(page) and fiche(page, "vi-undocked").inner_text() == "Décollée de son bord" and pourquoi(page, "vi-undocked") == DECOLLEE
    assert fiche(page, "vi-redock").inner_text() == "La recoller à son bord"
    glissee = place_de(page)
    assert glissee[2:] == [292, 30] and glissee[1] < 162
    choisit(page, "boite")
    fiche_refaite(page, lambda: regle(page, "vi-w", 260))
    assert place_de(page) == glissee
    # « La recoller à son bord » : en bas de l'intérieur du panneau, tel qu'il est à présent.
    choisit(page, "menus")
    fiche_refaite(page, lambda: fiche(page, "vi-redock").click())
    assert place_de(page) == [0, 162, 252, 30] and collee(page)
    # Par sa fiche aussi : une place ou une longueur qu'on lui donne la décolle ; annuler la recolle.
    fiche_refaite(page, lambda: regle(page, "vi-y", 20))
    assert place_de(page) == [0, 20, 252, 30] and not collee(page)
    fiche_refaite(page, lambda: page.keyboard.press("Control+z"))
    assert place_de(page) == [0, 162, 252, 30] and collee(page)
    fiche_refaite(page, lambda: regle(page, "vi-w", 100))
    assert place_de(page) == [0, 162, 100, 30] and not collee(page)
    fiche_refaite(page, lambda: fiche(page, "vi-redock").click())
    enregistre(page)
    lu = {e["id"]: e for e in sur_le_disque(d)["items"]}
    assert lu["menus"] == {"id": "menus", "kind": "menu", "var": "écran", "in": "boite", "x": 0, "y": 162, "w": 252, "h": 30, "dock": "bottom", "menus": MENUS}
    assert verifie_le_projet(srv, "Menus") == []


SANS_VARIABLE = ("Une variable de texte du VI principal, ou une variable globale : elle reçoit le nom de l'article qu'on choisit. Il la faut en commande. "
                 "Le diagramme y lit ce nom, puis la vide pour attendre le choix suivant ; ou une structure d'événements reçoit chaque choix.")
RECOIT = ("Elle reçoit le nom de l'article qu'on choisit%s. "
          "Le diagramme y lit ce nom, puis la vide pour attendre le choix suivant ; ou une structure d'événements reçoit chaque choix.")
INDICATEUR = "La barre ne peut pas la régler, et le projet ne se construit pas : faites-en une commande."
# Un afficheur de texte qui montre la variable locale « page » : elle est un indicateur dans la vue.
MONTREE = {"id": "lue", "kind": "text", "var": "page", "role": "indicator", "x": 20, "y": 200, "w": 200}
# Trois barres dont la variable est écrite à la main, et ne peut pas recevoir l'article choisi.
REFUSEES = [{"id": nom, "kind": "menu", "var": variable, "x": 0, "y": 40 * k, "w": 500, "h": 30, "menus": [{"id": "m", "title": "M"}]}
            for k, (nom, variable) in enumerate((("a", "ailleurs"), ("b", "vu"), ("c", "demande")))]
CHOISI_DANS = LA_VUE + " : l'article choisi dans la barre de menus « %s » (« var » : « %s ») : "
LIEZ = "« %s » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. Liez-la en commande (un élément qui la règle, ou « vars »)."


def test_la_variable_de_l_article_choisi(atelier):
    """« Variable », dans la fiche d'une barre de menus — elle reçoit l'article choisi — : les variables de texte qui sont des
    commandes, ou peuvent l'être — une entrée du VI principal, une variable locale, une variable globale —, avec leur
    type et leur portée ; ni une sortie, ni un nombre. La fiche dit ce qu'elle reçoit. Une variable locale ou globale
    dont la vue ne dit pas encore le rôle devient une commande (« vars ») ; celle qu'un élément montre en indicateur le
    reste : la fiche le dit, l'outil refuse le projet, et « Rôle » en fait une commande. Une variable écrite à la
    main dans le modèle, et qui ne convient pas, est nommée telle quelle dans la liste, avec ce qui ne va pas."""
    srv, page, _ = atelier
    d = ouvre(srv, page, modele())
    choisit(page, "menus")
    expect(fiche(page, "vi-menu-at")).to_have_value("0")
    assert fiche_lue(page, "vi-menu-var") == [""] and choix_de(page, "vi-menu-var") == ["(aucune)", "écran — abc, entrée", "page — abc, locale"]
    assert aide_de(page, "vi-menu-var") == SANS_VARIABLE and fiche(page, "vi-menu-idle").count() == 0 and fiche(page, "vi-menu-role").count() == 0
    # Une entrée du VI principal : une commande d'office. La fiche dit ce qu'elle reçoit pour l'entrée qu'on règle.
    fiche_refaite(page, lambda: regle(page, "vi-menu-var", "ecran"))
    assert fiche_lue(page, "vi-menu-var") == ["ecran"] and aide_de(page, "vi-menu-var") == RECOIT % "" and fiche(page, "vi-menu-idle").count() == 0
    regle(page, "vi-menu-at", "0.0")
    expect(fiche(page, "vi-menu-id")).to_have_value("ouvrir")
    assert aide_de(page, "vi-menu-var") == RECOIT % " : « ouvrir » pour celui-ci"
    regle(page, "vi-menu-at", "2")                                                              # un menu sans article en est un
    expect(fiche(page, "vi-menu-id")).to_have_value("aide")
    assert aide_de(page, "vi-menu-var") == RECOIT % " : « aide » pour celui-ci"
    enregistre(page)
    assert sur_le_disque(d)["items"][0]["var"] == "ecran" and "vars" not in sur_le_disque(d) and verifie_le_projet(srv, "Menus") == []
    # Une variable locale dont la vue ne dit pas le rôle : la lier à la barre en fait une commande.
    fiche_refaite(page, lambda: regle(page, "vi-menu-var", "page"))
    assert fiche_lue(page, "vi-menu-var") == ["page"] and fiche(page, "vi-menu-idle").count() == 0
    enregistre(page)
    assert sur_le_disque(d)["items"][0]["var"] == "page" and sur_le_disque(d)["vars"] == [{"var": "page", "role": "control"}] and verifie_le_projet(srv, "Menus") == []
    # Sans variable : seul le script de la vue entend les choix.
    fiche_refaite(page, lambda: regle(page, "vi-menu-var", ""))
    assert aide_de(page, "vi-menu-var") == SANS_VARIABLE
    enregistre(page)
    assert "var" not in sur_le_disque(d)["items"][0] and verifie_le_projet(srv, "Menus") == []
    # Une variable locale qu'un élément montre en indicateur : la barre ne la réglerait pas.
    d = ouvre(srv, page, modele("page", elements=ELEMENTS + [MONTREE]), nom="Indicateur")
    choisit(page, "menus")
    expect(fiche(page, "vi-menu-var")).to_have_value("page")
    assert fiche_lue(page, "vi-menu-idle", "vi-menu-role") == ["« page » est un indicateur", "indicator"] and pourquoi(page, "vi-menu-idle") == INDICATEUR
    assert choix_de(page, "vi-menu-role") == ["Indicateur", "Commande"]
    assert aide_de(page, "vi-menu-role") == "Indicateur : seul le diagramme l'écrit. Commande : la fenêtre la règle aussi. Une variable locale a le même rôle dans toute la vue."
    assert verifie_le_projet(srv, "Indicateur") == [["error", CHOISI_DANS % ("menus", "page") + LIEZ % "page"]]
    fiche_refaite(page, lambda: regle(page, "vi-menu-role", "control"))
    assert fiche(page, "vi-menu-idle").count() == 0 and fiche(page, "vi-menu-role").count() == 0 and fiche_lue(page, "vi-menu-var") == ["page"]
    enregistre(page)
    assert {e["id"]: e.get("role") for e in sur_le_disque(d)["items"]}["lue"] == "control" and verifie_le_projet(srv, "Indicateur") == []
    # Écrites à la main : une variable qu'on n'a pas, une sortie, un nombre. La liste les nomme, l'outil dit pourquoi.
    ouvre(srv, page, modele(elements=REFUSEES + ELEMENTS[1:]), nom="Refusees")
    for nom, variable, dit in (("a", "ailleurs", "absente du VI principal"), ("b", "vu", "un indicateur"), ("c", "demande", "pas un texte")):
        choisit(page, nom)
        expect(fiche(page, "vi-menu-var")).to_have_value(variable)
        assert choix_de(page, "vi-menu-var") == ["(aucune)", "écran — abc, entrée", "page — abc, locale", f"« {variable} » ({dit})"], nom
        assert fiche(page, "vi-menu-idle").count() == 0 and fiche(page, "vi-menu-role").count() == 0
    assert verifie_le_projet(srv, "Refusees") == [
        ["error", CHOISI_DANS % ("a", "ailleurs") + "le VI principal « Main » n'a pas de variable « ailleurs » (ni de ce nom, ni de cet identifiant)."],
        ["error", CHOISI_DANS % ("b", "vu") + "« vu » est un indicateur, que le diagramme écrit : la fenêtre n'y écrirait pas l'article choisi. Il faut une commande."],
        ["error", CHOISI_DANS % ("c", "demande") + "« demande » (entier (I32)) ne reçoit pas le nom d'un article. Il faut un texte."]]
    # Une variable globale du projet, un texte : liée à la barre, elle devient une commande de la vue.
    d = vue(globales(projet(srv.workspace, {"Main": navigue()}, nom="Globales"), [{"id": "g1", "name": "choix", "type": "string", "default": ""},
                                                                                   {"id": "g2", "name": "seuil", "type": "i32", "default": 0}]), modele("ailleurs"), {})
    page.reload()
    page.wait_for_selector(".tab.active")
    ouvre_la_vue(page, "Globales")
    choisit(page, "menus")
    expect(fiche(page, "vi-menu-var")).to_have_value("ailleurs")
    assert choix_de(page, "vi-menu-var") == ["(aucune)", "écran — abc, entrée", "page — abc, locale", "choix — abc, globale", "« ailleurs » (absente du VI principal et des variables globales)"]
    fiche_refaite(page, lambda: regle(page, "vi-menu-var", "g1"))
    assert choix_de(page, "vi-menu-var")[-1] == "choix — abc, globale" and fiche(page, "vi-menu-idle").count() == 0
    enregistre(page)
    assert sur_le_disque(d)["items"][0]["var"] == "g1" and sur_le_disque(d)["vars"] == [{"var": "g1", "role": "control"}] and verifie_le_projet(srv, "Globales") == []


MENE = ["(nulle part)", "L'écran suivant", "L'écran précédent", "« Accueil »", "« Mesures »", "« reglages »", "Fermer sa fenêtre"]
MENE_A = ("Choisi, il mène en plus à cet écran, ouvre cette fenêtre ou ferme la sienne, et la variable de la barre reçoit son nom comme pour tout article. Comme un bouton d'écran, il est "
          "grisé quand il ne mène nulle part : « L'écran suivant », sur le dernier.")


def test_dire_ou_mene_un_article(atelier):
    """Dans une vue qui a des écrans, la fiche d'un article — ou d'un menu sans article — dit où il mène (« Mène à ») :
    nulle part, à l'écran suivant, au précédent, à un écran de la vue, ou à la fermeture de sa fenêtre. Un menu qui se
    déroule ne mène nulle part : sa fiche n'a pas ce champ. Renommer un écran renomme ce qui y mène ; le supprimer laisse
    l'article mener à un écran que la vue n'a plus : la fiche le dit, la vérification du projet aussi. Une barre neuve est
    sur tous les écrans, et la fiche peut la mettre sur un seul. Dans une vue sans écrans ni autre fenêtre, un article ne
    peut que fermer la sienne : un « Quitter » (les fenêtres : tests/test_ui_fenetres_editeur.py)."""
    srv, page, _ = atelier
    d = ouvre(srv, page, modele("écran", elements=A_ECRANS, screens=ECRANS), nom="Ecrans")
    choisit(page, "menus")
    expect(fiche(page, "vi-menu-id")).to_have_value("aller")
    assert fiche(page, "vi-menu-to").count() == 0                                             # un menu qui se déroule
    regle(page, "vi-menu-at", "0.0")
    expect(fiche(page, "vi-menu-id")).to_have_value("debut")
    assert fiche_lue(page, "vi-menu-to") == ["accueil"] and choix_de(page, "vi-menu-to") == MENE and aide_de(page, "vi-menu-to") == MENE_A
    regle(page, "vi-menu-at", "0.1")
    expect(fiche(page, "vi-menu-id")).to_have_value("suite")
    assert fiche_lue(page, "vi-menu-to") == ["+1"]
    regle(page, "vi-menu-at", "0.3")                                                          # un séparateur ne mène nulle part
    expect(fiche(page, "vi-menu-sep")).to_be_visible()
    assert fiche(page, "vi-menu-to").count() == 0
    regle(page, "vi-menu-at", "1")                                                            # un menu sans article mène comme un article
    expect(fiche(page, "vi-menu-id")).to_have_value("fin")
    assert fiche_lue(page, "vi-menu-to") == ["reglages"]
    # Le régler, le retirer.
    fiche_refaite(page, lambda: regle(page, "vi-menu-to", "mesures"))
    regle(page, "vi-menu-at", "0.2")
    expect(fiche(page, "vi-menu-id")).to_have_value("retour")
    fiche_refaite(page, lambda: regle(page, "vi-menu-to", ""))
    assert fiche_lue(page, "vi-menu-to") == [""]
    enregistre(page)
    lus = sur_le_disque(d)["items"][0]["menus"]
    assert lus[1] == {"id": "fin", "title": "Réglages", "to": "mesures"} and lus[0]["items"][2] == {"id": "retour", "title": "Précédent"}
    # La barre est sur tous les écrans ; sa fiche la met sur un seul, et l'en sort.
    assert fiche_lue(page, "vi-screen") == [""]
    dessine_l_ecran(page, "mesures")
    expect(pose(page, "menus")).to_have_count(1)
    assert canevas(page)["choisis"] == ["menus"]
    regle(page, "vi-screen", "reglages")
    expect(pose(page, "menus")).to_have_count(0)
    dessine_l_ecran(page, "reglages")
    choisit(page, "menus")
    regle(page, "vi-screen", "")
    expect(fiche(page, "vi-screen")).to_have_value("")
    # Une barre neuve, posée pendant qu'on dessine un écran : sur tous, elle aussi.
    page.locator('.vd-pal[data-kind="menu"]').click()
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    assert fiche_lue(page, "vi-screen") == [""]
    page.keyboard.press("Delete")
    expect(pose(page, "menus1")).to_have_count(0)
    # Renommer l'écran « mesures » : ce qui y mène suit — un menu sans article, un article, même grisé.
    dessine_l_ecran(page, "mesures")
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-title")).to_have_text("IHM")
    regle(page, "vw-screen-id", "releves")
    expect(page.locator('.vd-screen[data-screen="releves"]')).to_have_attribute("aria-selected", "true")
    enregistre(page)
    lus = sur_le_disque(d)["items"][0]
    assert lus["menus"][1]["to"] == "releves" and lus["menus"][0]["items"][4] == {"id": "interdit", "title": "Mesures", "dimmed": True, "to": "releves"} and "screen" not in lus
    assert verifie_le_projet(srv, "Ecrans") == []
    # Supprimer cet écran : ce qui y menait mène à un écran que la vue n'a plus.
    fiche(page, "vw-screen-del").click()
    expect(page.locator('.vd-screen[data-screen="releves"]')).to_have_count(0)
    choisit(page, "menus")
    regle(page, "vi-menu-at", "1")
    expect(fiche(page, "vi-menu-id")).to_have_value("fin")
    assert fiche_lue(page, "vi-menu-to") == ["releves"] and choix_de(page, "vi-menu-to") == MENE[:4] + ["« reglages »", "Fermer sa fenêtre", "« releves » (pas un écran de la vue)"]
    enregistre(page)
    assert verifie_le_projet(srv, "Ecrans") == [["warning", LA_VUE + f" : l'article « {nom} » de la barre de menus « menus » mène à « releves », un écran que la vue n'a pas : "
                                                 "il est grisé, et ne se choisit pas."] for nom in ("interdit", "fin")]
    # Une vue sans écrans : il ne lui reste que sa fenêtre à fermer.
    d = ouvre(srv, page, modele("écran"), nom="Sans")
    choisit(page, "menus")
    regle(page, "vi-menu-at", "0.0")
    expect(fiche(page, "vi-menu-id")).to_have_value("ouvrir")
    assert fiche_lue(page, "vi-menu-to") == [""] and choix_de(page, "vi-menu-to") == ["(nulle part)", "Fermer sa fenêtre"]
    fiche_refaite(page, lambda: regle(page, "vi-menu-to", "!close"))
    enregistre(page)
    lu = sur_le_disque(d)
    assert lu["format"] == 12 and lu["items"][0]["menus"][0]["items"][0]["to"] == "!close" and verifie_le_projet(srv, "Sans") == []


# Une commande de plus, et la barre dessinée en dernier : sans rang, la touche Tab y arrive après les autres.
NOMBRE = {"id": "nombre", "kind": "field", "var": "demande", "x": 20, "y": 200}


def test_une_barre_est_un_element_comme_un_autre(atelier):
    """Une barre de menus est un élément du canevas comme un autre. Renommée, sa fiche règle toujours la même entrée.
    Dupliquée, sa copie a les mêmes menus, sous un nom libre, décalée : elle n'est donc plus collée, et « Bord » la colle
    où l'on veut. Le menu du clic droit lui ajoute un menu, ou un article au menu qu'on règle. Elle prend le clavier par
    ses titres : « Tabulation » lui donne un rang, que la fenêtre suit. Supprimée, Ctrl+Z la rend avec ses menus."""
    srv, page, _ = atelier
    d = ouvre(srv, page, modele("écran", elements=ELEMENTS[1:] + [NOMBRE, ELEMENTS[0]]))
    choisit(page, "menus")
    regle(page, "vi-menu-at", "1.1")
    expect(fiche(page, "vi-menu-id")).to_have_value("petit")
    # Renommée : la fiche règle toujours « Petit », et le canevas déroule toujours son menu.
    fiche_refaite(page, lambda: regle(page, "vi-id", "barre"))
    assert fiche_lue(page, "vi-id", "vi-menu-at", "vi-menu-id") == ["barre", "1.1", "petit"] and barre_du_canevas(page, "barre")["liste"] == [["grand", False], ["Petit", True]]
    # Dupliquée : la copie est choisie, décalée, et n'est plus collée ; « Bord » la colle en bas.
    fiche(page, "vi-dup").click()
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    assert place_de(page, "menus1") == [20, 20, 500, 30] and not collee(page) and fiche_lue(page, "vi-menu-at", "vi-menu-id", "vi-menu-var") == ["0", "fichier", "ecran"]
    fiche_refaite(page, lambda: regle(page, "vi-dock", "bottom"))
    assert place_de(page, "menus1") == [0, 350, 500, 30] and collee(page)
    # Au clic droit sur la barre : « Ajouter un menu », après celui qu'on règle ; « Ajouter un article », à la fin du sien.
    pose(page, "menus1").click(button="right", position={"x": 4, "y": 4})
    assert page.locator('.menu [data-key^="vc-menu-"]').all_inner_texts() == ["Ajouter un menu", "Ajouter un article"]
    page.locator('.menu [data-key="vc-menu-add"]').click()
    expect(fiche(page, "vi-menu-id")).to_have_value("menu1")
    assert fiche_lue(page, "vi-menu-at") == ["1"] and [t[0] for t in barre_du_canevas(page, "menus1")["titres"]] == ["Fichier", "Menu 1", "Affichage", "Aide"]
    pose(page, "menus1").click(button="right", position={"x": 4, "y": 4})
    page.locator('.menu [data-key="vc-menu-article"]').click()
    expect(fiche(page, "vi-menu-id")).to_have_value("article1")
    assert fiche_lue(page, "vi-menu-at") == ["1.0"] and barre_du_canevas(page, "menus1")["liste"] == [["Article 1", True]]
    # La copie a ses menus à elle : ceux de son modèle n'ont pas changé.
    assert [t[0] for t in barre_du_canevas(page, "barre")["titres"]] == ["Fichier", "Affichage", "Aide"]
    # Supprimée, puis rendue par Ctrl+Z, avec ses menus.
    page.keyboard.press("Delete")
    expect(pose(page, "menus1")).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(pose(page, "menus1").locator(".fd-menu-title")).to_have_text(["Fichier", "Menu 1", "Affichage", "Aide"])
    page.keyboard.press("Control+y")
    expect(pose(page, "menus1")).to_have_count(0)
    # L'ordre de tabulation : sans rang, la barre, dessinée en dernier, vient après les commandes.
    assert ordre_de_tab(srv, page) == ["arret", "nombre", "barre"]
    bouton = page.locator('.vd-bar [data-key="vd-tab-order"]')
    bouton.click()
    expect(bouton).to_have_attribute("aria-pressed", "true")
    assert rangs(page) == {"arret": "·", "nombre": "·", "barre": "·"}
    pose(page, "barre").click(position={"x": 4, "y": 4})
    assert rangs(page) == {"arret": "·", "nombre": "·", "barre": "1"}
    page.keyboard.press("Escape")
    expect(bouton).to_have_attribute("aria-pressed", "false")
    enregistre(page)
    assert rangs_du_modele(d) == {"barre": 1} and ordre_de_tab(srv, page) == ["barre", "arret", "nombre"]
    choisit(page, "barre")
    assert fiche_lue(page, "vi-tab") == ["1"]
    lu = sur_le_disque(d)["items"][-1]
    assert lu == {"id": "barre", "kind": "menu", "var": "écran", "x": 0, "y": 0, "w": 500, "h": 30, "tab": 1, "menus": MENUS}
    assert verifie_le_projet(srv, "Menus") == []


# --- l'aperçu, la page reprise à la main ---------------------------------------------------------------------------------------------

def test_l_apercu_d_une_vue_a_barre_de_menus(atelier):
    """« Aperçu » joue la vue sans compiler : la barre est là, ses menus se déroulent au-dessus de tout, et l'article
    choisi arrive au programme simulé — sa variable le montre dans le panneau, le journal le note, à chaque choix, même
    deux fois le même. Le script de la vue l'entend aussi (« filaire-menu »). Dans une vue à écrans, un article qui mène
    à un écran y mène."""
    srv, page, _ = atelier
    ouvre(srv, page)
    vue = apercu(page)
    expect(titre(vue, "fichier")).to_be_visible()
    vue.evaluate(ECOUTE)
    assert barre_lue(vue) == {"titres": TITRES, "liste": None} and ligne(page, "écran").locator("output").inner_text() == ""
    deroule(vue, "fichier")
    assert barre_lue(vue)["liste"] == {"menu": "fichier", "dessus": True, "lignes": FICHIER}
    article(vue, "ouvrir").click()
    expect(ligne(page, "écran").locator("output")).to_have_text("ouvrir")
    referme(vue)
    assert journal(page) == [["info", "La page s'est présentée au programme."], ["info", "« écran » ← ouvrir"]]
    deroule(vue, "fichier")
    article(vue, "ouvrir").click()
    expect(page.locator(".vp-log li").last).to_have_text("« écran » ← ouvrir  (2 réglages)")
    titre(vue, "aide").click()                                                                # un menu sans article
    expect(ligne(page, "écran").locator("output")).to_have_text("aide")
    assert vue.evaluate("window.choix") == ["menus : ouvrir", "menus : ouvrir", "menus : aide"]
    # Une vue à écrans : « Suivant » passe à l'écran d'après, et se dit comme tout article.
    ouvre(srv, page, modele("écran", elements=A_ECRANS, screens=ECRANS), nom="Ecrans")
    vue = apercu(page)
    expect(vue.locator("#ici-accueil")).to_be_visible()
    deroule(vue, "aller")
    article(vue, "suite").click()
    expect(vue.locator("#ici-mesures")).to_be_visible()
    expect(ligne(page, "écran").locator("output")).to_have_text("suite")
    assert vue.evaluate("document.documentElement.dataset.ecranMontre") == "mesures"


# Dans le panneau, une barre debout, collée à gauche de son intérieur, plus étroite que d'office.
COTE = {"id": "cote", "kind": "menu", "in": "boite", "dock": "left", "x": 0, "y": 0, "w": 100, "h": 170, "menus": OUTILS}


def test_reprendre_a_la_main_une_vue_a_barre_de_menus(atelier, fenetre):
    """« Reprendre la page à la main », pour une vue qui a des barres de menus : dans la page écrite, chacune est une boîte
    qui dit ce qu'elle est (data-filaire) — ses menus, son bord, sa variable par son nom —, et celle d'un panneau est
    écrite dans la sienne. L'en-tête l'explique. L'aperçu joue la page reprise : les menus se déroulent, l'article choisi
    arrive à la variable. Le programme compilé l'ouvre de même, et le diagramme reçoit l'article."""
    srv, page, _ = atelier
    dessin = modele("écran", elements=ELEMENTS + [BOITE, COTE])
    d = ouvre(srv, page, dessin)
    fiche(page, "vw-take").click()
    titre_, annonce, _boutons = dialogue(page)
    assert titre_ == "Reprendre la page à la main ?" and annonce[0].startswith("Filaire écrit ihm/principale/index.html d'après ce dessin : 5 éléments, chacun à sa place.")
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".toast")).to_have_text(ECRITE)
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    ecrite = fichier(d, "index.html")
    assert boites_de(ecrite) == {
        "menus": ["", None, 0, 0, {"kind": "menu", "var": "écran", "menus": MENUS}],
        "vu": ["", None, 20, 50, {"kind": "text", "var": "vu"}],
        "arret": ["", None, 20, 120, {"kind": "button", "var": "arrêter", "text": "Arrêter"}],
        "boite": ["", None, 240, 100, {"kind": "panel", "text": "Boîte"}],
        "cote": ["boite", None, 0, 0, {"kind": "menu", "dock": "left", "menus": OUTILS}]}
    for attendu in ("Une barre de menus est une boîte qui dit ce qu'elle est", "l'événement « filaire-menu »"):
        assert ecrite.count(attendu) == 1, attendu
    assert '\n  <div id="menus" class="face-item vue-item decor decor-menu sized" style="left: 0px; top: 0px; width: 500px; height: 30px" data-filaire=' in ecrite
    assert '\n    <div id="cote" class="face-item vue-item decor decor-menu sized" style="left: 0px; top: 0px; width: 100px; height: 170px" data-filaire=' in ecrite   # dans son panneau
    # L'aperçu joue la page reprise.
    vue = apercu(page)
    expect(titre(vue, "fichier")).to_be_visible()
    assert barre_lue(vue)["titres"] == TITRES and [t[0] for t in barre_lue(vue, "cote")["titres"]] == ["Outils"]
    deroule(vue, "affichage")
    article(vue, "petit").click()
    expect(ligne(page, "écran").locator("output")).to_have_text("petit")
    # Enregistrer : le modèle nomme la page, et garde le dessin.
    page.locator(".vd-tabs .tb", has_text=re.compile("^Vue$")).click()
    enregistre(page)
    assert sur_le_disque(d) == {**dessin, "page": "index.html"} and verifie_le_projet(srv, "Menus") == []
    # Le programme compilé ouvre la page reprise : les barres y sont dessinées, et le diagramme reçoit l'article.
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, fen, _ = fenetre(os.path.join(d, "build", "bin", "Menus"))
    expect(titre(fen, "fichier")).to_be_visible()
    assert barre_lue(fen) == {"titres": TITRES, "liste": None} and cadre(fen, "#menus") == [0, 0, 500, 30] and cadre(fen, "#cote > .fd-menu") == [241, 129, 100, 170]
    deroule(fen, "fichier")
    assert cadre(fen, '#menus .fd-menu-list[data-menu="fichier"]') == [0, 29, 160, 103]
    assert prend(fen, "quitter") == {"id": "ecran", "value": "quitter"}
    voit(i, lambda p: p.valeurs.get("vu") == "quitter")
    # La barre debout du panneau déroule son menu à sa droite, hors du panneau.
    deroule(fen, "outils", "cote")
    assert cadre(fen, '#cote .fd-menu-list[data-menu="outils"]') == [340, 129, 160, 234] and barre_lue(fen, "cote")["liste"]["dessus"] is True
    fen.keyboard.press("Escape")
    referme(fen, "cote")
    element(fen, "arret").locator(".fe-key").click()
    expect(etat_de(fen)).to_have_text("Programme terminé")
    ferme(fen)
    assert i.sortie() == 0


# Des onglets dont chaque onglet a sa barre, collée en haut de son intérieur.
DEUX_ONGLETS = [{"id": "vues", "kind": "tabs", "x": 20, "y": 60, "w": 300, "h": 200, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
                {"id": "sur-un", "kind": "menu", "in": "vues", "page": "un", "x": 0, "y": 0, "w": 298, "h": 30, "menus": NEUVE},
                {"id": "sur-deux", "kind": "menu", "in": "vues", "page": "deux", "x": 0, "y": 0, "w": 298, "h": 30, "menus": NEUVE}]


def test_plusieurs_barres_se_partagent_les_bords(atelier):
    """Plusieurs barres collées au même endroit ne se chevauchent pas : elles se rangent dans l'ordre du dessin. La
    première prend tout son bord ; chacune des suivantes, ce qui reste — une barre debout posée après la barre du haut
    commence sous elle, une barre neuve arrive sous celles d'en haut. Quand l'une épaissit, s'en va, se décolle ou change
    de rang (« Derrière », « Devant »), les autres suivent. Seules comptent les barres qu'on voit ensemble : sur deux
    écrans, ou sur deux onglets, chacune a son bord entier."""
    srv, page, _ = atelier
    d = ouvre(srv, page)
    nouvelle = page.locator('.vd-pal[data-kind="menu"]')
    # Une deuxième barre arrive sous la première ; collée à gauche, elle commence sous elle.
    nouvelle.click()
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    assert place_de(page, "menus1") == [0, 30, 500, 30] and collee(page)
    fiche_refaite(page, lambda: regle(page, "vi-dock", "left"))
    assert place_de(page, "menus1") == [0, 30, 160, 350] and collee(page)
    # Une troisième prend ce qui reste : à droite de la barre debout, sous celle du haut.
    nouvelle.click()
    expect(fiche(page, "vi-id")).to_have_value("menus2")
    assert place_de(page, "menus2") == [160, 30, 340, 30]
    fiche_refaite(page, lambda: regle(page, "vi-dock", "bottom"))
    assert place_de(page, "menus2") == [160, 350, 340, 30]
    fiche_refaite(page, lambda: regle(page, "vi-dock", "right"))
    assert place_de(page, "menus2") == [340, 30, 160, 350] and collee(page)
    # La barre du haut épaissit : celles d'après commencent plus bas.
    choisit(page, "menus")
    fiche_refaite(page, lambda: regle(page, "vi-h", 44))
    vues = canevas(page)["places"]
    assert [vues[n] for n in ("menus", "menus1", "menus2")] == [[0, 0, 500, 44], [0, 44, 160, 336], [340, 44, 160, 336]]
    # « Derrière » : la barre debout passe en premier, et prend tout son bord ; celle du haut commence à sa droite. (Un
    # clic plus bas que son coin : le menu déroulé de la barre choisie le recouvre.)
    pose(page, "menus1").click(position={"x": 4, "y": 200})
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    fiche_refaite(page, lambda: fiche(page, "vi-back").click())
    vues = canevas(page)["places"]
    assert list(vues)[0] == "menus1" and [vues[n] for n in ("menus1", "menus", "menus2")] == [[0, 0, 160, 380], [160, 0, 340, 44], [340, 44, 160, 336]]
    # Décollée, une barre ne prend plus de place aux suivantes ; recollée, elle la reprend.
    pose(page, "menus").click(position={"x": 300, "y": 4})
    expect(fiche(page, "vi-id")).to_have_value("menus")
    fiche_refaite(page, lambda: regle(page, "vi-y", 100))
    vues = canevas(page)["places"]
    assert not collee(page) and [vues[n] for n in ("menus", "menus2")] == [[160, 100, 340, 44], [340, 0, 160, 380]]
    fiche_refaite(page, lambda: fiche(page, "vi-redock").click())
    vues = canevas(page)["places"]
    assert collee(page) and [vues[n] for n in ("menus", "menus2")] == [[160, 0, 340, 44], [340, 44, 160, 336]]
    # Supprimée, la barre debout rend son bord ; Ctrl+Z la remet, et les autres reprennent leur place.
    pose(page, "menus1").click(position={"x": 4, "y": 200})
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    page.keyboard.press("Delete")
    expect(pose(page, "menus1")).to_have_count(0)
    vues = canevas(page)["places"]
    assert [vues[n] for n in ("menus", "menus2")] == [[0, 0, 500, 44], [340, 44, 160, 336]]
    page.keyboard.press("Control+z")
    expect(pose(page, "menus1")).to_have_count(1)
    vues = canevas(page)["places"]
    assert [vues[n] for n in ("menus1", "menus", "menus2")] == [[0, 0, 160, 380], [160, 0, 340, 44], [340, 44, 160, 336]]
    enregistre(page)
    lus = {e["id"]: [e["x"], e["y"], e["w"], e["h"], e.get("dock", "top")] for e in sur_le_disque(d)["items"] if e["kind"] == "menu"}
    assert lus == {"menus1": [0, 0, 160, 380, "left"], "menus": [160, 0, 340, 44, "top"], "menus2": [340, 44, 160, 336, "right"]} and verifie_le_projet(srv, "Menus") == []
    # Sur deux écrans, deux barres ne se voient jamais ensemble : chacune a tout son bord, sous la barre qui est sur tous.
    ouvre(srv, page, modele("écran", elements=A_ECRANS, screens=ECRANS), nom="Ecrans")
    dessine_l_ecran(page, "mesures")
    nouvelle.click()
    expect(fiche(page, "vi-id")).to_have_value("menus1")
    fiche_refaite(page, lambda: regle(page, "vi-dock", "left"))
    regle(page, "vi-screen", "mesures")
    expect(fiche(page, "vi-screen")).to_have_value("mesures")
    assert place_de(page, "menus1") == [0, 30, 160, 350]
    dessine_l_ecran(page, "reglages")
    nouvelle.click()
    expect(fiche(page, "vi-id")).to_have_value("menus2")
    assert place_de(page, "menus2") == [160, 30, 340, 30]                                      # sur tous les écrans : à côté de celle de « mesures »
    fiche_refaite(page, lambda: regle(page, "vi-screen", "reglages"))
    assert place_de(page, "menus2") == [0, 30, 500, 30] and collee(page)                       # sur « reglages » seul : tout le bord
    # Sur deux onglets, de même : chacune est collée en haut de l'intérieur, à la même place.
    ouvre(srv, page, modele(elements=DEUX_ONGLETS), nom="Onglets")
    choisit(page, "sur-un")
    assert place_de(page, "sur-un") == [0, 0, 298, 30] and collee(page)
    pose(page, "vues").locator(':scope > .fd-tabs > .fd-tabs-strip > .fd-tab[data-onglet="deux"]').click()
    expect(pose(page, "sur-deux")).to_be_visible()
    choisit(page, "sur-deux")
    assert place_de(page, "sur-deux") == [0, 0, 298, 30] and collee(page)


# --- l'exemple ---------------------------------------------------------------------------------------------------------------------

def test_l_exemple_dans_sa_fenetre(programmes, fenetre):
    """DemoVueMenus, tel qu'il est livré : un compteur que pilotent deux barres de menus, collées en haut et à gauche de sa
    fenêtre — celle de gauche commence sous celle du haut. « Ajouter 1 », « Retirer 1 », « Remettre à zéro » agissent sur
    le compteur, depuis l'une ou l'autre barre ; le diagramme montre le dernier article reçu, compte ceux qu'il reçoit, et
    vide la variable : le même article choisi trois fois compte trois fois. « Aide », un menu sans article, lui arrive
    aussi. « Enregistrer… » est grisé. « Quitter » finit le programme. (Les variables du VI : v1 « choix », v2 « compteur »,
    v3 « dernier choix », v5 « choix reçus ».)"""
    i, page, _ = fenetre(programmes.exemple(), largeur=600, hauteur=360)
    expect(titre(page, "fichier")).to_be_visible()
    assert cadre(page, "#menus") == [0, 0, 600, 30] and cadre(page, "#cote") == [0, 30, 160, 330] and sans_defilement(page)
    assert [t[:3] for t in barre_lue(page)["titres"]] == [["Fichier", "fichier", True], ["Compteur", "compteur", True], ["Aide", "aide", False]]
    assert [t[:3] for t in barre_lue(page, "cote")["titres"]] == [["Ajouter 1", "plus", False], ["Retirer 1", "moins", False], ["Autres", "autres", True]]
    voit(i, lambda p: p.valeurs.get("v2") == 0 and p.valeurs.get("v1") == "")
    for attendu in (1, 2, 3):
        deroule(page, "compteur")
        assert prend(page, "plus") == {"id": "v1", "value": "plus"}
        voit(i, lambda p: p.valeurs.get("v2") == attendu and p.valeurs.get("v1") == "")          # lu, puis vidé
    deroule(page, "compteur")
    assert prend(page, "moins") == {"id": "v1", "value": "moins"}
    voit(i, lambda p: p.valeurs.get("v2") == 2 and p.valeurs.get("v3") == "moins")
    # La barre de gauche : ses deux premiers titres se cliquent ; « Autres » se déroule vers la droite.
    assert prend(page, "plus", "cote") == {"id": "v1", "value": "plus"}
    voit(i, lambda p: p.valeurs.get("v2") == 3)
    expect(element(page, "valeur")).to_contain_text("3")
    deroule(page, "autres", "cote")
    assert cadre(page, '#cote .fd-menu-list[data-menu="autres"]') == [159, 90, 160, 75]
    assert prend(page, "zero", "cote") == {"id": "v1", "value": "zero"}
    voit(i, lambda p: p.valeurs.get("v2") == 0 and p.valeurs.get("v3") == "zero")
    # Un menu sans article ; un article grisé.
    assert prend(page, "aide") == {"id": "v1", "value": "aide"}
    voit(i, lambda p: p.valeurs.get("v3") == "aide" and p.valeurs.get("v5") == 7 and p.valeurs.get("v2") == 0)
    expect(element(page, "dernier")).to_contain_text("aide")
    deroule(page, "fichier")
    expect(article(page, "enregistrer")).to_be_disabled()
    assert prend(page, "quitter") == {"id": "v1", "value": "quitter"}
    expect(etat_de(page)).to_have_text("Le programme a fini. Vous pouvez fermer cette fenêtre.")     # « end » : « close » ; un onglet ne se ferme pas seul
    ferme(page)
    assert i.sortie() == 0


def test_l_exemple_dans_l_editeur(atelier):
    """L'exemple DemoVueMenus, tel qu'un workspace neuf le reçoit : sa ligne « IHM » ouvre le canevas, où ses deux
    barres sont collées à leur bord — celle de gauche sous celle du haut. Un clic sur un titre choisit la barre et
    déroule son menu : sous lui pour la barre du haut, à sa droite pour celle de gauche. Leur variable est « choix », une
    variable locale du VI, en commande. Rien n'y est à redire, et le parcourir ne modifie rien."""
    srv, page, _ = atelier
    ouvre_la_vue(page, "DemoVueMenus")
    lu = sur_le_disque(os.path.join(srv.workspace, "DemoVueMenus"))
    assert lu["format"] == 6 and [e["id"] for e in lu["items"] if e["kind"] == "menu"] == ["menus", "cote"]
    vues = canevas(page)["places"]
    assert vues["menus"] == [0, 0, 600, 30] and vues["cote"] == [0, 30, 160, 330] and {n: v[:2] for n, v in vues.items()} == {e["id"]: [e["x"], e["y"]] for e in lu["items"]}
    assert page.locator(".vd-sheet .vue-item.loose, .vd-sheet .vue-item.missing, .vd-sheet .vue-item.unfit").count() == 0
    assert page.evaluate("() => { const f = document.querySelector('.vd-page').shadowRoot.querySelector('.vd-window') || document.querySelector('.vd-window');"
                         " return [f.offsetWidth, f.offsetHeight, document.querySelector('.vd-tag').textContent]; }") == [600, 360, "Fenêtre du programme, 600 × 360"]
    # La barre du haut : un clic sur « Compteur » la choisit, et déroule son menu sous lui.
    clique_dans(page, pose(page, "menus").locator(".fd-menu-title", has_text="Compteur"))
    expect(fiche(page, "vi-menu-id")).to_have_value("compteur")
    vu = barre_du_canevas(page)
    assert vu["liste"] == [["Ajouter 1", False], ["Retirer 1", False], ["—", False], ["Remettre à zéro", False]] and vu["place"][1] == 29 and collee(page)
    assert fiche_lue(page, "vi-id", "vi-menu-count", "vi-dock", "vi-menu-var") == ["menus", "3 menus, 5 articles", "top", "v1"]
    assert choix_de(page, "vi-menu-var") == ["(aucune)", "choix — abc, locale"] and fiche(page, "vi-menu-idle").count() == 0
    # Celle de gauche : debout, sous celle du haut ; « Autres », son troisième titre, se déroule à sa droite. (Un clic
    # près de son bord gauche : le menu déroulé de la barre du haut recouvre son milieu.)
    pose(page, "cote").click(position={"x": 20, "y": 75})
    expect(fiche(page, "vi-menu-id")).to_have_value("autres")
    vu = barre_du_canevas(page, "cote")
    assert vu["liste"] == [["Remettre à zéro", False], ["—", False], ["Quitter", False]] and vu["place"] == [159, 90, 160, 75] and vu["devant"] and collee(page)
    assert fiche_lue(page, "vi-id", "vi-menu-count", "vi-dock", "vi-menu-var") == ["cote", "3 menus, 2 articles", "left", "v1"]
    page.keyboard.press("Escape")                                                                          # plus rien de choisi : la fiche de la vue
    expect(fiche(page, "vw-title")).to_have_value("Compteur à menus")
    assert fiche_lue(page, "vw-count") == ["7 éléments, 4 liés"]
    assert not canevas(page)["modifie"] and verifie_le_projet(srv, "DemoVueMenus") == []


# --- l'aide -------------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_la_barre_de_menus(atelier):
    """Le sujet « Dessiner l'IHM » de l'aide dit la barre de menus : ce qu'elle est, et comment ses menus se déroulent ; le bord
    où elle se colle, et comment plusieurs barres se partagent les bords ; ses menus, ses articles, ses séparateurs ; la
    variable de l'article choisi et l'événement que le script entend ; un article qui mène à un écran ; ce qu'une page
    écrite à la main en dit ; le modèle ; l'ordre de tabulation ; l'exemple. La fiche d'une barre y mène."""
    srv, page, _ = atelier
    ouvre(srv, page)
    choisit(page, "menus")
    assert canevas(page)["titre"] == "Barre de menus" and canevas(page)["sorte"] == "Menus de la fenêtre"
    page.locator('#inspector .insp-title-line .help-q[data-help="vueweb"]').click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("« Barre de menus »", "dans la palette, sous « Décor »", "d'un clic, au survol une fois un menu déroulé, au clavier : les flèches, Entrée, Échap",
                  "Elle se colle à un bord de la fenêtre, ou de l'intérieur du panneau ou des onglets où elle est posée", "en haut, en bas, à gauche, à droite",
                  "ses menus se déroulent vers l'intérieur, au-dessus de tout", "Collée, elle suit la taille de ce qui la tient", "« La recoller à son bord » l'y remet",
                  "Plusieurs barres collées se partagent les bords dans l'ordre du dessin", "une barre de côté commence sous celle du haut",
                  "Les menus d'une barre", "« Entrée » choisit le menu, l'article ou le séparateur qu'on règle", "son nom, qui ne sert qu'une fois dans la barre",
                  "« Menu », « Article », « Séparateur », pour en ajouter", "Un menu sans article est lui-même un article : on clique son titre", "Deux niveaux, sans sous-menus",
                  "deux cents lignes au plus par barre",
                  "La variable de l'article choisi", "« Variable », dans la fiche d'une barre : une variable de texte, en commande", "à chaque fois, même deux fois de suite le même",
                  "Le diagramme la lit, agit, puis la vide pour attendre le choix suivant", "filaire-menu", "{ menu, item }",
                  "Un article qui mène à un écran", "« Mène à », dans la fiche d'un article — ou d'un menu sans article", "Il suit la règle d'un bouton d'écran",
                  "tant que le diagramme choisit seul l'écran",
                  "Une barre de menus dans une page écrite à la main", "« kind » est « menu »", '{ "sep": true }', "« dock », le bord vers lequel elle est tournée",
                  "une barre de menus dit ses « menus » et son bord, « dock »", "et une barre de menus, pour ses titres",
                  "« DemoVueMenus » : un compteur que pilotent deux barres de menus", "par une même variable de texte que le diagramme lit, puis vide"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    assert "`" not in aide.locator(".help-body").inner_text()
    assert aide.locator(".help-list dd code", has_text="filaire-menu").count() == 1
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
