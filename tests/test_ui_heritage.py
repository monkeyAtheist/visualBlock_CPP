"""L'héritage dans l'éditeur (0.44) : sur la page « Types », la classe de base, les interfaces, la portée protégée, la
colonne « Virtuelle », « Redéfinir ▾ », l'étiquette « abstraite » ; l'exemple DemoHeritage, son arbre, la fiche d'un
membre et « Méthode parente ». Et l'aide : la fenêtre, ses sujets, sa recherche, les « ? » des vues.

    python3 -m pytest tests/test_ui_heritage.py
"""
import json
import os

from playwright.sync_api import expect

from test_ui import activate, app, browser, new_project, open_vi, run, unfold  # noqa: F401
from test_ui_classes import membre, ouvre_membre
from test_ui_clusters import ouvre_types, saisit, types_du_projet
from test_ui_variables import count_requests, idle


def ajoute(page, quoi):
    """« Ajouter un type ▾ », puis l'une de ses entrées : t-add, t-add-enum, t-add-class, t-add-interface."""
    page.locator('#page [data-key="t-add-menu"]').click()
    page.locator(f'.menu [data-key="{quoi}"]').click()


def methode(page, tid, nom, project):
    """Une méthode ajoutée sur la carte : elle s'ouvre dans son onglet ; on revient à la page des types."""
    page.locator(f'#page [data-key="t-add-method-{tid}"]').click()
    page.locator(".dialog input").fill(nom)
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(nom)
    ouvre_types(page, project)


