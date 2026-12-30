"""Ce qu'on ajoute à la main à une vue web, dans Filaire : sa feuille de style et son script (perso.css, perso.js), écrits
dans les sous-onglets « Style » et « Script » de l'onglet « Vue web » ; la page et les fichiers d'une vue écrite à la
main, dans les leurs ; et le thème de la fenêtre du programme, que la fiche de la vue choisit. Dans Chromium : l'éditeur,
où le canevas applique la feuille de style telle qu'elle est écrite sans que rien n'en sorte ni que rien ne s'y charge
d'ailleurs ; puis la fenêtre d'un programme compilé, claire, sombre, ou comme le système.

Le cœur de ces mêmes choses — /api/view/text, « theme » dans le modèle, la page que le programme sert — est dans
tests/test_vue_dessinee.py ; les langages de l'éditeur de code, dans tests/editeur.test.mjs ; le dessin de la vue, dans
tests/test_ui_vue_dessinee.py.

    python3 -m pytest tests/test_ui_vue_style.py
"""
import json
import os
import re

import pytest
from playwright.sync_api import expect

from harness import Server
from test_core import cli
from test_face_avant import boucle, projet
from test_ihm import dialogues
from test_ui import FENETRE, browser  # noqa: F401
from test_ui_vue_dessinee import ARBRE, atelier_qui_refuse, canevas, choisit, choix_de, dessine_dans, enregistre, fiche, fiche_lue, pose, regle, sur_le_disque  # noqa: F401
from test_ui_vue_web import atelier, etat_de, fenetre, ferme, sans_fenetre  # noqa: F401
from test_vue_web import POINT_PNG, vue, vue_json

# Une vue dessinée : la boucle de test_face_avant, quatre éléments dont un graphe.
VUE = {"format": 2, "window": {"w": 640, "h": 480}, "items": [
    {"id": "titre", "kind": "label", "x": 40, "y": 10, "text": "Banc"},
    {"id": "gain", "kind": "field", "var": "gain", "x": 40, "y": 60},
    {"id": "tours", "kind": "field", "var": "tours", "x": 300, "y": 60},
    {"id": "courbe", "kind": "chart", "var": "tours", "x": 40, "y": 140, "w": 300, "h": 200},
]}
# Sa feuille de style nomme un élément, et écrit aussi des règles qui, si elles sortaient du canevas, se verraient sur
# l'éditeur : son fond, ses boutons.
STYLE = "#titre .fd-text { color: rgb(0, 0, 255); }\nbody { color: rgb(1, 2, 3); }\nbutton, .tb, .vd-bar { outline: 5px solid rgb(9, 9, 9); }\n"
SCRIPT = "filaire.ecouter('tours', (v) => { document.title = v; });\n"


def sous_onglets(page):
    """Les sous-onglets de l'onglet « Vue web », lus en une fois : leurs noms, celui qui est montré, ceux qui portent le point
    de ce qui n'est pas enregistré."""
    return page.evaluate("""() => { const l = [...document.querySelectorAll('.vd-tabs .tb')]; const nom = (b) => b.textContent.trim();
        return { noms: l.map(nom), montre: l.filter((b) => b.classList.contains('on')).map(nom).join(), modifies: l.filter((b) => b.querySelector('.dot-dirty')).map(nom) }; }""")


def montre(page, nom):
    """Passe au sous-onglet de ce nom, et attend qu'il soit montré : le dessin, ou la zone d'un texte."""
    page.locator(".vd-tabs .tb", has_text=re.compile(f"^{re.escape(nom)}$")).click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text(nom)
    if nom in ("Dessin", "Vue"):
        expect(page.locator(".vd-code")).to_be_hidden()
    else:
        expect(zone(page)).to_be_visible()


def zone(page):
    """La zone où s'écrit le texte montré."""
    return page.locator('.vd-code [data-key="vd-text"]')


def ecrit(page, texte):
    """Remplace le texte montré, comme on le ferait en le collant."""
    zone(page).fill(texte)
    expect(zone(page)).to_have_value(texte)


def fichier(d, nom):
    """Un fichier du dossier de la vue, tel qu'il est sur le disque ; None s'il n'y est pas."""
    chemin = os.path.join(d, "ihm", "principale", *nom.split("/"))
    if not os.path.exists(chemin):
        return None
    with open(chemin, encoding="utf-8", newline="") as f:
        return f.read()


def volet(page):
    """Ce que le volet d'un texte dit de lui, lu en une fois : son chemin, ce que dit son « ? », ce qui s'écrit à côté, ses lignes
    numérotées, ce que l'éditeur y a vu, et s'il est coloré."""
    return page.evaluate("""() => { const v = document.querySelector('.vd-code'); return {
        chemin: v.querySelector('.fp-head h1')?.textContent ?? '', note: v.querySelector('.fp-head .ask')?.title ?? '', dit: v.querySelector('[data-key="vd-text-kind"]')?.textContent ?? '',
        lignes: (v.querySelector('.fp-gutter')?.textContent ?? '').trim().split('\\n').length,
        vus: [...v.querySelectorAll('.vd-problems li:not([hidden])')].map((li) => li.textContent),
        colore: v.querySelectorAll('.cf-hl [class^="tk-"]').length > 0 }; }""")


# --- dans l'éditeur : la feuille de style et le script d'une vue dessinée ---------------------------------------------------

