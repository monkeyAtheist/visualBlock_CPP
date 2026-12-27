"""Filaire en application (0.13) : l'éditeur dans une fenêtre du navigateur installé, lancé en mode
application avec un profil à lui, et l'outil qui s'arrête quand la dernière page de l'éditeur se ferme.
Le navigateur est remplacé par un faux (FILAIRE_APP_BROWSER) qui note ses arguments et attend ; les
pages, par des requêtes à /api/presence. Un dernier test lance Chromium pour de bon, sans affichage.

    python3 -m pytest tests/test_app.py
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request

import pytest

from harness import BINARY, DEV_ARGS, chromium_des_essais, free_port

FAKE_BROWSER = """#!/usr/bin/env python3
import json, os, sys, time
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps({"pid": os.getpid(), "args": sys.argv[1:]}) + "\\n")
if os.environ.get("FAKE_MODE") == "quick":
    sys.exit(0)
while True:
    time.sleep(0.2)
"""


class AppRun:
    """Un serveur lancé avec --app, son faux navigateur, et des durées de présence courtes."""

    def __init__(self, tmp_path, browser=None, extra_env=None, args=("--app",), port=None):
        self.tmp = tmp_path
        self.ws = str(tmp_path / "ws")
        self.profile = str(tmp_path / "profil")
        self.log = str(tmp_path / "navigateur.log")
        self.port = port or free_port()
        if browser is None:
            browser = str(tmp_path / "faux-navigateur")
            if not os.path.exists(browser):
                with open(browser, "w", encoding="utf-8") as f:
                    f.write(FAKE_BROWSER.replace("#!/usr/bin/env python3", "#!" + sys.executable))
                os.chmod(browser, 0o755)
        self.env = dict(os.environ, FILAIRE_CONFIG=str(tmp_path / "config" / "filaire.json"), FILAIRE_APP_BROWSER=browser,
                        FILAIRE_APP_PROFILE=self.profile, FAKE_LOG=self.log,
                        FILAIRE_PRESENCE_GRACE_MS="800", FILAIRE_PRESENCE_FIRST_MS="6000",
                        FILAIRE_PRESENCE_GONE_MS="1000", FILAIRE_PRESENCE_HANDOFF_MS="300")
        self.env.update(extra_env or {})
        self.args = list(args)
        self.proc = None
        self.token = None

    def start(self):
        cmd = [BINARY, "serve", self.ws, "--port", str(self.port), *self.args, *DEV_ARGS]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.env)
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=1) as r:
                    html = r.read().decode("utf-8")
                self.token = re.search(r'name="filaire-token" content="([0-9a-f]+)"', html).group(1)
                return self
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError("le serveur s'est arrêté : " + self.proc.stdout.read())
                time.sleep(0.1)
        raise RuntimeError("le serveur ne répond pas")

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
                                     headers={"X-Filaire-Token": self.token, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def page(self, event, pid):
        return self.call("POST", "/api/presence", {"id": pid, "event": event})

    def pages(self):
        return self.call("GET", "/api/presence")["pages"]

    def launches(self, count=1, timeout=5):
        """Les lancements du faux navigateur notés jusqu'ici (on attend qu'il y en ait count)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if os.path.exists(self.log):
                with open(self.log, encoding="utf-8") as f:
                    lines = [json.loads(line) for line in f if line.strip()]
                if len(lines) >= count:
                    return lines
            time.sleep(0.05)
        raise AssertionError("le navigateur n'a pas été lancé")

    def wait_exit(self, timeout):
        try:
            code = self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None
        return code

    def alive(self):
        return self.proc.poll() is None

    def output(self):
        return self.proc.stdout.read() if self.proc.poll() is not None else ""

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if os.path.exists(self.log):
            with open(self.log, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            os.kill(json.loads(line)["pid"], signal.SIGKILL)
                        except OSError:
                            pass


@pytest.fixture
def app_run(tmp_path):
    runs = []

    def make(**kw):
        run = AppRun(tmp_path, **kw)
        runs.append(run)
        return run.start()

    yield make
    for run in runs:
        run.stop()


def test_fenetre_d_application_puis_fermeture(app_run, tmp_path):
    """Le navigateur reçoit l'adresse de l'éditeur en mode application, avec un profil à lui, neuf : son
    témoin « First Run » est posé et la fenêtre reçoit une taille. La page arrive, puis dit au revoir :
    l'outil s'arrête, et efface son inscription."""
    run = app_run()
    args = run.launches()[0]["args"]
    assert f"--app=http://127.0.0.1:{run.port}/" in args
    assert f"--user-data-dir={run.profile}" in args
    for flag in ("--no-first-run", "--no-default-browser-check", "--window-size=1400,900"):
        assert flag in args
    assert os.path.exists(os.path.join(run.profile, "First Run"))
    assert run.call("GET", "/api/state")["quitWithWindow"] is True
    instance = tmp_path / "config" / "instances.json"
    assert [e["port"] for e in json.loads(instance.read_text(encoding="utf-8")).values()] == [run.port]

    run.page("hello", "a")
    assert run.pages() == 1
    time.sleep(1.2)                       # au-delà du délai de grâce : la page est là, rien ne bouge
    assert run.alive()
    run.page("bye", "a")
    assert run.wait_exit(5) == 0
    assert "Fenêtre de l'éditeur fermée" in run.output()
    assert not instance.exists()


def test_rechargement_et_deux_pages(app_run):
    """Deux pages ouvertes : la fermeture de l'une ne suffit pas. Un rechargement dit au revoir puis
    bonjour : le délai de grâce le couvre. La dernière page partie, l'outil s'arrête."""
    run = app_run()
    run.page("hello", "a")
    run.page("hello", "b")
    run.page("bye", "a")
    time.sleep(1.5)
    assert run.alive()
    run.page("bye", "b")
    time.sleep(0.2)
    run.page("hello", "c")                # la page rechargée
    time.sleep(1.5)
    assert run.alive()
    run.page("bye", "c")
    assert run.wait_exit(5) == 0


def test_navigateur_arrete_sans_au_revoir(app_run):
    """Le navigateur tué ne dit pas au revoir : son arrêt, sans signe d'une page depuis, suffit."""
    run = app_run()
    browser = run.launches()[0]["pid"]
    run.page("hello", "a")
    time.sleep(0.5)                       # au-delà de ce qui passerait pour un relais (300 ms ici)
    os.kill(browser, signal.SIGKILL)
    assert run.wait_exit(6) == 0


def test_relais_vers_un_navigateur_deja_ouvert(app_run):
    """Le processus lancé s'arrête aussitôt (un navigateur déjà ouvert sur ce profil a pris l'adresse) :
    ce n'est pas la fenêtre qui s'est fermée, l'outil continue."""
    run = app_run(extra_env={"FAKE_MODE": "quick", "FILAIRE_PRESENCE_HANDOFF_MS": "5000"})
    run.launches()
    run.page("hello", "a")
    time.sleep(2.5)
    assert run.alive()
    run.page("bye", "a")
    assert run.wait_exit(5) == 0


def test_aucune_page(app_run):
    """La fenêtre ne s'est jamais connectée : l'outil ne reste pas là sans rien montrer."""
    run = app_run(extra_env={"FILAIRE_PRESENCE_FIRST_MS": "1500"})
    assert run.wait_exit(8) == 0


def test_la_fenetre_fermee_apres_un_apercu(app_run):
    """L'aperçu d'une vue web fait ouvrir à l'outil d'autres adresses de la boucle locale, qu'un fil à lui écoute. La
    fenêtre de l'éditeur fermée, l'outil s'arrête comme avant, sans faute et sans traîner : ce fil a fini, et l'adresse
    de l'aperçu ne répond plus."""
    run = app_run()
    run.page("hello", "a")
    res = run.call("POST", "/api/view/preview", {"project": "DemoVueDessinee", "overrides": {}})
    assert res["ok"] is True and res["origin"] != f"http://127.0.0.1:{run.port}"
    with urllib.request.urlopen(res["url"], timeout=5) as r:
        assert r.status == 200 and b"filaire.js" in r.read()
    run.page("bye", "a")
    assert run.wait_exit(5) == 0                                       # un fil laissé là aurait fait avorter l'outil
    assert "Fenêtre de l'éditeur fermée" in run.output()
    with pytest.raises(OSError):
        urllib.request.urlopen(res["url"], timeout=2)


def test_une_seule_instance_par_workspace(app_run, tmp_path):
    """Un second lancement sur le même workspace ouvre une fenêtre de plus sur le premier, et s'arrête ;
    le profil n'est plus neuf, la fenêtre garde sa taille. Un autre workspace a son propre serveur."""
    first = app_run()
    first.page("hello", "a")
    second = AppRun(tmp_path)
    second.port = free_port()
    cmd = [BINARY, "serve", first.ws, "--port", str(second.port), "--app", *DEV_ARGS]
    done = subprocess.run(cmd, capture_output=True, text=True, env=first.env, timeout=10)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "tourne déjà sur ce workspace" in done.stdout
    launches = first.launches(2)
    assert f"--app=http://127.0.0.1:{first.port}/" in launches[1]["args"]
    assert "--window-size=1400,900" not in launches[1]["args"]
    assert first.alive()

    other = AppRun(tmp_path)
    other.ws = str(tmp_path / "autre")
    other.start()
    try:
        assert other.port != first.port and other.alive()
        other.page("hello", "x")
        other.page("bye", "x")
        assert other.wait_exit(5) == 0
    finally:
        other.stop()
    assert first.alive()


def test_avec_la_console_l_outil_garde_la_main(app_run):
    """Sans --app, avec une console : l'éditeur s'ouvre dans le navigateur (ici, nulle part) et l'outil
    ne s'arrête pas quand la page part ; les signaux de présence sont acceptés et sans effet."""
    run = app_run(args=("--no-browser",))
    assert run.call("GET", "/api/presence")["watching"] is False
    assert not (run.tmp / "config").exists()          # rien d'écrit hors du workspace, comme avant
    assert run.call("GET", "/api/state")["quitWithWindow"] is False
    run.page("hello", "a")
    run.page("bye", "a")
    time.sleep(1.5)
    assert run.alive()
    assert not os.path.exists(run.log)


def test_chromium_en_mode_application(app_run):
    """Chromium pour de bon, sans affichage : la page de l'éditeur se charge et se signale ; Chromium
    arrêté, l'outil s'arrête."""
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        exe = chromium_des_essais() or p.chromium.executable_path
    if not os.path.exists(exe):
        pytest.skip("Chromium de Playwright absent")
    flags = "--headless=new --disable-gpu" + (" --no-sandbox" if os.geteuid() == 0 else "")
    run = app_run(browser=exe, extra_env={"FILAIRE_APP_FLAGS": flags})
    deadline = time.time() + 20
    while time.time() < deadline and run.pages() < 1:
        time.sleep(0.2)
    assert run.pages() == 1
    # Le processus principal de Chromium est celui dont la ligne de commande porte le profil.
    found = subprocess.run(["pgrep", "-o", "-f", f"user-data-dir={run.profile}"], capture_output=True, text=True)
    assert found.stdout.strip(), "Chromium introuvable"
    os.kill(int(found.stdout.split()[0]), signal.SIGTERM)
    assert run.wait_exit(20) == 0


def test_changer_de_workspace_deplace_l_inscription(app_run, tmp_path):
    """Changer de workspace depuis l'éditeur déplace l'inscription de l'application : un lancement sur le
    nouveau workspace rejoint l'instance, un lancement sur l'ancien a son propre serveur."""
    run = app_run()
    run.page("hello", "a")
    autre = tmp_path / "autre"
    autre.mkdir()
    run.call("POST", "/api/workspace/open", {"path": str(autre), "create": False})
    entries = json.loads((tmp_path / "config" / "instances.json").read_text(encoding="utf-8"))
    assert [e["port"] for e in entries.values()] == [run.port]
    assert all(key.endswith("/autre") for key in entries)
    cmd = [BINARY, "serve", str(autre), "--port", str(free_port()), "--app", *DEV_ARGS]
    done = subprocess.run(cmd, capture_output=True, text=True, env=run.env, timeout=10)
    assert done.returncode == 0 and "tourne déjà sur ce workspace" in done.stdout, done.stdout + done.stderr
    # La fenêtre s'ouvre sur l'instance. Attendre que ce faux navigateur soit noté : la fin du test l'arrête.
    assert f"--app=http://127.0.0.1:{run.port}/" in run.launches(2)[1]["args"]

    old = AppRun(tmp_path)   # l'ancien workspace, qui n'est plus inscrit : un serveur à lui
    old.start()
    try:
        assert old.port != run.port and old.alive()
        old.page("hello", "x")
        old.page("bye", "x")
        assert old.wait_exit(5) == 0
    finally:
        old.stop()
    assert run.alive()
