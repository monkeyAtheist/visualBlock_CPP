"""Ce que l'utilisateur fait dans un tableur et dans un arbre, à l'écran (format 53 des VI, format 10 des vues) : une case
changée, une case choisie, une branche ouverte, une branche refermée. Dans la page d'un programme, jouée par Chromium, et sur
la face-avant d'un VI exécuté dans l'éditeur : ce qui s'annonce — chaque case d'un collage, d'une sélection qu'on vide —,
dans quel ordre, et ce qui ne s'annonce pas. Dans l'éditeur : ces gestes au menu d'une structure d'événements, les bornes
qu'ils donnent à un cadre, les champs de leurs VI de rappel dans la fiche d'un tableur et d'un arbre.

Ce que le cœur en lit, en vérifie et en génère est dans tests/test_gestes_cases.py ; la fenêtre de bureau, dans
tests/test_vue_bureau_tableur.py ; les autres gestes, dans tests/test_ui_gestes.py.

    python3 -m pytest tests/test_ui_gestes_cases.py
"""
import json
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

from harness import ROOT
from test_core import cli
from test_evenements import cadre, change
from test_face_avant import projet
from test_gestes import FERMEE, NOTE, geste
from test_gestes_cases import BRANCHES, CASES, PAS, banc, entier, rappel
from test_globales_ihm import globales
from test_ihm import avec_ihm
from test_rappels import GLOBALES, dessin, execute, quitter
from test_ui import activate, app, browser, center, open_vi, pin, saved_vi  # noqa: F401
from test_ui_evenements import evenements, nom_du_cadre, saved, structure as dessinee
from test_ui_face_avant import execute as execute_le_vi, face, modifier
from test_ui_gestes import bornes, champs, deplie, lignes, ouvre, sous_menu, titre as titre_du_cadre
from test_ui_proprietes import champ
from test_ui_rappels import NOUVEAU, choisit, element
from test_ui_structures import drag, save, spot
from test_ui_variables import count_requests, inspector
from test_ui_vue_dessinee import choisit as choisit_dans_la_vue, enregistre as enregistre_la_vue, ouvre_la_vue, sur_le_disque
from test_ui_vue_tableur import case, presse_papiers  # noqa: F401
from test_ui_vue_web import fenetre, ferme  # noqa: F401
from test_variables import rd, var, wr
from test_vue_tableur import ARBRE, VOIES
from test_vue_web import lit


