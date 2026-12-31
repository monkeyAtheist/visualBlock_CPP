"""L'éditeur de code (0.31), sans navigateur : le découpage du C++ (web/js/cpp.js), l'aperçu des macros
(web/js/preproc.js), dont les expansions sont comparées à celles de g++ -E, et les contrôles des
macros et du code (web/js/macrocheck.js). Le travail est fait par tests/editeur.test.mjs, sous Node, qui essaie aussi
ce que l'onglet « IHM » calcule sans la page : ses langages (web/js/weblang.js), le programme simulé de l'aperçu
(web/js/simulation.js), la page d'une vue reprise à la main (web/js/viewpage.js), la géométrie d'un dessin — aligner,
répartir, donner la même taille, ce qu'une face-avant fait aussi — (web/js/viewgeom.js) ; l'ID d'un élément et les
onglets d'une face-avant (web/js/doc.js) ; et ce que la page d'un programme calcule aussi : l'échelle d'un élément gradué
et l'apparence réglée d'un élément (web/js/scale.js), les chiffres à sept segments et l'heure d'une horloge
(web/js/shapes.js), les lignes et les colonnes d'un tableur (web/js/table.js), les branches d'un arbre (web/js/tree.js), ce
qu'un explorateur montre d'un dossier et les sortes de fichiers d'un champ (web/js/files.js) ; l'IHM d'un projet textuel, ce
que porte un élément et une constante de ui.h qui change de nom (web/js/codeui.js).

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
