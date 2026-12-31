"""Tests des variables dans l'éditeur (Playwright + Chromium) : pose, liste des variables, lecture et
écriture, portée, variables globales, ordre d'exécution, copier-coller, anciens VI.

    python3 -m pytest tests/test_ui_variables.py
"""
import json
import os
import re
import time

from playwright.sync_api import expect

from test_ui import app, box_of, browser, center, choose, name_variable, new_project, open_vi, pin, place, run, saved_vi, wire  # noqa: F401
from test_ui_structures import drag, expect_no_error, save, set_value, spot


def inspector(page, key):
    return page.locator(f'#inspector [data-key="{key}"]')


def var_node(page, node):
    return page.locator(f'.node.k-var[data-id="{node}"]')


def name_of(page, node):
    return var_node(page, node).locator(".nt-var")


def open_list(page, node, how="chevron"):
    """Ouvre la liste des variables d'un accès : par son chevron, ou par un double-clic."""
    if how == "chevron":
        var_node(page, node).locator(".var-pick").click()
    else:
        name_of(page, node).dblclick()
    page.wait_for_selector(".var-picker")
    return page.locator(".var-picker")


def rows(page):
    """Lignes de la liste des variables : (texte, portée ou précision)."""
    return [tuple(part.strip() for part in text.split("\n") if part.strip())
            for text in page.locator(".var-picker .menu-item:not(.manage)").all_inner_texts()]


def move(page, node, dx, dy):
    """Déplace un bloc à la souris, en le prenant par son nom ou son titre."""
    grip = center(page.locator(f'.node[data-id="{node}"] > text').first)
    drag(page, grip, [grip[0] + dx, grip[1] + dy])


def select(page, node):
    """Sélectionne un accès à une variable et attend que ses propriétés soient affichées."""
    name_of(page, node).click()
    expect(page.locator("#inspector .insp-title")).to_have_text(name_of(page, node).text_content())
    expect(var_node(page, node)).to_have_class(re.compile(r"\bselected\b"))
    page.wait_for_timeout(40)


def menu(page, node, label):
    name_of(page, node).click(button="right")
    page.locator(".menu-item", has_text=label).click()
    page.wait_for_timeout(60)


def globals_of(srv, project):
    return [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == project][0]["globals"]


def expect_globals(srv, project, wanted, pick=lambda globals_: globals_):
    """L'éditeur envoie chaque modification des globales en tâche de fond, l'une après l'autre : on
    attend que le serveur ait reçu la dernière. pick choisit ce que l'on compare."""
    deadline = time.time() + 5
    while True:
        got = pick(globals_of(srv, project))
        if got == wanted or time.time() > deadline:
            assert got == wanted
            return
        time.sleep(0.05)


def count_requests(page):
    """Fait compter par la page ses demandes en route vers le serveur : idle() s'en sert. À appeler au début d'un
    essai, quand rien n'est en route."""
    page.evaluate("""() => {
        if (window.__enRoute !== undefined) return;
        window.__enRoute = 0;
        const send = window.fetch;
        window.fetch = (...args) => { window.__enRoute++; return send(...args).finally(() => { window.__enRoute--; }); };
    }""")


def idle(page):
    """Attend que l'éditeur n'ait plus rien en route vers le serveur, un quart de seconde durant : après un
    enregistrement, il relit l'état du workspace et revérifie le projet, et la demande suivante attend leur retour.
    Un délai fixe ne suffit pas derrière un outil lent (compilé avec ASan, par exemple)."""
    page.evaluate("""() => new Promise((resolve) => {
        let since = null;
        const tick = () => {
            if (window.__enRoute === 0) {
                if (since === null) since = performance.now();
                if (performance.now() - since >= 250) return resolve(true);
            } else {
                since = null;
            }
            setTimeout(tick, 25);
        };
        tick();
    })""")


