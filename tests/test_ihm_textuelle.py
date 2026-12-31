"""L'IHM d'un projet textuel : dessinée comme celle d'un projet à diagrammes, elle donne à son code un en-tête, code/ui.h, que
l'outil écrit d'après elle — la constante de chaque élément, les prototypes des fonctions qu'elle appelle, les fonctions pour la
conduire (src/codeui.h, resources/ui_api.h, resources/ui_transport.cpp). Ici, le cœur et le programme, sans navigateur : l'essai
joue la page. À l'écran et dans l'éditeur : tests/test_ui_ihm_textuelle.py.

    python3 -m pytest tests/test_ihm_textuelle.py
"""
import json
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import ROOT, Server, ecrit
from test_bibliotheque import banc_msvc
from test_core import cli
from test_ihm_transport import VITE, Ihm
from test_projet_textuel import etat, manifeste, noms, pose, srv  # noqa: F401

STRICT = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Wsign-conversion", "-Werror"]


def ihm(items, screens=None, **window):
    """Le modèle d'une vue : ses éléments, chacun à une place à lui, et ce que dit la fenêtre."""
    poses = [{"x": 10 + 160 * (k % 6), "y": 40 + 60 * (k // 6), **e} for k, e in enumerate(items)]
    vue = {"format": 16, "window": {"w": 1000, "h": 700, "end": "close", **window}}
    if screens:
        vue["screens"] = screens
    return {**vue, "items": poses}


def pose_ihm(d, vue, fichiers, **manif):
    """Un projet textuel et son IHM, sur le disque."""
    pose(d, fichiers, ihm={"kind": "web", "view": "principale"}, **manif)
    os.makedirs(os.path.join(d, "ihm", "principale"), exist_ok=True)
    ecrit(os.path.join(d, "ihm", "principale", "vue.ihm.json"), vue)
    return d


def lit(d, *chemin):
    with open(os.path.join(d, *chemin), encoding="utf-8", newline="") as f:
        return f.read()


def constantes(entete):
    """Les énumérations d'un ui.h : {nom : valeur}."""
    return {nom: int(valeur) for nom, valeur in re.findall(r"^ +(UI_\w+) = (\d+),?", entete, re.M)}


def dits(d):
    """Ce que l'analyse dit d'un projet : [(sévérité, message)]."""
    return [tuple(ligne.split(" : ", 1)) for ligne in cli("check", d)[1].splitlines() if ligne.startswith(("erreur", "avertissement"))]


# --- ui.h --------------------------------------------------------------------------------------------------------------------

PUPITRE = ihm([
    {"id": "MainMenu", "kind": "menu", "on": "OnMenu", "menus": [
        {"id": "File", "title": "Fichier", "items": [{"id": "Open", "title": "Ouvrir…"}, {"sep": True}, {"id": "Quit", "title": "Quitter", "on": "OnQuit"}]},
        {"id": "Help", "title": "Aide"}]},
    {"id": "Setpoint", "kind": "slider", "type": "i32", "default": 20, "max": 100, "label": "Consigne", "on": "OnSetpoint", "onFocus": "OnSetpoint"},
    {"id": "Start", "kind": "button", "text": "Démarrer */ puis", "onClick": "OnStart"},
    {"id": "Port", "kind": "select", "choices": ["COM1", "COM2", "COM 3", "", "com1", {"id": "Other", "title": "Un autre…"}], "default": "COM2", "on": "OnPort"},
    {"id": "Trace", "kind": "chart", "curves": [{"id": "Target", "title": "Consigne"}, "Mesure", ""]},
    {"id": "Pages", "kind": "tabs", "w": 300, "h": 200, "pages": [{"id": "General", "title": "Général"}, {"id": "advanced"}]},
    {"id": "LedOK", "kind": "led", "in": "Pages", "page": "General"},
    {"id": "Topics", "kind": "tree", "role": "control", "nodes": [{"id": "Motor", "title": "Moteur", "items": [{"id": "Speed", "title": "Vitesse"}]}]},
    {"id": "Title", "kind": "label", "text": "Pupitre"},
    {"id": "About", "kind": "popup", "text": "À propos", "w": 200, "h": 100},
], screens=[{"id": "Home", "title": "Accueil"}, {"id": "Setup"}], title="Essai", onClose="OnClose")
SOURCE = """#include "ui.h"
void OnMenu(const UiEvent *event) { (void)event; }
void OnQuit(const UiEvent *event) { (void)event; ui_show(UI_ABOUT); }
void OnSetpoint(const UiEvent *event) { (void)event; }
void OnStart(const UiEvent *event) { (void)event; }
void OnPort(const UiEvent *event) { (void)event; }
void OnClose(const UiEvent *event) { (void)event; }
int main(void) { return ui_run(); }
"""


def test_l_en_tete(tmp_path):
    """Une constante par élément, dans l'ordre de l'IHM et à partir de 1 ; celles de ses rangs — choix, onglets, articles,
    branches, courbes, écrans — à partir de 0 ; un prototype par fonction, et qui l'appelle ; ce que tout projet y trouve. Sans
    rien de neuf, il n'est pas réécrit."""
    d = pose_ihm(str(tmp_path / "Pupitre"), PUPITRE, {"main.c": SOURCE})
    assert dits(d) == []
    code, out = cli("gen", d)
    assert code == 0 and f"L'en-tête de son IHM : {os.path.join(d, 'code', 'ui.h')}" in out, out
    h = lit(d, "code", "ui.h")
    assert h.startswith("/* ui.h, écrit par Filaire d'après l'IHM « principale » du projet « Pupitre ». Ne le modifiez pas : il est réécrit\n")
    c = constantes(h)
    elements = ["WINDOW", "MAIN_MENU", "SETPOINT", "START", "PORT", "TRACE", "PAGES", "LED_OK", "TOPICS", "TITLE", "ABOUT"]
    assert [c["UI_" + e] for e in elements] == list(range(len(elements)))
    rangs = {"MAIN_MENU": ["OPEN", "QUIT", "HELP"], "PORT": ["COM1", "COM2", "COM_3", "3", "COM1_4", "OTHER"], "TRACE": ["TARGET", "MESURE", "2"], "PAGES": ["GENERAL", "ADVANCED"],
             "TOPICS": ["MOTOR", "SPEED"], "SCREEN": ["HOME", "SETUP"]}
    for element, liste in rangs.items():
        assert [c[f"UI_{element}_{r}"] for r in liste] == list(range(len(liste))), element
    # Ce que les commentaires disent : la sorte de l'élément, son libellé, ce qu'il porte. Aucun texte ne ferme un commentaire.
    for ligne in ("UI_PORT_OTHER = 5    /* Un autre… */", "UI_SETPOINT = 2,   /* une glissière, « Consigne » : un entier */", "UI_START = 3,      /* un bouton, « Démarrer * / puis » : 1 ou 0 */",
                  "UI_PORT = 4,       /* une liste déroulante : le rang d'un choix, UI_PORT_... */", "UI_TRACE = 5,      /* un graphe déroulant : un nombre par courbe */",
                  "UI_ABOUT = 10      /* une fenêtre, « À propos » */"):
        assert ligne in h, ligne
    protos = re.findall(r"^void (\w+)\(const struct UiEvent \*event\); +/\* (.*) \*/$", h, re.M)
    assert protos == [("OnQuit", "« Quitter » de « MainMenu »"), ("OnMenu", "« MainMenu », au changement"), ("OnSetpoint", "« Setpoint », au changement ; « Setpoint », au focus reçu"),
                      ("OnStart", "« Start », au clic"), ("OnPort", "« Port », au changement"), ("OnClose", "la fenêtre, à la fermeture")]
    # Tout nom de réglage a son numéro, le sien ; et rien n'est défini deux fois.
    reglages = {n: v for n, v in c.items() if n.startswith("UI_PROP_")}
    assert sorted(reglages.values()) == list(range(1, len(reglages) + 1)) and {"UI_PROP_WIDTH", "UI_PROP_MAX", "UI_PROP_TEXT_COLOR"} <= set(reglages)
    toutes = re.findall(r"^ +(UI_\w+) = \d+", h, re.M)
    assert len(toutes) == len(set(toutes))
    # Rien n'a changé : le fichier garde sa date, et tout ce qui le lit reste à jour.
    chemin = os.path.join(d, "code", "ui.h")
    os.utime(chemin, (1, 1))
    assert cli("gen", d)[0] == 0 and os.path.getmtime(chemin) == 1
    # Git, sous Windows, en change les fins de ligne : ce n'est pas un autre texte.
    ecrit(chemin, h.replace("\n", "\r\n"))
    os.utime(chemin, (1, 1))
    assert cli("gen", d)[0] == 0 and os.path.getmtime(chemin) == 1


@pytest.mark.parametrize("nom, constante", [
    ("Speed", "SPEED"), ("SelectedPort", "SELECTED_PORT"), ("selected-port", "SELECTED_PORT"), ("Led1", "LED1"), ("Led1Color", "LED1_COLOR"), ("View3D", "VIEW3D"),
    ("XYGraph", "XY_GRAPH"), ("LEDs", "LEDS"), ("LedOK", "LED_OK"), ("IOStatus", "IO_STATUS"), ("max_speed", "MAX_SPEED"), ("A", "A"), ("e12", "E12"), ("Port-", "PORT"),
    ("RGBValue2", "RGB_VALUE2"), ("a--b", "A_B")])
def test_le_nom_d_une_constante(tmp_path, nom, constante):
    d = pose_ihm(str(tmp_path / "P"), ihm([{"id": nom, "kind": "led"}]), {"main.c": SOURCE})
    assert cli("gen", d)[0] == 0
    assert constantes(lit(d, "code", "ui.h"))["UI_" + constante] == 1


def test_la_constante_d_un_ecran(tmp_path):
    """« Screen2 », le nom que l'éditeur donne à un écran neuf, est UI_SCREEN_2 : le début du nom le dit déjà."""
    d = pose_ihm(str(tmp_path / "P"), ihm([], [{"id": e} for e in ("Screen1", "ScreenSettings", "Screening", "Screen", "Screen_9")]), {"main.c": SOURCE})
    assert cli("gen", d)[0] == 0
    c = constantes(lit(d, "code", "ui.h"))
    assert {n: v for n, v in c.items() if n.startswith("UI_SCREEN")} == {
        "UI_SCREEN_1": 0, "UI_SCREEN_SETTINGS": 1, "UI_SCREEN_SCREENING": 2, "UI_SCREEN_SCREEN": 3, "UI_SCREEN_9": 4}


COMPILATEURS = [c for c in ("gcc", "clang") if shutil.which(c)]


@pytest.mark.parametrize("compilateur", COMPILATEURS)
def test_l_en_tete_se_compile_dans_chaque_norme(tmp_path, compilateur):
    """Du C89 au C23, du C++11 au C++23, sans un avertissement, même des plus exigeants ; inclus deux fois."""
    d = pose_ihm(str(tmp_path / "P"), PUPITRE, {"main.c": SOURCE})
    assert cli("gen", d)[0] == 0
    double = SOURCE.replace('#include "ui.h"\n', '#include "ui.h"\n#include "ui.h"\n', 1)
    cpp = double.replace("int main", """#include <string>
#include <vector>
static void overloads()
{
    const std::string text = "a";
    const std::vector<double> numbers(3, 1.5);
    ui_set(UI_SETPOINT, 3);
    ui_set(UI_SETPOINT, 3u);
    ui_set(UI_LED_OK, true);
    ui_set(UI_SETPOINT, 2.5f);
    ui_set(UI_TITLE, text);
    ui_set(UI_TITLE, "b");
    ui_set(UI_TRACE, numbers);
    ui_set_curve(UI_TRACE, 0, numbers);
    ui_set_xy(UI_TRACE, 0, numbers, numbers);
    ui_set_items(UI_TOPICS, std::vector<std::string>(2, text));
    ui_append(UI_TITLE, text);
    ui_set_prop(UI_START, UI_PROP_WIDTH, 120);
    ui_set_prop(UI_START, UI_PROP_TEXT_COLOR, "#c00000");
    ui_set_cell_text(UI_TRACE, 0, 0, text);
    std::string answer = text;
    if (ui_prompt(text, text, answer) && ui_confirm(text, "?")) ui_message(text, "ok");
    if (!ui_get_vector(UI_TRACE).empty()) ui_error("a", text);
    ui_notify(text, text);
}
int main""") + "void use_overloads() { overloads(); }\n"
    for source, texte, normes in (("a.c", double, ("c89", "gnu89", "c99", "c11", "c17", "c2x")), ("a.cpp", cpp, ("c++11", "c++14", "c++17", "c++20", "c++2b"))):
        ecrit(str(tmp_path / source), texte)
        for norme in normes:
            r = subprocess.run([compilateur, f"-std={norme}", *STRICT, "-I", os.path.join(d, "code"), "-fsyntax-only", str(tmp_path / source)], capture_output=True, text=True)
            assert r.returncode == 0 and not r.stderr, (norme, r.stderr[:1500])


# --- ce que l'analyse en dit -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("items, screens, attendu", [
    ([{"id": "SpeedMax", "kind": "led"}, {"id": "speed_max", "kind": "led"}], None,
     "Deux noms donnent la même constante, UI_SPEED_MAX : l'élément « SpeedMax », et l'élément « speed_max ». Changez l'un des deux."),
    ([{"id": "Port", "kind": "select", "choices": ["COM1"]}, {"id": "PortCom1", "kind": "led"}], None,
     "Deux noms donnent la même constante, UI_PORT_COM1 : le choix « COM1 » de « Port », et l'élément « PortCom1 ». Changez l'un des deux."),
    ([{"id": "ScreenHome", "kind": "led"}], [{"id": "Home"}],
     "Deux noms donnent la même constante, UI_SCREEN_HOME : l'élément « ScreenHome », et l'écran « Home ». Changez l'un des deux."),
    ([{"id": "Window", "kind": "led"}], None, "La constante UI_WINDOW, que donnerait l'élément « Window », est déjà prise par ui.h. Changez ce nom."),
    ([{"id": "EventClick", "kind": "led"}], None, "La constante UI_EVENT_CLICK, que donnerait l'élément « EventClick », est déjà prise par ui.h. Changez ce nom."),
    ([{"id": "PropWidth", "kind": "led"}], None, "La constante UI_PROP_WIDTH, que donnerait l'élément « PropWidth », est déjà prise par ui.h. Changez ce nom."),
    ([{"id": "Point", "kind": "group"}], None, "L'élément « Point », un groupe : dans un projet textuel, cette forme ne montre rien. Retirez-la."),
])
def test_ce_qui_empeche_l_en_tete(tmp_path, items, screens, attendu):
    """Un nom en double, un nom que ui.h prend, une forme qui n'a pas de sens ici : l'analyse le dit, la compilation refuse, et
    l'en-tête d'avant reste ce qu'il est."""
    d = pose_ihm(str(tmp_path / "P"), ihm(items, screens), {"main.c": SOURCE})
    code, out = cli("check", d)
    assert code == 1 and ("erreur", attendu) in dits(d), out
    code, out = cli("build", d)
    assert code == 1 and f"Erreur : {attendu}\n" in out and not os.path.exists(os.path.join(d, "code", "ui.h")), out


@pytest.mark.parametrize("nom, pourquoi", [
    ("On Start", "un nom de fonction n'a que des lettres sans accent, des chiffres et « _ », et ne commence pas par un chiffre"),
    ("OnÉté", "un nom de fonction n'a que des lettres sans accent, des chiffres et « _ », et ne commence pas par un chiffre"),
    ("main", "main est la fonction par laquelle le programme commence"),
    ("ui_start", "ui.h garde pour lui les noms qui commencent par « ui_ », UiEvent et UiFunction"),
    ("UiEvent", "ui.h garde pour lui les noms qui commencent par « ui_ », UiEvent et UiFunction"),
    ("register", "c'est un mot du C ou du C++, ou un nom que leurs bibliothèques prennent"),
    ("template", "c'est un mot du C ou du C++, ou un nom que leurs bibliothèques prennent"),
    ("exit", "la bibliothèque du C a déjà une fonction de ce nom"),
])
def test_le_nom_d_une_fonction(tmp_path, nom, pourquoi):
    """Le nom d'une fonction que l'IHM appelle est un nom du C, que rien d'autre ne prend : d'un élément, d'un article de menu,
    de la fenêtre."""
    vue = ihm([{"id": "Start", "kind": "button", "onClick": nom}, {"id": "Menu", "kind": "menu", "menus": [{"id": "Quit", "title": "Quitter", "on": nom}]}], onClose=nom)
    d = pose_ihm(str(tmp_path / "P"), vue, {"main.c": SOURCE})
    assert [m for s, m in dits(d) if s == "erreur"] == [f"« {nom} », que l'IHM appelle ({qui}), ne convient pas au nom d'une fonction : {pourquoi}."
                                                        for qui in ("« Start », au clic", "« Quitter » de « Menu »", "la fenêtre, à la fermeture")]


def test_ce_que_ses_sources_en_font(tmp_path):
    """Une fonction que personne ne définit, ou que l'IHM ne peut pas voir ; en C++, une définition qui n'inclut pas ui.h ; un
    programme qui n'ouvre pas son IHM ; une fenêtre que rien n'ouvre. Aucun n'empêche de compiler ; chacun dit que faire."""
    vue = ihm([{"id": "Start", "kind": "button", "onClick": "OnStart"}, {"id": "Stop", "kind": "button", "onClick": "OnStop"}, {"id": "Reset", "kind": "button", "onClick": "OnReset"},
               {"id": "About", "kind": "popup", "w": 200, "h": 100}])
    d = pose_ihm(str(tmp_path / "P"), vue, {"main.c": '#include "ui.h"\nstatic void OnStop(const UiEvent *event) { (void)event; }\n/* void OnStart(void) {} */\nint main(void) { OnStop(0); return 0; }\n'})
    assert cli("check", d)[0] == 0
    absente = "Aucune source du projet ne définit « {0} », que l'IHM appelle (« {1} », au clic) : void {0}(const UiEvent *event)"
    dit = [m for _, m in dits(d)]
    assert dit == [
        absente.format("OnStart", "Start"),
        "« OnStop », que l'IHM appelle (« Stop », au clic), n'est vue que de main.c : elle y est « static », ou dans un espace de noms ou une classe. L'IHM ne peut pas l'appeler.",
        absente.format("OnReset", "Reset"),
        "Aucune source n'appelle ui_run : le programme n'ouvrira pas l'IHM « principale ». Dans main : return ui_run();",
        "Rien n'ouvre la fenêtre « About » : elle n'est pas ouverte au départ, aucun bouton, aucun menu n'y mène, et aucune source ne nomme UI_ABOUT. Pour l'ouvrir : ui_show(UI_ABOUT);",
    ]
    # Aucune source n'inclut ui.h ; un en-tête du projet peut l'inclure pour elles.
    ecrit(os.path.join(d, "code", "main.c"), "int main(void) { return 0; }\n")
    assert "Aucune source n'inclut ui.h : le programme n'ouvrira pas l'IHM « principale ». Ajoutez #include \"ui.h\" en tête de l'une d'elles. Dans main : return ui_run();" in [m for _, m in dits(d)]
    # En C++, un nom porte le type de ses paramètres : sans le prototype de ui.h, l'édition de liens ne trouverait pas la fonction.
    ecrit(os.path.join(d, "code", "main.c"), '#include "common.h"\nvoid OnStart(const UiEvent *event) { (void)event; }\nvoid OnStop(const UiEvent *event) { (void)event; ui_show(UI_ABOUT); }\n'
                                             "int main(void) { return ui_run(); }\n")
    ecrit(os.path.join(d, "code", "common.h"), '#pragma once\n#include "ui.h"\n')
    ecrit(os.path.join(d, "code", "reset.cpp"), "struct UiEvent;\nvoid OnReset(const UiEvent*) {}\n")
    assert dits(d) == [("avertissement", "« OnReset », que l'IHM appelle, est définie sans que reset.cpp inclue ui.h : l'édition de liens ne la trouvera pas. Ajoutez #include \"ui.h\" en tête.")]
    ecrit(os.path.join(d, "code", "reset.cpp"), '#include "common.h"\nvoid OnReset(const UiEvent*) {}\n')
    assert dits(d) == [] and cli("build", d)[0] == 0


def test_ce_qui_ne_sera_jamais_appele(tmp_path):
    """Un indicateur ne se règle pas, un voyant ne prend pas le clavier, un texte n'a pas de cases ; et ce que la fiche dit d'une
    valeur sans que sa forme l'admette."""
    vue = ihm([{"id": "Led", "kind": "led", "on": "OnLed", "onKey": "OnKey"}, {"id": "Gauge", "kind": "gauge", "type": "string", "default": "x", "role": "control"},
               {"id": "Port", "kind": "select", "choices": ["A"], "default": 3}, {"id": "Empty", "kind": "select"}, {"id": "Trace", "kind": "chart", "curves": [""] * 17, "default": 1},
               {"id": "Frame", "kind": "frame", "on": "OnFrame"}])
    d = pose_ihm(str(tmp_path / "P"), vue, {"main.c": '#include "ui.h"\nvoid OnLed(const UiEvent *e) { (void)e; }\nvoid OnKey(const UiEvent *e) { (void)e; }\nint main(void) { return ui_run(); }\n'})
    assert dits(d) == [("avertissement", m) for m in (
        "L'élément « Gauge », un cadran : sa forme n'admet pas une valeur de type « string ». Il garde celui d'office.",
        "L'élément « Gauge », un cadran, ne fait que montrer sa valeur : l'utilisateur ne le règle pas.",
        "L'élément « Gauge », un cadran : sa valeur de départ ne lui convient pas. Il y faut un nombre.",
        "L'élément « Port », une liste déroulante : sa valeur de départ ne lui convient pas. Il y faut le rang de l'un de ses choix, à partir de 0.",
        "L'élément « Empty », une liste déroulante, n'a aucun choix : écrivez-les dans sa fiche.",
        "L'élément « Trace », un graphe déroulant, trace 16 courbes au plus.",
        "L'élément « Trace », un graphe déroulant : sa valeur de départ ne sert pas. C'est le programme qui le remplit.",
        "ihm/principale/vue.ihm.json : l'élément « Frame », un cadre, ne se règle pas : la fonction « OnFrame » (« on ») ne serait jamais appelée. Elle est ignorée.",
        "« OnLed » ne sera jamais appelée (« Led », au changement) : l'utilisateur ne règle pas cet élément, qui ne fait que montrer sa valeur.",
        "« OnKey » ne sera jamais appelée (« Led », à une touche) : cet élément ne prend pas le clavier.")]


# --- le programme qui tourne ---------------------------------------------------------------------------------------------------

BANC = ihm([
    {"id": "Menu", "kind": "menu", "on": "OnAny", "menus": [
        {"id": "File", "title": "Fichier", "items": [{"id": "Open", "title": "Ouvrir…"}, {"id": "Quit", "title": "Quitter", "on": "OnQuit"}]}, {"id": "Help", "title": "Aide"}]},
    {"id": "Go", "kind": "button", "text": "Démarrer", "on": "OnAny", "onClick": "OnGo"},
    {"id": "Power", "kind": "switch", "default": True, "on": "OnAny"},
    {"id": "Ready", "kind": "led"},
    {"id": "Speed", "kind": "slider", "type": "i32", "default": 20, "min": 0, "max": 100, "label": "Allure", "on": "OnAny"},
    {"id": "Level", "kind": "gauge", "default": 1.5},
    {"id": "Amount", "kind": "field", "default": 2.5, "role": "control", "on": "OnAny", "onKey": "OnAny", "onFocus": "OnAny", "onBlur": "OnAny"},
    {"id": "Count", "kind": "field", "type": "i32", "role": "control", "min": 3, "max": 900},
    {"id": "Mode", "kind": "select", "choices": [{"id": "Manual", "title": "Manuel"}, "Auto", {"id": "Slow", "title": "Très lent"}], "default": "Auto", "on": "OnMode"},
    {"id": "Name", "kind": "text", "role": "control", "default": "Ève", "on": "OnAny"},
    {"id": "Log", "kind": "text"},
    {"id": "Lines", "kind": "list"},
    {"id": "Numbers", "kind": "list", "type": "f64[]"},
    {"id": "Trend", "kind": "chart", "curves": ["", ""], "onDouble": "OnAny"},
    {"id": "Wave", "kind": "graph"},
    {"id": "Orbit", "kind": "xy"},
    {"id": "Sheet", "kind": "table", "role": "control", "cols": "a\nb", "on": "OnAny", "onCell": "OnAny", "onPick": "OnAny"},
    {"id": "Grid", "kind": "table", "type": "string[][]", "role": "control", "onCell": "OnAny"},
    {"id": "Topics", "kind": "tree", "role": "control", "on": "OnAny", "onOpen": "OnAny", "onFold": "OnAny",
     "nodes": [{"id": "Motor", "title": "Moteur", "items": [{"id": "Speed", "title": "Vitesse"}]}]},
    {"id": "Files", "kind": "tree", "role": "control", "on": "OnAny"},
    {"id": "Camera", "kind": "picture"},
    {"id": "Title", "kind": "label", "text": "Pupitre"},
    {"id": "Line", "kind": "line"},
    {"id": "Pages", "kind": "tabs", "w": 200, "h": 100, "on": "OnAny", "pages": [{"id": "General", "title": "Général"}, {"id": "Advanced", "title": "Avancé"}]},
    {"id": "Box", "kind": "panel", "w": 200, "h": 100},
    {"id": "Depth", "kind": "slider", "default": 5, "in": "Box"},
    {"id": "Flag", "kind": "check", "default": True, "role": "control", "in": "Box"},
    {"id": "Settings", "kind": "popup", "text": "Réglages", "w": 300, "h": 200, "onClose": "OnAny"},
    {"id": "Fast", "kind": "check", "role": "control", "in": "Settings", "on": "OnFast"},
    {"id": "Clock", "kind": "clock", "type": "f64"},
], screens=[{"id": "Home", "title": "Accueil"}, {"id": "Setup", "title": "Réglages"}], title="Banc", onClose="OnClose")


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    """Le banc, compilé une fois : en C89, tous les avertissements demandés, et sans qu'il y en ait un."""
    d = pose_ihm(str(tmp_path_factory.mktemp("banc_ui") / "Banc"), BANC, {"main.c": lit(ROOT, "tests", "banc_ihm_textuelle.c")}, cstandard="c89", build={"warnings": "strict"})
    assert dits(d) == []
    code, out = cli("build", d)
    assert code == 0 and "warning" not in out, out
    return os.path.join(d, "build", "bin", "Banc")


@pytest.fixture
def lance(programme):
    """Lance le banc sur une scène ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(scene, **k):
        lances.append(Ihm(programme, scene, **k))
        return lances[-1]

    yield lanceur
    for i in lances:
        i.tue()


def joue(programme, scene, **env):
    """Une scène qui n'ouvre pas de fenêtre : son code de sortie, ce qu'elle écrit."""
    r = subprocess.run([programme, scene], capture_output=True, text=True, timeout=60, env={**os.environ, **env})
    return r.returncode, r.stdout, r.stderr.splitlines()


def geste(i, cible, sorte, **quoi):
    """La page annonce ce que l'utilisateur fait d'un élément sans rien y régler."""
    assert i.demande("POST", f"/set?t={i.jeton}", {"id": cible, "event": sorte, **quoi}) == (200, {"ok": True}), (cible, sorte)


def regle(i, cible, valeur, **quoi):
    code, r = i.demande("POST", f"/set?t={i.jeton}", {"id": cible, "value": valeur, **quoi})
    assert code == 200 and r["ok"], (cible, valeur, r)


def attend_sorties(i, n, delai=10):
    """Les n premières lignes que le programme écrit."""
    limite = time.time() + delai
    while len(i.sorties) < n and time.time() < limite:
        time.sleep(0.005)
    assert len(i.sorties) >= n, (i.sorties, i.erreurs)
    return i.sorties[:n]


def ferme(i):
    """L'utilisateur ferme la fenêtre : le code de sortie du programme."""
    i.au_revoir()
    return i.sortie()


FERMEE = "close 0 2 v=0/0 t=<>/<> i=-1 x=0,0 c=-1,-1 k=<> n=<>"
OUVRE = "flrt::ui::(anonymous namespace)::open(flrt::ui::(anonymous namespace)::State&)"


def a_la_fin(exe, objdump="objdump"):
    """Les fonctions du runtime qui inscrivent, pendant que ce programme tourne, ce qui s'exécutera quand il finira : par atexit, ou en
    créant un objet « static » qui a un destructeur."""
    qui, vues = "", set()
    for ligne in subprocess.run([objdump, "-d", "-C", "--no-show-raw-insn", exe], capture_output=True, text=True, check=True, timeout=300).stdout.splitlines():
        if ligne.endswith(">:"):
            qui = ligne.split("<", 1)[1][:-2]
        elif re.search(r"<(__cxa_atexit|atexit)(@plt)?>$", ligne):
            vues.add(qui)
    return {q for q in vues if re.search(r"\bfl(rt)?::", q)}


def test_les_valeurs(programme):
    """Avant toute fenêtre, un élément vaut ce que dit sa fiche, et un nombre à régler part entre ses bornes ; un nombre et un texte
    se convertissent l'un dans l'autre ; une liste, une courbe, un tableur s'écrivent et se relisent case par case ; ui_append garde
    les mille dernières lignes ; ui_reset rend sa valeur de départ, sans changer d'onglet."""
    code, dit, erreurs = joue(programme, "values")
    assert (code, erreurs) == (0, [])
    assert dit == """start 0 1 20 1.5 2.5 3 1 <Auto> <Ève> <Démarrer>
set 1 42 0.1 3.25 -7 2 <12.5> 12.5 0 <Encore> <Un titre>
round 2147483647 -3 0 <0>
lines 6 <quatre> <> <un
deux
trois
quatre

six>
log 1000 <b
b> <b
c>
numbers 3 1.5 8 <10000000000>
shorter 1
trend 2 1.5 1e+10
wave 3 3 1 1
orbit 1
sheet 4 3 7.5 6 0 <9.5> 0
grid 2 4 <1> <0.25> <é> 0.25
clear 0 0 0 <>
ranks -1 0 -1 1 <Advanced> 1 <Speed> 1 1
reset 5 1 1 20 3 <Ève> 1
"""


def test_un_emploi_de_travers(programme):
    """Un numéro qui n'existe pas, une fonction qui ne va pas à l'élément, un rang hors de la liste : l'appel ne fait rien, et la
    sortie d'erreur le dit, une fois, en nommant la fonction, la constante et l'élément."""
    code, dit, erreurs = joue(programme, "misuse")
    assert (code, dit) == (0, "done 1 0 0\n")
    assert erreurs == ["ui.h : " + m for m in (
        "ui_set(99) : l'IHM n'a pas d'élément de ce numéro. Nommez-le par sa constante, UI_….",
        "ui_get(UI_WINDOW) : cette fonction ne s'applique pas à la fenêtre du programme.",
        "ui_get(UI_LINE) : « Line », un trait, n'a pas de valeur.",
        "ui_set(UI_MODE) : « Mode », une liste déroulante, n'a pas de rang 9 : ils vont de 0 à 2.",
        "ui_set_text(UI_MODE) : « Mode », une liste déroulante, n'a pas « Rien » parmi ses choix.",
        "ui_set(UI_SHEET) : « Sheet », un tableur, porte plusieurs valeurs : écrivez-les par ui_set_array, ui_set_curve ou ui_set_cell.",
        "ui_set_array(UI_SPEED) : « Speed », une glissière, ne porte pas un tableau.",
        "ui_set_array(UI_ORBIT) : « Orbit », un graphe XY, attend des abscisses et des ordonnées : ui_set_xy.",
        "ui_set_curve(UI_TREND) : « Trend », un graphe déroulant, a 2 courbes, à partir de 0 : il n'a pas la courbe 2.",
        "ui_set_curve(UI_LEVEL) : « Level », un cadran, ne trace pas de courbe.",
        "ui_set_xy(UI_WAVE) : « Wave », un graphe, n'attend que des ordonnées : ui_set_curve. Un graphe XY prend des abscisses.",
        "ui_set_cell(UI_SPEED) : « Speed », une glissière, n'a pas de cases.",
        "ui_set_cell(UI_SHEET) : « Sheet », un tableur, n'a pas de case (-1, 0).",
        "ui_set_cell(UI_SHEET) : « Sheet », un tableur, n'a pas de case (2000000, 0).",
        "ui_set_table(UI_LINES) : « Lines », une liste, n'est pas un tableur.",
        "ui_set_items(UI_TOPICS) : « Topics », un arbre, a ses branches dessinées dans l'éditeur : retirez-les pour les donner d'ici.",
        "ui_append(UI_SPEED) : « Speed », une glissière, ne montre pas de lignes de texte.",
        "ui_set_prop(UI_LINE) : « Line », un trait, n'a pas le réglage UI_PROP_MAX.",
        "ui_set_prop(UI_SPEED) : « Speed », une glissière, n'a pas de réglage de numéro 9999 : nommez-le par sa constante, UI_PROP_….",
        "ui_set_prop_text(UI_SPEED) : « Speed », une glissière, attend de UI_PROP_TEXT_COLOR une couleur, \"#c00000\" ou l'un des noms de l'éditeur : « vermillon » n'en est pas une.",
        "ui_set_prop_text(UI_TITLE) : « Title », un texte, attend de UI_PROP_ALIGN un de ces mots : \"left\", \"center\", \"right\".",
        "ui_set_prop(UI_TREND) : « Trend », un graphe déroulant, ne change plus de UI_PROP_HISTORY une fois la fenêtre dessinée : ce réglage se fait dans l'éditeur.",
        "ui_front(UI_SPEED) : « Speed », une glissière, n'est pas une fenêtre.",
        "ui_scroll(UI_SPEED) : « Speed », une glissière, n'a pas de lignes à montrer.",
        "ui_clear(UI_SPEED) : « Speed », une glissière, n'a rien à effacer.",
        "ui_reset(UI_LINE) : « Line », un trait, n'a pas de valeur.",
        "ui_set_image(UI_SPEED) : « Speed », une glissière, ne montre pas d'image que le programme lui donne : posez un afficheur d'image.",
        "ui_load_image(UI_CAMERA) : « Camera », un afficheur d'image, ne montre pas « absente.png » : le fichier ne s'ouvre pas.",
        "ui_show_screen(9) : l'IHM n'a pas cet écran. Nommez-le par sa constante, UI_SCREEN_….",
        "ui_every : la fonction à appeler est nulle.",
        "ui_prompt : il lui faut un tampon où écrire la réponse, et sa taille.")]


def test_les_gestes(lance):
    """Chaque geste appelle sa fonction, avec l'élément, ce qu'il vaut et ce qu'il valait, le rang d'un choix, d'un onglet, d'un
    article, l'endroit d'un clic, une touche par son nom anglais, une case ; l'article de menu a la sienne, puis sa barre ; et
    ui_quit rend la main à main."""
    i = lance("run", env=VITE)
    assert i.etat(since=0)["hears"] == {"#Go": ["click"], "#Amount": ["key", "focus", "blur"], "#Trend": ["double"], "#Sheet": ["cell", "pick"], "#Grid": ["cell"],
                                        "#Topics": ["open", "fold"], "#Settings": ["shut"]}
    assert {k: i.valeurs[k] for k in ("Go", "Power", "Speed", "Level", "Mode", "Name", "Pages", "Depth", "Flag")} == {
        "Go": False, "Power": True, "Speed": 20, "Level": 1.5, "Mode": 1, "Name": "Ève", "Pages": 0, "Depth": 5, "Flag": True}
    regle(i, "Speed", 33)
    regle(i, "Mode", 0)
    regle(i, "Mode", 2)
    regle(i, "Name", "zoé")
    regle(i, "Go", True, latch=True)
    geste(i, "#Go", "click", x=3, y=4)
    regle(i, "Go", None, release=True)
    geste(i, "#Amount", "key", key="Maj+Entrée", shown="Amount")
    geste(i, "#Amount", "focus", shown="Amount")
    geste(i, "#Amount", "blur", shown="Amount")
    regle(i, "Sheet", [[1, 2], [3, 4.5]])
    geste(i, "#Sheet", "cell", at=[[1, 1, "b"]])
    geste(i, "#Sheet", "pick", at=[[0, -1, ""]])
    regle(i, "Topics", "Speed")
    geste(i, "#Topics", "open", at=[[-1, -1, "Motor"]])
    regle(i, "Pages", 1)
    regle(i, "Menu", "Open")
    regle(i, "Menu", "Help")
    geste(i, "#Trend", "double", x=1, y=2, shown="Trend")
    regle(i, "Menu", "Quit")
    i.attend(lambda x: x.fini)
    i.au_revoir()
    assert i.sortie() == 7
    assert i.valeurs["Go"] is False and i.valeurs["#Speed.dimmed"] is True, "un bouton armé retombe quand vos fonctions ont fini ; OnMode grise la glissière"
    assert i.sorties == [
        "any 5 1 v=33/20 t=<33>/<20> i=-1 x=0,0 c=-1,-1 k=<> n=<>",
        "mode 9 1 v=0/1 t=<Manuel>/<Auto> i=0 x=0,0 c=-1,-1 k=<> n=<>",
        "mode 9 1 v=2/0 t=<Très lent>/<Manuel> i=2 x=0,0 c=-1,-1 k=<> n=<>",
        "any 10 1 v=0/0 t=<zoé>/<Ève> i=-1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 2 1 v=1/0 t=<1>/<0> i=-1 x=0,0 c=-1,-1 k=<> n=<>",
        "go 2 3 v=0/0 t=<>/<> i=-1 x=3,4 c=-1,-1 k=<> n=<>",
        "any 7 5 v=2.5/0 t=<2.5>/<> i=-1 x=0,0 c=-1,-1 k=<Shift+Enter> n=<>",
        "any 7 6 v=2.5/0 t=<2.5>/<> i=-1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 7 7 v=2.5/0 t=<2.5>/<> i=-1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 17 1 v=0/0 t=<>/<> i=-1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 17 8 v=4.5/0 t=<4.5>/<> i=-1 x=0,0 c=1,1 k=<> n=<b>",
        "any 17 9 v=0/0 t=<>/<> i=-1 x=0,0 c=0,-1 k=<> n=<>",
        "any 19 1 v=1/-1 t=<Speed>/<> i=1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 19 10 v=0/0 t=<>/<> i=0 x=0,0 c=-1,-1 k=<> n=<Motor>",
        "any 24 1 v=1/0 t=<Advanced>/<General> i=1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 1 1 v=0/-1 t=<Open>/<> i=0 x=0,0 c=-1,-1 k=<> n=<>",
        "any 1 1 v=2/0 t=<Help>/<Open> i=2 x=0,0 c=-1,-1 k=<> n=<>",
        "any 14 4 v=0/0 t=<0>/<> i=-1 x=1,2 c=-1,-1 k=<> n=<>",
        "quit 1 1 v=1/2 t=<Quit>/<Help> i=1 x=0,0 c=-1,-1 k=<> n=<>",
        "any 1 1 v=1/2 t=<Quit>/<Help> i=1 x=0,0 c=-1,-1 k=<> n=<>",
        "run 7"]


@pytest.fixture(scope="session")
def francais(tmp_path_factory):
    """Une langue française pour setlocale, faite ici : la machine n'en a pas forcément."""
    d = tmp_path_factory.mktemp("langues")
    if not shutil.which("localedef") or subprocess.run(["localedef", "-i", "fr_FR", "-f", "UTF-8", str(d / "fr_FR.UTF-8")], capture_output=True).returncode:
        pytest.skip("localedef ne fait pas de langue française ici")
    return {"LOCPATH": str(d)}


@pytest.mark.parametrize("scene", ["draw", "french"])
def test_ce_que_le_programme_ecrit_avant_d_ouvrir(lance, scene, request):
    """Une valeur, un point d'un graphe déroulant, un réglage, une image, une fenêtre, un écran, donnés avant ui_run : la fenêtre les
    montre en s'ouvrant, points compris. Et quoi que le programme ait demandé à setlocale — en français, printf écrit « 1,5 » —,
    les nombres de la fenêtre gardent leur point."""
    env = {**VITE, **(request.getfixturevalue("francais") if scene == "french" else {})}
    i = lance(scene, env=env, traced={"Trend": 16, "Trend~2": 16})
    i.attend(lambda x: "Trend~2" in x.dernier.get("trails", {}))
    st = i.etat(0)
    assert [st["trails"][c]["p"][1::2] for c in ("Trend", "Trend~2")] == [[1, 2, 3], [1]]
    assert {k: i.valeurs[k] for k in ("Level", "Wave", "Orbit", "Lines", "Sheet", "filaire-screen", "#Settings.shown", "#Speed.max")} == {
        "Level": 0.75, "Wave": [[1, 2, 3]], "Orbit": [[[1, 1], [2, 2]]], "Lines": ["première"], "Sheet": [[1, 2, 3]], "filaire-screen": 1, "#Settings.shown": True, "#Speed.max": 12.5}
    assert (i.valeurs["Camera"]["w"], i.valeurs["Camera"]["h"]) == (2, 2)
    pixels = i.brut("GET", f"/picture?t={i.jeton}&id=Camera")
    assert pixels == (200, "application/octet-stream", bytes([2, 0, 0, 0, 2, 0, 0, 0, 255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 9, 9, 9, 128]))
    regle(i, "Amount", 0.5)
    attend_sorties(i, 2 if scene == "french" else 1)
    assert ferme(i) == 0
    assert i.sorties == (["fr 1,500000"] if scene == "french" else []) + ["any 7 1 v={0}/{1} t=<0.5>/<2.5> i=-1 x=0,0 c=-1,-1 k=<> n=<>".format(*("0,5", "2,5") if scene == "french" else ("0.5", "2.5")),
                                                                         FERMEE, "run 0"]


def test_l_aspect(lance):
    """Un réglage se lit tel que l'éditeur l'a dessiné, se change et se relit ; un texte vide le rend à lui-même ; ui_enable et
    ui_hide passent par les mêmes réglages. Une fenêtre qui s'ouvre après l'apprend."""
    i = lance("props", env=VITE)
    st = i.etat(since=0)["values"]
    assert {k: v for k, v in st.items() if k.startswith("#")} == {"#Speed.max": 250, "#Speed.label": "Vitesse", "#Speed.dimmed": False, "#Level.invisible": False, "#Name.ink": "", "#Title.align": "center"}
    assert ferme(i) == 0
    assert i.sorties == ["drawn 0 100 -1 <Allure> 0 <>", "set 250 <Vitesse> <#c00000> 1.25829e+07 <center> 1 1", "back <> 0 0", FERMEE]


def test_sa_propre_boucle(lance):
    """ui_open puis ui_wait, au lieu de ui_run : vos fonctions sont appelées pendant l'attente ; ui_close ferme la fenêtre, et le
    programme continue, sans pouvoir la rouvrir. Si c'est l'utilisateur qui la ferme, ui_wait rend 0."""
    i = lance("loop", env=VITE)
    regle(i, "Speed", 33)
    regle(i, "Speed", 34)
    i.attend(lambda x: x.fini)
    i.au_revoir()
    assert i.sortie() == 4
    assert i.sorties == ["open", "any 5 1 v=33/20 t=<33>/<20> i=-1 x=0,0 c=-1,-1 k=<> n=<>", "any 5 1 v=34/33 t=<34>/<33> i=-1 x=0,0 c=-1,-1 k=<> n=<>", "closed 1 0 0 34"]
    i = lance("loop", env=VITE)
    attend_sorties(i, 1)
    assert ferme(i) == 4
    assert i.sorties == ["open", FERMEE, "closed 1 0 0 20"]


def test_les_minuteries(lance):
    """ui_every appelle sa fonction à chaque période, avec son numéro ; elle s'arrête d'elle-même par ui_stop_timer, et ui_quit rend
    son code à ui_run."""
    i = lance("timers", env=VITE)
    i.attend(lambda x: x.fini)
    i.au_revoir()
    assert i.sortie() == 3
    assert i.sorties == ["timer 1", "tick 0 12 1", "tick 0 12 1", "tick 0 12 1", "run 3"]


def test_finir(lance):
    """ui_quit avant ui_run : la fenêtre s'ouvre, et ui_run rend ce code aussitôt. La fenêtre fermée ne se rouvre pas : ui_run rend 0,
    les valeurs restent, et une boîte de dialogue s'écrit sur la sortie d'erreur."""
    i = lance("quit", env=VITE)
    assert i.sortie() == 5 and i.sorties == ["run 5"]
    i = lance("again", env=VITE)
    assert ferme(i) == 0
    assert i.sorties == [FERMEE, "run 0", "after 0 0 3", "confirm 0"] and i.erreurs[1:] == ["Titre : Sans fenêtre"]


def test_la_fenetre_qui_reste(tmp_path, programme):
    """« À la fin », « Reste ouverte » : main a fini, la fenêtre se montre encore et se règle, et le programme ne rend son code qu'une
    fois qu'on l'a fermée. Ses objets, eux, sont déjà détruits, ceux qu'une fonction a créés en dernier d'abord, avant même que
    ui_transport.cpp soit prévenu : le runtime d'une IHM n'en a aucun qui ait un destructeur (ThreadSanitizer l'a dit de la fenêtre de
    bureau, qui cherchait la forme du pointeur dans une table détruite)."""
    reste = {**BANC, "window": {cle: valeur for cle, valeur in BANC["window"].items() if cle != "end"}}
    d = pose_ihm(str(tmp_path / "Reste"), reste, {"main.c": lit(ROOT, "tests", "banc_ihm_textuelle.c")}, cstandard="c89")
    code, out = cli("build", d)
    assert code == 0, out
    i = Ihm(os.path.join(d, "build", "bin", "Reste"), "quit", env=VITE)
    try:
        i.attend(lambda x: x.fini)
        regle(i, "Speed", 33)
        i.attend(lambda x: x.valeurs["Speed"] == 33)
        time.sleep(0.5)
        assert i.p.poll() is None, "la fenêtre qui reste retient le programme"
        assert ferme(i) == 5 and i.sorties == ["run 5"]
    finally:
        i.tue()
    assert a_la_fin(programme) == {OUVRE}


def test_les_boites_de_dialogue(lance):
    """Un message, une question, une saisie, une erreur, un avis : la fonction qui les montre attend la réponse ; un texte trop long
    pour le tampon y entre sans couper un caractère en deux."""
    i = lance("dialogs", env=VITE)
    geste(i, "#Go", "click", x=1, y=1)
    vues = []
    for bouton, texte in ((0, None), (0, None), (0, "hé là, un long texte"), (0, None)):
        b = i.attend(lambda x: "dialog" in x.dernier and x.dernier["dialog"]["id"] == len(vues) + 1).dernier["dialog"]
        vues.append((b["kind"], b["title"], b["text"], b["buttons"], b["value"], b.get("nature")))
        assert i.repond(b["id"], bouton, texte) == (200, {"ok": True})
    assert vues == [("message", "Titre", "Un message", ["OK"], "", None), ("question", "Titre", "Continuer ?", ["Oui", "Non"], "", None),
                    ("input", "Titre", "Votre nom ?", ["Valider", "Annuler"], "abc", None), ("popup", "Titre", "Une erreur", ["OK"], "", "error")]
    assert attend_sorties(i, 4)[1:] == ["confirm 1", "prompt 1 <hé là>", "end"]
    avis = i.attend(lambda x: x.dernier.get("notices")).dernier["notices"]
    assert [(a["nature"], a["title"], a["text"]) for a in avis] == [("info", "Titre", "Un avis")]
    assert ferme(i) == 0
    # La fenêtre fermée pendant qu'une question attend : ui_confirm rend 0, ui_prompt aussi, et le programme finit.
    i = lance("dialogs", env=VITE)
    geste(i, "#Go", "click", x=1, y=1)
    i.boite()
    assert ferme(i) == 0
    assert i.sorties[1:4] == ["confirm 0", "prompt 0 <abc>", "end"]


def test_une_fenetre_modale(lance):
    """Une fonction peut garder la main et exécuter elle-même l'IHM : une fenêtre qu'elle ouvre et attend. Pendant ce temps vos
    autres fonctions sont appelées ; et si l'utilisateur ferme tout, les deux boucles finissent."""
    i = lance("modal", env=VITE)
    geste(i, "#Go", "click", x=1, y=1)
    i.attend(lambda x: x.valeurs.get("#Settings.shown") is True)
    regle(i, "Speed", 50)
    regle(i, "Fast", True)
    i.attend(lambda x: x.valeurs.get("#Settings.shown") is False)
    assert [ligne.split(" ")[0] for ligne in attend_sorties(i, 4)] == ["go", "any", "fast", "modal"] and i.sorties[3] == "modal end 0"
    regle(i, "Speed", 51)
    attend_sorties(i, 5)
    assert ferme(i) == 0
    i = lance("modal", env=VITE)
    geste(i, "#Go", "click", x=1, y=1)
    i.attend(lambda x: x.valeurs.get("#Settings.shown") is True)
    geste(i, "#Settings", "shut")
    assert attend_sorties(i, 2)[1] == "any 28 2 v=0/0 t=<>/<> i=-1 x=0,0 c=-1,-1 k=<> n=<>"
    assert ferme(i) == 0
    assert i.sorties[2:] == [FERMEE, "modal end 1", "run 0"]


# --- dans le workspace : naître, enregistrer, compiler ---------------------------------------------------------------------------

def vue_de(srv, projet):
    """La vue d'un projet, telle que l'éditeur la reçoit : son modèle, son empreinte."""
    code, r = srv.get(f"/api/view?project={projet}")
    assert code == 200, r
    return r["model"], r["digest"]


def enregistre(srv, projet, items, **window):
    """L'éditeur enregistre cette vue."""
    model, digest = vue_de(srv, projet)
    model = {**model, "window": {**model["window"], **window}, "items": ihm(items)["items"]}
    code, r = srv.post("/api/view/save", {"project": projet, "model": model, "digest": digest})
    assert code == 200, r
    return model


def analyse(srv, projet, **corps):
    code, r = srv.post("/api/check", {"project": projet, "overrides": {}, **corps})
    assert code == 200, r
    return r


@pytest.mark.parametrize("sorte, fichier", [("cpp", "main.cpp"), ("c", "main.c")])
def test_un_projet_neuf_avec_son_ihm(srv, sorte, fichier):
    """« Nouveau projet », avec une IHM : une vue vide, son ui.h, et un main qui l'ouvre. Il se compile et s'exécute tel quel, sans
    avertissement ; fermer la fenêtre termine le programme."""
    assert srv.post("/api/project/create", {"name": "Neuf", "kind": sorte, "ihm": True}) == (200, {"ok": True})
    d = os.path.join(srv.workspace, "Neuf")
    assert manifeste(d)["ihm"] == {"kind": "web", "view": "principale"} and noms(srv, "Neuf") == [fichier, "ui.h"]
    assert "return ui_run();" in lit(d, "code", fichier) and '#include "ui.h"' in lit(d, "code", fichier)
    assert vue_de(srv, "Neuf")[0]["window"]["end"] == "close", "un programme écrit à la main qui se termine ferme sa fenêtre"
    assert analyse(srv, "Neuf")["diagnostics"] == [] and dits(d) == []
    code, out = cli("build", d)
    assert code == 0 and "warning" not in out, out
    i = Ihm(os.path.join(d, "build", "bin", "Neuf"), env=VITE)
    assert ferme(i) == 0 and (i.sorties, i.erreurs[1:]) == ([], [])


def test_une_ihm_ne_nait_qu_avec_un_programme_textuel(srv):
    """Un projet à diagrammes a la sienne autrement, et une bibliothèque n'ouvre pas de fenêtre."""
    for corps in ({"kind": "diagram"}, {}, {"kind": "c", "output": "dll"}, {"kind": "cpp", "output": "lib"}):
        assert srv.post("/api/project/create", {"name": "Neuf", "ihm": True, **corps}) == (400, {"error": "Seul un programme textuel naît avec son IHM."})
    assert not os.path.exists(os.path.join(srv.workspace, "Neuf"))


def test_choisir_puis_retirer_l_ihm(srv):
    """Le réglage « IHM du programme » d'un projet textuel : la choisir crée la vue et ui.h ; la retirer retire ui.h, et garde la vue
    et les sources ; la reprendre retrouve la vue. La face-avant d'un VI n'y a pas de sens."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c"})[0] == 200
    d = os.path.join(srv.workspace, "P")
    code, r = srv.post("/api/project/ihm", {"project": "P", "kind": "web"})
    assert (code, r["rewritten"], r["created"]) == (200, False, "ihm/principale") and noms(srv, "P") == ["main.c", "ui.h"]
    enregistre(srv, "P", [{"id": "Speed", "kind": "slider"}])
    assert "UI_SPEED = 1" in lit(d, "code", "ui.h")
    assert srv.post("/api/project/ihm", {"project": "P", "kind": "panel"}) == (400, {"error": "Un projet textuel n'a pas de VI, dont la face-avant serait l'IHM : choisissez « web », l'IHM du projet."})
    assert srv.post("/api/project/ihm", {"project": "P", "kind": "none"})[0] == 200
    assert noms(srv, "P") == ["main.c"] and "ihm" not in manifeste(d) and os.path.exists(os.path.join(d, "ihm", "principale", "vue.ihm.json"))
    assert srv.post("/api/project/ihm", {"project": "P", "kind": "web"}) == (200, {"ok": True, "rewritten": False})
    assert "UI_SPEED = 1" in lit(d, "code", "ui.h") and etat(srv, "P")["ihm"] == "web"


def test_enregistrer_l_ihm_ecrit_ui_h(srv):
    """Chaque enregistrement de l'IHM réécrit ui.h ; une IHM qui a une erreur laisse celui d'avant ; l'analyse, elle, connaît la vue
    ouverte dans l'éditeur, enregistrée ou non : les constantes, les fonctions et l'endroit où le projet les définit."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c", "ihm": True})[0] == 200
    d = os.path.join(srv.workspace, "P")
    model = enregistre(srv, "P", [{"id": "Speed", "kind": "slider", "on": "OnSpeed"}, {"id": "Mode", "kind": "select", "choices": [{"id": "Slow", "title": "Lent"}]}], title="Essai")
    h = lit(d, "code", "ui.h")
    assert constantes(h)["UI_MODE_SLOW"] == 0 and "void OnSpeed(const struct UiEvent *event);  /* « Speed », au changement */" in h and "la fenêtre, « Essai »" in h
    assert json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))["format"] == 16
    r = analyse(srv, "P")
    assert [x["message"] for x in r["diagnostics"]] == ["Aucune source du projet ne définit « OnSpeed », que l'IHM appelle (« Speed », au changement) : void OnSpeed(const UiEvent *event)"]
    assert r["ui"] == {"header": "ui.h", "elements": {"Speed": {"constant": "UI_SPEED", "type": "f64", "control": True},
                                                      "Mode": {"constant": "UI_MODE", "type": "enum", "control": True, "parts": [{"name": "Lent", "constant": "UI_MODE_SLOW"}]}},
                       "functions": [{"name": "OnSpeed", "callers": "« Speed », au changement"}]}
    # La source la définit : l'éditeur sait où.
    code, r = srv.get("/api/code?project=P&name=main.c")
    texte = r["text"].replace("int main", "void OnSpeed(const UiEvent *event) { (void)event; }\n\nint main")
    assert srv.post("/api/code/save", {"project": "P", "name": "main.c", "text": texte, "digest": r["digest"]})[0] == 200
    r = analyse(srv, "P")
    assert r["diagnostics"] == [] and r["ui"]["functions"] == [{"name": "OnSpeed", "file": "main.c", "line": 4, "callers": "« Speed », au changement"}]
    # Un élément de plus, pas encore enregistré : l'analyse le connaît, ui.h pas encore.
    plus = {**model, "items": model["items"] + [{"id": "Ready", "kind": "led", "x": 300, "y": 300}]}
    assert analyse(srv, "P", view=plus)["ui"]["elements"]["Ready"]["constant"] == "UI_READY" and "UI_READY" not in lit(d, "code", "ui.h")
    # Une erreur : enregistrée quand même, dite, et ui.h reste celui d'avant.
    enregistre(srv, "P", [{"id": "speed", "kind": "slider"}, {"id": "Speed", "kind": "led"}])
    assert [x["severity"] for x in analyse(srv, "P")["diagnostics"]] == ["error"] and lit(d, "code", "ui.h") == h