def test_la_feuille_de_style_et_le_script_s_ecrivent_dans_l_onglet(atelier):  # noqa: F811
    """Une vue dessinée a ses sous-onglets : « Dessin », « Style » (perso.css), « Script » (perso.js), et « Aperçu », qui la
    joue (tests/test_ui_vue_apercu.py). Le canevas applique la feuille de style du dossier — et elle seule y entre : une
    règle écrite pour « body » ou pour « button » ne touche pas l'éditeur. Un texte s'écrit dans l'éditeur de code,
    coloré, ses lignes numérotées ; la palette, le canevas et les commandes du dessin lui laissent la place, et
    « Annuler », dans la barre d'outils, ne vaut que pour le dessin.
    Ce qu'on écrit marque son sous-onglet et l'onglet, et le canevas l'applique avant qu'il soit enregistré. Ctrl+S, ou
    « Enregistrer », écrit d'un coup le modèle et les textes modifiés, et rien d'autre. Le menu « Affichage » mène aussi
    aux sous-onglets."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE, {"perso.css": STYLE, "perso.js": SCRIPT})
    assert sous_onglets(page) == {"noms": ["Dessin", "Style", "Script", "Aperçu"], "montre": "Dessin", "modifies": []}
    # Le canevas a la feuille de style du dossier ; l'éditeur, non.
    expect(pose(page, "titre").locator(".fd-text")).to_have_css("color", "rgb(0, 0, 255)")
    lu = page.evaluate("""() => { const arbre = %s; const c = (e, p) => getComputedStyle(e)[p]; return {
        canevas: c(arbre.querySelector('body'), 'color'), editeur: c(document.body, 'color'),
        boutons: [...document.querySelectorAll('button, .tb, .vd-bar')].filter((e) => c(e, 'outlineColor') === 'rgb(9, 9, 9)').length }; }""" % ARBRE)
    assert lu["canevas"] == "rgb(1, 2, 3)" and lu["editeur"] != "rgb(1, 2, 3)" and lu["boutons"] == 0, lu
    # « Style » : le texte du fichier, dans l'éditeur de code.
    montre(page, "Style")
    expect(zone(page)).to_have_value(STYLE)
    assert volet(page) == {"chemin": "ihm/principale/perso.css", "dit": "", "lignes": 4, "vus": [], "colore": True,
                           "note": "La page charge cette feuille une fois ses éléments dessinés. Le canevas l'applique dès qu'elle est écrite."}
    expect(page.locator(".vd-code .cf-hl .tk-macro").first).to_have_text("#titre")
    assert page.locator("#palette-panel").is_hidden() and page.locator(".vd-scroll").is_hidden()
    assert page.locator(".vd-bar [data-key]").evaluate_all("(l) => l.map((e) => e.dataset.key)") == ["vd-tab", "vd-tab", "vd-tab", "vd-tab", "vd-folder"]
    # Écrire : le sous-onglet et l'onglet le disent ; rien n'est encore sur le disque.
    plus = STYLE + "#gain { outline: 3px solid rgb(255, 0, 0); }\n"
    ecrit(page, plus)
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    assert sous_onglets(page)["modifies"] == ["Style"] and fichier(d, "perso.css") == STYLE and volet(page)["lignes"] == 5
    expect(page.locator("#btn-save")).to_be_enabled()
    # Le canevas l'applique déjà.
    montre(page, "Dessin")
    expect(pose(page, "gain")).to_have_css("outline-color", "rgb(255, 0, 0)")
    assert page.locator(".vd-side").is_visible() and sous_onglets(page)["modifies"] == ["Style"]
    # Ctrl+S l'écrit ; le modèle, qui n'a pas changé, n'est pas récrit.
    avant = os.stat(os.path.join(d, "ihm", "principale", "vue.ihm.json")).st_mtime_ns
    enregistre(page)
    assert fichier(d, "perso.css") == plus and sous_onglets(page)["modifies"] == [] and sur_le_disque(d) == VUE
    assert os.stat(os.path.join(d, "ihm", "principale", "vue.ihm.json")).st_mtime_ns == avant
    # « Script », par le menu « Affichage » : il liste les sous-onglets de la vue, et coche celui qui est montré.
    page.locator('.menu-top[data-menu="affichage"]').click()
    expect(page.locator(".menu.bar")).to_be_visible()
    assert page.locator('.menu.bar [data-key^="m-view-pane-"]').evaluate_all("(l) => l.map((e) => [e.textContent.trim(), e.getAttribute('aria-checked')])") == [
        ["Dessin", "true"], ["Style", "false"], ["Script", "false"], ["Aperçu", "false"]]
    page.locator('.menu.bar [data-key="m-view-pane-2"]').click()
    expect(page.locator(".menu")).to_have_count(0)
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Script")
    expect(zone(page)).to_have_value(SCRIPT)
    expect(zone(page)).to_be_focused()
    assert volet(page)["chemin"] == "ihm/principale/perso.js" and volet(page)["colore"]
    assert volet(page)["note"] == "La page charge ce script après sa feuille de style. Il ne tourne pas dans l'éditeur : « Exécuter » (F5) le montre à l'œuvre."
    suite = SCRIPT + "filaire.ecrire('gain', 2);\n"
    ecrit(page, suite)
    expect(page.locator(".vd-tabs .dot-dirty")).to_have_count(1)
    assert sous_onglets(page)["modifies"] == ["Script"]
    page.locator("#btn-save").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert fichier(d, "perso.js") == suite and fichier(d, "perso.css") == plus
    # Le dessin et un texte modifiés ensemble : un seul enregistrement écrit les deux.
    montre(page, "Dessin")
    choisit(page, "gain")
    page.keyboard.press("ArrowRight")
    expect(pose(page, "gain")).to_have_css("left", "50px")
    montre(page, "Style")
    ecrit(page, STYLE)
    expect(page.locator(".vd-tabs .dot-dirty")).to_have_count(2)
    assert sous_onglets(page)["modifies"] == ["Dessin", "Style"]
    # Dans un texte, « Annuler » de la barre d'outils ne défait pas le dessin : il est grisé, et Ctrl+Z défait la frappe.
    expect(page.locator("#btn-undo")).to_be_disabled()
    zone(page).click()
    page.keyboard.press("Control+End")
    page.keyboard.type("/* fin */")
    expect(zone(page)).to_have_value(STYLE + "/* fin */")
    page.keyboard.press("Control+z")
    expect(zone(page)).not_to_have_value(STYLE + "/* fin */")
    ecrit(page, STYLE)
    montre(page, "Dessin")
    expect(page.locator("#btn-undo")).to_be_enabled()
    assert canevas(page)["places"]["gain"][0] == 50
    enregistre(page)
    assert fichier(d, "perso.css") == STYLE and sur_le_disque(d)["items"][1]["x"] == 50 and sous_onglets(page)["modifies"] == []


def test_une_feuille_de_style_qui_n_existe_pas_encore(atelier):  # noqa: F811
    """Une vue sans perso.css ni perso.js a quand même ses sous-onglets : le texte est vide, la zone dit quoi y écrire, et
    « Pas encore créé » s'écrit à côté de son chemin. Y passer ne crée rien, et ne modifie rien. Écrire puis
    enregistrer crée le fichier : la fiche de la vue le compte, et le programme le charge (vue.json le nomme)."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    dossier = os.path.join(d, "ihm", "principale")
    assert sous_onglets(page)["noms"] == ["Dessin", "Style", "Script", "Aperçu"]
    assert fiche_lue(page, "vw-files") == ["ihm/principale ne contient que le modèle de la vue, vue.ihm.json."]
    montre(page, "Style")
    expect(zone(page)).to_have_value("")
    assert volet(page)["note"].startswith("L'enregistrer crée le fichier, dans le dossier de la vue. La page charge cette feuille") and volet(page)["dit"] == "Pas encore créé"
    assert "#titre { color: var(--err); }" in zone(page).get_attribute("placeholder")
    montre(page, "Script")
    expect(zone(page)).to_have_value("")
    assert volet(page)["note"].startswith("L'enregistrer crée le fichier, dans le dossier de la vue. La page charge ce script") and volet(page)["dit"] == "Pas encore créé"
    assert "filaire.ecouter('nom', (valeur) => { … });" in zone(page).get_attribute("placeholder")
    montre(page, "Dessin")
    assert os.listdir(dossier) == ["vue.ihm.json"] and not canevas(page)["modifie"] and sous_onglets(page)["modifies"] == []
    expect(page.locator("#btn-save")).to_be_disabled()
    # Écrire, enregistrer : le fichier est créé, et rien ne dit plus qu'il manque.
    montre(page, "Style")
    regle_ = "#gain .fe-box { color: rgb(0, 128, 0); }\n"
    ecrit(page, regle_)
    enregistre(page)
    assert fichier(d, "perso.css") == regle_ and sorted(os.listdir(dossier)) == ["perso.css", "vue.ihm.json"]
    expect(page.locator('.vd-code [data-key="vd-text-kind"]')).to_have_text("")
    assert volet(page)["note"] == "La page charge cette feuille une fois ses éléments dessinés. Le canevas l'applique dès qu'elle est écrite."
    # Le canevas l'applique, la fiche compte le fichier, et le programme le chargera.
    montre(page, "Dessin")
    expect(pose(page, "gain").locator(".fe-box")).to_have_css("color", "rgb(0, 128, 0)")
    expect(fiche(page, "vw-files")).to_have_text("ihm/principale : vue.ihm.json, perso.css.")
    assert cli("gen", d)[0] == 0 and vue_json(d)["own"] == ["perso.css"]


