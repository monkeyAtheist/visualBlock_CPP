"""L'IHM d'un projet textuel dans l'éditeur : la demander en créant le projet ; poser ses éléments, régler ce qu'ils valent, leurs
choix et leurs courbes ; ce que la fiche dit de leur nom dans le code ; écrire la fonction d'un geste ; un nom changé dans le
dessin que les sources suivent ; ui.h, qui s'ouvre et ne se modifie pas ; l'aperçu ; F5, jusqu'à la page du programme. Le cœur et
le programme : tests/test_ihm_textuelle.py.

    python3 -m pytest tests/test_ui_ihm_textuelle.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from harness import ROOT, Server, ecrit
from test_core import cli
from test_ihm_textuelle import ihm, lit, pose_ihm
from test_ui import browser  # noqa: F401
from test_ui_elements_personnels import VANNE, garde, milieu, range_dans, tuile
from test_ui_options import options
from test_ui_projet_textuel import ZONE, choisit as menu_de, fichier, projet, valide
from test_ui_vue_dessinee import canevas, choisit, choisit_aussi, fiche, ouvre_la_vue, par_le_menu, pose as sur_le_canevas
from test_ui_vue_style import montre, propose, zone

# Un pupitre en C : une glissière et sa fonction, un bouton qui n'en a pas encore, un cadran, un graphe à deux courbes, une liste.
PUPITRE = ihm([
    {"id": "Speed", "kind": "slider", "label": "Vitesse", "on": "OnSpeed", "max": 100},
    {"id": "Start", "kind": "button", "text": "Démarrer"},
    {"id": "Motor", "kind": "gauge", "label": "Moteur"},
    {"id": "Trace", "kind": "chart", "curves": [{"id": "Target", "title": "Consigne"}, {"id": "Real", "title": "Mesure"}], "x": 20, "y": 200, "w": 300, "h": 160},
    {"id": "Mode", "kind": "select", "choices": [{"id": "Slow", "title": "Lent"}, {"id": "Fast", "title": "Rapide"}], "x": 360, "y": 200},
], title="Pupitre", w=700, h=460)
MAIN = """#include "ui.h"
#include <stdio.h>

void OnSpeed(const UiEvent *event)
{
    double points[2];
    points[UI_TRACE_TARGET] = event->value;
    points[UI_TRACE_REAL] = ui_get(UI_MOTOR);
    ui_set_array(UI_TRACE, points, 2);
    ui_set(UI_MOTOR, ui_get(UI_SPEED));
    printf("speed %g\\n", event->value);
    fflush(stdout);
}

int main(void)
{
    return ui_run();
}
"""
MOTEUR = '#include "ui.h"\n\n/* UI_SPEED, vue d\'ailleurs. */\ndouble half(void);\ndouble half(void)\n{\n    return ui_get(UI_SPEED) / 2;\n}\n'


@pytest.fixture()
def atelier(browser, tmp_path, monkeypatch):  # noqa: F811
    """Un workspace de deux projets, « Pupitre », en C, avec son IHM, et « Diagramme », et l'éditeur ouvert dessus."""
    monkeypatch.setenv("FILAIRE_IHM_BROWSER", "aucun")
    ws = tmp_path / "ws"
    os.makedirs(ws / "Diagramme")
    ecrit(str(ws / "Diagramme" / "project.json"), {"format": 1, "name": "Diagramme", "type": "exe", "main": "Main"})
    ecrit(str(ws / "Diagramme" / "Main.vi.json"), {"format": 1, "description": "", "diagram": {"nodes": [], "wires": []}})
    pose_ihm(str(ws / "Pupitre"), PUPITRE, {"main.c": MAIN, "motor.c": MOTEUR})
    with Server(workspace=str(ws)) as srv:
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(15000)
        erreurs = []
        page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector(".tree-row.project")
        page.locator("#sel-project").select_option("Pupitre")
        expect(page.locator('.tree-row.view[data-project="Pupitre"]')).to_be_visible()      # le projet actif se déplie de lui-même
        yield srv, page
        page.close()
        assert not erreurs, erreurs


# --- lire l'éditeur -------------------------------------------------------------------------------------------------------------

ETAT = """async ([projet]) => {
  const { S, proj } = await import('/js/store.js');
  const vue = S.tabs.find((t) => t.kind === 'view' && t.project === projet);
  return { modele: vue?.model, ui: proj(projet).analysis?.ui, erreurs: (proj(projet).analysis?.diagnostics || []).map((d) => d.message),
           sources: Object.fromEntries(S.tabs.filter((t) => t.kind === 'file' && t.project === projet).map((t) => [t.file, { texte: t.text, modifie: t.dirty }])) };
}"""


def etat(page, nom="Pupitre"):
    """Ce que l'éditeur sait d'un projet : { modele, ui (ce que l'analyse dit de ui.h), erreurs, sources (les onglets ouverts) }."""
    return page.evaluate(ETAT, [nom])


def quand(page, condition, nom="Pupitre", delai=8000):
    """Attend que l'état du projet satisfasse condition(état), et le rend : l'analyse suit un geste de quelques dixièmes de seconde."""
    fin = page.evaluate("performance.now()") + delai
    while True:
        lu = etat(page, nom)
        if condition(lu):
            return lu
        assert page.evaluate("performance.now()") < fin, lu
        page.wait_for_timeout(40)


def element(page, ident, nom="Pupitre"):
    return next(it for it in etat(page, nom)["modele"]["items"] if it["id"] == ident)


def palette(page, sorte, role=None):
    """Pose un élément de la palette, et rend son ID : la fiche est la sienne. Un fond se pose derrière les autres."""
    def poses(e):
        return {it["id"] for it in e["modele"]["items"]}
    avant = poses(etat(page))
    page.locator(f'.vd-pal[data-kind="{sorte}"]' + (f'[data-role="{role}"]' if role else "")).first.click()
    (ident,) = poses(quand(page, lambda e: len(poses(e)) > len(avant))) - avant
    expect(fiche(page, "vi-id")).to_have_value(ident)
    return ident


def regle(page, cle, valeur):
    """Écrit dans un champ de la fiche, et le valide."""
    fiche(page, cle).fill(valeur)
    fiche(page, cle).press("Enter")


def onglet(page, titre):
    page.locator(f'.tab[title="{titre}"]').click()
    expect(page.locator(".tab.active")).to_have_attribute("title", titre)


def boite(page):
    return page.locator(".dialog")


