"""Un arbre, à l'écran. Dans la fenêtre du programme, jouée par Chromium : les branches qu'il dessine, celles qui sont
ouvertes au départ ; à la souris, on ouvre et on referme une branche par son chevron, on en choisit une par son titre, et
le diagramme reçoit son nom ; au clavier, comme dans tout arbre ; une branche grisée se voit et ne se choisit pas. Un
indicateur montre la branche que le diagramme nomme, et s'ouvre jusqu'à elle. Ses branches peuvent venir d'un tableau de
textes, un chemin par branche, que le programme change en marche. Un arbre de milliers de branches.

Puis dans l'éditeur, onglet « IHM » : la palette, la fiche et ses branches, un arbre que rien ne lie, « Aperçu », la
page reprise à la main ; la face-avant d'un VI, avant et pendant son exécution ; l'aide.

Ce que calcule l'arbre sans la page est dans tests/editeur.test.mjs ; ce que le cœur en lit et ce que le programme en
reçoit, dans tests/test_vue_tableur.py ; le tableur, dans tests/test_ui_vue_tableur.py.

    python3 -m pytest tests/test_ui_vue_arbre.py
"""
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_ui import app, browser  # noqa: F401
from test_ui_face_avant import ecrit, face, modifier, utiliser
from test_ui_face_conteneurs import boite, champ, elements, options, prend
from test_ui_face_conteneurs import regle as regle_la_face
from test_ui_ihm import voit
from test_ui_vue_apercu import apercu, journal
from test_ui_vue_apercu import ligne as ligne_simulee
from test_ui_vue_dessinee import (
    canevas, choisit, choix_de, dessine_dans, enregistre, fiche, fiche_lue, fiche_refaite, pose, pourquoi, regle, sur_le_disque, verifie_le_projet,
)
from test_ui_vue_style import fichier
from test_ui_vue_web import atelier, fenetre, sans_fenetre  # noqa: F401
from test_vue_tableur import ARBRE, ELEMENTS, TYPES, modele, releve, tableurs

# Les branches que l'essai donne au programme par « chemins » : dans le désordre, l'une avec des blancs autour de ses
# morceaux, une qui nomme après coup une branche déjà ouverte par une autre, une au nom d'une fonction de tout objet.
CHEMINS = ["Moteur/Vitesse", "Moteur/Couple", "Pompe/Débit", "Pompe / Pression / Amont", "Pompe/Pression/Aval", "Journal", "constructor", "Moteur"]
# La fenêtre d'essai : « plan », dessiné dans sa fiche, règle « choix » ; « suivi » montre « choix lu » parmi les branches que
# donne « chemins » ; « large » règle aussi « choix », parmi les mêmes, tout ouvert ; « points », où un point sépare les
# étages, a ses propres lettres ; « seul » n'est lié à rien ; « gris », grisé.
FENETRE = [{**e, **({"y": 200, "h": 270} if e["id"] == "suivi" else {})} for e in ELEMENTS if e["id"] in ("plan", "suivi", "arret")] + [
    {"id": "large", "kind": "tree", "var": "choix", "x": 20, "y": 10, "w": 220, "h": 270, "more": ["chemins"], "unfolded": True, "label": "Tout ouvert"},
    {"id": "points", "kind": "tree", "var": "luchoix", "x": 260, "y": 10, "w": 220, "h": 130, "more": ["mots"], "sep": ".", "size": 16},
    {"id": "gris", "kind": "tree", "var": "choix", "x": 260, "y": 160, "w": 220, "h": 100, "nodes": ARBRE, "dimmed": True},
]


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    """Le programme à arbres de ces essais, compilé une fois."""
    d = tableurs(tmp_path_factory.mktemp("arbres"), FENETRE, nom="Arbres")
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]                     # la vue d'essai est sans reproche
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Arbres")


# Un arbre qu'on vient de refaire se dessine quand la page le met en place (ResizeObserver) : on le lit après cette image.
IMAGE = "await new Promise((f) => requestAnimationFrame(() => setTimeout(f, 0)));"
LU = "async (boite) => { " + IMAGE + """
    return [...boite.querySelectorAll('.fn-line')].sort((a, b) => a.dataset.line - b.dataset.line).map((l) => { const a = (c) => l.classList.contains(c);
      return '  '.repeat(l.getAttribute('aria-level') - 1) + (a('fn-branch') ? (a('open') ? '▾ ' : '▸ ') : '· ') + l.textContent + (a('on') ? ' ●' : '') + (a('cur') ? ' ◻' : '') + (a('picked') ? ' ■' : ''); }); }"""


def lu(page, nom):
    """Les lignes que montre un arbre, lues en une fois : leur étage, « ▾ » ou « ▸ » pour une branche ouverte ou refermée,
    « · » pour celle qui n'en contient pas, leur titre ; « ● » : elle est choisie ; « ◻ » : le repère du clavier y est ;
    « ■ », dans un éditeur : c'est elle que règle la fiche."""
    return page.locator("#" + nom).evaluate(LU)


def ligne(page, nom, branche):
    return page.locator(f'#{nom} .fn-line[data-branch="{branche}"]')


def chevron(page, nom, branche):
    return ligne(page, nom, branche).locator(".fn-mark")


def touches(page, *noms):
    for t in noms:
        page.keyboard.press(t)


def choisi(i, nom):
    """Attend que le diagramme ait lu la branche choisie."""
    voit(i, lambda p: p.valeurs.get("luchoix") == nom)


@pytest.fixture
def ouvre(programme, fenetre):  # noqa: F811
    """La fenêtre d'essai, une fois ses arbres dessinés ; chemins : les branches qu'on lui donne par la page."""
    def ouvrir(chemins=None):
        i, page, _ = fenetre(programme, largeur=760, hauteur=520)
        expect(page.locator("#plan .fn-line")).to_have_count(5)
        if chemins is not None:
            page.evaluate("(c) => filaire.ecrire('chemins', c)", chemins)
            page.evaluate("(n) => essai.jusqua('chemins lu', (v) => v.length === n)", len(chemins))
        return i, page
    return ouvrir


DESSIN = ["▾ Moteur", "  · Vitesse", "  · Couple", "▸ Pompe", "· Journal"]


# --- dans la fenêtre du programme ------------------------------------------------------------------------------------------------

