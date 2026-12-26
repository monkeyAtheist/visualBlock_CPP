"""La famille Web dans l'éditeur (0.36) : sa tuile et ses groupes, l'entrée « session » que l'on peut laisser sans
fil, le bloc proposé sur une broche qui attend une session, un serveur ou une requête, les trois types pour une
variable, et l'exemple DemoWeb, exécuté depuis l'éditeur.

    python3 -m pytest tests/test_ui_web.py
"""
import re

from playwright.sync_api import expect

from test_ui import activate, app, browser, new_project, open_vi, pin, place, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save
from test_ui_variables import add_global, expect_globals, gfield, inspector, open_globals, saved_after, select
from test_core import node, wire as wire_
from test_variables import const, rd, var

GROUPES = ["Requêtes", "Session", "Adresses", "Serveur", "Requête reçue", "Répondre"]


def test_la_famille_web(app):
    """Une tuile à elle dans le menu de pose, entre Liaisons et Temps, ses six groupes ; aucun nom ne s'y coupe ;
    la recherche trouve une requête par « api » ou « curl », un jeton par « token »."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    names = pose.locator(".pose-tile-name").all_inner_texts()
    assert names.index("Web") == names.index("Liaisons") + 1 == names.index("Temps") - 1, names
    tile(page, "Web").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Web")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("23")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    # « Lancer avec des arguments » a rejoint le groupe Ouvrir des liaisons.
    tile(page, "Liaisons").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Liaisons")
    assert "Lancer avec des arguments" in plate(page).locator(".pose-name").all_inner_texts()
    expect(plate(page).locator(".pose-count")).to_have_text("53")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    page.keyboard.press("Escape")
    # L'aide a une rubrique à elle.
    page.locator("#btn-help").click()   # l'aide, une fenêtre à sujets (0.44)
    page.locator('.help-topic[data-topic="web"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Web$"))
    expect(page.locator(".help-window")).to_contain_text("« Servir (HTTP) »")
    expect(page.locator(".help-window")).to_contain_text("Entrée « session » sans fil")
    expect(page.locator(".help-window")).to_contain_text("Erreur −11")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("api", "Lire une adresse (GET)"), ("curl", "Lire une adresse (GET)"), ("upload", "Envoyer un fichier"), ("token", "Jeton"),
                      ("cors", "En-tête de la réponse"), ("urlencode", "Encoder pour une adresse"), ("navigateur", "Servir (HTTP)"),
                      ("argv", "Lancer avec des arguments")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_la_session_se_laisse_sans_fil(app):
    """« Lire une adresse » avec sa seule adresse : aucune erreur, et sa broche « session » se dit facultative,
    sur la feuille comme dans les propriétés. « Ajouter un en-tête », qui règle une session, en demande une."""
    srv, page = app
    nodes = [const("n1", "string", "http://127.0.0.1:8080/mesure", 40, 60), node("n2", "web.get", 320, 40)]
    prepared(srv, page, "SansFil", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "url"))])})
    expect_no_error(page)
    tip = page.locator('.pin.in[data-node="n2"][data-pin="web"] title').text_content()
    assert tip == "session : session web (facultative)", tip
    assert page.locator('.pin.out[data-node="n2"][data-pin="out"] title').text_content() == "session : session web"
    page.locator('.node[data-id="n2"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Lire une adresse (GET)")
    expect(page.locator("#inspector .insp-pin", has_text="session").first).to_contain_text("session web, facultative")
    expect(page.locator("#inspector")).to_contain_text("Une réponse 4xx ou 5xx est une erreur")
    place(page, "Ajouter un en-tête", 320, 260)                    # n3
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-problems, #pane-errors, .dock").first).to_contain_text("« Ajouter un en-tête »")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_creer_depuis_une_broche(app):
    """Sur la broche « session » d'une requête, le menu propose « Session web », et pas de constante : le bloc
    se pose et se câble. Le fil d'une session est un trait double fin, à la couleur de son type. De même pour un
    serveur et pour une requête reçue."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Lire une adresse (GET)", 520, 120)               # n1
    pin(page, "n1", "web").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    page.get_by_role("menuitem", name="Session web", exact=True).click()              # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    expect_no_error(page)
    fil = page.locator(".wire.t-web_session")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".core")).to_have_count(1)

    place(page, "Répondre", 820, 320)                             # n3
    pin(page, "n3", "request").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    page.get_by_role("menuitem", name="Attendre une requête", exact=True).click()     # n4
    expect(page.locator('.node[data-id="n4"]')).to_have_count(1)
    expect(page.locator(".wire.t-web_request")).to_have_count(1)
    pin(page, "n4", "server").click(button="right")
    page.get_by_role("menuitem", name="Servir (HTTP)", exact=True).click()            # n5
    expect(page.locator('.node[data-id="n5"]')).to_have_count(1)
    expect(page.locator(".wire.t-web_server")).to_have_count(1)
    expect_no_error(page)
    # Les trois fils ont chacun leur couleur.
    # Lues d'un seul coup dans la page : un fil redessiné entre deux appels serait lu détaché (une couleur vide).
    couleurs = page.evaluate("""() => ['web_session', 'web_server', 'web_request'].map(
        (t) => getComputedStyle(document.querySelector(`.wire.t-${t} .line`)).stroke)""")
    assert len(set(couleurs)) == 3 and "rgba(0, 0, 0, 0)" not in couleurs, couleurs
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["web.get", "web.reply", "web.serve", "web.session", "web.wait_request"]
    assert vi["format"] < 23     # des blocs, pas de variable de ces types


