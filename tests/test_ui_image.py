"""La famille Image dans l'éditeur (0.50) : sa tuile après les Fichiers, ses cinq groupes, son aide ; les blocs proposés
sur une broche qui attend une image, le fil d'une image ; le type « Image » d'une variable, d'une file d'attente ; et
l'exemple DemoImage, exécuté depuis l'éditeur (sous Linux : tout, sauf la capture).

    python3 -m pytest tests/test_ui_image.py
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

GROUPES = ["Fichiers et capture", "Créer et mesurer", "Transformer", "Retoucher", "Tableaux"]


def test_la_famille_image(app):
    """La tuile « Image » suit les Fichiers, son pictogramme à la couleur des images ; sa plaque a cinq groupes, 31 blocs,
    dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la recherche trouve les blocs par les mots d'ailleurs
    (« screenshot », « png », « otsu ») comme par les siens."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    assert noms.index("Image") == noms.index("Fichiers") + 1 == noms.index("Vidéo") - 1, noms   # la Vidéo suit (0.51)
    expect(tile(page, "Image").locator("svg .t-image")).to_have_count(2)
    tile(page, "Image").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Image")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("31")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    noms = plate(page).locator(".pose-name").all_inner_texts()
    assert noms[:3] == ["Lire une image", "Écrire une image", "Capturer l'écran"] and noms[-1] == "Tableau de couleurs en image", noms
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="images"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Images$"))
    for texte in ("Fil bleu canard, en ruban percé", "« Montrer l'image »", "0xFFFF0000", "Pas de tableau d'images", "Erreur −15"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("screenshot", "Capturer l'écran"), ("png", "Lire une image"), ("otsu", "Seuil"), ("sobel", "Contours"),
                      ("printwindow", "Capturer une fenêtre"), ("miniature", "Redimensionner"), ("argb", "Couleur (RVBA)"),
                      ("gaussien", "Flou"), ("logo", "Coller une image")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_creer_depuis_une_broche(app):
    """Sur la broche « image » d'un bloc, le menu propose de quoi la lire, la créer ou la capturer, et pas de constante :
    le bloc se pose et se câble. Le fil d'une image est un ruban bleu canard, à l'âme percée ; « Pivoter » a ses choix
    dans sa fiche, et son aide."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Pivoter", 560, 120)                               # n1
    assert page.locator('.pin.in[data-node="n1"][data-pin="image"] title').text_content() == "image : image"
    pin(page, "n1", "image").click(button="right")
    expect(page.locator(".menu-item", has_text="Créer une constante")).to_have_count(0)
    for autre in ("Nouvelle image", "Capturer l'écran"):
        expect(page.get_by_role("menuitem", name=autre, exact=True)).to_have_count(1)
    page.get_by_role("menuitem", name="Lire une image", exact=True).click()                 # n2
    expect(page.locator('.node[data-id="n2"]')).to_have_count(1)
    fil = page.locator(".wire.t-image")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bimg\b"))
    expect(fil.locator(".core")).to_have_count(1)
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(31, 127, 158)")
    expect(fil.locator(".core").first).to_have_css("stroke-dasharray", re.compile(r"\d"))   # une âme percée : des tirets
    expect_no_error(page)

    page.locator('.node[data-id="n1"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Pivoter")
    choix = page.locator("#inspector select option").all_inner_texts()
    assert choix == ["Un quart de tour à droite", "Un demi-tour", "Un quart de tour à gauche"], choix
    page.locator("#inspector select").first.select_option("Un demi-tour")
    aide(page, "images", "PNG, BMP et JPEG")
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["image.read", "image.rotate"]
    assert [n.get("props", {}).get("angle") for n in vi["diagram"]["nodes"] if n["type"] == "image.rotate"] == [180]
    assert vi["format"] < 35     # des blocs, pas de variable de ce type


def test_une_image_ne_forme_pas_de_tableau(app):
    """Une image câblée sur « Construire un tableau » : l'erreur le dit. Sur « Afficher », elle s'affiche."""
    srv, page = app
    nodes = [node("n1", "image.new", 40, 40), node("n2", "arr.build", 320, 40), node("n3", "console.print", 320, 160)]
    wires = [wire_(1, ("n1", "out"), ("n2", "e")), wire_(2, ("n1", "out"), ("n3", "x"))]
    prepared(srv, page, "Refus", {"Main": (nodes, wires)})
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text(re.compile("erreur"))
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-problems, #pane-errors, .dock").first).to_contain_text(
        "Une image ne forme pas de tableau : « Construire un tableau » en ferait un tableau d'images.")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_le_type_image(app):
    """Une variable peut être une image : globale, elle n'est pas une constante ; locale, elle n'a pas de valeur à saisir
    (« image vide ») ; une file d'attente peut en contenir ; le VI prend le format 35."""
    srv, page = app
    new_project(page, "Types50")
    open_globals(page, "Types50")
    g1 = add_global(page, "dernière", "image")
    expect_globals(srv, "Types50", [{"id": "g1", "name": "dernière", "type": "image"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    # Une constante qui devient une image cesse d'être une constante : plus aucune case n'ôterait la marque.
    g2 = add_global(page, "seuil", "f64")
    gfield(page, "const", g2).check()
    expect_globals(srv, "Types50", [True], lambda gs: [g.get("const", False) for g in gs if g["id"] == g2])
    gfield(page, "type", g2).select_option("image")
    expect_globals(srv, "Types50", [{"id": g2, "name": "seuil", "type": "image"}], lambda gs: [g for g in gs if g["id"] == g2])
    expect(gfield(page, "const", g2)).to_have_count(0)
    page.locator(f'#page tbody.g-var[data-global="{g2}"] .g-delete').click()
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(f'#page tbody.g-var[data-global="{g2}"]')).to_have_count(0)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Image derniere;")
    page.locator(".dock-tabs button", has_text="Console").click()

    nodes = [rd("n1", "v1", 40, 40), node("n2", "image.gray", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "image"))], [var("v1", "photo", "image")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("image")
    assert "Image" in inspector(page, "dataType").locator("option").all_inner_texts()
    expect(page.locator("#inspector")).to_contain_text("image vide")
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")
    assert conseil.startswith("Rien à saisir : une image part vide."), conseil
    # Devenue une chaîne, elle ne va plus sur la broche « image » ; redevenue une image, le VI s'enregistre au format 35.
    inspector(page, "dataType").select_option("string")
    expect(page.locator(".cart-cell.bad .cart-val")).to_have_text("1 erreur")
    inspector(page, "dataType").select_option("image")
    expect_no_error(page)
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "image" and vi["format"] == 35, (vi["variables"], vi["format"])
    # Une file d'attente d'images : ses éléments se choisissent parmi les valeurs, l'image comprise.
    inspector(page, "dataType").select_option("queue")
    assert "Image" in inspector(page, "itemType").locator("option").all_inner_texts()
    inspector(page, "itemType").select_option("image")
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "queue<image>" and vi["format"] == 35, vi["variables"]


def test_l_exemple_s_execute(app):
    """DemoImage, ouvert et exécuté depuis l'éditeur : la mire écrite, relue et comparée ; ses contours, la composition ;
    sous Linux, le cas « Windows ? » faux dit que la capture ne se fait que sous Windows. Le sous-VI « Mire » s'ouvre,
    sa boucle porte l'image dans un registre."""
    srv, page = app
    open_vi(page, "Main", project="DemoImage")
    activate(page, "DemoImage")
    expect_no_error(page)
    # Un fil tout droit (w1, vers la sortie « mire ») n'a pas de hauteur : Playwright le compte pour caché.
    expect(page.locator(".wire.t-image >> visible=true").first).to_be_visible()
    out = run(page)
    lignes = program_lines(out)
    assert [l.split(" = ", 1)[0] for l in lignes] == ["mire", "PNG relu identique", "BMP relu identique", "JPEG écart moyen", "seuil des contours",
                                                      "composition", "capture"], out
    assert lignes[0] == "mire = image 320 × 240" and lignes[-1] == "capture = sous Windows seulement", out
    assert os.path.exists(os.path.join(srv.workspace, "DemoImage", "sorties", "contours.png"))
    open_vi(page, "Mire", project="DemoImage")
    expect_no_error(page)
    expect(page.locator('.node[data-id="lp"]')).to_have_count(1)
    expect(page.locator(".wire.t-image")).not_to_have_count(0)
