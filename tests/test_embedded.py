"""Les ressources embarquées dans l'exécutable doivent correspondre aux fichiers web/, resources/
et examples/. Si ce test échoue : relancer « filaire embed . src/embedded_assets.cpp » puis recompiler.

    python3 -m pytest tests/test_embedded.py
"""
import os
import subprocess

from harness import BINARY, ROOT


def test_ressources_embarquees_a_jour(tmp_path):
    out = tmp_path / "embedded_assets.cpp"
    subprocess.run([BINARY, "embed", ROOT, str(out)], check=True, capture_output=True, timeout=60)
    with open(os.path.join(ROOT, "src", "embedded_assets.cpp"), encoding="utf-8") as f:
        current = f.read()
    # Comparés à part : sur deux textes de plusieurs mégaoctets, pytest mettrait des minutes à
    # chercher la différence à afficher.
    same = out.read_text(encoding="utf-8") == current
    assert same, "src/embedded_assets.cpp n'est plus à jour : relancer « filaire embed . src/embedded_assets.cpp » puis recompiler"


def test_pas_de_produits_de_build_dans_les_exemples():
    for base, dirs, _ in os.walk(os.path.join(ROOT, "examples")):
        assert "build" not in dirs, f"dossier de build oublié dans {base}"
