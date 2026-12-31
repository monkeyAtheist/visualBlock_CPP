"""Ce que « Exécuter » lance (src/launch.h) : la ligne de commande d'un projet, son dossier de travail, ses variables
d'environnement ; et, pour un projet qui produit une DLL, le programme cible qui la charge. Par la ligne de commande de l'outil et
par l'éditeur. Sous Windows, avec un vrai programme et une vraie DLL : tests/test_windows.py.

    python3 -m pytest tests/test_programme_cible.py
"""
import os
import re
import shutil
import stat
import struct
import subprocess
import sys

import pytest

from harness import Server, ecrit
from test_bibliotheque import EXEMPLE
from test_code import code
from test_core import cli, make_project, node, wire
from test_options_projet import MULTILIB, faux_gxx, lu, poste, rapport, regle  # noqa: F401

# Un programme qui dit ce qu'il a reçu.
TEMOIN = r'''#include <cstdio>
#include <cstdlib>
#include <filesystem>
for (const std::string& recu : recus) std::printf("[%s]", recu.c_str());
const char* nom = std::getenv("BANC_NOM");
std::printf(" %s, dans %s\n", nom ? nom : "-", std::filesystem::current_path().filename().string().c_str());
'''
# Un programme cible : il charge la bibliothèque, par son nom (le système la trouve) ou par le chemin qu'on lui donne.
HOTE = r'''#include <cstdio>
#include <cstdlib>
#include <dlfcn.h>
#include <unistd.h>
int main(int argc, char** argv)
{
    char dossier[4096];
    std::printf("hôte dans %s :", getcwd(dossier, sizeof dossier));
    for (int i = 1; i < argc; ++i) std::printf(" [%s]", argv[i]);
    std::printf("\n");
    void* dll = dlopen(argc > 1 ? argv[1] : "libDemoBibliotheque.so", RTLD_NOW);
    if (!dll) { std::printf("%s\n", dlerror()); return 3; }
    auto fonction = reinterpret_cast<int (*)(const double*, size_t, double*, double*, double*)>(dlsym(dll, "DemoBibliotheque_Statistiques"));
    const double mesures[] = {1, 2, 6};
    double moyenne = 0;
    if (!fonction || fonction(mesures, 3, &moyenne, nullptr, nullptr) != 0) return 4;
    std::printf("moyenne %g\n", moyenne);
    return 0;
}
'''


@pytest.fixture(scope="module")
def hote(tmp_path_factory):
    d = tmp_path_factory.mktemp("hote")
    ecrit(str(d / "hote.cpp"), HOTE)
    subprocess.run(["g++", "-std=c++17", str(d / "hote.cpp"), "-ldl", "-o", str(d / "hote")], check=True)
    return str(d / "hote")


def dll(root, hote_, **run):
    """L'exemple DemoBibliotheque, avec un programme cible dans banc/."""
    d = os.path.join(str(root), "DemoBibliotheque")
    if not os.path.isdir(d):
        shutil.copytree(EXEMPLE, d)
    os.makedirs(os.path.join(d, "banc"))
    shutil.copy(hote_, os.path.join(d, "banc", "hote"))
    if run:
        regle(d, run=run)
    return d


def fin(out):
    return out.splitlines()[-1]


# --- un programme ----------------------------------------------------------------------------------------------------------------

def test_ligne_de_commande(tmp_path):
    """Les arguments du projet, avec des guillemets et des variables ; ceux donnés après « -- » les remplacent. Son dossier de travail,
    ses variables d'environnement. Un VI exécuté seul garde le dossier du projet, et n'a pas ses arguments."""
    d = make_project(str(tmp_path), {"Main": ([node("a", "sys.args", 0, 0), code("c", 300, 0, TEMOIN, inputs=[("p1", "recus", "string[]")])],
                                              [wire(1, ("a", "out"), ("c", "p1"))])}, name="P")
    os.makedirs(os.path.join(d, "données"))
    regle(d, run={"args": "--gain 2 \"un deux\" --titre='trois quatre' %BANC_MODE%${FILAIRE_MODE}", "env": {"BANC_NOM": "été %FILAIRE_MODE%"}})
    rendu, out = cli("run", d)
    assert rendu == 0 and "[--gain][2][un deux][--titre=trois quatre][%BANC_MODE%release] été release, dans P" in out.splitlines(), out
    assert "Attention : La variable d'environnement « BANC_MODE » n'existe pas." in out
    assert fin(cli("run", d, "--", "a b", "c")[1]) == "[a b][c] été release, dans P"
    assert fin(cli("run", d, "--")[1]) == " été release, dans P"
    # Une apostrophe dans un mot n'ouvre rien.
    regle(d, run={"args": "l'essai d'hier --titre=l'eau ''"})
    assert fin(cli("run", d)[1]) == "[l'essai][d'hier][--titre=l'eau][] -, dans P"
    regle(d, run={"dir": "données", "args": "x"})
    assert fin(cli("run", d)[1]) == "[x] -, dans données"
    assert fin(cli("run", d, "--face", "Main")[1]) == " -, dans P"
    regle(d, run={"dir": "absent"})
    rendu, out = cli("run", d)
    assert rendu == 1 and "Erreur : le dossier de travail n'existe pas : " in out, out


