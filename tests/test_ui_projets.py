"""Projets et workspace dans l'éditeur (Playwright + Chromium) : l'arborescence, le projet actif,
les menus de chaque ligne, la corbeille, les exemples, l'import et le changement de workspace.

    python3 -m pytest tests/test_ui_projets.py
"""
import json
import os
import re
import shutil

from playwright.sync_api import expect

from test_ui import app, box_of, browser, new_project, open_vi, place, run, saved_vi, unfold  # noqa: F401


# --- aides ------------------------------------------------------------------------------------

def tree(page):
    """Lignes de l'arborescence, de haut en bas : ('P', projet) ou ('V', VI ou page, retrait)."""
    return page.evaluate(
        """() => [...document.querySelectorAll('#tree .tree-row')].map((row) => row.classList.contains('project')
            ? ['P', row.dataset.project]
            : ['V', row.dataset.vi || row.dataset.page, Number(row.dataset.depth || 0)])""")


def vis_of(page, project):
    """VI affichés sous un projet : [(nom, retrait)]."""
    rows = tree(page)
    start = rows.index(["P", project])
    out = []
    for row in rows[start + 1:]:
        if row[0] == "P":
            break
        if row[1] not in ("globals", "types", "macros"):
            out.append((row[1], row[2]))
    return out


def project_row(page, name):
    return page.locator(f'.tree-row.project[data-project="{name}"]')


def vi_row(page, project, name):
    return page.locator(f'.tree-row.vi[data-project="{project}"][data-vi="{name}"]')


def menu(page, locator, label):
    """Clic droit sur une ligne, puis une entrée de son menu."""
    locator.click(button="right")
    page.locator(".menu-item", has_text=label).click()


def workspace_menu(page, label=None):
    page.locator("#btn-workspace-menu").click()
    if label:
        page.locator(".menu-item", has_text=label).click()


def submit(page, text=None):
    """Valide la boîte de dialogue ouverte, après y avoir saisi un texte."""
    if text is not None:
        page.locator(".dialog input[type=text]").last.fill(text)
    page.locator(".dialog button[type=submit]").click()


def shown(page, path):
    """Attend que le navigateur de fichiers montre ce dossier : on y arrive après une lecture du disque."""
    expect(page.locator(".fb-crumb.here")).to_have_attribute("data-path", path)


def folder_row(page, name):
    return page.locator(f'.fb-row[data-name="{name}"]')


def type_path(page, path):
    """Saisit (ou colle) un chemin dans le navigateur de fichiers, puis Entrée."""
    page.locator("[data-key=fb-edit-path]").click()
    page.locator(".fb-path-input").fill(path)
    page.locator(".fb-path-input").press("Enter")


def active(page, name):
    """Attend que le projet actif soit « name », dans l'arborescence comme dans la barre d'outils."""
    expect(page.locator(".tree-row.project.current")).to_have_attribute("data-project", name)
    expect(page.locator(".tree-row.project.current .tree-tag")).to_have_text("actif")
    expect(page.locator("#sel-project")).to_have_value(name)


def trash(srv):
    path = os.path.join(srv.workspace, ".corbeille")
    return sorted(os.listdir(path)) if os.path.isdir(path) else []


def settings(srv):
    with open(os.path.join(srv.workspace, "filaire.workspace.json"), encoding="utf-8") as f:
        return json.load(f)


STAMP = r" \(\d{4}-\d{2}-\d{2} \d{2}\.\d{2}\.\d{2}\)"


# --- tests ------------------------------------------------------------------------------------

