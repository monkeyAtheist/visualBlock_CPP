"""La page « Options du projet » (web/js/options.js) : l'ouvrir, y chercher un réglage, régler ce que le projet produit, comment il
se compile et ce qu'« Exécuter » lance ; ce qui manque et ce qui est refusé se dit sous le champ ; la ligne de commande est la même
dans la console et dans la page. Ce que ces réglages changent à la compilation : tests/test_options_projet.py ; le programme
cible d'une DLL : tests/test_programme_cible.py.

    python3 -m pytest tests/test_ui_options.py
"""
import json
import os
import shutil

import pytest
from playwright.sync_api import expect

from harness import Server
from test_programme_cible import hote  # noqa: F401
from test_ui import FENETRE, activate, app, browser  # noqa: F401

PAGE = "#page.options"


def manifeste(srv, projet):
    with open(os.path.join(srv.workspace, projet, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def attend(page, srv, projet, verifie):
    """Attend que project.json dise ce qu'on vient de régler : l'écriture part quand on quitte le champ."""
    for _ in range(100):
        lu = manifeste(srv, projet)
        if verifie(lu):
            return lu
        page.wait_for_timeout(50)
    raise AssertionError(lu)


def options(page, projet="Demo", rubrique=None):
    """La page des options d'un projet, par le menu de sa ligne ; à cette rubrique."""
    page.locator(f'.tree-row.project[data-project="{projet}"]').click(button="right")
    page.locator(".menu-item", has_text="Options du projet…").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", f"{projet} / Options")
    expect(page.locator(".po-project")).to_have_text(projet)
    if rubrique:
        rubrique_(page, rubrique)


def rubrique_(page, nom):
    page.locator(".rub-item", has_text=nom).click()
    expect(page.locator(".po-title")).to_have_text(nom)


def reglage(page, cle):
    return page.locator(f'.po-row[data-option="{cle}"]')


def lignes(page, cle):
    """Ce que montre une liste, la ligne vide exceptée : le texte de ses champs, et ses choix."""
    return reglage(page, cle).locator(".po-line:not(.po-new)").evaluate_all(
        "(l) => l.map((e) => [...e.querySelectorAll('input, select')].map((x) => x.tagName === 'SELECT' ? x.selectedOptions[0].textContent : x.value))")


def montre(page, cle, voulu):
    """Attend qu'une liste montre ces lignes."""
    for _ in range(100):
        if lignes(page, cle) == voulu:
            return
        page.wait_for_timeout(30)
    assert lignes(page, cle) == voulu


def neuve(page, cle):
    """Les champs de la ligne vide d'une liste."""
    return reglage(page, cle).locator(".po-new input")


@pytest.fixture()
def refus(browser):
    """Comme « app », pour un essai où l'outil refuse des valeurs : le navigateur en écrit une ligne dans sa console, attendue."""
    with Server() as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page
        page.close()
        autres = [p for p in problemes if "status of 400" not in p]
        assert not autres, autres


# --- la page ---------------------------------------------------------------------------------------------------------------------

def test_l_ouvrir(app):
    """Le menu du projet, le menu « Projet », Alt+Entrée et la fiche du VI principal y mènent ; une seule page par projet. La
    rubrique où l'on était revient au rechargement."""
    srv, page = app
    options(page)
    expect(page.locator(".po-title")).to_have_text("Vue d'ensemble")
    assert page.locator(".rub-item").all_inner_texts() == ["Vue d'ensemble", "Sortie", "Exécution", "Compilateur", "Liaison", "Étapes", "Lignes de commande"]
    page.locator('.tab[title="Demo / Main"]').click()
    page.locator('.menu-top[data-menu="projet"]').click()
    page.locator(".menu-item", has_text="Options du projet…").click()
    expect(page.locator(PAGE)).to_be_visible()
    page.locator('.tab[title="Demo / Main"]').click()
    page.locator('#inspector [data-key="project-options"]').click()
    expect(page.locator(PAGE)).to_be_visible()
    page.locator('.tab[title="Demo / Main"]').click()
    expect(page.locator(PAGE)).to_have_count(0)
    page.locator("#canvas").click(position={"x": 5, "y": 5})
    page.keyboard.press("Alt+Enter")
    expect(page.locator(PAGE)).to_be_visible()
    assert page.locator(".tab").count() == 2
    # Les flèches passent d'une rubrique à l'autre.
    page.locator(".rub-item", has_text="Sortie").click()
    page.keyboard.press("ArrowDown")
    expect(page.locator(".po-title")).to_have_text("Exécution")
    page.keyboard.press("End")
    expect(page.locator(".po-title")).to_have_text("Lignes de commande")
    expect(page.locator(".rub-item:focus")).to_have_text("Lignes de commande")
    rubrique_(page, "Liaison")
    page.reload()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Demo / Options")
    expect(page.locator(".po-title")).to_have_text("Liaison")


def test_chercher_un_reglage(app):
    """La recherche montre les réglages trouvés, prêts à changer, sous le nom de leur rubrique, et combien chacune en a ; sans
    accents ni majuscules, par le nom ou par l'option du compilateur. Échap l'efface."""
    srv, page = app
    options(page)
    champ = page.locator('[data-key="rub-query"]')
    champ.fill("en-tetes")
    expect(page.locator(".po-found .po-row")).to_have_count(1)
    expect(page.locator(".rub-item", has_text="Compilateur").locator(".rub-found")).to_have_text("1")
    assert page.locator(".rub-item.none").count() == 6
    champ.fill("-O2")
    expect(page.locator(".po-found .po-name > span").first).to_have_text("Optimisation")
    expect(page.locator(".po-modes")).to_have_count(1)
    champ.fill("dossier")
    trouves = page.locator(".po-found")
    expect(trouves).to_have_count(4)                                     # Sortie, Exécution, Compilateur, Liaison
    champ.press("Enter")                                                 # le premier réglage trouvé
    expect(page.locator('[data-key="po-build.copy"]')).to_be_focused()
    champ.fill("rien de tel")
    expect(page.locator(".po-body")).to_have_text("Aucun réglage de ce nom.")
    champ.press("Escape")
    expect(champ).to_have_value("")
    expect(champ).to_be_focused()
    expect(page.locator(".po-title")).to_have_text("Vue d'ensemble")
    champ.fill("symboles")
    page.locator(".po-found > .link").click()
    expect(page.locator(".po-title")).to_have_text("Compilateur")
    expect(champ).to_have_value("")


# --- régler ----------------------------------------------------------------------------------------------------------------------

def test_une_liste(app):
    """Une liste a toujours une ligne vide : ce qu'on y écrit s'ajoute quand on la quitte, ou à Entrée, et la suivante s'écrit
    aussitôt. Une entrée vaut partout ou dans un mode ; elle se corrige, change de place, se retire."""
    srv, page = app
    options(page, "Demo", "Compilateur")
    nom, valeur = neuve(page, "build.defines").first, neuve(page, "build.defines").last
    nom.fill("BANC")
    valeur.click()                                                       # d'un champ à l'autre de la même ligne : rien ne part
    page.keyboard.type("3")
    assert "build" not in manifeste(srv, "Demo")
    page.keyboard.press("Enter")
    attend(page, srv, "Demo", lambda m: m.get("build") == {"defines": ["BANC=3"]})
    expect(nom).to_be_focused()
    expect(nom).to_have_value("")
    expect(valeur).to_have_value("")
    page.keyboard.type("SIMULE")
    page.keyboard.press("Enter")
    attend(page, srv, "Demo", lambda m: m["build"] == {"defines": ["BANC=3", "SIMULE"]})
    montre(page, "build.defines", [["BANC", "3", "Partout"], ["SIMULE", "", "Partout"]])
    # Dans un seul mode : la ligne change de liste.
    reglage(page, "build.defines").locator("select").nth(1).select_option(label="Débogage")
    attend(page, srv, "Demo", lambda m: m["build"] == {"defines": ["BANC=3"], "debug": {"defines": ["SIMULE"]}})
    # Son nom corrigé garde sa valeur ; sa valeur vidée la remet à 1.
    champs = reglage(page, "build.defines").locator(".po-line:not(.po-new) input")
    champs.nth(0).fill("BANC_2")
    champs.nth(1).click()
    attend(page, srv, "Demo", lambda m: m["build"]["defines"] == ["BANC_2=3"])
    expect(champs.nth(1)).to_be_focused()                                # la page s'est redessinée : le champ est resté le sien
    champs.nth(1).fill("")
    champs.nth(1).press("Enter")
    attend(page, srv, "Demo", lambda m: m["build"]["defines"] == ["BANC_2"])

    # L'ordre des dossiers d'en-têtes compte.
    chemin = neuve(page, "build.includes")
    for d in ("un", "deux", "trois"):
        chemin.fill(d)
        chemin.press("Enter")
    attend(page, srv, "Demo", lambda m: m["build"].get("includes") == ["un", "deux", "trois"])
    page.wait_for_function("document.querySelectorAll('[data-option=\"build.includes\"] .po-item').length === 4")
    ligne = reglage(page, "build.includes").locator(".po-item").nth(2)
    ligne.hover()
    ligne.get_by_label("Monter").click()
    attend(page, srv, "Demo", lambda m: m["build"]["includes"] == ["un", "trois", "deux"])
    expect(reglage(page, "build.includes").locator(".po-item input").nth(1)).to_have_value("trois")
    premiere = reglage(page, "build.includes").locator(".po-item").first
    premiere.hover()
    premiere.get_by_label("Retirer un").click()
    attend(page, srv, "Demo", lambda m: m["build"]["includes"] == ["trois", "deux"])
    # Vidée, elle s'en va ; et le champ où l'on était déjà reste celui de la suivante, avec son texte.
    expect(reglage(page, "build.includes").locator(".po-item")).to_have_count(3)
    champs = reglage(page, "build.includes").locator(".po-line:not(.po-new) input")
    champs.nth(0).fill("")
    champs.nth(1).click()
    attend(page, srv, "Demo", lambda m: m["build"]["includes"] == ["deux"])
    expect(reglage(page, "build.includes").locator(".po-item")).to_have_count(2)
    expect(champs.nth(0)).to_be_focused()
    expect(champs.nth(0)).to_have_value("deux")
    page.locator(".po-title").click()
    page.wait_for_timeout(200)
    assert manifeste(srv, "Demo")["build"]["includes"] == ["deux"]
    assert manifeste(srv, "Demo")["format"] == 3


# Retient ce que la page envoie à project.json, jusqu'à ce qu'on ouvre : window.__ouvre().
RETIENT = """() => {
    const send = window.fetch;
    const porte = new Promise((r) => { window.__ouvre = r; });
    window.fetch = async (...args) => {
        if (String(args[0]).includes('/api/project/options') && args[1]?.method === 'POST') await porte;
        return send(...args);
    };
}"""


def test_ecrire_plus_vite_que_l_outil(app):
    """Un dossier lent (un disque de réseau, un nuage) : on n'attend pas qu'un réglage soit écrit pour passer au suivant. Rien de
    ce qu'on a tapé ne se perd, ni ne revient un instant à son ancienne valeur."""
    srv, page = app
    srv.post("/api/project/options", {"project": "Demo", "set": {"build.defines": ["BANC=3", "VIEUX"]}})
    page.evaluate("import('/js/store.js').then((m) => m.loadState())")
    options(page, "Demo", "Compilateur")
    page.evaluate(RETIENT)
    champs = reglage(page, "build.defines").locator(".po-line:not(.po-new) input")
    champs.nth(0).fill("BANC_2")
    champs.nth(1).click()
    expect(page.locator(".po-state")).to_have_text("Enregistrement…")    # l'écran s'est redessiné, rien n'est encore écrit
    expect(champs.nth(0)).to_have_value("BANC_2")
    champs.nth(1).fill("4")
    nom, valeur = neuve(page, "build.defines").first, neuve(page, "build.defines").last
    nom.fill("NEUF")
    nom.press("Enter")
    page.keyboard.type("AUTRE")
    valeur.fill("5")
    ligne = reglage(page, "build.defines").locator(".po-item").nth(1)
    ligne.hover()
    ligne.get_by_label("Retirer VIEUX").click()
    voulu = [["BANC_2", "4", "Partout"], ["NEUF", "", "Partout"], ["AUTRE", "5", "Partout"]]
    montre(page, "build.defines", voulu)
    assert manifeste(srv, "Demo")["build"]["defines"] == ["BANC=3", "VIEUX"]
    page.evaluate("window.__ouvre()")
    attend(page, srv, "Demo", lambda m: m["build"]["defines"] == ["BANC_2=4", "NEUF", "AUTRE=5"])
    expect(page.locator(".po-state")).to_have_text("Enregistré")
    montre(page, "build.defines", voulu)


def test_une_ligne_commencee_reste(app):
    """Ce qu'on tape dans la ligne vide ne se perd pas quand l'éditeur se redessine, et ne part pas avant qu'on la quitte. Quittée
    pour un autre onglet, elle s'ajoute."""
    srv, page = app
    options(page, "Demo", "Liaison")
    champ = neuve(page, "build.libs")
    champ.click()
    page.keyboard.type("user")
    srv.post("/api/project/options", {"project": "Demo", "set": {"build.libs": ["m"]}})
    page.evaluate("import('/js/store.js').then((m) => m.loadState())")
    expect(reglage(page, "build.libs").locator(".po-item")).to_have_count(2)
    page.keyboard.type("32")
    expect(champ).to_have_value("user32")
    assert manifeste(srv, "Demo")["build"]["libs"] == ["m"]
    page.locator('.tab[title="Demo / Main"]').click()
    attend(page, srv, "Demo", lambda m: m["build"]["libs"] == ["m", "user32"])


def test_ce_qui_est_refuse_et_ce_qui_manque(refus):
    """Une valeur que l'outil refuse reste dans son champ, la raison dessous ; rien n'est écrit. Un dossier qui n'existe pas
    s'écrit, et le dit ; il cesse de le dire dès qu'il existe."""
    srv, page = refus
    options(page, "Demo", "Sortie")
    nom = page.locator('[data-key="po-build.name"]')
    expect(nom).to_have_attribute("placeholder", "Demo")
    nom.fill("a/b")
    nom.press("Enter")
    expect(reglage(page, "build.name").locator(".field-error")).to_contain_text("build.name")
    expect(nom).to_have_value("a/b")
    assert "build" not in manifeste(srv, "Demo")
    page.get_by_role("button", name="Reprendre la valeur enregistrée").click()
    expect(nom).to_have_value("")
    nom.fill("banc-1")
    nom.press("Enter")
    attend(page, srv, "Demo", lambda m: m.get("build") == {"name": "banc-1"})
    expect(reglage(page, "build.name").locator(".field-error")).to_have_count(0)
    expect(reglage(page, "build.name").locator(".po-said")).to_contain_text("banc-1")

    rubrique_(page, "Compilateur")
    nom = neuve(page, "build.defines").first
    nom.fill("9X")
    nom.press("Enter")
    expect(reglage(page, "build.defines").locator(".field-error")).to_contain_text("9X")
    expect(nom).to_have_value("9X")
    nom.fill("")                                                         # effacée, elle ne dit plus rien
    nom.press("Tab")
    page.locator(".po-title").click()
    expect(reglage(page, "build.defines").locator(".field-error")).to_have_count(0)
    nom.fill("9X")
    nom.press("Enter")
    expect(reglage(page, "build.defines").locator(".field-error")).to_contain_text("9X")
    nom.fill("X9")
    nom.press("Enter")
    attend(page, srv, "Demo", lambda m: m["build"].get("defines") == ["X9"])
    expect(reglage(page, "build.defines").locator(".field-error")).to_have_count(0)

    chemin = neuve(page, "build.includes")
    chemin.fill("vendor/include")
    chemin.press("Enter")
    expect(reglage(page, "build.includes").locator(".po-note")).to_have_text("Le dossier d'en-têtes « vendor/include » n'existe pas.")
    os.makedirs(os.path.join(srv.workspace, "Demo", "vendor", "include"))
    page.evaluate("import('/js/store.js').then((m) => m.loadState())")
    expect(reglage(page, "build.includes").locator(".po-note")).to_have_count(0)


def test_choisir_un_dossier(app):
    """Le petit dossier d'un champ ouvre le navigateur de fichiers sur le projet ; ce qu'on y prend s'écrit depuis le dossier du
    projet."""
    srv, page = app
    os.makedirs(os.path.join(srv.workspace, "Demo", "vendor", "include"))
    options(page, "Demo", "Compilateur")
    reglage(page, "build.includes").locator(".po-new button.ic").click()
    page.locator(".fb-row", has_text="vendor").dblclick()
    page.locator(".fb-row", has_text="include").click()
    page.locator(".dialog button[type=submit]").click()
    attend(page, srv, "Demo", lambda m: m.get("build") == {"includes": ["vendor/include"]})
    expect(reglage(page, "build.includes").locator(".po-item")).to_have_count(2)


def test_un_choix_par_mode(app):
    """L'optimisation et les symboles se disent pour chaque mode. Un project.json qui les dit pour les deux à la fois est
    respecté : en changer un garde l'autre. Les lignes de commande le montrent."""
    srv, page = app
    srv.post("/api/project/options", {"project": "Demo", "set": {"build.optimize": "3"}})
    page.evaluate("import('/js/store.js').then((m) => m.loadState())")
    options(page, "Demo", "Compilateur")
    deb, opt = (page.locator(f'[data-key="po-build.{m}.optimize"]') for m in ("debug", "release"))
    expect(deb).to_have_value("3")
    expect(opt).to_have_value("3")
    deb.select_option("g")
    attend(page, srv, "Demo", lambda m: m["build"] == {"debug": {"optimize": "g"}, "release": {"optimize": "3"}})
    page.locator('[data-key="po-build.warnings"]').select_option("extra")
    attend(page, srv, "Demo", lambda m: m["build"].get("warnings") == "extra")
    rubrique_(page, "Lignes de commande")
    expect(page.locator(".po-pre").first).to_contain_text("-O3")
    expect(page.locator(".po-pre").first).to_contain_text("-Wall -Wextra")
    page.locator(".po-seg button", has_text="Débogage").click()
    expect(page.locator(".po-pre").first).to_contain_text("-Og")
    expect(page.locator(".po-cmd-head").last).to_have_text("Édition de liens")
    # La vue d'ensemble dit ce qui est réglé ; chaque ligne y mène, et sait le remettre d'office.
    rubrique_(page, "Vue d'ensemble")
    assert page.locator(".po-chosen-go").evaluate_all("(l) => l.map((e) => [...e.children].map((x) => x.textContent).join(' : '))") == [
        "Optimisationdébogage : Débogage (-Og)", "Optimisationoptimisé : Maximale (-O3)", "Avertissements : Étendus (-Wall -Wextra)"]
    page.get_by_label("Remettre d'office : Signaler").click()
    attend(page, srv, "Demo", lambda m: "warnings" not in m["build"])
    page.locator(".po-chosen-go").first.click()
    expect(page.locator(".po-title")).to_have_text("Compilateur")
    expect(deb).to_be_focused()


# --- la place ----------------------------------------------------------------------------------------------------------------------

# Ce qui dépasse de sa carte ou de sa section, une liste qui coupe le choix qu'elle montre (listes), un champ où l'on ne peut rien lire.
CE_QUI_NE_TIENT_PAS = """([ou, listes]) => {
  const dit = [], corps = document.querySelector('.po-body');
  const nom = (e) => e.dataset?.key || e.closest('[data-key]')?.dataset.key || e.className || e.tagName;
  if (corps.scrollWidth > corps.clientWidth + 1) dit.push(`${ou} : la page défile de côté`);
  for (const boite of corps.querySelectorAll('.po-card, .sec-body, .po-pre')) {
    const droite = boite.getBoundingClientRect().right + 0.5;
    for (const e of boite.querySelectorAll('*')) {
      const r = e.getBoundingClientRect();
      if (r.width && r.right > droite) dit.push(`${ou} : ${nom(e)} dépasse de ${Math.round(r.right - droite)} px`);
    }
  }
  const toile = document.createElement('canvas').getContext('2d');
  for (const c of corps.querySelectorAll('select, input[type=text]')) {
    const large = c.getBoundingClientRect().width;
    if (large && large < 60) dit.push(`${ou} : ${nom(c)} fait ${Math.round(large)} px`);
    if (!large || !listes || c.tagName !== 'SELECT') continue;
    const style = getComputedStyle(c);
    toile.font = style.font;
    const choix = c.selectedOptions[0].text;
    if (toile.measureText(choix).width + parseFloat(style.paddingLeft) + parseFloat(style.paddingRight) + 16 > large) dit.push(`${ou} : ${nom(c)} coupe « ${choix} »`);
  }
  return dit;
}"""


def test_rien_ne_depasse(app):
    """Chaque rubrique d'une DLL dont tout est réglé, dans des fenêtres de plus en plus étroites, les deux colonnes ouvertes : rien
    ne sort de sa carte ni de sa section, et chaque liste montre son choix entier — sauf dans la plus petite. Les réglages du
    compilateur, dont deux listes se suivent sur une ligne, se mesurent à chaque pas : la place y change à plusieurs seuils."""
    srv, page = app
    d = os.path.join(srv.workspace, "DemoBibliotheque")
    os.makedirs(os.path.join(d, "banc"))
    with open(os.path.join(d, "banc", "essai"), "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n")
    os.chmod(os.path.join(d, "banc", "essai"), 0o755)
    code, res = srv.post("/api/project/options", {"project": "DemoBibliotheque", "set": {
        "build.name": "statistiques", "build.version.number": "1.4", "build.version.product": "Statistiques de mesure", "build.files": ["donnees/*.csv"],
        "build.debug.optimize": "g", "build.release.optimize": "fast", "build.warnings": "strict", "build.defines": ["VOIES=8"], "build.debug.defines": ["TRACE"],
        "build.includes": ["vendor/include"], "build.flags": ["-march=native"], "build.release.cxxflags": ["-fno-rtti"], "build.libs": ["m"],
        "build.libdirs": ["vendor/lib"], "build.ldflags": ["-Wl,--as-needed"], "build.before": ["echo avant", "echo encore"], "build.after": ["echo après"],
        "run.program": "banc/essai", "run.args": '--voies 8 "%FILAIRE_SORTIE%"', "run.env": {"BANC_MODE": "%FILAIRE_MODE%"}}})
    assert code == 200, res
    page.reload()
    page.wait_for_selector("#tree .tree-row")
    options(page, "DemoBibliotheque")
    dit = []
    for largeur, hauteur in ((1440, 954), (1280, 860), (1024, 768), (900, 600)):
        page.set_viewport_size({"width": largeur, "height": hauteur})
        for nom in ("Vue d'ensemble", "Sortie", "Exécution", "Compilateur", "Liaison", "Étapes", "Lignes de commande"):
            rubrique_(page, nom)
            if nom in ("Exécution", "Lignes de commande"):
                expect(page.locator(".po-pre").first).to_be_visible()
            dit += page.evaluate(CE_QUI_NE_TIENT_PAS, [f"{largeur} × {hauteur}, {nom}", largeur > 900])
    rubrique_(page, "Compilateur")
    for largeur in range(1600, 990, -10):
        page.set_viewport_size({"width": largeur, "height": 860})
        page.evaluate("() => new Promise((f) => requestAnimationFrame(() => requestAnimationFrame(f)))")
        dit += page.evaluate(CE_QUI_NE_TIENT_PAS, [f"{largeur} de large", True])
    assert not dit, "\n".join(dit)
    # Playwright cache les barres de défilement : c'est la page qui leur garde une place, la même dans chaque rubrique.
    assert page.evaluate("getComputedStyle(document.querySelector('.po-body')).scrollbarGutter") == "stable"


# --- compiler, exécuter ------------------------------------------------------------------------------------------------------------

def test_compiler_et_nettoyer(app):
    """La page agit sur son projet, qui n'est pas forcément le projet actif : le compiler, l'exécuter, nettoyer. Elle dit ce qui est
    produit, et quand."""
    srv, page = app
    options(page, "DemoBoucles")
    sortie = page.locator('[data-key="po-card-Sortie"]')
    expect(sortie.locator(".po-badge")).to_have_text("À compiler")
    page.locator('[data-key="po-build"]').click()
    expect(page.locator("#status")).to_have_text("Compilation réussie", timeout=60000)
    expect(sortie.locator(".po-badge")).to_have_text("Compilé")
    expect(sortie).to_contain_text(" Ko, à ")
    assert os.path.exists(os.path.join(srv.workspace, "DemoBoucles", "build", "bin", "DemoBoucles"))
    page.locator('[data-key="po-run"]').click()
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    page.locator('[data-key="po-clean"]').click()
    expect(page.locator(".toast")).to_contain_text("fichiers retirés de build/.")
    expect(sortie.locator(".po-badge")).to_have_text("À compiler")
    assert not os.path.exists(os.path.join(srv.workspace, "DemoBoucles", "build"))
    page.locator('[data-key="po-active"]').click()
    expect(page.locator(".tree-row.project.current")).to_have_attribute("data-project", "DemoBoucles")
    expect(page.locator('[data-key="po-active"]')).to_have_count(0)


def test_le_programme_cible_d_une_dll(app, hote):  # noqa: F811
    """Une DLL ne s'exécute pas seule : la console propose de lui choisir un programme cible. Choisi, F5 la compile puis le lance,
    avec la ligne de commande que montrent la console et la page."""
    srv, page = app
    d = os.path.join(srv.workspace, "DemoBibliotheque")
    os.makedirs(os.path.join(d, "banc"))
    shutil.copy(hote, os.path.join(d, "banc", "hote"))
    activate(page, "DemoBibliotheque")
    page.locator('#dock-tools [data-key="run-options"]').click()
    expect(page.locator(".po-title")).to_have_text("Exécution")
    programme = page.locator('[data-key="po-run.program"]')
    expect(programme).to_be_focused()
    expect(reglage(page, "preview")).to_contain_text("ne s'exécute pas seule")
    programme.fill("banc/hotte")
    programme.press("Enter")
    expect(reglage(page, "run.program").locator(".po-note")).to_contain_text("Le programme cible est introuvable")
    programme.fill("banc/hote")
    programme.press("Enter")
    attend(page, srv, "DemoBibliotheque", lambda m: m.get("run") == {"program": "banc/hote"})
    expect(reglage(page, "preview").locator(".po-pre")).to_have_text("banc/hote")
    expect(page.locator("#btn-run")).to_have_attribute("title", "Compiler la bibliothèque du projet actif, « DemoBibliotheque », puis lancer son programme cible, « banc/hote » (F5)")
    # Une variable s'insère où l'on écrit.
    arguments_ = page.locator('[data-key="po-run.args"]')
    arguments_.click()
    page.locator('[data-key="po-var-FILAIRE_SORTIE"]').click()
    expect(arguments_).to_have_value('"%FILAIRE_SORTIE%"')
    page.keyboard.type(" -v")
    page.keyboard.press("Enter")
    attend(page, srv, "DemoBibliotheque", lambda m: m["run"] == {"program": "banc/hote", "args": '"%FILAIRE_SORTIE%" -v'})
    console = page.locator("#dock-tools .args")
    expect(console).to_have_value('"%FILAIRE_SORTIE%" -v')
    page.keyboard.press("F5")
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    expect(page.locator("#console-out")).to_contain_text("libDemoBibliotheque.so] [-v]")
    expect(page.locator("#console-out")).to_contain_text("moyenne 3")
    # Dans la console, puis dans la page.
    console.fill("%FILAIRE_SORTIE%")
    console.press("Tab")
    attend(page, srv, "DemoBibliotheque", lambda m: m["run"]["args"] == "%FILAIRE_SORTIE%")
    expect(arguments_).to_have_value("%FILAIRE_SORTIE%")
    # Le menu du projet le dit aussi.
    page.locator('.tree-row.project[data-project="DemoBibliotheque"]').click(button="right")
    expect(page.locator(".menu-item", has_text="Exécuter")).to_be_visible()
    page.keyboard.press("Escape")


def test_la_ligne_de_commande_de_la_console(app):
    """Ce qu'on tape dans la console va dans project.json, et toujours avant le lancement. Celle que le navigateur retenait
    jusqu'à la 0.62 y passe au premier."""
    srv, page = app
    page.evaluate("""async () => {
        const { S } = await import('/js/store.js');
        localStorage.setItem(`filaire.args\\n${S.info.workspace}\\nDemo`, '--ancienne=1');
    }""")
    page.reload()
    page.wait_for_selector(".node")
    champ = page.locator("#dock-tools .args")
    expect(champ).to_have_value("--ancienne=1")
    options(page, "Demo", "Exécution")
    expect(page.locator('[data-key="po-run.args"]')).to_have_value("--ancienne=1")
    assert "run" not in manifeste(srv, "Demo")
    champ.fill("--help")
    page.keyboard.press("F5")                                            # sans avoir quitté le champ
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    assert manifeste(srv, "Demo")["run"] == {"args": "--help"}
    assert page.evaluate("Object.keys(localStorage).filter((k) => k.startsWith('filaire.args'))") == []
    champ.fill("")
    attend(page, srv, "Demo", lambda m: "run" not in m)                  # peu après la frappe, sans rien quitter
    expect(page.locator('[data-key="po-run.args"]')).to_have_value("")
