"""Outils communs aux tests : lance un serveur Filaire sur un workspace temporaire."""
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# FILAIRE : exécutable à tester. FILAIRE_DEV=0 : teste les ressources embarquées dans l'exécutable
# au lieu de relire web/ et resources/ sur disque.
BINARY = os.environ.get("FILAIRE", os.path.join(ROOT, "out", "filaire"))
DEV = os.environ.get("FILAIRE_DEV", "1") != "0"
DEV_ARGS = ["--dev", ROOT] if DEV else []


def chromium_des_essais():
    """L'exécutable du Chromium des essais quand ce n'est pas celui de Playwright : FILAIRE_CHROMIUM le donne (là où
    Playwright ne peut pas télécharger le sien, mais où un Chrome est installé). None : celui de Playwright."""
    return os.environ.get("FILAIRE_CHROMIUM") or None


def ecrit(chemin, contenu):
    """Écrit un fichier d'un projet d'essai — un texte, des octets, ou ce qui s'enregistre en JSON — d'un seul coup, comme le
    fait l'outil (writeFile, src/util.cpp). L'éditeur resté ouvert sur ce projet le relit quand il veut : il ne doit pas le
    trouver à moitié écrit."""
    if not isinstance(contenu, (str, bytes)):
        contenu = json.dumps(contenu, ensure_ascii=False)
    with open(chemin + ".tmp", "wb") as f:
        f.write(contenu.encode("utf-8") if isinstance(contenu, str) else contenu)
    os.replace(chemin + ".tmp", chemin)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def reponse_sans_fermer(port, chemin):
    """Demande cette adresse, et lit la réponse jusqu'à la longueur qu'elle annonce : la liaison, toujours ouverte, et le corps."""
    s = socket.create_connection(("127.0.0.1", port), timeout=10)
    s.sendall(f"GET {chemin} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\r\n".encode())
    recu = b""
    while b"\r\n\r\n" not in recu:
        recu += s.recv(65536)
    tete, _, corps = recu.partition(b"\r\n\r\n")
    while len(corps) < int(re.search(rb"Content-Length: (\d+)", tete)[1]):
        morceau = s.recv(65536)
        assert morceau, "la réponse est coupée"
        corps += morceau
    return s, corps


def verifie_la_fermeture(port, longue, courte):
    """Quand un serveur ferme la liaison. Derrière une longue réponse, il attend que le client l'ait lue, donc fermée : sur certains
    postes Windows, la fin de la réponse se perdait quand la fermeture la suivait de trop près. Un client qui ne ferme pas ne le
    retient que deux secondes ; derrière une réponse courte, il ferme aussitôt."""
    def attend(s):
        debut = time.time()
        assert s.recv(1) == b""
        s.close()
        return time.time() - debut

    s, corps = reponse_sans_fermer(port, longue)
    assert len(corps) > 65536
    s.settimeout(0.5)
    try:
        s.recv(1)
    except socket.timeout:
        s.close()
    else:
        raise AssertionError("la liaison se ferme sans attendre que le client ait fermé")
    assert 1 < attend(reponse_sans_fermer(port, longue)[0]) < 5
    assert attend(reponse_sans_fermer(port, courte)[0]) < 1


class Server:
    """Serveur Filaire sur un workspace neuf (les exemples y sont installés au démarrage).

    Les réglages de l'utilisateur (dernier workspace ouvert) vont dans un fichier du dossier
    temporaire, jamais dans celui de la personne qui lance les tests. opener : programme lancé à la
    place de l'explorateur de fichiers. dev : relire web/ et resources/ sur le disque, ceux du dépôt, ou
    ceux d'un autre dossier quand c'est un chemin ; ce qui y manque est pris dans l'outil."""

    def __init__(self, dev=DEV, workspace=None, opener=None):
        self.dev = dev
        self.tmp = tempfile.mkdtemp(prefix="filaire-test-")
        self.workspace = workspace or os.path.join(self.tmp, "ws")
        self.config = os.path.join(self.tmp, "config", "filaire.json")
        self.opener = opener
        self.port = free_port()
        self.proc = None
        self.token = None

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def start(self):
        cmd = [BINARY, "serve", self.workspace, "--port", str(self.port), "--no-browser"]
        if self.dev:
            cmd += ["--dev", self.dev if isinstance(self.dev, str) else ROOT]
        env = dict(os.environ, FILAIRE_CONFIG=self.config)
        if self.opener:
            env["FILAIRE_OPENER"] = self.opener
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(self.url + "/", timeout=1) as r:
                    html = r.read().decode("utf-8")
                self.token = re.search(r'name="filaire-token" content="([0-9a-f]+)"', html).group(1)
                return self
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError("le serveur s'est arrêté : " + self.proc.stdout.read())
                time.sleep(0.1)
        raise RuntimeError("le serveur ne répond pas")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    # --- API ---------------------------------------------------------------------------------

    def request(self, method, path, body=None, token=True, headers=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.url + path, data=data, method=method)
        if token:
            req.add_header("X-Filaire-Token", self.token)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, {"raw": raw}

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body):
        return self.request("POST", path, body)

    def wait_job(self, timeout=60):
        """Attend la fin de la tâche en cours ; renvoie (état, texte de sortie)."""
        entries = []
        since = 0
        deadline = time.time() + timeout
        while time.time() < deadline:
            _, st = self.get(f"/api/job?since={since}")
            entries += st["entries"]
            since = st["next"]
            if not st["running"]:
                return st, entries
            time.sleep(0.05)
        raise RuntimeError("tâche trop longue")
