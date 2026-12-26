"""SSH (0.37), au plus près : les fonctions de fl_ssh.h appelées directement par un banc en C++
(tests/banc_ssh.cpp), contre le faux client OpenSSH des essais (tests/faux_ssh.py) mis en tête de PATH.

Ce que cela vérifie : ce que le programme passe à ssh et à scp (arguments, environnement, entrée), et ce qu'il
fait de leurs réponses (sortie, erreurs, codes, délais). Ce que cela ne vérifie pas : OpenSSH lui-même, qui
n'est pas sur la machine des essais.

    python3 -m pytest tests/test_ssh_banc.py
"""
import json
import os
import re
import shutil
import subprocess

import pytest

from faux_ssh import installe
from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]

pytestmark = pytest.mark.skipif(os.name == "nt", reason="le banc se compile et se lance comme sous Linux")


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    """Le banc compilé, sans un avertissement, par g++ ; clang++ le relit, avec et sans les tâches."""
    d = tmp_path_factory.mktemp("banc")
    exe = str(d / "banc_ssh")
    sources = [os.path.join(HERE, "banc_ssh.cpp"), os.path.join(RESOURCES, "link_transport.cpp")]
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-g", *WARNINGS, "-pthread", "-I", RESOURCES, "-o", exe, *sources], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:6000]
    for flags in ([], ["-DFLRT_TASKS"]):
        r = subprocess.run(["clang++", "-std=c++17", *WARNINGS, *flags, "-pthread", "-I", RESOURCES, "-fsyntax-only", sources[0]], capture_output=True, text=True,
                           timeout=900)
        assert r.returncode == 0, r.stderr[:6000]
    return exe


class Monde:
    """Un dossier de travail, le dossier du compte « distant », le faux client, et le journal de ses appels."""

    def __init__(self, tmp_path, **plus):
        self.travail = tmp_path / "travail"
        self.maison = tmp_path / "maison"
        for d in (self.travail, self.maison, tmp_path / "tmp", tmp_path / "vide"):
            d.mkdir()
        (self.travail / "cle").write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nla bonne\n", encoding="utf-8")
        (self.travail / "autre-cle").write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nune autre\n", encoding="utf-8")
        self.journal_ = tmp_path / "journal.jsonl"
        self.env = {"PATH": installe(str(tmp_path / "bin")) + os.pathsep + "/usr/bin" + os.pathsep + "/bin", "HOME": str(tmp_path), "LANG": "C.UTF-8",
                    "TMPDIR": str(tmp_path / "tmp"), "FAUX_SSH_HOME": os.path.realpath(self.maison), "FAUX_SSH_JOURNAL": str(self.journal_),
                    "FAUX_SSH_KEY": str(self.travail / "cle")}
        self.env.update(plus)

    def lance(self, banc, scene, timeout=300):
        r = subprocess.run([banc, scene, os.path.realpath(self.travail)], capture_output=True, text=True, env=self.env, timeout=timeout)
        m = re.search(r"^ok \((\d+) vérifications\)$", r.stdout, re.M)
        assert r.returncode == 0 and m, (r.returncode, r.stdout[-3000:], r.stderr[-3000:])
        return int(m.group(1))

    def journal(self):
        if not self.journal_.exists():
            return []
        return [json.loads(line) for line in self.journal_.read_text(encoding="utf-8").splitlines()]

    def appel(self, **criteres):
        """Le premier appel du journal qui a ces valeurs."""
        for a in self.journal():
            if all(a.get(k) == v for k, v in criteres.items()):
                return a
        raise AssertionError("aucun appel %r dans %r" % (criteres, [(a["programme"], a.get("commande")) for a in self.journal()]))


