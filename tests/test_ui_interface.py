"""L'interface de l'éditeur (après la 0.62) : le thème, la barre de menus, la barre d'outils à pictogrammes, la barre d'état,
les panneaux qui se replient et la fenêtre « Paramètres » (Playwright + Chromium).

    python3 -m pytest tests/test_ui_interface.py

Ce que la suite garde :
- le thème clair n'a pas bougé, à la valeur près ; le thème sombre se lit (encre sur papier, types sur surface), et chaque
  couleur du clair y a la sienne ;
- la page arrive dans le thème retenu, sans passer par le clair ; « comme le système » suit le système ;
- la fenêtre d'un programme à IHM, qui charge la même feuille de style, reste claire ;
- les préférences suivent l'utilisateur d'un workspace à l'autre, et un fichier retouché à la main ne casse rien ;
- chaque commande des menus fait ce que fait son bouton ou son raccourci ; ce qui ne peut pas se faire est grisé ;
- « Enregistrer », « Annuler » et « Rétablir » suivent leur bouton de la barre d'outils, et font en plus ce que font les
  touches sur la page des macros d'un VI ;
- chaque réglage des paramètres s'applique tout de suite, et se retient là où il le dit ;
- les graphes, dessinés sur un canevas, prennent le thème ;
- rien ne déborde, de 1920 à 700 pixels de large, la fenêtre des paramètres ou un menu ouverts.
"""
import json
import os
import re
import urllib.request

import pytest
from playwright.sync_api import expect

from harness import ROOT, Server
from test_ui import app, browser, new_project, open_vi, place, run, unfold, wire  # noqa: F401
from test_ui_mise_en_page import VIEWPORTS, audit

BLANC = "rgb(255, 255, 255)"

# Le contraste de deux couleurs de la feuille de style (WCAG), calculé par la page : elle seule sait ce que vaut une variable.
CONTRASTES = r"""
(pairs) => {
  const probe = document.createElement('span');
  document.body.append(probe);
  const rgb = (name) => {
    probe.style.color = `var(${name})`;
    return getComputedStyle(probe).color.match(/[\d.]+/g).slice(0, 3).map(Number);
  };
  const lum = ([r, g, b]) => {
    const f = (v) => (v / 255 <= 0.03928 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const out = pairs.map(([a, b]) => {
    const [hi, lo] = [lum(rgb(a)), lum(rgb(b))].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
  });
  probe.remove();
  return out;
}
"""


def feuille():
    with open(os.path.join(ROOT, "web", "style.css"), encoding="utf-8") as f:
        return f.read()


def sans_commentaires(css):
    """La feuille sans ses commentaires, ligne pour ligne."""
    return re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), css, flags=re.S)


def variables(css, selecteur):
    """Les variables qu'un bloc de la feuille déclare : nom -> valeur."""
    debut = css.index("\n" + selecteur + " {")
    bloc = sans_commentaires(css[debut:css.index("\n}", debut)])
    return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", bloc))


def prefs(srv):
    return srv.get("/api/state")[1]["prefs"]


def reglages(srv):
    return srv.get("/api/state")[1]["settings"]


def attendre(page, lire, attendu):
    """Attend que lire() rende attendu : ce que le serveur retient arrive un instant après le geste."""
    for _ in range(60):
        if lire() == attendu:
            return
        page.wait_for_timeout(50)
    assert lire() == attendu


def a_la_taille(page, taille):
    """Donne sa taille à la fenêtre, et attend que la page se soit redessinée à cette taille : deux images."""
    page.set_viewport_size({"width": taille[0], "height": taille[1]})
    page.wait_for_function(f"innerWidth === {taille[0]} && innerHeight === {taille[1]}")
    page.evaluate("() => new Promise((fini) => requestAnimationFrame(() => requestAnimationFrame(fini)))")


def menu(page, titre):
    """Déroule un menu de la barre, et le rend."""
    page.locator(f'.menu-top[data-menu="{titre}"]').click()
    deroule = page.locator(".menu.bar")
    expect(deroule).to_be_visible()
    return deroule


def entree(page, titre, cle):
    return menu(page, titre).locator(f'[data-key="{cle}"]')


def fermer_les_menus(page):
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)


def parametres(page, rubrique=None):
    """Ouvre la fenêtre des paramètres par son bouton, sur une rubrique ; la rend."""
    fenetre = page.locator(".settings-window")
    if fenetre.count() == 0:
        page.locator("#btn-settings").click()
    expect(fenetre).to_be_visible()
    if rubrique:
        fenetre.locator(f'.set-tab[data-tab="{rubrique}"]').click()
        expect(fenetre.locator(f'.set-tab[data-tab="{rubrique}"]')).to_have_attribute("aria-selected", "true")
    return fenetre


# --- le thème ---------------------------------------------------------------------------------------------------------------

