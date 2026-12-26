"""Énumérations dans l'éditeur (0.39) : leur carte dans la page « Types » du projet, la constante et son chevron,
la condition qui prend un cas par valeur, « Vers l'énumération », les variables, les valeurs renommées ou
retirées, l'exemple DemoTrames.

    python3 -m pytest tests/test_ui_enumerations.py
"""
import json
import os

from playwright.sync_api import expect

from test_core import node, wire as fil
from test_structures import struct
from test_ui import activate, app, browser, center, choose, new_project, open_vi, pin, place, run, saved_vi, wire  # noqa: F401
from test_ui_clusters import ouvre_types, saisit, types_du_projet
from test_ui_execution import select_structure, shown_frame
from test_ui_extraction import output, prepared
from test_ui_structures import drag, expect_no_error, save, spot
from test_ui_variables import count_requests, idle
from test_variables import const, show

ETAT = {"id": "t1", "kind": "enum", "name": "État", "values": [
    {"id": "v1", "name": "Arrêt", "value": 0}, {"id": "v2", "name": "Marche", "value": 1}, {"id": "v3", "name": "Défaut", "value": 5}]}


def cree_enumeration(page, tid, nom, valeurs):
    """Ajoute une énumération par le bouton de la page, la nomme, puis lui donne ses valeurs : (nom, entier ou None)."""
    page.locator('#page [data-key="t-add-menu"]').click()   # « Ajouter un type ▾ » (0.44)
    page.locator('.menu [data-key="t-add-enum"]').click()
    expect(page.locator(f'#page [data-key="t-name-{tid}"]')).to_be_focused()
    saisit(page, f"t-name-{tid}", nom)
    for k, (valeur, entier) in enumerate(valeurs, start=1):
        if k > 2:
            page.locator(f'#page [data-key="t-add-value-{tid}"]').click()
            expect(page.locator(f'#page [data-key="v-name-{tid}-v{k}"]')).to_be_focused()
        saisit(page, f"v-name-{tid}-v{k}", valeur)
        if entier is not None:
            saisit(page, f"v-value-{tid}-v{k}", str(entier))


def avec_types(srv, page, name, vis, types):
    """Un projet préparé (voir prepared), avec ses types."""
    os.makedirs(os.path.join(srv.workspace, name), exist_ok=True)
    with open(os.path.join(srv.workspace, name, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "types": types}, f, ensure_ascii=False)
    prepared(srv, page, name, vis)