def test_l_analyse_lit_ce_qui_n_est_pas_enregistre(srv):
    """L'éditeur envoie les textes qu'il a, modifiés ou non : une fonction qu'on vient d'écrire n'est plus absente, une qu'on vient
    d'effacer l'est. Et ce que l'analyse en dit mène quelque part : à l'élément qui appelle la fonction, à la ligne de main."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c", "ihm": True})[0] == 200
    d = os.path.join(srv.workspace, "P")
    enregistre(srv, "P", [{"id": "Speed", "kind": "slider", "on": "OnSpeed"}, {"id": "About", "kind": "popup", "w": 200, "h": 100}], onClose="OnClose")

    def dit(**textes):
        return [(x["message"].split(" : ")[0], x.get("element", ""), x.get("file", ""), x.get("line", 0)) for x in analyse(srv, "P", texts=textes)["diagnostics"]]

    absente = "Aucune source du projet ne définit « {} », que l'IHM appelle ({})"
    vitesse, fermee = (absente.format("OnSpeed", "« Speed », au changement"), "Speed", "", 0), (absente.format("OnClose", "la fenêtre, à la fermeture"), "", "", 0)
    a_propos = ("Rien n'ouvre la fenêtre « About »", "About", "", 0)
    avant = lit(d, "code", "main.c")
    assert dit() == [vitesse, fermee, a_propos]
    fonction = "void {}(const UiEvent *event) {{ (void)event; }}\n"
    assert dit(**{"main.c": avant + fonction.format("OnSpeed")}) == [fermee, a_propos]
    assert dit(**{"main.c": avant + fonction.format("OnSpeed").replace("(void)event", "ui_show(UI_ABOUT)") + fonction.format("OnClose")}) == []
    assert dit(**{"main.c": "\n\nint main(void) { return 0; }\n" + fonction.format("OnSpeed") + fonction.format("OnClose")}) == [
        ("Aucune source n'inclut ui.h", "", "main.c", 3), a_propos]
    assert dit(**{"main.c": '#include "ui.h"\nint main(void) { return 0; }\n' + fonction.format("OnSpeed") + fonction.format("OnClose")}) == [
        ("Aucune source n'appelle ui_run", "", "main.c", 2), a_propos]
    assert dit(**{"main.c": avant + "static " + fonction.format("OnSpeed") + fonction.format("OnClose")})[0] == (
        "« OnSpeed », que l'IHM appelle (« Speed », au changement), n'est vue que de main.c", "", "main.c", avant.count("\n") + 1)
    assert lit(d, "code", "main.c") == avant and dit() == [vitesse, fermee, a_propos], "rien n'en reste, ni sur le disque ni d'une analyse à l'autre"


def test_ui_h_est_a_l_outil(srv):
    """L'en-tête que l'outil écrit se lit dans l'éditeur, qui le sait généré ; il ne s'y modifie pas, ne se renomme pas, ne se
    supprime pas, ne sort pas du programme ; et rien ne prend son nom."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c", "ihm": True})[0] == 200
    d = os.path.join(srv.workspace, "P")
    h = lit(d, "code", "ui.h")
    assert {f["name"]: f.get("generated") for f in etat(srv, "P")["files"]} == {"main.c": None, "ui.h": True}
    code, r = srv.get("/api/code?project=P&name=ui.h")
    assert code == 200 and r["text"] == h
    refus = (400, {"error": "« ui.h » est l'en-tête que Filaire écrit d'après l'IHM du projet : il change avec elle, et ne se modifie pas autrement."})
    assert srv.post("/api/code/save", {"project": "P", "name": "ui.h", "text": "", "digest": r["digest"]}) == refus
    assert srv.post("/api/code/rename", {"project": "P", "name": "ui.h", "newName": "autre.h"}) == refus
    assert srv.post("/api/code/rename", {"project": "P", "name": "main.c", "newName": "ui.h"}) == refus
    assert srv.post("/api/code/delete", {"project": "P", "name": "ui.h"}) == refus
    assert srv.post("/api/code/exclude", {"project": "P", "name": "ui.h", "excluded": True}) == refus
    assert srv.post("/api/code/create", {"project": "P", "name": "UI.H"})[1]["error"].startswith("« UI.H » est l'en-tête que Filaire écrit")
    assert lit(d, "code", "ui.h") == h and noms(srv, "P") == ["main.c", "ui.h"]
    # Dans un dossier, ce nom est libre ; et sans IHM, partout.
    assert srv.post("/api/code/create", {"project": "P", "name": "outils/ui.h"})[0] == 200
    assert srv.post("/api/project/create", {"name": "Q", "kind": "c"})[0] == 200
    assert srv.post("/api/code/create", {"project": "Q", "name": "ui.h"})[0] == 200


