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
from test_options_projet import faux_gxx, poste, regle  # noqa: F401
from test_programme_cible import dll, hote, se_dit_en_32_bits  # noqa: F401
from test_ui import FENETRE, activate, app, browser  # noqa: F401

PAGE = "#page.options"


def manifeste(srv, projet):
    with open(os.path.join(srv.workspace, projet, "project.json"), encoding="utf-8") as f:
        return json.load(f)


def attend(page, srv, projet, verifie):
    """Attend que project.json dise ce qu'on vient de régler : l'écriture part quand on quitte le champ."""
    for _ in range(100):
        lu = manifeste(srv, projet)
        try:
            if verifie(lu):
                return lu
        except KeyError:   # l'option cherchée n'y est pas encore
            pass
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


def relit(page):
    """L'éditeur relit le workspace : ce qui a changé sur le disque se voit, et la page se redessine."""
    page.evaluate("import('/js/store.js').then((m) => m.loadState())")


def sections(page, *titres):
    """Attend que la rubrique montrée ait ces sections, et pas d'autre."""
    expect(page.locator(".po-body .sec-title")).to_have_text(list(titres))


@pytest.fixture()
def refus(browser):
    """Comme « app », pour un essai où l'outil refuse des valeurs, ou de compiler : le navigateur en écrit une ligne dans sa console,
    attendue."""
    with Server() as srv:
        page = browser.new_page(viewport=dict(FENETRE))
        problemes = []
        page.on("console", lambda m: problemes.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problemes.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".node")
        yield srv, page
        page.close()
        autres = [p for p in problemes if "status of 400" not in p and not p.startswith("ApiError: Ce projet est en 32 bits")]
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
    ligne = reglage(page, "build.includes").locator(".po-item").nth(1)
    ligne.hover()
    ligne.get_by_label("Descendre").click()
    attend(page, srv, "Demo", lambda m: m["build"]["includes"] == ["un", "trois", "deux"])
    expect(ligne.locator("input")).to_have_value("trois")
    ligne.hover()
    ligne.get_by_label("Monter").click()
    attend(page, srv, "Demo", lambda m: m["build"]["includes"] == ["trois", "un", "deux"])
    expect(ligne.locator("input")).to_have_value("un")
    ligne.hover()
    ligne.get_by_label("Retirer un").click()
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


