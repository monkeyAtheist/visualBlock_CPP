"""Tests de l'éditeur dans un navigateur piloté (Playwright + Chromium).

Chaque test part d'un workspace neuf contenant les projets d'exemple.
    python3 -m pytest tests/test_ui.py
"""
import json
import os

import pytest
from playwright.sync_api import sync_playwright, expect

from harness import Server, chromium_des_essais


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chromium_des_essais())
        yield b
        b.close()


# La fenêtre des essais de l'éditeur. Leurs gestes sont écrits en pixels d'écran, pour la feuille que laissait une fenêtre de
# 1440 × 900 : 588 pixels de haut. La barre de menus et la barre d'état (après la 0.62) lui en prennent 48 ; la fenêtre des
# essais est plus haute d'autant, et de 6 pixels encore pour le panneau du bas, dont la hauteur suit celle de la fenêtre.
# Sans cela, un clic d'essai tombe sur le cartouche, et un diagramme qui tenait tout juste s'ouvre réduit.
FENETRE = {"width": 1440, "height": 954}


@pytest.fixture()
def app(browser):
    """(serveur, page) sur un workspace neuf ; échoue si la page a journalisé une erreur."""
    with Server() as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        problems = []
        page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page
        page.close()
        assert not problems, f"erreurs dans la console du navigateur : {problems}"


# --- aides ------------------------------------------------------------------------------------

def unfold(page, project):
    """Déplie un projet de l'arborescence s'il est replié (seul le projet actif est déplié d'office)."""
    row = page.locator(f'.tree-row.project[data-project="{project}"]')
    if row.locator(".twisty").inner_text() == "▸":
        row.locator(".tree-name").click()


def activate(page, project):
    """Fait d'un projet le projet actif, celui que F5 compile et exécute, par le menu de sa ligne."""
    page.locator(f'.tree-row.project[data-project="{project}"]').click(button="right")
    page.locator(".menu-item", has_text="Définir comme projet actif").click()
    expect(page.locator(".tree-row.project.current")).to_have_attribute("data-project", project)


def open_vi(page, name, project=None):
    if project:
        unfold(page, project)
    scope = f'[data-project="{project}"]' if project else ""
    page.locator(f'.tree-row.vi{scope}[data-vi="{name}"]').first.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(name)
    page.wait_for_timeout(250)


def box_of(locator):
    """Rectangle d'un élément de la page. Le diagramme est redessiné à chaque vérification du projet :
    un élément lu à cet instant précis vient d'être remplacé et n'a plus de rectangle ; on le reprend."""
    for _ in range(80):
        box = locator.bounding_box()
        if box:
            return box
        locator.page.wait_for_timeout(25)
    raise AssertionError(f"élément sans rectangle : {locator}")


def center(locator):
    box = box_of(locator)
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def pin(page, node, name):
    return page.locator(f'.pin[data-node="{node}"][data-pin="{name}"] .dot')


def wire(page, src, dst):
    """Tire un fil à la souris entre deux broches : (nœud, broche) -> (nœud, broche)."""
    x1, y1 = center(pin(page, *src))
    x2, y2 = center(pin(page, *dst))
    page.mouse.move(x1, y1)
    page.mouse.down()
    page.mouse.move((x1 + x2) / 2, (y1 + y2) / 2, steps=4)
    page.mouse.move(x2, y2, steps=4)
    page.mouse.up()
    page.wait_for_timeout(60)


NEW_VARIABLES = ("Variable", "Entrée du VI", "Sortie du VI", "Entrée et sortie du VI")


def name_variable(page, name=None):
    """Une variable vient d'être créée : la liste des variables s'est ouverte sous elle. On y saisit
    son nom (ou celui d'une variable existante, qui devient alors la sienne) ; sans nom, on la referme."""
    page.wait_for_selector(".var-picker")
    if name is None:
        page.keyboard.press("Escape")
    else:
        page.locator(".var-picker input").fill(name)
        page.locator(".var-picker input").press("Enter")
    expect(page.locator(".var-picker")).to_have_count(0)
    page.wait_for_timeout(60)


def place(page, label, x, y, name=None):
    """Prend un bloc dans la palette (clic) et le pose sur la feuille (clic). name : nom donné à la
    variable, si c'en est une nouvelle."""
    page.locator("#palette-search").fill(label)
    page.locator(".pal-item", has_text=label).first.click()
    box = page.locator("#canvas").bounding_box()
    page.mouse.click(box["x"] + x, box["y"] + y)
    if label in NEW_VARIABLES:
        name_variable(page, name)
    page.locator("#palette-search").fill("")
    page.wait_for_timeout(60)


def choose(page, label, name=None):
    """Choisit une ligne du menu contextuel ouvert. « Créer une variable », « une entrée », « une sortie » :
    la liste des variables s'ouvre aussitôt (voir name_variable)."""
    page.locator(".menu-item", has_text=label).click()
    if label.startswith("Créer une") and "constante" not in label:
        name_variable(page, name)