# --- créer un projet --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sorte, source, autre", [("c", "main.c", "main.cpp"), ("cpp", "main.cpp", "main.c")])
def test_un_projet_neuf(atelier, sorte, source, autre):
    """« Nouveau projet » : du C ou du C++, « IHM du programme » choisie. Le projet s'ouvre sur son main, qui inclut ui.h et montre
    la fenêtre ; l'onglet « IHM » est à côté ; ui.h est dans l'arborescence, « généré ». La face-avant d'un VI n'est proposée qu'à un
    projet à diagrammes ; une bibliothèque n'a pas de fenêtre, et la question ne s'y pose pas."""
    srv, page = atelier
    page.locator("#btn-new-project").click()
    page.locator('[data-key="np-name"]').fill("Neuf")
    choix = page.locator('[data-key="np-ihm"]')
    assert choix.locator("option").all_inner_texts() == ["Aucune", "Face avant du VI principal", "IHM du projet"]
    page.locator(f'[data-key="np-kind-{sorte}"]').click()
    expect(choix.locator("option")).to_have_text(["Aucune", "IHM du projet"])
    page.locator('[data-key="np-output"]').select_option("dll")
    expect(choix).to_be_hidden()
    page.locator('[data-key="np-output"]').select_option("exe")
    choix.select_option("web")
    valide(page)
    expect(page.locator(".tab.active")).to_have_attribute("title", f"Neuf / {source}")
    expect(page.locator(ZONE)).to_have_value(re.compile(r"return ui_run\(\);"))
    assert page.locator(ZONE).input_value().count('#include "ui.h"') == 1
    expect(page.locator('.tab[title="Neuf / IHM"]')).to_have_count(1)
    expect(fichier(page, "ui.h", "Neuf")).to_contain_text("généré")
    expect(fichier(page, autre, "Neuf")).to_have_count(0)
    with open(os.path.join(srv.workspace, "Neuf", "project.json"), encoding="utf-8") as f:
        assert json.load(f)["ihm"] == {"kind": "web", "view": "principale"}
    # Vide, l'IHM dit déjà comment le code la montre.
    onglet(page, "Neuf / IHM")
    expect(fiche(page, "vw-include")).to_have_text('#include "ui.h"')
    expect(fiche(page, "vw-run")).to_have_text("return ui_run();")
    fiche(page, "vw-header").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Neuf / ui.h")


def test_choisir_l_ihm_d_un_projet(atelier):
    """« IHM du programme », dans le menu d'un projet textuel et dans la page de ses options : aucune, ou celle du projet ; la
    face-avant d'un VI n'y est pas. La retirer enlève la ligne « IHM » et ui.h, la remettre les rend ; le dessin n'a pas bougé."""
    srv, page = atelier
    ligne = page.locator('.tree-row.view[data-project="Pupitre"]')
    menu_de(page, projet(page, "Pupitre"), "IHM du programme")
    entrees = page.locator(".menu.sub > .menu-item")
    assert [t.split("\n")[0] for t in entrees.all_inner_texts()] == ["Aucune", "✓ IHM du projet", "Dessiner l'IHM", "Ouvrir le dossier de l'IHM"]
    entrees.first.click()
    expect(ligne).to_have_count(0)
    expect(fichier(page, "ui.h", "Pupitre")).to_have_count(0)
    options(page, "Pupitre", "Sortie")
    choix = page.locator('[data-key="po-ihm"]')
    expect(choix).to_have_value("none")
    assert choix.locator("option").all_inner_texts() == ["Aucune", "IHM du projet"]
    choix.select_option("web")
    expect(ligne).to_have_count(1)
    expect(fichier(page, "ui.h", "Pupitre")).to_have_count(1)
    ouvre_la_vue(page, "Pupitre")
    assert list(canevas(page)["places"]) == ["Speed", "Start", "Motor", "Trace", "Mode"]


# --- la fiche d'un élément ----------------------------------------------------------------------------------------------------------

# Ce qui se lit dans l'éditeur sans être un texte de l'utilisateur, avec ce qui le porte : textes, infobulles, noms pour les lecteurs
# d'écran. Dans un projet sans diagramme, rien n'y parle d'un diagramme, d'une variable (hors celles d'une feuille CSS), d'un VI.
MOTS = r"""(racines) => { const lus = [];
  for (const racine of document.querySelectorAll(racines)) for (const e of [racine, ...racine.querySelectorAll('*')]) {
    const textes = [e.title, e.getAttribute('aria-label'), e.placeholder, ...[...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent)];
    for (const t of textes) if (t && /diagramme|variable|\bVIs?\b|face-avant/i.test(t.replace(/variables « --… »/g, ''))) lus.push((e.closest('[data-key]')?.dataset.key || e.className || e.tagName) + ' : ' + t.trim());
  }
  return [...new Set(lus)]; }"""
TOUTES = """async () => {
  const { S, proj } = await import('/js/store.js');
  const { valueType, isControl, codeStem } = await import('/js/codeui.js');
  const page = S.tabs.find((t) => t.kind === 'view');
  return page.model.items.map((it) => ({ id: it.id, kind: it.kind, type: valueType(it), control: isControl(it), stem: codeStem(it.kind), du_coeur: proj(page.project).analysis.ui.elements[it.id] || null }));
}"""