def test_la_fenetre_dessine_un_arbre(ouvre):
    """Une ligne par branche qu'on voit, dans l'ordre de la fiche : « Moteur » est ouvert au départ, « Pompe » non ; chaque
    étage est décalé de 16 px, une branche qui en contient d'autres a son chevron. Une branche sans titre montre son nom.
    Un arbre dont la variable n'a encore donné aucune branche le dit. Les lignes ont 24 px ; plus avec de plus grandes
    lettres. Un lecteur d'écran en sait l'étage, le rang, ce qui est ouvert, choisi, grisé."""
    i, page = ouvre()
    assert lu(page, "plan") == DESSIN and lu(page, "suivi") == [] == lu(page, "large")
    assert page.locator("#suivi .fe-tree").inner_text() == "aucune branche"
    assert lu(page, "points") == ["· un", "· deux"]
    chevron(page, "plan", "pompe").click()
    chevron(page, "plan", "pression").click()
    assert lu(page, "plan")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval", "· Journal"]
    dit = page.evaluate("""() => { const de = (n, ...a) => a.map((x) => n.getAttribute(x)); const t = (s) => document.querySelector(s + ' .fe-tree'); const l = (b) => document.querySelector(`#plan .fn-line[data-branch="${b}"]`);
        const debut = (b) => Math.round(l(b).lastElementChild.getBoundingClientRect().left - t('#plan').getBoundingClientRect().left);
        return { arbre: de(t('#plan'), 'role', 'aria-label', 'aria-readonly', 'tabindex'), indicateur: de(t('#suivi'), 'aria-readonly'),
                 moteur: de(l('moteur'), 'role', 'aria-level', 'aria-posinset', 'aria-setsize', 'aria-expanded', 'aria-selected', 'aria-disabled'),
                 couple: de(l('couple'), 'aria-level', 'aria-posinset', 'aria-setsize', 'aria-expanded', 'aria-disabled'), debuts: ['moteur', 'vitesse', 'amont'].map(debut),
                 hauteurs: [l('moteur').offsetHeight, l('vitesse').offsetTop - l('moteur').offsetTop, document.querySelector('#points .fn-line').offsetHeight] }; }""")
    assert dit == {"arbre": ["tree", "choix", None, "0"], "indicateur": ["true"], "moteur": ["treeitem", "1", "1", "3", "true", "false", None], "couple": ["2", "2", "2", None, "true"],
                   "debuts": [22, 38, 54], "hauteurs": [24, 24, 29]}
    assert page.evaluate("document.querySelector('#gris .fe').inert") is True


def test_choisir_une_branche(ouvre):
    """Un clic sur le titre d'une branche la choisit : le diagramme reçoit son nom, et les autres arbres de la même variable
    la montrent. Son chevron l'ouvre ou la referme, sans la choisir ; un double-clic sur son titre aussi. Une branche
    grisée se voit et ne se choisit pas ; celles qu'elle contient, si. Refermer celle qui contient la branche choisie n'y
    change rien."""
    i, page = ouvre()
    ligne(page, "plan", "vitesse").click()
    assert lu(page, "plan") == ["▾ Moteur", "  · Vitesse ● ◻", "  · Couple", "▸ Pompe", "· Journal"]
    choisi(i, "vitesse")
    expect(page.locator("#gris .fn-line.on")).to_have_text("Vitesse")
    ligne(page, "plan", "couple").click(force=True)                                 # grisée : Playwright n'y clique pas de lui-même
    assert lu(page, "plan")[1:3] == ["  · Vitesse ●", "  · Couple ◻"]
    chevron(page, "plan", "pompe").click()
    assert lu(page, "plan") == ["▾ Moteur", "  · Vitesse ●", "  · Couple ◻", "▾ Pompe", "  · Débit", "  ▸ Pression", "· Journal"]
    ligne(page, "plan", "pression").dblclick()
    assert lu(page, "plan")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression ● ◻", "    · amont", "    · aval", "· Journal"]
    choisi(i, "pression")
    # On referme ce qui la contient : elle reste choisie ; on le rouvre, elle est là.
    chevron(page, "plan", "pompe").click()
    assert lu(page, "plan") == ["▾ Moteur", "  · Vitesse", "  · Couple", "▸ Pompe ◻", "· Journal"]
    chevron(page, "plan", "pompe").click()
    assert lu(page, "plan")[3:] == ["▾ Pompe ◻", "  · Débit", "  ▾ Pression ●", "    · amont", "    · aval", "· Journal"]
    voit(i, lambda p: p.valeurs.get("choix") == "pression")


def test_un_arbre_au_clavier(ouvre):
    """La touche Tab passe l'arbre d'un pas ; le repère y est sur la branche choisie, sinon sur la première. Haut et bas vont
    d'une ligne à l'autre et choisissent la branche, sauf une grisée ; droite ouvre une branche puis y entre ; gauche la
    referme, ou remonte à celle qui la contient ; Origine et Fin vont aux bouts. Des lettres mènent à la branche dont le
    titre commence par elles, sans accent ni majuscule ; « * » ouvre toutes ses voisines."""
    i, page = ouvre()
    page.locator("#plan .fe-tree").focus()
    assert lu(page, "plan")[0] == "▾ Moteur ◻"
    choix_ = lambda: page.evaluate("filaire.lire('choix')")  # noqa: E731
    touches(page, "ArrowDown")
    assert lu(page, "plan")[:2] == ["▾ Moteur", "  · Vitesse ● ◻"] and choix_() == "vitesse"
    touches(page, "ArrowDown")
    assert lu(page, "plan")[1:3] == ["  · Vitesse ●", "  · Couple ◻"] and choix_() == "vitesse"
    touches(page, "ArrowDown", "ArrowRight")
    assert lu(page, "plan")[3:5] == ["▾ Pompe ● ◻", "  · Débit"] and choix_() == "pompe"
    touches(page, "ArrowRight")
    assert choix_() == "debit"
    touches(page, "ArrowRight")                                                     # rien à ouvrir : elle reste où elle est
    assert choix_() == "debit"
    touches(page, "ArrowDown", "ArrowRight", "End")
    assert lu(page, "plan")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval", "· Journal ● ◻"]
    touches(page, "ArrowUp", "ArrowLeft")
    assert choix_() == "pression"
    touches(page, "ArrowLeft")
    assert lu(page, "plan")[5] == "  ▸ Pression ● ◻"
    touches(page, "ArrowLeft", "ArrowLeft", "ArrowLeft")
    assert lu(page, "plan")[3] == "▸ Pompe ● ◻" and choix_() == "pompe"              # refermée, elle n'est dans aucune autre
    touches(page, "Home")
    assert choix_() == "moteur"
    page.keyboard.type("jo")
    assert choix_() == "journal"
    page.wait_for_timeout(800)                                                       # au-delà du silence qui sépare deux recherches
    page.keyboard.type("m")
    assert choix_() == "moteur"
    touches(page, "ArrowLeft", "*")
    assert lu(page, "plan") == ["▾ Moteur ● ◻", "  · Vitesse", "  · Couple", "▾ Pompe", "  · Débit", "  ▸ Pression", "· Journal"]
    choisi(i, "moteur")
    # Un indicateur se parcourt, et ne se règle pas.
    page.locator("#points .fe-tree").focus()
    touches(page, "End", "Enter")
    assert lu(page, "points") == ["· un", "· deux ◻"] and choix_() == "moteur"
    voit(i, lambda p: p.valeurs.get("luchoix") == "moteur")


