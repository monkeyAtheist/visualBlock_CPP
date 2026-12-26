"""Les dictionnaires dans l'éditeur (0.56) : la tuile « Dictionnaire » après Tableau, ses trois groupes, son aide ; la
constante dictionnaire, ses entrées saisies une par ligne, sa clé et ses valeurs choisies dans sa fiche ; le fil d'un
dictionnaire, un ruban brun fait de paires ; ce qui se crée depuis ses broches ; le type « Dictionnaire » d'une variable,
d'une globale, d'un champ ; et l'exemple DemoDictionnaire, exécuté depuis l'éditeur.

    python3 -m pytest tests/test_ui_dictionnaires.py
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

GROUPES = ["Créer", "Lire", "Modifier"]


def test_la_famille_dictionnaire(app):
    """La tuile « Dictionnaire » suit Tableau, son pictogramme (trois clés et leurs valeurs) à la couleur des dictionnaires ;
    sa plaque a trois groupes, neuf blocs, dont aucun nom ne se coupe. L'aide a une rubrique à elle ; la recherche trouve les
    blocs par les mots d'ailleurs (« map », « lookup »), comme par les siens."""
    srv, page = app
    new_project(page, "Famille")
    pose = open_pose(page)
    noms = pose.locator(".pose-tile-name").all_inner_texts()
    assert noms.index("Dictionnaire") == noms.index("Tableau") + 1 == noms.index("Cluster") - 1, noms
    expect(tile(page, "Dictionnaire").locator("svg .t-dict")).to_have_count(6)
    tile(page, "Dictionnaire").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Dictionnaire")
    expect(plate(page).locator(".pose-head")).to_have_text(GROUPES)
    expect(plate(page).locator(".pose-count")).to_have_text("9")
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    assert plate(page).locator(".pose-name").all_inner_texts() == [
        "Construire un dictionnaire", "Constante dictionnaire", "Chercher dans le dictionnaire", "Contient la clé ?", "Taille du dictionnaire",
        "Clés et valeurs", "Insérer dans le dictionnaire", "Retirer du dictionnaire", "Fusionner des dictionnaires"]
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    page.locator("#btn-help").click()
    page.locator('.help-topic[data-topic="dictionnaires"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text(re.compile("^Dictionnaires$"))
    for texte in ("« Constante dictionnaire »", "Fil brun, en ruban fait de paires", "std::map", "l'erreur −5", "Pas de tableau de dictionnaires"):
        expect(page.locator(".help-window")).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    for mot, bloc in (("map", "Construire un dictionnaire"), ("lookup", "Chercher dans le dictionnaire"), ("correspondance", "Constante dictionnaire"),
                      ("union", "Fusionner des dictionnaires"), ("remove", "Retirer du dictionnaire"), ("keys", "Clés et valeurs")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=re.compile(re.escape(bloc) + "$"))).to_have_count(1)
    page.locator("#palette-search").fill("")


def test_la_constante_dictionnaire(app):
    """Un double-clic sur la constante dictionnaire ouvre ses entrées, une par ligne ; Ctrl+Entrée les valide, le nœud les
    montre entre accolades, dans l'ordre de leurs clés, celui du programme ; la bulle les montre toutes. Sa fiche choisit sa
    clé et ses valeurs : passées à des clés entières, les entrées dont la clé n'est pas un entier s'en vont. Câblée sur « Chercher dans le dictionnaire », son fil est un ruban brun fait de paires, et
    la valeur trouvée prend le type de ses valeurs."""
    srv, page = app
    new_project(page, "Constante")
    place(page, "Constante dictionnaire", 120, 120)                  # n1
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("{ }")
    page.locator('.node[data-id="n1"] .nt-value').dblclick()
    saisie = page.locator("textarea.inline-edit")
    expect(saisie).to_be_visible()
    saisie.fill('U_alim = 5\nI_repos = 0,18\n"ma voie" = 2\n7 = 1')
    saisie.press("Control+Enter")
    tout = "{7 = 1; I_repos = 0.18; U_alim = 5; ma voie = 2}"
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text(tout)
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text(re.compile(r"^\{7 = 1; I_repos = 0\.18; U_alim = 5; .*…$"))
    save(page)
    vi = saved_vi(srv, "Constante", "Main")
    assert vi["diagram"]["nodes"][0]["props"] == {"value": {"7": 1, "U_alim": 5, "I_repos": 0.18, "ma voie": 2}}, vi["diagram"]["nodes"]

    # Une saisie qui ne convient pas (une ligne sans « = ») laisse les entrées telles qu'elles étaient.
    page.locator('.node[data-id="n1"] .nt-value').dblclick()
    page.locator("textarea.inline-edit").fill("U_alim 5")
    page.locator("textarea.inline-edit").press("Control+Enter")
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text(tout)

    page.locator('.node[data-id="n1"] .nt-value').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Constante dictionnaire")
    expect(inspector(page, "const-key")).to_have_value("string")
    expect(inspector(page, "const-item")).to_have_value("f64")
    assert "Complexe (CDB)" not in inspector(page, "const-item").locator("option").all_inner_texts()
    inspector(page, "const-key").select_option("i32")
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text("{7 = 1}")
    inspector(page, "const-item").select_option("string")
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text('{7 = "1"}')
    expect(inspector(page, "value")).to_have_value("7 = 1")
    inspector(page, "value").fill('7 = sept\n-3 = " moins trois "')
    inspector(page, "value").press("Tab")
    expect(page.locator('.node[data-id="n1"] .nt-value')).to_have_text('{-3 = " moins trois "; 7 = "sept"}')
    save(page)
    props = saved_vi(srv, "Constante", "Main")["diagram"]["nodes"][0]["props"]
    assert props == {"type": "dict<i32,string>", "value": {"7": "sept", "-3": " moins trois "}}, props

    place(page, "Chercher dans le dictionnaire", 420, 100)            # n2
    page.locator('.node[data-id="n1"] .pin.out').first.click()
    pin(page, "n2", "dict").click()
    fil = page.locator(".wire.t-dict")
    expect(fil).to_have_count(1)
    expect(fil).to_have_class(re.compile(r"\bdic\b"))
    expect(fil.locator(".line").first).to_have_css("stroke", "rgb(139, 94, 60)")
    expect(fil.locator(".core").first).to_have_css("stroke-dasharray", "2px, 1.5px, 2px, 4.5px")
    expect(page.locator('.pin.out[data-node="n2"][data-pin="value"]')).to_have_class(re.compile(r"\bt-string\b"))
    expect(page.locator('.pin.in[data-node="n2"][data-pin="key"]')).to_have_class(re.compile(r"\bt-i32\b"))