@pytest.fixture(autouse=True)
def sans_fenetre(monkeypatch):
    """Aucun essai n'ouvre de navigateur de lui-même : le programme écrit l'adresse de sa page."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")


# --- dans la fenêtre du programme ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def programme_du_banc(tmp_path_factory):
    """Le programme du banc, compilé une fois."""
    d = banc(tmp_path_factory.mktemp("cases"))
    code, out = cli("build", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    return os.path.join(d, "build", "bin", "Banc")


class Journal:
    """Ce que « Noter » a écrit : événement|source|ligne|colonne|nom|touche, une ligne par geste."""

    def __init__(self, i):
        self.i = i
        self.i.page = ""                               # l'essai lit l'état sans se présenter comme une page de plus
        self.vues = 0

    def suit(self, *attendues):
        """Les gestes notés depuis la dernière fois, et eux seuls : « case changée|Voies|0|1|valeur », ce que le geste ne
        remplit pas sous-entendu."""
        n = self.vues + len(attendues)
        self.i.attend(lambda p: p.valeurs.get("g4", 0) >= n and p.valeurs.get("g5", "").count("\n") >= n)
        notes = self.i.valeurs["g5"].strip("\n").split("\n")[self.vues:]
        assert notes == [entier(x) for x in attendues], (notes, attendues)
        self.vues = n


TOUCHES = {"Haut": "ArrowUp", "Bas": "ArrowDown", "Gauche": "ArrowLeft", "Droite": "ArrowRight", "Entrée": "Enter", "Échap": "Escape", "Suppr": "Delete", "Début": "Home",
           "Espace": "Space", "Maj": "Shift", "Ctrl": "Control"}


def partie(page, cible):
    """Ce que nomme la cible d'un geste (PAS), dans la page : une case (« Voies/1/0 »), un titre, un rang, un bouton d'un
    tableur ; une branche (« Plan/3 »), son repère ; un bouton (« Remplir »)."""
    nom, *reste = cible.split("/")
    boite = page.locator("#" + nom)
    if not reste:
        return boite.locator(".fe-key")
    if reste == ["ajouter"]:
        return boite.locator(".ft-add")
    if len(reste) == 2 and reste[0] in ("titre", "rang", "retirer"):
        return boite.locator({"titre": f'.ft-th[data-c="{reste[1]}"] .ft-title', "rang": f'.ft-num[data-r="{reste[1]}"]', "retirer": f'.ft-del[data-r="{reste[1]}"]'}[reste[0]])
    if reste[1:] in ([], ["repere"]):
        return boite.locator(".fn-line").nth(int(reste[0])).locator(".fn-mark" if reste[1:] else ".fn-title")
    return case(page, nom, *reste)


def fait(page, gestes):
    """Des gestes d'un scénario (PAS), faits dans la page. Un clic dure le temps d'un doigt."""
    for geste_ in gestes.split(" "):
        verbe, quoi = geste_.split(":", 1)
        if verbe == "clic":
            partie(page, quoi).click(delay=60)
        elif verbe == "double":
            partie(page, quoi).dblclick()
        elif verbe == "touche":
            page.keyboard.press("+".join(TOUCHES.get(t, t.lower() if "+" in quoi and len(t) == 1 else t) for t in quoi.split("+")))
        elif verbe == "voir":
            expect(page.locator("#" + quoi.split("~")[0])).to_contain_text(quoi.split("~")[1])
        else:
            assert verbe in ("frapper", "taper", "attendre"), geste_
            if verbe != "attendre":                    # deux clics de Playwright n'en font pas un double
                page.keyboard.type(quoi)


@pytest.mark.parametrize("scenario", PAS)
def test_ce_que_font_un_tableur_et_un_arbre(programme_du_banc, fenetre, presse_papiers, scenario):  # noqa: F811
    """Une case changée, une case choisie, une branche ouverte ou refermée, dans la page d'un programme : ce qui s'annonce,
    dans quel ordre, et ce qui ne s'annonce pas (PAS, tests/test_gestes_cases.py ; la fenêtre de bureau fait de même,
    tests/test_vue_bureau_tableur.py)."""
    i, page, _ = fenetre(programme_du_banc, largeur=1000, hauteur=480, avant=presse_papiers)
    expect(page.locator("#Compte output")).to_have_text("0")
    note = Journal(i)
    for gestes, *attendues in PAS[scenario]:
        fait(page, gestes)
        note.suit(*attendues)
    page.locator("#Fin .fe-key").click()
    ferme(page)
    assert i.sortie() == 0


def test_un_appui_et_un_clic_dans_l_instant(programme_du_banc, fenetre):  # noqa: F811
    """Un doigt vif, un script appuient et relâchent dans la même milliseconde : le clavier vient au tableur, la case est
    choisie, puis c'est un clic, dans cet ordre. De même un appui, longtemps avant son relâchement : la case est déjà dite."""
    i, page, _ = fenetre(programme_du_banc, largeur=1000, hauteur=480)
    expect(page.locator("#Compte output")).to_have_text("0")
    page.evaluate("(v) => filaire.ecrire('voies', v)", VOIES)
    expect(page.locator("#Voies .ft-row")).to_have_count(3)
    note = Journal(i)
    note.suit("changement|voies")
    case(page, "Voies", 1, 1).click()
    note.suit("focus reçu|Voies", "case choisie|Voies|1|1|valeur", "clic|Voies")
    b = case(page, "Voies", 0, 2).bounding_box()
    page.mouse.move(b["x"] + 9, b["y"] + 9)
    page.mouse.down()
    note.suit("case choisie|Voies|0|0|nom")
    page.mouse.up()
    note.suit("clic|Voies")