def test_la_connexion_et_les_commandes(banc, tmp_path):
    monde = Monde(tmp_path)
    assert monde.lance(banc, "base") == 73
    cle = os.path.join(os.path.realpath(monde.travail), "cle")
    # « ssh -V » une fois, pour toute l'exécution.
    assert [a["arguments"] for a in monde.journal()].count(["-V"]) == 1
    # Ce que ssh reçoit pour une commande : des options que rien n'interprète, l'hôte, puis la commande en un seul argument.
    a = monde.appel(commande=["echo bonjour"])
    assert a["arguments"] == ["-T", "-o", "User=pi", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
                              "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR", "-i", cle, "-o", "IdentitiesOnly=yes",
                              "hote.test", "echo bonjour"]
    assert a["sans terminal"] and a["hote"] == "hote.test" and a["utilisateur"] == "pi" and a["port"] == "22" and a["cle"] == cle
    # Sans mot de passe : rien pour le demander, et aucun secret dans l'environnement.
    assert a["demande"]["SSH_ASKPASS"] is None and a["demande"]["SSH_ASKPASS_REQUIRE"] is None and not a["secret present"]
    # Un port qui n'est pas 22 est dit, un délai de connexion s'arrondit à la seconde du dessus.
    assert monde.appel(hote="refuse.test")["port"] == "2222"
    assert "ConnectTimeout=1" in monde.appel(hote="muet.test")["arguments"]
    assert "StrictHostKeyChecking=no" in monde.appel(commande=["echo passé"])["arguments"]
    # Rien ne reste dans le dossier temporaire.
    assert os.listdir(tmp_path / "tmp") == []


def test_la_cle_de_l_hote(banc, tmp_path):
    monde = Monde(tmp_path, FAUX_SSH_KNOWN=str(tmp_path / "connus"))
    assert monde.lance(banc, "hotes") == 4
    assert (tmp_path / "connus").read_text(encoding="utf-8").split() == ["neuf.test", "autre.test"]
    assert [a["reglages"]["stricthostkeychecking"] for a in monde.journal() if a.get("hote")] == ["yes", "accept-new", "yes", "no"]


def test_le_mot_de_passe(banc, tmp_path):
    monde = Monde(tmp_path)
    assert monde.lance(banc, "motdepasse") == 12
    a = monde.appel(commande=["echo entré"])
    assert a["arguments"] == ["-T", "-o", "User=pi", "-o", "BatchMode=no", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
                              "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR", "-o", "NumberOfPasswordPrompts=1",
                              "-o", "PreferredAuthentications=password,keyboard-interactive", "-o", "PubkeyAuthentication=no", "hote.test", "echo entré"]
    # ssh demande le mot de passe à ce programme-ci, et à personne d'autre.
    assert a["demande"]["SSH_ASKPASS"] == banc and a["demande"]["SSH_ASKPASS_REQUIRE"] == "force" and a["secret present"]
    assert a["question"] == "pi@hote.test's password: " and a["essais"] == 1
    # Le mot de passe n'est sur aucune ligne de commande.
    for appel in monde.journal():
        assert not any("framboise" in x or "fraise" in x or "sésame" in x for x in appel["arguments"]), appel["arguments"]
    # Avec une clé et un mot de passe : la clé est présentée, et la phrase secrète demandée de la même façon.
    a = monde.appel(commande=["echo par la clé"])
    assert a["question"].startswith("Enter passphrase for key") and "PubkeyAuthentication=no" not in a["arguments"] and "IdentitiesOnly=yes" in a["arguments"]
    # La question par oui ou par non n'a pas eu de réponse.
    assert monde.appel(hote="question.test")["reponse a la question"] is None
    # scp reçoit les mêmes réglages.
    a = monde.appel(programme="scp")
    assert a["demande"]["SSH_ASKPASS"] == banc and "NumberOfPasswordPrompts=1" in a["arguments"]
    assert os.listdir(tmp_path / "tmp") == []


def test_un_client_trop_ancien_pour_le_mot_de_passe(banc, tmp_path):
    monde = Monde(tmp_path, FAUX_SSH_VERSION="OpenSSH_8.2p1 Ubuntu-4ubuntu0.5, OpenSSL 1.1.1f  31 Mar 2020")
    assert monde.lance(banc, "ancien") == 4
    # Rien n'est parti avec un mot de passe : ssh n'a été lancé que pour sa version, et pour la commande par clé.
    assert [a["arguments"][0] for a in monde.journal()] == ["-V", "-T"]


