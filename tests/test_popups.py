"""Les blocs « Popup », dans le cœur (après la 0.62) : ce que la fiche écrit d'une entrée (« edit ») et ce qu'un fil en fait ; ce
que l'outil génère de leurs réglages, et de ceux-là seulement (« when ») ; ce que la vérification dit d'une popup vide
(« remarks ») ; l'image facultative ; ce que le catalogue refuse. Puis des programmes : une popup de chaque sorte, dans la
fenêtre d'un programme à IHM et dans la console de celui qui n'en a pas ; l'exemple DemoPopups.

La page est dans tests/test_ui_popups.py, le serveur au plus près dans tests/test_popups_transport.py, la fenêtre de bureau
dans tests/test_vue_bureau_popups.py.

    python3 -m pytest tests/test_popups.py
"""
import json
import os
import re
import shutil
import subprocess

import pytest

from harness import ROOT
from test_arrays import strict
from test_core import cli, make_project, node, wire
from test_evenements import STOP, cadre, change, structure, tourne
from test_face_avant import genere, projet
from test_ihm import OUI, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_variables import const, var, wr

EXEMPLE = os.path.join(ROOT, "examples", "DemoPopups")
with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    BLOCS = {b["id"]: b for b in json.load(_f)["blocks"]}
POPUPS = ["popup.show", "popup.check", "popup.choose", "popup.prompt", "popup.number", "popup.notify"]
BOITES = ["dialog.message", "dialog.question", "dialog.input"]


# --- des programmes que jouent aussi les essais à l'écran (tests/test_ui_popups.py) et ceux de la fenêtre de bureau
# (tests/test_vue_bureau_popups.py) -------------------------------------------------------------------------------------------

NATURES = {"info": "Information", "success": "Réussite", "warning": "Avertissement", "error": "Erreur", "question": "Question"}

# La suite : (la sorte du bloc, ses réglages, ce que ses sorties donnent à quelles variables).
SUITE = [
    ("show", dict(nature="warning", title="Banc", text="Prêt ?\nTout est branché.", count=3, a="Oui", b="Non", c="Plus tard"), {"button": "bouton"}),
    ("check", dict(title="Avant de démarrer", text="Cochez chaque point.", items=["Alimentation", "Capot fermé", "Câble"], on=[True], rule="all", a="Démarrer"), {"checked": "points", "all": "tous"}),
    ("check", dict(title="Voies", items=["voie 1", "voie 2"], rule="one"), {"checked": "voies", "all": "toutes"}),
    ("choose", dict(nature="question", title="Cycle", items=["court", "long", "aucun"]), {"rank": "rang", "choice": "cycle"}),
    ("choose", dict(title="Voie", items=["A", "B"], look="menu", needed=False), {"rank": "rang_voie", "choice": "voie"}),
    ("choose", dict(title="Et ensuite ?", items=["Continuer", "Recommencer"], look="buttons", count=1), {"rank": "suite", "ok": "suite_ok"}),
    ("prompt", dict(nature="info", text="Votre nom", needed=True, hint="Prénom", most=6), {"out": "nom"}),
    ("prompt", dict(title="Code", value="avant", look="secret"), {"out": "code", "ok": "code_ok"}),
    ("prompt", dict(title="Remarques", look="lines", value="un"), {"out": "remarques"}),
    ("number", dict(title="Tension", low=0, high=24, unit="V"), {"out": "tension"}),
    ("number", dict(nature="success", title="Consigne", value=5, low=0, high=10, look="slider", step=0.5, unit="A"), {"out": "consigne"}),
    ("number", dict(title="Rang", whole=True, value=2.4), {"out": "entier"}),
    ("show", dict(text="Elle se ferme seule.", count=0, late="none", delay=3), {"button": "seule"}),
    ("show", dict(nature="error", text="A, au bout du temps.", late="a", delay=3), {"button": "au_bout"}),
    ("show", dict(title="Une croix", count=0), {"button": "croix"}),
]
TYPES = {"button": ("i32", 0), "ok": ("bool", False), "checked": ("bool[]", []), "all": ("bool", False), "rank": ("i32", 0), "choice": ("string", ""), "out": ("string", "")}
# Ce que le VI rend, une fois répondu comme le fait « joue ».
RENDU = {"bouton": "2", "points": "[true, true, true]", "tous": "true", "voies": "[false, true]", "toutes": "false", "rang": "1", "cycle": "long", "rang_voie": "-1", "voie": "",
         "suite": "1", "suite_ok": "true", "nom": "Zoé Ma", "code": "avant", "code_ok": "false", "remarques": "un, deux\ntrois", "tension": "12.5", "consigne": "6", "entier": "7",
         "seule": "-1", "au_bout": "1", "croix": "-1"}


