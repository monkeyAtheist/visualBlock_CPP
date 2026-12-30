"""Classes dans l'éditeur (0.41) : la carte d'une classe sur la page « Types », ses attributs et ses membres ; les
membres dans l'arbre du projet, leur onglet, leur fiche ; les nœuds d'une classe sur le diagramme, le menu d'une
broche qui porte un objet ; l'exemple DemoClasses. La famille « Classe » à cinq blocs, « Méthode » qui prend la classe
de l'objet câblé, « Propriétés » et ses lignes lues ou écrites, les accesseurs sur la carte (0.42). Les cases « Getter
et setter » de la carte, et les accesseurs qui suivent leur attribut renommé ou supprimé (0.43).

    python3 -m pytest tests/test_ui_classes.py
"""
import json
import os

from playwright.sync_api import expect

from test_core import node
from test_ui import activate, app, browser, choose, choose_in, new_project, open_vi, pin, place, run, unfold, wire  # noqa: F401
from test_ui_clusters import ajoute, d_un_trait, ouvre_types, saisit, types_du_projet
from test_ui_enumerations import avec_types
from test_ui_structures import save
from test_ui_variables import count_requests, idle


def membre(srv, project, cls, name):
    with open(os.path.join(srv.workspace, project, "classes", cls, name + ".vi.json"), encoding="utf-8") as f:
        return json.load(f)