def order_marks(page, count=None):
    """Rang d'exécution affiché sur les blocs : {nœud: rang}. Les repères suivent la dernière
    vérification du projet : count est le nombre de repères à attendre."""
    if count is not None:
        expect(page.locator(".node > .order")).to_have_count(count)
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.node > .order')]
        .map((e) => [e.parentNode.dataset.id, Number(e.querySelector('text').textContent)]))""")


# --- poser, nommer, lire et écrire ----------------------------------------------------------------

def test_ecrire_ici_lire_la_bas(app):
    """Une variable relie deux endroits du diagramme sans fil : même nom, même variable."""
    srv, page = app
    new_project(page, "Seuil")
    place(page, "Constante numérique", 140, 150)      # n1
    set_value(page, "n1", "2,5")
    place(page, "Variable", 280, 150, "seuil")        # n2 : une nouvelle variable, en écriture
    expect(name_of(page, "n2")).to_have_text("seuil")
    expect(var_node(page, "n2")).to_have_class("node k-var t-unknown selected error write s-local")   # rien n'y est encore écrit
    wire(page, ("n1", "out"), ("n2", "in"))
    expect(var_node(page, "n2")).to_have_class("node k-var t-f64 selected write s-local")              # elle prend le type de ce qu'on y écrit

    # Une seconde variable posée plus loin, à laquelle on donne le même nom : c'est la même.
    place(page, "Variable", 280, 260, "seuil")        # n3
    expect(name_of(page, "n3")).to_have_text("seuil")
    # La palette la propose désormais (le bloc « Seuil » de la famille Image, 0.50, a une majuscule).
    expect(page.locator(".pal-item", has_text=re.compile("seuil$"))).to_have_count(1)
    menu(page, "n3", "Passer en lecture")
    expect(var_node(page, "n3")).to_have_class("node k-var t-f64 selected read s-local")
    assert page.locator('.pin.out[data-node="n3"]').count() == 1 and page.locator('.pin.in[data-node="n3"]').count() == 0
    place(page, "Afficher", 460, 250)                 # n4
    wire(page, ("n3", "out"), ("n4", "x"))
    expect_no_error(page)

    # L'ordre compte entre une écriture et une lecture que rien ne relie : leur rang s'affiche.
    assert order_marks(page, 2) == {"n2": 2, "n3": 3}
    assert "2.5" in run(page).split("Exécution de Seuil")[1]

    vi = saved_vi(srv, "Seuil", "Main")
    assert vi["format"] == 4
    assert vi["variables"] == [{"id": "v1", "name": "seuil", "type": "auto", "scope": "local"}]
    assert [n.get("props") for n in vi["diagram"]["nodes"]] == [
        {"value": 2.5}, {"var": "v1", "access": "write"}, {"var": "v1", "access": "read"}, None]

    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("double seuil = 0.0;")
    expect(code).to_contain_text("seuil = 2.5;")
    expect(code).to_contain_text("flrt::print(seuil);")

    # La lecture glissée à gauche de l'écriture s'exécute avant elle : elle lit la valeur initiale.
    move(page, "n4", -260, 90)
    move(page, "n3", -240, 90)
    expect(page.locator(".node > .order")).to_have_count(2)
    page.wait_for_timeout(400)
    assert order_marks(page) == {"n3": 1, "n2": 4}
    assert "\n0\n" in run(page).split("Exécution de Seuil")[1]


def test_liste_des_variables(app):
    """Le chevron d'une variable, ou un double-clic : choisir une variable existante, renommer, en créer une."""
    srv, page = app
    new_project(page, "Liste")
    place(page, "Entrée du VI", 160, 120, "gain")     # n1, v1
    place(page, "Sortie du VI", 520, 120, "résultat") # n2, v2
    place(page, "Variable", 160, 220)                 # n3, v3 : nom par défaut
    expect(name_of(page, "n3")).to_have_text("Variable")

    # Rien n'est saisi : toutes les variables sont proposées, la sienne en tête de sélection.
    picker = open_list(page, "n3")
    expect(picker.locator("input")).to_have_value("Variable")
    assert rows(page) == [("gain", "entrée du VI"), ("résultat", "sortie du VI"), ("Variable", "locale")]
    expect(picker.locator(".menu-item.active")).to_contain_text("Variable")
    expect(picker.locator(".picker-group")).to_have_text(["Variables de ce VI"])
    # Un nom nouveau, sur une variable qui n'a qu'un accès : elle est renommée.
    picker.locator("input").fill("cumul")
    assert rows(page) == [("✎", "Renommer en « cumul »")]
    picker.locator("input").press("Enter")
    expect(name_of(page, "n3")).to_have_text("cumul")
    expect(page.locator(".var-picker")).to_have_count(0)

    # Échap referme la liste sans rien changer ; la saisie filtre sans tenir compte des accents ni de la casse.
    picker = open_list(page, "n3", "double-clic")
    picker.locator("input").fill("RESU")
    assert rows(page) == [("résultat", "sortie du VI"), ("✎", "Renommer en « RESU »")]
    page.keyboard.press("Escape")
    expect(name_of(page, "n3")).to_have_text("cumul")

    # Un second accès à « cumul », par la palette cette fois.
    place(page, "cumul", 160, 320)                    # n4 : en lecture
    expect(var_node(page, "n4")).to_have_class("node k-var t-unknown selected read s-local")
    # Rien n'y est écrit : son type est inconnu, et l'erreur est portée par son premier accès.
    expect(var_node(page, "n3")).to_have_class("node k-var t-unknown error write s-local")
    assert len(saved_after(page, srv, "Liste")["variables"]) == 3

    # Un nom nouveau, sur une variable qui a plusieurs accès : une nouvelle variable pour celui-ci (par
    # défaut), ou le renommage de la variable pour tous.
    picker = open_list(page, "n4")
    picker.locator("input").fill("reste")
    assert rows(page) == [("+", "Nouvelle variable « reste »"), ("✎", "Renommer « cumul » en « reste »", "2 accès")]
    expect(picker.locator(".menu-item.active")).to_contain_text("Nouvelle variable")
    picker.locator("input").press("Enter")
    expect(name_of(page, "n4")).to_have_text("reste")
    expect(name_of(page, "n3")).to_have_text("cumul")
    assert [v["name"] for v in saved_after(page, srv, "Liste")["variables"]] == ["gain", "résultat", "cumul", "reste"]

    picker = open_list(page, "n3")
    picker.locator("input").fill("total")
    picker.locator(".menu-item", has_text="Renommer en « total »").click()
    expect(name_of(page, "n3")).to_have_text("total")

    # Choisir une variable existante : l'accès la désigne, et celle qu'il quittait disparaît si plus rien n'y accède.
    picker = open_list(page, "n4")
    picker.locator(".menu-item", has_text="total").click()
    expect(name_of(page, "n4")).to_have_text("total")
    assert [v["name"] for v in saved_after(page, srv, "Liste")["variables"]] == ["gain", "résultat", "total"]
    # Saisir le nom exact d'une autre variable revient à la choisir.
    picker = open_list(page, "n4")
    picker.locator("input").fill("gain")
    expect(picker.locator(".menu-item.active")).to_contain_text("gain")
    picker.locator("input").press("Enter")
    expect(var_node(page, "n4")).to_have_class("node k-var t-f64 selected read s-in")
    vi = saved_after(page, srv, "Liste")
    assert [n["props"]["var"] for n in vi["diagram"]["nodes"]] == ["v1", "v2", "v3", "v1"]

    # Annuler défait le choix, la variable comprise.
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    expect(name_of(page, "n4")).to_have_text("total")


def saved_after(page, srv, project, vi="Main"):
    save(page)
    return saved_vi(srv, project, vi)


def test_creer_depuis_une_broche(app):
    """Clic droit sur une broche : une variable déjà reliée, du bon type, dont la liste s'ouvre pour la nommer."""
    srv, page = app
    new_project(page, "Broche")
    place(page, "Indexer un tableau", 380, 160)       # n1
    pin(page, "n1", "a").click(button="right")
    assert [t for t in page.locator(".menu .menu-item").all_inner_texts()] == ["Créer une constante", "Créer une variable", "Créer une entrée du VI"]
    choose(page, "Créer une entrée du VI", "mesures") # n2 : un tableau, puisque la broche en attend un
    expect(var_node(page, "n2")).to_have_class("node k-var t-f64 arr selected read s-in")
    pin(page, "n1", "i").click(button="right")
    choose(page, "Créer une variable", "rang")        # n3 : locale, entière comme la broche
    expect(var_node(page, "n3")).to_have_class("node k-var t-i32 selected read s-local")
    pin(page, "n1", "out").click(button="right")
    # Depuis la 0.60, une sortie qui se trace propose aussi son graphe : un nombre, sur un graphe déroulant.
    assert [t for t in page.locator(".menu .menu-item").all_inner_texts()] == ["Créer une variable", "Créer une sortie du VI", "Tracer sur un graphe déroulant"]
    choose(page, "Créer une sortie du VI")            # n4 : garde le nom de la broche
    expect(name_of(page, "n4")).to_have_text("élément")
    expect(var_node(page, "n4")).to_have_class("node k-var t-f64 selected write s-out")
    assert page.locator(".wire").count() == 3

    # Dans la liste ouverte à la création, choisir une variable existante : la sortie écrit dans « rang ».
    # Les types ne s'accordent pas (un flottant dans un entier se convertit) : la conversion est signalée.
    place(page, "Racine carrée", 380, 300)            # n5
    pin(page, "n5", "out").click(button="right")
    choose(page, "Créer une variable", "rang")        # n6
    expect(var_node(page, "n6")).to_have_class("node k-var t-i32 selected write s-local")
    expect(page.locator('.pin.coerced[data-node="n6"]')).to_have_count(1)
    vi = saved_after(page, srv, "Broche")
    assert [(v["name"], v["type"], v["scope"]) for v in vi["variables"]] == [
        ("mesures", "f64[]", "in"), ("rang", "i32", "local"), ("élément", "auto", "out")]


