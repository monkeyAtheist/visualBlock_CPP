"""La famille Système (0.48), au plus près du système : fl_system.h et system_transport.cpp seuls, sans Filaire autour.

  - hors de Windows, contre le système lui-même : ce que le banc dit de ce PC (son nom, le compte, le système, la
    mémoire, le processeur, la batterie, le temps depuis le démarrage, les disques) se compare à ce qu'en disent
    Python, /proc et /etc/os-release ; l'écran, le clavier, la souris, les fenêtres et la simulation lèvent l'erreur
    −13, avec leur message ;
  - la branche Windows, compilée et exécutée contre un faux Windows : le registre et la mémoire, les noms des touches
    et la disposition du clavier, la saisie simulée et son ordre, les boutons d'un gaucher, les fenêtres de la barre
    des tâches et les autres, ce que Windows fait « un peu plus tard », le premier plan et ses refus, les attentes des
    blocs ; puis un Windows 7, sans les fonctions de Windows 10 que la source cherche à la demande. Le faux Windows
    compte aussi les fautes de discipline de qui l'appelle (un processus jamais refermé, une file de saisie jamais
    rendue, une bibliothèque chargée sans le chemin du système…).

Chaque banc dit lui-même ce qu'il vérifie : tests/banc_systeme.cpp, tests/banc_systeme_windows.cpp.

    python3 -m pytest tests/test_systeme_transport.py
"""
import os
import platform
import pwd
import re
import socket
import subprocess

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
TRANSPORT = os.path.join(RESOURCES, "system_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]

posix = pytest.mark.skipif(os.name == "nt", reason="le banc compare ce PC à ce qu'en dit Linux")
faux_windows = pytest.mark.skipif(os.name == "nt", reason="le faux Windows remplace le vrai : sans objet sous Windows")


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


# --- contre le système lui-même ------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_systeme")
    return compile_(d, "banc", [os.path.join(HERE, "banc_systeme.cpp"), TRANSPORT], "-O1", "-g", *WARNINGS)


def valeurs(banc, cwd, *args):
    r = subprocess.run([banc, *args], capture_output=True, text=True, timeout=120, cwd=cwd, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, (r.stdout, r.stderr)
    return dict(line.split("=", 1) for line in r.stdout.splitlines())


def os_release():
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                key, _, value = line.strip().partition("=")
                if key == "PRETTY_NAME":
                    return value.strip("\"'")
    except OSError:
        pass
    u = os.uname()
    return f"{u.sysname} {u.release}"


def meminfo(key):
    with open("/proc/meminfo", encoding="utf-8") as f:
        for line in f:
            if line.startswith(key + ":"):
                return float(line.split()[1])
    return None


@posix
def test_ce_pc_contre_le_systeme(banc, tmp_path):
    """Ce PC tel que le disent les blocs, comparé à ce qu'en disent Python et le système : son nom sur le réseau, le
    compte qui exécute le programme, le système et sa version, rien de Windows."""
    v = valeurs(banc, tmp_path)
    assert v["nom"] == socket.gethostname()
    assert v["utilisateur"] == pwd.getpwuid(os.geteuid()).pw_name
    assert v["systeme"] == os_release()
    assert v["windows"] == "faux"


@posix
@pytest.mark.skipif(not os.path.exists("/proc/meminfo"), reason="sans /proc")
def test_memoire_et_processeur(banc, tmp_path):
    """La mémoire en Mo (celle de /proc/meminfo), sa part utilisée ; le processeur, ses processeurs logiques, et
    l'architecture du PC dite à la manière de Windows (x64, ARM64)."""
    v = valeurs(banc, tmp_path)
    total, disponible, utilisee = float(v["memoire"]), float(v["disponible"]), float(v["utilisee"])
    assert total == meminfo("MemTotal") / 1024
    assert 0 < disponible <= total
    assert abs(utilisee - (total - disponible) * 100 / total) < 1e-9
    assert int(float(v["coeurs"])) == os.sysconf("SC_NPROCESSORS_ONLN")
    machine = platform.machine()
    attendue = {"x86_64": "x64", "amd64": "x64", "aarch64": "ARM64", "arm64": "ARM64", "i686": "x86"}.get(machine, machine)
    if machine.startswith("arm") and machine != "arm64":
        attendue = "ARM"
    assert v["architecture"] == attendue
    with open("/proc/cpuinfo", encoding="utf-8") as f:
        noms = [line.split(":", 1)[1].strip() for line in f if line.split(":", 1)[0].strip() in ("model name", "Model", "Hardware")]
    if noms:
        assert v["processeur"] == noms[0]


@posix
def test_batterie_demarrage_et_disques(banc, tmp_path):
    """La batterie (aucune sur un serveur : niveau −1, sur secteur), le temps depuis le démarrage (celui de
    /proc/uptime), et les disques : la taille, et ce que ce programme peut encore écrire, celui du dossier courant
    pour un chemin vide."""
    v = valeurs(banc, tmp_path, "/")
    alimentation = "/sys/class/power_supply"
    batteries = []
    if os.path.isdir(alimentation):
        for n in os.listdir(alimentation):
            try:
                with open(os.path.join(alimentation, n, "type"), encoding="utf-8") as f:
                    if f.read().strip() == "Battery" and os.path.exists(os.path.join(alimentation, n, "capacity")):
                        batteries.append(n)
            except OSError:
                pass
    if not batteries:
        assert (v["batterie"], v["niveau"], v["secteur"]) == ("faux", "-1", "vrai")
    else:
        assert v["batterie"] == "vrai" and 0 <= int(float(v["niveau"])) <= 100
    if os.path.exists("/proc/uptime"):
        with open("/proc/uptime", encoding="utf-8") as f:
            assert abs(float(v["demarrage"]) - float(f.read().split()[0])) < 10
    s = os.statvfs("/")
    assert float(v["disque"]) == s.f_blocks * s.f_frsize / 2 ** 30
    assert abs(float(v["libre"]) - s.f_bavail * s.f_frsize / 2 ** 30) < 1
    c = os.statvfs(str(tmp_path))
    assert float(v["disque_courant"]) == c.f_blocks * c.f_frsize / 2 ** 30
    assert v["disque_absent"] == "-13 le chemin « /n'existe/pas » n'existe pas [banc]"


@posix
def test_hors_de_windows_l_erreur_13(banc, tmp_path):
    """L'écran, le clavier, la souris, les fenêtres et la simulation ne se font que sous Windows : ailleurs, l'erreur
    −13 le dit. Un nom de touche inconnu, un raccourci incomplet se disent d'abord ; « État de la fenêtre » ne lève
    rien pour un fil sans fenêtre, que les autres blocs refusent."""
    v = valeurs(banc, tmp_path)
    assert v["ecran"] == "-13 l'écran ne se lit que sous Windows [banc]"
    assert v["souris"] == "-13 la souris ne se lit que sous Windows [banc]"
    for k in ("touche", "touches", "attendre_touche"):
        assert v[k] == "-13 le clavier ne se lit que sous Windows [banc]", k
    for k in ("fenetres", "trouver", "attendre_fenetre", "premier_plan"):
        assert v[k] == "-13 les fenêtres ne se gèrent que sous Windows [banc]", k
    for k in ("taper", "appuyer", "deplacer_souris", "cliquer", "molette"):
        assert v[k] == "-13 le clavier et la souris ne se simulent que sous Windows [banc]", k
    inconnue = ("-13 touche inconnue : « Bidule » (une lettre, un chiffre, F1 à F24, Entrée, Échap, Espace, Tab, Retour arrière, Suppr, "
                "Ctrl, Maj, Alt, Win, Haut, Bas, Gauche, Droite, Début, Fin, Page préc., Page suiv., Pavé 0 à Pavé 9…) [banc]")
    assert v["touche_inconnue"] == inconnue and v["appuyer_inconnue"] == inconnue
    assert v["touche_caractere"] == "-13 la touche « , » se cherche dans la disposition du clavier, sous Windows seulement [banc]"
    assert v["touche_vide"] == "-13 aucune touche : le nom est vide [banc]"
    assert v["raccourci_incomplet"] == "-13 raccourci incomplet : « Ctrl++S » (« Ctrl+S », « Alt+F4 », « Entrée ») [banc]"
    aucune = "-13 aucune fenêtre sur ce fil : rien n'a été trouvé (« trouvée ? » le dit) [banc]"
    assert v["titre_sans_fenetre"] == aucune and v["fermer_sans_fenetre"] == aucune
    assert v["etat_sans_fenetre"] == "(rien)" and v["etat"] == "faux"
    assert v["aucune"] == "aucune fenêtre"


@posix
def test_clang_n_y_trouve_rien_a_redire(tmp_path):
    for source in (TRANSPORT, os.path.join(HERE, "banc_systeme.cpp")):
        r = subprocess.run(["clang++", "-std=c++17", "-O1", *WARNINGS, "-I", RESOURCES, "-fsyntax-only", source],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]


# --- la branche Windows, contre un faux Windows ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def banc_windows(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_systeme_windows")
    return compile_(d, "banc_windows", [os.path.join(HERE, "banc_systeme_windows.cpp")], "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic",
                    "-Wshadow", "-Werror", "-pthread", "-I", WINSTUB)


@faux_windows
@pytest.mark.parametrize("partie,au_moins", [("pc", 25), ("ecran", 4), ("touches", 80), ("texte", 6), ("souris", 25), ("fenetres", 55),
                                             ("premier_plan", 15), ("attentes", 50)])
def test_branche_windows(banc_windows, tmp_path, partie, au_moins):
    """La branche Windows de system_transport.cpp, exécutée, partie par partie :
      - pc : le nom (GetComputerNameExW sans le zéro final, GetUserNameW avec), Windows 11 que le registre dit encore
        « Windows 10 », la mémoire, le processeur et l'architecture du PC (un programme x64 émulé sur ARM64), la
        batterie d'un portable, d'un PC de bureau, d'un Windows qui ne sait pas, les disques et leurs erreurs ;
      - ecran : les vrais pixels, l'échelle, le programme déclaré attentif à l'échelle une seule fois ;
      - touches : les noms en français et en anglais, avec ou sans accents ; un caractère par la disposition du
        clavier (AZERTY : « ? » demande Maj, « € » AltGr) ; les raccourcis et ce qu'ils enfoncent d'office ; l'ordre de
        la saisie, d'un seul envoi, les touches étendues ; les touches enfoncées, Maj, Ctrl et Alt sans leur côté ;
      - texte : chaque caractère quelle que soit la disposition, les moitiés UTF-16, CR LF en une touche Entrée, les
        paquets de 512 saisies ;
      - souris : la position sur un écran à gauche du principal, les boutons d'un gaucher, cliquer, glisser, la molette ;
      - fenetres : celles de la barre des tâches (ni le bureau, ni les palettes, ni les applications suspendues, ni
        les cachées, sauf si on les demande), chercher par le titre, le programme, la classe, le rang ; déplacer et
        redimensionner (Windows le fait un peu plus tard), réduire, agrandir, cacher, une fenêtre gelée, renommer,
        fermer ;
      - premier_plan : SetForegroundWindow refusé au programme qui n'a pas reçu la dernière saisie, la touche Alt, la
        file de saisie partagée puis rendue, le refus qui se dit ;
      - attentes : les blocs de fl_system.h, leurs attentes (une touche, une fenêtre, sa fermeture, une pause entre
        les caractères) et leurs erreurs −13.
    Le banc échoue aussi si le faux Windows a compté une faute de discipline."""
    r = subprocess.run([banc_windows, partie], capture_output=True, text=True, timeout=300, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert "faute :" not in r.stdout, r.stdout
    assert bon(r) >= au_moins, r.stdout


@faux_windows
def test_branche_windows_sous_windows_7(banc_windows, tmp_path):
    """Un Windows 7 : ni l'échelle par écran (le programme se déclare attentif à l'ancienne), ni IsWow64Process2
    (l'architecture que voit le programme), ni DWMWA_CLOAKED (aucune fenêtre n'est dite suspendue)."""
    r = subprocess.run([banc_windows, "tout", "ancien"], capture_output=True, text=True, timeout=300, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert "faute :" not in r.stdout and bon(r) >= 260, r.stdout


@faux_windows
def test_branche_windows_entiere_plusieurs_fois(banc_windows, tmp_path):
    for _ in range(3):
        r = subprocess.run([banc_windows], capture_output=True, text=True, timeout=600, cwd=tmp_path, stdin=subprocess.DEVNULL)
        assert "faute :" not in r.stdout and bon(r) >= 260, r.stdout


@faux_windows
def test_branche_windows_sans_course_ni_faute_de_memoire(tmp_path):
    source = os.path.join(HERE, "banc_systeme_windows.cpp")
    exe = compile_(tmp_path, "win_tsan", [source], "-O1", "-g", "-fsanitize=thread", "-pthread", "-I", WINSTUB)
    r = subprocess.run([exe], capture_output=True, text=True, timeout=900, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and "ThreadSanitizer" not in r.stderr, (r.stdout[-800:], r.stderr[:4000])
    exe = compile_(tmp_path, "win_asan", [source], "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined",
                   "-pthread", "-I", WINSTUB)
    r = subprocess.run([exe], capture_output=True, text=True, timeout=900, cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert bon(r) >= 260 and r.stderr == "", r.stderr[:4000]


@faux_windows
def test_branche_windows_sans_avertissement(tmp_path):
    """La branche Windows se compile sans avertissement, conversions comprises, avec g++ et avec clang++."""
    src = tmp_path / "syntaxe.cpp"
    # Les en-têtes standard d'abord, puis _WIN32 : la source prend ses branches Windows, que servent les en-têtes factices.
    standard = ("algorithm", "cctype", "cerrno", "chrono", "cstdint", "cstdio", "cstdlib", "cstring", "ctime", "cwchar", "string", "utility",
                "vector")
    src.write_text("".join(f"#include <{h}>\n" for h in standard) + "#define _WIN32 1\n" f'#include "{TRANSPORT}"\n', encoding="utf-8")
    for compiler in ("g++", "clang++"):
        r = subprocess.run([compiler, "-std=c++17", *WARNINGS, "-I", RESOURCES, "-I", WINSTUB, "-fsyntax-only", str(src)],
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and r.stderr == "", (compiler, r.stderr[:6000])


@faux_windows
def test_sans_threads_ni_mutex_sous_windows():
    """MinGW aux fils « win32 » n'a pas toujours <thread> ni <mutex> : le transport n'en dépend pas (une variable
    statique pour ce qui se fait une fois)."""
    with open(TRANSPORT, encoding="utf-8") as f:
        source = f.read()
    with open(os.path.join(RESOURCES, "system_transport.h"), encoding="utf-8") as f:
        source += f.read()
    inclus = set(re.findall(r"^\s*#\s*include\s*<([^>]+)>", source, re.M))
    assert not inclus & {"thread", "mutex", "condition_variable", "future", "shared_mutex"}, inclus
