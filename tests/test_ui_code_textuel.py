"""La page d'un fichier de code : sa barre ; chercher et remplacer dans un fichier et dans tout le projet, aller à une ligne, à
une définition, à ses usages ; les gestes du clavier et leur annulation ; les fautes dans la marge, qui suivent leur texte ;
la liste de ce que le fichier définit ; un très gros fichier. Les calculs seuls : tests/test_code_textuel.py.

    python3 -m pytest tests/test_ui_code_textuel.py
"""
import os
import re

import pytest
from playwright.sync_api import expect

from harness import Server
from test_projet_textuel import pose
from test_ui import browser  # noqa: F401
from test_ui_interface import menu
from test_ui_projet_textuel import CAPTEUR, ouvre
from test_ui_structures import save

ZONE = '.fp [data-key="fp-text"]'
CALCUL = """#include "capteurs/sonde.h"
#include <cmath>

namespace mesure {

struct Point {
    double x = 0;
    double y = 0;
    double norme() const { return std::sqrt(x * x + y * y); }
};

double moyenne(double a, double b)
{
    double total = a + b;
    return total / 2;
}

}  // namespace mesure

int depart()
{
    mesure::Point p{3, 4};
    return sonde(static_cast<int>(p.norme())) + static_cast<int>(mesure::moyenne(1, 3));
}
"""


@pytest.fixture()
def feuille(browser, tmp_path):  # noqa: F811
    """Le projet « Capteur » avec un fichier de plus, « calcul.cpp », ouvert ; rend (page, le dossier des fichiers)."""
    ws = tmp_path / "ws"
    os.makedirs(ws)
    pose(str(ws / "Capteur"), {**CAPTEUR, "calcul.cpp": CALCUL})
    with Server(workspace=str(ws)) as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(15000)
        erreurs = []
        page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".tree-row.project")
        ouvre(page, "calcul.cpp")
        page.locator(ZONE).focus()
        yield page, str(ws / "Capteur" / "code")
        page.close()
        assert not erreurs, erreurs


def texte(page):
    return page.locator(ZONE).input_value()


def lu(dossier, nom):
    with open(os.path.join(dossier, nom), encoding="utf-8") as f:
        return f.read()


def choisi(page):
    return page.locator(ZONE).evaluate("(e) => e.value.slice(e.selectionStart, e.selectionEnd)")


def va(page, mot, fois=1, fin=False):
    """Le curseur au début de la n-ième place d'un mot (à sa fin), comme après un clic."""
    page.locator(ZONE).evaluate("""(e, [mot, fois, fin]) => {
        let at = -1;
        for (let k = 0; k < fois; k++) at = e.value.indexOf(mot, at + 1);
        if (at < 0) throw new Error('absent : ' + mot);
        e.focus();
        e.setSelectionRange(at + (fin ? mot.length : 0), at + (fin ? mot.length : 0));
        e.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
        e.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));
    }""", [mot, fois, fin])


def modifie(page, combien, onglet=".tab.active"):
    """La marque des modifications à enregistrer, sur un onglet."""
    expect(page.locator(f"{onglet} .dot-dirty")).to_have_count(combien)


def ici(page, ligne, colonne=None):
    """La barre d'état dit la ligne et la colonne du curseur."""
    expect(page.locator("#sb-caret")).to_contain_text(re.compile(rf"^Ligne {ligne}, colonne {colonne or '[0-9]+'}\b"))


# --- chercher et remplacer ------------------------------------------------------------------------------------------------

