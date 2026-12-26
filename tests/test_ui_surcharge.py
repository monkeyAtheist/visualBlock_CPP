"""La surcharge dans l'éditeur (0.45) : l'arbre, les onglets et la palette montrent une surcharge par le nom de sa fonction et
ses entrées ; « Surcharge » dans la fiche d'un appel, et dans le menu du nœud, change la surcharge qu'il exécute, les fils
suivant les broches ; « Constructeur » choisit celui qu'exécute « Instancier » ; « Ajouter une surcharge » dans l'arbre, ⊕
sur la carte d'une classe ; l'aide « Surcharge ».

    python3 -m pytest tests/test_ui_surcharge.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import activate, app, browser, run, unfold  # noqa: F401
from test_ui_classes import membre
from test_ui_clusters import ouvre_types
from test_ui_variables import count_requests, idle


def vi_du_projet(srv, nom):
    with open(os.path.join(srv.workspace, "DemoSurcharge", nom + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def fils_de(data, nid):
    return sorted((w["from"][1] if w["from"][0] == nid else w["to"][1]) for w in data["diagram"]["wires"] if nid in (w["from"][0], w["to"][0]))


def ouvre(page, vi):
    page.locator(f'.tree-row.vi[data-project="DemoSurcharge"][data-vi="{vi}"]').first.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", f"DemoSurcharge / {vi}")
    page.wait_for_timeout(250)


def enregistre(page):
    page.keyboard.press("Control+s")
    idle(page)


def test_demo_surcharge_dans_l_editeur(app):
    """DemoSurcharge s'exécute depuis l'éditeur. Ses surcharges se montrent par le nom de leur fonction et leurs entrées,
    avec leurs types quand leurs noms ne suffisent pas ; un appel change de surcharge par sa fiche ou par son menu, et ses
    fils suivent ; « Instancier » change de constructeur."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoSurcharge")
    unfold(page, "DemoSurcharge")
    ouvre(page, "Main")
    out = run(page)
    for ligne in ("V1 démarrage", "V1 2.5", "V1 code 42", "banc [mesures] série 0.5 ; 1 ; 1.5", "banc [mesures] 3.25", "lignes V1 = 3",
                  "moyenne de deux = 5.5", "lignes banc = 2", "Programme terminé (code 0)"):
        assert ligne in out, out
    # L'arbre : le nom de la fonction, puis les entrées.
    vis = page.locator('#tree .tree-row.vi[data-project="DemoSurcharge"][data-vi^="Moyenne"] .tree-name')
    expect(vis).to_have_text(["Moyenne ([DBL])", "Moyenne (a, b)", "Moyenne ([I32])"])
    expect(page.locator('#tree .tree-row.member-row[data-project="DemoSurcharge"][data-vi^="Journal:"] .tree-name')).to_have_text(
        ["Constructeur ()", "Constructeur (nom)", "écrire (message)", "écrire (valeur)", "écrire (code)"])
    expect(page.locator('#tree .tree-row.vi[data-vi="Moyenne (2)"] .tree-sig')).to_have_text(" (a, b)")
    # Le nœud d'un appel porte le nom de la fonction ; sa fiche, la surcharge qu'il exécute.
    expect(page.locator('.node[data-id="s2"]')).to_contain_text("Moyenne")
    page.locator('.node[data-id="s1"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Moyenne")
    choix = page.locator('#inspector [data-key="subvi-overload"]')
    expect(choix).to_have_value("Moyenne")
    expect(choix.locator("option")).to_have_text(["Moyenne ([DBL])", "Moyenne (a, b)", "Moyenne ([I32])"])
    choix.select_option("Moyenne (3)")
    idle(page)
    enregistre(page)
    main = vi_du_projet(srv, "Main")
    assert next(n for n in main["diagram"]["nodes"] if n["id"] == "s1")["props"]["vi"] == "Moyenne (3)"
    assert fils_de(main, "s1") == ["v1", "v2", "v2"]   # « valeurs » et « moyenne » gardent leurs fils
    # Le menu du nœud : « Surcharge ».
    page.locator('.node[data-id="s1"]').click(button="right")
    page.locator(".menu-item", has_text="Surcharge").hover()
    page.locator(".menu.sub .menu-item", has_text="Moyenne ([DBL])").click()
    idle(page)
    expect(choix).to_have_value("Moyenne")
    # « Méthode » : la fonction, puis sa surcharge ; les fils suivent la broche de même rang.
    page.locator('.node[data-id="i2"]').click()
    expect(page.locator('#inspector [data-key="class-method"]')).to_have_value("écrire")
    surcharge = page.locator('#inspector [data-key="class-overload"]')
    expect(surcharge).to_have_value("écrire (2)")
    expect(surcharge.locator("option")).to_have_text(["écrire (message)", "écrire (valeur)", "écrire (code)"])
    surcharge.select_option("écrire (3)")
    idle(page)
    # « Instancier » : le constructeur ; « Constructeur () » n'a pas l'entrée « nom », dont le fil tombe.
    page.locator('.node[data-id="n1"]').click()
    ctor = page.locator('#inspector [data-key="class-ctor"]')
    expect(ctor).to_have_value("Constructeur (2)")
    expect(ctor.locator("option")).to_have_text(["Constructeur ()", "Constructeur (nom)"])
    ctor.select_option("Constructeur")
    idle(page)
    enregistre(page)
    main = vi_du_projet(srv, "Main")
    assert next(n for n in main["diagram"]["nodes"] if n["id"] == "i2")["props"]["method"] == "écrire (3)"
    assert next(n for n in main["diagram"]["nodes"] if n["id"] == "n1")["props"]["ctor"] == "Constructeur"
    assert fils_de(main, "n1") == ["out"] and main["format"] == 31
    out = run(page)
    assert "banc démarrage" in out and "banc code 2" in out, out   # écrire (3) reçoit la moyenne, 2.5, arrondie à 2


def test_ajouter_des_surcharges(app):
    """« Ajouter une surcharge » sur un VI de l'arbre, ⊕ sur la carte d'une classe : une copie, ouverte aussitôt, de même
    nom de fonction ; l'onglet le dit. L'aide « Surcharge » s'ouvre de la page des types."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoSurcharge")
    unfold(page, "DemoSurcharge")
    page.locator('.tree-row.vi[data-project="DemoSurcharge"][data-vi="Moyenne (2)"]').click(button="right")
    page.locator(".menu-item", has_text="Ajouter une surcharge").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoSurcharge / Moyenne (4)")
    expect(page.locator(".tab.active .tab-name")).to_have_text("Moyenne (DBL, DBL)")   # mêmes noms que « Moyenne (2) » : les types
    assert vi_du_projet(srv, "Moyenne (4)")["overload"] == "Moyenne"
    expect(page.locator('#tree .tree-row.vi[data-vi="Moyenne (4)"] .dot-error')).to_have_count(1)   # mêmes entrées
    # ⊕ sur la carte de « Journal », devant « écrire (valeur) » ; puis un autre constructeur.
    ouvre_types(page, "DemoSurcharge")
    page.locator('#page [data-key="m-overload-t1-écrire (2)"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoSurcharge / Journal:écrire (5)")
    expect(page.locator(".tab.active .tab-class")).to_have_text("Journal")
    assert membre(srv, "DemoSurcharge", "Journal", "écrire (5)")["overload"] == "écrire"
    ouvre_types(page, "DemoSurcharge")
    expect(page.locator('#page [data-key="t-add-ctor-t1"]')).to_be_enabled()
    page.locator('#page [data-key="t-add-ctor-t1"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoSurcharge / Journal:Constructeur (3)")
    assert membre(srv, "DemoSurcharge", "Journal", "Constructeur (3)")["role"] == "constructor"
    ouvre_types(page, "DemoSurcharge")
    page.locator('#inspector .insp-links [data-help="surcharge"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text("Surcharge")
    page.keyboard.press("Escape")