def test_un_ui_h_a_l_utilisateur_n_est_jamais_touche(srv):
    """Un projet qui a déjà son ui.h, écrit à la main : l'outil le garde, dit qu'il faut le renommer, et ne compile pas d'ici là."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c"})[0] == 200
    d = os.path.join(srv.workspace, "P")
    a_moi = "/* à moi */\n#define UI_COLOUR 3\n"
    ecrit(os.path.join(d, "code", "ui.h"), a_moi)
    assert srv.post("/api/project/ihm", {"project": "P", "kind": "web"})[0] == 200
    enregistre(srv, "P", [{"id": "Speed", "kind": "slider"}])
    dit = "code/ui.h est à vous, et c'est sous ce nom que l'IHM du projet donne ses constantes à vos sources. Renommez le vôtre."
    assert [x["message"] for x in analyse(srv, "P")["diagnostics"] if x["severity"] == "error"] == [dit]
    code, out = cli("build", d)
    assert code == 1 and dit in out
    assert srv.post("/api/project/ihm", {"project": "P", "kind": "none"})[0] == 200
    assert lit(d, "code", "ui.h") == a_moi
    # Renommé, il laisse la place ; il reste à lui.
    assert srv.post("/api/project/ihm", {"project": "P", "kind": "web"})[0] == 200
    assert srv.post("/api/code/rename", {"project": "P", "name": "ui.h", "newName": "colours.h"})[0] == 200
    assert cli("gen", d)[0] == 0 and "UI_SPEED = 1" in lit(d, "code", "ui.h") and lit(d, "code", "colours.h") == a_moi


def test_pas_de_page_ecrite_a_la_main(srv):
    """Une page écrite à la main n'a pas d'éléments à donner au code : un projet textuel dessine son IHM."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c", "ihm": True})[0] == 200
    d = os.path.join(srv.workspace, "P")
    assert srv.post("/api/view/page", {"project": "P"}) == (400, {"error": "Un projet textuel dessine son IHM : une page écrite à la main n'aurait pas d'éléments à donner à son code."})
    ecrit(os.path.join(d, "ihm", "principale", "index.html"), '<!doctype html><script src="filaire.js"></script>')
    ecrit(os.path.join(d, "ihm", "principale", "vue.ihm.json"), {"format": 1, "window": {"w": 500, "h": 300}, "page": "index.html"})
    assert ("erreur", "Un projet textuel dessine son IHM : une page écrite à la main (« index.html ») n'a pas d'éléments à donner à son code. Retirez-la dans la fiche de l'IHM « principale ».") in dits(d)


