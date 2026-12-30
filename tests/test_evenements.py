"""La structure d'événements, dans le cœur (format 46 des VI) : ce qu'un VI en enregistre (« event », ses cadres et leurs
événements) ; ce que l'analyse en dit, en refuse et en signale ; le C++ généré (une file par structure, déclarée à côté de
la fonction du VI, et une branche par cadre) ; et le programme qui tourne : un geste sur la face-avant ou dans la fenêtre
arrive au cadre qui le traite, avec sa source, sa valeur, celle d'avant et son instant ; « fenêtre fermée », « délai
écoulé » ; une globale écoutée dans un sous-VI ; chaque type de commande ; un programme sans fenêtre.

Aucune fenêtre ne s'ouvre ici : FILAIRE_IHM_BROWSER=aucun. La file elle-même s'essaie au plus près dans
tests/test_evenements_transport.py, l'éditeur dans tests/test_ui_evenements.py.

    python3 -m pytest tests/test_evenements.py
"""
import json
import os
import shutil
import subprocess
import time

from harness import ROOT, Server
from test_core import cli, node, wire
from test_arrays import strict
from test_face_avant import ECHOS, TYPES, genere, lance as lance_seul, projet
from test_formes_variadiques import repeated
from test_globales_ihm import globales
from test_ihm import OUI, ZONE, avec_ihm, construit, lance, programme, sans_fenetre  # noqa: F401
from test_ihm_transport import VITE
from test_panel_transport import OUI as PRIS
from test_structures import struct
from test_variables import const, rd, var, wr
from test_vue_web import vue

EXEMPLE = os.path.join(ROOT, "examples", "DemoEvenements")
FERMEE = {"event": "closed"}
ECOULE = {"event": "timeout"}
STOP = var("stop", "stop", "bool", "in", False)


def change(variable, dernier=False):
    """L'événement « valeur changée » d'une commande ; dernier : ne garder que le dernier de ceux qui attendent."""
    return {"event": "value", "var": variable, **({"last": True} if dernier else {})}


def cadre(evenements, noeuds=(), fils=()):
    """Un cadre de structure d'événements, pour struct() : ses nœuds, ses fils, les événements qu'il traite."""
    return list(noeuds), list(fils), {"values": list(evenements)}


def structure(cadres, tunnels=(("t1", "out", 60),), nid="E"):
    return struct(nid, "event", 40, 40, 360, 220, tunnels=tunnels, frames=cadres)


def tourne(dedans, fils, nid="L", arret=("E", "t1")):
    """Une boucle While autour de la structure : elle finit quand le tunnel « t1 » de la structure rend vrai."""
    return {"id": nid, "type": "while", "x": 40, "y": 40, "w": 520, "h": 360, "tunnels": [],
            "frames": [{"nodes": list(dedans), "wires": list(fils) + [wire(2, arret, (nid, "stop"))]}]}


def ecoute(delai=200, stop=True):
    """Le VI d'essai. Dans une boucle, une structure d'événements à quatre cadres : « marche » changé (il note la source
    et la valeur) ; « consigne » changée, le dernier seulement (la valeur, celle d'avant, l'instant) ; « stop » changé ou la
    fenêtre fermée (il note la source et finit la boucle) ; le délai écoulé (un tour de plus)."""
    E = structure([
        cadre([change("marche")], [wr("wd", "dernier", 200, 40), wr("wm", "etat", 200, 100)],
              [wire(20, ("E", "source"), ("wd", "in")), wire(21, ("E", "value"), ("wm", "in"))]),
        cadre([change("consigne", dernier=True)], [wr("wv", "vu", 200, 40), wr("wa", "avant", 200, 100), wr("wi", "instant", 200, 160)],
              [wire(22, ("E", "value"), ("wv", "in")), wire(23, ("E", "before"), ("wa", "in")), wire(24, ("E", "time"), ("wi", "in"))]),
        cadre(([change("stop")] if stop else []) + [FERMEE], [const("vrai", "bool", True, 100, 40), wr("wf", "fin", 200, 100)],
              [wire(25, ("vrai", "out"), ("E", "t1")), wire(28, ("E", "source"), ("wf", "in"))]),
        cadre([ECOULE], [rd("rn", "tours", 40, 40), node("inc", "num.inc", 140, 40), wr("wn", "tours", 240, 44)],
              [wire(26, ("rn", "out"), ("inc", "x")), wire(27, ("inc", "out"), ("wn", "in"))]),
    ])
    L = tourne([E] + ([const("d", "i32", delai, 10, 40)] if delai is not None else []), [wire(1, ("d", "out"), ("E", "timeout"))] if delai is not None else [])
    variables = [var("marche", "marche", "bool", "in", False), var("consigne", "consigne", "f64", "in", 1.5), var("stop", "stop", "bool", "in", False),
                 var("dernier", "dernier", "string", "out", ""), var("etat", "état", "bool", "out", False), var("vu", "vu", "f64", "out", 0),
                 var("avant", "avant", "f64", "out", 0), var("instant", "instant", "i32", "out", 0), var("tours", "tours", "i32", "out", 0),
                 var("fin", "fin", "string", "out", "pas finie")]
    return [L], [], variables


def verifie(d, attendu=0):
    code, out = cli("check", d)
    assert code == attendu, out
    return out


# --- ce qu'un VI enregistre -------------------------------------------------------------------------------------------------