def test_un_reglage_ecrit_par_le_programme(programme_du_banc, fenetre):  # noqa: F811
    """Un nœud « Propriétés » écrit le fond d'un tableur, que la page redessine : la case choisie le reste, sans que rien ne
    s'annonce. L'appuyer de nouveau n'en choisit pas une autre ; une flèche part d'elle."""
    i, page, _ = fenetre(programme_du_banc, largeur=1000, hauteur=480)
    expect(page.locator("#Compte output")).to_have_text("0")
    note = Journal(i)
    case(page, "Grille", 1, 2).click()
    note.suit("case choisie|Grille|1|2|2")
    page.locator("#Teinter .fe-key").click()
    expect(page.locator("#Grille .fe-table")).to_have_css("background-color", "rgb(255, 224, 138)")
    choisie = page.locator("#Grille .ft-td.cur")
    expect(choisie).to_have_count(1)
    assert (choisie.get_attribute("data-r"), choisie.get_attribute("data-c")) == ("1", "2")
    case(page, "Grille", 1, 2).click()
    fait(page, "touche:Gauche")
    note.suit("case choisie|Grille|1|1|1")


# --- dans l'éditeur -----------------------------------------------------------------------------------------------------------

# Un tableur que l'utilisateur règle, un autre qui est un indicateur, un arbre.
RANGEES = [var("grille", "grille", "f64[][]", "in", [[1, 2], [3, 4]]), var("mesures", "mesures", "f64[]", "out", [1, 2, 3]), var("branche", "branche", "string", "in", "")]
FACE = [{"var": "grille", "style": "table", "x": 20, "y": 20, "w": 260, "h": 140}, {"var": "mesures", "style": "table", "x": 20, "y": 200, "w": 260, "h": 140},
        {"var": "branche", "style": "tree", "x": 320, "y": 20, "w": 220, "h": 200, "nodes": ARBRE}, {"var": "stop", "x": 320, "y": 260}]
ACCES = [rd("rg", "grille", 200, 340), wr("wm", "mesures", 200, 380), rd("rb", "branche", 200, 420)]
OFFERTES = ("cell", "pick", "open", "fold")