def test_l_apercu(srv):
    """L'aperçu de l'éditeur montre l'IHM d'un projet textuel sans rien compiler : ses éléments et leurs valeurs de départ. Une IHM
    qui a une erreur dit laquelle."""
    assert srv.post("/api/project/create", {"name": "P", "kind": "c", "ihm": True})[0] == 200
    enregistre(srv, "P", [{"id": "Speed", "kind": "slider", "default": 12}, {"id": "Mode", "kind": "select", "choices": ["Lent", "Rapide"], "default": 1}])
    code, r = srv.post("/api/view/preview", {"project": "P", "overrides": {}})
    assert code == 200 and re.fullmatch(r"http://127\.0\.0\.\d:\d+/\?apercu=\w+", r["url"]), r
    model = vue_de(srv, "P")[0]
    faux = {**model, "items": [{"id": "Window", "kind": "led", "x": 1, "y": 1}]}
    assert srv.post("/api/view/preview", {"project": "P", "overrides": {}, "view": faux}) == (
        400, {"error": "La constante UI_WINDOW, que donnerait l'élément « Window », est déjà prise par ui.h. Changez ce nom."})


# --- en C++ ------------------------------------------------------------------------------------------------------------------------

MESURE = ihm([
    {"id": "Speed", "kind": "gauge"},
    {"id": "Trace", "kind": "chart", "curves": ["Consigne", "Vitesse"]},
    {"id": "Log", "kind": "text", "lines": 3},
    {"id": "Fail", "kind": "button", "on": "OnFail"},
    {"id": "Stop", "kind": "button", "on": "OnStop"},
    {"id": "Name", "kind": "text", "role": "control", "default": "essai", "on": "OnName"},
])
MESURE_CPP = """#include "ui.h"

#include <atomic>
#include <chrono>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#if !defined(NOM) || NOM != 3
#error "la définition du projet n'est pas arrivée jusqu'ici"
#endif

int doubled(int x);

namespace {

std::atomic<bool> running{true};

// Un fil à vous : il écrit quand il veut, pendant que ui_run exécute l'IHM.
void measure()
{
    for (int k = 1; running; ++k) {
        ui_set(UI_SPEED, k);
        ui_set_curve(UI_TRACE, 1, std::vector<double>{0.5 * k});
        if (k <= 1200) ui_append(UI_LOG, "ligne " + std::to_string(k));
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
}

}  // namespace

void OnFail(const UiEvent* event) { throw std::runtime_error(std::string("valeur ") + event->text); }

void OnStop(const UiEvent*)
{
    running = false;
    ui_quit(doubled(21));
}

void OnName(const UiEvent* event)
{
    std::printf("%s (%s), %s\\n", event->text, event->old_text, std::string(ui_get_text(UI_NAME)) == event->text ? "pareil" : "autre");
    std::fflush(stdout);
}

int main()
{
    ui_set(UI_NAME, std::string("prêt"));
    std::thread worker(measure);
    for (;;) {
        try {
            const int code = ui_run();
            running = false;
            worker.join();
            return code;
        } catch (const std::exception& e) {   // une exception traverse ui_run, et la fenêtre reste ouverte
            std::printf("attrapée : %s\\n", e.what());
            std::fflush(stdout);
        }
    }
}
"""