def test_chercher_dans_le_fichier(feuille):
    """Ctrl+F : ce qu'on tape se cherche aussitôt, toutes ses places se voient, Entrée et F3 passent de l'une à l'autre et
    reviennent au début. La casse, le mot entier, une expression régulière et sa faute. Échap laisse la place trouvée choisie."""
    page, _ = feuille
    compte = page.locator('[data-key="find-count"]')
    page.keyboard.press("F3")                                          # rien n'a encore été cherché : la barre s'ouvre
    expect(page.locator('[data-key="find-text"]')).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator('[data-key="find-text"]')).to_be_hidden()
    page.keyboard.press("Control+f")
    expect(page.locator('[data-key="find-text"]')).to_be_focused()
    page.keyboard.type("point")
    expect(compte).to_have_text("1 sur 2")
    expect(page.locator(".cf-find")).to_have_count(2)
    expect(page.locator(".cf-find.on")).to_have_count(1)
    ici(page, 6)
    page.keyboard.press("Enter")
    expect(compte).to_have_text("2 sur 2")
    ici(page, 22)
    page.keyboard.press("Enter")
    expect(compte).to_have_text("1 sur 2")
    page.keyboard.press("Shift+Enter")
    expect(compte).to_have_text("2 sur 2")
    page.locator('[data-key="find-cased"]').click()
    expect(compte).to_have_text("Aucun résultat")
    page.locator('[data-key="find-cased"]').click()
    page.locator('[data-key="find-text"]').fill("a")
    page.locator('[data-key="find-word"]').click()
    expect(compte).to_have_text(re.compile(r"^\d sur 2$"))            # le paramètre et son emploi
    page.locator('[data-key="find-word"]').click()
    page.locator('[data-key="find-regex"]').click()
    page.locator('[data-key="find-text"]').fill(r"double (\w)\b")
    expect(compte).to_have_text(re.compile(r"^\d sur 4$"))
    page.locator('[data-key="find-text"]').fill("(")
    expect(compte).to_have_text(re.compile("^Expression non lue : "))
    page.locator('[data-key="find-regex"]').click()
    page.locator('[data-key="find-text"]').fill("norme")
    page.keyboard.press("Escape")
    expect(page.locator(".fp-find")).to_be_hidden()
    expect(page.locator(".cf-find")).to_have_count(0)
    expect(page.locator(ZONE)).to_be_focused()
    assert choisi(page) == "norme"
    # Barre fermée, F3 cherche encore, de la dernière place à la première ; dans un autre fichier aussi, où ce mot n'est pas.
    ici(page, 23)
    page.keyboard.press("F3")
    ici(page, 9)
    ouvre(page, "main.cpp")
    page.keyboard.press("F3")
    expect(page.locator(".toast")).to_contain_text("« norme » n'est pas dans ce fichier.")


def test_remplacer_dans_le_fichier(feuille):
    """Ctrl+H, le mot choisi déjà écrit : une place à la fois, puis toutes, d'un seul Ctrl+Z ; avec les groupes d'une
    expression."""
    page, _ = feuille
    page.locator(ZONE).evaluate("(e) => { const at = e.value.indexOf('total'); e.setSelectionRange(at, at + 5); }")
    page.keyboard.press("Control+h")
    expect(page.locator('[data-key="find-text"]')).to_have_value("total")
    page.locator('[data-key="find-by"]').fill("somme")
    page.keyboard.press("Enter")                                       # la place choisie d'abord
    expect(page.locator('[data-key="find-count"]')).to_have_text("1 sur 1")
    assert "double somme = a + b;" in texte(page) and "return total / 2;" in texte(page)
    page.locator('[data-key="find-one"]').click()
    assert "return somme / 2;" in texte(page)
    page.locator('[data-key="find-regex"]').click()
    page.locator('[data-key="find-text"]').fill(r"double (\w) = 0;")
    page.locator('[data-key="find-by"]').fill(r"double $1{};")
    page.locator('[data-key="find-all"]').click()
    expect(page.locator(".toast")).to_contain_text("2 places remplacées.")
    assert "    double x{};\n    double y{};\n" in texte(page)
    page.locator('[data-key="find-regex"]').click()
    page.keyboard.press("Escape")
    page.locator(ZONE).focus()
    page.keyboard.press("Control+z")
    assert "    double x = 0;\n    double y = 0;\n" in texte(page) and "somme / 2" in texte(page)
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    assert texte(page) == CALCUL
    modifie(page, 0)