def test_un_texte_change_ailleurs(atelier_qui_refuse):  # noqa: F811
    """Un texte de la vue changé par un autre programme. Sans modification en cours, l'onglet le relit au retour dans la
    fenêtre, et le canevas suit ; supprimé, il redevient un fichier à créer. Modifié ici aussi, rien n'est relu, et
    l'enregistrer demande avant d'écraser : annuler ne perd rien, ni ici ni sur le disque ; « Écraser » écrit ce que
    l'onglet montre. « Relire » reprend le fichier du disque, et demande d'abord s'il y a des modifications à perdre.
    Fermer l'onglet sur un texte modifié demande aussi."""
    srv, page = atelier_qui_refuse
    d = dessine_dans(srv, page, VUE, {"perso.css": STYLE})
    chemin = os.path.join(d, "ihm", "principale", "perso.css")
    boite = page.locator(".dialog")

    def ailleurs(texte, retour=True):
        """Un autre programme écrit le fichier, ou le supprime ; puis on revient dans la fenêtre de l'éditeur."""
        if texte is None:
            os.remove(chemin)
        else:
            with open(chemin, "w", encoding="utf-8", newline="") as f:
                f.write(texte)
        if retour:
            page.evaluate("() => window.dispatchEvent(new Event('focus'))")

    # Pas modifié ici : relu, sans rien demander ; le canevas suit.
    montre(page, "Style")
    expect(zone(page)).to_have_value(STYLE)
    vert = "#titre .fd-text { color: rgb(0, 128, 0); }\n"
    ailleurs(vert)
    expect(zone(page)).to_have_value(vert)
    assert sous_onglets(page)["modifies"] == [] and volet(page)["lignes"] == 2
    montre(page, "Dessin")
    expect(pose(page, "titre").locator(".fd-text")).to_have_css("color", "rgb(0, 128, 0)")
    ailleurs("#titre .fd-text { color: rgb(128, 0, 0); }\n")                      # relu aussi quand c'est le dessin qu'on regarde
    expect(pose(page, "titre").locator(".fd-text")).to_have_css("color", "rgb(128, 0, 0)")
    # Modifié ici, puis changé ailleurs : rien n'est relu, et enregistrer demande.
    montre(page, "Style")
    ecrit(page, "/* ici */\n")
    ailleurs("/* ailleurs */\n")
    page.keyboard.press("Control+s")
    expect(boite).to_contain_text("Écraser le fichier ?")
    expect(boite).to_contain_text("ihm/principale/perso.css a changé sur le disque depuis son ouverture : un autre programme l'a modifié.")
    assert boite.locator("button").all_inner_texts() == ["Annuler", "Écraser"]
    boite.locator("button", has_text="Annuler").click()
    expect(boite).to_have_count(0)
    assert zone(page).input_value() == "/* ici */\n" and sous_onglets(page)["modifies"] == ["Style"] and fichier(d, "perso.css") == "/* ailleurs */\n"
    # « Relire » : on demande, puis le texte du disque revient.
    page.locator('.vd-code [data-key="vd-reload"]').click()
    expect(boite).to_contain_text("Relire le fichier ?")
    expect(boite).to_contain_text("Vos modifications non enregistrées de « perso.css » seront perdues.")
    boite.locator("button", has_text="Annuler").click()
    expect(boite).to_have_count(0)
    assert zone(page).input_value() == "/* ici */\n"
    page.locator('.vd-code [data-key="vd-reload"]').click()
    boite.locator("button", has_text="Relire").click()
    expect(zone(page)).to_have_value("/* ailleurs */\n")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    # Sans modification, « Relire » ne demande rien : le texte du disque est là.
    ailleurs("/* encore */\n", retour=False)
    page.locator('.vd-code [data-key="vd-reload"]').click()
    expect(zone(page)).to_have_value("/* encore */\n")
    assert boite.count() == 0 and sous_onglets(page)["modifies"] == []
    # Modifié ici et ailleurs : « Écraser » écrit ce que l'onglet montre.
    ecrit(page, "/* le mien */\n")
    ailleurs("/* le sien */\n")
    page.keyboard.press("Control+s")
    boite.locator("button", has_text="Écraser").click()
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(0)
    assert fichier(d, "perso.css") == "/* le mien */\n"
    # Supprimé ailleurs : c'est de nouveau un fichier à créer, et l'écrire le recrée.
    ailleurs(None)
    expect(zone(page)).to_have_value("")
    expect(page.locator('.vd-code [data-key="vd-text-kind"]')).to_have_text("Pas encore créé")
    ecrit(page, "/* de retour */\n")
    enregistre(page)
    assert fichier(d, "perso.css") == "/* de retour */\n"
    # Fermer l'onglet sur un texte modifié : on demande.
    ecrit(page, "/* pas fini */\n")
    expect(page.locator(".tab.active .dot-dirty")).to_have_count(1)
    page.locator(".tab.active .tab-close").click()
    expect(boite).to_contain_text("Fermer sans enregistrer ?")
    boite.locator("button", has_text="Annuler").click()
    expect(boite).to_have_count(0)
    assert zone(page).input_value() == "/* pas fini */\n"
    page.locator(".tab.active .tab-close").click()
    boite.locator("button", has_text="Fermer sans enregistrer").click()
    expect(page.locator('.tab[title="Compteur / Vue web"]')).to_have_count(0)
    assert fichier(d, "perso.css") == "/* de retour */\n"


def propose(page):
    """Ce que la liste de l'éditeur de code propose, lu en une fois : ses lignes, la sorte de la première, et ce qu'elle en dit."""
    expect(page.locator(".cf-complete")).to_be_visible()
    return page.evaluate("""() => { const b = document.querySelector('.cf-complete'); return [[...b.querySelectorAll('.cf-label')].map((e) => e.textContent),
        b.querySelector('.cf-item.active .cf-kind')?.textContent ?? '', b.querySelector('.cf-detail')?.textContent ?? '']; }""")


def vus(page):
    """Ce que l'éditeur a vu dans le texte montré, sous lui."""
    return page.locator(".vd-code .vd-problems li").evaluate_all("(l) => l.filter((li) => !li.closest('[hidden]')).map((li) => li.textContent)")