def test_un_projet_en_cpp(tmp_path):
    """Un projet en C++20 qui mêle une source en C, avec ses définitions et tous les avertissements en erreurs : l'outil compile les
    siennes à part, avec ses options à lui et la machine du projet. Un fil du programme écrit pendant que ui_run tourne, et une
    exception levée dans une fonction en sort sans fermer la fenêtre."""
    d = pose_ihm(str(tmp_path / "Mesure"), MESURE, {"main.cpp": MESURE_CPP, "calcul/double.c": "#include \"../ui.h\"\nint doubled(int x);\nint doubled(int x) { return UI_WINDOW + 2 * x; }\n",
                                                    "calcul/double.h": "extern \"C\" int doubled(int x);\n"},
                 standard="c++20", cstandard="c99", build={"warnings": "strict", "werror": True, "defines": ["NOM=3"], "flags": ["-m64"]})
    texte = lit(d, "code", "main.cpp").replace("int doubled(int x);\n", '#include "calcul/double.h"\n')
    ecrit(os.path.join(d, "code", "main.cpp"), texte)
    assert dits(d) == []
    code, out = cli("build", d)
    assert code == 0 and "warning" not in out, out
    lignes = {os.path.basename(m): ligne for ligne in out.splitlines() for m in re.findall(r" -c (\S+) -o ", ligne)}
    for source in ("fl_ui.cpp", "fl_ihm_page.cpp"):
        assert " -std=c++17 -fwrapv -O1 -pthread -m64 -c gen/" in lignes[source], lignes[source]
    assert "-std=c++20" in lignes["main.cpp"] and "-DNOM=3" in lignes["main.cpp"] and "-Werror" in lignes["main.cpp"]
    i = Ihm(os.path.join(d, "build", "bin", "Mesure"), env=VITE, traced={"Trace": 16, "Trace~2": 16})
    try:
        assert i.etat(0)["values"]["Name"] == "prêt"
        i.attend(lambda x: x.valeurs["Speed"] >= 20)
        regle(i, "Fail", True, latch=True)
        assert attend_sorties(i, 1) == ["attrapée : valeur 1"]
        depuis = i.valeurs["Speed"]
        i.attend(lambda x: x.valeurs["Speed"] > depuis + 20 and x.valeurs["Fail"] is False)
        regle(i, "Name", "zoé")
        assert attend_sorties(i, 2)[1] == "zoé (prêt), pareil"
        i.attend(lambda x: x.valeurs["Speed"] > 1200)
        journal = i.valeurs["Log"].split("\n")
        assert len(journal) == 1000 and (journal[0], journal[-1]) == ("ligne 201", "ligne 1200"), (journal[0], journal[-1])
        points = i.etat(0)["trails"]["Trace~2"]["p"][1::2]
        assert points == [points[0] + 0.5 * k for k in range(len(points))], "un point par écriture, dans l'ordre"
        regle(i, "Stop", True, latch=True)
        i.attend(lambda x: x.fini)
        i.au_revoir()
        assert i.sortie() == 42
    finally:
        i.tue()
    # Rien n'a changé : rien ne se recompile. Un élément déplacé : l'IHM seule. Un élément de plus : ui.h change, et avec lui les
    # sources du projet qui le lisent.
    def recompiles():
        code, out = cli("build", d)
        assert code == 0, out
        return sorted(os.path.basename(m) for m in re.findall(r" -c (\S+) -o ", out))

    assert recompiles() == []
    vue = json.loads(lit(d, "ihm", "principale", "vue.ihm.json"))
    vue["items"][0]["x"] += 7
    ecrit(os.path.join(d, "ihm", "principale", "vue.ihm.json"), vue)
    assert recompiles() == ["fl_ihm_page.cpp", "fl_ui.cpp"]
    vue["items"].append({"id": "Ready", "kind": "led", "x": 500, "y": 400})
    ecrit(os.path.join(d, "ihm", "principale", "vue.ihm.json"), vue)
    assert recompiles() == ["double.c", "fl_ihm_page.cpp", "fl_ui.cpp", "main.cpp"]