def test_une_case_et_une_branche_au_menu(app):  # noqa: F811
    """Le menu d'un cadre a quatre gestes de plus, à part des autres — « Fenêtre fermée », qui les suit, est dans
    tests/test_ui_fenetres_editeur.py — : une case changée, une case choisie, qui n'offrent que
    ce que l'IHM montre en tableur ; une branche ouverte, une branche refermée, que ses arbres. Sans tableur ni arbre, ils
    disent comment en avoir un. La fenêtre entière n'en a aucun. Le cadre prend les bornes du geste : la ligne, la colonne et
    son nom ; de la branche, le nom seul. Le VI prend le format 53, et le quitte avec le dernier."""
    srv, page = app
    ouvre(srv, page, [cadre([change("stop")]), cadre([FERMEE])], elements=FACE, noeuds=ACCES, variables=RANGEES)
    titre_du_cadre(page).dblclick()
    menu = page.locator(".menu.event-menu")
    dites = lignes(menu)
    assert [x[0] for x in dites[dites.index("Geste") + 1:dites.index("Programme")]] == [
        "Clic", "Double clic", "Touche", "Focus reçu", "Focus perdu", "Case changée", "Case choisie", "Branche ouverte", "Branche refermée", "Fenêtre fermée"], dites
    assert menu.evaluate("(m) => [...m.children].filter((e) => e.matches('.menu-sep')).map((e) => e.nextElementSibling.dataset.key || e.nextElementSibling.textContent)") == [
        "Geste", "gesture-cell", "gesture-open", "gesture-shut", "Programme"]
    page.keyboard.press("Escape")
    offre = {}
    for sorte in OFFERTES:
        offre[sorte] = lignes(sous_menu(page, sorte))
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
        expect(page.locator(".menu")).to_have_count(0)
    tableurs, arbres = ["Variable", ["grille", False, ""], ["mesures", False, ""]], ["Variable", ["branche", False, ""]]
    assert offre == {"cell": tableurs, "pick": tableurs, "open": arbres, "fold": arbres}, offre

    sous_menu(page, "cell").locator('[data-key="event-cell-grille"]').click()
    expect(nom_du_cadre(page)).to_have_text("stop, grille (case changée)")
    ordre = lambda: [t for t in bornes(page) if t != "ms"]                                                   # noqa: E731
    assert ordre() == ["L", "C", "n", "év", "ab", "v", "av", "t"], ordre()
    drag(page, spot(page, "E", "row", "inner"), center(pin(page, "wm", "in")))                               # une ligne ne va pas dans un tableau : le fil le dit
    expect(dessinee(page).locator(".wire")).to_have_count(1)
    page.keyboard.press("Control+z")
    expect(dessinee(page).locator(".wire")).to_have_count(0)
    save(page)
    assert (evenements(srv)[0], saved(srv)["format"]) == ([change("stop"), geste("cell", var="grille")], 53)
    # Coché dans le menu ; retiré, puis une branche, dont le cadre n'a que le nom.
    assert ["grille", True, ""] in lignes(sous_menu(page, "cell"))
    page.locator('.menu.sub [data-key="event-cell-grille"]').click()
    expect(nom_du_cadre(page)).to_have_text("stop")
    save(page)
    assert saved(srv)["format"] < 53
    sous_menu(page, "open").locator('[data-key="event-open-branche"]').click()
    sous_menu(page, "fold").locator('[data-key="event-fold-branche"]').click()
    expect(dessinee(page).locator(".frame-switch title")).to_have_text(
        "Ce cadre traite : stop : valeur changée ; branche : branche ouverte, branche refermée. Passer au cadre précédent ou suivant")
    assert ordre() == ["n", "év", "ab", "v", "av", "t"], ordre()
    save(page)
    assert (evenements(srv)[0][1:], saved(srv)["format"]) == ([geste("open", var="branche"), geste("fold", var="branche")], 53)

    # Un élément qui n'est plus un tableur : plus rien à offrir, et le menu dit pourquoi.
    ouvre(srv, page, [cadre([change("stop")]), cadre([FERMEE])], elements=[{**FACE[0], "style": "text"}, FACE[3]], noeuds=ACCES, variables=RANGEES)
    for sorte, dit in (("cell", "Aucun tableur sur l'IHM : c'est une forme des tableaux, dans leur fiche"), ("fold", "Aucun arbre sur l'IHM : c'est une forme des textes, dans leur fiche")):
        assert lignes(sous_menu(page, sorte)) == [[dit, False, ""]], lignes(sous_menu(page, sorte))
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
        expect(page.locator(".menu")).to_have_count(0)


