"""L'éditeur de code (0.31), sans navigateur : le découpage du C++ (web/js/cpp.js), l'aperçu des macros
(web/js/preproc.js), dont les expansions sont comparées à celles de g++ -E, et les contrôles des
macros et du code (web/js/macrocheck.js). Le travail est fait par tests/editeur.test.mjs, sous Node.

    python3 -m pytest tests/test_editeur.py
"""
import shutil
import subprocess

import pytest

from harness import ROOT


def test_decoupage_apercu_et_controles():
    if not shutil.which("node"):
        pytest.skip("Node.js absent")
    r = subprocess.run(["node", "tests/editeur.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    last = r.stdout.strip().splitlines()[-1]
    assert last.startswith("éditeur : découpage, ") and last.endswith(", contrôles"), last
    if shutil.which("g++"):
        assert "(comparées à g++ -E)" in last, last
