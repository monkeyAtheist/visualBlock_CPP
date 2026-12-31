"""Les fichiers du disque dans une IHM (après la 0.62), à l'écran, joués par Chromium : l'explorateur de fichiers, et le petit
dossier au bout d'un champ de texte.

Dans la fenêtre d'un programme, qui lit le disque pour sa page : ce que l'explorateur montre d'un dossier, ce qu'on y fait à la
souris et au clavier, ce que le diagramme y écrit, le dossier dont on ne sort pas, un dossier qui change ou qui manque ; sous un
Windows que l'essai joue, les lecteurs et la casse. Les champs qui ont un petit dossier, la boîte de la page, celle du système.
Sur la face-avant d'un VI exécuté seul. Dans l'onglet « IHM » : la palette, la fiche, le format du modèle, l'aperçu et son
disque d'exemple. L'aide.

Le diagramme et les mêmes gestes dans la fenêtre de bureau : tests/test_vue_bureau_fichiers.py ; ce que lit le disque lui-même :
tests/test_disk_transport.py ; ce que la page calcule : tests/editeur.test.mjs.

    python3 -m pytest tests/test_ui_fichiers.py
"""
import json
import os
import pathlib
import re
import shutil

import pytest
from playwright.sync_api import expect

from test_core import cli
from test_disk_transport import dossier
from test_ui import app, browser, saved_vi  # noqa: F401
from test_ui_chemins import boite
from test_ui_elements import cles, regle_la_face
from test_ui_face_avant import choisit as choisit_sur_la_face
from test_ui_face_avant import ecrit, execute, face, item, modifier, utiliser
from test_ui_structures import save
from test_ui_vue_apercu import apercu, journal
from test_ui_vue_apercu import ligne as reglage
from test_ui_vue_dessinee import canevas, choisit, dessine_dans, element, enregistre, fiche, pose, regle, sur_le_disque
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_bureau_fichiers import TEXTES, diagramme, lignes_de_la_page, programme_des_fichiers


# --- le programme de ces essais ------------------------------------------------------------------------------------------------

def explorateur(ident, x, y, w=440, h=280, var="fichier", **plus):
    return {"id": ident, "kind": "files", "var": var, "x": x, "y": y, "w": w, "h": h, "hideLabel": True, "root": "Mesures", **plus}


def champ(ident, x, y, w=210, **plus):
    return {"id": ident, "kind": "text", "var": ident, "x": x, "y": y, "w": w, "hideLabel": True, **plus}