def suite(popups=None):
    """Le VI de la suite : ses popups de gauche à droite, chaque sortie dans une variable de sortie."""
    noeuds, fils, variables = [], [], []
    for k, (sorte, reglages, sorties) in enumerate(SUITE if popups is None else popups):
        noeuds.append(node(f"p{k}", "popup." + sorte, 40 + 420 * k, 40, **reglages))
        for j, (broche, nom) in enumerate(sorties.items()):
            typ, valeur = ("f64", 0) if (sorte, broche) == ("number", "out") else TYPES[broche]
            variables.append(var(nom, nom, typ, "out", valeur))
            noeuds.append(wr("w_" + nom, nom, 280 + 420 * k, 200 + 50 * j))
            fils.append(wire(len(fils) + 1, (f"p{k}", broche), ("w_" + nom, "in")))
    return noeuds, fils, variables


def rendu(lignes):
    """Ce que le programme a écrit en finissant : ses sorties, par leur nom (un texte de plusieurs lignes s'y écrit en plusieurs)."""
    sorties, nom = {}, None
    for ligne in lignes:
        m = re.fullmatch(r"(\w+) = (.*)", ligne)
        if m and m[1] in RENDU:
            nom = m[1]
            sorties[nom] = m[2]
        elif nom:
            sorties[nom] += "\n" + ligne
    return sorties


def avis():
    """Six notifications qui restent, dans les quatre coins ; puis « encore » en donne une de deux secondes, jusqu'à « stop »."""
    noeuds = [node(f"a{k}", "popup.notify", 40, 600 + 100 * k, seconds=0, title=f"Avis {k + 1}", text="Un texte." if k else "", nature=nature, corner=coin)
              for k, (nature, coin) in enumerate((("neutral", "tr"), ("info", "tr"), ("error", "tr"), ("success", "tl"), ("warning", "br"), ("question", "bl")))]
    cadres = [cadre([change("encore")], [node("e", "popup.notify", 200, 40, title="Encore", text="Deux secondes.", seconds=2)]),
              cadre([change("stop"), {"event": "closed"}], [const("v", "bool", True, 100, 40)], [wire(70, ("v", "out"), ("E", "t1"))])]
    return [*noeuds, {**tourne([structure(cadres)], []), "x": 400, "y": 1400}], [], [STOP, var("encore", "encore", "bool", "in", False)]


def deux_fenetres():
    """Un programme à deux fenêtres : « demande » ouvre une popup de saisie, dont le texte va dans « nom » ; « avise » donne une
    notification qui reste."""
    cadres = [cadre([change("demande")], [node("p", "popup.prompt", 100, 40, title="Nom", nature="question"), wr("w", "nom", 340, 60)], [wire(60, ("p", "out"), ("w", "in"))]),
              cadre([change("avise")], [node("a", "popup.notify", 100, 40, title="Relevé", seconds=0)]),
              cadre([change("stop"), {"event": "closed"}], [const("v", "bool", True, 100, 40)], [wire(70, ("v", "out"), ("E", "t1"))])]
    return [tourne([structure(cadres)], [])], [], [STOP, var("demande", "demande", "bool", "in", False), var("avise", "avise", "bool", "in", False), var("nom", "nom", "string", "out", ""),
                                                   var("note", "note", "string", "in", "")]


# Le contenu ne tient pas dans une petite fenêtre : un texte, des cases, des réponses, des boutons.
LONGUES = [
    ("show", dict(nature="info", title="Un titre assez long pour passer à la ligne dans une popup étroite", text="\n".join(f"Ligne {k} du compte rendu." for k in range(1, 41)), count=3,
                  a="Relancer la mesure de la voie 2", b="Garder le relevé d'hier", c="Ne rien faire pour le moment", closable=True), {"button": "un"}),
    ("check", dict(title="Points", text="Cochez.", items=[f"Point {k}" for k in range(1, 26)], on=[True] * 20, rule="one"), {"button": "deux"}),
    ("choose", dict(nature="question", title="Laquelle ?", items=[f"Réponse {k}" for k in range(1, 31)], first=20), {"rank": "trois"}),
    ("choose", dict(title="Laquelle ?", items=[f"Réponse {k}" for k in range(1, 13)], first=9, look="buttons", count=1), {"rank": "quatre"}),
]


# --- ce que ces essais lisent ---------------------------------------------------------------------------------------------------

def popup(ident, sorte, x=300, y=40, **props):
    return node(ident, "popup." + sorte, x, y, **props)


def verifie(d):
    """Ce que dit « check » : son code, et ses lignes, l'entête en moins."""
    code, out = cli("check", d)
    return code, out