def test_les_champs_d_un_tableur_et_d_un_arbre(app):  # noqa: F811
    """La fiche d'un tableur a « À une case changée » et « À une case choisie », sans qu'on ait à déplier les autres
    événements ; celle d'un indicateur, le second seul ; celle d'un arbre, « À une branche ouverte » et « À une branche
    refermée ». « Nouveau VI… » donne au VI les entrées que ce geste remplit. Un élément qui change de forme garde ses VI, et
    sa fiche dit qu'ils ne sont plus appelés. Dans la vue web, la même fiche ; la vue prend le format 10."""
    srv, page = app
    modele = dessin([{"id": "Tableau", "kind": "table", "var": "voies", "x": 20, "y": 20, "w": 260, "h": 140}, {"id": "Plan", "kind": "tree", "var": "lieu", "x": 320, "y": 20, "w": 200, "h": 200, "nodes": ARBRE}])
    d = ouvre(srv, page, [cadre([change("stop")])], elements=[FACE[0], {**FACE[1], "onCell": "Noter"}, *FACE[2:]], noeuds=ACCES, variables=RANGEES,
              Noter=rappel(("Événement", "string")), modele={**modele, "vars": [{"var": "voies", "role": "control"}, {"var": "lieu", "role": "control"}]},
              partagees=[{"id": "g1", "name": "voies", "type": "f64[]", "default": [1, 2]}, {"id": "g2", "name": "lieu", "type": "string", "default": ""}])
    face(page)
    modifier(page)
    choisit(page, "v:grille")
    if inspector(page, "fa-events").get_attribute("aria-expanded") == "true":
        deplie(page, False)
    assert champs(page) == [["on", ""], ["onClick", ""], ["onCell", ""], ["onPick", ""]], champs(page)
    aides = json.loads(lit(ROOT, "resources", "ihm.elements.json"))["events"]
    assert champ(page, "fa-onCell") == ("À une case changée", aides["onCell"]["hint"]) and champ(page, "fa-onPick") == ("À une case choisie", aides["onPick"]["hint"])
    # Un indicateur, dont le fichier nomme un VI « À une case changée » : la fiche dit pourquoi il n'est pas appelé, et l'ôte.
    choisit(page, "v:mesures")
    assert champs(page) == [["onClick", ""], ["onCell", "Noter"], ["onPick", ""]], champs(page)
    expect(inspector(page, "fa-onCell-none")).to_have_text("Un indicateur n'appelle pas ce VI : l'utilisateur n'en change pas les cases.")
    inspector(page, "fa-onCell").select_option("")
    expect(inspector(page, "fa-onCell")).to_have_count(0)
    assert champs(page) == [["onClick", ""], ["onPick", ""]], champs(page)
    choisit(page, "v:branche")
    assert champs(page) == [["on", ""], ["onClick", ""], ["onOpen", ""], ["onFold", ""]], champs(page)
    choisit(page, "v:stop")
    deplie(page)
    assert [k for k, _ in champs(page)] == ["on", "onClick", "onDouble", "onKey", "onFocus", "onBlur"], champs(page)

    # Un VI neuf, pour chacun : son nom, ses entrées, ce que dit sa description.
    nom_du_vi = page.locator("dialog input, .dialog input").first
    for cle, evenement, propose, entrees, dit in (
            ("v:grille", "onCell", "À une case changée de grille", [("valeur", "f64[][]"), ("ligne", "i32"), ("colonne", "i32"), ("nom de la colonne", "string")], "change une case de « grille »"),
            ("v:mesures", "onPick", "À une case choisie de mesures", [("valeur", "f64[]"), ("ligne", "i32"), ("colonne", "i32"), ("nom de la colonne", "string")], "choisit une case de « mesures »"),
            ("v:branche", "onOpen", "À une branche ouverte de branche", [("branche", "string")], "ouvre une branche de « branche »"),
            ("v:branche", "onFold", "À une branche refermée de branche", [("branche", "string")], "referme une branche de « branche »")):
        if page.locator(".tab.active").get_attribute("title") != "Evt / Main":
            page.locator('.tab[title="Evt / Main"]').click()
        expect(page.locator(".face-sheet")).to_have_class(re.compile(r"\bediting\b"))
        choisit(page, cle)
        inspector(page, "fa-" + evenement).select_option(label=NOUVEAU)
        expect(nom_du_vi).to_have_value(propose)
        page.keyboard.press("Enter")
        expect(page.locator(".tab.active")).to_have_attribute("title", f"Evt / {propose}")
        vi = saved_vi(srv, "Evt", propose)
        assert [(v["name"], v["type"]) for v in vi["variables"]] == [("source de l'événement", "string"), *entrees, ("instant (ms)", "i32")], vi["variables"]
        assert dit in vi["description"], vi["description"]
    page.locator('.tab[title="Evt / Main"]').click()

    # Un texte à la place du tableur : son VI reste nommé, et la fiche dit qu'il n'est pas appelé.
    choisit(page, "v:grille")
    inspector(page, "fa-style").select_option("text")
    expect(inspector(page, "fa-onCell-none")).to_have_text("Cet élément n'est pas un tableur : ce VI n'est pas appelé.")
    expect(inspector(page, "fa-onPick")).to_have_count(0)
    save(page)
    assert saved(srv)["format"] == 53

    ouvre_la_vue(page, "Evt")
    choisit_dans_la_vue(page, "Tableau")
    deplie(page, False, "vi")
    assert champs(page, "vi") == [["on", ""], ["onClick", ""], ["onCell", ""], ["onPick", ""]], champs(page, "vi")
    inspector(page, "vi-onCell").select_option("Noter")
    expect(inspector(page, "vi-onCell-open")).to_have_count(1)
    choisit_dans_la_vue(page, "Plan")
    assert champs(page, "vi") == [["on", ""], ["onClick", ""], ["onOpen", ""], ["onFold", ""]], champs(page, "vi")
    enregistre_la_vue(page)
    garde = sur_le_disque(d)
    assert (garde["format"], garde["items"][0].get("onCell")) == (10, "Noter")