def test_lancer_pendant_que_ca_s_ecrit(app):
    """Le même dossier lent : un lancement attend que ce qu'on vient de changer soit écrit ; il ne part pas avec ce qu'il y avait
    avant."""
    srv, page = app
    page.evaluate("""() => {
        const send = window.fetch;
        window.__enRoute = 0;      // les changements du projet qui s'écrivent
        window.__partis = [];      // combien il en restait, à chaque compilation demandée
        window.fetch = async (...args) => {
            const adresse = String(args[0]);
            if (adresse.includes('/api/build')) window.__partis.push(window.__enRoute);
            if (adresse.includes('/api/build') && window.__refuse) return new Response('{ "ok": false, "error": "Pour voir." }');
            if (!/\\/api\\/project\\/(options|globals|types|macros)/.test(adresse)) return send(...args);
            window.__enRoute++;
            await new Promise((r) => setTimeout(r, 400));
            try { return await send(...args); } finally { window.__enRoute--; }
        };
    }""")
    # Les arguments : le champ quitté, ils s'écrivent, et F5 suit aussitôt.
    page.locator("#dock-tools .args").fill("--x=2")
    page.locator("#canvas").focus()
    page.keyboard.press("F5")
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    expect(page.locator("#console-out")).to_contain_text("Exécution de Demo --x=2…")
    # Les arguments encore, sans passer par un champ ; une option, une variable globale, un type, une macro.
    page.evaluate("""async () => {
        const store = await import('/js/store.js');
        window.__refuse = true;
        for (const change of [
            () => { store.setRunArgs('Demo', '--x=3'); store.saveRunArgs('Demo'); },
            () => { store.changeOptions('Demo', { 'build.defines': ['NEUF=1'] }); },
            () => { store.addGlobal('Demo', { name: 'neuve', type: 'i32' }); },
            () => { store.changeTypes('Demo', (types) => [...types, { id: 't1', kind: 'cluster', name: 'Neuf', fields: [{ id: 'f1', name: 'x', type: 'f64' }] }]); },
            () => { store.addMacro('Demo', { name: 'NEUVE', value: '1' }); },
        ]) {
            change();
            await store.build(true);
        }
    }""")
    assert page.evaluate("window.__partis") == [0] * 6
    lu = {nom: json.load(open(os.path.join(srv.workspace, "Demo", nom + ".json"), encoding="utf-8")) for nom in ("project", "globals", "types", "macros")}
    assert lu["project"]["run"] == {"args": "--x=3"} and lu["project"]["build"] == {"defines": ["NEUF=1"]}
    assert "neuve" in str(lu["globals"]) and "Neuf" in str(lu["types"]) and "NEUVE" in str(lu["macros"])
    # Une copie, un changement de nom attendent de même : une option, la ligne de commande qu'on vient de taper, les deux.
    page.evaluate("""async () => {
        const store = await import('/js/store.js');
        store.changeOptions('Demo', { 'build.name': 'neuf' });
        await store.duplicateProject('Demo', 'Copie');
        store.setRunArgs('Demo', '--x=4');
        await store.duplicateProject('Demo', 'Autre');
        store.setRunArgs('Demo', '--x=5');
        store.saveRunArgs('Demo');
        store.changeOptions('Demo', { 'build.name': 'banc' });
        await store.renameProject('Demo', 'Banc');
    }""")
    lu = {nom: manifeste(srv, nom) for nom in ("Copie", "Autre", "Banc")}
    assert [(m["build"]["name"], m["run"]["args"]) for m in lu.values()] == [("neuf", "--x=3"), ("neuf", "--x=4"), ("banc", "--x=5")]


def test_f5_prend_ce_qu_on_tape(app):
    """F5, F10 et Ctrl+B valident le champ où l'on est, comme Ctrl+S : une constante dans sa fiche, une option. Dans la console, où
    l'on relance souvent, il garde le clavier."""
    srv, page = app
    page.locator('.node[data-id="n5"]').click()
    page.locator('#inspector [data-key="value"]').fill("Essai = ")
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text("Essai = 9.75", timeout=60000)
    expect(page.locator("#status")).to_have_text("Programme terminé")
    options(page, "Demo", "Compilateur")
    neuve(page, "build.defines").first.click()
    page.keyboard.type("BANC")
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text("-DBANC", timeout=60000)
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    assert manifeste(srv, "Demo")["build"] == {"defines": ["BANC"]}
    page.locator(".rub-item", has_text="Sortie").click()
    page.locator('[data-key="po-build.name"]').click()
    page.keyboard.type("banc")
    page.keyboard.press("Control+b")
    expect(page.locator("#status")).to_have_text("Compilation réussie", timeout=60000)
    assert os.path.exists(os.path.join(srv.workspace, "Demo", "build", "bin", "banc"))
    champ = page.locator("#dock-tools .args")
    champ.click()
    page.keyboard.type("--x=2")
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text("--x=2…", timeout=60000)
    expect(page.locator("#status")).to_have_text("Programme terminé")
    expect(champ).to_be_focused()
    page.locator('[data-key="po-build.name"]').fill("pas")
    page.keyboard.press("F10")
    expect(page.locator("#run-label")).to_have_text("En pause", timeout=60000)
    page.keyboard.press("F5")
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=60000)
    assert manifeste(srv, "Demo")["build"]["name"] == "pas" and os.path.exists(os.path.join(srv.workspace, "Demo", "build", "bin", "pas"))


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
    nom.fill("banc-1")                                                   # corrigée dans son champ
    nom.press("Enter")
    attend(page, srv, "Demo", lambda m: m.get("build") == {"name": "banc-1"})
    expect(reglage(page, "build.name").locator(".field-error")).to_have_count(0)
    expect(reglage(page, "build.name").locator(".po-said")).to_contain_text("banc-1")
    expect(nom).to_have_value("banc-1")
    nom.fill("c/d")                                                      # ou abandonnée
    nom.press("Enter")
    expect(reglage(page, "build.name").locator(".field-error")).to_contain_text("build.name")
    page.get_by_role("button", name="Reprendre la valeur enregistrée").click()
    expect(reglage(page, "build.name").locator(".field-error")).to_have_count(0)
    expect(nom).to_have_value("banc-1")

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
    # Refusée une fois la ligne quittée, elle y revient, et y reste quand la page se redessine.
    nom.fill("8Y")
    neuve(page, "build.defines").last.fill("1")
    page.locator(".po-title").click()
    expect(reglage(page, "build.defines").locator(".field-error")).to_contain_text("8Y")
    relit(page)
    page.wait_for_timeout(150)
    expect(nom).to_have_value("8Y")
    expect(neuve(page, "build.defines").last).to_have_value("1")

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
    # Un choix de la page vaut pour les deux modes : ce qu'un project.json écrit à la main dit d'un seul se voit, et se retire.
    srv.post("/api/project/options", {"project": "Demo", "set": {"build.release.warnings": "strict", "build.debug.werror": True}})
    relit(page)
    expect(reglage(page, "build.warnings").locator(".po-said")).to_have_text("Optimisé : Stricts (-Wconversion…). Retirer")
    expect(reglage(page, "build.werror").locator(".po-said")).to_have_text("En débogage : oui. Retirer")
    for cle in ("build.warnings", "build.werror"):
        reglage(page, cle).get_by_role("button", name="Retirer").click()
        expect(reglage(page, cle).locator(".po-said")).to_have_count(0)
    attend(page, srv, "Demo", lambda m: m["build"] == {"warnings": "extra", "debug": {"optimize": "g"}, "release": {"optimize": "3"}})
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