def test_le_theme_clair_n_a_pas_change_et_le_sombre_se_lit(app):  # noqa: F811
    """Le thème clair garde ses couleurs d'avant ; le sombre retourne la feuille, se lit au contraste voulu, et donne sa
    couleur à chaque type."""
    srv, page = app
    open_vi(page, "Main")
    racine = page.locator("html")
    expect(racine).to_have_attribute("data-theme", "light")

    # En clair : les couleurs d'avant, à la valeur près.
    encre, papier, panneau, barre = "rgb(24, 34, 46)", "rgb(252, 253, 254)", "rgb(238, 241, 244)", "rgb(226, 231, 236)"
    expect(page.locator("body")).to_have_css("background-color", panneau)
    expect(page.locator("body")).to_have_css("color", encre)
    expect(page.locator("#toolbar")).to_have_css("background-color", barre)
    expect(page.locator("#canvas-wrap")).to_have_css("background-color", papier)
    expect(page.locator("#btn-run")).to_have_css("background-color", encre)
    expect(page.locator("#btn-run")).to_have_css("color", BLANC)
    expect(page.locator("#dock")).to_have_css("background-color", BLANC)
    expect(page.locator(".node.k-subvi > .body, .node.k-function > .body, .node.k-operator > .body").first).to_have_css("fill", BLANC)

    # En sombre : la feuille est le fond le plus sombre, ce qui est posé dessus est plus clair, l'encre est claire.
    page.locator("#sb-theme").click()
    expect(racine).to_have_attribute("data-theme", "dark")
    expect(page.locator("body")).to_have_css("background-color", "rgb(28, 34, 41)")
    expect(page.locator("body")).to_have_css("color", "rgb(230, 234, 239)")
    expect(page.locator("#canvas-wrap")).to_have_css("background-color", "rgb(21, 26, 32)")
    expect(page.locator("#btn-run")).to_have_css("background-color", "rgb(230, 234, 239)")
    expect(page.locator("#btn-run")).to_have_css("color", "rgb(16, 20, 25)")
    expect(page.locator("#dock")).to_have_css("background-color", "rgb(17, 21, 27)")
    expect(page.locator(".node.k-subvi > .body, .node.k-function > .body, .node.k-operator > .body").first).to_have_css("fill", "rgb(44, 52, 61)")
    assert page.evaluate("getComputedStyle(document.documentElement).colorScheme") == "dark"   # les listes, les ascenseurs

    # Ce qui s'y lit : le texte sur ses fonds (4,5 au moins), les messages de la console, les types sur un bloc et sur la feuille.
    css = feuille()
    clair, sombre = variables(css, ":root"), variables(css, ':root[data-theme="dark"]')
    texte = [("--ink", "--paper"), ("--ink", "--surface"), ("--ink-2", "--panel"), ("--slate", "--panel"), ("--slate", "--surface"),
             ("--ok", "--sheet"), ("--err", "--sheet"), ("--warn", "--sheet"), ("--err", "--surface"), ("--on-ink", "--ink")]
    for (a, b), c in zip(texte, page.evaluate(CONTRASTES, texte)):
        assert c >= 4.5, f"{a} sur {b} : contraste de {c:.2f}"
    types = sorted(k for k in clair if k.startswith("--t-"))
    assert len(types) == 33
    for fond, mini in (("--surface", 4.3), ("--paper", 6.0)):
        for t, c in zip(types, page.evaluate(CONTRASTES, [(t, fond) for t in types])):
            assert c >= mini, f"{t} sur {fond} : contraste de {c:.2f}"
    code = sorted(k for k in clair if k.startswith("--tk-"))
    for t, c in zip(code, page.evaluate(CONTRASTES, [(t, "--sheet") for t in code])):
        assert c >= 4.5, f"{t} sur --sheet : contraste de {c:.2f}"

    # Chaque couleur du thème clair a la sienne en sombre : il n'en reste aucune qui ne se retournerait pas.
    assert sorted(k for k in clair if k not in sombre) == ["--font", "--mono"]
    assert [k for k in sombre if k not in clair] == []


