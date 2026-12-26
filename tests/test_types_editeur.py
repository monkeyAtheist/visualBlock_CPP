"""Les types dans l'éditeur (0.39), sans navigateur : les entiers de 8 à 64 bits, le flottant simple et les
énumérations du projet (web/js/types.js), les cas d'une condition sur une énumération (web/js/structures.js), les
constantes typées et les nœuds d'une énumération (web/js/blocks.js) ; les classes (0.41) et leurs nœuds ; l'héritage
(0.44). Le travail est fait par tests/types.test.mjs, sous Node.

    python3 -m pytest tests/test_types_editeur.py
"""
import shutil
import subprocess

import pytest

from harness import ROOT


def test_entiers_enumerations_et_cas():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/types.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    last = r.stdout.strip().splitlines()[-1]
    assert last.startswith("types : ") and last.endswith(" contrôles, entiers, énumérations, conditions, constantes, classes, héritage, surcharge, opérateurs, membres de classe, fenêtres, images, caméra et vidéo, sons, dictionnaires, spécialisation, appareil BLE"), last