def test_ce_que_regle_chaque_sorte_de_projet(app):
    """Un programme n'a pas de programme cible ; une DLL n'a pas de fenêtre ; une bibliothèque statique n'a ni icône, ni DLL à
    copier. La recherche ne trouve pas ce que le projet n'a pas. La norme du C vient avec un fichier C, et les vieilles normes du
    C++ avec un projet qui n'a que du code écrit à la main."""
    srv, page = app
    champ = page.locator('[data-key="rub-query"]')
    normes = page.locator('[data-key="po-standard"] option')
    options(page, "Demo", "Sortie")
    sections(page, "Fichier produit", "Fenêtre", "Icône et version")
    rubrique_(page, "Exécution")
    sections(page, "Lancement")
    champ.fill("hôte")                                                   # le programme cible, et la DLL qu'on copie à côté
    expect(page.locator(".po-body")).to_have_text("Aucun réglage de ce nom.")
    champ.press("Escape")
    rubrique_(page, "Compilateur")
    expect(normes).to_have_text(["C++17", "C++20", "C++23"])
    expect(reglage(page, "cstandard")).to_have_count(0)
    assert srv.post("/api/code/create", {"project": "Demo", "name": "calcul.c"})[0] == 200
    relit(page)
    norme_c = page.locator('[data-key="po-cstandard"]')
    expect(norme_c).to_have_value("c11")
    norme_c.select_option("c17")
    attend(page, srv, "Demo", lambda m: m.get("cstandard") == "c17")

    options(page, "DemoBibliotheque", "Sortie")
    sections(page, "Fichier produit", "Icône et version")
    rubrique_(page, "Exécution")
    sections(page, "Programme cible", "Lancement")
    expect(reglage(page, "run.copy")).to_have_count(1)
    champ.fill("hôte")
    expect(page.locator(".po-found .po-row")).to_have_count(2)
    champ.press("Escape")
    rubrique_(page, "Sortie")
    page.locator('[data-key="po-type"]').select_option("lib")
    sections(page, "Fichier produit")
    rubrique_(page, "Exécution")
    sections(page, "Programme cible", "Lancement")
    expect(reglage(page, "run.copy")).to_have_count(0)
    champ.fill("hôte")
    expect(page.locator(".po-found .po-row")).to_have_count(1)
    champ.press("Escape")
    rubrique_(page, "Liaison")
    expect(page.locator(".po-body")).to_contain_text("Une bibliothèque statique ne se lie pas")

    assert srv.post("/api/project/create", {"name": "Texte", "kind": "cpp"})[0] == 200
    relit(page)
    options(page, "Texte", "Compilateur")
    expect(normes).to_have_text(["C++11", "C++14", "C++17", "C++20", "C++23"])