def test_aucune_couleur_en_dur_hors_des_deux_palettes():
    """Une couleur écrite en dur ne suit pas le thème : hors des deux blocs de variables, la feuille n'en garde que le jaune
    de la mise en évidence (le même dans les deux thèmes), un repli pour les navigateurs sans color-mix, et ce que le thème
    sombre règle pour lui seul."""
    admises = ("#fdf6ee", "rgba(255, 210, 63,")
    fautes = []
    palette = False
    for n, ligne in enumerate(sans_commentaires(feuille()).split("\n"), 1):
        if re.match(r':root(\[data-theme="dark"\])? \{', ligne):
            palette = True
        if palette:
            palette = not ligne.startswith("}")
            continue
        if ligne.startswith(':root[data-theme="dark"] '):
            continue
        declarations = ligne[ligne.index("{"):] if "{" in ligne else ligne if ":" in ligne and not ligne.rstrip().endswith(",") else ""
        for m in re.finditer(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", declarations):
            if "var(--" not in m.group(0) and not m.group(0).startswith(admises):
                fautes.append(f"{n} : {m.group(0)}")
    assert not fautes, "couleurs en dur dans web/style.css (une variable de la palette suivrait le thème) :\n  " + "\n  ".join(fautes)


def test_la_fenetre_d_un_programme_reste_claire():
    """La fenêtre d'un programme à IHM charge la même feuille de style, et ne suit pas le thème de l'éditeur : le thème
    sombre ne tient qu'à un attribut que la page de l'éditeur pose, jamais à une règle @media sur le réglage du système."""
    css = sans_commentaires(feuille())
    assert not re.search(r"@media[^{]*prefers-color-scheme", css)
    assert css.count(':root[data-theme="dark"] {') == 1
    with open(os.path.join(ROOT, "web", "ihm.html"), encoding="utf-8") as f:
        ihm = f.read()
    assert "/style.css" in ihm and "data-theme" not in ihm and "theme.js" not in ihm
    # Les modules que la fenêtre du programme partage avec l'éditeur ne tirent pas le thème de l'éditeur avec eux.
    for module in ("sheet.js", "gestures.js", "elements.js", "table.js", "tree.js", "graph.js", "plot.js", "scale.js", "dialogbox.js", "types.js", "util.js", "ihm.js"):
        with open(os.path.join(ROOT, "web", "js", module), encoding="utf-8") as f:
            imports = re.findall(r"from '\./([\w-]+\.js)'", f.read())
        assert not {"theme.js", "store.js", "settings.js", "panels.js"} & set(imports), module


def test_la_page_arrive_dans_le_theme_retenu(app, browser):  # noqa: F811
    """Le serveur écrit le thème retenu dans la page : elle se dessine sombre d'emblée, sans passer par le clair."""
    srv, page = app
    assert prefs(srv) == {"theme": "light", "font": "technique", "grid": True}
    assert srv.post("/api/prefs", {"theme": "dark", "font": "systeme"})[0] == 200
    with urllib.request.urlopen(srv.url + "/") as r:
        html = r.read().decode("utf-8")
    assert '<html lang="fr" data-theme-pref="dark" data-font="systeme">' in html

    # Les thèmes que prend la page, du premier octet à la fin du chargement : le sombre, et lui seul.
    autre = browser.new_page(viewport={"width": 1440, "height": 900})
    autre.add_init_script("""
        window.themesVus = [];
        new MutationObserver(() => {
          const t = document.documentElement && document.documentElement.getAttribute('data-theme');
          if (t && window.themesVus[window.themesVus.length - 1] !== t) window.themesVus.push(t);
        }).observe(document, { attributes: true, childList: true, subtree: true, attributeFilter: ['data-theme'] });
    """)
    autre.goto(srv.url + "/")
    autre.wait_for_selector(".node")
    expect(autre.locator("#sb-theme")).to_have_attribute("data-theme", "dark")
    assert autre.evaluate("window.themesVus") == ["dark"]
    expect(autre.locator("html")).to_have_attribute("data-font", "systeme")
    expect(autre.locator("body")).to_have_css("background-color", "rgb(28, 34, 41)")
    autre.close()


def test_comme_le_systeme_suit_le_systeme(app):  # noqa: F811
    """« Comme le système » prend le thème que demande le système, et le suit quand il change, sans rechargement."""
    srv, page = app
    racine = page.locator("html")
    page.emulate_media(color_scheme="dark")
    expect(racine).to_have_attribute("data-theme", "light")       # « clair » est un choix : le système n'y change rien
    fenetre = parametres(page, "apparence")
    fenetre.locator('[data-theme-choice="system"]').click()
    expect(racine).to_have_attribute("data-theme", "dark")
    expect(racine).to_have_attribute("data-theme-pref", "system")
    expect(fenetre.locator(".set-note")).to_have_text("Le système demande en ce moment le thème sombre.")
    attendre(page, lambda: prefs(srv)["theme"], "system")
    # Le système change pendant que l'éditeur est ouvert : il suit, sans rechargement.
    page.emulate_media(color_scheme="light")
    expect(racine).to_have_attribute("data-theme", "light")
    expect(fenetre.locator(".set-note")).to_have_text("Le système demande en ce moment le thème clair.")
    page.emulate_media(color_scheme="dark")
    expect(racine).to_have_attribute("data-theme", "dark")
    # Rechargée, la page prend le thème du système d'emblée.
    page.reload()
    page.wait_for_selector(".node")
    expect(racine).to_have_attribute("data-theme", "dark")
    expect(page.locator("#sb-theme")).to_have_attribute("data-theme", "system")


def test_les_preferences_suivent_l_utilisateur_d_un_workspace_a_l_autre(app):  # noqa: F811
    """Les préférences sont retenues pour la personne, pas pour le workspace ; une valeur inconnue est refusée, et un
    fichier retouché à la main ne casse ni l'éditeur ni sa page."""
    srv, page = app
    # Le fichier de réglages de l'utilisateur retient déjà le dernier workspace ouvert : il y restera.
    os.makedirs(os.path.dirname(srv.config), exist_ok=True)
    with open(srv.config, "w", encoding="utf-8") as f:
        json.dump({"workspace": srv.workspace, "recent": ["/un/autre/workspace"]}, f)
    # Ce que l'éditeur ne connaît pas est refusé, et rien n'est retenu.
    assert srv.post("/api/prefs", {"theme": "bleu"}) == (400, {"error": "préférence « theme » : valeur inconnue"})
    assert srv.post("/api/prefs", {"font": "comic"}) == (400, {"error": "préférence « font » : valeur inconnue"})
    assert srv.post("/api/prefs", {"grid": "oui"}) == (400, {"error": "préférence « grid » : un booléen est attendu"})
    assert srv.post("/api/prefs", {"theme": "dark", "grid": 3})[0] == 400
    assert prefs(srv) == {"theme": "light", "font": "technique", "grid": True}
    # Une préférence change, les autres restent ; une clé inconnue est laissée de côté.
    assert srv.post("/api/prefs", {"grid": False, "autre": 1})[1]["prefs"] == {"theme": "light", "font": "technique", "grid": False}
    assert srv.post("/api/prefs", {"theme": "dark"})[1]["prefs"] == {"theme": "dark", "font": "technique", "grid": False}
    # Elles sont dans ce fichier, à côté de ce qu'il retenait.
    etat = srv.get("/api/state")[1]
    assert etat["prefsFile"] == srv.config
    with open(srv.config, encoding="utf-8") as f:
        fichier = json.load(f)
    assert fichier == {"workspace": srv.workspace, "recent": ["/un/autre/workspace"], "prefs": {"theme": "dark", "font": "technique", "grid": False}}
    # Les réglages du workspace n'en savent rien : ils suivent le dossier, pas la personne.
    assert "theme" not in etat["settings"] and "prefs" not in etat["settings"]

    # Un autre workspace, la même personne : ses préférences l'y attendent.
    autre = Server()
    autre.config = srv.config
    with autre:
        assert autre.workspace != srv.workspace
        assert prefs(autre) == {"theme": "dark", "font": "technique", "grid": False}
        # Le fichier se retouche aussi à la main : ce qu'on n'y comprend pas vaut la valeur d'origine, et ne va pas dans la page.
        fichier["prefs"] = {"theme": "\"><script>alert(1)</script>", "font": 12, "grid": "non"}
        with open(srv.config, "w", encoding="utf-8") as f:
            json.dump(fichier, f)
        assert prefs(autre) == {"theme": "light", "font": "technique", "grid": True}
        with urllib.request.urlopen(autre.url + "/") as r:
            html = r.read().decode("utf-8")
        assert '<html lang="fr" data-theme-pref="light" data-font="technique">' in html and "alert(1)" not in html
        fichier["prefs"] = "n'importe quoi"
        with open(srv.config, "w", encoding="utf-8") as f:
            json.dump(fichier, f)
        assert prefs(autre) == {"theme": "light", "font": "technique", "grid": True}
        assert autre.post("/api/prefs", {"font": "systeme"})[1]["prefs"] == {"theme": "light", "font": "systeme", "grid": True}


# --- la barre de menus ------------------------------------------------------------------------------------------------------

def test_la_barre_de_menus_se_deroule_a_la_souris_et_au_clavier(app):  # noqa: F811
    """Sept menus : un clic en déroule un sous son titre, le survol et les flèches passent au voisin, Échap referme."""
    srv, page = app
    titres = page.locator(".menu-top")
    expect(titres).to_have_text(["Fichier", "Édition", "Affichage", "Projet", "Exécution", "Outils", "Aide"])
    edition = page.locator('.menu-top[data-menu="edition"]')
    affichage = page.locator('.menu-top[data-menu="affichage"]')
    deroule = menu(page, "edition")
    expect(edition).to_have_attribute("aria-expanded", "true")
    expect(deroule.locator('[data-key="m-undo"] .menu-hint')).to_have_text("Ctrl+Z")
    # Le menu se déroule sous son titre.
    titre, boite = edition.bounding_box(), deroule.bounding_box()
    assert abs(boite["x"] - titre["x"]) <= 1 and 0 <= boite["y"] - (titre["y"] + titre["height"]) <= 3

    # Un menu ouvert : survoler un autre titre l'ouvre à sa place.
    affichage.hover()
    expect(deroule.locator('[data-key="m-face"]')).to_be_visible()
    expect(deroule.locator('[data-key="m-undo"]')).to_have_count(0)
    expect(edition).to_have_attribute("aria-expanded", "false")
    expect(affichage).to_have_attribute("aria-expanded", "true")
    expect(page.locator(".menu.bar")).to_have_count(1)
    # Les flèches de côté passent d'un menu au suivant, et font le tour.
    page.keyboard.press("ArrowRight")
    expect(deroule.locator('[data-key="m-active"]')).to_be_visible()
    page.keyboard.press("ArrowLeft")
    expect(deroule.locator('[data-key="m-face"]')).to_be_visible()
    for _ in range(3):
        page.keyboard.press("ArrowLeft")
    expect(deroule.locator('[data-key="m-about"]')).to_be_visible()
    # Sur une entrée à sous-menu, la flèche droite ouvre le sous-menu ; la gauche le referme, sans changer de menu.
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    expect(deroule.locator('[data-key="m-fit"]')).to_be_visible()
    deroule.locator('[data-key="m-theme"]').focus()
    page.keyboard.press("ArrowRight")
    expect(deroule.locator('.menu.sub [data-key="m-theme-dark"]')).to_be_visible()
    expect(deroule.locator('.menu.sub [data-key="m-theme-light"]')).to_have_attribute("aria-checked", "true")
    page.keyboard.press("ArrowLeft")
    expect(deroule.locator(".menu.sub")).to_have_count(0)
    expect(deroule.locator('[data-key="m-fit"]')).to_be_visible()

    # Échap referme ; le titre d'un menu ouvert, cliqué, le referme aussi, sans le rouvrir.
    fermer_les_menus(page)
    expect(affichage).to_have_attribute("aria-expanded", "false")
    affichage.click()
    expect(page.locator(".menu.bar")).to_be_visible()
    affichage.click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(affichage).to_have_attribute("aria-expanded", "false")
    # Aussitôt recliqué, il se rouvre : rien ne tient à un délai.
    affichage.click()
    expect(page.locator(".menu.bar")).to_be_visible()
    affichage.click()
    expect(page.locator(".menu")).to_have_count(0)
    # Depuis un titre, au clavier : les flèches de côté vont au titre voisin, la flèche bas déroule.
    affichage.focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator('.menu-top[data-menu="projet"]')).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(page.locator('.menu.bar [data-key="m-active"]')).to_be_visible()
    fermer_les_menus(page)


