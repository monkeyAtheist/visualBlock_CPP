"""Parcourir le disque pour la valeur qu'attend un chemin (Playwright + Chromium) : le petit dossier à droite d'une
constante ou de la lecture d'une variable câblée sur l'entrée « chemin » d'un bloc — directement, par un tunnel, par
l'entrée d'un sous-VI —, « Choisir un fichier… » dans le menu de cette entrée, « Parcourir… » dans la fiche, et le même
dossier à droite de la commande, sur la face-avant. La boîte qui s'ouvre est le navigateur de fichiers
(test_ui_navigateur_fichiers.py), réglé d'après ce que l'entrée attend : un fichier qui existe, un fichier à écrire, un dossier.

Ce que le cœur dit de ces entrées est dans test_chemins.py.

    python3 -m pytest tests/test_ui_chemins.py
"""
import os

from playwright.sync_api import expect

from test_core import node, wire
from test_structures import struct
from test_ui import app, browser, box_of, center, pin, saved_vi  # noqa: F401
from test_ui_extraction import output, prepared
from test_ui_face_avant import execute, face, item, lu
from test_ui_navigateur_fichiers import ligne, montre, ok
from test_ui_projets import type_path
from test_ui_structures import expect_no_error, save
from test_variables import const, rd, show, var, wr

TEXTE = "Fichiers texte (*.txt;*.csv;*.tsv;*.log;*.dat)"
TOUS = "Tous les fichiers (*.*)"


# --- aides ------------------------------------------------------------------------------------

def garnir(srv):
    """Un dossier « banc » à côté du workspace : des fichiers à lire, un dossier où écrire."""
    banc = os.path.join(srv.tmp, "banc")
    os.makedirs(os.path.join(banc, "sorties"))
    for name, text in (("notes.txt", "Bonjour du banc"), ("mesures.csv", "1;2;3"), ("photo.png", "")):
        with open(os.path.join(banc, name), "w", encoding="utf-8") as f:
            f.write(text)
    return banc


def dossier(page, nid):
    """Le petit dossier d'un nœud du diagramme."""
    return page.locator(f'.path-pick[data-node="{nid}"]')


def boite(page, titre, pour):
    """Attend le navigateur de fichiers, avec ce titre, et pour qui l'on choisit."""
    expect(page.locator(".dialog.fb")).to_be_visible()
    expect(page.locator(".fb-head h3")).to_have_text(titre)
    expect(page.locator(".fb-sub")).to_have_text(pour)
    expect(page.locator(".fb-crumb.here")).to_have_count(1)        # le premier dossier est lu


def aller(page, path):
    type_path(page, path)
    montre(page, path)


def fermee(page):
    expect(page.locator(".dialog.fb")).to_have_count(0)


def sortes(page):
    return page.locator("[data-key=fb-filter] option").all_inner_texts()


def valeur(page, nid):
    """La valeur d'une constante, entière : ce que dit son infobulle (le bloc n'en montre que la fin)."""
    return page.locator(f'.node[data-id="{nid}"] > title').text_content()


def bord_droit(page, nid):
    b = box_of(page.locator(f'.node[data-id="{nid}"] > .body'))
    return b["x"] + b["width"]


def ecart(page, source, bloc):
    """L'espace entre le bord droit d'une source et le bloc qu'elle nourrit, tous deux lus du même dessin."""
    return page.evaluate("""([a, b]) => {
        const box = (id) => document.querySelector(`.node[data-id="${id}"] > .body`).getBoundingClientRect();
        return box(b).x - (box(a).x + box(a).width);
    }""", [source, bloc])


def lecture(valeur=""):
    """Une constante câblée sur « Lire un fichier texte », dont le texte est affiché ; une autre, seule."""
    return ([const("n1", "string", valeur, 100, 200), node("n2", "file.read", 420, 190), show("n3", 620, 190), const("n4", "string", "seule", 100, 300)],
            [wire(1, ("n1", "out"), ("n2", "p")), wire(2, ("n2", "out"), ("n3", "x"))])


# --- essais -----------------------------------------------------------------------------------