# --- le programme cible d'une DLL ------------------------------------------------------------------------------------------------

def test_programme_cible(tmp_path, hote, monkeypatch):
    """« Exécuter » compile la DLL, puis lance le programme cible : il la trouve par son nom, sans qu'elle soit à côté de lui, ou par
    %FILAIRE_SORTIE%. Son dossier de travail est le sien, à moins que le projet n'en dise un autre."""
    d = dll(tmp_path, hote, program="banc/hote")
    rendu, out = cli("run", d)
    assert rendu == 0 and out.splitlines()[-2:] == [f"hôte dans {d}/banc :", "moyenne 3"], out
    regle(d, run={"program": "banc/hote", "args": "%FILAIRE_SORTIE% \"a b\"", "dir": "."})
    rendu, out = cli("run", d)
    assert rendu == 0 and out.splitlines()[-2:] == [f"hôte dans {d} : [{d}/build/bin/libDemoBibliotheque.so] [a b]", "moyenne 3"], out
    # Le code du programme cible est celui de « filaire run ».
    rendu, out = cli("run", d, "--", "absente.so")
    assert rendu == 3 and "absente.so" in fin(out), out
    # Un programme de la machine, par son nom : il tourne dans le dossier du projet.
    ecrit(os.path.join(d, "banc.py"), "import ctypes, os, sys\nctypes.CDLL(sys.argv[1])\nprint('chargée, dans', os.path.basename(os.getcwd()))\n")
    regle(d, run={"program": os.path.basename(sys.executable), "args": "banc.py %FILAIRE_SORTIE%"})
    rendu, out = cli("run", d)
    assert rendu == 0 and fin(out) == "chargée, dans DemoBibliotheque", out
    # Les dossiers où il cherche ses bibliothèques : celui de la DLL d'abord, puis ceux du poste, ou ceux que dit le projet.
    ecrit(os.path.join(d, "banc.py"), "import os\nprint(os.environ['LD_LIBRARY_PATH'])\n")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/du/poste")
    assert fin(cli("run", d)[1]) == f"{d}/build/bin:/du/poste"
    regle(d, run={"program": os.path.basename(sys.executable), "args": "banc.py", "env": {"LD_LIBRARY_PATH": "/du/projet"}})
    assert fin(cli("run", d)[1]) == f"{d}/build/bin:/du/projet"
    monkeypatch.delenv("LD_LIBRARY_PATH")
    regle(d, run={"program": os.path.basename(sys.executable), "args": "banc.py"})
    assert fin(cli("run", d)[1]) == f"{d}/build/bin"
    # Les quatre variables de Filaire sont aussi dans son environnement.
    ecrit(os.path.join(d, "banc.py"), "import os\nprint(*(os.environ['FILAIRE_' + n] for n in ('SORTIE', 'BIN', 'PROJET', 'MODE')))\n")
    assert fin(cli("run", d, "--debug")[1]) == f"{d}/build/bin/libDemoBibliotheque.so {d}/build/bin {d} debug"