def test_format_46_et_modele(tmp_path):
    """Une structure d'événements est un nœud « event » ; chacun de ses cadres dit ses événements sous « values » : la
    valeur changée d'une commande (« value », sa variable, et « last » pour n'en garder que le dernier), la fenêtre fermée
    (« closed »), le délai écoulé (« timeout »). Le VI qui en a une passe au format 46, et seulement lui. Ce que le cœur ne
    connaît pas est écarté à la lecture : un événement inconnu, une valeur changée sans variable, un événement dit deux fois
    dans le cadre, un cadre « par défaut ». Un format à venir est refusé."""
    vrac = [{"event": "value", "var": "stop", "last": True, "inconnu": 1}, {"event": "value", "var": "stop"}, {"event": "value"}, {"event": "value", "var": ""},
            {"event": "value", "var": 12}, "closed", 3, None, ["closed"], {"event": "clic"}, {"evenement": "closed"}, {"event": "closed", "last": True, "var": "stop"}, {"event": "closed"}]
    E = structure([cadre(vrac, *fin(0)), ([], [], {"values": [{"event": "timeout", "var": "stop"}, {"event": "value", "var": "consigne", "last": "oui"}], "default": True}),
                   ([], [], {"values": "closed"}), ([], [])])
    variables = [STOP, var("consigne", "consigne", "f64", "in", 0)]
    d = projet(tmp_path, {"Main": ([tourne([E], [])], [], variables), "Sans": ([], [], variables)})
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Main", "Sans"):
            code, res = srv.get(f"/api/vi?project=P&vi={vi}")
            assert code == 200, res
            assert srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": res})[0] == 200
        lu = srv.get("/api/vi?project=P&vi=Main")[1]
    cadres = lu["diagram"]["nodes"][0]["frames"][0]["nodes"][0]["frames"]
    assert [t.get("values") for t in cadres] == [[{"event": "value", "var": "stop", "last": True}, {"event": "closed"}],
                                                 [{"event": "timeout"}, {"event": "value", "var": "consigne"}], [], []]
    assert all("default" not in t for t in cadres)
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        texte = f.read()
    assert json.loads(texte)["format"] == 46
    assert ('            {"id": "E", "type": "event", "x": 40, "y": 40, "w": 360, "h": 220, "tunnels": [{"id": "t1", "kind": "out", "y": 60}], "frames": [\n'
            "              {\n"
            '                "values": [{"event": "value", "var": "stop", "last": true}, {"event": "closed"}],\n'
            '                "nodes": [\n') in texte, texte
    assert ('              {\n                "values": [{"event": "timeout"}, {"event": "value", "var": "consigne"}],\n                "nodes": [],\n                "wires": []\n'
            '              },\n              {\n                "values": [],\n                "nodes": [],\n') in texte, texte
    with open(os.path.join(d, "Sans.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] < 46
    with open(os.path.join(d, "Sans.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "Sans.vi.json : format de VI plus récent que cette version de l'outil" in out, out


# --- les gestes arrivent au diagramme ---------------------------------------------------------------------------------------

def test_les_gestes_sur_la_face_avant(tmp_path):
    """Un VI exécuté depuis sa face-avant. Tant que rien ne se passe, le cadre « délai écoulé » compte ses tours. Un geste
    sur une commande exécute le cadre qui l'écoute : il lit le nom de la commande, sa valeur, celle d'avant et l'instant
    du geste. Une écriture qui ne change rien à la valeur est un événement tout de même : l'utilisateur a agi. Un bouton à
    armement reste enfoncé le temps de son cadre, puis retombe. La commande « stop » finit la boucle par son cadre."""
    d = projet(tmp_path, {"Main": ecoute()})
    e = lance_seul(d, "Main")
    try:
        e.attend(lambda v: v.get("tours", 0) >= 2)
        depart = time.time()
        assert e.regle("consigne", 2.5) == PRIS
        v = e.attend(lambda v: v.get("vu") == 2.5)
        assert v["avant"] == 1.5 and v["dernier"] == "" and v["etat"] is False
        premier = v["instant"]
        assert e.regle("consigne", 2.5) == PRIS                  # la même valeur : un événement de plus
        v = e.attend(lambda v: v.get("avant") == 2.5)
        assert v["vu"] == 2.5 and premier <= v["instant"] <= premier + 1000 * (time.time() - depart) + 50
        assert e.regle("marche", True, latch=True) == PRIS
        v = e.attend(lambda v: v.get("dernier") == "marche" and v.get("marche") is False)
        assert v["etat"] is True                                 # le cadre a lu « vrai », et le bouton est retombé après lui
        tours = v["tours"]
        assert e.regle("stop", True) == PRIS
        code, out, err = e.finit(commande=None)
    finally:
        if e.p.poll() is None:
            e.p.kill()
    assert code == 0 and err == "", (code, err)
    sorties = dict(ligne.split(" = ", 1) for ligne in out.splitlines())
    assert sorties["fin"] == "stop" and sorties["dernier"] == "marche" and sorties["vu"] == "2.5" and int(sorties["tours"]) >= tours >= 2, sorties


def test_le_code_genere(tmp_path):
    """La file d'une structure est déclarée à côté de la fonction du VI, avec ce que chaque cadre attend ; la structure prend
    un événement, et une branche par cadre le traite. Dans le VI exécuté depuis sa face-avant, les commandes écoutées sont
    nommées ; dans le programme sans fenêtre, il ne reste que « fenêtre fermée », et la valeur d'un événement est celle
    d'office de son type. Le programme emporte fl_events.h et la file (panel_events.h), et se lie avec les fils d'exécution."""
    d = projet(tmp_path, {"Main": ecoute()})
    code, out = cli("gen", d, "--face", "Main")
    assert code == 0, out
    assert "  fl_events.h\n" in out and "  panel_events.h\n" in out, out
    face = genere(d, "face_Main.cpp")
    assert ('#include "fl_runtime.h"\n#include "fl_events.h"\n#include "face_Main.h"\n\nnamespace {\n\n'
            "// La file de la structure d'événements [E] : ce que ses cadres attendent. Inscrite avant main, elle reçoit ce que\n"
            "// fait l'utilisateur même entre deux passages.\n"
            "flrt::EventPort evenements_E({\n"
            '    {0, flrt::kEventValue, "marche", false},    // « marche » : valeur changée\n'
            '    {1, flrt::kEventValue, "consigne", true},   // « consigne » : valeur changée, le dernier seulement\n'
            '    {2, flrt::kEventValue, "stop", false},      // « stop » : valeur changée\n'
            '    {2, flrt::kEventClosed, "", false}          // fenêtre fermée\n'
            "});\n\n}  // namespace\n") in face, face[:1800]
    assert ("        // Structure d'événements [E]\n"
            "        bool tunnel_E_t1{};   // tunnel de sortie\n"
            "        {\n"
            '            const flrt::EventTaken evenement_E(evenements_E, 200, 3, "VI « Main », bloc E");\n'
            "            switch (evenement_E.frame()) {\n"
            "                case 0: {   // « marche » : valeur changée\n"
            "                    const bool valeur_E = flrt::event_value<bool>(evenement_E.value());\n\n"
            "                    // Écriture de l'indicateur « dernier » [wd]\n"
            "                    dernier = evenement_E.source();\n\n"
            "                    // Écriture de l'indicateur « état » [wm]\n"
            "                    etat = valeur_E;\n"
            "                    break;\n"
            "                }\n"
            "                case 1: {   // « consigne » : valeur changée\n"
            "                    const double valeur_E_2 = flrt::event_value<double>(evenement_E.value());\n"
            "                    const double avant_E = flrt::event_value<double>(evenement_E.before());\n") in face, face
    assert ("                    // Écriture de l'indicateur « instant » [wi]\n"
            "                    instant = evenement_E.time();\n"
            "                    break;\n"
            "                }\n"
            "                case 2: {   // « stop » : valeur changée ; fenêtre fermée\n"
            "                    // Écriture de l'indicateur « fin » [wf]\n"
            "                    fin = evenement_E.source();\n\n"
            "                    tunnel_E_t1 = true;\n"
            "                    break;\n"
            "                }\n"
            "                case 3: {   // délai écoulé\n") in face, face
    assert "                default: break;\n            }\n        }\n\n        if (tunnel_E_t1) break;\n" in face, face

    code, out = cli("gen", d)
    assert code == 0, out
    assert "  fl_events.h\n" in out and "  panel_events.h\n" in out and "  panel_transport.h\n" in out and "panel_transport.cpp" not in out, out
    seul = genere(d, "vi_Main.cpp")
    assert ('#include "fl_runtime.h"\n#include "fl_events.h"\n\nnamespace {\n\n'
            "// La file de la structure d'événements [E] : ce que ses cadres attendent. Inscrite avant main, elle reçoit ce que\n"
            "// fait l'utilisateur même entre deux passages.\n"
            "flrt::EventPort evenements_E({\n"
            '    {2, flrt::kEventClosed, "", false}   // fenêtre fermée\n'
            "});\n\n}  // namespace\n") in seul, seul[:1500]
    assert ("                case 0: {   // « marche » : valeur changée\n"
            "                    const bool valeur_E{};   // aucune commande de ce cadre n'est sur l'IHM de ce programme\n") in seul, seul
    cmake = genere(d, "CMakeLists.txt")
    assert "# Les structures d'événements attendent sous un verrou.\nfind_package(Threads REQUIRED)\n" in cmake, cmake


def sorties_de(lignes):
    """Ce qu'un programme écrit à sa fin : « nom = valeur », une sortie par ligne."""
    return dict(ligne.split(" = ", 1) for ligne in lignes)


def test_dans_la_fenetre_du_programme(tmp_path, lance):
    """Un programme à IHM. Ce que l'utilisateur règle dans la fenêtre arrive au cadre qui l'écoute. Il ferme la fenêtre :
    sans commande d'arrêt, le programme s'arrêtait sur-le-champ ; le cadre « fenêtre fermée » s'exécute maintenant, le
    diagramme finit de lui-même et rend ses sorties. Avec une commande d'arrêt, que la fermeture met à vrai, c'est son
    événement « valeur changée » qui vient le premier."""
    d = avec_ihm(projet(tmp_path, {"Main": ecoute(stop=False)}), {"on": True, "zone": ZONE})
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 1)
    assert i.regle("consigne", 3) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("vu") == 3 and p.valeurs.get("avant") == 1.5)
    assert i.regle("marche", True) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("dernier") == "marche" and p.valeurs.get("etat") is True)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    sorties = sorties_de(i.sorties)
    assert sorties["fin"] == "" and sorties["vu"] == "3" and sorties["dernier"] == "marche", i.sorties

    d = avec_ihm(projet(tmp_path, {"Main": ecoute()}, nom="Arret"), {"on": True, "zone": ZONE, "stop": "stop"})
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 1)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    assert sorties_de(i.sorties)["fin"] == "stop", i.sorties