def choose_in(page, parent, label, name=None):
    """Choisit une entrée d'un sous-menu du menu contextuel ouvert : « Placer dans » → « Une boucle For »."""
    page.locator(".menu > .menu-item.has-sub", has_text=parent).click()
    page.locator(".menu.sub .menu-item", has_text=label).click()
    if name is not None or label.startswith("Créer"):
        name_variable(page, name)


def wrap_in(page, what):
    """Le menu d'un bloc est ouvert : « Placer dans » → la structure demandée (« Une boucle For »)."""
    choose_in(page, "Placer dans", what)


def new_project(page, name):
    page.locator("#btn-new-project").click()
    page.locator(".dialog input").fill(name)
    page.locator(".dialog button[type=submit]").click()
    # L'onglet actif peut déjà s'appeler « Main » (celui du projet ouvert avant) : on attend celui du
    # nouveau projet, sans quoi, sur un serveur lent, les premiers blocs iraient dans l'ancien.
    expect(page.locator(".tab.active")).to_have_attribute("title", f"{name} / Main")
    page.wait_for_timeout(200)


def run(page):
    # Les lignes d'une exécution précédente sont marquées : on attend la fin de celle-ci, pas de l'autre.
    page.evaluate("() => document.querySelectorAll('#console-out .c-line').forEach((e) => { e.dataset.old = '1'; })")
    page.keyboard.press("F5")
    page.wait_for_selector("#console-out .c-line:not([data-old]) >> text=/Programme terminé|Échec|erreur/i", timeout=60000)
    return page.locator("#console-out").inner_text()