def test_chercher_dans_tout_le_projet(feuille):
    """Ctrl+Maj+F : l'onglet « Rechercher » liste les places de tous les fichiers, telles qu'on les voit dans les onglets
    ouverts ; un clic y mène. « Tout remplacer » écrit les fichiers fermés, change les onglets, et « Défaire » rend tout."""
    page, dossier = feuille
    avant = {nom: lu(dossier, nom) for nom in (*CAPTEUR, "calcul.cpp")}
    va(page, "sonde(")
    page.keyboard.press("Shift+F12")                                   # les usages du mot sous le curseur
    etat, noms = page.locator('[data-key="ps-status"]'), page.locator("#pane-search .ps-name")
    expect(page.locator('.dock-tabs button[data-tab="search"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator('[data-key="ps-text"]')).to_have_value("sonde")
    expect(etat).to_have_text("7 résultats dans 4 fichiers")
    assert noms.evaluate_all("(l) => l.map((e) => e.firstChild.textContent)") == ["calcul.cpp", "capteurs/sonde.cpp", "capteurs/sonde.h", "main.cpp"]
    page.locator('.ps-row[data-file="capteurs/sonde.cpp"][data-line="3"]').click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("sonde.cpp")
    assert choisi(page) == "sonde"
    ici(page, 3)

    page.locator('.ps-row[data-file="calcul.cpp"]').first.click()
    page.locator('[data-key="ps-by"]').fill("releve(")
    page.locator('[data-key="ps-text"]').fill("sonde(")
    page.locator('[data-key="ps-word"]').click()                       # « sonde( » n'est pas un mot
    expect(etat).to_have_text("4 résultats dans 4 fichiers")
    page.locator('[data-key="ps-all"]').click()
    expect(page.locator(".dialog")).to_contain_text("Les fichiers fermés sont écrits aussitôt ; les onglets ouverts restent à enregistrer.")
    page.locator(".dialog button[type=submit]").click()
    expect(etat).to_have_text("4 places remplacées dans 4 fichiers.")
    assert lu(dossier, "capteurs/sonde.h") == avant["capteurs/sonde.h"].replace("sonde(", "releve(")
    assert "return releve(static_cast<int>" in texte(page)
    for ouvert in ("calcul.cpp", "main.cpp", "capteurs/sonde.cpp"):
        assert lu(dossier, ouvert) == avant[ouvert]
        modifie(page, 1, f'.tab[title="Capteur / {ouvert}"]')
    page.locator('[data-key="ps-undo"]').click()
    expect(page.locator('[data-key="ps-undo"]')).to_be_hidden()
    expect(etat).to_have_text("4 résultats dans 4 fichiers")
    assert {nom: lu(dossier, nom) for nom in avant} == avant
    assert texte(page) == CALCUL
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    # Un autre programme a changé un fichier fermé : Entrée relit le projet.
    with open(os.path.join(dossier, "capteurs", "sonde.h"), "a", encoding="utf-8") as f:
        f.write("int sonde(double v);\n")
    page.locator('[data-key="ps-text"]').press("Enter")
    expect(etat).to_have_text("5 résultats dans 4 fichiers")


def test_tout_remplacer_sitot_apres_la_frappe(feuille):
    """Ce qu'on tape se cherche un instant après. Si Entrée l'a fait avant, cette recherche n'a plus lieu : elle effacerait ce
    que « Tout remplacer » vient de dire. Tout se passe dans la page, en moins de temps qu'elle n'en laisse à la frappe."""
    page, _ = feuille
    page.keyboard.press("Control+Shift+f")
    page.locator('[data-key="ps-by"]').fill("int k")
    dit = page.evaluate("""async () => {
      const q = (s) => document.querySelector(s), attends = (ms) => new Promise((r) => setTimeout(r, ms));
      const jusqua = async (f) => { for (let k = 0; k < 1500; k++) { if (f()) return f(); await attends(2); } throw new Error(etat.textContent); };
      const texte = q('[data-key="ps-text"]'), etat = q('[data-key="ps-status"]');
      texte.value = 'int n';
      texte.dispatchEvent(new Event('input', { bubbles: true }));
      texte.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
      await jusqua(() => etat.textContent.startsWith('2 résultats'));
      q('[data-key="ps-all"]').click();
      (await jusqua(() => q('.dialog button[type=submit]'))).click();
      await jusqua(() => etat.textContent.includes('remplacées'));
      await attends(300);
      return etat.textContent;
    }""")
    assert dit == "2 places remplacées dans 2 fichiers."


def test_defaire_laisse_un_fichier_change_depuis(feuille):
    """« Défaire » ne reprend pas un fichier qu'on a changé entre-temps : il le dit."""
    page, dossier = feuille
    page.keyboard.press("Control+Shift+f")
    page.locator('[data-key="ps-text"]').fill("int n")
    page.locator('[data-key="ps-by"]').fill("int k")
    expect(page.locator('[data-key="ps-status"]')).to_have_text("2 résultats dans 2 fichiers")
    page.locator('[data-key="ps-all"]').click()
    expect(page.locator(".dialog")).to_contain_text("Les fichiers sont écrits aussitôt.")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator('[data-key="ps-status"]')).to_have_text("2 places remplacées dans 2 fichiers.")
    with open(os.path.join(dossier, "capteurs", "sonde.h"), "w", encoding="utf-8", newline="") as f:
        f.write("#pragma once\nint sonde(int k, int j);\n")
    page.locator('[data-key="ps-undo"]').click()
    expect(page.locator('[data-key="ps-status"]')).to_have_text("Laissé tel quel, changé depuis : capteurs/sonde.h.")
    assert lu(dossier, "capteurs/sonde.h") == "#pragma once\nint sonde(int k, int j);\n"
    assert lu(dossier, "capteurs/sonde.cpp") == CAPTEUR["capteurs/sonde.cpp"]


# --- aller à… ---------------------------------------------------------------------------------------------------------------

def test_aller_a_une_ligne(feuille):
    """Ctrl+G, ou un clic sur la ligne et la colonne de la barre d'état ; « 12:5 » va à la colonne."""
    page, _ = feuille
    page.keyboard.press("Control+g")
    champ = page.locator(".dialog input")
    expect(page.locator(".dialog")).to_contain_text("De 1 à 25")
    champ.fill("14")
    page.keyboard.press("Enter")
    ici(page, 14)
    assert choisi(page) == "    double total = a + b;"
    page.locator("#sb-caret").click()
    expect(champ).to_have_value("14")
    champ.fill("douze")
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(".dialog")).to_contain_text("Un numéro de ligne.")
    champ.fill("12:8")
    page.locator(".dialog button[type=submit]").click()
    ici(page, 12, 8)
    expect(page.locator(".fp-where")).to_have_text("moyenne()")
    expect(page.locator(ZONE)).to_be_focused()


