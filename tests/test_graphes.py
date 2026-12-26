"""Les graphes, dans le cœur (0.60) : un graphe n'est qu'un réglage d'élément de la face-avant, que le VI enregistre tel
quel (le format ne change pas) ; la trace d'un indicateur dans un VI compilé — chaque écriture, pour un graphe déroulant ;
ce qu'un VI exécuté depuis sa face-avant n'écrit plus dans la console (les sorties qu'un graphe montre) ; la trace depuis
l'outil (/api/face/run et son « traced », /api/face/state et ses « trails ») ; l'exemple DemoGraphes.

La trace elle-même s'essaie au plus près dans tests/test_panel_transport.py ; ce que l'éditeur calcule pour dessiner, dans
tests/graphes.test.mjs ; l'éditeur, dans tests/test_ui_graphes.py.

    python3 -m pytest tests/test_graphes.py
"""
import json
import os
import shutil

from harness import ROOT, Server
from test_core import cli, node, program_output, wire
from test_face_avant import attend_etat, boucle, construit, fini, genere, lance, projet
from test_panel_transport import OUI, final_de, suit
from test_variables import rd, var, wr

EXEMPLE = os.path.join(ROOT, "examples", "DemoGraphes")
SIGNAL = {"id": "t1", "kind": "cluster", "name": "Signal", "fields": [
    {"id": "f1", "name": "Y", "type": "f64[]"}, {"id": "f2", "name": "t0", "type": "f64"}, {"id": "f3", "name": "dt", "type": "f64", "default": 1}]}


def rampe(elements):
    """Un VI qui rend une rampe de n nombres (« courbe »), et n (« combien »)."""
    return ([rd("r", "n", 40, 40), node("ra", "arr.ramp", 200, 30), wr("wc", "courbe", 380, 34), wr("wn", "combien", 380, 110)],
            [wire(1, ("r", "out"), ("ra", "n")), wire(2, ("ra", "out"), ("wc", "in")), wire(3, ("r", "out"), ("wn", "in"))],
            [var("n", "n", "i32", "in", 5), var("courbe", "courbe", "f64[]", "out", []), var("combien", "combien", "i32", "out", 0)],
            elements)


# --- un graphe n'est qu'un réglage ------------------------------------------------------------------------------------

