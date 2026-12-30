"""Clusters dans l'éditeur (0.38) : la page « Types » du projet, les nœuds « Assembler » et « Désassembler »,
les variables d'un type du projet, le renommage d'un type. Le champ d'un champ, choisi dans la fiche ou par un
clic droit (0.40).

    python3 -m pytest tests/test_ui_clusters.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import activate, app, browser, choose, new_project, open_vi, pin, place, run, saved_vi, wire  # noqa: F401
from test_ui_structures import save
from test_ui_variables import count_requests, idle


def types_du_projet(srv, project):
    with open(os.path.join(srv.workspace, project, "types.json"), encoding="utf-8") as f:
        return json.load(f)["types"]


def ouvre_types(page, project):
    page.locator(f'#tree .tree-row[data-project="{project}"][data-page="types"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Types")
    expect(page.locator("#page h1")).to_have_text("Types")


def saisit(page, key, text):
    """Remplit un champ de la page et valide : la page est redessinée au retour du serveur. Chaque geste de la
    page écrit sur le serveur, qui revérifie ensuite le projet : on attend que plus rien ne soit en route (idle),
    un délai fixe ne suffisant pas derrière un outil lent (compilé avec ASan, par exemple)."""
    champ = page.locator(f'#page [data-key="{key}"]')
    champ.fill(text)
    champ.press("Tab")
    idle(page)


def ajoute(page, tid):
    """Ajoute un champ, ou une valeur à une énumération, par son bouton. Rend l'identifiant pris, lu dans la case de son nom,
    qui attend la saisie."""
    page.locator(f'#page [data-key="t-add-field-{tid}"], #page [data-key="t-add-value-{tid}"]').click()
    idle(page)
    return page.evaluate("document.activeElement.dataset.key").rsplit("-", 1)[1]


def d_un_trait(page, *gestes):
    """Des gestes qui se suivent avant que la page ait pu se redessiner : (case, texte), une saisie ou un choix dans une liste ; ou
    un bouton, une case à cocher, par son nom."""
    page.evaluate("""(gestes) => {
        for (const [cle, texte] of gestes) {
            const el = document.querySelector(`#page [data-key="${cle}"]`);
            if (texte === null) {
                el.click();
                continue;
            }
            el.focus();
            el.value = texte;
            if (el.localName === 'select') el.dispatchEvent(new Event('change', { bubbles: true }));
            el.blur();
        }
    }""", [[g, None] if isinstance(g, str) else list(g) for g in gestes])
    idle(page)


def cree_type(page, tid, nom, champs):
    """Ajoute un type par le bouton de la page, le nomme, puis lui donne ses champs : (nom, type, valeur)."""
    page.locator('#page [data-key="t-add-menu"]').click()   # « Ajouter un type ▾ » (0.44)
    page.locator('.menu [data-key="t-add"]').click()
    expect(page.locator(f'#page [data-key="t-name-{tid}"]')).to_be_focused()
    saisit(page, f"t-name-{tid}", nom)
    for k, (champ, typ, valeur) in enumerate(champs, start=1):
        if k > 1:
            page.locator(f'#page [data-key="t-add-field-{tid}"]').click()
            expect(page.locator(f'#page [data-key="f-name-{tid}-f{k}"]')).to_be_focused()
        saisit(page, f"f-name-{tid}-f{k}", champ)
        if typ != "f64":
            page.locator(f'#page [data-key="f-type-{tid}-f{k}"]').select_option(typ)
            idle(page)
        if valeur is not None:
            saisit(page, f"f-default-{tid}-f{k}", valeur)


def test_la_page_des_types(app):
    """Un type se crée, se nomme et reçoit ses champs sur sa page ; tout part aussitôt vers types.json. Le nom
    d'un type prend sa majuscule ; un nom qui ne convient pas est refusé et dit pourquoi. L'onglet du code
    montre les fichiers générés."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    expect(page.locator("#page .page-empty")).to_contain_text("Aucun type pour l'instant.")
    assert not os.path.exists(os.path.join(srv.workspace, "Essai", "types.json"))

    cree_type(page, "t1", "point", [("x", "f64", None), ("y", "f64", "-1")])
    cree_type(page, "t2", "mesure", [("valeur", "f64", "1,5"), ("unité", "string", "V"), ("origine", "Point", None), ("ok", "bool", None)])
    page.locator('#page [data-key="f-shape-t2-f1"]').select_option("1")     # valeur : un tableau, sa valeur convertie
    idle(page)
    saisit(page, "f-desc-t2-f2", "unité affichée")
    saisit(page, "t-desc-t2", "une mesure et son contexte")
    assert types_du_projet(srv, "Essai") == [
        {"id": "t1", "kind": "cluster", "name": "Point", "fields": [{"id": "f1", "name": "x", "type": "f64"}, {"id": "f2", "name": "y", "type": "f64", "default": -1}]},
        {"id": "t2", "kind": "cluster", "name": "Mesure", "description": "une mesure et son contexte", "fields": [
            {"id": "f1", "name": "valeur", "type": "f64[]"}, {"id": "f2", "name": "unité", "type": "string", "default": "V", "description": "unité affichée"},
            {"id": "f3", "name": "origine", "type": "Point"}, {"id": "f4", "name": "ok", "type": "bool"}]}]
    # La carte dit le nom C++ de la struct, et celui d'un membre quand il diffère du nom du champ.
    carte = page.locator('#page .type-card[data-type="t2"]')
    expect(carte.locator(".type-head .g-ident")).to_have_text("flt::Mesure")
    expect(carte.locator('tr[data-field="f2"] .g-ident')).to_have_text("unite")
    expect(carte.locator('tr[data-field="f3"] .insp-static')).to_have_text("valeurs initiales")
    expect(page.locator('#page .type-card[data-type="t1"] .type-usage')).to_contain_text("champ de « Mesure »")
    expect(page.locator(f'#tree .tree-row[data-project="Essai"][data-page="types"] .tree-count')).to_have_text("2")
    expect(page.locator("#inspector")).to_contain_text("2 types, 6 champs.")

    # Les noms : refusés avec leur raison, la page reprend ce qui est enregistré.
    saisit(page, "t-name-t1", "Point[]")
    expect(page.locator(".toast").last).to_contain_text("« Point[] » ne convient pas. Un nom de type commence par une majuscule")
    expect(page.locator('#page [data-key="t-name-t1"]')).to_have_value("Point")
    saisit(page, "t-name-t1", "Mesure")
    expect(page.locator(".toast").last).to_contain_text("Un type nommé « Mesure » existe déjà dans ce projet.")
    saisit(page, "f-name-t2-f2", "ok")
    expect(page.locator(".toast").last).to_contain_text("Le type « Mesure » a déjà un champ « ok ».")
    expect(page.locator('#page [data-key="f-name-t2-f2"]')).to_have_value("unité")
    # Un type ne se contient pas lui-même : « Mesure », qui a un champ « Point », n'est pas proposé aux champs de
    # « Point », ni « Point » lui-même ; « Point » l'est aux champs de « Mesure ».
    # Après les valeurs d'avant la 0.39, les autres nombres : le flottant simple, les entiers de 8 à 64 bits ; puis le dictionnaire (0.56),
    # l'image (0.50) et le son (0.52).
    options = lambda key: page.locator(f'#page [data-key="{key}"] option').evaluate_all("(els) => els.map((e) => e.value)")
    valeurs = ["f64", "i32", "bool", "string", "c64", "mat", "f32", "i8", "i16", "i64", "u8", "u16", "u32", "u64", "dict", "image", "sound"]
    assert options("f-type-t1-f1") == valeurs
    assert options("f-type-t2-f1") == valeurs + ["Point"]

    # L'ordre des champs, leur retrait ; le dernier champ d'un type reste.
    page.locator('#page [data-key="f-down-t1-f1"]').click()
    idle(page)
    assert [f["name"] for f in types_du_projet(srv, "Essai")[0]["fields"]] == ["y", "x"]
    page.locator('#page [data-key="f-delete-t1-f1"]').click()
    idle(page)
    assert [f["name"] for f in types_du_projet(srv, "Essai")[0]["fields"]] == ["y"]
    expect(page.locator('#page [data-key="f-delete-t1-f2"]')).to_be_disabled()

    # Le code : les deux fichiers des types.
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#dock")).to_contain_text("struct Mesure {")
    expect(page.locator("#dock")).to_contain_text("fl_types.cpp")

    # Un type encore employé ne se retire pas ; libre, il se retire après confirmation.
    page.locator('#page [data-key="t-delete-t1"]').click()
    expect(page.locator(".toast").last).to_contain_text("Le type « Point » est encore employé par le champ « origine » du type « Mesure ».")
    expect(page.locator(".dialog")).to_have_count(0)
    page.locator('#page [data-key="t-delete-t2"]').click()
    page.locator(".dialog button", has_text="Supprimer le type").click()
    idle(page)
    assert [t["name"] for t in types_du_projet(srv, "Essai")] == ["Point"]