def compte(cadres, delai=None, sorties=(), tunnels=(("t1", "out", 60),)):
    """Un VI sans commande : la structure, dans sa boucle, et ce qu'elle compte. Sans tunnel, la boucle ne finit pas."""
    dedans = [structure(cadres, tunnels=tunnels)] + ([const("d", "i32", delai, 10, 40)] if delai is not None else []) + ([] if tunnels else [const("non", "bool", False, 10, 300)])
    L = tourne(dedans, [wire(1, ("d", "out"), ("E", "timeout"))] if delai is not None else [], arret=("E", "t1") if tunnels else ("non", "out"))
    return [L], [], [var(nom, nom, "i32", "out", 0) for nom in sorties]


def plus_un(nom, k):
    """Les nœuds et les fils d'un cadre qui ajoute un à une sortie."""
    return ([rd(f"r{k}", nom, 40, 40), node(f"i{k}", "num.inc", 140, 40), wr(f"w{k}", nom, 240, 44)],
            [wire(30 + 2 * k, (f"r{k}", "out"), (f"i{k}", "x")), wire(31 + 2 * k, (f"i{k}", "out"), (f"w{k}", "in"))])


def fin(k):
    """Les nœuds et les fils d'un cadre qui finit la boucle."""
    return [const(f"v{k}", "bool", True, 100, 100)], [wire(50 + k, (f"v{k}", "out"), ("E", "t1"))]


