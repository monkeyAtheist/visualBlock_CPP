"""Les liaisons (0.35, 0.36), au plus près du système : fl_link.h et link_transport.cpp seuls, sans Filaire autour.

  - sous Linux et macOS, contre le système lui-même : TCP et UDP sur l'interface locale, pipes nommés,
    programmes lancés (par une commande, ou sans interpréteur par leurs arguments), port série par un
    pseudo-terminal, tâches et travaux en arrière-plan, attente sur plusieurs connexions ;
  - la branche Windows, compilée et exécutée contre un faux Windows qui reproduit le comportement documenté
    des opérations « overlapped », des pipes nommés, du port série et des programmes lancés, qui relit les
    lignes de commande comme le fait la bibliothèque C de Microsoft, et qui compte les fautes de discipline
    de qui l'appelle ;
  - les octets (fl_bytes.h), contre les valeurs de référence des sommes de contrôle.

Chaque banc dit lui-même ce qu'il vérifie : tests/banc_liaisons.cpp, tests/banc_liaisons_windows.cpp,
tests/banc_octets.cpp.

    python3 -m pytest tests/test_liaisons_transport.py
"""
import os
import re
import subprocess
import sys
import time

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
TRANSPORT = os.path.join(RESOURCES, "link_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]

posix = pytest.mark.skipif(os.name == "nt", reason="le banc parle au système par ses appels POSIX")


def compile_(tmp_path, name, sources, *flags, compiler="g++"):
    exe = str(tmp_path / name)
    r = subprocess.run([compiler, "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, *sources], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:6000]
    return exe


def bon(r):
    """Le banc a fini par « ok (N vérifications) » : renvoie N."""
    m = re.search(r"^ok \((\d+) vérifications\)$", r.stdout, re.M)
    assert r.returncode == 0 and m, (r.returncode, r.stdout[-3000:], r.stderr[-3000:])
    return int(m.group(1))


# --- contre le système lui-même ------------------------------------------------------------------------

@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_liaisons")
    return compile_(d, "banc", [os.path.join(HERE, "banc_liaisons.cpp"), TRANSPORT], "-O1", "-g", *WARNINGS, "-pthread")


@posix
@pytest.mark.parametrize("partie,au_moins", [("tcp", 160), ("pipes", 25), ("programmes", 100), ("serie", 25), ("udp", 20),
                                             ("taches", 250), ("arriere", 2000)])
def test_banc_contre_le_systeme(banc, tmp_path, partie, au_moins):
    """Chaque partie du banc, seule : elle ne compte pas sur ce qu'une autre aurait laissé."""
    r = subprocess.run([banc, partie], capture_output=True, text=True, timeout=300, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert bon(r) >= au_moins, r.stdout


@posix
def test_banc_entier_plusieurs_fois(banc, tmp_path):
    """Tout le banc, à la suite, trois fois : rien ne dépend d'un hasard d'ordonnancement, et rien ne reste
    derrière lui (un port encore tenu, un fichier de socket, un programme lancé)."""
    for _ in range(3):
        r = subprocess.run([banc], capture_output=True, text=True, timeout=600, cwd=tmp_path, stdin=subprocess.DEVNULL)
        assert bon(r) >= 3250, r.stdout
    assert os.listdir(tmp_path) == []


@posix
def test_un_travail_en_arriere_plan_ne_retient_pas_le_programme(banc, tmp_path):
    """Le programme finit pendant qu'un « Recevoir dans une file » attend encore un programme qui dort trois
    secondes : il sort tout de suite, sans erreur."""
    # La sortie d'erreur va dans un fichier : le programme lancé en hérite, et il vit trois secondes de plus que
    # le banc (fermer la liaison ne l'arrête pas). Par un pipe, c'est sa fin à lui qu'on attendrait.
    erreurs = tmp_path / "erreurs.txt"
    t0 = time.time()
    with open(erreurs, "w", encoding="utf-8") as f:
        r = subprocess.run([banc, "sortie"], stdout=subprocess.PIPE, stderr=f, text=True, timeout=60, cwd=tmp_path, stdin=subprocess.DEVNULL)
    duree = time.time() - t0
    assert r.returncode == 0 and r.stdout == "sortie : ok\n" and erreurs.read_text(encoding="utf-8") == "", (r.returncode, r.stdout)
    assert duree < 2.0, duree


@posix
def test_banc_sans_course_de_donnees(tmp_path):
    """ThreadSanitizer sur tout le banc : aucun rapport."""
    exe = compile_(tmp_path, "banc_tsan", [os.path.join(HERE, "banc_liaisons.cpp"), TRANSPORT], "-O1", "-g", "-fsanitize=thread", "-pthread")
    for args in ([], ["sortie"]):
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=900, cwd=tmp_path, stdin=subprocess.DEVNULL)
        assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (args, r.stdout[-800:], r.stderr[:4000])


@posix
def test_banc_sans_faute_de_memoire(tmp_path):
    """AddressSanitizer et UndefinedBehaviorSanitizer sur tout le banc : aucun rapport, aucune fuite."""
    exe = compile_(tmp_path, "banc_asan", [os.path.join(HERE, "banc_liaisons.cpp"), TRANSPORT], "-O1", "-g",
                   "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", "-pthread")
    r = subprocess.run([exe], capture_output=True, text=True, timeout=900, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert bon(r) >= 3000 and r.stderr == "", r.stderr[:4000]


@posix
def test_clang_n_y_trouve_rien_a_redire(tmp_path):
    for source in (os.path.join(HERE, "banc_liaisons.cpp"), TRANSPORT):
        r = subprocess.run(["clang++", "-std=c++17", "-O1", *WARNINGS, "-pthread", "-I", RESOURCES, "-fsyntax-only", source],
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]


def test_sans_les_taches(tmp_path):
    """fl_link.h se compile aussi dans un programme sans tâche (FLRT_TASKS absent), où les travaux en
    arrière-plan n'existent pas : un programme qui lit et écrit une liaison n'emporte pas les fils d'exécution."""
    src = tmp_path / "sans.cpp"
    src.write_text('#include "fl_link.h"\n#include <cstdio>\n'
                   "int main()\n{\n"
                   '    const flrt::Link p = flrt::link_process_start("echo bonjour", "", false, "essai");\n'
                   "    std::string ligne;\n    bool fermee = false;\n"
                   '    const bool tard = flrt::link_read_line(p, "lf", 5000, ligne, fermee, "essai");\n'
                   '    std::printf("[%s] %d %d\\n", ligne.c_str(), int(tard), int(fermee));\n'
                   "    flrt::link_close(p);\n"
                   "    return 0;\n}\n", encoding="utf-8")
    for compiler in ("g++", "clang++"):
        exe = compile_(tmp_path, "sans_" + compiler.strip("+"), [str(src), TRANSPORT], "-O1", *WARNINGS, compiler=compiler)
        if os.name != "nt":
            r = subprocess.run([exe], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            assert r.returncode == 0 and r.stdout == "[bonjour] 0 0\n", (r.stdout, r.stderr)
    # Et les travaux en arrière-plan n'y sont pas : s'en servir sans les tâches ne se compile pas.
    src.write_text('#include "fl_link.h"\nint main() { flrt::link_background_stop(flrt::Link(), "essai"); return 0; }\n', encoding="utf-8")
    r = subprocess.run(["g++", "-std=c++17", "-fsyntax-only", "-I", RESOURCES, str(src)], capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and "link_background_stop" in r.stderr


# --- la branche Windows, contre un faux Windows ------------------------------------------------------------

faux_windows = pytest.mark.skipif(os.name == "nt", reason="le faux Windows remplace le vrai : sans objet sous Windows")


@pytest.fixture(scope="module")
def banc_windows(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_liaisons_windows")
    return compile_(d, "banc_windows", [os.path.join(HERE, "banc_liaisons_windows.cpp")], "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic",
                    "-Wshadow", "-Werror", "-pthread", "-I", WINSTUB)


@faux_windows
@pytest.mark.parametrize("partie,au_moins", [("serie", 45), ("pipes", 50), ("programmes", 30), ("arguments", 30)])
def test_branche_windows(banc_windows, tmp_path, partie, au_moins):
    """La branche Windows de link_transport.cpp, exécutée : port série, pipes nommés, programmes lancés par
    une commande, programmes lancés sans interpréteur (0.36 : la ligne de commande relue comme le fait la
    bibliothèque C de Microsoft, le bloc d'environnement, la sortie d'erreur dans un fichier). Le banc échoue
    aussi si le faux Windows a compté une faute de discipline (deux lectures à la fois sur un handle, un
    handle fermé avec une opération en cours ou jamais fermé, un bout de pipe hérité à tort, un bloc
    d'environnement mal trié)."""
    r = subprocess.run([banc_windows, partie], capture_output=True, text=True, timeout=300, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert "faute :" not in r.stdout, r.stdout
    assert bon(r) >= au_moins, r.stdout


@faux_windows
def test_branche_windows_entiere_plusieurs_fois(banc_windows, tmp_path):
    for _ in range(3):
        r = subprocess.run([banc_windows], capture_output=True, text=True, timeout=600, cwd=tmp_path, stdin=subprocess.DEVNULL)
        assert "faute :" not in r.stdout and bon(r) >= 170, r.stdout


@faux_windows
def test_branche_windows_sans_course_ni_faute_de_memoire(tmp_path):
    source = os.path.join(HERE, "banc_liaisons_windows.cpp")
    exe = compile_(tmp_path, "win_tsan", [source], "-O1", "-g", "-fsanitize=thread", "-pthread", "-I", WINSTUB)
    r = subprocess.run([exe], capture_output=True, text=True, timeout=900, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (r.stdout[-800:], r.stderr[:4000])
    exe = compile_(tmp_path, "win_asan", [source], "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined",
                   "-pthread", "-I", WINSTUB)
    r = subprocess.run([exe], capture_output=True, text=True, timeout=900, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert bon(r) >= 170 and r.stderr == "", r.stderr[:4000]


@faux_windows
def test_branche_windows_sans_avertissement(tmp_path):
    """La branche Windows entière (les sockets comprises, que le faux Windows n'exécute pas) se compile sans
    avertissement, conversions comprises, avec g++ et avec clang++."""
    src = tmp_path / "syntaxe.cpp"
    # Les en-têtes standard d'abord, puis _WIN32 : la source prend ses branches Windows, que servent les en-têtes factices.
    standard = ("algorithm", "atomic", "cctype", "chrono", "cstddef", "cstdint", "cstdio", "cstring", "memory", "mutex", "stdexcept",
                "string", "thread", "utility", "vector")
    src.write_text("".join(f"#include <{h}>\n" for h in standard) + "#define _WIN32 1\n"
                   f'#include "{TRANSPORT}"\n', encoding="utf-8")
    for compiler in ("g++", "clang++"):
        r = subprocess.run([compiler, "-std=c++17", *WARNINGS, "-pthread", "-I", RESOURCES, "-I", WINSTUB, "-fsyntax-only", str(src)],
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and r.stderr == "", (compiler, r.stderr[:6000])


# --- les octets ----------------------------------------------------------------------------------------

def test_octets(tmp_path):
    """fl_bytes.h : extraits, hexadécimal, nombres en octets et retour, sommes de contrôle contre leurs valeurs
    de référence (« 123456789 »), une trame Modbus, une phrase NMEA."""
    exe = compile_(tmp_path, "octets", [os.path.join(HERE, "banc_octets.cpp")], "-O1", "-g", *WARNINGS, "-fsanitize=address,undefined",
                   "-fno-sanitize-recover=undefined")
    r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
    assert bon(r) >= 50 and r.stderr == "", (r.stdout, r.stderr)
    r = subprocess.run(["clang++", "-std=c++17", *WARNINGS, "-I", RESOURCES, "-fsyntax-only", os.path.join(HERE, "banc_octets.cpp")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