def test_arborescence_projet_actif_et_sous_vi(app):
    """Le workspace, ses projets, et sous chacun ses VI : les sous-VI se rangent sous les VI qui les
    appellent. Seul le projet actif est déplié à la première visite."""
    srv, page = app
    assert tree(page) == [["P", "Demo"], ["V", "globals", 0], ["V", "types", 0], ["V", "macros", 0], ["V", "Main", 0], ["V", "Moyenne", 1],
                          ["P", "DemoBibliotheque"], ["P", "DemoBlocsCpp"], ["P", "DemoBluetooth"], ["P", "DemoBoucles"], ["P", "DemoCadence"], ["P", "DemoCadreWeb"], ["P", "DemoCases"], ["P", "DemoClasses"], ["P", "DemoClusters"], ["P", "DemoCode"], ["P", "DemoDictionnaire"], ["P", "DemoDll"], ["P", "DemoEvenements"], ["P", "DemoFaceAvant"], ["P", "DemoFichiers"], ["P", "DemoGatt"], ["P", "DemoGenerique"], ["P", "DemoGestes"], ["P", "DemoGlobalesIHM"], ["P", "DemoGraphes"], ["P", "DemoHeritage"], ["P", "DemoIHM"], ["P", "DemoIHMTextuelle"], ["P", "DemoImage"], ["P", "DemoInstruments"], ["P", "DemoJournal"],
                          ["P", "DemoJson"], ["P", "DemoLiaisons"], ["P", "DemoMethodes"], ["P", "DemoOperateurs"], ["P", "DemoParallele"], ["P", "DemoPopups"], ["P", "DemoProprietes"], ["P", "DemoRappels"], ["P", "DemoReglages"], ["P", "DemoSequence"], ["P", "DemoSon"], ["P", "DemoSpecialisation"], ["P", "DemoSsh"], ["P", "DemoStatiques"], ["P", "DemoSurcharge"], ["P", "DemoSynchro"], ["P", "DemoSysteme"], ["P", "DemoTableauDeBord"], ["P", "DemoTableaux"], ["P", "DemoTaches"], ["P", "DemoTextuel"], ["P", "DemoTrames"], ["P", "DemoVanne"], ["P", "DemoVariables"], ["P", "DemoVideo"], ["P", "DemoVoies"], ["P", "DemoVueBureau"], ["P", "DemoVueDessinee"], ["P", "DemoVueEcrans"], ["P", "DemoVueFenetres"], ["P", "DemoVueMenus"], ["P", "DemoVueOnglets"], ["P", "DemoVueTableur"], ["P", "DemoVueWeb"], ["P", "DemoWeb"], ["P", "DemoWifi"]]
    active(page, "Demo")
    expect(page.locator("#tree-panel h2")).to_have_text("Workspace")
    expect(page.locator("#workspace-path")).to_contain_text(srv.workspace)

    # Le chevron d'un VI replie ses sous-VI ; un clic sur son nom l'ouvre.
    vi_row(page, "Demo", "Main").locator(".twisty").click()
    assert vis_of(page, "Demo") == [("Main", 0)]
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")
    vi_row(page, "Demo", "Main").locator(".twisty").click()
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 1)]
    vi_row(page, "Demo", "Moyenne").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne")

    # Un autre projet se déplie d'un clic ; ce qui est déplié se retrouve après un rechargement.
    project_row(page, "DemoBoucles").locator(".tree-name").click()
    assert vis_of(page, "DemoBoucles") == [("Main", 0), ("Pas RC", 1)]
    project_row(page, "Demo").locator(".tree-name").click()
    assert vis_of(page, "Demo") == []
    page.reload()
    page.wait_for_selector(".node")
    assert vis_of(page, "DemoBoucles") == [("Main", 0), ("Pas RC", 1)]
    # Le projet du VI affiché, lui, se montre toujours.
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 1)]

    # En liste simple, les VI sont tous au même niveau, par ordre de nom ; le choix est retenu.
    workspace_menu(page, "Afficher les VI en liste simple")
    assert vis_of(page, "DemoBoucles") == [("Main", 0), ("Pas RC", 0)]
    assert vi_row(page, "DemoBoucles", "Main").locator(".twisty").inner_text() == ""
    page.reload()
    page.wait_for_selector(".node")
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 0)]
    workspace_menu(page, "Ranger les sous-VI sous les VI qui les appellent")
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 1)]

    # L'arborescence suit le diagramme ouvert, avant même qu'il soit enregistré : sans son appel,
    # Moyenne n'est plus le sous-VI de personne.
    open_vi(page, "Main", project="Demo")
    page.locator(".node.k-subvi").click()
    page.keyboard.press("Delete")
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 0)]
    page.keyboard.press("Control+z")
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 1)]


def test_sous_vi_partages_et_appels_en_boucle(app):
    """Un sous-VI appelé de deux endroits figure sous chacun ; des VI qui ne font que s'appeler entre
    eux gardent une place dans l'arborescence, et la branche s'arrête à l'appel récursif."""
    srv, page = app

    def call(*names):
        nodes = [{"id": f"n{k + 1}", "type": "subvi", "x": 40, "y": 40 + 60 * k, "props": {"vi": name}} for k, name in enumerate(names)]
        return {"format": 1, "description": "", "diagram": {"nodes": nodes, "wires": []}}

    assert srv.post("/api/project/create", {"name": "Appels"})[0] == 200
    for name, callees in (("Main", ["Mesure", "Outil"]), ("Mesure", ["Outil"]), ("Outil", []), ("A", ["B"]), ("B", ["A"]), ("Seul", [])):
        if name != "Main":
            assert srv.post("/api/vi/create", {"project": "Appels", "vi": name})[0] == 200
        assert srv.post("/api/vi/save", {"project": "Appels", "vi": name, "data": call(*callees)})[0] == 200
    page.reload()
    page.wait_for_selector("#tree .tree-row")
    active(page, "Appels")                    # créé en dernier : il est devenu le projet actif
    assert vis_of(page, "Appels") == [("Main", 0), ("Mesure", 1), ("Outil", 2), ("Outil", 1), ("Seul", 0), ("A", 0), ("B", 1), ("A", 2)]
    again = page.locator('.tree-row.vi[data-project="Appels"][data-vi="A"][data-depth="2"]')
    expect(again.locator(".tree-tag")).to_have_text("récursif")
    assert again.locator(".twisty").inner_text() == ""
    # Replier Mesure ne replie que cette branche-là.
    vi_row(page, "Appels", "Mesure").locator(".twisty").click()
    assert vis_of(page, "Appels")[:3] == [("Main", 0), ("Mesure", 1), ("Outil", 1)]