def appel(d, ident, fichier="vi_Main.cpp"):
    """L'instruction qu'un nœud a donnée : ses lignes, sans leur retrait ni les « std::string(…) » qui entourent ses textes."""
    texte = genere(d, fichier)
    debut = texte.index(f"[{ident}]")
    corps = texte[texte.index("flrt::", debut):]
    lignes = [ligne.strip() for ligne in corps[:corps.index(";\n") + 1].splitlines()]
    return [re.sub(r'std::string\(("(?:[^"\\]|\\.)*")\)', r"\1", ligne) for ligne in lignes]


# --- le catalogue -------------------------------------------------------------------------------------------------------------

def test_la_famille(tmp_path):
    """Neuf blocs dans le groupe « Popup » de la famille « IHM » : les six popups, et les trois boîtes d'avant, que la famille
    Console avait. Toutes ont un titre et un texte qui s'écrivent dans leur fiche ; les popups ont une nature, neutre d'office,
    et celles qui attendent une réponse rendent « validé ? » et « bouton »."""
    assert [i for i, b in BLOCS.items() if b.get("group") == "Popup"] == POPUPS + BOITES
    natures = [["neutral", "Neutre"], ["info", "Information"], ["success", "Réussite"], ["warning", "Avertissement"], ["error", "Erreur"], ["question", "Question"]]
    for ident in POPUPS + BOITES:
        bloc = BLOCS[ident]
        assert bloc["category"] == "IHM" and bloc.get("waits", False) == (ident != "popup.notify"), ident
        entrees = {p["id"]: p for p in bloc["inputs"]}
        assert entrees["title"]["edit"] and entrees["text"]["edit"] and entrees["title"]["default"] == entrees["text"]["default"] == "", ident
        if ident in POPUPS:
            nature = next(p for p in bloc["params"] if p["id"] == "nature")
            assert nature["default"] == "neutral" and nature["choices"] == natures, ident
        if ident in POPUPS[:-1]:
            assert [(p["id"], p["type"]) for p in bloc["outputs"]][-2:] == [("ok", "bool"), ("button", "i32")], ident
    d = make_project(str(tmp_path), {"Main": ([popup("p", "show", title="Banc")], [])})
    assert verifie(d) == (0, "Projet « P » : 1 VI, aucune erreur.\n")


def bibliotheque(tmp_path, nom, *blocs):
    return make_project(str(tmp_path / nom), {"Main": ([], [])}, blocs={"perso.blocks.json": {"format": 1, "library": "perso", "blocks": list(blocs)}})


def test_ce_que_le_catalogue_refuse(tmp_path):
    """« edit », « when », « remarks » et une image « optional », dans le catalogue d'un projet : ce qui ne tient pas fait ignorer
    le bloc, avec la raison."""
    def bloc(ident, entree=None, **plus):
        entrees = [{"id": "x", "name": "x", "type": "string", "default": "", "edit": True}] if entree is None else [entree]
        return {"id": "perso." + ident, "name": ident, "category": "Essai", "inputs": entrees, "params": [{"id": "mode", "name": "mode", "type": "i32", "default": 0}],
                **({"code": ["flrt::write_line($x);"]} if "code" not in plus else {}), **plus}

    def entree(**plus):
        return {"id": "x", "name": "x", "type": "string", **plus}

    sans_edit = ("« edit » ne vaut que pour une entrée qui a une valeur d'office (« default ») — un nombre, un booléen, une chaîne, un tableau de l'un d'eux, ou null pour aucune —, "
                 "hors d'un groupe répété (« x »)")
    ligne = "une ligne de « code » est un texte, ou { \"when\": { … }, \"code\": \"…\" }"
    remarque = "« remarks » attend des { \"when\": { … }, \"text\": \"…\" }"
    fautes = {
        "oui": (bloc("oui", entree(default="", edit="oui")), "« edit » vaut true ou false (broche « x »)"),
        "sans": (bloc("sans", entree(edit=True)), sans_edit),
        "mauvais": (bloc("mauvais", entree(default=3, edit=True)), sans_edit),
        "image": (bloc("image", {"id": "x", "name": "x", "type": "image", "default": None, "edit": True}, code=["f($x);"]), sans_edit),
        "grille": (bloc("grille", {"id": "x", "name": "x", "type": "f64[][]", "default": None, "edit": True}, code=["f($x);"]), sans_edit),
        "repetee": (bloc("repetee", entree(default="", edit=True, repeat=True), code=["f($x);"]), sans_edit),
        "sortie": (bloc("sortie", outputs=[{"id": "o", "name": "o", "type": "string", "default": "", "edit": True}]), sans_edit.replace("« x »", "« o »")),
        "vide": (bloc("vide", code=[{"when": {}, "code": "f($x);"}]), ligne),
        "muette": (bloc("muette", code=[{"when": {"mode": [1]}}]), ligne),
        "inconnu": (bloc("inconnu", code=[{"when": {"autre": [1]}, "code": "f($x);"}]), "« when » : « autre » n'est pas un réglage du bloc"),
        "fil": (bloc("fil", code=[{"when": {"autre": True}, "code": "f($x);"}]), "« when » : « autre » n'est pas un réglage du bloc, ni une entrée qui ne se répète pas"),
        "groupe": (bloc("groupe", entree(default="", repeat=True), code=[{"when": {"x": True}, "code": "f($x);"}]), "« when » : « x » n'est pas un réglage du bloc, ni une entrée qui ne se répète pas"),
        "valeurs": (bloc("valeurs", code=[{"when": {"mode": 1}, "code": "f($x);"}]), "« when » attend la liste des valeurs de « mode », ou true"),
        "aucune": (bloc("aucune", code=[{"when": {"mode": []}, "code": "f($x);"}]), "« when » attend la liste des valeurs de « mode », ou true"),
        "entree": (bloc("entree", code=[{"when": {"x": ["a"]}, "code": "f($x);"}]), "« when » : « x » n'est pas un réglage du bloc"),
        "dire": (bloc("dire", remarks=[{"when": {"x": False}}]), remarque),
        "quand": (bloc("quand", remarks=[{"text": "Rien."}]), remarque),
        "toujours": (bloc("toujours", remarks=[{"when": {}, "text": "Rien."}]), remarque),
        "facultative": (bloc("facultative", {"id": "x", "name": "x", "type": "string", "optional": True}), "« optional » ne vaut que pour une entrée qui est une référence, ou une image (« x »)"),
    }
    d = bibliotheque(tmp_path, "fautes", *[b for b, _ in fautes.values()], bloc("bon", {"id": "x", "name": "x", "type": "string", "default": "", "edit": True},
                                                                            code=[{"when": {"mode": [1, 2], "x": True}, "code": "flrt::write_line($x);"}], remarks=[{"when": {"x": False}, "text": "Rien."}]))
    code, out = verifie(d)
    for ident, (_, raison) in fautes.items():
        assert f"bloc « perso.{ident} » ignoré — {raison}\n" in out, (ident, out)
    assert code == 0 and "perso.bon" not in out and out.count("ignoré") == len(fautes), out