def test_heritage_sur_la_page_des_types(app):
    """Une interface et sa méthode ; une classe et son attribut protégé, sa méthode virtuelle pure, qui la rend abstraite ;
    une classe qui en hérite et implémente l'interface, abstraite tant qu'elle ne redéfinit pas les deux méthodes, ce que
    « Redéfinir ▾ » fait. La liste « Hérite de » ne propose ni une interface, ni une classe qui en dériverait ; une classe
    dont une autre hérite ne se supprime pas."""
    srv, page = app
    count_requests(page)
    new_project(page, "Banc")
    ouvre_types(page, "Banc")
    ajoute(page, "t-add-interface")
    saisit(page, "t-name-t1", "réglable")
    carte = page.locator('#page .type-card[data-type="t1"]')
    expect(carte).to_have_attribute("data-kind", "interface")
    expect(carte.locator(".type-tag")).to_have_text("interface")
    expect(carte.locator(".type-inherit")).to_have_count(0)   # ni base, ni attribut
    methode(page, "t1", "régler", "Banc")
    expect(carte.locator(".class-members th")).to_have_text(["Méthode", "Description", "Actions"])

    ajoute(page, "t-add-class")
    saisit(page, "t-name-t2", "appareil")
    page.locator('#page [data-key="t-add-field-t2"]').click()
    saisit(page, "f-name-t2-f1", "nom")
    page.locator('#page [data-key="f-type-t2-f1"]').select_option("string")
    idle(page)
    page.locator('#page [data-key="f-scope-t2-f1"]').select_option("protected")
    idle(page)
    methode(page, "t2", "mesurer", "Banc")
    page.locator('#page [data-key="m-virtual-t2-mesurer"]').select_option("pure")
    idle(page)
    assert membre(srv, "Banc", "Appareil", "mesurer").get("pure") is True
    expect(page.locator('#page [data-key="t-abstract-t2"]')).to_have_text("abstraite")
    page.locator('#page [data-key="m-access-t2-mesurer"]').select_option("protected")
    idle(page)
    assert membre(srv, "Banc", "Appareil", "mesurer").get("access") == "protected"

    ajoute(page, "t-add-class")
    saisit(page, "t-name-t3", "sonde")
    page.locator('#page [data-key="t-base-t3"]').select_option("Appareil")
    idle(page)
    page.locator('#page [data-key="t-iface-add-t3"]').click()
    page.locator('.menu [data-key="t-iface-t3-Réglable"]').click()
    idle(page)
    assert types_du_projet(srv, "Banc")[2] == {"id": "t3", "kind": "class", "name": "Sonde", "base": "Appareil", "interfaces": ["Réglable"], "fields": []}
    with open(os.path.join(srv.workspace, "Banc", "types.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 2
    expect(page.locator('#page [data-key="t-inherited-fields-t3"]')).to_contain_text("nom")
    expect(page.locator('#page [data-key="t-inherited-methods-t3"]')).to_contain_text("mesurer")
    expect(page.locator('#page [data-key="t-abstract-t3"]')).to_have_attribute("title", "Abstraite : « mesurer », « régler » restent virtuelles pures ; « Instancier » la refuse")
    # La base d'« Appareil » ne peut être ni « Sonde », qui en hérite, ni l'interface.
    assert page.locator('#page [data-key="t-base-t2"] option').all_inner_texts() == ["aucune"]
    assert page.locator('#page [data-key="t-base-t3"] option').all_inner_texts() == ["aucune", "Appareil"]

    # « Redéfinir ▾ » : les deux méthodes ; chacune s'ouvre, créée aux mêmes entrées et sorties.
    page.locator('#page [data-key="t-redefine-t3"]').click()
    expect(page.locator(".menu .menu-item")).to_have_count(2)
    page.locator('.menu [data-key="t-redefine-t3-mesurer"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("mesurer")
    expect(page.locator(".tab.active .tab-class")).to_have_text("Sonde")
    cree = membre(srv, "Banc", "Sonde", "mesurer")
    assert cree["format"] == 30 and cree.get("access") == "protected" and cree["diagram"]["nodes"] == []   # pure : pas de « Méthode parente »
    ouvre_types(page, "Banc")
    page.locator('#page [data-key="t-redefine-t3"]').click()
    page.locator('.menu [data-key="t-redefine-t3-régler"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("régler")
    ouvre_types(page, "Banc")
    idle(page)
    expect(page.locator('#page [data-key="t-abstract-t3"]')).to_have_count(0)
    expect(page.locator('#page [data-key="t-redefine-t3"]')).to_have_count(0)   # plus rien à redéfinir
    expect(page.locator('#page .type-card[data-type="t3"] tr.t-member[data-member="mesurer"] .t-mvirtual')).to_have_text("redéfinit Appareil")
    # L'arbre : l'interface, losange creux ; les étiquettes des méthodes.
    expect(page.locator('#tree .tree-row.interface-row[data-project="Banc"] .class-icon')).to_have_text("◇")
    expect(page.locator('#tree .tree-row.member-row[data-project="Banc"][data-vi="Appareil:mesurer"] .tree-tag')).to_have_text(["protégée", "pure"])
    # « Appareil » a une classe dérivée : elle ne se supprime pas.
    page.locator('#page [data-key="t-delete-t2"]').click()
    expect(page.locator(".toast.error")).to_contain_text("Le type « Appareil » est encore employé par la classe « Sonde », qui en hérite.")
    # Retirer l'interface : l'étiquette disparaît.
    page.locator('#page [data-key="t-iface-del-t3-Réglable"]').click()
    idle(page)
    assert "interfaces" not in types_du_projet(srv, "Banc")[2]
    expect(page.locator('#page .type-card[data-type="t3"] .iface-chip')).to_have_count(0)


def test_demo_heritage_dans_l_editeur(app):
    """DemoHeritage s'exécute depuis l'éditeur. La fiche d'un membre dit sa portée et sa virtualité, ou ce qu'il redéfinit ;
    « Méthode parente » a son glyphe, et le « ? » de sa fiche ouvre l'aide à l'héritage."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoHeritage")
    open_vi(page, "Main", project="DemoHeritage")
    out = run(page)
    for ligne in ("instrument TC1", "instrument V1 (voltmètre, étalonnable)", "Instrument V1 rangé après 2 relevés",
                  "Thermocouple débranché", "V1 = 3", "V1 réglé = 3.25", "TC1 = 19.6", "Programme terminé (code 0)"):
        assert ligne in out, out
    unfold(page, "DemoHeritage")
    ouvre_membre(page, "DemoHeritage", "Instrument", "mesurer")
    expect(page.locator('#inspector [data-key="member-access"]')).to_have_value("protected")
    expect(page.locator('#inspector [data-key="member-virtual"]')).to_have_value("pure")
    expect(page.locator('#inspector [data-key="member-pure"]')).to_be_visible()
    ouvre_membre(page, "DemoHeritage", "Voltmètre", "décrire")
    expect(page.locator('#inspector [data-key="member-override"]')).to_have_text("Redéfinit « décrire » de « Instrument » : elle est virtuelle.")
    expect(page.locator('#inspector [data-key="member-virtual"]')).to_have_count(0)
    noeud = page.locator('.node[data-id="p1"]')
    expect(noeud).to_contain_text("↑")
    noeud.click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Méthode parente")
    page.locator('#inspector .insp-title-line .help-q').click()
    expect(page.locator(".help-window .help-title")).to_have_text("Héritage et interfaces")
    expect(page.locator('.help-window .help-topic.active')).to_have_attribute("data-topic", "heritage")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    # La fiche d'une méthode virtuelle de la base : « Virtuelle » se change là aussi.
    ouvre_membre(page, "DemoHeritage", "Instrument", "décrire")
    expect(page.locator('#inspector [data-key="member-virtual"]')).to_have_value("virtual")
    assert membre(srv, "DemoHeritage", "Instrument", "décrire")["virtual"] is True


def test_aide_et_points_d_interrogation(app):
    """La page des types n'a plus de paragraphes d'explication : un « ? » à côté de son titre ouvre l'aide au bon sujet.
    La fenêtre d'aide a ses sujets par groupe, une recherche sans accents ni casse, et se ferme par Échap ou « Fermer »."""
    srv, page = app
    count_requests(page)
    new_project(page, "Aide")
    ouvre_types(page, "Aide")
    expect(page.locator("#page p")).to_have_text(["Projet « Aide »", "Aucun type pour l'instant."])   # rien d'autre à lire
    page.locator('#page .page-title-line .help-q').click()
    fenetre = page.locator(".help-window")
    expect(fenetre.locator(".help-title")).to_have_text("La page « Types »")
    expect(fenetre.locator(".help-group-title")).to_have_text(["Prise en main", "Diagramme", "Données", "Communication", "Code C/C++", "Projet"])
    assert fenetre.locator(".help-topic").count() == 59
    fenetre.locator('[data-key="help-search"]').fill("VIRTUELLE pure")   # chaque mot, sans accents ni casse, dans un même paragraphe ou une même ligne
    expect(fenetre.locator(".help-title").first).to_contain_text("Recherche :")
    expect(fenetre.locator(".help-found-title", has_text="Héritage et interfaces")).to_have_count(1)
    fenetre.locator(".help-found-title", has_text="Héritage et interfaces").click()
    expect(fenetre.locator(".help-title")).to_have_text("Héritage et interfaces")
    fenetre.locator('[data-key="help-search"]').fill("zzz introuvable")
    expect(fenetre.locator(".help-title")).to_have_text("Rien ne correspond à cette recherche.")
    fenetre.locator('[data-key="help-close"]').click()
    expect(page.locator(".help-window")).to_have_count(0)