def aide(page, topic, texte):
    """Le « ? » de la fiche ouvre l'aide au sujet topic, où se lit texte (0.44 : les explications ont quitté les fiches) ;
    Échap la referme."""
    page.locator("#inspector .insp-title-line .help-q").click()
    fenetre = page.locator(".help-window")
    expect(fenetre.locator(".help-topic.active")).to_have_attribute("data-topic", topic)
    expect(fenetre.locator(".help-body")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(fenetre).to_have_count(0)


def saved_vi(srv, project, name):
    with open(os.path.join(srv.workspace, project, name + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


# --- tests ------------------------------------------------------------------------------------

def test_exemple_s_execute(app):
    srv, page = app
    open_vi(page, "Main")
    out = run(page)
    assert "Moyenne = 9.75" in out
    assert "en dessous du seuil" in out
    assert "moyenne = 9.75" in out
    assert "Programme terminé (code 0)" in out


def test_arguments_du_programme(app):
    srv, page = app
    open_vi(page, "Main")
    page.locator(".field.args").fill("--x=30 --y=10")
    out = run(page)
    assert "Moyenne = 20" in out
    assert "au-dessus du seuil" in out


def test_construire_un_vi_a_la_souris(app):
    """Projet neuf : deux constantes, une addition, une sortie créée depuis la broche, exécution."""
    srv, page = app
    new_project(page, "Essai")
    assert page.locator(".node").count() == 0
    expect(page.locator("#empty-hint")).to_be_visible()

    place(page, "Constante numérique", 200, 150)      # n1
    place(page, "Constante numérique", 200, 230)      # n2
    place(page, "Additionner", 400, 170)              # n3
    assert page.locator(".node").count() == 3

    # Valeurs : édition sur place (double-clic), virgule décimale acceptée.
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("2,5")
    page.keyboard.press("Enter")
    page.locator('.node[data-id="n2"]').dblclick()
    page.locator(".inline-edit").fill("40")
    page.keyboard.press("Enter")

    wire(page, ("n1", "out"), ("n3", "x"))
    wire(page, ("n3", "y"), ("n2", "out"))            # de l'entrée vers la sortie : même résultat
    assert page.locator(".wire").count() == 2

    # Clic droit sur la sortie du bloc : « Créer une sortie du VI ». Elle prend le nom de la broche.
    pin(page, "n3", "out").click(button="right")
    choose(page, "Créer une sortie du VI")
    assert page.locator(".node.k-var.write.s-out").count() == 1
    expect(page.locator(".cart-cell.good .cart-val")).to_have_text("Exécutable")

    out = run(page)
    assert "x + y = 42.5" in out

    vi = saved_vi(srv, "Essai", "Main")
    assert len(vi["diagram"]["nodes"]) == 4 and len(vi["diagram"]["wires"]) == 3
    assert vi["diagram"]["nodes"][0]["props"]["value"] == 2.5
    assert vi["variables"] == [{"id": "v1", "name": "x + y", "type": "auto", "scope": "out"}]
    assert vi["diagram"]["nodes"][3]["props"] == {"var": "v1", "access": "write"}


def test_glisser_depuis_la_palette(app):
    srv, page = app
    new_project(page, "Glisse")
    page.locator("#palette-search").fill("Multiplier")
    page.locator(".pal-item", has_text="Multiplier").drag_to(page.locator("#canvas"), target_position={"x": 300, "y": 200})
    expect(page.locator(".node.k-operator")).to_have_count(1)


def test_erreur_de_type_et_fleche_brisee(app):
    srv, page = app
    new_project(page, "Types")
    place(page, "Constante chaîne", 200, 150)         # n1
    place(page, "Racine carrée", 400, 150)            # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    expect(page.locator(".wire.broken")).to_have_count(1)
    expect(page.locator("#err-count")).to_have_text("1")
    expect(page.locator("#btn-run")).to_have_class("tb primary broken")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")

    # La liste d'erreurs explique le problème et ramène au bloc.
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg")).to_contain_text("Types incompatibles")
    page.locator(".diag.error").click()
    expect(page.locator('.node[data-id="n2"]')).to_have_class("node k-operator selected error")

    # L'exécution est refusée proprement.
    page.keyboard.press("F5")
    expect(page.locator("#status")).to_have_text("Le projet contient des erreurs")

    # Supprimer le fil répare le type, mais l'entrée devient non câblée.
    page.locator(".wire .hit").click(force=True)
    page.keyboard.press("Delete")
    expect(page.locator(".wire")).to_have_count(0)
    expect(page.locator(".diag.error .diag-msg")).to_contain_text("n'est pas câblée")


def test_conversion_automatique_signalee(app):
    srv, page = app
    new_project(page, "Conv")
    place(page, "Constante entière", 200, 150)        # n1 : I32
    place(page, "Racine carrée", 400, 150)            # n2 : attend un DBL
    wire(page, ("n1", "out"), ("n2", "x"))
    expect(page.locator(".pin.coerced")).to_have_count(1)
    expect(page.locator(".wire.broken")).to_have_count(0)


def test_annuler_retablir_copier_coller(app):
    srv, page = app
    new_project(page, "Edition")
    place(page, "Constante numérique", 200, 150)
    place(page, "Incrémenter", 400, 150)
    wire(page, ("n1", "out"), ("n2", "x"))
    assert (page.locator(".node").count(), page.locator(".wire").count()) == (2, 1)

    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    assert page.locator(".wire").count() == 0
    page.keyboard.press("Control+z")
    assert page.locator(".node").count() == 1
    page.keyboard.press("Control+y")
    page.keyboard.press("Control+y")
    assert (page.locator(".node").count(), page.locator(".wire").count()) == (2, 1)

    page.keyboard.press("Control+a")
    page.keyboard.press("Control+d")                  # duplique les deux blocs et le fil qui les relie
    assert (page.locator(".node").count(), page.locator(".wire").count()) == (4, 2)
    assert page.locator(".node.selected").count() == 2

    page.keyboard.press("Delete")
    assert (page.locator(".node").count(), page.locator(".wire").count()) == (2, 1)


def test_deplacer_un_bloc(app):
    srv, page = app
    new_project(page, "Deplace")
    place(page, "Additionner", 300, 200)
    node = page.locator('.node[data-id="n1"]')
    before = node.get_attribute("transform")
    x, y = center(node.locator(".body"))
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 83, y + 47, steps=5)
    page.mouse.up()
    after = node.get_attribute("transform")
    assert before != after
    # Les positions restent sur la grille de 10.
    tx, ty = [float(v) for v in after.replace("translate(", "").replace(")", "").split()]
    assert tx % 10 == 0 and ty % 10 == 0


def test_sous_vi_renommage_et_suppression(app):
    srv, page = app
    open_vi(page, "Main")
    assert page.locator(".node.k-subvi").count() == 1

    # Double-clic sur le sous-VI : il s'ouvre dans un onglet.
    page.locator(".node.k-subvi .nt-title").dblclick()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne")

    # Renommer met à jour l'appel dans Main, sur disque.
    page.locator(".tree-row.vi", has_text="Moyenne").click(button="right")
    page.locator(".menu-item", has_text="Renommer").click()
    page.locator(".dialog input").fill("Demi-somme")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tree-row.vi", has_text="Demi-somme")).to_have_count(1)
    main = saved_vi(srv, "Demo", "Main")
    assert [n["props"]["vi"] for n in main["diagram"]["nodes"] if n["type"] == "subvi"] == ["Demi-somme"]
    assert os.path.exists(os.path.join(srv.workspace, "Demo", "Demi-somme.vi.json"))
    assert not os.path.exists(os.path.join(srv.workspace, "Demo", "Moyenne.vi.json"))

    open_vi(page, "Main")
    out = run(page)
    assert "Moyenne = 9.75" in out                     # le texte affiché vient d'une constante, pas du nom du VI

    # Supprimer le sous-VI : Main signale l'appel devenu invalide.
    page.locator(".tree-row.vi", has_text="Demi-somme").click(button="right")
    page.locator(".menu-item", has_text="Supprimer").click()
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tree-row.vi", has_text="Demi-somme")).to_have_count(0)
    expect(page.locator(".node.k-subvi.missing")).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("Sous-VI introuvable")


def test_creer_un_sous_vi_et_l_appeler(app):
    """Un VI « Double » créé à la main, glissé depuis l'arborescence dans Main."""
    srv, page = app
    new_project(page, "Sous")
    # Nouveau VI « Double » : une entrée -> ×2 -> une sortie.
    sous = page.locator(".tree-row.project", has_text="Sous")
    sous.hover()                                                    # ses boutons viennent au survol
    sous.locator(".row-action.new-vi").click()
    page.locator(".dialog input").fill("Double")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Double")
    place(page, "Entrée du VI", 150, 150, "x")        # n1, variable v1
    place(page, "Multiplier", 350, 150)               # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    pin(page, "n2", "y").click(button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()   # n3
    page.locator('.node[data-id="n3"]').dblclick()
    page.locator(".inline-edit").fill("2")
    page.keyboard.press("Enter")
    pin(page, "n2", "out").click(button="right")
    choose(page, "Créer une sortie du VI", "double")                     # n4, variable v2
    page.keyboard.press("Control+s")
    expect(page.locator("#status")).to_have_text("Enregistré")

    # Dans Main : le sous-VI apparaît dans la palette ; on le pose et on le câble.
    open_vi(page, "Main", project="Sous")
    place(page, "Constante numérique", 150, 150)      # n1
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("21")
    page.keyboard.press("Enter")
    place(page, "Double", 330, 140)                   # n2 : sous-VI
    expect(page.locator(".node.k-subvi")).to_have_count(1)
    # Les broches du sous-VI sont ses entrées et ses sorties : elles portent l'identifiant de la variable.
    expect(page.locator('.node.k-subvi .nt-pin')).to_have_text(["x", "double"])
    wire(page, ("n1", "out"), ("n2", "v1"))
    pin(page, "n2", "v2").click(button="right")
    choose(page, "Créer une sortie du VI")
    out = run(page)
    assert "double = 42" in out


def test_proprietes_d_une_entree(app):
    srv, page = app
    new_project(page, "Props")
    place(page, "Entrée du VI", 200, 150)             # n1
    expect(page.locator('.node[data-id="n1"] .nt-var')).to_have_text("Entrée")
    page.locator('#inspector [data-key="var-name"]').fill("vitesse (m/s)")
    page.locator('#inspector [data-key="var-name"]').press("Enter")
    expect(page.locator('.node[data-id="n1"] .nt-var')).to_have_text("vitesse (m/s)")
    page.locator('#inspector [data-key="dataType"]').select_option("i32")
    expect(page.locator('.node[data-id="n1"]')).to_have_class("node k-var t-i32 selected read s-in")
    page.locator('#inspector [data-key="var-default"]').fill("12")
    page.locator('#inspector [data-key="var-default"]').press("Enter")
    page.locator('.node[data-id="n1"] .nt-var').click()
    pin(page, "n1", "out").click(button="right")
    choose(page, "Créer une sortie du VI", "vitesse lue")
    # La signature C++ reflète les noms translittérés et le type.
    page.locator("#canvas").click(position={"x": 700, "y": 400})
    expect(page.locator(".insp-code")).to_contain_text("void vi_Main(int32_t vitesse_m_s, int32_t& vitesse_lue)")
    out = run(page)
    assert "vitesse lue = 12" in out


def test_code_cpp_suit_les_modifications(app):
    srv, page = app
    open_vi(page, "Moyenne")
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code .code")).to_contain_text("const double add_n3 = a + b;")
    # Remplace la constante 2 par 4 : l'aperçu se met à jour sans enregistrer.
    page.locator(".node.k-const").dblclick()
    page.locator(".inline-edit").fill("4")
    page.keyboard.press("Enter")
    expect(page.locator("#pane-code .code")).to_contain_text("add_n3 / 4.0")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)


def test_fermer_un_onglet_modifie_demande_confirmation(app):
    srv, page = app
    open_vi(page, "Moyenne")
    page.locator(".node.k-const").dblclick()
    page.locator(".inline-edit").fill("8")
    page.keyboard.press("Enter")
    page.locator(".tab.active .tab-close").click()
    expect(page.locator(".dialog")).to_contain_text("non enregistrées")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne")
    # Rien n'a été écrit sur disque.
    assert [n for n in saved_vi(srv, "Demo", "Moyenne")["diagram"]["nodes"] if n["type"] == "const.f64"][0]["props"]["value"] == 2