def test_une_valeur_vide_ou_d_office(app):
    """Une case décochée et « D'office » n'écrivent rien ; une variable d'environnement peut être vide, une définition aussi."""
    srv, page = app
    options(page, "Demo", "Sortie")
    console = page.locator('[data-key="po-build.window"]')
    console.select_option(label="Cachée")
    attend(page, srv, "Demo", lambda m: m.get("build") == {"window": True})
    console.select_option(label="Affichée")
    attend(page, srv, "Demo", lambda m: m.get("build") == {"window": False})
    console.select_option(label="D'office")
    attend(page, srv, "Demo", lambda m: "build" not in m)

    rubrique_(page, "Compilateur")
    case = page.locator('[data-key="po-build.werror"]')
    case.check()
    attend(page, srv, "Demo", lambda m: m.get("build") == {"werror": True})
    case.uncheck()
    attend(page, srv, "Demo", lambda m: "build" not in m)

    rubrique_(page, "Exécution")
    nom, valeur = neuve(page, "run.env").first, neuve(page, "run.env").last
    nom.fill("VIDE")
    nom.press("Enter")
    attend(page, srv, "Demo", lambda m: m.get("run") == {"env": {"VIDE": ""}})
    nom.fill("PORT")
    valeur.fill("COM=3")
    valeur.press("Enter")
    attend(page, srv, "Demo", lambda m: m.get("run") == {"env": {"VIDE": "", "PORT": "COM=3"}})
    champs = reglage(page, "run.env").locator(".po-line:not(.po-new) input")
    expect(champs).to_have_count(4)
    champs.nth(0).fill("RIEN")                                           # son nom changé, elle reste vide, et à sa place
    champs.nth(0).press("Enter")
    attend(page, srv, "Demo", lambda m: list(m["run"]["env"].items()) == [("RIEN", ""), ("PORT", "COM=3")])
    champs.nth(3).fill("")                                               # sa valeur vidée, elle garde son nom
    champs.nth(3).press("Enter")
    attend(page, srv, "Demo", lambda m: list(m["run"]["env"].items()) == [("RIEN", ""), ("PORT", "")])

    # « NOM= » dans project.json : une définition vide, et non pas 1.
    srv.post("/api/project/options", {"project": "Demo", "set": {"build.defines": ["VIDE="]}})
    relit(page)
    rubrique_(page, "Compilateur")
    champs = reglage(page, "build.defines").locator(".po-line:not(.po-new) input")
    expect(champs.nth(1)).to_have_value("")
    expect(champs.nth(1)).to_have_attribute("placeholder", "")
    champs.nth(0).fill("RIEN")
    champs.nth(0).press("Enter")
    attend(page, srv, "Demo", lambda m: m["build"]["defines"] == ["RIEN="])