def test_le_petit_dossier_d_une_constante(app):
    """Une constante câblée sur l'entrée « chemin » d'un bloc porte un petit dossier à sa droite ; une constante qui ne
    nourrit pas un chemin n'en a pas. Il ouvre le navigateur de fichiers, réglé pour l'entrée : son titre, pour qui l'on
    choisit, les sortes de fichiers, le dossier du projet d'où partir. Le fichier choisi devient la valeur ; la constante
    s'étend vers la gauche, sa broche et son fil restent en place, et la feuille glisse s'il le faut pour qu'elle reste à
    l'écran ; d'un chemin trop long, c'est la fin qui se lit. La fiche a son bouton « Parcourir… », qui repart du fichier
    choisi. Annuler défait le choix."""
    srv, page = app
    banc = garnir(srv)
    prepared(srv, page, "Chemins", {"Main": lecture()})
    projet = os.path.join(srv.workspace, "Chemins")
    expect(page.locator(".path-pick")).to_have_count(1)
    expect(dossier(page, "n1")).to_have_count(1)
    assert dossier(page, "n1").locator("title").text_content() == "Parcourir le disque pour choisir un fichier"
    espace = ecart(page, "n1", "n2")

    dossier(page, "n1").click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    montre(page, projet)                                           # rien n'est encore choisi : le dossier du projet
    assert sortes(page) == [TEXTE, TOUS]
    expect(page.locator(".fb-place").first).to_have_text("Projet")
    expect(page.locator(".fb-place").first).to_have_attribute("data-path", projet)
    expect(page.locator(".fb-row.file")).to_have_count(0)          # ni project.json ni le VI : ce ne sont pas des textes
    aller(page, banc)
    expect(page.locator(".fb-row[data-name] .fb-name")).to_have_text(["sorties", "mesures.csv", "notes.txt"])
    ligne(page, "notes.txt").click()
    ok(page).click()
    fermee(page)
    chemin = os.path.join(banc, "notes.txt")
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text(f'"{chemin}"')
    assert page.locator('.node[data-id="n1"] .nt-value').text_content().endswith('notes.txt"')
    assert abs(ecart(page, "n1", "n2") - espace) < 0.5
    assert box_of(page.locator('.node[data-id="n1"] > .body'))["x"] >= box_of(page.locator("#canvas"))["x"] + 19
    expect(page.locator(".path-pick")).to_have_count(1)
    # La fiche : la valeur, « Parcourir… », et ce que l'entrée attend.
    expect(page.locator('#inspector [data-key="value"]')).to_have_value(chemin)
    expect(page.locator("#inspector .insp-browse .insp-hint")).to_have_text("Un fichier existant, pour l'entrée « chemin » de « Lire un fichier texte ».")
    expect_no_error(page)
    assert output(page) == ["Bonjour du banc"]

    # Annuler : la valeur d'avant, et la constante à sa place d'avant.
    page.locator('.node[data-id="n1"] > .body').click(position={"x": 6, "y": 6})
    page.keyboard.press("Control+z")
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text('""')
    assert abs(ecart(page, "n1", "n2") - espace) < 0.5
    page.keyboard.press("Control+y")
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text(f'"{chemin}"')

    # « Parcourir… » repart du fichier choisi : son dossier, et lui sélectionné. Échap ne change rien.
    page.locator('#inspector [data-key="browse-path"]').click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    montre(page, banc)
    expect(ligne(page, "notes.txt")).to_have_class("fb-row file selected")
    ligne(page, "mesures.csv").click()
    page.keyboard.press("Escape")
    fermee(page)
    assert valeur(page, "n1") == f'"{chemin}"'
    save(page)
    vi = saved_vi(srv, "Chemins", "Main")
    assert [n["props"]["value"] for n in vi["diagram"]["nodes"] if n["type"] == "const.string"] == [chemin, "seule"]


