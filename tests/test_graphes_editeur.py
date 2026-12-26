"""Les graphes dans l'éditeur (0.60), sans navigateur : ce qu'un type permet de tracer (un nombre, un tableau, une
matrice, des complexes, un signal, des abscisses et des ordonnées, des points), les courbes d'une valeur, les échelles
et leurs graduations, l'allègement d'une longue courbe, le point sous le pointeur, la trace d'un graphe déroulant, les
valeurs en colonnes (web/js/plot.js). Le travail est fait par tests/graphes.test.mjs, sous Node.

    python3 -m pytest tests/test_graphes_editeur.py
"""
import shutil
import subprocess

import pytest

from harness import ROOT


def test_types_courbes_echelles_et_trace():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/graphes.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    last = r.stdout.strip().splitlines()[-1]
    assert last.startswith("graphes : ") and last.endswith(" contrôles, types, courbes, échelles, allègement, pointeur, trace, colonnes."), last
    assert int(last.split()[2]) >= 149, last