def test_projet_actif_execution_et_arguments(app):
    """Le projet actif est celui que compile F5, quel que soit l'onglet affiché. Il se choisit par le
    menu d'un projet ou dans la barre d'outils, et chaque projet garde ses arguments."""
    srv, page = app
    open_vi(page, "Main")
    menu(page, project_row(page, "DemoBoucles"), "Définir comme projet actif")
    active(page, "DemoBoucles")
    assert settings(srv)["activeProject"] == "DemoBoucles"
    assert vis_of(page, "DemoBoucles") == [("Main", 0), ("Pas RC", 1)]               # devenu actif, il s'est déplié
    expect(page.locator(".tab.active .tab-name")).to_have_text("Main")               # l'onglet affiché reste celui de Demo
    expect(page.locator(".tab.active")).to_have_attribute("title", "Demo / Main")
    expect(page.locator("#btn-run")).to_have_attribute("title", "Exécuter le projet actif, « DemoBoucles » (F5). Il n'est recompilé que si quelque chose a changé")
    out = run(page)
    assert "Exécution de DemoBoucles" in out and "Moyenne = 9.75" not in out
    # L'entrée du menu est grisée sur le projet déjà actif.
    project_row(page, "DemoBoucles").click(button="right")
    expect(page.locator(".menu-item", has_text="Définir comme projet actif")).to_be_disabled()
    page.keyboard.press("Escape")

    # Par la barre d'outils.
    page.locator("#sel-project").select_option("Demo")
    active(page, "Demo")
    assert "Moyenne = 9.75" in run(page)

    # Chaque projet a ses arguments : ceux de l'un ne partent pas vers l'autre.
    page.locator(".field.args").fill("--x=20 --y=30")
    assert "Moyenne = 25" in run(page)
    page.locator("#sel-project").select_option("DemoCadence")
    expect(page.locator(".field.args")).to_have_value("")
    page.locator(".field.args").fill("--mesures=2")
    out = run(page)
    assert "Exécution de DemoCadence" in out and "mesures conformes = 2" in out
    page.locator("#sel-project").select_option("Demo")
    expect(page.locator(".field.args")).to_have_value("--x=20 --y=30")
    page.reload()
    page.wait_for_selector(".node")
    expect(page.locator(".field.args")).to_have_value("--x=20 --y=30")               # retenus d'une session à l'autre


def test_erreurs_du_projet_actif(app):
    """Quand le projet actif n'est pas celui que l'on regarde, ses erreurs s'ajoutent à la liste : ce
    sont elles qui empêchent F5 de compiler."""
    srv, page = app
    broken = {"format": 1, "description": "", "diagram": {"nodes": [{"id": "n1", "type": "math.sqrt", "x": 80, "y": 80, "props": {}}], "wires": []}}
    assert srv.post("/api/project/create", {"name": "Casse"})[0] == 200
    assert srv.post("/api/vi/save", {"project": "Casse", "vi": "Main", "data": broken})[0] == 200
    page.reload()
    page.wait_for_selector(".node")
    active(page, "Casse")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Demo / Main")    # la session rouvre l'onglet de Demo
    expect(page.locator("#btn-run.broken")).to_have_count(1)                         # la flèche brisée parle du projet actif
    expect(page.locator(".cart-cell.good .cart-val")).to_have_text("Exécutable")     # le cartouche, du VI affiché
    expect(page.locator("#err-count")).to_have_text("1")

    page.keyboard.press("F5")
    expect(page.locator("#status")).to_have_text("Le projet contient des erreurs")
    expect(page.locator("#pane-errors .dock-note.good")).to_contain_text("Aucune erreur dans le projet « Demo »")
    expect(page.locator("#pane-errors .diag-project")).to_have_text("Projet actif « Casse » : c'est lui que compile F5.")
    expect(page.locator("#pane-errors .diag.error")).to_have_count(1)
    page.locator("#pane-errors .diag.error").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Casse / Main")
    expect(page.locator('.node[data-id="n1"].selected')).to_have_count(1)
    expect(page.locator("#pane-errors .diag-project")).to_have_count(0)              # c'est maintenant le projet affiché