# --- propriétés -----------------------------------------------------------------------------------

def test_definition_d_une_variable(app):
    """Les propriétés d'un accès : l'accès lui-même, puis la définition de la variable, commune à tous ses accès."""
    srv, page = app
    new_project(page, "Def")
    place(page, "Variable", 200, 140, "niveau")       # n1, écriture
    place(page, "niveau", 200, 240)                   # n2, lecture
    place(page, "Constante entière", 60, 140)         # n3
    wire(page, ("n3", "out"), ("n1", "in"))
    select(page, "n2")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Lecture d'une variable locale")
    expect(page.locator("#inspector .insp-sub").first).to_have_text("Définition, commune à ses 2 accès")
    # Type automatique : celui de ce qu'on y écrit, rappelé sous le champ.
    expect(inspector(page, "dataType")).to_have_value("auto")
    expect(page.locator("#inspector")).to_contain_text("Actuellement : entier (I32).")
    inspector(page, "var-default").fill("7")
    inspector(page, "var-default").press("Enter")

    # Renommer ici renomme la variable, donc tous ses accès.
    inspector(page, "var-name").fill("niveau (%)")
    inspector(page, "var-name").press("Enter")
    expect(name_of(page, "n1")).to_have_text("niveau (%)")
    expect(name_of(page, "n2")).to_have_text("niveau (%)")
    # Lui donner le nom d'une autre variable, c'est rejoindre celle-ci : les deux n'en font plus qu'une.
    place(page, "Variable", 200, 340, "autre")        # n4
    inspector(page, "var-name").fill("niveau (%)")
    inspector(page, "var-name").press("Enter")
    expect(page.locator(".toast.info")).to_contain_text("Une variable « niveau (%) » existait déjà : « autre » l'a rejointe")
    expect(name_of(page, "n4")).to_have_text("niveau (%)")
    expect(page.locator("#inspector .insp-sub").first).to_have_text("Définition, commune à ses 3 accès")
    expect(inspector(page, "var-default")).to_have_value("7")
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    expect(name_of(page, "n4")).to_have_text("autre")
    select(page, "n4")
    expect(inspector(page, "var-name")).to_have_value("autre")

    # Portée : entrée du VI (elle prend alors un type déclaré, celui qu'elle avait), puis sortie.
    select(page, "n2")
    inspector(page, "var-scope").select_option("in")
    expect(var_node(page, "n2")).to_have_class("node k-var t-i32 selected read s-in")
    expect(inspector(page, "dataType")).to_have_value("i32")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Lecture d'une entrée du VI")
    expect(inspector(page, "var-default")).to_have_value("7")
    inspector(page, "dataType").select_option("f64")
    expect(var_node(page, "n1")).to_have_class("node k-var t-f64 write s-in")
    vi = saved_after(page, srv, "Def")
    assert vi["variables"][0] == {"id": "v1", "name": "niveau (%)", "type": "f64", "scope": "in", "default": 7}

    # Accès : passer de la lecture à l'écriture change la broche de côté ; ses fils tombent.
    place(page, "Afficher", 400, 230)                 # n5
    wire(page, ("n2", "out"), ("n5", "x"))
    assert page.locator(".wire").count() == 2
    select(page, "n2")
    inspector(page, "access").select_option("write")
    expect(var_node(page, "n2")).to_have_class("node k-var t-f64 selected warning write s-in")
    assert page.locator(".wire").count() == 1
    page.locator("#canvas").focus()
    page.keyboard.press("Control+z")
    assert page.locator(".wire").count() == 2

    # La liste des accès mène à chacun d'eux ; la liste « Variable » fait désigner une autre variable à ce bloc.
    select(page, "n2")
    expect(page.locator("#inspector .insp-pin.pick .pin-name")).to_have_text(["Écriture", "Lecture (ce bloc)"])
    page.locator("#inspector .insp-pin.pick", has_text="Écriture").click()
    expect(var_node(page, "n1")).to_have_class("node k-var t-f64 selected write s-in")
    select(page, "n4")
    assert inspector(page, "var").locator("option").all_inner_texts() == ["niveau (%)", "autre"]
    inspector(page, "var").select_option(label="niveau (%)")
    expect(name_of(page, "n4")).to_have_text("niveau (%)")
    assert [v["name"] for v in saved_after(page, srv, "Def")["variables"]] == ["niveau (%)"]

    # Rien de sélectionné : le VI montre ses entrées, ses sorties et ses variables locales ; un clic y mène.
    page.locator("#canvas").click(position={"x": 760, "y": 60})
    expect(page.locator("#inspector .insp-sub", has_text="Entrées")).to_have_count(1)
    page.locator("#inspector .insp-pin.pick", has_text="niveau (%)").click()
    expect(page.locator(".node.k-var.selected")).to_have_count(1)


# --- variables globales ---------------------------------------------------------------------------

def new_vi(page, project, name):
    # Par le nom exact du projet : « Global » est aussi dans le nom de l'exemple DemoGlobalesIHM.
    ligne = page.locator(f'.tree-row.project[data-project="{project}"]')
    ligne.hover()                                                   # ses boutons viennent au survol
    ligne.locator(".row-action.new-vi").click()
    page.locator(".dialog input").fill(name)
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(name)
    page.wait_for_timeout(200)