def test_un_programme_sans_fenetre(tmp_path):
    """Un programme de console n'a pas de fenêtre. Sa structure reçoit « fenêtre fermée » une fois, à sa première attente,
    si un cadre la traite : le programme qui finit par ce cadre finit donc aussitôt. Une attente bornée dure son délai.
    Une attente sans délai, à qui rien ne peut plus venir, lève une erreur de code −20 au lieu d'attendre pour toujours :
    le programme le dit, et une structure Try la reçoit comme une autre."""
    une, deux = plus_un("fermees", 1), plus_un("ecoules", 2)
    # « fenêtre fermée » compte ; « délai écoulé » compte aussi, et finit au troisième.
    trois = ([*deux[0], const("c3", "i32", 3, 40, 120), node("ge", "cmp.ge", 240, 120)],
             [*deux[1], wire(60, ("i2", "out"), ("ge", "x")), wire(61, ("c3", "out"), ("ge", "y")), wire(62, ("ge", "out"), ("E", "t1"))])
    d = projet(tmp_path, {"Main": compte([cadre([FERMEE], *une), cadre([ECOULE], *trois)], delai=100, sorties=("fermees", "ecoules"))})
    depart = time.time()
    code, out = cli("run", d)
    duree = time.time() - depart
    assert code == 0 and out.splitlines()[-2:] == ["fermees = 1", "ecoules = 3"], out
    assert duree >= 0.3, duree                                   # trois délais de 100 ms, au moins

    # Sans délai, et plus rien à recevoir : « fenêtre fermée » une fois, puis l'erreur.
    d = projet(tmp_path, {"Main": compte([cadre([FERMEE], *une)], sorties=("fermees",), tunnels=())}, nom="SansFin")
    code, out = cli("build", d)
    assert code == 0, out
    r = subprocess.run([programme(d)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and r.stdout == "", (r.returncode, r.stdout, r.stderr)
    assert r.stderr == ("Erreur -20 : cette structure d'événements attend sans délai, et le programme n'a pas de fenêtre : aucun événement ne viendra plus. "
                        "Donnez-lui un délai, ou finissez sa boucle dans un cadre « fenêtre fermée » (VI « Main », bloc E)\n"), r.stderr

    # Dans une gestion d'erreur : le cadre « En cas d'erreur » reçoit le code −20, et le programme continue.
    essai = struct("T", "try", 20, 20, 620, 420, frames=[compte([cadre([FERMEE], *une)], tunnels=())[:2], ([wr("wc", "code", 200, 60)], [wire(70, ("T", "code"), ("wc", "in"))]), ([], [])])
    d = projet(tmp_path, {"Main": ([essai], [], [var("fermees", "fermees", "i32", "out", 0), var("code", "code", "i32", "out", 0)])}, nom="Rattrapee")
    code, out = cli("run", d)
    assert code == 0 and sorted(out.splitlines()[-2:]) == ["code = -20", "fermees = 1"], out


# --- chaque IHM, chaque commande ------------------------------------------------------------------------------------------

def test_dans_une_vue_web(tmp_path, lance):
    """Le programme d'une vue web : sa page règle une commande, et le cadre qui l'écoute s'exécute, comme pour une
    face-avant. La fenêtre fermée met la commande d'arrêt de la vue à vrai, et le cadre de cette commande finit la boucle."""
    modele = {"format": 1, "window": {"title": "Écoute", "w": 400, "h": 300, "stop": "stop"}, "page": "index.html"}
    d = vue(projet(tmp_path, {"Main": ecoute()}), modele)
    construit(d)
    i = lance(programme(d), env=VITE)
    i.attend(lambda p: p.valeurs.get("tours", 0) >= 1)
    assert i.regle("consigne", 7) == (200, PRIS)
    i.attend(lambda p: p.valeurs.get("vu") == 7 and p.valeurs.get("avant") == 1.5)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    sorties = sorties_de(i.sorties)
    assert sorties["fin"] == "stop" and sorties["vu"] == "7", i.sorties


def test_chaque_type_de_commande(tmp_path):
    """La valeur d'un événement, et celle d'avant, ont le type de la commande : un booléen, chaque entier, un flottant, un
    texte, un complexe, une matrice, un tableau, un dictionnaire, une énumération, un cluster, un tableau de clusters. Elles
    se lisent comme la commande elle-même a lu ce que la fenêtre lui a donné. Le code généré est sans remarque."""
    cadres, variables = [], [var("stop", "stop", "bool", "in", False)]
    for k, (nom, typ, _, _) in enumerate(ECHOS):
        defaut = [] if typ == "mat" else None          # une matrice dit toujours sa valeur initiale
        variables += [var("a" + nom, "e " + nom, typ, "in", defaut), var("s" + nom, "s " + nom, typ, "out", defaut), var("b" + nom, "b " + nom, typ, "out", defaut)]
        cadres.append(cadre([change("a" + nom)], [wr(f"w{k}", "s" + nom, 200, 40), wr(f"x{k}", "b" + nom, 200, 100)],
                            [wire(100 + 2 * k, ("E", "value"), (f"w{k}", "in")), wire(101 + 2 * k, ("E", "before"), (f"x{k}", "in"))]))
    cadres.append(cadre([change("stop")], *fin(0)))
    d = projet(tmp_path, {"Main": ([tourne([structure(cadres)], [])], [], variables)}, types=TYPES)
    e = lance_seul(d, "Main")
    try:
        for tour in ("s", "b"):                                  # réglée deux fois : la valeur d'avant est alors celle du premier réglage
            for nom, _, envoi, _ in ECHOS:
                assert e.regle("a" + nom, envoi) == PRIS, nom
            v = e.attend(lambda v: all(v.get(tour + nom) == relu for nom, _, _, relu in ECHOS))
        assert all(v["s" + nom] == relu for nom, _, _, relu in ECHOS), v
        code, out, err = e.finit(commande="stop")
    finally:
        if e.p.poll() is None:
            e.p.kill()
    assert code == 0 and err == "", (code, err)
    face = genere(d, "face_Main.cpp")
    assert "                    const flt::Releve valeur_E_23 = flrt::event_value<flt::Releve>(evenement_E.value());\n" in face, face[:3000]
    assert "                    const std::vector<flt::Point> avant_E_24 = flrt::event_value<std::vector<flt::Point>>(evenement_E.before());\n" in face
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp"))
    assert cli("gen", d)[0] == 0                                 # le programme sans fenêtre : chaque valeur est celle d'office de son type
    strict(d, only=("main.cpp", "vi_Main.cpp"))


def test_une_globale_ecoutee_dans_un_sous_vi(tmp_path):
    """Une variable globale que la face-avant du VI principal pose en commande s'écoute de n'importe quel VI. Ici un sous-VI,
    appelé à chaque tour, a la structure : sa file vit autant que le programme, et un geste fait entre deux appels attend
    l'appel suivant. Le cadre « délai écoulé », vide, ne fait que rendre la main. Dans le programme sans fenêtre, la globale
    n'est sur aucune IHM : la structure n'écoute rien, et le dit."""
    variables = [{"id": "g1", "name": "consigne", "type": "f64", "default": 2.5}, {"id": "g2", "name": "reçue", "type": "f64"},
                 {"id": "g3", "name": "arrêt", "type": "bool"}, {"id": "g4", "name": "gestes", "type": "i32"}]
    un = plus_un("g4", 1)
    E = structure([cadre([change("g1")], [wr("w2", "g2", 200, 100), *un[0]], [wire(20, ("E", "value"), ("w2", "in")), *un[1]]), cadre([ECOULE])], tunnels=())
    ecoute_globale = ([E, const("d", "i32", 20, 10, 40)], [wire(1, ("d", "out"), ("E", "timeout"))], [])
    L = tourne([node("s", "subvi", 40, 40, vi="Ecoute"), rd("ra", "g3", 200, 220)], [], arret=("ra", "out"))
    posees = [{"global": "g1", "role": "control", "x": 40, "y": 40}, {"global": "g2", "x": 40, "y": 100}, {"global": "g3", "role": "control", "x": 40, "y": 160},
              {"global": "g4", "x": 40, "y": 220}]
    d = globales(projet(tmp_path, {"Main": ([L], [], [], posees), "Ecoute": ecoute_globale}), variables)
    assert "aucune erreur" in verifie(d)
    e = lance_seul(d, "Main")
    try:
        for k, valeur in enumerate((4, 5.5, 5.5), 1):
            assert e.regle("g1", valeur) == PRIS
            e.attend(lambda v: v.get("g2") == valeur and v.get("g4") == k)
        code, out, err = e.finit(commande="g3")
    finally:
        if e.p.poll() is None:
            e.p.kill()
    assert code == 0 and err == "", (code, err)
    sous_vi = genere(d, "vi_Ecoute.cpp")
    assert ('flrt::EventPort evenements_E({\n    {0, flrt::kEventValue, "g1", false}   // « consigne » : valeur changée\n});\n') in sous_vi, sous_vi[:1500]
    assert ('    {\n        const flrt::EventTaken evenement_E(evenements_E, 20, 1, "VI « Ecoute », bloc E");\n        switch (evenement_E.frame()) {\n'
            "            case 0: {   // « consigne » : valeur changée\n                const double valeur_E = flrt::event_value<double>(evenement_E.value());\n") in sous_vi, sous_vi
    assert "            case 1: break;   // délai écoulé : rien à faire\n            default: break;\n        }\n    }\n" in sous_vi, sous_vi
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp", "vi_Ecoute.cpp", "fl_globals.cpp"))

    # Le programme sans fenêtre : il se compile, et sa structure n'attend que son délai.
    code, out = cli("build", d)
    assert code == 0, out
    assert "flrt::EventPort evenements_E({});   // aucune de ses commandes n'est sur l'IHM de ce programme\n" in genere(d, "vi_Ecoute.cpp")
    strict(d, only=("main.cpp", "vi_Main.cpp", "vi_Ecoute.cpp", "fl_globals.cpp"))


def test_une_variable_locale_posee_en_commande(tmp_path):
    """Une variable locale n'est une commande que posée sur la face-avant. Écoutée sans être lue ni écrite ailleurs dans le
    diagramme, elle est tout de même déclarée et inscrite : ses gestes arrivent."""
    E = structure([cadre([change("seuil")], [wr("wv", "vu", 200, 40)], [wire(20, ("E", "value"), ("wv", "in"))]), cadre([change("stop")], *fin(0))])
    variables = [var("seuil", "seuil", "i32", "local", 10), var("stop", "stop", "bool", "in", False), var("vu", "vu", "i32", "out", 0)]
    d = projet(tmp_path, {"Main": ([tourne([E], [])], [], variables, [{"var": "seuil", "role": "control", "x": 40, "y": 40}])})
    e = lance_seul(d, "Main")
    try:
        assert e.regle("seuil", 42) == PRIS
        e.attend(lambda v: v.get("vu") == 42)
        code, out, err = e.finit(commande="stop")
    finally:
        if e.p.poll() is None:
            e.p.kill()
    assert code == 0 and err == "" and "vu = 42" in out, (code, out, err)
    face = genere(d, "face_Main.cpp")
    assert '    {0, flrt::kEventValue, "seuil", false},   // « seuil » : valeur changée\n' in face, face[:1500]
    strict(d, only=("face_Main_main.cpp", "face_Main.cpp"))


# --- ce que l'analyse en dit ------------------------------------------------------------------------------------------------

def arret():
    """Le cadre qui finit la boucle quand la commande « stop » change."""
    return cadre([change("stop")], *fin(0))


def seul(cadres, variables=(), tunnels=(("t1", "out", 60),), dehors=(), fils=()):
    """Un VI dont la boucle porte la structure, sa commande « stop », et ce qu'on lui ajoute."""
    return [tourne([structure(cadres, tunnels=tunnels), *dehors], list(fils))], [], [STOP, *variables]


def remarques(tmp_path, nom, vis):
    """Vérifie un projet : son code, puis ses erreurs et ses avertissements, tels que l'outil les écrit."""
    d = globales(projet(tmp_path, vis, nom=nom), [{"id": "g4", "name": "limite", "type": "f64", "default": 10, "const": True}])
    code, out = cli("check", d)
    return code, [ligne for ligne in out.splitlines() if ligne.startswith(("erreur", "avertissement"))]


def test_ce_qu_un_cadre_peut_ecouter(tmp_path):
    """Un cadre écoute une commande : une entrée du VI, une entrée et sortie, une variable locale, une variable globale. Pas
    une sortie, qui est un indicateur ; pas une constante du projet, que rien ne règle ; pas une variable qui ne se montre
    pas sur une IHM ; pas une variable retirée du VI. Un événement n'est traité que par un cadre. Une structure qui ne
    traite aucun événement attendrait sans fin : c'est une erreur ; un cadre sans événement, parmi d'autres, se signale."""
    E = "erreur [Main / E] : "
    A = "avertissement [Main / E] : "
    assert remarques(tmp_path, "Fantome", {"Main": seul([arret(), cadre([change("fantome")])])}) == (1, [
        E + "Un cadre de la structure d'événements écoute une variable qui n'existe plus : retirez cet événement du cadre."])
    assert remarques(tmp_path, "Sortie", {"Main": seul([arret(), cadre([change("s")])], [var("s", "résultat", "f64", "out", 0)])}) == (1, [
        E + "« résultat » est une sortie du VI : sur une IHM c'est un indicateur, que l'utilisateur ne règle pas. Une structure d'événements écoute une "
            "commande : une entrée du VI, une variable locale ou une variable globale que l'IHM pose en commande."])
    assert remarques(tmp_path, "Constante", {"Main": seul([arret(), cadre([change("g4")])])}) == (1, [
        E + "« limite » est une constante du projet : rien ne la règle, elle n'a pas d'événement « valeur changée »."])
    assert remarques(tmp_path, "File", {"Main": seul([arret(), cadre([change("q")])], [var("q", "canal", "queue<f64>", "local")])}) == (1, [
        E + "« canal » (file d'attente de flottants (DBL)) ne se montre pas sur une IHM : elle n'a pas de commande, donc pas d'événement « valeur changée »."])
    assert remarques(tmp_path, "Deux", {"Main": seul([arret(), cadre([change("stop"), FERMEE, ECOULE]), cadre([FERMEE, ECOULE])], dehors=[const("d", "i32", 50, 10, 40)],
                                                     fils=[wire(1, ("d", "out"), ("E", "timeout"))])}) == (1, [
        E + "L'événement « valeur changée » de « stop » est traité par deux cadres de la structure d'événements : un seul peut le recevoir.",
        E + "L'événement « fenêtre fermée » est traité par deux cadres de la structure d'événements : un seul peut le recevoir.",
        E + "L'événement « délai écoulé » est traité par deux cadres de la structure d'événements : un seul peut le recevoir."])
    code, dites = remarques(tmp_path, "Rien", {"Main": seul([cadre([])], tunnels=(), dehors=[const("non", "bool", False, 10, 300)])})
    assert code == 1 and (E + "La structure d'événements ne traite aucun événement : elle attendrait sans fin. Donnez à un cadre au moins un événement, dans les "
                              "propriétés de la structure.") in dites, dites
    assert remarques(tmp_path, "Vide", {"Main": seul([arret(), cadre([])])}) == (0, [
        A + "Le cadre 2 de la structure d'événements ne traite aucun événement : il ne s'exécutera jamais. Donnez-lui ses événements dans les propriétés de la "
            "structure, ou supprimez-le."])
    # Une entrée et sortie, une variable locale, une globale qui n'est pas une constante : rien à redire.
    variables = [var("es", "es", "f64", "inout", 0), var("loc", "loc", "string", "local", "")]
    d = globales(projet(tmp_path, {"Main": seul([arret(), cadre([change("es"), change("loc"), change("g1")])], variables)}, nom="Bon"),
                 [{"id": "g1", "name": "consigne", "type": "f64"}])
    assert verifie(d).splitlines() == ["Projet « Bon » : 1 VI, aucune erreur."]


def test_ou_la_structure_ne_se_pose_pas(tmp_path):
    """La file d'une structure d'événements est déclarée une fois, à côté de la fonction du VI. Un VI générique et un VI dont
    l'entrée répétable prend la forme d'un modèle variadique sont des modèles de fonction, écrits dans un en-tête que chaque
    appelant inclut : la structure ne s'y pose pas, et l'analyse le dit, dans le VI et à l'appel."""
    generique = {"Main": ([node("s", "subvi", 40, 40, vi="Gen"), const("c", "f64", 1, 0, 0), const("f", "bool", False, 0, 80)],
                          [wire(1, ("c", "out"), ("s", "x")), wire(3, ("f", "out"), ("s", "stop"))], []),
                 "Gen": seul([arret()], [var("x", "x", "num", "in")])}
    assert remarques(tmp_path, "Generique", generique) == (1, [
        "erreur [Main / s] : Le VI générique « Gen » ne s'applique pas ici, avec T = flottant (DBL) : une structure d'événements ne se pose pas dans un VI générique. "
        "Posez-la dans un VI ordinaire, qui appelle celui-ci (bloc E du VI).",
        "erreur [Gen / E] : Une structure d'événements ne se pose pas dans un VI générique. Posez-la dans un VI ordinaire, qui appelle celui-ci."])
    modele = {"Main": ([node("s", "subvi", 40, 40, vi="Somme"), const("f", "bool", False, 0, 80)], [wire(3, ("f", "out"), ("s", "stop"))], []),
              "Somme": seul([arret()], [repeated(var("vals", "valeurs", "f64[]", "in", []), "template")])}
    code, dites = remarques(tmp_path, "Modele", modele)
    assert code == 1 and dites == [
        "erreur [Somme / E] : Une structure d'événements ne se pose pas dans un VI dont l'entrée ou la sortie répétable prend la forme d'un modèle variadique : sa "
        "fonction est écrite dans un en-tête, que chaque appelant inclut, et la file d'événements de la structure ne s'y déclare pas une seule fois. Choisissez la "
        "forme tableau, ou posez-la dans un autre VI.",
        "erreur [Main / s] : Le sous-VI « Somme » contient des erreurs."], dites
    # La forme tableau, elle, convient.
    tableau = dict(modele, Somme=seul([arret()], [repeated(var("vals", "valeurs", "f64[]", "in", []))]))
    assert remarques(tmp_path, "Tableau", tableau) == (0, [])


def test_ce_qu_un_cadre_lit_de_son_evenement(tmp_path):
    """La valeur d'un événement et celle d'avant ont le type de la commande du cadre. Elles ne se lisent donc que dans un
    cadre dont les commandes ont toutes le même type, connu ; un cadre qui en écoute de plusieurs types reste permis tant
    qu'il ne lit pas ces valeurs. La source et l'instant se lisent partout."""
    E = "erreur [Main / E] : "
    lit = ([wr("w", "s", 200, 40), wr("w2", "s2", 200, 100), wr("w3", "nom", 200, 160), wr("w4", "t", 200, 220)],
           [wire(20, ("E", "value"), ("w", "in")), wire(21, ("E", "before"), ("w2", "in")), wire(22, ("E", "source"), ("w3", "in")), wire(23, ("E", "time"), ("w4", "in"))])
    sorties = [var("s", "s", "f64", "out", 0), var("s2", "s2", "f64", "out", 0), var("nom", "nom", "string", "out", ""), var("t", "t", "i32", "out", 0)]
    assert remarques(tmp_path, "Sans", {"Main": seul([arret(), cadre([FERMEE], *lit)], sorties)}) == (1, [
        E + "La valeur de l'événement ne se lit pas dans le cadre 2 de la structure d'événements : ce cadre ne traite aucun « valeur changée »."])
    meles = [var("a", "a", "f64", "in", 0), var("b", "b", "i32", "in", 0)]
    assert remarques(tmp_path, "Meles", {"Main": seul([arret(), cadre([change("a"), change("b")], *lit)], sorties + meles)}) == (1, [
        E + "La valeur de l'événement ne se lit pas dans le cadre 2 de la structure d'événements : ses commandes n'ont pas toutes le même type (« a » (flottant (DBL)), "
            "« b » (entier (I32))). Donnez un cadre à chaque type, ou lisez les commandes elles-mêmes."])
    avant = ([wr("w2", "s2", 200, 100)], [wire(21, ("E", "before"), ("w2", "in"))])
    assert remarques(tmp_path, "Avant", {"Main": seul([arret(), cadre([change("a")], *avant)], sorties + [var("a", "a", "auto", "local")])}) == (1, [
        E + "La valeur d'avant l'événement ne se lit pas dans le cadre 2 de la structure d'événements : le type de « a » (indéterminé) n'est pas connu. Précisez-le dans "
            "les propriétés de la variable."])
    # Deux types dans un cadre, qui ne lit que la source et l'instant ; deux commandes du même type, dont la valeur se lit.
    source = ([wr("w3", "nom", 200, 160), wr("w4", "t", 200, 220)], [wire(22, ("E", "source"), ("w3", "in")), wire(23, ("E", "time"), ("w4", "in"))])
    assert remarques(tmp_path, "Source", {"Main": seul([arret(), cadre([change("a"), change("b"), FERMEE], *source)], sorties + meles)}) == (0, [])
    memes = [var("a", "a", "f64", "in", 0), var("b", "b", "f64", "in", 0)]
    assert remarques(tmp_path, "Memes", {"Main": seul([arret(), cadre([change("a"), change("b"), FERMEE], *lit)], sorties + memes)}) == (0, [])


def test_le_delai_et_les_tunnels(tmp_path):
    """Le délai est facultatif : des millisecondes, câblées sur le bord gauche. Un cadre « délai écoulé » sans délai câblé
    ne s'exécuterait jamais : l'analyse le signale. Un délai sans cadre est permis : le délai passé, aucun cadre ne
    s'exécute, et le diagramme continue. Un tunnel de sortie se câble dans les cadres qui ont une valeur à rendre ; les
    autres lui laissent la valeur d'office de son type, comme dans LabVIEW — il faut qu'un cadre au moins le câble, et que
    tous y câblent le même type."""
    E = "erreur [Main / E] : "
    assert remarques(tmp_path, "Texte", {"Main": seul([arret(), cadre([ECOULE])], dehors=[const("d", "string", "vite", 10, 40)], fils=[wire(1, ("d", "out"), ("E", "timeout"))])}) == (1, [
        E + "Types incompatibles sur le délai de la structure d'événements : attendu entier (I32), des millisecondes, reçu chaîne."])
    assert remarques(tmp_path, "Absent", {"Main": seul([arret(), cadre([ECOULE])])}) == (0, [
        "avertissement [Main / E] : Un cadre de la structure d'événements traite « délai écoulé », mais son délai n'est pas câblé : sans délai, ce cadre ne "
        "s'exécute pas. Câblez des millisecondes sur le bord gauche de la structure."])
    assert remarques(tmp_path, "Nulle", {"Main": seul([cadre([change("stop")])])}) == (1, [
        E + "Un tunnel de sortie de la structure d'événements n'est câblé dans aucun de ses cadres."])
    assert remarques(tmp_path, "Types", {"Main": seul([arret(), cadre([FERMEE], [const("c", "string", "x", 100, 40)], [wire(20, ("c", "out"), ("E", "t1"))])])}) == (1, [
        E + "Types incompatibles sur un tunnel de sortie de la structure d'événements : ses cadres y câblent booléen et chaîne."])

    # Le programme : un tunnel d'entrée (5), et deux de sortie. Premier tour, « fenêtre fermée » : t2 = 5 + 2. Les deux tours
    # suivants, le délai passe (un flottant, arrondi en millisecondes) et aucun cadre ne s'exécute : t2 rend zéro.
    ferme = cadre([FERMEE], [node("ad", "num.add", 140, 40), const("c2", "i32", 2, 40, 100)],
                  [wire(20, ("E", "t3"), ("ad", "x")), wire(21, ("c2", "out"), ("ad", "y")), wire(22, ("ad", "out"), ("E", "t2"))])
    E_ = structure([ferme], tunnels=(("t2", "out", 60), ("t3", "in", 100)))
    dedans = [E_, const("d", "f64", 80.4, 10, 40), const("c5", "i32", 5, 10, 100), rd("rs", "somme", 420, 40), node("plus", "num.add", 520, 40), wr("ws", "somme", 620, 44),
              wr("wd", "dernier", 520, 140), const("deux", "i32", 2, 420, 240), node("ge", "cmp.ge", 520, 240)]
    fils = [wire(1, ("d", "out"), ("E", "timeout")), wire(3, ("c5", "out"), ("E", "t3")), wire(4, ("rs", "out"), ("plus", "x")), wire(5, ("E", "t2"), ("plus", "y")),
            wire(6, ("plus", "out"), ("ws", "in")), wire(7, ("E", "t2"), ("wd", "in")), wire(8, ("L", "i"), ("ge", "x")), wire(9, ("deux", "out"), ("ge", "y"))]
    L = tourne(dedans, fils, arret=("ge", "out"))
    d = projet(tmp_path, {"Main": ([L], [], [var("somme", "somme", "i32", "out", 0), var("dernier", "dernier", "i32", "out", 99)])})
    assert verifie(d).splitlines() == ["Projet « P » : 1 VI, aucune erreur."]
    depart = time.time()
    code, out = cli("run", d)
    duree = time.time() - depart
    assert code == 0 and sorted(out.splitlines()[-2:]) == ["dernier = 0", "somme = 7"], out
    assert duree >= 0.16, duree                                  # deux délais de 80 ms, au moins
    seul_ = genere(d, "vi_Main.cpp")
    assert '            const flrt::EventTaken evenement_E(evenements_E, flrt::to_i32(80.4), -1, "VI « Main », bloc E");\n' in seul_, seul_
    assert "        int32_t tunnel_E_t2{};   // tunnel de sortie\n" in seul_, seul_


# --- l'exemple --------------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path, lance):
    """DemoEvenements, un compteur à boutons dont la face-avant est l'IHM du programme. Son diagramme ne relit pas ses
    commandes : une structure d'événements à cinq cadres attend les gestes. « Ajouter » avance le total d'un pas, un appui,
    un pas ; la glissière change le pas, et son cadre lit la valeur d'avant ; « Remettre à zéro » ; une seconde sans geste,
    le voyant « veille » change d'état ; « Quitter » finit la boucle, et la fenêtre fermée aussi, par la commande d'arrêt.
    Sans IHM, le même projet est un programme de console : sans fenêtre, « fenêtre fermée » arrive aussitôt, et il finit."""
    d = str(tmp_path / "DemoEvenements")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out, out
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        vi = json.load(f)
    boucle = [n for n in vi["diagram"]["nodes"] if n["type"] == "while"][0]
    E = [n for n in boucle["frames"][0]["nodes"] if n["type"] == "event"][0]
    assert vi["format"] == 46 and vi["panel"]["ihm"]["stop"] == "v4"
    assert [c["values"] for c in E["frames"]] == [[change("v1")], [change("v3")], [change("v2", dernier=True)], [change("v4"), FERMEE], [ECOULE]]
    construit(d)
    exe = programme(d)
    appuie = lambda p, ident: p.demande("POST", f"/set?t={p.jeton}", {"id": ident, "value": True, "latch": True})   # un bouton armé, comme le dit la page
    i = lance(exe, env=VITE)
    i.attend(lambda p: p.valeurs.get("v9") is True)                      # une seconde sans geste : la veille
    for n in (1, 2, 3):
        assert appuie(i, "v1")[1]["ok"] is True
        i.attend(lambda p: p.valeurs.get("v5") == n and p.valeurs.get("v1") is False)   # un pas, et le bouton est retombé
    assert i.valeurs["v6"] == "ajouter" and i.valeurs["v7"] > 0 and i.dernier["done"] is False
    assert i.regle("v2", 4)[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v6") == "pas")
    assert i.valeurs["v8"] == 1 and i.valeurs["v5"] == 3                 # le pas d'avant ; le total n'a pas bougé
    assert appuie(i, "v1")[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v5") == 7)
    assert appuie(i, "v3")[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v5") == 0 and p.valeurs.get("v6") == "remettre à zéro")
    assert appuie(i, "v1")[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v5") == 4)
    assert appuie(i, "v4")[1]["ok"] is True
    i.attend(lambda p: p.fini)
    assert i.dernier["closing"] is True and i.code == 0
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0
    sorties = sorties_de(i.sorties)
    assert sorties["total"] == "4" and sorties["dernier geste"] == "ajouter" and sorties["pas d'avant"] == "1" and len(i.sorties) == 5, i.sorties
    # La fenêtre fermée pendant que la structure attend : la commande d'arrêt passe à vrai, son cadre finit la boucle.
    i = lance(exe, env=VITE)
    assert appuie(i, "v1")[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v5") == 1)
    assert i.au_revoir() == (200, OUI)
    assert i.sortie() == 0 and sorties_de(i.sorties)["total"] == "1", i.sorties
    # Sans IHM : un programme de console, qui ne reçoit aucun geste.
    construit(d, "--sans-ihm")
    r = subprocess.run([exe, "--pas=3"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == "", (r.stdout, r.stderr)
    assert sorties_de(r.stdout.splitlines()) == {"total": "0", "dernier geste": "", "instant du geste": "0", "pas d'avant": "0", "veille": "false"}, r.stdout
