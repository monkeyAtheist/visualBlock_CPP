"""Les aides à l'écriture du code, dans l'éditeur d'un fichier C ou C++ : les extraits (en-tête de fichier et ses évolutions,
commentaires, modèles de code), ceux que l'utilisateur garde, les convertisseurs (couleur, nombre, caractères), le clic droit.
Leur texte seul : tests/code.test.mjs ; chaque extrait compilé, et le fichier qui garde ceux de l'utilisateur :
tests/test_extraits.py.

    python3 -m pytest tests/test_ui_aides.py
"""
import os
import re

import pytest
from playwright.sync_api import expect

from harness import Server
from test_projet_textuel import pose
from test_ui import browser  # noqa: F401
from test_ui_projet_textuel import CAPTEUR, ouvre

ZONE = '.fp [data-key="fp-text"]'
CALCUL = """#include <vector>

double moyenne(const std::vector<double>& valeurs, int voie)
{
    unsigned bord = 0x336699;
    const char* fond = "#FF8800";
    return valeurs.empty() ? 0.0 : valeurs[0] + voie + bord;
}
"""


@pytest.fixture()
def page(browser, tmp_path):  # noqa: F811
    """Un projet C++ et un projet C ; « calcul.cpp » du premier est ouvert, l'arbre des bibliothèques et des outils est là."""
    ws = tmp_path / "ws"
    os.makedirs(ws)
    pose(str(ws / "Aides"), {**CAPTEUR, "calcul.cpp": CALCUL})
    pose(str(ws / "EnC"), {"main.c": "int main(void)\n{\n    \n}\n"})
    with Server(workspace=str(ws)) as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(6000)
        erreurs = []
        page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".tree-row.project")
        ouvre(page, "calcul.cpp", "Aides")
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


def choisit(page, debut, fin):
    """La sélection, du début d'un morceau du texte à la fin d'un autre."""
    zone(page).evaluate("(z, [d, f]) => { z.focus(); z.setSelectionRange(z.value.indexOf(d), z.value.indexOf(f) + f.length); }", [debut, fin])


def clic_droit(page, mot, **options):
    """Un clic droit sur un mot du texte, là où la feuille le dessine."""
    x, y = page.evaluate("""(mot) => {
      const lit = document.createTreeWalker(document.querySelector('.fp .cf-sheet'), NodeFilter.SHOW_TEXT);
      for (let n = lit.nextNode(); n; n = lit.nextNode()) {
        const k = n.data.indexOf(mot);
        if (k < 0) continue;
        const r = document.createRange();
        r.setStart(n, k);
        r.setEnd(n, k + mot.length);
        const b = r.getBoundingClientRect();
        return [b.x + b.width / 2, b.y + b.height / 2];
      }
      return null;
    }""", mot)
    page.mouse.click(x, y, button="right", **options)


def insere(page, article):
    """Un article de « Insérer », au menu « Édition »."""
    page.locator("#menubar button", has_text="Édition").click()
    page.locator('[data-key="m-file-insert"]').click()
    page.locator(".menu.sub .menu-item", has_text=re.compile(rf"^{re.escape(article)}")).click()


def fiche(page, cle):
    return page.locator(f'#inspector [data-key="{cle}"]')


def titre(page):
    return page.locator("#inspector .insp-title")


def redessine(page, morceau):
    """Fait redessiner la fiche, comme une analyse qui finit pendant qu'on y tape ; morceau : ce qui dit qu'elle l'est."""
    page.evaluate("(m) => { document.querySelector(m).dataset.avant = 'oui'; return import('/js/events.js').then(({ emit }) => emit('file-symbols')); }", morceau)
    expect(page.locator(f"{morceau}[data-avant]")).to_have_count(0)


# --- les extraits de l'outil -------------------------------------------------------------------------------------------

