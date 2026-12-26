"""La bibliothèque d'instruments (0.30) : les profils intégrés, les profils personnels du workspace, leur
vérification ; et les fonctions de la page qui écrivent les commandes (tests/instruments.test.mjs).

    python3 -m pytest tests/test_instruments.py
"""
import copy
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_core import node, program_output, run_project, wire
from test_variables import const, show

BUILTIN = {"scpi.generic": 100, "feeltech.fy6900": 44, "owon.xdm2041": 55, "metrix.dox2040": 20}


@pytest.mark.parametrize("dev", [True, False])
def test_profils_integres(dev):
    """Les profils intégrés, lus des ressources embarquées (ou du dossier source en mode dev), et valides."""
    with Server(dev=dev) as srv:
        code, data = srv.get("/api/instruments")
        assert code == 200, data
        assert {p["id"]: len(p["commands"]) for p in data["builtin"]} == BUILTIN
        assert data["custom"] == [] and data["workspace"] == srv.workspace
        assert srv.request("GET", "/api/instruments", token=False)[0] == 403


def test_profils_personnels_et_verifications():
    with Server() as srv:
        data = srv.get("/api/instruments")[1]
        save = lambda p, replace=False: srv.post("/api/instruments/save", {"workspace": data["workspace"], "profile": p, "replace": replace})  # noqa: E731
        profile = copy.deepcopy(next(p for p in data["builtin"] if p["id"] == "feeltech.fy6900"))
        code, r = save(profile)
        assert code == 400 and "intégré, et ne se modifie pas" in r["error"]
        profile["id"] = "banc.fy6900"
        profile["commands"] = profile["commands"][:3]
        assert save(profile)[0] == 200
        code, r = save(profile)
        assert code == 400 and "porte déjà l'identifiant" in r["error"]
        profile["name"] = "Générateur du banc"
        assert save(profile, True)[0] == 200
        assert srv.get("/api/instruments")[1]["custom"] == [profile]
        with open(os.path.join(srv.workspace, ".instruments.json"), encoding="utf-8") as f:
            assert json.load(f) == [profile]
        # Chaque faute est refusée, avec ce qui ne va pas.
        faults = [
            (lambda p: p["commands"][0].__setitem__("template", "WMW{absent}"), "{absent}, qui n'est pas un paramètre déclaré"),
            (lambda p: p["commands"].append(copy.deepcopy(p["commands"][0])), "identifiant déjà pris"),
            (lambda p: p["commands"][0].update(verification="candidate", allowExecution=True), "ne peut pas être déclarée exécutable"),
            (lambda p: p.__setitem__("schemaVersion", 2), "format inconnu"),
            (lambda p: p.__setitem__("id", "Majuscules"), "identifiant incorrect"),
            (lambda p: p["commands"][2]["parameters"].append({"name": "x", "type": "number"}), "« x » n'apparaît pas dans le modèle"),
            (lambda p: p["commands"][2]["parameters"][0].pop("values"), "une énumération doit donner ses valeurs"),
            (lambda p: p["commands"][0].__setitem__("response", {"mode": "peut-être"}), "response.mode"),
            (lambda p: p.__setitem__("sources", {"manuel": 3}), "doit être un texte"),
        ]
        for spoil, why in faults:
            bad = copy.deepcopy(profile)
            spoil(bad)
            code, r = save(bad, True)
            assert code == 400 and why in r["error"], (why, r)
        assert srv.get("/api/instruments")[1]["custom"] == [profile]
        # Le workspace doit être celui de l'outil ; un profil intégré ne se supprime pas.
        assert srv.post("/api/instruments/delete", {"workspace": "ailleurs", "id": profile["id"]})[0] == 409
        code, r = srv.post("/api/instruments/delete", {"workspace": data["workspace"], "id": "feeltech.fy6900"})
        assert code == 400 and "un profil intégré ne se supprime pas" in r["error"]
        assert srv.post("/api/instruments/delete", {"workspace": data["workspace"], "id": profile["id"]})[0] == 200
        assert srv.get("/api/instruments")[1]["custom"] == []


def test_bibliotheque_du_workspace(tmp_path):
    """Les profils personnels restent avec leur workspace ; un fichier abîmé est signalé, pas écrasé."""
    ws = tmp_path / "ws"
    with Server(workspace=str(ws)) as srv:
        data = srv.get("/api/instruments")[1]
        profile = copy.deepcopy(data["builtin"][0])
        profile["id"] = "mon.profil"
        assert srv.post("/api/instruments/save", {"workspace": data["workspace"], "profile": profile})[0] == 200
    with Server(workspace=str(ws)) as srv:
        assert srv.get("/api/instruments")[1]["custom"] == [profile]
    with Server() as srv:
        assert srv.get("/api/instruments")[1]["custom"] == []
    (ws / ".instruments.json").write_text("{ pas du json", encoding="utf-8")
    with Server(workspace=str(ws)) as srv:
        code, r = srv.get("/api/instruments")
        assert code == 400, r
    assert (ws / ".instruments.json").read_text(encoding="utf-8") == "{ pas du json"


def test_commande_en_constante_et_en_formater(tmp_path):
    """Ce que la bibliothèque pose dans un VI se compile et écrit la commande : une constante, et un
    « Formater » dont les entrées sont les paramètres (les 14 chiffres du FY6900 compris)."""
    nodes = [const("f", "f64", 1000, 20, 20), node("fmt", "format", 200, 20, format="SOUR:FREQ %.15g"), show("s1", 400, 20),
             const("u", "f64", 1000000000, 20, 80), node("fy", "format", 200, 80, format="WMF%014.0f\\n"), node("len", "str.length", 400, 80),
             show("s2", 550, 80), const("q", "string", "MEAS1?", 20, 140), show("s3", 400, 140)]
    wires = [wire(1, ("f", "out"), ("fmt", "v1")), wire(2, ("fmt", "out"), ("s1", "x")), wire(3, ("u", "out"), ("fy", "v1")),
             wire(4, ("fy", "out"), ("len", "s")), wire(5, ("len", "out"), ("s2", "x")), wire(6, ("q", "out"), ("s3", "x"))]
    code, out, _ = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert sorted(program_output(out)) == ["18", "MEAS1?", "SOUR:FREQ 1000"]   # WMF, 14 chiffres, LF : 18 caractères


def test_fonctions_de_la_page():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/instruments.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip().endswith("ok")