def test_les_menus_font_ce_que_font_les_boutons_et_le_clavier(app):  # noqa: F811
    """Chaque entrée fait ce que fait son bouton ou son raccourci, et se grise quand elle ne peut rien faire."""
    srv, page = app
    open_vi(page, "Main")
    blocs = page.locator(".node").count()
    assert blocs > 3

    # Édition : rien à annuler ni à enregistrer tant que rien n'a changé.
    deroule = menu(page, "edition")
    expect(deroule.locator('[data-key="m-undo"]')).to_be_disabled()
    expect(deroule.locator('[data-key="m-redo"]')).to_be_disabled()
    deroule.locator('[data-key="m-select-all"]').click()
    expect(page.locator(".node.selected")).to_have_count(blocs)
    expect(entree(page, "fichier", "m-save")).to_be_disabled()
    fermer_les_menus(page)
    entree(page, "edition", "m-delete").click()
    expect(page.locator(".node")).to_have_count(0)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    expect(entree(page, "fichier", "m-save")).to_be_enabled()
    fermer_les_menus(page)
    entree(page, "edition", "m-undo").click()
    expect(page.locator(".node")).to_have_count(blocs)
    expect(entree(page, "edition", "m-redo")).to_be_enabled()
    fermer_les_menus(page)
    entree(page, "fichier", "m-save").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    expect(page.locator("#status")).to_have_text("Enregistré")

    # Affichage : l'échelle, les deux faces du VI.
    echelle = page.locator('.cart-btn[title="Revenir à 100 %"]')
    entree(page, "affichage", "m-zoom-100").click()
    expect(echelle).to_have_text("100 %")
    entree(page, "affichage", "m-zoom-in").click()
    expect(echelle).to_have_text("125 %")
    entree(page, "affichage", "m-zoom-out").click()
    expect(echelle).to_have_text("100 %")
    deroule = menu(page, "affichage")
    expect(deroule.locator('[data-key="m-diagram"]')).to_have_attribute("aria-checked", "true")
    expect(deroule.locator('[data-key="m-face"]')).to_have_attribute("aria-checked", "false")
    deroule.locator('[data-key="m-face"]').click()
    expect(page.locator("#face")).to_be_visible()
    expect(page.locator("#btn-face")).to_have_class(re.compile(r"\bon\b"))
    # Sur la face-avant, ce qui ne vaut que pour le diagramme est grisé.
    deroule = menu(page, "affichage")
    expect(deroule.locator('[data-key="m-face"]')).to_have_attribute("aria-checked", "true")
    expect(deroule.locator('[data-key="m-fit"]')).to_be_disabled()
    deroule.locator('[data-key="m-diagram"]').click()
    expect(page.locator("#canvas-wrap")).to_be_visible()
    expect(entree(page, "edition", "m-copy")).to_be_enabled()
    fermer_les_menus(page)

    # Exécution : « Exécuter » lance le projet actif, comme F5 ; « Arrêter » est grisé quand rien ne tourne.
    deroule = menu(page, "execution")
    expect(deroule.locator('[data-key="m-stop"]')).to_be_disabled()
    expect(deroule.locator('[data-key="m-run"] .menu-hint')).to_have_text("F5")
    deroule.locator('[data-key="m-run"]').click()
    expect(page.locator("#console-out")).to_contain_text("Programme terminé (code 0)", timeout=60000)
    expect(page.locator("#console-out")).to_contain_text("Moyenne = 9.75")

    # Projet : le menu du projet actif ; un autre projet le devient.
    deroule = menu(page, "projet")
    actif = page.locator("#sel-project").input_value()
    expect(deroule.locator(".menu-head").first).to_have_text(actif)
    deroule.locator('[data-key="m-active"]').click()
    choix = deroule.locator(".menu.sub .menu-item")
    assert choix.count() == page.locator("#sel-project option").count() > 10
    # La coche est dessinée par la feuille de style : le texte de l'entrée reste le nom du projet.
    coche = deroule.locator('.menu.sub .menu-item[aria-checked="true"]')
    expect(coche).to_have_text(actif)
    dessin = "e => getComputedStyle(e, '::before').content"
    assert coche.locator(".menu-mark").evaluate(dessin) == '"✓"'
    assert deroule.locator('.menu.sub .menu-item[aria-checked="false"] .menu-mark').first.evaluate(dessin) == "none"
    choix.filter(has=page.get_by_text("DemoSequence", exact=True)).click()
    expect(page.locator(".tree-row.project.current")).to_have_attribute("data-project", "DemoSequence")
    expect(page.locator("#sel-project")).to_have_value("DemoSequence")
    expect(menu(page, "projet").locator(".menu-head").first).to_have_text("DemoSequence")
    fermer_les_menus(page)

    # Outils et Aide : les fenêtres.
    entree(page, "outils", "m-settings").click()
    expect(page.locator(".settings-window")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".settings-window")).to_have_count(0)
    entree(page, "aide", "m-about").click()
    expect(page.locator(".settings-window .set-tab[aria-selected='true']")).to_have_text("À propos")
    expect(page.locator(".settings-window .set-facts")).to_contain_text(srv.get("/api/state")[1]["version"])
    page.keyboard.press("Escape")
    entree(page, "aide", "m-interface").click()
    expect(page.locator(".help-window .help-topic.active")).to_have_attribute("data-topic", "interface")
    expect(page.locator(".help-window .help-body")).to_contain_text("Vos préférences — le thème, la police, la grille — vous suivent d'un workspace à l'autre")
    page.keyboard.press("Escape")
    entree(page, "aide", "m-keys").click()
    expect(page.locator(".help-window .help-topic.active")).to_have_attribute("data-topic", "clavier")
    page.keyboard.press("Escape")
    entree(page, "outils", "m-instruments").click()
    expect(page.locator(".inst-window")).to_be_visible()
    page.locator(".inst-window .iw-close").click()

    # Sur une page qui n'est pas un diagramme, l'édition du diagramme est grisée.
    page.locator('.tree-row.vi[data-project="DemoSequence"][data-page="globals"]').click()
    expect(page.locator("#page")).to_be_visible()
    deroule = menu(page, "edition")
    for cle in ("m-cut", "m-copy", "m-paste", "m-duplicate", "m-select-all", "m-delete"):
        expect(deroule.locator(f'[data-key="{cle}"]')).to_be_disabled()
    fermer_les_menus(page)
    expect(entree(page, "affichage", "m-face")).to_be_disabled()
    fermer_les_menus(page)