def test_chaque_element_de_la_palette(atelier):
    """Tout ce que la palette propose se pose dans un projet textuel, sous un nom anglais tiré de sa forme, et l'analyse n'a rien à y
    redire. Sa fiche dit sa constante, celle de ui.h, et ne parle ni de variable, ni de VI, ni de diagramme. Ce qu'il porte, et s'il
    se règle, l'éditeur (codeui.js) et le cœur (src/codeui.cpp) le calculent chacun de leur côté : ils en disent autant."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    formes = page.locator(".vd-pal").evaluate_all("(l) => l.map((e) => [e.dataset.kind, e.dataset.role || null])")
    assert len(formes) > 50
    deja = [it["id"] for it in etat(page)["modele"]["items"]]
    lus = page.evaluate(MOTS, "#palette-panel, #right, #page")
    for sorte, role in formes:
        ident = palette(page, sorte, role)
        autres = fiche(page, "vi-events")
        if autres.count() and autres.inner_text().startswith("Autres"):
            autres.click()
        expect(fiche(page, "vi-constant")).to_have_class(re.compile("insp-copy"))
        attendue = quand(page, lambda e, i=ident: i in e["ui"]["elements"])["ui"]["elements"][ident]["constant"]
        expect(fiche(page, "vi-constant")).to_have_text(attendue)
        lus += [f"{sorte} : {x}" for x in page.evaluate(MOTS, "#inspector")]
        page.keyboard.press("Escape")
    assert not lus, "\n".join(lus)
    poses = [p for p in page.evaluate(TOUTES) if p["id"] not in deja]
    assert len(poses) == len(formes)
    for p in poses:
        assert re.fullmatch(re.escape(p["stem"]) + r"\d+", p["id"]), p
        assert p["du_coeur"], p
        assert (p["type"] or None, p["control"]) == (p["du_coeur"].get("type"), p["du_coeur"].get("control", False)), p
    # Ce qui leur manque se dit : l'image attend son fichier, la barre et le bouton d'écran un écran, la fenêtre qu'on l'ouvre.
    dit = etat(page)["erreurs"]
    assert [next((nom for nom in ("Image1", "ScreenBar1", "ScreenButton1", "Popup1") if f"« {nom} »" in m), m) for m in dit] == ["Image1", "ScreenBar1", "ScreenButton1", "Popup1"], dit


def test_ce_qu_un_element_vaut(atelier):
    """« Valeur » : un nombre à virgule ou un entier, qui s'écrit alors en base 16 ; « Au départ », ce qu'il vaut à l'ouverture ;
    « Rôle », commande ou indicateur, là où la forme admet les deux. Rien de ce qui est d'office ne s'écrit dans le modèle."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    ident = palette(page, "field", "control")
    assert element(page, ident)["role"] == "control" and not {"type", "default", "var"} & set(element(page, ident))
    assert fiche(page, "vi-type").locator("option").all_inner_texts() == ["Nombre", "Entier"]
    regle(page, "vi-default", "2,5")
    quand(page, lambda e: e["modele"]["items"][-1].get("default") == 2.5)
    expect(sur_le_canevas(page, ident).locator("input")).to_have_value("2.5")
    # Un entier : 2,5 n'en est pas un, et la base se choisit.
    expect(fiche(page, "vi-base")).to_have_count(0)
    fiche(page, "vi-type").select_option(label="Entier")
    expect(fiche(page, "vi-base")).to_have_count(1)
    assert element(page, ident)["type"] == "i32"
    regle(page, "vi-default", "255")
    fiche(page, "vi-base").select_option("hex")
    quand(page, lambda e: e["modele"]["items"][-1].get("base") == "hex" and e["modele"]["items"][-1]["default"] == 255)
    expect(sur_le_canevas(page, ident).locator("input")).to_have_value("0xFF")
    # Un indicateur : c'est le rôle d'office, qui ne s'écrit pas.
    fiche(page, "vi-role").select_option("indicator")
    quand(page, lambda e: "role" not in e["modele"]["items"][-1])
    expect(sur_le_canevas(page, ident).locator("output")).to_have_count(1)
    # Une glissière ne fait que se régler : le rôle ne se demande pas.
    choisit(page, "Speed")
    expect(fiche(page, "vi-role")).to_have_count(0)
    regle(page, "vi-default", "40")
    regle(page, "vi-default", "0")
    quand(page, lambda e: "default" not in e["modele"]["items"][0])


def test_les_choix_et_les_courbes(atelier):
    """Les choix d'une liste déroulante, les courbes d'un graphe : leur texte, en français, et leur nom dans le code, en anglais,
    dont vient la constante. On en ajoute, on les range, on en retire ; la valeur de départ suit son choix. Un nom déjà pris est
    refusé, et le champ reprend le sien."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Mode")
    expect(fiche(page, "vi-choices-count")).to_have_text("2 choix")
    expect(fiche(page, "vi-choices-constant")).to_have_text("UI_MODE_SLOW")
    fiche(page, "vi-default").select_option(label="Rapide")
    quand(page, lambda e: e["modele"]["items"][4].get("default") == "Fast")
    fiche(page, "vi-choices-add").click()
    expect(fiche(page, "vi-choices")).to_have_value("1")
    assert [c["id"] if isinstance(c, dict) else c for c in element(page, "Mode")["choices"]] == ["Slow", "Choice1", "Fast"]
    assert element(page, "Mode")["default"] == "Fast"
    regle(page, "vi-choices-title", "À la main")
    regle(page, "vi-choices-id", "Fast")
    expect(page.locator(".toast.error")).to_contain_text("Un autre choix porte déjà le nom « Fast ».")
    expect(fiche(page, "vi-choices-id")).to_have_value("Choice1")
    regle(page, "vi-choices-id", "Manual")
    expect(fiche(page, "vi-choices-constant")).to_have_text("UI_MODE_MANUAL")
    fiche(page, "vi-choices-last").click()
    quand(page, lambda e: [c["title"] for c in e["modele"]["items"][4]["choices"]] == ["Lent", "Rapide", "À la main"])
    expect(sur_le_canevas(page, "Mode").locator("option")).to_have_text(["Lent", "Rapide", "À la main"])
    fiche(page, "vi-choices-del").click()
    quand(page, lambda e: [c["id"] for c in e["modele"]["items"][4]["choices"]] == ["Slow", "Fast"])
    # Les courbes de même : la légende dit leur texte.
    choisit(page, "Trace")
    expect(fiche(page, "vi-curves-count")).to_have_text("2 courbes")
    fiche(page, "vi-curves").select_option(label="2. Mesure")
    expect(fiche(page, "vi-curves-constant")).to_have_text("UI_TRACE_REAL")
    expect(sur_le_canevas(page, "Trace")).to_contain_text("Consigne")
    fiche(page, "vi-curves-add").click()
    regle(page, "vi-curves-title", "Écart")
    expect(sur_le_canevas(page, "Trace")).to_contain_text("Écart")
    assert element(page, "Trace")["curves"][2] == {"id": "Curve1", "title": "Écart"}


# --- ses fonctions --------------------------------------------------------------------------------------------------------------------

def test_ecrire_la_fonction_d_un_geste(atelier):
    """« Nouvelle fonction… » : son nom proposé en anglais d'après l'élément, la source où l'écrire. Elle s'écrit à la fin de cette
    source, avec un commentaire qui dit ce qui l'appelle, et s'ouvre ; ui.h est déjà inclus. La fiche la propose ensuite aux autres
    éléments, y mène, et le menu de l'élément aussi. Un nom qui n'en est pas un, déjà pris ou réservé, est refusé."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Start")
    liste = fiche(page, "vi-on")
    assert liste.locator("option").all_inner_texts() == ["(aucune)", "OnSpeed", "Nouvelle fonction…"]
    liste.select_option(label="Nouvelle fonction…")
    nom = boite(page).locator('[data-key="cf-name"]')
    expect(nom).to_have_value("OnStart")
    expect(boite(page).locator('[data-key="cf-file"]')).to_have_value("main.c")            # celle qui a déjà des fonctions de l'IHM
    for faux, pourquoi in (("2nd", "sans commencer par un chiffre"), ("main", "la fonction par laquelle le programme commence"), ("ui_start", "ui.h garde pour lui"),
                           ("while", "un mot du C"), ("half", "déjà défini dans motor.c")):
        nom.fill(faux)
        boite(page).locator("button[type=submit]").click()
        expect(boite(page).locator(".field-error")).to_contain_text(pourquoi)
    nom.fill("OnStart")
    valide(page)
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / main.c")
    expect(page.locator(ZONE)).to_have_value(MAIN + "\n/* L'utilisateur a réglé « Démarrer ». */\nvoid OnStart(const UiEvent *event)\n{\n    (void)event;    /* event->value : 1 ou 0 */\n}\n")
    assert element(page, "Start")["on"] == "OnStart"
    # Une étape de l'annulation, dans la source ; et l'analyse, qui la lit là où elle est écrite, ne la réclame pas.
    ui = quand(page, lambda e: any(f["name"] == "OnStart" for f in e["ui"]["functions"]))
    assert not ui["erreurs"]
    onglet(page, "Pupitre / IHM")
    fiche(page, "vi-on-open").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / main.c")
    page.wait_for_function("(z) => { const t = document.querySelector(z); return t && t.value.slice(t.selectionStart, t.selectionEnd).startsWith('void OnStart('); }", arg=ZONE)
    onglet(page, "Pupitre / IHM")
    sur_le_canevas(page, "Start").click(button="right", position={"x": 4, "y": 4})
    page.locator(".menu-item", has_text="Ouvrir sa fonction, « OnStart »").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / main.c")