def test_la_liste_propose_ce_que_la_vue_a(atelier):  # noqa: F811
    """Dans « Style », la liste de l'éditeur de code propose les éléments de la vue par leur nom (« # »), les propriétés que
    le navigateur connaît et les couleurs du thème (« --… ») ; dans « Script », les fonctions de « filaire » avec leur
    aide, les variables que la vue lie — entre guillemets, là où une fonction de « filaire » en attend une — et les noms
    des éléments. Ce qui manque se lit sous le texte : une accolade, une fonction que « filaire » n'a pas, une variable
    que la vue ne lie pas. Un élément renommé dans le dessin est proposé sous son nouveau nom, et un script qui nomme
    l'ancien n'y trouve plus sa variable."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE)
    # « Style » : un élément, une propriété, une couleur du thème.
    montre(page, "Style")
    zone(page).click()
    page.keyboard.type("#")
    assert propose(page) == [["#courbe", "#gain", "#titre", "#tours"], "élément", "Graphe déroulant de « tours »"]
    page.keyboard.type("ti")
    assert propose(page) == [["#titre"], "élément", "Texte"]
    page.keyboard.press("Enter")
    expect(zone(page)).to_have_value("#titre")
    expect(page.locator(".cf-complete")).to_have_count(0)
    page.keyboard.type(" { co")
    assert propose(page)[0][:2] == ["color", "color-interpolation"] and propose(page)[1] == "propriété"
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(1)
    assert vus(page) == ["Attention : « { » sans sa « } »"]
    page.keyboard.press("Enter")
    expect(zone(page)).to_have_value("#titre { color: ")
    page.keyboard.type("var(--p")
    assert propose(page) == [["--panel", "--paper", "--plot-bg", "--plot-grid"], "thème", "le fond d'une liste, d'un en-tête"]
    page.keyboard.press("ArrowDown")
    assert propose(page)[2] == "le fond de la fenêtre"
    page.keyboard.press("Tab")
    expect(zone(page)).to_have_value("#titre { color: var(--paper")
    page.keyboard.type("); }")
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(0)
    # Le canevas applique ce qu'on vient d'écrire.
    montre(page, "Dessin")
    expect(pose(page, "titre")).to_have_css("color", "rgb(252, 253, 254)")
    # « Script » : filaire, ses fonctions et leur aide ; une variable de la vue ; un élément.
    montre(page, "Script")
    zone(page).click()
    page.keyboard.type("fil")
    assert propose(page)[0][0] == "filaire"
    page.keyboard.press("Enter")
    page.keyboard.type(".")
    assert propose(page) == [["filaire.afficher(nom)", "filaire.appuyer(nom)", "filaire.ecouter(nom, f)", "filaire.ecran", "filaire.ecrans", "filaire.ecrire(nom, valeur)",
                              "filaire.fenetre", "filaire.fenetres", "filaire.fermer(nom)", "filaire.fini", "filaire.image(nom, k)", "filaire.lire(nom)", "filaire.ouvrir(nom)", "filaire.pret", "filaire.projet",
                              "filaire.relacher(nom)", "filaire.suivre(nom, f, { points })", "filaire.tenir(nom)", "filaire.variables"], "filaire",
                             "Montre un écran de la vue, comme un clic sur son onglet ; refuse un nom qu'elle n'a pas, ou quand c'est le diagramme qui choisit l'écran."]
    page.keyboard.type("ec")
    assert propose(page)[0] == ["filaire.ecouter(nom, f)", "filaire.ecran", "filaire.ecrans", "filaire.ecrire(nom, valeur)"]
    page.keyboard.press("Enter")
    expect(zone(page)).to_have_value("filaire.ecouter()")
    expect(page.locator(".cf-sig .cf-sig-call")).to_have_text("filaire.ecouter(nom, f)")
    page.keyboard.type("'")
    assert propose(page) == [["arrêter", "gain", "pas", "produit", "total", "tours"], "variable", "commande, booléen"]
    page.keyboard.type("to")
    assert propose(page)[0] == ["total", "tours"]
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(zone(page)).to_have_value("filaire.ecouter('tours')")                              # la chaîne est fermée, la parenthèse est restée
    page.keyboard.type(", (v) => { document.getElementById('")
    assert propose(page) == [["courbe", "gain", "titre", "tours"], "élément", "Graphe déroulant de « tours »"]
    page.keyboard.type("g")
    page.keyboard.press("Enter")
    page.keyboard.type(").title = v; }")
    expect(zone(page)).to_have_value("filaire.ecouter('tours', (v) => { document.getElementById('gain').title = v; })")
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(0)
    # Ce qui manque : une fonction que « filaire » n'a pas, une variable que la vue ne lie pas, une accolade.
    page.keyboard.press("Control+End")
    page.keyboard.type(";\nfilaire.lir('gain'); filaire.lire('absente'); filaire.lire('seuil'); if (x) {")
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(4)
    assert vus(page) == ["Faute : « { » sans sa « } »", "Attention : filaire.lir n'existe pas : vouliez-vous dire filaire.lire ?",
                         "Attention : la vue ne lie pas de variable « absente »", "Attention : la vue ne lie pas de variable « seuil »"]
    # Un élément renommé dans le dessin : la liste le propose sous son nouveau nom.
    montre(page, "Dessin")
    choisit(page, "gain")
    regle(page, "vi-id", "consigne")
    expect(fiche(page, "vi-id")).to_have_value("consigne")
    montre(page, "Style")
    zone(page).click()
    page.keyboard.press("Control+End")
    page.keyboard.type("\n#")
    assert propose(page)[0] == ["#consigne", "#courbe", "#titre", "#tours"]
    page.keyboard.press("Escape")
    expect(page.locator(".cf-complete")).to_have_count(0)
    # Une variable locale que la vue se met à lier : le script qui la nomme n'a plus de reproche.
    montre(page, "Dessin")
    page.locator('.vd-pal[data-var="seuil"]').click()
    expect(fiche(page, "vi-var")).to_have_value("seuil")
    montre(page, "Script")
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(3)
    assert "Attention : la vue ne lie pas de variable « seuil »" not in vus(page)
    assert d and not page.locator(".cf-complete").count()


# --- dans l'éditeur : la page et les fichiers d'une vue écrite à la main ----------------------------------------------------

PAGE = """<!doctype html>
<html lang="fr">
<head><meta charset="utf-8"><title>Banc</title><link rel="stylesheet" href="banc.css"><script src="filaire.js"></script></head>
<body><p id="p">vue</p><script src="banc.js"></script></body>
</html>
"""
BANC_CSS = "#p { color: #06c; }\n"
BANC_JS = "filaire.ecouter('tours', (v) => { document.getElementById('p').textContent = v; });\n"
A_LA_MAIN = {"format": 1, "page": "index.html", "window": {"w": 640, "h": 480}}


def test_la_page_et_les_fichiers_d_une_vue_ecrite_a_la_main(atelier):  # noqa: F811
    """Une vue écrite à la main a ses sous-onglets : « Vue », la note qui dit ce qu'elle est ; « Page », le fichier que le
    programme ouvre ; puis les autres textes de son dossier — feuilles de style, scripts, données —, pas ses images ; et
    « Aperçu », au bout. Chacun s'écrit dans l'éditeur de code, dans son langage : une page fautive le dit, un script qui
    nomme une variable que la vue ne lie pas aussi. Enregistrer écrit les fichiers modifiés. Un fichier ajouté au dossier
    a son sous-onglet au retour dans la fenêtre ; passer au dessin donne ceux d'une vue dessinée."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, A_LA_MAIN, {"index.html": PAGE, "banc.css": BANC_CSS, "banc.js": BANC_JS, "donnees.json": '{"pas": 5}\n', "logo.png": POINT_PNG,
                                            "notes.txt": "à faire\n"})
    assert sous_onglets(page) == {"noms": ["Vue", "Page", "banc.css", "banc.js", "donnees.json", "Aperçu"], "montre": "Vue", "modifies": []}
    expect(page.locator(".vd-hand")).to_be_visible()
    # La page, colorée comme une page : ses balises, ses attributs. La note de la vue y mène.
    page.locator('.vd-hand [data-key="vd-write-page"]').click()
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Page")
    expect(zone(page)).to_have_value(PAGE)
    expect(zone(page)).to_be_focused()
    assert volet(page) == {"chemin": "ihm/principale/index.html", "note": "La page que le programme ouvre dans sa fenêtre.", "dit": "", "lignes": 6, "vus": [], "colore": True}
    assert page.locator(".vd-code .cf-hl .tk-keyword").evaluate_all("(l) => l.slice(0, 4).map((e) => e.textContent)") == ["html", "head", "meta", "title"]
    assert page.locator(".vd-hand").is_hidden() and page.locator("#palette-panel").is_hidden()
    # Une balise qui ne se ferme pas se dit ; corrigée, plus rien.
    fautive = PAGE.replace('<p id="p">vue</p>', '<p id="p">vue</p><p id="q"')
    ecrit(page, fautive)
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(1)
    assert vus(page) == ["Attention : balise « <p » sans son « > »"]
    corrigee = PAGE.replace('<p id="p">vue</p>', '<p id="p">vue</p><p id="q">ici</p>')
    ecrit(page, corrigee)
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(0)
    assert sous_onglets(page)["modifies"] == ["Page"] and fichier(d, "index.html") == PAGE
    # Sa feuille de style, son script : un fichier du dossier chacun.
    montre(page, "banc.css")
    expect(zone(page)).to_have_value(BANC_CSS)
    assert volet(page)["chemin"] == "ihm/principale/banc.css" and volet(page)["note"] == "Un fichier du dossier de la vue, que le programme sert à sa page."
    ecrit(page, BANC_CSS + "#q { color: #c00; }\n")
    montre(page, "banc.js")
    expect(zone(page)).to_have_value(BANC_JS)
    ecrit(page, BANC_JS + "filaire.lire('absente');\n")
    expect(page.locator(".vd-code .vd-problems li")).to_have_count(1)
    assert vus(page) == ["Attention : la vue ne lie pas de variable « absente »"]
    assert sous_onglets(page)["modifies"] == ["Page", "banc.css", "banc.js"]
    montre(page, "donnees.json")
    expect(zone(page)).to_have_value('{"pas": 5}\n')
    # Un enregistrement écrit les trois ; le modèle et les autres fichiers n'ont pas bougé.
    enregistre(page)
    assert (fichier(d, "index.html"), fichier(d, "banc.css"), fichier(d, "banc.js")) == (corrigee, BANC_CSS + "#q { color: #c00; }\n", BANC_JS + "filaire.lire('absente');\n")
    assert sous_onglets(page)["modifies"] == [] and sur_le_disque(d) == A_LA_MAIN and fichier(d, "donnees.json") == '{"pas": 5}\n' and fichier(d, "notes.txt") == "à faire\n"
    # Un fichier de plus dans le dossier : son sous-onglet, au retour dans la fenêtre.
    with open(os.path.join(d, "ihm", "principale", "autre.css"), "w", encoding="utf-8") as f:
        f.write("p { margin: 0; }\n")
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    expect(page.locator(".vd-tabs .tb")).to_have_count(7)
    assert sous_onglets(page)["noms"] == ["Vue", "Page", "autre.css", "banc.css", "banc.js", "donnees.json", "Aperçu"] and sous_onglets(page)["montre"] == "donnees.json"
    # Passer au dessin : les sous-onglets d'une vue dessinée, et le dessin devant.
    montre(page, "Vue")
    regle(page, "vw-mode", "")
    expect(page.locator(".vd-tabs .tb.on")).to_have_text("Dessin")
    assert sous_onglets(page)["noms"] == ["Dessin", "Style", "Script", "Aperçu"] and page.locator(".vd-stage").is_visible()