def face_qui_note(root):
    """Un projet, « Evt », dont la face-avant du VI principal a deux tableurs et un arbre ; « Noter » y est appelé à chaque geste."""
    appelle = {"on": NOTE, "onKey": NOTE}
    items = [{**FACE[0], **appelle, **CASES}, {**FACE[1], "onPick": NOTE}, {**FACE[2], **BRANCHES}, {"var": "stop", "style": "button", "action": "latch-release", "text": "Quitter", "x": 320, "y": 260, "on": "Quitter"},
             {"global": "g5", "x": 580, "y": 20, "w": 320, "h": 300}, {"global": "g4", "x": 580, "y": 340}]
    noter = rappel(("Événement", "string"), ("source", "string"), ("ligne", "i32"), ("colonne", "i32"), ("nom", "string"), ("touche", "string"))
    noeuds, fils, variables, _ = execute([], RANGEES)
    return globales(projet(root, {"Main": (noeuds, fils, variables, items), "Noter": noter, "Quitter": quitter()}, nom="Evt"), GLOBALES)


def test_la_face_avant_dans_sa_fenetre(tmp_path, fenetre):  # noqa: F811
    """La face-avant du VI principal, dans la fenêtre du programme : les mêmes gestes, d'un tableur et d'un arbre, y sont dits
    de même. Un élément s'y nomme par sa variable."""
    d = avec_ihm(face_qui_note(str(tmp_path)), {"on": True, "title": "Evt", "zone": {"x": 0, "y": 0, "w": 920, "h": 420}, "end": "close"})
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "Evt"), largeur=920, hauteur=420)
    note = Journal(i)
    element(page, "v:grille").locator('.ft-td[data-r="0"][data-c="1"]').click(delay=60)
    note.suit("case choisie|grille|0|1|1")
    page.keyboard.type("8")
    note.suit("touche|grille|8")
    page.keyboard.press("Enter")
    note.suit("changement|grille", "touche|grille|Entrée", "case changée|grille|0|1|1", "case choisie|grille|1|1|1")
    element(page, "v:mesures").locator('.ft-td[data-r="2"][data-c="0"]').click(delay=60)
    note.suit("case choisie|mesures|2|0|Valeur")
    element(page, "v:branche").locator('.fn-line[data-branch="pompe"] .fn-mark').click(delay=60)
    note.suit("branche ouverte|branche|pompe")
    element(page, "v:stop").locator(".fe-key").click()
    assert i.sortie(20) == 0, i.erreurs