def test_une_fonction_absente(atelier):
    """Une fonction que l'IHM appelle et que nulle source ne définit : la fiche le dit et l'écrit d'un clic, l'onglet « Erreurs » la
    nomme, et y mène, l'élément qui l'appelle choisi. Une fois écrite, il n'en dit plus rien."""
    srv, page = atelier
    ecrit(os.path.join(srv.workspace, "Pupitre", "code", "main.c"), MAIN.replace("void OnSpeed(", "static void Local("))
    page.reload()
    expect(page.locator('.tree-row.view[data-project="Pupitre"]')).to_be_visible()
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Speed")
    expect(fiche(page, "vi-on").locator("option:checked")).to_have_text("OnSpeed (absente des sources)")
    choisit(page, "Mode")
    fichier(page, "motor.c", "Pupitre").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / motor.c")
    page.locator('.dock-tabs button[data-tab="errors"]').click()
    dit = page.locator("#dock .diag").filter(has_text="OnSpeed")
    expect(dit).to_contain_text("Aucune source du projet ne définit « OnSpeed », que l'IHM appelle (« Speed », au changement)")
    expect(dit).to_have_attribute("title", "Ouvrir l'IHM, sur l'élément concerné")
    dit.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / IHM")
    expect(fiche(page, "vi-id")).to_have_value("Speed")
    fiche(page, "vi-on-write").click()
    valide(page)
    expect(page.locator(ZONE)).to_have_value(re.compile(r"void OnSpeed\(const UiEvent \*event\)"))
    expect(dit).to_have_count(0)


# --- un nom changé dans le dessin -------------------------------------------------------------------------------------------------------

def dans_les_sources(e):
    """Les constantes que nomment les sources ouvertes, et si chacune est modifiée : {nom : (modifiée, [constantes])}."""
    return {nom: (s["modifie"], sorted(set(re.findall(r"UI_(?:SPEED|VELOCITY|NEEDLE|TRACE_\w+|MODE_\w+)", s["texte"])))) for nom, s in e["sources"].items()}


def test_un_nom_change_dans_le_dessin_se_suit_dans_les_sources(atelier):
    """L'ID d'un élément change : sa constante aussi, dans toutes les sources du projet, ouvertes ou non — celles qui ne l'étaient
    pas s'ouvrent, modifiées ; rien n'est écrit sur le disque. Ctrl+Z dans le dessin les rend comme elles étaient. Le nom d'une
    courbe de même. Fermer l'IHM sans l'enregistrer les rend aussi."""
    srv, page = atelier
    code = os.path.join(srv.workspace, "Pupitre", "code")
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Speed")
    regle(page, "vi-id", "Velocity")
    lu = dans_les_sources(quand(page, lambda e: len(e["sources"]) == 2 and all(s["modifie"] for s in e["sources"].values())))
    assert lu == {"main.c": (True, ["UI_TRACE_REAL", "UI_TRACE_TARGET", "UI_VELOCITY"]), "motor.c": (True, ["UI_VELOCITY"])}
    expect(page.locator(".toast").last).to_have_text("UI_SPEED devient UI_VELOCITY : « main.c », « motor.c » suivent, à enregistrer avec l'IHM.")
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / IHM")
    assert lit(code, "main.c") == MAIN and lit(code, "motor.c") == MOTEUR
    page.locator("#btn-undo").click()
    lu = quand(page, lambda e: not any(s["modifie"] for s in e["sources"].values()))
    assert lu["sources"]["main.c"]["texte"] == MAIN and lu["sources"]["motor.c"]["texte"] == MOTEUR
    page.locator("#btn-redo").click()
    quand(page, lambda e: all(s["modifie"] for s in e["sources"].values()))
    # Le nom d'une courbe ; et deux gestes que rien ne sépare.
    choisit(page, "Trace")
    regle(page, "vi-curves-id", "Setpoint")
    choisit(page, "Velocity")
    regle(page, "vi-id", "Needle")
    lu = quand(page, lambda e: "UI_NEEDLE" in e["sources"]["main.c"]["texte"] and "UI_TRACE_SETPOINT" in e["sources"]["main.c"]["texte"])
    assert dans_les_sources(lu)["main.c"] == (True, ["UI_NEEDLE", "UI_TRACE_REAL", "UI_TRACE_SETPOINT"])
    # L'IHM fermée sans l'enregistrer.
    page.locator('.tab[title="Pupitre / IHM"] .tab-close').click()
    boite(page).locator("button", has_text="Fermer sans enregistrer").click()
    lu = quand(page, lambda e: not any(s["modifie"] for s in e["sources"].values()))
    assert lu["sources"]["main.c"]["texte"] == MAIN


