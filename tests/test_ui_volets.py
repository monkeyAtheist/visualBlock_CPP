"""Les volets de l'éditeur (Playwright + Chromium) : les colonnes qui se replient et se tirent, la boîte à outils — les blocs d'un
diagramme, les éléments d'une face-avant ou d'une vue web —, les sections d'une fiche, le « ? » qui explique.

    python3 -m pytest tests/test_ui_volets.py

Ce que la suite garde :
- une colonne repliée laisse à son bord une bande qui nomme ses volets, et les rouvre d'un clic ; le panneau du bas laisse la
  rangée de ses onglets ; le navigateur retient ce qui est replié, et la largeur qu'on a donnée à chaque colonne ;
- les deux volets de gauche se replient l'un sans l'autre ; une page qui n'a rien à prendre à gauche rend toute la colonne à
  l'arborescence ;
- la palette d'éléments est la même sur une face-avant et sur une vue web : mêmes familles, mêmes noms, mêmes gestes ;
- poser une forme sur une face-avant crée la variable qu'elle montre, son accès sur le diagramme et son élément, d'un geste
  qui s'annule d'un coup ; une variable qui a déjà son élément s'y choisit, ou s'y déplace ;
- une section repliée le reste, d'un bloc à l'autre et d'une séance à l'autre ;
- le « ? » ouvre l'explication, qui se referme à Échap, au clic ailleurs, à un second clic ; le nom d'un réglage mène à sa
  commande ;
- aucune fiche des exemples n'écrase une commande ni ne dépasse de sa colonne ;
- aucune page de projet n'est plus large que sa feuille : un tableau trop large se plie.
"""
import os
import re

import pytest
from playwright.sync_api import expect

from test_core import cli, make_project, node, wire
from test_globales_ihm import globales
from test_macros import write_macros
from test_ui import activate, app, box_of, browser, open_vi, saved_vi, unfold  # noqa: F401
from test_ui_execution import select_structure
from test_ui_extraction import prepared
from test_ui_face_avant import ecrit, execute, face, item, modifier, place
from test_ui_interface import BANDE
from test_ui_structures import save
from test_ui_vue_dessinee import familles
from test_variables import const, rd, var, wr


def tire(page, quoi, dx):
    """Tire de côté la limite d'une colonne."""
    b = box_of(page.locator(quoi))
    x, y = b["x"] + b["width"] / 2, b["y"] + 300
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx / 2, y, steps=3)
    page.mouse.move(x + dx, y, steps=3)
    page.mouse.up()


def largeur(page, quoi):
    return round(box_of(page.locator(quoi))["width"])


def recharge(page):
    page.reload()
    page.wait_for_selector(".node")


def bande(page, cote):
    """Les noms que porte la bande d'une colonne repliée."""
    return page.locator(f"#{cote}-strip .strip-name").all_inner_texts()


# --- les colonnes ------------------------------------------------------------------------------------------------------------

def test_replier_et_rouvrir_une_colonne(app):
    """Le bouton de sa tête replie une colonne : une bande étroite reste au bord de la fenêtre, avec le nom de ses volets.
    Un clic sur un nom la rouvre sur ce volet ; le bouton du haut de la bande, telle qu'elle était. Le panneau du bas garde
    la rangée de ses onglets : l'un d'eux le rouvre."""
    srv, page = app
    open_vi(page, "Main")
    feuille = page.locator("#canvas-wrap")
    large = box_of(feuille)
    page.locator("#fold-left").click()
    expect(page.locator("#left")).to_be_hidden()
    expect(page.locator("#left-strip")).to_be_visible()
    assert bande(page, "left") == ["Workspace", "Blocs"] and largeur(page, "#left-strip") == BANDE
    assert box_of(feuille)["x"] == BANDE and box_of(feuille)["width"] > large["width"] + 200
    page.locator("#left-strip .strip-name", has_text="Blocs").click()
    expect(page.locator("#palette .pal-item").first).to_be_visible()
    expect(page.locator("#left-strip")).to_be_hidden()
    assert box_of(feuille) == large

    # Un volet replié sous son titre se rouvre avec la colonne, par son nom ; par le bouton du haut, il reste comme il était.
    page.locator("#palette-title").click()
    expect(page.locator("#palette")).to_be_hidden()
    page.locator("#fold-left").click()
    page.locator("#left-strip .strip-open").click()
    expect(page.locator("#tree")).to_be_visible()
    expect(page.locator("#palette")).to_be_hidden()
    page.locator("#fold-left").click()
    page.locator("#left-strip .strip-name", has_text="Blocs").click()
    expect(page.locator("#palette")).to_be_visible()

    page.locator("#fold-right").click()
    expect(page.locator("#right")).to_be_hidden()
    assert bande(page, "right") == ["Propriétés"] and largeur(page, "#right-strip") == BANDE
    assert page.locator('#sb-panels [data-panel="right"]').get_attribute("aria-pressed") == "false"
    page.locator("#right-strip .strip-name").click()
    expect(page.locator("#inspector")).to_be_visible()

    page.locator("#fold-dock").click()
    expect(page.locator("#dock .dock-body")).to_be_hidden()
    expect(page.locator("#fold-dock")).to_be_hidden()
    assert page.locator(".dock-tabs button").all_inner_texts()[0] == "Console" and box_of(feuille)["height"] > large["height"] + 100
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_be_visible()
    assert box_of(feuille) == large


def test_les_deux_volets_de_gauche(app):
    """Le titre d'un volet de gauche le replie, à la souris comme au clavier : l'autre prend la place. C'est retenu. Sur une
    page qui n'a rien à prendre à gauche, il n'y a plus que l'arborescence, sur toute la hauteur : son titre ne la replie
    pas."""
    srv, page = app
    open_vi(page, "Main")
    colonne = box_of(page.locator("#left"))
    arbre, blocs = page.locator("#tree-panel .panel-title"), page.locator("#palette-title")
    haut = box_of(page.locator("#palette"))["height"]
    arbre.click()
    expect(page.locator("#tree")).to_be_hidden()
    expect(page.locator("#left-resize")).to_be_hidden()
    expect(arbre).to_have_attribute("aria-expanded", "false")
    assert box_of(page.locator("#palette"))["height"] > haut + 100
    recharge(page)
    expect(page.locator("#tree")).to_be_hidden()
    arbre.focus()
    page.keyboard.press("Enter")
    expect(page.locator("#tree")).to_be_visible()
    blocs.click()
    expect(page.locator("#palette")).to_be_hidden()
    expect(page.locator("#palette-search")).to_be_hidden()
    assert box_of(page.locator("#tree-panel"))["height"] > colonne["height"] - 40
    blocs.click()
    assert box_of(page.locator("#palette"))["height"] == haut

    # La page des types : rien à y prendre.
    page.locator('.tree-row.types[data-project="Demo"]').click()
    expect(page.locator("#palette-panel")).to_be_hidden()
    assert round(box_of(page.locator("#tree-panel"))["height"]) == round(colonne["height"]) and bande(page, "left") == ["Workspace"]
    arbre.click()
    expect(page.locator("#tree")).to_be_visible()
    page.locator('.tab[title="Demo / Main"]').click()
    expect(page.locator("#palette .pal-item").first).to_be_visible()
    # Replié sur un diagramme, le workspace revient sur une telle page, et se replie de nouveau au retour.
    arbre.click()
    expect(page.locator("#tree")).to_be_hidden()
    page.locator(".tab", has_text="Types").click()
    expect(page.locator("#tree")).to_be_visible()
    page.locator('.tab[title="Demo / Main"]').click()
    expect(page.locator("#palette .pal-item").first).to_be_visible()
    expect(page.locator("#tree")).to_be_hidden()


def test_une_compilation_refusee_rouvre_le_panneau_du_bas(app):
    """Replié, le panneau du bas revient de lui-même quand il a quelque chose à dire : une compilation refusée l'ouvre sur les
    erreurs qui l'arrêtent."""
    srv, page = app
    prepared(srv, page, "Refus", {"Main": ([node("somme", "num.add", 200, 100)], [], [])})
    page.locator("#fold-dock").click()
    expect(page.locator("#dock .dock-body")).to_be_hidden()
    page.keyboard.press("F5")
    expect(page.locator("#pane-errors .diag.error").first).to_be_visible()
    expect(page.locator('#dock .dock-tabs button[data-tab="errors"]')).to_have_attribute("aria-selected", "true")