def open_globals(page, project):
    """Ouvre la page « Variables globales » d'un projet, depuis l'arborescence."""
    page.locator(f'.tree-row.globals[data-project="{project}"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Variables globales")
    expect(page.locator("#page .page-sub")).to_have_text(f"Projet « {project} »")


def gfield(page, kind, gid):
    return page.locator(f'#page [data-key="g-{kind}-{gid}"]')


def add_global(page, name, base=None, value=None, shape=None):
    """Ajoute une variable globale sur la page et la renseigne. Renvoie son identifiant."""
    before = page.locator("#page tbody.g-var").count()
    page.locator("#page button", has_text="Ajouter une variable").click()
    expect(page.locator("#page tbody.g-var")).to_have_count(before + 1)
    gid = page.locator("#page tbody.g-var").last.get_attribute("data-global")
    expect(gfield(page, "name", gid)).to_be_focused()        # son nom provisoire est sélectionné : il suffit de taper
    page.keyboard.type(name)
    page.keyboard.press("Enter")
    expect(gfield(page, "name", gid)).to_have_value(name)
    if base is not None:
        gfield(page, "type", gid).select_option(base)
    if shape is not None:
        gfield(page, "shape", gid).select_option(shape)
    if value is not None:
        expect(gfield(page, "type", gid)).to_have_value(base or "f64")
        gfield(page, "default", gid).fill(value)
        gfield(page, "default", gid).press("Enter")
    page.wait_for_timeout(150)
    return gid


def test_page_des_variables_globales(app):
    """Les globales se déclarent sur une page du projet : nom, type, valeur, constante, description."""
    srv, page = app
    new_project(page, "Global")
    dedicated = os.path.join(srv.workspace, "Global", "globals.json")
    open_globals(page, "Global")
    expect(page.locator("#page .page-empty")).to_contain_text("Aucune variable globale pour l'instant.")
    expect(page.locator("#canvas-wrap")).to_be_hidden()
    expect(page.locator("#palette-panel")).to_be_hidden()     # rien à y prendre : la colonne est à l'arborescence
    expect(page.locator("#btn-save")).to_be_disabled()
    expect(page.locator("#btn-run")).to_be_enabled()         # le projet, lui, s'exécute toujours
    assert not os.path.exists(dedicated)

    g1 = add_global(page, "compteur", "i32", "5")
    assert g1 == "g1"
    expect_globals(srv, "Global", [{"id": "g1", "name": "compteur", "type": "i32", "default": 5}])
    assert json.load(open(dedicated, encoding="utf-8"))["variables"] == globals_of(srv, "Global")
    expect(page.locator('.tree-row.globals[data-project="Global"] .tree-count')).to_have_text("1")
    expect(page.locator('#page tbody[data-global="g1"] .g-ident')).to_have_text("flg::compteur")
    expect(page.locator('#page tbody[data-global="g1"] .g-usage')).to_have_text("pas encore utilisée")

    # Constante, tableau, description : chaque geste est enregistré aussitôt.
    g2 = add_global(page, "paliers (V)", "f64", "1 2,5", shape="1")
    gfield(page, "const", g2).check()
    gfield(page, "desc", g2).fill("tensions d'essai")
    gfield(page, "desc", g2).press("Enter")
    expect(page.locator('#page tbody[data-global="g2"]')).to_have_class("g-var const")
    expect_globals(srv, "Global", {"id": "g2", "name": "paliers (V)", "type": "f64[]", "default": [1, 2.5], "const": True, "description": "tensions d'essai"}, lambda g: g[1])
    # Changer de type convertit la valeur ; une saisie qui ne convient pas au type est refusée.
    gfield(page, "type", g1).select_option("f64")
    expect(gfield(page, "default", g1)).to_have_value("5")
    gfield(page, "default", g1).fill("beaucoup")
    gfield(page, "default", g1).press("Enter")
    expect(gfield(page, "default", g1)).to_have_value("5")
    gfield(page, "type", g1).select_option("i32")
    expect_globals(srv, "Global", {"id": "g1", "name": "compteur", "type": "i32", "default": 5}, lambda g: g[0])

    # Un nom déjà pris, ou vide : refusé, le champ reprend l'ancien.
    gfield(page, "name", g2).fill("compteur")
    gfield(page, "name", g2).press("Enter")
    expect(page.locator(".toast.error").last).to_have_text("Une variable globale porte déjà ce nom.")
    expect(gfield(page, "name", g2)).to_have_value("paliers (V)")
    gfield(page, "name", g2).fill("  ")
    gfield(page, "name", g2).press("Enter")
    expect(page.locator(".toast.error").last).to_have_text("Saisissez un nom.")
    expect(gfield(page, "name", g2)).to_have_value("paliers (V)")

    # Le panneau de droite les décrit, l'onglet « Code C++ » montre ce qu'elles deviennent.
    expect(page.locator("#inspector .insp-title")).to_have_text("Variables globales")
    expect(page.locator("#inspector")).to_contain_text("2 variables, dont 1 constante.")
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("inline const std::vector<double> paliers_V{1.0, 2.5};   // « paliers (V) » : tensions d'essai")
    expect(page.locator("#pane-code")).to_contain_text("extern int32_t compteur;")
    page.locator(".dock-tabs button", has_text="Console").click()

    # La page se retrouve au rechargement, comme un VI ouvert.
    page.reload()
    page.wait_for_selector("#page tbody.g-var")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Variables globales")
    expect(page.locator("#page tbody.g-var")).to_have_count(2)

    # Suppression : confirmée, puis définitive ; la dernière partie, le fichier disparaît.
    page.locator('#page tbody[data-global="g2"] .g-delete').click()
    expect(page.locator(".dialog")).to_contain_text("Supprimer « paliers (V) » ?")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator("#page tbody.g-var")).to_have_count(2)
    for gid in (g2, g1):
        page.locator(f'#page tbody[data-global="{gid}"] .g-delete').click()
        page.locator(".dialog button", has_text="Supprimer la variable").click()
        expect(page.locator(f'#page tbody[data-global="{gid}"]')).to_have_count(0)
    expect(page.locator("#page .page-empty")).to_be_visible()
    expect_globals(srv, "Global", [])
    assert not os.path.exists(dedicated)