def test_aller_a_la_definition(feuille):
    """F12 ou Ctrl+clic : d'un appel à la définition, d'elle à la déclaration, d'un #include au fichier, d'une variable
    locale à sa ligne. Un nom absent du projet le dit."""
    page, _ = feuille
    nom = page.locator(".tab.active .tab-name")
    va(page, "sonde(static_cast")
    page.keyboard.press("F12")
    expect(nom).to_have_text("sonde.cpp")
    ici(page, 3, "10")                                                 # le mot est choisi, le curseur à sa fin
    assert choisi(page) == "sonde"
    page.keyboard.press("F12")
    expect(nom).to_have_text("sonde.h")
    ici(page, 2)
    page.keyboard.press("F12")
    expect(nom).to_have_text("sonde.cpp")
    va(page, "sonde.h")
    page.keyboard.press("F12")
    expect(nom).to_have_text("sonde.h")

    ouvre(page, "calcul.cpp")
    va(page, "total / 2")
    page.keyboard.press("F12")
    ici(page, 14)
    va(page, "norme())")
    page.keyboard.press("F12")
    ici(page, 9)
    va(page, "moyenne(1")
    boite = page.locator(".cf-sheet").evaluate("""(feuille) => {
        const r = document.createRange();
        const marche = document.createTreeWalker(feuille, NodeFilter.SHOW_TEXT);
        for (let n = marche.nextNode(); n; n = marche.nextNode()) if (n.data === 'moyenne') { r.selectNode(n); }
        const { x, y, width, height } = r.getBoundingClientRect();
        return [x + width / 2, y + height / 2];
    }""")
    page.keyboard.down("Control")
    page.mouse.click(*boite)
    page.keyboard.up("Control")
    ici(page, 12)
    assert choisi(page) == "moyenne"
    # Ce que le projet ne définit pas : sa fiche, si une bibliothèque l'a (tests/test_ui_explorateur.py) ; sinon, on le dit.
    va(page, "sqrt")
    page.keyboard.press("F12")
    expect(page.locator("#inspector .insp-title")).to_have_text("std::sqrt")
    page.keyboard.press("Control+End")
    page.keyboard.type("nulle_part")
    page.keyboard.press("Escape")
    page.keyboard.press("F12")
    expect(page.locator(".toast").last).to_have_text("« nulle_part » n'est défini ni dans le projet, ni dans les bibliothèques connues.")


def test_plusieurs_definitions(feuille):
    """Un nom défini à deux endroits, sans rien qui les départage : un menu les propose."""
    page, _ = feuille
    page.locator(ZONE).fill("int lire(int a) { return a; }\nint lire(double b) { return 0; }\nint tout() { return lire(1); }\n")
    va(page, "lire(1)")
    page.keyboard.press("F12")
    menu = page.locator(".menu .menu-item")
    expect(menu).to_have_count(2)
    expect(menu.nth(1)).to_contain_text("lire(double b)")
    menu.nth(1).click()
    ici(page, 2)
    assert choisi(page) == "lire"


def test_la_marge(feuille):
    """Un clic sur le numéro d'une ligne y mène ; au-dessus de la marge, la molette fait défiler le texte."""
    page, _ = feuille
    page.locator(ZONE).fill("".join(f"int v{k};\n" for k in range(1, 200)))
    page.keyboard.press("Control+Home")
    page.locator('.fp-line[data-line="7"]').click()
    ici(page, 7)
    expect(page.locator(ZONE)).to_be_focused()
    page.mouse.wheel(0, 1200)                                          # la souris est restée sur la marge
    expect(page.locator('.fp-line[data-line="7"]')).to_have_count(0)
    page.locator('.fp-line[data-line="70"]').click()
    ici(page, 70)


