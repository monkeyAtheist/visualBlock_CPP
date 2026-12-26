"""Les membres de classe dans l'éditeur (0.47) : DemoStatiques s'exécute ; l'arbre dit une classe finale ou à instance
unique, une méthode de classe ou constante ; la fiche de « Propriétés de la classe », d'une méthode de classe et de
l'instance unique. Sur la carte d'une classe, la sorte d'un attribut et d'une méthode, les cases « Finale » et
« Instance unique » ; « Hérite de » ne propose plus une classe finale. « Propriétés », « Sur : la classe », perd son
objet. L'aide « Membres de classe ».

    python3 -m pytest tests/test_ui_statiques.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import activate, app, browser, place, run, unfold  # noqa: F401
from test_ui_classes import membre
from test_ui_clusters import ouvre_types
from test_ui_variables import count_requests, idle


def types_du_projet(srv):
    with open(os.path.join(srv.workspace, "DemoStatiques", "types.json"), encoding="utf-8") as f:
        return {t["name"]: t for t in json.load(f)["types"]}


def test_demo_statiques_dans_l_editeur(app):
    """DemoStatiques s'exécute depuis l'éditeur. L'arbre dit la classe finale, l'instance unique, la méthode de classe et la
    méthode constante ; les fiches de « Propriétés de la classe », de l'instance unique et de la méthode de classe."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoStatiques")
    unfold(page, "DemoStatiques")
    page.locator('.tree-row.vi[data-project="DemoStatiques"][data-vi="Main"]').first.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoStatiques / Main")
    out = run(page)
    for ligne in ("journal ouvert", "[3] mesure de 100 °C", "kelvins de -40 °C = 233.15", "mesures créées = 2", "conversions = 3", "même journal = true",
                  "journal fermé, lignes : 3", "Programme terminé (code 0)"):
        assert ligne in out, out
    classes = page.locator('#tree .tree-row.class-row[data-project="DemoStatiques"]')
    expect(classes.locator(".tree-tag")).to_have_text(["finale", "unique"])
    expect(page.locator('#tree .tree-row.member-row[data-vi="Convertisseur:vers_kelvin"] .tree-tag')).to_have_text("de classe")
    expect(page.locator('#tree .tree-row.member-row[data-vi="Mesure:kelvin"] .tree-tag')).to_have_text("constante")
    expect(page.locator('#tree .tree-row.class-row[data-cls="Journal"]')).to_have_attribute(
        "title", "Classe à instance unique « Journal » : Le journal du banc : une instance unique, que tout le programme partage. "
                 "Glissez-la sur un diagramme pour obtenir son instance.")
    # « Propriétés de la classe » : sans objet ; « Sur : la classe ».
    page.locator('.node[data-id="p1"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Propriétés de la classe")
    expect(page.locator('#inspector [data-key="objprop-on"]')).to_have_value("class")
    expect(page.locator('.node[data-id="p1"] .pin.in')).to_have_count(0)
    # L'instance unique, la méthode de classe.
    page.locator('.node[data-id="j2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Instance")
    page.locator('.node[data-id="m3"]').click()
    expect(page.locator('#inspector [data-key="class-method"]')).to_have_value("vers_kelvin")
    expect(page.locator('#inspector [data-key="class-method"] option:checked')).to_have_text("vers_kelvin (de classe)")
    expect(page.locator('.node[data-id="m3"] .pin.out')).to_have_count(1)   # kelvin, pas d'objet rendu
    # La fiche d'une méthode de classe : sa sorte, sa fonction C++.
    page.locator('#tree .tree-row.member-row[data-vi="Convertisseur:vers_kelvin"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "DemoStatiques / Convertisseur:vers_kelvin")
    expect(page.locator('#inspector [data-key="member-kind"]')).to_have_value("static")
    expect(page.locator('#inspector [data-key="member-virtual"]')).to_have_count(0)
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text("static void flt::Convertisseur::vers_kelvin(double celsius, double& kelvin)")
    page.locator('#tree .tree-row.member-row[data-vi="Mesure:kelvin"]').click()
    expect(page.locator('#inspector [data-key="vi-signature"]')).to_have_text("void flt::Mesure::kelvin(double& kelvin_out) const")


def test_sortes_sur_la_carte(app):
    """Sur la carte d'une classe : la sorte d'un attribut, d'une méthode ; « Finale », que « Hérite de » respecte. Posé de
    la palette, « Propriétés de la classe » n'a pas d'objet ; « Sur : un objet » le lui rend. L'aide."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoStatiques")
    unfold(page, "DemoStatiques")
    ouvre_types(page, "DemoStatiques")
    # La sorte d'un attribut : « celsius » devient de classe, puis redevient de l'objet.
    sorte = page.locator('#page [data-key="f-kind-t2-f1"]')
    expect(sorte).to_have_value("object")
    sorte.select_option("static")
    idle(page)
    assert types_du_projet(srv)["Mesure"]["fields"][0].get("static") is True
    expect(page.locator('#page .t-field[data-field="f1"] .t-faccess').first).to_contain_text("—")
    page.locator('#page [data-key="f-kind-t2-f1"]').select_option("object")
    idle(page)
    assert "static" not in types_du_projet(srv)["Mesure"]["fields"][0]
    # La sorte d'une méthode, dans sa colonne « Rôle ».
    role = page.locator('#page [data-key="m-kind-t3-écrire"]')
    expect(role).to_have_value("object")
    role.select_option("const")
    idle(page)
    assert membre(srv, "DemoStatiques", "Journal", "écrire")["const"] is True
    # « Finale » : « Hérite de » ne propose plus la classe.
    expect(page.locator('#page [data-key="t-base-t2"] option')).to_have_text(["aucune"])   # Convertisseur est finale, Journal unique
    page.locator('#page [data-key="t-final-t2"]').click()
    idle(page)
    assert types_du_projet(srv)["Mesure"].get("final") is True
    expect(page.locator('#page [data-key="t-final-t2"]')).to_be_checked()
    page.locator('#page [data-key="t-final-t1"]').click()   # Convertisseur ne l'est plus
    idle(page)
    expect(page.locator('#page [data-key="t-base-t2"] option')).to_have_text(["aucune", "Convertisseur"])
    # « Propriétés de la classe », posé de la palette dans Main : sans objet ; « Sur : un objet » le lui rend.
    page.locator('.tree-row.vi[data-project="DemoStatiques"][data-vi="Main"]').first.click()
    idle(page)
    avant = page.locator(".node").count()
    place(page, "Propriétés de la classe", 120, 300)
    expect(page.locator(".node")).to_have_count(avant + 1)
    noeud = page.locator(".node.selected")
    expect(noeud).to_contain_text("Propriétés de la classe")
    expect(noeud.locator(".pin.in")).to_have_count(0)
    page.locator('#inspector [data-key="objprop-on"]').select_option("object")
    expect(page.locator(".node.selected .pin.in")).to_have_count(1)
    # L'aide.
    ouvre_types(page, "DemoStatiques")
    page.locator('#inspector .insp-links [data-help="statiques"]').click()
    expect(page.locator(".help-window .help-title")).to_have_text("Membres de classe")
    page.keyboard.press("Escape")
