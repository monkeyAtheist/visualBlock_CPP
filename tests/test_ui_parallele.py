"""La 0.34 dans l'éditeur : la boucle For aux tours parallèles (son réglage, son dessin en pile de feuilles),
le verrou lecteurs-écrivain sur le cadenas d'une section, qui devient une section de lecture ou d'écriture,
le compteur atomique, le nom d'une tâche, et l'erreur d'un programme qui se bloque.

    python3 -m pytest tests/test_ui_parallele.py
"""
import re

from playwright.sync_api import expect

from test_ui import aide, app, browser, new_project, pin, place, run, saved_vi, wire, wrap_in  # noqa: F401
from test_ui_execution import program_lines, select_structure, structure
from test_ui_extraction import prepared
from test_ui_pose import open_pose, plate, tile
from test_ui_structures import drag, expect_no_error, save, set_value, spot
from test_ui_variables import add_global, expect_globals, gfield, open_globals
from test_interblocages import deux_verrous, file_jamais_fermee
from test_parallele import carres, comptage, cumul, lecteurs_ecrivain

LEGEND = '.node[data-id="{}"] > .legend .nt-legend'


def legend(page, node):
    return page.locator(LEGEND.format(node)).first


def test_tours_en_parallele_a_la_souris(app):
    """Une boucle For posée autour d'un bloc : le menu de son bord, puis ses propriétés, la règlent. Parallèle,
    elle se dessine comme une pile de feuilles, et son onglet le dit."""
    srv, page = app
    new_project(page, "Boucle")
    place(page, "Afficher", 260, 140)                            # n1
    page.locator('.node[data-id="n1"]').click(button="right")
    wrap_in(page, "Une boucle For")                              # n2
    place(page, "Constante entière", 40, 60)                     # n3 : N
    set_value(page, "n3", "4")
    drag(page, spot(page, "n3", "out"), spot(page, "n2", "n"))   # constante -> N
    drag(page, spot(page, "n2", "i", "inner"), spot(page, "n1", "x"))   # i -> Afficher
    expect_no_error(page)
    expect(legend(page, "n2")).to_have_text("Boucle For")
    expect(page.locator('.node[data-id="n2"] > .parallel-stack')).to_have_count(0)
    assert program_lines(run(page)) == ["0", "1", "2", "3"]

    # Par le menu de la structure.
    legend(page, "n2").click(button="right")
    page.locator(".menu-item", has_text="Exécuter les tours en parallèle").click()
    expect(legend(page, "n2")).to_have_text("Boucle For, tours parallèles")
    expect(page.locator('.node[data-id="n2"] > .parallel-stack')).to_have_count(1)
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Boucle", "Main")
    assert vi["format"] == 21 and structure(vi, "n2")["props"] == {"parallel": True}
    assert sorted(program_lines(run(page))) == ["0", "1", "2", "3"]   # dans un ordre qui change d'une fois à l'autre

    # Ses propriétés : la case, puis le nombre de fils d'exécution.
    select_structure(page, "n2")
    inspector = page.locator("#inspector")
    box = inspector.locator('[data-key="parallel"]')
    expect(box).to_be_checked()
    aide(page, "taches", "Un tunnel de sortie indexé range la valeur de chaque tour à sa place")
    expect(inspector.locator("button", has_text="Ajouter un registre à décalage")).to_have_count(0)
    mode = inspector.locator('[data-key="workers-mode"]')
    expect(mode).to_have_value("cores")
    mode.select_option("turns")
    expect(mode).to_have_attribute("title", re.compile("tous en même temps, 64 au plus à la fois"))   # au survol (0.44)
    save(page)
    assert structure(saved_vi(srv, "Boucle", "Main"), "n2")["props"] == {"parallel": True, "workers": -1}
    inspector.locator('[data-key="workers-mode"]').select_option("count")
    count = inspector.locator('[data-key="workers"]')
    expect(count).to_have_value("2")
    count.fill("3")
    count.press("Tab")
    save(page)
    assert structure(saved_vi(srv, "Boucle", "Main"), "n2")["props"] == {"parallel": True, "workers": 3}
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text('flrt::parallel_for(4, 3, "un tour de la boucle For n2 du VI « Main »", [&](const int32_t i_n2) {')
    page.locator(".dock-tabs button", has_text="Console").click()

    # Décochée, elle redevient une boucle ordinaire : plus de réglage, et le bouton des registres revient.
    select_structure(page, "n2")
    page.locator('#inspector [data-key="parallel"]').uncheck()
    expect(legend(page, "n2")).to_have_text("Boucle For")
    expect(page.locator('.node[data-id="n2"] > .parallel-stack')).to_have_count(0)
    expect(page.locator('#inspector [data-key="workers-mode"]')).to_have_count(0)
    expect(page.locator("#inspector button", has_text="Ajouter un registre à décalage")).to_have_count(1)
    save(page)
    vi = saved_vi(srv, "Boucle", "Main")
    assert "props" not in structure(vi, "n2") or structure(vi, "n2")["props"] == {}
    assert program_lines(run(page)) == ["0", "1", "2", "3"]


