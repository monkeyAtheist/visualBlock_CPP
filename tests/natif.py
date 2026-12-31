"""Jouer sur un vrai Windows des suites écrites pour Linux. Un greffon de pytest, et de quoi le lancer en morceaux :

    python -X utf8 tests/natif.py [--a-la-fois 4] [--dossier <essais>] test_debogage.py:4 test_ui_debogage.py:4[:<expression -k>]

Il faut : l'outil compilé par build.bat à la racine du dépôt (ou FILAIRE), g++ de MinGW-w64 dans le PATH (ou FILAIRE_GXX), un Python
avec pytest et playwright. Les suites de l'éditeur se jouent dans l'Edge du poste, sans fenêtre (FILAIRE_CHROMIUM pour un autre).
Tout ce qui s'écrit reste dans le dossier des essais : ni les réglages de l'utilisateur, ni ses projets ne sont touchés.

Ce que le greffon change aux essais, et rien d'autre : le nom d'un exécutable finit par « .exe » ; aucun n'ouvre de console ; g++ se
passe de libdl et prend la bibliothèque du réseau ; « dlopen » est celui d'un petit en-tête ; un programme se tue par l'API de
Windows ; ce qui attendait dix secondes attend une minute, et ce qui en attendait une, trois, parce qu'un antivirus peut retenir un
programme neuf une demi-minute, et celui qu'il lance autant. Ce qui n'a pas de sens ici (TSan, clang++, le faux Windows) est sauté,
et le dit.
"""
import concurrent.futures
import ctypes
import os
import re
import shutil
import subprocess
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)

# --- ce que les essais croient trouver -----------------------------------------------------------------------------------------

DLFCN = r"""// dlopen, dlsym, dlclose, pour les programmes cibles que les essais écrivent.
#pragma once
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <string>
#define RTLD_NOW 2
inline void* dlopen(const char* chemin, int)
{
    std::string c = chemin;                                             // …/libLib.so : ici, …/Lib.dll
    const std::size_t nom = c.find_last_of("/\\") + 1;
    if (c.size() > 3 && c.compare(c.size() - 3, 3, ".so") == 0) c = c.substr(0, nom) + c.substr(nom + 3, c.size() - nom - 6) + ".dll";
    return reinterpret_cast<void*>(LoadLibraryA(c.c_str()));
}
inline void* dlsym(void* dll, const char* nom) { return reinterpret_cast<void*>(GetProcAddress(static_cast<HMODULE>(dll), nom)); }
inline int dlclose(void* dll) { return FreeLibrary(static_cast<HMODULE>(dll)) ? 0 : 1; }
"""

SAUTES = {
    "test_une_bulle_ouverte_avant_que_le_programme_reponde": "une bibliothèque préchargée (LD_PRELOAD) y retient le programme",
    "test_sans_avertissement": "g++ et clang++ de Linux, et le faux Windows",
    "test_sans_course": "TSan n'existe pas sous Windows",
    "test_cmake": "CMake y prendrait un autre compilateur",
}


def commande(args):
    """La commande d'un essai, telle que Windows la comprend."""
    if not isinstance(args, (list, tuple)):
        return args
    args = [os.fspath(a) for a in args]
    if args[0] in ("g++", "gcc"):
        args = [shutil.which(args[0]) or args[0], *(a for a in args[1:] if a != "-ldl" and not a.startswith("-Wl,-rpath"))]
        args = [os.path.join(os.path.dirname(a), "Lib.lib") if os.path.basename(a) == "libLib.a" else a for a in args]
        if "-c" not in args and any(a.endswith((".cpp", ".c")) for a in args):
            args.append("-lws2_32")
    elif not args[0].lower().endswith(".exe") and os.path.isfile(args[0] + ".exe"):
        args[0] += ".exe"
    return args