def test_inserer_une_variable(app):
    """Les variables de Filaire s'insèrent là où l'on écrit : un chemin avec ses guillemets, sauf s'il en a déjà ; le mode sans."""
    srv, page = app
    options(page, "Demo", "Exécution")
    arguments_ = page.locator('[data-key="po-run.args"]')
    arguments_.click()
    page.keyboard.type("--dans ")
    page.locator('[data-key="po-var-FILAIRE_PROJET"]').click()
    page.keyboard.type(" --mode ")
    page.locator('[data-key="po-var-FILAIRE_MODE"]').click()
    page.keyboard.type(' --log "')
    page.locator('[data-key="po-var-FILAIRE_BIN"]').click()
    page.keyboard.type('/essai.log"')
    voulu = '--dans "%FILAIRE_PROJET%" --mode %FILAIRE_MODE% --log "%FILAIRE_BIN%/essai.log"'
    expect(arguments_).to_have_value(voulu)
    assert "run" not in manifeste(srv, "Demo")                           # on y écrit encore
    page.keyboard.press("Enter")
    attend(page, srv, "Demo", lambda m: m["run"] == {"args": voulu})
    # Au milieu d'une étape qu'on est en train d'ajouter.
    rubrique_(page, "Étapes")
    etape = page.locator('[data-key="po-build.after-new-text"]')
    etape.click()
    page.keyboard.type("signer  -v")
    for _ in range(3):
        page.keyboard.press("ArrowLeft")
    page.locator('[data-key="po-var-FILAIRE_SORTIE"]').click()
    expect(etape).to_have_value('signer "%FILAIRE_SORTIE%" -v')
    etape.press("Enter")
    attend(page, srv, "Demo", lambda m: m["build"] == {"after": ['signer "%FILAIRE_SORTIE%" -v']})


def test_la_vue_d_ensemble_d_une_dll(app):
    """Sans programme cible, rien à exécuter. Introuvable, la carte dit pourquoi ; trouvé, ce qu'il recevra et d'où il part."""
    srv, page = app
    options(page, "DemoBibliotheque")
    carte = page.locator('[data-key="po-card-Programme cible"]')
    expect(carte).to_contain_text("Aucun")
    expect(carte.locator(".po-badge")).to_have_count(0)
    expect(page.locator('[data-key="po-build"]')).to_be_visible()
    expect(page.locator('[data-key="po-run"]')).to_have_count(0)
    srv.post("/api/project/options", {"project": "DemoBibliotheque", "set": {"run.program": "banc/essai", "run.args": "-v 3"}})
    relit(page)
    expect(page.locator('[data-key="po-run"]')).to_be_visible()
    expect(carte.locator(".po-badge")).to_have_text("Impossible")
    expect(carte).to_contain_text("Le programme cible est introuvable")
    os.makedirs(os.path.join(srv.workspace, "DemoBibliotheque", "banc"))
    with open(os.path.join(srv.workspace, "DemoBibliotheque", "banc", "essai"), "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n")
    os.chmod(os.path.join(srv.workspace, "DemoBibliotheque", "banc", "essai"), 0o755)
    relit(page)
    expect(carte.locator(".po-badge")).to_have_count(0)
    assert carte.locator(".po-card-name, .po-card-line").all_inner_texts() == ["banc/essai", "-v 3", "dans banc"]
    carte.click()
    expect(page.locator(".po-title")).to_have_text("Exécution")
    assert reglage(page, "preview").locator(".po-control > *").all_inner_texts() == ["banc/essai -v 3", "dans banc"]


def test_la_page_garde_sa_place(app):
    """Un dossier relu, un réglage enregistré redessinent la page sans la faire défiler ; une autre rubrique commence en haut. Une
    ligne de commande se copie."""
    srv, page = app
    page.set_viewport_size({"width": 1280, "height": 620})
    options(page, "Demo", "Compilateur")
    expect(reglage(page, "build.includes")).to_have_count(1)
    # Sans la souris : pour un clic, Playwright fait défiler la page quand elle se redessine sous lui.
    page.evaluate("""async () => {
        document.querySelector('.po-body').scrollTop = 160;
        await (await import('/js/store.js')).changeOptions('Demo', { 'build.werror': true });
    }""")
    expect(page.locator('[data-key="po-build.werror"]')).to_be_checked()
    assert page.evaluate("document.querySelector('.po-body').scrollTop") == 160
    relit(page)
    page.wait_for_timeout(200)
    assert page.evaluate("document.querySelector('.po-body').scrollTop") == 160
    rubrique_(page, "Liaison")
    assert page.evaluate("document.querySelector('.po-body').scrollTop") == 0
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    rubrique_(page, "Lignes de commande")
    page.get_by_label("Copier : Édition de liens").click()
    expect(page.locator(".toast")).to_have_text("Copié.")
    copie = page.evaluate("navigator.clipboard.readText()")
    assert copie == page.locator(".po-pre").last.inner_text() and " -o " in copie, copie