# --- l'exemple ---------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("compilateur", COMPILATEURS)
def test_l_exemple_se_compile_partout(tmp_path, compilateur):
    """DemoIHMTextuelle : l'analyse n'a rien à en dire, son ui.h est celui que l'outil écrit, et ses sources ne donnent aucun
    avertissement, du C99 au C23."""
    d = shutil.copytree(os.path.join(ROOT, "examples", "DemoIHMTextuelle"), str(tmp_path / "DemoIHMTextuelle"))
    livre = lit(d, "code", "ui.h")
    os.remove(os.path.join(d, "code", "ui.h"))
    assert dits(d) == [] and cli("gen", d)[0] == 0 and lit(d, "code", "ui.h") == livre
    for norme in ("c99", "c11", "c17", "c2x"):
        for source in ("main.c", "oven.c"):
            r = subprocess.run([compilateur, f"-std={norme}", *STRICT, "-fsyntax-only", os.path.join(d, "code", source)], capture_output=True, text=True)
            assert r.returncode == 0 and not r.stderr, (norme, source, r.stderr[:1500])


def test_l_exemple(tmp_path):
    """Le four de DemoIHMTextuelle : un programme choisi règle la consigne, la glissière en sort ; il chauffe, trace deux courbes et
    dit la consigne atteinte dans son journal, qu'« Effacer » vide ; « À propos » ouvre sa fenêtre ; « Quitter » demande, tant
    qu'il chauffe, et finit."""
    d = shutil.copytree(os.path.join(ROOT, "examples", "DemoIHMTextuelle"), str(tmp_path / "DemoIHMTextuelle"))
    code, out = cli("build", d)
    assert code == 0 and "warning" not in out, out
    i = Ihm(os.path.join(d, "build", "bin", "DemoIHMTextuelle"), env=VITE, traced={"Trend": 600, "Trend~2": 600})
    try:
        i.attend(lambda x: x.valeurs.get("Setpoint") == 60 and x.valeurs["Program"] == 0 and x.valeurs["Power"] is False)
        regle(i, "Program", 2)
        i.attend(lambda x: x.valeurs["Setpoint"] == 120)
        regle(i, "Setpoint", 45)
        i.attend(lambda x: x.valeurs["Program"] == 0)
        regle(i, "Power", True)
        i.attend(lambda x: x.valeurs["Heater"] is True)
        i.attend(lambda x: any(ligne[1] == "La consigne est atteinte." for ligne in x.valeurs["Log"]))
        assert abs(i.valeurs["Temperature"] - 45) < 3
        assert [ligne[1] for ligne in i.valeurs["Log"]] == ["Polymérisation, 120 °C", "Le four chauffe.", "La consigne est atteinte."] and i.valeurs["Log"][0][0] == "20 °C"
        traces = i.etat(0)["trails"]
        consigne, temperature = traces["Trend"]["p"][1::2], traces["Trend~2"]["p"][1::2]
        assert consigne[-1] == 45 and len(consigne) == len(temperature) and temperature[0] < 25 and max(temperature) > 42
        regle(i, "Clear", True, latch=True)
        i.attend(lambda x: x.valeurs["Log"] == [])
        regle(i, "MainMenu", "OpenAbout")
        i.attend(lambda x: x.valeurs.get("#About.shown") is True)
        for bouton in (1, 0):
            regle(i, "MainMenu", "Quit")
            b = i.boite()
            assert (b["title"], b["text"], b["buttons"]) == ("Quitter", "Le four chauffe encore. Quitter quand même ?", ["Oui", "Non"])
            assert not i.fini and i.repond(b["id"], bouton) == (200, {"ok": True})
            i.attend(lambda x, fin=bouton == 0: x.fini if fin else "dialog" not in x.dernier)
        i.au_revoir()
        assert i.sortie() == 0 and i.erreurs[1:] == []
    finally:
        i.tue()


