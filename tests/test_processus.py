"""Le lancement d'un programme par l'outil (src/process.cpp) : l'environnement qu'il donne à l'enfant. Les variables de plus
de la commande remplacent celles du même nom, et n'en laissent jamais deux ; ses dossiers passent devant le PATH, celui de
l'outil ou celui que ses variables donnent. Le même banc (tests/banc_processus.cpp) passe sous Wine dans
tests/test_windows.py, où les noms ne tiennent pas compte de la casse et où Windows veut son bloc trié.

    python3 -m pytest tests/test_processus.py
"""
import os
import subprocess

from harness import ROOT

BANC = os.path.join(ROOT, "tests", "banc_processus.cpp")
SOURCES = [os.path.join(ROOT, "src", source) for source in ("process.cpp", "util.cpp")]


def attendu(chemin, sep=":"):
    """Ce que le banc écrit, quand le PATH de l'outil est « chemin » et que BANC_HERITEE vaut « héritée »."""
    return "\n".join([
        "== rien de plus : 0", "BANC_HERITEE=héritée (1)", "BANC_NEUVE=(absente) (0)",
        "== des variables de plus : 0", "BANC_NEUVE=un = deux (1)", "BANC_HERITEE=remplacée (1)", "BANC_VIDE= (1)", "BANC_AUTRE=(absente) (0)",
        "== des dossiers en tête du PATH : 0", f"PATH=premier dossier{sep}second{sep}{chemin} (1)", "BANC_HERITEE=héritée (1)",
        "== un PATH remplacé, puis un dossier devant : 0", f"PATH=devant{sep}à la place (1)", "AAA_BANC=la première (1)", "ZZZ_BANC=la dernière (1)",
        "== deux fois la même : 0", "BANC_NEUVE=deux (1)", ""])


def test_l_environnement_de_l_enfant(tmp_path):
    exe = str(tmp_path / "banc")
    r = subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror", "-o", exe, BANC, *SOURCES, "-pthread"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:3000]
    env = dict(os.environ, BANC_HERITEE="héritée")
    r = subprocess.run([exe], capture_output=True, text=True, env=env, timeout=60)
    assert (r.returncode, r.stderr) == (0, "")
    assert r.stdout == attendu(env["PATH"])


def test_un_programme_cherche_dans_les_dossiers_de_la_commande(tmp_path):
    """Un nom sans chemin se cherche d'abord dans les dossiers que la commande met en tête du PATH, dans leur ordre, puis dans
    le PATH de l'outil."""
    source = tmp_path / "cherche.cpp"
    source.write_text("""
#include <cstdio>
#include "../src/process.h"
int main(int argc, char** argv)
{
    fl::Command cmd;
    cmd.exe = argv[1];
    cmd.pathPrepend = argc > 2 ? argv[2] : "";
    std::string out;
    const int code = fl::runCapture(cmd, out);
    std::printf("%d %s", code, out.c_str());
    return 0;
}
""".replace("../src", os.path.join(ROOT, "src")), encoding="utf-8")
    exe = str(tmp_path / "cherche")
    r = subprocess.run(["g++", "-std=c++17", "-o", exe, str(source), *SOURCES, "-pthread"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:3000]
    for dossier in ("un", "deux", "trois"):
        (tmp_path / dossier).mkdir()
    for dossier in ("deux", "trois"):
        outil = tmp_path / dossier / "mon-outil"
        outil.write_text(f"#!/bin/sh\necho {dossier}\n", encoding="utf-8")
        outil.chmod(0o755)
    un, deux, trois = (str(tmp_path / dossier) for dossier in ("un", "deux", "trois"))

    def lance(nom, *dossiers, path="/usr/bin:/bin"):
        return subprocess.run([exe, nom, ":".join(dossiers)], capture_output=True, text=True, env=dict(os.environ, PATH=path), timeout=60).stdout

    assert lance("mon-outil", un, deux, trois) == "0 deux\n"
    assert lance("mon-outil", trois, deux) == "0 trois\n"
    assert lance("mon-outil", un, path=deux + ":/usr/bin:/bin") == "0 deux\n"
    assert lance("mon-outil", un) == "-1 programme introuvable : « mon-outil »"