def test_creer_depuis_une_broche(app):
    """Sur l'entrée « dictionnaire » d'un bloc, le menu propose une constante dictionnaire, déjà câblée ; sur une entrée
    « clé », une constante chaîne. Le bloc a sa rubrique d'aide."""
    srv, page = app
    new_project(page, "Creer")
    place(page, "Contient la clé ?", 520, 160)                       # n1
    pin(page, "n1", "dict").click(button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()   # n2
    expect(page.locator('.node[data-id="n2"] .nt-value')).to_have_text("{ }")
    pin(page, "n1", "key").click(button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()   # n3
    expect(page.locator('.node[data-id="n3"]')).to_have_class(re.compile(r"\bt-string\b"))
    expect(page.locator(".wire.t-dict")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Creer", "Main")
    assert sorted(n["type"] for n in vi["diagram"]["nodes"]) == ["const.dict", "const.string", "dict.has"]
    assert vi["format"] < 39     # des blocs, pas de variable de ce type
    page.locator('.node[data-id="n1"] .nt-title').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Contient la clé ?")


def test_le_type_dictionnaire(app):
    """Une variable peut être un dictionnaire : sa fiche choisit sa clé, le type de ses valeurs et leur forme, et ses entrées
    se saisissent une par ligne ; le VI s'enregistre au format 39. Une globale aussi, et le champ d'un cluster ; un
    dictionnaire de clusters n'a pas d'entrées à saisir."""
    srv, page = app
    nodes = [rd("n1", "v1", 40, 40), node("n2", "dict.size", 240, 30)]
    prepared(srv, page, "Variable", {"Main": (nodes, [wire_(1, ("n1", "out"), ("n2", "dict"))], [var("v1", "gains", "dict<string,f64>")])})
    expect_no_error(page)
    select(page, "n1")
    expect(inspector(page, "dataType")).to_have_value("dict")
    options = inspector(page, "dataType").locator("option").all_inner_texts()
    assert options[options.index("Dictionnaire") + 1] == "Image", options
    expect(inspector(page, "keyType")).to_have_value("string")
    expect(inspector(page, "itemType")).to_have_value("f64")
    expect(inspector(page, "itemShape")).to_have_value("0")
    inspector(page, "keyType").select_option("u8")
    inspector(page, "itemShape").select_option("1")
    expect_no_error(page)
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0]["type"] == "dict<u8,f64[]>" and vi["format"] == 39, (vi["variables"], vi["format"])
    conseil = page.locator("#inspector .insp-label.has-tip", has_text="Valeur initiale").get_attribute("title")
    assert conseil.startswith("Rien à saisir : un dictionnaire de ces valeurs part vide."), conseil
    inspector(page, "itemShape").select_option("0")
    inspector(page, "var-default").fill("1 = 2,5\n0x10 = 3")
    inspector(page, "var-default").press("Tab")
    vi = saved_after(page, srv, "Variable")
    assert vi["variables"][0] == {"id": "v1", "name": "gains", "type": "dict<u8,f64>", "scope": "local", "default": {"1": 2.5, "16": 3}}, vi["variables"]

    open_globals(page, "Variable")
    g1 = add_global(page, "codes", "dict")
    expect_globals(srv, "Variable", [{"id": "g1", "name": "codes", "type": "dict<string,f64>", "default": {}}])
    gfield(page, "key", g1).select_option("i32")
    gfield(page, "item", g1).select_option("string")
    expect_globals(srv, "Variable", [{"id": "g1", "name": "codes", "type": "dict<i32,string>", "default": {}}])
    gfield(page, "default", g1).fill("-4 = valeur refusée")
    gfield(page, "default", g1).press("Tab")
    expect_globals(srv, "Variable", [{"id": "g1", "name": "codes", "type": "dict<i32,string>", "default": {"-4": "valeur refusée"}}])
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern std::map<int32_t, std::string> codes;")
    page.locator(".dock-tabs button", has_text="Console").click()


def test_l_exemple_s_execute(app):
    """DemoDictionnaire, ouvert et exécuté depuis l'éditeur : ses dix sorties. Ses fils de dictionnaires sont visibles."""
    srv, page = app
    open_vi(page, "Main", project="DemoDictionnaire")
    activate(page, "DemoDictionnaire")
    expect_no_error(page)
    expect(page.locator(".wire.t-dict >> visible=true").first).to_be_visible()
    out = run(page)
    v = dict(l.split(" = ", 1) for l in program_lines(out) if " = " in l)
    assert v["réglages"] == '{"gain": 2.5, "moyenne": 64}' and v["mots différents"] == "7" and v["message −4"] == "valeur refusée", out
