"""Un panneau et des onglets sur la face-avant d'un VI, dans le cœur (après la 0.62) : ce qu'un VI en enregistre — deux
décors qui contiennent d'autres éléments (« panel », « tabs »), ce qu'un élément dit de son conteneur (« in ») et de son
onglet (« page »), le format 48 — ; ce que le cœur écarte à la lecture ; ce que le programme à IHM en porte à sa page
(panel.json), et qu'il s'exécute comme avant.

Le dessin, les onglets qui changent et les gestes de l'éditeur sont dans tests/test_ui_face_conteneurs.py.

    python3 -m pytest tests/test_face_conteneurs.py
"""
import json
import os
import re

from harness import Server
from test_core import cli, program_output
from test_face_avant import boucle, genere, projet
from test_ihm import PAGE, avec_ihm, panel_de

PANNEAU = {"id": "d1", "kind": "panel", "name": "Panneau1", "x": 40, "y": 40, "w": 260, "h": 220, "text": "Réglages"}
ONGLETS = {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 340, "y": 40, "w": 360, "h": 260, "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "total"}], "side": "left",
           "pageVar": "pas"}
# Un panneau et ce qu'il contient ; des onglets, un élément sur chacun, un texte qui ne dit pas le sien, un panneau dans un
# onglet et un élément dans ce panneau.
ELEMENTS = [
    PANNEAU, {"var": "gain", "in": "d1", "x": 20, "y": 20}, {"var": "arreter", "in": "d1", "x": 20, "y": 100},
    ONGLETS, {"var": "produit", "in": "d2", "page": "mesures", "x": 20, "y": 20}, {"var": "total", "in": "d2", "page": "total", "x": 20, "y": 20},
    {"id": "d3", "kind": "text", "name": "Texte1", "in": "d2", "x": 20, "y": 100, "text": "Note"},
    {"id": "d4", "kind": "panel", "name": "Panneau2", "in": "d2", "page": "total", "x": 20, "y": 140, "w": 200, "h": 80},
    {"var": "memo", "in": "d4", "x": 10, "y": 10},
]


def relu(srv, vi, projet_="P"):
    """Ce que le cœur garde de la face-avant d'un VI : il le lit, l'enregistre, et le rend."""
    code, res = srv.get(f"/api/vi?project={projet_}&vi={vi}")
    assert code == 200, res
    code, saved = srv.post("/api/vi/save", {"project": projet_, "vi": vi, "data": res})
    assert code == 200, saved
    return srv.get(f"/api/vi?project={projet_}&vi={vi}")[1].get("panel", {}).get("items", [])


def fichier(d, vi):
    with open(os.path.join(d, vi + ".vi.json"), encoding="utf-8") as f:
        return f.read()


def test_format_48_et_modele(tmp_path):
    """Un panneau, des onglets, et ce qui est posé dedans s'enregistrent avec la face-avant, un élément par ligne, tels
    qu'on les a réglés : le VI passe alors au format 48. Un panneau vide y suffit ; un cadre et un texte n'y suffisent
    pas, ni un élément qui se dit dans un cadre — un cadre ne contient rien, et ce qu'il dit est écarté. Un panneau sans
    ID en reçoit un, « Panneau1 », comme un texte et un cadre (tests/test_proprietes.py). Le projet se vérifie comme
    avant : les conteneurs ne changent rien au diagramme."""
    noeuds, fils, variables, _ = boucle()
    cadre = [{"id": "d1", "kind": "frame", "name": "Cadre1", "x": 10, "y": 10, "w": 200, "h": 100, "text": "Cadre"},
             {"id": "d2", "kind": "text", "name": "Texte1", "x": 20, "y": 20, "text": "Note"}]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables, ELEMENTS), "Cadre": (noeuds, fils, variables, cadre), "Vide": (noeuds, fils, variables, [{"id": "d1", "kind": "panel"}]),
                          "Dedans": (noeuds, fils, variables, [*cadre, {"var": "gain", "in": "d1", "page": "x", "x": 5, "y": 6}])})
    with Server(workspace=str(tmp_path)) as srv:
        assert relu(srv, "Main") == ELEMENTS
        assert relu(srv, "Cadre") == cadre and relu(srv, "Vide") == [{"id": "d1", "kind": "panel", "name": "Panneau1"}]
        assert relu(srv, "Dedans") == [*cadre, {"var": "gain", "x": 5, "y": 6}]
    texte = fichier(d, "Main")
    assert json.loads(texte)["format"] == 48
    assert ('  "panel": {"items": [\n'
            '    {"id": "d1", "kind": "panel", "name": "Panneau1", "x": 40, "y": 40, "w": 260, "h": 220, "text": "Réglages"},\n'
            '    {"var": "gain", "in": "d1", "x": 20, "y": 20},\n'
            '    {"var": "arreter", "in": "d1", "x": 20, "y": 100},\n'
            '    {"id": "d2", "kind": "tabs", "name": "Onglets1", "x": 340, "y": 40, "w": 360, "h": 260, "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "total"}], '
            '"side": "left", "pageVar": "pas"},\n'
            '    {"var": "produit", "in": "d2", "page": "mesures", "x": 20, "y": 20},\n'
            '    {"var": "total", "in": "d2", "page": "total", "x": 20, "y": 20},\n'
            '    {"id": "d3", "kind": "text", "name": "Texte1", "in": "d2", "x": 20, "y": 100, "text": "Note"},\n'
            '    {"id": "d4", "kind": "panel", "name": "Panneau2", "in": "d2", "page": "total", "x": 20, "y": 140, "w": 200, "h": 80},\n'
            '    {"var": "memo", "in": "d4", "x": 10, "y": 10}\n'
            '  ]},\n  "diagram": {') in texte
    assert json.loads(fichier(d, "Vide"))["format"] == 48
    assert json.loads(fichier(d, "Cadre"))["format"] == 42 and json.loads(fichier(d, "Dedans"))["format"] == 42
    code, out = cli("check", d)
    assert code == 0 and "4 VI, aucune erreur" in out, out