# --- ce qu'on écrit dans la fiche, ce qu'on câble ------------------------------------------------------------------------------

def test_ecrit_dans_la_fiche_ou_cable(tmp_path):
    """Le titre, le texte, les cases, les bornes s'écrivent dans la fiche, ou se câblent : le fil passe devant. Rien d'écrit :
    leur valeur d'office ; une borne qui n'en a pas n'est pas dite. Une valeur d'un autre type est une erreur, sur la broche."""
    noeuds = [popup("ecrit", "check", 300, 40, title="Points", text="Un \"mot\".", items=["un", "deux"], on=[False, True]),
              const("t", "string", "Câblé", 40, 300), const("b", "f64", 12, 40, 360),
              popup("cable", "number", 300, 300, title="Écrit", text="x", low=0, high=5)]
    fils = [wire(1, ("t", "out"), ("cable", "title")), wire(2, ("b", "out"), ("cable", "high"))]
    d = make_project(str(tmp_path / "a"), {"Main": (noeuds, fils)})
    code, out = cli("gen", d)
    assert code == 0, out
    assert appel(d, "ecrit") == ['flrt::PopupBox("Points", "Un \\"mot\\".")', '.buttons({"Continuer", "Annuler"})', '.boxes(std::vector<std::string>{"un", "deux"})',
                                 ".checked(std::vector<bool>{false, true})", ".open(check_ecrit_ok, check_ecrit_button, check_ecrit_checked, check_ecrit_all);"]
    lignes = appel(d, "cable")
    assert lignes[0] == 'flrt::PopupBox("Câblé", "x")' and ".at_least(0.0)" in lignes and ".at_most(12.0)" in lignes, lignes
    faux = [popup("a", "show", title=3), popup("b", "check", 300, 200, title="x", items=["un", 2]), popup("c", "number", 300, 400, title="x", low="bas", high=None),
            popup("e", "choose", 300, 600, title="x", items=["un"], first=1.5), popup("f", "check", 300, 800, title="x", items=["un"], on=[1])]
    d = make_project(str(tmp_path / "b"), {"Main": (faux, [])})
    code, out = verifie(d)
    assert code != 0
    for entree, bloc, ecrit, type_ in (("titre", "Popup", "3", "chaîne"), ("cases", "Popup à cocher", '["un", 2]', "tableau de chaînes"), ("minimum", "Popup de nombre", '"bas"', "flottant (DBL)"),
                                       ("choix de départ", "Popup à choix", "1.5", "entier (I32)"), ("cochées au départ", "Popup à cocher", "[1]", "tableau de booléens")):
        assert f"La valeur écrite pour l'entrée « {entree} » de « {bloc} » ({ecrit}) ne convient pas : attendu {type_}.\n" in out, (entree, out)
    assert out.count("La valeur écrite") == 5                                            # null : pas de maximum, ce n'est pas une faute