def test_dans_l_arbre_et_la_recherche(page):
    """Extraits et convertisseurs sont rangés après les fonctions du projet ; un mot les trouve ; chaque langue a les siens."""
    titres = page.locator(".bib-tree > .sec > .sec-head .sec-name")
    assert titres.all_inner_texts()[:4] == ["Ce projet", "Extraits", "Convertisseurs", "C++"]
    page.locator(".bib-tree .sec-title", has_text="Extraits").click()
    expect(page.locator(".bib-group .sym-name")).to_have_text(["Commentaires", "Programme et en-têtes", "Erreurs", "Fichiers et communication", "Structure"])
    page.locator("#palette-search").fill("port série")
    page.locator("#palette-search").press("Enter")
    expect(titre(page)).to_have_text("Ouvrir un port série (Windows)")
    expect(fiche(page, "bib-preview")).to_contain_text(r'CreateFileA("\\\\.\\COM3"')
    fiche(page, "bib-port").fill("COM7")
    expect(fiche(page, "bib-preview")).to_contain_text("COM7")
    # En C, l'extrait qui a le même nom est celui du C.
    ouvre(page, "main.c", "EnC")
    page.locator("#palette-search").fill("ligne à ligne")
    page.locator(".bib-row").first.dblclick()
    assert texte(page).startswith("#include <stdio.h>\n#include <string.h>\n") and "fgets(line, sizeof(line), f)" in texte(page)


def test_en_tete_puis_evolutions(page):
    """L'en-tête d'un fichier demande la société et l'auteur une fois ; une évolution s'ajoute au tableau, d'où que l'on soit."""
    insere(page, "En-tête de fichier")
    expect(fiche(page, "bib-societe")).to_be_focused()
    fiche(page, "bib-societe").fill("Essais & Cie\nLyon")
    fiche(page, "bib-auteur").fill("Dupont")
    va(page, "return")
    fiche(page, "bib-insert").click()
    lignes = texte(page).split("\n")
    assert lignes[0] == "//" + "*" * 76 and lignes[2].startswith("//**   Essais & Cie") and texte(page).endswith("\n\n" + CALCUL)
    assert zone(page).evaluate("(z) => z.value.slice(z.selectionStart).startsWith('return')")        # on est toujours où l'on était

    insere(page, "Évolution")
    expect(fiche(page, "bib-version")).to_have_value("1.0.1")
    expect(fiche(page, "bib-auteur")).to_have_value("Dupont")
    expect(fiche(page, "bib-description")).to_be_focused()
    page.keyboard.type("Une voie de plus")
    page.keyboard.press("Enter")
    assert re.search(r"\| Dupont {5}\|  1\.0\.1  \| Une voie de plus ", texte(page))
    # La suivante repart de rien, à la version d'après.
    expect(fiche(page, "bib-version")).to_have_value("1.0.2")
    expect(fiche(page, "bib-description")).to_have_value("")
    # Le même fichier n'a pas deux en-têtes ; un autre a le sien, déjà rempli.
    insere(page, "En-tête de fichier")
    avant = texte(page)
    fiche(page, "bib-insert").click()
    expect(page.locator(".toast")).to_contain_text("a déjà son en-tête")
    assert texte(page) == avant
    ouvre(page, "main.cpp", "Aides")
    expect(fiche(page, "bib-societe")).to_have_value("Essais & Cie\nLyon")
    expect(fiche(page, "bib-auteur")).to_have_value("Dupont")


def test_commenter_une_fonction(page):
    """« /** » puis Entrée au-dessus d'une fonction, ou le menu : une ligne par paramètre ; Ctrl+Z défait tout d'un coup."""
    commente = "/**\n * @brief {}\n *\n * @param valeurs \n * @param voie    \n * @return \n */\ndouble moyenne("
    va(page, "\ndouble")
    page.keyboard.press("Enter")
    page.keyboard.type("/**")
    tape = texte(page)
    page.keyboard.press("Enter")
    assert commente.format("") in texte(page)
    page.keyboard.press("Control+z")
    assert texte(page) == tape
    page.keyboard.press("Enter")
    page.keyboard.type("La moyenne d'une voie.")
    assert commente.format("La moyenne d'une voie.") in texte(page)
    zone(page).fill(CALCUL)
    va(page, "return")
    insere(page, "Commentaire de fonction")
    assert commente.format("") in texte(page)
    assert zone(page).evaluate("(z) => z.value.slice(0, z.selectionStart).endsWith('@brief ')")
    page.keyboard.press("Control+z")
    assert texte(page) == CALCUL
    # Ailleurs, « /** » reste un commentaire comme un autre.
    va(page, "#include")
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowUp")
    page.keyboard.type("/**")
    page.keyboard.press("Enter")
    assert texte(page).startswith("/**\n * \n#include")