def test_un_onglet_de_plus_en_bas(app):
    """Un module ajoute son onglet au panneau du bas (addDockTab) : le volet qu'il remplit, et ses commandes à droite des
    onglets, tant que le sien est affiché. Replié, le panneau garde la rangée : l'onglet le rouvre."""
    srv, page = app
    page.evaluate("""async () => {
      const [{ addDockTab }, { h }] = [await import('/js/dock.js'), await import('/js/util.js')];
      const volet = addDockTab('essai', 'Essai', (outils) => outils.append(h('button', { class: 'mini', 'data-key': 'essai-vider' }, 'Vider')));
      volet.append(h('p', {}, 'Rien encore'));
    }""")
    onglets, outils = page.locator("#dock .dock-tabs button"), page.locator("#dock-tools")
    assert onglets.last.inner_text() == "Essai" and onglets.last.get_attribute("aria-selected") == "false"
    expect(page.get_by_text("Rien encore")).to_be_hidden()
    expect(outils.locator('[data-key="essai-vider"]')).to_have_count(0)
    onglets.last.click()
    expect(page.get_by_text("Rien encore")).to_be_visible()
    expect(page.locator("#pane-console")).to_be_hidden()
    expect(outils.locator("button")).to_have_text(["Vider"])
    onglets.first.click()
    expect(page.get_by_text("Rien encore")).to_be_hidden()
    expect(outils.locator('[data-key="essai-vider"]')).to_have_count(0)
    page.locator("#fold-dock").click()
    expect(page.locator("#dock .dock-body")).to_be_hidden()
    expect(outils).to_be_hidden()
    onglets.last.click()
    expect(page.get_by_text("Rien encore")).to_be_visible()
    expect(outils.locator("button")).to_have_text(["Vider"])


@pytest.mark.parametrize("projet", ("DemoFichiers", "DemoBibliotheque"))
def test_la_rangee_du_bas_dans_une_fenetre_etroite(app, projet):
    """Les onglets du panneau du bas et les commandes de celui qu'on regarde tiennent sur une ligne ; quand la place manque, les
    commandes passent dessous. Rien ne se recouvre ni ne sort, avec les cinq onglets d'un projet qui a des fichiers de code comme
    avec le bouton d'une bibliothèque sans programme cible. « Replier » ne change pas de place."""
    srv, page = app
    activate(page, projet)
    open_vi(page, "Main", projet)
    expect(page.locator("#dock .dock-tabs button:visible")).to_have_count(5 if projet == "DemoFichiers" else 4)
    mesure = """() => {
      const place = (e) => e.getBoundingClientRect(), rangee = place(document.querySelector('.dock-head'));
      const vus = [...document.querySelectorAll('.dock-tabs button, #dock-tools > button, #dock-tools .args, #fold-dock')].filter((e) => e.offsetParent);
      const nom = (e) => e.title || e.textContent;
      const dehors = vus.filter((e) => place(e).left < rangee.left || place(e).right > rangee.right || place(e).bottom > rangee.bottom).map(nom);
      const dessus = vus.flatMap((x, k) => vus.slice(k + 1).filter((y) => place(x).left < place(y).right && place(y).left < place(x).right
        && place(x).top < place(y).bottom && place(y).top < place(x).bottom).map((y) => `${nom(x)} / ${nom(y)}`));
      const [onglet, commande, replier] = ['.dock-tabs button', '#dock-tools button', '#fold-dock'].map((s) => place(document.querySelector(s)));
      const mots = document.querySelector('#dock-tools .tool-field > span');
      return { dehors, dessus, dessous: commande.top >= onglet.bottom, replier: [Math.round(rangee.right - replier.right), Math.round(replier.top - rangee.top)],
        libelle: mots && mots.innerText.trim(), coupe: !!mots && (mots.scrollWidth > mots.clientWidth + 1 || place(mots).height > 24) };
    }"""
    dessous, libelles = {}, {}
    for large in range(1440, 620, -20):
        page.set_viewport_size({"width": large, "height": 700})
        vu = page.evaluate(mesure)
        assert (vu["dehors"], vu["dessus"], vu["replier"], vu["coupe"]) == ([], [], [8, 1], False), (large, vu)
        dessous[large], libelles[large] = vu["dessous"], vu["libelle"]
    assert not dessous[1440] and not dessous[1280] and dessous[900], dessous
    # Son nom en entier quand il tient, un mot sinon : il ne se coupe pas. Une bibliothèque sans programme cible n'a pas d'arguments.
    assert (libelles[1440], libelles[1280]) == ((None, None) if projet == "DemoBibliotheque" else ("Arguments du programme", "Arguments")), libelles


def test_une_barre_n_a_pas_de_groupe_vide(app):
    """La barre d'une page s'écrit d'un trait, avec ses conditions : un groupe dont aucun bouton n'est là ne laisse ni sa place
    ni son trait (barGroup, fillBar)."""
    _, page = app
    assert page.evaluate("""async () => {
      const { viewBar, fillBar, barGroup, barButton } = await import('/js/bar.js');
      const bouton = (cle) => barButton(cle, cle, { icon: 'open' });
      const montre = (barre) => [...barre.children].map((g) => [g.getAttribute('aria-label'), [...g.children].map((b) => b.dataset.key)]);
      const barre = viewBar('Essai', barGroup('Un', bouton('un'), null), barGroup('Rien', null, false), null, [barGroup('Deux', [bouton('deux'), bouton('trois')])]);
      return [montre(barre), montre(fillBar(barre, null, barGroup('Trois', bouton('quatre'))))];
    }""") == [[["Un", ["un"]], ["Deux", ["deux", "trois"]]], [["Trois", ["quatre"]]]]


def test_la_largeur_des_colonnes(app):
    """La limite d'une colonne se tire, entre des bornes ; un double-clic lui rend sa largeur. Le navigateur la retient, et
    une fenêtre étroite ne laisse pas une colonne prendre la feuille. Elle a sa place entre les deux : elle ne recouvre
    le bord ni de la colonne ni de la feuille."""
    srv, page = app
    open_vi(page, "Main")
    assert (largeur(page, "#left"), largeur(page, "#right")) == (245, 280)
    assert page.evaluate("""() => {
      const place = (id) => document.querySelector(id).getBoundingClientRect();
      const dessus = (x, id) => !!document.elementFromPoint(x, 300)?.closest(id);
      return [dessus(place('#left').right - 1, '#left'), dessus(place('#center').left + 1, '#center'),
              dessus(place('#center').right - 1, '#center'), dessus(place('#right').left + 1, '#right')];
    }""") == [True] * 4
    feuille = box_of(page.locator("#canvas-wrap"))
    tire(page, "#left-edge", 80)
    tire(page, "#right-edge", -60)
    assert (largeur(page, "#left"), largeur(page, "#right")) == (325, 340)
    assert round(box_of(page.locator("#canvas-wrap"))["width"]) == round(feuille["width"]) - 140
    recharge(page)
    assert (largeur(page, "#left"), largeur(page, "#right")) == (325, 340)
    tire(page, "#left-edge", -400)
    assert largeur(page, "#left") == 180
    tire(page, "#left-edge", 600)
    assert largeur(page, "#left") == round(min(520, 0.36 * page.viewport_size["width"]))
    page.set_viewport_size({"width": 900, "height": 700})
    assert largeur(page, "#left") <= 0.36 * 900 + 1 and box_of(page.locator("#canvas-wrap"))["width"] > 200
    page.set_viewport_size({"width": 1440, "height": 954})
    for bord in ("#left-edge", "#right-edge"):
        b = box_of(page.locator(bord))
        page.mouse.dblclick(b["x"] + b["width"] / 2, b["y"] + 200)
    assert (largeur(page, "#left"), largeur(page, "#right")) == (245, 280)
    recharge(page)
    assert (largeur(page, "#left"), largeur(page, "#right")) == (245, 280)


# --- la boîte à outils -----------------------------------------------------------------------------------------------------------