def test_ce_qui_empeche_de_le_lancer(tmp_path, hote, monkeypatch):
    """Pas de programme cible, un programme introuvable, un fichier qui n'en est pas un : la raison est dite ; la DLL, elle, est
    compilée dès que le projet en nomme un."""
    d = dll(tmp_path, hote)
    rendu, out = cli("run", d)
    assert rendu == 1 and "une bibliothèque, qui ne s'exécute pas seule" in out and "programme cible" in out, out
    regle(d, run={"program": "banc/absent"})
    rendu, out = cli("run", d)
    assert rendu == 1 and f"Erreur : le programme cible est introuvable : {d}/banc/absent." in out and "Bibliothèque : " in out, out
    # Un chemin part du projet : il ne se cherche pas dans le PATH.
    os.makedirs(str(tmp_path / "poste" / "banc"))
    shutil.copy(hote, str(tmp_path / "poste" / "banc" / "absent"))
    monkeypatch.setenv("PATH", str(tmp_path / "poste") + os.pathsep + os.environ["PATH"])
    assert "le programme cible est introuvable" in cli("run", d)[1]
    regle(d, run={"program": "pas-un-programme-connu"})
    assert "« pas-un-programme-connu », ni dans le dossier du projet ni dans le PATH" in cli("run", d)[1]
    ecrit(os.path.join(d, "banc.py"), "print(1)\n")
    regle(d, run={"program": "banc.py"})
    rendu, out = cli("run", d)
    assert rendu == 1 and "« banc.py » n'est pas un programme : donnez celui qui l'ouvre" in out, out


def test_la_dll_a_cote_du_programme(tmp_path, hote):
    """« copy » la copie à côté du programme cible avant de le lancer. Sans lui, une autre DLL du même nom qui s'y trouve est annoncée :
    c'est elle que Windows chargerait."""
    d = dll(tmp_path, hote, program="banc/hote", copy=True)
    a_cote = os.path.join(d, "banc", "libDemoBibliotheque.so")
    rendu, out = cli("run", d)
    assert rendu == 0 and "Copié à côté du programme cible : libDemoBibliotheque.so" in out and os.path.exists(a_cote), out
    rendu, out = cli("run", d)
    assert rendu == 0 and "Copié à côté" not in out and "Une autre" not in out, out
    regle(d, run={"program": "banc/hote"})
    assert "Une autre" not in cli("run", d)[1]              # la même
    ecrit(a_cote, "une ancienne")
    rendu, out = cli("run", d)
    assert rendu == 0 and "Attention : Une autre « libDemoBibliotheque.so » est à côté du programme cible : c'est elle qu'il chargera." in out, out


def se_dit_en_32_bits(d, hote_):
    """banc/hote32 : le même programme, dont l'en-tête se dit en 32 bits. Rend ce qu'il disait."""
    octets = bytearray(open(hote_, "rb").read())
    ici = octets[18]
    octets[18:20] = b"\x03\x00"
    chemin = os.path.join(d, "banc", "hote32")
    ecrit(chemin, bytes(octets))
    os.chmod(chemin, os.stat(chemin).st_mode | stat.S_IXUSR)
    return ici


def test_trente_deux_et_soixante_quatre_bits(tmp_path, hote):
    """Un programme cible d'un autre processeur que la DLL ne peut pas la charger : c'est dit avant de le lancer, avec le réglage à
    changer."""
    d = dll(tmp_path, hote, program="banc/hote32")
    ici = se_dit_en_32_bits(d, hote)
    rendu, out = cli("run", d)
    assert rendu != 0 and f"Le programme cible est en 32 bits, et « libDemoBibliotheque.so » en {'64 bits' if ici == 0x3E else 'ARM 64 bits'} : il ne pourra pas la charger. " \
        "Mettez le projet en 32 bits (« Architecture », dans ses options)." in out, out