def test_les_menus_d_un_projet(app):
    """Le menu d'une DLL sans programme cible mène à celui qu'il faut choisir ; celui du projet actif aussi. « Nettoyer » y est."""
    srv, page = app
    ligne = page.locator('.tree-row.project[data-project="DemoBibliotheque"]')
    ligne.click(button="right")
    expect(page.locator(".menu-item", has_text="Exécuter")).to_have_count(0)
    page.locator(".menu-item", has_text="Choisir un programme cible…").click()
    expect(page.locator(".po-title")).to_have_text("Exécution")
    programme = page.locator('[data-key="po-run.program"]')
    expect(programme).to_be_focused()
    activate(page, "DemoBibliotheque")
    page.locator('.menu-top[data-menu="execution"]').click()
    expect(page.locator('.menu-item[data-key="m-run"]')).to_contain_text("Compiler la bibliothèque")
    expect(page.locator('.menu-item[data-key="m-run-options"]')).to_have_text("Choisir un programme cible…")
    page.keyboard.press("Escape")
    programme.fill("banc/essai")
    programme.press("Enter")
    attend(page, srv, "DemoBibliotheque", lambda m: m.get("run") == {"program": "banc/essai"})
    page.locator('.menu-top[data-menu="execution"]').click()
    expect(page.locator('.menu-item[data-key="m-run"]')).to_contain_text("Exécuter")
    expect(page.locator('.menu-item[data-key="m-run-options"]')).to_have_text("Options d'exécution…")
    page.keyboard.press("Escape")
    os.makedirs(os.path.join(srv.workspace, "DemoBibliotheque", "build", "gen"))
    ligne.click(button="right")
    page.locator(".menu-item", has_text="Nettoyer").click()
    expect(page.locator(".toast")).to_contain_text("nettoyer")
    assert not os.path.exists(os.path.join(srv.workspace, "DemoBibliotheque", "build"))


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
    # Ce qu'une compilation n'a pas écrit reste, et se dit.
    os.makedirs(os.path.join(srv.workspace, "DemoBoucles", "build", "bin"))
    with open(os.path.join(srv.workspace, "DemoBoucles", "build", "bin", "notes.txt"), "w", encoding="utf-8") as f:
        f.write("à garder\n")
    page.locator('[data-key="po-clean"]').click()
    expect(page.locator(".toast", has_text="Rien à nettoyer.")).to_contain_text("Gardés, parce qu'ils ne viennent pas d'une compilation : notes.txt.")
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