def test_clic_droit_dans_l_arborescence(app):
    """Chaque ligne a son menu, au clic droit comme par son bouton « ⋯ » ; nulle part dans ce panneau
    le clic droit ne laisse passer le menu du navigateur."""
    srv, page = app

    def items(locator):
        locator.click(button="right")
        labels = [t.split("\n")[0] for t in page.locator(".menu .menu-item, .menu .menu-head").all_inner_texts()]
        page.keyboard.press("Escape")
        expect(page.locator(".menu")).to_have_count(0)
        return labels

    assert items(project_row(page, "DemoBoucles")) == [
        "Définir comme projet actif", "Exécuter", "Compiler", "Tout recompiler", "Nettoyer", "Ajouter", "Variables globales", "Types", "Macros",
        "Options du projet…", "Sortie", "IHM du programme", "Renommer…", "Dupliquer…", "Ouvrir le dossier du projet", "Supprimer…"]   # regroupé après la 0.62
    project_row(page, "DemoBoucles").click(button="right")
    page.locator(".menu > .menu-item", has_text="Ajouter").click()
    expect(page.locator(".menu.sub > .menu-item")).to_have_text(["Nouveau VI…", "Nouveau fichier C/C++…", "Fichiers C/C++ existants…", "Bibliothèque (DLL)…"])
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    # Une bibliothèque ne s'exécute pas seule : son menu lui propose un programme cible.
    assert "Choisir un programme cible…" in items(project_row(page, "DemoBibliotheque"))
    assert items(page.locator('.tree-row.globals[data-project="Demo"]')) == ["Ouvrir", "Ajouter une variable globale"]
    assert items(page.locator('.tree-row.types[data-project="Demo"]')) == ["Ouvrir", "Ajouter un cluster", "Ajouter une énumération", "Ajouter une classe",
                                                                         "Ajouter une interface"]      # 0.38, 0.39, 0.41, 0.44
    assert items(page.locator('.tree-row.macros[data-project="Demo"]')) == ["Ouvrir", "Ajouter une macro"]   # 0.25
    assert items(vi_row(page, "Demo", "Moyenne")) == ["Ouvrir", "Ouvrir sa face-avant", "Définir comme VI principal", "Macros du VI", "Ajouter une surcharge",
                                                     "Renommer…", "Dupliquer…", "Supprimer…"]            # sa face-avant : 0.59
    workspace = ["Nouveau projet…", "Ajouter un exemple…", "Importer un projet…", "Ouvrir un autre workspace…", "Nouveau workspace…",
                 "Ouvrir le dossier du workspace", "Ouvrir la corbeille", "Afficher les VI en liste simple",
                 "Dessiner les blocs booléens avec leur symbole"]
    assert items(page.locator("#workspace-path")) == workspace
    # Sous la dernière ligne. Le projet actif est replié d'abord, la fenêtre agrandie et la limite avec la palette
    # descendue : avec les soixante exemples, la liste remplirait sinon le panneau, sans place sous la dernière ligne.
    # La limite descend de 900 pixels (400 jusqu'au quarante-troisième exemple, qui tenait à 3 pixels près ; 500
    # jusqu'au quarante-septième, le suivant dépassant de 22 pixels ; 600 jusqu'au cinquante et unième, 700 jusqu'au
    # cinquante-cinquième, 800 jusqu'au cinquante-neuvième, le suivant dépassant de 10 pixels chaque fois).
    viewport = page.viewport_size
    page.set_viewport_size({"width": viewport["width"], "height": viewport["height"] + 1000})
    handle = box_of(page.locator("#left-resize"))
    page.mouse.move(handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2)
    page.mouse.down()
    page.mouse.move(handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2 + 900, steps=4)
    page.mouse.up()
    project_row(page, "Demo").locator(".tree-name").click()
    expect(project_row(page, "Demo").locator(".twisty")).to_have_text("▸")
    box = box_of(page.locator("#tree"))
    last = box_of(page.locator(".tree-row").last)
    assert last["y"] + last["height"] < box["y"] + box["height"] - 12, (last, box)
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] - 6, button="right")     # sous la dernière ligne
    assert [t.split("\n")[0] for t in page.locator(".menu .menu-item").all_inner_texts()] == workspace
    page.keyboard.press("Escape")
    project_row(page, "Demo").locator(".tree-name").click()
    expect(project_row(page, "Demo").locator(".twisty")).to_have_text("▾")
    page.set_viewport_size(viewport)

    # Le menu du navigateur ne s'ouvre sur rien de ce panneau.
    prevented = page.evaluate(
        """() => ['#tree-panel h2', '#workspace-path', '#tree', '.tree-row.project', '.tree-row.globals', '.tree-row.vi:not(.globals)',
                  '.tree-row.project .row-action.more'].map((sel) => {
            const ev = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: 30, clientY: 300 });
            return !document.querySelector(sel).dispatchEvent(ev);
        })""")
    assert prevented == [True] * 7
    page.keyboard.press("Escape")

    # Les boutons « ⋯ » ouvrent les mêmes menus. Ils viennent au survol, ou quand le clavier y arrive ; au repos, ils ne prennent
    # la place de rien : le nom d'un exemple se lit en entier, même sur la ligne du projet actif, et celui d'une méthode à deux
    # étiquettes ; survolée, sa ligne raccourcit le nom et garde les étiquettes.
    outils = project_row(page, "Demo").locator(".row-tools")
    page.mouse.move(700, 300)
    expect(outils).to_have_css("opacity", "0")
    coupe = lambda ligne: ligne.locator(".tree-name").evaluate("(e) => e.scrollWidth > e.clientWidth")  # noqa: E731
    assert page.evaluate('''() => {
        const actif = document.querySelector('.tree-row.project.current .tree-name'), garde = actif.textContent;
        const coupes = [...document.querySelectorAll('.tree-row.project .tree-name')].map((e) => e.textContent).filter((nom) => {
          actif.textContent = nom;
          return actif.scrollWidth > actif.clientWidth;
        });
        actif.textContent = garde;
        return coupes;
    }''') == []
    project_row(page, "DemoHeritage").locator(".tree-name").click()
    methode = page.locator('.tree-row.member-row[data-project="DemoHeritage"][data-vi="Instrument:mesurer"]')
    page.mouse.move(700, 300)
    expect(methode.locator(".row-tools")).to_have_css("opacity", "0")
    assert not coupe(methode)
    bout = lambda e: round(e.bounding_box()["x"] + e.bounding_box()["width"])  # noqa: E731
    droite = bout(methode.locator(".tree-tag").last)
    methode.hover()
    expect(methode.locator(".row-tools")).to_have_css("opacity", "1")
    assert coupe(methode) and bout(methode.locator(".row-tools")) == droite and bout(methode.locator(".tree-tag").last) < droite
    project_row(page, "DemoHeritage").locator(".tree-name").click()
    project_row(page, "Demo").hover()
    expect(outils).to_have_css("opacity", "1")
    outils.locator(".row-action.more").click()
    expect(page.locator(".menu-item").first).to_have_text("Définir comme projet actif")
    page.keyboard.press("Escape")
    page.mouse.move(700, 300)
    expect(outils).to_have_css("opacity", "0")
    outils.locator(".new-vi").focus()
    page.keyboard.press("Tab")
    expect(outils.locator(".more")).to_be_focused()
    expect(outils).to_have_css("opacity", "1")
    vi_row(page, "Demo", "Main").hover()
    vi_row(page, "Demo", "Main").locator(".row-action.more").click()
    expect(page.locator(".menu-item", has_text="Définir comme VI principal")).to_be_disabled()      # il l'est déjà
    page.keyboard.press("Escape")
    project_row(page, "DemoClasses").locator(".tree-name").click()
    classe = page.locator('.tree-row.class-row[data-cls="Capteur"]')
    assert items(classe) == items(page.locator('.tree-row.types[data-project="DemoClasses"]'))
    classe.hover()
    classe.locator(".row-action.more").click()
    expect(page.locator(".menu-item", has_text="Ajouter une classe")).to_be_visible()
    page.keyboard.press("Escape")

    # Variables globales : la page s'ouvre, une variable y est ajoutée, prête à être nommée.
    menu(page, page.locator('.tree-row.globals[data-project="Demo"]'), "Ajouter une variable globale")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Variables globales")
    expect(page.locator('.tree-row.globals[data-project="Demo"] .tree-count')).to_have_text("1")
    # Les nombres au bout des lignes sont d'aplomb : ceux des variables, des types, d'une classe.
    droites = page.evaluate("() => [...document.querySelectorAll('.tree-row .tree-count')].map((e) => Math.round(e.getBoundingClientRect().right))")
    assert len(droites) >= 3 and len(set(droites)) == 1, droites
    assert srv.get("/api/state")[1]["projects"][0]["globals"][0]["name"] == "globale 1"


