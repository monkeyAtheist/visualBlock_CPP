"""L'explorateur de bibliothèques C/C++, dans l'éditeur : l'arbre et la recherche, à gauche d'un fichier de code ; la fiche, à
droite, et l'appel inséré au curseur avec son #include ; la complétion et F12, qui connaissent les mêmes fiches ; les fonctions
du projet. Le calcul du texte seul : tests/test_code_textuel.py.

    python3 -m pytest tests/test_ui_explorateur.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from harness import ROOT, Server
from test_projet_textuel import pose
from test_ui import browser  # noqa: F401
from test_ui_projet_textuel import CAPTEUR, ouvre
from test_ui_volets import CE_QUI_NE_VA_PAS

ZONE = '.fp [data-key="fp-text"]'
MAIN = """#include <cstdio>
#include <vector>

int main()
{
    std::vector<int> mesures{4, 8, 15};

    return 0;
}
"""


CALCUL = """#pragma once

/** La moyenne d'un tableau. */
double moyenne(const double *valeurs, int nombre, bool ronde = false);
#define CARRE(x) ((x) * (x))
"""


@pytest.fixture()
def page(browser, tmp_path):  # noqa: F811
    """Un projet C++ et un projet C ; « main.cpp » du premier est ouvert, et l'arbre des bibliothèques est là."""
    ws = tmp_path / "ws"
    os.makedirs(ws)
    pose(str(ws / "Bib"), {**CAPTEUR, "main.cpp": MAIN, "capteurs/calcul.h": CALCUL})
    pose(str(ws / "EnC"), {"main.c": "int main(void)\n{\n    \n}\n", "sonde.h": "int lire(int voie);\n"})
    with Server(workspace=str(ws)) as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(6000)
        erreurs = []
        page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".tree-row.project")
        ouvre(page, "main.cpp", "Bib")
        expect(page.locator(".bib-tree > .sec").first).to_be_visible()
        yield page
        page.close()
        assert not erreurs, erreurs


def zone(page):
    return page.locator(ZONE)


def texte(page):
    return zone(page).input_value()


def va(page, morceau, apres=False):
    """Le curseur juste avant (ou après) un morceau du texte."""
    zone(page).evaluate("(z, [m, apres]) => { const a = z.value.indexOf(m) + (apres ? m.length : 0); z.focus(); z.setSelectionRange(a, a); }", [morceau, apres])


def sous_mesures(page):
    va(page, "15};\n", True)


def test_l_arbre_mene_a_la_fiche(page):
    """Les bibliothèques d'un fichier C++ : le C++, Qt et le C, repliées ; un groupe s'ouvre, un clic montre la fiche."""
    arbre = page.locator(".bib-tree")
    assert [t.split("\n")[0] for t in arbre.locator(":scope > .sec > .sec-head").all_inner_texts()][:4] == ["Ce projet", "Extraits", "Convertisseurs", "C++"]
    expect(page.locator("#palette-title")).to_have_text("Bibliothèques et outils")
    assert page.locator(".bib-row").count() == 0
    arbre.locator(".sec-title", has_text=re.compile(r"^C\+\+")).click()
    for nom in ("Algorithmes", "Chercher"):
        page.locator(".bib-group", has_text=nom).first.click()
    page.locator(".bib-row", has_text=re.compile(r"^ƒstd::find$")).click()
    fiche = page.locator("#inspector")
    expect(fiche.locator(".insp-title")).to_have_text("std::find")
    expect(fiche.locator(".insp-kind")).to_have_text("fonction, C++ › Algorithmes › Chercher, vérifier")
    expect(fiche.locator(".bib-facts")).to_contain_text("<algorithm>")
    assert fiche.locator(".bib-value .field").evaluate_all("(l) => l.map((x) => x.value)") == ["first", "last", "value"]
    expect(page.locator(".bib-row.active")).to_have_text("ƒstd::find")
    # On revient à la liste de ce que le fichier définit.
    fiche.locator('[data-key="bib-back"]').click()
    expect(fiche.locator(".insp-title")).to_have_text("main.cpp")
    expect(fiche.locator(".insp-kind")).to_have_text(re.compile("^Source C\\+\\+ du projet « .+ »$"))