def test_un_registre_y_est_refuse(app):
    """Une boucle parallèle qui a un registre : l'erreur le dit, sur la boucle."""
    srv, page = app
    vi = cumul(False)
    loop = vi[0][0]["frames"][0]["nodes"][1]
    loop["tunnels"] = [{"id": "t1", "kind": "shift", "y": 60}]
    prepared(srv, page, "Registre", {"Main": vi})
    page.locator(".dock-tabs button", has_text="Erreurs").click()
    expect(page.locator(".diag.error .diag-msg", has_text="Une boucle For aux tours parallèles n'a pas de registre à décalage")).to_have_count(1)
    expect(page.locator(".diag.warning .diag-msg", has_text="La variable « total » est écrite dans une boucle For aux tours parallèles")).to_have_count(1)
    page.locator(".dock-tabs button", has_text="Console").click()


def test_des_programmes_paralleles(app):
    """Les carrés de huit tours, le comptage par un compteur atomique : ils s'exécutent depuis l'éditeur."""
    srv, page = app
    prepared(srv, page, "Carres", {"Main": carres(ms=20)})
    expect_no_error(page)
    assert program_lines(run(page)) == ["somme = 140", "grands = [false, false, false, false, true, true, true, true]", "dernier = 49"]
    prepared(srv, page, "Comptage", {"Main": comptage(200)})
    expect_no_error(page)
    assert program_lines(run(page)) == ["pairs = 100", "plus grand = 199"]
    # Le fil d'un compteur : un trait double fin, à sa couleur.
    counters = page.locator(".wire.t-counter")
    assert counters.count() >= 4
    expect(counters.first).to_have_class(re.compile(r"\bref\b"))


def test_section_de_lecture_ou_d_ecriture(app):
    """Un verrou lecteurs-écrivain obtenu depuis le cadenas d'une section : elle devient une section d'écriture ;
    ses propriétés la règlent « pour lire », et son onglet suit."""
    srv, page = app
    new_project(page, "Section")
    place(page, "Constante entière", 60, 120)                    # n1
    set_value(page, "n1", "3")
    place(page, "Afficher", 240, 110)                            # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    page.locator('.node[data-id="n2"]').click(button="right")
    wrap_in(page, "Une section exclusive")                       # n3
    expect(legend(page, "n3")).to_have_text("Section exclusive")
    page.mouse.click(*spot(page, "n3", "lock"), button="right")
    expect(page.locator(".menu-item", has_text="Obtenir un sémaphore")).to_have_count(1)
    page.locator(".menu-item", has_text="Obtenir un verrou lecteurs-écrivain").click()   # n4
    expect(page.locator('.node[data-id="n4"]')).to_have_count(1)
    expect_no_error(page)
    expect(page.locator(".wire.t-rwlock")).to_have_count(1)
    expect(legend(page, "n3")).to_have_text("Section d'écriture")
    page.wait_for_timeout(300)                                   # le diagramme redessiné après la vérification
    select_structure(page, "n3")
    inspector = page.locator("#inspector")
    expect(inspector.locator('[data-key="exclusive-lock"]')).to_contain_text("Sous le verrou lecteurs-écrivain câblé sur sa borne")
    access = inspector.locator('[data-key="exclusive-access"]')
    expect(access).to_have_value("write")
    access.select_option("read")
    expect(legend(page, "n3")).to_have_text("Section de lecture")
    expect(access).to_have_attribute("title", re.compile("^Plusieurs sections de lecture s'exécutent en même temps"))
    expect_no_error(page)
    save(page)
    vi = saved_vi(srv, "Section", "Main")
    assert vi["format"] == 21 and structure(vi, "n3")["props"] == {"access": "read"}
    assert program_lines(run(page)) == ["3"]
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text('const flrt::Hold section_n3(rwlock_obtain_n4, true, "VI « Main », section exclusive n3");')
    page.locator(".dock-tabs button", has_text="Console").click()
    select_structure(page, "n3")
    page.locator('#inspector [data-key="exclusive-access"]').select_option("write")
    expect(legend(page, "n3")).to_have_text("Section d'écriture")
    save(page)
    vi = saved_vi(srv, "Section", "Main")
    assert vi["format"] == 20 and structure(vi, "n3").get("props", {}) == {}


def test_lecteurs_et_ecrivain_dans_l_editeur(app):
    """Le programme des lecteurs et de l'écrivain : chaque tâche porte son nom sur son onglet, chaque section
    dit si elle lit ou si elle écrit, et il s'exécute."""
    srv, page = app
    prepared(srv, page, "Lecteurs", {"Main": lecteurs_ecrivain(2, 100)})
    expect_no_error(page)
    expect(legend(page, "E")).to_have_text("Tâche Écrivain")
    expect(legend(page, "L1")).to_have_text("Tâche Lecteur 2")
    expect(legend(page, "es")).to_have_text("Section d'écriture")
    expect(legend(page, "l0s")).to_have_text("Section de lecture")
    assert program_lines(run(page)) == ["total = 100", "incohérence = false"]