def test_les_lignes_de_windows(tmp_path):
    """Ce que Filaire demanderait à cl, puis à MinGW : les sources de l'outil d'abord, en C++17 et avec ses options à lui, sans celles
    du projet hors la bibliothèque du C++ et la machine, qu'une édition de liens veut les mêmes partout ; puis celles du projet. MSVC
    n'est pas ici : ses lignes n'ont jamais été exécutées."""
    dit = [x.split("|") for x in subprocess.run([banc_msvc(tmp_path), "ihm"], capture_output=True, text=True, check=True).stdout.splitlines()]
    debut = 'call "C:\\VS\\vcvars64.bat" >nul 2>&1 && cl /nologo /MP /c /std:c++17 /EHsc /utf-8 /O2 {} /Fo"obj\\\\" "gen\\ui_transport.cpp" "gen\\fl_ui.cpp" && '
    ligne = 'cl /nologo /std:c++14 /EHsc /utf-8 /O2 /W4 /permissive- /D"BANC=1" /D"_DEBUG" /I"..\\code" /MTd /bigobj /c /Fo"obj\\{}.obj" /Fd"obj\\\\" "{}" && '
    assert dit[0] == ["msvc", debut.format("/MTd /D_DEBUG") + ligne.format("fl_console", "gen\\fl_console.cpp") + ligne.format("code_main", "..\\code\\main.c") +
                      ligne.format("code_outils_fl_ui", "..\\code\\outils\\fl_ui.cpp") + 'cl /nologo /Fe"bin\\Banc.exe" "obj\\ui_transport.obj" "obj\\fl_ui.obj" "obj\\fl_console.obj" '
                      '"obj\\code_main.obj" "obj\\code_outils_fl_ui.obj"']
    assert dit[1] == ["msvc", debut.format("/MD") + 'cl /nologo /MP /std:c++14 /EHsc /utf-8 /O2 /W4 /permissive- /D"BANC=1" /I"..\\code" -MD /Fo"obj\\\\" /Fd"obj\\\\" /Fe"bin\\Banc.exe" '
                      '"obj\\ui_transport.obj" "obj\\fl_ui.obj" "gen\\fl_console.cpp" "..\\code\\main.c"']
    outil = "C:/mingw/bin/g++.exe -std=c++17 -fwrapv -O1 -m64 -stdlib=libc++ -c gen/"
    assert [x[1] for x in dit[2:]][1].startswith(outil + "ui_transport.cpp -o C:/cache/gcc-mingw-x86_64-") and dit[3][2] == "Ce que l'outil garde"
    assert dit[4] == ["source", outil + "fl_ui.cpp -o obj/release/fl_ui.o", ""]
    assert "-std=gnu89" in dit[5][1] and "-std=c++14" in dit[2][1] and all("-fno-common" in x[1] and "-Wshadow" in x[1] for x in (dit[2], dit[5]))