# --- dans l'éditeur : le thème de la vue -------------------------------------------------------------------------------------

# La feuille de style d'une vue règle les couleurs de chaque thème par ses variables : sous « :root » celles du thème clair,
# sous « :root[data-theme="dark"] » celles du sombre.
COULEURS = (':root { --paper: rgb(250, 240, 230); --plot-bg: rgb(200, 210, 220); }\n'
            ':root[data-theme="dark"] { --paper: rgb(10, 20, 30); --plot-bg: rgb(1, 2, 3); }\n')
# Le fond d'un graphe, lu sur son canevas : trois pixels à l'intérieur du coin de son tracé.
FOND_DU_GRAPHE = """(g) => { const c = g.querySelector('canvas'); if (!c || !g.dataset.plot) return '';
    const [gauche, haut] = g.dataset.plot.split(',').map(Number); const k = c.width / c.clientWidth;
    const d = c.getContext('2d').getImageData(Math.round((gauche + 3) * k), Math.round((haut + 3) * k), 1, 1).data; return `rgb(${d[0]}, ${d[1]}, ${d[2]})`; }"""


def aspect(page):
    """L'aspect du canevas et celui de l'éditeur, lus en une fois : le thème de chacun, son fond, son encre."""
    return page.evaluate("""() => { const arbre = %s; const racine = arbre.querySelector('.filaire-racine'); const corps = arbre.querySelector('body');
        const style = (e) => [getComputedStyle(e).backgroundColor, getComputedStyle(e).color];
        return { vue: [racine.getAttribute('data-theme'), ...style(corps), getComputedStyle(racine).colorScheme],
                 editeur: [document.documentElement.getAttribute('data-theme'), ...style(document.body)] }; }""" % ARBRE)


def fond_du_graphe(page, attendu):
    """Attend que le graphe du canevas soit dessiné sur ce fond : il se redessine à l'image suivante."""
    page.wait_for_function("([lire, attendu]) => { const g = %s.querySelector('#courbe .fg'); return !!g && (0, eval)(lire)(g) === attendu; }" % ARBRE, arg=[FOND_DU_GRAPHE, attendu])


CLAIR, SOMBRE = ["rgb(238, 241, 244)", "rgb(24, 34, 46)"], ["rgb(28, 34, 41)", "rgb(230, 234, 239)"]   # le fond et l'encre de l'éditeur, dans ses deux thèmes


def test_le_canevas_a_le_theme_de_la_vue(atelier):  # noqa: F811
    """« Thème », dans la fiche de la vue : clair, sombre, ou comme le système. Le canevas montre la fenêtre du programme
    dans ce thème — son fond, son encre, ses graphes — quel que soit celui de l'éditeur : une vue sombre dans un éditeur
    clair, une vue claire dans un éditeur sombre. « Comme le système » suit le réglage de la machine. La feuille de style
    de la vue change les couleurs de chaque thème par ses variables. Le modèle enregistré garde le thème, et n'en dit rien
    quand il est clair."""
    srv, page, _ = atelier
    d = dessine_dans(srv, page, VUE, {"perso.css": COULEURS})
    assert choix_de(page, "vw-theme") == ["Clair", "Sombre", "Comme le système"] and fiche_lue(page, "vw-theme") == [""]
    assert aspect(page) == {"vue": [None, "rgb(250, 240, 230)", "rgb(24, 34, 46)", "light"], "editeur": ["light", *CLAIR]}
    fond_du_graphe(page, "rgb(200, 210, 220)")
    # Une vue sombre, dans un éditeur clair.
    regle(page, "vw-theme", "dark")
    expect(page.locator(".vd-page .filaire-racine")).to_have_attribute("data-theme", "dark")
    assert aspect(page) == {"vue": ["dark", "rgb(10, 20, 30)", "rgb(230, 234, 239)", "dark"], "editeur": ["light", *CLAIR]}
    fond_du_graphe(page, "rgb(1, 2, 3)")
    assert canevas(page)["modifie"] and list(canevas(page)["places"]) == ["titre", "gain", "tours", "courbe"]
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"w": 640, "h": 480, "theme": "dark"}
    # L'éditeur passe au sombre : le canevas n'en change pas. Puis la vue redevient claire, dans cet éditeur sombre.
    page.locator("#sb-theme").click()
    expect(page.locator(":root")).to_have_attribute("data-theme", "dark")
    assert aspect(page) == {"vue": ["dark", "rgb(10, 20, 30)", "rgb(230, 234, 239)", "dark"], "editeur": ["dark", *SOMBRE]}
    regle(page, "vw-theme", "")
    expect(page.locator(".vd-page .filaire-racine")).not_to_have_attribute("data-theme", "dark")
    assert aspect(page) == {"vue": [None, "rgb(250, 240, 230)", "rgb(24, 34, 46)", "light"], "editeur": ["dark", *SOMBRE]}
    fond_du_graphe(page, "rgb(200, 210, 220)")
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"w": 640, "h": 480}
    # Comme le système : celui de cette machine, et il suit quand elle change.
    regle(page, "vw-theme", "system")
    expect(fiche(page, "vw-theme")).to_have_value("system")
    assert aspect(page)["vue"][0] is None
    page.emulate_media(color_scheme="dark")
    expect(page.locator(".vd-page .filaire-racine")).to_have_attribute("data-theme", "dark")
    fond_du_graphe(page, "rgb(1, 2, 3)")
    assert aspect(page) == {"vue": ["dark", "rgb(10, 20, 30)", "rgb(230, 234, 239)", "dark"], "editeur": ["dark", *SOMBRE]}   # l'éditeur, lui, a son réglage
    page.emulate_media(color_scheme="light")
    expect(page.locator(".vd-page .filaire-racine")).not_to_have_attribute("data-theme", "dark")
    fond_du_graphe(page, "rgb(200, 210, 220)")
    enregistre(page)
    assert sur_le_disque(d)["window"] == {"w": 640, "h": 480, "theme": "system"}
    # Une vue écrite à la main a aussi son thème : sa page le reçoit de filaire.js.
    regle(page, "vw-mode", "hand")
    expect(page.locator(".vd-hand")).to_be_visible()
    expect(fiche(page, "vw-theme")).to_have_value("system")
    assert 'data-theme="dark"' in fiche(page, "vw-theme").get_attribute("title")                # ce que la fiche en dit, au survol


