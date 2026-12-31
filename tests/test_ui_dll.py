"""Les bibliothèques (DLL) dans l'éditeur (0.49) : en créer une depuis l'arbre du projet, importer son en-tête, cocher
des fonctions et régler leurs paramètres, glisser une fonction sur un diagramme et l'exécuter ; ce que la page dit d'un
en-tête qui ne se lit pas ; la famille « Bibliothèques » du menu de pose ; ses types sur la page des types ; son aide ; la
supprimer ; et l'exemple DemoDll, exécuté depuis l'éditeur (sous Linux : libc.so.6 et libm.so.6).

    python3 -m pytest tests/test_ui_dll.py
"""
import json
import os
import shutil
import time

from playwright.sync_api import expect

from test_dll import ESSAI, so  # noqa: F401
from test_ui import activate, app, box_of, browser, choose, new_project, open_vi, pin, place, run, saved_vi  # noqa: F401
from test_ui_execution import program_lines
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import expect_no_error, save


def new_library(page, project, name):
    page.locator(f'.tree-row.project[data-project="{project}"]').click(button="right")
    page.locator(".menu-item", has_text="Ajouter").click()
    page.locator(".menu-item", has_text="Bibliothèque (DLL)…").click()
    page.locator(".dialog input").fill(name)
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(f"DLL {name}")
    expect(page.locator(".lib-page")).to_be_visible()


def card(page, fn):
    return page.locator(f'.lib-fn[data-fn="{fn}"]')