def test_inserer_un_appel(page):
    """Les valeurs des champs font l'appel, au curseur, avec sa cible ; le #include qui manque se met en tête ; Ctrl+Z défait tout."""
    sous_mesures(page)
    page.locator("#palette-search").fill("std::find")
    page.locator("#palette-search").press("Enter")
    fiche = page.locator("#inspector")
    for nom, valeur in (("first", "mesures.begin()"), ("last", "mesures.end()"), ("value", "8"), ("target", "auto place")):
        fiche.locator(f'[data-key="bib-{nom}"]').fill(valeur)
    expect(fiche.locator('[data-key="bib-preview"]')).to_have_text("auto place = std::find(mesures.begin(), mesures.end(), 8);")
    expect(fiche.locator('[data-key="bib-adds"]')).to_have_text("Ajoute #include <algorithm>.")
    fiche.locator('[data-key="bib-insert"]').click()
    attendu = MAIN.replace("#include <vector>\n", "#include <vector>\n#include <algorithm>\n").replace(
        "15};\n", "15};\n    auto place = std::find(mesures.begin(), mesures.end(), 8);")
    assert texte(page) == attendu
    # Le curseur suit l'appel, dans le texte : on continue d'écrire.
    assert zone(page).evaluate("(z) => document.activeElement === z && z.value.slice(0, z.selectionStart).endsWith('8);')")
    expect(fiche.locator('[data-key="bib-adds"]')).to_be_hidden()
    page.keyboard.press("Control+z")
    assert texte(page) == MAIN
    page.keyboard.press("Control+y")
    assert texte(page) == attendu
    page.keyboard.press("Control+z")


def test_dans_une_expression(page):
    """Au milieu d'une ligne, l'appel vient seul : ni cible, ni point-virgule. Vider un argument facultatif l'enlève."""
    va(page, "0;")
    page.keyboard.press("Shift+End")
    page.keyboard.type("total + ;")
    page.keyboard.press("ArrowLeft")
    page.locator("#palette-search").fill("std::sort")
    page.locator(".bib-row", has_text=re.compile(r"^ƒstd::sort")).first.click()
    page.locator('[data-key="bib-target"]').wait_for(state="detached")      # std::sort ne rend rien
    page.locator('[data-key="bib-compare"]').fill("")
    expect(page.locator('[data-key="bib-preview"]')).to_have_text("std::sort(first, last);")
    page.locator('[data-key="bib-compare"]').press("Enter")
    assert "return total + std::sort(first, last);" in texte(page)
    page.locator('[data-key="bib-reset"]').click()
    expect(page.locator('[data-key="bib-preview"]')).to_contain_text("std::less")


def test_les_valeurs_d_un_parametre(page):
    """Un paramètre à choix a leur menu, chacune avec ce qu'elle veut dire ; un chemin a son navigateur."""
    page.locator("#palette-search").fill("fopen")
    page.locator(".bib-row", has_text=re.compile(r"^ƒfopen")).first.click()
    mode = page.locator('[data-key="bib-mode"]')
    mode.locator("xpath=following-sibling::button").click()
    menu = page.locator(".menu.values")
    expect(menu.locator(".menu-item", has_text=re.compile(r'^"ab"'))).to_contain_text("append")
    menu.locator(".menu-item", has_text=re.compile(r'^"ab"')).click()
    expect(mode).to_have_value('"ab"')
    expect(page.locator('[data-key="bib-preview"]')).to_have_text('fopen("data.bin", "ab");')
    page.locator('[data-key="bib-filename"]').locator("xpath=following-sibling::button").click()
    expect(page.locator(".dialog")).to_contain_text("Choisir un fichier")
    page.keyboard.press("Escape")
    # La fiche se redessine pendant que le menu est ouvert (une vérification qui arrive) : le choix va au champ qu'elle montre.
    mode.locator("xpath=following-sibling::button").click()
    mode.evaluate("(e) => { e.dataset.vieux = 'oui'; }")
    page.evaluate("() => import('/js/events.js').then((m) => m.emit('file-symbols'))")
    expect(page.locator('[data-key="bib-mode"][data-vieux]')).to_have_count(0)
    menu.locator(".menu-item", has_text=re.compile(r'^"wb"')).click()
    expect(mode).to_have_value('"wb"')
    expect(page.locator('[data-key="bib-preview"]')).to_have_text('fopen("data.bin", "wb");')