def test_l_architecture_dans_l_editeur(tmp_path, hote, poste, monkeypatch):  # noqa: F811
    """La page des options dit quel compilateur servira, et propose l'architecture du programme cible. Elle compare ce programme à ce
    que la prochaine compilation fera, pas à la DLL d'avant. Sans compilateur 32 bits, elle dit ce qu'il faut installer, et la
    compilation aussi."""
    monkeypatch.setenv("FILAIRE_CLANGXX", faux_gxx(poste + "/llvm/bin", "x86_64-linux-gnu", nom="clang++", m32="autre"))
    with Server() as srv:
        d = dll(srv.workspace, hote, program="banc/hote32")
        se_dit_en_32_bits(d, hote)
        fait = "Le programme cible est en {} bits, et « libDemoBibliotheque.so » en {} bits : il ne pourra pas la charger."
        r = rapport(srv, "DemoBibliotheque")
        assert r["compiler"] == {"name": "g++ 13.2.0", "path": poste + "/mingw64/bin/g++", "bits": 64}, r
        assert r["notes"] == [{"key": "run.program", "text": fait.format(32, 64), "bits": "32"}], r
        assert cli("build", d)[0] == 0
        regle(d, build={"bits": "32"})
        manque = "Ce poste n'a pas de compilateur 32 bits. Installez g++-multilib."
        r = rapport(srv, "DemoBibliotheque", commands=1)
        assert r["compiler"] == {"error": manque} and r["notes"] == [{"key": "build.bits", "text": manque}] and r["commands"] == {"error": manque}, r
        st, r = srv.post("/api/build", {"project": "DemoBibliotheque"})
        assert st == 400 and r["error"] == "Ce projet est en 32 bits (« Architecture », dans ses options). " + manque, r
        # Installé entre-temps : il est trouvé sans rien redemander. Retiré, c'est redit.
        etroit = faux_gxx(poste + "/mingw32/bin")
        r = rapport(srv, "DemoBibliotheque", commands=1)
        assert r["compiler"] == {"name": "g++ 12.1.0, 32 bits", "path": etroit, "bits": 32} and r["notes"] == [], r
        assert all(x["line"].startswith(etroit + " -msse2 -mfpmath=sse ") for x in r["commands"]["lines"]) and "obj/release-dll-32/" in r["commands"]["lines"][-1]["line"], r
        assert srv.post("/api/build", {"project": "DemoBibliotheque"})[0] == 200
        fini, entrees = srv.wait_job()
        assert fini["ok"] and "Compilation avec g++ 12.1.0, 32 bits…" in "\n".join(e["t"] for e in entrees), entrees
        regle(d, run={"program": "banc/hote"})
        assert rapport(srv, "DemoBibliotheque")["notes"] == [{"key": "run.program", "text": fait.format(64, 32), "bits": "64"}]
        os.remove(etroit)
        assert rapport(srv, "DemoBibliotheque")["compiler"] == {"error": manque}

        # Un plus récent ne prend la place de celui qui sert qu'une fois les compilateurs cherchés de nouveau. Chaque compilateur du
        # workspace a le sien.
        def sert():
            return rapport(srv, "DemoBibliotheque")["compiler"]["path"]
        assert faux_gxx(poste + "/mingw32/bin") == etroit == sert()
        neuf = faux_gxx(poste + "/neuf/mingw32/bin", version="16.1.0")
        assert sert() == etroit
        assert srv.post("/api/toolchains/refresh", {})[0] == 200 and sert() == neuf
        for choisi, attendu in (("clang", poste + "/llvm/bin/clang++"), ("gcc", neuf)):
            assert srv.post("/api/settings", {"toolchain": choisi})[0] == 200 and sert() == attendu


@pytest.mark.skipif(not MULTILIB, reason="g++-multilib absent : ce poste ne compile pas en 32 bits")
def test_un_vrai_programme_cible_32_bits(tmp_path):
    """Un programme cible compilé en 32 bits ne charge pas la DLL 64 bits du projet ; le projet mis en 32 bits, il la charge et
    l'appelle."""
    ecrit(str(tmp_path / "hote.cpp"), HOTE)
    subprocess.run(["g++", "-m32", "-std=c++17", str(tmp_path / "hote.cpp"), "-ldl", "-o", str(tmp_path / "hote")], check=True)
    d = dll(tmp_path, str(tmp_path / "hote"), program="banc/hote")
    rendu, out = cli("run", d)
    assert rendu == 3 and "Mettez le projet en 32 bits" in out and "wrong ELF class: ELFCLASS64" in out, out
    regle(d, build={"bits": "32"})
    rendu, out = cli("run", d)
    assert rendu == 0 and "Attention" not in out and fin(out) == "moyenne 3", out


def dotnet(drapeaux):
    """L'en-tête d'un programme .NET, tel que Windows le lit : « 32 bits » (0x14C) pour tous ; ses drapeaux (celui de son propre
    en-tête, le quinzième répertoire) disent s'il l'est vraiment."""
    octets = bytearray(1024)
    octets[0:2], octets[0x3C:0x40] = b"MZ", struct.pack("<I", 0x80)
    octets[0x80:0x98] = b"PE\0\0" + struct.pack("<HHIIIHH", 0x14C, 1, 0, 0, 0, 224, 0x102)
    octets[0x98:0x9A] = struct.pack("<H", 0x10B)
    octets[0x98 + 92:0x98 + 96] = struct.pack("<I", 16)
    octets[0x98 + 96 + 14 * 8:0x98 + 96 + 15 * 8] = struct.pack("<II", 0x2008, 72)
    section = 0x98 + 224
    octets[section:section + 24] = b".text\0\0\0" + struct.pack("<IIII", 0x100, 0x2000, 0x200, 0x200)
    octets[0x208 + 16:0x208 + 20] = struct.pack("<I", drapeaux)
    return bytes(octets)