# --- écrire -------------------------------------------------------------------------------------------------------------------

def test_un_accent_compose(feuille):
    """« ^ » puis « e », comme le composent bien des claviers : le mot « être » se défait d'un coup, sans repasser par « ^ » ; une
    composition abandonnée ne laisse rien à défaire. « Annuler » et « Rétablir » du menu du navigateur sont ceux de la feuille,
    et « Coller » du menu « Édition » écrit au curseur."""
    page, _ = feuille
    zone = page.locator(ZONE)
    zone.fill("// \nint a;\n")
    zone.evaluate("(e) => { e.focus(); e.setSelectionRange(3, 3); }")
    clavier = page.context.new_cdp_session(page)

    def compose(*etapes):
        for t in etapes:
            clavier.send("Input.imeSetComposition", {"text": t, "selectionStart": len(t), "selectionEnd": len(t)})

    compose("^", "ê")
    clavier.send("Input.insertText", {"text": "ê"})
    page.keyboard.type("tre")
    expect(zone).to_have_value("// être\nint a;\n")
    compose("^", "")
    expect(zone).to_have_value("// être\nint a;\n")
    page.keyboard.press("Control+z")
    expect(zone).to_have_value("// \nint a;\n")
    page.keyboard.press("Control+y")
    expect(zone).to_have_value("// être\nint a;\n")

    def du_navigateur(sorte):
        return zone.evaluate("(e, t) => e.dispatchEvent(new InputEvent('beforeinput', { inputType: t, cancelable: true, bubbles: true }))", sorte)
    assert du_navigateur("historyUndo") is False
    expect(zone).to_have_value("// \nint a;\n")
    assert du_navigateur("historyRedo") is False
    expect(zone).to_have_value("// être\nint a;\n")

    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.evaluate("() => navigator.clipboard.writeText(' ou\\r\\nne pas être')")
    menu(page, "edition").locator('[data-key="m-paste"]').click()
    expect(zone).to_have_value("// être ou\nne pas être\nint a;\n")

def test_les_gestes_du_clavier(feuille):
    """Commenter, monter, descendre, dupliquer, supprimer des lignes, les décaler ; les accolades et les parenthèses se
    referment. Chaque geste se défait d'un Ctrl+Z, un mot tapé aussi."""
    page, _ = feuille
    k = page.keyboard

    def donne(avant):
        a = avant.index("|")
        net = avant.replace("|", "")
        b = avant.index("|", a + 1) - 1 if avant.count("|") > 1 else a
        page.locator(ZONE).evaluate("(e, [t, a, b]) => { e.focus(); e.setSelectionRange(0, e.value.length); document.execCommand('insertText', false, t); e.setSelectionRange(a, b); }", [net, a, b])

    def vu():
        return page.locator(ZONE).evaluate("""(e) => { const { value: t, selectionStart: a, selectionEnd: b } = e;
            return t.slice(0, a) + '|' + (b > a ? t.slice(a, b) + '|' : '') + t.slice(b); }""")

    for avant, touche, apres in (
        ("a;\n  |b;\nc;", "Control+/", "a;\n  // |b;\nc;"),
        ("  // |b;", "Control+:", "  |b;"),
        ("a;\nb|b;\nc;", "Alt+ArrowUp", "b|b;\na;\nc;"),
        ("a;\nb|b;\nc;", "Alt+ArrowDown", "a;\nc;\nb|b;"),
        ("a;\nb|b;", "Shift+Alt+ArrowUp", "a;\nb|b;\nbb;"),
        ("a;\nb|b;", "Control+d", "a;\nbb;\nb|b;"),
        ("f(|x|);", "Control+d", "f(x|x|);"),
        ("a;\nb|b;\nc;", "Control+Shift+K", "a;\n|c;"),
        ("|a;\nb;|", "Tab", "    |a;\n    b;|"),
        ("    |a;\n    b;|", "Shift+Tab", "|a;\nb;|"),
        ("  a(|b);", "Control+Enter", "  a(b);\n  |"),
        ("    abc|", "Home", "    |abc"),
        ("if (x) {|}", "Enter", "if (x) {\n    |\n}"),
        ("/** Un|", "Enter", "/** Un\n * |"),
        ("f|", "(", "f(|)"),
        ("f(|)", ")", "f()|"),
        ("f(|)", "Backspace", "f|"),
        ("x = |y|;", "\"", "x = \"|y|\";"),
        ("if (x) {\n        |", "}", "if (x) {\n}|"),
    ):
        donne(avant)
        k.press(touche)
        assert vu() == apres, (avant, touche)
        if apres.replace("|", "") != avant.replace("|", ""):
            k.press("Control+z")
            assert texte(page) == avant.replace("|", ""), ("annulé", avant, touche)
            k.press("Control+y")
            assert vu() == apres, ("refait", avant, touche)

    # Une fonction tapée d'un trait : l'accolade fermante vient d'elle-même, le retrait aussi.
    donne("|")
    for t in ("int f(int a)", None, "{", None, "if (a) {", None, "return a;"):
        k.press("Enter") if t is None else k.type(t)
    assert vu() == "int f(int a)\n{\n    if (a) {\n        return a;|\n    }\n}"
    k.press("Control+z")
    assert texte(page) == "int f(int a)\n{\n    if (a) {\n        return \n    }\n}"       # « a; » d'un coup