def test_sans_client_openssh(banc, tmp_path):
    monde = Monde(tmp_path)
    monde.env["PATH"] = str(tmp_path / "vide")
    assert monde.lance(banc, "absent") == 6
    assert monde.journal() == []


def test_une_liaison_vers_l_hote(banc, tmp_path):
    monde = Monde(tmp_path)
    assert monde.lance(banc, "liaison") == 17
    # Sans commande : l'hôte seul, et ssh lance l'interpréteur du compte.
    a = monde.appel(commande=[])
    assert a["arguments"][0] == "-T" and a["arguments"][-1] == "hote.test"
    assert monde.appel(commande=["cat"])["arguments"][-2:] == ["hote.test", "cat"]


def test_les_fichiers(banc, tmp_path):
    monde = Monde(tmp_path)
    assert monde.lance(banc, "fichiers") == 28
    travail = os.path.realpath(monde.travail)
    cle = os.path.join(travail, "cle")
    a = monde.appel(programme="scp", vers=os.path.join(os.path.realpath(monde.maison), "recu.txt"))
    assert a["arguments"] == ["-o", "User=pi", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
                              "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR", "-i", cle, "-o", "IdentitiesOnly=yes",
                              "--", os.path.join(travail, "envoi.txt"), "hote.test:recu.txt"]
    assert a["sens"] == "vers l'hôte" and not a["recursif"]
    # Un dossier : « -r », avant le « -- » qui sépare les options des chemins.
    a = monde.appel(programme="scp", vers=os.path.join(os.path.realpath(monde.maison), "copie"))
    assert a["arguments"][-4:] == ["-r", "--", os.path.join(travail, "campagne"), "hote.test:copie"]
    # Une adresse IPv6 : entre crochets devant le chemin, et le port en option.
    a = monde.appel(programme="scp", hote="::1")
    assert a["arguments"][-1] == "[::1]:par-ipv6.txt" and a["arguments"][:2] == ["-o", "Port=2222"]
    # Un chemin qui commence par un tiret, après « -- ».
    a = monde.appel(programme="scp", vers=os.path.join(os.path.realpath(monde.maison), "piege.txt"))
    assert a["arguments"][-3:] == ["--", "-r", "hote.test:piege.txt"]
    # Un nom d'ici avec un « : » part avec « ./ » devant lui.
    assert monde.appel(programme="scp", vers=os.path.join(os.path.realpath(monde.maison), "voie-1.csv"))["arguments"][-2:] == ["./voie:1.csv", "hote.test:voie-1.csv"]
    assert monde.appel(programme="scp", vers="./retour:1.csv")["arguments"][-2:] == ["hote.test:voie-1.csv", "./retour:1.csv"]
    assert monde.appel(programme="scp", sens="depuis l'hôte")["arguments"][-2:] == ["hote.test:recu.txt", os.path.join(travail, "retour.txt")]
    assert os.listdir(tmp_path / "tmp") == []


def test_le_programme_rend_le_mot_de_passe_a_ssh(banc, tmp_path):
    """Le crochet du début de main : ssh relance le programme avec sa question pour seul argument."""
    def demande(question, **env):
        base = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        base.update(env)
        r = subprocess.run([banc, question], capture_output=True, env=base, timeout=60)
        return r.returncode, r.stdout.decode("utf-8")

    secret = {"FILAIRE_SSH_ASKPASS": "1", "FILAIRE_SSH_SECRET": "l'été \"$HOME\" \\ %d;"}
    assert demande("pi@hote.test's password: ", **secret) == (0, "l'été \"$HOME\" \\ %d;\n")
    assert demande("Enter passphrase for key '/home/pi/.ssh/id_ed25519': ", **secret) == (0, "l'été \"$HOME\" \\ %d;\n")
    # Une question par oui ou par non, un accord, un simple avis : jamais le mot de passe.
    assert demande("Are you sure you want to continue connecting (yes/no/[fingerprint])? ", **secret) == (1, "")
    assert demande("Allow use of key?", SSH_ASKPASS_PROMPT="confirm", **secret) == (1, "")
    assert demande("Confirm user presence for key", SSH_ASKPASS_PROMPT="none", **secret) == (0, "")
    # La marque sans le secret : rien à rendre.
    assert demande("pi@hote.test's password: ", FILAIRE_SSH_ASKPASS="1") == (1, "")
    # Sans la marque, le programme s'exécute comme d'habitude, même si un secret traîne dans l'environnement.
    code, sortie = demande("pi@hote.test's password: ", FILAIRE_SSH_SECRET="ne sort pas")
    assert code == 2 and "ne sort pas" not in sortie and "usage" in sortie


