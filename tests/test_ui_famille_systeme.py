"""La famille Système dans l'éditeur (0.48) : sa tuile après la Console, ses quatre groupes, son aide ; les blocs proposés
sur une broche qui attend une fenêtre, le fil d'une fenêtre, l'action montrée sur le bloc ; le type « Fenêtre » d'une
variable ; et l'exemple DemoSysteme, exécuté depuis l'éditeur (sous Linux : ce PC, et « sous Windows seulement »).

    python3 -m pytest tests/test_ui_famille_systeme.py
"""
import re

from playwright.sync_api import expect

from test_ui import activate, aide, app, browser, new_project, open_vi, pin, place, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save
from test_ui_variables import add_global, expect_globals, gfield, inspector, open_globals, saved_after, select
from test_core import node, wire as wire_
from test_variables import rd, var

GROUPES = ["Ce PC", "Clavier et souris", "Fenêtres", "Simulation"]


def test_la_famille_systeme(app):
    """La tuile « Système » suit la Console et l'IHM, son pictogramme à la couleur des fenêtres ; sa plaque a quatre
    groupes, 29 blocs, dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la recherche trouve les blocs par
    les mots de Windows (« findwindow », « sendinput ») comme par les leurs."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    # « IHM » s'est glissée entre la Console et lui (le nœud « Propriétés », après la 0.62)
    assert noms.index("Système") == noms.index("Console") + 2 == noms.index("IHM") + 1 == noms.index("Fichiers") - 1, noms
    expect(tile(page, "Système").locator("svg .t-window")).to_have_count(2)
    tile(page, "Système").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Système")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("29")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert noms[:4] == ["Ce PC", "Mémoire", "Processeur", "Espace disque"] and noms[-1] == "Tourner la molette", noms
    # La Console garde ses commandes, sous un autre nom de groupe.
    tile(page, "Console").hover()
    expect(plate(page).locator(".pose-head")).to_have_text(["Afficher", "Demander", "Boîtes de dialogue", "Commandes et environnement"])
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="systeme"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Système$"))
    for texte in ("« Windows ? »", "Fil violet à trait double fin", "Clic droit sur une entrée « fenêtre »", "« réussi ? » faux", "Erreur −13"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("findwindow", "Trouver une fenêtre"), ("sendinput", "Taper un texte"), ("ram", "Mémoire"), ("résolution", "Écran"),
                      ("escape", "Touche enfoncée ?"), ("scroll", "Tourner la molette"), ("hostname", "Ce PC"), ("focus", "Mettre au premier plan"),
                      ("raccourci", "Appuyer sur des touches"), ("glisser", "Cliquer")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_creer_depuis_une_broche(app):
    """Sur la broche « fenêtre » d'un bloc, le menu propose de quoi la trouver, et pas de constante : le bloc se pose
    et se câble. Le fil d'une fenêtre est un trait double fin, violet. « Réduire ou agrandir la fenêtre » montre son
    action sur le bloc ; « Trouver une fenêtre » a ses choix dans sa fiche, et son aide."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Titre de la fenêtre", 560, 120)                  # n1
    assert page.locator('.pin.in[data-node="n1"][data-pin="window"] title').text_content() == "fenêtre : fenêtre"
    pin(page, "n1", "window").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    for autre in ("Attendre une fenêtre", "Fenêtre au premier plan"):
        expect(page.get_by_role("menuitem", name=autre, exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Trouver une fenêtre", exact=True).click()            # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    fil = page.locator(".wire.t-window")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".core")).to_have_count(1)
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(159, 47, 181)")
    expect_no_error(page)

    page.locator('.node[data-id="n2"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Trouver une fenêtre")
    choix = page.locator("#inspector select option").all_inner_texts()
    for c in ("Le titre", "Le programme (notepad.exe)", "La classe de la fenêtre", "Contient le texte", "Le texte exactement", "Commence par le texte"):
        assert c in choix, choix
    expect(page.locator("#inspector")).to_contain_text("Fenêtres cachées comprises")
    aide(page, "systeme", "« Trouver une fenêtre » la cherche par son titre")

    place(page, "Réduire ou agrandir la fenêtre", 560, 320)       # n3
    expect(page.locator('.node[data-id="n3"] .caption-strip text')).to_have_text("Réduire")
    page.locator('.node[data-id="n3"] .nt-title').click()
    page.locator("#inspector select").first.select_option("Agrandir")
    expect(page.locator('.node[data-id="n3"] .caption-strip text')).to_have_text("Agrandir")
    pin(page, "n3", "window").click(button="right")
    page.get_by_role("menuitem", name="Fenêtre au premier plan", exact=True).click()        # n4
    expect(page.locator(".wire.t-window")).to_have_count(2)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["system.window_active", "system.window_find", "system.window_show",
                                                                   "system.window_title"]
    assert [n.get("props", {}).get("how") for n in vi["diagram"]["nodes"] if n["type"] == "system.window_show"] == ["Agrandir"]
    assert vi["format"] < 34     # des blocs, pas de variable de ce type


def test_une_fenetre_ne_va_pas_sur_un_bloc_generique(app):
    """Une fenêtre câblée sur « Afficher » : l'erreur le dit, et nomme la famille."""
    srv, page = app
    nodes = [node("n1", "system.window_active", 40, 40), node("n2", "console.print", 320, 40)]
    prepared(srv, page, "Refus", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "x"))])})
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-problems, #pane-errors, .dock").first).to_contain_text(
        "ne prend pas de fenêtre : seuls les blocs de la famille Système s'en servent")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_le_type_fenetre(app):
    """Une variable peut être une fenêtre : globale, elle n'est pas une constante ; locale, elle n'a pas de valeur à
    saisir (« aucune fenêtre ») ; le VI prend le format 34."""
    srv, page = app
    new_project(page, "Types48")
    open_globals(page, "Types48")
    g1 = add_global(page, "outil", "window")
    expect_globals(srv, "Types48", [{"id": "g1", "name": "outil", "type": "window"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    expect(gfield(page, "item", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Window outil;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "system.window_title", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "window"))], [var("v1", "fenêtre", "window")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("window")
    assert "Fenêtre" in inspector(page, "dataType").locator("option").all_inner_texts()
    expect(page.locator("#inspector")).to_contain_text("aucune fenêtre")
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")
    assert conseil.startswith("Rien à saisir : « Trouver une fenêtre » la trouve"), conseil
    # Devenue une chaîne, elle ne va plus sur la broche « fenêtre » ; redevenue une fenêtre, le VI s'enregistre au format 34.
    inspector(page, "dataType").select_option("string")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "dataType").select_option("window")
    expect_no_error(page)
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "window" and vi["format"] == 34, (vi["variables"], vi["format"])


def test_l_exemple_s_execute(app):
    """DemoSysteme, ouvert et exécuté depuis l'éditeur : ce PC en clair ; sous Linux, le cas « Windows ? » faux dit que
    le reste ne se fait que sous Windows. Cochée dans les arguments, l'entrée « simuler » n'y change rien ici, et rien
    n'est recompilé."""
    srv, page = app
    open_vi(page, "Main", project="DemoSysteme")
    activate(page, "DemoSysteme")
    expect_no_error(page)
    expect(page.locator('.node[data-id="cs1"]')).to_have_count(1)
    out = run(page)
    lignes = program_lines(out)
    assert [l.split(" = ", 1)[0] for l in lignes] == ["PC", "système", "processeur", "mémoire", "disque", "batterie (%)", "démarré depuis", "écran",
                                                      "fenêtres", "au premier plan", "simulation"], out
    assert lignes[-4:] == ["écran = sous Windows seulement", "fenêtres = sous Windows seulement", "au premier plan = sous Windows seulement",
                           "simulation = sous Windows seulement"], out
    page.locator(".field.args").fill("--simuler=true")
    out = run(page)
    assert program_lines(out)[-1] == "simulation = sous Windows seulement" and "Déjà compilé" in out, out