def test_les_branches_d_un_tableau(ouvre):
    """Un tableau de textes donne les branches, un chemin par texte, dans l'ordre où il les nomme d'abord ; les blancs autour
    d'un morceau n'en sont pas. Le nom d'une branche est son texte tel que le tableau l'écrit : c'est lui que le diagramme
    reçoit, et lui qu'il écrit pour la montrer. Le séparateur se règle. Le programme change le tableau : ce qu'on avait
    ouvert le reste, et la branche choisie revient quand elle y revient."""
    i, page = ouvre(CHEMINS)
    expect(page.locator("#large .fn-line")).to_have_count(10)
    assert lu(page, "large") == ["▾ Moteur", "  · Vitesse", "  · Couple", "▾ Pompe", "  · Débit", "  ▾ Pression", "    · Amont", "    · Aval", "· Journal", "· constructor"]
    assert lu(page, "suivi") == ["▸ Moteur", "▸ Pompe", "· Journal", "· constructor"]
    ligne(page, "large", "Pompe / Pression / Amont").click()
    choisi(i, "Pompe / Pression / Amont")
    # L'indicateur s'est ouvert jusqu'à elle.
    expect(page.locator("#suivi .fn-line.on")).to_have_text("Amont")
    assert lu(page, "suivi") == ["▸ Moteur", "▾ Pompe", "  · Débit", "  ▾ Pression", "    · Amont ● ◻", "    · Aval", "· Journal", "· constructor"]
    # Une branche que rien ne nomme a son chemin pour nom.
    ligne(page, "large", "Pompe/Pression").click()
    choisi(i, "Pompe/Pression")
    # Le programme change le tableau : ce qui est ouvert le reste, la branche choisie n'y est plus, puis y revient.
    page.evaluate("filaire.ecrire('chemins', ['Pompe/Débit', 'Four/Zone 1'])")
    expect(page.locator("#suivi .fn-line")).to_have_count(3)
    assert lu(page, "suivi") == ["▾ Pompe", "  · Débit", "▸ Four"] and page.evaluate("filaire.lire('choix')") == "Pompe/Pression"
    page.evaluate("filaire.ecrire('chemins', ['Four/Zone 1', 'Pompe/Pression/Aval'])")
    expect(page.locator("#suivi .fn-line.on")).to_have_text("Pression")
    assert lu(page, "suivi") == ["▸ Four", "▾ Pompe", "  ▾ Pression ● ◻", "    · Aval"]
    # Un autre séparateur, et plus grand.
    page.evaluate("filaire.ecrire('mots', ['a.b', 'a/c', 'a.d.e'])")
    expect(page.locator("#points .fn-line")).to_have_count(2)
    chevron(page, "points", "a").click()
    assert lu(page, "points") == ["▾ a ◻", "  · b", "  ▸ d", "· a/c"]


def test_un_indicateur_montre_la_branche_nommee(ouvre):
    """Un indicateur s'ouvre jusqu'à la branche que le diagramme nomme, et défile pour la montrer. On peut la refermer ensuite :
    tant que le diagramme ne nomme pas une autre branche, il ne se rouvre pas. Un nom qu'aucune branche ne porte n'en
    montre aucune. Une commande fait de même quand c'est le programme qui l'écrit."""
    i, page = ouvre([f"Groupe {g}/Voie {g}.{v}" for g in range(60) for v in range(6)])
    assert ligne(page, "suivi", "Groupe 0").count() == 1 and ligne(page, "suivi", "Groupe 40").count() == 0      # plus bas que ce qu'on voit
    page.evaluate("filaire.ecrire('choix', 'Groupe 40/Voie 40.4')")
    choisi(i, "Groupe 40/Voie 40.4")
    expect(page.locator("#suivi .fn-line.on")).to_have_text("Voie 40.4")
    vue = "(() => { const t = document.querySelector('#suivi .fe-tree').getBoundingClientRect(), l = document.querySelector('#suivi .fn-line.on').getBoundingClientRect(); return l.top >= t.top && l.bottom <= t.bottom; })()"
    assert page.evaluate(vue) is True
    chevron(page, "suivi", "Groupe 40").click()
    expect(page.locator("#suivi .fn-line.on")).to_have_count(0)
    page.evaluate("filaire.ecrire('mots', ['x'])")
    page.evaluate("essai.jusqua('mots lu', (v) => v.length === 1)")
    assert page.locator("#suivi .fn-line.on").count() == 0
    page.evaluate("filaire.ecrire('choix', 'nulle part')")
    choisi(i, "nulle part")
    assert page.locator(".fn-line.on").count() == 0
    # La commande, écrite par le programme : elle s'ouvre jusqu'à sa branche.
    page.evaluate("filaire.ecrire('choix', 'aval')")
    expect(page.locator("#plan .fn-line.on")).to_have_text("aval")
    assert "    · aval ● ◻" in lu(page, "plan")


def test_un_arbre_de_milliers_de_branches(ouvre):
    """Vingt mille textes : la page n'en dessine que les lignes qu'on voit, et deux de plus de chaque côté ; Fin mène à la
    dernière branche, qu'on ouvre et dont on choisit la dernière."""
    i, page = ouvre()
    page.evaluate("filaire.ecrire('chemins', Array.from({ length: 20000 }, (_, k) => `Groupe ${Math.floor(k / 100)}/Voie ${k}`))")
    page.evaluate("essai.jusqua('chemins lu', (v) => v.length === 20000)")
    expect(ligne(page, "large", "Groupe 0/Voie 3")).to_have_count(1)
    combien = lambda nom: page.locator(f"#{nom} .fn-line").count()  # noqa: E731
    assert combien("large") <= 16 and combien("suivi") <= 16
    page.locator("#large .fe-tree").focus()
    touches(page, "End")
    expect(ligne(page, "large", "Groupe 199/Voie 19999")).to_have_class("fn-line on cur")
    assert combien("large") <= 16
    choisi(i, "Groupe 199/Voie 19999")
    expect(page.locator("#suivi .fn-line.on")).to_have_text("Voie 19999")


