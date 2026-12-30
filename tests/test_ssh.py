"""SSH dans les VI (0.37) : la connexion, une commande exécutée à distance, une liaison vers l'hôte, les fichiers
par SCP ; le type « connexion SSH », ses variables et le format 24 ; le code généré et son programme.

Le programme généré lance le client OpenSSH du système. La machine des essais n'en a pas : un faux client
(tests/faux_ssh.py), mis en tête de PATH, en tient lieu. Il lit sa ligne de commande comme ssh et scp, demande
le mot de passe comme eux (au programme que désigne SSH_ASKPASS), et exécute la commande « distante » sur place.
Ces essais vérifient donc ce que le programme passe à ssh et ce qu'il fait de ses réponses, pas OpenSSH lui-même.

    python3 -m pytest tests/test_ssh.py
"""
import json
import os
import subprocess
import time

import pytest

from faux_ssh import installe
from harness import ROOT, Server
from test_arrays import strict
from test_core import check, cli, make_project, node, wire
from test_structures import generated, struct
from test_synchro import sequence, task, wait
from test_variables import const, rd, show, var, wr
from test_web import Plan, essai, lance, valeurs

pytestmark = pytest.mark.skipif(os.name == "nt", reason="le faux client OpenSSH est un script pour /bin/sh")

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    CATALOGUE = {b["id"]: b for b in json.load(_f)["blocks"]}


class Monde:
    """Le faux client en tête de PATH, le dossier du compte « distant », une clé que l'hôte accepte et une autre,
    et le journal de ce que ssh et scp ont reçu."""

    def __init__(self, tmp_path, monkeypatch):
        self.racine = tmp_path / "monde"
        self.maison = self.racine / "maison"
        for d in (self.maison, self.racine / "tmp"):
            d.mkdir(parents=True)
        self.cle = str(self.racine / "cle")
        self.autre_cle = str(self.racine / "autre-cle")
        for chemin in (self.cle, self.autre_cle):
            with open(chemin, "w", encoding="utf-8") as f:
                f.write("-----BEGIN OPENSSH PRIVATE KEY-----\n")
        self.journal_ = self.racine / "journal.jsonl"
        monkeypatch.setenv("PATH", installe(str(self.racine / "bin")) + os.pathsep + os.environ["PATH"])
        monkeypatch.setenv("FAUX_SSH_HOME", os.path.realpath(self.maison))
        monkeypatch.setenv("FAUX_SSH_JOURNAL", str(self.journal_))
        monkeypatch.setenv("FAUX_SSH_KEY", self.cle)
        monkeypatch.setenv("TMPDIR", str(self.racine / "tmp"))
        for nom in ("SSH_ASKPASS", "SSH_ASKPASS_REQUIRE", "DISPLAY", "FAUX_SSH_KNOWN", "FAUX_SSH_VERSION", "FAUX_SSH_PASSWORD", "FAUX_SSH_PHRASE", "FAUX_SSH_LENT"):
            monkeypatch.delenv(nom, raising=False)

    def journal(self):
        if not self.journal_.exists():
            return []
        return [json.loads(line) for line in self.journal_.read_text(encoding="utf-8").splitlines()]

    def appel(self, **criteres):
        for a in self.journal():
            if all(a.get(k) == v for k, v in criteres.items()):
                return a
        raise AssertionError("aucun appel %r dans %r" % (criteres, [(a["programme"], a.get("commande")) for a in self.journal()]))

    def restes(self):
        """Ce que les blocs ont laissé dans le dossier temporaire : rien, si tout va bien."""
        return [n for n in os.listdir(self.racine / "tmp") if n.startswith("filaire-ssh-")]


@pytest.fixture
def monde(tmp_path, monkeypatch):
    return Monde(tmp_path, monkeypatch)


def executable(d):
    return os.path.join(d, "build", "bin", "P")


# --- une commande ---------------------------------------------------------------------------------------------