def test_un_nom_change_pendant_une_analyse(atelier):
    """Une analyse du projet est en route, partie d'avant : un élément qui change d'ID pendant ce temps est suivi quand même dans les
    sources, par l'analyse d'après."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Speed")
    en_route = []
    page.route("**/api/check*", lambda route: route.continue_() if en_route else en_route.append(route))
    regle(page, "vi-label", "Allure")
    for _ in range(100):
        if en_route:
            break
        page.wait_for_timeout(20)
    fiche(page, "vi-id").fill("Velocity")
    fiche(page, "vi-id").press("Enter")
    en_route[0].continue_()
    expect(page.locator(".toast").last).to_have_text("UI_SPEED devient UI_VELOCITY : « main.c », « motor.c » suivent, à enregistrer avec l'IHM.")


def test_deux_noms_qui_se_heurtent(atelier):
    """« motor » et « Motor » donnent la même constante : l'analyse le dit, et les sources attendent — on ne saurait plus à qui est
    UI_MOTOR. Un autre nom, et elles suivent."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Speed")
    regle(page, "vi-id", "motor")
    e = quand(page, lambda e: any("Deux noms donnent la même constante, UI_MOTOR" in m for m in e["erreurs"]))
    page.wait_for_timeout(300)
    assert not etat(page)["sources"] and e["ui"]["elements"]["motor"]["constant"] == "UI_MOTOR"
    regle(page, "vi-id", "Needle")
    lu = quand(page, lambda e: len(e["sources"]) == 2 and all(s["modifie"] for s in e["sources"].values()))
    assert "ui_set(UI_MOTOR, ui_get(UI_NEEDLE));" in lu["sources"]["main.c"]["texte"]


# --- ui.h -------------------------------------------------------------------------------------------------------------------------------

def test_ui_h_se_lit_et_ne_se_modifie_pas(atelier):
    """ui.h s'ouvre comme les autres, « généré » : on y cherche, on en copie, on ne le modifie pas, et l'éditeur dit pourquoi. Son menu
    n'a ni renommer, ni supprimer, ni exclure ; il mène au dessin. « Tout remplacer » le laisse. Enregistrer l'IHM le récrit, et son
    onglet le relit."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Start")
    regle(page, "vi-text", "Partir")
    page.keyboard.press("Control+s")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    ligne = fichier(page, "ui.h", "Pupitre")
    expect(ligne).to_contain_text("généré")
    ligne.click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / ui.h")
    zone = page.locator(ZONE)
    avant = zone.input_value()
    assert "« Partir »" in avant
    zone.click()
    page.keyboard.type("x")
    page.keyboard.press("Delete")
    page.keyboard.press("Tab")
    expect(page.locator(".toast", has_text="ne se modifie pas ici")).to_have_count(1)
    assert zone.input_value() == avant and not etat(page)["sources"]["ui.h"]["modifie"]
    ligne.click(button="right")
    entrees = [t.split("\n")[0] for t in page.locator(".menu:not(.sub) > .menu-item").all_inner_texts()]
    assert entrees[0] == "Ouvrir" and "Dessiner l'IHM" in entrees and not [t for t in entrees if re.search("Renommer|Supprimer|Exclure", t)], entrees
    page.locator(".menu-item", has_text="Dessiner l'IHM").click()
    expect(page.locator(".tab.active")).to_have_attribute("title", "Pupitre / IHM")
    # Le même élément, un autre texte : l'onglet de ui.h le montre sitôt l'IHM enregistrée.
    choisit(page, "Start")
    regle(page, "vi-text", "Démarrer")
    page.keyboard.press("Control+s")
    quand(page, lambda e: "« Démarrer »" in e["sources"]["ui.h"]["texte"])
    # Chercher y va, remplacer non.
    page.locator(".dock-tabs button", has_text="Rechercher").click()
    page.locator('[data-key="ps-text"]').fill("UI_MOTOR")
    page.locator('[data-key="ps-by"]').fill("UI_ENGINE")
    expect(page.locator("#dock .ps-results")).to_contain_text("ui.h")
    page.locator('[data-key="ps-all"]').click()
    boite(page).locator("button", has_text="Tout remplacer").click()
    expect(page.locator('[data-key="ps-status"]')).to_contain_text("2 places remplacées dans un fichier")
    assert "UI_MOTOR" in lit(os.path.join(srv.workspace, "Pupitre", "code"), "ui.h")


# --- l'aperçu, d'une IHM à l'autre --------------------------------------------------------------------------------------------------------

def test_l_apercu(atelier):
    """« Aperçu » joue l'IHM sans compiler : la page montre les éléments, un programme simulé fait varier les indicateurs, et rien n'y
    parle de diagramme. Il n'appelle pas les fonctions du projet : le « ? » le dit."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    page.locator(".vd-bar button", has_text="Aperçu").click()
    cadre = page.frame_locator("iframe").first
    expect(cadre.locator("#Speed.vue-item input").first).to_be_visible()
    expect(page.locator('[data-key="vp-finish"]')).to_have_text("Finir le programme")
    expect(cadre.locator("#Motor.vue-item")).not_to_contain_text(re.compile(r"^Moteur\s*0$"))
    assert not page.evaluate(MOTS, "#page"), page.evaluate(MOTS, "#page")