def test_la_boite_a_outils_suit_la_page(app):
    """Les blocs sur un diagramme, les éléments sur une face-avant ou une vue web : le même volet, son titre et sa recherche.
    Chacune garde ce qu'on y cherchait. Les familles se replient, et le restent ; une recherche les traverse, sans accents
    ni majuscules."""
    srv, page = app
    open_vi(page, "Main")
    titre, cherche = page.locator("#palette-title"), page.locator("#palette-search")
    expect(titre).to_have_text("Blocs")
    expect(cherche).to_have_attribute("placeholder", "Rechercher un bloc")
    # Un sous-titre ne redit pas le titre de sa section, celle des variables du VI y comprise.
    lus = page.evaluate("""() => [...document.querySelectorAll('#palette .sec')].map((s) => [
      s.querySelector('.sec-title').textContent, [...s.querySelectorAll('.pal-sub')].map((e) => e.textContent), s.querySelectorAll('.pal-item').length])""")
    par_titre = {titre_: (sous, n) for titre_, sous, n in lus}
    assert par_titre["Variables existantes"][0] == [] and par_titre["Variables existantes"][1] > 0, par_titre["Variables existantes"]
    assert par_titre["Variables"][0] == ["Créer", "Graphes", "Arguments", "Appel"] and [t for t, sous, _ in lus if t in sous] == []
    # Ce qu'on a fait défiler reste où on l'avait mis, d'une boîte à l'autre.
    defile = page.locator("#palette")
    defile.evaluate("(p) => { p.scrollTop = 240; }")
    face(page)
    expect(titre).to_have_text("Éléments")
    assert defile.evaluate("(p) => p.scrollTop") == 0
    page.keyboard.press("Control+e")
    expect(titre).to_have_text("Blocs")
    assert defile.evaluate("(p) => p.scrollTop") == 240
    cherche.fill("racine")
    racines = ["Racine carrée", "Racine cubique", "Racine n-ième"]
    expect(page.locator("#palette .pal-name")).to_have_text(racines)
    face(page)
    expect(titre).to_have_text("Éléments")
    expect(cherche).to_have_value("")
    assert familles(page) == ["Variables du VI", "Mes éléments", "Commandes", "Indicateurs", "Décor", "Traits et formes", "Conteneurs", "Fenêtres"]
    cherche.fill("GLISSIERE")
    expect(page.locator(".vd-pal .pal-name")).to_have_text(["Glissière horizontale", "Glissière verticale"])
    cherche.fill("conteneurs")                                                  # une famille se cherche aussi par son nom
    expect(page.locator(".vd-pal .pal-name")).to_have_text(["Panneau", "Onglets"])
    cherche.fill("zzz")
    expect(page.locator(".vd-side")).to_have_text("Aucun élément ne correspond à cette recherche.")
    page.keyboard.press("Control+e")
    expect(cherche).to_have_value("racine")
    expect(page.locator("#palette .pal-name")).to_have_text(racines)
    face(page)
    expect(cherche).to_have_value("zzz")
    cherche.fill("")

    # Les familles : repliée ici, repliée là.
    page.locator(".vd-side .sec-title", has_text="Commandes").click()
    expect(page.locator('.vd-pal[data-kind="knob"]')).to_be_hidden()
    ici = page.locator('.vd-pal[data-kind]:not([data-kind="menu"], [data-kind="label"], [data-kind="frame"])').evaluate_all(
        "(l) => l.map((e) => [e.dataset.kind, e.dataset.role, e.textContent])")
    unfold(page, "DemoVueEcrans")
    page.locator('.tree-row.view[data-project="DemoVueEcrans"]').click()
    expect(page.locator(".vd-sheet .vue-item").first).to_be_visible()
    expect(titre).to_have_text("Éléments")
    expect(page.locator('.vd-pal[data-kind="knob"]')).to_be_hidden()
    # Les mêmes éléments sous les mêmes noms ; la vue web a en plus une image, un bloc HTML, et de quoi changer d'écran ou de fenêtre.
    la = page.locator(".vd-pal[data-kind]").evaluate_all("(l) => l.map((e) => [e.dataset.kind, e.dataset.role, e.textContent])")
    assert [e for e in la if e in ici] == ici and {e[0] for e in la} - {e[0] for e in ici} == {"menu", "label", "frame", "image", "html", "nav", "goto", "goto-popup"}
    page.reload()
    expect(page.locator(".vd-side")).to_be_visible()
    expect(page.locator('.vd-pal[data-kind="knob"]')).to_be_hidden()
    page.locator(".vd-side .sec-title", has_text="Commandes").click()
    expect(page.locator('.vd-pal[data-kind="knob"]')).to_be_visible()


# --- la palette d'une face-avant ---------------------------------------------------------------------------------------------------

def variables(vi):
    return {v["name"]: v for v in vi["variables"]}


def acces(vi, vid):
    """Les accès d'une variable sur le diagramme d'un VI."""
    return [n["props"]["access"] for n in vi["diagram"]["nodes"] if n["type"] == "var" and n["props"]["var"] == vid]


def element(vi, cle):
    """Un élément neuf de la face-avant enregistrée, sans sa place ni sa famille de design : celle des éléments neufs."""
    it = next(x for x in vi["panel"]["items"] if cle in (x.get("var"), x.get("id"), x.get("global")))
    assert it["design"] == "soft", it
    return {k: v for k, v in it.items() if k not in ("var", "x", "y", "design")}


def pal(page, forme, role=""):
    return page.locator(f'.vd-pal[data-kind="{forme}"][data-role="{role}"]')


def feuille(page):
    return page.locator(".face-sheet:not(.vd-sheet)")


def simple(srv, page, nom="Pose", **kw):
    """Un VI qui additionne : a et b entrent, somme sort ; « gain » n'est que lu, « trace » n'est qu'écrit, sans élément."""
    noeuds = [rd("ra", "a", 40, 40), rd("rb", "b", 40, 100), node("add", "num.add", 240, 60), wr("ws", "somme", 420, 64),
              rd("rg", "gain", 40, 200), wr("wt", "trace", 240, 200)]
    fils = [wire(1, ("ra", "out"), ("add", "x")), wire(2, ("rb", "out"), ("add", "y")), wire(3, ("add", "out"), ("ws", "in")), wire(4, ("rg", "out"), ("wt", "in"))]
    ecrit(srv, page, nom, {"Main": (noeuds, fils, [var("a", "a", "f64", "in", 0), var("b", "b", "f64", "in", 0), var("somme", "somme", "f64", "out", 0),
                                                   var("gain", "gain", "f64", "local", 1), var("trace", "trace", "f64", "local", 0)])}, **kw)
    face(page)