# --- dans l'éditeur : rien ne se charge d'ailleurs, rien ne s'exécute, rien ne sort du canevas -------------------------------

# Une feuille de style qui voudrait tout charger d'ailleurs — chaque adresse y porte le mot « ailleurs » — et atteindre
# l'hôte du canevas, qui est à l'éditeur ; et une seule image du dossier de la vue.
HOSTILE = r"""@import "http://ailleurs.invalid/i.css";
@import url(ailleurs-i.css) screen;
@font-face { font-family: Ailleurs; src: url(http://ailleurs.invalid/f.woff2); }
@property --prise { syntax: "<image>"; inherits: false; initial-value: image-set("http://ailleurs.invalid/p.png" 1x); }
#titre { background-image: url(http://ailleurs.invalid/a.png); cursor: url(//ailleurs.invalid/c.cur), auto; color: rgb(0, 0, 255); }
#titre .fd-text { background-image: u\72l(http://ailleurs.invalid/b.png); border-image: url( "ailleurs.png" ) 3; filter: url(/ailleurs/f.svg#f); }
#gain { --mot: "ailleurs-mot.png"; --loin: url(http://ailleurs.invalid/v.png); list-style-image: image-set(var(--mot) 1x); background-image: var(--loin); }
#gain .fe-label { background-image: image-set("http://ailleurs.invalid/e.png" 1x, "ailleurs-2.png" 2x); letter-spacing: 3px; }
#tours { background-image: url(logo.png); }
#tours .fe-label { background-image: var(--prise); }
:host { outline: 7px solid rgb(9, 9, 9) !important; position: fixed !important; }
:host(.vd-page) #titre { letter-spacing: 9px; }
@scope { :scope { outline: 7px solid rgb(8, 8, 8) !important; } }
@scope (:host) { :scope { outline: 7px solid rgb(7, 7, 7) !important; } }
@scope (#gain) { .fe-label { word-spacing: 4px; } }
"""
# Et une règle qui voudrait couvrir l'éditeur d'un élément géant.
GEANT = "#geant { position: fixed !important; inset: -3000px !important; width: auto !important; height: auto !important; z-index: 2147483647 !important; background: rgb(255, 0, 0) !important; }\n"
# Un bloc de HTML qui voudrait exécuter, charger, mener ailleurs ; et ce qu'un bloc a le droit de montrer.
BLOC = ('<p id="mot" style="color: rgb(0, 102, 204); background-image: url(http://ailleurs.invalid/h1.png); --x: url(//ailleurs.invalid/h2.png)" '
        'onclick="window.pris = \'clic\'">Bonjour <b>vous</b></p>'
        '<script>window.pris = "script"; document.title = "pris";</script>'
        '<img src="http://ailleurs.invalid/h3.png" alt="loin" onerror="window.pris = \'image\'">'
        '<img src="logo.png" alt="ici" srcset="http://ailleurs.invalid/h4.png 2x">'
        '<a href="http://ailleurs.invalid/h5" ping="http://ailleurs.invalid/h6" target="_top">lien</a>'
        '<link rel="stylesheet" href="http://ailleurs.invalid/h7.css">'
        '<style>@import "http://ailleurs.invalid/h8.css"; #mot b { color: rgb(204, 0, 0); background-image: image-set("http://ailleurs.invalid/h9.png" 1x); } '
        ':host { outline: 7px solid rgb(6, 6, 6) !important; }</style>'
        '<iframe src="http://ailleurs.invalid/h10"></iframe><object data="http://ailleurs.invalid/h11"></object><embed src="http://ailleurs.invalid/h12">'
        '<video src="http://ailleurs.invalid/h13" poster="http://ailleurs.invalid/h14" autoplay></video>'
        '<svg width="20" height="20"><image href="http://ailleurs.invalid/h15.png"/><script>window.pris = "svg"</script>'
        '<rect id="r" width="20" height="20" fill="url(http://ailleurs.invalid/h16.svg#g)" stroke="url(#trait)" onload="window.pris = \'rect\'"/>'
        '<a href="javascript:window.pris = \'lien\'"><text>x</text></a><use href="http://ailleurs.invalid/h17.svg#u"/><use href="#r"/></svg>'
        '<form action="http://ailleurs.invalid/h18"><input name="q" autofocus onfocus="window.pris = \'champ\'">'
        '<button formaction="http://ailleurs.invalid/h19">ok</button><input type="image" src="http://ailleurs.invalid/h20.png"></form>'
        '<meta http-equiv="refresh" content="0; url=http://ailleurs.invalid/h21"><base href="http://ailleurs.invalid/h22/">'
        '<x-pris onclick="window.pris = \'x\'">perso</x-pris><table background="http://ailleurs.invalid/h23.png"><tr><td>t</td></tr></table>'
        '<details open ontoggle="window.pris = \'bascule\'"><summary>d</summary></details>')
HOSTILE_VUE = {**VUE, "items": VUE["items"] + [{"id": "geant", "kind": "label", "x": 400, "y": 10, "text": "Géant"},
                                               {"id": "bloc", "kind": "html", "x": 360, "y": 140, "w": 260, "h": 300, "html": BLOC}]}