def test_sur_la_face_avant_d_un_vi_execute_dans_l_editeur(app):  # noqa: F811
    """Un VI exécuté depuis sa face-avant, dans l'éditeur, entend les mêmes gestes, une fois lancé. La case choisie avant le
    lancement ne s'annonce pas après."""
    srv, page = app
    face_qui_note(srv.workspace)
    page.reload()
    page.wait_for_selector(".tab.active")
    if page.locator(".tree-row.project.current").get_attribute("data-project") != "Evt":
        activate(page, "Evt")
    open_vi(page, "Main", project="Evt")
    count_requests(page)
    face(page)
    la_case = lambda cle, r, c: element(page, cle).locator(f'.ft-td[data-r="{r}"][data-c="{c}"]')           # noqa: E731
    la_case("v:grille", 0, 1).click()
    execute_le_vi(page, "En cours…")
    vues = []

    def suit(*attendues):
        vues.extend(entier(x) for x in attendues)
        expect(element(page, "g:g4").locator("output")).to_have_text(str(len(vues)))
        assert element(page, "g:g5").locator(".fe-box").text_content().strip().split("\n") == vues

    la_case("v:grille", 0, 1).click()
    la_case("v:grille", 1, 0).click()
    suit("case choisie|grille|1|0|0")
    page.keyboard.type("8")
    suit("touche|grille|8")
    page.keyboard.press("Enter")
    suit("changement|grille", "touche|grille|Entrée", "case changée|grille|1|0|0")
    la_case("v:mesures", 2, 0).click()
    suit("case choisie|mesures|2|0|Valeur")
    element(page, "v:branche").locator('.fn-line[data-branch="pompe"] .fn-mark').click()
    suit("branche ouverte|branche|pompe")
    element(page, "v:stop").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_l_exemple(tmp_path, fenetre):  # noqa: F811
    """DemoCases dans sa fenêtre. Une mesure tapée : la dernière colonne des verdicts, le nombre de contrôles, n'avance qu'à sa
    ligne, et « dernier geste » nomme la case où l'on arrive. Une pièce ouverte montre sa branche provisoire, puis ses cotes ;
    refermée et rouverte, les mêmes. « Quitter » finit le programme."""
    d = str(tmp_path / "DemoCases")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoCases"), d)
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    i, page, _ = fenetre(os.path.join(d, "build", "bin", "DemoCases"), largeur=1000, hauteur=340)
    controles = lambda *attendus: [expect(case(page, "verdicts", r, 2)).to_have_text(str(n)) for r, n in enumerate(attendus)]                   # noqa: E731
    dit = lambda texte: expect(page.locator("#geste")).to_contain_text(texte)                               # noqa: E731
    controles(1, 1, 1, 1, 1)
    fait(page, "clic:releve/1/3")
    dit("case choisie : mesurée, ligne 1")
    fait(page, "frapper:45,02 touche:Entrée")
    dit("case choisie : mesurée, ligne 2")
    expect(case(page, "verdicts", 1, 1)).to_have_text("bonne")
    controles(1, 2, 1, 1, 1)
    branche = lambda titre_: page.locator("#pieces .fn-line", has_text=titre_)                                # noqa: E731
    cotes = lambda n: expect(page.locator("#pieces .fn-line", has_text=re.compile("Alésage|Entraxe|Épaisseur|…"))).to_have_count(n)              # noqa: E731
    cotes(0)
    for n in (3, 0, 3):
        branche("Carter").locator(".fn-mark").click()
        dit("branche ouverte : Carter" if n else "branche refermée : Carter")
        cotes(n)
        page.wait_for_timeout(500)                     # deux clics rapprochés au même endroit en feraient un double
    expect(branche("…")).to_have_count(0)
    page.locator("#quitter button").click()
    assert i.sortie(20) == 0, i.erreurs