def test_le_style_et_le_script_nomment_les_elements(atelier):
    """« Style » et « Script », dans l'IHM d'un projet textuel : la liste de l'éditeur de code propose les éléments par leur ID, et là
    où une fonction de « filaire » attend une variable, ceux qui portent une valeur — pas ce que l'outil ajoute pour lui, la seconde
    courbe d'un graphe. Le programme les emporte : sa page applique la feuille, et le script y suit ce que le code écrit."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    montre(page, "Style")
    zone(page).click()
    page.keyboard.type("#")
    assert propose(page)[0] == ["#Mode", "#Motor", "#Speed", "#Start", "#Trace"]
    page.keyboard.press("Escape")
    zone(page).fill("#Motor { outline: 3px solid rgb(1, 2, 3); }")
    montre(page, "Script")
    zone(page).click()
    page.keyboard.type("filaire.listen('")
    assert propose(page) == [["Mode", "Motor", "Speed", "Start", "Trace"], "variable", "commande, énumération « Choix Mode »"]
    page.keyboard.press("Escape")
    zone(page).fill("filaire.listen('Motor', (v) => { document.title = `moteur ${v}`; });\nfilaire.ecouter('Mode', (v) => { document.body.dataset.mode = v; });")
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(0)
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text(re.compile(r"127\.0\.0\.1:\d+"), timeout=60000)
    fenetre = page.context.browser.new_page(viewport={"width": 700, "height": 460})
    fenetre.goto(re.search(r"http://127\.0\.0\.1:\d+/\?t=\w+", page.locator("#console-out").inner_text()).group(0))
    expect(fenetre.locator("#Motor")).to_have_css("outline-color", "rgb(1, 2, 3)")
    expect(fenetre).to_have_title("moteur 0")
    expect(fenetre.locator("body")).to_have_attribute("data-mode", "Lent")      # d'une liste, le texte qu'elle montre
    fenetre.locator("#Speed input").first.focus()
    fenetre.keyboard.press("End")
    expect(fenetre).to_have_title("moteur 100")
    fenetre.close()
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=20000)


def test_l_aide(atelier):
    """Le « ? » de l'IHM d'un projet textuel mène à son sujet, où renvoient ceux du projet textuel et du dessin de l'IHM. Chaque
    fonction, chaque constante de ui.h qu'il nomme existe."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    page.locator(".vd-bar .help-q").click()
    aide = page.locator(".help-window")
    expect(aide.locator(".help-title")).to_have_text("IHM d'un projet textuel")
    for texte in ("LabWindows/CVI", "return ui_run();", "« Fonctions appelées », dans la fiche", "Changer un ID", "void OnSpeed(const UiEvent *event)", "GetCtrlVal", "Pas encore"):
        expect(aide).to_contain_text(texte)
    dits = aide.locator(".help-body code").all_inner_texts()
    api = lit(ROOT, "resources", "ui_api.h")
    noms = {n for texte in dits for n in re.findall(r"\bui_\w+|\bUI_EVENT_\w+|\bUI_PROP_\w+", texte)}
    assert len(noms) > 25 and not [n for n in noms if n not in api and not n.startswith("UI_PROP_")], noms
    assert {n for n in noms if n.startswith("UI_PROP_")} <= set(re.findall(r"UI_PROP_\w+", lit(ROOT, "examples", "DemoIHMTextuelle", "code", "ui.h")))
    for sujet in ("projettextuel", "vueweb"):
        aide.locator(f'.help-topic[data-topic="{sujet}"]').click()
        expect(aide).to_contain_text("voir « IHM d'un projet textuel »")
    page.keyboard.press("Escape")
    expect(aide).to_have_count(0)
    # Celle d'un projet à diagrammes garde le sien.
    srv.post("/api/project/ihm", {"project": "Diagramme", "kind": "web"})
    page.reload()
    ouvre_la_vue(page, "Diagramme")
    page.locator(".vd-bar .help-q").click()
    expect(aide.locator(".help-title")).to_have_text("Dessiner l'IHM")
    page.keyboard.press("Escape")


def test_copier_d_une_sorte_de_projet_a_l_autre(atelier):
    """Un élément copié d'une IHM de projet textuel et collé dans celle d'un projet à diagrammes garde son dessin, et perd ce qui ne
    vaut que chez lui : sa valeur, ses fonctions, ses choix. L'inverse de même : une liste déroulante y reçoit de quoi montrer."""
    srv, page = atelier
    menu_de(page, projet(page, "Diagramme"), "IHM du programme")
    page.locator(".menu.sub > .menu-item", has_text="IHM du projet").click()
    expect(page.locator('.tree-row.view[data-project="Diagramme"]')).to_have_count(1)
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Speed")
    choisit_aussi(page, "Mode")
    page.keyboard.press("Control+c")
    ouvre_la_vue(page, "Diagramme")
    page.locator(".vd-page").click(position={"x": 400, "y": 300})
    page.keyboard.press("Control+v")
    colles = quand(page, lambda e: len(e["modele"]["items"]) >= 2, "Diagramme")["modele"]["items"][-2:]
    assert [x["kind"] for x in colles] == ["slider", "select"] and colles[0]["label"] == "Vitesse"
    assert not [k for x in colles for k in ("on", "choices", "default", "type") if k in x], colles
    page.keyboard.press("Control+c")
    ouvre_la_vue(page, "Pupitre")
    page.locator(".vd-page").click(position={"x": 400, "y": 420})
    page.keyboard.press("Control+v")
    colles = quand(page, lambda e: len(e["modele"]["items"]) == 7)["modele"]["items"][-2:]
    assert [x["kind"] for x in colles] == ["slider", "select"] and len(colles[1]["choices"]) == 3 and not [k for x in colles for k in ("var", "role") if k in x], colles
    expect(page.locator(".vd-sheet .vue-item.selected")).to_have_count(2)
    assert not page.evaluate(MOTS, "#inspector")