# --- dans l'éditeur, onglet « IHM » ------------------------------------------------------------------------------------------

LE_CANEVAS = "Sur 8 étages au plus. Le canevas cerne celle qu'on règle ici ; un clic sur une autre, dans l'arbre choisi, la règle."
NOM_REFUSE = "Un nom de branche : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire »."
ACTIONS = ("vi-node-add", "vi-node-child", "vi-node-del", "vi-node-up", "vi-node-down", "vi-node-in", "vi-node-out")
NEUVES = [{"id": "branche1", "title": "Branche 1", "open": True, "items": [{"id": "branche2", "title": "Branche 2"}]}]


def ouvre_la_vue(srv, page, elements, nom="Arbres"):
    """Ouvre dans l'éditeur la vue d'un projet dont le VI principal est « releve » : rend son dossier."""
    return dessine_dans(srv, page, modele(elements), nom=nom, vis={"Main": releve()}, types=TYPES)


def dessine(page, nom):
    """Les lignes que le canevas montre d'un arbre."""
    return pose(page, nom).evaluate(LU)


def branches(page):
    """Les lignes de la liste « Branche » de la fiche, en retrait selon leur étage."""
    return [t.replace("\u00a0", " ") for t in choix_de(page, "vi-node-at")]


def eteints(page):
    """Les boutons des branches qui ne servent pas en ce moment."""
    return page.evaluate("""(cles) => cles.filter((c) => document.querySelector(`#inspector [data-key="${c}"]`)?.disabled)""", list(ACTIONS))


def clique_la_branche(page, nom, branche):
    """Clique, sur le canevas, le titre d'une branche : c'est la boîte de l'élément qui reçoit la souris."""
    titre = pose(page, nom).locator(f'.fn-line[data-branch="{branche}"] .fn-title')
    expect(titre).to_have_count(1)
    b = titre.bounding_box()
    page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    expect(fiche(page, "vi-node-id")).to_have_value(branche)