def ouvre_membre(page, project, cls, name):
    page.locator(f'.tree-row.member-row[data-project="{project}"][data-vi="{cls}:{name}"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text(name)
    expect(page.locator(".tab.active .tab-class")).to_have_text(cls)
    page.wait_for_timeout(250)


def test_la_carte_d_une_classe(app):
    """Une classe se crée et se nomme sur la page des types ; ses attributs, publics ou non ; ses membres : une méthode
    nommée par un dialogue, un constructeur et un destructeur, chacun une fois. Ils s'ouvrent comme des VI, se rangent
    sous la classe dans l'arbre, et se suppriment."""
    srv, page = app
    count_requests(page)
    new_project(page, "Banc")
    ouvre_types(page, "Banc")
    page.locator('#page [data-key="t-add-menu"]').click()   # « Ajouter un type ▾ » (0.44)
    page.locator('.menu [data-key="t-add-class"]').click()
    expect(page.locator('#page [data-key="t-name-t1"]')).to_be_focused()
    saisit(page, "t-name-t1", "alimentation")
    carte = page.locator('#page .type-card[data-type="t1"]')
    expect(carte).to_have_class("type-card class-card")
    expect(carte.locator(".type-empty").first).to_contain_text("Aucun attribut")
    page.locator('#page [data-key="t-add-field-t1"]').click()
    expect(page.locator('#page [data-key="f-name-t1-f1"]')).to_be_focused()
    saisit(page, "f-name-t1-f1", "tension")
    page.locator('#page [data-key="t-add-field-t1"]').click()
    saisit(page, "f-name-t1-f2", "voie")
    page.locator('#page [data-key="f-type-t1-f2"]').select_option("i32")
    idle(page)
    page.locator('#page [data-key="f-scope-t1-f1"]').select_option("public")   # la portée : une liste depuis la 0.44
    idle(page)
    assert types_du_projet(srv, "Banc") == [{"id": "t1", "kind": "class", "name": "Alimentation", "fields": [
        {"id": "f1", "name": "tension", "type": "f64", "access": "public"}, {"id": "f2", "name": "voie", "type": "i32"}]}]
    expect(carte.locator(".type-head .g-ident")).to_have_text("flt::Alimentation")
    expect(carte.locator('tr[data-field="f1"] .g-ident')).to_have_text("tension_")

    # Une méthode : son nom se demande ; elle s'ouvre aussitôt, dans un onglet qui dit sa classe.
    page.locator('#page [data-key="t-add-method-t1"]').click()
    page.locator(".dialog input").fill("régler")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("régler")
    expect(page.locator(".tab.active .tab-class")).to_have_text("Alimentation")
    assert membre(srv, "Banc", "Alimentation", "régler")["format"] == 28
    expect(page.locator("#inspector .insp-kind").first).to_contain_text("Méthode de la classe « Alimentation »")
    # Le constructeur et le destructeur ; un second destructeur, non (plusieurs constructeurs depuis la 0.45).
    ouvre_types(page, "Banc")
    page.locator('#page [data-key="t-add-ctor-t1"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Constructeur")
    assert membre(srv, "Banc", "Alimentation", "Constructeur")["role"] == "constructor"
    ouvre_types(page, "Banc")
    page.locator('#page [data-key="t-add-dtor-t1"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Destructeur")
    ouvre_types(page, "Banc")
    expect(page.locator('#page [data-key="t-add-ctor-t1"]')).to_be_enabled()
    expect(page.locator('#page [data-key="t-add-dtor-t1"]')).to_be_disabled()
    rangs = carte.locator(".class-members tr.t-member")
    expect(rangs).to_have_count(3)
    assert [r.get_attribute("data-member") for r in rangs.all()] == ["Constructeur", "Destructeur", "régler"]
    # L'arbre : la classe, ses membres dessous, le constructeur d'abord.
    expect(page.locator('#tree .tree-row.class-row[data-project="Banc"] .tree-name')).to_have_text("Alimentation")
    expect(page.locator('#tree .tree-row.member-row[data-project="Banc"] .tree-name')).to_have_text(["Constructeur", "Destructeur", "régler"])
    # Une méthode devient privée depuis la carte : son fichier le dit, l'arbre aussi.
    page.locator('#page [data-key="m-access-t1-régler"]').select_option("private")
    idle(page)
    assert membre(srv, "Banc", "Alimentation", "régler")["access"] == "private"
    expect(page.locator('#tree .tree-row.member-row[data-member="régler"] .tree-tag')).to_have_text("privée")
    # Supprimer un membre : son fichier part dans la corbeille, son onglet se ferme.
    page.locator('#page [data-key="m-delete-t1-Destructeur"]').click()
    page.locator(".dialog button[type=submit]").click()
    expect(rangs).to_have_count(2)
    assert not os.path.exists(os.path.join(srv.workspace, "Banc", "classes", "Alimentation", "Destructeur.vi.json"))
    expect(page.locator(".tab .tab-name", has_text="Destructeur")).to_have_count(0)
    expect(page.locator('#page [data-key="t-add-dtor-t1"]')).to_be_enabled()


def test_exemple_des_classes(app):
    """DemoClasses s'ouvre et s'exécute depuis l'éditeur. Le menu d'une broche qui porte un objet propose ses méthodes,
    « Lire une propriété », « Détruire l'objet » ; la fiche de « Méthode » change de méthode ; un membre glissé de l'arbre
    pose ce qui l'exécute ; un double-clic ouvre le membre ; hors de la classe, un attribut privé ne s'offre que par son
    getter."""
    srv, page = app
    count_requests(page)
    activate(page, "DemoClasses")
    open_vi(page, "Main", project="DemoClasses")
    out = run(page)
    for ligne in ("Capteur T1 fermé après 3 lectures", "Capteur T2 fermé après 3 lectures", "lectures T1 = 3", "gain T1 = 2",
                  "mesures T1 = [2.5, 4.5, 6.5]", "mesures T2 = [-0.5, 0, 0.5]", "Programme terminé (code 0)"):
        assert ligne in out, out
    expect(page.locator('#tree .tree-row.member-row[data-project="DemoClasses"] .tree-name')).to_have_text(
        ["Constructeur", "Destructeur", "corriger", "lire_gain", "mesurer"])
    # Le menu de la sortie d'« Instancier » : les méthodes publiques, pas la privée ; lire, écrire, détruire.
    pin(page, "n1", "out").click(button="right")
    page.locator(".menu > .menu-item.has-sub", has_text="Appeler une méthode").click()
    expect(page.locator(".menu.sub .menu-item")).to_have_text(["lire_gain", "mesurer"])
    page.keyboard.press("Escape")
    pin(page, "n1", "out").click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Détruire l'objet")).to_have_count(1)
    expect(page.locator(".menu > .menu-item", has_text="Écrire une propriété")).to_have_count(1)
    choose(page, "Lire une propriété")
    expect(page.locator('.node.k-member .nt-title', has_text="Propriétés Capteur")).to_have_count(2)
    # Le nœud lit le premier attribut lisible d'ici, « nom » ; ses lignes s'offrent dans la fiche : « gain », privé, par
    # son getter ; « décalage », privé et sans getter, pas.
    nouveau = page.locator(".node.selected").get_attribute("data-id")
    expect(page.locator(f'.pin[data-node="{nouveau}"][data-pin="f1"]')).to_have_count(1)
    expect(page.locator("#inspector .insp-ref")).to_contain_text(nouveau)
    choix = page.locator('#inspector [data-key="objprop-0"] option').all_inner_texts()
    assert choix == ["nom", "gain (par lire_gain)", "lectures"], choix
    # La fiche de « Méthode » : la classe, la méthode ; la méthode privée n'est pas proposée ici.
    page.locator('.node[data-id="i1"]').click()
    expect(page.locator("#inspector .insp-title")).to_have_text("Méthode")
    options = page.locator('#inspector [data-key="class-method"] option').all_inner_texts()
    assert options == ["lire_gain", "mesurer"], options
    # Un membre glissé de l'arbre sur le diagramme : « Méthode » pour une méthode. Rien ne doit être en route : l'arbre
    # redessiné au retour d'une vérification annulerait le glissé.
    idle(page)
    avant = page.locator('.node[data-id]').count()
    page.locator('#tree .tree-row.member-row[data-member="mesurer"]').drag_to(page.locator("#canvas"), target_position={"x": 300, "y": 520})
    expect(page.locator('.node[data-id]')).to_have_count(avant + 1)
    expect(page.locator('.node.k-member .nt-title', has_text="Capteur : mesurer")).to_have_count(3)
    # Un double-clic sur « Méthode » ouvre la méthode ; dans un membre, l'attribut privé s'offre.
    page.keyboard.press("Control+z")
    page.locator('.node[data-id="i1"] .nt-title').dblclick()
    expect(page.locator(".tab.active .tab-name")).to_have_text("mesurer")
    expect(page.locator("#inspector .insp-code")).to_contain_text("void flt::Capteur::mesurer(double brut, double& valeur)")
    page.locator('.node[data-id="u1"] .nt-title').click()
    expect(page.locator("#inspector .insp-ref")).to_contain_text("u1")
    expect(page.locator('#inspector [data-key="objprop-0"]')).to_have_count(1)
    choix = page.locator('#inspector [data-key="objprop-0"] option').all_inner_texts()
    assert "gain" in choix and "décalage" in choix, choix


LABO = {"format": 1, "types": [
    {"id": "t1", "kind": "class", "name": "Pompe", "fields": [
        {"id": "f1", "name": "débit", "type": "f64", "access": "public"}, {"id": "f2", "name": "régime", "type": "i32"}]},
    {"id": "t2", "kind": "class", "name": "Vanne", "fields": [{"id": "f1", "name": "ouverture", "type": "f64", "access": "public"}]}]}


def ecrit_labo(workspace):
    """Le projet Labo : deux classes, Pompe (« débit » public, « régime » privé, son getter « get_régime ») et Vanne ;
    un VI qui instancie l'une et l'autre, avec un nœud « Méthode » et un nœud « Propriétés » de Pompe, non câblés."""
    d = os.path.join(workspace, "Labo")
    os.makedirs(os.path.join(d, "classes", "Pompe"))
    os.makedirs(os.path.join(d, "classes", "Vanne"))

    def ecrit(rel, data):
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    def vi(nodes, wires=(), variables=()):
        return {"format": 29, "variables": list(variables), "diagram": {"nodes": nodes, "wires": list(wires)}}

    ecrit("project.json", {"format": 1, "name": "Labo", "type": "exe", "main": "Main"})
    ecrit("types.json", LABO)
    ecrit("classes/Pompe/get_régime.vi.json", vi(
        [{"id": "s1", "type": "self", "x": 40, "y": 40, "props": {"type": "Pompe"}},
         {"id": "p1", "type": "objprop", "x": 160, "y": 40, "props": {"type": "Pompe", "items": ["f2"]}},
         {"id": "w1", "type": "var", "x": 360, "y": 60, "props": {"var": "v1", "access": "write"}}],
        [{"id": "a", "from": ["s1", "out"], "to": ["p1", "o"]}, {"id": "b", "from": ["p1", "f2"], "to": ["w1", "in"]}],
        [{"id": "v1", "name": "régime", "type": "i32", "scope": "out"}]))
    ecrit("classes/Pompe/démarrer.vi.json", vi([]))
    ecrit("classes/Vanne/ouvrir.vi.json", vi([]))
    ecrit("Main.vi.json", vi([
        {"id": "n1", "type": "new", "x": 40, "y": 60, "props": {"type": "Pompe"}},
        {"id": "n2", "type": "new", "x": 40, "y": 260, "props": {"type": "Vanne"}},
        {"id": "m1", "type": "invoke", "x": 320, "y": 260, "props": {"type": "Pompe", "method": "démarrer"}},
        {"id": "p1", "type": "objprop", "x": 320, "y": 60, "props": {"type": "Pompe", "items": ["f1"]}}]))


def test_famille_classe_et_proprietes(app):
    """La famille « Classe » du menu de pose : cinq blocs fixes, « Cet objet » dans un membre seulement. Câbler un objet
    sur « Méthode » lui donne la classe de l'objet, et une méthode de cette classe. « Propriétés » : une ligne passe en
    écriture par le clic droit, sa broche devient une entrée ; un attribut privé ne s'offre en écriture que s'il a un
    setter ; le fichier garde les lignes et passe au format 29. La carte de la classe montre le getter reconnu. Une
    classe glissée de l'arbre pose « Instancier »."""
    srv, page = app
    ecrit_labo(srv.workspace)
    page.reload()
    page.wait_for_selector(".node")
    count_requests(page)
    activate(page, "Labo")
    open_vi(page, "Main", project="Labo")
    # Le menu de pose, famille « Classe » : quatre blocs hors d'un membre, quel que soit le nombre de classes.
    page.locator("#palette-search").fill("pompe")
    expect(page.locator(".pal-item")).to_have_count(4)
    noms = page.locator(".pal-item .pal-name").all_inner_texts()
    page.locator("#palette-search").fill("")
    assert noms == ["Instancier", "Méthode", "Propriétés", "Détruire"], noms
    # « Méthode » câblée à une Vanne : elle en prend la classe, et sa méthode.
    wire(page, ("n2", "out"), ("m1", "o"))
    expect(page.locator('.node[data-id="m1"] .nt-title')).to_have_text("Vanne : ouvrir")
    # « Propriétés » : sa ligne « débit », lue, passe en écriture par le clic droit sur sa broche.
    wire(page, ("n1", "out"), ("p1", "o"))
    pin(page, "p1", "f1").click(button="right")
    choose(page, "Changer en écriture")
    expect(page.locator('.pin[data-node="p1"][data-pin="=f1"]')).to_have_count(1)
    expect(page.locator('.pin[data-node="p1"][data-pin="f1"]')).to_have_count(0)
    # Une seconde ligne, par la poignée ou le menu : « débit » en lecture d'abord, puis « régime », par son getter.
    page.locator('.node[data-id="p1"] .nt-title').click(button="right")
    choose(page, "Ajouter une propriété")
    expect(page.locator('.pin[data-node="p1"][data-pin="f1"]')).to_have_count(1)
    page.locator('.node[data-id="p1"] .nt-title').click()
    expect(page.locator("#inspector .insp-ref")).to_contain_text("p1")
    choix = page.locator('#inspector [data-key="objprop-1"] option').all_inner_texts()
    assert choix == ["débit", "régime (par get_régime)"], choix
    # Dans la fiche, la liste de l'attribut prend la place que lui laisse celle du sens.
    idle(page)
    largeurs = page.locator('#inspector [data-key="objprop-1"]').evaluate(
        "e => [e.getBoundingClientRect().width, e.nextElementSibling.getBoundingClientRect().width]")
    assert largeurs[0] > largeurs[1] > 50, largeurs
    page.locator('#inspector [data-key="objprop-1"]').select_option("f2")
    expect(page.locator('.pin[data-node="p1"][data-pin="f2"]')).to_have_count(1)
    # « régime » n'a pas de setter : la ligne ne passe pas en écriture.
    modes = page.locator('#inspector [data-key="objprop-mode-1"] option').all_inner_texts()
    assert modes == ["Lecture"], modes
    save(page)
    with open(os.path.join(srv.workspace, "Labo", "Main.vi.json"), encoding="utf-8") as f:
        data = json.load(f)
    assert data["format"] == 29
    noeuds = {n["id"]: n for n in data["diagram"]["nodes"]}
    assert noeuds["p1"]["props"]["items"] == ["=f1", "f2"], noeuds["p1"]
    assert noeuds["m1"]["props"] == {"type": "Vanne", "method": "ouvrir"}, noeuds["m1"]
    # Une croix à côté de chaque ligne retire celle-là : ici la première, écrite. Le clic droit sur une ligne aussi, mais pas
    # la dernière qui reste.
    page.locator('#inspector [data-key="item-remove-0"]').click()
    expect(page.locator('.pin[data-node="p1"][data-pin="=f1"]')).to_have_count(0)
    expect(page.locator('#inspector [data-key="objprop-0"]')).to_have_value("f2")
    expect(page.locator('#inspector [data-key="item-remove-0"]')).to_be_disabled()
    pin(page, "p1", "f2").click(button="right")
    expect(page.locator(".menu > .menu-item", has_text="Retirer cette ligne")).to_be_disabled()
    page.keyboard.press("Escape")
    page.keyboard.press("Control+z")
    expect(page.locator('.pin[data-node="p1"][data-pin="=f1"]')).to_have_count(1)
    # Une classe glissée de l'arbre : « Instancier ».
    avant = page.locator('.node[data-id]').count()
    page.locator('#tree .tree-row.class-row[data-cls="Vanne"]').drag_to(page.locator("#canvas"), target_position={"x": 560, "y": 420})
    expect(page.locator('.node[data-id]')).to_have_count(avant + 1)
    expect(page.locator('.node.k-member .nt-title', has_text="Instancier Vanne")).to_have_count(2)
    # La carte de la classe dit le getter reconnu de « régime ».
    ouvre_types(page, "Labo")
    expect(page.locator('#page [data-key="f-get-t1-f2-open"]')).to_have_text("get_régime")
    # Dans un membre, « Cet objet » s'ajoute à la famille.
    page.locator('.tree-row.member-row[data-project="Labo"][data-vi="Pompe:démarrer"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("démarrer")
    page.locator("#palette-search").fill("pompe")
    expect(page.locator(".pal-item")).to_have_count(5)
    noms = page.locator(".pal-item .pal-name").all_inner_texts()
    page.locator("#palette-search").fill("")
    assert noms == ["Instancier", "Méthode", "Propriétés", "Détruire", "Cet objet"], noms


def test_cases_getter_et_setter(app):
    """Les cases « Getter et setter » de la carte d'une classe (0.43) : décochée, la case dit le nom qu'aura l'accesseur ;
    cochée, il est créé, rangé sous la classe, et son nom ouvre son diagramme ; décochée de nouveau, il est supprimé
    après confirmation. Un attribut renommé emmène son accesseur ; supprimé, aussi, après confirmation."""
    srv, page = app
    ecrit_labo(srv.workspace)
    page.reload()
    page.wait_for_selector(".node")
    count_requests(page)
    activate(page, "Labo")
    ouvre_types(page, "Labo")
    carte = page.locator('#page .class-card[data-type="t1"]')
    expect(carte.locator("table.class-fields thead th")).to_have_text(["Attribut", "Type", "Forme", "Valeur initiale", "Sorte", "Portée", "Getter et setter", "Description", "Actions"])
    # « régime », privé, a son getter « get_régime » ; pas de setter : la case dit le nom qu'il aura.
    expect(carte.locator('[data-key="f-get-t1-f2-open"]')).to_have_text("get_régime")
    expect(carte.locator('[data-key="f-set-t1-f2"]')).not_to_be_checked()
    expect(carte.locator('[data-key="f-set-t1-f2-name"]')).to_have_text("set_régime")
    # Cocher : la méthode est créée et rangée sous la classe ; la case reste cochée une fois le projet revérifié.
    carte.locator('[data-key="f-set-t1-f2"]').click()
    expect(carte.locator('[data-key="f-set-t1-f2-open"]')).to_have_text("set_régime")
    expect(page.locator('#tree .tree-row.member-row[data-vi="Pompe:set_régime"]')).to_have_count(1)
    idle(page)
    expect(carte.locator('[data-key="f-set-t1-f2"]')).to_be_checked()
    assert os.path.isfile(os.path.join(srv.workspace, "Labo", "classes", "Pompe", "set_régime.vi.json"))
    # Son nom l'ouvre : « Cet objet » et un nœud « Propriétés » qui écrit « régime ».
    carte.locator('[data-key="f-set-t1-f2-open"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("set_régime")
    expect(page.locator('.node[data-id="p1"] .nt-title')).to_have_text("Propriétés Pompe")
    expect(page.locator('.pin[data-node="p1"][data-pin="=f2"]')).to_have_count(1)
    # Décocher le getter : une confirmation, puis la méthode part, et la case redit le nom.
    ouvre_types(page, "Labo")
    carte.locator('[data-key="f-get-t1-f2"]').click()
    expect(page.locator(".dialog")).to_contain_text("Supprimer le getter « get_régime » ?")
    expect(page.locator(".dialog")).to_contain_text("ne pourra plus lire « régime », qui est privé")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator('#tree .tree-row.member-row[data-vi="Pompe:get_régime"]')).to_have_count(0)
    expect(carte.locator('[data-key="f-get-t1-f2-name"]')).to_have_text("get_régime")
    idle(page)
    expect(carte.locator('[data-key="f-get-t1-f2"]')).not_to_be_checked()
    # « débit », public : son getter, puis l'attribut renommé « flux » : le getter devient « get_flux ».
    carte.locator('[data-key="f-get-t1-f1"]').click()
    expect(carte.locator('[data-key="f-get-t1-f1-open"]')).to_have_text("get_débit")
    idle(page)
    saisit(page, "f-name-t1-f1", "flux")
    expect(page.locator('#tree .tree-row.member-row[data-vi="Pompe:get_flux"]')).to_have_count(1)
    expect(carte.locator('[data-key="f-get-t1-f1-open"]')).to_have_text("get_flux")
    with open(os.path.join(srv.workspace, "Labo", "classes", "Pompe", "get_flux.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["variables"][0]["name"] == "flux"
    # Supprimer « flux » : son getter part avec lui, après confirmation.
    carte.locator('[data-key="f-delete-t1-f1"]').click()
    expect(page.locator(".dialog")).to_contain_text("Son accesseur, « get_flux », sera supprimé avec lui")
    page.locator(".dialog button[type=submit]").click()
    expect(carte.locator('tr.t-field[data-field="f1"]')).to_have_count(0)
    expect(page.locator('#tree .tree-row.member-row[data-vi="Pompe:get_flux"]')).to_have_count(0)
    idle(page)
    assert sorted(os.listdir(os.path.join(srv.workspace, "Labo", "classes", "Pompe"))) == ["démarrer.vi.json", "set_régime.vi.json"]


def test_un_attribut_et_une_classe_retires(app):
    """« Propriétés » nomme un attribut hérité par sa classe et par lui (« t1/f1 »). Une classe supprimée, puis une autre créée
    et prise pour base : le nœud lisait l'attribut de celle-ci, sans le dire. Une classe neuve prend un identifiant qui n'a
    pas servi, comme un attribut. Et un attribut dont le getter est créé avant qu'il ait son nom garde le sien : le getter
    le nomme."""
    srv, page = app
    types = [{"id": "t1", "kind": "class", "name": "Appareil", "fields": [{"id": "f1", "name": "gain", "type": "f64", "access": "public"}]},
             {"id": "t2", "kind": "class", "name": "Sonde", "base": "Appareil", "fields": [{"id": "f1", "name": "débit", "type": "f64"}]}]
    avec_types(srv, page, "Essai", {"Main": ([node("n1", "objprop", 200, 100, type="Sonde", items=["t1/f1"])], [])}, types)
    count_requests(page)
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    faute = page.locator("#dock .diag.error", has_text="n'a pas, ou n'a plus (« t1/f1 »)")
    expect(page.locator("#dock .diag").first).to_be_visible()
    expect(faute).to_have_count(0)

    ouvre_types(page, "Essai")
    page.locator('#page [data-key="t-base-t2"]').select_option("")
    expect(faute).to_have_count(1)
    page.locator('#page [data-key="t-delete-t1"]').click()
    page.locator(".dialog button[type=submit]").click()
    idle(page)
    page.locator('#page [data-key="t-add-menu"]').click()
    page.locator('.menu [data-key="t-add-class"]').click()
    expect(page.locator('#page [data-key="t-name-t3"]')).to_be_focused()
    saisit(page, "t-name-t3", "Moteur")
    assert ajoute(page, "t3") == "f1"
    saisit(page, "f-name-t3-f1", "masse")
    page.locator('#page [data-key="f-scope-t3-f1"]').select_option("public")
    idle(page)
    page.locator('#page [data-key="t-base-t2"]').select_option("Moteur")
    idle(page)
    expect(faute).to_have_count(1)

    # « débit » retiré, un attribut ajouté, son getter créé, puis le même nom : l'attribut garde le sien, le getter le suit.
    page.locator('#page [data-key="f-delete-t2-f1"]').click()
    idle(page)
    assert ajoute(page, "t2") == "f2"
    page.locator('#page [data-key="f-get-t2-f2"]').click()
    expect(page.locator('#page [data-key="f-get-t2-f2-open"]')).to_have_text("get_attribut_1")
    idle(page)
    saisit(page, "f-name-t2-f2", "débit")
    expect(page.locator('#page [data-key="f-get-t2-f2-open"]')).to_have_text("get_débit")
    assert types_du_projet(srv, "Essai")[0]["fields"] == [{"id": "f2", "name": "débit", "type": "f64"}]
    lus = lambda: [n["props"]["items"] for n in membre(srv, "Essai", "Sonde", "get_débit")["diagram"]["nodes"] if n["type"] == "objprop"]
    assert lus() == [["f2"]]
    # Retirés tous deux, l'attribut remis ; son nom saisi, un clic sur la case du getter : il lit l'attribut, sous
    # l'identifiant que celui-ci vient de reprendre.
    page.locator('#page [data-key="f-delete-t2-f2"]').click()
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator('#tree .tree-row.member-row[data-vi="Sonde:get_débit"]')).to_have_count(0)
    idle(page)
    assert ajoute(page, "t2") == "f3"
    d_un_trait(page, ("f-name-t2-f3", "débit"), "f-get-t2-f3")
    expect(page.locator('#page [data-key="f-get-t2-f2-open"]')).to_have_text("get_débit")
    assert lus() == [["f2"]]

    # Le type « Signal » du même menu ne prend pas non plus l'identifiant de la classe supprimée ; supprimé à son tour, puis
    # remis, il en prend encore un autre.
    for signal in ("t4", "t5"):
        page.locator('#page [data-key="t-add-menu"]').click()
        page.locator('.menu [data-key="t-add-signal"]').click()
        idle(page)
        assert [(t["id"], t["name"]) for t in types_du_projet(srv, "Essai")] == [("t2", "Sonde"), ("t3", "Moteur"), (signal, "Signal")]
        page.locator(f'#page [data-key="t-delete-{signal}"]').click()
        page.locator(".dialog button[type=submit]").click()
        idle(page)