def test_un_element_a_soi(atelier):
    """« Mes éléments » dans l'IHM d'un projet textuel. Posé, un élément n'a rien à lier : chacune de ses pièces porte sa valeur, que le code
    lit par sa constante, et lui-même a la sienne. Un autre nom, et les constantes de ses pièces suivent dans les sources. Il est à jour ;
    quand son modèle change, sa fiche le dit, et « Mettre à jour » en reprend le dessin sans toucher à ce que ses pièces valent ici. Ce qu'on
    choisit là se garde comme élément : une valeur par pièce, sans ses fonctions."""
    srv, page = atelier
    code = os.path.join(srv.workspace, "Pupitre", "code")
    with open(os.path.join(code, "motor.c"), "a", encoding="utf-8") as f:
        f.write("\nvoid valve(int is_open);\nvoid valve(int is_open)\n{\n    ui_set(UI_VANNE1_VOYANT, is_open);\n    ui_set(UI_VANNE1_OUVERTURE, half());\n}\n")
    range_dans(srv, VANNE)
    ouvre_la_vue(page, "Pupitre")
    tuile(page, "Vanne").click()
    e = quand(page, lambda e: "UI_VANNE1_VOYANT" in json.dumps(e["ui"]))
    posees = {it["id"]: it for it in e["modele"]["items"] if it["id"].startswith("vanne1")}
    assert set(posees) == {"vanne1", *("vanne1_" + p["id"] for p in VANNE["items"])} and e["erreurs"] == []
    assert not [k for it in posees.values() for k in ("var", "more") if k in it] and posees["vanne1"]["links"] == {} and posees["vanne1"]["from"]["values"] == []
    expect(fiche(page, "vi-id")).to_have_value("vanne1")
    expect(fiche(page, "vi-own-model")).to_have_text("Modèle « Vanne »")
    assert [fiche(page, cle).count() for cle in ("vi-own-values", "vi-own-create", "vi-own-stale")] == [0, 0, 0]
    expect(fiche(page, "vi-constant")).to_have_text("UI_VANNE1")
    assert not page.evaluate(MOTS, "#inspector")
    # Une pièce : sa constante, et ce qu'elle vaut au départ.
    page.mouse.click(*milieu(page, "vanne1_voyant"))
    expect(fiche(page, "vi-id")).to_have_value("vanne1_voyant")
    expect(fiche(page, "vi-constant")).to_have_text("UI_VANNE1_VOYANT")
    assert not page.evaluate(MOTS, "#inspector")
    depart = page.locator('#inspector [data-key="vi-default"]')
    depart.select_option(index=1) if depart.evaluate("(e) => e.tagName") == "SELECT" else depart.click()
    assert quand(page, lambda e: any(it["id"] == "vanne1_voyant" and it.get("default") is True for it in e["modele"]["items"]))
    # Son modèle change.
    range_dans(srv, {**VANNE, "items": [{**p, "color": "red"} if p["id"] == "voyant" else p for p in VANNE["items"]]})
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    page.locator(".vd-page").click(position={"x": 420, "y": 420})
    page.mouse.click(*milieu(page, "vanne1_corps", 25, 25))
    expect(fiche(page, "vi-id")).to_have_value("vanne1")
    expect(fiche(page, "vi-own-stale")).to_have_text("Il a changé")
    fiche(page, "vi-own-refresh").click()
    expect(fiche(page, "vi-own-stale")).to_have_count(0)
    voyant = element(page, "vanne1_voyant")
    assert (voyant["color"], voyant["default"]) == ("red", True), voyant
    # Son nom, et celui de ses pièces.
    regle(page, "vi-id", "valve")
    expect(page.locator(".toast", has_text="5 constantes changent de nom : « motor.c » suit, à enregistrer avec l'IHM.")).to_have_count(1)
    motor = quand(page, lambda e: "motor.c" in e["sources"] and "UI_VANNE1" not in e["sources"]["motor.c"]["texte"])["sources"]["motor.c"]
    assert motor["modifie"] and re.findall(r"UI_VALVE\w*", motor["texte"]) == ["UI_VALVE_VOYANT", "UI_VALVE_OUVERTURE"], motor
    # Garder ce qui est là.
    choisit(page, "Speed")
    choisit_aussi(page, "Motor")
    fiche(page, "vw-own-keep").click()
    assert [boite(page).locator(f'[data-key="own-value-{k}"]').input_value() for k in (0, 1)] == ["Vitesse", "Moteur"]
    boite(page).locator('[data-key="own-name"]').fill("Régulateur")
    boite(page).get_by_role("button", name="Garder", exact=True).click()
    expect(page.locator(".toast", has_text="« Régulateur » est dans « Mes éléments ».")).to_have_count(1)
    regulateur = garde(srv, "Régulateur")
    assert [(v["name"], v["type"], v["role"]) for v in regulateur["values"]] == [("Vitesse", "f64", "control"), ("Moteur", "f64", "indicator")]
    assert not [k for it in regulateur["items"] for k in ("on", "default", "type") if k in it], regulateur["items"]
    # L'IHM s'enregistre avec les sources, et le projet se compile.
    par_le_menu(page, "m-save-all", "fichier")
    expect(page.locator(".tab .dot-dirty")).to_have_count(0)
    assert "UI_VALVE_VOYANT = " in lit(code, "ui.h") and "ui_set(UI_VALVE_VOYANT, is_open);" in lit(code, "motor.c")
    rendu, dit = cli("build", os.path.join(srv.workspace, "Pupitre"))
    assert rendu == 0 and "avertissement" not in dit, dit[-2000:]


def test_copier_un_element_a_soi(atelier):
    """Un élément à soi, copié de l'IHM d'un projet textuel dans celle d'un projet à diagrammes : il y attend ses valeurs, comme si on venait
    de l'y poser, et « Créer ses variables » les lui donne. Recopié de là dans le projet textuel, il ne nomme plus ces variables : ses pièces
    portent leurs valeurs. Des deux côtés, il est à jour."""
    srv, page = atelier
    range_dans(srv, VANNE)
    menu_de(page, projet(page, "Diagramme"), "IHM du programme")
    page.locator(".menu.sub > .menu-item", has_text="IHM du projet").click()
    expect(page.locator('.tree-row.view[data-project="Diagramme"]')).to_have_count(1)
    ouvre_la_vue(page, "Pupitre")
    tuile(page, "Vanne").click()
    expect(fiche(page, "vi-id")).to_have_value("vanne1")
    page.mouse.click(*milieu(page, "vanne1_corps", 25, 25))   # le clavier, au canevas
    page.locator(".vd-page").click(position={"x": 420, "y": 420})
    page.mouse.click(*milieu(page, "vanne1_corps", 25, 25))
    expect(fiche(page, "vi-id")).to_have_value("vanne1")
    page.keyboard.press("Control+c")
    page.locator(".vd-page").click(position={"x": 420, "y": 420})
    ouvre_la_vue(page, "Diagramme")
    page.locator(".vd-page").click(position={"x": 400, "y": 300})
    page.keyboard.press("Control+v")
    colles = quand(page, lambda e: len(e["modele"]["items"]) == 5, "Diagramme")["modele"]["items"]
    assert [v["name"] for v in colles[0]["from"]["values"]] == ["ouverte", "position"] and colles[0]["links"] == {}
    expect(fiche(page, "vi-own-create")).to_be_visible()
    assert fiche(page, "vi-own-stale").count() == 0
    fiche(page, "vi-own-create").click()
    colles = quand(page, lambda e: len(e["modele"]["items"][0]["links"]) == 2, "Diagramme")["modele"]["items"]
    assert {it["piece"] for it in colles if it.get("var")} == {"voyant", "ouverture"}
    # Et retour.
    page.locator(".vd-page").click(position={"x": 200, "y": 420})
    page.mouse.click(*milieu(page, "vanne1_corps", 25, 25))
    expect(fiche(page, "vi-id")).to_have_value("vanne1")
    page.keyboard.press("Control+c")
    ouvre_la_vue(page, "Pupitre")
    page.locator(".vd-page").click(position={"x": 200, "y": 420})
    page.keyboard.press("Control+v")
    e = quand(page, lambda e: "UI_VANNE2_VOYANT" in json.dumps(e["ui"]))
    assert e["erreurs"] == []
    poses = [it for it in e["modele"]["items"] if it["id"].startswith("vanne")]
    un, deux = ([{k: v for k, v in it.items() if k not in ("id", "in", "x", "y")} for it in poses[k:k + 5]] for k in (0, 5))
    assert un == deux and "var" not in json.dumps(deux) and deux[0]["links"] == {}
    expect(fiche(page, "vi-own-model")).to_have_text("Modèle « Vanne »")
    assert fiche(page, "vi-own-stale").count() == 0