def test_choisir_le_chemin_depuis_l_entree(app):
    """Le menu d'une entrée qui attend un chemin commence par « Choisir un fichier à écrire… » : le navigateur de fichiers
    s'ouvre, et le chemin choisi arrive dans une constante posée devant l'entrée, assez loin pour ne pas la recouvrir. Un
    nom saisi sans extension prend celle de la sorte de fichiers. Le menu de la constante rouvre la boîte : pour un
    fichier qui n'existe pas encore, sur son dossier, son nom proposé."""
    srv, page = app
    banc = garnir(srv)
    prepared(srv, page, "Chemins", {"Main": ([node("n1", "file.write", 520, 200)], [])})
    page.mouse.click(*center(pin(page, "n1", "p")), button="right")
    expect(page.locator(".menu .menu-item").first).to_have_text("Choisir un fichier à écrire…")
    page.locator(".menu-item", has_text="Choisir un fichier à écrire…").click()
    boite(page, "Choisir un fichier à écrire", "pour l'entrée « chemin » de « Écrire un fichier texte »")
    assert sortes(page) == [TEXTE, TOUS]
    aller(page, os.path.join(banc, "sorties"))
    page.locator("[data-key=fb-name]").fill("journal")
    ok(page).click()
    fermee(page)
    chemin = os.path.join(banc, "sorties", "journal.txt")
    expect(page.locator(".node.k-const")).to_have_count(1)
    assert valeur(page, "n2") == f'"{chemin}"'
    expect(dossier(page, "n2")).to_have_count(1)
    assert bord_droit(page, "n2") < box_of(page.locator('.node[data-id="n1"] > .body'))["x"] - 20
    # Échap dans la boîte : rien n'est posé.
    page.mouse.click(*center(pin(page, "n1", "p")), button="right")
    page.locator(".menu-item", has_text="Choisir un fichier à écrire…").click()
    boite(page, "Choisir un fichier à écrire", "pour l'entrée « chemin » de « Écrire un fichier texte »")
    montre(page, os.path.join(banc, "sorties"))                   # là où l'on a choisi la dernière fois
    page.keyboard.press("Escape")
    fermee(page)
    expect(page.locator(".node.k-const")).to_have_count(1)

    # Le menu de la constante.
    page.locator('.node[data-id="n2"] > .body').click(position={"x": 6, "y": 6}, button="right")
    expect(page.locator(".menu .menu-item").first).to_have_text("Choisir un fichier à écrire…")
    page.locator(".menu .menu-item").first.click()
    boite(page, "Choisir un fichier à écrire", "pour l'entrée « chemin » de « Écrire un fichier texte »")
    montre(page, os.path.join(banc, "sorties"))
    expect(page.locator("[data-key=fb-name]")).to_have_value("journal.txt")
    page.locator("[data-key=fb-name]").fill("essai.log")
    ok(page).click()
    fermee(page)
    expect(page.locator('.node[data-id="n2"] > title')).to_have_text('"' + os.path.join(banc, "sorties", "essai.log") + '"')
    save(page)
    vi = saved_vi(srv, "Chemins", "Main")
    assert [(n["type"], n.get("props")) for n in vi["diagram"]["nodes"]] == [("file.write", None), ("const.string", {"value": os.path.join(banc, "sorties", "essai.log")})]
    assert [(w["from"], w["to"]) for w in vi["diagram"]["wires"]] == [(["n2", "out"], ["n1", "p"])]