def test_ce_que_des_onglets_enregistrent(tmp_path):
    """Des onglets gardent leurs « pages » : chacune un nom qui convient — une lettre, puis des lettres sans accent, des
    chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire » —, une fois, cent au plus, et un titre s'il
    dit quelque chose. Le côté de leur barre ne s'écrit que s'il n'est pas en haut. La variable de l'onglet montré doit
    être une variable du VI, ou une variable globale posée sur sa face-avant. Le reste est écarté ; ce qui n'est pas des
    onglets garde ses réglages tels quels, même de ces noms. Des onglets sans ID en reçoivent un, dans l'ordre du
    fichier : « Onglets1 », « Onglets2 »…"""
    noeuds, fils, variables, _ = boucle()
    pages = [{"id": "a", "title": "A"}, {"id": "a", "title": "encore"}, {"id": "9b"}, {"id": "b c"}, {"id": "é"}, {"id": "Filaire1"}, {"id": "x" * 41}, {"id": "x" * 40, "title": ""},
             {"id": "c-d_2", "title": 12}, {"title": "sans nom"}, "texte", 7, None, {"id": 3}]
    gardees = [{"id": "a", "title": "A"}, {"id": "x" * 40}, {"id": "c-d_2"}]
    onglets = lambda n, **k: {"id": f"t{n}", "kind": "tabs", **k}                                     # noqa: E731
    elements = [onglets(1, pages=pages, side="top", pageVar="pas"), onglets(2, pages=[{"id": f"p{k}"} for k in range(130)], side="bottom", pageVar="inconnue"),
                onglets(3, pages="texte", side="diagonal", pageVar=12), onglets(4, pages=[], side="none", pageVar=""), onglets(5, side="right", pageVar="g1"),
                onglets(6, side="left", pageVar="g2"), {"global": "g1", "x": 1, "y": 2},
                {"id": "c1", "kind": "frame", "pages": [1], "side": "top", "pageVar": "rien"}, {"var": "gain", "side": "top", "pages": "x", "pageVar": 4}]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables, elements)})
    with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "globals": [{"id": "g1", "name": "consigne", "type": "i32", "default": 0}, {"id": "g2", "name": "autre", "type": "i32", "default": 0}]}, f)
    with Server(workspace=str(tmp_path)) as srv:
        lus = relu(srv, "Main")
    assert [it.pop("name", None) for it in lus] == [*(f"Onglets{k}" for k in range(1, 7)), None, "Cadre1", None]
    assert lus[0] == onglets(1, pages=gardees, pageVar="pas")
    assert lus[1] == onglets(2, pages=[{"id": f"p{k}"} for k in range(100)], side="bottom")
    assert lus[2] == onglets(3) and lus[3] == onglets(4, side="none")
    assert lus[4] == onglets(5, side="right", pageVar="g1") and lus[5] == onglets(6, side="left")           # « g2 » n'est pas posée
    assert lus[6:] == elements[6:]
    assert json.loads(fichier(d, "Main"))["format"] == 48