REGLAGES = [
    ("show", {}, ['.buttons({"OK"})']),
    ("show", {"nature": "error", "count": 0, "closable": True}, ['.nature("error")', ".buttons({})", ".closable()"]),
    ("show", {"count": 2, "a": "Oui"}, ['.buttons({"Oui", "Annuler"})']),
    ("show", {"count": 3, "late": "b", "delay": 2.5, "width": 640}, ['.buttons({"OK", "Annuler", "Autre"})', '.closes_after(2.5, "b")', ".width(640)"]),
    ("show", {"late": "none", "delay": 3, "width": 430}, ['.buttons({"OK"})', ".closes_after(3.0)"]),
    ("show", {"late": "never", "delay": 3, "nature": "neutral"}, ['.buttons({"OK"})']),
    ("check", {"items": ["un"], "rule": "all", "count": 1}, ['.buttons({"Continuer"})', '.boxes(std::vector<std::string>{"un"})', ".all_checked()"]),
    ("check", {"items": ["un"], "rule": "one", "a": "Aller"}, ['.buttons({"Aller", "Annuler"})', '.boxes(std::vector<std::string>{"un"})', ".one_checked()"]),
    ("choose", {"items": ["un", "deux"], "first": 1}, ['.buttons({"Valider", "Annuler"})', '.choices(std::vector<std::string>{"un", "deux"})', ".chosen(1)", ".required()"]),
    ("choose", {"items": ["un"], "look": "menu", "needed": False}, ['.buttons({"Valider", "Annuler"})', '.choices(std::vector<std::string>{"un"})', ".as_menu()"]),
    ("choose", {"items": ["un"], "look": "buttons"}, ['.buttons({"Valider", "Annuler"})', '.choices(std::vector<std::string>{"un"})', ".as_buttons()"]),
    ("prompt", {}, ['.buttons({"Valider", "Annuler"})', '.entry("")']),
    ("prompt", {"value": "Ada", "look": "secret", "needed": True, "hint": "Prénom", "most": 8},
     ['.buttons({"Valider", "Annuler"})', '.entry("Ada")', ".secret()", ".required()", '.example("Prénom")', ".longest(8)"]),
    ("prompt", {"look": "lines"}, ['.buttons({"Valider", "Annuler"})', '.entry("")', ".lines()"]),
    ("number", {}, ['.buttons({"Valider", "Annuler"})', ".number(0.0)"]),
    ("number", {"value": 2, "whole": True, "unit": "V", "low": -1, "high": 9, "look": "slider", "step": 2},
     ['.buttons({"Valider", "Annuler"})', ".number(2.0)", ".whole()", '.unit("V")', ".at_least((-1.0))", ".at_most(9.0)", ".slider(2.0)"]),
    ("number", {"look": "field", "step": 2, "low": 1}, ['.buttons({"Valider", "Annuler"})', ".number(0.0)", ".at_least(1.0)"]),
]


def test_le_code_ne_dit_que_ce_qui_est_regle(tmp_path):
    """Le C++ d'une popup a une ligne par réglage qui sert, et aucune pour ce qui est resté d'office : un délai sans « Se ferme
    seule », un pas sans curseur n'y sont pas."""
    noeuds = [popup(f"p{k}", sorte, 300, 40 + 200 * k, title="T", **props) for k, (sorte, props, _) in enumerate(REGLAGES)]
    noeuds += [popup("n1", "notify", 300, 9000, title="T"), popup("n2", "notify", 300, 9200, text="Vite", nature="warning", seconds=0, corner="bl")]
    d = make_project(str(tmp_path), {"Main": (noeuds, [])})
    code, out = cli("gen", d)
    assert code == 0, out
    for k, (sorte, props, lignes) in enumerate(REGLAGES):
        lu = appel(d, f"p{k}")
        assert lu[0] == 'flrt::PopupBox("T", "")' and lu[-1].startswith(".open("), lu
        assert lu[1:-1] == lignes, (sorte, props)
    assert appel(d, "n1") == ['flrt::notification("T", "", "neutral", 5.0, "tr");'] and appel(d, "n2") == ['flrt::notification("", "Vite", "warning", 0.0, "bl");']