def test_un_programme_dotnet(tmp_path, hote):
    """Un programme .NET « AnyCPU » se dit en 32 bits et tourne en 64 : aucun avertissement. Celui qui demande le 32 bits en a un."""
    d = dll(tmp_path, hote, program="banc/net.exe")
    for drapeaux, averti in ((1, False), (3, True)):
        chemin = os.path.join(d, "banc", "net.exe")
        ecrit(chemin, dotnet(drapeaux))
        os.chmod(chemin, 0o755)
        _, out = cli("run", d)
        assert ("Le programme cible est en 32 bits" in out) == averti, (drapeaux, out)


def test_dans_l_editeur(tmp_path, hote):
    """La même chose par la tâche de l'éditeur ; les arguments de la requête remplacent ceux du projet ; sans programme cible, la DLL
    est compilée et la console dit quoi faire."""
    with Server() as srv:
        d = dll(srv.workspace, hote)

        def joue(**plus):
            st, r = srv.post("/api/build", {"project": "DemoBibliotheque", "run": True, **plus})
            assert st == 200 and "job" in r, r
            fini, entrees = srv.wait_job()
            return fini, entrees, "".join(e["t"] if e["k"] == "out" else e["t"] + "\n" for e in entrees)
        fini, _, dit = joue()
        assert fini["ok"] and "ne s'exécute pas seule" in dit and "Options du projet" in dit, dit
        assert srv.post("/api/project/options", {"project": "DemoBibliotheque", "set": {"run.program": "banc/hote", "run.env": {"X": "1"}}})[0] == 200
        assert lu(d)["run"] == {"program": "banc/hote", "env": {"X": "1"}}
        fini, entrees, dit = joue()
        assert fini["ok"] and re.search(r"Exécution de hote, dans .*/DemoBibliotheque/banc…\n", dit) and "moyenne 3\n" in dit and "Programme terminé (code 0)" in dit, dit
        assert srv.post("/api/project/options", {"project": "DemoBibliotheque", "set": {"run.args": "du-projet.so"}})[0] == 200
        fini, entrees, dit = joue()
        assert not fini["ok"] and fini["exitCode"] == 3 and "[du-projet.so]" in dit, dit
        fini, entrees, dit = joue(args=["donnee.so"])
        assert fini["exitCode"] == 3 and "Exécution de hote donnee.so, dans" in dit and "[donnee.so]" in dit, dit
        os.remove(os.path.join(d, "banc", "hote"))
        fini, entrees, dit = joue()
        assert not fini["ok"] and entrees[-1]["k"] == "err" and "le programme cible est introuvable" in entrees[-1]["t"], dit


def test_ce_que_la_page_en_dit(tmp_path, hote):
    """La page des options montre ce qu'« Exécuter » lancerait, ou pourquoi il ne lancerait rien, sans rien copier ni compiler."""
    with Server() as srv:
        d = dll(srv.workspace, hote)
        demande = lambda: rapport(srv, "DemoBibliotheque")
        r = demande()
        assert "ne s'exécute pas seule" in r["run"]["error"] and r["notes"] == [] and r["output"]["name"] == "libDemoBibliotheque.so", r
        regle(d, run={"program": "banc/absent"})
        r = demande()
        assert r["run"]["error"] == f"le programme cible est introuvable : {d}/banc/absent" and [n["key"] for n in r["notes"]] == ["run.program"], r
        regle(d, run={"program": "banc/hote", "args": "%FILAIRE_SORTIE% -v", "copy": True})
        r = demande()
        assert r["run"] == {"line": f"banc/hote {d}/build/bin/libDemoBibliotheque.so -v", "dir": f"{d}/banc"} and r["notes"] == [], r
        assert os.listdir(os.path.join(d, "banc")) == ["hote"] and not os.path.exists(os.path.join(d, "build"))
        # Une autre DLL du même nom, à côté du programme cible.
        assert cli("build", d)[0] == 0
        ecrit(os.path.join(d, "banc", "libDemoBibliotheque.so"), "une ancienne")
        regle(d, run={"program": "banc/hote"})
        assert [(n["key"], n["text"][:40]) for n in demande()["notes"]] == [("run.copy", "Une autre « libDemoBibliotheque.so » est")]