def test_assembler_et_desassembler(app):
    """Les deux nœuds se prennent dans la palette, une paire par type ; leurs broches sont les champs du type.
    Le programme compose un cluster, l'affiche, en retire un champ. La fiche change le type et les champs
    montrés ; la poignée et le compteur en règlent le nombre."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Mesure", [("valeur", "f64", "1,5"), ("unité", "string", "V"), ("n", "i32", "3")])
    cree_type(page, "t2", "Point", [("x", "f64", None), ("y", "f64", None)])
    open_vi(page, "Main", project="Essai")

    place(page, "Constante numérique", 120, 140)       # n1
    place(page, "Assembler Mesure", 300, 120)          # n2
    place(page, "Désassembler Mesure", 560, 120)       # n3
    place(page, "Afficher", 560, 300)                  # n4
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("2,5")
    page.keyboard.press("Enter")
    # Posés avec tous les champs du type : une broche chacun, à l'identifiant du champ.
    for champ in ("f1", "f2", "f3"):
        expect(pin(page, "n2", champ)).to_have_count(1)
        expect(pin(page, "n3", champ)).to_have_count(1)
    expect(page.locator('.node[data-id="n2"] .nt-title')).to_have_text("Assembler Mesure")

    # « Assembler » ne garde que le champ câblé : les autres gardent leur valeur initiale.
    page.locator('.node[data-id="n2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Assembler")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Cluster « Mesure »")
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("3")
    page.locator('#inspector [data-key="inputs-less"]').click()
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("1")
    expect(pin(page, "n2", "f2")).to_have_count(0)

    wire(page, ("n1", "out"), ("n2", "f1"))
    wire(page, ("n2", "out"), ("n3", "o"))
    wire(page, ("n2", "out"), ("n4", "x"))
    expect(page.locator(".wire.t-cluster.clu")).to_have_count(2)
    pin(page, "n3", "f2").click(button="right")
    choose(page, "Créer une sortie du VI")
    expect(page.locator(".cart-cell.good .cart-val")).to_have_text("Exécutable")
    out = run(page)
    assert '{valeur: 2.5, unité: "V", n: 3}' in out and "unité = V" in out, out

    vi = saved_vi(srv, "Essai", "Main")
    assert vi["format"] == 25
    props = {n["id"]: n.get("props") for n in vi["diagram"]["nodes"]}
    assert props["n2"] == {"type": "Mesure", "items": ["f1"]} and props["n3"] == {"type": "Mesure", "items": ["f1", "f2", "f3"]}

    # La fiche de « Désassembler » : un champ en remplace un autre, son fil le suit ; un champ de moins.
    page.locator('.node[data-id="n3"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Désassembler")
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(pin(page, "n3", "f3")).to_have_count(0)
    page.locator('#inspector [data-key="prop-1"]').select_option("f3")
    expect(pin(page, "n3", "f3")).to_have_count(1)
    expect(pin(page, "n3", "f2")).to_have_count(0)
    out = run(page)
    assert "unité = 3" in out, out          # la sortie garde son nom, elle reçoit maintenant « n »

    # Un autre type : les broches deviennent les siennes, et les fils qui n'ont plus de broche tombent.
    page.locator('#inspector [data-key="bundle-type"]').select_option("Point")
    expect(page.locator('.node[data-id="n3"] .nt-title')).to_have_text("Désassembler Point")
    expect(page.locator(".toast").last).to_contain_text("fil")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#dock .diag.error").first).to_contain_text("attendu cluster « Point », reçu cluster « Mesure »")


def test_champs_de_champs(app):
    """Un champ d'un type peut être un autre cluster du projet ; « Désassembler » et « Assembler » en montrent les
    champs, à toute profondeur (0.40). Dans la fiche, la liste d'un champ montré propose « limites.min » ; un clic
    droit sur un champ ouvre « Choisir le champ », un sous-menu par cluster. « Assembler » n'offre pas un champ qui
    en recouvre un autre. Le programme lit et écrit les sous-champs ; le VI passe au format 27."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Limites", [("min", "f64", None), ("max", "f64", "10")])
    cree_type(page, "t2", "Mesure", [("valeur", "f64", "4,5"), ("limites", "Limites", None)])
    open_vi(page, "Main", project="Essai")

    place(page, "Assembler Mesure", 120, 140)       # n1
    place(page, "Désassembler Mesure", 400, 120)    # n2
    place(page, "Afficher", 660, 100)               # n3
    place(page, "Afficher", 660, 260)               # n4
    # « Assembler » sans champ : la mesure à ses valeurs initiales.
    page.locator('.node[data-id="n1"]').click()
    page.locator('#inspector [data-key="inputs-less"]').click()
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("0")
    wire(page, ("n1", "out"), ("n2", "o"))

    # La fiche de « Désassembler » : le second champ se choisit parmi tous, sous-champs compris, sauf le premier.
    page.locator('.node[data-id="n2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Désassembler")
    options = lambda key: page.locator(f'#inspector [data-key="{key}"] option').evaluate_all("(els) => els.map((e) => [e.value, e.textContent])")
    assert options("prop-1") == [["f2", "limites"], ["f2.f1", "limites.min"], ["f2.f2", "limites.max"]]
    page.locator('#inspector [data-key="prop-1"]').select_option("f2.f2")
    expect(pin(page, "n2", "f2.f2")).to_have_count(1)
    expect(page.locator('.node[data-id="n2"] .nt-pin.end').nth(1)).to_have_text("limites.max")

    # Clic droit sur le texte d'un champ du nœud : « Choisir le champ » en tête du menu.
    page.locator('.node[data-id="n2"] .nt-pin.end').nth(1).click(button="right")
    expect(page.locator(".menu > .menu-item").first).to_contain_text("Choisir le champ")
    page.keyboard.press("Escape")
    # Clic droit sur la broche du premier champ : « Choisir le champ », « limites », puis « min » ; « max », déjà
    # montré, ne se choisit pas.
    pin(page, "n2", "f1").click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Choisir le champ").click()
    expect(page.locator(".menu.sub > .menu-item", has_text="valeur")).to_contain_text("✓")
    page.locator(".menu.sub > .menu-item.has-sub", has_text="limites").click()
    expect(page.locator(".menu.sub .menu.sub .menu-item", has_text="max")).to_be_disabled()
    page.locator(".menu.sub .menu.sub .menu-item", has_text="min").click()
    expect(pin(page, "n2", "f2.f1")).to_have_count(1)
    expect(pin(page, "n2", "f1")).to_have_count(0)
    wire(page, ("n2", "f2.f1"), ("n3", "x"))
    wire(page, ("n2", "f2.f2"), ("n4", "x"))
    lignes = run(page).splitlines()
    assert "0" in lignes and "10" in lignes, lignes
    vi = saved_vi(srv, "Essai", "Main")
    assert vi["format"] == 27
    assert {n["id"]: n.get("props") for n in vi["diagram"]["nodes"]}["n2"] == {"type": "Mesure", "items": ["f2.f1", "f2.f2"]}

    # « Assembler » : un sous-champ reçoit une valeur. La liste d'un autre champ n'offre ni ce sous-champ, ni le
    # cluster qui le contient.
    page.locator('.node[data-id="n1"]').click()
    page.locator('#inspector [data-key="inputs-more"]').click()
    page.locator('#inspector [data-key="prop-0"]').select_option("f2.f2")
    expect(pin(page, "n1", "f2.f2")).to_have_count(1)
    page.locator('#inspector [data-key="inputs-more"]').click()
    expect(page.locator('#inspector [data-key="prop-1"]')).to_have_value("f1")
    assert options("prop-1") == [["f1", "valeur"], ["f2.f1", "limites.min"]]
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(pin(page, "n1", "f2.f2")).to_have_count(1)
    pin(page, "n1", "f2.f2").click(button="right")
    choose(page, "Créer une constante")                  # n5
    page.locator('.node[data-id="n5"]').dblclick()
    page.locator(".inline-edit").fill("7,5")
    page.keyboard.press("Enter")
    lignes = run(page).splitlines()
    assert "0" in lignes and "7.5" in lignes and "10" not in lignes, lignes
    vi = saved_vi(srv, "Essai", "Main")
    assert {n["id"]: n.get("props") for n in vi["diagram"]["nodes"]}["n1"] == {"type": "Mesure", "items": ["f2.f2"]}


def test_variables_et_renommage(app):
    """Une variable, une globale peuvent être d'un type du projet. Renommer le type enregistre les VI ouverts,
    reporte le nom partout et relit les VI : rien n'est en erreur ensuite."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Mesure", [("valeur", "f64", "1,5")])
    open_vi(page, "Main", project="Essai")
    place(page, "Assembler Mesure", 200, 120)          # n1
    place(page, "Variable", 460, 120, name="m")        # n2 : une écriture
    wire(page, ("n1", "out"), ("n2", "in"))
    page.locator('.node[data-id="n2"]').click()
    # Le type de la variable : les types de base, puis ceux du projet.
    page.locator('#inspector [data-key="dataType"]').select_option("Mesure")
    expect(page.locator("#inspector .insp-static")).to_have_text("valeurs initiales")
    page.locator('#inspector [data-key="shape"]').select_option("1")
    page.locator('#inspector [data-key="shape"]').select_option("0")
    save(page)
    idle(page)
    assert saved_vi(srv, "Essai", "Main")["variables"] == [{"id": "v1", "name": "m", "type": "Mesure", "scope": "local"}]

    # Une globale du même type.
    page.locator('#tree .tree-row[data-project="Essai"][data-page="globals"]').click()
    page.locator('#page [data-key="g-add"]').click()
    idle(page)
    page.locator('#page [data-key="g-type-g1"]').select_option("Mesure")
    idle(page)
    with open(os.path.join(srv.workspace, "Essai", "globals.json"), encoding="utf-8") as f:
        assert json.load(f)["variables"][0]["type"] == "Mesure"

    # Le VI est modifié et pas encore enregistré : le renommage l'enregistre d'abord.
    open_vi(page, "Main", project="Essai")
    place(page, "Désassembler Mesure", 200, 300)       # n3
    ouvre_types(page, "Essai")
    saisit(page, "t-name-t1", "Relevé")
    idle(page)
    assert types_du_projet(srv, "Essai")[0]["name"] == "Relevé"
    vi = saved_vi(srv, "Essai", "Main")
    assert vi["variables"][0]["type"] == "Relevé"
    assert [n["props"]["type"] for n in vi["diagram"]["nodes"] if n["type"] in ("bundle", "unbundle")] == ["Relevé", "Relevé"]
    with open(os.path.join(srv.workspace, "Essai", "globals.json"), encoding="utf-8") as f:
        assert json.load(f)["variables"][0]["type"] == "Relevé"
    expect(page.locator('#page .type-card[data-type="t1"] .type-usage')).to_contain_text("employé dans Main")
    expect(page.locator('#page .type-card[data-type="t1"] .type-usage')).to_contain_text("globale « globale 1 »")
    # Le VI ouvert a été relu : ses nœuds portent le nouveau nom, et la palette aussi.
    open_vi(page, "Main", project="Essai")
    expect(page.locator('.node[data-id="n1"] .nt-title')).to_have_text("Assembler Relevé")
    expect(page.locator('.node[data-id="n3"] .nt-title')).to_have_text("Désassembler Relevé")
    page.locator("#palette-search").fill("Assembler")
    expect(page.locator(".pal-item", has_text="ssembler Relevé")).to_have_count(2)     # « Assembler » et « Désassembler »
    expect(page.locator(".pal-item", has_text="Mesure")).to_have_count(0)
    page.locator("#palette-search").fill("")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#dock")).not_to_contain_text("n'a pas")

    # Encore employé par la globale, puis par le VI ouvert : il ne se retire pas.
    ouvre_types(page, "Essai")
    page.locator('#page [data-key="t-delete-t1"]').click()
    expect(page.locator(".toast").last).to_contain_text("Le type « Relevé » est encore employé par la variable globale « globale 1 ».")
    page.locator('#tree .tree-row[data-project="Essai"][data-page="globals"]').click()
    page.locator('#page [data-key="g-type-g1"]').select_option("f64")
    idle(page)
    ouvre_types(page, "Essai")
    page.locator('#page [data-key="t-delete-t1"]').click()
    expect(page.locator(".toast").last).to_contain_text("Le type « Relevé » est encore employé par le VI « Main ».")
    assert types_du_projet(srv, "Essai")[0]["name"] == "Relevé"


def test_poignee_exemple_et_fautes_de_types(app):
    """La poignée sous « Désassembler » montre un champ de plus ou de moins. L'exemple DemoClusters s'ouvre et
    s'exécute depuis l'éditeur. Une faute dans types.json, écrite à la main, mène à la page des types."""
    srv, page = app
    count_requests(page)
    open_vi(page, "Verifier", project="DemoClusters")
    noeud = page.locator('.node[data-id="u1"]')                      # valeur, limites.min, limites.max (0.40)
    expect(noeud.locator(".nt-title")).to_have_text("Désassembler Mesure")
    noeud.click()
    box = noeud.locator(".count-grip .hit").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 22, steps=4)
    page.mouse.up()
    expect(pin(page, "u1", "f4.f2")).to_have_count(0)                # « limites.max » n'est plus montré : son fil tombe
    expect(page.locator(".toast").last).to_contain_text("fil")
    page.keyboard.press("Control+z")
    expect(pin(page, "u1", "f4.f2")).to_have_count(1)
    expect(page.locator(".wire")).to_have_count(10)

    open_vi(page, "Main", project="DemoClusters")
    activate(page, "DemoClusters")
    out = run(page)
    assert '{voie: "U_alim", valeur: 5.02, unité: "V", limites: {min: 4.75, max: 5.25}, conforme: true}' in out, out
    assert "conformes = 1" in out, out

    # Le fichier des types changé hors de l'éditeur : un champ d'un type inconnu. La faute est celle du projet ;
    # son message ouvre la page des types.
    chemin = os.path.join(srv.workspace, "DemoClusters", "types.json")
    with open(chemin, encoding="utf-8") as f:
        texte = f.read()
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte.replace('"type": "Limites"', '"type": "Bornes"'))
    page.reload()
    page.wait_for_selector(".tab.active")
    count_requests(page)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    faute = page.locator("#dock .diag.error", has_text="Le champ « limites » du type « Mesure » est d'un type que le projet n'a pas : « Bornes ».")
    expect(faute).to_have_count(1)
    expect(faute).to_have_attribute("title", "Ouvrir la page des types")
    faute.click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Types")
    expect(page.locator('#page [data-key="f-type-t2-f4"]')).to_have_value("Bornes")          # proposé tel quel, et dit absent
    expect(page.locator('#page [data-key="f-type-t2-f4"] option:checked')).to_have_text("Bornes (type absent du projet)")
    page.locator('#page [data-key="f-type-t2-f4"]').select_option("Limites")
    idle(page)
    expect(page.locator("#dock .diag.error")).to_have_count(0)


def test_la_croix_d_un_champ(app):
    """Dans la fiche d'« Assembler » et de « Désassembler », une croix à côté de chaque champ retire celui-là ; son fil tombe,
    les autres gardent le leur. « Désassembler » en garde un au moins ; « Assembler » peut n'en montrer aucun : le cluster
    est alors à ses valeurs initiales. Le clic droit sur un champ du nœud offre la même action, à côté de « Choisir le
    champ »."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Mesure", [("valeur", "f64", "1,5"), ("unité", "string", "V"), ("n", "i32", "3")])
    open_vi(page, "Main", project="Essai")
    place(page, "Assembler Mesure", 120, 140)       # n1
    place(page, "Désassembler Mesure", 400, 120)    # n2
    place(page, "Afficher", 660, 100)               # n3
    place(page, "Afficher", 660, 260)               # n4
    wire(page, ("n1", "out"), ("n2", "o"))
    wire(page, ("n2", "f1"), ("n3", "x"))
    wire(page, ("n2", "f3"), ("n4", "x"))
    croix = lambda k: page.locator(f'#inspector [data-key="item-remove-{k}"]')  # noqa: E731
    champs = lambda nid: [p for p in page.locator(f'.pin[data-node="{nid}"]').evaluate_all("(l) => l.map((e) => e.dataset.pin)") if p.startswith("f")]  # noqa: E731

    # « Désassembler » : le premier champ s'en va, avec son fil ; « n », câblé, garde le sien.
    page.locator('.node[data-id="n2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Désassembler")
    croix(0).click()
    expect(pin(page, "n2", "f1")).to_have_count(0)
    expect(page.locator(".toast.info")).to_have_text("Un fil n'a pas pu suivre : il a été retiré.")
    assert champs("n2") == ["f2", "f3"]
    expect(page.locator(".wire")).to_have_count(2)
    page.locator('.node[data-id="n3"]').click()                     # « Afficher » n'a plus rien à montrer
    page.keyboard.press("Delete")
    # Le clic droit sur un champ du nœud.
    page.locator('.node[data-id="n2"] .nt-pin.end', has_text="unité").click(button="right")
    expect(page.locator(".menu > .menu-item").first).to_contain_text("Choisir le champ")
    choose(page, "Retirer cette ligne")
    expect(pin(page, "n2", "f2")).to_have_count(0)
    expect(croix(0)).to_be_disabled()
    pin(page, "n2", "f3").click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Retirer cette ligne")).to_be_disabled()
    page.keyboard.press("Escape")
    expect(page.locator(".wire")).to_have_count(2)

    # « Assembler » : jusqu'au dernier.
    page.locator('.node[data-id="n1"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Assembler")
    croix(1).click()
    expect(pin(page, "n1", "f2")).to_have_count(0)
    assert champs("n1") == ["f1", "f3"]
    croix(1).click()
    expect(pin(page, "n1", "f3")).to_have_count(0)
    expect(croix(0)).to_be_enabled()
    croix(0).click()
    expect(pin(page, "n1", "f1")).to_have_count(0)
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("0")
    save(page)
    idle(page)
    assert {n["id"]: n.get("props") for n in saved_vi(srv, "Essai", "Main")["diagram"]["nodes"] if n["id"] in ("n1", "n2")} == {
        "n1": {"type": "Mesure", "items": []}, "n2": {"type": "Mesure", "items": ["f3"]}}
    assert "3" in run(page).splitlines()


def test_menu_d_une_broche(app):
    """Clic droit sur une sortie qui porte un cluster : « Désassembler » se pose derrière elle, câblé, avec tous
    les champs du type. Sur une entrée qui en attend un : « Assembler », devant elle."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Point", [("x", "f64", None), ("y", "f64", None)])
    open_vi(page, "Main", project="Essai")
    place(page, "Assembler Point", 420, 200)           # n1
    pin(page, "n1", "out").click(button="right")
    choose(page, "Désassembler Point")
    expect(page.locator('.node[data-id="n2"] .nt-title')).to_have_text("Désassembler Point")
    expect(pin(page, "n2", "f1")).to_have_count(1)
    expect(pin(page, "n2", "f2")).to_have_count(1)
    pin(page, "n1", "o").click(button="right")
    choose(page, "Assembler Point")
    expect(page.locator('.node[data-id="n3"] .nt-title')).to_have_text("Assembler Point")
    expect(page.locator(".wire.t-cluster.clu")).to_have_count(2)
    save(page)
    idle(page)
    vi = saved_vi(srv, "Essai", "Main")
    assert sorted((w["from"], w["to"]) for w in vi["diagram"]["wires"]) == [(["n1", "out"], ["n2", "o"]), (["n3", "out"], ["n1", "o"])]
    assert [n["props"] for n in vi["diagram"]["nodes"]] == [{"type": "Point", "items": ["f1", "f2"]}] * 3
    # Une broche d'un autre type ne les propose pas.
    pin(page, "n2", "f1").click(button="right")
    expect(page.locator(".menu-item", has_text="Désassembler")).to_have_count(0)
    page.keyboard.press("Escape")


def test_champ_retire_du_type(app):
    """Un champ retiré de son type reste montré par les nœuds qui le montraient : l'analyse le dit, la fiche du
    nœud aussi, et « un champ de moins » retire d'abord celui-là."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Point", [("x", "f64", None), ("y", "f64", None), ("z", "f64", None)])
    open_vi(page, "Main", project="Essai")
    place(page, "Désassembler Point", 300, 150)        # n1 : x, y, z
    ouvre_types(page, "Essai")
    page.locator('#page [data-key="f-delete-t1-f2"]').click()
    idle(page)
    open_vi(page, "Main", project="Essai")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    faute = page.locator("#dock .diag.error", has_text="Ce nœud montre un champ que le type « Point » n'a pas, ou n'a plus (« f2 ») : retirez-le du nœud.")
    expect(faute).to_have_count(1)
    page.locator('.node[data-id="n1"]').click()
    expect(page.locator('#inspector [data-key="prop-1"] option:checked')).to_have_text("f2 (champ retiré du type)")
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("3")
    expect(page.locator('#inspector [data-key="inputs-more"]')).to_be_disabled()
    page.locator('#inspector [data-key="inputs-less"]').click()
    expect(page.locator('#inspector [data-key="inputs"]')).to_have_text("2")
    expect(pin(page, "n1", "f2")).to_have_count(0)
    expect(pin(page, "n1", "f1")).to_have_count(1)
    expect(pin(page, "n1", "f3")).to_have_count(1)
    expect(faute).to_have_count(0)


def test_un_champ_retire_ne_cede_pas_sa_place(app):
    """Un nœud désigne un champ par son identifiant. « Désassembler » qui montrait « y », retiré, montrait « masse », ajouté
    ensuite, et l'erreur s'effaçait. Un champ neuf en prend un qui n'a pas servi. Remis sous son nom, « y » retrouve le
    sien et le nœud ses fils ; ce que l'on fait aussitôt sur sa ligne, au clavier ou d'un clic, n'est pas perdu."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_type(page, "t1", "Point", [("x", "f64", None), ("y", "f64", None), ("z", "f64", None)])
    open_vi(page, "Main", project="Essai")
    place(page, "Désassembler Point", 300, 150)        # n1 : x, y, z
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    faute = page.locator("#dock .diag.error", has_text="n'a pas, ou n'a plus (« f2 »)")
    champs = lambda: [(f["id"], f["name"], f["type"]) for f in types_du_projet(srv, "Essai")[0]["fields"]]

    ouvre_types(page, "Essai")
    page.locator('#page [data-key="f-delete-t1-f2"]').click()
    expect(faute).to_have_count(1)
    # Un autre champ ne prend la place de personne.
    assert ajoute(page, "t1") == "f4"
    saisit(page, "f-name-t1-f4", "masse")
    expect(faute).to_have_count(1)
    # Le même, remis sous son nom : le nœud le retrouve. Le curseur, passé à la case suivante, y reste, et y règle ce champ.
    assert ajoute(page, "t1") == "f5"
    saisit(page, "f-name-t1-f5", "y")
    expect(faute).to_have_count(0)
    expect(page.locator('#page [data-key="f-type-t1-f2"]')).to_be_focused()
    page.locator('#page [data-key="f-type-t1-f2"]').select_option("i32")
    idle(page)
    assert champs() == [("f1", "x", "f64"), ("f3", "z", "f64"), ("f4", "masse", "f64"), ("f2", "y", "i32")]
    open_vi(page, "Main", project="Essai")
    for champ in ("f1", "f2", "f3"):
        expect(pin(page, "n1", champ)).to_have_count(1)
    expect(pin(page, "n1", "f4")).to_have_count(0)

    # Le nom saisi, et aussitôt un geste sur la même ligne : c'est elle qui le reçoit, sous l'identifiant qu'elle reprend.
    ouvre_types(page, "Essai")
    page.locator('#page [data-key="f-delete-t1-f2"]').click()
    idle(page)
    neuf = ajoute(page, "t1")
    d_un_trait(page, (f"f-name-t1-{neuf}", "y"), f"f-up-t1-{neuf}")
    assert champs() == [("f1", "x", "f64"), ("f3", "z", "f64"), ("f2", "y", "f64"), ("f4", "masse", "f64")]
    # L'identifiant qu'elle avait pris en attendant son nom sert à la suivante, et ce qu'on y règle ne la touche plus.
    page.locator('#page [data-key="f-delete-t1-f4"]').click()
    idle(page)
    assert ajoute(page, "t1") == neuf
    page.locator(f'#page [data-key="f-type-t1-{neuf}"]').select_option("string")
    idle(page)
    assert champs() == [("f1", "x", "f64"), ("f3", "z", "f64"), ("f2", "y", "f64"), (neuf, "champ 4", "string")]
    # De même son type, puis sa croix.
    page.locator('#page [data-key="f-delete-t1-f2"]').click()
    idle(page)
    d_un_trait(page, (f"f-name-t1-{neuf}", "y"), (f"f-type-t1-{neuf}", "bool"))
    assert champs() == [("f1", "x", "f64"), ("f3", "z", "f64"), ("f2", "y", "bool")]
    page.locator('#page [data-key="f-delete-t1-f2"]').click()
    idle(page)
    neuf = ajoute(page, "t1")
    d_un_trait(page, (f"f-name-t1-{neuf}", "y"), f"f-delete-t1-{neuf}")
    assert champs() == [("f1", "x", "f64"), ("f3", "z", "f64")]
    expect(faute).to_have_count(1)