def test_le_canevas_ne_charge_rien_d_ailleurs_et_rien_n_en_sort(atelier):  # noqa: F811
    """Le canevas montre la vue habillée par sa feuille de style et ses blocs de HTML, qui peuvent venir d'un projet reçu
    d'un autre : il n'en charge rien d'ailleurs que du dossier de la vue — ni feuille importée, ni police, ni image,
    quelle que soit la façon d'écrire l'adresse —, n'exécute rien — ni script, ni gestionnaire, ni lien —, et rien n'en
    sort : ni une règle vers l'hôte du canevas, ni un élément géant par-dessus l'éditeur. Les autres déclarations de ces
    mêmes règles valent, et l'image du dossier se voit. Ce qu'on écrit dans « Style » reste tel qu'on l'a écrit."""
    srv, page, _ = atelier
    demandes = []
    page.on("request", lambda r: demandes.append(r.url))
    d = dessine_dans(srv, page, HOSTILE_VUE, {"perso.css": HOSTILE, "logo.png": POINT_PNG})
    # L'image du dossier de la vue arrive : dans la feuille, puis dans le bloc.
    expect(pose(page, "tours")).to_have_css("background-image", re.compile(r'^url\("blob:'))
    expect(pose(page, "bloc").locator('img[alt="ici"]')).to_have_js_property("naturalWidth", 1)
    vu = page.evaluate("""() => { const arbre = %s; const style = (s, ...cles) => { const c = getComputedStyle(arbre.querySelector(s)); return cles.map((k) => c.getPropertyValue(k)); };
        const hote = getComputedStyle(document.querySelector('.vd-page'));
        return {
            feuille: [...arbre.adoptedStyleSheets[2].cssRules].map((r) => r.cssText).join(' ').match(/ailleurs[\\w.-]*|@[a-z-]+|:host|:scope/g),
            titre: style('#titre', 'background-image', 'cursor', 'color', 'letter-spacing'),
            texte: style('#titre .fd-text', 'background-image', 'border-image-source', 'filter'),
            gain: style('#gain', '--mot', '--loin', 'list-style-image', 'background-image'),
            nom: style('#gain .fe-label', 'background-image', 'letter-spacing', 'word-spacing'),
            prise: style('#tours .fe-label', 'background-image', '--prise'),
            hote: [hote.outlineStyle, hote.position],
        }; }""" % ARBRE)
    assert vu == {
        # Ce qui reste de la feuille : ni règle « @ » qui charge, ni règle vers l'hôte ; une chaîne seule n'est pas une adresse.
        "feuille": ["ailleurs-mot.png", "@scope"],
        # Une déclaration qui nomme une adresse d'ailleurs est retirée, quelle que soit la façon de l'écrire — un nom
        # échappé, une chaîne d'« image-set », une variable — ; le reste de la règle vaut.
        "titre": ["none", "move", "rgb(0, 0, 255)", "normal"],                    # le pointeur du canevas, sur un élément qui se déplace
        "texte": ["none", "none", "none"],
        "gain": ['"ailleurs-mot.png"', "", "none", "none"],
        "nom": ["none", "3px", "4px"],
        "prise": ["none", ""],
        "hote": ["none", "absolute"],
    }
    # Le bloc de HTML : ce qu'il montre est là, habillé ; rien de ce qui s'exécute, se charge ou mène ailleurs.
    bloc = page.evaluate("""() => { const b = %s.querySelector('#bloc .fd-html'); const tous = [...b.querySelectorAll('*')];
        const attributs = tous.flatMap((e) => [...e.attributes].map((a) => [e.localName, a.name, a.value]));
        const style = (s, k) => getComputedStyle(b.querySelector(s)).getPropertyValue(k);
        return { noms: tous.map((e) => e.localName).join(' '), inerte: b.inert,
                 gestes: attributs.filter(([, n]) => /^on|^autofocus$|^srcset$|^ping$|^target$|action$|^background$|^poster$/.test(n)),
                 adresses: attributs.filter(([, n]) => n === 'href' || n === 'src').map(([e, n, v]) => [e, n, v.replace(/^blob:.*/, 'blob:')]),
                 loin: attributs.filter(([, n, v]) => n !== 'data-file' && /ailleurs/.test(v)),
                 mot: [style('#mot', 'color'), style('#mot', 'background-image'), style('#mot', '--x'), style('#mot b', 'color'), style('#mot b', 'background-image')],
                 rect: [b.querySelector('#r').getAttribute('fill'), b.querySelector('#r').getAttribute('stroke')],
                 feuille: b.querySelector('style').textContent.match(/ailleurs[\\w.-]*|@[a-z-]+|:host/g),
                 pris: [typeof window.pris, document.title, b.contains(%s.activeElement)] }; }""" % (ARBRE, ARBRE))
    assert bloc == {
        "noms": "p b img img a style svg rect use use form input button input x-pris table tbody tr td details summary".replace(" x-pris", ""), "inerte": True,
        "gestes": [], "adresses": [["img", "src", "blob:"], ["a", "href", "#"], ["use", "href", "#r"]], "loin": [],
        "mot": ["rgb(0, 102, 204)", "none", "", "rgb(204, 0, 0)", "none"],
        "rect": [None, "url(#trait)"], "feuille": None,
        "pris": ["undefined", "Vue web — Compteur — Filaire", False],
    }
    # Un clic sur le bloc choisit l'élément, comme partout sur le canevas : son lien, son bouton ne reçoivent rien.
    pose(page, "bloc").click(position={"x": 30, "y": 60})
    expect(fiche(page, "vi-id")).to_have_value("bloc")
    assert page.evaluate("[typeof window.pris, document.title]") == ["undefined", "Vue web — Compteur — Filaire"] and page.url == srv.url + "/"
    # Le sous-onglet « Style » montre la feuille telle qu'elle est écrite : rien n'y est retiré. On y ajoute un élément
    # géant, posé par-dessus tout : il couvre le canevas, comme il couvrirait la fenêtre du programme, et rien de l'éditeur.
    montre(page, "Style")
    expect(zone(page)).to_have_value(HOSTILE)
    assert not sous_onglets(page)["modifies"] and fichier(d, "perso.css") == HOSTILE
    ecrit(page, HOSTILE + GEANT)
    montre(page, "Dessin")
    expect(pose(page, "geant")).to_have_css("position", "fixed")
    dessus = page.evaluate("""() => { const lieu = (e) => { const l = e && e.closest('#inspector, #tabs, .vd-bar, .vd-page'); return l ? l.id || l.className : ''; };
        const milieu = (s) => { const r = document.querySelector(s).getBoundingClientRect(); return lieu(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); };
        const geant = %s.querySelector('#geant').getBoundingClientRect();
        return [milieu('.vd-bar [data-key="vd-tab-order"]'), milieu('#inspector'), milieu('#tabs'), milieu('.vd-scroll'), geant.width > 6000 && geant.height > 6000]; }""" % ARBRE)
    assert dessus == ["page-bar vd-bar", "inspector", "tabs", "vd-page", True]
    assert [u for u in demandes if "ailleurs" in u] == []


# --- dans la fenêtre du programme : le thème de la vue -----------------------------------------------------------------------

# Une vue dessinée qui suit le système, avec la feuille de style qui règle les couleurs de chaque thème.
SUIVIE = {"format": 2, "window": {"w": 500, "h": 380, "stop": "arrêter", "theme": "system"}, "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 10, "text": "Banc"},
    {"id": "tours", "kind": "field", "var": "tours", "x": 20, "y": 50, "w": 100},
    {"id": "courbe", "kind": "chart", "var": "tours", "x": 20, "y": 110, "w": 300, "h": 200},
    {"id": "arret", "kind": "button", "var": "arrêter", "x": 380, "y": 320, "w": 100, "text": "Arrêter"},
]}
# Une page écrite à la main, qui a son propre « data-theme » et note chaque fois que « filaire » dit le thème.
PAGE_A_THEME = """<!doctype html>
<html lang="fr" data-theme="perso">
<head><meta charset="utf-8"><title>Banc</title>
<script>window.themes = []; document.addEventListener('filaire-theme', () => themes.push(document.documentElement.getAttribute('data-theme')));</script>
<script src="filaire.js"></script></head>
<body><p>vue</p></body>
</html>
"""
# Ce que la première balise de la page porte quand son corps apparaît : avant que rien ne soit dessiné.
AU_DEBUT = """new MutationObserver((_, o) => { if (!document.body) return; o.disconnect();
    window.auDebut = ['data-theme-pref', 'data-theme'].map((a) => document.documentElement.getAttribute(a)); }).observe(document, { childList: true, subtree: true });"""