def test_renommer_dupliquer_supprimer_un_projet(app):
    srv, page = app
    ws = srv.workspace
    new_project(page, "Banc")
    active(page, "Banc")                      # un projet créé devient le projet actif
    place(page, "Constante numérique", 200, 160)       # une modification, pas encore enregistrée
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)

    # Renommer : l'onglet ouvert suit le projet, sa modification en cours aussi.
    menu(page, project_row(page, "Banc"), "Renommer…")
    expect(page.locator(".dialog input")).to_have_value("Banc")
    submit(page, "demo")
    expect(page.locator(".dialog .field-error")).to_have_text("Un projet porte déjà ce nom.")        # à la casse près
    submit(page, "Banc de test")
    expect(project_row(page, "Banc de test")).to_have_count(1)
    expect(project_row(page, "Banc")).to_have_count(0)
    active(page, "Banc de test")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Banc de test / Main")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert os.path.isdir(os.path.join(ws, "Banc de test")) and not os.path.exists(os.path.join(ws, "Banc"))
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert [n["type"] for n in saved_vi(srv, "Banc de test", "Main")["diagram"]["nodes"]] == ["const.f64"]
    assert "Programme terminé (code 0)" in run(page)
    assert os.listdir(os.path.join(ws, "Banc de test", "build", "bin")) == ["Banc_de_test"]      # l'exécutable porte le nouveau nom

    # Dupliquer : la copie contient ce que l'on voit, sans le dossier build, et devient le projet actif.
    place(page, "Constante numérique", 200, 240)       # non enregistré : la copie l'aura quand même
    menu(page, project_row(page, "Banc de test"), "Dupliquer…")
    expect(page.locator(".dialog input")).to_have_value("Banc de test copie")
    submit(page)
    expect(project_row(page, "Banc de test copie")).to_have_count(1)
    active(page, "Banc de test copie")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Banc de test copie / Main")
    assert sorted(os.listdir(os.path.join(ws, "Banc de test copie"))) == ["Main.vi.json", "project.json"]
    assert len(saved_vi(srv, "Banc de test copie", "Main")["diagram"]["nodes"]) == 2

    # Supprimer : le dossier part dans la corbeille du workspace ; les onglets du projet se ferment.
    place(page, "Constante numérique", 200, 320)
    menu(page, project_row(page, "Banc de test copie"), "Supprimer…")
    expect(page.locator(".dialog h3")).to_have_text("Supprimer le projet « Banc de test copie » ?")
    expect(page.locator(".dialog .dialog-text")).to_contain_text("déplacé dans la corbeille du workspace (le dossier « .corbeille »)")
    expect(page.locator(".dialog .dialog-text")).to_contain_text("Les modifications non enregistrées de ses VI ouverts seront perdues.")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(project_row(page, "Banc de test copie")).to_have_count(1)
    menu(page, project_row(page, "Banc de test copie"), "Supprimer…")
    submit(page)
    expect(project_row(page, "Banc de test copie")).to_have_count(0)
    assert sorted(t.get_attribute("title") for t in page.locator(".tab").all()) == ["Banc de test / Main", "Demo / Main"]
    active(page, "Banc de test")              # le premier projet par ordre de nom
    (gone,) = trash(srv)
    assert re.fullmatch("Banc de test copie" + STAMP, gone)
    assert len(saved_vi(srv, os.path.join(".corbeille", gone), "Main")["diagram"]["nodes"]) == 2    # tel qu'enregistré, pas plus
    page.reload()
    page.wait_for_selector(".node")
    expect(project_row(page, "Banc de test copie")).to_have_count(0)


def test_dupliquer_et_supprimer_un_vi(app):
    srv, page = app
    menu(page, vi_row(page, "Demo", "Moyenne"), "Dupliquer…")
    expect(page.locator(".dialog input")).to_have_value("Moyenne copie")
    submit(page, "moyenne")
    expect(page.locator(".dialog .field-error")).to_have_text("Un VI porte déjà ce nom dans ce projet.")
    submit(page, "Médiane")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Médiane")
    assert vis_of(page, "Demo") == [("Main", 0), ("Moyenne", 1), ("Médiane", 0)]     # personne ne l'appelle encore
    assert saved_vi(srv, "Demo", "Médiane") == saved_vi(srv, "Demo", "Moyenne")

    menu(page, vi_row(page, "Demo", "Médiane"), "Supprimer…")
    expect(page.locator(".dialog .dialog-text")).to_contain_text("déplacé dans la corbeille du workspace")
    submit(page)
    expect(vi_row(page, "Demo", "Médiane")).to_have_count(0)
    (gone,) = trash(srv)
    assert re.fullmatch("Demo - Médiane" + STAMP + r"\.vi\.json", gone)