def test_poser_un_arbre(atelier):  # noqa: F811
    """La palette a son arbre, parmi les commandes et parmi les indicateurs. D'un clic, il arrive avec deux branches, l'une
    dans l'autre, et se dessine sans variable. Lié à un texte par sa fiche, il en est une forme : « Forme » en fait un champ
    de texte, qui le redevient avec ses branches ; un champ de texte qui devient un arbre reçoit les mêmes deux premières,
    par sa fiche ou d'un clic droit. Une sortie se lie à un indicateur. Annuler retire ce qu'on a posé. Le modèle enregistré
    est au format 8, et l'outil n'y trouve rien à redire."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [{"id": "texte", "kind": "text", "var": "choix", "x": 300, "y": 20}])
    lignes = page.locator('.vd-pal[data-kind="tree"]')
    assert lignes.evaluate_all("(l) => l.map((e) => [e.dataset.role, e.querySelector('.pal-name').textContent])") == [["control", "Arbre"], ["indicator", "Arbre"]]
    lignes.first.click()
    expect(fiche(page, "vi-id")).to_have_value("arbre1")
    vu = canevas(page)
    assert vu["places"]["arbre1"] == [20, 20, 220, 200] and (vu["choisis"], vu["titre"], vu["sorte"], vu["modifie"]) == (["arbre1"], "Arbre", "Commande — sans variable", True)
    assert dessine(page, "arbre1") == ["▾ Branche 1 ■", "  · Branche 2"]
    assert fiche_lue(page, "vi-loose", "vi-var", "vi-kind", "vi-role", "vi-node-count") == ["À lier à une variable", "", "tree", "control", "2 branches"]
    assert pourquoi(page, "vi-node-count") == LE_CANEVAS
    # Lié à une commande de texte : ses branches restent.
    fiche_refaite(page, lambda: regle(page, "vi-var", "choix"))
    assert canevas(page)["sorte"] == "Commande — chaîne" and choix_de(page, "vi-kind") == ["Champ de texte", "Arbre", "Explorateur de fichiers"] and dessine(page, "arbre1") == ["▾ Branche 1 ■", "  · Branche 2"]
    # Un champ de texte, puis un arbre de nouveau : il retrouve ses branches.
    fiche_refaite(page, lambda: regle(page, "vi-node-title", "La mienne"))
    fiche_refaite(page, lambda: regle(page, "vi-kind", "text"))
    assert fiche(page, "vi-node-at").count() == 0 and pose(page, "arbre1").locator(".fn-line").count() == 0
    fiche_refaite(page, lambda: regle(page, "vi-kind", "tree"))
    assert dessine(page, "arbre1") == ["▾ La mienne ■", "  · Branche 2"]
    # Un champ de texte devient un arbre, d'un clic droit : il a ses premières branches, et la taille d'un arbre.
    pose(page, "texte").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu > .menu-item", has_text=re.compile("^Arbre$")).click()
    expect(fiche(page, "vi-id")).to_have_value("texte")
    assert dessine(page, "texte") == ["▾ Branche 1 ■", "  · Branche 2"] and canevas(page)["places"]["texte"] == [300, 20, 220, 200]
    # Un indicateur, lié à une sortie. Annuler le retire, rétablir le remet.
    lignes.last.click()
    expect(fiche(page, "vi-id")).to_have_value("arbre2")
    fiche_refaite(page, lambda: regle(page, "vi-var", "luchoix"))
    assert canevas(page)["sorte"] == "Indicateur — chaîne" and fiche(page, "vi-node-dimmed").count() == 0         # rien ne s'y choisit : rien à griser
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    expect(pose(page, "arbre2")).to_have_count(0)
    page.keyboard.press("Control+y")
    page.keyboard.press("Control+y")
    expect(pose(page, "arbre2").locator(".fn-line")).to_have_count(2)
    enregistre(page)
    ecrit = sur_le_disque(d)
    assert ecrit["format"] == 8 and ecrit["items"][1] == {"id": "arbre1", "kind": "tree", "var": "choix", "x": 20, "y": 20, "design": "soft", "nodes": [{**NEUVES[0], "title": "La mienne"}]}
    assert ecrit["items"][0] == {"id": "texte", "kind": "tree", "var": "choix", "x": 300, "y": 20, "nodes": NEUVES} and ecrit["items"][2]["nodes"] == NEUVES
    assert verifie_le_projet(srv, "Arbres") == []


def test_regler_les_branches(atelier):  # noqa: F811
    """La fiche d'un arbre règle une branche à la fois, choisie dans la liste « Branche » ou d'un clic sur le canevas, qui la
    cerne et s'ouvre jusqu'à elle — le temps qu'on la règle : l'arbre se dessine ensuite comme au départ du programme. Son
    titre ; son nom, refusé s'il est mal fait ou déjà pris dans l'arbre ; grisée ; ouverte au départ. « Branche » en ajoute
    une après elle, « Sous-branche » dedans ; « Monter » et « Descendre » la déplacent parmi ses voisines ; « Ranger
    dedans » la met dans celle au-dessus d'elle, « Sortir » l'en sort ; « Supprimer » la retire, avec celles qu'elle
    contient. Un geste s'annule. Un arbre a cinq cents branches au plus, sur huit étages : au-delà, la fiche refuse."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[4]])
    assert dessine(page, "plan") == DESSIN                                                      # rien n'est choisi : comme au départ
    choisit(page, "plan")
    assert dessine(page, "plan") == ["▾ Moteur ■"] + DESSIN[1:] and not canevas(page)["modifie"]
    assert branches(page) == ["Moteur", "    Vitesse", "    Couple", "Pompe", "    Débit", "    Pression", "        amont", "        aval", "Journal"]
    assert fiche_lue(page, "vi-node-count", "vi-node-at", "vi-node-title", "vi-node-id", "vi-node-dimmed", "vi-node-open") == ["9 branches", "moteur", "Moteur", "moteur", "0", "1"]
    assert eteints(page) == ["vi-node-up", "vi-node-in", "vi-node-out"]
    # Une branche que l'arbre ne montre pas au départ : le canevas s'ouvre jusqu'à elle.
    regle(page, "vi-node-at", "aval")
    expect(fiche(page, "vi-node-id")).to_have_value("aval")
    assert dessine(page, "plan")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval ■", "· Journal"] and eteints(page) == ["vi-node-down"]
    assert fiche_lue(page, "vi-node-title", "vi-node-dimmed") == ["", "0"] and fiche(page, "vi-node-open").count() == 0          # elle n'en contient pas
    # Sur le canevas : un clic la choisit dans la fiche, un clic sur le vide ne garde rien d'ouvert.
    clique_la_branche(page, "plan", "couple")
    assert dessine(page, "plan") == ["▾ Moteur", "  · Vitesse", "  · Couple ■", "▸ Pompe", "· Journal"] and fiche_lue(page, "vi-node-at", "vi-node-dimmed") == ["couple", "1"]
    page.keyboard.press("Escape")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Projet « Arbres »")
    assert dessine(page, "plan") == DESSIN
    clique_la_branche(page, "plan", "vitesse")
    # Son titre, son nom.
    fiche_refaite(page, lambda: regle(page, "vi-node-title", "Tours par minute"))
    assert dessine(page, "plan")[1] == "  · Tours par minute ■"
    for nom, refus in (("é1", NOM_REFUSE), ("filaire2", NOM_REFUSE), ("2e", NOM_REFUSE), ("aval", "Dans cet arbre, une autre branche porte déjà le nom « aval ».")):
        fiche_refaite(page, lambda: regle(page, "vi-node-id", nom))
        expect(page.locator(".toast.error").last).to_have_text(refus)
        expect(fiche(page, "vi-node-id")).to_have_value("vitesse")
    fiche_refaite(page, lambda: regle(page, "vi-node-id", "tours"))
    fiche_refaite(page, lambda: regle(page, "vi-node-dimmed", "1"))
    assert fiche_lue(page, "vi-node-at", "vi-node-title", "vi-node-id", "vi-node-dimmed") == ["tours", "Tours par minute", "tours", "1"]
    fiche_refaite(page, lambda: regle(page, "vi-node-title", "  "))                             # un titre vidé : elle porte son nom
    assert dessine(page, "plan")[1] == "  · tours ■"
    # En ajouter : après elle, puis dedans — celle qui la reçoit est ouverte au départ.
    fiche_refaite(page, lambda: fiche(page, "vi-node-add").click())
    assert fiche_lue(page, "vi-node-at", "vi-node-title") == ["branche1", "Branche 1"] and dessine(page, "plan")[:4] == ["▾ Moteur", "  · tours", "  · Branche 1 ■", "  · Couple"]
    fiche_refaite(page, lambda: fiche(page, "vi-node-child").click())
    assert dessine(page, "plan")[2:5] == ["  ▾ Branche 1", "    · Branche 2 ■", "  · Couple"] and eteints(page) == ["vi-node-up", "vi-node-down", "vi-node-in"]
    # La sortir, la monter, la ranger dans celle au-dessus d'elle.
    fiche_refaite(page, lambda: fiche(page, "vi-node-out").click())
    assert dessine(page, "plan")[:5] == ["▾ Moteur", "  · tours", "  · Branche 1", "  · Branche 2 ■", "  · Couple"]
    fiche_refaite(page, lambda: fiche(page, "vi-node-up").click())
    assert dessine(page, "plan")[1:5] == ["  · tours", "  · Branche 2 ■", "  · Branche 1", "  · Couple"]
    fiche_refaite(page, lambda: fiche(page, "vi-node-in").click())
    assert dessine(page, "plan")[1:5] == ["  ▾ tours", "    · Branche 2 ■", "  · Branche 1", "  · Couple"]
    fiche_refaite(page, lambda: fiche(page, "vi-node-out").click())
    fiche_refaite(page, lambda: fiche(page, "vi-node-down").click())
    fiche_refaite(page, lambda: fiche(page, "vi-node-down").click())
    assert dessine(page, "plan")[1:5] == ["  · tours", "  · Branche 1", "  · Couple", "  · Branche 2 ■"] and eteints(page) == ["vi-node-down"]
    # Une branche se déplace avec celles qu'elle contient. La retirer les emporte ; la fiche règle sa voisine.
    regle(page, "vi-node-at", "pompe")
    expect(fiche(page, "vi-node-id")).to_have_value("pompe")
    fiche_refaite(page, lambda: regle(page, "vi-node-open", "1"))
    fiche_refaite(page, lambda: fiche(page, "vi-node-up").click())
    assert dessine(page, "plan")[:4] == ["▾ Pompe ■", "  · Débit", "  ▸ Pression", "▾ Moteur"] and fiche_lue(page, "vi-node-open") == ["1"]
    fiche_refaite(page, lambda: fiche(page, "vi-node-del").click())
    apres = ["▾ Moteur ■", "  · tours", "  · Branche 1", "  · Couple", "  · Branche 2", "· Journal"]
    assert dessine(page, "plan") == apres and fiche_lue(page, "vi-node-count") == ["6 branches"]
    page.keyboard.press("Control+z")
    expect(pose(page, "plan").locator(".fn-line")).to_have_count(9)
    page.keyboard.press("Control+y")
    expect(pose(page, "plan").locator(".fn-line")).to_have_count(6)
    enregistre(page)
    assert sur_le_disque(d)["items"][0]["nodes"] == [
        {"id": "moteur", "title": "Moteur", "open": True, "items": [{"id": "tours", "dimmed": True}, {"id": "branche1", "title": "Branche 1"}, {"id": "couple", "title": "Couple", "dimmed": True},
                                                                    {"id": "branche2", "title": "Branche 2"}]}, {"id": "journal", "title": "Journal"}]
    assert verifie_le_projet(srv, "Arbres") == []
    # Tout retirer : l'arbre le dit, et « Branche » en remet une.
    for _ in range(2):
        fiche_refaite(page, lambda: fiche(page, "vi-node-del").click())
    assert fiche_lue(page, "vi-node-count") == ["Aucune branche"] and pose(page, "plan").locator(".fe-tree").inner_text() == "aucune branche"
    assert eteints(page) == list(ACTIONS[1:]) and fiche(page, "vi-node-at").count() == 0
    fiche_refaite(page, lambda: fiche(page, "vi-node-add").click())
    assert dessine(page, "plan") == ["· Branche 1 ■"]
    # Cinq cents branches : rien ne s'ajoute plus. Huit étages : rien ne se range plus bas. Rien n'a changé.
    pile = {"id": "e8"}
    for n in range(7, 0, -1):
        pile = {"id": f"e{n}", "items": [pile]}
    ouvre_la_vue(srv, page, [{**ELEMENTS[4], "nodes": [pile, *({"id": f"b{k}"} for k in range(492))]}], nom="Plein")
    choisit(page, "plan")
    fiche(page, "vi-node-add").click()
    expect(page.locator(".toast.error").last).to_have_text("Un arbre a 500 branches au plus.")
    ouvre_la_vue(srv, page, [{**ELEMENTS[4], "nodes": [pile, {"id": "bas"}]}], nom="Profond")
    choisit(page, "plan")
    for branche, geste in (("e8", "vi-node-child"), ("bas", "vi-node-in")):
        regle(page, "vi-node-at", branche)
        expect(fiche(page, "vi-node-id")).to_have_value(branche)
        if branche == "bas":
            fiche_refaite(page, lambda: fiche(page, geste).click())                             # « bas » entre dans « e1 »…
            assert dessine(page, "plan")[-1] == "  · bas ■"
            continue
        fiche(page, geste).click()
        expect(page.locator(".toast.error").last).to_have_text("Un arbre a 8 étages au plus.")
        assert not canevas(page)["modifie"]