def ses_regles(page, ident):
    return element(page, ident).get("rules")


def test_un_reglage_suit_un_element(atelier):
    """« Suit une valeur » : un réglage d'un élément suit la valeur d'un autre, que la liste nomme par son ID ; d'une liste déroulante, une
    ligne par choix. L'élément change d'ID, la liste l'ordre de ses choix : la règle suit. Recopiés ensemble, les copies se suivent. Un
    élément qui n'est plus là est « absent », et l'analyse le dit. La fiche ne parle ni de variable ni de diagramme."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    forme = palette(page, "shape")
    fiche(page, "vi-rule-add").click()
    expect(fiche(page, "vi-rule-key-0")).to_have_value("fill")
    choix = fiche(page, "vi-rule-var-0").locator("option").all_inner_texts()
    assert choix == ["(à choisir)", "Speed", "Start", "Motor", "Trace", "Mode"], choix                  # un graphe déroulant vaut son dernier point
    fiche(page, "vi-rule-var-0").select_option("Mode")
    expect(page.locator('#inspector [data-key="vi-rule-0"] .insp-rule-at')).to_have_text(["Lent", "Rapide"])
    fiche(page, "vi-rule-to-0-0").select_option("green")
    fiche(page, "vi-rule-to-0-1").select_option("red")
    fiche(page, "vi-rule-add").click()
    expect(fiche(page, "vi-rule-var-1")).to_have_value("Motor")
    fiche(page, "vi-rule-var-1").select_option("Speed")
    regles = [{"key": "fill", "var": "Mode", "map": [["v0", "green"], ["v1", "red"]]}, {"key": "angle", "var": "Speed", "map": [[0, 0], [100, 90]]}]
    assert quand(page, lambda e: next(it for it in e["modele"]["items"] if it["id"] == forme).get("rules") == regles)["erreurs"] == []
    assert not page.evaluate(MOTS, "#inspector")
    # Un choix monte d'un rang, un élément change d'ID.
    choisit(page, "Mode")
    fiche(page, "vi-choices-last").click()
    assert quand(page, lambda e: [c["title"] for c in next(it for it in e["modele"]["items"] if it["id"] == "Mode")["choices"]] == ["Rapide", "Lent"])
    assert ses_regles(page, forme)[0]["map"] == [["v1", "green"], ["v0", "red"]]
    page.locator(".vd-sheet").focus()
    page.keyboard.press("Control+z")
    assert ses_regles(page, forme)[0]["map"] == [["v0", "green"], ["v1", "red"]]
    choisit(page, "Speed")
    regle(page, "vi-id", "Velocity")
    assert ses_regles(page, forme)[1]["var"] == "Velocity"
    choisit(page, forme)
    choisit_aussi(page, "Velocity")
    page.locator(".vd-sheet").focus()
    page.keyboard.press("Control+d")
    e = quand(page, lambda e: len(e["modele"]["items"]) == 8)
    copies = e["modele"]["items"][-2:]
    assert [[r["var"] for r in it["rules"]] for it in copies if it["kind"] == "shape"] == [["Mode", next(it["id"] for it in copies if it["kind"] == "slider")]]
    page.keyboard.press("Delete")
    # Le programme : son code n'écrit que la valeur, la fenêtre fait le reste.
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text(re.compile(r"127\.0\.0\.1:\d+"), timeout=60000)
    with open(os.path.join(srv.workspace, "Pupitre", "ihm", "principale", "vue.ihm.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 17
    fenetre = page.context.browser.new_page(viewport={"width": 700, "height": 460})
    fenetre.goto(re.search(r"http://127\.0\.0\.1:\d+/\?t=\w+", page.locator("#console-out").inner_text()).group(0))
    tourne = lambda: fenetre.locator(f"#{forme}").evaluate("(e) => e.style.transform")   # noqa: E731
    course = fenetre.locator("#Velocity input").first
    course.focus()
    fenetre.keyboard.press("End")
    expect(page.locator("#console-out")).to_contain_text("speed 100")
    fenetre.wait_for_function("(id) => /90deg/.test(document.getElementById(id).style.transform)", arg=forme)
    fenetre.keyboard.press("Home")
    fenetre.wait_for_function("(id) => !/90deg/.test(document.getElementById(id).style.transform)", arg=forme)
    assert "deg" not in tourne() or "(0deg" in tourne(), tourne()
    fenetre.close()
    # L'élément qu'elle suivait n'est plus là.
    choisit(page, "Velocity")
    page.locator(".vd-sheet").focus()
    page.keyboard.press("Delete")
    choisit(page, forme)
    assert fiche(page, "vi-rule-var-1").locator("option:checked").inner_text() == "Velocity (absent)"
    e = quand(page, lambda e: any("Velocity" in m and "aucun élément n'a cet ID" in m for m in e["erreurs"]))
    assert not [m for m in e["erreurs"] if "variable" in m], e["erreurs"]


# --- F5 ----------------------------------------------------------------------------------------------------------------------------------

def test_du_dessin_au_programme(atelier):
    """Un élément renommé, puis F5 sans rien enregistrer d'autre : l'IHM, ses sources et ui.h partent ensemble, et le programme se
    compile. Dans sa page, la glissière appelle OnSpeed, qui règle le cadran et trace un point ; la fermer finit le programme."""
    srv, page = atelier
    ouvre_la_vue(page, "Pupitre")
    choisit(page, "Speed")
    fiche(page, "vi-id").fill("Velocity")
    page.keyboard.press("F5")
    expect(page.locator("#console-out")).to_contain_text(re.compile(r"127\.0\.0\.1:\d+"), timeout=60000)
    url = re.search(r"http://127\.0\.0\.1:\d+/\?t=\w+", page.locator("#console-out").inner_text()).group(0)
    code = os.path.join(srv.workspace, "Pupitre", "code")
    assert "UI_SPEED" not in lit(code, "main.c") + lit(code, "motor.c") + lit(code, "ui.h") and "UI_VELOCITY = 1," in lit(code, "ui.h")
    fenetre = page.context.browser.new_page(viewport={"width": 700, "height": 460})
    fenetre.goto(url)
    course = fenetre.locator("#Velocity input").first
    course.focus()
    fenetre.keyboard.press("End")
    expect(page.locator("#console-out")).to_contain_text("speed 100")
    expect(fenetre.locator("#Motor")).to_contain_text("100")
    fenetre.close()
    expect(page.locator("#status")).to_have_text("Programme terminé", timeout=20000)