def test_la_valeur_initiale_d_une_variable(app):
    """La lecture d'une variable du VI câblée sur une entrée qui attend un chemin porte le petit dossier, à droite de son
    chevron : il fait choisir la valeur initiale de la variable. La boîte convient à toutes les entrées que la variable
    nourrit — un fichier à lire et un fichier à écrire : un fichier à écrire. Une écriture n'en a pas, ni la lecture
    d'une globale, qui se règle sur la page du projet. La fiche de la variable a son bouton, quel que soit l'accès."""
    srv, page = app
    banc = garnir(srv)
    main = ([
        rd("n1", "v1", 100, 100), node("n2", "file.write", 420, 90),
        rd("n3", "v1", 100, 240), node("n4", "file.read", 420, 230), show("n5", 620, 230),
        const("n6", "string", "ailleurs.txt", 100, 360), wr("n7", "v1", 420, 360),
        rd("n8", "g1", 100, 440), node("n9", "file.list", 420, 430),
        const("n10", "string", "du texte", 100, 140),
    ], [
        wire(1, ("n1", "out"), ("n2", "p")), wire(2, ("n3", "out"), ("n4", "p")), wire(3, ("n4", "out"), ("n5", "x")),
        wire(4, ("n6", "out"), ("n7", "in")), wire(5, ("n8", "out"), ("n9", "p")), wire(6, ("n10", "out"), ("n2", "text")),
    ], [var("v1", "journal", "string", "local", "")])
    prepared(srv, page, "Chemins", {"Main": main}, globals=[var("g1", "dossier commun", "string", "global", ".")])
    expect(page.locator(".path-pick")).to_have_count(2)
    expect(dossier(page, "n1")).to_have_count(1)
    expect(dossier(page, "n3")).to_have_count(1)
    for nid in ("n1", "n3", "n7", "n8"):
        expect(page.locator(f'.node[data-id="{nid}"] .var-pick')).to_have_count(1)
    assert dossier(page, "n1").locator("title").text_content() == "Parcourir le disque pour choisir où écrire le fichier : la valeur initiale de la variable"
    # Le dossier est à droite du chevron, à l'écart de la broche.
    chevron = box_of(page.locator('.node[data-id="n1"] .var-pick .hit'))
    logo = box_of(dossier(page, "n1").locator(".hit"))
    assert chevron["x"] + chevron["width"] <= logo["x"] + 0.5 and logo["x"] + logo["width"] < bord_droit(page, "n1") - 8

    pour = "pour les entrées « chemin » de « Écrire un fichier texte » et « chemin » de « Lire un fichier texte »"
    dossier(page, "n3").click()
    boite(page, "Choisir un fichier à écrire", pour)
    assert sortes(page) == [TEXTE, TOUS]
    aller(page, banc)
    ligne(page, "notes.txt").click()
    ok(page).click()
    fermee(page)
    chemin = os.path.join(banc, "notes.txt")
    expect(page.locator('#inspector [data-key="var-default"]')).to_have_value(chemin)
    expect(page.locator("#inspector .insp-browse .insp-hint")).to_have_text("Un fichier à écrire, " + pour + ".")
    expect(page.locator(".path-pick")).to_have_count(2)

    # La fiche d'une écriture de la variable : la même définition, le même bouton.
    page.locator('.node[data-id="n7"] .nt-var').click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Écriture dans une variable locale")
    page.locator('#inspector [data-key="browse-path"]').click()
    boite(page, "Choisir un fichier à écrire", pour)
    montre(page, banc)
    expect(page.locator("[data-key=fb-name]")).to_have_value("notes.txt")     # un fichier à écrire : son nom est proposé
    ligne(page, "mesures.csv").dblclick()
    fermee(page)
    expect(page.locator('#inspector [data-key="var-default"]')).to_have_value(os.path.join(banc, "mesures.csv"))
    # La lecture d'une globale : pas de dossier, pas de bouton.
    page.locator('.node[data-id="n8"] .nt-var').click()
    expect(page.locator("#inspector .insp-kind")).to_have_text("Lecture d'une variable globale du projet")
    expect(page.locator('#inspector [data-key="browse-path"]')).to_have_count(0)
    save(page)
    assert saved_vi(srv, "Chemins", "Main")["variables"] == [{"id": "v1", "name": "journal", "type": "string", "scope": "local", "default": os.path.join(banc, "mesures.csv")}]