def test_une_session_ne_va_pas_sur_un_bloc_generique(app):
    """Une session câblée sur « Afficher » : l'erreur le dit, et nomme la famille."""
    srv, page = app
    nodes = [node("n1", "web.session", 40, 40), node("n2", "console.print", 300, 40)]
    prepared(srv, page, "Refus", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "x"))])})
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-problems, #pane-errors, .dock").first).to_contain_text("ne prend pas de session web : seuls les blocs de la famille Web s'en servent")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_les_trois_types(app):
    """Une variable peut être une session web, un serveur HTTP ou une requête reçue : globale, elle n'est pas une
    constante ; locale, elle n'a pas de valeur à saisir, et le VI prend le format 23."""
    srv, page = app
    new_project(page, "Types36")
    open_globals(page, "Types36")
    g1 = add_global(page, "api", "web_session")
    expect_globals(srv, "Types36", [{"id": "g1", "name": "api", "type": "web_session"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    expect(gfield(page, "item", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::WebSession api;")
    gfield(page, "type", g1).select_option("web_server")
    expect_globals(srv, "Types36", [{"id": "g1", "name": "api", "type": "web_server"}])
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::WebServer api;")
    gfield(page, "type", g1).select_option("web_request")
    expect_globals(srv, "Types36", [{"id": "g1", "name": "api", "type": "web_request"}])
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::WebRequest api;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "web.close", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "web"))], [var("v1", "api", "web_session")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("web_session")
    expect(page.locator("#inspector")).to_contain_text("session ordinaire")
    assert saved_vi(srv, "Variable", "Main")["variables"][0]["type"] == "web_session"
    inspector(page, "dataType").select_option("web_server")
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "web_server" and vi["format"] == 23, (vi["variables"], vi["format"])
    # La variable est devenue un serveur : « Fermer la session » n'en veut pas.
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "dataType").select_option("web_session")
    expect_no_error(page)


def test_l_exemple_s_execute(app):
    """DemoWeb, ouvert et exécuté depuis l'éditeur : le serveur dans sa tâche, le client dans le diagramme ; puis
    une seconde fois sans recompiler."""
    srv, page = app
    open_vi(page, "Main", project="DemoWeb")
    activate(page, "DemoWeb")
    expect_no_error(page)
    attendu = ["tension lue = 12.4", "réponse à la consigne = consigne reçue : 3.3 V", "code d'une adresse inconnue = 404"]
    out = run(page)
    assert program_lines(out) == attendu, out
    assert "web_transport.cpp" in out and "link_transport.cpp" in out
    out = run(page)
    assert program_lines(out) == attendu, out
    assert "Déjà compilé" in out