def test_valeur_saisie_avant_que_la_page_soit_redessinee(app):
    """La page des globales ne se redessine qu'au retour du serveur. Une valeur saisie entre-temps, aussitôt
    après un changement de forme ou de type, est lue avec le type que la variable a quand elle est écrite.
    Lue avec celui du champ encore affiché, elle était refusée et perdue, ou acceptée à tort."""
    srv, page = app
    count_requests(page)
    new_project(page, "Lent")
    open_globals(page, "Lent")
    g1 = add_global(page, "paliers")
    g2 = add_global(page, "seuil", "f64", "1,5")
    expect_globals(srv, "Lent", {"id": g2, "name": "seuil", "type": "f64", "default": 1.5}, lambda g: g[1])

    # Le serveur tarde : les enregistrements des globales sont retenus jusqu'à ce qu'on les relâche.
    held, gate, answered = [], {"open": False}, []

    def hold(route):
        if gate["open"]:
            route.continue_()
        else:
            held.append(route)

    def release(count):
        """Relâche ce qui est retenu, puis attend que « count » enregistrements soient revenus du serveur.
        L'attente passe par Playwright : c'est lui qui sert les demandes suivantes à « hold »."""
        gate["open"] = True
        while held:
            held.pop(0).continue_()
        deadline = time.time() + 5
        while len(answered) < count and time.time() < deadline:
            page.wait_for_timeout(30)
        assert len(answered) == count
        page.wait_for_timeout(150)                           # le temps que la page se redessine
        gate["open"] = False

    def change_then_type(kind, gid, choice, text):
        """Change la forme ou le type, puis saisit une valeur sans attendre la réponse du serveur."""
        gfield(page, kind, gid).select_option(choice)
        page.wait_for_timeout(100)
        assert len(held) == 1                                # la demande est partie, la page n'a pas changé
        gfield(page, "default", gid).fill(text)
        gfield(page, "default", gid).blur()                  # quitter le champ valide la saisie, sur une ligne ou plusieurs
        page.wait_for_timeout(100)

    # Rien ne doit être en route quand on commence : derrière un outil lent, l'éditeur relit encore l'état du
    # workspace après l'enregistrement précédent, et le suivant attendrait son retour avant de partir.
    idle(page)
    page.route("**/api/project/globals", hold)
    page.on("requestfinished", lambda r: answered.append(r.url) if r.url.endswith("/api/project/globals") else None)

    # « Tableau », puis sa valeur : la page montre encore le champ d'une valeur simple.
    assert gfield(page, "default", g1).input_value() == "0"
    change_then_type("shape", g1, "1", "1 2,5")
    release(2)
    expect_globals(srv, "Lent", {"id": g1, "name": "paliers", "type": "f64[]", "default": [1, 2.5]}, lambda g: g[0])
    expect(gfield(page, "default", g1)).to_have_value("1; 2.5")

    # « Chaîne », puis un mot : le champ affiché est encore celui d'un nombre, qui l'aurait refusé.
    change_then_type("type", g2, "string", "prêt")
    release(4)
    expect_globals(srv, "Lent", {"id": g2, "name": "seuil", "type": "string", "default": "prêt"}, lambda g: g[1])
    expect(gfield(page, "default", g2)).to_have_value("prêt")

    # « Flottant », puis un mot : le champ affiché est encore celui d'une chaîne, qui l'aurait accepté.
    change_then_type("type", g2, "f64", "bientôt")
    release(6)
    expect_globals(srv, "Lent", {"id": g2, "name": "seuil", "type": "f64", "default": 0}, lambda g: g[1])
    expect(gfield(page, "default", g2)).to_have_value("0")

    # La nature puis la forme, coup sur coup : la seconde ne défait pas la première.
    gfield(page, "type", g2).select_option("i32")
    page.wait_for_timeout(100)
    assert len(held) == 1
    gfield(page, "shape", g2).select_option("1")
    page.wait_for_timeout(100)
    release(8)
    expect_globals(srv, "Lent", {"id": g2, "name": "seuil", "type": "i32[]", "default": []}, lambda g: g[1])
    expect(gfield(page, "type", g2)).to_have_value("i32")
    expect(gfield(page, "shape", g2)).to_have_value("1")
    page.unroute("**/api/project/globals")