def test_glisser_dans_le_texte(page):
    """Une fiche glissée dans le texte s'écrit là où on la lâche, comme un double-clic au curseur."""
    page.locator("#palette-search").fill("std::sort")
    ligne = page.locator(".bib-row", has_text=re.compile(r"^ƒstd::sort")).first
    boite = page.locator(".fp-line[data-line='7']").bounding_box()
    cadre = zone(page).bounding_box()
    ligne.drag_to(zone(page), target_position={"x": 60, "y": boite["y"] - cadre["y"] + 8})
    assert "15};\n    std::sort(first, last, std::less<>{});\n    return 0;" in texte(page)
    assert "#include <vector>\n#include <algorithm>\n" in texte(page)
    zone(page).focus()
    page.keyboard.press("Control+z")
    assert texte(page) == MAIN
    sous_mesures(page)
    ligne.dblclick()
    assert "15};\n    std::sort(first, last, std::less<>{});\n" in texte(page)


def test_les_fonctions_du_projet(page):
    """« Ce projet » : les fonctions et les macros de ses en-têtes, avec leur commentaire ; l'en-tête du projet s'inclut entre guillemets."""
    page.locator(".bib-tree .sec-title", has_text="Ce projet").click()
    page.locator(".bib-group", has_text="capteurs/calcul.h").click()
    assert page.locator(".bib-row .sym-name").all_inner_texts() == ["moyenne", "CARRE"]
    page.locator(".bib-row", has_text="moyenne").click()
    fiche = page.locator("#inspector")
    expect(fiche.locator(".insp-text").first).to_have_text("La moyenne d'un tableau.")
    assert fiche.locator(".bib-value .field").evaluate_all("(l) => l.map((x) => x.value)") == ["valeurs", "nombre", "false"]
    sous_mesures(page)
    fiche.locator('[data-key="bib-insert"]').click()
    assert '#include <vector>\n#include "capteurs/calcul.h"\n' in texte(page) and "\n    moyenne(valeurs, nombre, false);" in texte(page)
    fiche.locator('[data-key="bib-declared"]').click()
    expect(page.locator(".tab.active")).to_contain_text("calcul.h")


def test_la_completion_les_connait(page):
    """La complétion propose les fonctions des bibliothèques, dit l'en-tête qu'elle ajoutera, et l'ajoute ; l'aide montre les paramètres."""
    sous_mesures(page)
    page.keyboard.type("    std::uniq")
    boite = page.locator(".cf-complete")
    expect(boite.locator(".cf-item.active .cf-label")).to_contain_text("std::unique(")
    expect(boite.locator(".cf-detail")).to_contain_text("Ajoute #include <algorithm>.")
    page.keyboard.press("Enter")
    assert "    std::unique()" in texte(page) and "#include <vector>\n#include <algorithm>\n" in texte(page)
    expect(page.locator(".cf-sig")).to_contain_text("first")
    page.keyboard.press("Control+z")
    assert "#include <algorithm>" not in texte(page)
    # Une fonction d'un en-tête du projet qu'on n'a pas encore inclus.
    page.keyboard.press("Control+End")
    page.keyboard.type("double y = moyen")
    expect(boite.locator(".cf-detail")).to_contain_text('Ajoute #include "capteurs/calcul.h".')
    page.keyboard.press("Enter")
    assert '#include "capteurs/calcul.h"\n' in texte(page)


def test_f12_et_maj_f1(page):
    """F12 sur un nom d'une bibliothèque ouvre sa fiche ; Maj+F1 aussi ; sur un #include du système, ce qu'il apporte."""
    va(page, "vector<int>")
    page.keyboard.press("F12")
    expect(page.locator("#inspector .insp-title")).to_have_text("std::vector<T>")
    page.locator('[data-key="bib-back"]').click()
    va(page, "vector<int>")
    page.keyboard.press("Shift+F1")
    expect(page.locator("#inspector .insp-title")).to_have_text("std::vector<T>")
    va(page, "cstdio")
    page.keyboard.press("F12")
    expect(page.locator("#palette-search")).to_have_value("cstdio")
    expect(page.locator(".bib-row").first).to_be_visible()
    # Rien sous le curseur : le champ de recherche attend un nom.
    va(page, "\n\nint main")
    page.keyboard.press("Shift+F1")
    expect(page.locator("#palette-search")).to_be_focused()
    expect(page.locator("#palette-search")).to_have_value("")