def test_un_extrait_entoure_la_selection(page):
    """Le bloc extern "C" se referme sur ce qui est choisi ; le curseur suit."""
    ouvre(page, "capteurs/sonde.h", "Aides")
    declaration = next(l for l in texte(page).split("\n") if l.endswith(";"))
    choisit(page, declaration, declaration)
    page.locator("#palette-search").fill("extern \"C\"")
    page.locator(".bib-row", has_text="Bloc extern").first.dblclick()
    assert f'#ifdef __cplusplus\nextern "C" {{\n#endif\n\n{declaration}\n\n#ifdef __cplusplus\n}}\n#endif' in texte(page)


# --- les siens -----------------------------------------------------------------------------------------------------------

def test_garder_un_extrait(page):
    """La sélection devient un extrait, avec ses champs ; il est dans l'arbre, au menu, et là au prochain lancement."""
    choisit(page, "    unsigned bord", "\"#FF8800\";")
    insere(page, "Garder la sélection comme extrait")
    boite = page.locator(".dialog")
    code = boite.locator('[data-key="sn-code"]')
    expect(code).to_have_value('unsigned bord = 0x336699;\nconst char* fond = "#FF8800";\n')          # sans son retrait
    boite.locator('[data-key="sn-name"]').fill("Deux couleurs")
    code.fill('// {{titre=Couleurs}} de {{fichier}}\nunsigned bord = {{valeur}};\n')
    expect(boite.locator('[data-key="sn-fields"]')).to_have_text("Champs : titre, fichier, valeur.")
    boite.locator(".btn.primary").click()
    expect(page.locator(".toast")).to_contain_text("« Deux couleurs » est dans vos extraits")

    # Le même nom ne sert pas deux fois.
    va(page, "return")
    insere(page, "Garder ce fichier comme extrait")
    boite.locator('[data-key="sn-name"]').fill("deux couleurs")
    boite.locator(".btn.primary").click()
    expect(boite.locator(".field-error")).to_have_text("Vous avez déjà un extrait de ce nom.")
    page.keyboard.press("Escape")

    page.reload()
    ouvre(page, "calcul.cpp", "Aides")
    va(page, "    return")
    insere(page, "Deux couleurs")
    fiche(page, "bib-valeur").fill("0xFF")
    expect(fiche(page, "bib-fichier")).to_have_value("calcul.cpp")
    fiche(page, "bib-insert").click()
    assert "// Couleurs de calcul.cpp\n" in texte(page) and "unsigned bord = 0xFF;" in texte(page)

    # Le corriger, puis le retirer.
    fiche(page, "bib-edit").click()
    boite.locator('[data-key="sn-name"]').fill("Une couleur")
    boite.locator(".btn.primary").click()
    expect(titre(page)).to_have_text("Une couleur")
    page.locator("#palette-search").fill("couleur")
    expect(page.locator(".bib-row", has_text="Une couleur")).to_have_count(1)
    fiche(page, "bib-delete").click()
    boite.locator(".btn.danger").click()
    expect(titre(page)).to_have_text("calcul.cpp")
    expect(page.locator(".bib-row", has_text="Une couleur")).to_have_count(0)


def test_echap_dans_un_extrait_qu_on_ecrit(page):
    """Ce que le champ du code propose se referme à Échap sans emporter la boîte, ni ce qu'on y a écrit ; Échap encore la ferme."""
    va(page, "return")
    insere(page, "Garder ce fichier comme extrait")
    boite, code = page.locator(".dialog"), page.locator('[data-key="sn-code"]')
    for ecrit, propose in (("std::ve", ".cf-complete"), ("std::max(", ".cf-sig")):
        code.fill("")
        code.press_sequentially(ecrit)
        expect(page.locator(propose)).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(propose)).to_have_count(0)
        expect(boite).to_have_count(1)
        assert code.input_value().startswith(ecrit)
    page.keyboard.press("Escape")
    expect(boite).to_have_count(0)