def test_globales_dans_les_vi(app):
    """Déclarées sur leur page, les globales se posent dans tous les VI du projet comme des variables du VI."""
    srv, page = app
    count_requests(page)
    new_project(page, "Global")
    open_globals(page, "Global")
    add_global(page, "compteur", "i32", "5")                 # g1
    add_global(page, "pas", "i32", "1")                      # g2, bientôt constante
    gfield(page, "const", "g2").check()
    idle(page)                                               # la page ne connaît la constante qu'au retour du serveur

    # « Compter » : compteur = compteur + pas. Les globales sont dans la liste d'une variable, et dans la palette.
    new_vi(page, "Global", "Compter")
    place(page, "Variable", 160, 150)                 # n1 : la liste s'est ouverte puis refermée (nom par défaut)
    picker = open_list(page, "n1")
    assert rows(page) == [("Variable", "locale"), ("compteur", "globale"), ("pas", "constante")]
    expect(picker.locator(".picker-group")).to_have_text(["Variables de ce VI", "Globales du projet"])
    expect(picker.locator(".menu-item.manage")).to_have_text(re.compile("Variables globales du projet…"))
    picker.locator(".menu-item", has_text="compteur").click()
    expect(var_node(page, "n1")).to_have_class("node k-var t-i32 selected warning write s-global")
    # Un nom nouveau saisi sur un accès à une globale ne peut que créer une variable locale : une
    # globale se renomme sur sa page, pas depuis un VI.
    picker = open_list(page, "n1")
    picker.locator("input").fill("autre")
    assert rows(page) == [("+", "Nouvelle variable « autre »")]
    page.keyboard.press("Escape")
    expect(name_of(page, "n1")).to_have_text("compteur")
    menu(page, "n1", "Passer en lecture")
    place(page, "pas", 160, 210)                      # n2 : depuis la palette, en lecture
    expect(var_node(page, "n2")).to_have_class("node k-var t-i32 selected read s-global s-const")
    place(page, "Additionner", 320, 160)              # n3
    place(page, "compteur", 480, 170)                 # n4 : depuis la palette, en lecture
    menu(page, "n4", "Passer en écriture")
    wire(page, ("n1", "out"), ("n3", "x"))
    wire(page, ("n2", "out"), ("n3", "y"))
    wire(page, ("n3", "out"), ("n4", "in"))
    expect_no_error(page)

    # Une constante ne s'écrit pas : ni par le menu, ni par les propriétés.
    name_of(page, "n2").click(button="right")
    expect(page.locator(".menu-item", has_text="Passer en écriture")).to_be_disabled()
    page.keyboard.press("Escape")
    select(page, "n2")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Lecture d'une constante du projet")
    assert inspector(page, "access").locator("option").all_inner_texts() == ["Lecture : fournit sa valeur"]
    # Vue d'un VI, une globale se consulte ; elle ne se crée ni ne se modifie d'ici.
    assert page.locator("#inspector .insp-facts dd").all_inner_texts() == ["entier (I32)", "1"]
    expect(inspector(page, "var-name")).to_have_count(0)
    select(page, "n1")
    assert page.locator("#inspector .insp-facts dd").all_inner_texts() == ["entier (I32)", "5"]
    place(page, "Variable", 160, 300, "brouillon")    # n5 : une variable du VI n'a que trois portées
    assert [o.get_attribute("value") for o in inspector(page, "var-scope").locator("option").all()] == ["local", "in", "out", "inout"]
    name_of(page, "n5").click()
    page.keyboard.press("Delete")
    page.locator("#canvas").click(position={"x": 760, "y": 60})
    expect(page.locator("#inspector button", has_text="Nouvelle variable globale")).to_have_count(0)
    expect(page.locator("#inspector .insp-pins", has_text="Variables globales utilisées").locator(".pin-name")).to_have_text(["compteur", "pas"])
    page.locator('#inspector .insp-pins .sec-head [data-key="vg-open"]').click()     # le titre de la section mène à leur page
    expect(page.locator(".tab.active .tab-name")).to_have_text("Variables globales")
    page.locator('.tab[title="Global / Compter"]').click()
    save(page)
    vi = saved_vi(srv, "Global", "Compter")
    assert "variables" not in vi and vi["format"] == 4                               # rien à lui : les globales sont au projet
    assert [n["props"] for n in vi["diagram"]["nodes"] if n["type"] == "var"] == [
        {"var": "g1", "access": "read"}, {"var": "g2", "access": "read"}, {"var": "g1", "access": "write"}]

    # « Main » : deux appels, puis la lecture de la globale.
    open_vi(page, "Main", project="Global")
    assert page.locator('#inspector [data-key="vg-open"]').count() == 0              # ce VI ne se sert d'aucune
    place(page, "Compter", 160, 140)                  # n1
    place(page, "Compter", 300, 140)                  # n2
    place(page, "compteur", 460, 150)                 # n3, lecture
    pin(page, "n3", "out").click(button="right")
    choose(page, "Créer une sortie du VI", "appels comptés")                         # n4
    expect_no_error(page)
    # Les appels touchent à la globale que ce VI lit : leur rang d'exécution s'affiche, comme celui de la lecture.
    assert order_marks(page, 3) == {"n1": 1, "n2": 2, "n3": 3}
    assert "appels comptés = 7" in run(page)

    # Depuis un accès, on rejoint la page ; elle dit quels VI lisent et écrivent chaque variable.
    select(page, "n3")
    page.locator("#inspector button", has_text="Ouvrir les variables globales").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Variables globales")
    expect(page.locator('#page tbody[data-global="g1"] .g-usage')).to_have_text("lue dans Compter, Mainécrite dans Compter")
    expect(page.locator('#page tbody[data-global="g2"] .g-usage')).to_have_text("lue dans Compter")
    # Modifiée ici, elle l'est pour tout le projet, sans qu'aucun VI ne soit à enregistrer.
    gfield(page, "default", "g1").fill("40")
    gfield(page, "default", "g1").press("Enter")
    gfield(page, "name", "g1").fill("total")
    gfield(page, "name", "g1").press("Enter")
    expect(page.locator('#page tbody[data-global="g1"] .g-ident')).to_have_text("flg::total")
    expect_globals(srv, "Global", {"id": "g1", "name": "total", "type": "i32", "default": 40}, lambda g: g[0])
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert "appels comptés = 42" in run(page)             # F5 vaut aussi depuis la page
    # Un lien de la colonne « Utilisation » ouvre le VI sur son premier accès.
    page.locator('#page tbody[data-global="g1"] .g-usage button.link', has_text="Main").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    expect(var_node(page, "n3")).to_have_class(re.compile(r"\bselected\b"))
    expect(name_of(page, "n3")).to_have_text("total")

    # Encore utilisée, une globale ne se supprime pas ; devenue constante alors qu'un VI y écrit, ce VI est en erreur.
    open_globals(page, "Global")
    page.locator('#page tbody[data-global="g1"] .g-delete').click()
    page.locator(".dialog button", has_text="Supprimer la variable").click()
    expect(page.locator(".toast.error").last).to_contain_text("Cette variable globale est encore utilisée par le VI « Main ».")
    assert len(globals_of(srv, "Global")) == 2
    gfield(page, "const", "g1").check()
    expect(page.locator('#page tbody[data-global="g1"] .g-usage .bad')).to_have_text("écrite dans Compter")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#pane-errors .diag.error").first).to_contain_text("« total » est une constante du projet : elle se lit, elle ne s'écrit pas.")
    gfield(page, "const", "g1").uncheck()
    expect(page.locator("#pane-errors .diag.error")).to_have_count(0)

    # Une variable du VI à qui l'on donne le nom d'une globale la rejoint, comme elle rejoindrait une variable du VI.
    open_vi(page, "Main", project="Global")
    place(page, "Variable", 160, 300, "brouillon")
    inspector(page, "var-name").fill("total")
    inspector(page, "var-name").press("Enter")
    expect(page.locator(".toast.info").last).to_contain_text("La variable globale « total » existait déjà : « brouillon » l'a rejointe")
    expect(page.locator(".node.k-var.selected")).to_have_class(re.compile(r"\bs-global\b"))
    expect(page.locator("#inspector .insp-kind")).to_have_text("Écriture dans une variable globale du projet")
    assert [v["name"] for v in saved_after(page, srv, "Global")["variables"]] == ["appels comptés"]


# --- copier, coller, dupliquer --------------------------------------------------------------------