def test_executer_a_distance(monde, tmp_path):
    """« Connexion SSH » puis « Exécuter à distance » : la sortie de la commande, sa sortie d'erreur, son code ;
    son entrée ; la connexion qui passe d'un bloc au suivant ; ce que ssh reçoit, argument par argument."""
    p = Plan()
    a = p.bloc("ssh.available")
    p.sortie("disponible", (a, "found"))
    p.sortie("version", (a, "version"))
    c = p.bloc("ssh.connection", host="hote.test", user="pi", key=monde.cle)
    r = p.bloc("ssh.run", ssh=(c, "out"), command="echo bonjour; echo attention >&2; exit 3")
    p.sortie("sortie", (r, "result"))
    p.sortie("erreurs", (r, "errors"))
    p.sortie("code", (r, "code"))
    r2 = p.bloc("ssh.run", ssh=(r, "out"), command="cat", input="ligne 1\nligne 2\n\n")
    p.sortie("longueur de l'écho", (p.bloc("str.length", s=(r2, "result")), "out"))
    p.sortie("code de l'écho", (r2, "code"))
    # « utilisateur@hôte » dans l'hôte, un port, une clé d'hôte que l'on ne vérifie pas, un délai de connexion.
    c2 = p.bloc("ssh.connection", {"port": 2222, "hostkey": "no", "timeout": 3500}, host="pi@hote.test", key=monde.cle)
    r3 = p.bloc("ssh.run", {"timeout": -1, "strict": True}, ssh=(c2, "out"), command="pwd")
    p.sortie("dossier", (r3, "result"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, out = lance(d)
    assert valeurs(lignes) == {"disponible": "true", "version": "OpenSSH_9.6p1 Faux-1, OpenSSL 3.0.13 30 Jan 2024", "sortie": "bonjour", "erreurs": "attention",
                               "code": "3", "longueur de l'écho": "15", "code de l'écho": "0", "dossier": os.path.realpath(monde.maison)}, out
    # Ce que ssh a reçu : des options, l'hôte, et la commande en un seul argument que rien n'a interprété ici.
    a = monde.appel(commande=["echo bonjour; echo attention >&2; exit 3"])
    assert a["arguments"] == ["-T", "-o", "User=pi", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
                              "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR", "-i", monde.cle, "-o", "IdentitiesOnly=yes",
                              "hote.test", "echo bonjour; echo attention >&2; exit 3"]
    assert a["demande"]["SSH_ASKPASS"] is None and not a["secret present"]
    a = monde.appel(commande=["pwd"])
    assert a["arguments"][:11] == ["-T", "-o", "Port=2222", "-o", "User=pi", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=4"]
    assert [x["arguments"] for x in monde.journal()].count(["-V"]) == 1 and monde.restes() == []

    # Le code généré : le point d'entrée répond d'abord à ssh, et le projet emporte fl_ssh.h et les liaisons.
    principal = generated(d, "main.cpp")
    assert '#include "fl_ssh.h"' in principal
    assert "int main(int argc, char** argv)\n{\n    // SSH" in principal
    assert "    if (const int asked = flrt::ssh_askpass(argc, argv); asked >= 0) return asked;\n    flrt::init_console();" in principal
    cpp = generated(d)
    assert 'flrt::ssh_connection(std::string("hote.test"), std::string("pi"), std::string(), ' in cpp.replace('std::string("")', "std::string()") or "flrt::ssh_connection(" in cpp
    assert "flrt::ssh_run(" in cpp and '#include "fl_ssh.h"' in cpp
    fichiers = set(os.listdir(os.path.join(d, "build", "gen")))
    assert {"fl_ssh.h", "fl_link.h", "link_transport.h", "link_transport.cpp"} <= fichiers and "fl_web.h" not in fichiers
    assert "ws2_32" in generated(d, "CMakeLists.txt")
    strict(d)


def test_sans_ssh_le_point_d_entree_ne_change_pas(tmp_path):
    """Un projet sans bloc SSH n'en emporte rien : ni le crochet du point d'entrée, ni fl_ssh.h."""
    p = Plan()
    p.sortie("longueur", (p.bloc("str.length", s="abc"), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, out = lance(d)
    assert lignes == ["longueur = 3"], out
    assert "ssh" not in generated(d, "main.cpp") and "fl_ssh.h" not in os.listdir(os.path.join(d, "build", "gen"))


# --- le mot de passe ------------------------------------------------------------------------------------------

def test_par_mot_de_passe(monde, tmp_path):
    """Avec un mot de passe, ssh le demande au programme généré lui-même, qu'il relance pour cela : le mot de
    passe n'est sur aucune ligne de commande. Avec une clé en plus, c'est sa phrase secrète."""
    p = Plan()
    c = p.bloc("ssh.connection", host="hote.test", user="pi", password="fram \"boise\" $HOME é")
    r = p.bloc("ssh.run", ssh=(c, "out"), command="echo entré")
    p.sortie("par mot de passe", (r, "result"))
    k = p.bloc("ssh.connection", host="hote.test", user="pi", password="sésame", key=monde.cle)
    r2 = p.bloc("ssh.run", ssh=(k, "out"), command="echo ouvert")
    p.sortie("par clé et phrase secrète", (r2, "result"))
    e = p.bloc("ssh.upload", ssh=(r, "out"), local=monde.cle, remote="copie-de-la-cle")
    lien = p.bloc("ssh.open", ssh=(e, "out"), command="cat")
    q = p.bloc("link.query", link=(lien, "out"), question="par la liaison")
    p.sortie("réponse", (q, "answer"))
    p.bloc("link.close", link=(q, "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("build", d)
    assert code == 0, out
    exe = executable(d)
    env = dict(os.environ, FAUX_SSH_PASSWORD="fram \"boise\" $HOME é", FAUX_SSH_PHRASE="sésame")
    r = subprocess.run([exe], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0 and r.stderr == "", r.stdout + r.stderr
    assert valeurs(r.stdout.splitlines()) == {"par mot de passe": "entré", "par clé et phrase secrète": "ouvert", "réponse": "par la liaison"}, r.stdout
    assert (monde.maison / "copie-de-la-cle").exists()
    a = monde.appel(commande=["echo entré"])
    assert a["arguments"] == ["-T", "-o", "User=pi", "-o", "BatchMode=no", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
                              "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR", "-o", "NumberOfPasswordPrompts=1",
                              "-o", "PreferredAuthentications=password,keyboard-interactive", "-o", "PubkeyAuthentication=no", "hote.test", "echo entré"]
    # ssh a posé sa question au programme généré, par son chemin, et à lui seul.
    assert a["demande"] == {"SSH_ASKPASS": os.path.realpath(exe), "SSH_ASKPASS_REQUIRE": "force", "DISPLAY": None} and a["secret present"]
    assert a["question"] == "pi@hote.test's password: " and a["essais"] == 1
    a = monde.appel(commande=["echo ouvert"])
    assert a["question"].startswith("Enter passphrase for key") and "PubkeyAuthentication=no" not in a["arguments"] and "IdentitiesOnly=yes" in a["arguments"]
    assert monde.appel(programme="scp")["demande"]["SSH_ASKPASS"] == os.path.realpath(exe)
    assert monde.appel(commande=["cat"])["demande"]["SSH_ASKPASS_REQUIRE"] == "force"
    for appel in monde.journal():
        assert not any("boise" in x or "sésame" in x for x in appel["arguments"]), appel["arguments"]
    assert monde.restes() == []

    # Le crochet, appelé comme ssh l'appelle : la question pour seul argument, la marque dans l'environnement.
    def demande(question, **plus):
        r = subprocess.run([exe, question], capture_output=True, env={"PATH": os.environ["PATH"], **plus}, timeout=60)
        return r.returncode, r.stdout.decode("utf-8")

    assert demande("pi@hote.test's password: ", FILAIRE_SSH_ASKPASS="1", FILAIRE_SSH_SECRET="mûre") == (0, "mûre\n")
    assert demande("Are you sure you want to continue connecting (yes/no/[fingerprint])? ", FILAIRE_SSH_ASKPASS="1", FILAIRE_SSH_SECRET="mûre") == (1, "")
    # Sans la marque, c'est le programme ordinaire : il refuse un argument qu'il ne connaît pas, et ne dit rien du secret.
    code, sortie = demande("pi@hote.test's password: ", FILAIRE_SSH_SECRET="mûre")
    assert code == 2 and "mûre" not in sortie

    # Un mot de passe refusé.
    mauvais = Plan()
    mauvais.bloc("ssh.run", ssh=(mauvais.bloc("ssh.connection", host="hote.test", user="pi", password="fraise"), "out"), command="echo non")
    d2 = make_project(str(tmp_path), {"Main": mauvais.vi()}, name="Mauvais")
    code, out = cli("run", d2)
    assert code == 1 and "Erreur -10 : impossible d'exécuter « echo non » sur pi@hote.test : identifiants refusés par hote.test" in out and "fraise" not in out, out


# --- une liaison ----------------------------------------------------------------------------------------------

def test_une_liaison_ssh(monde, tmp_path):
    """« Ouvrir une liaison SSH » rend une liaison comme les autres : on y écrit, on y lit, on attend la fin du
    programme. Sans commande, c'est l'interpréteur du compte. Une connexion qui échoue ferme la liaison, et le
    code de sortie est 255."""
    p = Plan()
    c = p.bloc("ssh.connection", host="hote.test", user="pi", key=monde.cle)
    lien = p.bloc("ssh.open", ssh=(c, "out"), command="tr a-z A-Z")
    info = p.bloc("link.info", link=(lien, "out"))
    p.sortie("nom", (info, "name"))
    p.sortie("sorte", (info, "kind"))
    e = p.bloc("link.write_line", link=(info, "out"), line="bonjour")
    f = p.bloc("link.finish", link=(e, "out"))
    l = p.bloc("link.read_line", link=(f, "out"), timeout=5000)
    p.sortie("majuscules", (l, "line"))
    w = p.bloc("link.process_wait", link=(l, "out"), timeout=5000)
    p.sortie("code", (w, "code"))
    p.bloc("link.close", link=(w, "out"))
    # L'interpréteur du compte : chaque ligne écrite est une commande.
    shell = p.bloc("ssh.open", ssh=(c, "out"))
    q = p.bloc("link.query", link=(shell, "out"), question="echo $((6 * 7))")
    p.sortie("calcul", (q, "answer"))
    q2 = p.bloc("link.write_line", link=(q, "out"), line="exit 7")
    w2 = p.bloc("link.process_wait", link=(q2, "out"), timeout=5000)
    p.sortie("code de l'interpréteur", (w2, "code"))
    p.bloc("link.close", link=(w2, "out"))
    # Une connexion refusée : ce que ssh en dit rejoint la sortie, puis la liaison se ferme.
    refus = p.bloc("ssh.open", {"merge": True}, ssh=(p.bloc("ssh.connection", host="refuse.test", key=monde.cle), "out"), command="cat")
    l3 = p.bloc("link.read_line", link=(refus, "out"), timeout=5000)
    p.sortie("ce que dit ssh", (l3, "line"))
    l4 = p.bloc("link.read_line", link=(l3, "out"), timeout=5000)
    p.sortie("fermée", (l4, "closed"))
    w3 = p.bloc("link.process_wait", link=(l4, "out"), timeout=5000)
    p.sortie("code du refus", (w3, "code"))
    p.bloc("link.close", link=(w3, "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, out = lance(d)
    assert valeurs(lignes) == {"nom": "la session SSH vers pi@hote.test", "sorte": "session SSH", "majuscules": "BONJOUR", "code": "0", "calcul": "42",
                               "code de l'interpréteur": "7", "ce que dit ssh": "ssh: connect to host refuse.test port 22: Connection refused",
                               "fermée": "true", "code du refus": "255"}, out
    assert monde.appel(commande=[])["arguments"][-1] == "hote.test"
    strict(d)


# --- les fichiers ---------------------------------------------------------------------------------------------

def test_envoyer_et_recuperer_des_fichiers(monde, tmp_path):
    """« Envoyer un fichier (SCP) » et « Récupérer un fichier (SCP) » : un fichier, un dossier avec son contenu,
    le chemin rendu ; ce que scp reçoit."""
    ici = tmp_path / "ici"
    (ici / "campagne" / "essai 1").mkdir(parents=True)
    (ici / "retour").mkdir()
    (ici / "mesures.csv").write_text("t;u\n0;12.4\n", encoding="utf-8")
    (ici / "campagne" / "essai 1" / "a.csv").write_text("1;2\n", encoding="utf-8")
    p = Plan()
    c = p.bloc("ssh.connection", host="hote.test", user="pi", key=monde.cle)
    e = p.bloc("ssh.upload", ssh=(c, "out"), local=str(ici / "mesures.csv"), remote="recu.csv")
    e2 = p.bloc("ssh.upload", {"recursive": True, "timeout": 30000}, ssh=(e, "out"), local=str(ici / "campagne"), remote="copie")
    r = p.bloc("ssh.download", ssh=(e2, "out"), remote="recu.csv", local=str(ici / "retour.csv"))
    p.sortie("fichier", (r, "file"))
    r2 = p.bloc("ssh.download", ssh=(r, "out"), remote="recu.csv", local=str(ici / "retour"))
    p.sortie("dans un dossier", (r2, "file"))
    r3 = p.bloc("ssh.download", {"recursive": True}, ssh=(r2, "out"), remote="copie", local=str(ici / "retour"))
    p.sortie("un dossier", (r3, "file"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, out = lance(d)
    assert valeurs(lignes) == {"fichier": str(ici / "retour.csv"), "dans un dossier": str(ici / "retour" / "recu.csv"), "un dossier": str(ici / "retour" / "copie")}, out
    assert (monde.maison / "recu.csv").read_text(encoding="utf-8") == "t;u\n0;12.4\n"
    assert (monde.maison / "copie" / "essai 1" / "a.csv").read_text(encoding="utf-8") == "1;2\n"
    assert (ici / "retour.csv").read_text(encoding="utf-8") == "t;u\n0;12.4\n" and (ici / "retour" / "recu.csv").exists()
    assert (ici / "retour" / "copie" / "essai 1" / "a.csv").read_text(encoding="utf-8") == "1;2\n"
    a = monde.appel(programme="scp", sens="vers l'hôte")
    assert a["arguments"] == ["-o", "User=pi", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10",
                              "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR", "-i", monde.cle, "-o", "IdentitiesOnly=yes",
                              "--", str(ici / "mesures.csv"), "hote.test:recu.csv"]
    assert monde.appel(programme="scp", recursif=True)["arguments"][-4:] == ["-r", "--", str(ici / "campagne"), "hote.test:copie"]
    assert monde.appel(programme="scp", sens="depuis l'hôte")["arguments"][-3:] == ["--", "hote.test:recu.csv", str(ici / "retour.csv")]
    assert monde.restes() == []
    strict(d)


# --- les erreurs ----------------------------------------------------------------------------------------------

def test_erreurs(monde, tmp_path):
    """Une valeur refusée lève l'erreur −4, avant que rien ne parte ; un fichier qui manque ici, −3 ; une
    connexion qui échoue, une commande trop longue, un fichier qui manque là-bas, −10, avec ce qu'en dit ssh."""
    cas = []

    def un(attendu_code, attendu, construit):
        plan = Plan(f"p{len(cas)}_")
        construit(plan)
        cas.append((str(attendu_code), attendu, essai(len(cas), plan)))

    def vers(p, hote="hote.test", **plus):
        return (p.bloc("ssh.connection", plus.pop("props", None), host=hote, **{"user": "pi", "key": monde.cle, **plus}), "out")

    un(-4, "l'hôte de la connexion SSH est vide : un nom, ou une adresse (« 192.168.1.20 »)", lambda p: p.bloc("ssh.connection", host=""))
    un(-4, "hôte SSH incorrect : « -oProxyCommand=calc »", lambda p: p.bloc("ssh.connection", host="-oProxyCommand=calc"))
    un(-4, "nom d'utilisateur incorrect : « jean dupont »", lambda p: p.bloc("ssh.connection", host="hote.test", user="jean dupont"))
    un(-4, "deux noms d'utilisateur : « root », et celui de « pi@hote.test »", lambda p: p.bloc("ssh.connection", host="pi@hote.test", user="root"))
    un(-4, "le port 0 n'existe pas (de 1 à 65535 ; 22 d'ordinaire pour SSH)", lambda p: p.bloc("ssh.connection", {"port": 0}, host="hote.test"))
    un(-4, "délai de connexion de 0 ms : au moins 1 ms", lambda p: p.bloc("ssh.connection", {"timeout": 0}, host="hote.test"))
    un(-4, "un mot de passe ne contient ni fin de ligne ni caractère nul", lambda p: p.bloc("ssh.connection", host="hote.test", password="deux\nlignes"))
    un(-4, "la commande à exécuter à distance est vide", lambda p: p.bloc("ssh.run", ssh=vers(p), command=" "))
    un(-4, "une commande ne commence pas par un tiret : ssh y lirait une de ses options (« -v »)", lambda p: p.bloc("ssh.run", ssh=vers(p), command="-v"))
    un(-4, "délai de 0 ms : au moins 1 ms, ou −1 pour ne pas en fixer", lambda p: p.bloc("ssh.run", {"timeout": 0}, ssh=vers(p), command="ls"))
    un(-3, f"clé SSH introuvable : « {tmp_path / 'pas-de-cle'} » (le fichier de la clé privée, sans « .pub »)",
       lambda p: p.bloc("ssh.run", ssh=vers(p, key=str(tmp_path / "pas-de-cle")), command="ls"))
    un(-10, "impossible d'exécuter « ls » sur pi@hote.test : hote.test n'accepte aucune des clés présentées : la clé publique doit figurer dans le fichier "
            "~/.ssh/authorized_keys du compte (pi@hote.test: Permission denied (publickey,password).)",
       lambda p: p.bloc("ssh.run", ssh=vers(p, key=monde.autre_cle), command="ls"))
    un(-10, "impossible d'exécuter « ls » sur pi@inconnu.test : hôte introuvable : « inconnu.test » n'est ni une adresse, ni un nom que le réseau connaît",
       lambda p: p.bloc("ssh.run", ssh=vers(p, "inconnu.test"), command="ls"))
    un(-10, "impossible d'exécuter « ls » sur pi@refuse.test, port 2222 : connexion refusée par refuse.test:2222 : rien n'y écoute, le serveur SSH n'y est "
            "peut-être pas lancé (ssh: connect to host refuse.test port 2222: Connection refused)",
       lambda p: p.bloc("ssh.run", ssh=vers(p, "refuse.test", props={"port": 2222}), command="ls"))
    un(-10, "impossible d'exécuter « ls » sur pi@muet.test : pas de réponse de muet.test",
       lambda p: p.bloc("ssh.run", ssh=vers(p, "muet.test", props={"timeout": 1000}), command="ls"))
    un(-10, "la clé de change.test n'est plus celle que cette machine connaît : si l'hôte a été réinstallé, oubliez l'ancienne par « ssh-keygen -R change.test »",
       lambda p: p.bloc("ssh.run", ssh=vers(p, "change.test"), command="ls"))
    un(-10, "impossible d'exécuter « sleep 20 » sur pi@hote.test : pas fini dans le délai (300 ms), et arrêté",
       lambda p: p.bloc("ssh.run", {"timeout": 300}, ssh=vers(p), command="sleep 20"))
    un(-10, "la commande « echo 'plus de place' >&2; exit 4 » a fini sur pi@hote.test avec le code 4 : plus de place",
       lambda p: p.bloc("ssh.run", {"strict": True}, ssh=vers(p), command="echo 'plus de place' >&2; exit 4"))
    un(-3, f"fichier à envoyer introuvable : « {tmp_path / 'absent.csv'} »", lambda p: p.bloc("ssh.upload", ssh=vers(p), local=str(tmp_path / "absent.csv"), remote="x"))
    un(-3, f"« {tmp_path} » est un dossier : cochez la propriété « Un dossier, avec son contenu » pour l'envoyer",
       lambda p: p.bloc("ssh.upload", ssh=vers(p), local=str(tmp_path), remote="x"))
    un(-4, "le chemin d'arrivée, sur l'hôte, est vide", lambda p: p.bloc("ssh.upload", ssh=vers(p), local=monde.cle, remote=""))
    un(-10, "impossible de prendre « absent.csv » sur pi@hote.test : fichier ou dossier introuvable (scp: absent.csv: No such file or directory)",
       lambda p: p.bloc("ssh.download", ssh=vers(p), remote="absent.csv", local=str(tmp_path / "x.csv")))
    un(-3, f"le dossier où écrire « {tmp_path / 'nulle part' / 'x.csv'} » n'existe pas",
       lambda p: p.bloc("ssh.download", ssh=vers(p), remote="absent.csv", local=str(tmp_path / "nulle part" / "x.csv")))
    un(-10, f"impossible d'envoyer « {monde.cle} » à pi@refuse.test : connexion refusée par refuse.test",
       lambda p: p.bloc("ssh.upload", ssh=vers(p, "refuse.test"), local=monde.cle, remote="x"))
    un(-4, "une commande ne commence pas par un tiret", lambda p: p.bloc("ssh.open", ssh=vers(p), command="-v"))
    d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
    debut = time.monotonic()
    lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, texte, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and texte in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], texte)
    assert not (tmp_path / "x.csv").exists() and monde.restes() == []
    strict(d)


def test_une_connexion_jamais_creee(monde, tmp_path):
    """Une variable de type connexion SSH que rien n'a écrite : le bloc qui la reçoit le dit, et le programme
    s'arrête sur l'erreur que rien n'attrape."""
    nodes = [rd("n1", "v1", 40, 40), const("n2", "string", "ls", 40, 100), node("n3", "ssh.run", 200, 40)]
    wires = [wire(1, ("n1", "out"), ("n3", "ssh")), wire(2, ("n2", "out"), ("n3", "command"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("v1", "banc", "ssh")])})
    code, out = cli("run", d)
    assert code == 1 and "Erreur -10 : connexion SSH jamais créée : câblez la sortie de « Connexion SSH »" in out, out
    assert monde.journal() == []


def test_sans_client_openssh(monde, tmp_path, monkeypatch):
    """Sur une machine sans client OpenSSH : « SSH disponible ? » rend faux, et un bloc qui s'en sert dit quoi
    installer."""
    p = Plan()
    a = p.bloc("ssh.available")
    p.sortie("disponible", (a, "found"))
    p.sortie("longueur de la version", (p.bloc("str.length", s=(a, "version")), "out"))
    p.bloc("ssh.run", ssh=(p.bloc("ssh.connection", host="hote.test"), "out"), command="ls")
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("build", d)
    assert code == 0, out
    vide = tmp_path / "vide"
    vide.mkdir()
    r = subprocess.run([executable(d)], capture_output=True, text=True, encoding="utf-8", env={"PATH": str(vide)}, timeout=60)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "impossible d'exécuter « ls » sur hote.test : « ssh » est introuvable sur cette machine ; installez le client OpenSSH (le paquet « openssh-client »)" in r.stderr
    assert monde.journal() == []


# --- le type, ses variables, le format des fichiers -----------------------------------------------------------

def test_variables_globales_et_sous_vi(monde, tmp_path):
    """Une connexion SSH est une référence comme les autres : elle se range dans une variable, locale ou
    globale, passe par une borne à un sous-VI, et ses copies désignent la même connexion."""
    # Le sous-VI : une connexion et une commande en entrée ; la connexion et la sortie de la commande en sortie.
    enfant = Plan("c")
    x = enfant.bloc("ssh.run", ssh=(enfant.pose(rd("cin", "s", 0, 0)), "out"), command=(enfant.pose(rd("cq", "q", 0, 0)), "out"))
    enfant.fil((x, "out"), (enfant.pose(wr("co", "o", 0, 0)), "in"))
    enfant.fil((x, "result"), (enfant.pose(wr("cr", "r", 0, 0)), "in"))
    nodes, wires, _ = enfant.vi()
    child = (nodes, wires, [var("s", "Connexion", "ssh", "in"), var("q", "Commande", "string", "in", ""),
                            var("o", "Connexion suivante", "ssh", "out"), var("r", "Sortie", "string", "out")])
    p = Plan()
    c = p.bloc("ssh.connection", host="pi@hote.test", key=monde.cle)
    p.fil((c, "out"), (p.pose(wr("g1", "gs", 0, 0)), "in"))
    appel = p.bloc("subvi", {"vi": "Distant"}, s=(p.pose(rd("g2", "gs", 0, 0)), "out"), q="echo par la borne")
    p.sortie("par la borne", (appel, "r"))
    p.fil((appel, "o"), (p.pose(wr("l1", "vl", 0, 0)), "in"))
    r = p.bloc("ssh.run", ssh=(p.pose(rd("l2", "vl", 0, 0)), "out"), command="echo par la variable")
    p.sortie("par la variable", (r, "result"))
    nodes, wires, variables = p.vi()
    main = (nodes, wires, variables + [var("vl", "courante", "ssh")])
    d = make_project(str(tmp_path), {"Main": main, "Distant": child}, globals=[{"id": "gs", "name": "banc", "type": "ssh"}])
    lignes, out = lance(d)
    assert lignes == ["par la borne = par la borne", "par la variable = par la variable"], out
    # L'en-tête du sous-VI annonce le type sans inclure la bibliothèque ; la globale est une connexion non créée.
    header = generated(d, "vi_Distant.h")
    assert "class Ssh;" in header and '#include "fl_ssh.h"' not in header and '#include "fl_link.h"' not in header and "const flrt::Ssh& " in header, header
    assert "flrt::Ssh banc;" in generated(d, "fl_globals.cpp")
    assert [a["commande"] for a in monde.journal() if a.get("commande")] == [["echo par la borne"], ["echo par la variable"]]
    strict(d)


def test_ce_que_l_analyse_refuse(tmp_path):
    """Une connexion SSH ne forme pas de tableau, ne passe que par les blocs qui s'en servent, et une globale de
    ce type n'est pas une constante. Une entrée « connexion » sans fil est une erreur."""
    boucle = struct("n2", "for", 100, 0, 300, 140, tunnels=[("t1", "out", 40, "index")], frames=[([node("n3", "ssh.connection", 20, 20)],
                                                                                           [wire(10, ("n3", "out"), ("n2", "t1"))])])
    code, out = check(tmp_path / "tableau", {"Main": ([const("n1", "i32", 2, 0, 0), boucle, node("n4", "ssh.run", 40, 300),
                                                       node("n5", "ssh.connection", 300, 300), show("n6", 520, 300)],
                                                      [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n5", "out"), ("n6", "x"))])},
                      globals=[{"id": "gs", "name": "banc", "type": "ssh", "const": True}])
    assert code == 1
    assert "Une connexion SSH ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de la boucle For." in out, out
    assert "La variable globale « banc » ne peut pas être une constante : une connexion SSH se crée pendant l'exécution, par le bloc « Connexion SSH »." in out, out
    assert "« Afficher » ne prend pas de connexion SSH : seuls les blocs de la famille Liaisons s'en servent." in out, out
    assert "erreur [Main / n4]" in out and "connexion" in out, out


def test_format_24(tmp_path):
    """Une variable de type connexion SSH fait un VI au format 24 ; sans elle, le format reste celui d'avant, que
    les blocs du groupe ne changent pas."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        data = {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}, "variables": [var("v1", "banc", "ssh")]}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 24
        data = {"format": 18, "description": "", "diagram": {"nodes": [node("n1", "ssh.connection", 0, 0), node("n2", "ssh.run", 200, 0)],
                                                             "wires": [wire(1, ("n1", "out"), ("n2", "ssh"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] < 22
    # Un fichier d'une version à venir n'est pas lu.
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- dans une tâche -------------------------------------------------------------------------------------------

def test_une_tache_priee_de_s_arreter_abandonne_sa_commande(monde, tmp_path):
    """Une tâche attend la fin d'une commande distante qui dure ; le VI la prie de s'arrêter. La commande est
    abandonnée, comme toute attente : pas d'erreur, une sortie vide, le code −1. La suite de la tâche s'exécute,
    une commande demandée ensuite ne part pas, et le programme rend la main sans attendre les vingt secondes."""
    attente = task("t", 200, 40, 1300, 260, [
        const("h", "string", "pi@hote.test", 20, 40), const("kc", "string", monde.cle, 20, 100), node("c", "ssh.connection", 160, 40),
        const("k1", "string", "sleep 20; echo trop tard", 260, 150), node("g", "ssh.run", 420, 40, timeout=-1),
        node("l", "str.length", 620, 40), show("sortie", 740, 40), show("code", 740, 100),
        const("k2", "string", "echo encore", 700, 170), node("g2", "ssh.run", 860, 40),
        node("l2", "str.length", 1040, 40), show("sortie2", 1150, 40), show("code2", 1150, 100),
        const("f", "string", "la tâche a fini", 1100, 200), show("fin", 1200, 200),
    ], [
        wire("t0", ("h", "out"), ("c", "host")), wire("t0b", ("kc", "out"), ("c", "key")), wire("t1", ("c", "out"), ("g", "ssh")),
        wire("t1b", ("k1", "out"), ("g", "command")), wire("t2", ("g", "result"), ("l", "s")), wire("t3", ("l", "out"), ("sortie", "x")),
        wire("t4", ("g", "code"), ("code", "x")), wire("t5", ("g", "out"), ("g2", "ssh")), wire("t5b", ("k2", "out"), ("g2", "command")),
        wire("t6", ("g2", "result"), ("l2", "s")), wire("t7", ("l2", "out"), ("sortie2", "x")), wire("t8", ("g2", "code"), ("code2", "x")),
        wire("t9", ("f", "out"), ("fin", "x")),
    ])
    wait_nodes, wait_wires = wait("s2", 600, 20, 40)
    seq = sequence("s1", 200, 340, 400, 160, [
        (wait_nodes, wait_wires),
        ([node("s3", "sync.stop_request", 40, 40)], [wire("s4", ("s1", "x1"), ("s3", "token"))]),
    ], tunnels=[("x1", "in", 40)])
    main = ([node("m1", "sync.stop_obtain", 20, 20), attente, seq], [wire(1, ("m1", "out"), ("t", "token")), wire(2, ("m1", "out"), ("s1", "x1"))])
    d = make_project(str(tmp_path), {"Main": main})
    code, out = cli("build", d)
    assert code == 0, out
    debut = time.monotonic()
    r = subprocess.run([executable(d)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    duree = time.monotonic() - debut
    assert r.returncode == 0 and r.stderr == "", r.stdout + r.stderr
    assert r.stdout.splitlines() == ["0", "-1", "0", "-1", "la tâche a fini"], r.stdout
    assert duree < 8, duree
    # Une seule commande est partie : la seconde, demandée après l'arrêt, n'a pas lancé ssh.
    assert [a["commande"] for a in monde.journal() if a.get("commande")] == [["sleep 20; echo trop tard"]]
    assert monde.restes() == []
    strict(d)


# --- tous les blocs du groupe ---------------------------------------------------------------------------------

def test_chaque_bloc_du_groupe_se_compile(tmp_path):
    """Le code de chaque bloc SSH, tel que le catalogue l'écrit, se compile sans le moindre avertissement avec
    g++ et clang++ : un VI qui les contient tous, câblés au plus simple, et que l'on n'exécute pas."""
    groupe = [b for b in CATALOGUE.values() if b["id"].startswith("ssh.")]
    assert [b["id"] for b in groupe] == ["ssh.connection", "ssh.run", "ssh.open", "ssh.upload", "ssh.download", "ssh.available"]
    assert all(b["category"] == "Liaisons" and b["group"] == "SSH" and b["includes"] == ['"fl_ssh.h"'] for b in groupe)
    nodes = [rd("sv", "vs", 0, 0)]
    wires = []
    for i, b in enumerate(groupe):
        nid = f"b{i}"
        nodes.append(node(nid, b["id"], 300 + 240 * (i % 3), 40 + 160 * (i // 3)))
        for pin in b.get("inputs", []):
            if "default" not in pin:
                assert pin["type"] == "ssh", (b["id"], pin)
                wires.append(wire(len(wires), ("sv", "out"), (nid, pin["id"])))
    d = make_project(str(tmp_path), {"Main": (nodes, wires, [var("vs", "connexion", "ssh")])})
    code, out = cli("gen", d)
    assert code == 0, out
    cpp = generated(d)
    for b in groupe:
        appel = (b.get("expr") or " ".join(b.get("code", []))).split("(")[0].split()[-1]
        assert appel.startswith("flrt::ssh_") and appel + "(" in cpp, (b["id"], appel)
    strict(d)
