"""Banc d'essai des fonctions du runtime : un petit programme C++ qui inclut les en-têtes de resources/
(fl_runtime.h, fl_text.h, fl_files.h), compilé sans le moindre avertissement par g++ et par clang++,
puis exécuté. Ses lignes de sortie se comparent à ce que calcule Python.

Variante Windows : _WIN32 est défini après les en-têtes standard, et le programme fournit des doublures
des fonctions de Windows que le runtime appelle (voir WINDOWS_BENCH dans test_console.py).
"""
import os
import shutil
import subprocess

import pytest

from harness import ROOT

RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(ROOT, "tests", "winstub")
FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]


# FILAIRE_BANC_SAN=1 : le banc est compilé avec ASan et UBSan, et s'arrête à la première faute.
SANITIZE = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"] if os.environ.get("FILAIRE_BANC_SAN") else []


def compile_bench(tmp_path, source, name="banc", extra=()):
    """Compile le programme (g++ ; clang++ en vérifie aussi la syntaxe). Rend le chemin de l'exécutable."""
    if not shutil.which("g++"):
        pytest.skip("g++ absent")
    path = tmp_path / f"{name}.cpp"
    path.write_text(source, encoding="utf-8")
    exe = tmp_path / name
    flags = [*FLAGS, "-I", RESOURCES, "-I", WINSTUB, *extra]
    r = subprocess.run(["g++", *flags, *SANITIZE, str(path), "-o", str(exe)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    if shutil.which("clang++"):
        r = subprocess.run(["clang++", *flags, "-fsyntax-only", str(path)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
    return exe


def run_bench(exe, *args, stdin=None, env=None, cwd=None):
    """Exécute le banc ; rend (code de sortie, lignes écrites)."""
    r = subprocess.run([str(exe), *args], input=stdin, capture_output=True, text=True, timeout=120,
                       env=env, cwd=cwd, encoding="utf-8")
    return r.returncode, r.stdout.splitlines() + ([r.stderr] if r.stderr else [])


def cpp_bytes(data):
    """Littéral C++ d'une suite d'octets : std::string("…", n). Tout ce qui n'est pas de l'ASCII
    imprimable s'écrit en octal, sur trois chiffres : rien n'y dépend de l'encodage du source."""
    out = []
    for b in data:
        c = chr(b)
        out.append(c if 0x20 <= b < 0x7f and c not in '"\\?' else f"\\{b:03o}")
    return 'std::string("' + "".join(out) + f'", {len(data)})'


def cpp_string(text):
    """Littéral C++ d'une chaîne Python, en UTF-8."""
    return cpp_bytes(text.encode("utf-8"))