def test_copier_coller_des_acces(app):
    """Une copie d'un accès est un accès de plus à la même variable ; ailleurs, la variable voyage avec lui."""
    srv, page = app
    new_project(page, "Copie")
    place(page, "Entrée du VI", 180, 140, "gain")     # n1
    inspector(page, "var-default").fill("3")
    inspector(page, "var-default").press("Enter")
    page.locator("#canvas").focus()
    name_of(page, "n1").click()
    page.keyboard.press("Control+d")                  # n2 : même variable
    expect(page.locator(".node.k-var")).to_have_count(2)
    expect(name_of(page, "n2")).to_have_text("gain")
    assert len(saved_after(page, srv, "Copie")["variables"]) == 1

    # Collé dans un autre VI du projet : la variable y est créée à l'identique.
    page.keyboard.press("Control+c")
    new_vi(page, "Copie", "Autre")
    page.mouse.move(*center(page.locator("#canvas")))
    page.locator("#canvas").focus()
    page.keyboard.press("Control+v")                  # n1 de « Autre »
    expect(name_of(page, "n1")).to_have_text("gain")
    assert saved_after(page, srv, "Copie", "Autre")["variables"] == [{"id": "v1", "name": "gain", "type": "f64", "scope": "in", "default": 3}]
    # Collé une seconde fois : la variable de ce nom existe déjà ici, c'est la même.
    page.mouse.move(center(page.locator("#canvas"))[0] + 80, center(page.locator("#canvas"))[1] + 80)
    page.keyboard.press("Control+v")
    expect(page.locator(".node.k-var")).to_have_count(2)
    assert len(saved_after(page, srv, "Copie", "Autre")["variables"]) == 1

    # Couper le dernier accès retire la variable ; coller la ramène, avec le même identifiant.
    page.keyboard.press("Control+a")
    page.keyboard.press("Control+x")
    expect(page.locator(".node.k-var")).to_have_count(0)
    assert "variables" not in saved_after(page, srv, "Copie", "Autre")
    page.keyboard.press("Control+v")
    expect(page.locator(".node.k-var")).to_have_count(2)
    assert [v["id"] for v in saved_after(page, srv, "Copie", "Autre")["variables"]] == ["v1"]


def test_une_variable_partie_ne_cede_pas_sa_place(app):
    """Le dernier accès d'une variable supprimé, elle quitte le VI ; celle qu'on pose ensuite n'en reprend pas l'identifiant.
    Le VI qui appelle celui-ci tient encore son fil de la première : il recevait les valeurs de la nouvelle venue, sans un
    mot, au lieu de dire que la broche n'est plus là. Une variable du même nom, elle, est la même qui revient, qu'on la
    nomme en la posant ou d'une broche, et le fil de l'appelant la retrouve. De même après Ctrl+Z, dans un VI que l'on
    renomme, et dans un VI rouvert — sauf pour la dernière venue, dont le fichier ne dit plus rien."""
    srv, page = app
    new_project(page, "Partie")
    new_vi(page, "Partie", "Mesurer")
    place(page, "Constante numérique", 140, 150)      # n1

    def pose(node, nom, y=150):
        """Pose une sortie du VI, la nomme dans la liste qui s'ouvre sous elle, et la câble."""
        place(page, "Sortie du VI", 340, y, nom)
        expect(name_of(page, node)).to_have_text(nom)
        wire(page, ("n1", "out"), (node, "in"))

    pose("n2", "couple")                              # v1
    pose("n3", "vitesse", 240)                        # v2
    save(page)
    open_vi(page, "Main", project="Partie")
    place(page, "Mesurer", 160, 140)                  # n1
    place(page, "Sortie du VI", 420, 140, "lu")       # n2
    wire(page, ("n1", "v1"), ("n2", "in"))
    save(page)
    expect_no_error(page)
    erreurs = page.locator("#pane-errors .diag.error .diag-msg")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    variables = lambda vi="Mesurer": {v["name"]: v["id"] for v in saved_after(page, srv, "Partie", vi)["variables"]}      # noqa: E731

    def retire(node):
        """Supprime l'accès : sa variable, qui n'en a pas d'autre, quitte le VI. Un clic ailleurs d'abord : deux clics de suite
        sur le même accès, à moins de 400 ms, ouvriraient la liste des variables."""
        name_of(page, "n3").click()
        name_of(page, node).click()
        page.keyboard.press("Delete")
        expect(var_node(page, node)).to_have_count(0)

    open_vi(page, "Mesurer", project="Partie")
    retire("n2")
    assert variables() == {"vitesse": "v2"}
    # L'appelant dit que sa broche n'est plus là, et que « lu » n'a plus de type.
    perdue = ["Fil relié à une sortie qui n'existe pas (ou plus) sur ce bloc.",
              "Le type de la variable « lu » est indéterminé : câblez une écriture, ou précisez son type dans ses propriétés."]
    expect(erreurs).to_have_text(perdue)
    pose("n4", "pression")
    assert variables() == {"vitesse": "v2", "pression": "v3"}                      # un autre identifiant, que rien ne nomme
    expect(erreurs).to_have_text(perdue)              # il le dit toujours
    # Le même nom revient, saisi en posant la variable : l'appelant retrouve son fil.
    retire("n4")
    pose("n4", "couple")
    assert variables() == {"vitesse": "v2", "couple": "v1"}
    expect(erreurs).to_have_count(0)
    # Créée d'une broche, puis nommée : de même.
    retire("n4")
    expect(erreurs).to_have_text(perdue)
    pin(page, "n1", "out").click(button="right")
    choose(page, "Créer une sortie du VI", "couple")  # n4
    assert variables() == {"vitesse": "v2", "couple": "v1"}
    expect(erreurs).to_have_count(0)
    # Annuler la ramène, telle quelle.
    retire("n4")
    page.keyboard.press("Control+z")
    expect(name_of(page, "n4")).to_have_text("couple")
    assert variables() == {"vitesse": "v2", "couple": "v1"}
    # Renommer une variable déjà là, qu'on a câblée depuis, ne change pas son identifiant, même du nom d'une autre qui est
    # partie : elle est à ce qui la nomme.
    retire("n4")
    pose("n4", "puissance")                           # v4
    select(page, "n4")
    inspector(page, "var-name").fill("couple")
    inspector(page, "var-name").press("Enter")
    expect(name_of(page, "n4")).to_have_text("couple")
    assert variables() == {"vitesse": "v2", "couple": "v4"}
    expect(erreurs).to_have_text(perdue)
    page.locator("#btn-undo").click()
    expect(name_of(page, "n4")).to_have_text("puissance")
    assert variables() == {"vitesse": "v2", "puissance": "v4"}
    # Le VI fermé puis rouvert, un trou dans la suite des identifiants reste un trou.
    retire("n4")
    assert variables() == {"vitesse": "v2"}
    page.locator(".tab.active .tab-close").click()
    open_vi(page, "Mesurer", project="Partie")
    pose("n4", "pression")
    assert variables() == {"vitesse": "v2", "pression": "v3"}
    expect(erreurs).to_have_text(perdue)
    # Le VI renommé, l'éditeur le relit sans oublier ce qui en est parti.
    retire("n4")
    page.locator(".tree-row.vi", has_text="Mesurer").click(button="right")
    page.locator(".menu-item", has_text="Renommer").click()
    page.locator(".dialog input").fill("Mesures")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Mesures")
    pose("n4", "débit")
    assert variables("Mesures") == {"vitesse": "v2", "débit": "v4"}