def test_ce_qui_ne_tient_pas_est_ecarte(tmp_path):
    """Un élément n'est dans un conteneur que si celui-ci est un panneau ou des onglets de la même face-avant ; pas dans
    lui-même, ni dans ce qu'il contient : des deux qui se disent l'un dans l'autre, le premier de la liste y est, le
    second reste sur la feuille. Huit conteneurs au plus l'un dans l'autre : celui qui en aurait un neuvième autour de
    lui revient sur la feuille, avec ce qu'il contient. Un onglet ne se dit que dans des onglets qui l'ont. Ce qui ne
    tient pas est écarté à la lecture, et le reste de l'élément est gardé."""
    noeuds, fils, variables, _ = boucle()
    p = lambda n, **k: {"id": f"p{n}", "kind": "panel", **k}                                          # noqa: E731
    elements = [
        {"var": "gain", "in": "nulle part", "page": "a", "x": 1, "y": 2},                  # un conteneur qui n'existe pas
        {"var": "pas", "in": "c1", "x": 3, "y": 4}, {"id": "c1", "kind": "frame"},        # un cadre ne contient rien
        {"var": "total", "in": 12, "x": 5}, {"var": "tours", "in": "", "y": 6},
        p(1, **{"in": "p1"}),                                                              # dans lui-même
        p(2, **{"in": "p3"}), p(3, **{"in": "p2"}),                                        # l'un dans l'autre : le premier y est
        {"id": "t1", "kind": "tabs", "pages": [{"id": "a"}, {"id": "b"}]},
        {"var": "produit", "in": "t1", "page": "b"}, {"var": "arreter", "in": "t1", "page": "z"}, {"var": "memo", "in": "p2", "page": "a"}, {"var": "seuil", "page": "a"},
        # Dix panneaux l'un dans l'autre : q0 sur la feuille, q1 dans q0… q8 a huit conteneurs autour de lui ; q9 en aurait neuf.
        *[{"id": f"q{k}", "kind": "panel", **({"in": f"q{k - 1}"} if k else {})} for k in range(10)],
        {"id": "x1", "kind": "text", "in": "q9", "text": "dans q9"},
    ]
    d = projet(tmp_path, {"Main": (noeuds, fils, variables, elements)})
    with Server(workspace=str(tmp_path)) as srv:
        lus = relu(srv, "Main")
    attendus = [
        {"var": "gain", "x": 1, "y": 2}, {"var": "pas", "x": 3, "y": 4}, {"id": "c1", "kind": "frame"}, {"var": "total", "x": 5}, {"var": "tours", "y": 6},
        p(1), p(2, **{"in": "p3"}), p(3),
        {"id": "t1", "kind": "tabs", "pages": [{"id": "a"}, {"id": "b"}]},
        {"var": "produit", "in": "t1", "page": "b"}, {"var": "arreter", "in": "t1"}, {"var": "memo", "in": "p2"}, {"var": "seuil"},
        *[{"id": f"q{k}", "kind": "panel", **({"in": f"q{k - 1}"} if 0 < k < 9 else {})} for k in range(10)],
        {"id": "x1", "kind": "text", "in": "q9", "text": "dans q9"},
    ]
    noms = {it["id"]: it.pop("name") for it in lus if "id" in it}
    assert noms == {"c1": "Cadre1", "t1": "Onglets1", "x1": "Texte1", **{f"p{k}": f"Panneau{k}" for k in (1, 2, 3)}, **{f"q{k}": f"Panneau{k + 4}" for k in range(10)}}
    assert lus == attendus, [(a, b) for a, b in zip(lus, attendus) if a != b]
    assert json.loads(fichier(d, "Main"))["format"] == 48


def test_le_programme_les_porte_a_sa_page(tmp_path):
    """Le programme dont cette face-avant est l'IHM en porte les éléments à sa page tels que le cœur les a lus
    (panel.json) : c'est elle qui pose chaque élément dans son conteneur et fait vivre les onglets — aucun module de plus
    pour cela. Le VI se compile et s'exécute comme avant, seul ou dans son programme."""
    d = projet(tmp_path, {"Main": boucle([*ELEMENTS, {"var": "tours", "in": "perdu", "x": 400, "y": 320}])}, nom="Classeur")
    avec_ihm(d, {"on": True, "zone": {"x": 0, "y": 0, "w": 740, "h": 400}, "stop": "arreter"})
    assert cli("gen", d)[0] == 0
    panel = panel_de(genere(d, "main.cpp"))
    assert panel["items"] == [*ELEMENTS, {"var": "tours", "x": 400, "y": 320}]
    assert re.findall(r"^// (\S+)$", genere(d, "fl_ihm_page.cpp"), re.M) == PAGE     # les fichiers de la page : ceux d'avant
    code, out = cli("run", d, "--sans-ihm", "--", "--arreter=true")
    assert code == 0 and program_output(out) == ["produit = 0", "tours = 1", "total = 101"], out
    code, out = cli("run", d, "--face", "Main", "--", "--arreter=true", "--pas=5")
    assert code == 0 and program_output(out) == ["produit = 0", "tours = 1", "total = 105"], out