def test_au_clavier(page):
    """La recherche, les flèches, Entrée : la fiche s'ouvre sans la souris ; Maj+Entrée insère."""
    champ = page.locator("#palette-search")
    champ.fill("trier")
    champ.press("ArrowDown")
    expect(page.locator(".bib-row").first).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(page.locator(".bib-row").nth(1)).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#inspector .insp-title")).to_have_text(page.locator(".bib-row .sym-name").nth(1).inner_text())
    page.keyboard.press("ArrowUp")
    page.keyboard.press("ArrowUp")
    expect(champ).to_be_focused()
    champ.fill("xyzzy")
    expect(page.locator(".bib-tree")).to_have_text("Rien de ce nom.")


# Ouvre des fiches l'une après l'autre — une sur dix, et toutes celles qui ont une adresse — et mesure chacune.
DES_FICHES = """async () => {
  const mesure = %s;
  const { activePage } = await import('/js/store.js');
  const { librariesOf } = await import('/js/libraries.js');
  const { openEntry } = await import('/js/libsheet.js');
  const image = () => new Promise((fait) => requestAnimationFrame(() => setTimeout(fait, 0)));
  const dit = [];
  let vues = 0;
  for (const [k, e] of librariesOf(activePage()).entries.entries()) {
    if (k %% 10 && !/https?:/.test(e.more || '')) continue;
    openEntry(e);
    await image();
    vues++;
    if (document.querySelector('#inspector .insp-title')?.textContent !== e.name) dit.push(`${e.name} : la fiche ne se dessine pas`);
    dit.push(...mesure([...e.path, e.name].join(' / ')));
  }
  return [vues, dit];
}""" % CE_QUI_NE_VA_PAS


def test_les_fiches_tiennent_dans_leur_colonne(page):
    """Un long nom, une longue adresse, une longue déclaration : rien ne dépasse de la colonne, aucun champ n'est écrasé. L'adresse
    d'une remarque s'ouvre dans le navigateur, et l'exemple d'une fiche garde ses lignes."""
    vues, dit = page.evaluate(DES_FICHES)
    assert vues > 450 and dit == [], (vues, "\n".join(dit))
    page.locator("#palette-search").fill("signed_integral")
    page.locator(".bib-row").first.click()
    lien = page.locator("#inspector .bib-prose a")
    expect(lien).to_have_text("en.cppreference.com/cpp/concepts")
    assert lien.evaluate("(a) => [a.href, a.target, a.rel]") == ["https://en.cppreference.com/cpp/concepts", "_blank", "noopener"]
    assert page.locator("#inspector .bib-prose").inner_text().split("\n") == ["Standard: C++20.", "Source: en.cppreference.com/cpp/concepts"]
    ouvre(page, "main.c", "EnC")
    vues, dit = page.evaluate(DES_FICHES)
    assert vues > 100 and dit == [], (vues, "\n".join(dit))
    page.locator("#palette-search").fill("RingBuffer_Push")
    page.locator(".bib-row").first.click()
    expect(page.locator("#inspector .insp-code").last).to_contain_text("#define RING_CAPACITY 256U\n")
    expect(page.locator("#inspector .bib-prose")).to_have_count(0)