def test_l_architecture_d_une_dll(poste, refus, hote):  # noqa: F811
    """Un programme cible en 32 bits ne chargera pas la DLL : un bouton, sous l'avertissement, met le projet en 32 bits. Ce poste n'en a
    pas le compilateur : la page le dit, et mène au réglage ; installé, elle dit lequel servira. La barre d'état montre l'architecture
    du projet actif, et son menu la change."""
    srv, page = refus
    d = dll(srv.workspace, hote, program="banc/hote32")
    se_dit_en_32_bits(d, hote)
    relit(page)
    activate(page, "DemoBibliotheque")
    barre = page.locator("#sb-toolchain")
    expect(barre).to_have_text("g++ 13.2.0 · Optimisé")
    options(page, "DemoBibliotheque", "Exécution")
    note = reglage(page, "run.program").locator(".po-note")
    expect(note).to_have_text("Le programme cible est en 32 bits, et « libDemoBibliotheque.so » en 64 bits : il ne pourra pas la charger. Mettre le projet en 32 bits")
    note.get_by_role("button", name="Mettre le projet en 32 bits").click()
    attend(page, srv, "DemoBibliotheque", lambda m: m.get("build") == {"bits": "32"} and m["format"] == 3)
    expect(note).to_have_count(0)
    expect(barre).to_have_text("32 bits · Optimisé")

    rubrique_(page, "Vue d'ensemble")
    carte = page.locator('[data-key="po-card-Compilateur"]')
    expect(carte.locator(".po-card-name")).to_have_text("Aucun compilateur 32 bits")
    expect(carte.locator(".po-badge")).to_have_text("Manque")
    expect(page.locator('[data-key="po-card-Sortie"]')).to_contain_text("Bibliothèque (.dll), 32 bits")
    expect(page.locator(".po-chosen", has_text="Architecture").locator(".po-chosen-value")).to_have_text("32 bits")
    page.locator('[data-key="po-build"]').click()
    expect(page.locator("#console-out")).to_contain_text("Ce projet est en 32 bits (« Architecture », dans ses options). Ce poste n'a pas de compilateur 32 bits.")
    carte.click()
    expect(page.locator(".po-title")).to_have_text("Sortie")
    choix = page.locator('[data-key="po-build.bits"]')
    expect(choix).to_be_focused()
    assert choix.locator("option").all_inner_texts() == ["D'office : 64 bits", "32 bits", "64 bits"]
    ligne = reglage(page, "build.bits")
    expect(ligne.locator(".po-note")).to_have_text("Ce poste n'a pas de compilateur 32 bits. Installez g++-multilib.")
    etroit = faux_gxx(poste + "/mingw32/bin")
    relit(page)
    expect(ligne.locator(".po-said")).to_have_text(f"g++ 12.1.0, 32 bits : {etroit}")

    # Celle du compilateur du workspace : la barre d'état le nomme. D'office : rien d'écrit, rien à dire. Son menu fait de même.
    choix.select_option("64")
    attend(page, srv, "DemoBibliotheque", lambda m: m.get("build") == {"bits": "64"})
    expect(barre).to_have_text("g++ 13.2.0 · Optimisé")
    choix.select_option("")
    attend(page, srv, "DemoBibliotheque", lambda m: "build" not in m)
    expect(ligne.locator(".po-said")).to_have_count(0)
    expect(barre).to_have_text("g++ 13.2.0 · Optimisé")
    for coche, attendu in ((False, {"bits": "32"}), (True, None)):
        barre.click()
        entree = page.locator(".menu-item", has_text="DemoBibliotheque en 32 bits")
        expect(entree.locator(".menu-mark.on")).to_have_count(1 if coche else 0)
        entree.click()
        attend(page, srv, "DemoBibliotheque", lambda m: m.get("build") == attendu)
        expect(choix).to_have_value("32" if attendu else "")

    # Un programme cible en 64 bits ramène le projet à ce qu'il était : rien n'est écrit non plus.
    regle(d, format=3, build={"bits": "32"}, run={"program": "banc/hote"})
    relit(page)
    rubrique_(page, "Exécution")
    note.get_by_role("button", name="Mettre le projet en 64 bits").click()
    attend(page, srv, "DemoBibliotheque", lambda m: "build" not in m and m["run"] == {"program": "banc/hote"})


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
    expect(page.locator("#console-out")).to_contain_text("Exécution de Demo --help…")
    assert manifeste(srv, "Demo")["run"] == {"args": "--help"}
    assert page.evaluate("Object.keys(localStorage).filter((k) => k.startsWith('filaire.args'))") == []
    champ.fill("")
    attend(page, srv, "Demo", lambda m: "run" not in m)                  # peu après la frappe, sans rien quitter
    expect(page.locator('[data-key="po-run.args"]')).to_have_value("")
    # Un projet renommé aussitôt garde ce qu'on vient d'y taper.
    page.evaluate("""async () => {
        const store = await import('/js/store.js');
        store.setRunArgs('Demo', '--neuf');
        await store.renameProject('Demo', 'Banc');
    }""")
    attend(page, srv, "Banc", lambda m: m.get("run") == {"args": "--neuf"})
    expect(champ).to_have_value("--neuf")
