"""L'éditeur d'un fichier de code, sans navigateur : les gestes du clavier (web/js/editkeys.js), l'annulation
(web/js/edithistory.js), chercher et remplacer (web/js/search.js), ce qu'un texte C ou C++ définit et où mène « Aller à la
définition » (web/js/outline.js), les branches d'un #if, les modèles d'un fichier neuf (web/js/skeletons.js). Le travail est
fait par tests/code.test.mjs, sous Node ; la page elle-même : tests/test_ui_code_textuel.py.

    python3 -m pytest tests/test_code_textuel.py
"""
import shutil
import subprocess

import pytest

from harness import ROOT


def test_les_modules_sans_page():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/code.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("code : gestes, annulation, recherche, "), r.stdout