def test_les_branches_viennent_d_une_variable(atelier):  # noqa: F811
    """« Origine », dans la fiche : dessinées ici, ou données par un tableau de textes du VI — on ne choisit que
    parmi ceux-là. La fiche dit alors ce que vaut un chemin, et règle ce qui sépare ses morceaux ; le canevas dessine les
    branches de la valeur de départ de cette variable. Celles qu'on avait dessinées sont gardées : on y revient. « Tout
    ouvert » vaut pour les deux."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[4]])
    choisit(page, "plan")
    assert choix_de(page, "vi-nodes-from") == ["Dessinées ici", "mots", "mots lu", "chemins", "chemins lu"]
    fiche_refaite(page, lambda: regle(page, "vi-nodes-from", "mots"))
    assert dessine(page, "plan") == ["· un", "· deux"] and fiche(page, "vi-node-at").count() == 0 and fiche(page, "vi-node-add").count() == 0
    assert fiche_lue(page, "vi-sep", "vi-nodes-hint") == ["", "Un chemin par branche : « Moteur/Vitesse »"]
    assert pourquoi(page, "vi-nodes-hint") == "Ce texte donne la branche « Vitesse » de la branche « Moteur ». Le diagramme le reçoit quand on la choisit."
    fiche_refaite(page, lambda: regle(page, "vi-sep", "."))
    assert fiche_lue(page, "vi-nodes-hint") == ["Un chemin par branche : « Moteur.Vitesse »"]
    fiche_refaite(page, lambda: regle(page, "vi-unfolded", "1"))
    enregistre(page)
    assert sur_le_disque(d)["items"][0] == {**ELEMENTS[4], "more": ["mots"], "sep": ".", "unfolded": True} and verifie_le_projet(srv, "Arbres") == []
    fiche_refaite(page, lambda: regle(page, "vi-nodes-from", ""))
    assert dessine(page, "plan") == ["▾ Moteur ■", "  · Vitesse", "  · Couple", "▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval", "· Journal"]
    assert fiche(page, "vi-sep").count() == 0 and fiche(page, "vi-node-open").count() == 0                                # tout ouvert : rien à ouvrir au départ
    fiche_refaite(page, lambda: regle(page, "vi-unfolded", "0"))
    assert dessine(page, "plan") == ["▾ Moteur ■"] + DESSIN[1:]


def test_un_arbre_est_un_element_comme_un_autre(atelier):  # noqa: F811
    """Renommé, sa fiche règle toujours la même branche. Dupliqué, ou copié puis collé, il a les mêmes branches, à lui : en
    retirer une laisse celles de l'autre. Supprimé, Ctrl+Z le rend avec elles. Il s'agrandit, et ses lettres se règlent : ses
    lignes suivent."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[4]])
    choisit(page, "plan")
    regle(page, "vi-node-at", "journal")
    expect(fiche(page, "vi-node-id")).to_have_value("journal")
    fiche_refaite(page, lambda: regle(page, "vi-id", "menu-general"))
    assert fiche_lue(page, "vi-id", "vi-node-at") == ["menu-general", "journal"] and dessine(page, "menu-general")[-1] == "· Journal ■"
    fiche(page, "vi-dup").click()
    expect(fiche(page, "vi-id")).to_have_value("arbre1")
    assert dessine(page, "arbre1") == ["▾ Moteur ■"] + DESSIN[1:] and dessine(page, "menu-general") == DESSIN
    fiche_refaite(page, lambda: fiche(page, "vi-node-del").click())
    assert dessine(page, "arbre1") == ["▸ Pompe ■", "· Journal"] and dessine(page, "menu-general") == DESSIN
    page.locator(".vd-sheet").focus()
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    expect(fiche(page, "vi-id")).to_have_value("arbre2")
    assert dessine(page, "arbre2") == ["▸ Pompe ■", "· Journal"]
    page.keyboard.press("Delete")
    expect(pose(page, "arbre2")).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(pose(page, "arbre2").locator(".fn-line")).to_have_count(2)
    choisit(page, "arbre2")
    haut = "(b) => [b.offsetHeight, b.querySelector('.fn-line').offsetHeight]"
    assert pose(page, "arbre2").evaluate(haut) == [180, 24]
    fiche_refaite(page, lambda: regle(page, "vi-size", "20"))
    fiche_refaite(page, lambda: regle(page, "vi-h", "300"))
    assert pose(page, "arbre2").evaluate(haut) == [300, 34]
    enregistre(page)
    assert [(e["id"], len(e["nodes"])) for e in sur_le_disque(d)["items"]] == [("menu-general", 3), ("arbre1", 2), ("arbre2", 2)] and verifie_le_projet(srv, "Arbres") == []