# --- les branches Windows -----------------------------------------------------------------------------------

def test_les_branches_windows_contre_des_doublures(tmp_path):
    """fl_ssh.h lu comme sous Windows (tests/banc_ssh_windows.cpp) : il se compile sans un avertissement, demande
    OpenSSH 8.6 pour un mot de passe, lit le mot de passe dans l'environnement en UTF-16 et le rend en UTF-8, donne
    à ssh le chemin de l'exécutable que Windows rend, et dit quoi installer quand le client manque."""
    exe = str(tmp_path / "banc_ssh_windows")
    sources = [os.path.join(HERE, "banc_ssh_windows.cpp"), os.path.join(RESOURCES, "link_transport.cpp")]
    commun = ["-std=c++17", *WARNINGS, "-pthread", "-I", RESOURCES, "-I", os.path.join(HERE, "winstub")]
    r = subprocess.run(["g++", "-O1", "-g", *commun, "-o", exe, *sources], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:6000]
    r = subprocess.run(["clang++", *commun, "-fsyntax-only", sources[0]], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:6000]

    def scene(nom, verifications, **plus):
        d = tmp_path / nom
        d.mkdir()
        monde = Monde(d, **plus)
        if nom == "absent":
            monde.env["PATH"] = str(d / "vide")
        assert monde.lance(exe, nom) == verifications
        return monde

    monde = scene("ancien", 4, FAUX_SSH_VERSION="OpenSSH_for_Windows_8.1p1, LibreSSL 3.0.2")
    assert [a["arguments"][0] for a in monde.journal()] == ["-V", "-T"]      # rien n'est parti avec le mot de passe
    monde = scene("recent", 3, FAUX_SSH_VERSION="OpenSSH_for_Windows_9.5p1, LibreSSL 3.8.2", FAUX_SSH_PASSWORD="frâmboise ✓")
    a = monde.appel(commande=["echo entré"])
    assert a["demande"]["SSH_ASKPASS"] == exe and a["demande"]["SSH_ASKPASS_REQUIRE"] == "force" and a["secret present"]
    assert monde.appel(commande=["cat"])["demande"]["SSH_ASKPASS"] == exe
    assert scene("absent", 2).journal() == []
    # Le client installé, mais pas dans PATH : ssh est pris dans %SystemRoot%\\System32\\OpenSSH, et scp là où un
    # programme 32 bits le voit (Sysnative). Sous Linux, ces chemins sont des noms de fichiers comme les autres.
    d = tmp_path / "ailleurs"
    d.mkdir()
    monde = Monde(d, FAUX_SSH_VERSION="OpenSSH_for_Windows_9.5p1, LibreSSL 3.8.2")
    racine = str(d / "Windows")
    for nom, dossier in (("ssh", "System32"), ("scp", "Sysnative")):
        shutil.copy(str(d / "bin" / nom), racine + "\\" + dossier + "\\OpenSSH\\" + nom + ".exe")
    monde.env.update(PATH=str(d / "vide"), SystemRoot=racine)
    assert monde.lance(exe, "ailleurs") == 3
    assert [a["programme"] for a in monde.journal()] == ["ssh", "ssh", "scp"]