# Réveille un bouton de la barre d'outils, comme le ferait une page que la barre sait annuler ou enregistrer : il n'est plus
# grisé, la barre ne le regrise pas (elle le fait à chaque événement de l'état), et son clic se note.
REVEILLER = """(id) => {
  const b = document.getElementById(id);
  b.removeAttribute('disabled');
  Object.defineProperty(b, 'disabled', { get: () => false, set: () => {}, configurable: true });
  b.addEventListener('click', () => { window.__parLeBouton = id; }, { once: true });
}"""
RENDORMIR = "(id) => { const b = document.getElementById(id); delete b.disabled; b.disabled = true; }"


def test_enregistrer_et_annuler_suivent_la_barre_d_outils(app):  # noqa: F811
    """« Enregistrer », « Annuler » et « Rétablir » du menu suivent leur bouton de la barre d'outils, et y ajoutent ce que font
    les touches et pas les boutons : sur la page des macros d'un VI, où les boutons sont grisés, le menu annule et enregistre
    dans ce VI. Une page que la barre sait annuler sans que le menu la connaisse l'est par le menu, par le bouton : l'essai en
    joue une, en réveillant les boutons d'une page qui n'a rien à annuler."""
    srv, page = app
    open_vi(page, "Main")
    blocs = page.locator(".node").count()
    assert blocs > 3
    projet = page.locator("#sel-project").input_value()
    entree(page, "edition", "m-select-all").click()
    entree(page, "edition", "m-delete").click()
    expect(page.locator(".node")).to_have_count(0)

    # La page des macros de ce VI : la barre n'y annule ni n'y enregistre rien, le menu le fait dans le VI, comme les touches.
    page.locator(f'.tree-row.vi[data-project="{projet}"][data-vi="Main"]').first.click(button="right")
    page.locator(".menu-item").filter(has_text=re.compile(r"^Macros du VI")).click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("Macros de Main")
    for bouton in ("btn-undo", "btn-redo", "btn-save"):
        expect(page.locator("#" + bouton)).to_be_disabled()
    deroule = menu(page, "edition")
    expect(deroule.locator('[data-key="m-redo"]')).to_be_disabled()
    deroule.locator('[data-key="m-undo"]').click()
    expect(entree(page, "edition", "m-redo")).to_be_enabled()
    fermer_les_menus(page)
    entree(page, "fichier", "m-save").click()
    expect(page.locator("#status")).to_have_text("Enregistré")
    expect(entree(page, "fichier", "m-save")).to_be_disabled()
    fermer_les_menus(page)
    open_vi(page, "Main", projet)
    expect(page.locator(".node")).to_have_count(blocs)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)

    # Une page sans rien à annuler : les trois entrées sont grisées. Leur bouton réveillé, elles ne le sont plus, et passent par lui.
    page.locator(f'.tree-row.vi[data-project="{projet}"][data-page="globals"]').click()
    expect(page.locator("#page")).to_be_visible()
    for titre, cle, bouton in (("edition", "m-undo", "btn-undo"), ("edition", "m-redo", "btn-redo"), ("fichier", "m-save", "btn-save")):
        expect(entree(page, titre, cle)).to_be_disabled()
        fermer_les_menus(page)
        page.evaluate(REVEILLER, bouton)
        entree(page, titre, cle).click()
        expect(page.locator(".menu")).to_have_count(0)
        assert page.evaluate("window.__parLeBouton") == bouton
        page.evaluate(RENDORMIR, bouton)
        expect(entree(page, titre, cle)).to_be_disabled()
        fermer_les_menus(page)


def test_f1_et_ctrl_virgule(app):  # noqa: F811
    """F1 ouvre l'aide, Ctrl+, les paramètres ; une fenêtre ouverte garde le clavier pour elle."""
    srv, page = app
    page.keyboard.press("F1")
    expect(page.locator(".help-window")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)
    page.keyboard.press("Control+,")
    fenetre = page.locator(".settings-window")
    expect(fenetre).to_be_visible()
    # Une fenêtre ouverte garde le clavier : ni l'aide ni une seconde fenêtre ne s'ouvrent par-dessus.
    page.keyboard.press("Control+,")
    page.keyboard.press("F1")
    expect(fenetre).to_have_count(1)
    expect(page.locator(".help-window")).to_have_count(0)
    # Son « ? » mène au sujet de l'aide qui la décrit.
    fenetre.locator('[data-key="settings-help"]').click()
    expect(fenetre).to_have_count(0)
    expect(page.locator(".help-window .help-topic.active")).to_have_attribute("data-topic", "interface")
    page.keyboard.press("Escape")