def test_un_extrait_sert_de_modele(page):
    """« Nouveau fichier » propose les siens parmi ses modèles, et met l'en-tête de fichier en tête."""
    va(page, "return")
    insere(page, "Garder ce fichier comme extrait")
    page.locator('[data-key="sn-name"]').fill("Journal")
    page.locator('[data-key="sn-code"]').fill("// {{garde}}\nvoid journal();\n")
    page.locator(".dialog .btn.primary").click()
    page.locator(".tree-row.project", has_text="Aides").click(button="right")
    page.locator(".menu-item", has_text="Ajouter").click()
    page.locator(".menu-item", has_text="Nouveau fichier C/C++").click()
    page.locator('[data-key="nf-name"]').fill("journal.h")
    page.locator('[data-key="nf-model"]').select_option(label="Journal")
    page.locator('[data-key="nf-head"]').check()
    expect(page.locator('[data-key="nf-files"]')).to_have_text("Écrira journal.h.")
    page.locator(".dialog .btn.primary").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("journal.h")
    neuf = texte(page)
    assert neuf.startswith("//" + "*" * 76 + "\n") and "| Création " in neuf and neuf.endswith("\n\n// JOURNAL_H\nvoid journal();\n")


# --- les convertisseurs ------------------------------------------------------------------------------------------------------

def test_une_couleur(page):
    """Le clic droit sur une couleur ouvre sa fiche ; ce qu'on y choisit prend sa place, dans l'écriture voulue."""
    clic_droit(page, "#FF8800")
    page.locator(".menu-item", has_text="Changer cette couleur").click()
    expect(titre(page)).to_have_text("Couleur")
    expect(fiche(page, "aid-color")).to_have_value("#FF8800")
    expect(fiche(page, "aid-aim")).to_have_text("Remplace #FF8800.")
    page.locator('.aid-swatches > [title="#FF0000"]').click()
    fiche(page, "aid-insert").click()
    assert 'fond = "#FF0000";' in texte(page)
    # N'importe quelle écriture se lit ; ce qui n'en est pas une se dit, et la couleur reste.
    fiche(page, "aid-color").fill("rgb(0, 128, 255)")
    expect(fiche(page, "aid-preview")).to_have_text("#0080FF")
    fiche(page, "aid-color").fill("bleu")
    expect(fiche(page, "aid-color-bad")).to_contain_text("Ce n'est pas une couleur")
    expect(fiche(page, "aid-preview")).to_have_text("#0080FF")
    redessine(page, ".aid-swatches")
    expect(fiche(page, "aid-color")).to_have_value("bleu")
    expect(fiche(page, "aid-color-bad")).to_contain_text("Ce n'est pas une couleur")
    # Une couleur de Qt demande son en-tête ; l'opacité se dit là où l'écriture la porte.
    fiche(page, "aid-format").select_option("QColor")
    expect(fiche(page, "aid-adds")).to_have_text("Ajoute #include <QColor>.")
    fiche(page, "aid-alpha").evaluate("(e) => { e.value = 50; e.dispatchEvent(new Event('input')); }")
    expect(fiche(page, "aid-preview")).to_have_text("QColor(0, 128, 255, 128)")
    fiche(page, "aid-format").select_option("0x")
    expect(fiche(page, "aid-adds")).to_have_text("Cette écriture ne dit pas l'opacité.")
    fiche(page, "aid-format").select_option("QColor")
    va(page, "return")
    expect(fiche(page, "aid-insert")).to_have_text("Insérer")
    fiche(page, "aid-insert").click()
    assert texte(page).startswith("#include <vector>\n#include <QColor>\n") and "    QColor(0, 128, 255, 128)return" in texte(page)
    # La pipette du navigateur, qui garde l'opacité ; et le presse-papiers.
    page.locator('.insp-color input[type="color"]').evaluate("(e) => { e.value = '#336699'; e.dispatchEvent(new Event('input')); }")
    expect(fiche(page, "aid-preview")).to_have_text("QColor(51, 102, 153, 128)")
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    fiche(page, "aid-copy").click()
    expect(page.locator(".toast").last).to_have_text("Copié.")
    assert page.evaluate("() => navigator.clipboard.readText()") == "QColor(51, 102, 153, 128)"


