"""Les requêtes web (0.36), au plus près du système : web_transport.cpp seul, sans Filaire autour.

  - sous Linux et macOS, pour de vrai : la bibliothèque libcurl du système, chargée pendant l'exécution, contre
    le serveur d'essai (tests/serveur_web.py) sur l'interface locale, en HTTP et en HTTPS (un certificat
    auto-signé, fait pour l'occasion) ;
  - la branche Windows (WinHTTP), compilée et exécutée contre un faux WinHTTP qui en reproduit le comportement
    documenté, fait les requêtes pour de bon au même serveur d'essai, et compte les fautes de discipline de qui
    l'appelle (une poignée jamais rendue, une réponse lue avant d'être reçue, une taille de tampon fausse).

Les mêmes scènes pour les deux (tests/banc_web_scenes.h) : ce qu'un client doit savoir faire ne dépend pas de
ce qui fait les requêtes.

    python3 -m pytest tests/test_web_transport.py
"""
import os
import re
import shutil
import subprocess

import pytest

from harness import ROOT
from serveur_web import ServeurWeb

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
TRANSPORT = os.path.join(RESOURCES, "web_transport.cpp")
BANC = os.path.join(HERE, "banc_web.cpp")
BANC_WINDOWS = os.path.join(HERE, "banc_web_windows.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]

pytestmark = pytest.mark.skipif(os.name == "nt", reason="les bancs se compilent et se lancent comme sous Linux")


def compile_(dossier, nom, sources, *flags, compiler="g++"):
    exe = str(dossier / nom)
    r = subprocess.run([compiler, "-std=c++17", "-O1", "-g", *flags, "-pthread", "-I", RESOURCES, "-o", exe, *sources, "-ldl"], capture_output=True, text=True,
                       timeout=900)
    assert r.returncode == 0, r.stderr[:6000]
    return exe


def bon(r):
    """Le banc a fini par « ok (N vérifications) » : renvoie N."""
    m = re.search(r"^ok \((\d+) vérifications\)$", r.stdout, re.M)
    assert r.returncode == 0 and m, (r.returncode, r.stdout[-3000:], r.stderr[-3000:])
    return int(m.group(1))


@pytest.fixture(scope="module")
def certificat(tmp_path_factory):
    """Un certificat auto-signé pour 127.0.0.1 : un client qui vérifie doit le refuser."""
    if not shutil.which("openssl"):
        return None
    d = tmp_path_factory.mktemp("certificat")
    r = subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(d / "cle.pem"), "-out", str(d / "cert.pem"), "-days", "3",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return str(d / "cert.pem"), str(d / "cle.pem")


def lance(exe, tmp_path, certificat=None, *reste):
    """Le banc, contre le serveur d'essai (et son jumeau en HTTPS, si un certificat est donné)."""
    with ServeurWeb() as clair:
        if certificat:
            with ServeurWeb(*certificat) as chiffre:
                return subprocess.run([exe, clair.base, chiffre.base, *reste], capture_output=True, text=True, timeout=600, cwd=tmp_path, stdin=subprocess.DEVNULL)
        return subprocess.run([exe, clair.base, *reste], capture_output=True, text=True, timeout=600, cwd=tmp_path, stdin=subprocess.DEVNULL)


# --- libcurl, pour de vrai ------------------------------------------------------------------------------

def test_libcurl_contre_un_vrai_serveur(tmp_path, certificat):
    """Toutes les scènes, trois fois : les méthodes, les corps, les redirections, les délais, les échecs et leurs
    messages, l'abandon, les cookies, les connexions gardées, plusieurs fils à la fois, le HTTPS et son certificat,
    le proxy de l'environnement. Rien ne dépend d'un hasard d'ordonnancement, et rien ne reste derrière le banc."""
    exe = compile_(tmp_path, "banc", [BANC, TRANSPORT], *WARNINGS)
    for _ in range(3):
        r = lance(exe, tmp_path, certificat)
        assert bon(r) >= (120 if certificat else 105) and r.stderr == "", (r.stdout[-2000:], r.stderr[-2000:])
        assert "proxy : ok" in r.stdout
    assert sorted(os.listdir(tmp_path)) == ["banc"]


def test_libcurl_sans_faute_de_memoire_ni_course(tmp_path, certificat):
    """AddressSanitizer et UndefinedBehaviorSanitizer, puis ThreadSanitizer : aucun rapport."""
    exe = compile_(tmp_path, "banc_asan", [BANC, TRANSPORT], "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined")
    r = lance(exe, tmp_path, certificat)
    assert bon(r) >= 105 and r.stderr == "", r.stderr[:4000]
    exe = compile_(tmp_path, "banc_tsan", [BANC, TRANSPORT], "-fsanitize=thread")
    r = lance(exe, tmp_path, certificat)
    assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (r.stdout[-800:], r.stderr[:4000])


def test_clang_n_y_trouve_rien_a_redire(tmp_path):
    for source in (BANC, TRANSPORT):
        r = subprocess.run(["clang++", "-std=c++17", "-O1", *WARNINGS, "-pthread", "-I", RESOURCES, "-fsyntax-only", source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]


def test_sans_la_bibliotheque(tmp_path):
    """Une machine sans libcurl : le programme le dit, en disant quoi installer, au lieu de ne pas démarrer.
    (La bibliothèque est cherchée par son nom : un dossier de bibliothèques vide ne suffit pas à la cacher, mais
    un programme lié sans elle prouve qu'elle n'est demandée qu'à la première requête.)"""
    src = tmp_path / "sans.cpp"
    src.write_text('#include "web_transport.h"\n#include <cstdio>\nint main() { std::puts("parti sans rien charger"); return 0; }\n', encoding="utf-8")
    exe = compile_(tmp_path, "sans", [str(src), TRANSPORT], *WARNINGS)
    r = subprocess.run([exe], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout == "parti sans rien charger\n"
    # Il n'est pas lié à libcurl : elle n'est chargée qu'à la demande.
    r = subprocess.run(["ldd", exe], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "curl" not in r.stdout, r.stdout


# --- la branche Windows, contre un faux WinHTTP -------------------------------------------------------------

@pytest.fixture(scope="module")
def banc_windows(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_web_windows")
    return compile_(d, "banc_windows", [BANC_WINDOWS], "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror", "-I", WINSTUB)


@pytest.mark.parametrize("partie,au_moins", [("outils", 20), ("scenes", 80), ("windows", 25)])
def test_branche_windows(banc_windows, tmp_path, partie, au_moins):
    """La branche Windows de web_transport.cpp, exécutée : les mêmes scènes que libcurl, puis ce qui est propre à
    WinHTTP (le choix du proxy, ce qu'il reproche à un certificat, les redirections qu'il refuse, un Windows
    d'avant la 8.1). Le banc échoue aussi si le faux WinHTTP a compté une faute de discipline."""
    r = lance(banc_windows, tmp_path, None, partie)
    assert "faute :" not in r.stdout, r.stdout
    assert bon(r) >= au_moins + 1, r.stdout


def test_branche_windows_entiere_plusieurs_fois(banc_windows, tmp_path):
    for _ in range(3):
        r = lance(banc_windows, tmp_path)
        assert "faute :" not in r.stdout and bon(r) >= 140 and r.stderr == "", (r.stdout[-2000:], r.stderr[-2000:])


def test_branche_windows_sans_course_ni_faute_de_memoire(tmp_path):
    exe = compile_(tmp_path, "win_asan", [BANC_WINDOWS], "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", "-I", WINSTUB)
    r = lance(exe, tmp_path)
    assert bon(r) >= 140 and r.stderr == "", r.stderr[:4000]
    exe = compile_(tmp_path, "win_tsan", [BANC_WINDOWS], "-fsanitize=thread", "-I", WINSTUB)
    r = lance(exe, tmp_path)
    assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (r.stdout[-800:], r.stderr[:4000])


def test_branche_windows_sans_avertissement(tmp_path):
    """La branche Windows se compile sans avertissement, conversions comprises, avec g++ et avec clang++."""
    src = tmp_path / "syntaxe.cpp"
    # Les en-têtes standard d'abord, puis _WIN32 : la source prend sa branche Windows, que servent les en-têtes factices.
    standard = ("algorithm", "cctype", "chrono", "cstddef", "cstdint", "cstring", "exception", "memory", "stdexcept", "string", "utility", "vector")
    src.write_text("".join(f"#include <{h}>\n" for h in standard) + "#define _WIN32 1\n" f'#include "{TRANSPORT}"\n', encoding="utf-8")
    for compiler in ("g++", "clang++"):
        r = subprocess.run([compiler, "-std=c++17", *WARNINGS, "-I", RESOURCES, "-I", WINSTUB, "-fsyntax-only", str(src)], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and r.stderr == "", (compiler, r.stderr[:6000])
