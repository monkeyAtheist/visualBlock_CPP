"""Les liaisons dans l'éditeur (0.35) : la famille de blocs, le fil d'une liaison, « Ouvrir… » proposé sur une
broche qui attend une liaison, une écoute ou un socket UDP, les trois types pour une variable, et un programme
qui se parle à lui-même, exécuté depuis l'éditeur.

    python3 -m pytest tests/test_ui_liaisons.py
"""
import re

from playwright.sync_api import expect

from test_ui import app, browser, new_project, pin, place, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_extraction import prepared
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save
from test_ui_variables import add_global, expect_globals, gfield, inspector, open_globals, saved_after, select
from test_core import node, wire as wire_
from test_variables import rd, var
from test_liaisons import echo_tcp

GROUPES = ["Ouvrir", "Lire et écrire", "Liaison", "Port série", "Programme lancé", "Serveur", "En arrière-plan", "UDP", "SSH", "Octets"]


def test_la_famille_liaisons(app):
    """Une tuile à elle dans le menu de pose, entre Instruments et Web, ses neuf groupes ; aucun nom ne s'y
    coupe ; la recherche trouve un port série par « uart », une somme de contrôle par « crc »."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    names = pose.locator(".pose-tile-name").all_inner_texts()
    assert names.index("Liaisons") == names.index("Instruments") + 1 == names.index("Web") - 1, names
    tile(page, "Liaisons").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Liaisons")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("53")   # avec « Lancer avec des arguments » (0.36) et le groupe SSH (0.37)
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    # « Octets en nombres » a quitté la famille Instruments pour le groupe Octets.
    assert "Octets en nombres" in plate(page).locator(".pose-name").all_inner_texts()
    tile(page, "Instruments").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Instruments")
    assert "Octets en nombres" not in plate(page).locator(".pose-name").all_inner_texts()
    expect(plate(page).locator(".pose-count")).to_have_text("12")
    page.keyboard.press("Escape")
    # L'aide a une rubrique à elle.
    page.locator("#btn-help").click()   # l'aide, une fenêtre à sujets (0.44)
    page.locator('.help-topic[data-topic="liaisons"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text("Liaisons")
    expect(page.locator(".help-window")).to_contain_text("« Recevoir dans une file »")
    expect(page.locator(".help-window")).to_contain_text("Erreur −10")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("uart", "Ouvrir un port série"), ("crc", "Somme de contrôle"), ("socket", "Ouvrir un socket UDP"),
                      ("asynchrone", "Recevoir dans une file"), ("stdin", "Lancer un programme"), ("modbus", "Somme de contrôle")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_ouvrir_depuis_une_broche(app):
    """Sur la broche « liaison » de « Lire une ligne », le menu propose les quatre blocs qui en ouvrent une, et
    pas de constante : le bloc choisi se pose et se câble. Le fil d'une liaison est un trait double fin, à la
    couleur de son type. De même pour une écoute et pour un socket UDP."""
    srv, page = app
    new_project(page, "Ouvrir")
    place(page, "Lire une ligne", 520, 120)                       # n1
    pin(page, "n1", "link").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    for bloc in ("Ouvrir un port série", "Se connecter (TCP)", "Ouvrir un pipe nommé", "Lancer un programme"):
        expect(page.get_by_role("menuitem", name=bloc, exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Se connecter (TCP)", exact=True).click()       # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    expect_no_error(page)
    fil = page.locator(".wire.t-link")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".core")).to_have_count(1)
    tip = page.locator('.pin[data-node="n1"][data-pin="link"] title').text_content()
    assert tip == "liaison : liaison", tip

    place(page, "Attendre un client", 520, 300)                   # n3
    pin(page, "n3", "listener").click(button="right")
    expect(page.get_by_role("menuitem", name="Créer un pipe nommé", exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Écouter un port (TCP)", exact=True).click()    # n4
    expect(page.locator('.node[data-id="n4"]')).to_have_count(1)
    expect(page.locator(".wire.t-listener")).to_have_count(1)

    place(page, "Recevoir un datagramme", 520, 460)               # n5
    pin(page, "n5", "socket").click(button="right")
    page.get_by_role("menuitem", name="Ouvrir un socket UDP", exact=True).click()     # n6
    expect(page.locator('.node[data-id="n6"]')).to_have_count(1)
    expect(page.locator(".wire.t-udp")).to_have_count(1)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Ouvrir", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["link.accept", "link.read_line", "link.tcp_connect", "link.tcp_listen",
                                                                 "link.udp_open", "link.udp_receive"]
    assert vi["format"] < 22     # des blocs, pas de variable de ces types


def test_une_liaison_ne_va_pas_sur_un_bloc_generique(app):
    """Une liaison câblée sur « Afficher » : l'erreur le dit, et nomme la famille."""
    srv, page = app
    nodes = [node("n1", "link.tcp_connect", 40, 40), node("n2", "console.print", 300, 40)]
    prepared(srv, page, "Refus", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "x"))])})
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-problems, #pane-errors, .dock").first).to_contain_text("ne prend pas de liaison : seuls les blocs de la famille Liaisons s'en servent")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_les_trois_types(app):
    """Une variable peut être une liaison, une écoute ou un socket UDP : globale, elle n'est pas une constante ;
    locale, elle part fermée, et le VI prend le format 22."""
    srv, page = app
    new_project(page, "Types35")
    open_globals(page, "Types35")
    g1 = add_global(page, "banc", "link")
    expect_globals(srv, "Types35", [{"id": "g1", "name": "banc", "type": "link"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    expect(gfield(page, "item", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Link banc;")
    gfield(page, "type", g1).select_option("listener")
    expect_globals(srv, "Types35", [{"id": "g1", "name": "banc", "type": "listener"}])
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Listener banc;")
    gfield(page, "type", g1).select_option("udp")
    expect_globals(srv, "Types35", [{"id": "g1", "name": "banc", "type": "udp"}])
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Udp banc;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "link.is_open", 200, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "link"))], [var("v1", "banc", "link")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("link")
    expect(page.locator("#inspector")).to_contain_text("liaison fermée")
    assert saved_vi(srv, "Variable", "Main")["variables"][0]["type"] == "link"
    inspector(page, "dataType").select_option("listener")
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "listener" and vi["format"] == 22, (vi["variables"], vi["format"])
    # La variable est devenue une écoute : « Liaison ouverte ? » n'en veut pas.
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "dataType").select_option("link")
    expect_no_error(page)


def test_un_programme_qui_se_parle(app):
    """Le serveur dans une tâche et le client dans le diagramme : il s'exécute depuis l'éditeur, puis une
    seconde fois sans recompiler."""
    srv, page = app
    prepared(srv, page, "Echo", {"Main": echo_tcp()})
    expect_no_error(page)
    out = run(page)
    assert program_lines(out) == ["réponse = BONJOUR", "nature = connexion TCP"], out
    assert "link_transport.cpp" in out
    out = run(page)
    assert program_lines(out) == ["réponse = BONJOUR", "nature = connexion TCP"], out
    assert "Déjà compilé" in out