def test_annuler_de_loin(feuille):
    """Ce que Ctrl+Z sait défaire reste à l'onglet : on enregistre, on va voir ailleurs, on revient. Le menu « Édition » et les
    boutons de la barre d'outils suivent le fichier, et le texte relu du disque est une étape comme une autre."""
    page, dossier = feuille
    annule, refait = page.locator("#btn-undo"), page.locator("#btn-redo")
    expect(annule).to_be_disabled()
    va(page, "int depart()")
    page.keyboard.type("static ")
    expect(annule).to_be_enabled()
    save(page)
    assert "static int depart()" in lu(dossier, "calcul.cpp")
    ouvre(page, "main.cpp")
    expect(annule).to_be_disabled()
    page.locator('.tab[title="Capteur / calcul.cpp"]').click()
    expect(annule).to_be_enabled()
    annule.click()
    assert texte(page) == CALCUL
    expect(refait).to_be_enabled()
    modifie(page, 1)
    deroule = menu(page, "edition")
    expect(deroule.locator('[data-key="m-undo"]')).to_be_disabled()
    for libelle in ("Rechercher…", "Remplacer…", "Rechercher dans le projet…", "Aller à la ligne…", "Aller à la définition", "Lignes"):
        expect(deroule).to_contain_text(libelle)
    deroule.locator('[data-key="m-redo"]').click()
    assert "static int depart()" in texte(page)

    # Un autre programme change le fichier : relu, il se défait aussi.
    with open(os.path.join(dossier, "calcul.cpp"), "w", encoding="utf-8", newline="") as f:
        f.write(CALCUL.replace("depart", "arrivee"))
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(page.locator(ZONE)).to_have_value(CALCUL.replace("depart", "arrivee"))
    page.locator(ZONE).focus()
    page.keyboard.press("Control+z")
    assert "static int depart()" in texte(page)


def test_la_completion_connait_le_projet(feuille):
    """La liste propose ce que définissent le fichier et les en-têtes du projet, avec leurs paramètres ; un membre écrit dans
    le fichier. L'aide de la signature suit."""
    page, _ = feuille
    ouvre(page, "capteurs/sonde.h")
    expect(page.locator("#inspector .sym-files .sym-row")).to_have_count(3)       # les autres fichiers sont lus
    ouvre(page, "calcul.cpp")
    va(page, "    return total / 2;")
    page.keyboard.type("    son")
    liste = page.locator(".cf-complete")
    expect(liste).to_contain_text("sonde(int n)")
    expect(liste).to_contain_text("capteurs/sonde.h")
    page.keyboard.press("Tab")
    page.wait_for_function("""(zone) => document.querySelector(zone).value.includes('    sonde(')""", arg=ZONE)
    expect(page.locator(".cf-sig")).to_contain_text("sonde(int n)")
    page.keyboard.type("4); // son")                                   # dans un commentaire, rien ne se propose
    expect(liste).to_have_count(0)
    page.keyboard.press("Enter")
    assert "    sonde(4); // son\n    return total / 2;" in texte(page)
    va(page, "#include <cmath>")
    page.keyboard.type('#include "')                                   # un en-tête du projet, puis un de la bibliothèque standard
    expect(liste.locator(".cf-item")).to_have_text(["capteurs/sonde.h"])
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")
    page.keyboard.type("#include <vec")
    expect(liste.locator(".cf-item")).to_have_text(["vector"])
    page.keyboard.press("Enter")
    assert '#include "capteurs/sonde.h"\n#include <vector>#include <cmath>\n' in texte(page)