def test_des_fiches_lentes_ou_illisibles(page):
    """Les fiches arrivent après le fichier : on écrit déjà ; la liste, la complétion les prennent quand elles sont là. Si elles ne
    se lisent pas, la liste le dit, et le fichier s'édite."""
    autre = page.context.browser.new_page(viewport={"width": 1440, "height": 900})
    autre.set_default_timeout(6000)
    retenues, pannes = [], []
    autre.on("pageerror", lambda e: pannes.append(str(e)))
    autre.route("**/bib/cpp.json", lambda r: retenues.append(r))
    autre.goto(page.url)
    autre.wait_for_selector(".tree-row.project")
    ouvre(autre, "main.cpp", "Bib")
    vide = autre.locator("#palette-panel .empty-note")
    expect(vide).to_have_text("Lecture des fiches…")
    sous_mesures(autre)
    autre.keyboard.type("std::accum")
    expect(autre.locator(".cf-complete")).to_have_count(0)
    autre.wait_for_timeout(300)                                        # ce que le fichier définit est lu, les fiches non
    retenues.pop().continue_()
    expect(autre.locator(".bib-tree > .sec").first).to_be_visible()
    autre.keyboard.type("u")
    expect(autre.locator(".cf-complete .cf-item").first).to_contain_text("accumulate")
    autre.keyboard.press("Escape")
    assert "std::accumu" in texte(autre)

    autre.unroute("**/bib/cpp.json")
    autre.route("**/bib/c.json", lambda r: r.fulfill(status=500, body="non"))
    autre.on("dialog", lambda d: d.accept())
    autre.goto(page.url)
    autre.wait_for_selector(".tree-row.project")
    ouvre(autre, "main.c", "EnC")
    expect(vide).to_have_text("Les fiches des bibliothèques sont illisibles.")
    zone(autre).focus()
    autre.keyboard.press("Control+End")
    autre.keyboard.type("int apres;")
    assert texte(autre).endswith("int apres;")
    autre.close()
    assert not pannes, pannes


def test_copier(page):
    """« Copier » met l'appel au presse-papiers, sans toucher au fichier ; quand le navigateur refuse, il le dit."""
    page.locator("#palette-search").fill("std::sort")
    page.locator("#palette-search").press("Enter")
    copie = page.locator('#inspector [data-key="bib-copy"]')
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    copie.click()
    expect(page.locator(".toast").last).to_have_text("Copié.")
    assert page.evaluate("() => navigator.clipboard.readText()") == page.locator('#inspector [data-key="bib-preview"]').inner_text()
    page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('refusé')); }")
    copie.click()
    expect(page.locator(".toast").last).to_contain_text("Le presse-papiers n'est pas accessible")
    assert texte(page) == MAIN


def test_un_projet_en_c(page):
    """Un fichier .c n'a que le C, un en-tête d'un projet en C aussi ; rien de « std:: » n'y est proposé."""
    ouvre(page, "main.c", "EnC")
    noms = page.locator(".bib-tree > .sec > .sec-head .sec-name")
    expect(noms).to_have_text(["Ce projet", "Extraits", "Convertisseurs", "C", "DLL, en C"])
    va(page, "    \n}", False)
    page.keyboard.press("End")
    page.keyboard.type("fope")
    expect(page.locator(".cf-item.active .cf-label")).to_contain_text("fopen(")
    page.keyboard.press("Enter")
    assert texte(page).startswith("#include <stdio.h>\n\nint main(void)\n{\n    fopen()")
    ouvre(page, "sonde.h", "EnC")
    expect(noms.last).to_have_text("DLL, en C")


def test_l_aide(page):
    """Le « ? » de la barre et celui de la fiche ouvrent le sujet de l'éditeur ; celui d'une fiche de bibliothèque, le sujet des
    bibliothèques. Le nombre de fiches qu'il annonce est le vrai."""
    aide = page.locator(".help-window")
    sujet = aide.locator(".help-topic.active")
    for ou in (".fp-bar", "#inspector .insp-title-line"):
        page.locator(f"{ou} .help-q").click()
        expect(sujet).to_have_attribute("data-topic", "editeurcode")
        page.keyboard.press("Escape")
        expect(aide).to_have_count(0)
    page.locator("#palette-search").fill("strlen")
    page.locator(".bib-row", has_text="strlen").first.click()
    expect(page.locator("#inspector .insp-title")).to_contain_text("strlen")
    page.locator("#inspector .insp-title-line .help-q").click()
    expect(sujet).to_have_attribute("data-topic", "explorateur")
    combien = lambda groupe: len(groupe.get("entries", [])) + sum(combien(g) for g in groupe.get("groups", []))
    fiches = 0
    for nom in ("c", "cpp", "qt"):
        with open(os.path.join(ROOT, "web", "bib", nom + ".json"), encoding="utf-8") as f:
            fiches += sum(combien(b) for b in json.load(f)["libraries"])
    expect(aide.locator(".help-text").first).to_contain_text(f"{fiches // 1000} {fiches % 1000:03d} fiches")
    aide.locator('.help-topic[data-topic="projettextuel"]').click()
    expect(aide.locator(".help-title")).to_have_text("Projet C ou C++ textuel")