def test_les_boites_d_avant(tmp_path):
    """« Message », « Question » et « Saisir une valeur » s'écrivent aussi dans leur fiche ; un VI d'avant, où tout est câblé,
    donne le même C++ qu'avant."""
    noeuds = [node("m", "dialog.message", 300, 40, text="Prêt ?", title="Banc"), node("q", "dialog.question", 300, 200, text="Continuer ?", yes="Aller"),
              node("s", "dialog.input", 300, 400, text="Votre nom", value="Ada"), const("c", "string", "Câblé", 40, 600), node("v", "dialog.message", 300, 600)]
    d = make_project(str(tmp_path), {"Main": (noeuds, [wire(1, ("c", "out"), ("v", "text"))])})
    code, out = cli("gen", d)
    assert code == 0, out
    assert appel(d, "m") == ['flrt::dialog_message("Prêt ?", "Banc");'] and appel(d, "v") == ['flrt::dialog_message("Câblé", "");']
    texte = genere(d, "vi_Main.cpp")
    assert 'flrt::dialog_question(std::string("Continuer ?"), std::string(""), std::string("Aller"), std::string("Non"),' in texte
    assert 'flrt::dialog_input(std::string("Votre nom"), std::string(""), std::string("Ada"),' in texte


# --- ce que dit la vérification ------------------------------------------------------------------------------------------------------

def test_ce_que_dit_la_verification(tmp_path):
    """Une popup posée et laissée telle quelle s'ouvrirait vide : la vérification le dit, sans empêcher de compiler. Rien n'est dit
    de celle qui a de quoi montrer, écrit ou câblé, ni de celle d'un cadre désactivé."""
    vides = [popup("v1", "show", 300, 40), popup("v2", "check", 300, 200, title="x"), popup("v3", "choose", 300, 400, title="x"), popup("v4", "prompt", 300, 600),
             popup("v5", "number", 300, 800, title="x", look="slider"), popup("v6", "number", 300, 1000, title="x", look="slider", low=0), popup("v7", "notify", 300, 1200)]
    d = make_project(str(tmp_path / "vides"), {"Main": (vides, [])})
    code, out = verifie(d)
    dits = ["Cette popup s'ouvrira vide : écrivez son titre ou son texte dans la fiche du bloc, ou câblez-les.",
            "Cette popup à cocher n'a aucune case : écrivez-les dans la fiche du bloc, une par ligne, ou câblez « cases ».",
            "Cette popup à choix n'a aucune réponse : écrivez-les dans la fiche du bloc, une par ligne, ou câblez « réponses ».",
            "Cette popup de saisie ne dit pas ce qu'elle demande : écrivez son titre ou son texte dans la fiche du bloc, ou câblez-les.",
            "Le curseur de cette popup n'a pas de minimum ; sans ses deux bornes, elle montre un champ. Écrivez-les dans la fiche du bloc, ou câblez-les.",
            "Le curseur de cette popup n'a pas de maximum ; sans ses deux bornes, elle montre un champ. Écrivez-les dans la fiche du bloc, ou câblez-les.",
            "Cette notification s'affichera vide : écrivez son titre ou son texte dans la fiche du bloc, ou câblez-les."]
    assert code == 0 and [out.count(dit) for dit in dits] == [1] * 7, out
    assert out.count("[v") == 7 or out.count("vertissement") == 7, out
    assert cli("gen", d)[0] == 0
    pleines = [popup("p1", "show", 300, 40, text="x"), const("i", "string_array", ["a"], 40, 200), popup("p2", "check", 300, 200, title="x"),
               popup("p3", "number", 300, 400, title="x", look="slider", low=0, high=1), popup("p4", "notify", 300, 600, title="x"),
               node("off", "disable", 700, 40, state="off", w=400, h=300, tunnels=[])]
    pleines[-1].pop("props")
    pleines[-1].update({"w": 400, "h": 300, "tunnels": [], "frames": [{"nodes": [popup("dedans", "show", 60, 40)], "wires": []}, {"nodes": [], "wires": []}]})
    d = make_project(str(tmp_path / "pleines"), {"Main": (pleines, [wire(1, ("i", "out"), ("p2", "items"))])})
    code, out = verifie(d)
    assert code == 0 and "popup" not in out.replace("Popup", "").lower().replace("projet « p »", ""), out


def test_l_image_facultative(tmp_path):
    """L'image d'une popup est facultative : sans fil, le programme n'emporte ni les images ni leurs codecs. Câblée, elle y vient."""
    d = make_project(str(tmp_path / "sans"), {"Main": ([popup("p", "show", title="x")], [])})
    assert cli("gen", d)[0] == 0
    fichiers = set(os.listdir(os.path.join(d, "build", "gen")))
    assert "fl_dialog.h" in fichiers and not {"fl_image.h", "image_transport.cpp"} & fichiers
    d = make_project(str(tmp_path / "avec"), {"Main": ([node("i", "image.new", 40, 40), popup("p", "show", title="x")], [wire(1, ("i", "out"), ("p", "picture"))])})
    code, out = cli("gen", d)
    assert code == 0, out
    assert "fl_image.h" in os.listdir(os.path.join(d, "build", "gen"))
    assert re.fullmatch(r"\.picture\(\w+\)", appel(d, "p")[2]), appel(d, "p")