def test_un_convertisseur_depuis_la_recherche(page):
    """Entrée sur un convertisseur trouvé ouvre sa fiche : il n'a rien à insérer tant qu'on n'y a pas choisi."""
    avant = texte(page)
    page.locator("#palette-search").fill("Caractères")
    page.locator("#palette-search").press("Enter")
    expect(titre(page)).to_have_text("Caractères")
    assert texte(page) == avant


def test_un_nombre(page):
    """Le nombre où est le curseur, ses bits et ses écritures : un clic sur l'une la met à sa place ; les bits se cliquent."""
    clic_droit(page, "0x336699")
    expect(page.locator(".menu-item", has_text="Changer cette couleur")).to_be_visible()             # c'en est peut-être une
    page.locator(".menu-item", has_text="Convertir ce nombre").click()
    expect(fiche(page, "aid-number")).to_have_value("0x336699")
    forme = lambda cle: fiche(page, f"aid-form-{cle}").locator("code")   # noqa: E731
    expect(forme("dec")).to_have_text("3368601")
    expect(page.locator(".aid-bits > button")).to_have_count(32)
    page.locator('.aid-bits [aria-label="Bit 0"]').click()
    expect(fiche(page, "aid-number")).to_have_value("0x00336698")
    expect(fiche(page, "aid-aim")).to_have_text("Un clic remplace 0x336699.")
    forme("dec").click()
    assert "unsigned bord = 3368600;" in texte(page)
    # Un calcul, sur huit bits, avec un signe.
    fiche(page, "aid-number").fill("0xF0 | 3")
    fiche(page, "aid-bits").select_option("8")
    fiche(page, "aid-signed").check()
    expect(forme("dec")).to_have_text("-13")
    expect(forme("bin")).to_have_text("0b1111'0011")
    fiche(page, "aid-number").fill("300")
    expect(fiche(page, "aid-number-bad")).to_have_text("Ne tient pas sur 8 bits : il en reste 44.")
    fiche(page, "aid-number").fill("0xF0 |")
    expect(fiche(page, "aid-number-bad")).to_have_text("Le calcul n'est pas fini.")
    # Les flèches vont d'un bit à l'autre ; la fiche redessinée (ici, par l'enregistrement du fichier) rend la main au même.
    page.locator(".aid-bits > button").first.focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#inspector :focus")).to_have_attribute("aria-label", "Bit 6")
    page.evaluate("() => { document.querySelector('.aid-bits').dataset.avant = 'oui'; }")
    page.keyboard.press("Control+s")
    expect(page.locator('.aid-bits[data-avant]')).to_have_count(0)
    expect(page.locator("#inspector :focus")).to_have_attribute("aria-label", "Bit 6")
    page.keyboard.press("ArrowLeft")
    expect(page.locator("#inspector :focus")).to_have_attribute("aria-label", "Bit 7")
    assert page.locator('.aid-bits > button[tabindex="0"]').count() == 1