def definition(srv, project, name):
    with open(os.path.join(srv.workspace, project, "dll", name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def test_creer_une_bibliotheque_et_l_appeler(app, so):
    """Menu du projet, « Ajouter », « Bibliothèque (DLL)… » : sa page s'ouvre, ses fichiers d'office (« mesure.dll »,
    « libmesure.so »). L'en-tête importé, ses fonctions s'alignent, aucune cochée ; cochée, une fonction devient un bloc,
    rangé sous la bibliothèque dans l'arbre ; ses réglages s'enregistrent aussitôt. Glissée sur le diagramme, elle se câble
    comme un bloc ; F5 l'appelle, la DLL du dossier dll/ copiée à côté du programme."""
    srv, page = app
    new_project(page, "Dll")
    new_library(page, "Dll", "mesure")
    expect(page.locator('[data-key="lp-file-windows"]')).to_have_value("mesure.dll")
    expect(page.locator('[data-key="lp-file-linux"]')).to_have_value("libmesure.so")
    expect(page.locator(".lib-page")).to_contain_text("Aucune fonction dans l'en-tête pour l'instant")
    shutil.copy(so, os.path.join(srv.workspace, "Dll", "dll", "libmesure.so"))

    page.locator('[data-key="lp-import-file"]').set_input_files(os.path.join(ESSAI, "mesure.h"))
    expect(card(page, "add")).to_have_count(1)
    st, lib = srv.get("/api/library?project=Dll&name=mesure")
    total = len(lib["functions"])
    assert total >= 30, total
    expect(page.locator(".lib-count")).to_have_text(f"{total} dans l'en-tête, 0 cochée")
    expect(card(page, "printf_like").locator(".lib-status.warn")).to_have_text(
        "pas prise en charge : les arguments variables (« ... ») ne sont pas pris en charge")
    # Le filtre : plus de huit fonctions.
    page.locator('[data-key="lp-filter"]').fill("text")
    expect(page.locator(".lib-fn")).to_have_count(2)          # get_text, text_len
    page.locator('[data-key="lp-filter"]').fill("")

    card(page, "add").locator('[data-key="lp-fn-add"]').check()
    expect(card(page, "add").locator(".lib-status.ok")).to_have_text("bloc")
    card(page, "get_text").locator('[data-key="lp-fn-get_text"]').check()
    expect(page.locator(".lib-count")).to_have_text(f"{total} dans l'en-tête, 2 cochées")
    expect(page.locator(".lib-found.ok")).to_have_text("Trouvée : libmesure.so")
    page.get_by_role("button", name="Explication : Trouvée : libmesure.so").click()
    expect(page.locator(".ask-bubble")).to_have_text("Elle est copiée à côté du programme à chaque compilation.")
    page.keyboard.press("Escape")
    expect(page.locator(".ask-bubble")).to_have_count(0)
    page.locator('[data-key="lp-fold-get_text"]').click()
    taille = page.locator('[data-key="lp-size-get_text-buf"]')
    expect(taille).to_have_value("bufferSize")                 # le paramètre qui suit, d'après son nom
    taille.fill("128")
    taille.press("Enter")
    expect(card(page, "get_text").locator('tr[data-param="bufferSize"] .lib-becomes')).to_have_text("entrée U32")
    # L'éditeur écrit la définition après les envois d'avant, l'un après l'autre : 300 ms d'attente fixe ne suffisaient pas
    # toujours (0.56, deux fois sur une machine lente) ; on relit jusqu'à la voir écrite.
    attendu = [{"name": "add"}, {"name": "get_text", "params": {"buf": {"size": "128"}}}]
    fin = time.time() + 15
    while time.time() < fin:
        try:
            if definition(srv, "Dll", "mesure")["functions"] == attendu:
                break
        except ValueError:                                      # lue pendant qu'elle s'écrit
            pass
        page.wait_for_timeout(100)
    assert definition(srv, "Dll", "mesure")["functions"] == attendu

    # L'arbre : la bibliothèque, ses deux fonctions.
    row = page.locator('.tree-row.library-row[data-library="mesure"]')
    expect(row.locator(".tree-count")).to_have_text("2")
    expect(page.locator('.tree-row.dll-fn-row[data-library="mesure"]')).to_have_count(2)

    open_vi(page, "Main", project="Dll")
    page.locator('#tree .tree-row.dll-fn-row[data-fn="add"]').drag_to(page.locator("#canvas"), target_position={"x": 420, "y": 200})
    expect(page.locator('.node[data-id="n1"]')).to_have_count(1)
    for k, (broche, valeur) in enumerate((("a", "40"), ("b", "2"))):
        pin(page, "n1", broche).click(button="right")
        choose(page, "Créer une constante")
        page.locator(f'.node[data-id="n{k + 2}"]').dblclick()
        page.locator(".inline-edit").fill(valeur)
        page.keyboard.press("Enter")
    pin(page, "n1", "result").click(button="right")
    choose(page, "Créer une sortie du VI", "somme")
    expect_no_error(page)
    save(page)
    assert [n["type"] for n in saved_vi(srv, "Dll", "Main")["diagram"]["nodes"]][0] == "dll.mesure.add"
    out = run(page)
    assert program_lines(out) == ["somme = 42"], out
    assert os.path.isfile(os.path.join(srv.workspace, "Dll", "build", "bin", "libmesure.so"))

    # Décochée : le bloc le dit, et dit quoi faire.
    page.locator('.tree-row.library-row[data-library="mesure"]').click()
    card(page, "add").locator('[data-key="lp-fn-add"]').uncheck()
    expect(page.locator(".lib-count")).to_have_text(f"{total} dans l'en-tête, 1 cochée")
    open_vi(page, "Main", project="Dll")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("La fonction « add » de la bibliothèque « mesure » n'est pas un bloc : cochez-la sur la page de la bibliothèque")


def test_une_bibliotheque_enregistree_pendant_qu_on_dessine(app):
    """Une bibliothèque qu'on vient de régler s'enregistre pendant qu'on est revenu au diagramme, et l'éditeur relit le projet :
    ce qu'on fait à cet instant continue. La valeur qu'on tape dans une constante, le bloc qu'on tire, celui qu'on a pris dans
    la palette et pas encore posé."""
    srv, page = app
    new_project(page, "Dll")
    new_library(page, "Dll", "mesure")
    open_vi(page, "Main", project="Dll")
    place(page, "Constante numérique", 420, 200)
    noeud = page.locator('.node[data-id="n1"]')
    expect(noeud).to_have_count(1)
    enregistree = lambda: page.evaluate("() => import('/js/store.js').then((m) => m.libraryChanged('Dll'))")     # noqa: E731
    noeud.dblclick()
    page.locator(".inline-edit").fill("42.5")
    enregistree()
    expect(page.locator(".inline-edit")).to_have_value("42.5")
    page.keyboard.press("Enter")
    expect(noeud).to_contain_text("42.5")

    avant = box_of(noeud)
    x, y = avant["x"] + avant["width"] / 2, avant["y"] + avant["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 40, steps=3)
    enregistree()
    page.mouse.move(x + 100, y + 80, steps=3)
    page.mouse.up()
    apres = box_of(noeud)
    assert (round(apres["x"] - avant["x"]), round(apres["y"] - avant["y"])) == (100, 80), (avant, apres)

    page.locator("#palette-search").fill("Constante numérique")
    page.locator(".pal-item", has_text="Constante numérique").first.click()
    enregistree()
    feuille = box_of(page.locator("#canvas"))
    page.mouse.click(feuille["x"] + 300, feuille["y"] + 100)
    expect(page.locator(".node")).to_have_count(2)
    expect_no_error(page)


def fiche_de_la_page(page, nom, projet, lignes):
    """La fiche d'une bibliothèque dont la page est ouverte : son nom, son projet, l'aide, et ces lignes, ce qu'elle compte et ce
    qui manque."""
    fiche = page.locator("#inspector")
    expect(fiche.locator(".insp-title")).to_have_text(nom)
    expect(fiche.locator(".insp-kind")).to_have_text(f"Bibliothèque du projet « {projet} »")
    expect(fiche.locator('.insp-links [data-help="bibliotheques"]')).to_be_visible()
    expect(fiche.locator(".insp-text, .insp-diag")).to_have_text(lignes)


def test_un_entete_qui_ne_se_lit_pas(app):
    """Saisi à la main : ce que la lecture n'a pas compris se dit sous l'en-tête, ligne par ligne, et le reste se lit. La fiche, à
    droite, compte les fonctions cochées ; l'en-tête perdu, elle le dit, et ce qu'il emporte."""
    srv, page = app
    new_project(page, "Entete")
    new_library(page, "Entete", "essai")
    fiche_de_la_page(page, "essai", "Entete", ["Aucune fonction cochée pour l'instant."])
    entete = page.locator('[data-key="lp-header"]')
    entete.fill("int bon(int a);\nint casse(int a,, int b);\nstruct point { int x; double y; };\nint deplacer(struct point* p, int dx);\n")
    page.locator('[data-key="lp-file-linux"]').click()          # quitter la zone : l'en-tête s'enregistre
    expect(page.locator(".lib-diags li.error")).to_have_count(1)
    expect(page.locator(".lib-diags li.error .lib-line")).to_have_text("ligne 2")
    expect(page.locator(".lib-fn")).to_have_count(2)
    card(page, "deplacer").locator('[data-key="lp-fn-deplacer"]').check()
    expect(card(page, "deplacer").locator(".lib-status.ok")).to_have_text("bloc")
    page.locator('[data-key="lp-fold-deplacer"]').click()
    expect(card(page, "deplacer").locator('tr[data-param="p"] .lib-becomes')).to_have_text("entrée et sortie Point")
    expect(page.locator(".lib-types")).to_contain_text("Point — cluster, 2 champs")
    essai_h = os.path.join(srv.workspace, "Entete", "dll", "essai.h")
    with open(essai_h, encoding="utf-8") as f:
        assert "int casse(int a,, int b);" in f.read()
    fiche_de_la_page(page, "essai", "Entete", ["1 fonction cochée."])
    os.remove(essai_h)
    page.evaluate("() => import('/js/store.js').then((m) => m.libraryChanged('Entete'))")
    fiche_de_la_page(page, "essai", "Entete", ["1 fonction cochée.", "Son en-tête manque.", "1 fonction cochée sans bloc."])


def test_la_famille_bibliotheques_et_ses_types(app):
    """DemoDll : la tuile « Bibliothèques » vient en dernier, un groupe par bibliothèque, ses blocs « Charger »,
    « Décharger », « chargée ? » et ses fonctions cochées ; la recherche les trouve. La page des types montre le cluster
    « Div_t » de « crt », sans le modifier ; son bouton mène à la page de la bibliothèque, dont le « ? » ouvre l'aide."""
    srv, page = app
    open_vi(page, "Main", project="DemoDll")
    activate(page, "DemoDll")
    open_pose(page, 900, 60)
    noms = page.locator(".pose .pose-tile-name").all_inner_texts()
    assert noms[-1] == "Bibliothèques" and noms.index("Bibliothèques") > noms.index("Erreurs"), noms   # après « Sous-VI », quand il y en a
    tile(page, "Bibliothèques").hover()
    expect(plate(page).locator(".pose-head")).to_have_text(["absente", "crt", "maths"])
    noms = plate(page).locator(".pose-name").all_inner_texts()
    for nom in ("Charger « crt »", "Décharger « crt »", "« crt » chargée ?", "strlen", "div", "frexp", "mesurer"):
        assert nom in noms, noms
    coupes = plate(page).locator(".pose-name").evaluate_all("(els) => els.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent)")
    assert coupes == [], coupes
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    for mot, bloc in (("strncpy", "strncpy"), ("dlopen", "Charger « maths »"), ("freelibrary", "Décharger « absente »")):
        page.locator("#palette-search").fill(mot)
        expect(page.locator(".pal-item", has_text=bloc).first).to_be_visible()
    page.locator("#palette-search").fill("")

    page.locator('.tree-row[data-project="DemoDll"]', has_text="Types").first.click()
    carte = page.locator(".type-card.library-card")
    expect(carte).to_have_count(1)
    expect(carte.locator(".lib-type-name")).to_have_text("Div_t")
    expect(carte).to_contain_text("struct de la bibliothèque « crt »")
    expect(carte.locator("input")).to_have_count(0)            # rien ne s'y modifie
    carte.locator("button", has_text="Page de la bibliothèque").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("DLL crt")
    fiche_de_la_page(page, "crt", "DemoDll", ["6 fonctions cochées."])
    page.locator(".page-title-line .help-q").click()
    fenetre = page.locator(".help-window")
    expect(fenetre.locator(".help-topic.active")).to_have_attribute("data-topic", "bibliotheques")
    for texte in ("« Ajouter », « Bibliothèque (DLL)… »", "Une case par fonction", "Erreur −14", "Pas encore"):
        expect(fenetre).to_contain_text(texte)
    page.keyboard.press("Escape")
    expect(fenetre).to_have_count(0)


def test_supprimer_une_bibliotheque(app):
    """Supprimée depuis l'arbre : sa page se ferme, ses fichiers vont dans la corbeille, et les blocs de ses fonctions le
    disent. Recréée sous le même nom, sa page repart de rien."""
    srv, page = app
    open_vi(page, "Main", project="DemoDll")
    activate(page, "DemoDll")
    page.locator('.tree-row.library-row[data-library="maths"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("DLL maths")
    page.locator('.tree-row.library-row[data-library="maths"]').click(button="right")
    page.locator(".menu-item", has_text="Supprimer…").click()
    page.locator(".dialog button", has_text="Supprimer").click()
    expect(page.locator('.tree-row.library-row[data-library="maths"]')).to_have_count(0)
    expect(page.locator(".tab .tab-name", has_text="DLL maths")).to_have_count(0)
    assert not os.path.exists(os.path.join(srv.workspace, "DemoDll", "dll", "maths.json"))
    open_vi(page, "Main", project="DemoDll")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg").first).to_contain_text("Le projet n'a pas de bibliothèque « maths » : ce bloc appelait l'une de ses fonctions.")
    new_library(page, "DemoDll", "maths")
    expect(page.locator(".lib-page")).to_contain_text("Aucune fonction dans l'en-tête pour l'instant")


def test_l_exemple_s_execute(app):
    """DemoDll, ouvert et exécuté depuis l'éditeur : la bibliothèque C du système, chargée, appelée, déchargée ; l'erreur
    −14 d'une bibliothèque absente, attrapée."""
    srv, page = app
    open_vi(page, "Main", project="DemoDll")
    activate(page, "DemoDll")
    expect_no_error(page)
    out = run(page)
    lignes = program_lines(out)
    valeurs = dict(l.split(" = ", 1) for l in lignes)
    assert list(valeurs) == ["chargée au départ", "chargée depuis", "strlen", "div(17, 5)", "strncpy(4)", "longueur du PATH", "wcslen", "atoi",
                             "pow(2, 10)", "sqrt(2)", "frexp", "erreur attrapée", "déchargée", "chargée à la fin"], out
    assert valeurs["chargée au départ"] == "false" and "libc.so" in valeurs["chargée depuis"]
    assert valeurs["strlen"] == "16" and valeurs["div(17, 5)"] == "{quot: 3, rem: 2}" and valeurs["strncpy(4)"] == "Fila"
    assert int(valeurs["longueur du PATH"]) > 0
    assert (valeurs["wcslen"], valeurs["atoi"], valeurs["pow(2, 10)"], valeurs["sqrt(2)"]) == ("5", "42", "1024", "1.4142135623731")
    assert valeurs["frexp"] == "48 = 0.75 × 2^6"
    assert valeurs["erreur attrapée"].startswith("-14 : la bibliothèque « absente » (libabsente.so) ne se charge pas : introuvable")
    assert (valeurs["déchargée"], valeurs["chargée à la fin"]) == ("true", "false")