# --- des programmes ---------------------------------------------------------------------------------------------------------------------

def les_six():
    """Une popup de chaque sorte, de gauche à droite, et ce que chacune rend."""
    noeuds = [node("i", "image.new", 40, 40), popup("p1", "show", 300, 40, nature="warning", title="Banc", text="Prêt ?", count=2, a="Oui", b="Non"),
              popup("p2", "check", 700, 40, title="Points", items=["un", "deux"], rule="all"), popup("p3", "choose", 1100, 40, title="Cycle", items=["court", "long"], first=0),
              popup("p4", "prompt", 1500, 40, title="Nom", hint="Prénom"), popup("p5", "number", 1900, 40, title="Tension", low=0, high=12, unit="V"),
              popup("p6", "notify", 2300, 40, nature="success", title="Fini", seconds=0)]
    fils, variables = [wire(1, ("i", "out"), ("p1", "picture"))], []
    for k, (bloc, broche, typ, nom) in enumerate((("p1", "ok", "bool", "prêt"), ("p1", "button", "i32", "bouton"), ("p2", "checked", "bool[]", "cochées"), ("p2", "all", "bool", "toutes"),
                                                  ("p3", "rank", "i32", "rang"), ("p3", "choice", "string", "cycle"), ("p4", "out", "string", "nom"), ("p5", "out", "f64", "tension"))):
        variables.append(var(f"v{k}", nom, typ, "out", {"bool": False, "i32": 0, "bool[]": [], "string": "", "f64": 0}[typ]))
        noeuds.append(wr(f"w{k}", f"v{k}", 500 + 400 * (int(bloc[1]) - 1), 200 + 40 * k))
        fils.append(wire(10 + k, (bloc, broche), (f"w{k}", "in")))
    return noeuds, fils, variables


TAPE = "1\ntout\n2\nZoé\n13\n3,5\n"         # ce qu'on répond à ces six-là dans une console


def dans_la_console(sortie):
    """Ce que le programme de « les_six » écrit, à qui l'on répond TAPE."""
    lignes = sortie.splitlines()
    assert lignes[0] == "[Avertissement] Banc : Prêt ?" and "Tension (V) [0] Un nombre de 0 à 12 est attendu." in sortie and "[Réussite] Fini" in sortie, sortie
    assert lignes[-8:] == ["prêt = true", "bouton = 1", "cochées = [true, true]", "toutes = true", "rang = 1", "cycle = long", "nom = Zoé", "tension = 3.5"], sortie