def processus():
    """Les programmes qui tournent, ceux que l'on a le droit de lire : {identifiant: chemin}."""
    k32, trouve = ctypes.WinDLL("kernel32", use_last_error=True), {}
    k32.OpenProcess.restype = ctypes.c_void_p
    ids, pris = (ctypes.c_uint32 * 8192)(), ctypes.c_uint32()
    k32.K32EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(pris))
    for pid in ids[:pris.value // 4]:
        h = k32.OpenProcess(0x1000, False, pid)                         # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            nom, n = ctypes.create_unicode_buffer(2048), ctypes.c_uint32(2048)
            if k32.QueryFullProcessImageNameW(ctypes.c_void_p(h), 0, nom, ctypes.byref(n)):
                trouve[pid] = nom.value
            k32.CloseHandle(ctypes.c_void_p(h))
    return trouve


def tue(outil, nom):
    """Le programme meurt d'un coup, sans rien dire (tests/test_debogage.py)."""
    exe = os.path.normcase(os.path.realpath(os.path.join(outil.workspace, nom, "build", "bin", nom + ".exe")))
    [pid] = [p for p, chemin in processus().items() if os.path.normcase(os.path.realpath(chemin)) == exe]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k32.OpenProcess(1, False, pid))                 # PROCESS_TERMINATE
    assert h and k32.TerminateProcess(h, 9), ctypes.get_last_error()
    k32.CloseHandle(h)


# --- le greffon ------------------------------------------------------------------------------------------------------------------

if __name__ != "__main__":
    import pytest

    class Popen(subprocess.Popen):
        def __init__(self, args, *reste, **options):
            options.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
            super().__init__(commande(args), *reste, **options)

    subprocess.Popen = Popen

    try:
        from playwright.sync_api import Page, expect

        PATIENCE = 60_000
        expect.set_options(timeout=PATIENCE)
        d_office = Page.set_default_timeout
        Page.set_default_timeout = lambda page, timeout: d_office(page, max(timeout, PATIENCE))
    except ImportError:                                                 # les suites de l'éditeur ne se joueront pas
        pass

    def pytest_collection_modifyitems(items):
        for item in items:
            nom = item.originalname
            if nom in SAUTES:
                item.add_marker(pytest.mark.skip(reason=SAUTES[nom]))
        d = sys.modules.get("test_debogage")
        if d:
            d.tue = tue
            d.Debogueur.attend.__defaults__ = (180,)
            # « cmd /c "a" "b" » perd ses guillemets du dehors : il en faut une paire de plus.
            d.HOTE = d.HOTE.replace('std::system(("\\"" + ', 'std::system(("\\"\\"" + ').replace('argv[1] + "\\"").c_str())', 'argv[1] + "\\"\\"").c_str())')

    @pytest.fixture(autouse=True)
    def windows_natif(request, monkeypatch, tmp_path_factory):
        nom = request.node.originalname
        if "cible" in nom:                                              # leurs programmes cibles prennent <dlfcn.h>
            d = tmp_path_factory.mktemp("dlfcn")
            (d / "dlfcn.h").write_text(DLFCN, encoding="utf-8")
            monkeypatch.setenv("CPLUS_INCLUDE_PATH", str(d))
        if nom == "test_dans_une_bibliotheque":                         # à la place de rpath
            monkeypatch.setenv("PATH", str(request.getfixturevalue("tmp_path") / "Lib" / "build" / "bin") + os.pathsep + os.environ["PATH"])


# --- le lanceur ------------------------------------------------------------------------------------------------------------------

def edge():
    for base in ("ProgramFiles(x86)", "ProgramFiles"):
        exe = os.path.join(os.environ.get(base, ""), "Microsoft", "Edge", "Application", "msedge.exe")
        if os.path.isfile(exe):
            return exe
    return ""