def test_l_apercu_et_la_page_reprise(atelier, fenetre):  # noqa: F811
    """« Aperçu » joue les arbres sans compiler : on y ouvre une branche, on en choisit une, et le programme simulé reçoit son
    nom ; ceux dont un tableau donne les branches les prennent de lui. « Reprendre la page à la main » écrit chaque arbre
    comme une boîte qui dit ses branches (data-filaire), les variables par leur nom ; l'aperçu, puis le programme compilé
    jouent cette page de même."""
    srv, page, _ = atelier
    d = ouvre_la_vue(srv, page, [ELEMENTS[4], ELEMENTS[6], ELEMENTS[7]])
    vue = apercu(page)
    expect(vue.locator("#plan .fn-line")).to_have_count(5)
    chevron(vue, "plan", "pompe").click()
    ligne(vue, "plan", "debit").click()
    expect(ligne_simulee(page, "choix").locator("output")).to_have_text("debit")
    assert lu(vue, "plan")[3:5] == ["▾ Pompe", "  · Débit ● ◻"] and journal(page)[-1] == ["info", "« choix » ← debit"]
    # Reprise à la main : l'aperçu montre la page écrite.
    page.locator(".vd-tabs .tb", has_text=re.compile("^Dessin$")).click()
    fiche(page, "vw-take").click()
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    ecrite = fichier(d, "index.html")
    dits = {nom: m for nom, m in re.findall(r"""<div id="([\w-]+)"[^>]*data-filaire='([^']*)'""", ecrite.replace("&#39;", "’"))}
    assert '"kind":"tree"' in dits["plan"].replace(" ", "") and '"title":"Pression"' in dits["plan"].replace(": ", ":") and '"more":["chemins"]' in dits["suivi"].replace(" ", ""), dits
    vue = apercu(page)
    expect(vue.locator("#plan .fn-line")).to_have_count(5)
    page.locator(".vd-tabs .tb", has_text=re.compile("^Vue$")).click()
    enregistre(page)
    assert verifie_le_projet(srv, "Arbres") == []
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    i, fen, _ = fenetre(os.path.join(d, "build", "bin", "Arbres"))
    expect(fen.locator("#plan .fn-line")).to_have_count(5)
    ligne(fen, "plan", "vitesse").click()
    choisi(i, "vitesse")
    fen.evaluate("filaire.ecrire('chemins', ['a/vitesse', 'vitesse'])")
    expect(fen.locator("#suivi .fn-line.on")).to_have_text("vitesse")
    assert lu(fen, "suivi") == ["▸ a", "· vitesse ● ◻"]


# --- sur la face-avant d'un VI ---------------------------------------------------------------------------------------------------

# « plan », dessiné dans sa fiche, règle « choix » ; « luchoix » le montre parmi les branches que donne « chemins ».
SUR_LA_FEUILLE = [
    {"var": "choix", "style": "tree", "x": 20, "y": 20, "w": 240, "h": 200, "nodes": ARBRE},
    {"var": "chemins", "style": "table", "x": 280, "y": 20, "w": 240, "h": 110},
    {"var": "luchoix", "style": "tree", "x": 540, "y": 20, "w": 240, "h": 200, "more": ["chemins"]},
    {"var": "arreter", "x": 20, "y": 240}, {"var": "tours", "x": 280, "y": 240},
]


def ouvre_la_face(srv, page, panneau, mode="edit"):
    """Ouvre la face-avant d'un projet dont le VI principal est « releve », en « Modifier » d'office : rend ce que la page dit
    d'erreurs, liste qui se remplit."""
    ecrit(srv, page, "Arbres", {"Main": (*releve(), panneau)}, types=TYPES)
    face(page)
    if mode == "edit":
        modifier(page)
    erreurs = []
    page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    return erreurs


def sur_la_face(page, vid):
    """Les lignes que la feuille montre d'un arbre."""
    return boite(page, "v:" + vid).evaluate(LU)


def branche_de(page, vid, branche):
    return boite(page, "v:" + vid).locator(f'.fn-line[data-branch="{branche}"]')


def test_un_arbre_sur_une_face_avant(app):  # noqa: F811
    """Sur la face-avant d'un VI, « Utiliser » : on choisit une branche avant de lancer, et le VI part avec elle ; pendant
    qu'il tourne, chaque choix lui arrive, et l'indicateur, dont un tableau donne les branches, s'ouvre jusqu'à celle qu'il
    nomme. Arrêté, chacun garde ce qu'il montre."""
    srv, page = app
    erreurs = ouvre_la_face(srv, page, SUR_LA_FEUILLE, mode="use")
    assert sur_la_face(page, "choix") == DESSIN and sur_la_face(page, "luchoix") == []
    branche_de(page, "choix", "vitesse").click()
    ajout = boite(page, "v:chemins").locator(".ft-add")
    for chemin in ("Moteur/vitesse", "vitesse", "pompe/aval"):
        ajout.click()
        page.keyboard.type(chemin)
        page.keyboard.press("Enter")
    assert sur_la_face(page, "choix")[1] == "  · Vitesse ● ◻" and sur_la_face(page, "luchoix") == ["▸ Moteur", "· vitesse", "▸ pompe"]
    page.locator("#face-run").click()
    expect(branche_de(page, "luchoix", "vitesse")).to_have_class("fn-line on cur", timeout=120000)
    branche_de(page, "choix", "pompe").locator(".fn-mark").click()
    branche_de(page, "choix", "pression").locator(".fn-mark").click()
    # Le diagramme nomme une branche rangée dans une autre : l'indicateur s'ouvre jusqu'à elle.
    boite(page, "v:chemins").locator('.ft-row[data-r="2"] .ft-td').dblclick()
    page.keyboard.press("Control+a")
    page.keyboard.type("aval")
    page.keyboard.press("Enter")
    expect(branche_de(page, "luchoix", "aval")).to_have_count(1)
    branche_de(page, "choix", "aval").click()
    expect(branche_de(page, "luchoix", "aval")).to_have_class("fn-line on cur")
    page.locator("#face-stop").click()
    expect(page.locator("#face-state")).to_have_text("Arrêté")
    assert sur_la_face(page, "luchoix") == ["▸ Moteur", "· vitesse", "· aval ● ◻"]
    assert sur_la_face(page, "choix")[3:] == ["▾ Pompe", "  · Débit", "  ▾ Pression", "    · amont", "    · aval ● ◻", "· Journal"]
    assert erreurs == []