def test_un_programme(tmp_path, lance):  # noqa: F811
    """Une popup de chaque sorte dans la fenêtre d'un programme, puis dans la console du même, compilé sans IHM : ce qu'on y répond
    sort du VI. Ni g++ ni clang++ n'ont rien à dire du code, et les macros de Windows n'y touchent pas."""
    d = avec_ihm(projet(tmp_path, {"Main": les_six()}, nom="Popups"), {"on": True, "zone": {"x": 0, "y": 0, "w": 400, "h": 300}})
    assert "aucune erreur" in cli("check", d)[1]
    construit(d)
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp"))
    i = lance(programme(d), env=VITE)

    def repond(bouton, **plus):
        b = i.boite()
        assert i.demande("POST", f"/answer?t={i.jeton}", {"id": b["id"], "button": bouton, "text": "", **plus}) == (200, OUI)
        return b

    b = repond(1)
    assert (b["kind"], b["title"], b["text"], b["buttons"], b["nature"]) == ("popup", "Banc", "Prêt ?", ["Oui", "Non"], "warning") and b["picture"] == {"id": "popup-1", "w": 640, "h": 480}
    b = repond(0, on="11")
    assert (b["kind"], b["items"], b["need"], b["buttons"]) == ("check", ["un", "deux"], 2, ["Continuer", "Annuler"])
    b = repond(0, pick=1)
    assert (b["kind"], b["items"], b["pick"], b["look"], b["need"]) == ("choose", ["court", "long"], 0, "list", 1)
    b = repond(0, text="Zoé")
    assert (b["kind"], b["hint"], b["look"], b["value"]) == ("prompt", "Prénom", "line", "")
    b = repond(0, text="3,5")
    assert (b["kind"], b["low"], b["high"], b["hint"], b["check"]) == ("number", 0, 12, "V", "f64")
    i.attend(lambda p: p.fini)
    assert [(n["nature"], n["title"]) for n in i.dernier["notices"]] == [("success", "Fini")]
    assert {v: i.valeurs[f"v{k}"] for k, v in enumerate(("prêt", "bouton", "cochées", "toutes", "rang", "cycle", "nom", "tension"))} == {
        "prêt": False, "bouton": 0, "cochées": [True, True], "toutes": True, "rang": 1, "cycle": "long", "nom": "Zoé", "tension": 3.5}
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    construit(d, "--sans-ihm")
    strict(d, only=("main.cpp", "vi_Main.cpp"))
    r = subprocess.run([programme(d)], input=TAPE, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == "", (r.returncode, r.stderr)
    dans_la_console(r.stdout)


COMMANDES = {"démarrer": "v1", "panne": "v2", "programme": "v3", "consigne": "v4", "opérateur": "v5", "à propos": "v6", "quitter": "v7"}


def joue_l_exemple(i, envoie):
    """Les popups de DemoPopups, l'une après l'autre, jusqu'à la fin du programme. i : le programme, tel que sa page le lit ;
    envoie(chemin, corps) : ce que cette page lui envoie (tests/test_windows.py joue de même celui de Windows)."""
    def joue(nom, bouton, **plus):
        """Le bouton de la face-avant, armé comme le dit la page, puis la réponse à sa popup ; le bouton retombe après son cadre."""
        assert envoie("/set", {"id": COMMANDES[nom], "value": True, "latch": True})[1]["ok"] is True
        b = i.boite()
        assert envoie("/answer", {"id": b["id"], "button": bouton, "text": "", **plus}) == (200, OUI)
        i.attend(lambda p: p.dernier["done"] or ("dialog" not in p.dernier and p.valeurs[COMMANDES[nom]] is False))
        assert i.valeurs["v12"] == {0: 1, 1: 0}.get(bouton, bouton), nom
        return b

    b = joue("démarrer", 1, on="000")
    assert (b["nature"], b["need"], len(b["items"]), b["buttons"]) == ("warning", 2, 3, ["Démarrer", "Annuler"]) and i.valeurs["v8"] is False
    joue("démarrer", 0, on="111")
    avis = i.etat(0)["notices"]
    assert i.valeurs["v8"] is True and [(a["nature"], a["title"]) for a in avis] == [("success", "Étuve en marche")]
    b = joue("programme", 0, pick=1)
    assert "pick" not in b and i.valeurs["v9"] == "Rampe de 5 °C par minute"
    assert joue("programme", 1, pick=2)["pick"] == 1 and i.valeurs["v9"] == "Rampe de 5 °C par minute"
    b = joue("consigne", 0, text="75")
    assert (b["look"], b["low"], b["high"], b["step"], b["value"], b["hint"]) == ("slider", 30, 150, 5, "60", "°C") and i.valeurs["v10"] == 75
    assert joue("consigne", 1, text="100")["value"] == "75" and i.valeurs["v10"] == 75
    assert joue("opérateur", 0, text="Zoé")["need"] == 1 and i.valeurs["v11"] == "Zoé"
    b = joue("à propos", -1)
    assert (b["nature"], b["cancel"], b["picture"]) == ("info", True, {"id": f"popup-{b['id']}", "w": 240, "h": 130})
    b = joue("panne", 0)
    assert (b["nature"], b["title"], b["buttons"]) == ("error", "Surchauffe", ["Compris"]) and i.valeurs["v8"] is False
    b = joue("quitter", 1)
    assert (b["nature"], b["buttons"], b["late"]) == ("question", ["Quitter", "Rester"], 1) and 14000 < b["left"] <= 15000 and not i.dernier["done"]
    joue("quitter", 0)
    i.attend(lambda p: p.dernier["done"])
    assert i.dernier["code"] == 0


def test_exemple(tmp_path, lance):  # noqa: F811
    """DemoPopups : une étuve simulée, où chaque bouton de la face-avant ouvre une popup. Il se vérifie sans une remarque. Ses
    popups, jouées l'une après l'autre : le démarrage attend toutes les cases, et le dit par une notification ; après « Annuler »,
    le programme et la consigne restent ceux d'avant ; la panne arrête l'étuve avant de s'annoncer ; « Quitter » finit."""
    d = str(tmp_path / "DemoPopups")
    shutil.copytree(EXEMPLE, d, ignore=shutil.ignore_patterns("build"))
    assert cli("check", d) == (0, "Projet « DemoPopups » : 2 VI, aucune erreur.\n")
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert {t for t in re.findall(r'"type": "(popup\.\w+)"', f.read())} == set(POPUPS)
    construit(d)
    i = lance(programme(d), env=VITE)
    joue_l_exemple(i, lambda chemin, corps: i.demande("POST", f"{chemin}?t={i.jeton}", corps))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