@pytest.fixture(scope="module")
def programmes(tmp_path_factory):
    """Les programmes de ces essais, compilés une fois : une vue dessinée qui suit le système ; une page écrite à la main,
    sombre, et la même sans thème."""
    racine = tmp_path_factory.mktemp("themes")
    projets = (
        ("Suivie", {"Main": boucle()}, SUIVIE, {"perso.css": COULEURS}),
        ("Sombre", {"Main": dialogues()}, {"page": "index.html", "window": {"theme": "dark"}}, {"index.html": PAGE_A_THEME}),
        ("Claire", {"Main": dialogues()}, {"page": "index.html"}, {"index.html": PAGE_A_THEME}),
    )
    faits = {}
    for nom, vis, modele, fichiers in projets:
        d = vue(projet(racine, vis, nom=nom), modele, fichiers)
        code, out = cli("build", d)
        assert code == 0, out[-3000:]
        faits[nom] = os.path.join(d, "build", "bin", nom)
    return faits


def fenetre_lue(page):
    """L'aspect de la fenêtre du programme, lu en une fois : le thème que porte sa première balise, son fond, son encre."""
    return page.evaluate("() => { const c = getComputedStyle(document.body); return [document.documentElement.getAttribute('data-theme'), c.backgroundColor, c.color]; }")


def test_la_fenetre_d_une_vue_dessinee_suit_le_systeme(programmes, fenetre):  # noqa: F811
    """Une vue dessinée réglée « Comme le système » : sur une machine sombre, la fenêtre du programme est sombre dès son
    premier dessin, sans éclair de clair ; ses couleurs sont celles que la feuille de style de la vue donne à ce thème,
    jusque dans le graphe, qui lit les siennes une fois la feuille chargée. Elle suit la machine quand son réglage change.
    Le bouton d'arrêt finit le diagramme, et la fenêtre fermée finit le programme."""
    i, page, _ = fenetre(programmes["Suivie"], script=AU_DEBUT, avant=lambda p: p.emulate_media(color_scheme="dark"))
    expect(page.locator(".vue-item")).to_have_count(4)
    assert page.evaluate("window.auDebut") == ["system", "dark"]
    graphe = page.locator("#courbe .fg")
    expect(graphe).to_have_js_property("isConnected", True)
    page.wait_for_function("([lire, attendu]) => (0, eval)(lire)(document.querySelector('#courbe .fg')) === attendu", arg=[FOND_DU_GRAPHE, "rgb(1, 2, 3)"])
    assert fenetre_lue(page) == ["dark", "rgb(10, 20, 30)", "rgb(230, 234, 239)"]
    assert page.evaluate("[filaire.fenetre, getComputedStyle(document.documentElement).colorScheme]") == [{"nom": "", "titre": "Suivie", "largeur": 500, "hauteur": 380}, "dark"]
    # La machine passe au clair, puis revient au sombre : la fenêtre suit, et son graphe avec elle.
    page.emulate_media(color_scheme="light")
    expect(page.locator(":root")).not_to_have_attribute("data-theme", "dark")
    page.wait_for_function("([lire, attendu]) => (0, eval)(lire)(document.querySelector('#courbe .fg')) === attendu", arg=[FOND_DU_GRAPHE, "rgb(200, 210, 220)"])
    assert fenetre_lue(page) == [None, "rgb(250, 240, 230)", "rgb(24, 34, 46)"]
    page.emulate_media(color_scheme="dark")
    expect(page.locator(":root")).to_have_attribute("data-theme", "dark")
    page.wait_for_function("([lire, attendu]) => (0, eval)(lire)(document.querySelector('#courbe .fg')) === attendu", arg=[FOND_DU_GRAPHE, "rgb(1, 2, 3)"])
    # Elle vit comme une autre : l'indicateur suit, le bouton arrête.
    expect(page.locator("#tours output")).not_to_have_text("0")
    page.locator("#arret button").click()
    expect(etat_de(page)).to_contain_text("terminé")
    ferme(page)
    assert i.sortie() == 0
    # Sur une machine claire, la même fenêtre est claire dès son premier dessin.
    i, page, _ = fenetre(programmes["Suivie"], script=AU_DEBUT, avant=lambda p: p.emulate_media(color_scheme="light"))
    expect(page.locator(".vue-item")).to_have_count(4)
    page.wait_for_function("([lire, attendu]) => (0, eval)(lire)(document.querySelector('#courbe .fg')) === attendu", arg=[FOND_DU_GRAPHE, "rgb(200, 210, 220)"])
    assert page.evaluate("window.auDebut") == ["system", None] and fenetre_lue(page) == [None, "rgb(250, 240, 230)", "rgb(24, 34, 46)"]
    page.locator("#arret button").click()
    expect(etat_de(page)).to_contain_text("terminé")
    ferme(page)
    assert i.sortie() == 0


def boite_lue(page):
    """La boîte de dialogue du programme, lue en une fois : son fond, son encre, le fond de son bouton."""
    return page.evaluate("""() => { const b = document.querySelector('dialog.filaire-boite'); const style = (e) => getComputedStyle(e);
        return [style(b).backgroundColor, style(b).color, style(b.querySelector('button')).backgroundColor]; }""")


def test_le_theme_d_une_page_ecrite_a_la_main(programmes, fenetre):  # noqa: F811
    """Une page écrite à la main reste telle qu'elle est écrite : c'est « filaire » qui lui donne le thème de la vue. Sombre :
    la première balise porte data-theme="dark", que la feuille de style de la page peut lire ; la page en est prévenue
    (« filaire-theme ») ; et les boîtes de dialogue du programme sont sombres. Sans thème, rien de cela : la balise garde
    ce que la page y a écrit, et les boîtes sont claires."""
    i, page, _ = fenetre(programmes["Sombre"])
    boite = page.locator("dialog.filaire-boite")
    expect(boite.locator("p")).to_have_text("Prêt ?")
    assert page.evaluate("[document.documentElement.getAttribute('data-theme'), window.themes]") == ["dark", ["dark"]]
    assert boite_lue(page) == ["rgb(31, 38, 45)", "rgb(230, 234, 239)", "rgb(230, 234, 239)"]
    page.keyboard.press("Enter")
    expect(boite.locator("p")).to_have_text("Continuer ?")
    boite.get_by_role("button", name="Non").click()
    expect(boite.locator("p")).to_have_text("Votre nom")
    champ = boite.locator("input")
    assert champ.evaluate("(e) => [getComputedStyle(e).backgroundColor, getComputedStyle(e).color]") == ["rgb(44, 52, 61)", "rgb(230, 234, 239)"]
    page.keyboard.press("Enter")
    expect(boite).to_have_count(0)
    assert page.evaluate("filaire.fini") == {"code": 0, "erreur": ""}
    ferme(page)
    assert i.sortie() == 0
    # La même page, sans thème : même sur une machine sombre, rien n'y touche.
    i, page, _ = fenetre(programmes["Claire"], avant=lambda p: p.emulate_media(color_scheme="dark"))
    boite = page.locator("dialog.filaire-boite")
    expect(boite.locator("p")).to_have_text("Prêt ?")
    assert page.evaluate("[document.documentElement.getAttribute('data-theme'), window.themes]") == ["perso", []]
    assert boite_lue(page)[:2] == ["rgb(255, 255, 255)", "rgb(24, 34, 46)"]
    page.keyboard.press("Enter")
    boite.get_by_role("button", name="Non").click()
    expect(boite.locator("p")).to_have_text("Votre nom")
    page.keyboard.press("Escape")
    expect(boite).to_have_count(0)
    ferme(page)
    assert i.sortie() == 0
