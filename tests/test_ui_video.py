"""La famille Vidéo dans l'éditeur (0.51) : sa tuile après Image, ses deux groupes, son aide ; les blocs proposés sur
une broche qui attend une caméra ou une vidéo, le fil de chacune ; les types « Caméra » et « Vidéo » d'une variable ; et
l'exemple DemoVideo, exécuté depuis l'éditeur (ici, sans caméra : tout, sauf la caméra, que l'erreur dit).

    python3 -m pytest tests/test_ui_video.py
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

GROUPES = ["Caméra", "Fichier vidéo"]


def test_la_famille_video(app):
    """La tuile « Vidéo » suit Image, son pictogramme aux couleurs de la caméra et de la vidéo ; sa plaque a deux groupes,
    onze blocs, dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la recherche trouve les blocs par les mots
    d'ailleurs (« webcam », « mp4 », « grab ») comme par les siens."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    assert noms.index("Vidéo") == noms.index("Image") + 1 == noms.index("Son") - 1, noms   # le Son suit (0.52)
    expect(tile(page, "Vidéo").locator("svg .t-camera")).to_have_count(2)
    expect(tile(page, "Vidéo").locator("svg .t-video")).to_have_count(1)
    tile(page, "Vidéo").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Vidéo")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("11")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert noms[:3] == ["Lister les caméras", "Ouvrir une caméra", "Lire l'image de la caméra"] and noms[-1] == "Fermer la vidéo", noms
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="video"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Caméra et vidéo$"))
    for texte in ("« Ouvrir une caméra »", "Fil orange, trait fin", "Fil vert olive, trait fin", "MJPEG", "Erreur −16"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("webcam", "Ouvrir une caméra"), ("mp4", "Ouvrir une vidéo"), ("grab", "Lire l'image de la caméra"), ("v4l2", "Lister les caméras"),
                      ("codec", "Propriétés de la vidéo"), ("finaliser", "Fermer la vidéo")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_creer_depuis_une_broche(app):
    """Sur la broche « caméra » d'un bloc, le menu propose « Ouvrir une caméra » ; sur une broche « vidéo », « Créer une
    vidéo » et « Ouvrir une vidéo » ; jamais de constante. Le bloc se pose et se câble ; le fil d'une caméra est orange,
    celui d'une vidéo vert olive, tous deux fins, comme les références."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Propriétés de la caméra", 560, 120)                # n1
    assert page.locator('.pin.in[data-node="n1"][data-pin="camera"] title').text_content() == "caméra : caméra"
    pin(page, "n1", "camera").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    page.get_by_role("menuitem", name="Ouvrir une caméra", exact=True).click()             # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    fil = page.locator(".wire.t-camera")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(181, 83, 42)")

    place(page, "Ajouter une image", 560, 320)                       # n3
    pin(page, "n3", "video").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    expect(page.get_by_role("menuitem", name="Ouvrir une vidéo", exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Créer une vidéo", exact=True).click()               # n4
    fil = page.locator(".wire.t-video")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bref\b"))
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(92, 111, 31)")

    page.locator('.node[data-id="n1"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Propriétés de la caméra")
    aide(page, "video", "Media Foundation")
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["video.camera_info", "video.camera_open", "video.create", "video.write"]
    assert vi["format"] < 36     # des blocs, pas de variable de ce type


def test_les_types_camera_et_video(app):
    """Une variable peut être une caméra ou une vidéo : globale, elle n'est jamais une constante ; locale, elle n'a pas de
    valeur à saisir (« caméra fermée », « vidéo fermée ») ; une file d'attente n'en contient pas ; le VI prend le
    format 36."""
    srv, page = app
    new_project(page, "Types51")
    open_globals(page, "Types51")
    g1 = add_global(page, "webcam", "camera")
    expect_globals(srv, "Types51", [{"id": "g1", "name": "webcam", "type": "camera"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    g2 = add_global(page, "film", "video")
    expect(gfield(page, "const", g2)).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Camera webcam;")
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Video film;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "video.camera_info", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "camera"))], [var("v1", "objectif", "camera")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("camera")
    options = inspector(page, "dataType").locator("option").all_inner_texts()
    assert options[-3:] == ["Caméra", "Vidéo", "Appareil BLE"], options   # l'appareil BLE les suit (0.58)
    expect(page.locator("#inspector")).to_contain_text("caméra fermée")
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")
    assert conseil.startswith("Rien à saisir : elle part fermée. « Ouvrir une caméra » l'ouvre."), conseil
    # Devenue une vidéo, elle ne va plus sur la broche « caméra » ; redevenue une caméra, le VI s'enregistre au format 36.
    inspector(page, "dataType").select_option("video")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    expect(page.locator("#inspector")).to_contain_text("vidéo fermée")
    inspector(page, "dataType").select_option("camera")
    expect_no_error(page)
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "camera" and vi["format"] == 36, (vi["variables"], vi["format"])
    # Une file d'attente : ses éléments sont des valeurs, ni caméra ni vidéo.
    inspector(page, "dataType").select_option("queue")
    elements = inspector(page, "itemType").locator("option").all_inner_texts()
    assert "Caméra" not in elements and "Vidéo" not in elements, elements


def test_l_exemple_s_execute(app):
    """DemoVideo, ouvert et exécuté depuis l'éditeur : le film écrit, relu, son mouvement mesuré, l'image du milieu
    écrite ; sans caméra, « En cas d'erreur » le dit. Le sous-VI « Image » s'ouvre ; dans « Main », les fils des vidéos
    passent par les registres des boucles."""
    srv, page = app
    open_vi(page, "Main", project="DemoVideo")
    activate(page, "DemoVideo")
    expect_no_error(page)
    expect(page.locator(".wire.t-video >> visible=true").first).to_be_visible()
    out = run(page)
    v = dict(l.split(" = ", 1) for l in program_lines(out))
    assert sorted(v) == sorted(["film", "écart moyen entre deux images", "image du milieu", "caméras", "caméra"]), out
    assert v["film"] == "320 × 240, 25 i/s, 50 images, 2.0 s, MJPG", out
    assert v["caméra"].startswith("pas de caméra : aucune caméra n'est branchée"), out
    assert os.path.exists(os.path.join(srv.workspace, "DemoVideo", "sorties", "film.avi"))
    assert os.path.exists(os.path.join(srv.workspace, "DemoVideo", "sorties", "milieu.png"))
    open_vi(page, "Image", project="DemoVideo")
    expect_no_error(page)
    expect(page.locator(".wire.t-image")).not_to_have_count(0)