def test_poser_une_forme_cree_sa_variable(app):
    """Un clic sur une forme de la palette la pose à une place libre de la face-avant, avec la variable qu'elle montre : une
    variable locale du type de la forme, nommée d'après elle, et son accès sur le diagramme — une lecture pour une
    commande, une écriture pour un indicateur. La feuille passe en « Modifier », l'élément est choisi. Un seul Ctrl+Z
    retire le tout. Glissée, la forme arrive où on la lâche, et dans le panneau qu'elle vise."""
    srv, page = app
    simple(srv, page)
    assert familles(page) == ["Variables du VI", "Mes éléments", "Commandes", "Indicateurs", "Décor", "Traits et formes", "Conteneurs", "Fenêtres"]
    expect(feuille(page)).not_to_have_class(re.compile(r"\bediting\b"))
    pal(page, "slider", "control").click()
    expect(feuille(page)).to_have_class(re.compile(r"\bediting\b"))
    expect(page.locator("#inspector .insp-title")).to_contain_text("glissière")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    expect(page.locator(".toast")).to_have_text("« glissière » est créée, une variable locale. Sa lecture est posée sur le diagramme, sous le reste.")
    expect(page.locator(".face-item.selected .fs-slider")).to_have_count(1)
    expect(page.locator(".vd-pal[data-var] .pal-name")).to_have_text(["a", "b", "somme", "gain", "trace", "glissière"])
    page.keyboard.press("Control+z")
    expect(page.locator(".face-item")).to_have_count(3)
    expect(page.locator(".vd-pal[data-var] .pal-name")).to_have_text(["a", "b", "somme", "gain", "trace"])

    # Rien ne se recouvre : deux formes, l'une d'un clic, l'autre au clavier.
    pal(page, "slider", "control").click()
    expect(page.locator(".face-item")).to_have_count(4)
    pal(page, "led", "indicator").focus()
    page.keyboard.press("Enter")
    expect(page.locator(".face-item")).to_have_count(5)
    boites = page.locator(".face-item").evaluate_all("(l) => l.map((e) => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.right, r.bottom]; })")
    for i, a in enumerate(boites):
        for b in boites[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)

    # Glisser : un panneau, puis un voyant dedans, un graphe dehors.
    pal(page, "panel").drag_to(feuille(page), target_position={"x": 500, "y": 250})
    panneau = page.locator(".face-item.decor-panel")
    expect(panneau).to_have_count(1)
    b, f = box_of(panneau), box_of(feuille(page))
    assert abs(b["x"] + b["width"] / 2 - f["x"] - 500) <= 10 and abs(b["y"] + 20 - f["y"] - 250) <= 10
    pal(page, "led", "indicator").drag_to(feuille(page), target_position={"x": 500, "y": 330})
    expect(panneau.locator(".face-item .fs-led")).to_have_count(1)
    pal(page, "chart", "indicator").click()
    expect(page.locator(".face-item .fs-chart")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Pose", "Main")
    v = variables(vi)
    assert {n: (v[n]["type"], v[n]["scope"], acces(vi, v[n]["id"])) for n in v if n not in ("a", "b", "somme", "gain", "trace")} == {
        "glissière": ("f64", "local", ["read"]), "voyant": ("bool", "local", ["write"]), "voyant 2": ("bool", "local", ["write"]), "graphe déroulant": ("f64", "local", ["write"])}
    assert element(vi, v["glissière"]["id"]) == {"role": "control", "style": "slider"}
    assert element(vi, v["voyant 2"]["id"]) == {"in": next(x["id"] for x in vi["panel"]["items"] if x.get("kind") == "panel")}
    assert element(vi, v["graphe déroulant"]["id"]) == {"style": "chart"}


def test_poser_les_variables_du_vi(app):
    """La palette d'une face-avant commence par les variables du VI : celles qui y sont déjà en gris — un clic les choisit, les
    glisser les amène là. Une variable locale s'y pose, en commande si le diagramme ne fait que la lire, en indicateur
    sinon ; une variable cachée revient. « + » en crée une, avec le nom, le type et le rôle qu'on lui donne ; les
    variables globales du projet ont leur famille."""
    srv, page = app
    simple(srv, page)
    ligne = lambda nom: page.locator(".vd-pal[data-var]", has=page.get_by_text(nom, exact=True))  # noqa: E731
    dessus = page.locator(".vd-pal[data-var].vd-used .pal-name")
    expect(dessus).to_have_text(["a", "b", "somme"])
    ligne("b").click()
    expect(item(page, "b")).to_have_class(re.compile(r"\bselected\b"))
    expect(page.locator("#inspector .insp-title")).to_contain_text("b")
    ligne("gain").click()
    expect(dessus).to_have_text(["a", "b", "somme", "gain"])
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — flottant (DBL)")
    ligne("trace").drag_to(feuille(page), target_position={"x": 600, "y": 300})
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    x, y = place(page, "trace")
    assert abs(x + 75 - 600) <= 10 and abs(y + 20 - 300) <= 10, (x, y)
    # Déjà posée, elle vient où on la lâche : elle n'a qu'un élément.
    ligne("a").drag_to(feuille(page), target_position={"x": 640, "y": 120})
    x, y = place(page, "a")
    assert abs(x + 75 - 640) <= 10 and abs(y + 20 - 120) <= 10, (x, y)
    expect(item(page, "a")).to_have_count(1)
    # Retirée de la face-avant, une sortie y est cachée ; la palette la remet.
    ligne("somme").click()
    page.locator('#inspector [data-key="fa-del"]').click()
    expect(item(page, "somme")).to_have_count(0)
    expect(dessus).to_have_text(["a", "b", "gain", "trace"])
    ligne("somme").click()
    expect(item(page, "somme")).to_have_count(1)

    # Une variable de plus.
    page.locator('.vd-side [data-key="fa-new-var"]').click()
    boite = page.locator(".dialog")
    expect(boite.locator("h3")).to_have_text("Créer une variable")
    assert boite.locator(".dialog-text").inner_text().split("\n")[0].startswith("Variable locale de « Main ».")
    boite.locator('[data-key="nv-name"]').fill("gain")
    boite.locator(".btn.primary").click()
    expect(boite.locator(".field-error")).to_have_text("« gain » est déjà une variable du VI : elle est dans la palette.")
    boite.locator('[data-key="nv-name"]').fill("marche")
    boite.locator('[data-key="dataType"]').select_option("bool")
    boite.locator('[data-key="nv-role"]').select_option("control")
    boite.locator(".btn.primary").click()
    expect(boite).to_have_count(0)
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — booléen")
    save(page)
    vi = saved_vi(srv, "Pose", "Main")
    v = variables(vi)
    assert (v["marche"]["type"], v["marche"]["scope"], acces(vi, v["marche"]["id"])) == ("bool", "local", ["read"])
    assert element(vi, "gain") == {"role": "control"} and element(vi, "trace") == {} and element(vi, v["marche"]["id"]) == {"role": "control"}


def test_poser_une_variable_globale_et_les_decors(app):
    """Les variables globales du projet, si le projet en a : un clic en pose une, en indicateur. Le « ? » de leur famille dit ce
    qu'elles sont, et mène au sujet de l'aide. Les décors de la palette sont ceux du menu de la feuille : un texte, un cadre,
    un panneau, des onglets, une barre de menus."""
    srv, page = app
    simple(srv, page)
    globales(os.path.join(srv.workspace, "Pose"), [{"id": "g1", "name": "consigne", "type": "f64", "default": 2.5}, {"id": "g2", "name": "pas", "type": "f64", "default": 0.1, "const": True}])
    page.reload()
    expect(page.locator(".vd-side")).to_be_visible()
    assert familles(page)[:2] == ["Variables du VI", "Variables globales"]
    # Chacune a le signe de sa portée, comme dans l'arborescence, et dit au survol ce qu'elle est.
    for v, nom, sorte, signe in (("g1", "consigne", "variable globale du projet", "M0.5 5.5h10"), ("g2", "pas", "constante du projet", "M2.5 4h6")):
        ligne = page.locator(f'.vd-pal[data-var="{v}"]')
        expect(ligne).to_have_attribute("title", f"« {nom} », {sorte} (flottant (DBL)) : un indicateur. Cliquez pour la montrer, ou glissez-la sur la feuille")
        expect(ligne.locator("svg path")).to_have_attribute("d", re.compile(re.escape(signe)))
    page.get_by_role("button", name="Explication : Variables globales").click()
    page.locator(".ask-bubble").get_by_role("button", name="En savoir plus").click()
    expect(page.locator(".ask-bubble")).to_have_count(0)
    expect(page.locator(".help-window .help-topic.active")).to_have_attribute("data-topic", "globales")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    page.locator('.vd-pal[data-var="g1"]').click()
    expect(page.locator('.face-item[data-key="g:g1"]')).to_have_count(1)
    expect(page.locator("#inspector .insp-kind")).to_have_text("Indicateur — flottant (DBL)")
    for n, decor in enumerate(("label", "frame", "panel", "tabs"), 1):
        pal(page, decor).click()
        expect(page.locator(".face-item.decor")).to_have_count(n)
    pal(page, "menu").click()
    expect(page.locator(".face-item.decor-menu")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Pose", "Main")
    assert sorted(x["kind"] for x in vi["panel"]["items"] if "kind" in x) == ["frame", "menu", "panel", "tabs", "text"]
    assert next(x for x in vi["panel"]["items"] if x.get("global") == "g1").get("role") is None


def test_ce_qu_on_prend_dans_la_palette_repond_au_clavier(app):
    """Ce qu'un clic dans la palette pose, ou choisit s'il y est déjà, prend le clavier : les flèches le déplacent, Suppr le
    retire. Sur une face-avant comme sur une vue web."""
    srv, page = app
    simple(srv, page)
    choisi = page.locator(".face-item.selected")

    def pousse_et_retire(reste):
        expect(choisi).to_have_count(1)
        avant, la = choisi.get_attribute("style"), box_of(choisi)
        page.keyboard.press("ArrowRight")
        expect(choisi).not_to_have_attribute("style", avant)
        ici = box_of(choisi)
        assert ici["x"] > la["x"] and abs(ici["y"] - la["y"]) < 1, (la, ici)
        page.keyboard.press("Delete")
        expect(page.locator(".face-item")).to_have_count(reste)

    pal(page, "slider", "control").click()
    expect(page.locator(".face-item")).to_have_count(4)
    pousse_et_retire(3)
    page.locator(".vd-pal[data-var]", has=page.get_by_text("b", exact=True)).click()
    expect(item(page, "b")).to_have_class(re.compile(r"\bselected\b"))
    pousse_et_retire(2)

    unfold(page, "DemoVueEcrans")
    page.locator('.tree-row.view[data-project="DemoVueEcrans"]').click()
    expect(page.locator(".vd-sheet .vue-item").first).to_be_visible()
    combien = page.locator(".face-item").count()
    pal(page, "slider", "control").click()
    expect(page.locator(".face-item")).to_have_count(combien + 1)
    pousse_et_retire(combien)
    page.locator(".vd-pal.vd-used").first.click()                              # une vue montre une variable autant de fois qu'on veut
    expect(page.locator(".face-item")).to_have_count(combien + 1)
    pousse_et_retire(combien)


def test_toutes_les_formes_posees_se_compilent(app):
    """Chaque forme de la palette, posée d'un clic : sa variable, son type, son élément — l'horloge n'en prend pas, elle montre
    l'heure du PC. Puis les traits et les formes. Le projet se vérifie sans erreur, et le VI s'exécute seul, avec ces commandes
    et ces indicateurs."""
    srv, page = app
    simple(srv, page, nom="Tout")
    formes = page.locator('.vd-side [data-key="sec-pal-controls"] .vd-pal, .vd-side [data-key="sec-pal-indicators"] .vd-pal')
    noms = formes.evaluate_all("(l) => l.map((e) => [e.dataset.kind, e.dataset.role])")
    assert len(noms) == 34
    for n, (forme, role) in enumerate(noms, 1):
        pal(page, forme, role).click()
        expect(page.locator(".face-item")).to_have_count(3 + n)
        expect(page.locator("#inspector .insp-kind")).to_contain_text("Commande" if role == "control" else "Indicateur")
        assert page.locator(f".face-item.selected .fs-{forme.removesuffix('-v').removesuffix('-file')}").count() == 1, (forme, role)
    dessins = page.locator('.vd-side [data-key="sec-pal-drawings"] .vd-pal')
    assert dessins.count() == 10
    for n in range(10):
        dessins.nth(n).click()
        expect(page.locator(".face-item.decor .fd-art")).to_have_count(n + 1)
    save(page)
    d = os.path.join(srv.workspace, "Tout")
    code, sortie = cli("check", d)
    assert code == 0, sortie
    vi = saved_vi(srv, "Tout", "Main")
    assert len(vi["variables"]) == 5 + 32 and all(len(acces(vi, v["id"])) == 1 for v in vi["variables"])
    assert [i["kind"] for i in vi["panel"]["items"] if "kind" in i] == ["clock", "web", *["line"] * 3, *["shape"] * 6, "frame"]
    page.locator("#face-use").click()
    execute(page)


def test_rien_ne_se_pose_tant_que_le_vi_tourne(app):
    """Tant que le VI s'exécute seul, sa palette est grisée : un clic n'y pose rien. Il s'arrête, elle revient."""
    srv, page = app
    attente = {"id": "L", "type": "while", "x": 160, "y": 40, "w": 360, "h": 200, "tunnels": [],
               "frames": [{"nodes": [const("c", "i32", 20, 20, 20), node("at", "time.wait", 160, 30), rd("rf", "fin", 160, 110)],
                           "wires": [wire(1, ("c", "out"), ("at", "ms")), wire(2, ("rf", "out"), ("L", "stop"))]}]}
    ecrit(srv, page, "Tourne", {"Main": ([attente], [], [var("fin", "fin", "bool", "in", False)])})
    face(page)
    expect(page.locator(".vd-side")).not_to_have_class(re.compile(r"\boff\b"))
    page.locator("#face-run").click()
    expect(page.locator("#face-state")).to_have_text("En cours…", timeout=120000)
    expect(page.locator(".vd-side")).to_have_class(re.compile(r"\boff\b"))
    pal(page, "led", "indicator").scroll_into_view_if_needed()
    b = box_of(pal(page, "led", "indicator"))
    page.mouse.click(b["x"] + 20, b["y"] + 8)
    assert page.locator(".face-item").count() == 1
    page.locator("#face-stop").click()
    expect(page.locator(".vd-side")).not_to_have_class(re.compile(r"\boff\b"))
    pal(page, "led", "indicator").click()
    expect(page.locator(".face-item")).to_have_count(2)


# --- les fiches ------------------------------------------------------------------------------------------------------------------

def test_une_section_repliee_le_reste(app):
    """Le titre d'une section de la fiche la replie ; elle l'est encore sur la fiche d'un autre bloc qui l'a, et après un
    rechargement de la page. Rien n'est modifié."""
    srv, page = app
    open_vi(page, "Main")
    entrees = page.locator("#inspector .sec", has=page.locator(".sec-title", has_text="Entrées"))
    page.locator('.node[data-id="n3"]').click(position={"x": 30, "y": 8})
    expect(entrees.locator(".sec-body")).to_be_visible()
    entrees.locator(".sec-title").click()
    expect(entrees.locator(".sec-body")).to_be_hidden()
    expect(entrees.locator(".sec-title")).to_have_attribute("aria-expanded", "false")
    autre = page.locator(".node", has_text="Concaténer").first
    b = box_of(autre)
    page.mouse.click(b["x"] + 30, b["y"] + 8)
    expect(page.locator("#inspector .insp-title")).to_contain_text("Concaténer")
    expect(entrees.locator(".sec-body")).to_be_hidden()
    recharge(page)
    page.locator('.node[data-id="n3"]').click(position={"x": 30, "y": 8})
    expect(entrees.locator(".sec-body")).to_be_hidden()
    entrees.locator(".sec-title").click()
    expect(entrees.locator(".sec-body")).to_be_visible()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    # Les boutons de l'élément entier, au bas de sa fiche, ne sont à aucune section : la dernière repliée, ils restent.
    open_vi(page, "Banc", project="DemoFaceAvant")
    face(page)
    modifier(page)
    page.locator(".face-item:not(.decor)").first.click(position={"x": 4, "y": 4})
    derniere = page.locator("#inspector .sec").last
    derniere.locator(".sec-title").click()
    expect(derniere.locator(".sec-body")).to_be_hidden()
    expect(page.locator('#inspector [data-key="fa-del"]')).to_be_visible()


def test_le_point_d_interrogation(app):
    """Une fiche montre des noms et des valeurs ; le « ? » d'une ligne, qui paraît quand on s'en approche, ouvre son explication.
    Un second clic la referme, comme Échap ou un clic ailleurs ; une autre la remplace. Il ne prend pas le clavier au
    passage d'un champ au suivant."""
    srv, page = app
    open_vi(page, "Banc", project="DemoFaceAvant")
    face(page)
    modifier(page)
    page.locator(".face-item:not(.decor)").first.click(position={"x": 4, "y": 4})
    lignes = page.locator("#inspector .insp-field", has=page.locator(".ask"))
    expect(lignes.first).to_be_visible()
    premiere, seconde = lignes.nth(0), lignes.nth(1)
    expect(premiere.locator(".ask")).to_have_css("opacity", "0")
    premiere.hover()
    expect(premiere.locator(".ask")).to_have_css("opacity", "1")
    premiere.locator(".ask").click()
    bulle = page.locator(".ask-bubble")
    expect(bulle).to_have_text(premiere.locator(".ask").get_attribute("title"))
    # L'explication se lit aussi au survol du nom et de la commande.
    assert premiere.evaluate("(l) => [...l.querySelectorAll('.insp-label, input, select, textarea')].map((e) => e.title)") == [premiere.locator(".ask").get_attribute("title")] * 2
    premiere.locator(".ask").click()
    expect(bulle).to_have_count(0)
    premiere.locator(".ask").click()
    seconde.hover()
    seconde.locator(".ask").click()
    expect(bulle).to_have_count(1)
    expect(bulle).to_have_text(seconde.locator(".ask").get_attribute("title"))
    page.keyboard.press("Escape")
    expect(bulle).to_have_count(0)
    premiere.hover()
    premiere.locator(".ask").click()
    page.locator("#inspector .insp-title").click()
    expect(bulle).to_have_count(0)
    assert page.locator("#inspector .insp-field .ask").evaluate_all("(l) => l.every((b) => b.tabIndex === -1)")


def test_une_bulle_par_dessus_une_fenetre(app):
    """Le « ? » d'un réglage, dans « Paramètres », ouvre sa bulle par-dessus la fenêtre. Échap referme la bulle, elle seule ; la
    fenêtre, au coup suivant. Une boîte de dialogue fait de même."""
    _, page = app
    bulle, fenetre = page.locator(".ask-bubble"), page.locator(".settings-window")
    page.locator("#btn-settings").click()
    expect(fenetre).to_be_visible()
    assert page.evaluate("document.activeElement.dataset.themeChoice") == "light"             # le clavier est au premier réglage, pas au « ? »
    # Un réglage par ligne : son nom, son « ? », de quoi le changer, où il est retenu ; aucune phrase.
    assert fenetre.locator(".set-row").evaluate_all("(l) => l.map((r) => r.firstChild.textContent + ' ' + r.lastChild.textContent)") == [
        "Thème? pour vous", "Police de l'interface? pour vous", "Grille de la feuille? pour vous", "Panneaux? sur ce poste"]
    point = fenetre.locator(".set-row", has_text="Police de l'interface").locator(".ask")
    point.click()
    expect(bulle).to_have_text(re.compile("^La police technique des plans, ou celle des fenêtres de Windows"))
    assert "suivent : leur largeur" in bulle.text_content() and bulle.evaluate(SIGNES_SEULS) == []
    assert bulle.evaluate("(b) => { const r = b.getBoundingClientRect(); return b.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); }")
    page.keyboard.press("Escape")
    expect(bulle).to_have_count(0)
    expect(fenetre).to_be_visible()
    page.keyboard.press("Escape")
    expect(fenetre).to_have_count(0)
    # Une boîte de dialogue qui porte un « ? ».
    page.evaluate("""async () => {
        const [{ askForm }, { ask }, { h }] = await Promise.all([import('/js/dialogs.js'), import('/js/ask.js'), import('/js/util.js')]);
        window.rendu = 'rien encore';
        askForm({ title: 'Essai', okLabel: 'Valider', build: () => [h('input', { type: 'text' }), ask('Une explication.')], submit: () => 'oui' }).then((v) => { window.rendu = v; });
    }""")
    page.locator(".dialog .ask").click()
    expect(bulle).to_have_text("Une explication.")
    page.keyboard.press("Escape")
    expect(bulle).to_have_count(0)
    assert page.evaluate("window.rendu") == "rien encore" and page.locator(".dialog").count() == 1
    page.keyboard.press("Escape")
    expect(page.locator(".dialog")).to_have_count(0)
    assert page.evaluate("window.rendu") is None


def test_un_signe_double_suit_son_mot(app):
    """Dans un texte qui va à la ligne, « : », « ; », « ! », « ? » et un guillemet fermant ne commencent pas une ligne, un guillemet
    ouvrant n'en finit pas une : l'aide, chaque sujet l'un après l'autre. Le texte garde ses espaces ordinaires : ce qu'on y copie
    se colle tel quel, jusque dans du C++."""
    _, page = app
    page.evaluate("async () => (await import('/js/help.js')).showHelp('faceavant')")
    expect(page.locator(".help-topic").first).to_be_visible()
    lus, seuls, insecables = page.evaluate("""async () => {
      const seuls = %s, lus = [], dit = [], insecables = [];
      for (const sujet of [...document.querySelectorAll('.help-topic')].map((e) => e.dataset.topic)) {
        document.querySelector(`.help-topic[data-topic="${sujet}"]`).click();
        await new Promise((fait) => requestAnimationFrame(fait));
        const corps = document.querySelector('.help-body');
        lus.push(corps.textContent.length);
        dit.push(...seuls(corps).map((x) => `${sujet} : …${x}…`));
        if (corps.textContent.includes('\\u00a0')) insecables.push(sujet);
      }
      return [lus, dit, insecables];
    }""" % SIGNES_SEULS)
    assert len(lus) >= 60 and min(lus) > 100, lus
    assert seuls == [], "\n".join(seuls)
    assert insecables == []
    # Ce qui est tenu : le signe et son mot, celui d'avant le texte compris ; d'un mot trop long pour une ligne, son bout.
    assert page.evaluate("""async () => {
      const { h } = await import('/js/util.js');
      const tenus = (...enfants) => [...h('p', {}, ...enfants).querySelectorAll('.tied')].map((e) => e.textContent);
      return [tenus('dit « oui » : fini ?'), tenus(h('b', {}, 'int'), ' : le compte'), tenus('/un/chemin/bien/trop/long/pour/tenir ; non'), tenus('rien')];
    }""") == [["« oui » :", "fini ?"], [" :"], ["op/long/pour/tenir ;"], []]


def test_un_nom_designe_sa_commande(app):
    """Le nom d'un réglage désigne sa commande, et non le « ? » qui la précède : un clic sur le nom y mène sans rien ouvrir, et
    un lecteur d'écran l'annonce sous ce nom seul. Une case à cocher s'annonce avec ce qu'elle dit."""
    srv, page = app
    open_vi(page, "Banc", project="DemoFaceAvant")
    face(page)
    modifier(page)
    page.locator(".face-item:not(.decor)").first.click(position={"x": 4, "y": 4})
    libelle = page.locator("#inspector").get_by_role("textbox", name="Libellé", exact=True)
    expect(libelle).to_have_count(1)
    page.locator("#inspector .insp-label", has_text="Libellé").first.click()
    expect(libelle).to_be_focused()
    expect(page.locator(".ask-bubble")).to_have_count(0)
    prepared(srv, page, "Tours", {"Main": ([node("b", "for", 200, 40, w=240, h=160)], [], [])})
    select_structure(page, "b")
    tours = page.locator("#inspector").get_by_role("checkbox", name="Tours En parallèle", exact=True)
    expect(tours).not_to_be_checked()
    page.locator("#inspector .insp-label", has_text="Tours").click()
    expect(tours).to_be_checked()


# --- les barres de défilement ------------------------------------------------------------------------------------------------

def test_des_barres_de_defilement_fines(app):
    """Les volets, les fiches, les menus de l'éditeur ont des barres fines, de la couleur du thème ; ce que montre un programme —
    une face-avant, le canevas d'une vue web — garde celles du système : elles y prennent la place qu'elles prendront dans sa
    fenêtre. Un écran qui n'en veut pas (les onglets) n'en a toujours pas."""
    srv, page = app
    simple(srv, page)
    barres = lambda ou: page.evaluate("(ou) => { const s = getComputedStyle(document.querySelector(ou)); return [s.scrollbarWidth, s.scrollbarColor]; }", ou)  # noqa: E731
    couleur = lambda: page.evaluate("() => { const e = document.body.appendChild(document.createElement('i')); e.style.color = 'var(--scroll)'; const c = getComputedStyle(e).color; e.remove(); return c; }")  # noqa: E731
    clair = couleur()
    for ou in ("#tree", "#palette", "#inspector", "#pane-console", "#page"):
        assert barres(ou) == ["thin", f"{clair} rgba(0, 0, 0, 0)"], ou
    assert barres("#tabs")[0] == "none"
    pal(page, "list", "indicator").click()
    expect(page.locator("#face .face-sheet .fe-list")).to_be_visible()
    assert barres("#face .face-sheet .fe-list") == barres("#face .face-sheet") == ["auto", "auto"]
    page.evaluate("async () => (await import('/js/store.js')).openView('DemoVueTableur')")
    expect(page.locator(".vd-sheet .vue-item").first).to_be_visible()
    assert page.evaluate("() => { const s = getComputedStyle(document.querySelector('.vd-page').shadowRoot.querySelector('.vd-sheet')); return [s.scrollbarWidth, s.scrollbarColor]; }") == ["auto", "auto"]
    page.evaluate("() => { document.documentElement.dataset.theme = 'dark'; }")
    assert couleur() != clair and barres("#tree")[1].startswith(couleur())


# --- les fiches --------------------------------------------------------------------------------------------------------------

# La place que prend une barre de défilement dans une fenêtre ordinaire : Chromium lancé par Playwright les cache.
AVEC_LES_BARRES = "#inspector, #page { border-right: 15px solid transparent; }"

# Les signes doubles d'un texte affiché qui commencent une ligne, et les guillemets ouvrants qui en finissent une.
SIGNES_SEULS = """(racine) => {
  const dit = [], textes = document.createTreeWalker(racine, NodeFilter.SHOW_TEXT);
  const haut = (n, k) => {
    const lettre = document.createRange();
    lettre.setStart(n, k);
    lettre.setEnd(n, k + 1);
    return lettre.getBoundingClientRect().top;
  };
  for (let n = textes.nextNode(); n; n = textes.nextNode()) {
    if (!n.parentElement.closest('p, dt, dd') || !n.parentElement.offsetParent) continue;
    for (const m of n.data.matchAll(/\\S(?= [:;!?»])|«(?= \\S)/g)) {
      if (haut(n, m.index + 2) > haut(n, m.index) + 4) dit.push(n.data.slice(Math.max(0, m.index - 20), m.index + 20));
    }
  }
  return dit;
}"""

# Ce qui ne va pas dans la fiche affichée : une commande écrasée, un nom sur plus de deux lignes, un nom qui désigne le « ? »
# et non sa commande, une fiche plus large que sa colonne ; un titre de section coupé, une borne nommée d'une phrase, une
# description repliée ailleurs qu'à la fin d'une phrase, un texte où il manque un mot.
CE_QUI_NE_VA_PAS = """(ou) => {
  const dit = [];
  const fiche = document.querySelector('#inspector');
  const droite = fiche.getBoundingClientRect().left + fiche.clientLeft + fiche.clientWidth + 1;
  for (const c of fiche.querySelectorAll('.insp-field :is(select, textarea, input:not([type=checkbox], [type=radio], [type=color]))')) {
    const r = c.getBoundingClientRect();
    if (r.width && (r.width < 48 || r.right > droite)) dit.push(`${ou} : ${c.dataset.key} fait ${Math.round(r.width)} px`);
  }
  const lignes = (el) => {
    const texte = document.createRange();
    texte.selectNodeContents(el);
    return new Set([...texte.getClientRects()].map((r) => Math.round(r.top))).size;
  };
  for (const nom of fiche.querySelectorAll('.insp-label, .pin-name')) if (lignes(nom) > 2) dit.push(`${ou} : « ${nom.textContent} » sur trois lignes`);
  for (const nom of fiche.querySelectorAll('.sec-title > :not(.sec-fold)')) if (nom.scrollWidth > nom.clientWidth) dit.push(`${ou} : le titre « ${nom.textContent} » est coupé`);
  const repliee = fiche.querySelector('.insp-about')?.firstChild.textContent.trim() || '.';
  const combien = (signe) => repliee.split(signe).length;
  if (!/[.!?]$/.test(repliee) || combien('«') !== combien('»') || combien('(') !== combien(')')) dit.push(`${ou} : la description s'arrête à « ${repliee} »`);
  for (const ligne of fiche.querySelectorAll('label.insp-field')) {
    const nom = ligne.querySelector('.insp-label').textContent, liste = ligne.querySelector('select');
    if (ligne.control?.matches('.ask') && ligne.querySelector('input, select, textarea')) dit.push(`${ou} : « ${nom} » désigne son « ? »`);
    if (liste && !ligne.matches('.broad') && [...liste.options].some((o) => o.text.length > 18)) dit.push(`${ou} : « ${nom} », choix coupés`);
  }
  if (document.querySelector('.bar-group:empty')) dit.push(`${ou} : un groupe vide dans la barre`);
  if (fiche.scrollWidth > fiche.clientWidth + 1) dit.push(`${ou} : la fiche dépasse de ${fiche.scrollWidth - fiche.clientWidth} px`);
  return dit;
}"""

# Un mot qui manque, à l'écran ou au survol, dans la fiche et dans la boîte à outils ; une variable sans le signe de sa portée.
CE_QUI_MANQUE = """(ou) => {
  const dit = [];
  for (const e of document.querySelectorAll(':is(#inspector, #palette) *')) {
    for (const t of [e.title, e.getAttribute('aria-label'), e.childElementCount ? '' : e.textContent]) {
      if (/\\bundefined\\b|\\[object /.test(t || '')) dit.push(`${ou} : « ${t} »`);
    }
  }
  for (const e of document.querySelectorAll('.vd-pal[data-var]')) {
    if (!e.querySelector('svg path')?.getAttribute('d')) dit.push(`${ou} : « ${e.textContent} » n'a pas de signe`);
  }
  return dit;
}"""

# Choisit l'un après l'autre chaque bloc de chaque VI d'un projet, ceux de ses structures avec eux, puis chaque élément de ses
# faces-avant et de sa vue web.
# Deux blocs de même type, aux mêmes réglages, ont la même fiche : un seul est regardé.
CHAQUE_FICHE = """async ([projet, deja]) => {
  const mesure = %s, manque = %s, seuls = %s;
  const { S, emit, activeDoc, openVi, openView, projectInfo } = await import('/js/store.js');
  const { faceItems } = await import('/js/face.js');
  const image = () => new Promise((fait) => requestAnimationFrame(() => setTimeout(fait, 0)));
  const vues = { blocs: 0, face: 0, web: 0 }, dit = [], vus = new Set(deja);
  const regarde = async (sorte, ou) => {
    emit('selection');
    await image();
    vues[sorte]++;
    dit.push(...mesure(ou), ...manque(ou), ...seuls(document.querySelector('#inspector')).map((x) => `${ou} : une ligne mal coupée, …${x}…`));
  };
  const info = projectInfo(projet);
  for (const nom of info.vis) {
    await openVi(projet, nom);
    await image();
    const caches = [...document.querySelectorAll('.node *')].filter((e) => getComputedStyle(e).display === 'none');
    if (caches.length) dit.push(`${projet}/${nom} : ${caches[0].getAttribute('class')} ne se dessine pas`);
    const vi = activeDoc();
    for (const { node: n } of vi.index().nodes.values()) {
      const sorte = JSON.stringify([n.type, Object.keys(n.props || {}).sort(), n.inputs, n.items?.length]);
      if (vus.has(sorte)) continue;
      vus.add(sorte);
      vi.sel = { nodes: new Set([n.id]), wires: new Set() };
      await regarde('blocs', `${projet}/${nom}, ${n.type}`);
    }
    if (!vi.panel?.length) continue;
    Object.assign(vi, { face: true, faceMode: 'edit' });
    emit('active');
    for (const it of faceItems(vi).filter((x) => !x.hidden)) {
      vi.faceSel = new Set([it.key]);
      await regarde('face', `${projet}/${nom}, face-avant, ${it.style || it.decor}`);
    }
  }
  if (info.ihm === 'web') {
    openView(projet);
    const vue = S.tabs[S.active];
    for (let i = 0; i < 300 && !vue.loaded; i++) await image();
    if (!vue.loaded) dit.push(`${projet} : sa vue web ne s'ouvre pas`);
    for (const it of vue.model?.items || []) {
      vue.sel = new Set([it.id]);
      await regarde('web', `${projet}, vue web, ${it.kind}`);
    }
  }
  S.tabs.length = 0;
  return [vues, dit, [...vus]];
}""" % (CE_QUI_NE_VA_PAS, CE_QUI_MANQUE, SIGNES_SEULS)


def test_chaque_fiche_tient_dans_sa_colonne(app):
    """Chaque sorte de bloc des exemples, chaque élément de leurs faces-avant et de leurs vues web, choisi l'un après
    l'autre : dans sa fiche, aucune commande n'est écrasée, aucun nom ne prend trois lignes, chaque nom désigne sa commande,
    rien ne dépasse de la colonne ; un titre de section se lit en entier, une borne a un nom et non une phrase, aucun mot ne
    manque, ni à l'écran ni au survol, un signe double suit son mot. En passant, le diagramme : la feuille de style n'en cache
    rien (une classe de la page qui avait le nom d'une classe d'un bloc, « strip », en effaçait le bandeau)."""
    srv, page = app
    page.add_style_tag(content=AVEC_LES_BARRES)
    projets = page.locator(".tree-row.project").evaluate_all("(rangees) => rangees.map((r) => r.dataset.project)")
    assert len(projets) > 50
    total, dit, vus = {"blocs": 0, "face": 0, "web": 0}, [], []
    for projet in projets:
        vues, mal, vus = page.evaluate(CHAQUE_FICHE, [projet, vus])
        total = {sorte: total[sorte] + vues[sorte] for sorte in total}
        dit += mal
    print(total)
    assert dit == [], "\n".join(dit)
    assert total["blocs"] > 200 and total["face"] > 200 and total["web"] > 100, total


# --- les pages d'un projet ---------------------------------------------------------------------------------------------------

# Ouvre l'une après l'autre les pages que les projets ont garnies — leurs types, leurs variables globales, leurs macros, leurs
# bibliothèques —, et dit lesquelles sont plus larges que leur feuille : ce qui dépasse à droite, ce sont les boutons.
CHAQUE_PAGE = """async () => {
  const { S, openTypes, openGlobals, openMacros, openLibrary } = await import('/js/store.js');
  const image = () => new Promise((fait) => requestAnimationFrame(() => setTimeout(fait, 0)));
  const feuille = document.querySelector('#page'), vues = { types: 0, globales: 0, macros: 0, bibliotheques: 0 }, dit = [];
  const regarde = async (sorte, ou, ouvre) => {
    ouvre();
    for (let i = 0; i < 300 && (feuille.hidden || !feuille.querySelector('table, .type-card, .lib-section')); i++) await image();
    vues[sorte]++;
    if (!feuille.querySelector('table, .type-card, .lib-section')) dit.push(`${ou} ne s'ouvre pas`);
    if (feuille.scrollWidth > feuille.clientWidth) dit.push(`${ou} : la page dépasse de ${feuille.scrollWidth - feuille.clientWidth} px`);
    S.tabs.length = 0;
    feuille.replaceChildren();
  };
  for (const p of S.info.projects) {
    if (p.types.length) await regarde('types', `${p.name}, ses types`, () => openTypes(p.name));
    if (p.globals.length) await regarde('globales', `${p.name}, ses variables globales`, () => openGlobals(p.name));
    if (p.macros.length) await regarde('macros', `${p.name}, ses macros`, () => openMacros(p.name));
    for (const b of p.libraries) await regarde('bibliotheques', `${p.name}, la bibliothèque ${b.name}`, () => openLibrary(p.name, b.name));
  }
  return [vues, dit];
}"""

MACROS = [
    {"name": "SIMULATION", "description": "Sans le banc : des mesures inventées"},
    {"directive": "if", "condition": "defined(SIMULATION)"},
    {"name": "PERIODE_MS", "value": "10"},
    {"name": "ATTENTE_MS", "value": "PERIODE_MS * 3"},
    {"directive": "endif"},
    {"name": "ECRETE", "params": ["x", "bas", "haut"], "value": "((x) < (bas) ? (bas) : (x) > (haut) ? (haut) : (x))", "description": "garde x entre bas et haut"},
]


def test_aucune_page_de_projet_ne_depasse_de_sa_feuille(app):
    """Les types, les variables globales et les bibliothèques des exemples, les macros d'un projet, dans une fenêtre de 1440
    pixels aux colonnes ouvertes, puis dans celles de portables, de 1366 et de 1280 pixels : aucune page n'est plus large que
    sa feuille, aucun de ses boutons ne se cache à droite."""
    srv, page = app
    write_macros(make_project(srv.workspace, {"Main": ([], [])}, name="Garni"), MACROS)
    recharge(page)
    page.add_style_tag(content=AVEC_LES_BARRES)
    for largeur in (1440, 1366, 1280):
        page.set_viewport_size({"width": largeur, "height": 954})
        vues, dit = page.evaluate(CHAQUE_PAGE)
        print(largeur, vues)
        assert dit == [], f"fenêtre de {largeur} pixels\n" + "\n".join(dit)
        assert vues["types"] >= 12 and vues["globales"] >= 5 and vues["bibliotheques"] >= 3 and vues["macros"] == 1, vues


def test_un_tableau_se_plie_quand_sa_page_se_resserre(app):
    """Un tableau plus large que sa page se plie, sa tête avec lui : la description d'une macro passe sous son nom — sous sa
    seule signature quand son corps prend de la hauteur —, avec le cran de la condition qui l'entoure ; un attribut d'une
    classe prend deux lignes. Une page plus large les remet sur une ligne. Le champ d'un cluster, une variable globale ne se
    plient que dans une fenêtre plus étroite : à 1440 pixels, une description de champ se lit encore à côté de lui."""
    srv, page = app
    write_macros(make_project(srv.workspace, {"Main": ([], [])}, name="Garni"), MACROS)
    recharge(page)
    bouge = lambda quoi: {k: round(v) for k, v in box_of(page.locator(quoi)).items()}  # noqa: E731
    champ = lambda sorte, k: bouge(f'#page [data-key="m-{sorte}-{k}"]')  # noqa: E731
    page.evaluate("async () => (await import('/js/store.js')).openMacros('Garni')")
    expect(page.locator("#page tr.m-row")).to_have_count(6)
    nom, valeur, dit = champ("name", 0), champ("value", 0), champ("desc", 0)
    assert dit["y"] >= nom["y"] + nom["height"] and dit["x"] == nom["x"] and dit["x"] + dit["width"] == valeur["x"] + valeur["width"], (nom, valeur, dit)
    decalee = champ("desc", 2)
    assert decalee["x"] == champ("name", 2)["x"] == nom["x"] + 18, decalee
    fonction, corps = champ("desc", 5), champ("value", 5)
    assert fonction["x"] == nom["x"] and fonction["x"] + fonction["width"] < corps["x"] and fonction["y"] < bouge('#page tr[data-row="5"]')["y"] + 80, (fonction, corps)
    tete = page.locator("#page table.macros th").all_inner_texts()
    assert tete[1:4] == ["Macro ou directive", "Valeur, corps ou condition", "À quoi elle sert"]
    sous, dessus = bouge("#page table.macros th:nth-child(4)"), bouge("#page table.macros th:nth-child(2)")
    assert sous["x"] == dessus["x"] and sous["y"] > dessus["y"], (sous, dessus)
    # Le trait d'une condition n'est pas rompu d'une ligne à l'autre, même quand la valeur, dépliée dessous, en écarte deux.
    expect(page.locator('#page [data-key="m-expands-3"]')).to_have_text("Dépliée : 10 * 3")
    ligne, haut, bas = page.locator('#page tr[data-row="3"]').evaluate(
        "(l) => [l, l.querySelector('.m-what'), l.querySelector('.m-desc')].map((e) => [e.getBoundingClientRect().top, e.getBoundingClientRect().bottom])")
    assert max(abs(haut[0] - ligne[0]), abs(haut[1] - bas[0]), abs(bas[1] - ligne[1])) <= 1, (ligne, haut, bas)

    page.evaluate("async () => (await import('/js/store.js')).openTypes('DemoClasses')")
    attribut = page.locator("#page tr.t-field").first
    expect(attribut).to_be_visible()
    cases = lambda: attribut.locator("> td").evaluate_all("(l) => l.map((c) => Math.round(c.getBoundingClientRect().top))")  # noqa: E731
    assert len(cases()) == 9 and max(cases()) - min(cases()) > 20, cases()

    # Un cluster, une variable globale : les cases d'une ligne, puis ce que la description montre du texte qu'elle a.
    page.evaluate("async () => (await import('/js/store.js')).openTypes('DemoClusters')")
    champs = page.locator("#page tr.t-field")
    expect(champs).to_have_count(7)
    attribut, dite = champs.last, page.get_by_label("Description du champ « conforme »")
    expect(dite).to_have_value("la valeur est dans ses limites")
    tient = lambda: dite.evaluate("(e) => e.scrollWidth <= e.clientWidth")  # noqa: E731
    assert len(cases()) == 6 and max(cases()) - min(cases()) <= 1 and tient(), cases()
    page.set_viewport_size({"width": 1280, "height": 954})
    assert cases()[4] - cases()[0] > 25 and max(cases()[:4] + cases()[5:]) - cases()[0] <= 6 and tient(), cases()
    page.evaluate("async () => (await import('/js/store.js')).openGlobals('DemoRappels')")
    globale = page.locator("#page tbody.g-var").first
    expect(globale).to_be_visible()
    lignes = lambda: [bouge(f"#page tbody.g-var:nth-of-type(1) td.{sorte}")["y"] for sorte in ("g-name", "g-actions", "g-more", "g-usage")]  # noqa: E731
    nom, bouton, plus, usage = lignes()
    assert abs(nom - bouton) <= 1 and nom + 20 < plus and plus + 15 < usage, lignes()
    page.set_viewport_size({"width": 1440, "height": 954})
    nom, bouton, plus, usage = lignes()
    assert abs(nom - bouton) <= 1 and nom + 20 < plus and abs(usage - nom) <= 1, lignes()
    page.evaluate("async () => (await import('/js/store.js')).openTypes('DemoClasses')")
    attribut = page.locator("#page tr.t-field").first
    expect(page.locator("#page .class-card")).not_to_have_count(0)

    # Une fenêtre plus large : tout revient sur une ligne.
    page.set_viewport_size({"width": 1780, "height": 954})
    hauteurs = cases()
    assert max(hauteurs) - min(hauteurs) <= 1, hauteurs
    page.evaluate("async () => (await import('/js/store.js')).openMacros('Garni')")
    expect(page.locator("#page tr.m-row")).to_have_count(6)
    nom, valeur, dit = champ("name", 2), champ("value", 2), champ("desc", 2)
    assert abs(dit["y"] - nom["y"]) <= 1 and dit["x"] >= valeur["x"] + valeur["width"] and dit["x"] == champ("desc", 0)["x"], (nom, valeur, dit)