ELEMENTS = [explorateur("x", 10, 10), explorateur("garde", 460, 10, w=300, above=False), explorateur("dossiers", 770, 10, w=230, h=140, var="rep", pick="folder", above=False),
            explorateur("sortes", 770, 160, w=230, h=130, var="autre", files="Mesures|*.csv|Images|*.png", details=False), explorateur("absent", 10, 300, w=300, h=100, root="tard", above=False),
            explorateur("ici", 320, 300, w=200, h=100, var="autre", root=""), {"id": "bas", "kind": "files", "var": "autre", "x": 530, "y": 300, "h": 100, "w": 230, "label": "Relevés", "root": "Mesures/archives"},
            champ("lire", 10, 420), champ("ecrire", 230, 420), champ("lister", 450, 420), champ("nommer", 670, 420, border="#8a2be2"), champ("libre", 10, 460), champ("cible", 230, 460, w=260, browse="none"), {**champ("vers", 500, 460, w=160, browse="none"), "var": "rep"},
            {"id": "aller", "kind": "button", "var": "aller", "x": 670, "y": 456, "w": 100}, {"id": "fin", "kind": "button", "var": "arreter", "x": 900, "y": 456, "w": 100, "text": "Arrêter"},
            {"id": "trier", "kind": "button", "var": "trier", "x": 10, "y": 572, "w": 100},
            *(champ("lu_" + nom, 10 + 250 * (k % 4), 500 + 34 * (k // 4), w=240) for k, (nom, _, _) in enumerate(TEXTES[:8])),
            # Deux autres fenêtres, fermées tant qu'on ne les ouvre pas : l'une s'affiche dans celle du programme, l'autre a sa page.
            {"id": "va_dedans", "kind": "goto", "to": "#Dedans", "text": "Dedans", "x": 775, "y": 456, "w": 60}, {"id": "va_apart", "kind": "goto", "to": "#Apart", "text": "À part", "x": 838, "y": 456, "w": 58},
            *[e for nom, parent in (("Dedans", {"parent": "!main"}), ("Apart", {})) for e in (
                {"id": nom, "kind": "popup", **parent, "x": 0, "y": 700 if parent else 1000, "w": 460, "h": 250},
                {**explorateur("x_" + nom, 10, 10, h=190), "in": nom}, {**champ("lire_" + nom, 10, 210), "var": "lire", "in": nom})]]


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    d = programme_des_fichiers(tmp_path_factory.mktemp("fichiers"), "Fichiers", "web", ELEMENTS, w=1010)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-3000:]
    code, out = cli("build", d)
    assert code == 0, out[-3000:]
    return os.path.join(d, "build", "bin", "Fichiers")


@pytest.fixture
def ouvre(programme, fenetre, tmp_path):  # noqa: F811
    """Ouvre la page du programme, lancé depuis le dossier de l'essai : « Mesures », d'où partent ses explorateurs, y est."""
    lance = tmp_path / "lance"
    lance.write_text(f"#!/bin/sh\ncd '{tmp_path}' && exec '{programme}' \"$@\"\n")
    lance.chmod(0o755)

    def ouvrir(*args, **options):
        i, page, problemes = fenetre(str(lance), *args, largeur=1010, hauteur=620, **options)
        expect(element(page, "x").locator(".fe-files")).to_be_visible()
        return i, page, problemes
    return ouvrir


def montre(boite_):
    """Ce que montre un explorateur : le dossier, son chemin, ses lignes (nom, dossier ou non, date, taille), le repère, ce qui est
    choisi, sa note."""
    return boite_.evaluate("""(e) => {
        const dit = (x, s) => x.querySelector(s)?.textContent ?? '';
        const lignes = [...e.querySelectorAll('.fx-row')].sort((a, b) => a.dataset.row - b.dataset.row);
        return { folder: e.querySelector('.fe-files').dataset.folder, steps: [...e.querySelectorAll('.fx-step')].map((x) => x.textContent), rises: !e.querySelector('.fx-up').disabled,
                 rows: lignes.map((r) => [dit(r, '.fx-name'), r.classList.contains('dir'), dit(r, '.fx-date'), dit(r, '.fx-size')]),
                 at: dit(e, '.fx-row.cur .fx-name'), chosen: dit(e, '.fx-row.on .fx-name'), note: dit(e, '.fe-note'), trouble: !!e.querySelector('.fx-trouble'), scroll: e.querySelector('.fx-list').scrollTop };
    }""")


def vu(page, nom):
    return montre(element(page, nom))


def ligne(page, nom, fichier):
    return element(page, nom).locator(f'.fx-row[data-name="{fichier}"]')


def lu(page, nom):
    """L'indicateur où le diagramme recopie ce texte."""
    return element(page, "lu_" + nom).locator("output")


def mene(page, chemin):
    """Fait écrire ce chemin par le diagramme dans la variable des explorateurs."""
    saisie = element(page, "cible").locator("input")
    saisie.fill(chemin)
    saisie.press("Enter")
    expect(saisie).to_have_value(chemin)
    element(page, "aller").locator("button").click()
    expect(lu(page, "fichier")).to_have_text(chemin)


# --- l'explorateur, dans la fenêtre du programme --------------------------------------------------------------------------------

def test_ce_que_montre_un_explorateur(ouvre, tmp_path):
    """Les dossiers, puis les fichiers, dans l'ordre des noms ; leur date et leur taille si la largeur le permet ; ce que ses réglages
    en gardent. Les étapes du chemin, depuis la racine ou depuis le dossier dont on ne sort pas ; ce qu'il dit d'un dossier vide, ou
    qui ne se lit pas."""
    d = dossier(tmp_path)
    _, page, _ = ouvre()
    expect(ligne(page, "x", "notes.txt")).to_be_visible()
    for nom, attendu in (("x", lignes_de_la_page(d)), ("garde", lignes_de_la_page(d, large=300)), ("dossiers", lignes_de_la_page(d, dossiers=True, large=230)), ("sortes", lignes_de_la_page(d, "Mesures|*.csv|Images|*.png", details=False))):
        assert vu(page, nom)["rows"] == attendu, nom
    x, garde = vu(page, "x"), vu(page, "garde")
    assert [r[0] for r in x["rows"]] == ["ailleurs", "archives", "Réglages", "essai 1.csv", "Essai 2.csv", "essai 10.csv", "été.txt", "notes.txt", "Zone.txt"]
    assert re.fullmatch(r"\d\d/\d\d/2026 \d\d:\d\d", x["rows"][3][2]) and x["rows"][3][3] == "10 octets" and garde["rows"][3][2:] == ["", "10 octets"]
    assert (x["folder"], x["steps"], x["rises"]) == (str(d), ["/", *str(d).strip("/").split("/")], True) and (garde["folder"], garde["steps"], garde["rises"]) == (str(d), ["Mesures"], False)
    assert (vu(page, "bas")["note"], vu(page, "ici")["folder"]) == ("dossier vide", str(tmp_path))
    assert (vu(page, "absent")["note"], vu(page, "absent")["trouble"], vu(page, "absent")["steps"], vu(page, "absent")["rises"]) == (f"Dossier introuvable : {tmp_path}/tard", True, ["tard"], False)
    assert element(page, "bas").locator(".fe-label").inner_text() == "Relevés"
    pale = [element(page, nom).locator(".fx-up").evaluate("(e) => getComputedStyle(e).opacity") for nom in ("x", "garde")]
    assert pale[0] == "1" and float(pale[1]) < 0.5                                                    # il n'y a pas où remonter
    plein = element(page, "x").evaluate("(e) => ['Réglages', 'notes.txt'].map((n) => getComputedStyle(e.querySelector(`.fx-row[data-name=\"${n}\"] > .fb-ic`)).fill !== 'none')")
    assert plein == [True, False]                                                                     # la vignette d'un dossier est pleine
    # La fin d'un long chemin, à droite de sa barre.
    barre = element(page, "x").locator(".fx-steps")
    assert barre.evaluate("(e) => e.scrollWidth <= e.clientWidth || e.scrollLeft + e.clientWidth >= e.scrollWidth - 1")
    # Pour qui ne voit pas l'écran : une liste, son nom, ses lignes.
    liste = element(page, "bas").locator(".fx-list")
    assert (liste.get_attribute("role"), liste.get_attribute("aria-label")) == ("listbox", "Relevés")
    assert ligne(page, "x", "notes.txt").get_attribute("role") == "option"


def test_on_s_y_promene(ouvre, tmp_path):
    """Un clic choisit un fichier : la variable reçoit son chemin complet. Un double clic, Entrée ouvrent un dossier ; une étape du chemin,
    le bouton du haut, Retour arrière et Alt+Haut remontent, le repère sur le dossier d'où l'on vient. Les flèches et des lettres
    choisissent. Gardé dans son dossier, un explorateur ne remonte pas plus haut ; un dossier se choisit d'un clic. Un nom que la
    place coupe se lit en entier au passage de la souris."""
    d = dossier(tmp_path)
    long_ = "relevé des essais du banc, seconde semaine de décembre, salle 12.txt"
    (d / "Réglages" / "gain.txt").write_text("2")
    (d / "Réglages" / long_).write_text("3")
    for k in range(40):
        (d / f"suite {k}").touch()
    _, page, _ = ouvre()
    ligne(page, "x", "essai 1.csv").click()
    expect(lu(page, "fichier")).to_have_text(f"{d}/essai 1.csv")
    expect(ligne(page, "x", "essai 1.csv")).to_have_class(re.compile(r"\bon\b"))
    assert ligne(page, "x", "essai 1.csv").get_attribute("aria-selected") == "true"
    fonds = element(page, "garde").evaluate("(e) => Object.fromEntries([...e.querySelectorAll('.fx-row')].map((r) => [r.dataset.name, getComputedStyle(r).backgroundColor]))")
    assert fonds.pop("essai 1.csv") not in fonds.values() and len(set(fonds.values())) == 1            # elle seule a son fond
    expect(ligne(page, "garde", "essai 1.csv")).to_have_class(re.compile(r"\bon\b"))                # la même variable
    ligne(page, "x", "Réglages").dblclick()
    expect(ligne(page, "x", "gain.txt")).to_be_visible()
    assert vu(page, "x")["steps"][-2:] == ["Mesures", "Réglages"] and vu(page, "x")["chosen"] == "" and lu(page, "fichier").inner_text() == f"{d}/essai 1.csv"
    for nom, bulle in ((long_, long_), ("gain.txt", None)):
        ligne(page, "x", nom).hover()
        assert ligne(page, "x", nom).locator(".fx-name").get_attribute("title") == bulle
    element(page, "x").locator(".fx-step").nth(-2).click()
    expect(ligne(page, "x", "Réglages")).to_have_class(re.compile(r"\bcur\b"))
    assert (vu(page, "x")["at"], vu(page, "x")["chosen"]) == ("Réglages", "essai 1.csv")
    element(page, "x").locator(".fx-up").click()
    expect(ligne(page, "x", "Mesures")).to_have_class(re.compile(r"\bcur\b"))
    liste = element(page, "x").locator(".fx-list")
    liste.focus()
    page.keyboard.press("Enter")
    expect(ligne(page, "x", "notes.txt")).to_be_attached()
    page.keyboard.press("Home")
    anneaux = element(page, "x").evaluate("(e) => [...e.querySelectorAll('.fx-row')].filter((r) => getComputedStyle(r).outlineStyle === 'solid').map((r) => r.dataset.name)")
    assert anneaux == ["ailleurs"]                                                                    # au clavier, le repère a son anneau
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(lu(page, "fichier")).to_have_text(f"{d}/Essai 2.csv")
    page.keyboard.press("End")
    expect(lu(page, "fichier")).to_have_text(f"{d}/Zone.txt")
    assert vu(page, "x")["scroll"] > 700 and liste.get_attribute("aria-activedescendant") == ligne(page, "x", "Zone.txt").get_attribute("id")
    page.keyboard.press("PageUp")
    page_ = re.compile(rf"^{re.escape(str(d))}/suite \d+$")
    expect(lu(page, "fichier")).to_have_text(page_)                                                  # une page plus haut
    page.keyboard.press("PageDown")
    expect(lu(page, "fichier")).to_have_text(f"{d}/Zone.txt")
    page.keyboard.type("ete")
    expect(lu(page, "fichier")).to_have_text(f"{d}/été.txt")
    page.wait_for_timeout(800)
    page.keyboard.type("re")
    assert vu(page, "x")["at"] == "Réglages"
    page.keyboard.press("Enter")
    expect(ligne(page, "x", "gain.txt")).to_be_visible()
    page.keyboard.press("Backspace")
    expect(ligne(page, "x", "Réglages")).to_have_class(re.compile(r"\bcur\b"))
    page.keyboard.press("Alt+ArrowUp")
    expect(ligne(page, "x", "Mesures")).to_be_visible()
    # Celui dont on ne sort pas ; un dossier se choisit, et s'ouvre.
    assert element(page, "dossiers").locator(".fx-up").is_disabled()
    ligne(page, "dossiers", "Réglages").click()
    expect(lu(page, "rep")).to_have_text(f"{d}/Réglages")
    element(page, "dossiers").locator(".fx-list").press("Backspace")
    ligne(page, "dossiers", "Réglages").dblclick()
    expect(element(page, "dossiers").locator(".fe-note")).to_have_text("aucun dossier")
    element(page, "dossiers").locator(".fx-up").click()
    expect(ligne(page, "dossiers", "Réglages")).to_have_class(re.compile(r"\bon\b"))
    assert vu(page, "dossiers")["folder"] == str(d) and element(page, "dossiers").locator(".fx-up").is_disabled()


def test_le_programme_y_mene(ouvre, tmp_path):
    """Un chemin que le diagramme écrit ouvre son dossier, et montre sa ligne, choisie ; un chemin relatif part du dossier du programme.
    Un chemin qui ne mène nulle part ne bouge rien ; on ne sort pas du dossier de départ quand il le dit, et l'écrire y ramène."""
    d = dossier(tmp_path)
    (d / "Réglages" / "gain.txt").write_text("2")
    for k in range(40):
        (d / f"suite {k}").touch()
    _, page, _ = ouvre()
    expect(ligne(page, "x", "notes.txt")).to_be_attached()
    ou = lambda: [(v["folder"], v["chosen"]) for v in (vu(page, "x"), vu(page, "garde"))]  # noqa: E731
    mene(page, f"{d}/notes.txt")
    expect(ligne(page, "garde", "notes.txt")).to_have_class(re.compile(r"\bon\b"))
    element(page, "garde").locator(".fx-list").focus()                                                 # le clavier y arrive sur la ligne choisie
    assert vu(page, "garde")["at"] == "notes.txt"
    mene(page, f"{d}/Réglages/gain.txt")
    expect(ligne(page, "x", "gain.txt")).to_have_class(re.compile(r"\bon\b"))
    expect(ligne(page, "garde", "gain.txt")).to_have_class(re.compile(r"\bon\b"))
    mene(page, "Mesures/./archives/../Zone.txt")
    expect(ligne(page, "x", "Zone.txt")).to_have_class(re.compile(r"\bon\b"))
    expect(ligne(page, "garde", "Zone.txt")).to_be_visible()                                         # loin en bas : la liste y a défilé
    assert ou() == [(str(d), "Zone.txt")] * 2
    mene(page, f"{d}/ailleurs")
    expect(element(page, "x").locator(".fx-list")).to_have_js_property("scrollTop", vu(page, "x")["scroll"])
    mene(page, f"{tmp_path}/lance")
    expect(ligne(page, "x", "lance")).to_have_class(re.compile(r"\bon\b"))
    assert ou() == [(str(tmp_path), "lance"), (str(d), "")]
    mene(page, "/n/existe/pas.txt")
    page.wait_for_timeout(300)
    assert ou() == [(str(tmp_path), ""), (str(d), "")] and vu(page, "x")["note"] == ""
    # Celui où l'on choisit un dossier : le dossier dont on ne sort pas n'a pas de ligne ; l'écrire y ramène.
    ligne(page, "dossiers", "Réglages").dblclick()
    expect(element(page, "dossiers").locator(".fe-note")).to_have_text("aucun dossier")
    saisie = element(page, "vers").locator("input")
    saisie.fill(str(d))
    saisie.press("Enter")
    expect(ligne(page, "dossiers", "Réglages")).to_be_visible()
    assert (vu(page, "dossiers")["folder"], vu(page, "dossiers")["chosen"]) == (str(d), "")


def test_le_dossier_est_relu(ouvre, tmp_path):
    """Un fichier qu'on vient d'écrire y paraît tout seul, sans que le repère ni le défilement ne bougent ; un dossier de départ qui
    manquait se montre dès qu'il est là ; un dossier effacé reste tel qu'on l'a vu, et l'explorateur dit qu'il n'y a plus où remonter."""
    d = dossier(tmp_path)
    (tmp_path / "parti" / "dedans").mkdir(parents=True)
    (tmp_path / "parti" / "dedans" / "reste.txt").touch()
    for k in range(30):
        (d / f"suite {k:02}").touch()
    (d / "archives" / "vieux.txt").touch()
    _, page, _ = ouvre()
    for nom in ("parti", "dedans"):
        ligne(page, "ici", nom).dblclick()
    expect(ligne(page, "ici", "reste.txt")).to_be_visible()
    shutil.rmtree(tmp_path / "parti")
    element(page, "ici").locator(".fx-up").click()
    expect(element(page, "ici").locator(".fx-trouble")).to_have_text(f"Dossier introuvable : {tmp_path}/parti")
    assert (vu(page, "ici")["folder"], [r[0] for r in vu(page, "ici")["rows"]]) == (f"{tmp_path}/parti/dedans", ["reste.txt"])
    ligne(page, "x", "notes.txt").click()
    element(page, "x").locator(".fx-list").press("End")
    avant = vu(page, "x")
    (d / "suite 200").touch()
    (tmp_path / "tard").mkdir()
    (tmp_path / "tard" / "a.txt").touch()
    os.remove(d / "archives" / "vieux.txt")
    (d / "archives").rmdir()
    expect(ligne(page, "x", "suite 200")).to_be_attached(timeout=8000)
    apres = vu(page, "x")
    assert (apres["at"], apres["chosen"]) == (avant["at"], avant["chosen"]) == ("Zone.txt", "Zone.txt") and avant["scroll"] > 500 and abs(apres["scroll"] - avant["scroll"]) <= 24
    assert vu(page, "bas")["rows"] == [["vieux.txt", False, "", "0 octets"]]
    expect(ligne(page, "absent", "a.txt")).to_be_visible(timeout=15000)
    assert (vu(page, "absent")["folder"], vu(page, "absent")["steps"], vu(page, "absent")["note"]) == (f"{tmp_path}/tard", ["tard"], "")
    mene(page, f"{tmp_path}/tard/a.txt")                                                             # et la valeur y mène
    expect(ligne(page, "absent", "a.txt")).to_have_class(re.compile(r"\bon\b"))


def test_un_reglage_que_le_diagramme_ecrit(ouvre, tmp_path):
    """Les sortes de fichiers que le diagramme demande s'appliquent aussitôt : l'explorateur se refait, et reste dans le dossier où l'on
    est."""
    d = dossier(tmp_path)
    for nom in ("gain.csv", "gain.txt"):
        (d / "Réglages" / nom).touch()
    _, page, _ = ouvre()
    ligne(page, "x", "Réglages").dblclick()
    expect(ligne(page, "x", "gain.txt")).to_be_visible()
    element(page, "trier").locator("button").click()
    expect(ligne(page, "x", "gain.txt")).to_have_count(0)
    expect(ligne(page, "x", "gain.csv")).to_be_visible()
    assert (vu(page, "x")["folder"], [r[0] for r in vu(page, "x")["rows"]]) == (f"{d}/Réglages", ["gain.csv"])


def windows(page, demandes, boite=None):
    """Joue un programme de Windows : deux lecteurs, un dossier ; ce que la page demande va dans « demandes ». boite : ce que répond la
    boîte des fichiers du système, ou rien s'il n'en a pas."""
    arbre = {"": ([("C:", 0), ("D:", 0)], []), "C:\\": ([("Mesures", 1798466700), ("Users", 1798466700)], []), "C:\\Mesures": ([("Été", 1798466700)], [("essai.csv", 5000000000, 1798466700), ("Notes.TXT", 3, 1798466700)]),
             "C:\\Mesures\\Été": ([], [("juin.csv", 1, 1798466700)]), "D:\\": ([], [])}

    def reponds(route):
        quoi, corps = route.request.url.split("?")[0].rsplit("/", 1)[1], json.loads(route.request.post_data or "{}")
        demandes.append((quoi, corps))
        if quoi == "places":
            dit = {"ok": True, "places": [{"id": "root", "path": "C:\\"}, {"id": "root", "path": "D:\\"}], "sep": "\\", "here": "C:\\Mesures", "box": boite is not None}
        elif quoi == "browse":
            dit = boite(corps)
        else:
            chemin = re.sub(r"(?<=[^\\.])\.(?=\\|$)", "", corps["path"].replace("/", "\\"))     # Windows laisse tomber le point qui finit un nom
            chemin = "C:\\Mesures" if chemin in (".", "Mesures") else chemin
            vrai = next((k for k in arbre if k.lower() == chemin.lower()), None)
            if vrai is None:
                dit = {"ok": False, "error": f"Dossier introuvable : {chemin}"}
            else:
                dirs, files = arbre[vrai]
                haut = "" if vrai in ("", "C:\\", "D:\\") else vrai.rsplit("\\", 1)[0]
                dit = {"ok": True, "path": vrai, "parent": haut + "\\" if haut == "C:" else haut, "top": vrai == "", "dirs": [{"name": n, "mtime": t} for n, t in dirs],
                       "files": [{"name": n, "size": s, "mtime": t} for n, s, t in files], "truncated": False, "stamp": vrai}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(dit))
    page.route(re.compile(r"/(places|files|browse)\?"), reponds)


def test_comme_sous_windows(ouvre, tmp_path):
    """Sous Windows : « Ce PC » précède les étapes du chemin, et montre les lecteurs ; un lecteur s'ouvre et se remonte. Un chemin écrit
    avec des « / », dans une autre casse, ou qui finit un nom de dossier par un point, mène au même endroit."""
    demandes = []
    _, page, _ = ouvre(avant=lambda p: windows(p, demandes))
    expect(ligne(page, "x", "essai.csv")).to_be_visible()
    assert vu(page, "x")["steps"] == ["Ce PC", "C:", "Mesures"] and vu(page, "garde")["steps"] == ["Mesures"]
    assert vu(page, "x")["rows"][1][3] == "4,7\u00a0Go"
    ligne(page, "x", "essai.csv").click()
    expect(lu(page, "fichier")).to_have_text("C:\\Mesures\\essai.csv")
    mene(page, "c:/mesures/ÉTÉ/JUIN.csv")
    expect(ligne(page, "x", "juin.csv")).to_have_class(re.compile(r"\bon\b"))
    expect(ligne(page, "garde", "juin.csv")).to_have_class(re.compile(r"\bon\b"))
    mene(page, "C:/Mesures./notes.txt")                                                              # le disque nomme ce dossier « Mesures »
    expect(ligne(page, "x", "Notes.TXT")).to_have_class(re.compile(r"\bon\b"))
    element(page, "x").locator(".fx-step").first.click()
    expect(ligne(page, "x", "D:")).to_be_visible()
    assert (vu(page, "x")["steps"], vu(page, "x")["rises"], vu(page, "x")["at"]) == (["Ce PC"], False, "C:")
    ligne(page, "x", "D:").dblclick()
    expect(element(page, "x").locator(".fe-note")).to_have_text("dossier vide")
    assert (vu(page, "x")["folder"], vu(page, "x")["steps"], demandes[-1][1]["path"]) == ("D:\\", ["Ce PC", "D:"], "D:\\")
    element(page, "x").locator(".fx-up").click()
    expect(ligne(page, "x", "D:")).to_have_class(re.compile(r"\bcur\b"))


# --- le petit dossier d'un champ, dans la fenêtre du programme --------------------------------------------------------------------

def test_les_champs_qui_ont_un_petit_dossier(ouvre, tmp_path):
    """Le texte que le diagramme donne à un bloc de fichiers a son petit dossier, sans qu'on le demande ; il dit ce qu'on y choisit.
    « Aucun » l'ôte. Il ouvre la boîte de la page, quand le système n'en a pas : ce qu'on y choisit est la valeur du champ."""
    d = dossier(tmp_path)
    _, page, _ = ouvre()
    bouton = lambda nom: element(page, nom).locator(".fe-browse")  # noqa: E731
    dits = {nom: bouton(nom).get_attribute("title") if bouton(nom).count() else None for nom in ("lire", "ecrire", "lister", "nommer", "libre", "cible", "lu_lire")}
    assert dits == {"lire": "Parcourir le disque pour choisir un fichier", "ecrire": "Parcourir le disque pour choisir où écrire le fichier", "lister": "Parcourir le disque pour choisir un dossier",
                    "nommer": "Parcourir le disque pour choisir un fichier ou un dossier", "libre": None, "cible": None, "lu_lire": None}
    # Collé au champ, de sa hauteur, sans en dépasser.
    cadre, petit = element(page, "lire").locator("input").bounding_box(), bouton("lire").bounding_box()
    assert abs(petit["x"] + 2 - (cadre["x"] + cadre["width"])) <= 1 and abs(petit["height"] - cadre["height"]) <= 1 and petit["x"] + petit["width"] <= 10 + 210 + 0.5, (cadre, petit)
    bords = [element(page, nom).locator(quoi).evaluate("(e) => getComputedStyle(e).borderTopColor") for nom in ("nommer", "lire") for quoi in ("input", ".fe-browse")]
    assert bords[:2] == ["rgb(138, 43, 226)"] * 2 and bords[2] == bords[3] != bords[0], bords          # et de sa bordure, réglée ou non
    bouton("lire").click()
    boite = page.locator(".dialog")
    expect(boite).to_contain_text("Choisir un fichier")
    expect(boite).to_contain_text("Fichiers texte")                                                # la sorte de fichiers du bloc « Lire un fichier texte »
    page.keyboard.press("Escape")
    expect(boite).to_have_count(0)
    assert lu(page, "lire").inner_text() == ""
    saisie = element(page, "lire").locator("input")
    saisie.fill("Mesures/notes.txt")
    saisie.press("Enter")
    bouton("lire").click()                                                                          # elle s'ouvre là où l'on était
    expect(boite.get_by_text("Zone.txt")).to_be_visible()
    boite.get_by_text("Zone.txt").dblclick()
    expect(lu(page, "lire")).to_have_text(f"{d}/Zone.txt")
    expect(saisie).to_have_value(f"{d}/Zone.txt")
    # D'un chemin plus long que le champ, on lit la fin : quand on le quitte, et quand il vient du programme.
    fin = lambda s: s.evaluate("(e) => [e.scrollWidth > e.clientWidth + 20, Math.abs(e.scrollWidth - e.clientWidth - e.scrollLeft) <= 1]")  # noqa: E731
    saisie.click()
    saisie.press("Home")
    saisie.press("Tab")
    page.wait_for_function("(e) => e.scrollLeft > 0", arg=saisie.element_handle())
    assert fin(saisie) == [True, True]
    element(page, "va_dedans").click()
    autre = element(page, "lire_Dedans").locator("input")
    expect(autre).to_have_value(f"{d}/Zone.txt")                                                    # il l'avait déjà, sous son onglet
    page.wait_for_function("(e) => e.scrollLeft > 0", arg=autre.element_handle())                  # sa place, il l'a à l'image suivante
    assert fin(autre) == [True, True]
    saisie.fill(f"{d}/archives/relevé 12.txt")
    saisie.press("Enter")
    expect(autre).to_have_value(f"{d}/archives/relevé 12.txt")
    assert fin(autre) == [True, True]


def test_la_boite_du_systeme_dans_la_page(ouvre, tmp_path):
    """Un système qui a sa boîte des fichiers, comme Windows, l'ouvre : la page lui dit ce qu'on choisit, le titre, les sortes de fichiers,
    ce que le champ vaut déjà, puis attend qu'on la referme. Refermée, le champ garde sa valeur ; qu'elle ne s'ouvre pas, et la page
    en ouvre une à elle."""
    demandes, reponses = [], [{"ok": True, "ticket": 1}, {"ok": True, "ticket": 1}, {"ok": True, "done": True, "path": "C:\\Mesures\\essai.csv"},
                              {"ok": True, "ticket": 2}, {"ok": True, "done": True}, {"ok": False, "none": True, "error": "pas de boîte"}]
    _, page, _ = ouvre(avant=lambda p: windows(p, demandes, lambda corps: reponses.pop(0)))
    bouton = element(page, "lire").locator(".fe-browse")
    bouton.click()
    expect(lu(page, "lire")).to_have_text("C:\\Mesures\\essai.csv")
    vues = [corps for quoi, corps in demandes if quoi == "browse"]
    assert vues == [{"kind": "open", "files": vues[0]["files"], "title": "Choisir un fichier", "value": ""}, {"ticket": 1}, {"ticket": 1}] and vues[0]["files"].startswith("Fichiers texte|*.txt")
    bouton.click()
    page.wait_for_timeout(200)
    vues = [corps for quoi, corps in demandes if quoi == "browse"]
    assert vues[3]["value"] == "C:\\Mesures\\essai.csv" and vues[4] == {"ticket": 2} and lu(page, "lire").inner_text() == "C:\\Mesures\\essai.csv" and page.locator(".dialog").count() == 0
    bouton.click()
    expect(page.locator(".dialog")).to_contain_text("Choisir un fichier")
    assert reponses == []


def test_dans_d_autres_fenetres(ouvre, tmp_path):
    """L'explorateur et le petit dossier vivent de même dans une autre fenêtre, qu'elle s'affiche dans la page ou qu'elle ait la sienne :
    ce qu'on choisit dans l'un mène les autres ; la boîte de la page s'ouvre dans la fenêtre où l'on a cliqué, et son choix se voit
    partout. Rouverte, une fenêtre montre encore où l'on est."""
    d = dossier(tmp_path)
    _, page, _ = ouvre()
    expect(element(page, "x_Dedans")).to_be_hidden()
    assert element(page, "x_Apart").count() == 0                                                     # celle qui a sa page n'est pas dans celle-ci
    element(page, "va_dedans").click()
    with page.expect_popup() as ouverte:
        element(page, "va_apart").click()
    a_part = ouverte.value
    for ou, nom in ((page, "x_Dedans"), (a_part, "x_Apart")):
        expect(ligne(ou, nom, "notes.txt")).to_be_visible()
        assert vu(ou, nom)["rows"] == lignes_de_la_page(d) and vu(ou, nom)["chosen"] == ""
    choisie = lambda ou, nom: element(ou, nom).locator(".fx-row.on .fx-name")  # noqa: E731
    ligne(a_part, "x_Apart", "notes.txt").click()
    expect(lu(page, "fichier")).to_have_text(f"{d}/notes.txt")
    for ou, nom in ((page, "x"), (page, "x_Dedans"), (a_part, "x_Apart")):
        expect(choisie(ou, nom)).to_have_text("notes.txt")
    ligne(page, "x_Dedans", "archives").dblclick()                                                  # on se promène dans l'un, les autres ne bougent pas
    expect(element(page, "x_Dedans").locator(".fe-files")).to_have_attribute("data-folder", f"{d}/archives")
    assert vu(a_part, "x_Apart")["folder"] == vu(page, "x")["folder"] == str(d)
    element(a_part, "lire_Apart").locator(".fe-browse").click()
    boite = a_part.locator(".dialog")
    expect(boite).to_contain_text("Choisir un fichier")
    assert page.locator(".dialog").count() == 0
    assert boite.evaluate("(e) => e.querySelector('.fb-pane').clientHeight - e.querySelector('.fb-cols').offsetHeight") >= 72   # trois lignes au moins, dans une fenêtre haute de 250
    boite.get_by_text("Mesures", exact=True).dblclick()
    boite.get_by_text("Zone.txt").dblclick()
    expect(lu(page, "lire")).to_have_text(f"{d}/Zone.txt")
    for ou, nom in ((page, "lire"), (page, "lire_Dedans"), (a_part, "lire_Apart")):
        expect(element(ou, nom).locator("input")).to_have_value(f"{d}/Zone.txt")
    ferme(a_part)
    with page.expect_popup() as rouverte:
        element(page, "va_apart").click()
    expect(choisie(rouverte.value, "x_Apart")).to_have_text("notes.txt")


def test_apres_la_fin_du_programme(ouvre, tmp_path):
    """Le programme a fini : ce qu'on voyait reste, et ne se règle plus ; les petits dossiers n'ouvrent plus rien."""
    d = dossier(tmp_path)
    _, page, _ = ouvre()
    ligne(page, "x", "notes.txt").click()
    expect(lu(page, "fichier")).to_have_text(f"{d}/notes.txt")
    element(page, "fin").locator("button").click()
    expect(etat_de(page)).to_have_text("Programme terminé")
    ligne(page, "x", "Zone.txt").click(force=True)
    element(page, "lire").locator(".fe-browse").click(force=True)
    page.wait_for_timeout(300)
    assert vu(page, "x")["chosen"] == "notes.txt" and len(vu(page, "x")["rows"]) == 9 and page.locator(".dialog").count() == 0


# --- sur la face-avant d'un VI ---------------------------------------------------------------------------------------------------

EXEMPLE = ["Archives", "Réglages", "essai 1.csv", "essai 2.csv", "essai 10.csv", "notes.txt", "schéma.png"]   # le disque d'exemple (sampleDisk, web/js/files.js)


def noms(boite_):
    return [r[0] for r in montre(boite_)["rows"]]


def test_sur_la_face_avant(app):  # noqa: F811
    """Un texte s'y montre aussi en explorateur de fichiers, sans que le VI change de format ; tant qu'on dispose la face, c'est un
    disque d'exemple. Le VI exécuté seul, c'est celui du poste, depuis le dossier du projet : le diagramme reçoit ce qu'on y choisit,
    et y mène. Le petit dossier d'un champ ouvre la boîte de l'éditeur, comme le diagramme l'attend, ou comme le dit sa fiche."""
    srv, page = app
    places = {"lire": (20, 20), "libre": (20, 90), "cible": (20, 160), "aller": (20, 230), "arreter": (160, 230), "lu_lire": (20, 300), "lu_libre": (20, 370), "fichier": (320, 20), "rep": (660, 20), "lu_fichier": (320, 300), "lu_rep": (320, 370)}
    noeuds, fils, variables = diagramme()
    ecrit(srv, page, "Fichiers", {"Main": (noeuds, fils, variables, [{"var": v, "x": x, "y": y} for v, (x, y) in places.items()] + [{"var": v["id"], "hidden": True} for v in variables if v["id"] not in places])})
    d = dossier(pathlib.Path(srv.workspace) / "Fichiers")
    face(page)
    modifier(page)
    x, rep = item(page, "fichier"), item(page, "rep")
    choisit_sur_la_face(page, "fichier")
    assert page.locator('#inspector [data-key="fa-style"] option').all_inner_texts() == ["Champ de texte", "Arbre", "Explorateur de fichiers"]
    regle_la_face(page, "style", "files")
    expect(x.locator(".fx-row")).to_have_count(7)
    assert noms(x) == EXEMPLE and montre(x)["folder"] == "C:\\Mesures"
    regle_la_face(page, "root", "Mesures")
    regle_la_face(page, "files", "Tableaux|*.csv")
    expect(x.locator(".fx-row")).to_have_count(5)
    choisit_sur_la_face(page, "rep")
    regle_la_face(page, "style", "files")
    regle_la_face(page, "pick", "folder")
    expect(rep.locator(".fx-row")).to_have_count(2)
    regle_la_face(page, "above", "0")
    expect(rep.locator(".fx-step")).to_have_count(1)
    assert montre(rep)["steps"] == ["Mesures"] and not montre(rep)["rises"]
    # Le petit dossier d'un champ : celui que donne le diagramme, celui qu'on demande, celui qu'on retire.
    petit = lambda nom: item(page, nom).locator(".fe-browse")  # noqa: E731
    assert [petit(nom).count() for nom in ("lire", "libre", "cible")] == [1, 0, 0]
    choisit_sur_la_face(page, "lire")
    assert page.locator('#inspector [data-key="fa-browse"] option').all_inner_texts() == ["Selon le diagramme (oui)", "Un fichier à lire", "Un fichier à écrire", "Un dossier", "Non"]
    regle_la_face(page, "browse", "none")
    expect(petit("lire")).to_have_count(0)
    regle_la_face(page, "browse", "")
    expect(petit("lire")).to_have_count(1)
    choisit_sur_la_face(page, "libre")
    expect(page.locator('#inspector [data-key="fa-browse"] option').first).to_have_text("Selon le diagramme (non)")
    regle_la_face(page, "browse", "folder")
    expect(petit("libre")).to_have_attribute("title", "Parcourir le disque pour choisir un dossier")
    save(page)
    vi = saved_vi(srv, "Fichiers", "Main")
    regles = {i["var"]: {k: v for k, v in i.items() if k not in ("var", "x", "y")} for i in vi["panel"]["items"] if not i.get("hidden") and len(i) > 3}
    assert regles == {"libre": {"browse": "folder"}, "fichier": {"style": "files", "root": "Mesures", "files": "Tableaux|*.csv"}, "rep": {"style": "files", "pick": "folder", "above": False}}, regles
    assert vi["format"] == 47, vi["format"]                                                   # celui du nœud « Propriétés » : cette forme n'en demande pas un autre
    utiliser(page)
    expect(x.locator('.fx-row[data-name="Réglages"]')).to_be_visible()
    attendues = lignes_de_la_page(d, "*.csv", large=320)
    assert montre(x)["rows"] == attendues and montre(x)["folder"] == str(d) and [r[0] for r in attendues][3:] == ["essai 1.csv", "Essai 2.csv", "essai 10.csv"]
    assert (montre(rep)["folder"], montre(rep)["steps"]) == (str(d.parent), ["Fichiers"]) and "Mesures" in noms(rep)
    # On reste dans son dossier quand la feuille se redessine : en revenant de « Modifier », à l'exécution.
    x.locator('.fx-row[data-name="archives"]').dblclick()
    expect(x.locator(".fe-note")).to_have_text("dossier vide")
    modifier(page)
    expect(x.locator(".fx-row")).to_have_count(5)
    utiliser(page)
    expect(x.locator(".fx-step.here")).to_have_text("archives")
    execute(page, "En cours…")
    expect(x.locator(".fx-step.here")).to_have_text("archives")
    x.locator(".fx-up").click()
    x.locator('.fx-row[data-name="Essai 2.csv"]').click()
    expect(item(page, "lu_fichier").locator("output")).to_have_text(f"{d}/Essai 2.csv")
    rep.locator('.fx-row[data-name="Mesures"]').click()
    expect(item(page, "lu_rep").locator("output")).to_have_text(str(d))
    champ_ = item(page, "cible").locator("input")
    champ_.fill("Mesures/Réglages/gain.csv")
    champ_.press("Enter")
    item(page, "aller").locator(".fe-key").click()
    expect(x.locator(".fx-step.here")).to_have_text("Réglages")
    assert (montre(x)["folder"], montre(x)["note"], montre(x)["chosen"]) == (f"{d}/Réglages", "dossier vide", "")
    # La boîte de l'éditeur : pour l'entrée qui attend le chemin ; pour un dossier, d'après la fiche.
    petit("lire").click()
    boite(page, "Choisir un fichier", "pour l'entrée « chemin » de « Lire un fichier texte »")
    page.locator('.fb-row[data-name="Mesures"]').dblclick()
    page.locator('.fb-row[data-name="notes.txt"]').dblclick()
    expect(item(page, "lu_lire").locator("output")).to_have_text(f"{d}/notes.txt")
    petit("libre").click()
    expect(page.locator(".fb-head h3")).to_have_text("Choisir un dossier")
    assert page.locator(".fb-sub").count() == 0 or page.locator(".fb-sub").inner_text() == ""
    page.locator('.fb-row[data-name="archives"]').click()                                     # elle s'ouvre là où l'on a choisi le dernier
    page.locator('.dialog.fb .btn.primary').click()
    expect(item(page, "lu_libre").locator("output")).to_have_text(f"{d}/archives")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")
    # Le VI ne tourne plus : ce qu'on choisit est la valeur qu'il recevra.
    x.locator(".fx-up").click()
    x.locator('.fx-row[data-name="essai 1.csv"]').click()
    expect(x.locator(".fx-row.on .fx-name")).to_have_text("essai 1.csv")
    execute(page, "En cours…")
    expect(item(page, "lu_fichier").locator("output")).to_have_text(f"{d}/essai 1.csv")
    item(page, "arreter").locator(".fe-key").click()
    expect(page.locator("#face-state")).to_have_text("Terminé")


# --- dans l'éditeur : l'onglet « IHM » --------------------------------------------------------------------------------------

def test_la_palette_et_la_fiche(atelier):  # noqa: F811
    """Sous « Commandes », « Champ de fichier » et « Explorateur de fichiers », chacun à sa taille d'office ; le canevas montre un disque
    d'exemple. La fiche d'un explorateur : son dossier de départ, qu'on peut choisir sur le disque, si l'on en sort, ce qu'on y choisit,
    les sortes de fichiers, qu'on écrit comme on les pense, la date et la taille ; celle d'un champ : son petit dossier, tant qu'il
    n'a qu'une ligne. Une vue où est un explorateur est au format 13 ; sans lui, elle revient à un plus ancien."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, vis={"Main": diagramme()}, nom="Fichiers")
    mesures = dossier(pathlib.Path(d))
    palette = page.locator('.vd-pal[data-role="control"]').evaluate_all("(l) => l.map((e) => e.innerText.trim())")
    assert palette[10:14] == ["Champ de texte", "Champ de fichier", "Explorateur de fichiers", "Arbre"], palette
    page.locator('.vd-pal[data-kind="files"]').click()
    expect(fiche(page, "vi-id")).to_have_value("explorateur1")
    x = pose(page, "explorateur1")
    assert canevas(page)["places"]["explorateur1"] == [20, 20, 320, 240] and noms(x) == EXEMPLE
    regle(page, "vi-var", "fichier")
    expect(page.locator("#inspector .insp-kind")).to_have_text("Commande — chaîne")
    assert fiche(page, "vi-kind").locator("option").all_inner_texts() == ["Champ de texte", "Arbre", "Explorateur de fichiers"]
    du_corps = cles(page)[cles(page).index("vi-hideLabel") + 1:cles(page).index("vi-onClick")]
    assert du_corps == ["vi-root", "vi-root-pick", "vi-above", "vi-pick", "vi-files", "vi-details", "vi-on"], du_corps
    # Les sortes de fichiers : « csv, png », comme on le dit ; un nom de sorte sans rien derrière ne veut rien dire, et ne se garde pas.
    regle(page, "vi-files", "csv, png")
    expect(fiche(page, "vi-files")).to_have_value("*.csv;*.png")
    expect(x.locator(".fx-row")).to_have_count(6)
    regle(page, "vi-files", "Mesures|")
    expect(fiche(page, "vi-files")).to_have_value("*.csv;*.png")
    regle(page, "vi-files", "Mesures|csv|Réglages|config.ini, .bak")
    expect(fiche(page, "vi-files")).to_have_value("Mesures|*.csv|Réglages|config.ini;*.bak")
    regle(page, "vi-details", "0")
    expect(x.locator(".fx-size")).to_have_count(0)
    # On y choisit un dossier : il n'y a plus de sortes à régler ; elles attendent.
    regle(page, "vi-pick", "folder")
    expect(fiche(page, "vi-files")).to_have_count(0)
    expect(x.locator(".fx-row")).to_have_count(2)
    regle(page, "vi-pick", "file")
    expect(fiche(page, "vi-files")).to_have_value("Mesures|*.csv|Réglages|config.ini;*.bak")
    # Le dossier de départ se choisit sur le disque ; dans celui du projet, il peut s'écrire depuis lui.
    fiche(page, "vi-root-pick").click()
    expect(page.locator(".fb-head h3")).to_have_text("Choisir un dossier")
    page.locator('[data-key="fb-relative"]').check()
    page.locator('.fb-row[data-name="Mesures"]').click()
    page.locator(".dialog.fb .btn.primary").click()
    expect(fiche(page, "vi-root")).to_have_value("Mesures")
    regle(page, "vi-above", "0")
    expect(x.locator(".fx-step")).to_have_text(["Mesures"])
    # Un champ de fichier : son petit dossier, réglé d'avance ; « Selon le diagramme » dit ce qu'il en serait.
    page.locator('.vd-pal[data-kind="text-file"]').click()
    expect(fiche(page, "vi-id")).to_have_value("texte1")
    champ_ = pose(page, "texte1")
    expect(champ_.locator(".fe-browse")).to_have_count(1)
    assert cles(page)[cles(page).index("vi-hideLabel") + 1:cles(page).index("vi-onClick")] == ["vi-browse", "vi-files", "vi-lines", "vi-when"]
    expect(fiche(page, "vi-browse")).to_have_value("open")
    parcourir = fiche(page, "vi-browse").locator("option").first
    expect(parcourir).to_have_text("Selon le diagramme (non)")
    regle(page, "vi-var", "lire")
    expect(parcourir).to_have_text("Selon le diagramme (oui)")
    assert fiche(page, "vi-files").get_attribute("placeholder").startswith("Fichiers texte|*.txt;")
    regle(page, "vi-browse", "folder")
    expect(fiche(page, "vi-files")).to_have_count(0)
    regle(page, "vi-browse", "none")
    expect(champ_.locator(".fe-browse")).to_have_count(0)
    regle(page, "vi-browse", "")
    expect(champ_.locator(".fe-browse")).to_have_attribute("title", "Parcourir le disque pour choisir un fichier")
    regle(page, "vi-lines", "3")
    expect(champ_.locator(".fe-browse")).to_have_count(0)
    expect(fiche(page, "vi-browse")).to_have_count(0)
    regle(page, "vi-lines", "1")
    expect(champ_.locator(".fe-browse")).to_have_count(1)
    enregistre(page)
    ecrits = [{"id": "explorateur1", "kind": "files", "var": "fichier", "x": 20, "y": 20, "design": "soft", "root": "Mesures", "above": False, "files": "Mesures|*.csv|Réglages|config.ini;*.bak", "details": False},
              {"id": "texte1", "kind": "text", "var": "lire", "x": 20, "y": 270, "design": "soft"}]
    assert sur_le_disque(d) == {"format": 13, "window": {"w": 640, "h": 480}, "items": ecrits}, sur_le_disque(d)
    code, out = cli("check", d)
    assert code == 0 and "avertissement" not in out, out[-2000:]
    choisit(page, "explorateur1")
    regle(page, "vi-kind", "text")
    enregistre(page)
    assert sur_le_disque(d)["format"] == 2 and sur_le_disque(d)["items"][0] == {**ecrits[0], "kind": "text"}
    assert mesures.is_dir()


# Une page à soi : un explorateur à qui l'on ne donne pas de hauteur, un autre dans une boîte qui a la sienne ; un champ qui va à un
# bloc de fichiers, un autre à qui l'on demande un dossier.
PAGE = """<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Mon banc</title><link rel="stylesheet" href="filaire/style.css"><link rel="stylesheet" href="filaire/vue.css"></head>
<body>
<div id="x" data-filaire='{"kind":"files","var":"fichier","root":"semaine 3"}' style="width: 360px"></div>
<div id="bas" class="face-item vue-item sized" data-filaire='{"kind":"files","var":"autre","hideLabel":true}' style="position: static; width: 300px; height: 120px"></div>
<div id="lire" data-filaire='{"kind":"text","var":"lire"}'></div>
<div id="libre" data-filaire='{"kind":"text","var":"libre","browse":"folder"}'></div>
<div id="cible" data-filaire='{"kind":"text","var":"cible"}'></div>
<script src="filaire.js" data-dessin></script>
<script type="module" src="filaire/js/vue.js"></script>
</body>
</html>
"""


@pytest.mark.parametrize("a_la_main", [False, True], ids=["dessinee", "ecrite à la main"])
def test_l_apercu_et_son_disque_d_exemple(atelier, a_la_main):  # noqa: F811
    """L'aperçu ne montre pas à une page le disque de la machine : elle en parcourt un d'exemple, et le journal le dit. Ce qu'on y
    choisit arrive au programme simulé ; ce que la page écrit y mène. Une page écrite à la main a les mêmes éléments."""
    srv, page, _ = atelier
    elements = [{"id": "x", "kind": "files", "var": "fichier", "x": 10, "y": 10, "w": 360, "h": 200, "root": "semaine 3"}, {"id": "lire", "kind": "text", "var": "lire", "x": 400, "y": 20},
                {"id": "libre", "kind": "text", "var": "libre", "x": 400, "y": 90, "browse": "folder"}, {"id": "cible", "kind": "text", "var": "cible", "x": 400, "y": 160}]
    fenetre_ = {"title": "Mon banc", "w": 640, "h": 600, "stop": "arrêter"}
    if a_la_main:
        dessine_dans(srv, page, {"format": 2, "window": fenetre_, "page": "index.html"}, {"index.html": PAGE}, vis={"Main": diagramme()}, nom="Fichiers")
    else:
        dessine_dans(srv, page, {"format": 13, "window": fenetre_, "items": elements}, vis={"Main": diagramme()}, nom="Fichiers")
    v = apercu(page)
    x = v.locator("#x")
    expect(x.locator(".fx-row")).to_have_count(7)
    assert noms(x) == EXEMPLE and montre(x)["steps"] == ["Ce PC", "C:", "Mesures", "semaine 3"]
    if a_la_main:
        assert [v.locator(f"#{nom} .fe-files").evaluate("(e) => e.offsetHeight") for nom in ("x", "bas")] == [214, 120]
    assert ["info", "La page parcourt le disque : ici, un disque d'exemple. Le programme montrera celui du poste."] in journal(page), journal(page)
    x.locator('.fx-row[data-name="notes.txt"]').click()
    recu = lambda nom: reglage(page, nom).locator("output")  # noqa: E731
    expect(recu("fichier")).to_have_text("C:\\Mesures\\semaine 3\\notes.txt")
    x.locator('.fx-row[data-name="Archives"]').dblclick()
    expect(x.locator(".fx-step.here")).to_have_text("Archives")
    v.evaluate("filaire.ecrire('fichier', 'C:/mesures/schéma.png')")
    expect(x.locator(".fx-row.on .fx-name")).to_have_text("schéma.png")
    # Le petit dossier d'un champ : la boîte de la page, sur le même disque.
    assert [v.locator(f"#{nom} .fe-browse").count() for nom in ("lire", "libre", "cible")] == [1, 1, 0]
    v.locator("#lire .fe-browse").click()
    expect(v.locator(".fb-head h3")).to_have_text("Choisir un fichier")
    v.locator('.fb-row[data-name="essai 2.csv"]').dblclick()
    expect(recu("à lire")).to_have_text("C:\\Mesures\\essai 2.csv")
    v.locator("#libre .fe-browse").click()
    expect(v.locator(".fb-head h3")).to_have_text("Choisir un dossier")
    v.locator('.fb-row[data-name="Archives"]').click()
    v.locator(".dialog.fb .btn.primary").click()
    expect(recu("libre")).to_have_text("C:\\Mesures\\Archives")
    assert [e for e, _ in journal(page) if e != "info"] == [], journal(page)


def test_l_aide_dit_les_fichiers(app):  # noqa: F811
    """« Face-avant » dit le petit dossier et l'explorateur, et leurs réglages ; « Dessiner l'IHM », où les prendre, et le disque d'exemple."""
    _, page = app
    page.locator("#btn-help").click()
    aide = page.locator(".help-window")
    expect(aide).to_be_visible()
    aide.locator(".help-nav [data-topic='faceavant']").click()
    expect(aide.locator(".help-title")).to_have_text("Face-avant")
    for texte in ("Petit dossier au bout d'un champ de texte", "il ouvre la boîte de Windows où choisir un fichier ou un dossier", "« Parcourir », dans la fiche", "Un explorateur de fichiers", "« Dossier de départ »", "« Aller ailleurs »", "« Sortes de fichiers »"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
    aide.locator(".help-nav [data-topic='vueweb']").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    for texte in ("« Champ de fichier », « Explorateur de fichiers »", "Le canevas et l'aperçu montrent un disque d'exemple"):
        expect(aide.locator(".help-body")).to_contain_text(texte)