def test_regler_un_arbre_sur_la_feuille(app):  # noqa: F811
    """« Modifier » : un texte prend la forme d'un arbre par sa fiche, avec deux branches pour commencer. Un clic sur une
    branche, dans l'arbre choisi, la règle : la même fiche que dans une vue web. Ses branches peuvent venir d'un tableau que
    la feuille montre. Le VI reste au format de toute face-avant (42) : une forme n'est pas une donnée de plus. Tout
    s'annule."""
    srv, page = app
    erreurs = ouvre_la_face(srv, page, [*SUR_LA_FEUILLE[:2], {"var": "luchoix", "x": 540, "y": 20}])
    prend(page, "v:luchoix")
    assert [v for v, _ in options(page, "style")] == ["text", "tree", "web"]
    regle_la_face(page, "style", "tree")
    assert sur_la_face(page, "luchoix") == ["▾ Branche 1 ■", "  · Branche 2"] and champ(page, "node-dimmed").count() == 0
    assert [t for _, t in options(page, "nodes-from")] == ["Dessinées ici", "mots", "mots lu", "chemins", "chemins lu"]      # ceux que la feuille montre
    prend(page, "v:choix")
    b = branche_de(page, "choix", "couple").bounding_box()
    page.mouse.click(b["x"] + 60, b["y"] + b["height"] / 2)
    expect(champ(page, "node-id")).to_have_value("couple")
    assert sur_la_face(page, "choix") == ["▾ Moteur", "  · Vitesse", "  · Couple ■", "▸ Pompe", "· Journal"]
    expect(champ(page, "node-count")).to_have_text("9 branches")
    assert champ(page, "node-count").get_attribute("title") == "Sur 8 étages au plus. La feuille cerne celle qu'on règle ici ; un clic sur une autre, dans l'arbre choisi, la règle."
    regle_la_face(page, "node-dimmed", "0")
    champ(page, "node-child").click()
    expect(champ(page, "node-id")).to_have_value("branche1")
    assert sur_la_face(page, "choix")[2:4] == ["  ▾ Couple", "    · Branche 1 ■"]
    prend(page, "v:luchoix")
    regle_la_face(page, "nodes-from", "chemins")
    expect(champ(page, "nodes-hint")).to_have_text("Un chemin par branche : « Moteur/Vitesse »")
    assert champ(page, "nodes-hint").get_attribute("title") == "Ce texte donne la branche « Vitesse » de la branche « Moteur ». Le diagramme l'écrit pour la montrer."
    forme, lus = elements(page, srv, "Arbres")
    assert forme == 42 and lus["luchoix"]["more"] == ["chemins"] and lus["luchoix"]["style"] == "tree"
    assert lus["choix"]["nodes"][0]["items"][1] == {"id": "couple", "title": "Couple", "open": True, "items": [{"id": "branche1", "title": "Branche 1"}]}
    # « Utiliser » : l'arbre est comme au départ d'un programme, rien n'y est cerné.
    utiliser(page)
    assert sur_la_face(page, "choix") == ["▾ Moteur", "  · Vitesse", "  ▾ Couple", "    · Branche 1", "▸ Pompe", "· Journal"]
    modifier(page)
    for _ in range(3):
        page.keyboard.press("Control+z")
    expect(branche_de(page, "choix", "branche1")).to_have_count(0)
    assert erreurs == []


# --- l'aide ----------------------------------------------------------------------------------------------------------------------

def test_l_aide_dit_un_arbre(app):  # noqa: F811
    """« ? », dans la fiche d'un arbre posé sur une face-avant, mène au sujet « Face-avant », qui le dit : ce qu'il montre,
    comment on l'ouvre et on y choisit, à la souris et au clavier ; ce qu'en montre un indicateur ; ses branches, dessinées
    dans sa fiche ou données par un tableau de textes, un chemin par branche."""
    srv, page = app
    ouvre_la_face(srv, page, SUR_LA_FEUILLE)
    prend(page, "v:choix")
    page.locator("#inspector .insp-title-line .help-q").click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    corps = aide.locator(".help-body")
    for texte in ("la forme d'un texte qu'on choisit parmi des branches rangées les unes dans les autres", "le diagramme reçoit son nom", "le chevron, ou un double-clic, l'ouvre et la referme",
                  "→ ouvre, ← referme, puis remonte à la branche qui contient", "ouvre toutes les voisines", "des lettres vont au titre qui commence par elles",
                  "Un indicateur montre la branche que le diagramme nomme, et s'ouvre jusqu'à elle",
                  "« Branches », dans la fiche d'un arbre", "« Branche » et « Sous-branche » en ajoutent, « Monter », « Descendre », « Ranger dedans », « Sortir », « Supprimer »",
                  "ce que reçoit le diagramme, et qui ne sert qu'une fois dans l'arbre", "« Grisée », « Ouverte au départ »", "« Tout ouvert » les montre toutes dès le départ",
                  "« Origine », dans la fiche d'un arbre", "un chemin par branche, « Moteur/Vitesse » pour « Vitesse » dans « Moteur »", "L'arbre suit le tableau ; ce qu'on avait ouvert le reste",
                  "« Séparateur » remplace la barre oblique"):
        expect(corps).to_contain_text(texte)
    assert corps.locator("dd code").all_text_contents().count("*") == 1 and "`" not in corps.inner_text()
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
