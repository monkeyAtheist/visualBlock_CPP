"""La famille Son dans l'éditeur (0.52) : sa tuile après Vidéo, ses quatre groupes, son aide ; les blocs proposés sur une
broche qui attend un son, et son fil ; le type « Son » d'une variable, d'une globale, des éléments d'une file ; et
l'exemple DemoSon, exécuté depuis l'éditeur (ici, sans carte son : tout, sauf la carte son, que l'erreur dit).

    python3 -m pytest tests/test_ui_son.py
"""
import os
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

GROUPES = ["Fichier", "Micro et haut-parleur", "Créer et mesurer", "Transformer"]


def test_la_famille_son(app):
    """La tuile « Son » suit Vidéo, son pictogramme (un haut-parleur) aux couleurs du son ; sa plaque a quatre groupes,
    seize blocs, dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la recherche trouve les blocs par les mots
    d'ailleurs (« microphone », « dbfs », « resample ») comme par les siens."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    assert noms.index("Son") == noms.index("Vidéo") + 1 == noms.index("Wi-Fi") - 1, noms   # le Wi-Fi suit (0.53)
    expect(tile(page, "Son").locator("svg .t-sound")).to_have_count(1)
    tile(page, "Son").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Son")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("16")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert noms[:3] == ["Lire un son", "Écrire un son", "Lister les périphériques audio"] and noms[-1] == "Réunir en stéréo", noms
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="son"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Son$"))
    for texte in ("« Enregistrer un son »", "Fil rouge brique, en ruban rythmé", "WASAPI", "ALSA", "dBFS", "Erreur −17"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("microphone", "Enregistrer un son"), ("wav", "Lire un son"), ("haut-parleur", "Jouer un son"), ("dbfs", "Niveau du son"),
                      ("concaténer", "Mettre bout à bout"), ("resample", "Rééchantillonner"), ("bip", "Générer un son"), ("wasapi", "Lister les périphériques audio")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_creer_depuis_une_broche(app):
    """Sur la broche « son » d'un bloc, le menu propose « Lire un son », « Générer un son » et « Enregistrer un son » ;
    jamais de constante. Le bloc se pose et se câble ; le fil d'un son est un ruban rouge brique, son âme rythmée."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Niveau du son", 560, 120)                       # n1
    assert page.locator('.pin.in[data-node="n1"][data-pin="sound"] title').text_content() == "son : son"
    pin(page, "n1", "sound").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    for autre in ("Lire un son", "Enregistrer un son"):
        expect(page.get_by_role("menuitem", name=autre, exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Générer un son", exact=True).click()   # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    fil = page.locator(".wire.t-sound")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bsnd\b"))
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(178, 80, 80)")
    expect(fil.locator(".core").first).to_have_css("stroke-dasharray", "6px, 2px, 1.5px, 2px")

    page.locator('.node[data-id="n1"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Niveau du son")
    aide(page, "son", "WASAPI")
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["sound.generate", "sound.level"]
    assert vi["format"] < 37     # des blocs, pas de variable de ce type


def test_le_type_son(app):
    """Une variable peut être un son : globale, elle n'est jamais une constante ; locale, elle n'a pas de valeur à saisir
    (« son vide ») ; une file d'attente en contient ; le VI prend le format 37."""
    srv, page = app
    new_project(page, "Types52")
    open_globals(page, "Types52")
    g1 = add_global(page, "bip", "sound")
    expect_globals(srv, "Types52", [{"id": "g1", "name": "bip", "type": "sound"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Sound bip;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "sound.level", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "sound"))], [var("v1", "alarme", "sound")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("sound")
    options = inspector(page, "dataType").locator("option").all_inner_texts()
    assert options[options.index("Image") + 1] == "Son", options
    expect(page.locator("#inspector")).to_contain_text("son vide")
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")
    assert conseil.startswith("Rien à saisir : un son part vide."), conseil
    # Devenue une image, elle ne va plus sur la broche « son » ; redevenue un son, le VI s'enregistre au format 37.
    inspector(page, "dataType").select_option("image")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    expect(page.locator("#inspector")).to_contain_text("image vide")
    inspector(page, "dataType").select_option("sound")
    expect_no_error(page)
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "sound" and vi["format"] == 37, (vi["variables"], vi["format"])
    # Une file d'attente de sons.
    inspector(page, "dataType").select_option("queue")
    assert "Son" in inspector(page, "itemType").locator("option").all_inner_texts()
    inspector(page, "itemType").select_option("sound")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")     # une file ne va pas sur la broche « son »
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "queue<sound>" and vi["format"] == 37, (vi["variables"], vi["format"])


def test_l_exemple_s_execute(app):
    """DemoSon, ouvert et exécuté depuis l'éditeur : le la écrit, relu, mesuré, la mélodie écrite ; sans carte son,
    « En cas d'erreur » le dit. Les fils des sons vont du la et du mi à la mélodie, et entrent dans la gestion d'erreur."""
    srv, page = app
    open_vi(page, "Main", project="DemoSon")
    activate(page, "DemoSon")
    expect_no_error(page)
    expect(page.locator(".wire.t-sound >> visible=true").first).to_be_visible()
    out = run(page)
    v = dict(l.split(" = ", 1) for l in program_lines(out))
    assert sorted(v) == sorted(["la 440", "WAV relu identique", "fréquence mesurée", "niveau (dBFS)", "mélodie", "sorties audio", "carte son"]), out
    assert (v["la 440"], v["WAV relu identique"], v["mélodie"]) == ("son de 1 s, 44100 Hz, mono", "true", "son de 2 s, 44100 Hz, stéréo"), out
    assert v["carte son"].startswith("pas de son : "), out
    for nom in ("la440.wav", "melodie.wav"):
        assert os.path.exists(os.path.join(srv.workspace, "DemoSon", "sorties", nom)), nom
