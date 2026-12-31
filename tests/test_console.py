"""Console : saisie au clavier et commandes du système (0.9).

Les blocs « Demander… », « Afficher sans retour à la ligne », « Attendre la touche Entrée », « Exécuter une
commande » et « Lancer une commande », exécutés pour de bon ; l'entrée standard transmise au programme par
« filaire run » et par l'API de l'éditeur ; et les branches Windows du runtime, compilées ici contre des
doublures des fonctions de Windows.

    python3 -m pytest tests/test_console.py
"""
import os
import shutil
import subprocess
import time

import pytest

from harness import BINARY, DEV_ARGS, ROOT, Server
from test_arrays import strict
from test_core import make_project, node, program_output, wire
from test_structures import generated, struct
from test_variables import const, show


def run_with_input(d, text, *args):
    """« filaire run » sur le projet, « text » sur son entrée standard. Renvoie (code, sortie)."""
    r = subprocess.run([BINARY, "run", *DEV_ARGS, d, *args], input=text, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def ask(nid, kind, prompt, y):
    """Une invite constante, un bloc « Demander… », et l'affichage de ce qu'il rend. Renvoie (nœuds, fils)."""
    k = int(nid[1:])
    nodes = [const(f"n{k + 1}", "string", prompt, 20, y), node(nid, "console.ask_" + kind, 200, y), show(f"n{k + 2}", 420, y)]
    wires = [wire(k + 1, (f"n{k + 1}", "out"), (nid, "p")), wire(k + 2, (nid, "out"), (f"n{k + 2}", "x"))]
    return nodes, wires


def dialogue():
    """Quatre demandes, puis leurs réponses affichées : texte, nombre, entier, oui ou non."""
    nodes, wires = [], []
    for nid, kind, prompt, y in (("n10", "text", "Nom : ", 20), ("n20", "f64", "Tension (V) : ", 100),
                                 ("n30", "i32", "Voies : ", 180), ("n40", "bool", "Continuer ? ", 260)):
        n, w = ask(nid, kind, prompt, y)
        nodes += n
        wires += w
    return nodes, wires


# --- saisie -----------------------------------------------------------------------------------------

def test_demander_un_texte_un_nombre_un_entier_oui_ou_non(tmp_path):
    d = make_project(str(tmp_path), {"Main": dialogue()})
    code, out = run_with_input(d, "Jérôme Dupré\n3,5\n  12 \nOui\n")
    assert code == 0, out
    lines = program_output(out)
    # Les demandes se suivent, de haut en bas (elles sont à gauche des affichages), chacune sur la ligne de son invite.
    assert lines[0] == "Nom : Tension (V) : Voies : Continuer ? Jérôme Dupré", lines
    assert lines[1:] == ["3.5", "12", "true"], lines
    cpp = generated(d)
    assert 'ask_text_n10_out = flrt::ask_text(std::string("Nom : "), "VI « Main », bloc n10");' in cpp
    strict(d)


def test_une_reponse_qui_ne_convient_pas_est_redemandee(tmp_path):
    d = make_project(str(tmp_path), {"Main": dialogue()})
    code, out = run_with_input(d, "\nabc\n1e3\n2,5\n99999999999\n-7\npeut-être\nN\n")
    assert code == 0, out
    lines = program_output(out)
    assert lines == [
        "Nom : Tension (V) : Un nombre est attendu, par exemple 12 ou 3,5.",
        "Tension (V) : Voies : Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.",  # 2,5 n'est pas un entier
        "Voies : Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.",                # trop grand pour 32 bits
        "Voies : Continuer ? Répondez par oui ou par non (o ou n).",
        "Continuer ? ",                                                                    # une ligne vide est un texte comme un autre
        "1000", "-7", "false",
    ], lines


def test_plus_rien_a_lire_leve_une_erreur_que_le_diagramme_peut_attraper(tmp_path):
    d = make_project(str(tmp_path / "a"), {"Main": dialogue()})
    code, out = run_with_input(d, "Ada\n")
    assert code == 1, out
    assert "Erreur -2 : plus rien à lire au clavier : la saisie est terminée (VI « Main », bloc n20)" in out
    assert program_output(out)[0] == "Nom : Tension (V) : "                                # l'invite restée sans réponse finit sa ligne

    # Dans une gestion d'erreur : le cadre « En cas d'erreur » reçoit le code -2 et le programme continue.
    asked, asked_wires = ask("n10", "f64", "Valeur : ", 40)
    handled = struct("n2", "try", 40, 20, 620, 200, frames=[
        (asked, asked_wires),
        ([show("n5", 200, 60)], [wire(20, ("n2", "code"), ("n5", "x"))]),
        ([], []),
    ])
    after = [const("n7", "string", "suite", 700, 60), show("n8", 820, 60)]
    d = make_project(str(tmp_path / "b"), {"Main": ([handled, *after], [wire(30, ("n7", "out"), ("n8", "x"))])})
    code, out = run_with_input(d, "")
    assert code == 0 and program_output(out) == ["Valeur : ", "-2", "suite"], out


def test_afficher_sans_retour_a_la_ligne_et_attendre_entree(tmp_path):
    nodes = [const("n1", "string", "Tension : ", 20, 20), node("n2", "console.write", 140, 20),
             const("n3", "f64", 4.75, 260, 20), node("n4", "console.write", 380, 20),
             const("n5", "string", " V", 500, 20), show("n6", 620, 20),
             node("n7", "console.pause", 740, 20), const("n8", "string", "fin", 900, 20), show("n9", 1020, 20)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x")), wire(3, ("n5", "out"), ("n6", "x")),
             wire(4, ("n8", "out"), ("n9", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = run_with_input(d, "\n")
    assert code == 0 and program_output(out) == ["Tension : 4.75 V", "Appuyez sur Entrée pour continuer… fin"], out
    # Sans rien à lire, la pause ne bloque pas et ne lève rien.
    code, out = run_with_input(d, "")
    assert code == 0 and program_output(out) == ["Tension : 4.75 V", "Appuyez sur Entrée pour continuer… ", "fin"], out
    strict(d)


# --- commandes du système ---------------------------------------------------------------------------

def test_executer_et_lancer_une_commande(tmp_path):
    nodes = [const("n1", "string", "echo bonjour && echo été", 20, 20), node("n2", "sys.exec", 220, 20), show("n3", 440, 20), show("n4", 440, 60),
             const("n5", "string", "echo direct; exit 3", 20, 140), node("n6", "sys.run", 220, 140), show("n7", 440, 140),
             const("n8", "string", "commande_qui_n_existe_pas_42 2>/dev/null", 20, 220), node("n9", "sys.exec", 220, 220), show("n10", 440, 220), show("n11", 440, 260),
             const("n12", "string", "cat", 20, 320), node("n13", "sys.exec", 220, 320), show("n14", 440, 320)]
    wires = [wire(1, ("n1", "out"), ("n2", "cmd")), wire(2, ("n2", "out"), ("n3", "x")), wire(3, ("n2", "code"), ("n4", "x")),
             wire(4, ("n5", "out"), ("n6", "cmd")), wire(5, ("n6", "code"), ("n7", "x")),
             wire(6, ("n8", "out"), ("n9", "cmd")), wire(7, ("n9", "out"), ("n10", "x")), wire(8, ("n9", "code"), ("n11", "x")),
             wire(9, ("n12", "out"), ("n13", "cmd")), wire(10, ("n13", "out"), ("n14", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    # « cat » lit l'entrée du programme : une commande lancée en hérite, comme dans un terminal.
    code, out = run_with_input(d, "relu par cat\n")
    assert code == 0, out
    # Les quatre commandes s'exécutent d'abord, de haut en bas ; ce que « Lancer » écrit va droit à la console.
    assert program_output(out) == ["direct", "bonjour", "été", "0", "3", "", "127", "relu par cat"], out
    cpp = generated(d)
    assert "exec_n2_code = flrt::capture_command(std::string(\"echo bonjour && echo été\"), exec_n2_out);" in cpp
    strict(d)


def test_le_code_d_une_commande_decide_de_la_suite(tmp_path):
    """Le code de sortie se compare comme n'importe quel entier : ici il aiguille une condition."""
    for command, expected in (("true", "réussi"), ("false", "échec")):
        chosen = struct("n4", "case", 420, 20, 300, 120, tunnels=[("t1", "out", 60)], frames=[
            ([const("n5", "string", "réussi", 40, 40)], [wire(10, ("n5", "out"), ("n4", "t1"))]),
            ([const("n6", "string", "échec", 40, 40)], [wire(11, ("n6", "out"), ("n4", "t1"))]),
        ])
        nodes = [const("n1", "string", command, 20, 20), node("n2", "sys.run", 160, 20), const("n7", "i32", 0, 160, 100),
                 node("n3", "cmp.eq", 320, 40), chosen, show("n8", 780, 60)]
        wires = [wire(1, ("n1", "out"), ("n2", "cmd")), wire(2, ("n2", "code"), ("n3", "x")), wire(3, ("n7", "out"), ("n3", "y")),
                 wire(4, ("n3", "out"), ("n4", "sel")), wire(5, ("n4", "t1"), ("n8", "x"))]
        d = make_project(str(tmp_path / command), {"Main": (nodes, wires)})
        code, out = run_with_input(d, "")
        assert code == 0 and program_output(out) == [expected], out


# --- par l'éditeur : l'entrée standard du programme en cours ----------------------------------------

def console_text(entries):
    """Ce que montre la console : les lignes de l'éditeur à part, la sortie du programme et la saisie à la suite."""
    return "".join(e["t"] if e["k"] in ("out", "in") else "" for e in entries)


def wait_for(srv, test, timeout=30):
    """Suit la tâche jusqu'à ce que test(état, entrées) soit vrai. Renvoie (état, entrées)."""
    entries, since, deadline = [], 0, time.time() + timeout
    while time.time() < deadline:
        _, st = srv.get(f"/api/job?since={since}")
        entries += st["entries"]
        since = st["next"]
        if test(st, entries):
            return st, entries
        time.sleep(0.05)
    raise AssertionError(f"attente trop longue : {entries}")


def test_api_saisie_transmise_au_programme_en_cours():
    with Server() as srv:
        make_project(srv.workspace, {"Main": dialogue()}, name="Saisie")
        # Rien ne tourne : personne à qui envoyer.
        assert srv.post("/api/job/input", {"text": "trop tôt\n"})[0] == 409
        assert srv.post("/api/build", {"project": "Saisie", "run": True})[0] == 200
        st, entries = wait_for(srv, lambda st, es: st["input"] and "Nom : " in console_text(es))
        assert st["phase"] == "run" and st["running"]

        assert srv.post("/api/job/input", {"text": "Ada\n"}) == (200, {"ok": True})
        wait_for(srv, lambda st, es: True)
        assert srv.post("/api/job/input", {"text": "abc\n"})[0] == 200
        assert srv.post("/api/job/input", {"text": "3,5\n4\no\n"})[0] == 200        # plusieurs lignes d'un coup
        assert srv.post("/api/job/input", {"text": ""})[0] == 400                    # rien à envoyer
        assert srv.post("/api/job/input", {"text": "x" * 70000})[0] == 400           # saisie démesurée
        st, entries = srv.wait_job()
        assert st["ok"] and st["exitCode"] == 0 and not st["input"], st
        # Ce qui a été saisi figure dans la console, à sa place.
        typed = [e["t"] for e in entries if e["k"] == "in"]
        assert typed[0] == "Ada\n" and "".join(typed) == "Ada\nabc\n3,5\n4\no\n"
        # Une fois le programme fini, plus personne.
        assert srv.post("/api/job/input", {"text": "trop tard\n"})[0] == 409

        # Le jeton est exigé comme partout.
        assert srv.request("POST", "/api/job/input", {"text": "x\n"}, token=False)[0] in (401, 403)


def test_api_la_saisie_s_inscrit_avant_la_reponse_du_programme():
    """Le programme répond à une ligne en quelques microsecondes. La ligne saisie s'inscrit dans la console
    avant de lui être envoyée : sans cela sa réponse pouvait la précéder (0.9.0, vu une fois sur une machine
    chargée). Trente demandes de suite, chacune attendue avant d'y répondre."""
    loop = struct("n2", "for", 160, 40, 460, 140, frames=[(
        [const("n3", "string", "? ", 20, 40), node("n4", "console.ask_text", 150, 40), show("n5", 330, 40)],
        [wire(10, ("n3", "out"), ("n4", "p")), wire(11, ("n4", "out"), ("n5", "x"))])])
    with Server() as srv:
        make_project(srv.workspace, {"Main": ([const("n1", "i32", 30, 40, 40), loop], [wire(1, ("n1", "out"), ("n2", "n"))])}, name="Echo")
        assert srv.post("/api/build", {"project": "Echo", "run": True})[0] == 200
        entries = []
        for k in range(30):
            # wait_for repart de zéro à chaque appel : les entrées déjà lues sont relues, c'est sans importance ici.
            wait_for(srv, lambda st, es: st["input"] and console_text(es).count("? ") == k + 1)
            assert srv.post("/api/job/input", {"text": f"ligne {k}\n"})[0] == 200
        st, entries = srv.wait_job()
        assert st["ok"], st
        assert console_text(entries) == "".join(f"? ligne {k}\nligne {k}\n" for k in range(30))


def test_api_fin_de_saisie():
    with Server() as srv:
        make_project(srv.workspace, {"Main": dialogue()}, name="Saisie")
        assert srv.post("/api/build", {"project": "Saisie", "run": True})[0] == 200
        wait_for(srv, lambda st, es: st["input"] and "Nom : " in console_text(es))
        assert srv.post("/api/job/input", {"text": "Ada\n", "eof": True})[0] == 200
        st, entries = srv.wait_job()
        # Le programme lisait encore : il s'arrête sur l'erreur de saisie, que rien n'attrape.
        assert not st["ok"] and st["exitCode"] == 1
        text = "".join(e["t"] for e in entries)
        assert "(fin de la saisie)" in text and "Erreur -2 : plus rien à lire au clavier" in text


RETIENT = r"""// Retient un programme avant de le laisser partir, comme un antivirus qui l'examine : celui que nomme ESSAI_RETIENT,
// ESSAI_SECONDES durant.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static int (*real)(const char*, char* const[], char* const[]);
__attribute__((constructor)) static void ready(void) { *(void**)&real = dlsym(RTLD_NEXT, "execve"); }
int execve(const char* path, char* const argv[], char* const envp[])
{
    const char* const held = getenv("ESSAI_RETIENT");
    if (held && strstr(path, held)) sleep((unsigned)atoi(getenv("ESSAI_SECONDES")));
    return real(path, argv, envp);
}
"""


def retient(tmp_path, monkeypatch, nom, secondes):
    """Les programmes de ce nom ne partiront, chez l'outil lancé ensuite, qu'au bout de tant de secondes."""
    source, lib = tmp_path / "retient.c", tmp_path / "retient.so"
    source.write_text(RETIENT, encoding="utf-8")
    r = subprocess.run(["gcc", "-shared", "-fPIC", str(source), "-o", str(lib), "-ldl"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    monkeypatch.setenv("LD_PRELOAD", str(lib))
    monkeypatch.setenv("ESSAI_RETIENT", nom)
    monkeypatch.setenv("ESSAI_SECONDES", str(secondes))


def test_un_programme_que_le_systeme_retient(tmp_path, monkeypatch):
    """Sous Windows, un antivirus retient un programme neuf avant de le laisser partir : une demi-minute sur le PC de l'utilisateur,
    parfois deux, le 31 décembre 2026, sans que rien ne dise ce qu'on attendait. La console le dit au bout de cinq secondes, et
    seulement alors ; le programme tourne ensuite comme d'habitude. Arrêté pendant que le système le retient, il n'exécute rien.
    « filaire run » le dit de même, sur la sortie d'erreur."""
    retient(tmp_path, monkeypatch, "DemoTableaux", 7)
    dit = "un antivirus l'examine sans doute"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoTableaux"), tmp_path / "DemoTableaux")
    seul = subprocess.Popen([BINARY, "run", *DEV_ARGS, str(tmp_path / "DemoTableaux")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    with Server() as srv:
        for projet, retenu in (("DemoBoucles", False), ("DemoTableaux", True)):
            assert srv.post("/api/build", {"project": projet, "run": True})[0] == 200
            etat, entrees = srv.wait_job(120)
            assert etat["exitCode"] == 0 and any(dit in e["t"] for e in entrees) == retenu, entrees
        assert srv.post("/api/build", {"project": "DemoTableaux", "run": True})[0] == 200
        wait_for(srv, lambda st, es: st["phase"] == "run")
        time.sleep(1)
        assert srv.post("/api/job/stop", {})[0] == 200
        etat, entrees = srv.wait_job(30)
        assert etat["exitCode"] == -1 and [e["t"] for e in entrees[-2:]] == [
            "Le système ne l'a pas encore laissé partir : dès qu'il le rendra, le programme s'arrêtera sans avoir rien exécuté.", "Programme arrêté."], entrees
    sortie, erreurs = seul.communicate(timeout=60)
    assert seul.returncode == 0 and dit not in sortie and erreurs.count(dit) == 1, (sortie, erreurs)


def test_api_un_programme_qui_attend_une_saisie_s_arrete(tmp_path):
    """« Arrêter » pendant qu'un programme attend au clavier : il est tué, et le suivant démarre normalement."""
    with Server() as srv:
        make_project(srv.workspace, {"Main": dialogue()}, name="Saisie")
        assert srv.post("/api/build", {"project": "Saisie", "run": True})[0] == 200
        wait_for(srv, lambda st, es: st["input"])
        assert srv.post("/api/job/stop", {})[0] == 200
        st, entries = srv.wait_job()
        assert not st["ok"] and "Programme arrêté." in [e["t"] for e in entries]
        assert srv.post("/api/build", {"project": "Saisie", "run": True})[0] == 200
        wait_for(srv, lambda st, es: st["input"] and "Nom : " in console_text(es))
        assert srv.post("/api/job/input", {"text": "Ada\n1\n2\nn\n"})[0] == 200
        st, entries = srv.wait_job()
        assert st["ok"], entries


# --- branches Windows du runtime -------------------------------------------------------------------

WINDOWS_BENCH = r"""
// Le runtime, lu comme sous Windows (_WIN32 défini après les en-têtes standard), contre des doublures
// des fonctions que Windows et son environnement C fournissent. Elles notent ce qu'elles reçoivent.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <limits>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>
#include <sys/wait.h>

static std::vector<std::wstring> g_commands;
static std::vector<unsigned> g_pages;

// Ce que déclarent <stdio.h> et <stdlib.h> sous Windows.
int _wsystem(const wchar_t* command);
FILE* _wpopen(const wchar_t* command, const wchar_t* mode);
int _pclose(FILE* stream);

#include "macros_hostiles.h"
#define _WIN32 1
#define __declspec(x)
#define __stdcall
#include "fl_runtime.h"
#undef _WIN32

extern "C" int SetConsoleOutputCP(unsigned page) { g_pages.push_back(page); return 1; }
extern "C" int SetConsoleCP(unsigned page) { g_pages.push_back(1000000u + page); return 1; }
extern "C" void Sleep(unsigned long) {}

// UTF-16 -> UTF-8, pour rejouer la commande reçue avec le shell d'ici, sans le préfixe propre à cmd.exe.
static std::string narrowed(const std::wstring& w)
{
    std::string out;
    for (std::size_t i = 0; i < w.size(); ++i) {
        unsigned long cp = static_cast<unsigned long>(w[i]);
        if (cp >= 0xD800 && cp <= 0xDBFF && i + 1 < w.size()) cp = 0x10000 + ((cp - 0xD800) << 10) + (static_cast<unsigned long>(w[++i]) - 0xDC00);
        if (cp < 0x80) out += static_cast<char>(cp);
        else if (cp < 0x800) { out += static_cast<char>(0xC0 | (cp >> 6)); out += static_cast<char>(0x80 | (cp & 0x3F)); }
        else if (cp < 0x10000) { out += static_cast<char>(0xE0 | (cp >> 12)); out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F)); out += static_cast<char>(0x80 | (cp & 0x3F)); }
        else { out += static_cast<char>(0xF0 | (cp >> 18)); out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F)); out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F)); out += static_cast<char>(0x80 | (cp & 0x3F)); }
    }
    return out;
}

static std::string replayable(const wchar_t* command)
{
    g_commands.push_back(command);
    const std::string all = narrowed(command);
    const std::string prefix = "chcp 65001 >nul 2>&1 & ";
    return all.compare(0, prefix.size(), prefix) == 0 ? all.substr(prefix.size()) : "exit 99";
}

int _wsystem(const wchar_t* command)
{
    const int status = std::system(replayable(command).c_str());
    return WIFEXITED(status) ? WEXITSTATUS(status) : -1;   // sous Windows, c'est le code de sortie lui-même
}

FILE* _wpopen(const wchar_t* command, const wchar_t* mode)
{
    if (std::wstring(mode) != L"r") return nullptr;
    return popen(replayable(command).c_str(), "r");
}

int _pclose(FILE* stream)
{
    const int status = pclose(stream);
    return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
}

int main()
{
    flrt::init_console();
    std::printf("pages %u %u\n", g_pages.at(0), g_pages.at(1));

    for (const wchar_t c : flrt::widened("a\xC3\xA9\xE2\x82\xAC\xF0\x9F\x98\x80z\xFF\xC3")) std::printf("%04lX ", static_cast<unsigned long>(c));
    std::printf("\n");

    std::string out;
    const int32_t code = flrt::capture_command(std::string("echo h\xC3\xA9llo \"entre guillemets\"; exit 4"), out);
    std::printf("capture [%s] %d\n", out.c_str(), code);
    std::printf("lance %d\n", flrt::run_command(std::string("exit 3")));
    std::printf("prefixe %d\n", static_cast<int>(narrowed(g_commands.at(0)).rfind("chcp 65001 >nul 2>&1 & echo", 0) == 0));
    std::printf("introuvable %d\n", flrt::capture_command(std::string("commande_absente_42 2>/dev/null"), out));
    return 0;
}
"""


def test_branches_windows_du_runtime_contre_des_doublures(tmp_path):
    """Sous Windows, une commande passe par des fonctions à caractères larges, précédée d'un préfixe pour
    cmd.exe. Rien de cela ne s'exécute sous Linux : on le compile ici contre des doublures, qui rejouent
    la commande reçue, et l'on vérifie la conversion UTF-8 → UTF-16 contre celle de Python."""
    if not shutil.which("g++"):
        pytest.skip("g++ absent")
    source = tmp_path / "banc.cpp"
    source.write_text(WINDOWS_BENCH, encoding="utf-8")
    exe = tmp_path / "banc"
    flags = ["-std=c++17", "-O1", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror",
             "-I", os.path.join(ROOT, "resources"), "-I", os.path.join(ROOT, "tests", "winstub")]
    r = subprocess.run(["g++", *flags, str(source), "-o", str(exe)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    if shutil.which("clang++"):
        r = subprocess.run(["clang++", *flags, "-fsyntax-only", str(source)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = r.stdout.splitlines()
    assert lines[0] == "pages 65001 1065001"                                           # sortie, puis saisie, en UTF-8
    # « aé€😀z », puis deux octets invalides : chacun devient U+FFFD.
    expected = [f"{u:04X}" for u in __import__("struct").unpack("<6H", "aé€😀z".encode("utf-16-le"))] + ["FFFD", "FFFD"]
    assert lines[1].split() == expected, lines[1]
    assert lines[2] == 'capture [héllo entre guillemets] 4', lines[2]
    assert lines[3] == "lance 3" and lines[4] == "prefixe 1"
    assert lines[5] == "introuvable 127"