def test_la_carte_d_une_enumeration(app):
    """Une énumération se crée sur la page des types, avec deux valeurs ; on la nomme, on nomme ses valeurs, on en
    ajoute, on change leur entier. Tout part aussitôt vers types.json. Les fautes sont dites, et rien ne change."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_enumeration(page, "t1", "état", [("Arrêt", None), ("Marche", None), ("Défaut", 5)])
    saisit(page, "v-desc-t1-v2", "le banc mesure")
    saisit(page, "t-desc-t1", "l'état du banc")
    assert types_du_projet(srv, "Essai") == [{"id": "t1", "kind": "enum", "name": "État", "description": "l'état du banc", "values": [
        {"id": "v1", "name": "Arrêt", "value": 0}, {"id": "v2", "name": "Marche", "value": 1, "description": "le banc mesure"},
        {"id": "v3", "name": "Défaut", "value": 5}]}]
    # La carte dit le nom C++ de l'énumération, et celui d'une valeur quand il diffère de son nom.
    carte = page.locator('#page .type-card[data-type="t1"]')
    expect(carte).to_have_class("type-card enum-card")
    expect(carte.locator(".type-head .g-ident")).to_have_text("flt::Etat")
    expect(carte.locator('tr[data-value="v1"] .g-ident')).to_have_text("Arret")
    expect(carte.locator('tr[data-value="v2"] .g-ident')).to_have_count(0)
    expect(page.locator('#tree .tree-row[data-project="Essai"][data-page="types"] .tree-count')).to_have_text("1")
    expect(page.locator("#inspector")).to_contain_text("1 énumération, 3 valeurs.")

    # Une valeur de plus prend l'entier qui suit celui de la dernière.
    page.locator('#page [data-key="t-add-value-t1"]').click()
    idle(page)
    assert types_du_projet(srv, "Essai")[0]["values"][3] == {"id": "v4", "name": "valeur 4", "value": 6}
    # Les noms et les entiers : refusés avec leur raison, la page reprend ce qui est enregistré.
    saisit(page, "v-name-t1-v4", "Marche")
    expect(page.locator(".toast").last).to_contain_text("L'énumération « État » a déjà une valeur « Marche ».")
    expect(page.locator('#page [data-key="v-name-t1-v4"]')).to_have_value("valeur 4")
    saisit(page, "v-value-t1-v4", "5")
    expect(page.locator(".toast").last).to_contain_text("« Défaut » vaut déjà 5 : chaque valeur a son entier.")
    saisit(page, "v-value-t1-v4", "1,5")
    expect(page.locator(".toast").last).to_contain_text("« 1,5 » n'est pas un entier de 32 bits.")
    expect(page.locator('#page [data-key="v-value-t1-v4"]')).to_have_value("6")
    saisit(page, "v-value-t1-v4", "0x10")                       # un entier se saisit aussi en hexadécimal
    saisit(page, "v-name-t1-v4", "Remise à zéro")
    assert types_du_projet(srv, "Essai")[0]["values"][3] == {"id": "v4", "name": "Remise à zéro", "value": 16}
    expect(carte.locator('tr[data-value="v4"] .g-ident')).to_have_text("Remise_a_zero")

    # L'ordre des valeurs, leur retrait ; la dernière valeur d'une énumération reste.
    page.locator('#page [data-key="v-up-t1-v4"]').click()
    idle(page)
    assert [v["name"] for v in types_du_projet(srv, "Essai")[0]["values"]] == ["Arrêt", "Marche", "Remise à zéro", "Défaut"]
    page.locator('#page [data-key="v-delete-t1-v4"]').click()
    idle(page)
    assert [v["id"] for v in types_du_projet(srv, "Essai")[0]["values"]] == ["v1", "v2", "v3"]

    # Le code : un enum class, son texte et sa recherche.
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#dock")).to_contain_text("enum class Etat : int32_t {")
    expect(page.locator("#dock")).to_contain_text("std::string to_string(Etat v);")

    # Un cluster à côté : un de ses champs peut être de cette énumération, sa valeur initiale se choisit par son nom.
    page.locator('#page [data-key="t-add-menu"]').click()   # « Ajouter un type ▾ » (0.44)
    page.locator('.menu [data-key="t-add"]').click()
    expect(page.locator('#page [data-key="t-name-t2"]')).to_be_focused()
    saisit(page, "t-name-t2", "Voie")
    page.locator('#page [data-key="f-type-t2-f1"]').select_option("État")
    idle(page)
    expect(page.locator('#page [data-key="f-default-t2-f1"] option')).to_have_text(["Arrêt", "Marche", "Défaut"])
    page.locator('#page [data-key="f-default-t2-f1"]').select_option("v3")
    idle(page)
    assert types_du_projet(srv, "Essai")[1]["fields"] == [{"id": "f1", "name": "champ 1", "type": "État", "default": "v3"}]
    expect(page.locator("#inspector")).to_contain_text("2 types : 1 cluster, 1 champ ; 1 énumération, 3 valeurs.")
    # Encore employée par ce champ, l'énumération ne se retire pas.
    page.locator('#page [data-key="t-delete-t1"]').click()
    expect(page.locator(".toast").last).to_contain_text("Le type « État » est encore employé par le champ « champ 1 » du type « Voie ».")
    # L'arborescence propose les sortes de types : cluster, énumération, classe (0.41), interface (0.44).
    page.locator('#tree .tree-row[data-project="Essai"][data-page="types"]').click(button="right")
    assert page.locator(".menu-item").all_inner_texts() == ["Ouvrir", "Ajouter un cluster", "Ajouter une énumération", "Ajouter une classe",
                                                            "Ajouter une interface"]
    page.keyboard.press("Escape")


def test_constante_condition_et_affichage(app):
    """La constante d'une énumération se prend dans la palette et montre un nom ; son chevron en ouvre la liste.
    Câblée sur le sélecteur d'une condition, elle lui donne un cas par valeur : les deux premiers d'abord, les
    autres par « Un cas par valeur ». « Afficher » écrit le nom."""
    srv, page = app
    count_requests(page)
    new_project(page, "Essai")
    ouvre_types(page, "Essai")
    cree_enumeration(page, "t1", "État", [("Arrêt", None), ("Marche", None), ("Défaut", 5)])
    open_vi(page, "Main", project="Essai")

    place(page, "Constante État", 120, 140)            # n1
    place(page, "Afficher", 420, 60)                   # n2
    noeud = page.locator('.node[data-id="n1"]')
    expect(noeud.locator(".nt-value")).to_have_text("Arrêt")
    expect(noeud.locator(".value-pick")).to_have_count(1)
    wire(page, ("n1", "out"), ("n2", "x"))
    expect(page.locator(".wire.t-enum")).to_have_count(1)
    # Le chevron : les noms de l'énumération.
    noeud.locator(".value-pick").click()
    expect(page.locator(".value-picker")).to_have_count(1)
    assert page.locator(".value-picker .menu-item .var-name").all_inner_texts() == ["Arrêt", "Marche", "Défaut"]
    page.locator(".value-picker .menu-item", has_text="Défaut").click()
    expect(noeud.locator(".nt-value")).to_have_text("Défaut")
    # La fiche : l'énumération, la valeur, ce qu'elle vaut.
    noeud.click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Constante d'énumération")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Énumération « État »")
    expect(page.locator("#inspector")).to_contain_text("Vaut 5.")
    page.locator('#inspector [data-key="value"]').select_option("v2")
    expect(noeud.locator(".nt-value")).to_have_text("Marche")
    assert output(page) == ["Marche"]

    # Une condition : la constante câblée sur son sélecteur en fait une condition sur l'énumération.
    place(page, "Condition", 420, 160)                 # n3
    drag(page, spot(page, "n1", "out"), spot(page, "n3", "sel"))
    expect(shown_frame(page, "n3")).to_have_text("Arrêt")
    select_structure(page, "n3")
    expect(page.locator('#inspector [data-key="case-kind"]')).to_have_value("enum:État")
    expect(page.locator('#inspector [data-key="case-values"]')).to_have_value("Arrêt")
    # Trois valeurs, deux cas : le second est le cas par défaut, et « Défaut » n'a pas encore le sien.
    page.locator('.node[data-id="n3"] .frame-switch').click()
    expect(shown_frame(page, "n3")).to_have_text("Marche, défaut")
    expect(page.locator('#inspector [data-key="case-default"]')).to_be_checked()
    page.locator('#inspector [data-key="case-all"]').click()
    expect(page.locator('#inspector [data-key="case-all"]')).to_be_disabled()
    expect(shown_frame(page, "n3")).to_have_text("Défaut")
    # Chaque valeur a son cas : le cas par défaut n'est plus obligé.
    page.locator('#inspector [data-key="shown"]').select_option("1")
    page.locator('#inspector [data-key="case-default"]').uncheck()
    expect(shown_frame(page, "n3")).to_have_text("Marche")
    expect_no_error(page)
    # Chaque cas affiche un texte.
    for k, texte in enumerate(("à l'arrêt", "en marche", "en défaut")):
        select_structure(page, "n3")
        page.locator('#inspector [data-key="shown"]').select_option(str(k))
        place(page, "Constante chaîne", 460, 210)
        place(page, "Afficher", 580, 200)
        a, b = f"n{4 + 2 * k}", f"n{5 + 2 * k}"
        page.locator(f'.node[data-id="{a}"]').dblclick()
        page.locator(".inline-edit").fill(texte)
        page.keyboard.press("Enter")
        wire(page, (a, "out"), (b, "x"))
    assert output(page) == ["Marche", "en marche"]
    noeud.locator(".value-pick").click()
    page.locator(".value-picker .menu-item", has_text="Défaut").click()
    assert output(page) == ["Défaut", "en défaut"]

    save(page)
    vi = saved_vi(srv, "Essai", "Main")
    assert vi["format"] == 26
    noeuds = {n["id"]: n for n in vi["diagram"]["nodes"]}
    assert noeuds["n1"]["type"] == "enum" and noeuds["n1"]["props"] == {"type": "État", "value": "v3"}
    assert noeuds["n3"]["props"]["selector"] == "enum" and noeuds["n3"]["props"]["type"] == "État"
    assert [(f.get("values"), f.get("default", False)) for f in noeuds["n3"]["frames"]] == [(["v1"], False), (["v2"], False), (["v3"], False)]

    # Les valeurs d'un cas se saisissent par leur nom ; une valeur donnée à un cas quitte celui qui l'avait.
    select_structure(page, "n3")
    page.locator('#inspector [data-key="shown"]').select_option("0")
    champ = page.locator('#inspector [data-key="case-values"]')
    champ.fill("Arrêt, Panne")
    champ.press("Tab")
    expect(page.locator(".toast").last).to_contain_text("« Panne » n'est pas une valeur de l'énumération « État » (Arrêt, Marche, Défaut).")
    champ = page.locator('#inspector [data-key="case-values"]')
    champ.fill("Arrêt, Défaut")
    champ.press("Tab")
    expect(page.locator(".toast").last).to_contain_text("« Défaut » menait à un autre cas")
    expect(shown_frame(page, "n3")).to_have_text("Arrêt, Défaut")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#dock .diag.error").first).to_contain_text("Le cas n° 3 de la condition n'a aucune valeur.")


def test_vers_l_enumeration_variables_et_valeurs_qui_changent(app):
    """« Vers l'énumération » convertit un entier ; une variable est d'une énumération et sa valeur initiale se
    choisit par son nom ; une entrée qui attend une énumération crée sa constante. Renommer une valeur ne défait
    rien ; la retirer est signalé là où elle sert."""
    srv, page = app
    count_requests(page)
    vis = {"Main": ([const("n1", "i32", 5, 80, 140), node("n2", "toenum", 240, 120, type="État"), show("n3", 480, 120), show("n4", 480, 200)],
                    [fil(1, ("n1", "out"), ("n2", "x")), fil(2, ("n2", "out"), ("n3", "x")), fil(3, ("n2", "found"), ("n4", "x"))])}
    avec_types(srv, page, "Essai", vis, [ETAT])
    count_requests(page)
    expect(page.locator('.node[data-id="n2"] .nt-title')).to_have_text("Vers État")
    assert output(page) == ["Défaut", "true"]
    page.locator('.node[data-id="n2"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Vers l'énumération")
    expect(page.locator('#inspector [data-key="enum-values"]')).to_have_text("Valeurs : Arrêt = 0, Marche = 1, Défaut = 5.")
    # « à défaut » attend une énumération : son menu crée la constante, la liste ouverte.
    page.mouse.click(*center(pin(page, "n2", "fallback")), button="right")
    choose(page, "Créer une constante")
    expect(page.locator(".value-picker")).to_have_count(1)
    page.locator(".value-picker .menu-item", has_text="Marche").click()
    expect(page.locator('.node[data-id="n5"] .nt-value')).to_have_text("Marche")
    page.locator('.node[data-id="n1"]').dblclick()
    page.locator(".inline-edit").fill("7")
    page.keyboard.press("Enter")
    assert output(page) == ["Marche", "false"]

    # Une variable de ce type : sa valeur initiale est l'un des noms.
    pin(page, "n2", "out").click(button="right")
    choose(page, "Créer une variable", "courant")
    page.locator('.node[data-id="n6"]').click()
    page.locator('#inspector [data-key="dataType"]').select_option("État")
    expect(page.locator('#inspector [data-key="var-default"] option')).to_have_text(["Arrêt", "Marche", "Défaut"])
    page.locator('#inspector [data-key="var-default"]').select_option("v3")
    save(page)
    idle(page)
    vi = saved_vi(srv, "Essai", "Main")
    assert vi["variables"] == [{"id": "v1", "name": "courant", "type": "État", "scope": "local", "default": "v3"}]
    assert [n["props"] for n in vi["diagram"]["nodes"] if n["type"] == "enum"] == [{"type": "État", "value": "v2"}]

    # Une valeur renommée : le diagramme la montre sous son nouveau nom, et rien n'est en erreur.
    ouvre_types(page, "Essai")
    saisit(page, "v-name-t1-v2", "En marche")
    open_vi(page, "Main", project="Essai")
    expect(page.locator('.node[data-id="n5"] .nt-value')).to_have_text("En marche")
    expect_no_error(page)
    assert output(page) == ["En marche", "false"]
    # Une valeur retirée : la constante qui la portait le dit, et l'erreur mène à elle.
    ouvre_types(page, "Essai")
    page.locator('#page [data-key="v-delete-t1-v2"]').click()
    idle(page)
    open_vi(page, "Main", project="Essai")
    expect(page.locator('.node[data-id="n5"] .nt-value')).to_have_text("? (v2)")
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator("#dock .diag.error").first).to_contain_text("Cette constante vaut une valeur que l'énumération « État » n'a pas, ou n'a plus")


def test_exemple_trames_dans_l_editeur(app):
    """L'exemple DemoTrames s'ouvre, montre ses cas par leur nom et s'exécute depuis l'éditeur."""
    srv, page = app
    open_vi(page, "Main", project="DemoTrames")
    expect(shown_frame(page, "C1")).to_have_text("Lecture")
    expect(page.locator('.node[data-id="T"] .nt-value')).to_have_text("[0x02; 0xC8; 0x64; 0x10; 0x3E]")
    expect(page.locator('.node[data-id="e0"] .nt-value')).to_have_text("Lecture")
    expect(page.locator('.node[data-id="d2"] .nt-title')).to_have_text("Vers Commande")
    page.locator('.node[data-id="C1"] .frame-switch').click()
    expect(shown_frame(page, "C1")).to_have_text("Contrôle")
    expect_no_error(page)
    activate(page, "DemoTrames")
    out = run(page)
    for ligne in ("Contrôle", "trame valide", "somme = 0x3E", "commande = Écrire", "connue = true", "donnée = 0xC864"):
        assert ligne in out, out