def test_les_pictogrammes_de_la_barre_d_outils_ont_un_nom(app):  # noqa: F811
    """Un bouton à pictogramme garde son nom : dit au survol, et lu par un lecteur d'écran."""
    srv, page = app
    lus = page.evaluate("""() => [...document.querySelectorAll('#toolbar .tb.ic')].map((b) =>
        [b.id, b.getAttribute('aria-label'), b.title, b.querySelectorAll('svg.ico').length, b.textContent.trim()])""")
    assert [b[0] for b in lus] == ["btn-save", "btn-undo", "btn-redo", "btn-build", "btn-stop", "btn-instruments", "btn-settings", "btn-help"]
    assert [b[1] for b in lus] == ["Enregistrer", "Annuler", "Rétablir", "Compiler", "Arrêter", "Instruments", "Paramètres", "Aide"]
    for ident, nom, bulle, dessins, texte in lus:
        assert bulle.startswith(nom) and dessins == 1 and texte == "", ident
    # Le nom se retrouve par son rôle, comme du temps où il était écrit sur le bouton.
    expect(page.get_by_role("button", name="Compiler", exact=True)).to_have_attribute("id", "btn-build")


# --- la barre d'état --------------------------------------------------------------------------------------------------------

def test_la_barre_d_etat_dit_ou_l_on_est(app):  # noqa: F811
    """Le workspace, le projet actif et son état, le dernier message, le compilateur, le thème, la version : chacun se
    lit dans la barre d'état, et se clique."""
    srv, page = app
    etat = srv.get("/api/state")[1]
    expect(page.locator("#sb-workspace")).to_have_text(os.path.basename(srv.workspace))
    assert srv.workspace in page.locator("#sb-workspace").get_attribute("title")
    expect(page.locator("#sb-version")).to_have_text("Filaire " + etat["version"])
    projet = page.locator("#sb-project")
    actif = page.locator("#sel-project").input_value()
    expect(projet).to_have_text(f"{actif} — exécutable")
    expect(projet).to_have_class("sb-item good")

    # Le compilateur : celui de la barre d'outils ; son menu s'ouvre au-dessus de la barre d'état, et règle le débogage.
    chaine = page.locator("#sel-toolchain option:checked").inner_text()
    compilateur = page.locator("#sb-toolchain")
    expect(compilateur).to_have_text(f"{chaine} · Optimisé")
    compilateur.click()
    deroule = page.locator(".menu")
    expect(deroule.locator(".menu-head")).to_have_text("Compilateur")
    assert deroule.bounding_box()["y"] + deroule.bounding_box()["height"] <= compilateur.bounding_box()["y"] + 1
    expect(deroule.locator('.menu-item[aria-checked="true"]')).to_have_text(re.compile(re.escape(chaine)))
    deroule.locator(".menu-item").filter(has=page.get_by_text("Débogage", exact=True)).click()
    expect(compilateur).to_have_text(f"{chaine} · Débogage")
    expect(page.locator("#chk-debug")).to_be_checked()
    attendre(page, lambda: reglages(srv)["debug"], True)
    page.locator("#chk-debug").uncheck()
    expect(compilateur).to_have_text(f"{chaine} · Optimisé")
    compilateur.click()
    page.locator(".menu .menu-item", has_text="Paramètres de compilation").click()
    expect(page.locator(".settings-window .set-tab[aria-selected='true']")).to_have_text("Compilation")
    page.keyboard.press("Escape")

    # Le thème : un clic passe au suivant, et le serveur le retient.
    theme = page.locator("#sb-theme")
    expect(theme).to_have_attribute("aria-label", "Thème : Clair")
    for valeur, nom, rendu in (("dark", "Sombre", "dark"), ("system", "Comme le système", "light"), ("light", "Clair", "light")):
        theme.click()
        expect(theme).to_have_attribute("data-theme", valeur)
        expect(theme).to_have_attribute("aria-label", "Thème : " + nom)
        expect(page.locator("html")).to_have_attribute("data-theme", rendu)
        attendre(page, lambda: prefs(srv)["theme"], valeur)

    # Une erreur dans le projet actif : la barre la compte, et un clic montre la liste, même le panneau du bas replié.
    new_project(page, "Types")
    expect(projet).to_have_text("Types — exécutable")
    place(page, "Constante chaîne", 200, 150)         # n1
    place(page, "Racine carrée", 400, 150)            # n2
    wire(page, ("n1", "out"), ("n2", "x"))
    expect(projet).to_have_text("Types — 1 erreur")
    expect(projet).to_have_class("sb-item bad")
    page.locator('#sb-panels [data-panel="dock"]').click()
    expect(page.locator("#dock")).to_be_hidden()
    projet.click()
    expect(page.locator("#pane-errors")).to_be_visible()
    expect(page.locator("#pane-errors .diag.error .diag-msg")).to_contain_text("Types incompatibles")
    # L'exécution refusée s'y lit aussi : le message d'état a sa place dans la barre.
    page.keyboard.press("F5")
    expect(page.locator("#statusbar #status")).to_have_text("Le projet contient des erreurs")


def test_les_panneaux_se_replient_et_la_feuille_prend_la_place(app):  # noqa: F811
    """Les trois panneaux se replient un à un ou tous ensemble ; le navigateur le retient ; la console revient quand
    une compilation part."""
    srv, page = app
    open_vi(page, "Main")
    feuille_ = page.locator("#canvas-wrap")
    large = feuille_.bounding_box()
    boutons = page.locator("#sb-panels [data-panel]")
    expect(boutons).to_have_count(3)
    expect(boutons.nth(0)).to_have_attribute("aria-pressed", "true")

    page.locator('#sb-panels [data-panel="left"]').click()
    expect(page.locator("#left")).to_be_hidden()
    expect(page.locator('#sb-panels [data-panel="left"]')).to_have_attribute("aria-pressed", "false")
    page.locator('#sb-panels [data-panel="right"]').click()
    expect(page.locator("#right")).to_be_hidden()
    page.locator('#sb-panels [data-panel="dock"]').click()
    expect(page.locator("#dock")).to_be_hidden()
    seule = feuille_.bounding_box()
    assert seule["width"] == page.viewport_size["width"] and seule["x"] == 0
    assert seule["width"] > large["width"] + 400 and seule["height"] > large["height"] + 100
    # Le menu Affichage dit la même chose, et ramène tout d'un geste.
    deroule = menu(page, "affichage")
    for nom in ("left", "dock", "right"):
        expect(deroule.locator(f'[data-key="m-panel-{nom}"]')).to_have_attribute("aria-checked", "false")
    expect(deroule.locator('[data-key="m-panels"]')).to_have_text("Tous les panneaux")
    fermer_les_menus(page)

    # Le navigateur retient les panneaux repliés : la page rechargée les retrouve ainsi.
    page.reload()
    page.wait_for_selector(".node")
    expect(page.locator("#left")).to_be_hidden()
    expect(page.locator("#right")).to_be_hidden()
    expect(page.locator("#dock")).to_be_hidden()
    # Une compilation part : la console revient d'elle-même, les deux autres panneaux restent repliés.
    page.keyboard.press("F5")
    expect(page.locator("#dock")).to_be_visible()
    expect(page.locator("#console-out")).to_contain_text("Programme terminé (code 0)", timeout=60000)
    expect(page.locator("#left")).to_be_hidden()
    entree(page, "affichage", "m-panels").click()       # il en reste de repliés : « La feuille seule » replie d'abord tout
    expect(page.locator("#dock")).to_be_hidden()
    entree(page, "affichage", "m-panels").click()
    for ident in ("#left", "#right", "#dock"):
        expect(page.locator(ident)).to_be_visible()
    assert feuille_.bounding_box() == large
    expect(entree(page, "affichage", "m-panels")).to_have_text("La feuille seule")
    fermer_les_menus(page)
    entree(page, "affichage", "m-panel-right").click()
    expect(page.locator("#right")).to_be_hidden()
    expect(page.locator('#sb-panels [data-panel="right"]')).to_have_attribute("aria-pressed", "false")