def principal(args):
    options = {"--a-la-fois": "4", "--dossier": os.path.join(os.path.dirname(RACINE), "essais")}
    while args and args[0] in options:
        options[args[0]] = args[1]
        args = args[2:]
    dossier = os.path.abspath(options["--dossier"])
    journaux = os.path.join(dossier, "journaux")
    os.makedirs(journaux, exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": ICI, "PYTHONDONTWRITEBYTECODE": "1"}
    env.setdefault("FILAIRE", os.path.join(RACINE, "filaire-console.exe"))
    env.setdefault("FILAIRE_CHROMIUM", edge())
    env.setdefault("FILAIRE_DEV", "0")                                  # les ressources que l'outil embarque, celles de l'utilisateur
    gxx = env.get("FILAIRE_GXX") or shutil.which("g++")
    if not gxx:
        sys.exit("g++ n'est ni dans le PATH ni dans FILAIRE_GXX")
    env["PATH"] = os.path.dirname(gxx) + os.pathsep + env["PATH"]

    def pour(k):
        """L'environnement d'un morceau : ses fichiers temporaires et les réglages de l'outil dans son dossier à lui."""
        ici = os.path.join(dossier, f"m{k}")
        os.makedirs(os.path.join(ici, "tmp"), exist_ok=True)
        return ici, {**env, "TEMP": os.path.join(ici, "tmp"), "TMP": os.path.join(ici, "tmp"), "LOCALAPPDATA": os.path.join(ici, "local"), "APPDATA": os.path.join(ici, "roaming")}

    pytest_ = [sys.executable, "-X", "utf8", "-m", "pytest", "-p", "natif", "-p", "no:cacheprovider", "--no-header", "-q"]
    travaux = []
    for a in args:
        suite, n, k = (a.split(":", 2) + ["", ""])[:3]
        choix = ["-k", k] if k else []
        r = subprocess.run([*pytest_, "--collect-only", os.path.join("tests", suite), *choix], cwd=RACINE, env=pour("collecte")[1], capture_output=True, text=True, encoding="utf-8", errors="replace")
        noms = [ligne.strip() for ligne in r.stdout.splitlines() if "::" in ligne and not ligne.startswith(("ERROR", "E "))]
        if not noms:
            print(suite, ": rien à jouer", r.stdout[-1500:], r.stderr[-1500:], flush=True)
        for i in range(int(n or 1)):
            if noms[i::int(n or 1)]:
                travaux.append((len(travaux), f"{suite} {i + 1}/{n or 1}", noms[i::int(n or 1)]))

    def joue(t):
        k, nom, noms = t
        ici, e = pour(k)
        debut = time.time()
        journal = os.path.join(journaux, re.sub(r"[^\w.]+", "-", nom) + ".log")
        with open(journal, "w", encoding="utf-8") as f:
            code = subprocess.run([*pytest_, "--durations=0", f"--basetemp={os.path.join(ici, 'b')}", *noms], cwd=RACINE, env=e, stdout=f, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW).returncode
        with open(journal, encoding="utf-8", errors="replace") as f:
            return nom, code, time.time() - debut, f.read()

    debut, passes, echecs = time.time(), 0, 0
    with concurrent.futures.ThreadPoolExecutor(int(options["--a-la-fois"])) as pool:
        for fait in concurrent.futures.as_completed([pool.submit(joue, t) for t in travaux]):
            nom, code, duree, dit = fait.result()
            m = re.search(r"(\d+) passed", dit)
            passes += int(m[1]) if m else 0
            print(f"{nom:32s} {'bon' if code == 0 else 'ECHEC'} {duree:4.0f} s  {(dit.strip().splitlines() or ['(rien)'])[-1]}", flush=True)
            if code:
                echecs += 1
                print("\n".join(ligne[:260] for ligne in dit.splitlines() if re.match(r"^(FAILED|ERROR|E  |>)", ligne))[:4000], flush=True)
    print(f"total : {passes} essais bons, {echecs} morceaux en échec, {time.time() - debut:.0f} s", flush=True)
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