def test_un_graphe_est_un_reglage_d_element(tmp_path):
    """Les réglages d'un graphe (sa forme, ses axes, son tracé, son historique, les courbes tracées avec la sienne)
    s'enregistrent tels quels avec l'élément : le format du VI reste 42, celui de la face-avant, et une version plus
    ancienne ouvre le fichier."""
    elements = [
        {"var": "courbe", "x": 300, "y": 40, "w": 420, "h": 260, "style": "graph", "xLabel": "temps (s)", "yLabel": "tension (V)", "yMin": -1.5, "yMax": 1.5,
         "xMin": 0, "xMax": 10, "x0": 0.5, "dx": 0.001, "plot": "both", "names": "mesure\nconsigne", "more": ["combien"]},
        {"var": "combien", "style": "chart", "history": 5000, "xMode": "time", "clearOnRun": True, "unit": "pts"},
    ]
    d = projet(tmp_path, {"Main": rampe(elements)})
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out, out
    with Server(workspace=str(tmp_path)) as srv:
        code, vi = srv.get("/api/vi?project=P&vi=Main")
        assert code == 200 and vi["panel"]["items"] == elements, vi
        code, res = srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})
        assert code == 200, res
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        ecrit = json.load(f)
    assert ecrit["format"] == 42 and ecrit["panel"]["items"] == elements
    # Sans rien de posé ni de réglé, pas de face-avant enregistrée : le format d'avant.
    d2 = projet(tmp_path, {"Main": rampe([])}, nom="Q")
    with Server(workspace=str(tmp_path)) as srv:
        code, vi = srv.get("/api/vi?project=Q&vi=Main")
        code, res = srv.post("/api/vi/save", {"project": "Q", "vi": "Main", "data": vi})
        assert code == 200, res
    with open(os.path.join(d2, "Main.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] < 42


# --- la trace, dans un VI compilé ----------------------------------------------------------------------------------------

def test_trace_d_un_vi(tmp_path):
    """Un VI qui tourne : chaque écriture d'un indicateur tracé est un point, qu'il soit une sortie, une variable locale
    posée sur la face-avant, ou une entrée et sortie ; la longueur demandée est tenue. Sans trace demandée, le même
    programme n'en garde aucune."""
    d = projet(tmp_path, {"Main": ([], [], []), "Boucle": boucle()})
    e = lance(d, "Boucle", values={"seuil": 40, "gain": 0.5}, traced={"produit": 0, "tours": 0, "memo": 8, "total": 0, "gain": 0})
    try:
        recu, _ = suit(e)
    finally:
        code, _, err = e.finit(commande=None)
    assert code == 0 and err == ""
    assert sorted(recu) == ["memo", "produit", "total", "tours"], sorted(recu)      # « gain », que le diagramme n'écrit pas, n'a pas de trace
    for ident in ("produit", "tours", "total"):
        r = recu[ident]
        assert (r["vus"], len(r["points"]), r["trous"], r["doubles"]) == (40, 40, 0, 0), (ident, r["vus"], len(r["points"]), r["trous"], r["doubles"])
    assert [v for _, v in recu["produit"]["points"]] == [0.5 * k for k in range(40)]
    assert [v for _, v in recu["tours"]["points"]] == list(range(1, 41))
    assert [v for _, v in recu["total"]["points"]] == list(range(101, 141))
    instants = [t for t, _ in recu["tours"]["points"]]
    assert instants == sorted(instants) and 0.1 < instants[-1] - instants[0] < 20, (instants[0], instants[-1])     # 39 attentes de 5 ms
    final = final_de(e)["trails"]
    assert final["memo"]["at"] == 32 and final["memo"]["p"][1::2] == list(range(33, 41))
    assert final["produit"]["at"] == 0 and len(final["produit"]["p"]) == 80
    # Le même programme, sans rien à tracer.
    e = lance(d, "Boucle", values={"seuil": 5})
    try:
        recu, _ = suit(e)
    finally:
        code, _, err = e.finit(commande=None)
    assert code == 0 and err == "" and recu == {} and "trails" not in final_de(e)


# --- la console d'un VI exécuté depuis sa face-avant -----------------------------------------------------------------

def test_une_sortie_sur_un_graphe_n_est_pas_ecrite(tmp_path):
    """Exécuté depuis sa face-avant, un VI écrit ses sorties dans la console, sauf celles qu'un graphe montre : un
    tableau de mille points la noierait. Le programme du projet, lui, écrit toujours toutes les sorties de son VI principal."""
    graphe = [{"var": "courbe", "style": "graph", "x": 300, "y": 40}]
    liste = [{"var": "courbe", "style": "list", "x": 300, "y": 40}]
    d = projet(tmp_path, {"Main": rampe(graphe), "Liste": rampe(liste), "Deroulant": rampe([{"var": "combien", "style": "chart"}]), "XY": rampe([{"var": "courbe", "style": "xy"}])})
    code, out = cli("run", d)
    assert code == 0 and program_output(out) == ["courbe = [0, 1, 2, 3, 4]", "combien = 5"], out
    v, code, out, err = fini(lance(d, "Main", values={"n": 3}))
    assert code == 0 and err == "" and out.splitlines() == ["combien = 3"] and v["courbe"] == [0, 1, 2] and v["combien"] == 3
    source = genere(d, "face_Main_main.cpp")
    assert 'flrt::show("combien"' in source and 'flrt::show("courbe"' not in source
    v, code, out, err = fini(lance(d, "Liste", values={"n": 3}))
    assert code == 0 and out.splitlines() == ["courbe = [0, 1, 2]", "combien = 3"] and v["courbe"] == [0, 1, 2]
    v, code, out, err = fini(lance(d, "Deroulant", values={"n": 2}, traced={"combien": 0}))
    assert code == 0 and out.splitlines() == ["courbe = [0, 1]"] and v["combien"] == 2
    assert final_de_dossier(d, "Deroulant")["trails"]["combien"]["p"][1::2] == [2]
    v, code, out, err = fini(lance(d, "XY", values={"n": 2}))
    assert code == 0 and out.splitlines() == ["combien = 2"]


def final_de_dossier(d, vi):
    with open(os.path.join(d, "build", "face", "face_" + vi, "final.json"), encoding="utf-8") as f:
        return json.load(f)


# --- depuis l'outil ---------------------------------------------------------------------------------------------------

def test_trace_depuis_l_outil(tmp_path):
    """/api/face/run reçoit les indicateurs à tracer (« traced ») et les donne au programme ; /api/face/state relaie ce
    qu'il en a gardé (« trails »), pendant qu'il tourne puis, d'après ses dernières valeurs, quand il a fini."""
    d = projet(tmp_path, {"Main": ([], [], []), "Boucle": boucle()})
    with Server(workspace=str(tmp_path)) as srv:
        code, res = srv.post("/api/face/run", {"project": "P", "vi": "Boucle", "values": {"seuil": 60, "gain": 2}, "latched": [], "traced": {"produit": 16, "tours": 0}})
        assert code == 200 and res["ok"] is True, res
        points = {"produit": [], "tours": []}
        rangs = {"produit": 0, "tours": 0}
        morceaux = 0

        def amasse(st, _valeurs):
            nonlocal morceaux
            for ident, part in st.get("trails", {}).items():
                assert set(part) == {"at", "p"}, part
                passe = max(0, rangs[ident] - part["at"])              # le dernier état, relu entier, redonne ce qu'on a déjà
                points[ident] += part["p"][1::2][passe:]
                rangs[ident] = max(rangs[ident], part["at"] + len(part["p"]) // 2)
                morceaux += 1
            return st.get("done") is True

        valeurs, st = attend_etat(srv, amasse)
        assert st["code"] == 0 and valeurs["tours"] == 60 and valeurs["produit"] == 2 * 59
        assert rangs == {"produit": 60, "tours": 60} and morceaux >= 3, (rangs, morceaux)
        assert points["tours"] == list(range(1, 61)), points["tours"]       # 1 024 écritures gardées : aucune ne se perd
        assert points["produit"] and points["produit"] == [2.0 * k for k in range(60 - len(points["produit"]), 60)], points["produit"]
        srv.wait_job()
        with open(os.path.join(d, "build", "face", "face_Boucle", "init.json"), encoding="utf-8") as f:
            init = json.load(f)
        assert init["traced"] == {"produit": 16, "tours": 0} and init["values"] == {"seuil": 60, "gain": 2}
        # Le programme a fini : l'outil rend ses dernières valeurs, avec ce qu'il a gardé de la trace.
        code, st = srv.get("/api/face/state?since=0")
        assert code == 200 and st["done"] is True
        assert st["trails"]["produit"]["at"] == 44 and st["trails"]["produit"]["p"][1::2] == [2.0 * k for k in range(44, 60)]
        assert st["trails"]["tours"]["at"] == 0 and st["trails"]["tours"]["p"][1::2] == list(range(1, 61))
        # Une demande sans « traced », ou qui n'en est pas un : rien n'est tracé.
        for traced in (None, ["produit"], "produit", 3):
            corps = {"project": "P", "vi": "Boucle", "values": {"seuil": 3}, "latched": []}
            if traced is not None:
                corps["traced"] = traced
            code, res = srv.post("/api/face/run", corps)
            assert code == 200 and res["ok"] is True, res
            _, st = attend_etat(srv, lambda s, _v: s.get("done") is True)
            assert "trails" not in st
            srv.wait_job()
            with open(os.path.join(d, "build", "face", "face_Boucle", "init.json"), encoding="utf-8") as f:
                assert json.load(f)["traced"] == {}


# --- l'exemple --------------------------------------------------------------------------------------------------------

def test_exemple(tmp_path):
    """DemoGraphes : le programme du projet mesure la fréquence d'une sinusoïde dans du bruit ; depuis sa face-avant, le
    même VI rend le signal et son spectre, deux signaux (leurs valeurs et leur pas) ; « Constellation » rend ses points,
    que la console n'écrit pas ; « Oscilloscope » tourne, et ses mesures se tracent à chaque tour."""
    d = os.path.join(str(tmp_path), "DemoGraphes")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "3 VI, aucune erreur" in out, out
    code, out = cli("run", d)
    lignes = program_output(out)
    assert code == 0 and len(lignes) == 1 and lignes[0].startswith("fréquence mesurée = "), out
    assert abs(float(lignes[0].split(" = ")[1]) - 120) < 0.5, lignes
    styles = {}
    for vi in ("Main", "Oscilloscope", "Constellation"):
        with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
            data = json.load(f)
        assert data["format"] == 42, (vi, data["format"])
        styles[vi] = sorted(it["style"] for it in data["panel"]["items"] if it.get("style") in ("chart", "graph", "xy"))
    assert styles == {"Main": ["graph", "graph"], "Oscilloscope": ["chart", "graph"], "Constellation": ["xy"]}
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        assert [(t["name"], [x["name"] for x in t["fields"]]) for t in json.load(f)["types"]] == [("Signal", ["Y", "t0", "dt"])]
    # Main, depuis sa face-avant : un signal d'une demi-seconde, et son spectre, une raie tous les 2 Hz.
    v, code, out, err = fini(lance(d, "Main", values={"v1": 200, "v2": 0.1}))
    assert code == 0 and err == "", err
    assert abs(v["v5"] - 200) < 0.5 and out.splitlines() == ["fréquence mesurée = " + out.split(" = ")[1].strip()]
    assert len(v["v3"]["f1"]) == 500 and v["v3"]["f2"] == 0 and v["v3"]["f3"] == 0.001 and max(abs(y) for y in v["v3"]["f1"]) < 1.6
    spectre = v["v4"]["f1"]
    assert len(spectre) == 251 and v["v4"]["f3"] == 2 and spectre.index(max(spectre)) == 100 and 0.9 < max(spectre) < 1.1
    # Constellation : quatre nuages autour de ±1 ± i ; ses points sont sur un graphe, la console n'en dit rien.
    v, code, out, err = fini(lance(d, "Constellation", values={"v1": 200, "v2": 0.05}))
    assert code == 0 and err == "" and out == "", (out[:300], err)
    assert len(v["v3"]) == 200 and all(abs(abs(re) - 1) < 0.4 and abs(abs(im) - 1) < 0.4 for re, im in v["v3"]), v["v3"][:5]
    assert len({(re > 0, im > 0) for re, im in v["v3"]}) == 4
    # Oscilloscope : à chaque tour un signal de 400 points, sa valeur efficace et sa crête, tracées.
    e = lance(d, "Oscilloscope", values={"v1": 50, "v2": 1, "v3": 0, "v4": False}, traced={"v6": 400, "v7": 400})
    try:
        v = e.attend(lambda x: x.get("v8", 0) >= 4)
        assert len(v["v5"]["f1"]) == 400 and v["v5"]["f3"] == 0.0001 and abs(v["v6"] - 0.7071) < 0.01 and abs(v["v7"] - 1) < 0.01
        assert e.regle("v2", 2) == OUI
        v = e.attend(lambda x: abs(x["v7"] - 2) < 0.01)
        assert abs(v["v6"] - 1.4142) < 0.02 and max(abs(y) for y in v["v5"]["f1"]) <= 2.0001
        assert e.regle("v4", True, latch=True) == OUI
        e.attend(lambda x: e.done)
        assert e.code == 0
    finally:
        code, out, err = e.finit(commande=None)
    assert code == 0 and err == "", err
    final = final_de(e)
    tours = final["values"]["v8"]
    assert out.splitlines() == ["tours = %d" % tours]
    for ident in ("v6", "v7"):
        part = final["trails"][ident]
        assert part["at"] == 0 and len(part["p"]) == 2 * tours, (ident, part["at"], len(part["p"]), tours)      # un point par tour
    cretes = final["trails"]["v7"]["p"][1::2]
    assert abs(cretes[0] - 1) < 0.01 and abs(cretes[-1] - 2) < 0.01 and all(abs(c - 1) < 0.01 or abs(c - 2) < 0.01 for c in cretes)