def test_a_travers_un_tunnel_et_par_un_sous_vi(app):
    """La valeur se suit jusqu'aux entrées : par le tunnel d'entrée d'une structure, par l'entrée d'un sous-VI et de ceux
    qu'il appelle. Ce qu'un bloc a transformé n'est plus elle : pas de dossier. La boîte dit pour quelle entrée on
    choisit, et un dossier se choisit comme tel."""
    srv, page = app
    banc = garnir(srv)
    lire = ([rd("n1", "v1", 20, 40), node("n2", "file.read", 160, 40), show("n3", 320, 40)],
            [wire(1, ("n1", "out"), ("n2", "p")), wire(2, ("n2", "out"), ("n3", "x"))], [var("v1", "fichier", "string", "in", "")])
    relais = ([rd("n1", "v1", 20, 40), node("n2", "subvi", 160, 40, vi="Lire"), rd("n3", "v2", 20, 120), node("n4", "file.list", 160, 120), show("n5", 320, 120)],
              [wire(1, ("n1", "out"), ("n2", "v1")), wire(2, ("n3", "out"), ("n4", "p")), wire(3, ("n4", "files"), ("n5", "x"))],
              [var("v1", "source", "string", "in", ""), var("v2", "où", "string", "in", "")])
    main = ([
        const("c1", "string", "", 60, 60),
        struct("n1", "while", 260, 20, 420, 140, tunnels=[("t1", "in", 50)], frames=[(
            [node("n2", "image.read", 80, 30), const("n3", "bool", True, 300, 90)],
            [wire(1, ("n1", "t1"), ("n2", "path")), wire(2, ("n3", "out"), ("n1", "stop"))],
        )]),
        const("c2", "string", os.path.join(banc, "notes.txt"), 20, 220), const("c3", "string", ".", 60, 260), node("n4", "subvi", 460, 210, vi="Relais"),
        const("c4", "string", "notes.txt", 60, 340), node("n5", "str.upper", 260, 340), node("n6", "file.size", 460, 340),
    ], [
        wire(10, ("c1", "out"), ("n1", "t1")), wire(11, ("c2", "out"), ("n4", "v1")), wire(12, ("c3", "out"), ("n4", "v2")),
        wire(13, ("c4", "out"), ("n5", "s")), wire(14, ("n5", "out"), ("n6", "p")),
    ])
    prepared(srv, page, "Chemins", {"Lire": lire, "Relais": relais, "Main": main})
    # Les entrées du sous-VI sont connues une fois le projet vérifié.
    expect(page.locator(".path-pick")).to_have_count(3)
    for nid in ("c1", "c2", "c3"):
        expect(dossier(page, nid)).to_have_count(1)

    dossier(page, "c1").click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire une image »")
    assert sortes(page) == ["Images (*.png;*.bmp;*.jpg;*.jpeg)", TOUS]
    aller(page, banc)
    expect(page.locator(".fb-row.file .fb-name")).to_have_text(["photo.png"])
    ligne(page, "photo.png").dblclick()
    fermee(page)
    expect(page.locator('.node[data-id="c1"] > title')).to_have_text('"' + os.path.join(banc, "photo.png") + '"')

    dossier(page, "c2").click()
    boite(page, "Choisir un fichier", "pour l'entrée « source » de « Relais »")
    assert sortes(page) == [TEXTE, TOUS]
    montre(page, banc)
    expect(ligne(page, "notes.txt")).to_have_class("fb-row file selected")
    page.keyboard.press("Escape")
    fermee(page)

    # Un dossier : les fichiers restent visibles, estompés, pour s'y retrouver ; le dossier sélectionné est le choix.
    dossier(page, "c3").click()
    boite(page, "Choisir un dossier", "pour l'entrée « où » de « Relais »")
    expect(page.locator("[data-key=fb-filter]")).to_be_hidden()
    aller(page, banc)
    expect(page.locator(".fb-row.file.dim")).to_have_count(3)
    expect(page.locator(".fb-row.file:not(.dim)")).to_have_count(0)
    ligne(page, "sorties").click()
    expect(page.locator(".fb-chosen-path")).to_have_text(os.path.join(banc, "sorties"))
    ok(page).click()
    fermee(page)
    expect(page.locator('.node[data-id="c3"] > title')).to_have_text('"' + os.path.join(banc, "sorties") + '"')
    expect(page.locator(".path-pick")).to_have_count(3)