# --- ordre d'exécution ----------------------------------------------------------------------------

def test_ordre_d_execution_des_acces(app):
    """Dans une boucle, la variable est relue à chaque tour ; les repères disent ce qui s'exécute avant quoi."""
    srv, page = app
    new_project(page, "Ordre")
    place(page, "Boucle For", 300, 100)               # n1
    pin_n = spot(page, "n1", "n")
    page.mouse.click(*pin_n, button="right")
    page.locator(".menu-item", has_text="Créer une constante").click()               # n2
    set_value(page, "n2", "4")
    place(page, "Variable", 330, 150, "cumul")        # n3, dans la boucle
    menu(page, "n3", "Passer en lecture")
    place(page, "Incrémenter", 400, 200)              # n4, dans la boucle
    place(page, "Variable", 470, 150, "cumul")        # n5, dans la boucle, écriture
    wire(page, ("n3", "out"), ("n4", "x"))
    wire(page, ("n4", "out"), ("n5", "in"))
    place(page, "cumul", 620, 160)                    # n6, dehors, à droite de la boucle : lecture
    pin(page, "n6", "out").click(button="right")
    choose(page, "Créer une sortie du VI", "tours")   # n7
    expect_no_error(page)
    assert page.locator('.node[data-id="n1"] .node').count() == 3
    # Dans la boucle : lecture (1) puis écriture (3). Dehors : la boucle (2) puis la lecture (3).
    assert order_marks(page, 4) == {"n3": 1, "n5": 3, "n1": 2, "n6": 3}
    assert "tours = 4" in run(page)
    page.locator(".dock-tabs button", has_text="Code C++").click()
    code = page.locator("#pane-code .code")
    expect(code).to_contain_text("double cumul = 0.0;")
    expect(code).to_contain_text("const double inc_n4 = cumul + 1;")
    expect(code).to_contain_text("tours = cumul;")

    # La lecture glissée à gauche de la boucle s'exécute avant elle : elle rend la valeur initiale.
    move(page, "n7", -500, 170)
    move(page, "n6", -500, 170)
    expect_no_error(page)
    page.wait_for_timeout(400)
    marks = order_marks(page)
    assert marks["n6"] < marks["n1"]
    assert "tours = 0" in run(page)

    # Touche O, ou la case du panneau du VI : tous les blocs sont numérotés, cadre par cadre.
    page.locator("#canvas").click(position={"x": 760, "y": 60})
    assert len(order_marks(page)) == 4
    page.keyboard.press("o")
    expect(page.locator(".node > .order")).to_have_count(7)
    expect(inspector(page, "show-order")).to_be_checked()
    inspector(page, "show-order").uncheck()
    expect(page.locator(".node > .order")).to_have_count(4)


# --- anciens VI -----------------------------------------------------------------------------------

def test_ancien_vi_converti_a_l_ouverture(app):
    """Un VI d'avant la version 0.4 s'ouvre converti : ses commandes et indicateurs sont des variables, ses fils en place."""
    srv, page = app
    assert srv.post("/api/project/create", {"name": "Avant"})[0] == 200
    old = {"format": 1, "description": "", "diagram": {"nodes": [
        {"id": "n1", "type": "control", "x": 100, "y": 100, "props": {"label": "tension d'alimentation (V)", "dataType": "f64", "default": 5}},
        {"id": "n2", "type": "num.sqrt", "x": 240, "y": 90},
        {"id": "n3", "type": "indicator", "x": 360, "y": 100, "props": {"label": "racine", "dataType": "auto"}},
    ], "wires": [{"id": "w1", "from": ["n1", "out"], "to": ["n2", "x"]}, {"id": "w2", "from": ["n2", "out"], "to": ["n3", "in"]}]}}
    path = os.path.join(srv.workspace, "Avant", "Main.vi.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(old, f)
    page.reload()
    page.wait_for_selector(".tree-row.vi")
    open_vi(page, "Main", project="Avant")
    expect(var_node(page, "n1")).to_have_class("node k-var t-f64 read s-in")
    expect(var_node(page, "n3")).to_have_class("node k-var t-f64 write s-out")
    expect(name_of(page, "n1")).to_have_text("tension d'alimentation (V)")
    expect_no_error(page)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)                  # ouvrir ne modifie rien
    assert json.load(open(path, encoding="utf-8")) == old

    # La lecture porte son nom : plus large que l'ancienne commande, elle s'est étendue vers la gauche.
    # Sa broche est restée où elle était (x = 150), et le fil avec elle.
    geometry = page.evaluate("""() => {
        const node = document.querySelector('.node[data-id="n1"]');
        const x = Number(/translate\\(([-\\d.]+)/.exec(node.getAttribute('transform'))[1]);
        return [x, Number(node.querySelector('.body').getAttribute('width'))];
    }""")
    assert geometry[0] + geometry[1] == 150 and geometry[1] > 100
    assert "racine = 2.23606797749979" in run(page)

    # Le premier enregistrement écrit le fichier au format courant.
    move(page, "n2", 0, 40)
    save(page)
    vi = json.load(open(path, encoding="utf-8"))
    assert vi["format"] == 4 and [v["name"] for v in vi["variables"]] == ["tension d'alimentation (V)", "racine"]
    assert vi["diagram"]["nodes"][0]["x"] == geometry[0]