# --- la marge, la fiche -----------------------------------------------------------------------------------------------------------

def test_les_fautes_suivent_leur_texte(feuille):
    """Une erreur du compilateur est à sa ligne, dans la marge et sous le texte. Des lignes ajoutées au-dessus la font
    descendre avec son texte, et la note y mène encore."""
    page, _ = feuille
    va(page, "    return total / 2;")
    page.keyboard.type("    absent();\n")
    page.keyboard.press("Control+b")
    marque = page.locator(".fp-line.error")
    expect(marque).to_have_text(re.compile(r"^15\s*$"), timeout=60000)
    expect(marque).to_have_attribute("title", re.compile("absent"))
    note = page.locator(".fp-note.error").first
    expect(note).to_contain_text(re.compile(r"^ligne 15 [^,]*absent"))
    va(page, "namespace mesure {")
    page.keyboard.type("// une\n// deux\n")
    expect(marque).to_have_text(re.compile(r"^17\s*$"))
    note.click()
    ici(page, 17)
    assert choisi(page) == "    absent();"
    page.keyboard.press("Control+Shift+K")
    page.keyboard.press("Control+b")
    expect(page.locator("#status")).to_have_text(re.compile("Compilation réussie"), timeout=60000)
    expect(marque).to_have_count(0)


def test_la_liste_du_fichier(feuille):
    """À droite, ce que le fichier définit, dans l'ordre ; un clic y mène, la fonction où est le curseur est marquée. La liste
    suit ce qu'on écrit. Les fichiers inclus, et ceux qui incluent un en-tête."""
    page, _ = feuille
    lignes = page.locator("#inspector .sym-list .sym-row")
    noms = lambda: lignes.locator(".sym-name").all_inner_texts()
    expect(lignes).to_have_count(4)
    assert noms() == ["Point", "norme", "moyenne", "depart"]
    lignes.nth(2).click()
    ici(page, 12)
    assert choisi(page) == "moyenne"
    expect(lignes.nth(2)).to_have_class(re.compile(r"\bactive\b"))
    expect(page.locator(".fp-where")).to_have_text("moyenne()")
    va(page, "int depart()")
    page.keyboard.type("void neuve() {}\n")
    expect(lignes).to_have_count(5)
    assert noms()[3] == "neuve"
    fiche = page.locator("#inspector")
    expect(fiche.locator(".sym-files .sym-row")).to_have_text(["capteurs/sonde.h"])
    expect(fiche.locator('[data-key="file-facts"]')).to_contain_text("26 lignes")
    fiche.locator(".sym-files .sym-row").click()
    expect(page.locator(".tab.active .tab-name")).to_have_text("sonde.h")
    expect(fiche.locator(".sym-files .sym-row")).to_have_text(["calcul.cpp", "capteurs/sonde.cpp", "main.cpp"])