# --- la fenêtre des paramètres ----------------------------------------------------------------------------------------------

def test_les_parametres_s_appliquent_tout_de_suite(app):  # noqa: F811
    """Quatre rubriques ; chaque réglage s'applique dès qu'on le change, se retient là où il le dit, et reste d'accord
    avec la barre d'outils."""
    srv, page = app
    open_vi(page, "Main")
    racine = page.locator("html")
    fenetre = parametres(page)
    expect(fenetre.locator(".set-tab")).to_have_text(["Apparence", "Éditeur", "Compilation", "À propos"])
    expect(fenetre.locator(".set-tab[aria-selected='true']")).to_have_text("Apparence")

    # Apparence. Le thème : trois aperçus ; celui qu'on choisit garde le clavier, et le serveur le retient.
    cartes = fenetre.locator(".theme-card")
    expect(cartes).to_have_text(["Clair", "Sombre", "Comme le système"])
    expect(fenetre.locator('[data-theme-choice="light"]')).to_have_attribute("aria-pressed", "true")
    assert len({round(c.bounding_box()["y"]) for c in cartes.all()}) == 1      # sur une ligne
    fenetre.locator('[data-theme-choice="dark"]').click()
    expect(racine).to_have_attribute("data-theme", "dark")
    expect(fenetre.locator('[data-theme-choice="dark"]')).to_have_attribute("aria-pressed", "true")
    expect(fenetre.locator('[data-theme-choice="light"]')).to_have_attribute("aria-pressed", "false")
    expect(fenetre.locator('[data-theme-choice="dark"]')).to_be_focused()
    expect(fenetre).to_have_css("background-color", "rgb(31, 38, 45)")
    attendre(page, lambda: prefs(srv)["theme"], "dark")
    page.keyboard.press("Shift+Tab")                                           # au clavier : la carte d'avant, Entrée
    page.keyboard.press("Enter")
    expect(racine).to_have_attribute("data-theme", "light")
    # La police : celle des plans, ou celle du système ; les blocs se remesurent.
    largeur = page.locator(".node").first.bounding_box()["width"]
    assert page.evaluate("getComputedStyle(document.body).fontFamily").startswith("Bahnschrift")
    fenetre.locator('[data-key="font"]').select_option("systeme")
    expect(racine).to_have_attribute("data-font", "systeme")
    assert page.evaluate("getComputedStyle(document.body).fontFamily").startswith('"Segoe UI"')
    attendre(page, lambda: prefs(srv)["font"], "systeme")
    fenetre.locator('[data-key="font"]').select_option("technique")
    expect(racine).to_have_attribute("data-font", "technique")
    assert page.locator(".node").first.bounding_box()["width"] == largeur
    # La grille de la feuille.
    assert page.evaluate("getComputedStyle(document.querySelector('.grid-dot')).display") != "none"
    fenetre.locator('[data-key="grid"]').uncheck()
    expect(racine).to_have_attribute("data-grid", "off")
    assert page.evaluate("getComputedStyle(document.querySelector('.grid-dot')).display") == "none"
    attendre(page, lambda: prefs(srv)["grid"], False)
    fenetre.locator('[data-key="grid"]').check()
    expect(racine).not_to_have_attribute("data-grid", "off")
    # Les panneaux.
    fenetre.locator('[data-key="panel-right"]').uncheck()
    expect(page.locator("#right")).to_be_hidden()
    expect(fenetre.locator('[data-key="panel-right"]')).not_to_be_checked()
    fenetre.locator('[data-key="panel-right"]').check()
    expect(page.locator("#right")).to_be_visible()
    # Chaque réglage dit où il est retenu.
    expect(fenetre.locator(".set-row .set-scope")).to_have_text(["pour vous", "pour vous", "pour vous", "sur ce poste"])

    # Éditeur : ce que le workspace retient, et ce que le navigateur retient.
    fenetre = parametres(page, "editeur")
    expect(fenetre.locator(".set-row .set-scope")).to_have_text(["pour ce workspace", "sur ce poste"])
    assert reglages(srv).get("gates", True) is True
    fenetre.locator('[data-key="gates"]').select_option("off")
    attendre(page, lambda: reglages(srv).get("gates"), False)
    expect(fenetre.locator('[data-key="gates"]')).to_have_value("off")
    fenetre.locator('[data-key="gates"]').select_option("on")
    attendre(page, lambda: reglages(srv).get("gates"), True)
    fenetre.locator('[data-key="tree"]').select_option("flat")
    expect(fenetre.locator('[data-key="tree"]')).to_have_value("flat")
    fenetre.locator('[data-key="tree"]').select_option("calls")
    fenetre.get_by_role("button", name="Voir les raccourcis").click()
    expect(page.locator(".help-window .help-topic.active")).to_have_attribute("data-topic", "clavier")
    page.keyboard.press("Escape")
    expect(page.locator(".help-window")).to_have_count(0)

    # Compilation : les mêmes réglages que la barre d'outils.
    fenetre = parametres(page, "compilation")
    choix = fenetre.locator('[data-key="toolchain"]')
    # (la liste de la barre d'outils finit par « Rechercher à nouveau… », qui est ici un bouton)
    assert choix.locator("option").all_inner_texts() == page.locator("#sel-toolchain option").all_inner_texts()[:-1]
    assert choix.input_value() == page.locator("#sel-toolchain").input_value()
    fenetre.locator('[data-key="debug"]').check()
    expect(page.locator("#chk-debug")).to_be_checked()
    attendre(page, lambda: reglages(srv)["debug"], True)
    fenetre.locator('[data-key="debug"]').uncheck()
    expect(page.locator("#chk-debug")).not_to_be_checked()
    fenetre.locator('[data-key="toolchains-refresh"]').click()
    expect(choix).to_have_value(page.locator("#sel-toolchain").input_value())

    # À propos : la version, le workspace, le fichier où sont les préférences.
    fenetre = parametres(page, "apropos")
    etat = srv.get("/api/state")[1]
    faits = fenetre.locator(".set-facts")
    expect(faits).to_contain_text(etat["version"])
    expect(faits).to_contain_text(srv.workspace)
    expect(faits).to_contain_text(srv.config)

    # Elle se referme par son bouton, par Échap, par un clic à côté ; rouverte, elle revient à sa première rubrique.
    fenetre.locator('[data-key="settings-close"]').click()
    expect(fenetre).to_have_count(0)
    fenetre = parametres(page)
    expect(fenetre.locator(".set-tab[aria-selected='true']")).to_have_text("Apparence")
    page.keyboard.press("Escape")
    expect(fenetre).to_have_count(0)
    parametres(page)
    page.mouse.click(5, 300)
    expect(fenetre).to_have_count(0)