def test_nom_d_une_tache(app):
    """Le nom d'une tâche se saisit dans ses propriétés ; il se lit sur son onglet et dans le code généré."""
    srv, page = app
    new_project(page, "Nom")
    place(page, "Afficher", 240, 120)                            # n1
    page.locator('.node[data-id="n1"]').click(button="right")
    wrap_in(page, "Une tâche")                                   # n2
    expect(legend(page, "n2")).to_have_text("Tâche")
    select_structure(page, "n2")
    name = page.locator('#inspector [data-key="task-name"]')
    expect(name).to_have_value("")
    name.fill("  Acquisition ")
    name.press("Enter")
    expect(legend(page, "n2")).to_have_text("Tâche Acquisition")
    save(page)
    vi = saved_vi(srv, "Nom", "Main")
    assert structure(vi, "n2")["props"] == {"name": "Acquisition"} and vi["format"] == 19
    select_structure(page, "n2")
    name = page.locator('#inspector [data-key="task-name"]')
    name.fill("")
    name.press("Enter")
    expect(legend(page, "n2")).to_have_text("Tâche")
    save(page)
    assert structure(saved_vi(srv, "Nom", "Main"), "n2").get("props", {}) == {}


def test_un_programme_qui_se_bloque_le_dit(app):
    """Deux tâches qui s'attendent, une file que personne ne ferme : le programme s'arrête, et la console dit
    qui attend quoi."""
    srv, page = app
    prepared(srv, page, "Bloque", {"Main": deux_verrous()})
    expect_no_error(page)
    out = run(page)
    assert ("Erreur -9 : interblocage : la tâche « une » attend le verrou « B » (VI « Main », section exclusive T1s2), que tient la tâche « deux » ; "
            "la tâche « deux » attend le verrou « A » (VI « Main », section exclusive T2s2), que tient la tâche « une »") in out, out
    prepared(srv, page, "File", {"Main": file_jamais_fermee()})
    out = run(page)
    assert "Erreur -9 : le programme est bloqué, plus rien ne peut réveiller ses fils d'exécution" in out, out
    assert "la tâche « Traitement » attend un élément de la file d'attente « mesures » (VI « Main », bloc c3)" in out, out


def test_la_famille_et_les_types(app):
    """Deux groupes de plus dans la famille Synchronisation ; la recherche trouve un compteur par « atomic » ;
    les deux types se choisissent pour une variable globale, qui n'est alors pas une constante."""
    srv, page = app
    new_project(page, "Types34")
    pose = open_pose(page)
    tile(page, "Synchronisation").hover()
    expect(plate(page).locator(".pose-fam-name")).to_have_text("Synchronisation")
    heads = plate(page).locator(".pose-head").all_inner_texts()
    assert "Verrous lecteurs-écrivain" in heads and "Compteurs atomiques" in heads, heads
    page.keyboard.press("Escape")
    page.locator("#palette-search").fill("atomic")
    expect(page.locator(".pal-item", has_text="Obtenir un compteur")).to_have_count(1)
    page.locator("#palette-search").fill("shared_mutex")
    expect(page.locator(".pal-item", has_text="Verrou lecteurs-écrivain")).to_have_count(1)
    page.locator("#palette-search").fill("parallèle")
    expect(page.locator(".pal-item", has_text="Boucle For")).to_have_count(1)
    page.locator("#palette-search").fill("")
    # L'aide en parle.
    page.locator("#btn-help").click()   # l'aide, une fenêtre à sujets (0.44) ; sa recherche les trouve tous deux
    page.locator('[data-key="help-search"]').fill("parallèle")
    expect(page.locator(".help-window .help-body")).to_contain_text("« Exécuter les tours en parallèle »")
    page.locator('.help-topic[data-topic="synchro"]').click()
    expect(page.locator(".help-window .help-body")).to_contain_text("Erreur −9, interblocage")
    page.keyboard.press("Escape")

    open_globals(page, "Types34")
    g1 = add_global(page, "réglages", "rwlock")
    expect_globals(srv, "Types34", [{"id": "g1", "name": "réglages", "type": "rwlock"}])
    expect(gfield(page, "const", g1)).to_have_count(0)
    gfield(page, "type", g1).select_option("counter")
    expect_globals(srv, "Types34", [{"id": "g1", "name": "réglages", "type": "counter"}])
    page.locator(".dock-tabs button", has_text="Code C++").click()
    expect(page.locator("#pane-code")).to_contain_text("extern flrt::Counter reglages;")
    page.locator(".dock-tabs button", has_text="Console").click()