def test_la_barre_du_fichier(feuille):
    """Au-dessus du texte : ce qu'est le fichier, la fonction où l'on est et la liste des autres, l'en-tête ou la source du même
    nom (Alt+O), « Insérer », chercher. Elle tient sur une ligne dans une fenêtre étroite."""
    page, _ = feuille
    barre = page.locator(".fp-bar")
    touche = lambda nom: barre.locator(f'[data-key="fp-{nom}"]')
    expect(barre.locator("h1")).to_have_text("code/calcul.cpp")
    expect(barre.locator(".fp-kind")).to_have_text("C++")
    va(page, "sonde(static_cast")
    expect(touche("where")).to_have_text("depart()")
    touche("where").click()
    noms = page.locator(".menu.symbols .menu-item > span:nth-child(2)")
    expect(noms).to_have_text(["Point", "Point::norme()", "moyenne()", "depart()"])
    expect(page.locator(".menu.symbols .menu-item", has_text="depart()").locator(".menu-mark")).to_have_class(re.compile(r"\bon\b"))
    noms.nth(2).click()
    ici(page, 12)
    assert choisi(page) == "moyenne"

    expect(touche("pair")).to_be_disabled()                                   # aucun calcul.h dans ce projet
    touche("insert").click()
    page.locator('.menu [data-key="m-aid-Évolution"]').wait_for()
    page.keyboard.press("Escape")
    va(page, "double total")
    touche("comment").click()
    assert "    // double total = a + b;\n" in texte(page)
    page.keyboard.press("Control+z")
    assert texte(page) == CALCUL
    # « Relire » demande avant de perdre ce qu'on a écrit.
    page.keyboard.type("static ")
    touche("reload").click()
    expect(page.locator(".dialog")).to_contain_text("Vos modifications non enregistrées de « calcul.cpp » seront perdues.")
    page.keyboard.press("Escape")
    expect(page.locator(".dialog")).to_have_count(0)
    assert "static " in texte(page)
    touche("reload").click()
    page.locator(".dialog button[type=submit]").click()
    expect(page.locator(ZONE)).to_have_value(CALCUL)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    touche("search").click()
    expect(page.locator(".fp-find")).to_be_visible()
    expect(touche("search")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Escape")
    expect(touche("search")).to_have_attribute("aria-pressed", "false")
    va(page, "sonde(static_cast")
    touche("definition").click()
    nom = page.locator(".tab.active .tab-name")
    expect(nom).to_have_text("sonde.cpp")

    expect(barre.locator("h1")).to_have_text("code/capteurs/sonde.cpp")
    expect(touche("pair")).to_have_attribute("title", "Son en-tête (Alt+O) : capteurs/sonde.h")
    page.keyboard.press("Alt+o")
    expect(nom).to_have_text("sonde.h")
    expect(barre.locator(".fp-kind")).to_have_text("en-tête")
    touche("pair").click()
    expect(nom).to_have_text("sonde.cpp")
    page.locator('.tree-row[data-file="capteurs/sonde.cpp"]').click(button="right")
    page.locator(".menu-item", has_text="Exclure du programme").click()
    expect(barre.locator(".fp-kind")).to_have_text("exclu")

    page.set_viewport_size({"width": 940, "height": 700})
    for fichier in ("calcul.cpp", "capteurs/sonde.cpp"):
        page.locator(f'.tree-row[data-file="{fichier}"]').click()
        expect(barre.locator("h1 b")).to_have_text(fichier.split("/")[-1])
        mesure = barre.evaluate("""(b) => [b.scrollWidth - b.clientWidth, b.getBoundingClientRect().height,
            b.querySelector('[data-key="fp-folder"]').getBoundingClientRect().right <= b.getBoundingClientRect().right]""")
        assert mesure[0] <= 0 and mesure[1] < 44 and mesure[2], mesure


def test_un_tres_gros_fichier(browser, tmp_path):  # noqa: F811
    """Vingt mille lignes : seules celles en vue sont dessinées, à la hauteur exacte du texte, jusqu'en bas ; la liste des
    fonctions les a toutes et sait en trouver une ; une lettre tapée s'affiche."""
    ws = tmp_path / "ws"
    os.makedirs(ws)
    grand = "".join(f"int f{k}(int a)\n{{\n    return a + {k};\n}}\n" for k in range(5000))
    pose(str(ws / "Capteur"), {**CAPTEUR, "grand.cpp": grand})
    with Server(workspace=str(ws)) as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(15000)
        page.goto(srv.url + "/")
        ouvre(page, "grand.cpp")
        assert page.locator(".fp-line").count() < 120
        page.keyboard.press("Control+g")
        page.locator(".dialog input").fill("19999:5")
        page.keyboard.press("Enter")
        ici(page, 19999, 5)
        # Le calque porte la ligne que la zone montre au même endroit : son texte, sa hauteur, son numéro.
        vu = page.evaluate("""() => {
            const zone = document.querySelector('.fp textarea');
            const marge = [...document.querySelectorAll('.fp-line')];
            const premiere = Number(marge[0].dataset.line);
            const lignes = document.querySelector('.cf-sheet').textContent.split('\\n');
            const texte = zone.value.split('\\n').slice(premiere - 1, premiere - 1 + marge.length);
            const actuelle = document.querySelector('.fp-line.current').getBoundingClientRect();
            const bande = document.querySelector('.cf-current').getBoundingClientRect();
            return { memes: texte.every((t, k) => t === lignes[k]), ecart: Math.abs(actuelle.top - bande.top), combien: marge.length, haut: bande.top - zone.getBoundingClientRect().top, bas: zone.clientHeight };
        }""")
        assert vu["memes"] and vu["ecart"] <= 1.5 and vu["combien"] < 120 and 0 <= vu["haut"] <= vu["bas"], vu
        page.keyboard.press("End")
        page.keyboard.type(" // ici")
        expect(page.locator(".cf-sheet .tk-comment")).to_have_text("// ici")
        expect(page.locator("#inspector .sym-row")).to_have_count(2000)
        page.locator('[data-key="sym-find"]').fill("f4321")
        expect(page.locator("#inspector .sym-row")).to_have_count(1)
        page.locator("#inspector .sym-row").click()
        ici(page, 17285)
        page.close()