def test_des_caracteres(page):
    """Un texte et les valeurs de ses caractères, dans les deux sens ; un caractère de la table s'écrit, entre apostrophes ou non."""
    choisit(page, "#FF8800", "#FF8800")
    insere(page, "Caractères")
    expect(fiche(page, "aid-text")).to_have_value("#FF8800")
    fiche(page, "aid-text").fill("Été")
    expect(fiche(page, "aid-values")).to_have_value("0xC3, 0x89, 0x74, 0xC3, 0xA9")
    fiche(page, "aid-encoding").select_option("ansi")
    expect(fiche(page, "aid-values")).to_have_value("0xC9, 0x74, 0xE9")
    fiche(page, "aid-separator").select_option("; ")
    expect(fiche(page, "aid-values")).to_have_value("0xC9; 0x74; 0xE9")
    fiche(page, "aid-values").fill("72, 'i' 0x21")
    expect(fiche(page, "aid-text")).to_have_value("Hi!")
    fiche(page, "aid-values").fill("72, zz")
    expect(fiche(page, "aid-chars-bad")).to_contain_text("ne se lisent pas")
    # La fiche redessinée garde ce qu'on y tape, qui se lise ou non, et ce qu'elle en dit.
    redessine(page, ".aid-table")
    expect(fiche(page, "aid-values")).to_have_value("72, zz")
    expect(fiche(page, "aid-values")).to_be_focused()
    expect(fiche(page, "aid-chars-bad")).to_contain_text("ne se lisent pas")
    fiche(page, "aid-values").fill("72, 6")
    expect(fiche(page, "aid-chars-bad")).to_be_hidden()
    redessine(page, ".aid-table")
    expect(fiche(page, "aid-values")).to_have_value("72, 6")
    fiche(page, "aid-encoding").select_option("utf8")
    expect(fiche(page, "aid-values")).to_have_value("0x48; 0x06")                      # celles du texte, écrites par la fiche
    fiche(page, "aid-encoding").select_option("ansi")
    fiche(page, "aid-text").fill("→")
    expect(fiche(page, "aid-chars-bad")).to_have_text("Un de ces caractères n'existe pas en Windows-1252.")
    expect(fiche(page, "aid-insert")).to_be_disabled()
    fiche(page, "aid-text").fill("Fin\n")
    fiche(page, "aid-values-format").select_option("string")
    expect(fiche(page, "aid-values")).to_have_value('"Fin\\n"')
    va(page, "bord;\n}")
    fiche(page, "aid-insert").click()
    assert 'voie + "Fin\\n"bord;' in texte(page)
    page.keyboard.type(" ")
    page.keyboard.press("ArrowLeft")
    # La table : hors d'une chaîne, puis dedans.
    fiche(page, "aid-find").fill("tabulation")
    page.locator(".aid-table > button").first.click()
    assert "voie + \"Fin\\n\"'\\t' bord;" in texte(page)
    va(page, "FF8800")
    page.locator(".aid-table > button").first.click()
    assert '"#\\tFF8800"' in texte(page)
    # Au-delà des 128 premiers, ceux de Windows-1252.
    fiche(page, "aid-find").fill("")
    expect(page.locator(".aid-table > button")).to_have_count(128)
    fiche(page, "aid-more").check()
    expect(page.locator(".aid-table > button")).to_have_count(256)


# --- les gestes ------------------------------------------------------------------------------------------------------------------

def test_le_clic_droit(page):
    """Le menu du texte dit ce que le curseur désigne ; avec Maj, celui du navigateur reste."""
    menu = page.locator(".menu:not(.sub) > .menu-item > span:first-child")
    clic_droit(page, "moyenne")
    expect(menu).to_have_text(["Aller à la définition", "Sa fiche de bibliothèque", "Chercher ses usages", "Couper", "Copier", "Coller", "Insérer", "Commenter, décommenter"])
    expect(page.locator('[data-key="m-file-cut"]')).to_be_disabled()
    page.keyboard.press("Escape")
    assert zone(page).evaluate("(z) => document.activeElement === z")                               # la main revient au texte
    choisit(page, "valeurs.empty()", "valeurs.empty()")
    clic_droit(page, "empty")
    expect(menu).to_have_text(["Couper", "Copier", "Coller", "Insérer", "Commenter, décommenter", "Rechercher dans le projet…"])
    page.locator('[data-key="m-file-cut"]').click()
    assert "return  ? 0.0" in texte(page)
    page.keyboard.press("Control+z")
    page.keyboard.down("Shift")
    clic_droit(page, "moyenne")
    page.keyboard.up("Shift")
    expect(page.locator(".menu")).to_have_count(0)


def test_ctrl_alt_i(page):
    """Ctrl+Alt+I montre les extraits, sous les flèches ; Entrée ouvre la fiche de celui qu'on a choisi."""
    page.locator("#palette-search").fill("fopen")
    va(page, "return")
    page.keyboard.press("Control+Alt+i")
    expect(page.locator("#palette-search")).to_have_value("")
    assert page.evaluate("() => document.activeElement.closest('.sec').dataset.key") == "sec-bib-extraits"
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")                       # « Commentaires » s'ouvre
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(titre(page)).to_have_text("En-tête de fichier")
