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


def nom_abime(nom):
    """Le vrai nom, si celui-ci est de l'UTF-8 relu dans une page de code de Windows ; sinon None."""
    for page in ("cp850", "cp437", "cp1252"):
        try:
            vrai = nom.encode(page).decode("utf-8")
        except UnicodeError:
            continue
        if vrai != nom:
            return vrai
    return None


def test_un_nom_abime_se_reconnait():
    for nom in ("écrire.vi.json", "Étalonnable", "Voltmètre", "Améliorations.txt", "cœur", "Main.vi.json"):
        assert nom_abime(nom) is None
        if not nom.isascii():
            assert nom_abime(nom.encode("utf-8").decode("cp850")) == nom


def test_les_noms_de_fichiers_accentues_sont_intacts():
    """Une archive extraite sous Windows sans que ses noms soient dits en UTF-8 donne « ├®crire » pour « écrire » :
    les exemples ne compilent plus. Renommer les fichiers, et ne surtout pas ré-embarquer avec ces noms."""
    abimes = []
    for dossier in ("docs", "examples", "resources", "src", "tests", "tools", "web"):
        for base, dirs, noms in os.walk(os.path.join(ROOT, dossier)):
            for nom in dirs + noms:
                vrai = nom_abime(nom)
                if vrai:
                    abimes.append(f"{os.path.relpath(os.path.join(base, nom), ROOT)} : devrait être « {vrai} »")
    assert not abimes, "noms de fichiers abîmés :\n" + "\n".join(abimes)
