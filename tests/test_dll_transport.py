"""Les bibliothèques (DLL) des programmes générés (0.49), au plus près du système : fl_dll.h et dll_transport.cpp seuls,
sans Filaire autour.

  - hors de Windows, contre le chargeur du système (dlopen) : une bibliothèque trouvée à côté du programme, par un chemin
    relatif ou absolu, ou là où le système cherche (libm) ; chargée, déchargée, rechargée ; ce qui ne se charge pas, et
    pourquoi (introuvable, pas une bibliothèque, une dépendance qui manque, une fonction absente) ; les tailles de
    tampons, les échecs et les codes du système ; les chaînes (UTF-8, UTF-32, coupées entre deux caractères) ; plusieurs
    tâches au premier appel, et pendant les chargements et déchargements ;
  - la branche Windows, compilée et exécutée contre un faux Windows : l'ordre de recherche (le dossier du programme,
    System32, Windows, le PATH), LoadLibraryExW et ses barres obliques inverses, les erreurs de Windows et leurs textes en
    français, SetErrorMode toujours rendu, les pages de codes (UTF-8 et ANSI). Le faux Windows compte aussi les fautes de
    qui l'appelle (une barre oblique dans un chemin, SetErrorMode jamais rendu…).

Chaque banc dit lui-même ce qu'il vérifie : tests/banc_dll.cpp, tests/banc_dll_windows.cpp.

    python3 -m pytest tests/test_dll_transport.py
"""
import os
import re
import shutil
import subprocess

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
TRANSPORT = os.path.join(RESOURCES, "dll_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
SANITIZERS = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]

pytestmark = pytest.mark.skipif(os.name == "nt", reason="le banc charge des bibliothèques Linux ; le faux Windows remplace le vrai")

COMPILERS = [c for c in ("g++", "clang++") if shutil.which(c)]


def compile_(exe, sources, *flags, compiler="g++"):
    r = subprocess.run([compiler, "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, *sources, "-ldl"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:6000]
    return exe


def bon(r):
    """Le banc a fini sans échec : rend le nombre de vérifications."""
    m = re.search(r"^verifications=(\d+)\nechecs=0$", r.stdout, re.M)
    assert r.returncode == 0 and m, (r.returncode, r.stdout[-3000:], r.stderr[-3000:])
    return int(m.group(1))


@pytest.fixture(scope="module")
def dossier(tmp_path_factory):
    """Le dossier du banc : bin/ (le banc, libpres.so à côté de lui, sous/libsous.so, libfaux.so qui n'en est pas une,
    libdep.so dont une dépendance manque), et ailleurs/libmesure.so (le chemin absolu)."""
    d = tmp_path_factory.mktemp("dll")
    for sub in ("bin/sous", "ailleurs", "dep"):
        os.makedirs(d / sub)
    so = str(d / "ailleurs" / "libmesure.so")
    subprocess.run(["gcc", "-shared", "-fPIC", "-O1", "-o", so, os.path.join(HERE, "dll_essai", "mesure.c")], check=True, capture_output=True, timeout=120)
    shutil.copy(so, d / "bin" / "libpres.so")
    shutil.copy(so, d / "bin" / "sous" / "libsous.so")
    (d / "bin" / "libfaux.so").write_text("Ceci n'est pas une bibliothèque partagée, seulement un fichier texte qui en porte le nom.\n" * 4, encoding="utf-8")
    (d / "dep" / "manque.c").write_text("int manque(void) { return 1; }\n", encoding="utf-8")
    (d / "dep" / "dep.c").write_text("int manque(void);\nint dep(void) { return manque() + 1; }\n", encoding="utf-8")
    subprocess.run(["gcc", "-shared", "-fPIC", "-o", str(d / "dep" / "libmanque.so"), str(d / "dep" / "manque.c")], check=True, timeout=120)
    subprocess.run(["gcc", "-shared", "-fPIC", "-o", str(d / "bin" / "libdep.so"), str(d / "dep" / "dep.c"), "-L", str(d / "dep"), "-lmanque"],
                   check=True, timeout=120)
    os.remove(d / "dep" / "libmanque.so")   # la dépendance manque désormais
    return d


def lance(exe, d, *args, env=None):
    e = dict(os.environ)
    e.pop("LD_LIBRARY_PATH", None)
    e.update(env or {})
    # Le dossier courant n'est pas celui du programme : un chemin relatif se lit d'abord depuis celui du programme.
    return subprocess.run([exe, str(d / "ailleurs" / "libmesure.so"), *args], capture_output=True, text=True, timeout=300, cwd=str(d), env=e)


@pytest.mark.parametrize("compiler", COMPILERS)
def test_contre_le_systeme(dossier, compiler):
    exe = compile_(str(dossier / "bin" / f"banc_{compiler}"), [os.path.join(HERE, "banc_dll.cpp"), TRANSPORT], "-O1", "-g", "-DFLRT_TASKS", "-pthread",
                   *WARNINGS, compiler=compiler)
    total = 0
    for part in ("chargement", "erreurs", "chaines", "taches"):
        total += bon(lance(exe, dossier, part))
    assert total >= 65
    assert bon(lance(exe, dossier)) == total


def test_contre_le_systeme_avec_asan_et_ubsan(dossier):
    exe = compile_(str(dossier / "bin" / "banc_asan"), [os.path.join(HERE, "banc_dll.cpp"), TRANSPORT], "-O1", "-g", "-DFLRT_TASKS", "-pthread", *SANITIZERS)
    assert bon(lance(exe, dossier, env={"ASAN_OPTIONS": "detect_leaks=0", "UBSAN_OPTIONS": "print_stacktrace=1"})) >= 65


def test_les_taches_avec_tsan(dossier):
    """Plusieurs tâches au premier appel d'une fonction, puis des chargements et déchargements de plusieurs tâches à la
    fois : ThreadSanitizer n'y voit aucune course."""
    exe = compile_(str(dossier / "bin" / "banc_tsan"), [os.path.join(HERE, "banc_dll.cpp"), TRANSPORT], "-O1", "-g", "-DFLRT_TASKS", "-pthread",
                   "-fsanitize=thread")
    r = lance(exe, dossier, "taches", env={"TSAN_OPTIONS": "halt_on_error=1"})
    assert "ThreadSanitizer" not in r.stderr, r.stderr[-4000:]
    assert bon(r) >= 4


@pytest.mark.parametrize("compiler", COMPILERS)
def test_faux_windows(dossier, compiler):
    exe = compile_(str(dossier / "bin" / f"faux_{compiler}"), [os.path.join(HERE, "banc_dll_windows.cpp")], "-O1", "-g", "-I", WINSTUB, *WARNINGS,
                   compiler=compiler)
    total = 0
    for part in ("chargement", "erreurs", "chaines"):
        total += bon(lance(exe, dossier, part))
    assert total >= 36
    assert bon(lance(exe, dossier)) == total


def test_faux_windows_avec_asan_et_ubsan(dossier):
    exe = compile_(str(dossier / "bin" / "faux_asan"), [os.path.join(HERE, "banc_dll_windows.cpp")], "-O1", "-g", "-I", WINSTUB, *SANITIZERS)
    assert bon(lance(exe, dossier, env={"ASAN_OPTIONS": "detect_leaks=0"})) >= 36