def test_double_clic_et_vi_lent(app):
    """Un double clic sur un VI de l'arborescence ne l'ouvre qu'une fois : il s'ouvrait dans deux onglets, deux copies
    du même fichier. Et un VI lent à venir, arrivé après qu'on a affiché une autre page, s'ouvre derrière elle sans lui
    prendre la place (0.50)."""
    _, page = app
    unfold(page, "DemoClusters")
    vi_row(page, "DemoClusters", "Verifier").first.dblclick()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoClusters / Verifier")
    page.wait_for_timeout(600)
    expect(page.locator('.tab[title="DemoClusters / Verifier"]')).to_have_count(1)

    held = []

    def is_vi(url):
        return "/api/vi?" in url

    page.route(is_vi, lambda route: held.append(route))
    vi_row(page, "DemoClusters", "Main").first.click()
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    assert len(held) == 1
    page.locator('#tree .tree-row[data-project="DemoClusters"][data-page="types"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoClusters / Types")
    held[0].continue_()
    page.unroute(is_vi)
    expect(page.locator('.tab[title="DemoClusters / Main"]')).to_have_count(1)
    page.wait_for_timeout(300)
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoClusters / Types")
    expect(page.locator("#page .type-card").first).to_be_visible()
    page.locator('.tab[title="DemoClusters / Main"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoClusters / Main")
    expect(page.locator("#canvas-wrap")).to_be_visible()


def test_ajouter_un_exemple_et_importer_un_projet(app):
    srv, page = app
    ws = srv.workspace
    workspace_menu(page, "Ajouter un exemple…")
    expect(page.locator(".example-row")).to_have_count(63)
    expect(page.locator(".example-row.chosen .example-name")).to_have_text("Demo")
    expect(page.locator(".dialog input[type=text]")).to_have_value("Demo 2")          # « Demo » est pris
    page.locator('.example-row[data-example="DemoCadence"]').click()
    expect(page.locator(".dialog input[type=text]")).to_have_value("DemoCadence 2")   # le nom proposé suit l'exemple choisi
    expect(page.locator(".example-about")).to_contain_text("Relève une tension à chaque période")
    submit(page, "demotableaux")
    expect(page.locator(".dialog .field-error")).to_have_text("Un projet porte déjà ce nom.")
    submit(page, "Cadence")
    expect(project_row(page, "Cadence")).to_have_count(1)
    active(page, "Cadence")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Cadence / Main")
    out = run(page)
    assert "Exécution de Cadence" in out and "mesures conformes = 5" in out

    # Importer : on parcourt le disque jusqu'au dossier du projet.
    ext = os.path.join(srv.tmp, "ailleurs", "Mesure tension")
    shutil.copytree(os.path.join(ws, "Demo"), ext)
    shutil.copytree(os.path.join(ws, "Demo"), os.path.join(srv.tmp, "ailleurs", "Autre"))
    workspace_menu(page, "Importer un projet…")
    expect(page.locator(".dialog h3")).to_have_text("Importer un projet")
    shown(page, srv.tmp)                                                              # départ : le dossier qui contient le workspace
    expect(page.locator(".fb-row .fb-name")).to_have_text(["ailleurs", "ws"])
    expect(page.locator(".fb-chosen-path")).to_have_text(srv.tmp)
    submit(page)                                                                      # ce dossier n'est pas un projet
    expect(page.locator(".dialog .field-error")).to_contain_text("ce n'est pas un projet Filaire")
    # Un dossier qui n'est pas un projet : sélectionné, le bouton l'ouvre ; un projet : le bouton l'importe.
    folder_row(page, "ailleurs").click()
    expect(page.locator(".dialog button[type=submit]")).to_have_text("Ouvrir le dossier")
    expect(page.locator(".dialog .fb-note")).to_contain_text("Choisissez le dossier du projet à importer")
    submit(page)
    shown(page, os.path.join(srv.tmp, "ailleurs"))
    expect(page.locator(".fb-row .fb-tag")).to_have_text(["projet", "projet"])
    assert page.locator(".fb-row .fb-c-type").all_inner_texts() == ["Projet Filaire", "Projet Filaire"]
    folder_row(page, "Mesure tension").click()
    expect(page.locator(".dialog .fb-note")).to_contain_text("« Mesure tension » est un projet Filaire")
    expect(page.locator(".fb-chosen-path")).to_have_text(ext)
    expect(page.locator(".dialog button[type=submit]")).to_have_text("Importer ce projet")
    submit(page)
    expect(project_row(page, "Mesure tension")).to_have_count(1)
    active(page, "Mesure tension")
    assert sorted(os.listdir(os.path.join(ws, "Mesure tension"))) == ["Main.vi.json", "Moyenne.vi.json", "project.json"]
    assert "Moyenne = 9.75" in run(page)

    # Le même, une seconde fois : son nom est pris, l'éditeur en propose un autre. La boîte repart du dossier du dernier
    # import ; cette fois le chemin est saisi (ou collé), puis Entrée, et c'est le dossier montré qu'on importe.
    workspace_menu(page, "Importer un projet…")
    shown(page, os.path.join(srv.tmp, "ailleurs"))
    type_path(page, ext)
    shown(page, ext)
    expect(page.locator(".dialog .fb-note")).to_contain_text("est un projet Filaire")
    expect(page.locator(".dialog h3")).to_have_text("Importer un projet")             # Entrée n'a pas validé la boîte
    submit(page)
    expect(page.locator(".dialog h3")).to_have_text("Importer « Mesure tension »")
    expect(page.locator(".dialog input")).to_have_value("Mesure tension 2")
    submit(page)
    expect(project_row(page, "Mesure tension 2")).to_have_count(1)

    # Un chemin qui n'existe pas : la boîte le dit et reste où elle était. Tout se passe sous srv.tmp : le
    # dossier qui le contient, /tmp, peut être assez encombré pour que sa liste prenne plusieurs secondes.
    workspace_menu(page, "Importer un projet…")
    shown(page, os.path.join(srv.tmp, "ailleurs"))
    expect(page.locator(".fb-row .fb-name")).to_have_text(["Autre", "Mesure tension"])
    type_path(page, os.path.join(srv.tmp, "nulle part"))
    expect(page.locator(".dialog .field-error")).to_contain_text("Dossier introuvable")
    expect(page.locator(".fb-row .fb-name")).to_have_text(["Autre", "Mesure tension"])
    page.keyboard.press("Escape")                                                     # quitte la saisie du chemin, pas la boîte
    page.locator("[data-key=fb-up]").click()
    shown(page, srv.tmp)
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator(".dialog")).to_have_count(0)


def test_chercher_un_exemple(app):
    """« Ajouter un exemple » : les noms à gauche, à droite ce que fait celui qui est choisi. La recherche a le clavier ; elle lit
    les noms et les descriptions, sans accents ni majuscules. ↑ et ↓ changent d'exemple parmi ceux qu'elle montre, et ne
    sortent pas de la liste ; Entrée ajoute, un double clic aussi. Le nom proposé suit l'exemple, jusqu'à ce qu'on en écrive un."""
    srv, page = app
    workspace_menu(page, "Ajouter un exemple…")
    cherche, nom = page.locator('.dialog [data-key="search"]'), page.locator('.dialog [data-key="name"]')
    choisi, dit = page.locator(".example-row.chosen .example-name"), page.locator(".example-about")
    montres = lambda: page.locator(".example-row:visible .example-name").all_inner_texts()  # noqa: E731
    expect(cherche).to_be_focused()
    expect(dit.locator("h4")).to_have_text("Demo")
    tous = montres()
    cherche.fill("CADENCE")
    expect(choisi).to_have_text("DemoCadence")
    expect(dit).to_contain_text("Relève une tension à chaque période")
    expect(nom).to_have_value("DemoCadence 2")
    # « période » n'est que dans des descriptions ; l'exemple choisi, que la recherche montre encore, le reste.
    cherche.fill("periode")
    assert "DemoCadence" in montres() and "Demo" not in montres()
    expect(choisi).to_have_text("DemoCadence")
    # Il n'y est plus : celui qui porte le mot dans son nom, avant ceux dont seule la description le dit.
    cherche.fill("voies")
    assert montres()[0] == "DemoParallele"
    expect(choisi).to_have_text("DemoVoies")
    # Rien ne répond : c'est dit, et il n'y a rien à ajouter.
    aucun = page.locator(".example-list .empty-note")
    expect(aucun).to_be_hidden()
    cherche.fill("cadence zzz")
    expect(aucun).to_be_visible()
    expect(aucun).to_have_text("Aucun exemple ne correspond.")
    assert montres() == [] and choisi.count() == 0
    submit(page)
    expect(page.locator(".dialog .field-error")).to_have_text("Choisissez un exemple.")
    # Deux mots, où qu'ils soient : les flèches vont de l'un à l'autre de ceux qui répondent, sans quitter la recherche.
    cherche.fill("for boucle")
    trouves = montres()
    assert {"DemoBoucles", "DemoTableaux"} <= set(trouves) and len(trouves) < 10, trouves
    expect(page.locator(".dialog .field-error")).to_have_text("")
    expect(choisi).to_have_text(trouves[0])
    page.keyboard.press("ArrowUp")
    expect(choisi).to_have_text(trouves[0])                                            # le premier : rien au-dessus
    for suivant in trouves[1:] + trouves[-1:]:                                         # le dernier : rien en dessous
        page.keyboard.press("ArrowDown")
        expect(choisi).to_have_text(suivant)
    expect(cherche).to_be_focused()
    # Un clic choisit ; de là, les flèches sautent encore ce que la recherche a écarté.
    page.locator(f'.example-row[data-example="{trouves[0]}"]').click()
    expect(choisi).to_have_text(trouves[0])
    page.keyboard.press("ArrowDown")
    expect(choisi).to_have_text(trouves[1])
    # Un nom écrit à la main reste, quel que soit l'exemple.
    nom.fill("Mes boucles")
    cherche.fill("")
    assert montres() == tous
    expect(choisi).to_have_text(trouves[1])
    page.locator('.example-row[data-example="DemoBoucles"]').dblclick()
    expect(page.locator(".dialog")).to_have_count(0)
    expect(project_row(page, "Mes boucles")).to_have_count(1)
    active(page, "Mes boucles")
    # Entrée, dans la recherche : l'exemple trouvé, sous le nom proposé.
    workspace_menu(page, "Ajouter un exemple…")
    cherche.fill("democadence")
    page.keyboard.press("Enter")
    expect(project_row(page, "DemoCadence 2")).to_have_count(1)
    active(page, "DemoCadence 2")


def test_nouveau_workspace_et_retour(app):
    srv, page = app
    ws = srv.workspace
    workspace_menu(page, "Nouveau workspace…")
    expect(page.locator(".dialog h3")).to_have_text("Nouveau workspace")
    submit(page)
    expect(page.locator(".dialog .field-error")).to_have_text("Saisissez un nom.")
    expect(page.locator(".dialog .fb-note")).to_contain_text("Le workspace sera un nouveau dossier, créé dans le dossier montré")
    expect(page.locator(".fb-line .fb-label")).to_have_text("Nom du nouveau workspace")
    submit(page, "ws")
    expect(page.locator(".dialog .field-error")).to_have_text("Ce nom est déjà pris dans ce dossier.")
    submit(page, "a/b")
    expect(page.locator(".dialog .field-error")).to_contain_text("Caractères interdits")
    page.locator("[data-key=fb-name]").fill("bancs")
    other = os.path.join(srv.tmp, "bancs")
    expect(page.locator(".dialog .fb-note")).to_have_text("Le workspace sera créé ici : " + other)
    expect(page.locator(".dialog .field-error")).to_have_text("")                     # le refus s'efface dès qu'on reprend la saisie
    submit(page)

    # Un workspace neuf est vide : ni projet, ni onglet, rien à compiler.
    expect(page.locator("#workspace-path")).to_contain_text(other)
    expect(page.locator("#tree .empty-note p")).to_have_text("Ce workspace ne contient aucun projet.")
    expect(page.locator(".tab")).to_have_count(0)
    expect(page.locator("#sel-project")).to_be_disabled()
    expect(page.locator("#btn-run")).to_be_disabled()
    assert os.listdir(other) == []
    page.keyboard.press("F5")
    expect(page.locator(".toast.error")).to_contain_text("aucun projet à compiler")

    # Les deux boutons de l'arborescence vide.
    page.locator("#tree .empty-actions button", has_text="Ajouter un exemple").click()
    expect(page.locator(".dialog input[type=text]")).to_have_value("Demo")            # rien n'est pris ici
    submit(page)
    expect(project_row(page, "Demo")).to_have_count(1)
    expect(page.locator(".tab.active")).to_have_attribute("title", "Demo / Main")
    assert "Moyenne = 9.75" in run(page)
    assert os.path.isfile(os.path.join(other, "Demo", "build", "bin", "Demo"))

    # Retour au premier workspace, proposé parmi les récents. Une modification en cours : l'éditeur
    # demande quoi en faire.
    place(page, "Constante numérique", 200, 400)
    workspace_menu(page)
    expect(page.locator(".menu .menu-head")).to_have_text("Workspaces récents")
    page.locator(".menu-item", has_text="ws").click()
    expect(page.locator(".dialog h3")).to_have_text("Changer de workspace")
    expect(page.locator(".dialog .dialog-text")).to_have_text("Le VI « Main » contient des modifications non enregistrées.")
    page.locator(".dialog button", has_text="Annuler").click()
    expect(page.locator("#workspace-path")).to_contain_text(other)
    workspace_menu(page)
    page.locator(".menu-item", has_text="ws").click()
    page.locator(".dialog button", has_text="Continuer sans enregistrer").click()
    expect(page.locator("#workspace-path")).to_contain_text(ws)
    expect(page.locator(".tree-row.project")).to_have_count(63)
    expect(page.locator(".tab.active")).to_have_attribute("title", "Demo / Main")     # le VI principal du projet actif
    assert len(saved_vi(srv, os.path.join("..", "bancs", "Demo"), "Main")["diagram"]["nodes"]) == 15     # rien n'a été enregistré

    # « Tout enregistrer et continuer » enregistre avant de partir.
    place(page, "Constante numérique", 200, 400)
    workspace_menu(page)
    page.locator(".menu-item", has_text="bancs").click()
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator("#workspace-path")).to_contain_text(other)
    assert len(saved_vi(srv, "Demo", "Main")["diagram"]["nodes"]) == 16

    # Ouvrir un workspace en parcourant le disque : le dossier d'un projet n'en est pas un.
    workspace_menu(page, "Ouvrir un autre workspace…")
    shown(page, srv.tmp)
    expect(page.locator(".fb-row .fb-name")).to_have_text(["bancs", "config", "ws"])  # « config » : les réglages de l'essai
    expect(page.locator(".fb-row.known .fb-name")).to_have_text(["bancs", "ws"])
    expect(page.locator(".fb-row .fb-tag")).to_have_text(["workspace", "workspace"])
    folder_row(page, "config").click()                                                # un dossier quelconque : le bouton l'ouvre
    expect(page.locator(".dialog button[type=submit]")).to_have_text("Ouvrir le dossier")
    folder_row(page, "bancs").click()                                                 # un workspace sélectionné : le bouton l'ouvre
    expect(page.locator(".dialog button[type=submit]")).to_have_text("Ouvrir ce workspace")
    expect(page.locator(".dialog .fb-note")).to_have_text("« bancs » est un workspace Filaire.")
    folder_row(page, "ws").dblclick()
    shown(page, ws)
    expect(page.locator(".dialog .fb-note")).to_have_text("63 projets dans ce dossier.")
    folder_row(page, "DemoBoucles").dblclick()
    shown(page, os.path.join(ws, "DemoBoucles"))
    expect(page.locator(".dialog .fb-note")).to_contain_text("celui d'un projet")
    submit(page)
    expect(page.locator(".dialog .field-error")).to_contain_text("remontez d'un dossier")
    page.locator("[data-key=fb-up]").click()
    shown(page, ws)
    submit(page)
    expect(page.locator("#workspace-path")).to_contain_text(ws)
    expect(page.locator(".tree-row.project")).to_have_count(63)

    # Rechargée, la page reste sur ce workspace et rouvre les onglets qui étaient les siens.
    open_vi(page, "Moyenne")
    page.reload()
    page.wait_for_selector(".node")
    expect(page.locator("#workspace-path")).to_contain_text(ws)
    assert sorted(t.get_attribute("title") for t in page.locator(".tab").all()) == ["Demo / Main", "Demo / Moyenne"]


def test_limite_entre_arborescence_et_palette(app):
    """La limite entre l'arborescence et la palette se tire ; la hauteur choisie est retenue."""
    srv, page = app
    handle = box_of(page.locator("#left-resize"))
    before = box_of(page.locator("#tree-panel"))["height"]
    x, y = handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 120, steps=4)
    page.mouse.up()
    after = box_of(page.locator("#tree-panel"))["height"]
    assert round(after - before) == 120
    page.reload()
    page.wait_for_selector(".node")
    assert round(box_of(page.locator("#tree-panel"))["height"]) == round(after)