# --- les graphes ------------------------------------------------------------------------------------------------------------

FOND_DU_TRACE = r"""
() => {
  const root = document.querySelector('#face .fg');
  const canvas = root && root.querySelector('canvas.fg-base');
  if (!canvas || !root.dataset.plot) return null;
  const [left, top, w, h] = root.dataset.plot.split(',').map(Number);
  const k = canvas.width / canvas.clientWidth;
  // La couleur la plus fréquente d'un carré pris dans le tracé : son fond, quoi que le quadrillage y trace.
  const d = canvas.getContext('2d').getImageData(Math.round((left + w * 0.3) * k), Math.round((top + h * 0.3) * k), 12, 12).data;
  const seen = {};
  for (let i = 0; i < d.length; i += 4) seen[`${d[i]},${d[i + 1]},${d[i + 2]}`] = (seen[`${d[i]},${d[i + 1]},${d[i + 2]}`] || 0) + 1;
  return Object.entries(seen).sort((a, b) => b[1] - a[1])[0][0];
}
"""


def test_les_graphes_prennent_le_theme(app):  # noqa: F811
    """Un graphe est dessiné sur un canevas, que la feuille de style n'atteint pas : il se redessine quand le thème change."""
    srv, page = app
    open_vi(page, "Main", project="DemoGraphes")
    page.locator("#btn-face").click()
    expect(page.locator("#face .fg").first).to_be_visible()
    page.wait_for_function(f"({FOND_DU_TRACE})() === '255,255,255'")
    page.locator("#sb-theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.wait_for_function(f"({FOND_DU_TRACE})() === '17,21,27'")              # redessiné sans qu'on y touche
    page.locator("#sb-theme").click()
    page.locator("#sb-theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.wait_for_function(f"({FOND_DU_TRACE})() === '255,255,255'")


# Les boutons d'une fiche, tels qu'ils se voient : leur texte, leur fond, leur bord, leur encre. Et ces mêmes couleurs, telles
# que le thème les dit.
BOUTONS = """() => { const dit = (n) => { const c = getComputedStyle(n); return [c.backgroundColor, c.borderTopColor, c.color]; };
    const essai = document.createElement('span');
    document.body.append(essai);
    const theme = (encre) => { essai.style.cssText = `background: var(--surface); border: 1px solid var(--line); color: var(${encre})`; return dit(essai); };
    const vu = { ordinaire: theme('--ink'), danger: theme('--err'),
                 boutons: [...document.querySelectorAll('#inspector .insp-actions > button:enabled')].map((b) => [b.textContent, b.classList.contains('danger'), dit(b)]) };
    essai.remove();
    return vu; }"""


def test_les_boutons_d_une_fiche_suivent_le_theme(app):  # noqa: F811
    """Les boutons de la fiche d'un élément d'IHM sont ceux du reste de l'éditeur, dans les deux thèmes : le navigateur leur
    donnait les siens, gris clair sous une encre claire dans le thème sombre. Celui qui retire garde son encre."""
    srv, page = app
    open_vi(page, "Banc", project="DemoFaceAvant")
    page.locator("#btn-face").click()
    page.locator("#face-edit").click()
    page.locator(".face-sheet .face-item:not(.decor)").first.click(position={"x": 4, "y": 4})
    expect(page.locator("#inspector .insp-actions > button.danger")).to_have_text("Retirer de la face-avant")
    for theme in ("light", "dark"):
        expect(page.locator("html")).to_have_attribute("data-theme", theme)
        vu = page.evaluate(BOUTONS)
        assert len(vu["boutons"]) >= 2 and all(couleurs == vu["danger" if danger else "ordinaire"] for _, danger, couleurs in vu["boutons"]), (theme, vu)
        page.locator("#sb-theme").click()


# --- rien ne déborde --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("taille", VIEWPORTS, ids=lambda s: f"{s[0]}x{s[1]}")
def test_parametres_et_menus_tiennent_dans_la_fenetre(app, taille):  # noqa: F811
    """De 1920 à 700 pixels de large : la fenêtre des paramètres et chaque menu tiennent dans la fenêtre, rien n'y est
    recouvert ni coupé."""
    srv, page = app
    a_la_taille(page, taille)
    assert not audit(page), f"{taille} : la fenêtre de l'éditeur"
    for rubrique in ("apparence", "editeur", "compilation", "apropos"):
        parametres(page, rubrique)
        trouve = audit(page, ".settings-window")
        assert not trouve, f"{taille}, paramètres, {rubrique} :\n  " + "\n  ".join(trouve)
    page.keyboard.press("Escape")
    expect(page.locator(".settings-window")).to_have_count(0)
    for titre in ("fichier", "edition", "affichage", "projet", "execution", "outils", "aide"):
        menu(page, titre)
        trouve = audit(page, ".menu.bar")
        assert not trouve, f"{taille}, menu {titre} :\n  " + "\n  ".join(trouve)
        fermer_les_menus(page)
    # Le sous-menu le plus long (les projets du workspace) reste dans la fenêtre, lui aussi.
    entree(page, "projet", "m-active").click()
    trouve = audit(page, ".menu.sub")
    assert not trouve, f"{taille}, sous-menu des projets :\n  " + "\n  ".join(trouve)
    fermer_les_menus(page)
    # La barre d'état ne propose pas un panneau que la fenêtre est trop étroite pour montrer.
    attendus = ["left", "dock", "right"] if taille[0] > 860 else ["left", "dock"] if taille[0] > 600 else ["dock"]
    assert page.evaluate("[...document.querySelectorAll('#sb-panels [data-panel]')].filter((b) => b.offsetWidth > 0).map((b) => b.dataset.panel)") == attendus