def test_ecrire_le_chemin_depuis_le_dossier_du_projet(app):
    """Une case de la boîte écrit le chemin depuis le dossier du projet quand le fichier s'y trouve : « donnees/mesures.csv ».
    La boîte dit ce qui sera écrit — avant tout choix, d'après le dossier montré ; hors du projet, c'est le chemin
    complet. La case garde son réglage, et la boîte retrouve le fichier d'un chemin relatif. Lancé depuis Filaire, le
    programme le lit : il s'exécute dans le dossier du projet."""
    srv, page = app
    banc = garnir(srv)
    prepared(srv, page, "Chemins", {"Main": lecture()})
    projet = os.path.join(srv.workspace, "Chemins")
    os.makedirs(os.path.join(projet, "donnees"))
    with open(os.path.join(projet, "donnees", "mesures.csv"), "w", encoding="utf-8") as f:
        f.write("4;5;6")

    dossier(page, "n1").click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    montre(page, projet)
    case = page.locator("[data-key=fb-relative]")
    expect(case).not_to_be_checked()
    expect(page.locator(".fb-relative")).to_have_text("Écrire le chemin depuis le dossier du projet")
    expect(page.locator(".fb-note")).to_be_hidden()
    case.check()
    # Tant que rien n'est choisi, c'est le dossier montré qui compte : dans le projet, puis hors de lui.
    expect(page.locator(".fb-note")).to_have_text("Dans le projet : le chemin sera écrit depuis son dossier.")
    aller(page, banc)
    expect(page.locator(".fb-note")).to_have_text("Hors du dossier du projet : le chemin complet sera écrit.")
    page.locator(".fb-place[data-id=project]").click()
    montre(page, projet)
    ligne(page, "donnees").dblclick()
    montre(page, os.path.join(projet, "donnees"))
    expect(page.locator(".fb-note")).to_have_text("Dans le projet : le chemin sera écrit depuis son dossier.")
    ligne(page, "mesures.csv").click()
    expect(page.locator(".fb-note")).to_have_text("Sera écrit : " + os.path.join("donnees", "mesures.csv"))
    case.uncheck()
    expect(page.locator(".fb-note")).to_be_hidden()
    case.check()
    expect(page.locator(".fb-note")).to_have_text("Sera écrit : " + os.path.join("donnees", "mesures.csv"))
    # Hors du projet : le chemin complet.
    aller(page, banc)
    ligne(page, "notes.txt").click()
    expect(page.locator(".fb-note")).to_have_text("Hors du dossier du projet : le chemin complet sera écrit.")
    page.locator(".fb-place[data-id=project]").click()
    montre(page, projet)
    ligne(page, "donnees").dblclick()
    montre(page, os.path.join(projet, "donnees"))
    ligne(page, "mesures.csv").dblclick()
    fermee(page)
    relatif = os.path.join("donnees", "mesures.csv")
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text(f'"{relatif}"')
    expect_no_error(page)
    assert output(page) == ["4;5;6"]

    # La boîte retrouve le fichier d'un chemin relatif, et la case est restée cochée.
    dossier(page, "n1").click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    montre(page, os.path.join(projet, "donnees"))
    expect(ligne(page, "mesures.csv")).to_have_class("fb-row file selected")
    expect(case).to_be_checked()
    expect(page.locator(".fb-note")).to_have_text("Sera écrit : " + relatif)
    aller(page, banc)
    ligne(page, "notes.txt").dblclick()
    fermee(page)
    expect(page.locator('.node[data-id="n1"] > title')).to_have_text('"' + os.path.join(banc, "notes.txt") + '"')


def test_la_commande_d_un_chemin_sur_la_face_avant(app):
    """Sur la face-avant, la commande d'une entrée que lit un bloc qui attend un chemin a le même petit dossier, à droite
    de son champ ; une autre chaîne n'en a pas. Le fichier choisi est la valeur de la commande : « Exécuter ce VI » le
    lit."""
    srv, page = app
    banc = garnir(srv)
    main = ([rd("n1", "v1", 60, 100), node("n2", "file.read", 320, 90), wr("n3", "v2", 520, 100), rd("n4", "v3", 60, 220), show("n5", 320, 210)],
            [wire(1, ("n1", "out"), ("n2", "p")), wire(2, ("n2", "out"), ("n3", "in")), wire(3, ("n4", "out"), ("n5", "x"))],
            [var("v1", "fichier", "string", "in", ""), var("v2", "contenu", "string", "out", ""), var("v3", "titre", "string", "in", "essai")])
    prepared(srv, page, "Chemins", {"Main": main})
    expect(dossier(page, "n1")).to_have_count(1)
    face(page)
    expect(page.locator(".fe-browse")).to_have_count(1)
    bouton = item(page, "v1").locator(".fe-browse")
    expect(bouton).to_have_attribute("title", "Parcourir le disque pour choisir un fichier")
    champ = item(page, "v1").locator("input.fe-box")
    # Le dossier est à droite du champ, sur la même ligne.
    a, b = box_of(champ), box_of(bouton)
    assert a["x"] + a["width"] <= b["x"] + 2 and abs((a["y"] + a["height"] / 2) - (b["y"] + b["height"] / 2)) < 2

    bouton.click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    assert sortes(page) == [TEXTE, TOUS]
    aller(page, banc)
    ligne(page, "notes.txt").dblclick()
    fermee(page)
    expect(champ).to_have_value(os.path.join(banc, "notes.txt"))
    execute(page)
    assert lu(page, "v2") == "Bonjour du banc"
    # Une saisie reste permise, et le dossier repart d'elle.
    champ.fill(os.path.join(banc, "mesures.csv"))
    champ.press("Enter")
    bouton.click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    montre(page, banc)
    expect(ligne(page, "mesures.csv")).to_have_class("fb-row file selected")
    ok(page).click()
    fermee(page)
    execute(page)
    assert lu(page, "v2") == "1;2;3"
